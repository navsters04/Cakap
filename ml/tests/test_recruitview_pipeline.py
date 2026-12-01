"""Unit tests for Sprint 2 MediaPipe iris gaze, camera-screen calibration, and RecruitView."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.extractors.gaze_calibration import (
    evaluate_calibrated_eye_contact,
    fit_camera_screen_calibration,
)
from src.extractors.visual_mediapipe import compute_iris_gaze_features
from src.training.recruitview_pipeline import (
    build_recruitview_manifest,
    compute_pairwise_concordance,
    compute_regression_metrics,
    predict_recruitview_summary,
    run_recruitview_experiments,
    split_recruitview_feature_columns,
    summarize_recruitview_manifest,
)


@dataclass
class _Pt:
    x: float
    y: float
    z: float = 0.0


def _make_fake_landmarks(iris_dx: float = 0.0, iris_dy: float = 0.0, eye_open_h: float = 0.03) -> list[_Pt]:
    pts = [_Pt(0.5, 0.5) for _ in range(478)]
    # Right eye (image left): outer=33, inner=133, top=159, bot=145, iris=468
    pts[33] = _Pt(0.30, 0.40)
    pts[133] = _Pt(0.40, 0.40)
    pts[159] = _Pt(0.35, 0.40 - eye_open_h * 0.5)
    pts[145] = _Pt(0.35, 0.40 + eye_open_h * 0.5)
    pts[468] = _Pt(0.35 + iris_dx, 0.40 + iris_dy)

    # Left eye (image right): inner=362, outer=263, top=386, bot=374, iris=473
    pts[362] = _Pt(0.60, 0.40)
    pts[263] = _Pt(0.70, 0.40)
    pts[386] = _Pt(0.65, 0.40 - eye_open_h * 0.5)
    pts[374] = _Pt(0.65, 0.40 + eye_open_h * 0.5)
    pts[473] = _Pt(0.65 + iris_dx, 0.40 + iris_dy)
    return pts


def test_compute_iris_gaze_features_symmetry_and_blink_safety() -> None:
    center = compute_iris_gaze_features(_make_fake_landmarks(0.0, 0.0, eye_open_h=0.03))
    assert pytest.approx(center["gaze_iris_h"], abs=1e-6) == 0.0
    assert pytest.approx(center["gaze_iris_v"], abs=1e-6) == 0.0
    assert pytest.approx(center["eye_aspect_ratio"], abs=1e-6) == 0.30

    shifted = compute_iris_gaze_features(_make_fake_landmarks(0.02, 0.01, eye_open_h=0.03))
    assert shifted["gaze_iris_h"] > 0.15
    assert shifted["gaze_iris_v"] > 0.05

    # Blink: very small eyelid aperture must NOT blow up vertical gaze ratio
    blink = compute_iris_gaze_features(_make_fake_landmarks(0.0, 0.002, eye_open_h=0.001))
    assert np.isfinite(blink["gaze_iris_v"])
    assert blink["eye_aspect_ratio"] < 0.02


def test_camera_screen_calibration_handles_reading_prompt_and_offscreen() -> None:
    cam_df = pd.DataFrame(
        {
            "timestamp_sec": [0.0, 0.2, 0.4, 0.6],
            "face_detected": [1.0, 1.0, 1.0, 1.0],
            "yaw_deg": [0.0, 1.0, -1.0, 0.5],
            "pitch_deg": [0.0, 0.5, -0.5, 0.0],
            "gaze_iris_h": [0.0, 0.01, -0.01, 0.0],
            "gaze_iris_v": [0.0, 0.0, 0.01, 0.0],
            "bs_eyeLookDown_avg": [0.10, 0.12, 0.11, 0.10],
        }
    )
    # Candidate looks at question prompt center below webcam (negative pitch convention test too)
    screen_df = pd.DataFrame(
        {
            "timestamp_sec": [0.0, 0.2, 0.4, 0.6],
            "face_detected": [1.0, 1.0, 1.0, 1.0],
            "yaw_deg": [0.0, 1.0, 0.0, -1.0],
            "pitch_deg": [-7.0, -7.5, -6.8, -7.2],
            "gaze_iris_h": [0.0, 0.0, 0.01, -0.01],
            "gaze_iris_v": [0.05, 0.06, 0.05, 0.05],
            "bs_eyeLookDown_avg": [0.28, 0.30, 0.29, 0.27],
        }
    )
    cal = fit_camera_screen_calibration(cam_df, screen_df)
    assert cal["calibration_valid"] is True
    assert cal["bounds"]["down_pitch_is_positive"] is False

    # Interview answer: first 1.0s reading prompt (on target!), then 1.5s looking far down (cheat sheet)
    times = np.arange(0.0, 2.5, 0.1)
    n = len(times)
    is_cheat = times >= 1.0
    ans_df = pd.DataFrame(
        {
            "timestamp_sec": times,
            "face_detected": np.ones(n),
            "yaw_deg": np.zeros(n),
            "pitch_deg": np.where(is_cheat, -25.0, -6.5),
            "gaze_iris_h": np.zeros(n),
            "gaze_iris_v": np.where(is_cheat, 0.25, 0.04),
            "bs_eyeLookDown_avg": np.where(is_cheat, 0.70, 0.28),
        }
    )
    res = evaluate_calibrated_eye_contact(ans_df, calibration_profile=cal, min_offscreen_sec=1.0)
    assert 0.35 <= res["calibrated_eye_contact_ratio"] <= 0.45
    assert res["look_down_ratio"] >= 0.55
    assert len(res["off_screen_segments"]) == 1
    assert res["off_screen_segments"][0]["reason"] == "looking_down"
    assert res["off_screen_segments"][0]["start_sec"] >= 0.9


def test_build_recruitview_manifest_aliases_and_eda(tmp_path: Path) -> None:
    clips_dir = tmp_path / "videos"
    clips_dir.mkdir(parents=True)
    (clips_dir / "u1_q1.mp4").write_bytes(b"fake")
    meta = pd.DataFrame(
        [
            {
                "id": "c1",
                "file_name": {"path": "videos/u1_q1.mp4"},
                "user_no": 101,
                "duration": "Short",
                "video_quality": "High",
                "speaking_skills": 0.42,
                "confidence_score": 0.15,
                "facial_expression": 0.30,
                "overall_performance": 0.25,
                "transcript": "Saya mengerjakan sistem backend.",
            }
        ]
    )
    meta.to_json(tmp_path / "metadata.jsonl", orient="records", lines=True)

    manifest = build_recruitview_manifest(tmp_path)
    assert manifest.loc[0, "Speaking Skills"] == pytest.approx(0.42)
    assert Path(manifest.loc[0, "video_path"]).exists()
    summary = summarize_recruitview_manifest(manifest)
    assert summary["n_existing_videos"] == 1
    assert summary["n_unique_users"] == 1


def test_split_recruitview_feature_columns_excludes_raw_counts() -> None:
    df = pd.DataFrame(
        {
            "total_frames": [100.0],
            "audio_duration_sec": [10.0],
            "active_speech_sec": [7.5],
            "long_pause_count": [1.0],
            "vis_yaw_deg_mean": [2.0],
            "vis_yaw_deg_std": [1.5],
            "vis_gaze_iris_h_mean": [0.02],
            "uncalibrated_center_gaze_ratio": [0.85],
            "long_pause_per_min": [6.0],
            "speech_segment_per_min": [18.0],
            "vis_bs_mouthSmile_avg_third_delta": [0.12],
            "egemaps_loudness_sma3_amean": [0.5],
        }
    )
    cols = split_recruitview_feature_columns(df)
    all_cols = set(cols["all_features"])
    for blocked in ("total_frames", "audio_duration_sec", "active_speech_sec", "long_pause_count", "vis_yaw_deg_mean"):
        assert blocked not in all_cols
    for required in (
        "vis_yaw_deg_std",
        "vis_gaze_iris_h_mean",
        "uncalibrated_center_gaze_ratio",
        "long_pause_per_min",
        "speech_segment_per_min",
        "vis_bs_mouthSmile_avg_third_delta",
        "egemaps_loudness_sma3_amean",
    ):
        assert required in all_cols


def test_pairwise_concordance_and_constant_spearman() -> None:
    y = np.array([1.0, 2.0, 3.0, 4.0])
    assert compute_pairwise_concordance(y, y) == pytest.approx(1.0)
    const_m = compute_regression_metrics(y, np.array([2.5, 2.5, 2.5, 2.5]))
    assert const_m["spearman_rho"] == 0.0
    assert const_m["pairwise_concordance"] == pytest.approx(0.5)


def test_run_recruitview_experiments_baselines_shap_and_percentiles(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    rows = []
    for u in range(12):
        for q in range(4):
            smile = float(rng.uniform(0.0, 1.0))
            speech_r = float(rng.uniform(0.4, 0.95))
            pause_pm = float(rng.uniform(0.0, 6.0))
            jitter = float(rng.uniform(0.5, 5.0))
            f0_std = float(rng.uniform(0.05, 0.4))
            gaze_c = float(rng.uniform(0.5, 0.98))
            score = 2.0 * smile + 1.5 * speech_r - 0.3 * pause_pm + 0.5 * gaze_c + float(rng.normal(0, 0.05))
            rows.append(
                {
                    "clip_id": f"u{u}_q{q}",
                    "user_no": f"user_{u}",
                    "face_detected_ratio": 0.95,
                    "audio_valid": True,
                    "extract_error": "",
                    "active_speech_ratio": speech_r,
                    "long_pause_per_min": pause_pm,
                    "speech_segment_per_min": 14.0,
                    "head_jitter_rms": jitter,
                    "vis_bs_mouthSmile_avg_mean": smile,
                    "vis_gaze_iris_h_mean": float(rng.normal(0, 0.03)),
                    "uncalibrated_center_gaze_ratio": gaze_c,
                    "vis_bs_mouthSmile_avg_third_delta": float(rng.normal(0, 0.1)),
                    "egemaps_F0semitoneFrom27_5Hz_sma3nz_stddevNorm": f0_std,
                    "Speaking Skills": score,
                    "Confidence Score": score * 0.8 + 0.1,
                }
            )
    df = pd.DataFrame(rows)
    cfg = {
        "dataset": {
            "target_cols": ["Speaking Skills", "Confidence Score"],
            "min_face_detected_ratio": 0.4,
            "require_audio_valid": True,
        },
        "cv": {"heldout_test_size": 0.2, "n_splits": 4, "group_col": "user_no", "random_state": 42},
        "baselines": {
            "min_spearman_gain_over_ridge": 0.03,
            "handcrafted_5_features": [
                "active_speech_ratio",
                "long_pause_per_min",
                "head_jitter_rms",
                "vis_bs_mouthSmile_avg_mean",
                "egemaps_F0semitoneFrom27_5Hz_sma3nz_stddevNorm",
            ],
        },
        "models": ["ridge", "random_forest"],
        "param_grids": {
            "ridge": [{"reg__alpha": 1.0}],
            "random_forest": [{"reg__n_estimators": 40, "reg__max_depth": 6}],
        },
        "interpretability": {"shap_max_samples": 30, "top_k_features": 5},
    }

    out_dir = tmp_path / "rv_bundle"
    bundle = run_recruitview_experiments(df, cfg, output_dir=out_dir)
    ms = bundle["metrics_summary"]
    assert ms["n_users_dev"] + ms["n_users_heldout_test"] == ms["n_users_total"]
    assert "dummy_mean" in ms["targets"]["Speaking Skills"]["heldout_test_results"]
    assert "ridge_5_handcrafted" in ms["targets"]["Speaking Skills"]["heldout_test_results"]
    assert (out_dir / "metrics_summary.json").exists()

    summary_out = predict_recruitview_summary(df.iloc[0], bundle)
    assert summary_out["role"] == "relative_percentile_index_only"
    assert 0.0 <= summary_out["targets"]["Speaking Skills"]["percentile_0_100"] <= 100.0
