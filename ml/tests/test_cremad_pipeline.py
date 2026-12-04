"""Unit tests for Sprint 1 CREMA-D feature pipeline, CV splitting, calibration, and fallback."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.extractors.audio_opensmile import normalize_audio_rms
from src.extractors.feature_aggregator import (
    aggregate_visual_frames,
    compute_temporal_thirds_deltas,
    iter_sliding_windows,
    smooth_window_predictions,
)
from src.extractors.visual_mediapipe import (
    merge_symmetric_blendshapes,
    rotation_matrix_to_euler_deg,
)
from src.training.cremad_pipeline import (
    assert_no_group_leakage,
    load_cremad_bundle,
    parse_cremad_filename,
    predict_emotion_timeline,
    predict_emotion_with_fallback,
    run_cremad_experiments,
    split_feature_columns,
)


def test_parse_cremad_filename() -> None:
    parsed = parse_cremad_filename("/tmp/VideoFlash/1001_IEO_HAP_LO.flv")
    assert parsed == {
        "clip_id": "1001_IEO_HAP_LO",
        "actor_id": "1001",
        "statement": "IEO",
        "emotion": "HAP",
        "intensity": "LO",
    }

    with_suffix = parse_cremad_filename("1091_dfa_ang_xx_01.mp4")
    assert with_suffix is not None
    assert with_suffix["emotion"] == "ANG"
    assert with_suffix["intensity"] == "XX"

    assert parse_cremad_filename("random_video.mp4") is None
    assert parse_cremad_filename("1001_IEO_XYZ_LO.flv") is None


def test_merge_symmetric_blendshapes() -> None:
    raw = {
        "mouthSmileLeft": 0.8,
        "mouthSmileRight": 0.4,
        "eyeBlinkLeft": 0.1,
        "eyeBlinkRight": 0.3,
        "jawOpen": 0.5,
        "_neutral": 0.2,
    }
    merged = merge_symmetric_blendshapes(raw)
    assert pytest.approx(merged["mouthSmile_avg"]) == 0.6
    assert pytest.approx(merged["eyeBlink_avg"]) == 0.2
    assert pytest.approx(merged["jawOpen"]) == 0.5
    assert pytest.approx(merged["_neutral"]) == 0.2
    assert "mouthSmileLeft" not in merged
    assert "mouthSmileRight" not in merged


def test_rotation_matrix_to_euler_identity() -> None:
    yaw, pitch, roll = rotation_matrix_to_euler_deg(np.eye(4))
    assert pytest.approx(yaw, abs=1e-6) == 0.0
    assert pytest.approx(pitch, abs=1e-6) == 0.0
    assert pytest.approx(roll, abs=1e-6) == 0.0


def test_normalize_audio_rms() -> None:
    t = np.linspace(0, 1.0, 16000, dtype=np.float32)
    quiet = 0.01 * np.sin(2 * np.pi * 440.0 * t)
    normed = normalize_audio_rms(quiet, target_rms=0.08)
    rms_out = float(np.sqrt(np.mean(np.square(normed))))
    assert pytest.approx(rms_out, abs=1e-3) == 0.08
    assert float(np.max(np.abs(normed))) <= 0.99


def test_aggregate_visual_frames_and_empty_faces() -> None:
    empty_df = pd.DataFrame(
        {
            "timestamp_sec": [0.0, 0.1],
            "face_detected": [0.0, 0.0],
            "yaw_deg": [np.nan, np.nan],
            "pitch_deg": [np.nan, np.nan],
            "roll_deg": [np.nan, np.nan],
            "bs_mouthSmile_avg": [np.nan, np.nan],
        }
    )
    empty_agg = aggregate_visual_frames(empty_df)
    assert empty_agg["face_detected_ratio"] == 0.0
    assert np.isnan(empty_agg["vis_bs_mouthSmile_avg_mean"])

    valid_df = pd.DataFrame(
        {
            "timestamp_sec": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5],
            "face_detected": [1.0, 1.0, 1.0, 1.0, 1.0, 0.0],
            "yaw_deg": [0.0, 1.0, 2.0, 3.0, 4.0, np.nan],
            "pitch_deg": [0.0, 0.0, 0.0, 0.0, 0.0, np.nan],
            "roll_deg": [0.0, 0.0, 0.0, 0.0, 0.0, np.nan],
            "bs_mouthSmile_avg": [0.1, 0.2, 0.3, 0.5, 0.7, np.nan],
        }
    )
    agg = aggregate_visual_frames(valid_df)
    assert pytest.approx(agg["face_detected_ratio"]) == 5.0 / 6.0
    assert pytest.approx(agg["vis_bs_mouthSmile_avg_mean"]) == 0.36
    assert agg["head_jitter_rms"] > 0.0

    # `< 6` valid detected frames returns empty temporal-thirds dict cleanly
    assert compute_temporal_thirds_deltas(valid_df, cols=["bs_mouthSmile_avg"]) == {}

    # `>= 6` valid detected frames computes positive last-third minus first-third delta
    long_valid_df = pd.DataFrame(
        {
            "timestamp_sec": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
            "face_detected": [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0],
            "bs_mouthSmile_avg": [0.1, 0.2, 0.3, 0.4, 0.6, 0.8, np.nan],
        }
    )
    deltas = compute_temporal_thirds_deltas(long_valid_df, cols=["bs_mouthSmile_avg"])
    assert deltas["vis_bs_mouthSmile_avg_third_delta"] > 0.0


def test_split_feature_columns_excludes_absolute_pose() -> None:
    df = pd.DataFrame(
        {
            "vis_yaw_deg_mean": [1.0],
            "vis_yaw_deg_min": [-2.0],
            "vis_yaw_deg_max": [3.0],
            "vis_yaw_deg_std": [0.5],
            "vis_pitch_deg_mean": [2.0],
            "vis_pitch_deg_vel_mean": [1.2],
            "vis_roll_deg_max": [5.0],
            "vis_roll_deg_iqr": [0.9],
            "head_jitter_rms": [0.4],
            "vis_bs_mouthSmile_avg_mean": [0.3],
            "egemaps_F0_mean": [15.0],
        }
    )
    cols = split_feature_columns(df)
    for abs_col in (
        "vis_yaw_deg_mean",
        "vis_yaw_deg_min",
        "vis_yaw_deg_max",
        "vis_pitch_deg_mean",
        "vis_roll_deg_max",
    ):
        assert abs_col not in cols["visual"]
    for rel_col in (
        "vis_yaw_deg_std",
        "vis_pitch_deg_vel_mean",
        "vis_roll_deg_iqr",
        "head_jitter_rms",
        "vis_bs_mouthSmile_avg_mean",
    ):
        assert rel_col in cols["visual"]


def test_iter_sliding_windows_and_temporal_smoothing() -> None:
    frame_df = pd.DataFrame(
        {
            "timestamp_sec": np.arange(0.0, 6.0, 0.1),
            "face_detected": np.ones(60),
        }
    )
    wav = np.zeros(16000 * 6, dtype=np.float32)
    windows = list(
        iter_sliding_windows(frame_df, wav, sample_rate=16000, window_sec=4.0, step_sec=1.5)
    )
    assert len(windows) >= 2
    s0, e0, wf0, wa0 = windows[0]
    assert pytest.approx(s0) == 0.0
    assert pytest.approx(e0) == 4.0
    assert len(wf0) == 40
    assert len(wa0) == int(4.0 * 16000)

    # Spike in middle window should be smoothed away by neighbors
    noisy_preds = [
        {"probabilities": {"NEU": 0.8, "HAP": 0.2}, "predicted_emotion": "NEU", "raw_argmax_emotion": "NEU"},
        {"probabilities": {"NEU": 0.4, "HAP": 0.6}, "predicted_emotion": "HAP", "raw_argmax_emotion": "HAP"},
        {"probabilities": {"NEU": 0.8, "HAP": 0.2}, "predicted_emotion": "NEU", "raw_argmax_emotion": "NEU"},
    ]
    smoothed = smooth_window_predictions(noisy_preds, kernel_size=3, neutral_margin_tau=0.45)
    assert smoothed[1]["predicted_emotion"] == "NEU"


def test_assert_no_group_leakage() -> None:
    groups = np.array(["A", "A", "B", "B"])
    assert_no_group_leakage([(np.array([0, 1]), np.array([2, 3]))], groups)
    with pytest.raises(AssertionError):
        assert_no_group_leakage([(np.array([0, 2]), np.array([1, 3]))], groups)


def test_run_cremad_experiments_heldout_calibration_and_fallback(tmp_path: Path) -> None:
    rng = np.random.default_rng(42)
    emotions = ["ANG", "DIS", "FEA", "HAP", "NEU", "SAD"]
    intensities = ["LO", "MD", "HI", "XX"]
    rows = []
    for actor_idx in range(10):
        actor_id = f"10{actor_idx:02d}"
        for emo_idx, emo in enumerate(emotions):
            for rep in range(2):
                intensity = intensities[(emo_idx + rep) % len(intensities)]
                rows.append(
                    {
                        "clip_id": f"{actor_id}_IEO_{emo}_{intensity}",
                        "actor_id": actor_id,
                        "statement": "IEO",
                        "emotion": emo,
                        "intensity": intensity,
                        "face_detected_ratio": 1.0,
                        "audio_valid": True,
                        "active_speech_ratio": 0.75,
                        "active_speech_sec": 2.2,
                        "head_jitter_rms": float(emo_idx * 0.2 + rng.normal(0, 0.05)),
                        "vis_yaw_deg_mean": float(actor_idx * 3.0),  # should be ignored!
                        "vis_bs_mouthSmile_avg_mean": float(
                            (1.0 if emo == "HAP" else 0.1) + rng.normal(0, 0.05)
                        ),
                        "vis_bs_browDown_avg_mean": float(
                            (0.9 if emo == "ANG" else 0.1) + rng.normal(0, 0.05)
                        ),
                        "egemaps_F0semitoneFrom27_5Hz_sma3nz_amean": float(
                            20.0 + emo_idx * 2.0 + rng.normal(0, 0.3)
                        ),
                        "egemaps_loudness_sma3_amean": float(
                            0.5 + emo_idx * 0.15 + rng.normal(0, 0.05)
                        ),
                    }
                )
    df = pd.DataFrame(rows)
    cfg = {
        "dataset": {
            "min_face_detected_ratio": 0.5,
            "intensity_scenarios": {"all": ["LO", "MD", "HI", "XX"], "drop_hi": ["LO", "MD", "XX"]},
        },
        "cv": {
            "heldout_test_size": 0.2,
            "n_splits": 4,
            "group_col": "actor_id",
            "target_col": "emotion",
            "random_state": 42,
        },
        "calibration": {"method": "sigmoid", "inner_splits": 3},
        "models": ["logistic_regression", "random_forest"],
        "param_grids": {
            "logistic_regression": [{"clf__C": 0.5}, {"clf__C": 2.0}],
            "random_forest": [{"clf__n_estimators": 50}],
        },
        "fusion": {"late_fusion_weight_grid_step": 0.25, "stacking_c": 1.0},
    }

    out_dir = tmp_path / "cremad_bundle"
    bundle = run_cremad_experiments(df, cfg, output_dir=out_dir, scenario_name="all")
    ms = bundle["metrics_summary"]
    assert ms["n_actors_dev"] + ms["n_actors_heldout_test"] == ms["n_actors_total"]
    assert "vis_yaw_deg_mean" not in bundle["feature_schema"]["visual"]
    assert "heldout_test_results" in ms
    assert "exp_1a_visual_only" in ms["heldout_test_results"]
    assert "exp_1d_late_fusion_stacking" in ms["heldout_test_results"]
    assert (out_dir / "metrics_summary.json").exists()

    reloaded = load_cremad_bundle(out_dir)

    # Low active_speech_sec (< 1.5s) triggers visual_fallback even when ratio >= 0.40
    short_speech_row = df.iloc[0].to_dict()
    short_speech_row["active_speech_ratio"] = 0.60
    short_speech_row["active_speech_sec"] = 1.0
    fallback_pred = predict_emotion_with_fallback(
        short_speech_row,
        reloaded,
        min_speech_ratio=0.40,
        min_speech_sec=1.5,
        neutral_margin_tau=0.0,
    )
    assert fallback_pred["mode_used"] == "visual_fallback"

    # Active speech defaults to late_fusion_weighted; explicit stacking, early_fusion & high tau work too
    active_row = df.iloc[0].to_dict()
    active_row["active_speech_ratio"] = 0.70
    active_row["active_speech_sec"] = 2.8
    default_weighted_pred = predict_emotion_with_fallback(
        active_row,
        reloaded,
        min_speech_ratio=0.40,
        min_speech_sec=1.5,
        neutral_margin_tau=0.0,
    )
    assert default_weighted_pred["mode_used"] == "late_fusion_weighted"

    explicit_stack_pred = predict_emotion_with_fallback(
        active_row,
        reloaded,
        fusion_mode="late_fusion_stacking",
        min_speech_ratio=0.40,
        min_speech_sec=1.5,
        neutral_margin_tau=0.0,
    )
    assert explicit_stack_pred["mode_used"] == "late_fusion_stacking"

    margin_pred = predict_emotion_with_fallback(
        active_row,
        reloaded,
        fusion_mode="early_fusion",
        min_speech_ratio=0.40,
        min_speech_sec=1.5,
        neutral_margin_tau=0.999,
    )
    assert margin_pred["mode_used"] == "early_fusion"
    assert margin_pred["predicted_emotion"] == "NEU"

    with pytest.raises(ValueError, match="Unsupported fusion_mode"):
        predict_emotion_with_fallback(active_row, reloaded, fusion_mode="invalid_mode")

    timeline = predict_emotion_timeline(
        [active_row, short_speech_row, active_row],
        reloaded,
        smoothing_kernel_size=3,
    )
    assert len(timeline) == 3
