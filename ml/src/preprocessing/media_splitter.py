"""FFmpeg audio extraction and OpenCV timestamp-based frame sampling."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np


def extract_audio_wav(
    media_path: str | Path,
    out_wav_path: str | Path,
    sample_rate: int = 16000,
    channels: int = 1,
) -> Path:
    """Extract mono 16kHz PCM WAV from a video/audio container using FFmpeg."""
    src = Path(media_path)
    dst = Path(out_wav_path)
    if not src.exists():
        raise FileNotFoundError(f"Input media not found: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
        "-ac",
        str(channels),
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed on {src}: {result.stderr.strip()}")
    return dst


def _resize_short_side(frame_bgr: np.ndarray, short_side_px: int) -> np.ndarray:
    """Resize BGR image so its shorter edge is at most `short_side_px`."""
    if short_side_px <= 0:
        return frame_bgr
    height, width = frame_bgr.shape[:2]
    current_short = min(height, width)
    if current_short <= short_side_px:
        return frame_bgr
    scale = short_side_px / float(current_short)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    return cv2.resize(frame_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)


def iter_sampled_rgb_frames(
    video_path: str | Path,
    target_fps: float = 10.0,
    short_side_px: int = 480,
) -> Iterator[tuple[float, np.ndarray]]:
    """Yield `(timestamp_sec, rgb_frame)` sampled uniformly at `target_fps`."""
    src = Path(video_path)
    if not src.exists():
        raise FileNotFoundError(f"Video file not found: {src}")
    if target_fps <= 0:
        raise ValueError(f"target_fps must be > 0, got {target_fps}")

    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video: {src}")

    try:
        native_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not np.isfinite(native_fps) or native_fps <= 0.0:
            native_fps = 30.0

        step_sec = 1.0 / float(target_fps)
        next_sample_sec = 0.0
        frame_idx = 0

        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break

            # Prefer explicit frame-index timing for .flv stability when POS_MSEC is noisy.
            timestamp_sec = frame_idx / native_fps
            frame_idx += 1

            if timestamp_sec + 1e-6 < next_sample_sec:
                continue

            while next_sample_sec <= timestamp_sec + 1e-6:
                next_sample_sec += step_sec

            resized_bgr = _resize_short_side(frame_bgr, short_side_px)
            rgb_frame = cv2.cvtColor(resized_bgr, cv2.COLOR_BGR2RGB)
            yield timestamp_sec, rgb_frame
    finally:
        cap.release()


def get_video_duration_sec(video_path: str | Path) -> float:
    """Estimate video duration in seconds using OpenCV frame count and FPS."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return 0.0
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        if not np.isfinite(fps) or fps <= 0.0 or frames <= 0.0:
            return 0.0
        return frames / fps
    finally:
        cap.release()
