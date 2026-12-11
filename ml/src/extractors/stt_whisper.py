"""Indonesian Speech-to-Text (`faster-whisper`) wrapper with word timestamps and WPM."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable

import numpy as np

DEFAULT_INDONESIAN_INITIAL_PROMPT = (
    "Eh, jadi, emm, anu, eee, kayak, menurut saya, sebenarnya sih waktu itu "
    "saya mengerjakan proyeknya."
)


def resolve_whisper_device_and_compute(
    device: str = "auto",
    compute_type: str = "auto",
) -> tuple[str, str]:
    """Resolve runtime device (`cuda`/`cpu`) and precision for faster-whisper."""
    resolved_device = str(device or "auto").lower()
    if resolved_device == "auto":
        try:
            import torch

            resolved_device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            resolved_device = "cpu"

    resolved_compute = str(compute_type or "auto").lower()
    if resolved_compute == "auto":
        resolved_compute = "float16" if resolved_device == "cuda" else "int8"

    return resolved_device, resolved_compute


def clean_indonesian_token(token: str) -> str:
    """Normalize a Whisper word token to lowercase alphanumeric text for matching."""
    return re.sub(r"[^\w]+", "", str(token or "").strip().lower())


def count_lexical_words(text: str) -> int:
    """Count word tokens in a transcript string."""
    if not isinstance(text, str) or not text.strip():
        return 0
    return len(re.findall(r"\b\w+\b", text))


def _field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def normalize_whisper_segments(
    raw_segments: Iterable[Any],
    duration_sec: float | None = None,
    active_speech_sec: float | None = None,
    language: str = "id",
    initial_prompt_used: str = DEFAULT_INDONESIAN_INITIAL_PROMPT,
) -> dict[str, Any]:
    """Normalize faster-whisper segments/words into structured timestamps and WPM metrics."""
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []
    texts: list[str] = []
    max_end = 0.0

    for seg in raw_segments:
        seg_text = str(_field(seg, "text", "") or "").strip()
        seg_start = float(_field(seg, "start", _field(seg, "start_sec", 0.0)) or 0.0)
        seg_end = float(_field(seg, "end", _field(seg, "end_sec", seg_start)) or seg_start)
        max_end = max(max_end, seg_end)

        if seg_text:
            texts.append(seg_text)
        segments.append(
            {
                "start_sec": round(seg_start, 3),
                "end_sec": round(max(seg_start, seg_end), 3),
                "text": seg_text,
            }
        )

        raw_words = _field(seg, "words", None) or []
        for w in raw_words:
            raw_tok = str(_field(w, "word", "") or "").strip()
            clean_tok = clean_indonesian_token(raw_tok)
            if not raw_tok or not clean_tok:
                continue
            w_start = float(_field(w, "start", _field(w, "start_sec", seg_start)) or seg_start)
            w_end = float(_field(w, "end", _field(w, "end_sec", w_start)) or w_start)
            w_prob = float(_field(w, "probability", 1.0) or 1.0)
            max_end = max(max_end, w_end)
            words.append(
                {
                    "word": raw_tok,
                    "clean_word": clean_tok,
                    "start_sec": round(w_start, 3),
                    "end_sec": round(max(w_start, w_end), 3),
                    "probability": round(w_prob, 4),
                }
            )

    words.sort(key=lambda item: (item["start_sec"], item["end_sec"]))
    full_text = re.sub(r"\s+", " ", " ".join(texts)).strip()
    total_dur = float(duration_sec) if duration_sec is not None and duration_sec > 0 else max_end
    word_count = len(words) if words else count_lexical_words(full_text)
    speech_rate_wpm = (word_count / (total_dur / 60.0)) if total_dur > 1e-3 else 0.0

    if active_speech_sec is not None and active_speech_sec > 1e-3:
        articulation_wpm = word_count / (float(active_speech_sec) / 60.0)
    else:
        articulation_wpm = speech_rate_wpm

    return {
        "text": full_text,
        "language": language,
        "duration_sec": round(total_dur, 3),
        "word_count": int(word_count),
        "speech_rate_wpm": round(float(speech_rate_wpm), 1),
        "articulation_wpm": round(float(articulation_wpm), 1),
        "words": words,
        "segments": segments,
        "initial_prompt_used": initial_prompt_used,
    }


class IndonesianWhisperTranscriber:
    """Lazy-loading faster-whisper transcriber tuned to preserve Indonesian fillers."""

    def __init__(
        self,
        model_size: str = "small",
        device: str = "auto",
        compute_type: str = "auto",
        language: str = "id",
        initial_prompt: str = DEFAULT_INDONESIAN_INITIAL_PROMPT,
        vad_filter: bool = False,
        word_timestamps: bool = True,
        model: Any | None = None,
    ) -> None:
        self.model_size = model_size
        self.device, self.compute_type = resolve_whisper_device_and_compute(device, compute_type)
        self.language = language
        self.initial_prompt = initial_prompt
        self.vad_filter = bool(vad_filter)
        self.word_timestamps = bool(word_timestamps)
        self._model = model

    @classmethod
    def from_config(
        cls,
        extractor_cfg: dict[str, Any],
        model: Any | None = None,
    ) -> "IndonesianWhisperTranscriber":
        """Instantiate transcriber from the `stt` section of `configs/extractors.yaml`."""
        stt_cfg = extractor_cfg.get("stt", {})
        return cls(
            model_size=str(stt_cfg.get("model_size", "small")),
            device=str(stt_cfg.get("device", "auto")),
            compute_type=str(stt_cfg.get("compute_type", "auto")),
            language=str(stt_cfg.get("language", "id")),
            initial_prompt=str(stt_cfg.get("initial_prompt", DEFAULT_INDONESIAN_INITIAL_PROMPT)),
            vad_filter=bool(stt_cfg.get("vad_filter", False)),
            word_timestamps=bool(stt_cfg.get("word_timestamps", True)),
            model=model,
        )

    def _ensure_model(self) -> Any:
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        return self._model

    def transcribe(
        self,
        audio_source: str | Path | np.ndarray,
        sample_rate: int = 16000,
        duration_sec: float | None = None,
        active_speech_sec: float | None = None,
        initial_prompt: str | None = None,
    ) -> dict[str, Any]:
        """Transcribe Indonesian interview speech and return word timestamps plus WPM."""
        prompt = self.initial_prompt if initial_prompt is None else initial_prompt
        model = self._ensure_model()

        if isinstance(audio_source, np.ndarray):
            wav = np.asarray(audio_source, dtype=np.float32).ravel()
            if duration_sec is None and sample_rate > 0:
                duration_sec = len(wav) / float(sample_rate)
            audio_input: Any = wav
        else:
            src = Path(audio_source)
            if not src.exists():
                raise FileNotFoundError(f"Audio source not found: {src}")
            audio_input = str(src)

        raw_segments, info = model.transcribe(
            audio_input,
            language=self.language,
            initial_prompt=prompt,
            word_timestamps=self.word_timestamps,
            vad_filter=self.vad_filter,
        )
        info_dur = getattr(info, "duration", None)
        final_dur = duration_sec if duration_sec is not None else info_dur
        detected_lang = str(getattr(info, "language", self.language) or self.language)

        return normalize_whisper_segments(
            list(raw_segments),
            duration_sec=final_dur,
            active_speech_sec=active_speech_sec,
            language=detected_lang,
            initial_prompt_used=prompt,
        )
