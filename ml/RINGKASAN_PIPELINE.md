# Ringkasan Alur Pipeline Cakap ML — Dokumen Serah Terima

> Tujuan dokumen ini untuk serah terima antar rekan kerja: menjelaskan alur pipeline dari awal (data mentah) hingga akhir (keluaran yang direncanakan), status nyata tiap komponen, dan hal-hal yang harus diperhatikan.
>
> Ringkasan angka & keputusan diambil dari artefak yang ada (`models/**/*.json`, `models/**/*.joblib`) dan `LOCAL_PROGRESS.md`. Bila ada selisih, `LOCAL_PROGRESS.md` adalah sumber paling mutakhir.

---

## 0. Konteks Singkat

**Cakap** = platform latihan wawancara kerja berbahasa Indonesia berbasis video. Pengguna merekam jawaban, sistem memberi evaluasi 3 pilar: **Konten**, **Vokal/Delivery**, dan **Visual/Bahasa Tubuh**.

Proyek ML ini memakai **Two-Stage Hybrid**:
- **Model classical ML dilatih dari nol** untuk 2 hal: emosi multimodal (`CREMA-D`) dan skor ringkasan wawancara (`RecruitView`).
- **Pengukuran langsung deterministik** (jeda, filler, kontak mata, jitter) sebagai sumber utama saran.
- **Model pre-trained** (MediaPipe, Silero VAD, openSMILE, faster-whisper, Ollama) sebagai ekstraktor/evaluator, tanpa fine-tuning.

Prinsip produk: **hanya untuk latihan mandiri**, tidak untuk seleksi HRD, dan melindungi data biometrik (UU PDP No. 27/2022).

---

## 1. Peta Konsep: 3 Lapis + Modul Konten

| Lapis | Komponen | Peran | Sumber saran |
| :--- | :--- | :--- | :--- |
| **Lapis 1 — Direct Measurements** | Silero VAD, filler akustik, kalibrasi kamera-vs-layar, `head_jitter` | Jeda bertimestamp, filler, kontak mata, stabilitas kepala | **Sumber utama** saran & timestamp |
| **Lapis 2 — Model 2** | `RecruitView` regressors | Skor ringkasan & persentil relatif (0–100) | Konteks, bukan kausal |
| **Lapis 3 — Model 1** | `CREMA-D` emotion classifier | *Insight sekunder* suasana (dipetakan aman) | Nuansa saja |
| **Modul Konten** | `faster-whisper` + rubrik + LLM | Cek kecocokan jawaban dengan rubrik soal | Konten & struktur |

Aturan penting: **label emosi mentah** (`DIS`, `FEA`, dll.) **dilarang tampil** ke user; hanya dipetakan ke *Ekspresif/Hangat*, *Tenang/Fokus*, *Terlihat Tegang*.

---

## 2. Dataset & Data Mentah

| Dataset | Skala | Dipakai untuk | Domain |
| :--- | :--- | :--- | :--- |
| **`CREMA-D`** | 7.442 klip (7.441 lolos filter), 91 aktor, 6 emosi, intensitas `LO/MD/HI/XX` | Melatih **Model 1** | Akting berbahasa Inggris |
| **`AI4A-lab/RecruitView`** | 2.011 klip (2.007 valid), 331 user, 12 target (lisensi **CC BY-NC 4.0**) | Melatih **Model 2** + audit domain shift Model 1 | Wawancara berbahasa Inggris |
| **Golden Set Indonesia** | 15–20 klip wawancara ID berlabel (rencana) | Validasi sistem (test only) | Bahasa Indonesia |
| **Kalibrasi tatapan** | Video 3–5 s per user (ephemeral) | Kalibrasi Lapis 1 | — |

Data mentah besar disimpan di **Google Drive** (`/MyDrive/Cakap_ML/…`), bukan di repo.

---

## 3. Alur Ekstraksi Fitur (Shared Extractors)

Konfigurasi: `configs/extractors.yaml`. Semua video jawaban melewati langkah yang sama.

### 3.1 Praproses media
- **Video**: sampling `10 FPS`, sisi pendek dinormalisasi ke maks `480px` (`src/preprocessing/media_splitter.py`, OpenCV). Timestamp dihitung dari indeks frame (stabil untuk `.flv`).
- **Audio**: FFmpeg → WAV mono `16 kHz` PCM.

### 3.2 Visual (`src/extractors/visual_mediapipe.py`)
- **MediaPipe Face Landmarker**: 478 landmark, 52 **ARKit blendshape**, matriks rotasi kepala.
- **Symmetric merge**: pasangan kiri/kanan dirata-ratakan (mis. `mouthSmile_avg`) untuk menekan multikolinearitas.
- **Agregasi per klip** (`feature_aggregator.py`): `mean`, `std`, `min`, `max`, `iqr` (p90−p10), `vel_mean`, plus `head_jitter_rms` dan `face_detected_ratio`.
- **Anti-skew**: sudut pose absolut (`vis_{yaw,pitch,roll}_deg_{mean,min,max}`) **dibuang**; hanya gerak relatif yang dipakai.
- **Fitur gaze (opsional)**: iris landmark 468 & 473 (`include_gaze_landmarks`). **Model 1 CREMA-D TIDAK memakai gaze** (di-training tanpa iris); gaze dipakai Model 2 & Lapis 1.
- Jumlah fitur visual Model 1: **202** (32 kanal blendshape × 6 statistik + 9 pose relatif + 1 jitter).

### 3.3 Audio (`src/extractors/audio_opensmile.py`)
- **Silero VAD**: segmen bicara aktif vs hening → `active_speech_sec`, `active_speech_ratio`, `speech_segment_count`, `long_pause_count`, `long_pause_per_min`, `max_pause_sec`, plus `extract_long_pauses` (≥1,5 s, bertimestamp).
- **RMS normalization** ke `target_rms = 0.08` (samakan gain mikrofon).
- **openSMILE eGeMAPSv02** (Functionals): **88 fitur** akustik, dihitung **hanya pada segmen bicara aktif (VAD-masked)**.
- Catatan: fitur timing VAD (jeda, rasio bicara) **tidak** dimasukkan ke input Model 1 (hanya untuk gating & Model 2).
- **Alternatif audio (Sprint 1c):** `src/extractors/audio_wavlm.py` mengekstrak **embedding WavLM** (encoder dibekukan) sebagai pengganti/pelengkap eGeMAPS; config `wavlm` di `extractors.yaml` (default nonaktif); perbandingan `egemaps`/`wavlm`/`hybrid` via `src/training/cremad_audio_compare.py` + `notebooks_colab/07_audio_wavlm_compare.ipynb`. **Belum dijalankan.**

### 3.4 Teks & Disfluency (Sprint 3)
- **`faster-whisper`** (`src/extractors/stt_whisper.py`): model `small`, bahasa `id`, `word_timestamps=True`, `initial_prompt` gumaman → transkrip, `speech_rate_wpm`, `articulation_wpm`.
- **Acoustic-First Filler Detector** (`src/extractors/filler_detector.py`): segmen VAD tanpa kata Whisper + cek kestabilan pitch (autocorrelation) + aturan leksikal/repetisi. `"itu"` tunggal tidak dihitung; hanya jika berulang beruntun.

---

## 4. Model 1 — Klasifikasi Emosi (`CREMA-D`)

Konfigurasi: `configs/training_cremad.yaml`. Pipeline: `src/training/cremad_pipeline.py`. Notebook: `02` (6 kelas), `06` (3 kelas).

### 4.1 Alur training (satu arah, taat aturan)
1. **Parsing** nama file `<ActorID>_<Statement>_<Emotion>_<Intensity>` + `summaryTable.csv`/`tabulatedVotes.csv` (opsional, case-insensitive).
2. **Filter kualitas**: `face_detected_ratio ≥ 0,5`, `audio_valid == True`, skenario intensitas (`all`, `drop_hi`, `high_rater_agreement`). Hasil: 7.441 klip.
3. **Lockbox held-out** `GroupShuffleSplit` (`16%` ≈ **15 aktor** / 1.230 klip) — tidak pernah disentuh saat tuning.
4. **Dev set** (`76` aktor / `6.211` klip) → **5-Fold `GroupKFold(groups=actor_id)`** + `assert_no_group_leakage`.
5. **Tuning** 6 algoritma (LogReg, SVC-RBF, RandomForest, LightGBM, XGBoost, CatBoost) dengan grid ringan; pilih per modalitas menurut **macro-F1 dev CV**.
6. **Kalibrasi** `CalibratedClassifierCV(method="sigmoid")` (Platt) out-of-fold per aktor.
7. **4 eksperimen**: `1A` visual-only, `1B` audio-only, `1C` early fusion, `1D` late fusion (weighted + stacking).
8. **Evaluasi** pada 15 aktor held-out + bootstrap CI per aktor.

### 4.2 Algoritma terpilih & fitur
| Eksperimen | Algoritma | Fitur |
| :--- | :--- | :--- |
| `1A` visual-only | **Logistic Regression** (`C=0.2`) | 202 |
| `1B` audio-only | **XGBoost** (300 trees, lr 0,03, depth 6) | 88 |
| `1C` early fusion | **LightGBM** (300 trees, lr 0,03, leaves 15) | 290 (202+88) |
| `1D` weighted | *bukan model baru*; `0,58·P_vis + 0,42·P_aud` | 12 prob. |
| `1D` stacking | **Logistic Regression** meta (`C=1.0`) | 12 prob. |

### 4.3 Hasil 6 kelas (held-out, 1.230 klip / 15 aktor)
| Eksperimen | Akurasi | Macro-F1 |
| :--- | :---: | :---: |
| `1A` visual-only | 65,94% | 0,6615 |
| `1B` audio-only | 53,90% | 0,5389 |
| `1C` early fusion | 71,79% | 0,7205 |
| `1D` weighted | 71,22% | 0,7152 |
| `1D` stacking | **72,68%** | **0,7296** |

- `drop_hi`: stacking 72,03%; subset `high_rater_agreement` (lebih mudah): early 73,53%.
- **Catatan**: selisih antar mode fusion (11–18 klip dari 1.230) **tidak signifikan** (bootstrap). Benchmark manusia CREMA-D (Cao et al. 2014) audio-visual ~63,6%.
- Kelemahan per kelas: `FEA` 0,635 & `SAD` 0,637 (lemah); `HAP` 0,865 & `ANG` 0,800` (kuat).

### 4.4 Eksperimen 3 kelompok (Sprint 1b)
- Skema `arousal_3` (frozen): `EXPRESSIVE`={HAP}, `CALM_FLAT`={NEU,SAD,DIS}, `TENSE`={ANG,FEA}.
- Dua pendekatan: **direct** (latih ulang target 3 kelompok) vs **agregasi** (jumlahkan probabilitas 6 kelas).
- Metrik utama: **balanced accuracy** `late_fusion_weighted`, `argmax`, CI95 per aktor.
- Hasil: direct `0,780` vs agregasi `0,758`, selisih `+0,022` CI `[−0,009; +0,054]` → **tidak nyata**. Dua selisih signifikan (audio & stacking) justru menguntungkan **agregasi**.
- **Keputusan: tetap pakai model 6 kelas + agregasi** (`aggregate_probabilities_by_group`). Izin detail: `LOCAL_PROGRESS.md` bagian 1b.3 & 1b.3b.
- Kelemahan: `FEA` hanya ~50–60% terbaca `TENSE`; `CALM_FLAT` mencampur NEU/SAD/DIS (hati-hati pemetaan UI).

### 4.5 Audit domain shift (CREMA-D → RecruitView, n=200, tanpa label)
- Audio-only → **83% `ANG`** (`NEU` 0,5%); visual-only → mentah 67,5% `DIS` + 26,5% `SAD`.
- `late_fusion_stacking` → **91% negatif**; `early_fusion` → 84% negatif.
- **`late_fusion_weighted`** (default) → **79,5% `NEU`** (mitigasi konservatif).
- **Konsekuensi:** performa *in-domain* **tidak menjamin** akurasi pada wawancara Indonesia. Belum ada validasi berlabel.

### 4.6 Artefak
`models/cremad_emotion/`: `visual_model.joblib`, `audio_model.joblib`, `early_fusion_model.joblib`, `late_fusion_meta_model.joblib`, `label_encoder.joblib`, `feature_schema.json`, `metrics_summary.json`.
Catatan: `metrics_summary.json` **versi lama** (belum memuat `balanced_accuracy`, `class_counts`, `majority_baseline`). Bundle 3 kelas (arsip negative result) ada di Drive `models/cremad_emotion_3class/`.

---

## 5. Model 2 — Skor Ringkasan Wawancara (`RecruitView`)

Konfigurasi: `configs/training_recruitview.yaml`. Pipeline: `src/training/recruitview_pipeline.py`. Notebook: `03` (ekstraksi), `04` (training).

### 5.1 Alur
1. **Ekstraksi** `2.011/2.011` klip (0 error) → **372 kolom** fitur *full-clip*.
2. **Fitur**: `rate-normalized` (`long_pause_per_min`, `speech_segment_per_min`, `active_speech_ratio`), `compute_temporal_thirds_deltas`, fitur gaze `uncalibrated_*` (profil default), dan buang kolom jumlah/durasi mentah (`_EXCLUDED_RAW_COUNT_COLS`).
3. **Split** internal `GroupShuffleSplit(0,18)` per `user_no` (dev 1.641 / 271 user; test 366 / 60 user) — **bukan** split resmi RecruitView (1.404/290/317).
4. **Baseline wajib**: `DummyRegressor(strategy="mean")` dan **`Ridge` 5 fitur handcrafted**.
5. **Tuning** Ridge, RandomForest, LightGBM, XGBoost di dev `5-Fold GroupKFold`; pilih dengan `gain < 0,03` → tetap Ridge 5 bila tidak signifikan.
6. **Interpretasi**: `Grouped TreeSHAP`; **output persentil** 0–100 relatif terhadap pool dev.

### 5.2 Hasil (held-out, 366 klip / 60 user)
| Target | Model | Spearman ρ | Concordance | Ridge 5 (ρ/Conc.) |
| :--- | :--- | :---: | :---: | :---: |
| `Overall Performance` | RandomForest | 0,517 | 68,13% | 0,373 / 62,73% |
| `Facial Expression` | RandomForest | 0,515 | 68,04% | 0,398 / 63,62% |
| `Speaking Skills` | RandomForest | 0,508 | 67,60% | 0,341 / 61,69% |
| `Confidence Score` | XGBoost | 0,458 | 65,93% | 0,323 / 60,90% |

- **Batasan**: concordance ~66–68% ≈ 1 dari 3 pasangan salah urut → hanya untuk kategori/persentil kasar. Data berlabel **berbahasa Inggris**. Belum dibandingkan baseline transkrip/embedding.
- `Confidence Score` menunjukkan **instabilitas seleksi** (dev seri RF/XGB; test RF 0,502 > XGB 0,458).

### 5.3 SHAP & persentil
- Kelompok fitur dominan: `Speaking Skills` → `vocal_cadence_pauses` (24,9%); `Confidence` → `facial_expressiveness` (30,3%) + `gaze_eye_contact` (17,8%); `Overall` → `vocal_pitch_energy` (26,8%).
- TreeSHAP **hanya ringkasan observasional** (ada halo effect `active_speech_ratio`), bukan saran kausal.
- Persentil dihitung dari pool **skor asli dev** (`np.sort(y_dev)`) → **terkompresi ke tengah**; hanya indeks relatif.

### 5.4 Artefak
`models/recruitview_evaluator/`: 4 `model_*.joblib` (total ~15 MB), `feature_schema.json`, `metrics_summary.json`.

---

## 6. Modul Konten Bahasa Indonesia (Sprint 3)

- **Rubrik** (`configs/rubrics.yaml` + `src/content/rubric_evaluator.py`): deterministik per `question_id`, tipe `intro` / `behavioral` (**STAR**) / `technical` (non-STAR).
- **LLM**: utama `Ollama Qwen2.5` lokal (`temperature=0`), validasi JSON ketat (menolak criterion ID halusinasi), cache SHA-256 lokal.
- **Privasi**: `allow_cloud_api=false` default; mode cloud opt-in dianonimisasi (email/telepon) + notifikasi UU PDP.
- **Fallback deterministik**: skor berbasis kata kunci bila LLM tidak aktif.
- **Evaluasi golden** (`src/content/golden_eval.py`, notebook `05`): event-level Precision/Recall/F1 filler, jeda, cakupan rubrik.
- **STATUS: belum divalidasi** pada data Indonesia nyata (Golden Set kosong).

---

## 7. Inferensi End-to-End (Rancangan Sprint 4 — BELUM ADA)

Belum ada `infer_single.py`, `feedback_merger.py`, `session_analyzer.py`. Rancangan alur:

1. **Kalibrasi awal** 3–5 s (`fit_camera_screen_calibration`) → jangkar kamera vs layar.
2. Input video jawaban + `question_id`/tipe soal.
3. Praproses (FFmpeg 10 FPS & 16 kHz).
4. Ekstraksi bersama (visual, audio, VAD, STT).
5. **Lapis 1**: kontak mata terkalibrasi, jeda, filler, `head_jitter`, WPM.
6. **Lapis 2**: Model 2 (1× per klip penuh) → persentil.
7. **Lapis 3**: Model 1 pada **sliding window 4,0 s (step 1,5 s)**:
   - fusion `late_fusion_weighted` bila bicara `≥1,5 s` dan `≥40%`; jika tidak → **`visual_fallback`**;
   - **temporal smoothing** 3 window + margin netral `tau=0,45`;
   - `predict_emotion_*` **belum diadaptasi** untuk kelas 3 kelompok (logika netral masih mencari `NEU`).
8. **Konten**: rubrik + LLM.
9. **Merger** → skor 3 pilar, timestamp, saran; **session analyzer** → pola lintas soal.

---

## 8. Struktur Folder

```text
ml/
├── configs/            extractors.yaml, training_cremad.yaml, training_recruitview.yaml, rubrics.yaml
├── notebooks_colab/    01–06 (ekstraksi & training)
├── src/
│   ├── preprocessing/  media_splitter.py
│   ├── extractors/     visual_mediapipe, audio_opensmile, feature_aggregator,
│   │                   gaze_calibration, stt_whisper, filler_detector
│   ├── content/        rubric_evaluator.py, golden_eval.py
│   ├── training/       cremad_pipeline.py, recruitview_pipeline.py
│   └── utils/          config.py
├── models/             cremad_emotion/, recruitview_evaluator/, cremad_emotion_3class/
├── tests/              test_cremad_pipeline, test_recruitview_pipeline,
│                       test_sprint3_content, test_cremad_grouping
└── data/               raw/, processed/, golden_id/  (isi di Drive)
```

---

## 9. Cara Menjalankan

**Colab (disarankan, dependensi lengkap):**
1. `01_extract_cremad_drive.ipynb` → `cremad_features.parquet` (butuh CREMA-D di Drive).
2. `02_train_eval_cremad.ipynb` → eksperimen 6 kelas + audit domain shift.
3. `03_extract_recruitview_drive.ipynb` & `04_train_eval_recruitview.ipynb` → Model 2.
4. `05_eval_sprint3_content_id.ipynb` → evaluasi konten (butuh Golden Set).
5. `06_train_eval_cremad_3class.ipynb` → perbandingan 3 kelompok.
6. Verifikasi: `!python -m pytest -v` (dari `ml/`).

**Lokal (inferensi ringan):** `requirements_app.txt`. **Colab:** `requirements_colab.txt`.

**Status test:** `46 passed` (lokal, `cv2` tersedia; `lightgbm`/`xgboost` opsional untuk sebagian test).

---

## 10. Status & TODO

| Sprint | Fokus | Status |
| :--- | :--- | :--- |
| 1 | CREMA-D 6 kelas | **Selesai** |
| 1b | CREMA-D 3 kelompok | **Selesai** (keputusan: pakai 6 kelas + agregasi) |
| 2 | RecruitView + kalibrasi kamera | **Selesai** (kalibrasi belum terintegrasi end-to-end) |
| 3 | STT ID + filler + rubrik | **Kode selesai**, **belum divalidasi** |
| 4 | Integrasi end-to-end | **Belum dimulai** |

TODO utama:
- [ ] Adaptasi `predict_emotion_*` & `smooth_window_predictions` ke kelas 3 kelompok (aturan `argmax` vs `balanced_prior`, margin `CALM_FLAT`).
- [ ] Integrasi kalibrasi kamera (capture 3–5 s + persist profil per sesi).
- [ ] Kumpulkan & jalankan **Golden Set Indonesia** (ukur P/R/F1 filler, jeda, rubrik).
- [ ] Regenerasi `metrics_summary.json` 6 kelas (field `balanced_accuracy` dll.).
- [ ] Sinkronkan dokumentasi hasil 3 kelas ke `README.md`/`ML_PIPELINE_DESIGN.md`/`PROPOSAL_PROYEK_ML.md`.
- [ ] (Opsional) perbaiki kalibrasi XGBoost (sample weight tidak terbawa di `CalibratedClassifierCV`).

---

## 11. Batasan & Risiko Penting

1. **Domain shift**: Model 1/2 dilatih pada data **akting/wawancara Inggris**; validitas untuk **Indonesia spontan belum terbukti**. Default `late_fusion_weighted` bisa **collapse ke `NEU`**.
2. **Pemetaan UI**: `CALM_FLAT` mencampur NEU/SAD/DIS — jangan peta begitu saja ke "Tenang/Fokus".
3. **Model 1 tanpa gaze**: arah mata masuk lewat blendshape `eyeLook*`; kalibrasi per sesi **tidak** memperbaiki ini.
4. **Model 2**: hanya indeks peringkat kasar (~1/3 pasangan salah urut); persentil terkompresi.
5. **Lisensi**: RecruitView **CC BY-NC 4.0** (non-komersial) — perhatikan dampak ke penggunaan produk.
6. **CI lebar**: held-out hanya 15 aktor (Model 1) / 60 user (Model 2); beda 1–2% bisa jadi noise.
7. **Sprint 3 belum teruji** pada data Indonesia; filler detector bisa false positive dari kata yang gagal ditranskrip.

---

## 12. Parameter Kunci (Cheat Sheet)

| Area | Parameter | Nilai |
| :--- | :--- | :--- |
| Video | `target_fps` / `short_side_px` | `10` / `480` |
| Audio | `sample_rate` / `target_rms` | `16000` / `0.08` |
| VAD | `vad_threshold` / `long_pause_sec` | `0.5` / `1.5` |
| Fusion gate | `min_speech_sec_for_fusion` / `min_speech_ratio_for_fusion` | `1.5` / `0.40` |
| Window | `window_sec` / `step_sec` / smoothing | `4.0` / `1.5` / `3` |
| Inferensi | `default_fusion_mode` / `neutral_margin_tau` | `late_fusion_weighted` / `0.45` |
| CREMA-D | `heldout_test_size` / `n_splits` / group | `0.16` / `5` / `actor_id` |
| RecruitView | `heldout_test_size` / `n_splits` / group | `0.18` / `5` / `user_no` |
| Baseline Model 2 | `min_spearman_gain_over_ridge` | `0.03` |
| STT | `model_size` / `language` | `small` / `id` |

---

*Dokumen ini untuk pemakaian internal. Perbarui bila ada perubahan pipeline atau hasil baru.*
