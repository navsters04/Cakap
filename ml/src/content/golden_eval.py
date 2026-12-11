"""Golden Test Set Indonesia event-level evaluator (fillers, pauses, rubric, and tone)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from src.extractors.filler_detector import evaluate_filler_events


def _micro_prf1(tp: int, fp: int, fn: int) -> dict[str, Any]:
    prec = float(tp / (tp + fp)) if (tp + fp) > 0 else 1.0
    rec = float(tp / (tp + fn)) if (tp + fn) > 0 else 1.0
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0.0 else 0.0
    return {
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
    }


def _evaluate_set_prf1(pred_items: Sequence[str], ref_items: Sequence[str]) -> dict[str, float]:
    pred_set = {str(x) for x in pred_items}
    ref_set = {str(x) for x in ref_items}
    tp = len(pred_set & ref_set)
    fp = len(pred_set - ref_set)
    fn = len(ref_set - pred_set)
    return _micro_prf1(tp=tp, fp=fp, fn=fn)


def evaluate_golden_clip_prediction(
    pred_clip: dict[str, Any],
    ref_clip: dict[str, Any],
    tolerance_sec: float = 0.75,
) -> dict[str, Any]:
    """Score one Indonesian Golden Set clip against ground-truth event & rubric annotations."""
    clip_id = str(ref_clip.get("clip_id") or pred_clip.get("clip_id") or "")

    filler_eval = evaluate_filler_events(
        predicted_events=pred_clip.get("filler_events", ()),
        reference_events=ref_clip.get("reference_fillers", ()),
        tolerance_sec=tolerance_sec,
    )

    pause_eval: dict[str, Any] | None = None
    if "reference_long_pauses" in ref_clip:
        pause_eval = evaluate_filler_events(
            predicted_events=pred_clip.get("long_pauses", ()),
            reference_events=ref_clip.get("reference_long_pauses", ()),
            tolerance_sec=tolerance_sec,
        )

    rubric_eval: dict[str, Any] | None = None
    if "reference_rubric_matched" in ref_clip:
        rubric_eval = _evaluate_set_prf1(
            pred_clip.get("rubric_matched", ()),
            ref_clip.get("reference_rubric_matched", ()),
        )

    tone_match: bool | None = None
    if ref_clip.get("reference_emotion_cue") and pred_clip.get("predicted_emotion_cue"):
        tone_match = (
            str(pred_clip["predicted_emotion_cue"]).strip().lower()
            == str(ref_clip["reference_emotion_cue"]).strip().lower()
        )

    return {
        "clip_id": clip_id,
        "filler_metrics": {k: filler_eval[k] for k in ("precision", "recall", "f1", "tp", "fp", "fn")},
        "pause_metrics": pause_eval,
        "rubric_metrics": rubric_eval,
        "emotion_cue_match": tone_match,
    }


def summarize_golden_id_evaluation(
    clip_results: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate event-level micro/macro Precision, Recall, and F1 over the Golden Test Set."""
    if not clip_results:
        return {"n_clips": 0, "filler_micro": {}, "filler_macro": {}}

    f_tp = sum(int(r["filler_metrics"]["tp"]) for r in clip_results)
    f_fp = sum(int(r["filler_metrics"]["fp"]) for r in clip_results)
    f_fn = sum(int(r["filler_metrics"]["fn"]) for r in clip_results)

    summary: dict[str, Any] = {
        "n_clips": len(clip_results),
        "filler_micro": _micro_prf1(f_tp, f_fp, f_fn),
        "filler_macro": {
            "precision": round(float(np.mean([r["filler_metrics"]["precision"] for r in clip_results])), 4),
            "recall": round(float(np.mean([r["filler_metrics"]["recall"] for r in clip_results])), 4),
            "f1": round(float(np.mean([r["filler_metrics"]["f1"] for r in clip_results])), 4),
        },
    }

    pause_rows = [r["pause_metrics"] for r in clip_results if r.get("pause_metrics") is not None]
    if pause_rows:
        summary["long_pause_micro"] = _micro_prf1(
            sum(int(p["tp"]) for p in pause_rows),
            sum(int(p["fp"]) for p in pause_rows),
            sum(int(p["fn"]) for p in pause_rows),
        )

    rubric_rows = [r["rubric_metrics"] for r in clip_results if r.get("rubric_metrics") is not None]
    if rubric_rows:
        summary["rubric_micro"] = _micro_prf1(
            sum(int(x["tp"]) for x in rubric_rows),
            sum(int(x["fp"]) for x in rubric_rows),
            sum(int(x["fn"]) for x in rubric_rows),
        )

    tone_rows = [r["emotion_cue_match"] for r in clip_results if r.get("emotion_cue_match") is not None]
    if tone_rows:
        summary["emotion_cue_accuracy"] = round(float(np.mean([1.0 if m else 0.0 for m in tone_rows])), 4)
        summary["emotion_cue_n_clips"] = len(tone_rows)

    return summary


def load_golden_manifest(manifest_path: str | Path) -> list[dict[str, Any]]:
    """Load Golden Test Set Indonesia JSON manifest (`clip_id`, paths, question, annotations)."""
    src = Path(manifest_path)
    if not src.exists():
        raise FileNotFoundError(f"Golden manifest not found: {src}")
    with src.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise ValueError("Golden manifest root must be a JSON list of clip entries.")
    return data
