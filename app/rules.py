"""Explainable rule engine for security and drone-safety alerts.

Supports both:
  1. Stateful mode (default): deduplicates per episode, evaluates dwell time,
     tracks repeat-vehicle visits, and attaches cross-frame evidence IDs.
  2. Stateless baseline mode (for ablation/experimentation): fires per-frame
     naive keyword alerts with no temporal memory, illustrating alert fatigue
     and missed cross-frame threats.
"""

from __future__ import annotations

import hashlib

from app.models import Alert, IndexedFrame, RuleConfig, Severity
from app.perception import parse_hour
from app.temporal_memory import Episode

DEFAULT_RULES: list[RuleConfig] = [
    RuleConfig(
        rule_id="R01_NIGHT_LOITERING",
        name="After-Hours Person Loitering",
        description="Triggers when a person lingers near a gate or perimeter during quiet hours (configurable dwell threshold).",
        enabled=True,
        severity="critical",
        params={"quiet_start_hour": 22, "quiet_end_hour": 5, "min_dwell_minutes": 2.0, "restricted_zones": ["main_gate", "side_gate", "north_perimeter", "east_fence", "garage"]},
    ),
    RuleConfig(
        rule_id="R02_BREACH_ATTEMPT",
        name="Perimeter Breach / Tampering",
        description="Detects crouching, climbing, prying, or forced-entry posture near gates or perimeter walls.",
        enabled=True,
        severity="critical",
        params={"keywords": ["breach_attempt", "surveying"]},
    ),
    RuleConfig(
        rule_id="R03_REPEAT_VEHICLE",
        name="Repeat Vehicle Entry",
        description="Flags the same vehicle entering or visiting across multiple distinct episodes within the patrol window.",
        enabled=True,
        severity="medium",
        params={"min_episodes": 2},
    ),
    RuleConfig(
        rule_id="R04_HAZARD_UNSECURED",
        name="Safety Hazard or Unsecured Gate",
        description="Alerts on ajar/unsecured gates, smoke/fire, unattended packages, or obstructions.",
        enabled=True,
        severity="high",
        params={},
    ),
    RuleConfig(
        rule_id="R05_AFTER_HOURS_VEHICLE",
        name="After-Hours Vehicle Movement",
        description="Flags unexpected vehicle presence inside the property during quiet hours.",
        enabled=True,
        severity="high",
        params={"quiet_start_hour": 22, "quiet_end_hour": 5},
    ),
    RuleConfig(
        rule_id="R06_DRONE_SAFETY",
        name="Drone Telemetry Safety (Battery / Wind)",
        description="Monitors drone battery floor and high wind gusts to trigger return-to-dock recommendations.",
        enabled=True,
        severity="high",
        params={"min_battery_pct": 25.0, "max_wind_mps": 10.0},
    ),
]


def _make_alert_id(rule_id: str, mode: str, anchor: str) -> str:
    digest = hashlib.sha1(f"{rule_id}:{mode}:{anchor}".encode("utf-8")).hexdigest()[:8]
    return f"ALT-{rule_id[:3]}-{digest.upper()}"


def _is_quiet_hour(timestamp: str, start_h: int = 22, end_h: int = 5) -> bool:
    h = parse_hour(timestamp)
    if start_h > end_h:
        return h >= start_h or h < end_h
    return start_h <= h < end_h


def _risk_for_severity(sev: Severity) -> int:
    return {"critical": 92, "high": 74, "medium": 52, "low": 28, "info": 10}[sev]


def evaluate_stateful_alerts(
    frames: list[IndexedFrame],
    episodes_by_entity: dict[str, list[Episode]],
    rules: list[RuleConfig],
) -> tuple[list[Alert], dict[str, int]]:
    """Run context-aware temporal rule evaluation across the full frame sequence."""
    rule_map = {r.rule_id: r for r in rules}
    frame_by_id = {f.frame_id: f for f in frames}
    alerts: list[Alert] = []
    frame_risks: dict[str, int] = {f.frame_id: 5 for f in frames}

    def bump(fids: list[str], score: int) -> None:
        for fid in fids:
            frame_risks[fid] = max(frame_risks.get(fid, 5), score)

    # R01: After-Hours Person Loitering (deduplicated per episode!)
    r01 = rule_map.get("R01_NIGHT_LOITERING")
    if r01 and r01.enabled:
        qs = int(r01.params.get("quiet_start_hour", 22))
        qe = int(r01.params.get("quiet_end_hour", 5))
        min_dwell = float(r01.params.get("min_dwell_minutes", 2.0))
        zones = set(r01.params.get("restricted_zones", []))

        for entity_key, episodes in episodes_by_entity.items():
            if not entity_key.startswith("person:") or "guard" in entity_key:
                continue
            for ep in episodes:
                first_f = frame_by_id[ep.frame_ids[0]]
                last_f = frame_by_id[ep.frame_ids[-1]]
                if not _is_quiet_hour(first_f.telemetry.timestamp, qs, qe):
                    continue
                if zones and ep.zone not in zones:
                    continue
                explicit_loiter = "loitering" in ep.actions
                if explicit_loiter or ep.dwell_minutes >= min_dwell:
                    zone_pretty = ep.zone.replace("_", " ")
                    dwell_txt = f"{ep.dwell_minutes:.1f} min" if ep.dwell_minutes > 0 else "single-frame loiter cue"
                    sev = r01.severity
                    det_label = next((d.label for d in first_f.detections if d.entity_key == entity_key), "person")
                    alerts.append(
                        Alert(
                            alert_id=_make_alert_id(r01.rule_id, "stateful", f"{entity_key}:{ep.start_time}"),
                            rule_id=r01.rule_id,
                            rule_name=r01.name,
                            severity=sev,
                            title=f"{det_label.capitalize()} loitering at {zone_pretty}",
                            message=(
                                f"{det_label.capitalize()} loitering at {zone_pretty}, {ep.start_time[:5]} "
                                f"({len(ep.frame_ids)} frames merged, dwell {dwell_txt})."
                            ),
                            recommendation=(
                                f"Dispatch active drone spotlight/audio deterrence to {zone_pretty}, "
                                f"maintain 15 m hover tracking, and notify on-call security for visual verification."
                            ),
                            zone=ep.zone,
                            timestamp=last_f.telemetry.timestamp,
                            iso_time=last_f.telemetry.iso_time,
                            evidence_frame_ids=ep.frame_ids,
                            entity_key=entity_key,
                            confidence=0.93 if len(ep.frame_ids) >= 2 else 0.87,
                            mode="stateful",
                            metadata={"dwell_minutes": ep.dwell_minutes, "frames_merged": len(ep.frame_ids)},
                        )
                    )
                    bump(ep.frame_ids, _risk_for_severity(sev))

    # R02: Breach / Tampering posture
    r02 = rule_map.get("R02_BREACH_ATTEMPT")
    if r02 and r02.enabled:
        for entity_key, episodes in episodes_by_entity.items():
            if not entity_key.startswith("person:"):
                continue
            for ep in episodes:
                if "breach_attempt" in ep.actions:
                    last_f = frame_by_id[ep.frame_ids[-1]]
                    zone_pretty = ep.zone.replace("_", " ")
                    det_label = next((d.label for d in last_f.detections if d.entity_key == entity_key), "person")
                    alerts.append(
                        Alert(
                            alert_id=_make_alert_id(r02.rule_id, "stateful", f"{entity_key}:{ep.start_time}"),
                            rule_id=r02.rule_id,
                            rule_name=r02.name,
                            severity=r02.severity,
                            title=f"Possible breach attempt at {zone_pretty}",
                            message=(
                                f"{det_label.capitalize()} exhibiting breach/crouching posture near {zone_pretty} "
                                f"at {ep.start_time[:5]} ({len(ep.frame_ids)} correlated frames)."
                            ),
                            recommendation=(
                                f"Trigger immediate security escalation & siren warning, lock perimeter access, "
                                f"and switch drone to thermal tracking over {zone_pretty}."
                            ),
                            zone=ep.zone,
                            timestamp=last_f.telemetry.timestamp,
                            iso_time=last_f.telemetry.iso_time,
                            evidence_frame_ids=ep.frame_ids,
                            entity_key=entity_key,
                            confidence=0.95,
                            mode="stateful",
                            metadata={"actions": list(set(ep.actions))},
                        )
                    )
                    bump(ep.frame_ids, 98)

    # R03: Repeat Vehicle Entry (cross-frame signature feature!)
    r03 = rule_map.get("R03_REPEAT_VEHICLE")
    if r03 and r03.enabled:
        min_ep = int(r03.params.get("min_episodes", 2))
        for entity_key, episodes in episodes_by_entity.items():
            if not entity_key.startswith("vehicle:"):
                continue
            if len(episodes) >= min_ep:
                all_fids = [fid for ep in episodes for fid in ep.frame_ids]
                last_f = frame_by_id[all_fids[-1]]
                first_f = frame_by_id[all_fids[0]]
                det_label = next((d.label for d in first_f.detections if d.entity_key == entity_key), entity_key)
                times = ", ".join(ep.start_time[:5] for ep in episodes)
                zones_txt = " & ".join(sorted({ep.zone.replace("_", " ") for ep in episodes}))
                alerts.append(
                    Alert(
                        alert_id=_make_alert_id(r03.rule_id, "stateful", f"{entity_key}:{len(episodes)}"),
                        rule_id=r03.rule_id,
                        rule_name=r03.name,
                        severity=r03.severity,
                        title=f"Repeat vehicle: {det_label} ({len(episodes)} visits)",
                        message=(
                            f"{det_label} entered/appeared {len(episodes)} separate times today "
                            f"({times}) across {zones_txt}."
                        ),
                        recommendation=(
                            f"Verify {det_label} against authorized resident/contractor whitelist; "
                            f"if unrecognized, capture plate zoom on next pass."
                        ),
                        zone=last_f.telemetry.zone,
                        timestamp=last_f.telemetry.timestamp,
                        iso_time=last_f.telemetry.iso_time,
                        evidence_frame_ids=all_fids,
                        entity_key=entity_key,
                        confidence=0.92,
                        mode="stateful",
                        metadata={"visit_episodes": len(episodes), "visit_times": [ep.start_time[:5] for ep in episodes]},
                    )
                )
                bump(all_fids, max(_risk_for_severity(r03.severity), 54))

    # R04: Hazards & Unsecured Gates
    r04 = rule_map.get("R04_HAZARD_UNSECURED")
    if r04 and r04.enabled:
        for entity_key, episodes in episodes_by_entity.items():
            if not entity_key.startswith("hazard:"):
                continue
            for ep in episodes:
                last_f = frame_by_id[ep.frame_ids[-1]]
                det_label = next((d.label for d in last_f.detections if d.entity_key == entity_key), "hazard")
                sev: Severity = "critical" if "fire" in det_label or "smoke" in det_label else r04.severity
                zone_pretty = ep.zone.replace("_", " ")
                alerts.append(
                    Alert(
                        alert_id=_make_alert_id(r04.rule_id, "stateful", f"{entity_key}:{ep.start_time}"),
                        rule_id=r04.rule_id,
                        rule_name=r04.name,
                        severity=sev,
                        title=f"{det_label.capitalize()} at {zone_pretty}",
                        message=f"{det_label.capitalize()} detected at {zone_pretty}, {ep.start_time[:5]} ({len(ep.frame_ids)} frame{'s' if len(ep.frame_ids) != 1 else ''}).",
                        recommendation=(
                            "Dispatch immediate fire/emergency response and maintain safe upwind altitude."
                            if sev == "critical"
                            else f"Inspect and secure {zone_pretty}; confirm no unauthorized entry or tampered latch."
                        ),
                        zone=ep.zone,
                        timestamp=last_f.telemetry.timestamp,
                        iso_time=last_f.telemetry.iso_time,
                        evidence_frame_ids=ep.frame_ids,
                        entity_key=entity_key,
                        confidence=0.90,
                        mode="stateful",
                    )
                )
                bump(ep.frame_ids, _risk_for_severity(sev))

    # R05: After-hours vehicle movement
    r05 = rule_map.get("R05_AFTER_HOURS_VEHICLE")
    if r05 and r05.enabled:
        qs = int(r05.params.get("quiet_start_hour", 22))
        qe = int(r05.params.get("quiet_end_hour", 5))
        for entity_key, episodes in episodes_by_entity.items():
            if not entity_key.startswith("vehicle:"):
                continue
            for ep in episodes:
                first_f = frame_by_id[ep.frame_ids[0]]
                if _is_quiet_hour(first_f.telemetry.timestamp, qs, qe):
                    det_label = next((d.label for d in first_f.detections if d.entity_key == entity_key), "vehicle")
                    zone_pretty = ep.zone.replace("_", " ")
                    alerts.append(
                        Alert(
                            alert_id=_make_alert_id(r05.rule_id, "stateful", f"{entity_key}:{ep.start_time}"),
                            rule_id=r05.rule_id,
                            rule_name=r05.name,
                            severity=r05.severity,
                            title=f"After-hours vehicle at {zone_pretty}",
                            message=f"{det_label.capitalize()} detected near {zone_pretty} at {ep.start_time[:5]} during quiet hours.",
                            recommendation=f"Track {det_label} direction of travel and confirm with property owner.",
                            zone=ep.zone,
                            timestamp=first_f.telemetry.timestamp,
                            iso_time=first_f.telemetry.iso_time,
                            evidence_frame_ids=ep.frame_ids,
                            entity_key=entity_key,
                            confidence=0.88,
                            mode="stateful",
                        )
                    )
                    bump(ep.frame_ids, _risk_for_severity(r05.severity))

    # R06: Drone telemetry safety (battery / wind)
    r06 = rule_map.get("R06_DRONE_SAFETY")
    if r06 and r06.enabled:
        min_bat = float(r06.params.get("min_battery_pct", 25.0))
        max_wind = float(r06.params.get("max_wind_mps", 10.0))
        low_bat_frames = [f for f in frames if f.telemetry.battery_pct <= min_bat]
        if low_bat_frames:
            worst = min(low_bat_frames, key=lambda f: f.telemetry.battery_pct)
            alerts.append(
                Alert(
                    alert_id=_make_alert_id(r06.rule_id, "stateful", "low_battery"),
                    rule_id=r06.rule_id,
                    rule_name=r06.name,
                    severity="high" if worst.telemetry.battery_pct > 15 else "critical",
                    title=f"Low drone battery ({worst.telemetry.battery_pct:.0f}%)",
                    message=(
                        f"Battery dropped to {worst.telemetry.battery_pct:.0f}% at {worst.telemetry.timestamp[:5]} "
                        f"({len(low_bat_frames)} frames below {min_bat:.0f}% threshold)."
                    ),
                    recommendation="Initiate immediate Return-to-Home (RTH) to charging dock and pause non-critical patrol waypoints.",
                    zone=worst.telemetry.zone,
                    timestamp=worst.telemetry.timestamp,
                    iso_time=worst.telemetry.iso_time,
                    evidence_frame_ids=[f.frame_id for f in low_bat_frames],
                    entity_key="drone_event:low_battery",
                    confidence=0.99,
                    mode="stateful",
                    metadata={"min_battery_pct": worst.telemetry.battery_pct},
                )
            )
            bump([f.frame_id for f in low_bat_frames], 68)

        wind_frames = [f for f in frames if f.telemetry.wind_mps >= max_wind]
        if wind_frames:
            worst_w = max(wind_frames, key=lambda f: f.telemetry.wind_mps)
            alerts.append(
                Alert(
                    alert_id=_make_alert_id(r06.rule_id, "stateful", "high_wind"),
                    rule_id=r06.rule_id,
                    rule_name=r06.name,
                    severity="medium",
                    title=f"High wind advisory ({worst_w.telemetry.wind_mps:.1f} m/s)",
                    message=f"Crosswind reached {worst_w.telemetry.wind_mps:.1f} m/s at {worst_w.telemetry.timestamp[:5]}.",
                    recommendation="Lower cruise altitude and defer roof landing until wind stabilizes below threshold.",
                    zone=worst_w.telemetry.zone,
                    timestamp=worst_w.telemetry.timestamp,
                    iso_time=worst_w.telemetry.iso_time,
                    evidence_frame_ids=[f.frame_id for f in wind_frames],
                    entity_key="drone_event:high_wind",
                    confidence=0.98,
                    mode="stateful",
                )
            )
            bump([f.frame_id for f in wind_frames], 48)

    # Routine context risk bump for detected vehicles/people without alerts
    for f in frames:
        if any(d.category == "person" for d in f.detections):
            frame_risks[f.frame_id] = max(frame_risks[f.frame_id], 22)
        elif any(d.category == "vehicle" for d in f.detections):
            frame_risks[f.frame_id] = max(frame_risks[f.frame_id], 16)
        elif any(d.category == "animal" for d in f.detections):
            frame_risks[f.frame_id] = max(frame_risks[f.frame_id], 12)

    alerts.sort(
        key=lambda a: (
            {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}[a.severity],
            a.iso_time,
        ),
        reverse=True,
    )
    return alerts, frame_risks


def evaluate_stateless_baseline(frames: list[IndexedFrame]) -> list[Alert]:
    """Naive per-frame baseline with NO cross-frame memory or deduplication.

    Demonstrates why FlytBase needs stateful temporal reasoning:
      - Spams duplicate alerts on every frame of a single loitering incident
      - Fires false alarms on passing daytime delivery vans / routine vehicles
      - Completely MISSES repeat-vehicle visits across distinct episodes
    """
    alerts: list[Alert] = []
    for f in frames:
        for det in f.detections:
            if det.category in ("person", "hazard"):
                alerts.append(
                    Alert(
                        alert_id=_make_alert_id("BASE_FRAME", "stateless", f"{f.frame_id}:{det.entity_key}"),
                        rule_id="BASE_NAIVE_PER_FRAME",
                        rule_name="Stateless Frame Trigger",
                        severity="high" if det.category == "person" else "medium",
                        title=f"Frame trigger: {det.label}",
                        message=f"Raw detection '{det.label}' in {f.telemetry.zone.replace('_', ' ')} at {f.telemetry.timestamp[:5]} (no dwell/context check).",
                        recommendation="Check camera feed manually.",
                        zone=f.telemetry.zone,
                        timestamp=f.telemetry.timestamp,
                        iso_time=f.telemetry.iso_time,
                        evidence_frame_ids=[f.frame_id],
                        entity_key=det.entity_key,
                        confidence=0.62,
                        mode="stateless",
                    )
                )
            elif det.category == "vehicle" and det.action in ("entering", "passing", "parked"):
                alerts.append(
                    Alert(
                        alert_id=_make_alert_id("BASE_VEH", "stateless", f"{f.frame_id}:{det.entity_key}"),
                        rule_id="BASE_NAIVE_VEHICLE",
                        rule_name="Stateless Vehicle Trigger",
                        severity="medium",
                        title=f"Vehicle spotted: {det.label}",
                        message=f"Unfiltered vehicle detection '{det.label}' at {f.telemetry.timestamp[:5]} (cannot correlate repeat visits).",
                        recommendation="Review log manually.",
                        zone=f.telemetry.zone,
                        timestamp=f.telemetry.timestamp,
                        iso_time=f.telemetry.iso_time,
                        evidence_frame_ids=[f.frame_id],
                        entity_key=det.entity_key,
                        confidence=0.58,
                        mode="stateless",
                    )
                )
    return alerts
