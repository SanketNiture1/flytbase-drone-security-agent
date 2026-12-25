"""Pure-Python (Pillow) aerial frame analyzer and HUD annotator.

Computes real visual telemetry metrics from video frames on disk and renders
annotated JPEG frames with bounding boxes, drone reticle, telemetry HUD bar,
timestamp, and risk badge — zero external C++ computer vision dependencies.
"""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageStat

from app.models import IndexedFrame

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

_KIND_COLORS: dict[str, tuple[int, int, int]] = {
    "person": (239, 68, 68),
    "vehicle": (77, 157, 246),
    "hazard": (245, 158, 11),
    "animal": (16, 185, 129),
    "asset": (148, 163, 184),
}


@lru_cache(maxsize=8)
def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def resolve_frame_image_path(image_url: str) -> Path | None:
    """Resolve a `/static/...` image URL safely inside the local static directory."""
    if not image_url or not image_url.startswith("/static/"):
        return None
    rel = image_url.removeprefix("/static/")
    candidate = (STATIC_DIR / rel).resolve()
    try:
        candidate.relative_to(STATIC_DIR.resolve())
    except ValueError:
        return None
    return candidate if candidate.exists() and candidate.is_file() else None


def _generate_synthetic_frame(frame: IndexedFrame, width: int = 960, height: int = 540) -> Image.Image:
    """Create a dark aerospace radar-grid canvas when a frame lacks a backing image."""
    img = Image.new("RGB", (width, height), (13, 18, 28))
    draw = ImageDraw.Draw(img)
    grid = (28, 39, 58)
    for x in range(0, width, 48):
        draw.line([(x, 0), (x, height)], fill=grid, width=1)
    for y in range(0, height, 48):
        draw.line([(0, y), (width, y)], fill=grid, width=1)
    cx, cy = width // 2, height // 2
    for radius in (70, 140, 210):
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=(38, 60, 90), width=1)
    font = _load_font(16, bold=True)
    draw.text((cx - 120, cy - 10), f"ZONE: {frame.telemetry.zone.upper()}", fill=(125, 165, 220), font=font)
    return img


def load_frame_image(frame: IndexedFrame) -> Image.Image:
    path = resolve_frame_image_path(frame.image_url)
    if path is not None:
        with Image.open(path) as img:
            return img.convert("RGB")
    return _generate_synthetic_frame(frame)


def analyze_frame_metrics(frame: IndexedFrame) -> dict[str, Any]:
    """Extract real pixel-level visual metrics from a frame image."""
    img = load_frame_image(frame)
    width, height = img.size
    rgb_stat = ImageStat.Stat(img)
    r_mean, g_mean, b_mean = (round(v, 1) for v in rgb_stat.mean)
    gray = img.convert("L")
    gray_stat = ImageStat.Stat(gray)
    mean_luma = round(float(gray_stat.mean[0]), 2)
    contrast_std = round(float(gray_stat.stddev[0]), 2)

    low_light = mean_luma < 85.0
    recommended_mode = "thermal_ir" if (low_light or frame.telemetry.thermal_mode) else "electro_optical"

    return {
        "frame_id": frame.frame_id,
        "width": width,
        "height": height,
        "aspect_ratio": round(width / max(height, 1), 3),
        "mean_luminance": mean_luma,
        "contrast_stddev": contrast_std,
        "dominant_rgb": [r_mean, g_mean, b_mean],
        "low_light_detected": low_light,
        "recommended_sensor": recommended_mode,
        "bbox_count": len(frame.bboxes),
        "image_source": "file" if resolve_frame_image_path(frame.image_url) else "synthetic_radar",
    }


def _risk_color(score: int) -> tuple[int, int, int]:
    if score >= 85:
        return (239, 68, 68)
    if score >= 65:
        return (245, 158, 11)
    if score >= 40:
        return (77, 157, 246)
    return (16, 185, 129)


def render_annotated_frame_jpeg(frame: IndexedFrame, quality: int = 86) -> bytes:
    """Render a frame with Python/Pillow HUD overlay, reticle, and detection boxes."""
    base = load_frame_image(frame).convert("RGBA")
    w, h = base.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    font_sm = _load_font(max(12, w // 76), bold=False)
    font_md = _load_font(max(13, w // 68), bold=True)

    # Subtle top & bottom HUD gradient bars
    bar_h = max(46, h // 11)
    draw.rectangle([0, 0, w, bar_h], fill=(9, 13, 21, 185))
    draw.rectangle([0, h - bar_h - 14, w, h], fill=(9, 13, 21, 200))

    # Center crosshair reticle
    cx, cy = w // 2, h // 2
    arm = max(14, w // 60)
    ret_color = (148, 163, 184, 145)
    draw.line([(cx - arm, cy), (cx - 5, cy)], fill=ret_color, width=1)
    draw.line([(cx + 5, cy), (cx + arm, cy)], fill=ret_color, width=1)
    draw.line([(cx, cy - arm), (cx, cy - 5)], fill=ret_color, width=1)
    draw.line([(cx, cy + 5), (cx, cy + arm)], fill=ret_color, width=1)

    # Draw bounding boxes
    for box in frame.bboxes:
        x1 = int(box.x / 100.0 * w)
        y1 = int(box.y / 100.0 * h)
        x2 = int(min(100.0, box.x + box.w) / 100.0 * w)
        y2 = int(min(100.0, box.y + box.h) / 100.0 * h)
        rgb = _KIND_COLORS.get(box.kind, (148, 163, 184))
        draw.rectangle([x1, y1, x2, y2], fill=(*rgb, 32))
        draw.rectangle([x1, y1, x2, y2], outline=(*rgb, 240), width=max(2, w // 420))

        label_text = f"{box.label} {int(round(box.confidence * 100))}%"
        bbox_text = draw.textbbox((0, 0), label_text, font=font_md)
        tw, th = bbox_text[2] - bbox_text[0], bbox_text[3] - bbox_text[1]
        ly = max(bar_h + 2, y1 - th - 10)
        draw.rounded_rectangle([x1, ly, x1 + tw + 14, ly + th + 8], radius=4, fill=(*rgb, 230))
        draw.text((x1 + 7, ly + 4), label_text, fill=(255, 255, 255, 255), font=font_md)

    # Top HUD line
    sensor = "THERMAL / IR" if frame.telemetry.thermal_mode else "EO DAYLIGHT"
    zone_txt = frame.telemetry.zone.replace("_", " ").upper()
    top_left = f"{frame.frame_id}  |  {sensor}  |  {zone_txt}"
    draw.text((18, (bar_h - 16) // 2), top_left, fill=(226, 232, 240, 255), font=font_md)

    risk_rgb = _risk_color(frame.risk_score)
    risk_txt = f"{frame.telemetry.timestamp}  •  RISK {frame.risk_score}"
    rt = draw.textbbox((0, 0), risk_txt, font=font_md)
    rw, rh = rt[2] - rt[0], rt[3] - rt[1]
    rx1 = w - rw - 32
    ry1 = (bar_h - rh) // 2 - 4
    draw.rounded_rectangle([rx1, ry1, w - 16, ry1 + rh + 8], radius=5, fill=(*risk_rgb, 235))
    draw.text((rx1 + 8, ry1 + 4), risk_txt, fill=(255, 255, 255, 255), font=font_md)

    # Bottom HUD: summary log + live telemetry
    summary_clip = frame.summary_log[:110] + ("..." if len(frame.summary_log) > 110 else "")
    draw.text((18, h - bar_h - 4), summary_clip, fill=(241, 245, 249, 255), font=font_md)
    tel_line = (
        f"ALT {frame.telemetry.altitude_m:.1f}m   "
        f"BAT {frame.telemetry.battery_pct:.0f}%   "
        f"WIND {frame.telemetry.wind_mps:.1f}m/s   "
        f"SPD {frame.telemetry.speed_mps:.1f}m/s   "
        f"GPS {frame.telemetry.latitude:.5f},{frame.telemetry.longitude:.5f}   "
        f"DOCK {frame.telemetry.dock_status.upper()}"
    )
    draw.text((18, h - 26), tel_line, fill=(148, 163, 184, 255), font=font_sm)

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    buf = io.BytesIO()
    composed.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()
