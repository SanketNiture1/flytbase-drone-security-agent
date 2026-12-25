"""Pydantic schemas for telemetry, video frames, detections, alerts, rules, and Q&A."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Severity = Literal["info", "low", "medium", "high", "critical"]
ZoneName = str
DockStatus = Literal["docked", "launching", "airborne", "returning", "charging", "warning"]


class Telemetry(BaseModel):
    timestamp: str = Field(..., description="Simulated HH:MM:SS clock time")
    iso_time: str = Field(..., description="ISO-8601 timestamp for ordering and range queries")
    zone: ZoneName = Field(..., description="Property zone name (e.g., main_gate, garage)")
    latitude: float
    longitude: float
    altitude_m: float = Field(..., ge=0.0, le=120.0)
    heading_deg: float = Field(default=0.0, ge=0.0, lt=360.0)
    speed_mps: float = Field(default=0.0, ge=0.0)
    battery_pct: float = Field(..., ge=0.0, le=100.0)
    wind_mps: float = Field(default=2.1, ge=0.0)
    signal_dbm: int = Field(default=-58)
    dock_status: DockStatus = "airborne"
    thermal_mode: bool = False


class BoundingBox(BaseModel):
    label: str
    x: float = Field(..., ge=0.0, le=100.0, description="Left %")
    y: float = Field(..., ge=0.0, le=100.0, description="Top %")
    w: float = Field(..., ge=0.0, le=100.0, description="Width %")
    h: float = Field(..., ge=0.0, le=100.0, description="Height %")
    confidence: float = Field(..., ge=0.0, le=1.0)
    kind: Literal["vehicle", "person", "animal", "hazard", "asset"] = "asset"


class Detection(BaseModel):
    entity_key: str = Field(..., description="Canonical dedup key, e.g. 'vehicle:blue ford f150'")
    category: Literal["vehicle", "person", "animal", "hazard", "drone_event", "environment"]
    label: str = Field(..., description="Human-readable label, e.g. 'blue Ford F150'")
    color: Optional[str] = None
    action: str = "observed"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    attributes: dict[str, Any] = Field(default_factory=dict)


class FrameInput(BaseModel):
    frame_id: Optional[str] = None
    timestamp: str = Field(..., description="HH:MM or HH:MM:SS")
    date: str = Field(default="2026-12-24")
    zone: str = Field(..., description="Zone label, e.g. main_gate, garage, north_perimeter")
    description: str = Field(..., min_length=3, description="Raw frame caption or simulated video frame description")
    image_url: Optional[str] = None
    altitude_m: Optional[float] = 18.0
    battery_pct: Optional[float] = 84.0
    speed_mps: Optional[float] = 3.2
    wind_mps: Optional[float] = 2.4
    dock_status: Optional[DockStatus] = "airborne"
    thermal_mode: Optional[bool] = False
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    bboxes: Optional[list[BoundingBox]] = None
    source: str = "live_injection"


class IndexedFrame(BaseModel):
    frame_id: str
    seq: int
    description: str
    summary_log: str
    telemetry: Telemetry
    image_url: str
    detections: list[Detection]
    bboxes: list[BoundingBox]
    tags: list[str]
    risk_score: int = Field(..., ge=0, le=100)
    source: str
    ingested_at: str
    episode_notes: list[str] = Field(default_factory=list)


class Alert(BaseModel):
    alert_id: str
    rule_id: str
    rule_name: str
    severity: Severity
    title: str
    message: str
    recommendation: str
    zone: str
    timestamp: str
    iso_time: str
    evidence_frame_ids: list[str]
    entity_key: Optional[str] = None
    confidence: float = 0.9
    mode: Literal["stateful", "stateless"] = "stateful"
    status: Literal["open", "acknowledged", "resolved"] = "open"
    metadata: dict[str, Any] = Field(default_factory=dict)


class RuleConfig(BaseModel):
    rule_id: str
    name: str
    description: str
    enabled: bool = True
    severity: Severity = "high"
    params: dict[str, Any] = Field(default_factory=dict)


class RuleUpdateRequest(BaseModel):
    enabled: Optional[bool] = None
    severity: Optional[Severity] = None
    params: Optional[dict[str, Any]] = None


class AlertStatusUpdate(BaseModel):
    status: Literal["open", "acknowledged", "resolved"]


class ChatQuestion(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


class ChatAnswer(BaseModel):
    question: str
    answer: str
    confidence: float
    reasoning_steps: list[str]
    evidence_frame_ids: list[str]
    evidence_frames: list[dict[str, Any]]
    engine: str


class EntityMemory(BaseModel):
    entity_key: str
    category: str
    label: str
    sighting_count: int
    visit_episodes: int
    first_seen: str
    last_seen: str
    zones_visited: list[str]
    max_dwell_minutes: float
    frame_ids: list[str]
    risk_level: Severity
    notes: str
