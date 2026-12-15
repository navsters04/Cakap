"""Unit tests for the WavLM embedding extractor and its pipeline integration."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.extractors.audio_wavlm import (
    WavLMEmbeddingExtractor,
    embedding_feature_names,
    summarize_hidden_states,
)
from src.training.cremad_pipeline import split_feature_columns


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
