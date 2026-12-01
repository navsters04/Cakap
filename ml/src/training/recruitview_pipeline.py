"""RecruitView Sprint 2 manifest EDA, locked-gaze extraction, baseline benchmarks, and SHAP."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.extractors.feature_aggregator import (
    aggregate_visual_frames,
    compute_temporal_thirds_deltas,
)
from src.extractors.gaze_calibration import evaluate_calibrated_eye_contact
from src.training.cremad_pipeline import _EXCLUDED_ABSOLUTE_POSE_COLS, assert_no_group_leakage

DEFAULT_RECRUITVIEW_TARGETS = (
    "Speaking Skills",
    "Confidence Score",
    "Facial Expression",
    "Overall Performance",
)

# Prevent raw clip-duration proxies from leaking into delivery regression models.
_EXCLUDED_RAW_COUNT_COLS = {
    "total_frames",
    "detected_frames",
    "audio_duration_sec",
    "active_speech_sec",
    "speech_segment_count",
    "long_pause_count",
    "word_count",
    "off_screen_count",
    "calibration_valid",
}


def _norm_key(name: str) -> str:
    """Normalize metadata/target column names for schema-resilient matching."""
    return re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip().lower()).strip("_")


def download_recruitview_hf(
    local_dir: str | Path,
    hf_token: str | None = None,
    repo_id: str = "AI4A-lab/RecruitView",
    allow_patterns: Sequence[str] | None = None,
) -> Path:
    """Download the gated `AI4A-lab/RecruitView` dataset snapshot from Hugging Face."""
    from huggingface_hub import snapshot_download

    dst = Path(local_dir)
    dst.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, Any] = {
        "repo_id": repo_id,
        "repo_type": "dataset",
        "local_dir": str(dst),
    }
    if hf_token:
        kwargs["token"] = hf_token
    if allow_patterns:
        kwargs["allow_patterns"] = list(allow_patterns)

    snapshot_download(**kwargs)
    return dst


def _load_raw_metadata_table(dataset_root: Path) -> pd.DataFrame:
    """Locate and load RecruitView metadata (`metadata.jsonl`, `.json`, `.parquet`, or `.csv`)."""
    jsonl_files = sorted(dataset_root.rglob("metadata.jsonl")) or sorted(dataset_root.rglob("*.jsonl"))
    if jsonl_files:
        frames = [pd.read_json(p, lines=True) for p in jsonl_files]
        return pd.concat(frames, ignore_index=True)

    json_files = sorted(dataset_root.rglob("*.json"))
    if json_files:
        return pd.read_json(json_files[0])

    parquet_files = sorted(dataset_root.rglob("*.parquet"))
    if parquet_files:
        frames = [pd.read_parquet(p) for p in parquet_files]
        return pd.concat(frames, ignore_index=True)

    csv_files = sorted(dataset_root.rglob("*.csv"))
    if csv_files:
        return pd.read_csv(csv_files[0])

    raise FileNotFoundError(
        f"No metadata (.jsonl/.json/.parquet/.csv) found under RecruitView root: {dataset_root}"
    )


def _extract_filename_value(val: Any) -> str:
    """Handle string paths or HuggingFace dict `{'path': ...}` video metadata entries."""
    if isinstance(val, dict):
        return str(val.get("path") or val.get("file_name") or "")
    return "" if pd.isna(val) else str(val)


def build_recruitview_manifest(
    dataset_root: str | Path,
    target_cols: Sequence[str] = DEFAULT_RECRUITVIEW_TARGETS,
) -> pd.DataFrame:
    """Load RecruitView metadata, resolve clip paths, and canonicalize key/target columns."""
    root = Path(dataset_root)
    if not root.exists():
        raise FileNotFoundError(f"RecruitView directory not found: {root}")

    raw_df = _load_raw_metadata_table(root)
    if raw_df.empty:
        raise ValueError(f"RecruitView metadata at {root} is empty.")

    video_index: dict[str, Path] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in {".mp4", ".mkv", ".mov", ".webm", ".avi"}:
            video_index.setdefault(p.name, p)
            video_index.setdefault(p.stem, p)

    norm_to_raw = {_norm_key(col): col for col in raw_df.columns}
    df = raw_df.copy()

    def _alias_col(canonical: str, fallbacks: Sequence[str]) -> None:
        if canonical in df.columns:
            return
        for cand in (canonical, *fallbacks):
            key = _norm_key(cand)
            if key in norm_to_raw:
                df[canonical] = df[norm_to_raw[key]]
                return

    _alias_col("clip_id", ("id", "sample_id"))
    _alias_col("file_name", ("video", "video_path", "filename", "clip_name", "path"))
    _alias_col("user_no", ("participant_id", "speaker_id", "actor_id"))
    _alias_col("duration", ("duration_bucket", "length"))
    _alias_col("question_id", ())
    _alias_col("question", ())
    _alias_col("video_quality", ("quality",))
    _alias_col("transcript", ("text",))

    for tcol in target_cols:
        _alias_col(tcol, ())

    if "file_name" not in df.columns:
        raise ValueError(
            f"Missing `file_name` / video column in RecruitView metadata. Columns: {list(raw_df.columns)}"
        )

    resolved_paths: list[str] = []
    clean_filenames: list[str] = []
    for raw_val in df["file_name"].tolist():
        raw_fn = _extract_filename_value(raw_val)
        clean_filenames.append(raw_fn)
        direct = root / raw_fn if raw_fn else None
        if direct is not None and direct.exists() and direct.is_file():
            resolved_paths.append(str(direct))
            continue
        name_hit = video_index.get(Path(raw_fn).name) or video_index.get(Path(raw_fn).stem) if raw_fn else None
        resolved_paths.append(str(name_hit) if name_hit else "")

    df["file_name"] = clean_filenames
    df["video_path"] = resolved_paths
    if "clip_id" not in df.columns:
        df["clip_id"] = df["file_name"].map(lambda s: Path(s).stem if s else "")
    df["clip_id"] = df["clip_id"].astype(str)

    if "user_no" not in df.columns:
        raise ValueError(
            f"Missing `user_no` grouping column in RecruitView metadata. Columns: {list(raw_df.columns)}"
        )
    df["user_no"] = df["user_no"].astype(str)
    return df


def summarize_recruitview_manifest(
    manifest_df: pd.DataFrame,
    target_cols: Sequence[str] = DEFAULT_RECRUITVIEW_TARGETS,
) -> dict[str, Any]:
    """Produce structured EDA stats for RecruitView schema, missing files, and targets."""
    target_summary: dict[str, Any] = {}
    for col in target_cols:
        if col not in manifest_df.columns:
            target_summary[col] = {"present": False}
            continue
        vals = pd.to_numeric(manifest_df[col], errors="coerce").dropna()
        target_summary[col] = {
            "present": True,
            "count": int(len(vals)),
            "mean": float(vals.mean()) if not vals.empty else None,
            "std": float(vals.std()) if not vals.empty else None,
            "min": float(vals.min()) if not vals.empty else None,
            "max": float(vals.max()) if not vals.empty else None,
        }

    return {
        "n_rows": int(len(manifest_df)),
        "n_existing_videos": int((manifest_df["video_path"].fillna("") != "").sum()),
        "n_unique_users": int(manifest_df["user_no"].nunique()),
        "columns": list(manifest_df.columns),
        "duration_counts": {
            str(k): int(v)
            for k, v in manifest_df["duration"].value_counts(dropna=False).items()
        }
        if "duration" in manifest_df.columns
        else {},
        "video_quality_counts": {
            str(k): int(v)
            for k, v in manifest_df["video_quality"].value_counts(dropna=False).items()
        }
        if "video_quality" in manifest_df.columns
        else {},
        "targets": target_summary,
    }


def _extract_transcript_rate_stats(transcript: Any, duration_sec: float) -> dict[str, float]:
    """Compute speech word rate (`words_per_min`) from transcript when available."""
    if not isinstance(transcript, str) or not transcript.strip():
        return {"word_count": 0.0, "words_per_min": float("nan")}
    words = re.findall(r"\b\w+\b", transcript)
    wc = float(len(words))
    wpm = (wc / (duration_sec / 60.0)) if duration_sec > 1e-3 else float("nan")
    return {"word_count": wc, "words_per_min": float(wpm)}


def extract_recruitview_dataset(
    manifest_df: pd.DataFrame,
    output_parquet_path: str | Path,
    extractor_cfg: dict[str, Any],
    training_cfg: dict[str, Any] | None = None,
    checkpoint_every: int = 100,
    resume: bool = True,
) -> pd.DataFrame:
    """Run checkpointed batch extraction on RecruitView clips with locked gaze & rate features."""
    from tqdm.auto import tqdm

    from src.extractors.audio_opensmile import AudioProsodyExtractor
    from src.extractors.visual_mediapipe import VisualFeatureExtractor
    from src.preprocessing.media_splitter import extract_audio_wav

    out_path = Path(output_parquet_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    existing_df = pd.DataFrame()
    done_ids: set[str] = set()
    if resume and out_path.exists():
        existing_df = pd.read_parquet(out_path)
        if "clip_id" in existing_df.columns:
            if "extract_error" in existing_df.columns:
                ok_mask = existing_df["extract_error"].fillna("") == ""
                done_ids = set(existing_df.loc[ok_mask, "clip_id"].astype(str))
                existing_df = existing_df.loc[ok_mask].reset_index(drop=True)
            else:
                done_ids = set(existing_df["clip_id"].astype(str))

    pending_df = manifest_df[~manifest_df["clip_id"].astype(str).isin(done_ids)].reset_index(
        drop=True
    )
    if pending_df.empty:
        return existing_df

    vid_cfg = extractor_cfg.get("video", {})
    aud_cfg = extractor_cfg.get("audio", {})
    vis_cfg = extractor_cfg.get("visual", {})
    cal_cfg = extractor_cfg.get("gaze_calibration", {})
    ext_train_cfg = (training_cfg or {}).get("extraction", {})

    target_fps = float(vid_cfg.get("target_fps", 10.0))
    short_side_px = int(vid_cfg.get("short_side_px", 480))
    include_gaze = bool(ext_train_cfg.get("include_gaze_landmarks", True))
    thirds_cols = ext_train_cfg.get(
        "temporal_thirds_cols",
        [
            "bs_mouthSmile_avg",
            "bs_browDown_avg",
            "bs_eyeBlink_avg",
            "gaze_iris_h",
            "gaze_iris_v",
            "yaw_deg",
            "pitch_deg",
        ],
    )
    min_offscreen_sec = float(cal_cfg.get("min_offscreen_sec", 1.0))

    audio_extractor = AudioProsodyExtractor(
        sample_rate=int(aud_cfg.get("sample_rate", 16000)),
        vad_threshold=float(aud_cfg.get("vad_threshold", 0.5)),
        min_speech_duration_ms=int(aud_cfg.get("min_speech_duration_ms", 250)),
        min_silence_duration_ms=int(aud_cfg.get("min_silence_duration_ms", 150)),
        long_pause_sec=float(aud_cfg.get("long_pause_sec", 1.5)),
        min_active_speech_sec=float(aud_cfg.get("min_active_speech_sec", 0.5)),
        rms_normalize=bool(aud_cfg.get("rms_normalize", True)),
        target_rms=float(aud_cfg.get("target_rms", 0.08)),
    )

    new_rows: list[dict[str, Any]] = []

    def _flush_checkpoint(accumulated: list[dict[str, Any]]) -> pd.DataFrame:
        nonlocal existing_df
        if not accumulated:
            return existing_df
        chunk_df = pd.DataFrame(accumulated)
        combined = (
            pd.concat([existing_df, chunk_df], ignore_index=True)
            if not existing_df.empty
            else chunk_df
        )
        tmp_out = out_path.with_suffix(".parquet.tmp")
        combined.to_parquet(tmp_out, index=False)
        tmp_out.replace(out_path)
        existing_df = combined
        accumulated.clear()
        return existing_df

    with VisualFeatureExtractor(
        model_path=vis_cfg.get("model_path", "models/pretrained/face_landmarker.task"),
        model_url=vis_cfg.get(
            "model_url",
            "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        ),
        min_face_detection_confidence=float(vis_cfg.get("min_face_detection_confidence", 0.5)),
        min_face_presence_confidence=float(vis_cfg.get("min_face_presence_confidence", 0.5)),
        symmetric_merge=bool(vis_cfg.get("symmetric_merge", True)),
        include_gaze_landmarks=include_gaze,
    ) as visual_extractor:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_dir_path = Path(tmp_dir)
            for idx, meta in enumerate(
                tqdm(pending_df.to_dict(orient="records"), desc="Extracting RecruitView"),
                start=1,
            ):
                clip_id = str(meta["clip_id"])
                video_path = str(meta.get("video_path") or "")

                try:
                    if not video_path or not Path(video_path).exists():
                        raise FileNotFoundError(f"Video file missing for clip_id={clip_id}")

                    frame_df = visual_extractor.extract_video_frames(
                        video_path,
                        target_fps=target_fps,
                        short_side_px=short_side_px,
                    )
                    vis_feats = aggregate_visual_frames(frame_df)
                    available_thirds = [c for c in thirds_cols if c in frame_df.columns]
                    thirds_feats = compute_temporal_thirds_deltas(frame_df, cols=available_thirds)
                    gaze_proxy = evaluate_calibrated_eye_contact(
                        frame_df,
                        calibration_profile=None,
                        min_offscreen_sec=min_offscreen_sec,
                    )
                    # Store scalar delivery summaries; drop nested segment list from tabular Parquet.
                    gaze_scalars = {
                        "uncalibrated_center_gaze_ratio": float(
                            gaze_proxy["calibrated_eye_contact_ratio"]
                        ),
                        "uncalibrated_look_down_ratio": float(gaze_proxy["look_down_ratio"]),
                        "uncalibrated_off_center_per_min": float(gaze_proxy["off_screen_per_min"]),
                    }

                    tmp_wav = tmp_dir_path / f"{clip_id}.wav"
                    extract_audio_wav(
                        video_path,
                        tmp_wav,
                        sample_rate=audio_extractor.sample_rate,
                    )
                    aud_feats = audio_extractor.extract_vad_masked_features(
                        tmp_wav,
                        fallback_full_if_empty=True,
                    )
                    dur_min = max(1e-6, float(aud_feats.get("audio_duration_sec", 0.0)) / 60.0)
                    speech_seg_per_min = float(aud_feats.get("speech_segment_count", 0.0)) / dur_min
                    transcript_stats = _extract_transcript_rate_stats(
                        meta.get("transcript", ""),
                        duration_sec=float(aud_feats.get("audio_duration_sec", 0.0)),
                    )

                    row = {
                        **meta,
                        **vis_feats,
                        **thirds_feats,
                        **gaze_scalars,
                        **aud_feats,
                        "speech_segment_per_min": speech_seg_per_min,
                        **transcript_stats,
                        "extract_error": "",
                    }
                except Exception as exc:  # noqa: BLE001
                    row = {
                        **meta,
                        "face_detected_ratio": 0.0,
                        "audio_valid": False,
                        "vad_fallback_used": False,
                        "extract_error": str(exc),
                    }

                new_rows.append(row)
                if checkpoint_every > 0 and idx % checkpoint_every == 0:
                    _flush_checkpoint(new_rows)

    return _flush_checkpoint(new_rows)


def export_cremad_domain_shift_sample(
    features_df: pd.DataFrame,
    out_parquet_path: str | Path,
    max_rows: int = 200,
    random_state: int = 42,
) -> Path:
    """Save clean RecruitView sample rows for Notebook 02 Cell 6 CREMA-D domain-shift audit."""
    dst = Path(out_parquet_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    valid = features_df.copy()
    if "extract_error" in valid.columns:
        valid = valid[valid["extract_error"].fillna("") == ""]
    if "face_detected_ratio" in valid.columns:
        valid = valid[valid["face_detected_ratio"].fillna(0.0) >= 0.4]
    if len(valid) > max_rows:
        valid = valid.sample(n=max_rows, random_state=random_state)
    valid.reset_index(drop=True).to_parquet(dst, index=False)
    return dst


def split_recruitview_feature_columns(df: pd.DataFrame) -> dict[str, list[str]]:
    """Return locked, rate-normalized visual/gaze, acoustic/cadence, and temporal-delta features."""
    visual_cols = sorted(
        [
            c
            for c in df.columns
            if (
                c.startswith("vis_")
                or c == "head_jitter_rms"
                or c.startswith("uncalibrated_")
            )
            and c not in _EXCLUDED_ABSOLUTE_POSE_COLS
            and c not in _EXCLUDED_RAW_COUNT_COLS
            and not c.endswith("_third_delta")
        ]
    )
    temporal_delta_cols = sorted([c for c in df.columns if c.endswith("_third_delta")])
    audio_cols = sorted(
        [
            c
            for c in df.columns
            if c.startswith("egemaps_")
            or c in {"active_speech_ratio", "long_pause_per_min", "max_pause_sec", "speech_segment_per_min"}
        ]
    )
    return {
        "visual_gaze": visual_cols,
        "temporal_deltas": temporal_delta_cols,
        "audio_cadence": audio_cols,
        "all_features": visual_cols + temporal_delta_cols + audio_cols,
    }


def compute_pairwise_concordance(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute Harrell's c-index pairwise concordance aligned with RecruitView pairwise ratings."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)
    n = len(yt)
    if n < 2:
        return 0.5

    concordant = 0.0
    comparable = 0.0
    for i in range(n - 1):
        dy = yt[i + 1 :] - yt[i]
        dp = yp[i + 1 :] - yp[i]
        valid = dy != 0.0
        if not np.any(valid):
            continue
        dy_v = dy[valid]
        dp_v = dp[valid]
        comparable += float(len(dy_v))
        concordant += float(np.sum((dy_v * dp_v) > 0.0))
        concordant += 0.5 * float(np.sum(dp_v == 0.0))

    return float(concordant / comparable) if comparable > 0.0 else 0.5


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Evaluate ranking correlation, pairwise concordance, and error metrics."""
    yt = np.asarray(y_true, dtype=np.float64)
    yp = np.asarray(y_pred, dtype=np.float64)

    if len(yt) < 2 or np.std(yp) < 1e-12 or np.std(yt) < 1e-12:
        rho = 0.0
    else:
        stat = spearmanr(yt, yp).statistic
        rho = float(stat) if np.isfinite(stat) else 0.0

    return {
        "spearman_rho": rho,
        "pairwise_concordance": compute_pairwise_concordance(yt, yp),
        "mae": float(mean_absolute_error(yt, yp)),
        "rmse": float(root_mean_squared_error(yt, yp)),
        "r2": float(r2_score(yt, yp)) if len(yt) >= 2 else 0.0,
    }


def build_recruitview_regressor(
    model_name: str,
    random_state: int = 42,
    params: dict[str, Any] | None = None,
) -> Pipeline:
    """Instantiate a Classical ML regressor Pipeline by name and optional parameter overrides."""
    if model_name == "dummy_mean":
        pipe = Pipeline([("reg", DummyRegressor(strategy="mean"))])
    elif model_name in ("ridge", "ridge_5_handcrafted"):
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("reg", Ridge(alpha=10.0, random_state=random_state)),
            ]
        )
    elif model_name == "random_forest":
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "reg",
                    RandomForestRegressor(
                        n_estimators=200,
                        max_depth=12,
                        min_samples_leaf=3,
                        n_jobs=-1,
                        random_state=random_state,
                    ),
                ),
            ]
        )
    elif model_name == "lightgbm":
        from lightgbm import LGBMRegressor

        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "reg",
                    LGBMRegressor(
                        n_estimators=200,
                        learning_rate=0.03,
                        num_leaves=15,
                        min_child_samples=15,
                        random_state=random_state,
                        n_jobs=-1,
                        verbose=-1,
                    ),
                ),
            ]
        )
    elif model_name == "xgboost":
        from xgboost import XGBRegressor

        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "reg",
                    XGBRegressor(
                        n_estimators=200,
                        learning_rate=0.03,
                        max_depth=4,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        tree_method="hist",
                        random_state=random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
    else:
        raise ValueError(f"Unknown regression model_name: {model_name}")

    if params:
        pipe.set_params(**params)
    return pipe


def select_handcrafted_baseline_features(
    available_cols: Sequence[str],
    preferred: Sequence[str] | None = None,
    k: int = 5,
) -> list[str]:
    """Select up to `k` interpretable handcrafted features for the mandatory Ridge baseline."""
    avail_set = set(available_cols)
    candidates = list(
        preferred
        or (
            "active_speech_ratio",
            "long_pause_per_min",
            "head_jitter_rms",
            "vis_bs_mouthSmile_avg_mean",
            "egemaps_F0semitoneFrom27_5Hz_sma3nz_stddevNorm",
            "uncalibrated_center_gaze_ratio",
            "egemaps_loudness_sma3_amean",
        )
    )
    chosen = [c for c in candidates if c in avail_set]
    if len(chosen) < k:
        for c in available_cols:
            if c not in chosen:
                chosen.append(c)
            if len(chosen) >= k:
                break
    return chosen[:k]


def _concept_group_for_recruitview(feature_name: str) -> str:
    """Group individual delivery features into summary-level interpretation concepts."""
    lower = feature_name.lower()
    if lower.endswith("_third_delta"):
        return "temporal_dynamics"
    if any(k in lower for k in ("gaze", "iris", "eye", "blink", "aspect_ratio")):
        return "gaze_eye_contact"
    if any(k in lower for k in ("yaw", "pitch", "roll", "head_jitter")):
        return "head_stability"
    if any(k in lower for k in ("smile", "cheek", "brow", "mouth", "jaw", "nose")):
        return "facial_expressiveness"
    if any(k in lower for k in ("pause", "speech_ratio", "speech_segment", "voiced", "unvoiced")):
        return "vocal_cadence_pauses"
    if any(k in lower for k in ("f0", "loudness", "equivalentsoundlevel")):
        return "vocal_pitch_energy"
    if any(k in lower for k in ("mfcc", "spectral", "flux", "alpha", "hammarberg", "slope", "jitter", "shimmer", "hnr")):
        return "vocal_spectral_quality"
    return "other"


def compute_grouped_treeshap(
    fitted_pipeline: Pipeline,
    feature_names: Sequence[str],
    X_sample: np.ndarray | None = None,
    top_k: int = 15,
) -> dict[str, Any]:
    """Compute Grouped TreeSHAP (or linear/importance fallback) for summary interpretation only."""
    reg = fitted_pipeline.named_steps["reg"]
    raw_imp: np.ndarray | None = None
    method_used = "unavailable"

    if X_sample is not None and len(X_sample) > 0:
        try:
            import shap

            preproc = fitted_pipeline[:-1]
            transformed = preproc.transform(X_sample) if len(preproc) > 0 else X_sample
            if hasattr(reg, "feature_importances_") and not isinstance(reg, DummyRegressor):
                explainer = shap.TreeExplainer(reg)
                vals = np.asarray(explainer.shap_values(transformed), dtype=np.float64)
                raw_imp = np.mean(np.abs(vals), axis=0)
                method_used = "treeshap"
            elif hasattr(reg, "coef_"):
                explainer = shap.LinearExplainer(reg, transformed)
                vals = np.asarray(explainer.shap_values(transformed), dtype=np.float64)
                raw_imp = np.mean(np.abs(vals), axis=0)
                method_used = "linear_shap"
        except Exception:  # noqa: BLE001
            raw_imp = None

    if raw_imp is None:
        if hasattr(reg, "feature_importances_"):
            raw_imp = np.asarray(reg.feature_importances_, dtype=np.float64)
            method_used = "feature_importances"
        elif hasattr(reg, "coef_"):
            raw_imp = np.abs(np.asarray(reg.coef_, dtype=np.float64)).ravel()
            method_used = "abs_coef"

    if raw_imp is None or len(raw_imp) != len(feature_names):
        return {"method": method_used, "top_features": [], "grouped_importance": {}}

    total = float(np.sum(raw_imp)) or 1.0
    norm_imp = raw_imp / total
    pairs = sorted(zip(feature_names, norm_imp), key=lambda item: item[1], reverse=True)

    grouped: dict[str, float] = {}
    for fname, val in pairs:
        grp = _concept_group_for_recruitview(fname)
        grouped[grp] = grouped.get(grp, 0.0) + float(val)

    grouped_sorted = dict(sorted(grouped.items(), key=lambda item: item[1], reverse=True))
    return {
        "method": method_used,
        "top_features": [{"feature": f, "importance": float(v)} for f, v in pairs[:top_k]],
        "grouped_importance": grouped_sorted,
    }


def _train_single_target(
    dev_df: pd.DataFrame,
    test_df: pd.DataFrame,
    dev_splits: Sequence[tuple[np.ndarray, np.ndarray]],
    target_col: str,
    feature_cols: list[str],
    handcrafted_cols: list[str],
    training_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Run baselines + candidate CV tuning + held-out evaluation for one RecruitView target."""
    cv_cfg = training_cfg.get("cv", {})
    base_cfg = training_cfg.get("baselines", {})
    interp_cfg = training_cfg.get("interpretability", {})
    param_grids = training_cfg.get("param_grids", {})
    model_names = training_cfg.get("models", ["ridge", "random_forest", "lightgbm", "xgboost"])

    random_state = int(cv_cfg.get("random_state", 42))
    min_gain = float(base_cfg.get("min_spearman_gain_over_ridge", 0.03))
    shap_max_samples = int(interp_cfg.get("shap_max_samples", 250))
    top_k = int(interp_cfg.get("top_k_features", 15))

    dev_mask = pd.to_numeric(dev_df[target_col], errors="coerce").notna().to_numpy()
    test_mask = pd.to_numeric(test_df[target_col], errors="coerce").notna().to_numpy()

    sub_dev = dev_df.loc[dev_mask].reset_index(drop=True)
    sub_test = test_df.loc[test_mask].reset_index(drop=True)
    y_dev = pd.to_numeric(sub_dev[target_col]).to_numpy(dtype=np.float64)
    y_test = pd.to_numeric(sub_test[target_col]).to_numpy(dtype=np.float64)
    groups_dev = sub_dev[cv_cfg.get("group_col", "user_no")].to_numpy()

    n_splits = min(int(cv_cfg.get("n_splits", 5)), len(np.unique(groups_dev)))
    gkf = GroupKFold(n_splits=n_splits)
    local_splits = list(gkf.split(sub_dev, y_dev, groups=groups_dev))
    assert_no_group_leakage(local_splits, groups_dev)

    X_dev_full = sub_dev[feature_cols].to_numpy(dtype=np.float32)
    X_test_full = sub_test[feature_cols].to_numpy(dtype=np.float32)
    X_dev_5 = sub_dev[handcrafted_cols].to_numpy(dtype=np.float32)
    X_test_5 = sub_test[handcrafted_cols].to_numpy(dtype=np.float32)

    dev_cv_results: dict[str, dict[str, Any]] = {}
    heldout_results: dict[str, dict[str, float]] = {}

    # 1. Mandatory Baseline A: DummyRegressor(strategy="mean")
    dummy_oof = np.zeros(len(y_dev), dtype=np.float64)
    dummy_est = build_recruitview_regressor("dummy_mean", random_state=random_state)
    for tr_idx, va_idx in local_splits:
        est = clone(dummy_est)
        est.fit(X_dev_5[tr_idx], y_dev[tr_idx])
        dummy_oof[va_idx] = est.predict(X_dev_5[va_idx])
    dev_cv_results["dummy_mean"] = {**compute_regression_metrics(y_dev, dummy_oof), "best_params": {}}
    dummy_final = clone(dummy_est).fit(X_dev_5, y_dev)
    heldout_results["dummy_mean"] = compute_regression_metrics(y_test, dummy_final.predict(X_test_5))

    # 2. Mandatory Baseline B: Ridge (5 handcrafted features)
    ridge5_grid = param_grids.get("ridge") or [{"reg__alpha": 10.0}]
    best_r5_metrics: dict[str, Any] | None = None
    best_r5_params: dict[str, Any] = {}
    for params in ridge5_grid:
        base_est = build_recruitview_regressor("ridge_5_handcrafted", random_state=random_state, params=params)
        oof = np.zeros(len(y_dev), dtype=np.float64)
        for tr_idx, va_idx in local_splits:
            est = clone(base_est)
            est.fit(X_dev_5[tr_idx], y_dev[tr_idx])
            oof[va_idx] = est.predict(X_dev_5[va_idx])
        m = compute_regression_metrics(y_dev, oof)
        if best_r5_metrics is None or m["spearman_rho"] > best_r5_metrics["spearman_rho"]:
            best_r5_metrics = m
            best_r5_params = dict(params)
    assert best_r5_metrics is not None
    dev_cv_results["ridge_5_handcrafted"] = {**best_r5_metrics, "best_params": best_r5_params}
    ridge5_final = build_recruitview_regressor(
        "ridge_5_handcrafted", random_state=random_state, params=best_r5_params
    ).fit(X_dev_5, y_dev)
    heldout_results["ridge_5_handcrafted"] = compute_regression_metrics(
        y_test, ridge5_final.predict(X_test_5)
    )

    # 3. Full-feature candidates (Ridge + RandomForest + LightGBM + XGBoost)
    fitted_finals: dict[str, Pipeline] = {}
    for model_name in model_names:
        candidates = param_grids.get(model_name) or [{}]
        best_m: dict[str, Any] | None = None
        best_p: dict[str, Any] = {}
        for params in candidates:
            try:
                base_est = build_recruitview_regressor(model_name, random_state=random_state, params=params)
            except ImportError:
                best_m = None
                break
            oof = np.zeros(len(y_dev), dtype=np.float64)
            for tr_idx, va_idx in local_splits:
                est = clone(base_est)
                est.fit(X_dev_full[tr_idx], y_dev[tr_idx])
                oof[va_idx] = est.predict(X_dev_full[va_idx])
            m = compute_regression_metrics(y_dev, oof)
            if best_m is None or m["spearman_rho"] > best_m["spearman_rho"]:
                best_m = m
                best_p = dict(params)

        if best_m is not None:
            dev_cv_results[model_name] = {**best_m, "best_params": best_p}
            final_est = build_recruitview_regressor(
                model_name, random_state=random_state, params=best_p
            ).fit(X_dev_full, y_dev)
            fitted_finals[model_name] = final_est
            heldout_results[model_name] = compute_regression_metrics(
                y_test, final_est.predict(X_test_full)
            )

    best_full_name = max(
        fitted_finals,
        key=lambda name: dev_cv_results[name]["spearman_rho"],
    )
    ridge5_rho = float(dev_cv_results["ridge_5_handcrafted"]["spearman_rho"])
    best_full_rho = float(dev_cv_results[best_full_name]["spearman_rho"])
    gain_over_ridge5 = best_full_rho - ridge5_rho
    prefer_simple_ridge5 = gain_over_ridge5 < min_gain

    if prefer_simple_ridge5:
        selected_model_name = "ridge_5_handcrafted"
        selected_model = ridge5_final
        selected_features = list(handcrafted_cols)
        X_shap_sample = X_dev_5[: min(shap_max_samples, len(X_dev_5))]
    else:
        selected_model_name = best_full_name
        selected_model = fitted_finals[best_full_name]
        selected_features = list(feature_cols)
        X_shap_sample = X_dev_full[: min(shap_max_samples, len(X_dev_full))]

    shap_summary = compute_grouped_treeshap(
        selected_model,
        selected_features,
        X_sample=X_shap_sample,
        top_k=top_k,
    )

    return {
        "selected_model_name": selected_model_name,
        "selected_model": selected_model,
        "selected_features": selected_features,
        "best_full_model_name": best_full_name,
        "best_full_model": fitted_finals[best_full_name],
        "ridge_5_model": ridge5_final,
        "prefer_simple_ridge5": prefer_simple_ridge5,
        "spearman_gain_over_ridge5": float(gain_over_ridge5),
        "dev_cv_results": dev_cv_results,
        "heldout_test_results": heldout_results,
        "grouped_treeshap": shap_summary,
        "score_pool_sorted": np.sort(y_dev).tolist(),
        "n_dev": int(len(sub_dev)),
        "n_heldout_test": int(len(sub_test)),
    }


def run_recruitview_experiments(
    features_df: pd.DataFrame,
    training_cfg: dict[str, Any],
    output_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Train participant-independent RecruitView regressors vs DummyRegressor and 5-feature Ridge."""
    ds_cfg = training_cfg.get("dataset", {})
    cv_cfg = training_cfg.get("cv", {})
    base_cfg = training_cfg.get("baselines", {})

    min_face = float(ds_cfg.get("min_face_detected_ratio", 0.4))
    require_audio = bool(ds_cfg.get("require_audio_valid", True))
    group_col = str(cv_cfg.get("group_col", "user_no"))
    random_state = int(cv_cfg.get("random_state", 42))
    heldout_size = float(cv_cfg.get("heldout_test_size", 0.18))

    df = features_df.copy()
    if "extract_error" in df.columns:
        df = df[df["extract_error"].fillna("") == ""]
    if "face_detected_ratio" in df.columns:
        df = df[df["face_detected_ratio"].fillna(0.0) >= min_face]
    if require_audio and "audio_valid" in df.columns:
        df = df[df["audio_valid"].astype(bool)]
    df = df.reset_index(drop=True)
    if df.empty:
        raise ValueError("No valid RecruitView rows remain after quality filtering.")

    feat_groups = split_recruitview_feature_columns(df)
    all_features = feat_groups["all_features"]
    if not all_features:
        raise ValueError("No locked visual/acoustic RecruitView features found.")

    handcrafted_5 = select_handcrafted_baseline_features(
        all_features, preferred=base_cfg.get("handcrafted_5_features"), k=5
    )

    candidate_targets = list(ds_cfg.get("target_cols", DEFAULT_RECRUITVIEW_TARGETS))
    active_targets = [
        t for t in candidate_targets if t in df.columns and pd.to_numeric(df[t], errors="coerce").notna().sum() >= 10
    ]
    if not active_targets:
        raise ValueError(f"None of configured target_cols {candidate_targets} present with valid data.")

    groups_all = df[group_col].astype(str).to_numpy()
    gss = GroupShuffleSplit(n_splits=1, test_size=heldout_size, random_state=random_state)
    dev_idx, test_idx = next(gss.split(df, groups=groups_all))
    assert_no_group_leakage([(dev_idx, test_idx)], groups_all)

    dev_df = df.iloc[dev_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)
    groups_dev = groups_all[dev_idx]

    n_splits = min(int(cv_cfg.get("n_splits", 5)), len(np.unique(groups_dev)))
    gkf = GroupKFold(n_splits=n_splits)
    dev_splits = list(gkf.split(dev_df, groups=groups_dev))
    assert_no_group_leakage(dev_splits, groups_dev)

    target_models: dict[str, Any] = {}
    target_metrics: dict[str, Any] = {}
    score_pools: dict[str, list[float]] = {}
    selected_features_by_target: dict[str, list[str]] = {}

    for tcol in active_targets:
        pack = _train_single_target(
            dev_df=dev_df,
            test_df=test_df,
            dev_splits=dev_splits,
            target_col=tcol,
            feature_cols=all_features,
            handcrafted_cols=handcrafted_5,
            training_cfg=training_cfg,
        )
        target_models[tcol] = pack["selected_model"]
        score_pools[tcol] = pack["score_pool_sorted"]
        selected_features_by_target[tcol] = pack["selected_features"]
        target_metrics[tcol] = {
            "selected_model_name": pack["selected_model_name"],
            "best_full_model_name": pack["best_full_model_name"],
            "prefer_simple_ridge5": pack["prefer_simple_ridge5"],
            "spearman_gain_over_ridge5": pack["spearman_gain_over_ridge5"],
            "n_dev": pack["n_dev"],
            "n_heldout_test": pack["n_heldout_test"],
            "dev_cv_results": pack["dev_cv_results"],
            "heldout_test_results": pack["heldout_test_results"],
            "grouped_treeshap": pack["grouped_treeshap"],
        }

    metrics_summary = {
        "dataset": ds_cfg.get("repo_id", "AI4A-lab/RecruitView"),
        "license": ds_cfg.get("license", "CC BY-NC 4.0"),
        "locked_gaze_extractor": training_cfg.get("extraction", {}).get(
            "locked_gaze_extractor", "mediapipe_iris_blendshapes"
        ),
        "n_samples_total": int(len(df)),
        "n_samples_dev": int(len(dev_df)),
        "n_samples_heldout_test": int(len(test_df)),
        "n_users_total": int(len(np.unique(groups_all))),
        "n_users_dev": int(len(np.unique(groups_dev))),
        "n_users_heldout_test": int(len(np.unique(groups_all[test_idx]))),
        "handcrafted_5_features": handcrafted_5,
        "targets": target_metrics,
    }

    bundle = {
        "targets": active_targets,
        "locked_gaze_extractor": metrics_summary["locked_gaze_extractor"],
        "feature_schema": {
            **feat_groups,
            "handcrafted_5_features": handcrafted_5,
            "selected_features_by_target": selected_features_by_target,
        },
        "target_models": target_models,
        "score_pools": score_pools,
        "metrics_summary": metrics_summary,
    }

    if output_dir is not None:
        save_recruitview_bundle(bundle, output_dir)

    return bundle


def _safe_target_slug(target_name: str) -> str:
    return re.sub(r"[^0-9a-zA-Z]+", "_", target_name.lower()).strip("_")


def save_recruitview_bundle(bundle: dict[str, Any], output_dir: str | Path) -> Path:
    """Persist trained RecruitView models, locked feature schema, score pools, and JSON metrics."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    model_index: dict[str, str] = {}
    for tcol, model in bundle["target_models"].items():
        fname = f"model_{_safe_target_slug(tcol)}.joblib"
        joblib.dump(model, out / fname)
        model_index[tcol] = fname

    with (out / "feature_schema.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "targets": bundle["targets"],
                "locked_gaze_extractor": bundle["locked_gaze_extractor"],
                "feature_schema": bundle["feature_schema"],
                "model_files": model_index,
                "score_pools": bundle["score_pools"],
            },
            handle,
            indent=2,
        )

    with (out / "metrics_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(bundle["metrics_summary"], handle, indent=2)

    return out


def load_recruitview_bundle(model_dir: str | Path) -> dict[str, Any]:
    """Load persisted RecruitView artifacts and empirical percentile pools for inference."""
    src = Path(model_dir)
    with (src / "feature_schema.json").open("r", encoding="utf-8") as handle:
        schema = json.load(handle)

    target_models = {
        tcol: joblib.load(src / fname) for tcol, fname in schema["model_files"].items()
    }
    bundle: dict[str, Any] = {
        "targets": schema["targets"],
        "locked_gaze_extractor": schema["locked_gaze_extractor"],
        "feature_schema": schema["feature_schema"],
        "score_pools": schema["score_pools"],
        "target_models": target_models,
    }
    metrics_path = src / "metrics_summary.json"
    if metrics_path.exists():
        with metrics_path.open("r", encoding="utf-8") as handle:
            bundle["metrics_summary"] = json.load(handle)
    return bundle


def _percentile_from_pool(val: float, sorted_pool: Sequence[float]) -> float:
    """Convert raw predicted summary score into 0-100 relative percentile against training pool."""
    if not sorted_pool:
        return 50.0
    arr = np.asarray(sorted_pool, dtype=np.float64)
    rank = float(np.searchsorted(arr, val, side="right")) / float(len(arr))
    return float(np.clip(rank * 100.0, 0.0, 100.0))


def _relative_band(pct: float) -> str:
    if pct >= 75.0:
        return "Kuat (Top 25%)"
    if pct >= 50.0:
        return "Menengah-Atas"
    if pct >= 25.0:
        return "Cukup / Perlu Penguatan"
    return "Perlu Latihan Intensif"


def predict_recruitview_summary(
    feature_row: pd.Series | dict[str, Any],
    bundle: dict[str, Any],
) -> dict[str, Any]:
    """Predict relative summary percentiles per RecruitView target from locked clip features."""
    row = pd.Series(feature_row) if isinstance(feature_row, dict) else feature_row
    sel_map = bundle["feature_schema"]["selected_features_by_target"]
    pools = bundle["score_pools"]

    out_targets: dict[str, dict[str, Any]] = {}
    for tcol in bundle["targets"]:
        cols = sel_map[tcol]
        vec = np.array(
            [[float(row.get(c, np.nan)) if pd.notna(row.get(c, np.nan)) else np.nan for c in cols]],
            dtype=np.float32,
        )
        raw_pred = float(bundle["target_models"][tcol].predict(vec)[0])
        pct = _percentile_from_pool(raw_pred, pools.get(tcol, []))
        out_targets[tcol] = {
            "raw_score": raw_pred,
            "percentile_0_100": round(pct, 1),
            "relative_band": _relative_band(pct),
        }

    return {
        "role": "relative_percentile_index_only",
        "locked_gaze_extractor": bundle["locked_gaze_extractor"],
        "targets": out_targets,
    }
