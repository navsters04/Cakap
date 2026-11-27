"""Clip-level aggregation, temporal-thirds dynamics, and aligned sliding windows."""

from __future__ import annotations

from typing import Any, Iterator, Sequence

import numpy as np
import pandas as pd


def aggregate_visual_frames(frame_df: pd.DataFrame) -> dict[str, float]:
    """Aggregate frame-level pose and blendshapes into clip-level summary statistics."""
    if frame_df.empty:
        return {
            "total_frames": 0.0,
            "detected_frames": 0.0,
            "face_detected_ratio": 0.0,
            "head_jitter_rms": float("nan"),
        }

    total_frames = float(len(frame_df))
    valid = frame_df[frame_df["face_detected"] == 1].sort_values("timestamp_sec")
    detected_frames = float(len(valid))
    face_detected_ratio = detected_frames / total_frames if total_frames > 0 else 0.0

    excluded = {"timestamp_sec", "face_detected"}
    feature_cols = [c for c in frame_df.columns if c not in excluded]

    summary: dict[str, float] = {
        "total_frames": total_frames,
        "detected_frames": detected_frames,
        "face_detected_ratio": float(face_detected_ratio),
    }

    if valid.empty:
        summary["head_jitter_rms"] = float("nan")
        for col in feature_cols:
            for stat in ("mean", "std", "min", "max", "iqr", "vel_mean"):
                summary[f"vis_{col}_{stat}"] = float("nan")
        return summary

    timestamps = valid["timestamp_sec"].to_numpy(dtype=np.float64)
    dt = np.diff(timestamps)
    dt = np.clip(dt, a_min=1e-3, a_max=None)

    for col in feature_cols:
        vals = valid[col].to_numpy(dtype=np.float64)
        finite_vals = vals[np.isfinite(vals)]
        if finite_vals.size == 0:
            for stat in ("mean", "std", "min", "max", "iqr", "vel_mean"):
                summary[f"vis_{col}_{stat}"] = float("nan")
            continue

        summary[f"vis_{col}_mean"] = float(np.mean(finite_vals))
        summary[f"vis_{col}_std"] = float(np.std(finite_vals))
        summary[f"vis_{col}_min"] = float(np.min(finite_vals))
        summary[f"vis_{col}_max"] = float(np.max(finite_vals))
        summary[f"vis_{col}_iqr"] = float(
            np.percentile(finite_vals, 90) - np.percentile(finite_vals, 10)
        )

        if len(vals) >= 2:
            diffs = np.abs(np.diff(vals)) / dt
            finite_diffs = diffs[np.isfinite(diffs)]
            summary[f"vis_{col}_vel_mean"] = (
                float(np.mean(finite_diffs)) if finite_diffs.size > 0 else 0.0
            )
        else:
            summary[f"vis_{col}_vel_mean"] = 0.0

    pose_cols = ["yaw_deg", "pitch_deg", "roll_deg"]
    if all(col in valid.columns for col in pose_cols) and len(valid) >= 2:
        pose_arr = valid[pose_cols].to_numpy(dtype=np.float64)
        ang_vel = np.linalg.norm(np.diff(pose_arr, axis=0), axis=1) / dt
        finite_ang_vel = ang_vel[np.isfinite(ang_vel)]
        summary["head_jitter_rms"] = (
            float(np.sqrt(np.mean(np.square(finite_ang_vel))))
            if finite_ang_vel.size > 0
            else 0.0
        )
    else:
        summary["head_jitter_rms"] = 0.0 if len(valid) == 1 else float("nan")

    return summary


def compute_temporal_thirds_deltas(
    frame_df: pd.DataFrame,
    cols: Sequence[str] | None = None,
) -> dict[str, float]:
    """Compute `last_third_mean - first_third_mean` across valid detected frames."""
    valid = frame_df[frame_df["face_detected"] == 1].sort_values("timestamp_sec")
    if len(valid) < 6:
        return {}

    t_min = float(valid["timestamp_sec"].iloc[0])
    t_max = float(valid["timestamp_sec"].iloc[-1])
    span = t_max - t_min
    if span <= 0.0:
        return {}

    first_third = valid[valid["timestamp_sec"] <= t_min + span / 3.0]
    last_third = valid[valid["timestamp_sec"] >= t_max - span / 3.0]
    if first_third.empty or last_third.empty:
        return {}

    target_cols = list(cols) if cols is not None else [
        c for c in valid.columns if c not in {"timestamp_sec", "face_detected"}
    ]
    deltas: dict[str, float] = {}
    for col in target_cols:
        first_mean = float(first_third[col].mean())
        last_mean = float(last_third[col].mean())
        if np.isfinite(first_mean) and np.isfinite(last_mean):
            deltas[f"vis_{col}_third_delta"] = last_mean - first_mean
    return deltas


def iter_sliding_windows(
    frame_df: pd.DataFrame,
    wav_1d: np.ndarray,
    sample_rate: int = 16000,
    window_sec: float = 4.0,
    step_sec: float = 1.5,
) -> Iterator[tuple[float, float, pd.DataFrame, np.ndarray]]:
    """Yield timestamp-aligned `(start_sec, end_sec, win_frames, win_wav)` slices."""
    if window_sec <= 0 or step_sec <= 0:
        raise ValueError("window_sec and step_sec must be positive.")

    audio_dur = len(wav_1d) / float(sample_rate) if sample_rate > 0 else 0.0
    video_dur = float(frame_df["timestamp_sec"].max()) if not frame_df.empty else 0.0
    total_dur = max(audio_dur, video_dur)
    if total_dur <= 0.0:
        return

    start = 0.0
    while start < total_dur:
        end = min(total_dur, start + window_sec)
        win_frames = frame_df[
            (frame_df["timestamp_sec"] >= start) & (frame_df["timestamp_sec"] < end)
        ]
        s_idx = int(round(start * sample_rate))
        e_idx = int(round(end * sample_rate))
        win_wav = wav_1d[s_idx:e_idx]

        yield start, end, win_frames, win_wav

        if end >= total_dur:
            break
        start += step_sec


def smooth_window_predictions(
    window_preds: Sequence[dict[str, Any]],
    kernel_size: int = 3,
    neutral_margin_tau: float = 0.45,
) -> list[dict[str, Any]]:
    """Temporally smooth sliding-window emotion probabilities to prevent flickering."""
    if not window_preds:
        return []
    if kernel_size <= 1 or len(window_preds) == 1:
        return [dict(item) for item in window_preds]

    half = kernel_size // 2
    classes = list(window_preds[0]["probabilities"].keys())
    smoothed: list[dict[str, Any]] = []

    for idx, item in enumerate(window_preds):
        lo = max(0, idx - half)
        hi = min(len(window_preds), idx + half + 1)
        neighbors = window_preds[lo:hi]

        avg_probs = {
            cls: float(np.mean([n["probabilities"][cls] for n in neighbors]))
            for cls in classes
        }
        raw_emotion = max(avg_probs, key=avg_probs.get)
        non_neu = [p for cls, p in avg_probs.items() if cls != "NEU"]
        max_non_neu = max(non_neu) if non_neu else 0.0

        if "NEU" in avg_probs and max_non_neu < neutral_margin_tau:
            final_emotion = "NEU"
            margin_applied = raw_emotion != "NEU"
        else:
            final_emotion = raw_emotion
            margin_applied = False

        updated = dict(item)
        updated["probabilities"] = avg_probs
        updated["raw_argmax_emotion"] = raw_emotion
        updated["predicted_emotion"] = final_emotion
        updated["neutral_margin_applied"] = margin_applied
        smoothed.append(updated)

    return smoothed
