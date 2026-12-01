"""Pre-session 3-5s camera-vs-screen gaze calibration and Lapis 1 eye-contact metrics."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

_CALIBRATION_CHANNELS = (
    "yaw_deg",
    "pitch_deg",
    "gaze_iris_h",
    "gaze_iris_v",
    "bs_eyeLookDown_avg",
)


def _valid_channel_median(frame_df: pd.DataFrame, col: str) -> float | None:
    """Return finite median for a visual channel across detected frames."""
    if frame_df.empty or col not in frame_df.columns:
        return None
    if "face_detected" in frame_df.columns:
        sub = frame_df[frame_df["face_detected"] == 1][col]
    else:
        sub = frame_df[col]
    vals = sub.to_numpy(dtype=np.float64)
    finite = vals[np.isfinite(vals)]
    if finite.size == 0:
        return None
    return float(np.median(finite))


def build_default_calibration_profile(
    yaw_margin_deg: float = 12.0,
    pitch_margin_deg: float = 10.0,
    iris_h_margin: float = 0.10,
    iris_v_margin: float = 0.08,
    look_down_margin: float = 0.22,
) -> dict[str, Any]:
    """Return conservative webcam-vs-screen bounds when calibration clips are absent."""
    return {
        "calibration_valid": False,
        "camera_anchor": {
            "yaw_deg": 0.0,
            "pitch_deg": 0.0,
            "gaze_iris_h": 0.0,
            "gaze_iris_v": 0.0,
            "bs_eyeLookDown_avg": 0.15,
        },
        "screen_anchor": {
            "yaw_deg": 0.0,
            "pitch_deg": 8.0,
            "gaze_iris_h": 0.0,
            "gaze_iris_v": 0.04,
            "bs_eyeLookDown_avg": 0.30,
        },
        "bounds": {
            "yaw_deg": [-float(yaw_margin_deg), float(yaw_margin_deg)],
            "pitch_deg": [-float(pitch_margin_deg), 8.0 + float(pitch_margin_deg)],
            "down_pitch_is_positive": True,
            "gaze_iris_h": [-float(iris_h_margin), float(iris_h_margin)],
            "gaze_iris_v": [-float(iris_v_margin), 0.04 + float(iris_v_margin)],
            "bs_eyeLookDown_max": 0.30 + float(look_down_margin),
        },
    }


def fit_camera_screen_calibration(
    camera_frames_df: pd.DataFrame,
    screen_frames_df: pd.DataFrame | None = None,
    yaw_margin_deg: float = 12.0,
    pitch_margin_deg: float = 8.0,
    iris_h_margin: float = 0.09,
    iris_v_margin: float = 0.07,
    look_down_margin: float = 0.20,
    min_detected_frames: int = 3,
) -> dict[str, Any]:
    """Fit per-user camera-to-screen eye-contact corridor from 3-5s calibration prompts."""
    if screen_frames_df is None or screen_frames_df.empty:
        screen_frames_df = camera_frames_df

    def _detected_count(df: pd.DataFrame) -> int:
        if df.empty:
            return 0
        if "face_detected" in df.columns:
            return int((df["face_detected"] == 1).sum())
        return int(len(df))

    if _detected_count(camera_frames_df) < min_detected_frames:
        return build_default_calibration_profile(
            yaw_margin_deg=yaw_margin_deg,
            pitch_margin_deg=pitch_margin_deg,
            iris_h_margin=iris_h_margin,
            iris_v_margin=iris_v_margin,
            look_down_margin=look_down_margin,
        )

    cam_anchor: dict[str, float] = {}
    scr_anchor: dict[str, float] = {}
    for ch in _CALIBRATION_CHANNELS:
        cam_val = _valid_channel_median(camera_frames_df, ch)
        scr_val = _valid_channel_median(screen_frames_df, ch)
        if cam_val is None and scr_val is None:
            continue
        cam_anchor[ch] = cam_val if cam_val is not None else float(scr_val)
        scr_anchor[ch] = scr_val if scr_val is not None else float(cam_val)

    def _span(ch: str, margin: float, default_center: float = 0.0) -> list[float]:
        c = cam_anchor.get(ch, default_center)
        s = scr_anchor.get(ch, default_center)
        return [float(min(c, s) - margin), float(max(c, s) + margin)]

    down_cam = cam_anchor.get("bs_eyeLookDown_avg", 0.15)
    down_scr = scr_anchor.get("bs_eyeLookDown_avg", down_cam)
    down_max = float(max(down_cam, down_scr) + look_down_margin)
    down_pitch_is_positive = bool(scr_anchor.get("pitch_deg", 0.0) >= cam_anchor.get("pitch_deg", 0.0))

    return {
        "calibration_valid": True,
        "camera_anchor": cam_anchor,
        "screen_anchor": scr_anchor,
        "bounds": {
            "yaw_deg": _span("yaw_deg", yaw_margin_deg),
            "pitch_deg": _span("pitch_deg", pitch_margin_deg),
            "down_pitch_is_positive": down_pitch_is_positive,
            "gaze_iris_h": _span("gaze_iris_h", iris_h_margin),
            "gaze_iris_v": _span("gaze_iris_v", iris_v_margin),
            "bs_eyeLookDown_max": down_max,
        },
    }


def _collect_segments(
    timestamps: np.ndarray,
    flags: np.ndarray,
    reasons: Sequence[str],
    min_segment_sec: float,
    default_step_sec: float = 0.1,
) -> list[dict[str, Any]]:
    """Group contiguous boolean flags >= `min_segment_sec` into timestamped events."""
    segments: list[dict[str, Any]] = []
    n = len(timestamps)
    idx = 0
    while idx < n:
        if not flags[idx]:
            idx += 1
            continue
        start_idx = idx
        while idx + 1 < n and flags[idx + 1]:
            idx += 1
        end_idx = idx
        start_s = float(timestamps[start_idx])
        if end_idx + 1 < n:
            end_s = float(timestamps[end_idx + 1])
        else:
            step = (
                float(timestamps[end_idx] - timestamps[end_idx - 1])
                if end_idx > 0
                else default_step_sec
            )
            end_s = float(timestamps[end_idx] + max(0.05, step))
        dur = max(0.0, end_s - start_s)
        if dur >= min_segment_sec:
            sub_reasons = reasons[start_idx : end_idx + 1]
            reason = max(set(sub_reasons), key=sub_reasons.count)
            segments.append(
                {
                    "start_sec": round(start_s, 2),
                    "end_sec": round(end_s, 2),
                    "duration_sec": round(dur, 2),
                    "reason": reason,
                }
            )
        idx += 1
    return segments


def evaluate_calibrated_eye_contact(
    frame_df: pd.DataFrame,
    calibration_profile: dict[str, Any] | None = None,
    min_offscreen_sec: float = 1.0,
) -> dict[str, Any]:
    """Score screen-calibrated eye contact and detect timestamped off-screen segments."""
    if calibration_profile is None:
        calibration_profile = build_default_calibration_profile()

    if frame_df.empty:
        return {
            "calibrated_eye_contact_ratio": 0.0,
            "look_down_ratio": 0.0,
            "off_screen_count": 0.0,
            "off_screen_per_min": 0.0,
            "off_screen_segments": [],
            "calibration_valid": bool(calibration_profile.get("calibration_valid", False)),
        }

    ordered = frame_df.sort_values("timestamp_sec")
    if "face_detected" in ordered.columns:
        valid = ordered[ordered["face_detected"] == 1].reset_index(drop=True)
    else:
        valid = ordered.reset_index(drop=True)

    if valid.empty:
        return {
            "calibrated_eye_contact_ratio": 0.0,
            "look_down_ratio": 0.0,
            "off_screen_count": 0.0,
            "off_screen_per_min": 0.0,
            "off_screen_segments": [],
            "calibration_valid": bool(calibration_profile.get("calibration_valid", False)),
        }

    bounds = calibration_profile["bounds"]
    yaw_lo, yaw_hi = bounds["yaw_deg"]
    pitch_lo, pitch_hi = bounds["pitch_deg"]
    down_pitch_pos = bool(bounds.get("down_pitch_is_positive", True))
    ih_lo, ih_hi = bounds["gaze_iris_h"]
    iv_lo, iv_hi = bounds["gaze_iris_v"]
    down_max = float(bounds["bs_eyeLookDown_max"])

    n_valid = len(valid)
    on_target = np.ones(n_valid, dtype=bool)
    looking_down = np.zeros(n_valid, dtype=bool)
    reasons: list[str] = ["on_target"] * n_valid

    for i in range(n_valid):
        row = valid.iloc[i]
        yaw = row.get("yaw_deg", np.nan)
        pitch = row.get("pitch_deg", np.nan)
        iris_h = row.get("gaze_iris_h", np.nan)
        iris_v = row.get("gaze_iris_v", np.nan)
        bs_down = row.get("bs_eyeLookDown_avg", np.nan)

        is_down = False
        is_away = False

        if np.isfinite(pitch):
            if pitch > pitch_hi:
                if down_pitch_pos:
                    is_down = True
                else:
                    is_away = True
            elif pitch < pitch_lo:
                if not down_pitch_pos:
                    is_down = True
                else:
                    is_away = True

        if np.isfinite(yaw) and (yaw < yaw_lo or yaw > yaw_hi):
            is_away = True

        if np.isfinite(iris_v) and iris_v > iv_hi:
            is_down = True
        elif np.isfinite(iris_v) and iris_v < iv_lo:
            is_away = True

        if np.isfinite(iris_h) and (iris_h < ih_lo or iris_h > ih_hi):
            is_away = True

        if np.isfinite(bs_down) and bs_down > down_max:
            is_down = True

        if is_down or is_away:
            on_target[i] = False
            looking_down[i] = is_down
            reasons[i] = "looking_down" if is_down else "looking_away"

    timestamps = valid["timestamp_sec"].to_numpy(dtype=np.float64)
    segments = _collect_segments(
        timestamps=timestamps,
        flags=~on_target,
        reasons=reasons,
        min_segment_sec=min_offscreen_sec,
    )

    total_span_min = (
        max(1e-6, (float(ordered["timestamp_sec"].iloc[-1]) - float(ordered["timestamp_sec"].iloc[0])) / 60.0)
        if len(ordered) >= 2
        else 1.0 / 60.0
    )

    return {
        "calibrated_eye_contact_ratio": float(np.mean(on_target)),
        "look_down_ratio": float(np.mean(looking_down)),
        "off_screen_count": float(len(segments)),
        "off_screen_per_min": float(len(segments) / total_span_min),
        "off_screen_segments": segments,
        "calibration_valid": bool(calibration_profile.get("calibration_valid", False)),
    }
