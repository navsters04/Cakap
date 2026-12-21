"""Compare CREMA-D audio feature sets: eGeMAPSv02 vs WavLM embeddings vs hybrid.

Keeps the classical ML classifier identical across runs so the only thing that
changes is the audio feature representation, then reports the held-out metrics
of the audio-only and fusion experiments for each representation.
"""

from __future__ import annotations

import gc
from pathlib import Path
from typing import Any, Sequence

import pandas as pd

from src.training.cremad_pipeline import (
    is_complete_cremad_bundle,
    load_cremad_bundle,
    resolve_emotion_grouping,
    run_cremad_experiments,
    split_feature_columns,
)

RUN_NAMES = ("egemaps", "wavlm", "hybrid")


def _coverage(features_df: pd.DataFrame, wavlm_df: pd.DataFrame) -> dict[str, Any]:
    """Report how many clips got WavLM features after dropping failed rows."""
    total = int(len(features_df))
    if wavlm_df is None or wavlm_df.empty:
        return {"total": total, "with_wavlm": 0, "coverage": 0.0}
    w = wavlm_df.copy()
    if "wavlm_error" in w.columns:
        w = w[w["wavlm_error"].fillna("") == ""]
    have = len(set(features_df["clip_id"].astype(str)) & set(w["clip_id"].astype(str)))
    return {"total": total, "with_wavlm": int(have), "coverage": float(have / total) if total else 0.0}


def _can_resume_bundle(
    out_dir: Path,
    expected_frame: pd.DataFrame,
    scenario_name: str,
    training_cfg: dict[str, Any],
) -> dict[str, Any] | None:
    """Load an existing completed bundle when its scenario, grouping, models, and schema match."""
    if not is_complete_cremad_bundle(out_dir):
        return None
    try:
        bundle = load_cremad_bundle(out_dir)
    except Exception:  # noqa: BLE001
        return None
    ms = bundle.get("metrics_summary") or {}
    if ms.get("scenario") != scenario_name:
        return None
    if ms.get("grouping") != resolve_emotion_grouping(training_cfg.get("grouping")):
        return None
    expected_models = training_cfg.get("models")
    if expected_models:
        saved_models = set((ms.get("exp_1a_visual_only") or {}).get("models", {}).keys())
        if saved_models != set(expected_models):
            return None
    expected_schema = split_feature_columns(expected_frame)
    saved_schema = bundle.get("feature_schema") or {}
    if saved_schema.get("audio") != expected_schema["audio"]:
        return None
    if saved_schema.get("visual") != expected_schema["visual"]:
        return None
    return bundle


def compare_audio_feature_sets(
    features_df: pd.DataFrame,
    wavlm_df: pd.DataFrame | None,
    training_cfg: dict[str, Any],
    output_base_dir: str | Path | None = None,
    scenario_name: str = "all",
    model_names: Sequence[str] | None = None,
    runs: Sequence[str] = RUN_NAMES,
    save: bool = True,
    resume: bool = True,
) -> dict[str, Any]:
    """Train the same pipeline on `egemaps`, `wavlm`, and `hybrid` audio features.

    `features_df` is the standard CREMA-D features Parquet; `wavlm_df` is the
    output of `extract_wavlm_embeddings_for_manifest` (may be `None` to skip).
    When `resume=True` and `output_base_dir` is set, completed runs under
    `audio_<name>/` are reloaded directly and in-progress runs checkpoint each
    modality (`visual`, `audio`, `early_fusion`) under `audio_<name>/.checkpoints/`.
    Returns `{"coverage": ..., "results": {run_name: bundle}}`.
    """
    coverage = _coverage(features_df, wavlm_df)

    merged = features_df
    if wavlm_df is not None and not wavlm_df.empty:
        w = wavlm_df.copy()
        if "wavlm_error" in w.columns:
            w = w[w["wavlm_error"].fillna("") == ""]
        w = w.drop(columns=[c for c in ("wavlm_error",) if c in w.columns])
        merged = features_df.merge(w, on="clip_id", how="left")

    egemaps_cols = [c for c in merged.columns if c.startswith("egemaps_")]
    wavlm_cols = [c for c in merged.columns if c.startswith("wavlm_")]

    run_frames: dict[str, pd.DataFrame] = {}
    if "egemaps" in runs:
        frame = merged.drop(columns=wavlm_cols) if wavlm_cols else merged
        if egemaps_cols:
            run_frames["egemaps"] = frame
    if "wavlm" in runs and wavlm_cols:
        run_frames["wavlm"] = merged.drop(columns=egemaps_cols) if egemaps_cols else merged
    if "hybrid" in runs and wavlm_cols and egemaps_cols:
        run_frames["hybrid"] = merged

    if not run_frames:
        raise ValueError("No runnable configuration: need WavLM and/or eGeMAPS columns.")

    cfg = dict(training_cfg)
    if model_names:
        cfg = {**cfg, "models": list(model_names)}

    results: dict[str, Any] = {}
    for name, frame in run_frames.items():
        out_dir = (Path(output_base_dir) / f"audio_{name}") if (output_base_dir and save) else None
        if resume and out_dir is not None:
            resumed = _can_resume_bundle(
                out_dir, frame, scenario_name=scenario_name, training_cfg=cfg
            )
            if resumed is not None:
                print(f"[compare] Loaded completed run 'audio_{name}' from {out_dir}", flush=True)
                results[name] = resumed
                continue

        print(f"[compare] Running 'audio_{name}'...", flush=True)
        results[name] = run_cremad_experiments(
            frame,
            cfg,
            output_dir=out_dir,
            scenario_name=scenario_name,
            resume=bool(resume and out_dir is not None),
        )
        gc.collect()

    return {"coverage": coverage, "results": results}


def summarize_audio_comparison(comparison: dict[str, Any]) -> pd.DataFrame:
    """Build a compact held-out comparison table across audio feature sets."""
    rows = []
    for name, bundle in comparison.get("results", {}).items():
        ms = bundle["metrics_summary"]
        held = ms["heldout_test_results"]

        def cell(exp: str, key: str) -> float:
            return float(held.get(exp, {}).get(key, float("nan")))

        rows.append(
            {
                "audio_features": name,
                "audio_only_acc": cell("exp_1b_audio_only", "accuracy"),
                "audio_only_macro_f1": cell("exp_1b_audio_only", "macro_f1"),
                "visual_only_acc": cell("exp_1a_visual_only", "accuracy"),
                "early_fusion_acc": cell("exp_1c_early_fusion", "accuracy"),
                "late_weighted_acc": cell("exp_1d_late_fusion_weighted", "accuracy"),
                "late_stacking_acc": cell("exp_1d_late_fusion_stacking", "accuracy"),
                "early_fusion_macro_f1": cell("exp_1c_early_fusion", "macro_f1"),
                "late_stacking_macro_f1": cell("exp_1d_late_fusion_stacking", "macro_f1"),
            }
        )
    return pd.DataFrame(rows).sort_values("audio_features").reset_index(drop=True)
