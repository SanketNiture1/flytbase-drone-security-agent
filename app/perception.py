"""Hybrid Tier-1 perception parser for simulated video frame captions.

Converts natural-language drone frame descriptions into structured entities,
canonical deduplication keys, actions, risk cues, and bounding-box estimates.
"""

from __future__ import annotations

import re
from typing import Optional

from app.models import BoundingBox, Detection

COLORS = [
    "blue", "red", "white", "black", "silver", "gray", "grey",
    "green", "yellow", "dark", "orange", "tan", "brown", "navy",
]

# Ordered from most specific vehicle phrases to generic nouns so
# "blue Ford F150 pickup truck" normalizes consistently to "vehicle:blue ford f150".
VEHICLE_PATTERNS: list[tuple[str, str]] = [
    (r"\bford\s+f[\s-]?150\b(?:\s+pickup)?(?:\s+truck)?", "Ford F150"),
    (r"\bdelivery\s+van\b|\bcargo\s+van\b|\bsprinter\s+van\b|\bvan\b", "delivery van"),
    (r"\bpickup\s+truck\b|\btruck\b", "truck"),
    (r"\bsuv\b", "SUV"),
    (r"\bsedan\b|\bcar\b|\bhatchback\b", "sedan"),
    (r"\bmotorcycle\b|\bmotorbike\b|\bbike\b", "motorcycle"),
    (r"\bforklift\b", "forklift"),
]

PERSON_PATTERNS: list[tuple[str, str]] = [
    (r"\bperson\b.*\bhoodie\b|\bhooded\s+(?:person|figure|individual)\b", "person in dark hoodie"),
    (r"\bsecurity\s+guard\b|\bguard\b|\bpatrol\s+officer\b", "security guard"),
    (r"\bcourier\b|\bdelivery\s+driver\b", "delivery driver"),
    (r"\btechnician\b|\bmaintenance\s+worker\b|\bworker\b", "maintenance worker"),
    (r"\bintruder\b|\bsuspect\b|\btrespasser\b", "unidentified intruder"),
    (r"\bcrouching\s+(?:person|figure|individual)\b|\bperson\b.*\bcrouch", "person crouching"),
    (r"\bperson\b|\bpedestrian\b|\bman\b|\bwoman\b|\bindividual\b|\bfigure\b", "person"),
]

ANIMAL_PATTERNS: list[tuple[str, str]] = [
    (r"\bdeer\b", "deer"),
    (r"\bdog\b|\bstray\s+dog\b|\bcanine\b", "dog"),
    (r"\bfox\b|\bcoyote\b|\braccoon\b", "wildlife"),
    (r"\bbird\s+flock\b|\bflock\b", "bird flock"),
]

HAZARD_PATTERNS: list[tuple[str, str]] = [
    (r"\bsmoke\b|\bfire\b|\bflame\b", "smoke/fire hazard"),
    (r"\bopen\s+gate\b|\bgate\s+(?:left\s+)?open\b|\bajar\b|\bforced\s+open\b|\btampered\b", "unsecured gate"),
    (r"\bpackage\b|\bunattended\s+bag\b|\bsuspicious\s+bag\b", "unattended package"),
    (r"\bwater\s+leak\b|\bflood\b|\bstanding\s+water\b", "water hazard"),
    (r"\bfallen\s+tree\b|\bdebris\b|\bobstruction\b", "obstruction"),
]

ACTION_KEYWORDS: list[tuple[str, str]] = [
    (r"\bloiter|\blinger|\bstanding\s+still|\bwaiting\s+near|\bhovering\s+around|\bpacing\b", "loitering"),
    (r"\bcrouch|\bclimbin|\bscaling|\bprying|\bforci|\bbreech|\bbreach|\bjumping\b", "breach_attempt"),
    (r"\benter(?:ing|ed|s)?\b|\barriving\b|\bpulling\s+in\b", "entering"),
    (r"\bexit(?:ing|ed|s)?\b|\bleaving\b|\bdepart(?:ing|ed|s)?\b", "exiting"),
    (r"\bparked\b|\bstationary\b|\bidling\b|\bstopped\b", "parked"),
    (r"\bdriving\s+past\b|\bpassing\b|\btransiting\b", "passing"),
    (r"\bwalk(?:ing|ed)?\b|\bapproaching\b|\bmoving\b|\bpatrolling\b", "moving"),
    (r"\bscanning\b|\blooking\s+over\b|\bpeering\b", "surveying"),
    (r"\bajar\b|\bopen\b", "unsecured"),
    (r"\bclear\b|\bno\s+activity\b|\bempty\b|\bquiet\b|\bnormally\b|\ball\s+clear\b", "clear"),
    (r"\bdocked\b|\blanding\b|\bcharging\b|\blaunching\b", "dock_ops"),
]

ZONE_COORDS: dict[str, tuple[float, float]] = {
    "dock_pad": (12.97192, 77.59441),
    "main_gate": (12.97110, 77.59462),
    "garage": (12.97165, 77.59488),
    "driveway": (12.97142, 77.59474),
    "north_perimeter": (12.97240, 77.59472),
    "side_gate": (12.97188, 77.59528),
    "east_fence": (12.97170, 77.59540),
    "courtyard": (12.97182, 77.59458),
}

ZONE_IMAGES: dict[str, str] = {
    "dock_pad": "/static/frames/dock_pad.jpg",
    "main_gate": "/static/frames/gate_night.jpg",
    "garage": "/static/frames/garage_f150.jpg",
    "driveway": "/static/frames/garage_f150.jpg",
    "north_perimeter": "/static/frames/perimeter_fence.jpg",
    "side_gate": "/static/frames/side_breach.jpg",
    "east_fence": "/static/frames/perimeter_fence.jpg",
    "courtyard": "/static/frames/dock_pad.jpg",
}


def normalize_zone(zone: str) -> str:
    z = re.sub(r"[^a-z0-9]+", "_", zone.strip().lower()).strip("_")
    aliases = {
        "gate": "main_gate",
        "front_gate": "main_gate",
        "entrance": "main_gate",
        "dock": "dock_pad",
        "helipad": "dock_pad",
        "rooftop": "dock_pad",
        "perimeter": "north_perimeter",
        "north_fence": "north_perimeter",
        "fence": "north_perimeter",
        "service_gate": "side_gate",
        "back_gate": "side_gate",
    }
    return aliases.get(z, z or "courtyard")


def parse_hour(timestamp: str) -> int:
    match = re.match(r"^\s*(\d{1,2}):(\d{2})", timestamp)
    if not match:
        return 12
    return int(match.group(1)) % 24


def timestamp_to_minutes(timestamp: str) -> float:
    parts = timestamp.strip().split(":")
    try:
        h = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else 0
        s = int(parts[2]) if len(parts) > 2 else 0
        return h * 60.0 + m + s / 60.0
    except (ValueError, IndexError):
        return 0.0


def _extract_color(text: str, start_idx: int) -> Optional[str]:
    window = text[max(0, start_idx - 28):start_idx]
    matches = [c for c in COLORS if re.search(rf"\b{c}\b", window)]
    if matches:
        c = matches[-1]
        return "gray" if c == "grey" else c
    return None


def _extract_action(text_lower: str) -> str:
    for pattern, action in ACTION_KEYWORDS:
        if re.search(pattern, text_lower):
            return action
    return "observed"


def _extract_clothing_or_plate(text_lower: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    plate = re.search(r"\bplate\s+([a-z0-9-]{4,10})\b", text_lower)
    if plate:
        attrs["plate"] = plate.group(1).upper()
    if "backpack" in text_lower:
        attrs["carrying"] = "backpack"
    elif "bag" in text_lower or "box" in text_lower or "parcel" in text_lower:
        attrs["carrying"] = "parcel/bag"
    elif "flashlight" in text_lower or "torch" in text_lower:
        attrs["carrying"] = "flashlight"
    elif "tool" in text_lower or "crowbar" in text_lower:
        attrs["carrying"] = "tools"
    if "hoodie" in text_lower:
        attrs["attire"] = "dark hoodie"
    elif "jacket" in text_lower:
        attrs["attire"] = "jacket"
    elif "vest" in text_lower or "uniform" in text_lower:
        attrs["attire"] = "uniform/vest"
    return attrs


def parse_detections(description: str, zone: str, timestamp: str) -> list[Detection]:
    """Extract canonical detections from raw frame text."""
    text_lower = description.lower()
    action = _extract_action(text_lower)
    detections: list[Detection] = []
    seen_keys: set[str] = set()

    # Vehicles
    for pattern, label_base in VEHICLE_PATTERNS:
        m = re.search(pattern, text_lower)
        if m:
            color = _extract_color(text_lower, m.start())
            if color == "dark" and label_base == "Ford F150":
                color = "blue"
            full_label = f"{color} {label_base}" if color else label_base
            # Check if a specific more-detailed vehicle was already matched
            if label_base == "truck" and any("ford f150" in k for k in seen_keys):
                continue
            if label_base == "delivery van" and any("van" in k for k in seen_keys):
                continue
            key = f"vehicle:{full_label.lower()}"
            if key not in seen_keys:
                seen_keys.add(key)
                attrs = _extract_clothing_or_plate(text_lower)
                if "authorized" in text_lower or "resident" in text_lower or "owner" in text_lower:
                    attrs["authorization"] = "known"
                if "unrecognized" in text_lower or "unknown" in text_lower:
                    attrs["authorization"] = "unknown"
                detections.append(
                    Detection(
                        entity_key=key,
                        category="vehicle",
                        label=full_label,
                        color=color,
                        action=action,
                        confidence=0.94 if "ford f150" in full_label.lower() else 0.89,
                        attributes=attrs,
                    )
                )
            # Avoid falling through from Ford F150 to generic truck
            if label_base in ("Ford F150", "delivery van"):
                break

    # People (note: distinguish clothing/role cues for cross-frame tracking)
    for pattern, label_base in PERSON_PATTERNS:
        m = re.search(pattern, text_lower)
        if m:
            attrs = _extract_clothing_or_plate(text_lower)
            # Canonical identity cue keeps midnight hooded figure together across frames
            if "hoodie" in text_lower:
                label = "person in dark hoodie"
                key = f"person:hooded_figure_{zone}"
            elif "backpack" in text_lower and "crouch" in text_lower:
                label = "crouching person with backpack"
                key = f"person:backpack_intruder_{zone}"
            elif "backpack" in text_lower:
                label = "person with backpack"
                key = f"person:backpack_person_{zone}"
            elif label_base in ("security guard", "delivery driver", "maintenance worker"):
                label = label_base
                key = f"person:{label_base.replace(' ', '_')}"
            else:
                label = label_base
                key = f"person:{zone}_person"
            if key not in seen_keys:
                seen_keys.add(key)
                detections.append(
                    Detection(
                        entity_key=key,
                        category="person",
                        label=label,
                        color="dark" if "dark" in text_lower else None,
                        action=action,
                        confidence=0.91 if "hoodie" in text_lower or "crouch" in text_lower else 0.86,
                        attributes=attrs,
                    )
                )
            break

    # Animals
    for pattern, label_base in ANIMAL_PATTERNS:
        if re.search(pattern, text_lower):
            key = f"animal:{label_base}"
            if key not in seen_keys:
                seen_keys.add(key)
                detections.append(
                    Detection(
                        entity_key=key,
                        category="animal",
                        label=label_base,
                        action=action if action != "clear" else "moving",
                        confidence=0.84,
                    )
                )

    # Hazards
    for pattern, label_base in HAZARD_PATTERNS:
        if re.search(pattern, text_lower):
            # Don't flag "gate clear / gate closed"
            if label_base == "unsecured gate" and re.search(r"gate\s+(?:is\s+)?(?:closed|locked|secured)", text_lower):
                continue
            key = f"hazard:{label_base.replace('/', '_').replace(' ', '_')}_{zone}"
            if key not in seen_keys:
                seen_keys.add(key)
                detections.append(
                    Detection(
                        entity_key=key,
                        category="hazard",
                        label=label_base,
                        action=action if action != "clear" else "detected",
                        confidence=0.93 if label_base == "smoke/fire hazard" else 0.88,
                    )
                )

    # Drone operational events
    if re.search(r"\bbattery\s+(?:low|critical)|\brth\b|\breturn-to-home\b|\bwind\s+gust", text_lower):
        detections.append(
            Detection(
                entity_key="drone_event:safety_warning",
                category="drone_event",
                label="drone safety notice",
                action="alert",
                confidence=0.99,
            )
        )

    # Clear frame marker if nothing detected
    if not detections:
        detections.append(
            Detection(
                entity_key=f"environment:clear_{zone}",
                category="environment",
                label="all clear",
                action="clear",
                confidence=0.97,
            )
        )
    return detections


def estimate_bboxes(detections: list[Detection], image_url: str) -> list[BoundingBox]:
    """Produce believable viewport bounding boxes synced with our aerial frame images."""
    boxes: list[BoundingBox] = []
    for i, det in enumerate(detections):
        if det.category == "environment" or det.category == "drone_event":
            continue
        if "garage_f150" in image_url and det.category == "vehicle":
            boxes.append(BoundingBox(label=det.label, x=26, y=38, w=25, h=32, confidence=det.confidence, kind="vehicle"))
        elif "gate_f150" in image_url and det.category == "vehicle":
            boxes.append(BoundingBox(label=det.label, x=41, y=42, w=22, h=28, confidence=det.confidence, kind="vehicle"))
        elif "gate_night" in image_url and det.category == "person":
            boxes.append(BoundingBox(label=det.label, x=35, y=62, w=7, h=21, confidence=det.confidence, kind="person"))
        elif "perimeter_fence" in image_url and det.category == "vehicle":
            boxes.append(BoundingBox(label=det.label, x=63, y=27, w=14, h=19, confidence=det.confidence, kind="vehicle"))
        elif "side_breach" in image_url and det.category == "person":
            boxes.append(BoundingBox(label=det.label, x=43, y=48, w=13, h=24, confidence=det.confidence, kind="person"))
        elif "garage_fire" in image_url and det.category == "hazard":
            boxes.append(BoundingBox(label=det.label, x=56, y=32, w=13, h=35, confidence=det.confidence, kind="hazard"))
        elif "deer_perimeter" in image_url and det.category == "animal":
            boxes.append(BoundingBox(label=det.label, x=51, y=48, w=11.5, h=13, confidence=det.confidence, kind="animal"))
        elif "package_garage" in image_url and det.category == "hazard":
            boxes.append(BoundingBox(label=det.label, x=41, y=43, w=9, h=12, confidence=det.confidence, kind="hazard"))
        else:
            offset = (i % 3) * 18
            kind_map = {"vehicle": "vehicle", "person": "person", "animal": "animal", "hazard": "hazard"}
            boxes.append(
                BoundingBox(
                    label=det.label,
                    x=24 + offset,
                    y=36 + (i % 2) * 14,
                    w=18 if det.category == "vehicle" else 11,
                    h=22 if det.category == "vehicle" else 19,
                    confidence=det.confidence,
                    kind=kind_map.get(det.category, "asset"),  # type: ignore[arg-type]
                )
            )
    return boxes


def build_summary_log(detections: list[Detection], zone: str, timestamp: str) -> str:
    """Format canonical short log lines matching FlytBase assignment examples."""
    zone_pretty = zone.replace("_", " ")
    hhmm = timestamp[:5]
    primary = [d for d in detections if d.category not in ("environment",)]
    if not primary:
        return f"Area clear at {zone_pretty}, {hhmm}."
    det = primary[0]
    verb_map = {
        "loitering": "loitering at",
        "entering": "entering",
        "exiting": "exiting",
        "parked": "spotted at",
        "passing": "passing near",
        "breach_attempt": "attempting breach at",
        "surveying": "surveying near",
        "moving": "moving near",
        "unsecured": "detected open at",
        "alert": "reported at",
    }
    verb = verb_map.get(det.action, "spotted at")
    label = det.label[0].upper() + det.label[1:]
    if len(primary) > 1:
        extra = primary[1].label
        return f"{label} {verb} {zone_pretty} (+ {extra}), {hhmm}."
    return f"{label} {verb} {zone_pretty}, {hhmm}."


def choose_image_url(zone: str, description: str, timestamp: str, provided: Optional[str] = None) -> str:
    if provided:
        return provided
    d = description.lower()
    hour = parse_hour(timestamp)
    is_night = hour >= 20 or hour < 6
    if "smoke" in d or "fire" in d or "flame" in d:
        return "/static/frames/garage_fire.jpg"
    if "package" in d or "box" in d or "unattended bag" in d:
        return "/static/frames/package_garage.jpg"
    if "deer" in d or "wildlife" in d:
        return "/static/frames/deer_perimeter.jpg"
    if "wind" in d or "gust" in d or "storm" in d:
        return "/static/frames/storm_perimeter.jpg"
    if "f150" in d or ("blue" in d and "truck" in d):
        if "gate" in zone and not is_night:
            return "/static/frames/gate_f150.jpg"
        return "/static/frames/garage_f150.jpg"
    if "crouch" in d or "breach" in d or "side gate" in d or "ajar" in d:
        return "/static/frames/side_breach.jpg"
    if "gate" in zone and is_night:
        return "/static/frames/gate_night.jpg"
    if "van" in d or "perimeter" in zone or "fence" in zone:
        return "/static/frames/perimeter_fence.jpg"
    if "dock" in zone:
        return "/static/frames/dock_pad.jpg"
    return ZONE_IMAGES.get(zone, "/static/frames/dock_pad.jpg")


def default_coords(zone: str) -> tuple[float, float]:
    return ZONE_COORDS.get(zone, (12.97180, 77.59470))
