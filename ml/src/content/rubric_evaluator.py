"""Deterministic per-question rubric evaluation with Ollama Qwen2.5, strict JSON validation, and cache."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Callable

from src.utils.config import get_project_root, load_yaml_config

UU_PDP_CLOUD_NOTICE = (
    "Peringatan Privasi (UU PDP No. 27/2022): Mode API Cloud bersifat opt-in eksplisit; "
    "sebagian layanan free-tier cloud dapat menyimpan atau memakai prompt transkrip untuk evaluasi layanan. "
    "Video/audio mentah biometrik tidak pernah dikirim."
)


def anonymize_transcript_for_cloud(transcript: str) -> str:
    """Mask email addresses and phone-like digit sequences before optional cloud calls."""
    text = str(transcript or "")
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]", text)
    text = re.sub(r"(?:\+?62|0)\d[\d\s-]{7,13}\d", "[NOMOR_TELEPON]", text)
    return text.strip()


def get_rubric_for_question(
    question_id: str,
    question_type: str | None = None,
    rubrics_cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve deterministic evaluation rubric by `question_id`, falling back to `question_type`."""
    cfg = rubrics_cfg if rubrics_cfg is not None else load_yaml_config("configs/rubrics.yaml")
    defaults = cfg.get("default_by_type", {})
    questions = cfg.get("questions", {})

    q_entry = questions.get(question_id)
    if q_entry is not None:
        q_type = str(q_entry.get("question_type") or question_type or "behavioral")
        ref_type = q_entry.get("criteria_ref_type")
        if "criteria" in q_entry:
            criteria = list(q_entry["criteria"])
        elif ref_type and ref_type in defaults:
            criteria = list(defaults[ref_type].get("criteria", []))
        elif q_type in defaults:
            criteria = list(defaults[q_type].get("criteria", []))
        else:
            raise ValueError(f"No criteria found for question_id='{question_id}' (type='{q_type}').")
        base_meta = defaults.get(q_type, {})
        resolved = {
            "question_id": question_id,
            "question_type": q_type,
            "title": str(q_entry.get("title") or base_meta.get("title", question_id)),
            "prompt_template": str(q_entry.get("prompt_template") or base_meta.get("prompt_template", "")),
            "scoring_notes": str(q_entry.get("scoring_notes") or base_meta.get("scoring_notes", "")),
            "criteria": criteria,
        }
        return resolved

    if not question_type or question_type not in defaults:
        raise KeyError(
            f"Unknown question_id='{question_id}' and invalid/missing question_type='{question_type}'."
        )
    base = defaults[question_type]
    return {
        "question_id": question_id,
        "question_type": str(base.get("question_type", question_type)),
        "title": str(base.get("title", question_id)),
        "prompt_template": str(base.get("prompt_template", "")),
        "scoring_notes": str(base.get("scoring_notes", "")),
        "criteria": list(base.get("criteria", [])),
    }


def _extract_json_object(raw_text: str | dict[str, Any]) -> dict[str, Any]:
    """Parse JSON from dict or raw LLM string (handling optional markdown code fences)."""
    if isinstance(raw_text, dict):
        return dict(raw_text)
    cleaned = str(raw_text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    elif not cleaned.startswith("{"):
        brace = re.search(r"(\{.*\})", cleaned, flags=re.DOTALL)
        if brace:
            cleaned = brace.group(1).strip()
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object from LLM, got {type(data).__name__}.")
    return data


def validate_content_eval_payload(
    raw_payload: str | dict[str, Any],
    rubric: dict[str, Any],
    llm_provider: str,
    model_name: str = "",
) -> dict[str, Any]:
    """Validate LLM/rule output against the question rubric schema and clamp numeric fields."""
    data = _extract_json_object(raw_payload)
    valid_ids = [str(c["id"]) for c in rubric["criteria"]]
    valid_set = set(valid_ids)

    raw_matched = data.get("rubric_matched")
    if not isinstance(raw_matched, list):
        raise ValueError("Field `rubric_matched` must be a list of valid criterion IDs.")

    matched: list[str] = []
    for item in raw_matched:
        cid = str(item).strip()
        if cid not in valid_set:
            raise ValueError(
                f"Hallucinated/invalid rubric criterion id '{cid}' for question '{rubric['question_id']}'. "
                f"Allowed: {valid_ids}"
            )
        if cid not in matched:
            matched.append(cid)

    missing = [cid for cid in valid_ids if cid not in set(matched)]

    if "relevance_ok" not in data or not isinstance(data["relevance_ok"], bool):
        raise ValueError("Field `relevance_ok` must be a boolean.")
    relevance_ok = bool(data["relevance_ok"])

    if "content_score_0_100" not in data:
        raise ValueError("Missing required field `content_score_0_100`.")
    score_val = float(data["content_score_0_100"])
    if not math.isfinite(score_val):
        raise ValueError("`content_score_0_100` must be a finite number.")
    score_val = max(0.0, min(100.0, score_val))

    summary_notes = str(data.get("summary_notes") or "").strip()
    if not summary_notes:
        raise ValueError("Field `summary_notes` must be a non-empty string.")

    raw_tips = data.get("actionable_tips")
    if not isinstance(raw_tips, list):
        raise ValueError("Field `actionable_tips` must be a list of strings.")
    tips = [str(t).strip() for t in raw_tips if str(t).strip()][:5]

    return {
        "question_id": str(rubric["question_id"]),
        "question_type": str(rubric["question_type"]),
        "rubric_matched": matched,
        "rubric_missing": missing,
        "relevance_ok": relevance_ok,
        "content_score_0_100": round(score_val, 1),
        "summary_notes": summary_notes,
        "actionable_tips": tips,
        "llm_provider": llm_provider,
        "model_name": model_name,
    }


def build_rubric_prompt(transcript: str, rubric: dict[str, Any]) -> str:
    """Build a strict Indonesian evaluation prompt enforcing JSON schema and non-STAR technical fairness."""
    criteria_lines = "\n".join(
        f'- id="{c["id"]}" ({c["label"]}, bobot={c["weight"]}): {c["description"]}'
        for c in rubric["criteria"]
    )
    valid_ids = [str(c["id"]) for c in rubric["criteria"]]
    return (
        "Anda adalah pelatih wawancara kerja Bahasa Indonesia yang objektif untuk platform latihan mandiri Cakap.\n"
        f"Tipe Pertanyaan: {rubric['question_type']} | ID Soal: {rubric['question_id']}\n"
        f"Pertanyaan: {rubric['prompt_template']}\n"
        f"Aturan Penilaian Khusus: {rubric['scoring_notes']}\n\n"
        "Daftar Kriteria Rubrik Resmi (HANYA boleh memakai ID berikut):\n"
        f"{criteria_lines}\n\n"
        "Transkrip Jawaban Kandidat:\n"
        f'"""\n{transcript.strip()}\n"""\n\n'
        "Keluarkan HANYA objek JSON valid dengan kunci persis:\n"
        "{\n"
        f'  "rubric_matched": ["...subset dari {valid_ids}..."],\n'
        '  "relevance_ok": true/false,\n'
        '  "content_score_0_100": angka 0 sampai 100,\n'
        '  "summary_notes": "ringkasan 1-2 kalimat berdasarkan fakta transkrip saja",\n'
        '  "actionable_tips": ["maksimal 3 saran perbaikan spesifik untuk poin yang kurang"]\n'
        "}\n"
        "Jangan mengarang fakta atau pencapaian yang tidak diucapkan kandidat."
    )


def _keyword_matches(text_lower: str, keyword: str) -> bool:
    """Match phrase/keyword on token boundaries (handling symbol keywords like `%`)."""
    kw = str(keyword or "").strip().lower()
    if not kw:
        return False
    if re.search(r"\w", kw):
        return bool(re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text_lower))
    return kw in text_lower


def evaluate_content_deterministic(
    transcript: str,
    rubric: dict[str, Any],
    min_words_relevant: int = 8,
) -> dict[str, Any]:
    """Evaluate answer transcript against rubric keywords/weights cleanly without LLM network calls."""
    text_lower = str(transcript or "").lower()
    tokens = re.findall(r"\b\w+\b", text_lower)
    word_count = len(tokens)

    matched: list[str] = []
    missing_labels: list[str] = []
    tips: list[str] = []
    score_acc = 0.0
    total_weight = sum(float(c.get("weight", 1.0)) for c in rubric["criteria"]) or 1.0

    for crit in rubric["criteria"]:
        cid = str(crit["id"])
        weight = float(crit.get("weight", 1.0))
        keywords = [str(k).lower() for k in crit.get("keywords", ())]
        hits = sum(1 for kw in keywords if _keyword_matches(text_lower, kw))
        # Require at least one concrete keyword signal (or multi-sentence length support when few keywords)
        if hits >= 1:
            matched.append(cid)
            coverage = min(1.0, 0.70 + 0.15 * (hits - 1))
            score_acc += weight * coverage
        else:
            missing_labels.append(str(crit["label"]))
            tips.append(f"Lengkapi aspek '{crit['label']}': {crit['description']}")

    relevance_ok = word_count >= min_words_relevant and (len(matched) >= 1 or word_count >= 18)
    raw_score = (score_acc / total_weight) * 100.0 if word_count >= 3 else 0.0
    if word_count < min_words_relevant:
        raw_score = min(raw_score, 35.0)
        tips.insert(0, "Perpanjang jawaban dengan detail konkret agar penjelasan utuh.")

    if not matched:
        notes = "Jawaban masih terlalu singkat atau belum menyentuh kriteria rubrik pertanyaan."
    elif not tips:
        notes = f"Struktur jawaban sesuai tipe '{rubric['question_type']}' dan seluruh kriteria inti tercakup."
    else:
        notes = (
            f"Aspek yang sudah muncul: {', '.join(matched)}; "
            f"perlu diperkuat pada: {', '.join(missing_labels)}."
        )

    payload = {
        "rubric_matched": matched,
        "relevance_ok": bool(relevance_ok),
        "content_score_0_100": round(raw_score, 1),
        "summary_notes": notes,
        "actionable_tips": tips[:3] or ["Pertahankan struktur penjelasan yang jelas dan padat."],
    }
    return validate_content_eval_payload(
        payload,
        rubric=rubric,
        llm_provider="deterministic_rubric_fallback",
        model_name="rule_keyword_v1",
    )


def _post_ollama_local(
    prompt: str,
    base_url: str,
    model: str,
    temperature: float = 0.0,
    timeout_sec: int = 45,
) -> str:
    import requests

    url = f"{base_url.rstrip('/')}/api/chat"
    resp = requests.post(
        url,
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "Anda adalah penilai rubrik wawancara berbahasa Indonesia yang hanya membalas JSON valid.",
                },
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": float(temperature)},
        },
        timeout=timeout_sec,
    )
    resp.raise_for_status()
    body = resp.json()
    if "message" in body and isinstance(body["message"], dict):
        return str(body["message"].get("content", ""))
    return str(body.get("response", ""))


def _post_cloud_openai_compat(
    prompt: str,
    cloud_api_url: str,
    api_key: str,
    model: str,
    temperature: float = 0.0,
    timeout_sec: int = 45,
) -> str:
    import requests

    if not cloud_api_url or not api_key:
        raise ValueError("Cloud opt-in requires both `cloud_api_url` and `cloud_api_key`.")

    resp = requests.post(
        cloud_api_url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": "Reply with valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": float(temperature),
        },
        timeout=timeout_sec,
    )
    resp.raise_for_status()
    body = resp.json()
    return str(body["choices"][0]["message"]["content"])


def _compute_cache_key(
    transcript: str,
    rubric: dict[str, Any],
    mode: str,
    model_name: str,
) -> str:
    normalized_text = re.sub(r"\s+", " ", str(transcript or "").strip().lower())
    material = json.dumps(
        {
            "question_id": rubric["question_id"],
            "question_type": rubric["question_type"],
            "criteria_ids": [c["id"] for c in rubric["criteria"]],
            "transcript": normalized_text,
            "mode": mode,
            "model": model_name,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _resolve_cache_dir(cache_dir: str | Path | None) -> Path | None:
    if cache_dir is None:
        return None
    p = Path(cache_dir)
    if not p.is_absolute():
        p = get_project_root() / p
    return p


def evaluate_answer_content(
    transcript: str,
    question_id: str,
    question_type: str | None = None,
    rubrics_cfg: dict[str, Any] | None = None,
    mode: str = "auto",
    allow_cloud_api: bool | None = None,
    cloud_api_key: str = "",
    use_cache: bool = True,
    cache_dir: str | Path | None = None,
    fallback_on_error: bool = True,
    transport_fn: Callable[[str, str, dict[str, Any]], str | dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate answer transcript with deterministic rubrics, private Ollama LLM, validation, and cache.

    `mode` options:
    - `"auto"`: uses local `Ollama` (`qwen2.5`), falling back to deterministic rubric scoring if offline.
    - `"ollama"`: strictly invokes local `Ollama` (`qwen2.5`).
    - `"cloud_opt_in"`: explicitly guarded by UU PDP (`allow_cloud_api=True`), sending only anonymized text.
    - `"deterministic"`: offline rule-based rubric evaluation with zero LLM calls.
    """
    cfg = rubrics_cfg if rubrics_cfg is not None else load_yaml_config("configs/rubrics.yaml")
    llm_cfg = cfg.get("llm", {})
    rubric = get_rubric_for_question(question_id, question_type=question_type, rubrics_cfg=cfg)

    model_name = str(llm_cfg.get("model", "qwen2.5:7b-instruct"))
    ollama_url = str(llm_cfg.get("ollama_base_url", "http://localhost:11434"))
    temperature = float(llm_cfg.get("temperature", 0.0))
    timeout_sec = int(llm_cfg.get("timeout_sec", 45))
    effective_allow_cloud = (
        bool(llm_cfg.get("allow_cloud_api", False)) if allow_cloud_api is None else bool(allow_cloud_api)
    )

    if mode == "cloud_opt_in" and not effective_allow_cloud:
        raise PermissionError(
            "Cloud API disabled by UU PDP privacy default (`allow_cloud_api=False`). "
            "Use local Ollama or pass explicit opt-in `allow_cloud_api=True`."
        )

    resolved_cache = _resolve_cache_dir(cache_dir if cache_dir is not None else llm_cfg.get("cache_dir"))
    cache_key = _compute_cache_key(transcript, rubric, mode=mode, model_name=model_name)
    cache_file = (resolved_cache / f"{cache_key}.json") if (use_cache and resolved_cache is not None) else None

    if cache_file is not None and cache_file.exists():
        with cache_file.open("r", encoding="utf-8") as handle:
            cached = json.load(handle)
        validated = validate_content_eval_payload(
            cached,
            rubric=rubric,
            llm_provider=str(cached.get("llm_provider", "cache")),
            model_name=str(cached.get("model_name", model_name)),
        )
        validated["cache_hit"] = True
        if mode == "cloud_opt_in":
            validated["privacy_notice"] = UU_PDP_CLOUD_NOTICE
        return validated

    result: dict[str, Any] | None = None
    if mode == "deterministic":
        result = evaluate_content_deterministic(transcript, rubric)
    elif mode in ("auto", "ollama", "cloud_opt_in"):
        try:
            if mode == "cloud_opt_in":
                safe_text = anonymize_transcript_for_cloud(transcript)
                prompt = build_rubric_prompt(safe_text, rubric)
                if transport_fn is not None:
                    raw_resp = transport_fn("cloud_opt_in", prompt, llm_cfg)
                else:
                    raw_resp = _post_cloud_openai_compat(
                        prompt=prompt,
                        cloud_api_url=str(llm_cfg.get("cloud_api_url", "")),
                        api_key=cloud_api_key,
                        model=model_name,
                        temperature=temperature,
                        timeout_sec=timeout_sec,
                    )
                result = validate_content_eval_payload(
                    raw_resp, rubric=rubric, llm_provider="cloud_api_opt_in", model_name=model_name
                )
                result["privacy_notice"] = UU_PDP_CLOUD_NOTICE
            else:
                prompt = build_rubric_prompt(transcript, rubric)
                if transport_fn is not None:
                    raw_resp = transport_fn("ollama_local", prompt, llm_cfg)
                else:
                    raw_resp = _post_ollama_local(
                        prompt=prompt,
                        base_url=ollama_url,
                        model=model_name,
                        temperature=temperature,
                        timeout_sec=timeout_sec,
                    )
                result = validate_content_eval_payload(
                    raw_resp, rubric=rubric, llm_provider="ollama_qwen2.5_local", model_name=model_name
                )
        except Exception:
            if mode == "auto" and fallback_on_error:
                result = evaluate_content_deterministic(transcript, rubric)
            else:
                raise
    else:
        raise ValueError(f"Unsupported evaluation mode: '{mode}'")

    result["cache_hit"] = False
    if cache_file is not None:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        with cache_file.open("w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, ensure_ascii=False)

    return result
