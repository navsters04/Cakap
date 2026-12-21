"""CREMA-D manifest parsing, Colab extraction, calibrated CV, and held-out evaluation."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.utils.class_weight import compute_sample_weight

from src.extractors.feature_aggregator import smooth_window_predictions

VALID_EMOTIONS = ("ANG", "DIS", "FEA", "HAP", "NEU", "SAD")
VALID_INTENSITIES = ("LO", "MD", "HI", "XX")
VIDEO_EXTENSIONS = (".flv", ".mp4", ".avi", ".mov", ".mkv")
_CREMAD_PATTERN = re.compile(
    r"^(?P<actor_id>\d{4})_(?P<statement>[A-Za-z]{3})_(?P<emotion>[A-Za-z]{3})_(?P<intensity>[A-Za-z]{2})(?:_.*)?$"
)
# Exclude absolute camera-angle statistics from emotion features to prevent studio-vs-laptop skew.
_EXCLUDED_ABSOLUTE_POSE_COLS = {
    "vis_yaw_deg_mean",
    "vis_yaw_deg_min",
    "vis_yaw_deg_max",
    "vis_pitch_deg_mean",
    "vis_pitch_deg_min",
    "vis_pitch_deg_max",
    "vis_roll_deg_mean",
    "vis_roll_deg_min",
    "vis_roll_deg_max",
}


def parse_cremad_filename(filename_or_path: str | Path) -> dict[str, str] | None:
    """Parse CREMA-D stem `<ActorID>_<Statement>_<Emotion>_<Intensity>` into metadata."""
    stem = Path(filename_or_path).stem
    match = _CREMAD_PATTERN.match(stem)
    if not match:
        return None

    actor_id = match.group("actor_id")
    statement = match.group("statement").upper()
    emotion = match.group("emotion").upper()
    intensity = match.group("intensity").upper()

    if emotion not in VALID_EMOTIONS or intensity not in VALID_INTENSITIES:
        return None

    return {
        "clip_id": f"{actor_id}_{statement}_{emotion}_{intensity}",
        "actor_id": actor_id,
        "statement": statement,
        "emotion": emotion,
        "intensity": intensity,
    }


def _find_filename_col(df: pd.DataFrame) -> str | None:
    """Locate filename column case-insensitively (`fileName` or `FileName`)."""
    for col in df.columns:
        if col.strip().lower() == "filename":
            return col
    return None


def load_cremad_rater_metadata(cremad_root: str | Path) -> pd.DataFrame | None:
    """Load optional CREMA-D `summaryTable.csv` and `tabulatedVotes.csv` rater metadata."""
    root = Path(cremad_root)
    merged: pd.DataFrame | None = None

    for csv_name, candidate_cols in (
        (
            "summaryTable.csv",
            ("VoiceVote", "FaceVote", "VoiceLevel", "FaceLevel", "MultiModalVote", "MultiModalLevel"),
        ),
        (
            "tabulatedVotes.csv",
            ("emoVote", "agreement", "numResponses", "meanEmoResp"),
        ),
    ):
        matches = list(root.rglob(csv_name))
        if not matches:
            continue
        raw_df = pd.read_csv(matches[0])
        fn_col = _find_filename_col(raw_df)
        if fn_col is None:
            continue

        part = raw_df.copy()
        part["clip_id"] = part[fn_col].astype(str).map(lambda s: Path(s).stem)
        keep_cols = ["clip_id"] + [c for c in candidate_cols if c in part.columns]
        part = part[keep_cols].drop_duplicates(subset=["clip_id"])

        if merged is None:
            merged = part
        else:
            overlap = [c for c in part.columns if c != "clip_id" and c in merged.columns]
            merged = merged.merge(part.drop(columns=overlap), on="clip_id", how="outer")

    return merged


def build_cremad_manifest(
    cremad_root: str | Path,
    prefer_audiowav: bool = True,
) -> pd.DataFrame:
    """Scan `CREMA-D` folders (`VideoFlash/`, `AudioWAV/`) and build a paired manifest."""
    root = Path(cremad_root)
    if not root.exists():
        raise FileNotFoundError(f"CREMA-D directory not found: {root}")

    video_map: dict[str, Path] = {}
    audio_map: dict[str, Path] = {}

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        parsed = parse_cremad_filename(path)
        if parsed is None:
            continue
        clip_id = parsed["clip_id"]
        suffix = path.suffix.lower()
        if suffix in VIDEO_EXTENSIONS and clip_id not in video_map:
            video_map[clip_id] = path
        elif suffix == ".wav" and clip_id not in audio_map:
            audio_map[clip_id] = path

    rows: list[dict[str, Any]] = []
    for clip_id in sorted(video_map):
        meta = parse_cremad_filename(clip_id)
        if meta is None:
            continue
        video_path = video_map[clip_id]
        wav_path = audio_map.get(clip_id)
        rows.append(
            {
                **meta,
                "video_path": str(video_path),
                "audio_path": str(wav_path) if (prefer_audiowav and wav_path) else "",
            }
        )

    manifest = pd.DataFrame(rows)
    if manifest.empty:
        raise ValueError(f"No valid CREMA-D video clips found under {root}")

    rater_df = load_cremad_rater_metadata(root)
    if rater_df is not None:
        manifest = manifest.merge(rater_df, on="clip_id", how="left")

    return manifest


def extract_cremad_dataset(
    manifest_df: pd.DataFrame,
    output_parquet_path: str | Path,
    extractor_cfg: dict[str, Any],
    checkpoint_every: int = 250,
    resume: bool = True,
    fallback_full_audio_if_vad_empty: bool = True,
) -> pd.DataFrame:
    """Run checkpointed batch extraction on CREMA-D clips and save to Parquet."""
    from tqdm.auto import tqdm

    from src.extractors.audio_opensmile import AudioProsodyExtractor
    from src.extractors.feature_aggregator import aggregate_visual_frames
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
    target_fps = float(vid_cfg.get("target_fps", 10.0))
    short_side_px = int(vid_cfg.get("short_side_px", 480))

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
    ) as visual_extractor:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_dir_path = Path(tmp_dir)
            for idx, meta in enumerate(
                tqdm(pending_df.to_dict(orient="records"), desc="Extracting CREMA-D"), start=1
            ):
                clip_id = str(meta["clip_id"])
                video_path = str(meta["video_path"])
                audio_path = str(meta.get("audio_path") or "")

                try:
                    frame_df = visual_extractor.extract_video_frames(
                        video_path, target_fps=target_fps, short_side_px=short_side_px
                    )
                    vis_feats = aggregate_visual_frames(frame_df)

                    if not audio_path or not Path(audio_path).exists():
                        tmp_wav = tmp_dir_path / f"{clip_id}.wav"
                        audio_path = str(
                            extract_audio_wav(
                                video_path,
                                tmp_wav,
                                sample_rate=audio_extractor.sample_rate,
                            )
                        )

                    aud_feats = audio_extractor.extract_vad_masked_features(
                        audio_path,
                        fallback_full_if_empty=fallback_full_audio_if_vad_empty,
                    )
                    row = {**meta, **vis_feats, **aud_feats, "extract_error": ""}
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


def split_feature_columns(df: pd.DataFrame) -> dict[str, list[str]]:
    """Separate camera-invariant visual, audio, and fusion feature columns cleanly."""
    visual_cols = sorted(
        [
            c
            for c in df.columns
            if (c.startswith("vis_") or c == "head_jitter_rms")
            and c not in _EXCLUDED_ABSOLUTE_POSE_COLS
        ]
    )
    # Audio block: handcrafted eGeMAPSv02 and/or frozen WavLM embeddings (`wavlm_*`).
    audio_cols = sorted(
        [c for c in df.columns if c.startswith("egemaps_") or c.startswith("wavlm_")]
    )
    return {
        "visual": visual_cols,
        "audio": audio_cols,
        "early_fusion": visual_cols + audio_cols,
    }


def assert_no_group_leakage(
    splits: Sequence[tuple[np.ndarray, np.ndarray]],
    groups: np.ndarray,
) -> None:
    """Verify strictly zero group (actor/speaker) overlap between train and validation folds."""
    for fold_idx, (tr_idx, va_idx) in enumerate(splits):
        overlap = set(groups[tr_idx]).intersection(set(groups[va_idx]))
        if overlap:
            raise AssertionError(
                f"Group leakage detected on fold {fold_idx}: {len(overlap)} overlapping groups."
            )


def _emotion_to_group_map(grouping: dict[str, Any]) -> dict[str, str]:
    """Invert a resolved grouping into an `emotion -> group` lookup."""
    return {emo: group for group, emotions in grouping["groups"].items() for emo in emotions}


def resolve_emotion_grouping(
    grouping_cfg: dict[str, Any] | None,
    scheme: str | None = None,
) -> dict[str, Any] | None:
    """Validate the configured emotion grouping; `None` means plain 6-class training.

    Every CREMA-D emotion must belong to exactly one group. Grouping therefore only relabels
    clips (none are dropped), so the actor split stays identical to the 6-class run.
    """
    cfg = grouping_cfg or {}
    name = scheme if scheme is not None else cfg.get("active")
    if not name:
        return None

    schemes = cfg.get("schemes") or {}
    if name not in schemes:
        raise ValueError(f"Unknown grouping scheme '{name}'. Available: {sorted(schemes)}")

    groups: dict[str, list[str]] = {}
    owner: dict[str, str] = {}
    for group_name, emotions in ((schemes[name] or {}).get("groups") or {}).items():
        members = [str(emo).upper() for emo in (emotions or [])]
        if not members:
            raise ValueError(f"Group '{group_name}' in scheme '{name}' has no emotions.")
        for emo in members:
            if emo not in VALID_EMOTIONS:
                raise ValueError(
                    f"Unknown emotion '{emo}' in group '{group_name}' of scheme '{name}'."
                )
            if emo in owner:
                raise ValueError(
                    f"Emotion '{emo}' is assigned to both '{owner[emo]}' and "
                    f"'{group_name}' in scheme '{name}'."
                )
            owner[emo] = str(group_name)
        groups[str(group_name)] = members

    if len(groups) < 2:
        raise ValueError(f"Scheme '{name}' needs at least two groups.")
    missing = [emo for emo in VALID_EMOTIONS if emo not in owner]
    if missing:
        raise ValueError(f"Scheme '{name}' must assign every emotion; missing {missing}.")
    return {"scheme": str(name), "groups": groups}


def add_emotion_group_column(
    df: pd.DataFrame,
    grouping: dict[str, Any],
    source_col: str = "emotion",
    target_col: str = "emotion_group",
) -> pd.DataFrame:
    """Return a copy of `df` whose `target_col` holds the group of each row's emotion."""
    if source_col not in df.columns:
        raise ValueError(f"Column '{source_col}' not found; cannot derive '{target_col}'.")
    labels = df[source_col].astype(str).str.upper()
    mapped = labels.map(_emotion_to_group_map(grouping))
    if mapped.isna().any():
        unknown = sorted(labels[mapped.isna()].unique())
        raise ValueError(f"Emotions without a group in scheme '{grouping['scheme']}': {unknown}")
    out = df.copy()
    out[target_col] = mapped
    return out


def aggregate_probabilities_by_group(
    probs: np.ndarray,
    classes: Sequence[str],
    grouping: dict[str, Any],
) -> tuple[np.ndarray, list[str]]:
    """Sum per-emotion probabilities into group probabilities (columns in sorted group order)."""
    probs = np.asarray(probs, dtype=np.float64)
    if probs.ndim != 2 or probs.shape[1] != len(classes):
        raise ValueError("`probs` must have one column per entry in `classes`.")

    col = {emo: i for i, emo in enumerate(classes)}
    mapping = _emotion_to_group_map(grouping)
    unassigned = [emo for emo in classes if emo not in mapping]
    absent = [emo for emo in mapping if emo not in col]
    if unassigned or absent:
        raise ValueError(
            f"Grouping and classes disagree (classes without group: {unassigned}; "
            f"grouped emotions without class: {absent})."
        )

    group_names = sorted(grouping["groups"])
    grouped = np.column_stack(
        [probs[:, [col[emo] for emo in grouping["groups"][g]]].sum(axis=1) for g in group_names]
    )
    return grouped, group_names


def adjust_probabilities_to_prior(
    probs: np.ndarray,
    train_prior: Sequence[float],
    target_prior: Sequence[float] | None = None,
) -> np.ndarray:
    """Re-weight class probabilities from the training prior to a target prior (uniform default).

    Calibrated probabilities mirror the class frequencies seen in training. With uneven groups,
    argmax then leans toward the largest group; dividing by the training prior gives an
    equal-prior decision instead.
    """
    probs = np.asarray(probs, dtype=np.float64)
    train = np.asarray(train_prior, dtype=np.float64)
    target = (
        np.full(len(train), 1.0 / len(train))
        if target_prior is None
        else np.asarray(target_prior, dtype=np.float64)
    )
    if probs.ndim != 2 or probs.shape[1] != len(train) or target.shape != train.shape:
        raise ValueError("`probs`, `train_prior` and `target_prior` must share the class dimension.")
    if np.any(train <= 0) or np.any(target <= 0):
        raise ValueError("Class priors must be strictly positive.")
    adjusted = probs * (target / train)
    return adjusted / adjusted.sum(axis=1, keepdims=True)


def build_classical_estimator(
    model_name: str,
    random_state: int = 42,
    params: dict[str, Any] | None = None,
) -> Pipeline:
    """Instantiate a Classical ML sklearn Pipeline by name and optional parameter overrides."""
    if model_name == "logistic_regression":
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=5000,
                        class_weight="balanced",
                        random_state=random_state,
                    ),
                ),
            ]
        )
    elif model_name == "svc_rbf":
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "clf",
                    SVC(
                        kernel="rbf",
                        C=2.0,
                        cache_size=1000,
                        probability=True,
                        class_weight="balanced",
                        random_state=random_state,
                    ),
                ),
            ]
        )
    elif model_name == "random_forest":
        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=250,
                        min_samples_leaf=2,
                        class_weight="balanced",
                        n_jobs=-1,
                        random_state=random_state,
                    ),
                ),
            ]
        )
    elif model_name == "lightgbm":
        from lightgbm import LGBMClassifier

        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    LGBMClassifier(
                        n_estimators=250,
                        learning_rate=0.05,
                        num_leaves=31,
                        subsample_for_bin=50000,
                        class_weight="balanced",
                        random_state=random_state,
                        n_jobs=-1,
                        verbose=-1,
                    ),
                ),
            ]
        )
    elif model_name == "xgboost":
        from xgboost import XGBClassifier

        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    XGBClassifier(
                        n_estimators=250,
                        learning_rate=0.05,
                        max_depth=5,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        tree_method="hist",
                        eval_metric="mlogloss",
                        random_state=random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
    elif model_name == "catboost":
        from catboost import CatBoostClassifier

        pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    CatBoostClassifier(
                        iterations=300,
                        learning_rate=0.05,
                        depth=6,
                        auto_class_weights="Balanced",
                        thread_count=-1,
                        random_seed=random_state,
                        verbose=0,
                    ),
                ),
            ]
        )
    else:
        raise ValueError(f"Unknown model_name: {model_name}")

    if params:
        pipe.set_params(**params)
    return pipe


def _compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: Sequence[str],
) -> dict[str, Any]:
    per_class = f1_score(
        y_true, y_pred, average=None, labels=list(range(len(class_names))), zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(class_names))))
    support = cm.sum(axis=1)
    has_support = support > 0
    recall = np.divide(np.diag(cm), support, out=np.zeros(len(support)), where=has_support)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        # Mean per-class recall: unlike accuracy, it is unaffected by class frequencies.
        "balanced_accuracy": float(recall[has_support].mean()) if has_support.any() else 0.0,
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "per_class_f1": {name: float(val) for name, val in zip(class_names, per_class)},
        "confusion_matrix": cm.tolist(),
    }


def _fit_pipeline_balanced(
    est: Pipeline,
    X: np.ndarray,
    y: np.ndarray,
    model_name: str,
) -> Pipeline:
    """Fit pipeline, passing balanced sample weights for estimators without class_weight."""
    if model_name == "xgboost":
        sw = compute_sample_weight("balanced", y)
        est.fit(X, y, clf__sample_weight=sw)
    else:
        est.fit(X, y)
    return est


def _fit_calibrated_model(
    base_est: Pipeline,
    X: np.ndarray,
    y: np.ndarray,
    splits: Sequence[tuple[np.ndarray, np.ndarray]],
    method: str = "sigmoid",
    model_name: str = "",
) -> CalibratedClassifierCV | Pipeline:
    """Wrap estimator in CalibratedClassifierCV across speaker-grouped splits when valid."""
    n_classes = int(np.max(y) + 1)
    min_fold_class_count = min(
        int(np.min(np.bincount(y[tr], minlength=n_classes))) for tr, _ in splits
    )
    all_val_have_all_classes = all(len(np.unique(y[va])) == n_classes for _, va in splits)
    if len(splits) >= 2 and min_fold_class_count >= 2 and all_val_have_all_classes:
        cal = CalibratedClassifierCV(
            estimator=clone(base_est),
            method=method,
            cv=list(splits),
            ensemble=True,
        )
        cal.fit(X, y)
        return cal

    fallback = clone(base_est)
    return _fit_pipeline_balanced(fallback, X, y, model_name=model_name)


def _run_tuned_cv_for_modality(
    X_dev: np.ndarray,
    y_dev: np.ndarray,
    groups_dev: np.ndarray,
    dev_splits: Sequence[tuple[np.ndarray, np.ndarray]],
    model_names: Sequence[str],
    param_grids: dict[str, list[dict[str, Any]]],
    class_names: Sequence[str],
    calibration_method: str = "sigmoid",
    inner_cal_splits: int = 3,
    random_state: int = 42,
    label: str = "",
) -> dict[str, Any]:
    """Tune hyperparameters on dev GroupKFold, pick best model, and compute calibrated OOF probs."""
    prefix = f"[{label}] " if label else ""
    if label:
        print(
            f"[train] {label}: {X_dev.shape[0]} rows x {X_dev.shape[1]} features "
            f"| {len(dev_splits)}-fold CV | models={list(model_names)}",
            flush=True,
        )

    results: dict[str, dict[str, Any]] = {}
    best_params_by_model: dict[str, dict[str, Any]] = {}

    for model_name in model_names:
        candidates = param_grids.get(model_name) or [{}]
        best_cfg_metrics: dict[str, Any] | None = None
        best_cfg_params: dict[str, Any] = {}

        for cfg_idx, params in enumerate(candidates, start=1):
            t_cfg = time.perf_counter()
            if label:
                print(
                    f"  {prefix}{model_name} cfg {cfg_idx}/{len(candidates)} {params}...",
                    flush=True,
                )
            try:
                base_est = build_classical_estimator(
                    model_name, random_state=random_state, params=params
                )
            except ImportError:
                if label:
                    print(f"  {prefix}{model_name} skipped (not installed)", flush=True)
                best_cfg_metrics = None
                break

            oof_probs = np.zeros((len(y_dev), len(class_names)), dtype=np.float64)
            for fold_idx, (tr_idx, va_idx) in enumerate(dev_splits, start=1):
                t_fold = time.perf_counter()
                est = clone(base_est)
                _fit_pipeline_balanced(est, X_dev[tr_idx], y_dev[tr_idx], model_name=model_name)
                oof_probs[va_idx] = est.predict_proba(X_dev[va_idx])
                if label:
                    print(
                        f"    {prefix}{model_name} cfg {cfg_idx}/{len(candidates)} "
                        f"fold {fold_idx}/{len(dev_splits)} done ({time.perf_counter() - t_fold:.1f}s)",
                        flush=True,
                    )

            metrics = _compute_classification_metrics(
                y_dev, np.argmax(oof_probs, axis=1), class_names
            )
            if label:
                print(
                    f"  {prefix}{model_name} cfg {cfg_idx}/{len(candidates)} "
                    f"-> acc={metrics['accuracy']:.4f} macro_f1={metrics['macro_f1']:.4f} "
                    f"({time.perf_counter() - t_cfg:.1f}s)",
                    flush=True,
                )
            if best_cfg_metrics is None or metrics["macro_f1"] > best_cfg_metrics["macro_f1"]:
                best_cfg_metrics = metrics
                best_cfg_params = dict(params)

        if best_cfg_metrics is not None:
            best_cfg_metrics["best_params"] = best_cfg_params
            results[model_name] = best_cfg_metrics
            best_params_by_model[model_name] = best_cfg_params

    if not results:
        raise RuntimeError("No candidate classical ML models could be evaluated.")

    best_model_name = max(results, key=lambda name: results[name]["macro_f1"])
    best_est = build_classical_estimator(
        best_model_name, random_state=random_state, params=best_params_by_model[best_model_name]
    )

    if label:
        print(
            f"  {prefix}best={best_model_name} "
            f"(macro_f1={results[best_model_name]['macro_f1']:.4f}) "
            f"-> OOF calibration ({len(dev_splits)}x{inner_cal_splits})...",
            flush=True,
        )

    # Strictly out-of-fold calibrated predictions on dev_df (for leak-free late fusion training)
    oof_cal_probs = np.zeros((len(y_dev), len(class_names)), dtype=np.float64)
    for fold_idx, (tr_idx, va_idx) in enumerate(dev_splits, start=1):
        t_cal = time.perf_counter()
        unique_inner = len(np.unique(groups_dev[tr_idx]))
        n_inner = min(inner_cal_splits, unique_inner)
        if n_inner >= 2:
            inner_gkf = GroupKFold(n_splits=n_inner)
            inner_splits = list(
                inner_gkf.split(X_dev[tr_idx], y_dev[tr_idx], groups=groups_dev[tr_idx])
            )
            cal_fold = _fit_calibrated_model(
                best_est,
                X_dev[tr_idx],
                y_dev[tr_idx],
                inner_splits,
                method=calibration_method,
                model_name=best_model_name,
            )
        else:
            cal_fold = _fit_pipeline_balanced(
                clone(best_est), X_dev[tr_idx], y_dev[tr_idx], model_name=best_model_name
            )
        oof_cal_probs[va_idx] = cal_fold.predict_proba(X_dev[va_idx])
        if label:
            print(
                f"    {prefix}cal fold {fold_idx}/{len(dev_splits)} done "
                f"({time.perf_counter() - t_cal:.1f}s)",
                flush=True,
            )

    calibrated_oof_metrics = _compute_classification_metrics(
        y_dev, np.argmax(oof_cal_probs, axis=1), class_names
    )
    t_final = time.perf_counter()
    if label:
        print(f"  {prefix}fitting final calibrated {best_model_name}...", flush=True)
    final_calibrated_model = _fit_calibrated_model(
        best_est, X_dev, y_dev, dev_splits, method=calibration_method, model_name=best_model_name
    )
    if label:
        print(
            f"  {prefix}final calibrated {best_model_name} done ({time.perf_counter() - t_final:.1f}s)",
            flush=True,
        )

    return {
        "best_model_name": best_model_name,
        "best_params": best_params_by_model[best_model_name],
        "dev_cv_models": results,
        "dev_calibrated_oof_metrics": calibrated_oof_metrics,
        "dev_oof_calibrated_probs": oof_cal_probs,
        "final_model": final_calibrated_model,
    }


def evaluate_late_fusion_oof(
    oof_visual: np.ndarray,
    oof_audio: np.ndarray,
    y_dev: np.ndarray,
    dev_splits: Sequence[tuple[np.ndarray, np.ndarray]],
    class_names: Sequence[str],
    grid_step: float = 0.05,
    stacking_c: float = 1.0,
    random_state: int = 42,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Evaluate leak-free weighted blending and stacking late fusion on calibrated OOF probs."""
    n_samples, n_classes = oof_visual.shape
    weights = np.arange(0.0, 1.0 + 1e-9, grid_step)

    blend_oof_probs = np.zeros((n_samples, n_classes), dtype=np.float64)
    chosen_weights: list[float] = []

    stack_oof_probs = np.zeros((n_samples, n_classes), dtype=np.float64)
    X_stack = np.hstack([oof_visual, oof_audio])

    for tr_idx, va_idx in dev_splits:
        best_w = 0.5
        best_f1 = -1.0
        for w in weights:
            tr_blend = w * oof_visual[tr_idx] + (1.0 - w) * oof_audio[tr_idx]
            score = f1_score(y_dev[tr_idx], np.argmax(tr_blend, axis=1), average="macro", zero_division=0)
            if score > best_f1:
                best_f1 = score
                best_w = float(w)
        chosen_weights.append(best_w)
        blend_oof_probs[va_idx] = best_w * oof_visual[va_idx] + (1.0 - best_w) * oof_audio[va_idx]

        meta = LogisticRegression(C=stacking_c, max_iter=1000, random_state=random_state)
        meta.fit(X_stack[tr_idx], y_dev[tr_idx])
        stack_oof_probs[va_idx] = meta.predict_proba(X_stack[va_idx])

    final_meta = LogisticRegression(C=stacking_c, max_iter=1000, random_state=random_state)
    final_meta.fit(X_stack, y_dev)

    late_results = {
        "weighted_blend": _compute_classification_metrics(
            y_dev, np.argmax(blend_oof_probs, axis=1), class_names
        ),
        "stacking_logreg": _compute_classification_metrics(
            y_dev, np.argmax(stack_oof_probs, axis=1), class_names
        ),
    }
    late_artifacts = {
        "mean_visual_weight": float(np.mean(chosen_weights)),
        "fold_visual_weights": chosen_weights,
        "stacking_meta_model": final_meta,
    }
    return late_results, late_artifacts


def _concept_group_for_feature(feature_name: str) -> str:
    """Group correlated visual/acoustic features into interpretable concepts."""
    lower = feature_name.lower()
    if any(k in lower for k in ("yaw", "pitch", "roll", "head_jitter")):
        return "head_pose_motion"
    if any(k in lower for k in ("smile", "cheek")):
        return "smile_cheek"
    if any(k in lower for k in ("brow",)):
        return "brow_tension"
    if any(k in lower for k in ("eye", "blink")):
        return "eye_blink_gaze"
    if any(k in lower for k in ("jaw", "mouth", "tongue", "nose")):
        return "mouth_jaw"
    if "f0" in lower or "pitch" in lower:
        return "audio_pitch_f0"
    if "loudness" in lower or "rms" in lower or "equivalentsoundlevel" in lower:
        return "audio_loudness"
    if any(k in lower for k in ("mfcc", "spectral", "flux", "alpha", "hammarberg", "slope")):
        return "audio_spectral_mfcc"
    if any(k in lower for k in ("voiced", "unvoiced")):
        return "audio_cadence"
    if any(k in lower for k in ("jitter", "shimmer", "hnr")):
        return "audio_voice_quality"
    return "other"


def _extract_pipeline_importance(
    fitted_pipeline: Pipeline,
    X_sample: np.ndarray | None = None,
) -> np.ndarray | None:
    """Extract raw positive feature importance array from a fitted sklearn Pipeline."""
    clf = fitted_pipeline.named_steps["clf"]
    if hasattr(clf, "feature_importances_"):
        return np.asarray(clf.feature_importances_, dtype=np.float64)
    if hasattr(clf, "coef_"):
        return np.mean(np.abs(clf.coef_), axis=0)
    if X_sample is not None and len(X_sample) > 0:
        try:
            import shap

            transformed = fitted_pipeline[:-1].transform(X_sample)
            explainer = shap.Explainer(clf, transformed)
            vals = np.asarray(explainer(transformed).values, dtype=np.float64)
            return np.mean(np.abs(vals), axis=tuple(range(vals.ndim - 1)))
        except Exception:  # noqa: BLE001
            return None
    return None


def compute_grouped_feature_importance(
    fitted_model: Pipeline | CalibratedClassifierCV,
    feature_names: Sequence[str],
    X_sample: np.ndarray | None = None,
    top_k: int = 15,
) -> dict[str, Any]:
    """Compute per-feature and concept-grouped importance from Pipeline or CalibratedClassifierCV."""
    raw_importances: np.ndarray | None = None

    if isinstance(fitted_model, CalibratedClassifierCV):
        fold_imps = []
        for cal_clf in fitted_model.calibrated_classifiers_:
            inner_est = getattr(cal_clf, "estimator", getattr(cal_clf, "base_estimator", None))
            if inner_est is None:
                continue
            imp = _extract_pipeline_importance(inner_est, X_sample=X_sample)
            if imp is not None and len(imp) == len(feature_names):
                fold_imps.append(imp)
        if fold_imps:
            raw_importances = np.mean(fold_imps, axis=0)
    else:
        raw_importances = _extract_pipeline_importance(fitted_model, X_sample=X_sample)

    if raw_importances is None or len(raw_importances) != len(feature_names):
        return {"top_features": [], "grouped_importance": {}}

    total = float(np.sum(raw_importances)) or 1.0
    norm_imp = raw_importances / total

    pairs = sorted(zip(feature_names, norm_imp), key=lambda item: item[1], reverse=True)
    grouped: dict[str, float] = {}
    for fname, val in pairs:
        grp = _concept_group_for_feature(fname)
        grouped[grp] = grouped.get(grp, 0.0) + float(val)

    grouped_sorted = dict(sorted(grouped.items(), key=lambda item: item[1], reverse=True))
    return {
        "top_features": [{"feature": f, "importance": float(v)} for f, v in pairs[:top_k]],
        "grouped_importance": grouped_sorted,
    }


def _filter_cremad_features(
    features_df: pd.DataFrame,
    ds_cfg: dict[str, Any],
    scenario_name: str,
    allowed_intensities: Sequence[str] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Apply a scenario's intensity, face-quality, audio-validity and rater-agreement filters."""
    min_face_ratio = float(ds_cfg.get("min_face_detected_ratio", 0.5))
    if allowed_intensities is None:
        allowed_intensities = ds_cfg.get("intensity_scenarios", {}).get(
            scenario_name, ["LO", "MD", "HI", "XX"]
        )

    df = features_df.copy()
    df = df[df["intensity"].isin(list(allowed_intensities))]
    df = df[df["face_detected_ratio"] >= min_face_ratio]
    if "audio_valid" in df.columns:
        df = df[df["audio_valid"].astype(bool)]

    if scenario_name == "high_rater_agreement":
        if "agreement" not in df.columns:
            raise ValueError(
                "Scenario 'high_rater_agreement' requires `agreement` column from tabulatedVotes.csv."
            )
        min_agreement = float(ds_cfg.get("min_rater_agreement", 0.5))
        df = df[df["agreement"].fillna(0.0) >= min_agreement]

    df = df.reset_index(drop=True)
    if df.empty:
        raise ValueError(f"No valid CREMA-D rows remain after filtering scenario '{scenario_name}'.")
    return df, list(allowed_intensities)


REQUIRED_CREMAD_BUNDLE_FILES = (
    "label_encoder.joblib",
    "visual_model.joblib",
    "audio_model.joblib",
    "early_fusion_model.joblib",
    "late_fusion_meta_model.joblib",
    "feature_schema.json",
    "metrics_summary.json",
)


def is_complete_cremad_bundle(model_dir: str | Path) -> bool:
    """Return True when all artifacts of a saved CREMA-D bundle are present and non-empty."""
    src = Path(model_dir)
    if not src.exists() or not src.is_dir():
        return False
    return all(
        (src / fname).is_file() and (src / fname).stat().st_size > 0
        for fname in REQUIRED_CREMAD_BUNDLE_FILES
    )


def _modality_checkpoint_signature(
    *,
    modality: str,
    scenario_name: str,
    target_col: str,
    grouping: dict[str, Any] | None,
    feature_cols: Sequence[str],
    model_names: Sequence[str],
    param_grids: dict[str, Any],
    heldout_actor_ids: Sequence[str],
    n_dev: int,
    n_splits: int,
    calibration_method: str,
    inner_cal_splits: int,
    random_state: int,
) -> dict[str, Any]:
    return {
        "modality": modality,
        "scenario": scenario_name,
        "target": target_col,
        "grouping": grouping,
        "feature_names": list(feature_cols),
        "model_names": list(model_names),
        "param_grids": {m: param_grids.get(m) for m in model_names},
        "heldout_test_actor_ids": list(heldout_actor_ids),
        "n_dev": int(n_dev),
        "n_splits": int(n_splits),
        "calibration_method": calibration_method,
        "inner_cal_splits": int(inner_cal_splits),
        "random_state": int(random_state),
    }


def _load_modality_checkpoint(
    ckpt_path: Path,
    expected_signature: dict[str, Any],
) -> dict[str, Any] | None:
    if not ckpt_path.is_file() or ckpt_path.stat().st_size == 0:
        return None
    try:
        payload = joblib.load(ckpt_path)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("signature") != expected_signature:
        return None
    pack = payload.get("pack")
    return pack if isinstance(pack, dict) else None


def _save_modality_checkpoint(
    ckpt_path: Path,
    signature: dict[str, Any],
    pack: dict[str, Any],
) -> None:
    ckpt_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = ckpt_path.with_suffix(".joblib.tmp")
    joblib.dump({"signature": signature, "pack": pack}, tmp_path)
    tmp_path.replace(ckpt_path)


def run_cremad_experiments(
    features_df: pd.DataFrame,
    training_cfg: dict[str, Any],
    output_dir: str | Path | None = None,
    scenario_name: str = "all",
    allowed_intensities: Sequence[str] | None = None,
    expected_heldout_actor_ids: Sequence[str] | None = None,
    resume: bool = False,
) -> dict[str, Any]:
    """Train with GroupShuffleSplit lockbox test, GroupKFold tuning/calibration, and fusion.

    When `training_cfg["grouping"]["active"]` names a scheme, the target becomes the emotion group
    (direct group training). `expected_heldout_actor_ids` makes the run fail fast unless the
    lockbox actors match a reference run, which keeps 6-class and group results comparable.
    When `resume=True` and `output_dir` is set, completed per-modality packs (`visual`, `audio`,
    `early_fusion`) are checkpointed atomically under `<output_dir>/.checkpoints/` and removed
    once the final bundle is saved.
    """
    ds_cfg = training_cfg.get("dataset", {})
    cv_cfg = training_cfg.get("cv", {})
    cal_cfg = training_cfg.get("calibration", {})
    fusion_cfg = training_cfg.get("fusion", {})
    param_grids = training_cfg.get("param_grids", {})
    model_names = training_cfg.get(
        "models",
        ["logistic_regression", "svc_rbf", "random_forest", "lightgbm", "xgboost", "catboost"],
    )

    df, allowed_intensities = _filter_cremad_features(
        features_df, ds_cfg, scenario_name, allowed_intensities
    )

    feat_groups = split_feature_columns(df)
    if not feat_groups["visual"] or not feat_groups["audio"]:
        raise ValueError("Missing visual (`vis_*`) or audio (`egemaps_*`) feature columns.")

    source_col = cv_cfg.get("target_col", "emotion")
    grouping = resolve_emotion_grouping(training_cfg.get("grouping"))
    target_col = source_col
    if grouping is not None:
        target_col = "emotion_group"
        df = add_emotion_group_column(df, grouping, source_col=source_col, target_col=target_col)

    le = LabelEncoder()
    y_all = le.fit_transform(df[target_col].astype(str))
    class_names = list(le.classes_)
    groups_all = df[cv_cfg.get("group_col", "actor_id")].to_numpy()
    random_state = int(cv_cfg.get("random_state", 42))
    heldout_test_size = float(cv_cfg.get("heldout_test_size", 0.16))

    # Step 1: Lockbox Held-Out Actor Test Split (untouched during CV & model selection)
    gss = GroupShuffleSplit(n_splits=1, test_size=heldout_test_size, random_state=random_state)
    dev_idx, test_idx = next(gss.split(df, y_all, groups=groups_all))
    assert_no_group_leakage([(dev_idx, test_idx)], groups_all)

    dev_df = df.iloc[dev_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)
    y_dev = y_all[dev_idx]
    y_test = y_all[test_idx]
    groups_dev = groups_all[dev_idx]
    groups_test = groups_all[test_idx]

    heldout_actor_ids = sorted(np.unique(groups_test).astype(str).tolist())
    if expected_heldout_actor_ids is not None:
        expected_ids = sorted(str(actor) for actor in expected_heldout_actor_ids)
        if heldout_actor_ids != expected_ids:
            raise ValueError(
                f"Held-out actors {heldout_actor_ids} differ from the expected {expected_ids}. "
                "Use the same data filters, `heldout_test_size` and `random_state` as the "
                "reference run so that results stay comparable."
            )

    n_splits = min(int(cv_cfg.get("n_splits", 5)), len(np.unique(groups_dev)))
    gkf = GroupKFold(n_splits=n_splits)
    dev_splits = list(gkf.split(dev_df, y_dev, groups=groups_dev))
    assert_no_group_leakage(dev_splits, groups_dev)

    cal_method = str(cal_cfg.get("method", "sigmoid"))
    inner_cal_splits = int(cal_cfg.get("inner_splits", 3))

    # Step 2: Dev CV Tuning & Probability Calibration per Modality (with optional checkpointing)
    ckpt_dir = (Path(output_dir) / ".checkpoints") if (resume and output_dir is not None) else None

    def _run_or_load_modality(modality: str, feature_cols: list[str]) -> dict[str, Any]:
        ckpt_path = (ckpt_dir / f"{modality}.joblib") if ckpt_dir is not None else None
        sig = (
            _modality_checkpoint_signature(
                modality=modality,
                scenario_name=scenario_name,
                target_col=target_col,
                grouping=grouping,
                feature_cols=feature_cols,
                model_names=model_names,
                param_grids=param_grids,
                heldout_actor_ids=heldout_actor_ids,
                n_dev=len(dev_df),
                n_splits=n_splits,
                calibration_method=cal_method,
                inner_cal_splits=inner_cal_splits,
                random_state=random_state,
            )
            if ckpt_path is not None
            else None
        )
        if ckpt_path is not None and sig is not None:
            cached_pack = _load_modality_checkpoint(ckpt_path, sig)
            if cached_pack is not None:
                print(f"[checkpoint] Loaded '{modality}' from {ckpt_path}", flush=True)
                return cached_pack

        pack = _run_tuned_cv_for_modality(
            dev_df[feature_cols].to_numpy(dtype=np.float32),
            y_dev,
            groups_dev,
            dev_splits,
            model_names,
            param_grids,
            class_names,
            calibration_method=cal_method,
            inner_cal_splits=inner_cal_splits,
            random_state=random_state,
            label=modality,
        )
        if ckpt_path is not None and sig is not None:
            _save_modality_checkpoint(ckpt_path, sig, pack)
            print(f"[checkpoint] Saved '{modality}' to {ckpt_path}", flush=True)
        return pack

    vis_pack = _run_or_load_modality("visual", feat_groups["visual"])
    aud_pack = _run_or_load_modality("audio", feat_groups["audio"])
    early_pack = _run_or_load_modality("early_fusion", feat_groups["early_fusion"])

    # Step 3: Late Fusion trained strictly on calibrated OOF dev probabilities
    print("[train] Fitting late fusion (weighted blend & stacking)...", flush=True)
    late_dev_res, late_artifacts = evaluate_late_fusion_oof(
        vis_pack["dev_oof_calibrated_probs"],
        aud_pack["dev_oof_calibrated_probs"],
        y_dev,
        dev_splits,
        class_names,
        grid_step=float(fusion_cfg.get("late_fusion_weight_grid_step", 0.05)),
        stacking_c=float(fusion_cfg.get("stacking_c", 1.0)),
        random_state=random_state,
    )

    # Step 4: Unbiased Held-Out Test Set Evaluation (on unseen actors)
    print("[train] Evaluating on held-out test actors...", flush=True)
    X_test_vis = test_df[feat_groups["visual"]].to_numpy(dtype=np.float32)
    X_test_aud = test_df[feat_groups["audio"]].to_numpy(dtype=np.float32)
    X_test_early = test_df[feat_groups["early_fusion"]].to_numpy(dtype=np.float32)

    p_test_vis = vis_pack["final_model"].predict_proba(X_test_vis)
    p_test_aud = aud_pack["final_model"].predict_proba(X_test_aud)
    p_test_early = early_pack["final_model"].predict_proba(X_test_early)

    w_vis = late_artifacts["mean_visual_weight"]
    p_test_blend = w_vis * p_test_vis + (1.0 - w_vis) * p_test_aud
    p_test_stack = late_artifacts["stacking_meta_model"].predict_proba(
        np.hstack([p_test_vis, p_test_aud])
    )

    heldout_test_results = {
        "exp_1a_visual_only": _compute_classification_metrics(
            y_test, np.argmax(p_test_vis, axis=1), class_names
        ),
        "exp_1b_audio_only": _compute_classification_metrics(
            y_test, np.argmax(p_test_aud, axis=1), class_names
        ),
        "exp_1c_early_fusion": _compute_classification_metrics(
            y_test, np.argmax(p_test_early, axis=1), class_names
        ),
        "exp_1d_late_fusion_weighted": _compute_classification_metrics(
            y_test, np.argmax(p_test_blend, axis=1), class_names
        ),
        "exp_1d_late_fusion_stacking": _compute_classification_metrics(
            y_test, np.argmax(p_test_stack, axis=1), class_names
        ),
    }

    early_importance = compute_grouped_feature_importance(
        early_pack["final_model"],
        feat_groups["early_fusion"],
        X_sample=dev_df[feat_groups["early_fusion"]]
        .iloc[: min(200, len(dev_df))]
        .to_numpy(dtype=np.float32),
    )

    counts_dev = np.bincount(y_dev, minlength=len(class_names))
    counts_test = np.bincount(y_test, minlength=len(class_names))

    metrics_summary = {
        "scenario": scenario_name,
        "allowed_intensities": list(allowed_intensities),
        "n_samples_total": int(len(df)),
        "n_samples_dev": int(len(dev_df)),
        "n_samples_heldout_test": int(len(test_df)),
        "n_actors_total": int(len(np.unique(groups_all))),
        "n_actors_dev": int(len(np.unique(groups_dev))),
        "n_actors_heldout_test": int(len(np.unique(groups_test))),
        "heldout_test_actor_ids": heldout_actor_ids,
        "target": target_col,
        "grouping": grouping,
        "classes": class_names,
        "class_counts_dev": {n: int(c) for n, c in zip(class_names, counts_dev)},
        "class_counts_heldout_test": {n: int(c) for n, c in zip(class_names, counts_test)},
        # Accuracy of always predicting the largest class; compare group results against this.
        "majority_baseline_accuracy_heldout_test": float(counts_test.max() / len(y_test)),
        "calibration_method": cal_method,
        "exp_1a_visual_only": {
            "best_model": vis_pack["best_model_name"],
            "best_params": vis_pack["best_params"],
            "models": vis_pack["dev_cv_models"],
            "calibrated_oof": vis_pack["dev_calibrated_oof_metrics"],
        },
        "exp_1b_audio_only": {
            "best_model": aud_pack["best_model_name"],
            "best_params": aud_pack["best_params"],
            "models": aud_pack["dev_cv_models"],
            "calibrated_oof": aud_pack["dev_calibrated_oof_metrics"],
        },
        "exp_1c_early_fusion": {
            "best_model": early_pack["best_model_name"],
            "best_params": early_pack["best_params"],
            "models": early_pack["dev_cv_models"],
            "calibrated_oof": early_pack["dev_calibrated_oof_metrics"],
        },
        "exp_1d_late_fusion": {
            "base_visual_model": vis_pack["best_model_name"],
            "base_audio_model": aud_pack["best_model_name"],
            "mean_visual_weight": w_vis,
            "models": late_dev_res,
        },
        "heldout_test_results": heldout_test_results,
        "early_fusion_feature_importance": early_importance,
    }

    bundle = {
        "label_encoder": le,
        "classes": class_names,
        "feature_schema": feat_groups,
        "visual_model": vis_pack["final_model"],
        "audio_model": aud_pack["final_model"],
        "early_fusion_model": early_pack["final_model"],
        "late_fusion_meta_model": late_artifacts["stacking_meta_model"],
        "late_fusion_visual_weight": w_vis,
        "grouping": grouping,
        "metrics_summary": metrics_summary,
    }

    if output_dir is not None:
        save_cremad_bundle(bundle, output_dir)
        print(f"[train] Saved complete bundle to {output_dir}", flush=True)
        if ckpt_dir is not None and ckpt_dir.exists():
            shutil.rmtree(ckpt_dir, ignore_errors=True)

    return bundle


def save_cremad_bundle(bundle: dict[str, Any], output_dir: str | Path) -> Path:
    """Persist trained CREMA-D artifacts, feature schema, and JSON metrics."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    joblib.dump(bundle["label_encoder"], out / "label_encoder.joblib")
    joblib.dump(bundle["visual_model"], out / "visual_model.joblib")
    joblib.dump(bundle["audio_model"], out / "audio_model.joblib")
    joblib.dump(bundle["early_fusion_model"], out / "early_fusion_model.joblib")
    joblib.dump(bundle["late_fusion_meta_model"], out / "late_fusion_meta_model.joblib")

    with (out / "feature_schema.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "classes": bundle["classes"],
                "feature_schema": bundle["feature_schema"],
                "late_fusion_visual_weight": bundle["late_fusion_visual_weight"],
                "grouping": bundle.get("grouping"),
            },
            handle,
            indent=2,
        )
    with (out / "metrics_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(bundle["metrics_summary"], handle, indent=2)

    return out


def load_cremad_bundle(model_dir: str | Path) -> dict[str, Any]:
    """Load persisted CREMA-D Classical ML artifacts for inference."""
    src = Path(model_dir)
    with (src / "feature_schema.json").open("r", encoding="utf-8") as handle:
        schema = json.load(handle)

    bundle: dict[str, Any] = {
        "label_encoder": joblib.load(src / "label_encoder.joblib"),
        "classes": schema["classes"],
        "feature_schema": schema["feature_schema"],
        "late_fusion_visual_weight": schema["late_fusion_visual_weight"],
        # Absent in bundles saved before group training existed, which are plain 6-class.
        "grouping": schema.get("grouping"),
        "visual_model": joblib.load(src / "visual_model.joblib"),
        "audio_model": joblib.load(src / "audio_model.joblib"),
        "early_fusion_model": joblib.load(src / "early_fusion_model.joblib"),
        "late_fusion_meta_model": joblib.load(src / "late_fusion_meta_model.joblib"),
    }
    metrics_path = src / "metrics_summary.json"
    if metrics_path.exists():
        with metrics_path.open("r", encoding="utf-8") as handle:
            bundle["metrics_summary"] = json.load(handle)
    return bundle


def predict_fusion_probabilities(
    bundle: dict[str, Any],
    X_vis: np.ndarray,
    X_aud: np.ndarray,
) -> dict[str, np.ndarray]:
    """Class probabilities of a trained bundle for every held-out experiment, in batch."""
    p_vis = bundle["visual_model"].predict_proba(X_vis)
    p_aud = bundle["audio_model"].predict_proba(X_aud)
    w_vis = float(bundle["late_fusion_visual_weight"])
    return {
        "exp_1a_visual_only": p_vis,
        "exp_1b_audio_only": p_aud,
        "exp_1c_early_fusion": bundle["early_fusion_model"].predict_proba(
            np.hstack([X_vis, X_aud])
        ),
        "exp_1d_late_fusion_weighted": w_vis * p_vis + (1.0 - w_vis) * p_aud,
        "exp_1d_late_fusion_stacking": bundle["late_fusion_meta_model"].predict_proba(
            np.hstack([p_vis, p_aud])
        ),
    }


def evaluate_heldout_from_bundle(
    bundle: dict[str, Any],
    features_df: pd.DataFrame,
    training_cfg: dict[str, Any],
    aggregate_to: dict[str, Any] | None = None,
    decision_rule: str = "argmax",
) -> dict[str, Any]:
    """Score a trained bundle on its own held-out actors, optionally collapsing emotions to groups.

    - Plain 6-class bundle: scored per emotion. With `aggregate_to` (a resolved grouping) the
      emotion probabilities are summed per group before argmax.
    - Bundle trained on groups: its probabilities are used as they are.
    - `decision_rule="balanced_prior"` divides probabilities by the dev class prior first, which
      equalizes the decision between groups of different size.

    Scenario, filters and actor split come from the bundle's `metrics_summary`, so each bundle is
    scored on exactly the clips it was held out on. The `arrays` entry carries numpy data for
    bootstrap and plots and is not JSON serializable.
    """
    if decision_rule not in ("argmax", "balanced_prior"):
        raise ValueError("`decision_rule` must be 'argmax' or 'balanced_prior'.")
    own_grouping = bundle.get("grouping")
    if aggregate_to is not None and own_grouping is not None:
        raise ValueError("Bundle is already trained on groups; `aggregate_to` needs a 6-class bundle.")
    ms = bundle.get("metrics_summary") or {}
    if "heldout_test_actor_ids" not in ms:
        raise ValueError("Bundle has no `metrics_summary['heldout_test_actor_ids']` to score on.")

    cv_cfg = training_cfg.get("cv", {})
    group_col = cv_cfg.get("group_col", "actor_id")
    source_col = cv_cfg.get("target_col", "emotion")
    df, _ = _filter_cremad_features(
        features_df,
        training_cfg.get("dataset", {}),
        ms.get("scenario", "all"),
        ms.get("allowed_intensities"),
    )

    heldout_ids = sorted(str(actor) for actor in ms["heldout_test_actor_ids"])
    is_test = df[group_col].astype(str).isin(heldout_ids)
    test_df = df[is_test].reset_index(drop=True)
    dev_df = df[~is_test].reset_index(drop=True)
    found_ids = sorted(test_df[group_col].astype(str).unique().tolist())
    if found_ids != heldout_ids or len(test_df) != ms.get("n_samples_heldout_test", len(test_df)):
        raise ValueError(
            f"Features do not reproduce the bundle's held-out set (expected "
            f"{ms.get('n_samples_heldout_test')} clips from {len(heldout_ids)} actors, found "
            f"{len(test_df)} clips from {len(found_ids)}). Use the parquet and config of the run "
            "that trained this bundle."
        )

    schema = bundle["feature_schema"]
    probs_by_exp = predict_fusion_probabilities(
        bundle,
        test_df[schema["visual"]].to_numpy(dtype=np.float32),
        test_df[schema["audio"]].to_numpy(dtype=np.float32),
    )

    classes = list(bundle["classes"])
    grouping = own_grouping or aggregate_to
    if aggregate_to is not None:
        probs_by_exp = {
            exp: aggregate_probabilities_by_group(p, classes, aggregate_to)[0]
            for exp, p in probs_by_exp.items()
        }
        target_names = sorted(aggregate_to["groups"])
    else:
        target_names = classes

    def to_target_labels(emotions: pd.Series) -> np.ndarray:
        names = emotions.astype(str).str.upper()
        if grouping is not None:
            names = names.map(_emotion_to_group_map(grouping))
        return names.to_numpy()

    index = {name: i for i, name in enumerate(target_names)}
    y_true = np.array([index[name] for name in to_target_labels(test_df[source_col])], dtype=int)
    dev_counts = pd.Series(to_target_labels(dev_df[source_col])).value_counts()
    dev_prior = np.array([dev_counts.get(name, 0) for name in target_names], dtype=np.float64)
    dev_prior = dev_prior / dev_prior.sum()

    if decision_rule == "balanced_prior":
        probs_by_exp = {
            exp: adjust_probabilities_to_prior(p, dev_prior) for exp, p in probs_by_exp.items()
        }

    y_pred = {exp: np.argmax(p, axis=1) for exp, p in probs_by_exp.items()}
    results = {
        exp: _compute_classification_metrics(y_true, pred, target_names)
        for exp, pred in y_pred.items()
    }

    emotions = test_df[source_col].astype(str).str.upper().to_numpy()
    emotion_to_predicted: dict[str, dict[str, dict[str, int]]] = {}
    for exp, pred in y_pred.items():
        table = pd.crosstab(emotions, np.array(target_names)[pred]).reindex(
            columns=target_names, fill_value=0
        )
        emotion_to_predicted[exp] = {
            emo: {name: int(val) for name, val in row.items()} for emo, row in table.iterrows()
        }

    counts = np.bincount(y_true, minlength=len(target_names))
    return {
        "classes": target_names,
        "scenario": ms.get("scenario", "all"),
        "decision_rule": decision_rule,
        "n_test": int(len(y_true)),
        "n_test_actors": len(heldout_ids),
        "heldout_test_actor_ids": heldout_ids,
        "class_counts_test": {n: int(c) for n, c in zip(target_names, counts)},
        "majority_baseline_accuracy": float(counts.max() / len(y_true)),
        "dev_class_prior": {n: float(p) for n, p in zip(target_names, dev_prior)},
        "results": results,
        "emotion_to_predicted_class": emotion_to_predicted,
        "arrays": {
            "y_true": y_true,
            "actor_ids": test_df[group_col].astype(str).to_numpy(),
            "emotions": emotions,
            "y_pred": y_pred,
        },
    }


def _confusion_summary(cm: np.ndarray) -> dict[str, np.ndarray]:
    """Accuracy, balanced accuracy and macro-F1 from confusion matrices shaped `(..., K, K)`."""
    cm = np.asarray(cm, dtype=np.float64)
    tp = np.diagonal(cm, axis1=-2, axis2=-1)
    support = cm.sum(axis=-1)
    predicted = cm.sum(axis=-2)
    with np.errstate(divide="ignore", invalid="ignore"):
        recall = np.where(support > 0, tp / support, np.nan)
        precision = np.where(predicted > 0, tp / predicted, 0.0)
        denom = precision + recall
        f1 = np.where(denom > 0, 2.0 * precision * recall / denom, 0.0)
    f1 = np.where(support > 0, f1, np.nan)
    return {
        "accuracy": tp.sum(axis=-1) / cm.sum(axis=(-2, -1)),
        "balanced_accuracy": np.nanmean(recall, axis=-1),
        "macro_f1": np.nanmean(f1, axis=-1),
    }


def bootstrap_actor_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    actor_ids: np.ndarray,
    n_classes: int,
    y_pred_other: np.ndarray | None = None,
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Percentile CI of accuracy, balanced accuracy and macro-F1 from resampling whole actors.

    Clips of one actor are correlated, so actors (not clips) are the resampling unit. With
    `y_pred_other`, the paired difference `y_pred - y_pred_other` is summarized as well, using
    the same actor draws for both prediction sets.
    """
    y_true = np.asarray(y_true, dtype=np.int64)
    y_pred = np.asarray(y_pred, dtype=np.int64)
    actor_ids = np.asarray(actor_ids).astype(str)
    if not (len(y_true) == len(y_pred) == len(actor_ids)):
        raise ValueError("`y_true`, `y_pred` and `actor_ids` must have the same length.")
    if y_pred_other is not None and len(y_pred_other) != len(y_true):
        raise ValueError("`y_pred_other` must have the same length as `y_true`.")

    actors, actor_idx = np.unique(actor_ids, return_inverse=True)
    n_actors = len(actors)
    if n_actors < 2:
        raise ValueError("Bootstrap needs at least two actors.")

    rng = np.random.default_rng(seed)
    draws = rng.integers(0, n_actors, size=(n_boot, n_actors))
    weights = np.stack([np.bincount(d, minlength=n_actors) for d in draws])

    def summarize(pred: np.ndarray) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
        flat = (actor_idx * n_classes + y_true) * n_classes + np.asarray(pred, dtype=np.int64)
        per_actor_cm = np.bincount(flat, minlength=n_actors * n_classes * n_classes).reshape(
            n_actors, n_classes, n_classes
        )
        point = _confusion_summary(per_actor_cm.sum(axis=0))
        boot = _confusion_summary(np.tensordot(weights, per_actor_cm, axes=([1], [0])))
        return point, boot

    metrics = ("accuracy", "balanced_accuracy", "macro_f1")
    quantiles = [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)]

    def interval(values: np.ndarray) -> list[float]:
        return [float(v) for v in np.nanpercentile(values, quantiles)]

    point_a, boot_a = summarize(y_pred)
    out: dict[str, Any] = {
        "n_actors": int(n_actors),
        "n_boot": int(n_boot),
        "alpha": float(alpha),
        "point": {m: float(point_a[m]) for m in metrics},
        "ci": {m: interval(boot_a[m]) for m in metrics},
    }
    if y_pred_other is not None:
        point_b, boot_b = summarize(y_pred_other)
        out["point_other"] = {m: float(point_b[m]) for m in metrics}
        out["ci_other"] = {m: interval(boot_b[m]) for m in metrics}
        out["diff_point"] = {m: float(point_a[m] - point_b[m]) for m in metrics}
        out["diff_ci"] = {m: interval(boot_a[m] - boot_b[m]) for m in metrics}
    return out


def _safe_float(val: Any) -> float:
    """Convert scalar to float, returning NaN for None/NA values."""
    if val is None or pd.isna(val):
        return float("nan")
    return float(val)


def predict_emotion_with_fallback(
    feature_row: pd.Series | dict[str, Any],
    bundle: dict[str, Any],
    fusion_mode: str = "late_fusion_weighted",
    min_speech_ratio: float = 0.40,
    min_speech_sec: float = 1.5,
    neutral_margin_tau: float = 0.45,
) -> dict[str, Any]:
    """Predict emotion with VAD-silence visual fallback and Neutral Calibration Margin."""
    row = pd.Series(feature_row) if isinstance(feature_row, dict) else feature_row
    schema = bundle["feature_schema"]
    classes: list[str] = list(bundle["classes"])

    vis_cols = schema["visual"]
    aud_cols = schema["audio"]
    X_vis = np.array([[_safe_float(row.get(c, np.nan)) for c in vis_cols]], dtype=np.float32)

    active_speech_ratio = _safe_float(row.get("active_speech_ratio", 0.0))
    if not np.isfinite(active_speech_ratio):
        active_speech_ratio = 0.0
    active_speech_sec = _safe_float(row.get("active_speech_sec", np.nan))
    audio_valid = bool(row.get("audio_valid", False))

    enough_speech_sec = True if not np.isfinite(active_speech_sec) else active_speech_sec >= min_speech_sec
    can_use_audio = audio_valid and active_speech_ratio >= min_speech_ratio and enough_speech_sec

    if can_use_audio:
        X_aud = np.array([[_safe_float(row.get(c, np.nan)) for c in aud_cols]], dtype=np.float32)
        if fusion_mode == "early_fusion":
            X_early = np.hstack([X_vis, X_aud])
            probs = bundle["early_fusion_model"].predict_proba(X_early)[0]
            mode_used = "early_fusion"
        elif fusion_mode == "late_fusion_stacking":
            p_vis = bundle["visual_model"].predict_proba(X_vis)
            p_aud = bundle["audio_model"].predict_proba(X_aud)
            probs = bundle["late_fusion_meta_model"].predict_proba(np.hstack([p_vis, p_aud]))[0]
            mode_used = "late_fusion_stacking"
        elif fusion_mode in ("late_fusion_weighted", "late_fusion"):
            w_vis = float(bundle.get("late_fusion_visual_weight", 0.5))
            p_vis = bundle["visual_model"].predict_proba(X_vis)[0]
            p_aud = bundle["audio_model"].predict_proba(X_aud)[0]
            probs = w_vis * p_vis + (1.0 - w_vis) * p_aud
            mode_used = "late_fusion_weighted"
        else:
            raise ValueError(
                f"Unsupported fusion_mode '{fusion_mode}'. "
                "Expected 'late_fusion_stacking', 'late_fusion_weighted', or 'early_fusion'."
            )
    else:
        probs = bundle["visual_model"].predict_proba(X_vis)[0]
        mode_used = "visual_fallback"

    prob_map = {cls: float(p) for cls, p in zip(classes, probs)}
    raw_emotion = max(prob_map, key=prob_map.get)

    non_neu_probs = [p for cls, p in prob_map.items() if cls != "NEU"]
    max_non_neu = max(non_neu_probs) if non_neu_probs else 0.0

    neutral_margin_applied = False
    if "NEU" in prob_map and max_non_neu < neutral_margin_tau:
        calibrated_emotion = "NEU"
        neutral_margin_applied = raw_emotion != "NEU"
    else:
        calibrated_emotion = raw_emotion

    return {
        "predicted_emotion": calibrated_emotion,
        "raw_argmax_emotion": raw_emotion,
        "mode_used": mode_used,
        "neutral_margin_applied": neutral_margin_applied,
        "probabilities": prob_map,
    }


def predict_emotion_timeline(
    window_rows: Sequence[pd.Series | dict[str, Any]],
    bundle: dict[str, Any],
    fusion_mode: str = "late_fusion_weighted",
    min_speech_ratio: float = 0.40,
    min_speech_sec: float = 1.5,
    neutral_margin_tau: float = 0.45,
    smoothing_kernel_size: int = 3,
) -> list[dict[str, Any]]:
    """Predict and temporally smooth emotion probabilities across sequential sliding windows."""
    raw_preds: list[dict[str, Any]] = []
    for row in window_rows:
        pred = predict_emotion_with_fallback(
            row,
            bundle,
            fusion_mode=fusion_mode,
            min_speech_ratio=min_speech_ratio,
            min_speech_sec=min_speech_sec,
            neutral_margin_tau=neutral_margin_tau,
        )
        row_map = row.to_dict() if isinstance(row, pd.Series) else row
        if "start_sec" in row_map:
            pred["start_sec"] = float(row_map["start_sec"])
        if "end_sec" in row_map:
            pred["end_sec"] = float(row_map["end_sec"])
        raw_preds.append(pred)

    return smooth_window_predictions(
        raw_preds,
        kernel_size=smoothing_kernel_size,
        neutral_margin_tau=neutral_margin_tau,
    )


def evaluate_domain_shift(
    interview_df: pd.DataFrame,
    bundle: dict[str, Any],
    fusion_mode: str = "late_fusion_weighted",
    min_speech_ratio: float = 0.40,
    min_speech_sec: float = 1.5,
    neutral_margin_tau: float = 0.45,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run CREMA-D models on naturalistic interview clips to audit domain shift."""
    preds: list[dict[str, Any]] = []
    for idx, row in interview_df.iterrows():
        out = predict_emotion_with_fallback(
            row,
            bundle,
            fusion_mode=fusion_mode,
            min_speech_ratio=min_speech_ratio,
            min_speech_sec=min_speech_sec,
            neutral_margin_tau=neutral_margin_tau,
        )
        preds.append(
            {
                "row_idx": idx,
                "clip_id": row.get("clip_id", row.get("id", str(idx))),
                "raw_argmax_emotion": out["raw_argmax_emotion"],
                "predicted_emotion": out["predicted_emotion"],
                "mode_used": out["mode_used"],
                "neutral_margin_applied": out["neutral_margin_applied"],
                **{f"prob_{k}": v for k, v in out["probabilities"].items()},
            }
        )

    pred_df = pd.DataFrame(preds)
    summary = {
        "n_clips": int(len(pred_df)),
        "raw_distribution": pred_df["raw_argmax_emotion"].value_counts(normalize=True).to_dict(),
        "calibrated_distribution": pred_df["predicted_emotion"].value_counts(normalize=True).to_dict(),
        "mode_counts": pred_df["mode_used"].value_counts().to_dict(),
        "neutral_margin_shift_rate": float(pred_df["neutral_margin_applied"].mean())
        if not pred_df.empty
        else 0.0,
    }
    return pred_df, summary
