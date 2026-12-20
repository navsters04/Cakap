# Rancangan Arsitektur & Pipeline Machine Learning V3 — Cakap (Opsi A, *Skew-Free* & *Measurement-First*)

Dokumen ini adalah **Versi 3** arsitektur *end-to-end* **Cakap** berdasarkan [Latar_Belakang.txt](Latar_Belakang.txt), dengan peningkatan metodologi evaluasi, perbaikan *training–serving skew*, dan pemisahan tegas antara **Pengukuran Langsung (*Direct Behavioral Measurements*)** vs **Skor Model ML**.

---

## 1. Dataset yang Digunakan & Pemetaan Model yang Dilatih

Tidak semua komponen di **Cakap** dilatih dari nol: model *Classical ML* (**Model 1** dan **Model 2**) dilatih pada dua dataset video/audio publik dengan fungsi berbeda, pengukuran langsung (*Lapis 1*) memakai kalibrasi per sesi serta validasi *golden set*, sedangkan ekstraksi fitur dan STT memanfaatkan model *pretrained*.

| Dataset / Sumber Data | Skala, Karakteristik, & Domain | Digunakan untuk Apa? | Model / Komponen yang Dihasilkan | Status |
| :--- | :--- | :--- | :--- | :--- |
| **`CREMA-D`** *(Crowd-sourced Emotional Multimodal Actors Dataset)* | **`7.442` klip video + audio** (`7.441` lolos filter kualitas), **`91` aktor**, `12` kalimat, **`6` kelas emosi** (`ANG`, `DIS`, `FEA`, `HAP`, `NEU`, `SAD`), intensitas `LO/MD/HI/XX`, serta `summaryTable.csv` & `tabulatedVotes.csv`. Domain: ekspresi emosi berakting. | **Melatih Model 1 — Klasifikasi Emosi Multimodal** (*Lapis 3 & Proyek Inti Kuliah ML*) dengan *Lockbox Held-Out Test* (`16%` / `15` aktor) + `5-Fold GroupKFold` by `actor_id` + kalibrasi `sigmoid`. | `models/cremad_emotion/`: **`visual_model.joblib`** (`LogisticRegression`, `202` fitur; *visual fallback* & input `Late Fusion`), **`audio_model.joblib`** (`XGBoost`, `88` fitur `eGeMAPSv02`), **`early_fusion_model.joblib`** (`LightGBM`, `290` fitur), dan **`late_fusion_meta_model.joblib`** (`Stacking`, `72,68%` *in-domain*). **Default produksi memakai `late_fusion_weighted` (`0,58 Vis + 0,42 Aud`, `71,22%`)** sebagai mitigasi konservatif *domain shift* (`79,5% NEU` vs `9,0% NEU` tanpa label *ground truth*). | **Selesai (`Sprint 1` 6 kelas, `1b` 3 kelompok, `1c` WavLM) + Audit Domain Shift (`Sprint 2`)** |
| **`AI4A-lab/RecruitView`** *(Hugging Face, lisensi **`CC BY-NC 4.0`**)* | **`2.011` klip video wawancara kerja naturalistik** dari `331` sesi (`>300` partisipan), dilengkapi `27.000+` penilaian berpasangan psikolog klinis pada *English interviews* (`12` target; split resmi `1.404/290/317`). | **1) Melatih Model 2 — Regresor Skor Ringkasan Wawancara** (*Lapis 2*) pada **split internal `GroupShuffleSplit` `18% user_no`** (`4` target prioritas) + `5-Fold GroupKFold` by `user_no`.<br>**2) Audit *Domain Shift* Model 1** (tanpa label emosi) lewat `recruitview_sample_features.parquet`. | `models/recruitview_evaluator/`: Model terpilih `RandomForestRegressor` (`Overall Performance`, `Facial Expression`, `Speaking Skills` — $\rho$ `0,508–0,517`) & `XGBRegressor` (`Confidence Score` — $\rho$ `0,458`), melampaui baseline minimal `DummyRegressor` & `Ridge` (`5` fitur) untuk persentil indikatif (`0–100`). | **Ekstraksi & Training Selesai (`Sprint 2`)** |
| **Kalibrasi Tatapan Awal Sesi** *(Data Sesaat per User)* | Video singkat **`3–5` detik** di awal sesi saat pengguna melihat lensa kamera vs tengah layar soal (*ephemeral*, lokal). | **Kalibrasi *Direct Eye Contact* per Sesi** (*Lapis 1*) lewat `fit_camera_screen_calibration` — **bukan** untuk melatih model ML global. | Parameter jangkar kamera-vs-layar per sesi untuk menghitung `calibrated_eye_contact_ratio`, `look_down_ratio`, dan segmen `off_screen_segments` bertimestamp secara jujur. | **Kode Siap Uji (`Sprint 2`)** |
| **Golden Test Set Indonesia** *(Kurasi Lokal Tim)* | **`15–20` klip simulasi wawancara Bahasa Indonesia** lengkap dengan anotasi waktu kejadian (*filler*, jeda hening, lepas layar). | **Hanya untuk Validasi & Uji Sistem (`Testing Only`)**, **tidak** digunakan untuk melatih Model 1/Model 2 maupun menyetel ambang $\tau$. | Evaluasi *event-level* **Precision/Recall** deteksi kata pengisi (*Acoustic-First* + STT) & pengukuran Lapis 1 serta *end-to-end smoke test* rubrik `configs/rubrics.yaml`. | **Rencana (`Sprint 3–4`)** |

> **Catatan Komponen *Pretrained* & Deterministik (Tidak Dilatih Ulang):**
> - **Ekstraksi Fitur Terpadu (`Sprint 1–2`):** Menggunakan `MediaPipe Face Landmarker` (`478` *landmarks*, `52` *ARKit blendshapes*, iris `468 & 473`), `Silero VAD`, dan `openSMILE eGeMAPSv02` (`88` fitur akustik) secara langsung sebagai *feature extractor* tanpa melatih ulang jaringan deep learning pengenalan wajah/suara. Sejak `Sprint 1c`, **`WavLM`** (encoder dibekukan) tersedia sebagai alternatif/embedding audio untuk Model 1.
> - **Transkripsi & Evaluasi Konten (`Sprint 3–4`):** Menggunakan **`faster-whisper`** (*pretrained STT* dengan `initial_prompt` gumaman Bahasa Indonesia), **Rubrik Deterministik per `question_id`** (`intro`, `behavioral` STAR, `technical`), dan LLM lokal **`Ollama` (`Qwen2.5`)** (atau Cloud API *opt-in*) tanpa melakukan *fine-tuning* LLM.

---

## 2. Algoritma Machine Learning Klasik yang Dilatih & Digunakan

Pada arsitektur **Two-Stage Hybrid** V3, fitur tabular dari wajah dan suara dilatih menggunakan algoritma **Classical Machine Learning** agar ringan di CPU dan tidak mudah *overfit*. Tabel di bawah hanya memuat **algoritma dan metode inti yang aktif terpilih** pada **Model 1 (`CREMA-D`)** dan **Model 2 (`RecruitView`)**; model yang hanya menjadi pembanding eksperimen (`SVC`, `RandomForestClassifier`, `CatBoostClassifier` pada Sprint 1 serta `DummyRegressor`, `Ridge 5 Fitur/Full`, dan `LGBMRegressor` pada Sprint 2) dicatat pada rincian metodologi di **Bagian 7** & **Bagian 8**.

| Algoritma / Metode | Dipakai di Model Apa | Perannya Apa |
| :--- | :--- | :--- |
| **`LogisticRegression`** | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif* (`visual_model.joblib` & opsi `late_fusion_meta_model.joblib`) | **1.** Sebagai pengklasifikasi ekspresi **visual** dari fitur wajah dan gerakan kepala pengguna (sekaligus cadangan/*fallback* saat diam dan pemasok utama $P_{\text{visual}}$ berbobot **`0,58`** pada *default* inferensi `late_fusion_weighted`).<br>**2.** Sebagai *meta-classifier* mode alternatif `late_fusion_stacking` (skor titik *in-domain* **`72,68%`**, setara secara statistik dengan `Weighted` & `Early Fusion`, namun tidak dijadikan default produksi karena memprediksi `91%` emosi negatif pada uji wawancara tanpa label `RecruitView`). |
| **`XGBClassifier`** (*XGBoost*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif* (`audio_model.joblib`) | Sebagai pengklasifikasi emosi dari fitur **audio/suara** pengguna (nada/pitch, kenyaringan, dan warna suara pada segmen bicara aktif), lalu mengirim probabilitas $P_{\text{audio}}$ berbobot **`0,42`** untuk digabungkan dengan hasil visual. |
| **`LGBMClassifier`** (*LightGBM*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif — Mode Alternatif* (`early_fusion_model.joblib`) | Sebagai model penggabungan awal (*Early Fusion*) yang membaca seluruh fitur wajah dan suara sekaligus dalam satu model (`71,79%` pada `all`, dan `73,53%` pada subset *high rater agreement* yang lebih mudah), tersedia sebagai mode alternatif 1-tahap. |
| **`CalibratedClassifierCV`** (*Platt Scaling*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Aktif di Semua Jalur (Kunci Default `late_fusion_weighted`)* | Menyelaraskan probabilitas visual & suara secara *out-of-fold* sebelum penggabungan berbobot **`0,58 × P_visual + 0,42 × P_audio`** (**`71,22%`** *in-domain*), dipilih sebagai **mitigasi konservatif *post-hoc*** agar ketidaksepakatan visual & suara turun ke bawah ambang `tau=0,45` (`79,5%` bergeser ke `NEU`, tetap butuh validasi berlabel). |
| **`RandomForestRegressor`** | **Model 2 (`RecruitView` — Skor Ringkasan Wawancara)**<br>*Dipakai Aktif — 3 Target (Sprint 2)* | Memprediksi skor ringkasan performa dan peringkat relatif kasar pada target **`Overall Performance`** (Spearman $\rho$ **`0,517`**, Concordance **`68,13%`**), **`Facial Expression`** ($\rho$ **`0,515`**, Conc. **`68,04%`**), dan **`Speaking Skills`** ($\rho$ **`0,508`**, Conc. **`67,60%`**) pada split internal `18% user_no`. |
| **`XGBRegressor`** (*XGBoost*) | **Model 2 (`RecruitView` — Skor Ringkasan Wawancara)**<br>*Dipakai Aktif — `Confidence Score` (Sprint 2)* | Dipilih murni lewat 5-Fold Dev CV untuk target **`Confidence Score`** (Held-Out Spearman $\rho$ **`0,458`**, Concordance **`65,93%`**; selisih dengan `RF` masih dalam batas *noise* sampel). |
| **`Grouped TreeSHAP`** *(`TreeExplainer`)* | **Model 2 (`RecruitView` — Skor Ringkasan Wawancara)**<br>*Penjelas Skor Ringkasan (Sprint 2)* | Membantu menjelaskan kelompok sinyal perilaku mana (misalnya kontak mata, kelancaran jeda, atau ekspresi wajah) yang paling memengaruhi skor ringkasan akhir, bukan untuk saran bertimestamp. |

> **Ringkasan Pemisahan Peran:** Algoritma *Classical ML* di atas hanya dipakai untuk **Model 1 (`CREMA-D`)** dan **Model 2 (`RecruitView`)** (rincian teknis *hyperparameter* dan validasi tercantum pada **Bagian 7** & **Bagian 8**). Sementara itu, **Lapis 1** (kontak mata terkalibrasi, jeda diam `Silero VAD`, *Acoustic-First Filler*, *WPM*) bekerja dengan pengukuran langsung/deterministik, dan **Evaluasi Konten** memakai *pretrained* `faster-whisper` + rubrik statis + LLM (`Ollama Qwen2.5`).

---

## 3. Flowchart Sederhana Alur Pipeline Penuh (Rancangan Utuh)

Flowchart di bawah menggambarkan alur lengkap sistem **Cakap** pada rancangan penuh (dari tahap **Config & Setup**, kalibrasi awal, input jawaban user, hingga keluar laporan evaluasi akhir):

```mermaid
flowchart TD
    subgraph S0["0. Config dan Setup Sistem"]
        CFG["0A. Config: File YAML & Schema"]
        SETUP["0B. Setup: Dependencies, Pretrained Tools, Model .joblib & LLM"]
        CFG --> SETUP
    end

    SETUP --> S1["1. Kalibrasi Awal (3-5 Detik): Kamera vs Tengah Layar"]
    S1 --> S2["2. Input User: Video Jawaban + Soal & Tipe Pertanyaan"]
    S2 --> S3["3. Pre-processing (FFmpeg): Video 10 FPS & Audio 16kHz WAV"]

    S3 --> E1["4A. Visual: MediaPipe (Wajah, Kepala, Gaze)"]
    S3 --> E2["4B. Audio: Silero VAD & openSMILE"]
    S3 --> E3["4C. Teks: faster-whisper (Transkrip ID)"]

    E1 --> BUS(["Kumpulan Fitur Multimodal & Transkrip"])
    E2 --> BUS
    E3 --> BUS

    BUS -->|"Vis + Aud + Txt"| A1["5A. Pengukuran Langsung: Eye Contact, Jitter, Jeda, WPM, Filler"]
    BUS -->|"Vis + Aud"| A2["5B. Model 1 CREMA-D (Terlatih): Late Fusion Weighted (0.58 Vis + 0.42 Aud) / Visual Fallback"]
    BUS -->|"Vis + Aud"| A3["5C. Model 2 (RecruitView - Sprint 2): Skor Ringkasan Delivery"]
    BUS -->|"Txt + Rubrik"| A4["5D. Evaluasi Konten (Sprint 3): Rubrik Soal + LLM (Ollama/API)"]

    A1 --> M["6. Penggabung Hasil (Feedback Merger)"]
    A2 --> M
    A3 --> M
    A4 --> M

    M --> O1["7A. Output Per Jawaban: Skor 3 Pilar, Timestamp & Saran Konkret"]
    O1 --> O2["7B. Output Akhir Sesi (4-6 Soal): Pola Berulang & Soal Terlemah"]
```

### Pemetaan `Config` & `Setup` pada Project Cakap ML
- **Config yang sudah ada (Sprint 1):**
  - `configs/extractors.yaml`: mengatur `target_fps`, `short_side_px`, ambang `Silero VAD`, normalisasi `RMS`, ukuran *sliding window*, serta ambang `neutral_margin_tau` — dimuat oleh `src/utils/config.py` (`load_yaml_config`).
  - `configs/training_cremad.yaml`: mengatur skenario data (`all`, `drop_hi`, `min_rater_agreement`), `GroupShuffleSplit` & `GroupKFold`, kalibrasi `sigmoid`, dan *hyperparameter grid* 6 model.
  - **Tambahan Sprint 2–4 (Rancangan):** `configs/training_recruitview.yaml`, `configs/rubrics.yaml` (rubrik per `question_id` & tipe soal), serta artefak `feature_schema.json`.
- **Setup yang sudah ada (Sprint 1) & lanjutan (Sprint 2–4):**
  - *Environment Setup:* `requirements_colab.txt` (batch Colab) dan `requirements_app.txt` (inference lokal).
  - *Model & Extractor Setup:* unduh/muat otomatis `face_landmarker.task` (`ensure_face_landmarker_model` di `src/extractors/visual_mediapipe.py`), inisialisasi `Silero VAD` & `openSMILE eGeMAPSv02` (`src/extractors/audio_opensmile.py`), serta pemuatan model terlatih (`load_cremad_bundle` `.joblib`). Pada Sprint 2–4 ditambah inisialisasi Model 2 (`RecruitView`), `faster-whisper`, dan `Ollama` (`Qwen2.5`) / Cloud API *opt-in*.

---

## 4. Pemisahan Tegas 3 Lapis Peran (Prinsip Inti V3)

Agar produk Cakap jujur, *actionable*, dan selaras dengan syarat akademik mata kuliah ML, arsitektur dibagi menjadi 3 lapis yang tidak saling tumpang tindih:

| Lapis | Komponen / Dataset | Peran di Produk Cakap | Peran Akademik (Kuliah ML) |
| :--- | :--- | :--- | :--- |
| **Lapis 1: Direct Behavioral Measurements** *(Sumber Utama Saran & Timestamp)* | `Silero VAD`, Acoustic-First Filler Detector, Kalibrasi Kamera-vs-Layar, & `MediaPipe` Head Jitter | Menghasilkan **saran konkret bertimestamp** (*"detik 00:14 jeda diam 2.3s"*, *"kata pengisi 'emm' 6x/menit"*, *"pandangan lepas dari area layar/kamera"*). | Validasi *event-level* Precision/Recall pada *golden set* Indonesia. |
| **Lapis 2: Model 2 — Interview Summary Regressors** | `AI4A-lab/RecruitView` (`2.011` klip, `>300` partisipan) | Memberikan **skor ringkasan & ranking relatif kasar** (*Visual Engagement, Speaking Skills, Confidence*). **SHAP hanya pendukung ringkasan, bukan sumber saran perilaku.** | Wajib diuji melawan baseline **`DummyRegressor`** & **`Ridge` (5 fitur buatan tangan)**; evaluasi Spearman $\rho$ & Pairwise Concordance. |
| **Lapis 3: Model 1 — Multimodal Emotion Classifier** | `CREMA-D` (`7.442` klip, `91` aktor, 6 kelas) | **Insight sekunder** yang dipetakan ke indikator ramah-latihan (*Ekspresif / Hangat, Tenang / Fokus, Terlihat Tegang / Kurang Rileks*). **Dilarang menampilkan label negatif mentah** seperti *"jijik (DIS)"*. | **Proyek Inti Mata Kuliah ML:** Eksperimen lengkap *Visual-Only vs Audio-Only vs Early vs Late Fusion* dengan *15-actor Held-Out Test Set* & `CalibratedClassifierCV`. |

---

## 5. Arsitektur Teknis Detail (Inference Flow V3)

```mermaid
flowchart TD
    subgraph G0["0. Config dan Setup Layer"]
        CFG_T["Config (config.py): extractors.yaml, rubrics.yaml, feature_schema.json"]
        SETUP_T["Setup: requirements, MediaPipe Task, Silero VAD, openSMILE, Whisper, Bundle CREMA-D (.joblib) & RecruitView, Ollama"]
        CFG_T --> SETUP_T
    end

    SETUP_T --> CAL["Pre-Session Calibration (3-5s): Lensa Kamera vs Layar Soal"]
    CAL --> IN["Input User: Video (.mp4/.webm) + question_id + question_type"]
    IN --> PREP["Pre-processing (FFmpeg): Video 10 FPS (480px) & Audio 16kHz Mono WAV"]

    subgraph G1["1. Shared Extractors (Dijalankan Sekali)"]
        FACE["MediaPipe Face Landmarker: 478 Landmarks, Blendshapes, Rel. Pose, Iris"]
        PROSODY["openSMILE eGeMAPSv02: VAD-Masked + RMS Norm (0.08)"]
        VAD["Silero VAD: Segmen Bicara Aktif & Jeda (>1.5s)"]
        STT["faster-whisper: Transkrip & Word Timestamps"]
    end

    PREP --> FACE
    PREP --> PROSODY
    PREP --> VAD
    PREP --> STT

    FACE --> CTX(["Shared Feature & Timestamp Context"])
    PROSODY --> CTX
    VAD --> CTX
    STT --> CTX

    subgraph L1["2A. Lapis 1: Direct Measurements"]
        DIRECT["Head Jitter, Calibrated Eye Contact, Jeda (>1.5s), WPM & Acoustic-First Filler"]
    end

    subgraph L2["2B. Lapis 2: Model 2 RecruitView"]
        CLIP_AGG["Full-Clip Aggregator (Rate/Min, Ratio, Locked Gaze)"]
        M2["Model 2 Regressors (vs Ridge/Dummy): Skor Ringkasan"]
        CLIP_AGG --> M2
    end

    subgraph L3["2C. Lapis 3: Model 1 CREMA-D (Terlatih Sprint 1)"]
        WIN_AGG["Sliding Window 4.0s (Step 1.5s) + Cek Active Speech"]
        M1_FUS["Bicara >= 1.5s & 40%: Late Fusion Weighted (0.58*LogReg Vis + 0.42*XGBoost Aud) / Alt: Stacking & Early"]
        M1_VIS["Hening / < 1.5s: Visual Fallback (LogReg Visual C=0.2)"]
        SMOOTH["3-Window Smoothing + Margin (tau=0.45)"]
        WIN_AGG --> M1_FUS
        WIN_AGG --> M1_VIS
        M1_FUS --> SMOOTH
        M1_VIS --> SMOOTH
    end

    subgraph L4["2D. Evaluasi Konten"]
        RUBRIC["Rubrik Deterministik per question_id (Intro / STAR / Teknis)"]
        LLM["Ollama Qwen2.5 (Privat) / Opt-in Cloud API (JSON + Cache)"]
        RUBRIC --> LLM
    end

    CTX --> DIRECT
    CTX --> CLIP_AGG
    CTX --> WIN_AGG
    CTX --> RUBRIC

    DIRECT --> MERGER["3. Rule-Based Evidence Merger (Direct Utama + Model 2 + Model 1 + Konten)"]
    M2 --> MERGER
    SMOOTH --> MERGER
    LLM --> MERGER

    MERGER --> OUT["4. Output: Skor 3 Pilar, Timestamp Kejadian & Cross-Question Patterns"]
```

> **Catatan Aliran Parameter:** Seluruh ambang (`target_fps`, `vad_threshold`, `target_rms`, `window_sec`, `tau`) dan daftar rubrik dari `configs/*.yaml` serta `feature_schema.json` dimuat pada tahap **Config & Setup Layer** lalu diteruskan ke modul terkait agar alur diagram tetap bersih tanpa garis silang.

---

## 6. Gambaran Output Akhir Sistem *(Contoh Ilustrasi Rancangan Penuh — Target Sprint 4)*

Untuk menyamakan pemahaman antara tim ML, Backend, dan Frontend, berikut gambaran output akhir yang keluar dari tahap **`Feedback Merger`** (`7A` per jawaban) dan **`Session Analyzer`** (`7B` akhir sesi 4–6 soal). *(Catatan: angka pada contoh di bawah adalah **ilustrasi format keluaran rancangan Sprint 4**, bukan hasil eksekusi model.)*

### 6.1 Output Per Jawaban (`7A` — 1 Klip Video + `question_id`)

#### A. Gambaran Tampilan Pengguna (UI Coaching Card)
1. **Ringkasan 3 Pilar Jawaban:**
   - **Konten & Struktur (`78/100` — Rubrik `behavioral` STAR):** *Situation*, *Task*, dan *Action* dijelaskan runtut, namun bagian ***Result* terukur belum disebutkan**.
   - **Vokal & Delivery (`74/100` — Lapis 1 + Ringkasan Relatif Model 2):** Kecepatan bicara **142 WPM** (normal), terdapat **2 jeda macet** (`>1,5 detik`) dan **5 kata pengisi** (`~4,2x/menit`). *Peringkat delivery relatif Model 2: Menengah-Atas (persentil ~65 terhadap pool referensi latihan).*
   - **Visual & Bahasa Tubuh (`82/100` — Lapis 1 Terkalibrasi):** Kontak mata ke area kamera/layar terjaga **84%** durasi; gerakan kepala stabil (*head jitter* rendah).
2. **Insight Sekunder Ekspresi (`Model 1 CREMA-D` — Dipetakan Aman):**
   - Suasana penyampaian dominan ***Tenang / Fokus* (`68%` jendela waktu)**, dengan momen ***Ekspresif / Hangat* (`18%`)** saat pembukaan dan ***Terlihat Tegang / Kurang Rileks* (`14%`)** di sekitar detik `00:31–00:37`. *(Label emosi mentah `CREMA-D` tidak ditampilkan langsung ke pengguna.)*
3. **Kejadian Bertimestamp & Saran Konkret (*Actionable Feedback*):**
   - `00:14 – 00:16` (**Jeda Macet `2,2s`**): Jeda hening cukup lama sebelum menyebut langkah teknis utama $\rightarrow$ *Saran: siapkan kalimat transisi seperti "Langkah pertama yang saya ambil adalah..."*.
   - `00:28 – 00:34` (**Kepadatan Filler + Tegang**): Terdeteksi 3 gumaman (*"eh"*, *"emm"*) dan pandangan sempat turun keluar area layar soal $\rightarrow$ *Saran: tutup kalimat dengan jeda napas singkat `0,5s` alih-alih mengisi dengan gumaman*.
   - **Perbaikan Konten (Rubrik STAR):** Tambahkan 1 kalimat hasil terukur di akhir jawaban (misal dampak persentase efisiensi, waktu proses, atau metrik pencapaian).

#### B. Ilustrasi Struktur Payload JSON (`feedback_merger.py` — Target Integrasi Backend/Frontend)
```json
{
  "question_id": "q_behav_02",
  "question_type": "behavioral",
  "duration_sec": 71.4,
  "pillars": {
    "content_score": 78,
    "vocal_score": 74,
    "visual_score": 82
  },
  "direct_measurements": {
    "speech_rate_wpm": 142.0,
    "active_speech_ratio": 0.79,
    "long_pauses": [
      {"start_sec": 14.1, "end_sec": 16.3, "duration_sec": 2.2}
    ],
    "filler_events": [
      {"time_sec": 8.4, "label": "emm", "source": "acoustic_and_stt"},
      {"time_sec": 28.9, "label": "eh", "source": "acoustic_first"}
    ],
    "calibrated_eye_contact_ratio": 0.84,
    "off_screen_segments": [
      {"start_sec": 30.2, "end_sec": 33.8}
    ],
    "head_jitter_rms": 4.8
  },
  "model2_relative_summary": {
    "role": "relative_percentile_index_only",
    "visual_engagement_pct": 68,
    "speaking_skills_pct": 61,
    "confidence_pct": 65
  },
  "model1_secondary_insight": {
    "mapped_distribution": {
      "Tenang / Fokus": 0.68,
      "Ekspresif / Hangat": 0.18,
      "Terlihat Tegang / Kurang Rileks": 0.14
    },
    "visual_fallback_windows": 2,
    "timeline_preview": [
      {"start_sec": 0.0, "end_sec": 4.0, "ui_cue": "Ekspresif / Hangat", "mode_used": "late_fusion_weighted"},
      {"start_sec": 30.0, "end_sec": 34.0, "ui_cue": "Terlihat Tegang / Kurang Rileks", "mode_used": "late_fusion_weighted"}
    ]
  },
  "content_evaluation": {
    "rubric_matched": ["situation", "task", "action"],
    "rubric_missing": ["measurable_result"],
    "relevance_ok": true,
    "llm_provider": "ollama_qwen2.5_local"
  },
  "actionable_feedback": [
    "[00:14] Jeda diam 2,2 detik terdeteksi sebelum masuk ke bagian tindakan; gunakan kalimat transisi singkat.",
    "[00:28–00:34] Muncul pengulangan gumaman ('eh'/'emm') saat pandangan turun dari layar; perlambat tempo sedikit.",
    "[Konten STAR] Tambahkan hasil kuantitatif di akhir cerita agar komponen Result lengkap."
  ]
}
```

### 6.2 Output Akhir Sesi Lengkap (`7B` — Gabungan 4–6 Soal dari `session_analyzer.py`)

Setelah kandidat menyelesaikan 1 paket simulasi (misalnya 4–6 soal lintas tipe `intro`, `behavioral`, dan `technical`), sistem mengeluarkan rangkuman sesi:
1. **Ringkasan Tren Lintas Pertanyaan:** Perbandingan skor Konten, Vokal, dan Visual tiap nomor soal untuk menyorot **pertanyaan terlemah** (contoh: *Q3 `technical` memiliki skor terendah karena jeda macet meningkat dan definisi trade-off belum lengkap*).
2. **Pola Masalah Berulang (*Recurring Patterns*):**
   - **Vokal:** Kata pengisi (*filler*) rata-rata melonjak `2x` lebih sering pada soal tipe `technical` dibanding `intro`.
   - **Struktur Konten:** Pada `2` dari `2` soal `behavioral`, komponen *Situation/Action* sudah kuat tetapi *Result* terukur konsisten terlewat.
   - **Visual:** Kontak mata cenderung menurun pada 15 detik terakhir ketika menjelaskan detail kompleks.
3. **Rencana Latihan Sesi Berikutnya & Catatan Etik/Privasi:** 3 poin fokus perbaikan prioritas untuk latihan mandiri berikutnya, disertai penegasan bahwa laporan ini adalah **alat latihan mandiri** (bukan penentu seleksi HRD) dan video mentah diproses lokal tanpa disimpan ke pihak ketiga.

---

## 7. Detail Sprint 1 (`CREMA-D` — Hasil Terlatih, Perbaikan *Skew*, & Metodologi Ketat)

Seluruh kode Sprint 1 telah diimplementasikan, diekstraksi (`7.442` klip), serta dilatih dan dievaluasi pada `3` skenario di Google Colab:

1. **Penghapusan *Training–Serving Skew* (`src/` & `configs/`):**
   - **Konsistensi Visual:** Menghapus *baseline centering* yang tidak konsisten pada Model 1; membuang seluruh fitur pose kepala absolut (`vis_{yaw,pitch,roll}_deg_{mean,min,max}`) dari `split_feature_columns` agar model tidak menghafal posisi kamera studio vs webcam laptop, dan hanya memakai gerak relatif (`std`, `iqr`, `vel_mean`, `head_jitter_rms`) + blendshapes simetris.
   - **Konsistensi Kanal Audio:** Menerapkan `normalize_audio_rms(target_rms=0.08)` di training dan inference sebelum `openSMILE eGeMAPSv02` pada segmen bicara aktif (*VAD-masked*).
   - **Stabilitas Window Audio:** `window_sec = 4.0s`, `step_sec = 1.5s`, syarat minimal bicara aktif **`>= 1.5s` dan `>= 40%`** sebelum memakai fusion audio (`min_speech_sec_for_fusion: 1.5`, `min_speech_ratio_for_fusion: 0.40`). Jika kurang, otomatis fallback ke **Visual-Only** (`Model 1A`).
   - **Temporal Smoothing:** Probabilitas antar window dirata-ratakan pada `3` window berurutan (`smooth_window_predictions`) sebelum `neutral_margin_tau = 0.45` agar timeline tidak berkedip.

2. **Metodologi Evaluasi Akademik Tanpa Bias (`src/training/cremad_pipeline.py`):**
   - **Lockbox Held-Out Test Set (`GroupShuffleSplit`):** ~16% aktor (`~15` aktor `CREMA-D`) dipisahkan sejak awal dan **tidak pernah disentuh** selama CV maupun pemilihan model.
   - **Dev Set (`~76` aktor) Tuning & Kalibrasi:** `5-Fold GroupKFold(groups=actor_id)` dengan *light hyperparameter grid* per keluarga model (`LogisticRegression`, `SVC-RBF`, `RandomForest`, `LightGBM`, `XGBoost`, `CatBoost`), diikuti **`CalibratedClassifierCV(method='sigmoid')`** per fold sebelum *Late Fusion* (`Weighted Blend` & `Stacking LogisticRegression`), sedangkan ambang $\tau = 0,45$ diterapkan pada tahap inferensi dan audit wawancara.
   - **Skenario Data Lengkap:** `all` (`LO+MD+HI+XX`), `drop_hi` (`LO+MD+XX`), dan `high_rater_agreement` (berdasarkan kolom `agreement` dari `tabulatedVotes.csv` + `summaryTable.csv`).
   - **Human Benchmark (Cao et al., 2014):** Audio-only **~40.9%**, Face-only **~58.2%**, Audio-Visual **~63.6%**.

3. **Pemetaan Produk Cakap (Non-Offensive Insight):**
   - Di UI produk, kelas `CREMA-D` dipetakan aman: `HAP` $\rightarrow$ *Ekspresif / Hangat*, `NEU` $\rightarrow$ *Tenang / Fokus*, `FEA`/`ANG`/`SAD`/`DIS` $\rightarrow$ *Terlihat Tegang / Kurang Rileks* (tidak pernah mencetak label kasar seperti *"jijik"*).

4. **Hasil Resmi Pelatihan & Model Terpilih (`models/cremad_emotion/` — Skenario `all`, `7.441` Klip Lolos Filter Kualitas):**
   - **Algoritma Pemenang per Modalitas (`Dev CV 5-Fold GroupKFold`):**
     - `Exp 1A (Visual-Only, 202 fitur)`: **`LogisticRegression`** (`C = 0.2`) — `Dev CV` `60,52%` (`F1: 0,6044`).
     - `Exp 1B (Audio-Only, 88 fitur)`: **`XGBoost`** (`n_estimators = 300`, `lr = 0.03`, `max_depth = 6`) — `Dev CV` `53,18%` (`F1: 0,5258`).
     - `Exp 1C (Early Fusion, 290 fitur)`: **`LightGBM`** (`n_estimators = 300`, `lr = 0.03`, `num_leaves = 15`) — `Dev CV` `70,09%` (`cal. OOF: 70,15%` / `F1: 0,7009`).
     - `Exp 1D (Late Fusion Stacking)`: Meta-model **`LogisticRegression`** (`C = 1.0`) pada OOF terkalibrasi (`Dev CV: 70,13%` / `F1: 0,7001`). *(Untuk `late_fusion_weighted`, bobot visual CV = `0,58` vs audio `0,42`, `Dev CV: 69,09%`.)*
   - **Evaluasi `Held-Out Test` (`1.230` klip dari `15` aktor unseen):**
     - Skenario **`all`**: `Visual-Only` **`65,94%`** (`F1: 0,6615`), `Audio-Only` **`53,90%`** (`F1: 0,5389`), `Early Fusion` **`71,79%`** (`883/1.230`, `F1: 0,7205`), `Late Fusion Weighted` **`71,22%`** (`876/1.230`, `F1: 0,7152`), dan `Late Fusion Stacking` **`72,68%`** (`894/1.230`, `F1: 0,7296` — skor titik tertinggi). **Ketiga metode fusion berada dalam margin sampling noise `15` aktor sehingga setara secara statistik.**
     - Skenario **`drop_hi`** (tanpa intensitas `HI`): `Late Fusion Stacking` **`72,03%`** (`F1: 0,7231`), `Late Fusion Weighted` **`71,08%`** (`F1: 0,7137`).
     - Subset **`high_rater_agreement`** (`agreement >= 0,5` difilter sebelum split sehingga data uji lebih mudah): `Early Fusion` `73,53%` (`F1: 0,7361`), `Late Fusion Weighted` `73,42%`, `Late Fusion Stacking` `73,00%`.
     - **Posisi Literatur:** Angka `~71–73%` sebanding dengan referensi *crowd-sourced* `CREMA-D` (Cao et al., 2014: Audio `~40,9%`, Wajah `~58,2%`, Audio-Visual `~63,6%`) tanpa mengklaim "mengalahkan manusia", serta sengaja diposisikan di bawah SOTA *deep learning* modern (`~80–89%` berbasis *pre-trained embeddings*) demi efisiensi inferensi CPU.
   - **Keseimbangan Fitur & Kelemahan Kelas:** Top 10 fitur `Early Fusion` terbagi **5 Audio (`egemaps_*`) + 5 Visual (`vis_*`)** (`mouth_jaw` `28,8%`, `eye_blink_gaze` `14,8%`, `audio_spectral_mfcc` `14,8%`). Pada matriks *confusion* `6×6`, `HAP` (`0,865`) & `ANG` (`0,800`) kuat, namun `FEA` (`0,635`) & `SAD` (`0,637`) lemah dan kerap bertukar dengan `NEU` (`63,3%` recall pada Stacking). Bootstrap CI per aktor, CV 91 aktor `mean ± std`, & breakdown gender dijadwalkan sebagai kelengkapan statistik.

5. **Tabel Kondisi Pemakaian Tiap Model & Komponen Pipeline:**

   | Model / Komponen | Jenis & Status | Kondisi Dipakai (Kapan Aktif?) | Input & Keluaran Utama |
   | :--- | :--- | :--- | :--- |
   | **`visual_model.joblib`** (`LogisticRegression`, `C=0.2`) | Classical ML terkalibrasi (**Sudah Dilatih — Sprint 1**) | **(1) Otomatis aktif saat jendela hening (`visual_fallback`)**: bila `active_speech_sec < 1,5s`, atau `active_speech_ratio < 40%`, atau `audio_valid == False`. **(2) Aktif di mode `late_fusion`**: dijalankan tiap jendela bicara untuk menghasilkan $P_{\text{visual}}$. | Input `202` fitur visual bebas pose absolut $\rightarrow$ probabilitas 6 emosi (`ANG..SAD`). |
   | **`audio_model.joblib`** (`XGBoost`, `300 trees`) | Classical ML terkalibrasi (**Sudah Dilatih — Sprint 1**) | **Hanya aktif jika `fusion_mode` memakai `late_fusion_*`** **DAN** kandidat cukup berbicara (`active_speech_sec >= 1,5s`, rasio `>= 40%`, `audio_valid == True`). *Tidak dijalankan saat hening atau mode `early_fusion`.* | Input `88` fitur akustik `eGeMAPSv02` (VAD-masked + RMS norm) $\rightarrow$ probabilitas 6 emosi. |
   | **`late_fusion_meta_model.joblib`** (`LogisticRegression`, `C=1.0`) | Meta-classifier Classical ML (**Sudah Dilatih — Sprint 1, Skor Titik *In-Domain* `72,68%`**) | **Opsional jika `fusion_mode = "late_fusion_stacking"`** (`>= 1,5s` & `>= 40%`). Menggabungkan `12` probabilitas (`6 Vis + 6 Aud`). **Tidak dijadikan default produksi** karena memprediksi `91,0%` emosi negatif pada wawancara `RecruitView` tanpa label; **default produksi memakai `late_fusion_weighted` (`0,58 * P_vis + 0,42 * P_aud`, `71,22%` *in-domain*)**. | Input `12` probabilitas (`6` visual + `6` audio) $\rightarrow$ probabilitas emosi gabungan final. |
   | **`early_fusion_model.joblib`** (`LightGBM`, `300 trees`) | Classical ML terkalibrasi (**Sudah Dilatih — Sprint 1, `71,79%` `all`**) | **Aktif ketika `fusion_mode = "early_fusion"`** **DAN** syarat bicara aktif terpenuhi (`>= 1,5s` & `>= 40%`). Berjalan sendirian tanpa memanggil `visual_model` maupun `audio_model` saat user aktif bicara. | Input `290` fitur gabungan (`202` visual + `88` audio) $\rightarrow$ probabilitas emosi gabungan. |
   | **`label_encoder.joblib`** (`LabelEncoder`) | Utility Encoder (**Sudah Tersedia — Sprint 1**) | **Selalu aktif** di setiap inferensi Model 1 untuk menerjemahkan indeks kelas (`0..5`) ke label `CREMA-D` sebelum dipetakan aman ke bahasa UI. | Input indeks kelas `0..5` $\rightarrow$ kode `ANG`, `DIS`, `FEA`, `HAP`, `NEU`, `SAD`. |
   | **`MediaPipe`, `Silero VAD`, `openSMILE`** | Pretrained Feature Extractors (**Sudah Diintegrasikan — Sprint 1**) | **Selalu aktif untuk setiap video jawaban** yang masuk. Dipakai untuk mengekstrak fitur wajah/pose, mendeteksi jeda diam `>1,5s` (Lapis 1), dan menghitung fitur suara pada segmen aktif (`>= 0,5s`). | Input video `10 FPS` & audio `16 kHz` $\rightarrow$ tabel frame, stempel jeda VAD, dan `88` fitur `eGeMAPS`. |
   | **Model 2 (`RecruitView` Regresor)** | Classical ML Regression (**Sudah Dilatih — Sprint 2**: `RandomForest` untuk 3 target & `XGBoost` untuk `Confidence Score`) | **Aktif 1 kali per jawaban penuh (full-clip)** di akhir pemrosesan klip, **bukan per jendela `4,0s`**. Mengungguli baseline minimal `DummyRegressor` & `Ridge` 5 fitur ($\rho$ `0,458–0,517` pada split internal `18% user_no`); hanya memberi peringkat kasar (`~32%` salah urut). | Input fitur klip penuh (*rate/menit*, rasio, *locked gaze*, *temporal thirds*) $\rightarrow$ skor ringkasan & persentil relatif. |
   | **`faster-whisper` + Rubrik + `Ollama Qwen2.5`** *(atau API Opt-in)* | Pretrained STT + Rule + Local LLM (**Rencana — Sprint 3–4**) | **Aktif 1 kali per jawaban** untuk menghasilkan transkrip kata bertimestamp (*Acoustic-First Filler* & WPM) lalu menilai kecocokan konten dengan rubrik `question_id` (`intro`/`behavioral`/`technical`). | Input audio `16 kHz` + `question_id` $\rightarrow$ transkrip, daftar *filler*, status rubrik & saran naratif JSON. |

6. **Audit *Domain Shift* pada Wawancara Kerja (`RecruitView`, `n = 200` Klip — Cell 6 Notebook 02) & Keputusan Default Konservatif:**
   - Untuk memeriksa perilaku Model 1 di luar domain akting studio, `200` klip sampel `recruitview_sample_features.parquet` (klip utuh, median bicara aktif `21,548s`, `tau = 0,45`) diuji **tanpa label ground-truth emosi**:
     - **Diagnostik Unimodal:** **`Audio-Only` (`XGBoost`)** memprediksi **`ANG` `83,0%`** + `DIS` `11,5%` (`NEU` hanya `0,5%`) karena intonasi wawancara persuasif terbaca mirip `ANG`. Sementara **`Visual-Only` (`LogReg`)** memprediksi mentah **`DIS` `67,5%`** + `SAD` `26,5%` (`NEU` mentah `1,5%`; setelah `tau=0,45` menjadi `DIS 52,5%`, `NEU 33,5%`).
     - **Dampak pada Mode Fusion (`196` multimodal + `4` *visual fallback*):** `late_fusion_stacking` memprediksi **`91,0%` emosi negatif** (`DIS 58,5%`, `ANG 30,5%`, `NEU 9,0%`, `shift_rate = 0,09`); `early_fusion` memprediksi **`84,0%` negatif** (`NEU 15,0%`); sedangkan **`late_fusion_weighted`** (`0,58 × P_visual + 0,42 × P_audio`) meredam skor puncak ke bawah `tau = 0,45` sehingga **`79,5%` klip jatuh ke `NEU`** (`ANG 10,5%`, `DIS 9,5%`, `SAD 0,5%`; `shift_rate = 0,795`).
   - **Keputusan Rekayasa & Celah Metodologis yang Diakui:** `default_fusion_mode` di `extractors.yaml` & `cremad_pipeline.py` dialihkan ke **`late_fusion_weighted`** sebagai **mitigasi risiko *post-hoc* konservatif** (dengan selisih akurasi *in-domain* `1,46%` yang masih berada dalam *noise* `15` aktor). **Batasan wajib dicatat:** tanpa *ground truth* emosi pada `RecruitView`, bergesernya distribusi menjadi `79,5% NEU` belum membuktikan akurasi lintas domain secara terukur (berisiko *mode collapse* ke `NEU`), dan kesesuaian terhadap wawancara berbahasa Indonesia baru dapat dibuktikan setelah anotasi manual klip Indonesia pada Golden Set Sprint 3–4.

7. **Eksperimen Lanjutan: Pengelompokan 3 Kelas (`Sprint 1b`, skema `arousal_3`, Selesai):**
   - **Skema (dibekukan):** `EXPRESSIVE` = {`HAP`}, `CALM_FLAT` = {`NEU`,`SAD`,`DIS`}, `TENSE` = {`ANG`,`FEA`} — diturunkan dari model dimensi *valence–arousal* (circumplex) + makna produk, **bukan** dari test set.
   - **Dua pendekatan:** *direct* (latih ulang target 3 kelompok) vs *agregasi* (jumlahkan probabilitas 6 kelas; `aggregate_probabilities_by_group`).
   - **Metrik utama:** balanced accuracy `exp_1d_late_fusion_weighted`, `argmax`, CI95 bootstrap per aktor; pembanding tebakan konstan `1/3`; baseline kelas terbesar `0,488`.
   - **Hasil held-out (`1.230` klip / `15` aktor):** direct `0,780` vs agregasi `0,758`; selisih `+0,022` CI `[−0,009; +0,054]` → **tidak nyata**. Dua selisih signifikan (audio & stacking) justru menguntungkan **agregasi**.
   - **Keputusan:** **tetap pakai model 6 kelas + agregasi** (tanpa melatih model baru). Rincian: `LOCAL_PROGRESS.md` bagian 1b.3 & 1b.3b.
   - **Kelemahan:** `FEA` hanya ~`50–60%` terbaca `TENSE`; `CALM_FLAT` mencampur `NEU/SAD/DIS` → pemetaan UI harus hati-hati (jangan peta apa adanya ke *"Tenang/Fokus"*).
   - **Belum:** `predict_emotion_*` & `smooth_window_predictions` belum diadaptasi untuk kelas kelompok (logika margin netral masih mencari `NEU`).

8. **Ekstraksi Audio `WavLM` (`Sprint 1c` — kode siap, belum dijalankan):**
   - **Motivasi:** modalitas **audio** paling lemah (`53,90%`); `eGeMAPSv02` level *Functionals* membuang dinamika waktu.
   - **Pendekatan:** encoder **`WavLM` dibekukan** (`src/extractors/audio_wavlm.py`) → vektor embedding; **classifier classical ML tetap dilatih dari nol** (scope "from scratch" dijaga).
   - **Perbandingan:** `egemaps` vs `wavlm` vs `hybrid` lewat `src/training/cremad_audio_compare.py` (split aktor & kalibrasi identik). Kolom `wavlm_*` otomatis masuk blok **audio** dan **early fusion** di `split_feature_columns`.
   - **Config:** bagian `wavlm` di `configs/extractors.yaml` (default `enabled: false`, `layers: [12]`, `pooling: [mean, std]` → `1536` dimensi; `normalize_rms: false` untuk SSL).
   - **Notebook:** `07_audio_wavlm_compare.ipynb` — resolusi dataset mengikuti Notebook 01 (arsip CREMA-D dari **Google Drive**, bukan GitHub).
   - **Status:** kode, config, test, notebook **siap**; **belum dijalankan di Colab**. Hindari encoder yang pernah dilatih pada CREMA-D (*leakage*).

---

## 8. Rancangan Sprint 2–4 (Peningkatan V3)

### 8.1 Sprint 2 — Kalibrasi Kamera & Model 2 (`RecruitView`) *(Ekstraksi, Training, `TreeSHAP`, & Audit Domain Shift Selesai)*
- **Kunci Ekstraktor Gaze (`mediapipe_iris_blendshapes`):** Memakai **MediaPipe Iris (`landmarks 468 & 473`) + Eye Blendshapes + Pose** (`include_gaze_landmarks=True` di `src/extractors/visual_mediapipe.py`) sehingga ringan di CPU dan berbagi 1 *pass* dengan Sprint 1.
- **Kalibrasi Kamera-vs-Layar (`src/extractors/gaze_calibration.py`):** Menangkap jangkar tatapan lensa kamera vs tengah layar soal dalam 3–5 detik awal sesi (`fit_camera_screen_calibration`), lalu mengevaluasi `calibrated_eye_contact_ratio`, `look_down_ratio`, serta `off_screen_segments` bertimestamp (`evaluate_calibrated_eye_contact`) tanpa salah mengira membaca soal sebagai kecurangan.
- **Hasil Ekstraksi & Training `RecruitView` (Notebook `03` & `04`, CC BY-NC 4.0):**
  - **Ekstraksi (`2.011 / 2.011` klip, `0` error, `372` kolom):** Rata-rata `face_detected_ratio = 0,9976`, `audio_valid = 2.011/2.011`, median `active_speech_sec = 21,548s`, sekaligus mengekspor sampel `recruitview_sample_features.parquet`.
  - **Hasil Held-Out Test (`GroupShuffleSplit` internal `18% user_no`, `~362` klip; *bukan* split resmi `1.404/290/317` & `12` target):**
    - **`Overall Performance`:** Terpilih **`RandomForest`** — Spearman $\rho$ **`0,517`**, Concordance **`68,13%`**, MAE `0,750` (vs `Ridge 5 Fitur` `0,373` / `62,73%`).
    - **`Facial Expression`:** Terpilih **`RandomForest`** — Spearman $\rho$ **`0,515`**, Concordance **`68,04%`**, MAE `0,669` (vs `Ridge 5 Fitur` `0,398` / `63,62%`).
    - **`Speaking Skills`:** Terpilih **`RandomForest`** — Spearman $\rho$ **`0,508`**, Concordance **`67,60%`**, MAE `0,765` (vs `Ridge 5 Fitur` `0,341` / `61,69%`).
    - **`Confidence Score`:** Terpilih via Dev CV **`XGBoost`** — Spearman $\rho$ **`0,458`**, Concordance **`65,93%`**, MAE `0,714` (`RandomForest` di test `0,502` / `67,35%` — masih dalam *noise* `~362` klip, vs `Ridge 5 Fitur` `0,323` / `60,90%`).
  - **Keterbatasan Metodologis Model 2:** Concordance `~66–68%` berarti **~1 dari 3 pasangan kandidat salah urut** (hanya layak untuk kategori kasar/persentil), keempat target saling berkorelasi, baseline `DummyRegressor`/`Ridge 5` hanyalah *sanity check* minimal (belum diuji vs baseline *embedding pre-trained* & **fitur teks transkrip** `Whisper`), dan data berlabel dari wawancara **berbahasa Inggris**.
  - **`Grouped TreeSHAP` (`method: treeshap`):** `Speaking Skills` didominasi `vocal_cadence_pauses` (`24,9%`, `active_speech_ratio` `0,218`); `Confidence Score` oleh `facial_expressiveness` (`30,3%`) + **`gaze_eye_contact` (`17,8%`)**; `Facial Expression` oleh `facial_expressiveness` (`24,4%`); dan `Overall Performance` oleh `vocal_pitch_energy` (`26,8%`) + `vocal_cadence_pauses` (`22,8%`) + `facial_expressiveness` (`20,7%`). Tingginya `active_speech_ratio` & `egemaps_equivalentSoundLevel_dBp` mengonfirmasi `TreeSHAP` hanya untuk ringkasan konteks observasional.
  - **Demo Persentil & Ekspor Bundle (`Cell 5 Notebook 04` — SELESAI di Colab):** Pengujian 3 sampel memetakan skor ke persentil `0–100` (`clip_id=1`: `14,2–27,8` pct; `clip_id=2`: `31,1–40,5` pct; `clip_id=3`: `57,2–61,7` pct). Bundle **`15 MB`** diekspor ke `/content/Cakap/ml/models/recruitview_evaluator` & Drive (`MyDrive/Cakap_ML/models/recruitview_evaluator/`).
  - **Audit *Domain Shift* Model 1 (`Cell 6 Notebook 02` — SELESAI):** `n = 200` klip tanpa label memperlihatkan kecenderungan agresif `late_fusion_stacking` (`91,0%` negatif), sehingga default diubah secara konservatif menjadi **`late_fusion_weighted`** (`79,5% NEU`, dengan risiko *collapse* ke `NEU` yang menunggu verifikasi klip Indonesia berlabel).
  - **Status Artefak Sprint 2:** Ke-6 file Model 2 sudah disalin ke lokal (`models/recruitview_evaluator/`, `2.007` klip valid / `331` user) dan Bootstrap CI 95% Model 1 (`Early Fusion CV 91 aktor: 71,33% ± 1,75%`) sudah dijalankan di Colab; tinggal menjalankan uji Golden Set berlabel Indonesia & Sel 2 Bootstrap jika diperlukan.

### 8.2 Sprint 3 — STT Bahasa Indonesia, Filler *Acoustic-First*, Rubrik `question_id`, & Privasi UU PDP *(Kode Implementasi Selesai — Menunggu Uji Colab & Klip Golden Set)*
- **STT (`src/extractors/stt_whisper.py`) & Acoustic-First Filler Detector (`src/extractors/filler_detector.py`):**
  - Isi `initial_prompt` `faster-whisper` dengan contoh gumaman alami Bahasa Indonesia (`configs/extractors.yaml`) agar disfluency lebih sering dipertahankan, disertai metrik `speech_rate_wpm` & `articulation_wpm`.
  - Jadikan **deteksi akustik** sebagai jalur utama: segmen suara aktif `Silero VAD` yang tidak menghasilkan kata pada `word_timestamps` Whisper (`acoustic_first`) + pemeriksaan kestabilan pitch (*normalized autocorrelation*) pada vokal datar memanjang (`acoustic_and_stt`), plus `extract_long_pauses` bertimestamp di `audio_opensmile.py`.
  - Kata `"itu"` tidak masuk lexicon tunggal—hanya dihitung sebagai filler bila muncul berulang beruntun (`"itu... itu..."`), dan event akustik vs STT yang bertindihan digabung tanpa penghitungan ganda.
- **Rubrik per `question_id` (`configs/rubrics.yaml` & `src/content/rubric_evaluator.py`):**
  - Petakan `question_id` dan fallback `question_type` ke **rubrik deterministik**: `intro`, `behavioral` (**STAR**), dan `technical` (definisi, mekanisme, *trade-off* — **tidak dipaksa pakai STAR**).
  - Pertahankan validasi skema JSON ketat (menolak *criterion ID* halusinasi) + **caching respons lokal** SHA-256 (`temperature=0`) + fallback aturan deterministik bila server LLM tidak aktif.
- **Privasi & Kepatuhan Data Biometrik (UU PDP No. 27/2022):**
  - Video/audio mentah tetap diproses lokal (*ephemeral*). **`Ollama` (`qwen2.5:7b-instruct`) lokal** menjadi jalur utama mode privat; `cloud_opt_in` diblokir secara default (`allow_cloud_api=false`) dan hanya mengirim transkrip teranonimisasi beserta peringatan privasi bila diaktifkan eksplisit.
- **Evaluasi Golden Test Set Indonesia (`src/content/golden_eval.py` & `05_eval_sprint3_content_id.ipynb`):**
  - Menghitung *event-level* micro/macro **Precision, Recall, dan F1** detektor *filler*, jeda panjang, cakupan rubrik, serta akurasi label ekspresi Indonesia (`reference_emotion_cue`) apabila anotasi manusia sudah tersedia.

---

## 9. Struktur Direktori Saat Ini (Sprint 1–3) & Ekspansi Sprint 4

```text
Cakap/ml/
├── Latar_Belakang.txt
├── ML_PIPELINE_DESIGN.md            # Dokumen V3 ini
├── PROPOSAL_PROYEK_ML.md
├── LOCAL_PROGRESS.md                # Catatan progres per sprint
├── RINGKASAN_PIPELINE.md            # Ringkasan alur pipeline (dokumen serah terima)
├── README.md
├── requirements_colab.txt
├── requirements_app.txt
├── configs/
│   ├── extractors.yaml              # Video/Audio/VAD/Gaze, Windowing, WavLM, STT & Acoustic-First Filler
│   ├── rubrics.yaml                 # Rubrik deterministik (intro/behavioral STAR/technical) + LLM Ollama
│   ├── training_cremad.yaml         # Held-out 16%, 5-fold GroupKFold, param_grids, sigmoid cal
│   └── training_recruitview.yaml    # Target delivery, GroupKFold by user_no, Dummy & Ridge-5 baselines, SHAP
├── notebooks_colab/
│   ├── 01_extract_cremad_drive.ipynb
│   ├── 02_train_eval_cremad.ipynb
│   ├── 03_extract_recruitview_drive.ipynb
│   ├── 04_train_eval_recruitview.ipynb
│   ├── 05_eval_sprint3_content_id.ipynb
│   ├── 06_train_eval_cremad_3class.ipynb
│   └── 07_audio_wavlm_compare.ipynb
├── src/
│   ├── utils/config.py
│   ├── preprocessing/media_splitter.py
│   ├── extractors/
│   │   ├── visual_mediapipe.py      # 478 landmarks, symmetric blendshapes, relative pose, optional iris gaze
│   │   ├── gaze_calibration.py      # Pre-session camera-vs-screen calibration & off-screen segments
│   │   ├── audio_opensmile.py       # Silero VAD + extract_long_pauses + RMS norm + openSMILE eGeMAPS
│   │   ├── feature_aggregator.py    # Clip aggregation, temporal thirds deltas, sliding windows, smoothing
│   │   ├── audio_wavlm.py           # (Sprint 1c) Frozen WavLM audio embeddings + batch extraction
│   │   ├── stt_whisper.py           # faster-whisper Bahasa Indonesia + initial_prompt + WPM
│   │   └── filler_detector.py       # Acoustic-first VAD gap + pitch stability + lexical/repeat rules + P/R/F1
│   ├── content/
│   │   ├── rubric_evaluator.py      # Rubrik question_id, Ollama Qwen2.5, JSON validation, cache, UU PDP gate
│   │   └── golden_eval.py           # Evaluasi event-level Golden Test Set Indonesia
│   ├── training/
│   │   ├── cremad_pipeline.py       # Held-out split, tuning, CalibratedClassifierCV, domain shift, 3-class grouping
│   │   ├── cremad_audio_compare.py  # (Sprint 1c) eGeMAPS vs WavLM vs hybrid comparison
│   │   └── recruitview_pipeline.py  # RecruitView HF/EDA, locked gaze extraction, baselines, TreeSHAP, percentiles
│   └── [Sprint 4: inference/infer_single.py, feedback_merger.py, session_analyzer.py]
├── models/
│   ├── cremad_emotion/              # 7 artefak skenario 'all' (.joblib diabaikan .gitignore)
│   ├── cremad_emotion_3class/       # Arsip hasil 3 kelompok (Sprint 1b; negative result)
│   └── recruitview_evaluator/       # 6 artefak Model 2 (.joblib diabaikan .gitignore)
└── tests/
    ├── test_cremad_pipeline.py
    ├── test_cremad_grouping.py      # Skema kelompok 3 kelas & evaluasi held-out
    ├── test_wavlm_extractor.py      # (Sprint 1c) WavLM embedding & integrasi fitur
    ├── test_recruitview_pipeline.py
    └── test_sprint3_content.py
```
