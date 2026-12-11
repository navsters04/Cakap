"""Acoustic-first Indonesian filler detector combining Silero VAD, pitch flatness, and Whisper tokens."""

from __future__ import annotations

import re
from typing import Any, Sequence

import numpy as np

from src.extractors.stt_whisper import clean_indonesian_token

DEFAULT_LEXICAL_FILLERS = frozenset(
    {"eh", "em", "emm", "emmm", "eee", "ee", "uh", "uhm", "um", "umm", "anu", "hmm", "eung"}
)
DEFAULT_CONSECUTIVE_REPEAT_WORDS = frozenset({"itu", "yang", "jadi", "apa", "saya"})
DEFAULT_PROLONGABLE_STALL_WORDS = frozenset({"e", "eh", "em", "ya", "a", "hmm", "itu", "yang", "atau", "dan"})
_HESITATION_ELONGATED_RE = re.compile(r"^(?:e{2,}|e+h+|e+m+|m{2,}|u+h+m*|h+m+)$")


def _to_vad_intervals_sec(
    speech_ts: Sequence[Any],
    sample_rate: int = 16000,
) -> list[tuple[float, float]]:
    """Normalize Silero VAD sample dicts or `(start_sec, end_sec)` entries to sorted second intervals."""
    intervals: list[tuple[float, float]] = []
    sr = float(sample_rate) if sample_rate > 0 else 16000.0
    for item in speech_ts or ():
        if isinstance(item, dict):
            if "start_sec" in item and "end_sec" in item:
                s = float(item["start_sec"])
                e = float(item["end_sec"])
            else:
                s = float(item.get("start", 0)) / sr
                e = float(item.get("end", 0)) / sr
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            s = float(item[0])
            e = float(item[1])
        else:
            continue
        if e > s:
            intervals.append((s, e))

    if not intervals:
        return []
    intervals.sort(key=lambda pair: pair[0])
    merged: list[tuple[float, float]] = [intervals[0]]
    for s, e in intervals[1:]:
        prev_s, prev_e = merged[-1]
        if s <= prev_e + 1e-4:
            merged[-1] = (prev_s, max(prev_e, e))
        else:
            merged.append((s, e))
    return merged


def _subtract_intervals(
    base_intervals: Sequence[tuple[float, float]],
    subtract_intervals: Sequence[tuple[float, float]],
    min_len_sec: float = 0.0,
) -> list[tuple[float, float]]:
    """Subtract `subtract_intervals` from each `(start, end)` in `base_intervals`."""
    if not base_intervals:
        return []
    if not subtract_intervals:
        return [(s, e) for s, e in base_intervals if (e - s) >= min_len_sec]

    subs = sorted(subtract_intervals, key=lambda pair: pair[0])
    residuals: list[tuple[float, float]] = []

    for base_s, base_e in base_intervals:
        pieces = [(base_s, base_e)]
        for sub_s, sub_e in subs:
            if sub_e <= base_s or sub_s >= base_e:
                continue
            next_pieces: list[tuple[float, float]] = []
            for p_s, p_e in pieces:
                if sub_e <= p_s or sub_s >= p_e:
                    next_pieces.append((p_s, p_e))
                    continue
                if sub_s > p_s:
                    next_pieces.append((p_s, sub_s))
                if sub_e < p_e:
                    next_pieces.append((sub_e, p_e))
            pieces = next_pieces
            if not pieces:
                break
        for p_s, p_e in pieces:
            if (p_e - p_s) >= min_len_sec:
                residuals.append((p_s, p_e))
    return residuals


def analyze_pitch_stability(
    wav_slice: np.ndarray,
    sample_rate: int = 16000,
    f0_min_hz: float = 70.0,
    f0_max_hz: float = 340.0,
    frame_sec: float = 0.030,
    hop_sec: float = 0.010,
    min_corr: float = 0.45,
) -> dict[str, float]:
    """Estimate waveform RMS, voiced proportion, and F0 stability via normalized autocorrelation."""
    arr = np.asarray(wav_slice, dtype=np.float32).ravel()
    if arr.size == 0 or sample_rate <= 0:
        return {"rms": 0.0, "voiced_ratio": 0.0, "f0_std_hz": float("nan"), "f0_median_hz": 0.0}

    rms = float(np.sqrt(np.mean(np.square(arr))))
    frame_len = max(128, int(round(frame_sec * sample_rate)))
    hop_len = max(32, int(round(hop_sec * sample_rate)))

    if arr.size < frame_len:
        return {"rms": rms, "voiced_ratio": 0.0, "f0_std_hz": float("nan"), "f0_median_hz": 0.0}

    min_lag = max(1, int(round(sample_rate / float(f0_max_hz))))
    max_lag = min(frame_len - 2, int(round(sample_rate / float(f0_min_hz))))
    if max_lag <= min_lag:
        return {"rms": rms, "voiced_ratio": 0.0, "f0_std_hz": float("nan"), "f0_median_hz": 0.0}

    window = np.hanning(frame_len).astype(np.float32)
    n_frames = 0
    f0_estimates: list[float] = []

    for start in range(0, arr.size - frame_len + 1, hop_len):
        n_frames += 1
        frame = arr[start : start + frame_len]
        frame = frame - float(np.mean(frame))
        if float(np.sqrt(np.mean(np.square(frame)))) < 0.004:
            continue
        win_frame = frame * window
        energy0 = float(np.dot(win_frame, win_frame))
        if energy0 <= 1e-8:
            continue

        # Normalized autocorrelation across expected human pitch lags only.
        full_ac = np.correlate(win_frame, win_frame, mode="full")[frame_len - 1 :]
        search = full_ac[min_lag : max_lag + 1] / energy0
        best_rel_idx = int(np.argmax(search))
        if float(search[best_rel_idx]) >= min_corr:
            best_lag = min_lag + best_rel_idx
            f0_estimates.append(float(sample_rate) / float(best_lag))

    voiced_ratio = float(len(f0_estimates)) / float(max(1, n_frames))
    if len(f0_estimates) >= 2:
        f0_std = float(np.std(f0_estimates))
        f0_med = float(np.median(f0_estimates))
    elif len(f0_estimates) == 1:
        f0_std = 0.0
        f0_med = float(f0_estimates[0])
    else:
        f0_std = float("nan")
        f0_med = 0.0

    return {
        "rms": rms,
        "voiced_ratio": voiced_ratio,
        "f0_std_hz": f0_std,
        "f0_median_hz": f0_med,
    }


def _merge_filler_events(
    events: Sequence[dict[str, Any]],
    merge_gap_sec: float = 0.35,
) -> list[dict[str, Any]]:
    """Sort and coalesce overlapping or adjacent filler events without double counting."""
    if not events:
        return []
    ordered = sorted(events, key=lambda item: (float(item["time_sec"]), float(item["end_sec"])))
    merged: list[dict[str, Any]] = [dict(ordered[0])]

    for curr in ordered[1:]:
        prev = merged[-1]
        if float(curr["time_sec"]) <= float(prev["end_sec"]) + merge_gap_sec:
            prev_src = str(prev.get("source", ""))
            curr_src = str(curr.get("source", ""))
            sources = {prev_src, curr_src}
            if len(sources) > 1 or "acoustic_and_stt" in sources:
                new_src = "acoustic_and_stt"
            else:
                new_src = prev_src

            # Prefer explicit lexical label when merged with generic acoustic hum.
            if "acoustic" in prev_src and "stt" in curr_src and not str(curr.get("label", "")).startswith("gumaman"):
                label = str(curr["label"])
            else:
                label = str(prev["label"])

            new_start = min(float(prev["time_sec"]), float(curr["time_sec"]))
            new_end = max(float(prev["end_sec"]), float(curr["end_sec"]))
            prev["time_sec"] = round(new_start, 2)
            prev["end_sec"] = round(new_end, 2)
            prev["duration_sec"] = round(max(0.0, new_end - new_start), 2)
            prev["label"] = label
            prev["source"] = new_src
            prev["confidence"] = round(max(float(prev.get("confidence", 0.7)), float(curr.get("confidence", 0.7))), 3)
        else:
            merged.append(dict(curr))

    return merged


def detect_fillers_acoustic_first(
    whisper_words: Sequence[dict[str, Any]] = (),
    speech_ts: Sequence[Any] = (),
    wav_1d: np.ndarray | None = None,
    sample_rate: int = 16000,
    duration_sec: float | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect Indonesian fillers primarily via acoustic VAD gaps + flat pitch, plus lexical rules.

    Note: Single common words like `"itu"` in natural clauses are ignored and only flagged
    when repeated consecutively (e.g., `"itu... itu..."`) or held flat abnormally long.
    """
    fd_cfg = cfg.get("filler_detector", cfg) if cfg else {}
    min_untranscribed_sec = float(fd_cfg.get("min_untranscribed_vad_sec", 0.25))
    max_untranscribed_sec = float(fd_cfg.get("max_untranscribed_vad_sec", 3.0))
    word_pad_sec = float(fd_cfg.get("word_pad_sec", 0.12))
    min_prolonged_sec = float(fd_cfg.get("min_prolonged_word_sec", 0.38))
    max_pitch_std_hz = float(fd_cfg.get("max_pitch_std_hz", 14.0))
    min_voiced_ratio = float(fd_cfg.get("min_voiced_ratio", 0.35))
    min_rms = float(fd_cfg.get("min_rms", 0.008))
    merge_gap_sec = float(fd_cfg.get("merge_gap_sec", 0.35))
    repeat_gap_sec = float(fd_cfg.get("consecutive_repeat_gap_sec", 1.2))

    lexical_set = frozenset(str(w).lower() for w in fd_cfg.get("lexical_fillers", DEFAULT_LEXICAL_FILLERS))
    repeat_set = frozenset(
        str(w).lower() for w in fd_cfg.get("consecutive_repeat_words", DEFAULT_CONSECUTIVE_REPEAT_WORDS)
    )

    arr = np.asarray(wav_1d, dtype=np.float32).ravel() if wav_1d is not None else None
    vad_intervals = _to_vad_intervals_sec(speech_ts, sample_rate=sample_rate)

    norm_words: list[dict[str, Any]] = []
    word_intervals: list[tuple[float, float]] = []
    max_time = 0.0
    for w in whisper_words:
        raw_tok = str(w.get("word", "")).strip()
        clean_tok = str(w.get("clean_word") or clean_indonesian_token(raw_tok))
        if not clean_tok:
            continue
        w_s = float(w.get("start_sec", w.get("start", 0.0)))
        w_e = max(w_s, float(w.get("end_sec", w.get("end", w_s))))
        max_time = max(max_time, w_e)
        norm_words.append({"word": raw_tok, "clean_word": clean_tok, "start_sec": w_s, "end_sec": w_e})
        word_intervals.append((max(0.0, w_s - word_pad_sec), w_e + word_pad_sec))

    if vad_intervals:
        max_time = max(max_time, vad_intervals[-1][1])
    if arr is not None and sample_rate > 0:
        max_time = max(max_time, arr.size / float(sample_rate))
    total_dur = float(duration_sec) if duration_sec is not None and duration_sec > 0 else max_time

    raw_events: list[dict[str, Any]] = []

    # 1. Primary Acoustic-First Path: Active Silero VAD segments absent from STT words
    if vad_intervals:
        residual_gaps = _subtract_intervals(
            vad_intervals, word_intervals, min_len_sec=min_untranscribed_sec
        )
        for g_s, g_e in residual_gaps:
            dur = g_e - g_s
            if dur > max_untranscribed_sec:
                continue
            conf = 0.70
            if arr is not None and sample_rate > 0:
                s_idx = max(0, int(round(g_s * sample_rate)))
                e_idx = min(arr.size, int(round(g_e * sample_rate)))
                pitch_stats = analyze_pitch_stability(arr[s_idx:e_idx], sample_rate=sample_rate)
                if pitch_stats["rms"] < min_rms or pitch_stats["voiced_ratio"] < min_voiced_ratio:
                    continue
                if np.isfinite(pitch_stats["f0_std_hz"]) and pitch_stats["f0_std_hz"] > max_pitch_std_hz * 1.8:
                    # High pitch variation suggests unaligned lexical speech rather than flat filler hum.
                    continue
                conf = 0.85 if (np.isfinite(pitch_stats["f0_std_hz"]) and pitch_stats["f0_std_hz"] <= max_pitch_std_hz) else 0.72

            raw_events.append(
                {
                    "time_sec": round(g_s, 2),
                    "end_sec": round(g_e, 2),
                    "duration_sec": round(dur, 2),
                    "label": "gumaman (akustik)",
                    "source": "acoustic_first",
                    "confidence": round(conf, 3),
                }
            )

    # 2. Acoustic Verification of Prolonged Flat Vowels on Short/Suspicious STT Tokens
    if arr is not None and sample_rate > 0:
        for w in norm_words:
            dur = w["end_sec"] - w["start_sec"]
            tok = w["clean_word"]
            is_explicit = tok in lexical_set or bool(_HESITATION_ELONGATED_RE.match(tok))
            if not is_explicit and tok not in DEFAULT_PROLONGABLE_STALL_WORDS:
                continue
            if dur < min_prolonged_sec:
                continue
            s_idx = max(0, int(round(w["start_sec"] * sample_rate)))
            e_idx = min(arr.size, int(round(w["end_sec"] * sample_rate)))
            pitch_stats = analyze_pitch_stability(arr[s_idx:e_idx], sample_rate=sample_rate)
            if (
                pitch_stats["rms"] >= min_rms
                and pitch_stats["voiced_ratio"] >= max(0.45, min_voiced_ratio)
                and np.isfinite(pitch_stats["f0_std_hz"])
                and pitch_stats["f0_std_hz"] <= max_pitch_std_hz
            ):
                raw_events.append(
                    {
                        "time_sec": round(w["start_sec"], 2),
                        "end_sec": round(w["end_sec"], 2),
                        "duration_sec": round(dur, 2),
                        "label": tok,
                        "source": "acoustic_and_stt",
                        "confidence": 0.90,
                    }
                )

    # 3. Secondary Lexical Rules (explicit hesitations + consecutive stutter rule for "itu", etc.)
    for idx, w in enumerate(norm_words):
        tok = w["clean_word"]
        dur = max(0.05, w["end_sec"] - w["start_sec"])
        if tok in lexical_set or bool(_HESITATION_ELONGATED_RE.match(tok)):
            raw_events.append(
                {
                    "time_sec": round(w["start_sec"], 2),
                    "end_sec": round(w["end_sec"], 2),
                    "duration_sec": round(dur, 2),
                    "label": tok,
                    "source": "stt_lexical",
                    "confidence": 0.80,
                }
            )
            continue

        if idx > 0 and tok in repeat_set and norm_words[idx - 1]["clean_word"] == tok:
            gap = w["start_sec"] - norm_words[idx - 1]["end_sec"]
            if 0.0 <= gap <= repeat_gap_sec:
                raw_events.append(
                    {
                        "time_sec": round(norm_words[idx - 1]["start_sec"], 2),
                        "end_sec": round(w["end_sec"], 2),
                        "duration_sec": round(max(0.1, w["end_sec"] - norm_words[idx - 1]["start_sec"]), 2),
                        "label": f"{tok} (berulang)",
                        "source": "stt_lexical_repeat",
                        "confidence": 0.78,
                    }
                )

    merged_events = _merge_filler_events(raw_events, merge_gap_sec=merge_gap_sec)
    filler_count = len(merged_events)
    filler_per_min = (filler_count / (total_dur / 60.0)) if total_dur > 1e-3 else 0.0

    return {
        "filler_count": int(filler_count),
        "filler_per_min": round(float(filler_per_min), 2),
        "duration_sec": round(float(total_dur), 2),
        "filler_events": merged_events,
    }


def _event_distance_sec(pred: dict[str, Any], ref: dict[str, Any]) -> float:
    p_s = float(pred.get("time_sec", pred.get("start_sec", 0.0)))
    p_e = max(p_s, float(pred.get("end_sec", p_s)))
    r_s = float(ref.get("time_sec", ref.get("start_sec", 0.0)))
    r_e = max(r_s, float(ref.get("end_sec", r_s)))
    # Overlap gives 0.0 distance; otherwise closest boundary gap.
    if p_e >= r_s and r_e >= p_s:
        return 0.0
    return min(abs(p_s - r_e), abs(r_s - p_e))


def evaluate_filler_events(
    predicted_events: Sequence[dict[str, Any]],
    reference_events: Sequence[dict[str, Any]],
    tolerance_sec: float = 0.75,
) -> dict[str, Any]:
    """Compute event-level 1-to-1 greedy Precision, Recall, and F1 within `tolerance_sec`."""
    preds = list(predicted_events or ())
    refs = list(reference_events or ())

    candidate_pairs: list[tuple[float, int, int]] = []
    for i, p in enumerate(preds):
        for j, r in enumerate(refs):
            dist = _event_distance_sec(p, r)
            if dist <= float(tolerance_sec):
                candidate_pairs.append((dist, i, j))
    candidate_pairs.sort(key=lambda item: item[0])

    matched_p: set[int] = set()
    matched_r: set[int] = set()
    matched_pairs: list[dict[str, Any]] = []

    for dist, i, j in candidate_pairs:
        if i in matched_p or j in matched_r:
            continue
        matched_p.add(i)
        matched_r.add(j)
        matched_pairs.append({"pred": preds[i], "ref": refs[j], "distance_sec": round(dist, 3)})

    tp = len(matched_pairs)
    fp = len(preds) - tp
    fn = len(refs) - tp
    precision = float(tp / len(preds)) if preds else (1.0 if not refs else 0.0)
    recall = float(tp / len(refs)) if refs else (1.0 if not preds else 0.0)
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0.0 else 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "matched_pairs": matched_pairs,
    }
