"""Silero VAD speech masking and openSMILE eGeMAPSv02 prosody/acoustic extractor."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np


def _sanitize_feature_name(name: str) -> str:
    """Normalize openSMILE column names to safe snake-friendly identifiers."""
    cleaned = re.sub(r"[^0-9a-zA-Z_]+", "_", name).strip("_")
    return f"egemaps_{cleaned}"


def load_audio_16k(audio_path: str | Path, target_sr: int = 16000) -> tuple[np.ndarray, int]:
    """Load an audio file as 1D float32 numpy waveform at `target_sr` Hz."""
    import math

    import audiofile

    signal, sr = audiofile.read(str(audio_path), always_2d=True)
    mono = signal.mean(axis=0).astype(np.float32)

    if sr != target_sr:
        try:
            import torch
            import torchaudio

            tensor = torch.from_numpy(mono).unsqueeze(0)
            resampled = torchaudio.functional.resample(tensor, orig_freq=sr, new_freq=target_sr)
            mono = resampled.squeeze(0).numpy().astype(np.float32)
        except ImportError:
            from scipy.signal import resample_poly

            gcd = math.gcd(int(sr), int(target_sr))
            mono = resample_poly(mono, int(target_sr) // gcd, int(sr) // gcd).astype(np.float32)
        sr = target_sr

    return mono, sr


def normalize_audio_rms(wav_1d: np.ndarray, target_rms: float = 0.08) -> np.ndarray:
    """Normalize waveform RMS energy to mitigate studio vs laptop microphone gain skew."""
    arr = np.asarray(wav_1d, dtype=np.float32)
    if arr.size == 0 or target_rms <= 0.0:
        return arr
    rms = float(np.sqrt(np.mean(np.square(arr))))
    if not np.isfinite(rms) or rms < 1e-6:
        return arr
    scaled = arr * (target_rms / rms)
    peak = float(np.max(np.abs(scaled)))
    if peak > 0.99:
        scaled = scaled * (0.99 / peak)
    return scaled.astype(np.float32)


def extract_long_pauses(
    speech_ts: list[dict[str, int]],
    sample_rate: int = 16000,
    long_pause_sec: float = 1.5,
) -> list[dict[str, float]]:
    """Convert Silero VAD sample intervals into timestamped pauses >= `long_pause_sec`."""
    if not speech_ts or sample_rate <= 0:
        return []
    ordered = sorted(speech_ts, key=lambda item: int(item["start"]))
    pauses: list[dict[str, float]] = []
    for prev, curr in zip(ordered, ordered[1:]):
        start_s = int(prev["end"]) / float(sample_rate)
        end_s = int(curr["start"]) / float(sample_rate)
        dur = end_s - start_s
        if dur >= float(long_pause_sec):
            pauses.append(
                {
                    "start_sec": round(start_s, 2),
                    "end_sec": round(end_s, 2),
                    "duration_sec": round(dur, 2),
                }
            )
    return pauses


class AudioProsodyExtractor:
    """Extracts VAD pause stats and VAD-masked openSMILE eGeMAPSv02 acoustic features."""

    def __init__(
        self,
        sample_rate: int = 16000,
        vad_threshold: float = 0.5,
        min_speech_duration_ms: int = 250,
        min_silence_duration_ms: int = 150,
        long_pause_sec: float = 1.5,
        min_active_speech_sec: float = 0.5,
        rms_normalize: bool = True,
        target_rms: float = 0.08,
    ) -> None:
        import opensmile
        from silero_vad import load_silero_vad

        self.sample_rate = sample_rate
        self.vad_threshold = vad_threshold
        self.min_speech_duration_ms = min_speech_duration_ms
        self.min_silence_duration_ms = min_silence_duration_ms
        self.long_pause_sec = long_pause_sec
        self.min_active_speech_sec = min_active_speech_sec
        self.rms_normalize = rms_normalize
        self.target_rms = target_rms

        self._vad_model = load_silero_vad()
        self._smile = opensmile.Smile(
            feature_set=opensmile.FeatureSet.eGeMAPSv02,
            feature_level=opensmile.FeatureLevel.Functionals,
        )
        self._egemaps_cols = [_sanitize_feature_name(c) for c in self._smile.column_names]

    @property
    def egemaps_columns(self) -> list[str]:
        """Return ordered list of sanitized eGeMAPSv02 column names."""
        return list(self._egemaps_cols)

    def analyze_vad(
        self, wav_1d: np.ndarray, sample_rate: int | None = None
    ) -> tuple[dict[str, float], list[dict[str, int]]]:
        """Detect speech timestamps (in samples) and compute pause/speech rate statistics."""
        import torch
        from silero_vad import get_speech_timestamps

        sr = sample_rate or self.sample_rate
        duration_sec = float(len(wav_1d) / sr) if sr > 0 else 0.0
        if duration_sec <= 0.0:
            stats = {
                "audio_duration_sec": 0.0,
                "active_speech_sec": 0.0,
                "active_speech_ratio": 0.0,
                "speech_segment_count": 0.0,
                "long_pause_count": 0.0,
                "long_pause_per_min": 0.0,
                "max_pause_sec": 0.0,
            }
            return stats, []

        wav_tensor = torch.from_numpy(np.asarray(wav_1d, dtype=np.float32))
        speech_ts = get_speech_timestamps(
            wav_tensor,
            self._vad_model,
            sampling_rate=sr,
            threshold=self.vad_threshold,
            min_speech_duration_ms=self.min_speech_duration_ms,
            min_silence_duration_ms=self.min_silence_duration_ms,
            return_seconds=False,
        )

        active_samples = sum(max(0, int(seg["end"]) - int(seg["start"])) for seg in speech_ts)
        active_speech_sec = active_samples / float(sr)
        active_speech_ratio = min(1.0, active_speech_sec / duration_sec)

        pauses_sec: list[float] = []
        for prev, curr in zip(speech_ts, speech_ts[1:]):
            gap = (int(curr["start"]) - int(prev["end"])) / float(sr)
            if gap > 0.0:
                pauses_sec.append(gap)

        long_pauses = [g for g in pauses_sec if g >= self.long_pause_sec]
        long_pause_count = float(len(long_pauses))
        long_pause_per_min = (long_pause_count / (duration_sec / 60.0)) if duration_sec > 0 else 0.0

        stats = {
            "audio_duration_sec": duration_sec,
            "active_speech_sec": float(active_speech_sec),
            "active_speech_ratio": float(active_speech_ratio),
            "speech_segment_count": float(len(speech_ts)),
            "long_pause_count": long_pause_count,
            "long_pause_per_min": float(long_pause_per_min),
            "max_pause_sec": float(max(pauses_sec)) if pauses_sec else 0.0,
        }
        return stats, speech_ts

    def extract_egemaps_from_array(
        self, wav_1d: np.ndarray, sample_rate: int | None = None
    ) -> dict[str, float]:
        """Compute 88 eGeMAPSv02 functional features from a 1D float32 array."""
        sr = sample_rate or self.sample_rate
        arr = np.asarray(wav_1d, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr[None, :]
        df = self._smile.process_signal(arr, sampling_rate=sr)
        values = df.iloc[0].to_numpy(dtype=np.float64)
        return {col: float(val) for col, val in zip(self._egemaps_cols, values)}

    def extract_vad_masked_features(
        self,
        audio_source: str | Path | np.ndarray,
        sample_rate: int | None = None,
        fallback_full_if_empty: bool = False,
    ) -> dict[str, Any]:
        """Extract VAD pause stats plus openSMILE features strictly from active speech segments."""
        import torch
        from silero_vad import collect_chunks

        if isinstance(audio_source, (str, Path)):
            wav_1d, sr = load_audio_16k(audio_source, target_sr=sample_rate or self.sample_rate)
        else:
            wav_1d = np.asarray(audio_source, dtype=np.float32)
            sr = sample_rate or self.sample_rate

        vad_stats, speech_ts = self.analyze_vad(wav_1d, sample_rate=sr)
        result: dict[str, Any] = {
            **vad_stats,
            "audio_valid": False,
            "vad_fallback_used": False,
        }

        speech_wav: np.ndarray | None = None
        if speech_ts and vad_stats["active_speech_sec"] >= self.min_active_speech_sec:
            active_tensor = collect_chunks(speech_ts, torch.from_numpy(wav_1d))
            speech_wav = active_tensor.numpy().astype(np.float32)
        elif fallback_full_if_empty and vad_stats["audio_duration_sec"] >= self.min_active_speech_sec:
            speech_wav = wav_1d
            result["vad_fallback_used"] = True

        if speech_wav is not None and len(speech_wav) > 0:
            if self.rms_normalize:
                speech_wav = normalize_audio_rms(speech_wav, target_rms=self.target_rms)
            egemaps = self.extract_egemaps_from_array(speech_wav, sample_rate=sr)
            result.update(egemaps)
            result["audio_valid"] = True
        else:
            for col in self._egemaps_cols:
                result[col] = float("nan")

        return result
