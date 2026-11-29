# Rancangan Arsitektur & Pipeline Machine Learning V3 — Cakap (Opsi A, *Skew-Free* & *Measurement-First*)

Dokumen ini adalah **Versi 3** arsitektur *end-to-end* **Cakap** berdasarkan [Latar_Belakang.txt](Latar_Belakang.txt), dengan peningkatan metodologi evaluasi, perbaikan *training–serving skew*, dan pemisahan tegas antara **Pengukuran Langsung (*Direct Behavioral Measurements*)** vs **Skor Model ML**.

---

## 1. Flowchart Sederhana Alur Pipeline Penuh (Rancangan Utuh)

Flowchart di bawah menggambarkan alur lengkap sistem **Cakap** pada rancangan penuh (dari awal user menjawab hingga keluar laporan evaluasi akhir):

```mermaid
flowchart TD
    START["1. Kalibrasi Awal (3-5 Detik): Tatap Kamera lalu Tatap Tengah Layar Soal"] --> INPUT["2. Input User: Video Jawaban (.mp4/.webm) + Soal & Tipe Pertanyaan (Intro/STAR/Teknis)"]
    INPUT --> SPLIT["3. Pre-processing (FFmpeg): Pecah Video (10 FPS) & Audio (16kHz WAV)"]

    SPLIT --> EXT_VIS["4A. Ekstraksi Visual: MediaPipe (Ekspresi Wajah, Gerak Kepala, Arah Tatapan)"]
    SPLIT --> EXT_AUD["4B. Ekstraksi Audio: Silero VAD (Jeda Diam) + openSMILE (Nada/Intonasi Suara)"]
    SPLIT --> EXT_TXT["4C. Ekstraksi Teks: faster-whisper (Transkrip Indonesia + Waktu Kata)"]

    EXT_VIS --> M_DIRECT["5A. Pengukuran Langsung (Aturan): Eye Contact Terkalibrasi, Head Jitter, Jeda Macet, WPM & Filler"]
    EXT_AUD --> M_DIRECT
    EXT_TXT --> M_DIRECT

    EXT_VIS --> M1["5B. Model 1 Classical ML (CREMA-D): Deteksi Suasana Ekspresi Wajah & Suara"]
    EXT_AUD --> M1

    EXT_VIS --> M2["5C. Model 2 Classical ML (RecruitView): Skor Ringkasan Delivery & Kepercayaan Diri"]
    EXT_AUD --> M2

    EXT_TXT --> M_CONTENT["5D. Evaluasi Konten: Rubrik per Soal + LLM (Ollama/Free API) Cek Relevansi, Teknis, & STAR"]

    M_DIRECT --> MERGE["6. Penggabung Hasil & Pembuat Saran (Feedback Merger)"]
    M1 --> MERGE
    M2 --> MERGE
    M_CONTENT --> MERGE

    MERGE --> OUT1["7A. Output Per Jawaban: Skor 3 Pilar (Konten, Vokal, Visual) + Detik Kejadian + Saran Konkret"]
    OUT1 --> OUT2["7B. Output Akhir Sesi (4-6 Soal): Pola Masalah Berulang & Pertanyaan Terlemah"]
```

---

## 2. Pemisahan Tegas 3 Lapis Peran (Prinsip Inti V3)

Agar produk Cakap jujur, *actionable*, dan selaras dengan syarat akademik mata kuliah ML, arsitektur dibagi menjadi 3 lapis yang tidak saling tumpang tindih:

| Lapis | Komponen / Dataset | Peran di Produk Cakap | Peran Akademik (Kuliah ML) |
| :--- | :--- | :--- | :--- |
| **Lapis 1: Direct Behavioral Measurements** *(Sumber Utama Saran & Timestamp)* | `Silero VAD`, Acoustic-First Filler Detector, Kalibrasi Kamera-vs-Layar, & `MediaPipe` Head Jitter | Menghasilkan **saran konkret bertimestamp** (*"detik 00:14 jeda diam 2.3s"*, *"kata pengisi 'emm' 6x/menit"*, *"pandangan lepas dari area layar/kamera"*). | Validasi *event-level* Precision/Recall pada *golden set* Indonesia. |
| **Lapis 2: Model 2 — Interview Summary Regressors** | `AI4A-lab/RecruitView` (`2.011` klip, `>300` partisipan) | Memberikan **skor ringkasan & ranking relatif kasar** (*Visual Engagement, Speaking Skills, Confidence*). **SHAP hanya pendukung ringkasan, bukan sumber saran perilaku.** | Wajib diuji melawan baseline **`DummyRegressor`** & **`Ridge` (5 fitur buatan tangan)**; evaluasi Spearman $\rho$ & Pairwise Concordance. |
| **Lapis 3: Model 1 — Multimodal Emotion Classifier** | `CREMA-D` (`7.442` klip, `91` aktor, 6 kelas) | **Insight sekunder** yang dipetakan ke indikator ramah-latihan (*Ekspresif/Hangat, Netral/Fokus, Tegang/Kurang Rileks*). **Dilarang menampilkan label negatif mentah** seperti *"jijik (DIS)"*. | **Proyek Inti Mata Kuliah ML:** Eksperimen lengkap *Visual-Only vs Audio-Only vs Early vs Late Fusion* dengan *15-actor Held-Out Test Set* & `CalibratedClassifierCV`. |

---

## 3. Arsitektur Teknis Detail (Inference Flow V3)

```mermaid
flowchart TD
    CAL["Pre-Session 3-5s Calibration: Tatap Lensa Kamera lalu Tatap Tengah Layar Soal"] --> IN["Input User: Video Jawaban (.mp4/.webm) + question_id + question_type"]
    IN --> PREP["Pre-processing (FFmpeg): Video 10 FPS (480px) + Audio 16kHz Mono WAV"]

    %% Shared Extractors (Run Once)
    PREP --> VAD["Silero VAD: Segmen Bicara Aktif & Jeda Macet (>1.5s)"]
    PREP --> STT["faster-whisper (word_timestamps=True + initial_prompt filler ID)"]
    PREP --> PROSODY["openSMILE eGeMAPSv02 (VAD-Masked + RMS Normalized)"]
    PREP --> FACE["MediaPipe Face Landmarker: 478 Landmarks, 52 Blendshapes (Symmetric), Rel. Pose, Iris"]

    %% Lapis 1: Direct Behavioral Measurements
    VAD --> FILLER["Acoustic-First Filler Detector (VAD-untranscribed speech + flat vowel + lexicon)"]
    STT --> FILLER
    FACE --> DIRECT_VIS["Direct Visual Metrics: Head Jitter & Screen-Calibrated Eye Contact"]
    CAL --> DIRECT_VIS

    %% Lapis 3: Model 1 CREMA-D (Academic Core / Secondary Insight)
    FACE --> WIN_AGG["Sliding Window (4.0s, Step 1.5s) + Cek Active Speech (>=1.5s & >=40%)"]
    PROSODY --> WIN_AGG
    VAD --> WIN_AGG
    WIN_AGG -->|"Speech >= 1.5s & >= 40%"| M1_FUS["Model 1 Calibrated Fusion (CREMA-D, no abs pose)"]
    WIN_AGG -->|"Speech < 1.5s (Hening)"| M1_VIS["Model 1A Calibrated Visual-Only Fallback"]
    M1_FUS --> SMOOTH["Temporal Smoothing (3-Window Avg) + Neutral Margin (tau=0.45): Insight Sekunder"]
    M1_VIS --> SMOOTH

    %% Lapis 2: Model 2 RecruitView (Summary Score)
    FACE --> CLIP_AGG["Full-Clip Aggregator (Rate per Menit, Ratio, & Locked Gaze Schema)"]
    DIRECT_VIS --> CLIP_AGG
    PROSODY --> CLIP_AGG
    VAD --> CLIP_AGG
    CLIP_AGG --> M2["Model 2 (RecruitView vs Ridge/Dummy Baseline): Skor Ringkasan Relatif"]

    %% Content Module: Per-question_id Rubric + Optional Follow-up RAG
    STT --> RUBRIC["Rubrik Deterministik per question_id & Tipe Soal (Intro / STAR / Teknis)"]
    RUBRIC --> LLM["Private Local LLM (Ollama Qwen2.5 Utama) / Opt-in Cloud Free API (JSON Schema + Cache)"]

    %% Merger
    VAD --> MERGER["Rule-Based Evidence Merger (Direct Indicators Utama + Model 2 Ringkasan + Model 1 Insight)"]
    FILLER --> MERGER
    DIRECT_VIS --> MERGER
    SMOOTH --> MERGER
    M2 --> MERGER
    LLM --> MERGER
    MERGER --> OUT["Output: Feedback Bertimestamp + Skor + Cross-Question Session Patterns"]
```

---

## 4. Detail Sprint 1 (`CREMA-D` — Perbaikan *Skew* & Metodologi Ketat)

Seluruh kode Sprint 1 sudah diimplementasikan dan diperbaiki dari temuan review:

1. **Penghapusan *Training–Serving Skew* (`src/` & `configs/`):**
   - **Konsistensi Visual:** Menghapus *baseline centering* yang tidak konsisten pada Model 1; membuang seluruh fitur pose kepala absolut (`vis_{yaw,pitch,roll}_deg_{mean,min,max}`) dari `split_feature_columns` agar model tidak menghafal posisi kamera studio vs webcam laptop, dan hanya memakai gerak relatif (`std`, `iqr`, `vel_mean`, `head_jitter_rms`) + blendshapes simetris.
   - **Konsistensi Kanal Audio:** Menerapkan `normalize_audio_rms(target_rms=0.08)` di training dan inference sebelum `openSMILE eGeMAPSv02` pada segmen bicara aktif (*VAD-masked*).
   - **Stabilitas Window Audio:** `window_sec = 4.0s`, `step_sec = 1.5s`, syarat minimal bicara aktif **`>= 1.5s` dan `>= 40%`** sebelum memakai fusion audio (`min_speech_sec_for_fusion: 1.5`, `min_speech_ratio_for_fusion: 0.40`). Jika kurang, otomatis fallback ke **Visual-Only** (`Model 1A`).
   - **Temporal Smoothing:** Probabilitas antar window dirata-ratakan pada `3` window berurutan (`smooth_window_predictions`) sebelum `neutral_margin_tau = 0.45` agar timeline tidak berkedip.

2. **Metodologi Evaluasi Akademik Tanpa Bias (`src/training/cremad_pipeline.py`):**
   - **Lockbox Held-Out Test Set (`GroupShuffleSplit`):** ~16% aktor (`~15` aktor `CREMA-D`) dipisahkan sejak awal dan **tidak pernah disentuh** selama CV maupun pemilihan model.
   - **Dev Set (`~76` aktor) Tuning & Kalibrasi:** `5-Fold GroupKFold(groups=actor_id)` dengan *light hyperparameter grid* per keluarga model (`LogisticRegression`, `SVC-RBF`, `RandomForest`, `LightGBM`, `XGBoost`, `CatBoost`), diikuti **`CalibratedClassifierCV(method='sigmoid')`** per fold sebelum *Late Fusion* (`Weighted Blend` & `Stacking LogisticRegression`) dan penerapan $\tau$.
   - **Skenario Data Lengkap:** `all` (`LO+MD+HI+XX`), `drop_hi` (`LO+MD+XX`), dan `high_rater_agreement` (berdasarkan kolom `agreement` dari `tabulatedVotes.csv` + `summaryTable.csv`).
   - **Human Benchmark (Cao et al., 2014):** Audio-only **~40.9%**, Face-only **~58.2%**, Audio-Visual **~63.6%**.

3. **Pemetaan Produk Cakap (Non-Offensive Insight):**
   - Di UI produk, kelas `CREMA-D` dipetakan aman: `HAP` $\rightarrow$ *Ekspresif / Hangat*, `NEU` $\rightarrow$ *Tenang / Fokus*, `FEA`/`ANG`/`SAD`/`DIS` $\rightarrow$ *Terlihat Tegang / Kurang Rileks* (tidak pernah mencetak label kasar seperti *"jijik"*).

---

## 5. Rancangan Sprint 2–4 (Peningkatan V3)

### 5.1 Sprint 2 — Kalibrasi Kamera & Model 2 (`RecruitView`)
- **Kalibrasi Kamera-vs-Layar (3–5 detik di awal sesi):** Kandidat diminta melihat lensa kamera (2 detik) lalu melihat tengah layar tempat pertanyaan tampil (2 detik). `eye_contact` dan `look_down_ratio` didefinisikan sebagai deviasi dari rentang kalibrasi user sendiri (mencegah membaca soal di layar laptop dianggap membaca contekan).
- **Kunci Ekstraktor Gaze (Tanpa "Opsional"):** Pilih **satu** standar sejak awal (misal **MediaPipe Iris/Blendshapes** agar ringan di CPU, atau **`L2CS-Net`** wajib di Colab + inference) dan kunci di `feature_schema.json`.
- **Validasi Baseline & Lisensi `RecruitView`:**
  - Verifikasi langsung nama kolom `metadata.jsonl`, bahasa, dan lisensi **CC BY-NC 4.0 (riset non-komersial)** di Google Colab sebelum training.
  - Wajib bandingkan model tree (`LightGBM`/`XGBoost`) melawan **`DummyRegressor`** dan **`Ridge` (5 fitur buatan tangan)**. Jika peningkatannya tipis, pilih model sederhana yang lebih jujur.
  - Sajikan skor `RecruitView` sebagai **persentil/ranking relatif terhadap pool data** (*indeks ringkasan kasar*), bukan klaim skor absolut.

### 5.2 Sprint 3–4 — Filler *Acoustic-First*, Rubrik per `question_id`, & Privasi UU PDP
- **STT & Acoustic-First Filler Detector:**
  - Isi `initial_prompt` `faster-whisper` dengan contoh gumaman alami Bahasa Indonesia (misal `"Eh, jadi, emm, anu, menurut saya..."`) agar disfluency lebih sering dipertahankan.
  - Jadikan **deteksi akustik** sebagai jalur utama: segmen suara aktif `Silero VAD` yang tidak menghasilkan kata pada `word_timestamps` Whisper + vokal datar memanjang (`low pitch variance`).
  - Kata `"itu"` tidak masuk lexicon tunggal—hanya dihitung sebagai filler bila muncul berulang beruntun (`"itu... itu..."`).
- **Rubrik per `question_id` & Tipe Soal (Pengganti RAG Overkill):**
  - Untuk bank soal statis Cakap, petakan setiap `question_id` langsung ke **rubrik & poin kunci deterministik** sesuai tipe soal:
    - `intro` (*Perkenalan Diri*: relevansi, ringkas, pengalaman kunci)
    - `behavioral` (*Pengalaman Kerja*: struktur **STAR**)
    - `technical` (*Konsep SWE/AI*: definisi, mekanisme, *trade-off* — **tidak dipaksa pakai STAR**)
  - *RAG (FAISS/BM25)* disimpan khusus untuk **ekspansi masa depan** bila mendukung pertanyaan *follow-up* dinamis.
  - Pertahankan validasi skema JSON ketat + **caching respons lokal** (`temperature=0` untuk konsistensi maksimal).
- **Privasi & Kepatuhan Data Biometrik (UU PDP No. 27/2022):**
  - Rekaman wajah dan suara adalah data biometrik spesifik. Video mentah diproses lokal secara *ephemeral* dan tidak pernah diunggah ke pihak ketiga.
  - Jadikan **`Ollama` (`Qwen2.5`) lokal** sebagai jalur utama mode privat. Jika menggunakan Free Cloud API (`Groq`/`Gemini`), tampilkan pemberitahuan *opt-in* bahwa sebagian free tier provider dapat menyimpan/memakai prompt untuk peningkatan model, dan kirim hanya transkrip teranonimisasi.
- **Evaluasi Golden Test Set Indonesia (15–20 Klip):**
  - Dipakai khusus untuk **Precision/Recall berbasis kejadian filler** dan *end-to-end smoke test* (bukan untuk mengukur Spearman rubrik LLM atau mengkalibrasi ambang emosi $\tau$).

---

## 6. Struktur Direktori Saat Ini (Sprint 1) & Ekspansi Sprint 2–4

```text
Cakap/ml/
├── Latar_Belakang.txt
├── ML_PIPELINE_DESIGN.md            # Dokumen V3 ini
├── README.md
├── requirements_colab.txt
├── requirements_app.txt
├── configs/
│   ├── extractors.yaml              # FPS=10, VAD min 1.5s (40%), RMS norm, smoothing=3
│   ├── training_cremad.yaml         # Held-out 16%, 5-fold GroupKFold, param_grids, sigmoid cal
│   └── [Sprint 2-4: training_recruitview.yaml, rubrics.yaml]
├── notebooks_colab/
│   ├── 01_extract_cremad_drive.ipynb
│   ├── 02_train_eval_cremad.ipynb
│   └── [Sprint 2: 03_extract_recruitview_drive.ipynb, 04_train_eval_recruitview.ipynb]
├── src/
│   ├── utils/config.py
│   ├── preprocessing/media_splitter.py
│   ├── extractors/
│   │   ├── visual_mediapipe.py
│   │   ├── audio_opensmile.py       # Silero VAD + RMS normalization + openSMILE eGeMAPS
│   │   └── feature_aggregator.py    # Clip aggregation + sliding windows + temporal smoothing
│   └── training/
│       └── cremad_pipeline.py       # Held-out split, tuning, CalibratedClassifierCV, domain shift
├── models/cremad_emotion/
└── tests/test_cremad_pipeline.py
```
