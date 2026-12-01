"""MediaPipe Face Landmarker extractor with symmetric blendshape merging and head pose."""

from __future__ import annotations

import math
import os
import urllib.request
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.preprocessing.media_splitter import iter_sampled_rgb_frames

DEFAULT_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/1/face_landmarker.task"
)


def ensure_face_landmarker_model(
    model_path: str | Path = "models/pretrained/face_landmarker.task",
    model_url: str = DEFAULT_MODEL_URL,
) -> Path:
    """Download the MediaPipe FaceLandmarker `.task` bundle atomically if absent."""
    dst = Path(model_path)
    if dst.exists() and dst.stat().st_size > 0:
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dst.with_suffix(".task.tmp")
    urllib.request.urlretrieve(model_url, str(tmp_path))
    os.replace(tmp_path, dst)
    return dst


def rotation_matrix_to_euler_deg(transform_matrix: np.ndarray) -> tuple[float, float, float]:
    """Convert MediaPipe 4x4 (or 3x3) facial transform matrix into `(yaw_deg, pitch_deg, roll_deg)`."""
    rot = np.asarray(transform_matrix, dtype=np.float64)[:3, :3]
    sy = math.sqrt(rot[0, 0] * rot[0, 0] + rot[1, 0] * rot[1, 0])
    singular = sy < 1e-6

    if not singular:
        pitch_rad = math.atan2(rot[2, 1], rot[2, 2])
        yaw_rad = math.atan2(-rot[2, 0], sy)
        roll_rad = math.atan2(rot[1, 0], rot[0, 0])
    else:
        pitch_rad = math.atan2(-rot[1, 2], rot[1, 1])
        yaw_rad = math.atan2(-rot[2, 0], sy)
        roll_rad = 0.0

    return (
        math.degrees(yaw_rad),
        math.degrees(pitch_rad),
        math.degrees(roll_rad),
    )


def merge_symmetric_blendshapes(blendshapes: dict[str, float]) -> dict[str, float]:
    """Average Left/Right ARKit blendshape pairs to reduce multicollinearity."""
    merged: dict[str, float] = {}
    consumed: set[str] = set()

    for name in sorted(blendshapes):
        if name in consumed:
            continue
        if name.endswith("Left"):
            prefix = name[:-4]
            right_name = f"{prefix}Right"
            if right_name in blendshapes:
                merged[f"{prefix}_avg"] = 0.5 * (
                    float(blendshapes[name]) + float(blendshapes[right_name])
                )
                consumed.add(name)
                consumed.add(right_name)
                continue
        if name.endswith("Right"):
            prefix = name[:-5]
            left_name = f"{prefix}Left"
            if left_name in blendshapes:
                # Handled when visiting the Left counterpart.
                continue
        merged[name] = float(blendshapes[name])

    return {k: merged[k] for k in sorted(merged)}


def compute_iris_gaze_features(face_landmarks: Sequence[Any]) -> dict[str, float]:
    """Compute roll-invariant MediaPipe iris gaze ratios and Eye Aspect Ratio (478 landmarks)."""
    nan_out = {
        "gaze_iris_h": float("nan"),
        "gaze_iris_v": float("nan"),
        "eye_aspect_ratio": float("nan"),
    }
    if len(face_landmarks) < 478:
        return nan_out

    def _xy(idx: int) -> np.ndarray:
        pt = face_landmarks[idx]
        return np.array([float(pt.x), float(pt.y)], dtype=np.float64)

    def _single_eye(
        outer_idx: int,
        inner_idx: int,
        top_idx: int,
        bot_idx: int,
        iris_idx: int,
        left_to_right_from_outer: bool,
    ) -> tuple[float, float, float] | None:
        p_out = _xy(outer_idx)
        p_in = _xy(inner_idx)
        p_top = _xy(top_idx)
        p_bot = _xy(bot_idx)
        p_iris = _xy(iris_idx)

        axis = (p_in - p_out) if left_to_right_from_outer else (p_out - p_in)
        eye_w = float(np.linalg.norm(axis))
        if not np.isfinite(eye_w) or eye_w < 1e-6:
            return None

        u_right = axis / eye_w
        # Construct downward vertical unit vector aligned with image +y (perpendicular to eye axis).
        u_down = np.array([-u_right[1], u_right[0]], dtype=np.float64)
        if u_down[1] < 0.0:
            u_down = -u_down

        eye_mid = 0.5 * (p_out + p_in)
        lid_mid = 0.5 * (p_top + p_bot)
        iris_h = float(np.dot(p_iris - eye_mid, u_right)) / eye_w
        iris_v = float(np.dot(p_iris - lid_mid, u_down)) / eye_w
        ear = float(np.linalg.norm(p_bot - p_top)) / eye_w
        return iris_h, iris_v, ear

    # Right eye: outer=33, inner=133, top=159, bot=145, iris=468 (33 -> 133 goes left-to-right in image)
    right_vals = _single_eye(33, 133, 159, 145, 468, left_to_right_from_outer=True)
    # Left eye: outer=263, inner=362, top=386, bot=374, iris=473 (362 -> 263 goes left-to-right in image)
    left_vals = _single_eye(263, 362, 386, 374, 473, left_to_right_from_outer=False)

    valid_eyes = [vals for vals in (right_vals, left_vals) if vals is not None]
    if not valid_eyes:
        return nan_out

    return {
        "gaze_iris_h": float(np.mean([v[0] for v in valid_eyes])),
        "gaze_iris_v": float(np.mean([v[1] for v in valid_eyes])),
        "eye_aspect_ratio": float(np.mean([v[2] for v in valid_eyes])),
    }


class VisualFeatureExtractor:
    """Reusable MediaPipe FaceLandmarker wrapper for batch and single-video extraction."""

    def __init__(
        self,
        model_path: str | Path = "models/pretrained/face_landmarker.task",
        model_url: str = DEFAULT_MODEL_URL,
        min_face_detection_confidence: float = 0.5,
        min_face_presence_confidence: float = 0.5,
        symmetric_merge: bool = True,
        include_gaze_landmarks: bool = False,
    ) -> None:
        import mediapipe as mp

        resolved_model = ensure_face_landmarker_model(model_path, model_url=model_url)
        base_options = mp.tasks.BaseOptions(model_asset_path=str(resolved_model))
        options = mp.tasks.vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=min_face_detection_confidence,
            min_face_presence_confidence=min_face_presence_confidence,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
        )
        self._mp = mp
        self._landmarker = mp.tasks.vision.FaceLandmarker.create_from_options(options)
        self.symmetric_merge = symmetric_merge
        self.include_gaze_landmarks = include_gaze_landmarks
        self._known_bs_cols: list[str] | None = None

    def __enter__(self) -> "VisualFeatureExtractor":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        """Release underlying MediaPipe resources."""
        if getattr(self, "_landmarker", None) is not None:
            self._landmarker.close()
            self._landmarker = None

    def extract_frame_features(self, rgb_frame: np.ndarray, timestamp_sec: float = 0.0) -> dict[str, float]:
        """Extract pose and blendshape scores from a single RGB uint8 frame."""
        if self._landmarker is None:
            raise RuntimeError("VisualFeatureExtractor has been closed.")

        mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb_frame)
        result = self._landmarker.detect(mp_image)

        row: dict[str, float] = {
            "timestamp_sec": float(timestamp_sec),
            "face_detected": 0.0,
            "yaw_deg": float("nan"),
            "pitch_deg": float("nan"),
            "roll_deg": float("nan"),
        }
        if self.include_gaze_landmarks:
            row["gaze_iris_h"] = float("nan")
            row["gaze_iris_v"] = float("nan")
            row["eye_aspect_ratio"] = float("nan")

        if not result.face_landmarks:
            return row

        row["face_detected"] = 1.0
        if self.include_gaze_landmarks:
            row.update(compute_iris_gaze_features(result.face_landmarks[0]))
        if result.facial_transformation_matrixes:
            yaw, pitch, roll = rotation_matrix_to_euler_deg(
                result.facial_transformation_matrixes[0]
            )
            row["yaw_deg"] = yaw
            row["pitch_deg"] = pitch
            row["roll_deg"] = roll

        if result.face_blendshapes:
            raw_bs = {cat.category_name: float(cat.score) for cat in result.face_blendshapes[0]}
            bs = merge_symmetric_blendshapes(raw_bs) if self.symmetric_merge else raw_bs
            if self._known_bs_cols is None:
                self._known_bs_cols = [f"bs_{name}" for name in sorted(bs)]
            for name, score in bs.items():
                row[f"bs_{name}"] = score

        return row

    def extract_video_frames(
        self,
        video_path: str | Path,
        target_fps: float = 10.0,
        short_side_px: int = 480,
    ) -> pd.DataFrame:
        """Sample video frames and return a timestamp-indexed visual DataFrame."""
        rows: list[dict[str, float]] = []
        for ts_sec, rgb_frame in iter_sampled_rgb_frames(
            video_path, target_fps=target_fps, short_side_px=short_side_px
        ):
            rows.append(self.extract_frame_features(rgb_frame, timestamp_sec=ts_sec))

        if not rows:
            base_cols = ["timestamp_sec", "face_detected", "yaw_deg", "pitch_deg", "roll_deg"]
            if self.include_gaze_landmarks:
                base_cols.extend(["gaze_iris_h", "gaze_iris_v", "eye_aspect_ratio"])
            if self._known_bs_cols:
                base_cols.extend(self._known_bs_cols)
            return pd.DataFrame(columns=base_cols)

        df = pd.DataFrame(rows)
        if self._known_bs_cols:
            for col in self._known_bs_cols:
                if col not in df.columns:
                    df[col] = np.nan
        return df
