"""Stateful Temporal Scene Graph (TSG) memory engine.

Tracks canonical entities across the full video timeline, computes visit episodes
(separating continuous sightings from distinct return visits), dwell durations,
and annotates frames with cross-frame context notes.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from app.models import EntityMemory, IndexedFrame, Severity
from app.perception import parse_hour, timestamp_to_minutes


@dataclass
class Episode:
    entity_key: str
    zone: str
    start_time: str
    end_time: str
    start_min: float
    end_min: float
    frame_ids: list[str] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)

    @property
    def dwell_minutes(self) -> float:
        diff = self.end_min - self.start_min
        return round(max(diff, 0.0), 2)


def _minutes_delta(prev_min: float, curr_min: float) -> float:
    """Handle midnight wrap cleanly inside a 24h patrol."""
    d = curr_min - prev_min
    if d < -720:
        d += 1440
    return d


def build_temporal_memory(
    frames: list[IndexedFrame],
    episode_gap_minutes: float = 20.0,
) -> tuple[list[EntityMemory], dict[str, list[Episode]], dict[str, list[str]]]:
    """Build cross-frame entity memory, visit episodes, and per-frame context notes."""
    grouped: dict[str, list[tuple[IndexedFrame, str, str]]] = defaultdict(list)

    ordered = sorted(frames, key=lambda f: (f.telemetry.iso_time, f.seq))
    for frame in ordered:
        for det in frame.detections:
            if det.category in ("environment", "drone_event"):
                continue
            grouped[det.entity_key].append((frame, det.label, det.action))

    memories: list[EntityMemory] = []
    episodes_by_entity: dict[str, list[Episode]] = {}
    frame_notes: dict[str, list[str]] = defaultdict(list)

    for entity_key, sightings in grouped.items():
        if not sightings:
            continue
        first_frame, label, _ = sightings[0]
        category = entity_key.split(":", 1)[0]
        episodes: list[Episode] = []
        zones_seen: list[str] = []
        frame_ids: list[str] = []

        current_ep: Episode | None = None
        last_min = 0.0
        for fr, _, action in sightings:
            ts = fr.telemetry.timestamp
            cur_min = timestamp_to_minutes(ts)
            if fr.telemetry.zone not in zones_seen:
                zones_seen.append(fr.telemetry.zone)
            if fr.frame_id not in frame_ids:
                frame_ids.append(fr.frame_id)

            start_new = False
            if current_ep is None:
                start_new = True
            else:
                gap = _minutes_delta(last_min, cur_min)
                # Separate visit if long time gap OR vehicle explicitly left and re-entered
                if gap > episode_gap_minutes or (
                    category == "vehicle"
                    and action == "entering"
                    and any(a == "exiting" for a in current_ep.actions)
                ):
                    start_new = True

            if start_new:
                current_ep = Episode(
                    entity_key=entity_key,
                    zone=fr.telemetry.zone,
                    start_time=ts,
                    end_time=ts,
                    start_min=cur_min,
                    end_min=cur_min,
                    frame_ids=[fr.frame_id],
                    actions=[action],
                )
                episodes.append(current_ep)
                if len(episodes) > 1 and category == "vehicle":
                    frame_notes[fr.frame_id].append(
                        f"Repeat visit #{len(episodes)} for {label} (first seen {sightings[0][0].telemetry.timestamp[:5]})."
                    )
            else:
                assert current_ep is not None
                current_ep.end_time = ts
                current_ep.end_min = cur_min if cur_min >= current_ep.start_min else cur_min + 1440
                if fr.frame_id not in current_ep.frame_ids:
                    current_ep.frame_ids.append(fr.frame_id)
                current_ep.actions.append(action)
                if category == "person" and current_ep.dwell_minutes >= 2.0:
                    frame_notes[fr.frame_id].append(
                        f"Persistent presence: {label} tracked for {current_ep.dwell_minutes:.1f} min in {fr.telemetry.zone.replace('_', ' ')}."
                    )
            last_min = cur_min

        episodes_by_entity[entity_key] = episodes
        max_dwell = max((ep.dwell_minutes for ep in episodes), default=0.0)

        # Risk scoring heuristic for entity table
        risk: Severity = "info"
        has_breach = any("breach_attempt" in ep.actions for ep in episodes)
        has_loiter = any("loitering" in ep.actions for ep in episodes)
        night_sighting = any(parse_hour(f.telemetry.timestamp) >= 22 or parse_hour(f.telemetry.timestamp) < 5 for f, _, _ in sightings)

        if has_breach:
            risk = "critical"
        elif category == "person" and night_sighting and (has_loiter or max_dwell >= 3.0):
            risk = "critical"
        elif category == "hazard":
            risk = "high"
        elif category == "vehicle" and len(episodes) >= 2:
            risk = "medium"
        elif category == "person" and night_sighting:
            risk = "high"
        elif len(sightings) >= 2:
            risk = "low"

        note_parts = []
        if len(episodes) >= 2:
            note_parts.append(f"{len(episodes)} distinct visit episodes")
        if max_dwell >= 1.0:
            note_parts.append(f"max dwell {max_dwell:.1f} min")
        if night_sighting and category != "environment":
            note_parts.append("seen during quiet hours")
        if has_breach:
            note_parts.append("breach-pattern posture detected")
        notes = "; ".join(note_parts) if note_parts else "Single routine sighting"

        memories.append(
            EntityMemory(
                entity_key=entity_key,
                category=category,
                label=label,
                sighting_count=len(sightings),
                visit_episodes=len(episodes),
                first_seen=sightings[0][0].telemetry.timestamp,
                last_seen=sightings[-1][0].telemetry.timestamp,
                zones_visited=zones_seen,
                max_dwell_minutes=max_dwell,
                frame_ids=frame_ids,
                risk_level=risk,
                notes=notes,
            )
        )

    memories.sort(key=lambda m: ({"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}[m.risk_level], m.visit_episodes, m.sighting_count), reverse=True)
    return memories, episodes_by_entity, frame_notes
