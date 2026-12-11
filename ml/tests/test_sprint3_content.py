"""Unit tests for Sprint 3 Indonesian STT, acoustic-first filler detector, rubrics, and Golden Set."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from src.content.golden_eval import evaluate_golden_clip_prediction, summarize_golden_id_evaluation
from src.content.rubric_evaluator import (
    anonymize_transcript_for_cloud,
    evaluate_answer_content,
    get_rubric_for_question,
    validate_content_eval_payload,
)
from src.extractors.audio_opensmile import extract_long_pauses
from src.extractors.filler_detector import detect_fillers_acoustic_first, evaluate_filler_events
from src.extractors.stt_whisper import IndonesianWhisperTranscriber, normalize_whisper_segments
from src.utils.config import load_yaml_config


@dataclass
class _FakeWord:
    word: str
    start: float
    end: float
    probability: float = 0.95


@dataclass
class _FakeSegment:
    start: float
    end: float
    text: str
    words: list[_FakeWord]


@dataclass
class _FakeInfo:
    duration: float
    language: str = "id"


class _FakeWhisperModel:
    def __init__(self, segments: list[_FakeSegment], duration: float) -> None:
        self._segments = segments
        self._duration = duration
        self.calls: list[dict] = []

    def transcribe(self, audio, **kwargs):
        self.calls.append(kwargs)
        return iter(self._segments), _FakeInfo(duration=self._duration, language=kwargs.get("language", "id"))


def test_indonesian_whisper_transcriber_preserves_prompt_and_wpm() -> None:
    segs = [
        _FakeSegment(
            start=0.2,
            end=2.2,
            text="Eh saya membangun sistem API.",
            words=[
                _FakeWord("Eh", 0.2, 0.5),
                _FakeWord("saya", 0.6, 0.9),
                _FakeWord("membangun", 0.95, 1.4),
                _FakeWord("sistem", 1.45, 1.8),
                _FakeWord("API.", 1.85, 2.2),
            ],
        )
    ]
    fake_model = _FakeWhisperModel(segs, duration=3.0)
    cfg = load_yaml_config("configs/extractors.yaml")
    transcriber = IndonesianWhisperTranscriber.from_config(cfg, model=fake_model)

    wav = np.zeros(16000 * 3, dtype=np.float32)
    out = transcriber.transcribe(wav, sample_rate=16000, active_speech_sec=2.0)

    assert len(fake_model.calls) == 1
    assert fake_model.calls[0]["language"] == "id"
    assert fake_model.calls[0]["word_timestamps"] is True
    assert "emm" in fake_model.calls[0]["initial_prompt"].lower()
    assert out["word_count"] == 5
    # 5 words / (3.0s / 60s) = 100.0 WPM
    assert pytest.approx(out["speech_rate_wpm"], abs=0.1) == 100.0
    assert pytest.approx(out["articulation_wpm"], abs=0.1) == 150.0


def test_normalize_whisper_segments_without_words_fallback() -> None:
    norm = normalize_whisper_segments(
        [{"start": 0.0, "end": 4.0, "text": "Saya lulusan informatika dengan pengalaman Python."}],
        duration_sec=10.0,
    )
    assert norm["word_count"] == 6
    assert pytest.approx(norm["speech_rate_wpm"], abs=0.1) == 36.0


def test_acoustic_first_filler_detector_vad_gap_itu_guard_and_dedup() -> None:
    sr = 16000
    total_sec = 6.0
    wav = np.zeros(int(sr * total_sec), dtype=np.float32)
    t = np.arange(wav.size, dtype=np.float32) / float(sr)

    # [0.30, 1.30]: lexical speech with single "itu" (must NOT trigger)
    mask1 = (t >= 0.30) & (t <= 1.30)
    wav[mask1] = 0.06 * np.sin(2.0 * np.pi * 160.0 * t[mask1])

    # [1.80, 2.45]: untranscribed steady flat vowel hum (145 Hz) where Whisper omitted words
    mask2 = (t >= 1.80) & (t <= 2.45)
    wav[mask2] = 0.08 * np.sin(2.0 * np.pi * 145.0 * t[mask2])

    # [3.00, 3.80]: consecutive "itu ... itu" stutter
    mask3 = (t >= 3.00) & (t <= 3.80)
    wav[mask3] = 0.05 * np.sin(2.0 * np.pi * 150.0 * t[mask3])

    # [4.30, 4.70]: broadband unvoiced noise burst (must NOT trigger acoustic filler)
    rng = np.random.default_rng(7)
    mask4 = (t >= 4.30) & (t <= 4.70)
    wav[mask4] = 0.02 * rng.standard_normal(int(np.sum(mask4))).astype(np.float32)

    # [5.00, 5.50]: explicit "emm" ALSO with flat vowel -> must coalesce to 1 merged event
    mask5 = (t >= 5.00) & (t <= 5.50)
    wav[mask5] = 0.08 * np.sin(2.0 * np.pi * 138.0 * t[mask5])

    speech_ts = [
        {"start": int(0.30 * sr), "end": int(1.30 * sr)},
        {"start": int(1.80 * sr), "end": int(2.45 * sr)},
        {"start": int(3.00 * sr), "end": int(3.80 * sr)},
        {"start": int(4.30 * sr), "end": int(4.70 * sr)},
        {"start": int(5.00 * sr), "end": int(5.50 * sr)},
    ]
    whisper_words = [
        {"word": "waktu", "start_sec": 0.32, "end_sec": 0.60},
        {"word": "itu", "start_sec": 0.65, "end_sec": 0.85},
        {"word": "proyek", "start_sec": 0.90, "end_sec": 1.28},
        # Gap at [1.80, 2.45] intentionally has NO Whisper word!
        {"word": "itu", "start_sec": 3.05, "end_sec": 3.22},
        {"word": "itu", "start_sec": 3.40, "end_sec": 3.60},
        # [4.30, 4.70] noise gap has no words
        {"word": "emm", "start_sec": 5.02, "end_sec": 5.48},
    ]

    ext_cfg = load_yaml_config("configs/extractors.yaml")
    res = detect_fillers_acoustic_first(
        whisper_words=whisper_words,
        speech_ts=speech_ts,
        wav_1d=wav,
        sample_rate=sr,
        duration_sec=total_sec,
        cfg=ext_cfg,
    )

    events = res["filler_events"]
    # Expect exactly 3 events: acoustic gap (~1.80), repeated "itu" (~3.05), coalesced "emm" (~5.02)
    assert res["filler_count"] == 3
    assert len(events) == 3
    assert events[0]["source"] == "acoustic_first"
    assert 1.75 <= events[0]["time_sec"] <= 1.90
    assert events[1]["source"] == "stt_lexical_repeat"
    assert "itu" in events[1]["label"]
    assert events[2]["source"] == "acoustic_and_stt"
    assert events[2]["label"] == "emm"


def test_extract_long_pauses_and_event_prf1() -> None:
    sr = 16000
    speech_ts = [
        {"start": 0, "end": 1 * sr},
        {"start": 2 * sr, "end": 3 * sr},      # gap 1.0s (< 1.5s)
        {"start": 5 * sr, "end": 6 * sr},      # gap 2.0s (>= 1.5s)
    ]
    pauses = extract_long_pauses(speech_ts, sample_rate=sr, long_pause_sec=1.5)
    assert len(pauses) == 1
    assert pauses[0] == {"start_sec": 3.0, "end_sec": 5.0, "duration_sec": 2.0}

    metrics = evaluate_filler_events(
        predicted_events=[{"time_sec": 1.9, "end_sec": 2.3}, {"time_sec": 7.0, "end_sec": 7.2}],
        reference_events=[{"time_sec": 2.0, "end_sec": 2.4}, {"time_sec": 9.0, "end_sec": 9.3}],
        tolerance_sec=0.5,
    )
    assert metrics["tp"] == 1
    assert metrics["fp"] == 1
    assert metrics["fn"] == 1
    assert pytest.approx(metrics["precision"]) == 0.5
    assert pytest.approx(metrics["recall"]) == 0.5
    assert pytest.approx(metrics["f1"]) == 0.5


def test_rubrics_config_distinguishes_intro_behavioral_and_technical() -> None:
    cfg = load_yaml_config("configs/rubrics.yaml")

    intro = get_rubric_for_question("q_intro_01", rubrics_cfg=cfg)
    assert intro["question_type"] == "intro"
    intro_ids = {c["id"] for c in intro["criteria"]}
    assert "situation" not in intro_ids

    behav = get_rubric_for_question("q_behav_01", rubrics_cfg=cfg)
    assert behav["question_type"] == "behavioral"
    assert [c["id"] for c in behav["criteria"]] == ["situation", "task", "action", "measurable_result"]

    tech = get_rubric_for_question("q_tech_01", rubrics_cfg=cfg)
    assert tech["question_type"] == "technical"
    tech_ids = [c["id"] for c in tech["criteria"]]
    assert tech_ids == ["definition_concept", "mechanism_workflow", "tradeoff_usecase"]
    assert "STAR" in tech["scoring_notes"] or "JANGAN" in tech["scoring_notes"]


def test_rubric_evaluator_schema_cache_and_privacy_guard(tmp_path: Path) -> None:
    cfg = load_yaml_config("configs/rubrics.yaml")
    behav = get_rubric_for_question("q_behav_01", rubrics_cfg=cfg)

    # Reject hallucinated rubric criterion ID
    with pytest.raises(ValueError, match="Hallucinated/invalid"):
        validate_content_eval_payload(
            {
                "rubric_matched": ["situation", "fake_criterion"],
                "relevance_ok": True,
                "content_score_0_100": 80,
                "summary_notes": "Baik.",
                "actionable_tips": [],
            },
            rubric=behav,
            llm_provider="ollama_qwen2.5_local",
        )

    # Valid JSON wrapped in markdown fences should validate cleanly & clamp score
    parsed = validate_content_eval_payload(
        '```json\n{"rubric_matched": ["situation", "action"], "relevance_ok": true, '
        '"content_score_0_100": 120, "summary_notes": "Bagus.", "actionable_tips": ["Tambah result"]}\n```',
        rubric=behav,
        llm_provider="ollama_qwen2.5_local",
    )
    assert parsed["content_score_0_100"] == 100.0
    assert parsed["rubric_missing"] == ["task", "measurable_result"]

    # Local caching + mocked Ollama transport
    calls: list[str] = []

    def _mock_transport(provider: str, prompt: str, llm_cfg: dict) -> str:
        calls.append(prompt)
        return json.dumps(
            {
                "rubric_matched": ["situation", "task", "action"],
                "relevance_ok": True,
                "content_score_0_100": 78,
                "summary_notes": "Situation, task, dan action lengkap; result belum ada.",
                "actionable_tips": ["Tambahkan hasil angka efisiensi di akhir."],
            }
        )

    out1 = evaluate_answer_content(
        transcript="Waktu itu tim terlambat deadline, tugas saya koordinasi dan saya membuat script otomasi.",
        question_id="q_behav_01",
        rubrics_cfg=cfg,
        mode="ollama",
        cache_dir=tmp_path,
        transport_fn=_mock_transport,
    )
    out2 = evaluate_answer_content(
        transcript="Waktu itu tim terlambat deadline, tugas saya koordinasi dan saya membuat script otomasi.",
        question_id="q_behav_01",
        rubrics_cfg=cfg,
        mode="ollama",
        cache_dir=tmp_path,
        transport_fn=_mock_transport,
    )
    assert len(calls) == 1
    assert out1["cache_hit"] is False
    assert out2["cache_hit"] is True
    assert out2["rubric_missing"] == ["measurable_result"]

    # Direct anonymizer sanity check + UU PDP privacy gate
    masked = anonymize_transcript_for_cloud("Email tyan@example.com dan HP 081234567890")
    assert "[EMAIL]" in masked and "[NOMOR_TELEPON]" in masked

    with pytest.raises(PermissionError, match="UU PDP"):
        evaluate_answer_content(
            transcript="Hubungi saya di tyan@example.com atau 081234567890",
            question_id="q_intro_01",
            rubrics_cfg=cfg,
            mode="cloud_opt_in",
            cache_dir=tmp_path,
            transport_fn=_mock_transport,
        )

    cloud_calls: list[str] = []

    def _mock_cloud(provider: str, prompt: str, llm_cfg: dict) -> dict:
        cloud_calls.append(prompt)
        return {
            "rubric_matched": ["profile_clarity"],
            "relevance_ok": True,
            "content_score_0_100": 60,
            "summary_notes": "Profil dasar cukup jelas.",
            "actionable_tips": ["Tambahkan pencapaian relevan."],
        }

    cloud_out = evaluate_answer_content(
        transcript="Nama saya Tyan, kontak saya tyan@example.com atau 081234567890",
        question_id="q_intro_01",
        rubrics_cfg=cfg,
        mode="cloud_opt_in",
        allow_cloud_api=True,
        cache_dir=tmp_path,
        transport_fn=_mock_cloud,
    )
    assert "privacy_notice" in cloud_out
    assert "tyan@example.com" not in cloud_calls[0]
    assert "081234567890" not in cloud_calls[0]

    # Deterministic fallback test on technical question & auto fallback when Ollama is down
    def _broken_transport(provider: str, prompt: str, llm_cfg: dict) -> str:
        raise ConnectionError("Ollama offline")

    det_out = evaluate_answer_content(
        transcript=(
            "Caching adalah penyimpanan data di memori seperti Redis untuk menurunkan latency. "
            "Cara kerja validasi memakai TTL agar tidak stale, dengan trade-off penggunaan memori."
        ),
        question_id="q_tech_02",
        rubrics_cfg=cfg,
        mode="auto",
        use_cache=False,
        transport_fn=_broken_transport,
    )
    assert det_out["llm_provider"] == "deterministic_rubric_fallback"
    assert det_out["relevance_ok"] is True
    assert set(det_out["rubric_matched"]) == {"definition_concept", "mechanism_workflow", "tradeoff_usecase"}


def test_golden_id_evaluation_summary() -> None:
    clip1 = evaluate_golden_clip_prediction(
        pred_clip={
            "clip_id": "id_01",
            "filler_events": [{"time_sec": 1.2, "end_sec": 1.5}],
            "long_pauses": [{"start_sec": 4.0, "end_sec": 6.0}],
            "rubric_matched": ["situation", "task", "action"],
            "predicted_emotion_cue": "Tenang / Fokus",
        },
        ref_clip={
            "clip_id": "id_01",
            "reference_fillers": [{"time_sec": 1.3, "end_sec": 1.6}],
            "reference_long_pauses": [{"start_sec": 4.1, "end_sec": 6.0}],
            "reference_rubric_matched": ["situation", "task", "action", "measurable_result"],
            "reference_emotion_cue": "Tenang / Fokus",
        },
    )
    summary = summarize_golden_id_evaluation([clip1])
    assert summary["n_clips"] == 1
    assert summary["filler_micro"]["f1"] == 1.0
    assert summary["long_pause_micro"]["f1"] == 1.0
    assert summary["rubric_micro"]["recall"] == 0.75
    assert summary["emotion_cue_accuracy"] == 1.0
