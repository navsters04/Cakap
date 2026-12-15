"""Frozen WavLM speech-embedding extractor for the audio modality (SER).

Replaces/augments handcrafted `eGeMAPSv02` functionals with self-supervised
embeddings from a pretrained WavLM encoder. The encoder is kept **frozen**;
the classical ML classifier is still trained from scratch on top of these
features, preserving the project's "classical ML" scope.

Heavy dependencies (`torch`, `transformers`) are imported lazily so the rest of
the package (and the unit tests) can run without them. A fake `model` and
`feature_extractor` can be injected for offline testing.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Sequence

import numpy as np

DEFAULT_WAVLM_MODEL = "microsoft/wavlm-base-plus"
DEFAULT_LAYERS = (12,)
DEFAULT_POOLING = ("mean", "std")


def resolve_device(device: str = "auto") -> str:
    """Resolve `auto` to `cuda` when a GPU is available, else `cpu`."""
    resolved = str(device or "auto").lower()
    if resolved != "auto":
        return resolved
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _as_numpy(value: Any) -> np.ndarray:
    """Convert a torch tensor (any device) or array-like into a numpy array."""
    if hasattr(value, "detach"):
        value = value.detach()
    if hasattr(value, "cpu"):
        value = value.cpu()
    return np.asarray(value)


def summarize_hidden_states(
    hidden_states: Sequence[Any],
    layers: Sequence[int] = DEFAULT_LAYERS,
    pooling: Sequence[str] = DEFAULT_POOLING,
) -> np.ndarray:
    """Pool selected transformer layers of a `(1, T, D)` hidden-state sequence.

    Layer outputs are concatenated along the feature axis (layer-major), then each
    requested statistic is computed over time. The result is ordered
    `stat -> layer -> feature`, matching `embedding_feature_names`.
    """
    mats: list[np.ndarray] = []
    for layer in layers:
        if layer < 0 or layer >= len(hidden_states):
            raise IndexError(f"Layer {layer} out of range (0..{len(hidden_states) - 1}).")
        arr = _as_numpy(hidden_states[layer]).astype(np.float64)
        if arr.ndim == 3:
            arr = arr[0]
        if arr.ndim != 2:
            raise ValueError("Each hidden state must be shaped (T, D) or (1, T, D).")
        mats.append(arr)

    stacked = np.concatenate(mats, axis=1)  # (T, D * n_layers)
    chunks: list[np.ndarray] = []
    for stat in pooling:
        stat = str(stat).lower()
        if stat == "mean":
            chunks.append(stacked.mean(axis=0))
        elif stat == "std":
            chunks.append(stacked.std(axis=0))
        elif stat == "max":
            chunks.append(stacked.max(axis=0))
        elif stat == "min":
            chunks.append(stacked.min(axis=0))
        else:
            raise ValueError(f"Unsupported pooling statistic: {stat}")
    return np.concatenate(chunks).astype(np.float32)


def embedding_feature_names(
    layers: Sequence[int],
    pooling: Sequence[str],
    hidden_size: int,
) -> list[str]:
    """Deterministic column names matching `summarize_hidden_states` output order."""
    names: list[str] = []
    for stat in pooling:
        for layer in layers:
            names.extend(f"wavlm_{int(layer)}_{str(stat).lower()}_{i:04d}" for i in range(hidden_size))
    return names


class WavLMEmbeddingExtractor:
    """Frozen WavLM encoder producing a fixed embedding vector per audio clip."""

    def __init__(
        self,
        model_name: str = DEFAULT_WAVLM_MODEL,
        layers: Sequence[int] = DEFAULT_LAYERS,
        pooling: Sequence[str] = DEFAULT_POOLING,
        device: str = "auto",
        normalize_rms: bool = False,
        target_rms: float = 0.08,
        model: Any | None = None,
        feature_extractor: Any | None = None,
    ) -> None:
        self.model_name = str(model_name)
        self.layers = tuple(int(layer) for layer in layers)
        self.pooling = tuple(str(stat).lower() for stat in pooling)
        self.device = resolve_device(device)
        self.normalize_rms = bool(normalize_rms)
        self.target_rms = float(target_rms)
        self._model = model
        self._feature_extractor = feature_extractor

    @classmethod
    def from_config(
        cls,
        extractor_cfg: dict[str, Any],
        model: Any | None = None,
        feature_extractor: Any | None = None,
    ) -> "WavLMEmbeddingExtractor":
        """Instantiate from the `wavlm` section of `configs/extractors.yaml`."""
        cfg = extractor_cfg.get("wavlm", {}) or {}
        return cls(
            model_name=str(cfg.get("model_name", DEFAULT_WAVLM_MODEL)),
            layers=cfg.get("layers", DEFAULT_LAYERS),
            pooling=cfg.get("pooling", DEFAULT_POOLING),
            device=str(cfg.get("device", "auto")),
            normalize_rms=bool(cfg.get("normalize_rms", False)),
            target_rms=float(cfg.get("target_rms", 0.08)),
            model=model,
            feature_extractor=feature_extractor,
        )

    def _ensure_model(self) -> tuple[Any, Any]:
        if self._model is None or self._feature_extractor is None:
            from transformers import AutoFeatureExtractor, WavLMModel

            if self._feature_extractor is None:
                self._feature_extractor = AutoFeatureExtractor.from_pretrained(self.model_name)
            if self._model is None:
                model = WavLMModel.from_pretrained(self.model_name)
                model.eval()
                model.to(self.device)
                self._model = model
        return self._model, self._feature_extractor

    def _forward(self, model: Any, inputs: dict[str, Any]) -> Any:
        """Run the encoder, moving inputs to the device and disabling grad if torch is present."""
        try:
            import torch
        except ImportError:
            return model(**inputs, output_hidden_states=True)

        moved = {
            key: (value.to(self.device) if hasattr(value, "to") else value)
            for key, value in inputs.items()
        }
        with torch.no_grad():
            return model(**moved, output_hidden_states=True)

    def extract_embedding(
        self,
        wav_1d: np.ndarray,
        sample_rate: int = 16000,
    ) -> dict[str, float]:
        """Return a `wavlm_*` feature dict for one waveform (mono float32)."""
        arr = np.asarray(wav_1d, dtype=np.float32).ravel()
        if arr.size == 0:
            raise ValueError("Empty waveform passed to WavLMEmbeddingExtractor.")

        if self.normalize_rms:
            from src.extractors.audio_opensmile import normalize_audio_rms

            arr = normalize_audio_rms(arr, target_rms=self.target_rms)

        model, feature_extractor = self._ensure_model()
        inputs = dict(feature_extractor(arr, sampling_rate=int(sample_rate), return_tensors="pt"))
        out = self._forward(model, inputs)
        hidden = out.hidden_states
        hidden_size = int(_as_numpy(hidden[0]).shape[-1])
        vector = summarize_hidden_states(hidden, self.layers, self.pooling)
        names = embedding_feature_names(self.layers, self.pooling, hidden_size)
        return {name: float(value) for name, value in zip(names, vector)}


def extract_wavlm_embeddings_for_manifest(
    manifest_df: Any,
    output_parquet_path: str | Path,
    extractor_cfg: dict[str, Any],
    checkpoint_every: int = 200,
    resume: bool = True,
) -> Any:
    """Checkpointed batch extraction of WavLM embeddings for a CREMA-D manifest.

    Writes a Parquet keyed by `clip_id` with `wavlm_*` columns (and `wavlm_error`).
    Audio is read from `audio_path` when present, otherwise extracted from `video_path`.
    """
    import pandas as pd
    from tqdm.auto import tqdm

    from src.extractors.audio_opensmile import load_audio_16k
    from src.preprocessing.media_splitter import extract_audio_wav

    out_path = Path(output_parquet_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    existing = pd.DataFrame()
    done_ids: set[str] = set()
    if resume and out_path.exists():
        existing = pd.read_parquet(out_path)
        if "wavlm_error" in existing.columns:
            ok_mask = existing["wavlm_error"].fillna("") == ""
            done_ids = set(existing.loc[ok_mask, "clip_id"].astype(str))
            existing = existing.loc[ok_mask].reset_index(drop=True)
        elif "clip_id" in existing.columns:
            done_ids = set(existing["clip_id"].astype(str))

    pending = manifest_df[~manifest_df["clip_id"].astype(str).isin(done_ids)].reset_index(drop=True)
    if pending.empty:
        return existing

    def _flush(accumulated: list[dict[str, Any]]) -> Any:
        nonlocal existing
        if not accumulated:
            return existing
        chunk = pd.DataFrame(accumulated)
        combined = (
            pd.concat([existing, chunk], ignore_index=True) if not existing.empty else chunk
        )
        tmp_out = out_path.with_suffix(".parquet.tmp")
        combined.to_parquet(tmp_out, index=False)
        tmp_out.replace(out_path)
        existing = combined
        accumulated.clear()
        return existing

    extractor = WavLMEmbeddingExtractor.from_config(extractor_cfg)
    sample_rate = int((extractor_cfg.get("audio", {}) or {}).get("sample_rate", 16000))
    new_rows: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        for idx, meta in enumerate(
            tqdm(pending.to_dict(orient="records"), desc="WavLM CREMA-D"), start=1
        ):
            clip_id = str(meta["clip_id"])
            audio_path = str(meta.get("audio_path") or "")
            video_path = str(meta.get("video_path") or "")
            try:
                if not audio_path or not Path(audio_path).exists():
                    if not video_path:
                        raise FileNotFoundError("No `audio_path` or `video_path` for clip.")
                    audio_path = str(
                        extract_audio_wav(video_path, tmp_path / f"{clip_id}.wav", sample_rate=sample_rate)
                    )
                wav, real_sr = load_audio_16k(audio_path, target_sr=sample_rate)
                feats = extractor.extract_embedding(wav, sample_rate=real_sr)
                new_rows.append({"clip_id": clip_id, **feats, "wavlm_error": ""})
            except Exception as exc:  # noqa: BLE001
                new_rows.append({"clip_id": clip_id, "wavlm_error": str(exc)})

            if checkpoint_every > 0 and idx % checkpoint_every == 0:
                _flush(new_rows)

    return _flush(new_rows)
