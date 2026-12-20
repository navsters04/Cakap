"""Unit tests for the WavLM embedding extractor and its pipeline integration."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.extractors.audio_wavlm import (
    WavLMEmbeddingExtractor,
    embedding_feature_names,
    summarize_hidden_states,
)
from src.training import cremad_audio_compare, cremad_pipeline
from src.training.cremad_audio_compare import compare_audio_feature_sets
from src.training.cremad_pipeline import (
    VALID_EMOTIONS,
    is_complete_cremad_bundle,
    run_cremad_experiments,
    split_feature_columns,
)


class _FakeWavLMModel:
    """Stand-in encoder returning fixed hidden states shaped (1, T, D)."""

    def __init__(self, n_layers: int = 13, n_frames: int = 7, hidden_size: int = 4) -> None:
        self.hidden_states = tuple(
            np.full((1, n_frames, hidden_size), fill_value=float(layer), dtype=np.float32)
            for layer in range(n_layers)
        )

    def __call__(self, *args, **kwargs):  # noqa: D401 - fake callable
        return SimpleNamespace(hidden_states=self.hidden_states)


class _FakeFeatureExtractor:
    def __call__(self, wav, sampling_rate: int = 16000, return_tensors: str = "pt", **kwargs):
        return {"input_values": np.asarray(wav, dtype=np.float32)[None, :]}


def test_summarize_hidden_states_shape_and_values() -> None:
    hidden = tuple(
        np.full((1, 5, 3), fill_value=float(layer), dtype=np.float32) for layer in range(4)
    )
    vec = summarize_hidden_states(hidden, layers=[1], pooling=["mean", "std"])
    assert vec.shape == (6,)  # 2 stats * 1 layer * 3 features
    assert np.allclose(vec[:3], 1.0)
    assert np.allclose(vec[3:], 0.0)  # constant over time -> std 0


def test_summarize_hidden_states_rejects_bad_layer() -> None:
    hidden = tuple(np.zeros((1, 5, 3), dtype=np.float32) for _ in range(3))
    with pytest.raises(IndexError):
        summarize_hidden_states(hidden, layers=[5], pooling=["mean"])
    with pytest.raises(ValueError):
        summarize_hidden_states(hidden, layers=[0], pooling=["median"])


def test_embedding_feature_names_order_and_length() -> None:
    names = embedding_feature_names(layers=[6, 12], pooling=["mean", "std"], hidden_size=2)
    assert names == [
        "wavlm_6_mean_0000",
        "wavlm_6_mean_0001",
        "wavlm_12_mean_0000",
        "wavlm_12_mean_0001",
        "wavlm_6_std_0000",
        "wavlm_6_std_0001",
        "wavlm_12_std_0000",
        "wavlm_12_std_0001",
    ]


def test_extractor_injected_fake_model_returns_named_vector() -> None:
    extractor = WavLMEmbeddingExtractor(
        layers=[12],
        pooling=["mean", "std"],
        model=_FakeWavLMModel(n_layers=13, n_frames=6, hidden_size=4),
        feature_extractor=_FakeFeatureExtractor(),
    )
    wav = np.zeros(16000, dtype=np.float32)
    feats = extractor.extract_embedding(wav, sample_rate=16000)
    assert len(feats) == 2 * 1 * 4
    assert all(name.startswith("wavlm_12_") for name in feats)
    assert feats["wavlm_12_mean_0000"] == pytest.approx(12.0)


def test_extractor_from_config_uses_configured_layers() -> None:
    cfg = {
        "wavlm": {
            "model_name": "microsoft/wavlm-base-plus",
            "layers": [3],
            "pooling": ["mean"],
            "device": "cpu",
        }
    }
    extractor = WavLMEmbeddingExtractor.from_config(
        cfg,
        model=_FakeWavLMModel(n_layers=5, n_frames=6, hidden_size=3),
        feature_extractor=_FakeFeatureExtractor(),
    )
    feats = extractor.extract_embedding(np.zeros(8000, dtype=np.float32), sample_rate=16000)
    assert len(feats) == 3
    assert feats["wavlm_3_mean_0002"] == pytest.approx(3.0)


def test_split_feature_columns_includes_wavlm_in_audio_and_fusion() -> None:
    df = pd.DataFrame(
        {
            "egemaps_loudness_sma3_amean": [0.5],
            "wavlm_12_mean_0000": [0.1],
            "wavlm_12_std_0001": [0.2],
            "vis_bs_mouthSmile_avg_mean": [0.3],
            "head_jitter_rms": [0.4],
        }
    )
    cols = split_feature_columns(df)
    assert "wavlm_12_mean_0000" in cols["audio"]
    assert "egemaps_loudness_sma3_amean" in cols["audio"]
    assert "wavlm_12_std_0001" in cols["early_fusion"]
    assert "vis_bs_mouthSmile_avg_mean" in cols["visual"]


def _synthetic_compare_frames(n_actors: int = 8) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    rng = np.random.default_rng(11)
    feat_rows = []
    wavlm_rows = []
    for a in range(n_actors):
        actor_id = f"10{a:02d}"
        for e_idx, emo in enumerate(VALID_EMOTIONS):
            clip_id = f"{actor_id}_IEO_{emo}_LO"
            feat_rows.append(
                {
                    "clip_id": clip_id,
                    "actor_id": actor_id,
                    "emotion": emo,
                    "intensity": "LO",
                    "face_detected_ratio": 1.0,
                    "audio_valid": True,
                    "vis_bs_mouthSmile_avg_mean": float((1.0 if emo == "HAP" else 0.1) + rng.normal(0, 0.05)),
                    "egemaps_F0_mean": float(20.0 + e_idx + rng.normal(0, 0.2)),
                }
            )
            wavlm_rows.append(
                {
                    "clip_id": clip_id,
                    "wavlm_12_mean_0000": float(e_idx * 0.5 + rng.normal(0, 0.1)),
                    "wavlm_12_std_0000": float(0.2 + e_idx * 0.1 + rng.normal(0, 0.05)),
                    "wavlm_error": "",
                }
            )
    cfg = {
        "dataset": {
            "min_face_detected_ratio": 0.5,
            "intensity_scenarios": {"all": ["LO", "MD", "HI", "XX"]},
        },
        "cv": {
            "heldout_test_size": 0.25,
            "n_splits": 3,
            "group_col": "actor_id",
            "target_col": "emotion",
            "random_state": 42,
        },
        "calibration": {"method": "sigmoid", "inner_splits": 2},
        "models": ["logistic_regression"],
        "param_grids": {"logistic_regression": [{"clf__C": 1.0}]},
        "fusion": {"late_fusion_weight_grid_step": 0.5, "stacking_c": 1.0},
    }
    return pd.DataFrame(feat_rows), pd.DataFrame(wavlm_rows), cfg


def test_modality_checkpoints_resume_and_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    features_df, wavlm_df, cfg = _synthetic_compare_frames()
    merged = features_df.merge(wavlm_df.drop(columns=["wavlm_error"]), on="clip_id", how="left")
    out_dir = tmp_path / "audio_hybrid"
    ckpt_dir = out_dir / ".checkpoints"

    real_cv = cremad_pipeline._run_tuned_cv_for_modality
    calls_first: list[int] = []

    def _fail_on_third(*args, **kwargs):
        calls_first.append(args[0].shape[1])
        if len(calls_first) == 3:
            raise RuntimeError("Simulated Colab disconnect during early_fusion")
        return real_cv(*args, **kwargs)

    monkeypatch.setattr(cremad_pipeline, "_run_tuned_cv_for_modality", _fail_on_third)
    with pytest.raises(RuntimeError, match="Simulated Colab disconnect"):
        run_cremad_experiments(merged, cfg, output_dir=out_dir, scenario_name="all", resume=True)

    assert (ckpt_dir / "visual.joblib").is_file()
    assert (ckpt_dir / "audio.joblib").is_file()
    assert not (ckpt_dir / "early_fusion.joblib").exists()
    assert not is_complete_cremad_bundle(out_dir)

    calls_resume: list[int] = []

    def _track_resume(*args, **kwargs):
        calls_resume.append(args[0].shape[1])
        return real_cv(*args, **kwargs)

    monkeypatch.setattr(cremad_pipeline, "_run_tuned_cv_for_modality", _track_resume)
    bundle = run_cremad_experiments(merged, cfg, output_dir=out_dir, scenario_name="all", resume=True)

    # Visual and audio loaded from checkpoint; only early_fusion (3 cols: 1 vis + 2 wavlm + 1 egemaps = 4) ran.
    assert calls_resume == [4]
    assert is_complete_cremad_bundle(out_dir)
    assert not ckpt_dir.exists()
    assert bundle["metrics_summary"]["scenario"] == "all"


def test_compare_audio_feature_sets_resumes_completed_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    features_df, wavlm_df, cfg = _synthetic_compare_frames()
    real_run = cremad_audio_compare.run_cremad_experiments
    ran_first: list[str] = []

    def _fail_on_wavlm(frame, training_cfg, output_dir=None, **kwargs):
        name = Path(output_dir).name
        ran_first.append(name)
        if name == "audio_wavlm":
            raise RuntimeError("Simulated disconnect on wavlm")
        return real_run(frame, training_cfg, output_dir=output_dir, **kwargs)

    monkeypatch.setattr(cremad_audio_compare, "run_cremad_experiments", _fail_on_wavlm)
    with pytest.raises(RuntimeError, match="Simulated disconnect on wavlm"):
        compare_audio_feature_sets(
            features_df, wavlm_df, cfg, output_base_dir=tmp_path, scenario_name="all", resume=True
        )

    assert ran_first == ["audio_egemaps", "audio_wavlm"]
    assert is_complete_cremad_bundle(tmp_path / "audio_egemaps")
    assert not is_complete_cremad_bundle(tmp_path / "audio_wavlm")

    ran_second: list[str] = []

    def _track_runs(frame, training_cfg, output_dir=None, **kwargs):
        ran_second.append(Path(output_dir).name)
        return real_run(frame, training_cfg, output_dir=output_dir, **kwargs)

    monkeypatch.setattr(cremad_audio_compare, "run_cremad_experiments", _track_runs)
    out = compare_audio_feature_sets(
        features_df, wavlm_df, cfg, output_base_dir=tmp_path, scenario_name="all", resume=True
    )

    assert ran_second == ["audio_wavlm", "audio_hybrid"]
    assert set(out["results"]) == {"egemaps", "wavlm", "hybrid"}

    # Changing model_names must invalidate the cached bundle rather than mixing runs.
    ran_third: list[str] = []

    def _track_changed_models(frame, training_cfg, output_dir=None, **kwargs):
        ran_third.append(Path(output_dir).name)
        return real_run(frame, training_cfg, output_dir=output_dir, **kwargs)

    monkeypatch.setattr(cremad_audio_compare, "run_cremad_experiments", _track_changed_models)
    compare_audio_feature_sets(
        features_df,
        wavlm_df,
        cfg,
        output_base_dir=tmp_path,
        scenario_name="all",
        model_names=["logistic_regression", "random_forest"],
        runs=["egemaps"],
        resume=True,
    )
    assert ran_third == ["audio_egemaps"]


def test_is_complete_cremad_bundle_rejects_partial_dir(tmp_path: Path) -> None:
    assert not is_complete_cremad_bundle(tmp_path / "missing")
    partial = tmp_path / "partial"
    partial.mkdir()
    (partial / "metrics_summary.json").write_text("{}", encoding="utf-8")
    assert not is_complete_cremad_bundle(partial)
