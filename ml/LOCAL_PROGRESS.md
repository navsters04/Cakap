# Catatan Progres Lokal & Dokumentasi Proses ML — Cakap (`ml-tyan`)

> **Catatan:** File ini mencatat progres nyata, keputusan teknis, dan rincian proses Machine Learning di setiap sprint, dan ikut tersimpan di repo GitHub.

---

## Ringkasan Status Proyek

| Sprint | Fokus Utama | Dataset / Komponen | Status Saat Ini |
| :--- | :--- | :--- | :--- |
| **Sprint 1** | Ekstraksi & Classical ML Deteksi Emosi Multimodal (Target Mata Kuliah ML + Insight Sekunder) | `CREMA-D` (`7.442` klip, `91` aktor) | **Selesai 100% (`9 passed in 5.38s`, Artefak Tersimpan di Drive & Lokal)** |
| **Sprint 1b** | Training langsung 3 kelompok emosi sebagai pembanding agregasi model 6 kelas | `CREMA-D` (fitur & 15 aktor held-out sama dengan Sprint 1) | **Selesai** (Notebook 06 dijalankan di Colab). **Keputusan: tetap model 6 kelas; keluaran 3 kelompok diturunkan dengan menjumlahkan probabilitas. Model hasil training langsung 3 kelompok tidak dipakai** |
| **Sprint 1c** | Ganti/tingkatkan fitur audio dengan embedding WavLM (encoder dibekukan) vs eGeMAPS vs hybrid | `CREMA-D` (fitur & 15 aktor held-out sama dengan Sprint 1) | **Selesai evaluasi in-domain + audit domain shift `RecruitView`**: `wavlm`/`hybrid` menang nyata atas `egemaps` (`audio +11,6–12,3 pp`, `early +6,2–6,3 pp`; `NEU→TENSE` turun `13,9% → 1,7–3,3%`), bias audio `ANG 83,0%` hilang (`0,0–1,0%`), dan `TENSE` `early_fusion` turun `54,0% → 2,0–3,5%` (risiko baru: `EXPRESSIVE` tertekan ke `0,0–0,5%` oleh visual). **Menunggu uji Golden Set Indonesia & biaya inferensi** |
| **Sprint 2** | Kalibrasi Kamera-vs-Layar & Classical ML Skor Ringkasan Wawancara | `AI4A-lab/RecruitView` (`2.011` klip, `2.007` valid / `331` user) | **Selesai** (Artefak Model 2 tersimpan di Drive & lokal; Bootstrap CI 95% Model 1 `Early Fusion 71,33% ± 1,75%` tercatat) |
| **Sprint 3** | STT Bahasa Indonesia, *Acoustic-First* Filler Detector, & Rubrik Konten + LLM | `faster-whisper`, `Silero VAD`, Rubrik per `question_id`, `Ollama`/`Free API` | **Sedang Dikerjakan** |
| **Sprint 4** | Integrasi End-to-End & Analisis Pola Lintas Pertanyaan | `infer_single.py`, `feedback_merger.py`, `session_analyzer.py` | **Belum Dimulai** |

---

## SPRINT 1 — Deteksi Emosi Multimodal (`CREMA-D`)

### 1.1 Tujuan & Posisi Sprint 1 di Arsitektur Cakap (V3)
- **Kebutuhan Akademik (Mata Kuliah ML):** Membangun pipeline Classical Machine Learning yang dilatih dari nol (*from scratch*) untuk mendeteksi emosi dari wajah, lalu menggabungkannya dengan fitur suara melalui eksperimen terstruktur (**Visual-Only vs Audio-Only vs Early Fusion vs Late Fusion**).
- **Peran di Produk Cakap (Lapis 3):** Memberikan *insight sekunder* suasana penyampaian (dipetakan aman ke *Ekspresif/Hangat*, *Tenang/Fokus*, atau *Tegang/Kurang Rileks*—tidak pernah mencetak label kasar seperti *"jijik"*), sementara saran konkret dan timestamp tetap berasal dari pengukuran langsung (Lapis 1).

### 1.2 Rincian Proses Machine Learning di Sprint 1

#### A. Dataset & Struktur Metadata (`CheyneyComputerScience/CREMA-D`)
- Mengunduh paket selektif (`VideoFlash/`, `AudioWAV/`, `processedResults/`) ke Google Drive sebagai arsip `crema_d.tar` (~3 GB-an, melewati duplikat `AudioMP3/` dan `.git/lfs/objects/`), lalu diekstrak ke SSD lokal Colab `/content/crema_d` saat dijalankan.
- Total data: **7.442 klip**, **91 aktor** (`1001`–`1091`), **12 kalimat**, **6 kelas emosi** (`ANG`, `DIS`, `FEA`, `HAP`, `NEU`, `SAD`).
- Struktur intensitas: kode `LO`, `MD`, `HI` hanya tersedia di Kalimat 1 (`IEO`), sedangkan Kalimat 2–12 dan `NEU` memakai kode `XX`. Karena itu pipeline tidak pernah memfilter `LO+MD+NEU` saja (yang akan membuang kalimat 2–12), melainkan membandingkan skenario `all`, `drop_hi`, dan `high_rater_agreement` (memanfaatkan `summaryTable.csv` & `tabulatedVotes.csv`).

#### B. Pre-processing & Ekstraksi Fitur Tabular ([`01_extract_cremad_drive.ipynb`](notebooks_colab/01_extract_cremad_drive.ipynb))
Alih-alih melatih deep learning dari pixel video mentah (yang rawan *overfit* dan berat), pipeline menggunakan **Two-Stage Hybrid**:

1. **Ekstraksi Fitur Visual (`src/extractors/visual_mediapipe.py` + `feature_aggregator.py`):**
   - Sampling frame video pada **`10 FPS`** (sisi pendek dinormalisasi ke maks `480px`) melalui OpenCV (`src/preprocessing/media_splitter.py`).
   - **MediaPipe Face Landmarker** (`478` landmarks + `52` ARKit blendshapes + matriks rotasi kepala `yaw/pitch/roll`).
   - **Symmetric Merge:** Pasangan blendshapes kiri–kanan dirata-ratakan (`mouthSmileLeft/Right` $\rightarrow$ `mouthSmile_avg`, `browDownLeft/Right` $\rightarrow$ `browDown_avg`, dll.) untuk mengurangi *multicollinearity*.
   - **Agregasi Per Klip:** Menghitung `mean`, `std`, `min`, `max`, `iqr` (`p90 - p10`), kecepatan perubahan per detik (`vel_mean`), `head_jitter_rms`, dan `face_detected_ratio`.
   - **Mitigasi *Camera Position Skew*:** Pada tahap training (`split_feature_columns`), statistik pose absolut (`vis_{yaw,pitch,roll}_deg_{mean,min,max}`) **dibuang** agar model tidak menghafal posisi kamera studio vs webcam laptop; hanya gerak kepala relatif (`std`, `iqr`, `vel_mean`, `head_jitter_rms`) dan blendshapes yang dipakai (**202 fitur visual**: `32` kanal *blendshape* $\times$ `6` statistik + `9` pose relatif + `1` `head_jitter_rms`).

2. **Ekstraksi Fitur Audio (`src/extractors/audio_opensmile.py`):**
   - **Silero VAD:** Memisahkan segmen bicara aktif dari bagian diam/hening (`active_speech_sec`, `active_speech_ratio`, `long_pause_per_min`, `max_pause_sec`).
   - **RMS Gain Normalization (`normalize_audio_rms(target_rms=0.08)`):** Menyeragamkan energi audio di training dan inference untuk mengurangi perbedaan volume mikrofon studio vs laptop.
   - **`openSMILE eGeMAPSv02` (88 fitur):** Diekstrak **hanya dari segmen bicara aktif (*VAD-masked*)** agar pola fitur di klip studio konsisten dengan *sliding window* saat wawancara nanti (total **88 fitur akustik**: Pitch F0, Loudness, MFCC, Spectral flux/slope, Jitter, Shimmer, HNR).

#### C. Training, Validasi Anti-Leakage, & Kalibrasi ([`02_train_eval_cremad.ipynb`](notebooks_colab/02_train_eval_cremad.ipynb))
Semua langkah training diorkestrasi oleh `src/training/cremad_pipeline.py` & `configs/training_cremad.yaml`:

1. **Lockbox Held-Out Test Split (`GroupShuffleSplit`):**
   - **`16%` aktor (~15 aktor)** dipisahkan di awal sebagai *Held-Out Test Set* yang **tidak pernah disentuh** saat *tuning* maupun pemilihan model.
2. **Dev Set (`~76` aktor) & Tuning Adil (`5-Fold GroupKFold` by `actor_id`):**
   - Memastikan tidak ada aktor yang muncul di train dan validasi secara bersamaan (`assert_no_group_leakage`).
   - Membandingkan **6 algoritma Classical ML** dengan *hyperparameter grid* ringan (`param_grids`):
     - `LogisticRegression` (`StandardScaler`, `max_iter=5000`, `class_weight="balanced"`)
     - `SVC (RBF)` (`StandardScaler`, `cache_size=1000`, `class_weight="balanced"`)
     - `RandomForestClassifier` (`class_weight="balanced"`)
     - `LGBMClassifier` (`class_weight="balanced"`)
     - `XGBClassifier` (`tree_method="hist"`, `compute_sample_weight("balanced")`)
     - `CatBoostClassifier` (`auto_class_weights="Balanced"`)
3. **Kalibrasi Probabilitas (`CalibratedClassifierCV(method="sigmoid")`) & 4 Eksperimen:**
   - **Exp 1A (`Visual-Only`):** Model terbaik dari 202 fitur wajah, dikalibrasi out-of-fold per aktor.
   - **Exp 1B (`Audio-Only`):** Model terbaik dari 88 fitur suara, dikalibrasi out-of-fold per aktor.
   - **Exp 1C (`Early Fusion`):** Gabungan 290 fitur wajah + suara.
   - **Exp 1D (`Late Fusion`):** Menggabungkan probabilitas terkalibrasi OOF (`P_visual` + `P_audio`) dengan *Weighted Blending* (grid search bobot per fold CV) dan *Stacking `LogisticRegression`*.
   - **Pembanding Ilmiah:** Akurasi penilai manusia dari paper `CREMA-D` (Cao et al., 2014): Audio ~**40,9%**, Wajah ~**58,2%**, Audio-Visual ~**63,6%**.
4. **Mekanisme Inference untuk Wawancara Cakap (Siap Pakai & Diperbarui Pasca-Audit *Domain Shift*):**
   - *Sliding window* `4.0s` (step `1.5s`), awalnya memakai `late_fusion_stacking` (skor titik *in-domain* `72,68%`), namun diubah secara konservatif menjadi **`late_fusion_weighted`** (`0.58 * P_visual + 0.42 * P_audio`, `71,22%` held-out) pasca-audit *domain shift* `RecruitView` (`n=200` tanpa label), dengan opsi eksplisit `late_fusion_stacking` dan `early_fusion` bila bicara aktif `>= 1.5s` dan `>= 40%`; jika kurang (user sedang diam berpikir), otomatis jatuh ke **`visual_fallback`** (`LogReg` visual).
   - *Temporal smoothing* 3 window berurutan (`smooth_window_predictions`) + *Neutral Calibration Margin* ($\tau = 0.45$).

---

### 1.3 Catatan Progres & Hasil Eksekusi Sprint 1

#### Yang Sudah Selesai Dikerjakan:
- [x] Perancangan arsitektur Opsi A V3 & struktur repository di GitHub `navsters04/Cakap` (subfolder `ml/`, branch **`ml-tyan`**).
- [x] Implementasi ekstraktor `MediaPipe`, `Silero VAD` + RMS-normalized `openSMILE eGeMAPSv02`, *feature aggregator*, pipeline training `cremad_pipeline.py`, unit tests `tests/test_cremad_pipeline.py`, dan notebook Colab `01` & `02`.
- [x] Audit & perbaikan *training–serving skew* (menghapus *baseline centering* tak konsisten, membuang sudut pose absolut, menyamakan RMS audio, menaikkan minimum speech window ke `1.5s`/`40%`, menambah `StandardScaler` + `max_iter=5000`, `XGBoost sample_weight`, serta checkpoint per skenario di Drive).
- [x] Download selektif `CREMA-D` (`VideoFlash`, `AudioWAV`, `processedResults`) ke Google Drive (`crema_d.tar`).
- [x] **Ekstraksi Batch `01_extract_cremad_drive.ipynb` (SELESAI 100%):**
  - Klip sukses diekstrak: **`7.442 / 7.442`** (`Error count: 0`)
  - Rata-rata `face_detected_ratio`: **`0.9998`**
  - Median `active_speech_sec`: **`1.468` detik**
  - Klip `audio_valid == True`: **`7.442 / 7.442`**
  - Klip memakai VAD fallback: **`62`**
  - Output tersimpan di Drive: `Cakap_ML/data/processed/cremad_features.parquet` (**`7.442` baris × `329` kolom**).
- [x] **Training & Evaluasi `02_train_eval_cremad.ipynb` Cell 3 — 3 Skenario (SELESAI):**
  - Dari `7.442` klip terekstrak, `7.441` klip lolos filter kualitas `min_face_detected_ratio >= 0.5` (`6.211` dev / `76` aktor, `1.230` held-out / `15` aktor) dan tersimpan di `/MyDrive/Cakap_ML/models/cremad_emotion/`:
  - **Skenario `all` (`LO+MD+HI+XX`):**
    | Eksperimen | Accuracy | Macro-F1 | Weighted-F1 |
    | :--- | :--- | :--- | :--- |
    | `exp_1a_visual_only` | `65.94%` (`0.659350`) | `0.661507` | `0.663278` |
    | `exp_1b_audio_only` | `53.90%` (`0.539024`) | `0.538886` | `0.538215` |
    | `exp_1c_early_fusion` | `71.79%` (`0.717886`) | `0.720466` | `0.720499` |
    | `exp_1d_late_fusion_weighted` | `71.22%` (`0.712195`) | `0.715166` | `0.715290` |
    | `exp_1d_late_fusion_stacking` | **`72.68%` (`0.726829`)** | **`0.729610`** | **`0.730655`** |
  - **Skenario `drop_hi` (`LO+MD+XX` — tanpa akting intensitas tinggi `HI`):**
    | Eksperimen | Accuracy | Macro-F1 | Weighted-F1 |
    | :--- | :--- | :--- | :--- |
    | `exp_1a_visual_only` | `65.45%` (`0.654545`) | `0.658117` | `0.658865` |
    | `exp_1b_audio_only` | `52.29%` (`0.522944`) | `0.521747` | `0.521178` |
    | `exp_1c_early_fusion` | `69.87%` (`0.698701`) | `0.701032` | `0.701096` |
    | `exp_1d_late_fusion_weighted` | `71.08%` (`0.710823`) | `0.713688` | `0.713843` |
    | `exp_1d_late_fusion_stacking` | **`72.03%` (`0.720346`)** | **`0.723144`** | **`0.723641`** |
  - **Skenario `high_rater_agreement` (`agreement >= 0.5`):**
    | Eksperimen | Accuracy | Macro-F1 | Weighted-F1 |
    | :--- | :--- | :--- | :--- |
    | `exp_1a_visual_only` | `68.80%` (`0.688025`) | `0.692852` | `0.691664` |
    | `exp_1b_audio_only` | `55.46%` (`0.554622`) | `0.537465` | `0.546495` |
    | `exp_1c_early_fusion` | **`73.53%` (`0.735294`)** | **`0.736114`** | **`0.737516`** |
    | `exp_1d_late_fusion_weighted` | `73.42%` (`0.734244`) | `0.733766` | `0.736051` |
    | `exp_1d_late_fusion_stacking` | `73.00%` (`0.730042`) | `0.730647` | `0.733139` |
  - **Ringkasan Temuan & Catatan Kritis:** Angka fusion `~71–73%` berada dalam rentang tolok ukur penilai *crowd-sourced* `CREMA-D` (`~63,6%`, Cao et al., 2014; tanpa mengklaim melampaui manusia secara umum) dan lebih rendah dibanding SOTA *deep learning* modern (`~80–89%` berbasis *embedding* pra-latih) karena pilihan Classical ML tabular yang ringan di CPU. Selisih antar 3 mode fusion (`894` vs `883` vs `876` benar pada `1.230` klip / `15` aktor) berada dalam *sampling noise*, serta pada `high_rater_agreement` data uji ikut difilter menjadi subset yang lebih mudah.
- [x] **Perbandingan 6 Model di `Dev CV` (`5-Fold GroupKFold`, Skenario `all`) — Cell 4:**
  - Setiap modalitas memilih algoritma terbaik berbeda berdasarkan `dev_cv_macro_f1`:
    - `exp_1a_visual_only`: **Pemenang `logistic_regression`** (`acc: 0.6052`, `macro_f1: 0.6044`), diikuti `xgboost` (`0.5968`), `catboost` (`0.5963`), `svc_rbf` (`0.5875`), `lightgbm` (`0.5871`), `random_forest` (`0.5693`).
    - `exp_1b_audio_only`: **Pemenang `xgboost`** (`acc: 0.5318`, `macro_f1: 0.5258`), diikuti `svc_rbf` (`0.5236`), `lightgbm` (`0.5209`), `catboost` (`0.5176`), `logistic_regression` (`0.5091`), `random_forest` (`0.5032`).
    - `exp_1c_early_fusion`: **Pemenang `lightgbm`** (`acc: 0.7009`, `macro_f1: 0.7002`), diikuti `xgboost` (`0.6976`), `logistic_regression` (`0.6969`), `catboost` (`0.6860`), `svc_rbf` (`0.6823`), `random_forest` (`0.6547`).
- [x] **Top 10 Individual Features (`Calibrated Early Fusion — LightGBM`, Skenario `all`) — Cell 5:**
  - Seimbang tepat **5 fitur Audio (`egemaps_*`) + 5 fitur Visual (`vis_*`)** (bebas pose kamera absolut):
    1. `egemaps_slopeUV0_500_sma3nz_amean` (`0.016627`)
    2. `vis_bs_eyeSquint_avg_mean` (`0.013516`)
    3. `vis_bs_mouthSmile_avg_mean` (`0.012397`)
    4. `vis_roll_deg_iqr` (`0.012294`)
    5. `egemaps_loudness_sma3_meanRisingSlope` (`0.012286`)
    6. `vis_bs_mouthPress_avg_vel_mean` (`0.011778`)
    7. `vis_bs_mouthSmile_avg_max` (`0.010746`)
    8. `egemaps_F0semitoneFrom27_5Hz_sma3nz_percentile...` (`0.010063`)
    9. `egemaps_alphaRatioUV_sma3nz_amean` (`0.009770`)
    10. `egemaps_slopeV0_500_sma3nz_amean` (`0.009357`)
  - *Grouped Concept Importance (`Calibrated Early Fusion`):* `mouth_jaw` (`28.8%`), `eye_blink_gaze` (`14.8%`), `audio_spectral_mfcc` (`14.8%`), `head_pose_motion` (`8.2%`), `brow_tension` (`6.6%`), `audio_pitch_f0` (`6.4%`), `smile_cheek` (`6.1%`), `audio_loudness` (`5.8%`).
- [x] **Ekspor & Penyimpanan Artefak Lokal Skenario `all` (`ml/models/cremad_emotion/`):**
  - Ketujuh file artefak terverifikasi lengkap di lokal (`visual_model.joblib`, `audio_model.joblib`, `early_fusion_model.joblib`, `late_fusion_meta_model.joblib`, `label_encoder.joblib`, `feature_schema.json`, `metrics_summary.json`).
  - *Per-Class F1 Held-Out (`late_fusion_stacking`, `1.230` klip / `15` aktor dari `7.441` klip lolos filter):* `HAP` `0.865`, `ANG` `0.800`, `DIS` `0.754`, `NEU` `0.687` (`early_fusion` `0.719`, `weighted` `0.710`), `SAD` `0.637`, `FEA` `0.635`; bobot visual `late_fusion_weighted` = `0.58`. *(Bootstrap CI per aktor & analisis gender masih perlu ditambahkan.)*
- [x] **Verifikasi Unit Test di Colab (`!python -m pytest -v`, commit `fcdaba9`):** **`9 passed in 5.38s`** (`0` failed/skipped).

#### Catatan Lanjutan Pasca-Sprint 1:
- [x] **Cell 6 Notebook 02 (`evaluate_domain_shift` pada `200` klip `RecruitView` — SELESAI):**
  - *Unimodal diagnostic (tanpa label ground-truth emosi):* `Audio-Only` (`XGBoost`) **`ANG 83,0%`**, `DIS 11,5%`, `NEU 0,5%`; `Visual-Only` (`LogReg`) raw **`DIS 67,5%`**, `SAD 26,5%`, `NEU 1,5%` (`cal`: `DIS 52,5%`, `NEU 33,5%`).
  - *Fusion comparison (`tau = 0,45`, `196` multimodal + `4` visual fallback):*
    - `late_fusion_stacking`: **`91,0%` negatif** (`DIS 58,5%`, `ANG 30,5%`, `FEA 1,5%`, `SAD 0,5%`, `NEU 9,0%`, `shift_rate = 0.09`).
    - `early_fusion`: **`84,0%` negatif** (`ANG 46,0%`, `DIS 34,5%`, `FEA 2,0%`, `SAD 1,5%`, `NEU 15,0%`, `HAP 1,0%`, `shift_rate = 0.15`).
    - **`late_fusion_weighted` (`0.58 Vis + 0.42 Aud`):** **`NEU 79,5%`**, `ANG 10,5%`, `DIS 9,5%`, `SAD 0,5%` (`shift_rate = 0.795`).
  - *Keputusan & Keterbatasan:* `default_fusion_mode` di `configs/extractors.yaml` & `src/training/cremad_pipeline.py` diubah menjadi **`late_fusion_weighted`** sebagai mitigasi risiko konservatif *post-hoc* (selisih akurasi *in-domain* `1,46%` masih dalam *noise* `15` aktor). Karena `RecruitView` tidak berlabel emosi dan berbeda bahasa/domain dengan akting Inggris `CREMA-D`, bergesernya ke `NEU 79,5%` tetap berisiko *mode collapse* ke `NEU` dan butuh validasi pada data wawancara Indonesia berlabel (Sprint 3–4).

---

## SPRINT 1b — Training Langsung 3 Kelompok Emosi (`CREMA-D`)

### 1b.1 Keputusan Desain (dicatat sebelum test set dinilai)
- **Skema `arousal_3`:** `EXPRESSIVE` = {`HAP`}, `CALM_FLAT` = {`NEU`, `SAD`, `DIS`}, `TENSE` = {`ANG`, `FEA`}. Dipilih dari struktur valensi-arousal (model circumplex Russell) dan makna produk (tegang vs tenang vs ekspresif), **bukan** dari akurasi test.
- **Bukti dev (`Early Fusion`, OOF `6.211` klip / `76` aktor, prediksi 6 kelas dipetakan ke grup):** pasangan paling sering tertukar `FEA-SAD` `16,5%`, `DIS-SAD` `10,0%`, `FEA-NEU` `9,5%`, `NEU-SAD` `8,2%`. Balanced accuracy dev: valensi `{HAP}|{NEU}|{ANG,DIS,FEA,SAD}` `0,808`; `arousal_3` `0,807`; varian `DIS` di grup tegang `0,795`. Dev tidak membedakan valensi vs `arousal_3`, jadi pilihan bertumpu pada semantik produk.
- **Transparansi:** skema valensi dan `arousal_3` sama-sama sempat dilihat hasil test-nya untuk perbandingan (balanced accuracy test fusion: valensi `0,80–0,81`, `arousal_3` `0,81–0,83`). Hasil resmi hanya `arousal_3`. Skema lain tidak boleh dipilih dari test. Pada `late_fusion_weighted` klip `NEU` yang diprediksi "tegang": `31%` (valensi) vs `10%` (`arousal_3`).
- **Metrik utama (ditetapkan di muka):** balanced accuracy `exp_1d_late_fusion_weighted`, aturan `argmax`, CI95 bootstrap per aktor, pembanding tebakan konstan `1/3`. Baseline akurasi kelas terbesar `~49%` (valensi `~68%`).
- **Catatan prior:** probabilitas terkalibrasi mengikuti proporsi data latih (`CALM_FLAT` `~49%`), sehingga `argmax` condong ke grup terbesar. Aturan `balanced_prior` dilaporkan sebagai sensitivitas.

### 1b.2 Yang Sudah Dibangun di Lokal
- [x] `src/training/cremad_pipeline.py`: `resolve_emotion_grouping`, `add_emotion_group_column`, `aggregate_probabilities_by_group`, `adjust_probabilities_to_prior`, `evaluate_heldout_from_bundle`, `bootstrap_actor_ci`; `run_cremad_experiments` menerima `grouping.active` dan `expected_heldout_actor_ids`; metrik kini memuat `balanced_accuracy`; ringkasan memuat `grouping`, jumlah kelas, dan baseline.
- [x] `configs/training_cremad.yaml` (`grouping.active: null` = perilaku lama), `notebooks_colab/06_train_eval_cremad_3class.ipynb`, `models/cremad_emotion_3class/.gitkeep`, `tests/test_cremad_grouping.py`.
- [x] Verifikasi lokal: `46 passed` (seluruh suite; `cv2` di-stub karena tidak terpasang di mesin ini) dan uji jalan Notebook 06 pada data sintetis dari sel 2 sampai 7.

### 1b.3 Hasil Eksekusi Colab (`06_train_eval_cremad_3class.ipynb`, skenario `all`)
- **Data & split:** `features_df` `7.442` × `329`. Kelompok: `CALM_FLAT` `3.629` (`DIS` `1.271`, `NEU` `1.087`, `SAD` `1.271`), `EXPRESSIVE` `1.271`, `TENSE` `2.542`. Dev `6.211` klip (`CALM_FLAT` `3.028`, `EXPRESSIVE` `1.061`, `TENSE` `2.122`). Held-out `1.230` klip / `15` aktor, identik dengan Notebook 02 (dicek otomatis lewat `expected_heldout_actor_ids`): `CALM_FLAT` `600`, `EXPRESSIVE` `210`, `TENSE` `420`. Baseline akurasi kelas terbesar `0,488`; balanced accuracy tebakan konstan `0,333`.
- **Dev CV (target 3 kelompok, pemenang per modalitas menurut macro-F1):** visual `lightgbm` `0,7394`, audio `xgboost` `0,6554`, early fusion `lightgbm` `0,8000`. Selisih antar algoritma kecil (mis. visual `xgboost` `0,7383`). Macro-F1 test early fusion direct `0,8168`, sejalan dengan dev.
- **Metrik utama (`exp_1d_late_fusion_weighted`, balanced accuracy, `argmax`):** direct `0,780` (CI95 `[0,721; 0,837]`), 6 kelas dijumlahkan `0,758` (`[0,683; 0,821]`), selisih direct − agregasi `+0,022` (`[−0,009; +0,054]`), **tidak nyata**. Akurasi `0,819` (direct) vs `0,800` (agregasi) terhadap baseline `0,488`.
- **Semua eksperimen (balanced accuracy test, `argmax`; CI95 bootstrap per aktor, `15` aktor):**

  | Eksperimen | Direct | Agregasi | Direct − agregasi | Nyata? |
  | :--- | :---: | :---: | :---: | :---: |
  | `exp_1a_visual_only` | `0,767` `[0,714; 0,819]` | `0,756` `[0,695; 0,810]` | `+0,012` `[−0,021; +0,047]` | tidak |
  | `exp_1b_audio_only` | `0,593` `[0,552; 0,636]` | `0,612` `[0,569; 0,656]` | `−0,019` `[−0,035; −0,003]` | ya |
  | `exp_1c_early_fusion` | `0,797` `[0,740; 0,854]` | `0,805` `[0,754; 0,856]` | `−0,008` `[−0,022; +0,008]` | tidak |
  | **`exp_1d_late_fusion_weighted` (utama)** | `0,780` `[0,721; 0,837]` | `0,758` `[0,683; 0,821]` | `+0,022` `[−0,009; +0,054]` | tidak |
  | `exp_1d_late_fusion_stacking` | `0,789` `[0,729; 0,846]` | `0,828` `[0,763; 0,885]` | `−0,039` `[−0,066; −0,009]` | ya |

  Direct lebih tinggi di `2` dari `5` eksperimen (keduanya tidak signifikan) dan lebih rendah di `3` (dua signifikan, keduanya menguntungkan agregasi). Dua selisih signifikan itu belum dikoreksi untuk perbandingan ganda, jadi bersifat eksploratif.
- **Sensitivitas aturan `balanced_prior` (balanced accuracy, direct vs agregasi; CI belum dihitung di run ini):** visual `0,781` vs `0,797`, audio `0,631` vs `0,658`, early `0,799` vs `0,830`, weighted `0,812` vs `0,819`, stacking `0,801` vs `0,837`. Pada `argmax`, agregasi `weighted` hanya `0,758`: penjumlahan probabilitas menguntungkan kelompok dengan lebih banyak emosi (`CALM_FLAT`), dan `balanced_prior` mengoreksinya ke `0,819`. Itu menggeser titik operasi tanpa membuat model lebih baik.
- **Per kelompok (`late_fusion_weighted`, `argmax`; recall / precision):** direct `CALM_FLAT` `0,922 / 0,797`, `EXPRESSIVE` `0,676 / 0,959`, `TENSE` `0,743 / 0,804`. Agregasi `CALM_FLAT` `0,945 / 0,757`, `EXPRESSIVE` `0,671 / 0,953`, `TENSE` `0,657 / 0,829`. Kedua pendekatan condong ke `CALM_FLAT` (prior data latih `~49%`).
- **Persen klip tiap emosi asli yang diprediksi `TENSE` (`late_fusion_weighted`):**

  | Emosi | direct `argmax` | agregasi `argmax` | direct `balanced_prior` | agregasi `balanced_prior` |
  | :--- | :---: | :---: | :---: | :---: |
  | `ANG` | `88,1%` | `81,4%` | `91,0%` | `86,7%` |
  | `DIS` | `7,1%` | `4,8%` | `13,8%` | `10,5%` |
  | `FEA` | `60,5%` | `50,0%` | `75,2%` | `57,1%` |
  | `HAP` | `16,2%` | `12,4%` | `13,8%` | `3,8%` |
  | `NEU` | `6,1%` | `3,9%` | `19,4%` | `8,9%` |
  | `SAD` | `7,6%` | `6,7%` | `13,3%` | `13,3%` |

  `FEA` paling sering lolos dari `TENSE` (`40–50%` masuk kelompok lain), padahal ketegangan adalah yang ingin dideteksi produk. Alarm palsu pada `NEU` rendah pada `argmax` (`3,9–6,1%`) dan naik pada `balanced_prior` (`8,9–19,4%`).
- **KEPUTUSAN:** **tetap memakai model 6 kelas yang ada** (`models/cremad_emotion/`, skenario `all`; tidak perlu dilatih ulang, bundle lama termuat normal di Colab) dan menurunkan keluaran 3 kelompok dengan menjumlahkan probabilitas (`aggregate_probabilities_by_group`, skema `arousal_3`). Model hasil training langsung 3 kelompok **tidak dipakai**. Alasan: selisih pada metrik utama tidak nyata, di eksperimen lain agregasi sama atau lebih baik, dan satu model memberi keluaran 6 kelas sekaligus 3 kelompok tanpa model baru untuk divalidasi dan dituning. Bundle direct tersimpan di Drive (`models/cremad_emotion_3class/` beserta `comparison_results.json`) sebagai arsip hasil negatif.
- **Aturan keputusan keluaran 3 kelompok belum final:** `argmax` (konservatif, alarm palsu rendah, tetapi recall `TENSE` `0,657` dan `EXPRESSIVE` `0,671`) vs `balanced_prior` (deteksi lebih banyak, alarm palsu `NEU` `8,9%`). Putuskan dari biaya kesalahan produk dan data wawancara Indonesia berlabel, bukan dari angka test ini.
- **Batasan:** performa *in-domain* (akting berbahasa Inggris), hanya `15` aktor held-out dengan CI lebar (`±0,05–0,07`). Tidak ada bukti untuk wawancara Indonesia.

### 1b.3b Perbandingan Ringkas 6 Kelas vs 3 Kelas (Model 1)

- Semua angka adalah *held-out* skenario `all`, `1.230` klip / `15` aktor (identik antara jalur 6 kelas dan 3 kelas).
- Kolom 3 kelas berasal dari bundle yang sama: **agregasi** = probabilitas 6 kelas dijumlahkan per kelompok (`aggregate_probabilities_by_group`); **direct** = model dilatih ulang dengan target 3 kelompok.
- **Akurasi 6 kelas dan 3 kelas tidak sebanding langsung**, karena baseline kelas terbesar berbeda (`6` kelas `~0,171` / tebakan konstan `1/6 ≈ 0,167`; `3` kelas `0,488` / tebakan konstan `1/3 ≈ 0,333`). Bandingkan tiap skema terhadap baseline-nya sendiri, dan bandingkan `direct` vs `agregasi` pada skema yang sama.
- `balanced_accuracy` 6 kelas **belum tercatat** di `metrics_summary.json` (artefak Sprint 1 versi lama), sehingga perbandingan balanced accuracy hanya tersedia untuk 3 kelas.

**Tabel 1 — Akurasi (`argmax`):**

| Eksperimen | 6 kelas | 3 kelas (agregasi 6 kelas) | 3 kelas (direct) |
| :--- | :---: | :---: | :---: |
| `exp_1a_visual_only` | `0,6594` | `0,7756` | `0,7878` |
| `exp_1b_audio_only` | `0,5390` | `0,6935` | `0,6870` |
| `exp_1c_early_fusion` | `0,7179` | `0,8301` | `0,8203` |
| `exp_1d_late_fusion_weighted` | `0,7122` | `0,8000` | `0,8187` |
| `exp_1d_late_fusion_stacking` | `0,7268` | `0,8431` | `0,8114` |
| **Baseline kelas terbesar** | `~0,171` | `0,488` | `0,488` |
| **Tebakan konstan** | `1/6 ≈ 0,167` | `1/3 ≈ 0,333` | `1/3 ≈ 0,333` |

**Tabel 2 — Macro-F1:**

| Eksperimen | 6 kelas | 3 kelas (agregasi) | 3 kelas (direct) |
| :--- | :---: | :---: | :---: |
| `exp_1a_visual_only` | `0,6615` | `0,7727` | `0,7824` |
| `exp_1b_audio_only` | `0,5389` | `0,6249` | `0,6025` |
| `exp_1c_early_fusion` | `0,7205` | `0,8237` | `0,8168` |
| `exp_1d_late_fusion_weighted` | `0,7152` | `0,7871` | `0,8068` |
| `exp_1d_late_fusion_stacking` | `0,7296` | `0,8411` | `0,8056` |

**Tabel 3 — Balanced accuracy 3 kelas + CI95 bootstrap per aktor (`argmax`):**

| Eksperimen | 3 kelas (agregasi) | 3 kelas (direct) | Selisih (direct − agregasi) | Nyata? |
| :--- | :---: | :---: | :---: | :---: |
| `exp_1a_visual_only` | `0,756` `[0,695; 0,810]` | `0,767` `[0,714; 0,819]` | `+0,012` `[−0,021; +0,047]` | tidak |
| `exp_1b_audio_only` | `0,612` `[0,569; 0,656]` | `0,593` `[0,552; 0,636]` | `−0,019` `[−0,035; −0,003]` | ya |
| `exp_1c_early_fusion` | `0,805` `[0,754; 0,856]` | `0,797` `[0,740; 0,854]` | `−0,008` `[−0,022; +0,008]` | tidak |
| **`exp_1d_late_fusion_weighted` (utama)** | `0,758` `[0,683; 0,821]` | `0,780` `[0,721; 0,837]` | `+0,022` `[−0,009; +0,054]` | tidak |
| `exp_1d_late_fusion_stacking` | `0,828` `[0,763; 0,885]` | `0,789` `[0,729; 0,846]` | `−0,039` `[−0,066; −0,009]` | ya |
| **6 kelas** | *tidak tercatat di artefak* | — | — | — |

**Cara membaca:**

- Ringkasan 6 kelas di atas hanya `akurasi`/`Macro-F1`; sedangkan 3 kelas punya tambahan `balanced_accuracy` (metrik utama). Karena 6 kelas hampir seimbang (`akurasi ≈ balanced accuracy`), dan 3 kelas tidak (prior `CALM_FLAT ~49%`), angka akurasi 3 kelas terlihat lebih tinggi bukan hanya karena lebih mudah, tetapi juga karena baseline-nya beda.
- Pada skema yang sama (`agregasi` vs `direct`), `direct` menang di `2/5` eksperimen (tidak signifikan) dan kalah di `3/5` (dua signifikan menguntungkan agregasi). Kesimpulan tetap seperti 1b.3: **tidak ada bukti `direct` lebih baik** → tetap pakai model 6 kelas + agregasi.
- Untuk perbandingan `balanced_accuracy` 6 kelas yang setara, perlu **regenerasi `metrics_summary.json`** dari kode terkini (`_compute_classification_metrics` sekarang sudah mengeluarkan `balanced_accuracy`).

### 1b.4 Belum Dikerjakan
- [ ] Jalankan sel baru Notebook 06 (sensitivitas `balanced_prior` dengan CI95 per aktor) setelah `git pull` di Colab, lalu tambahkan hasilnya ke 1b.3.
- [ ] Tambahkan keluaran 3 kelompok ke inferensi: jumlahkan probabilitas keluaran `predict_emotion_*` per kelompok (`aggregate_probabilities_by_group`, skema `arousal_3`), tentukan aturan keputusan (`argmax` vs `balanced_prior`) dan margin/`tau` untuk `CALM_FLAT` memakai data wawancara Indonesia berlabel. Saat ini `predict_emotion_*` dan `smooth_window_predictions` hanya mengenal kelas `NEU` untuk margin netral.
- [ ] Sel "Indonesia, akting" (rekaman 10–15 orang dengan protokol CREMA-D) untuk memisahkan efek bahasa dari efek akting vs spontan.

---

## SPRINT 1c — Embedding Audio WavLM (Kode Siap, Belum Dijalankan)

### 1c.1 Tujuan & Keputusan
- Modalitas **audio adalah yang terlemah** (`53,90%` held-out 6 kelas; `~0,59–0,61` balanced 3 kelas). `eGeMAPSv02` level *Functionals* memadatkan seluruh klip menjadi `88` angka sehingga **kehilangan dinamika waktu**.
- Keputusan: uji **embedding WavLM** (self-supervised, encoder **dibekukan**) sebagai pengganti/pelengkap eGeMAPS, dengan **classifier classical ML tetap dilatih dari nol** (scope "from scratch" dipertahankan).
- Tiga variasi dibandingkan pada split aktor & kalibrasi identik: **`egemaps`**, **`wavlm`**, **`hybrid`** (eGeMAPS + WavLM).

### 1c.2 Yang Sudah Dibangun
- [x] `src/extractors/audio_wavlm.py`: `WavLMEmbeddingExtractor` (pemilihan `layers`, pooling `mean/std/max/min`, lazy import `torch`/`transformers`, dapat disuntik model palsu untuk test) + `extract_wavlm_embeddings_for_manifest` (checkpoint & resume ke Drive, fallback audio dari video).
- [x] `src/training/cremad_audio_compare.py`: `compare_audio_feature_sets` (merge + 3 run) & `summarize_audio_comparison`.
- [x] Integrasi `split_feature_columns` di `cremad_pipeline.py`: kolom `wavlm_*` otomatis masuk blok **audio** dan **early fusion** (tanpa mengubah perilaku bila tidak ada kolom `wavlm_*`).
- [x] `configs/extractors.yaml` bagian `wavlm` (default `enabled: false`, `model_name: microsoft/wavlm-base-plus`, `layers: [12]`, `pooling: [mean, std]`, `normalize_rms: false`).
- [x] `notebooks_colab/07_audio_wavlm_compare.ipynb`, `requirements_colab.txt` (`transformers`), `tests/test_wavlm_extractor.py`.
- [x] Verifikasi lokal: **`52 passed`** (46 lama + 6 baru).

### 1c.3 Hasil Eksekusi Colab (`07_audio_wavlm_compare.ipynb`, Skenario `all`)
- **Held-out test 6 kelas (`1.230` klip / `15` aktor *unseen*, `visual_only_acc = 0,65935` identik di ketiga run):**

  | `audio_features` | `audio_only_acc` | `audio_only_macro_f1` | `visual_only_acc` | `early_fusion_acc` | `late_weighted_acc` | `late_stacking_acc` | `early_fusion_macro_f1` | `late_stacking_macro_f1` |
  | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
  | `egemaps` | `0,5390` (`663`) | `0,5389` | `0,6594` (`811`) | `0,7179` (`883`) | `0,7122` (`876`) | `0,7268` (`894`) | `0,7205` | `0,7296` |
  | `wavlm` | `0,6553` (`806`) | `0,6554` | `0,6594` (`811`) | `0,7797` (`959`) | `0,7594` (`934`) | `0,7626` (`938`) | `0,7815` | `0,7663` |
  | **`hybrid`** | **`0,6618`** (`814`) | **`0,6619`** | `0,6594` (`811`) | **`0,7805`** (`960`) | **`0,7724`** (`950`) | **`0,7642`** (`940`) | **`0,7825`** | **`0,7684`** |

- **Algoritma pemenang (`Dev CV`) & bobot visual `late_fusion_weighted`:**
  - `egemaps`: `vis=logistic_regression` | `aud=xgboost` | `early=lightgbm` | `w_vis=0,580`
  - `wavlm`: `vis=logistic_regression` | `aud=logistic_regression` | `early=logistic_regression` | `w_vis=0,470`
  - `hybrid`: `vis=logistic_regression` | `aud=logistic_regression` | `early=logistic_regression` | `w_vis=0,510`
  - *(Karena `logistic_regression` menang di seluruh modalitas pada `wavlm` & `hybrid`, eksperimen ulang WavLM ke depan cukup memakai `logistic_regression` — jauh lebih cepat dari GBDT CPU).*
- **F1 per kelas 6 kelas (`exp_1c_early_fusion`; tabel `late_fusion_weighted` terpotong pada log paste):**

  | `audio_features` | `ANG` | `DIS` | `FEA` | `HAP` | `NEU` | `SAD` |
  | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
  | `egemaps` | `0,7910` | `0,7469` | `0,5962` | `0,8294` | `0,7191` | `0,6402` |
  | `wavlm` | `0,8565` | `0,7579` | `0,6806` | **`0,8819`** | **`0,8427`** | **`0,6697`** |
  | `hybrid` | **`0,8652`** | **`0,7612`** | **`0,7042`** | `0,8747` | `0,8232` | `0,6667` |

- **Bootstrap CI95 berpasangan (6 kelas, accuracy, `15` aktor):**

  | Pasangan | Eksperimen | `diff_acc` | `diff_ci95` | Nyata? |
  | :--- | :--- | :---: | :---: | :---: |
  | `wavlm - egemaps` | `1b_audio_only` | `+0,1163` | `[+0,0724, +0,1602]` | **ya** |
  | `wavlm - egemaps` | `1c_early_fusion` | `+0,0618` | `[+0,0244, +0,0976]` | **ya** |
  | `wavlm - egemaps` | `1d_late_fusion_weighted` | `+0,0472` | `[+0,0138, +0,0837]` | **ya** |
  | `wavlm - egemaps` | `1d_late_fusion_stacking` | `+0,0358` | `[−0,0033, +0,0780]` | tidak |
  | `hybrid - egemaps` | `1b_audio_only` | `+0,1228` | `[+0,0789, +0,1699]` | **ya** |
  | `hybrid - egemaps` | `1c_early_fusion` | `+0,0626` | `[+0,0268, +0,0976]` | **ya** |
  | `hybrid - egemaps` | `1d_late_fusion_weighted` | `+0,0602` | `[+0,0309, +0,0919]` | **ya** |
  | `hybrid - egemaps` | `1d_late_fusion_stacking` | `+0,0374` | `[−0,0008, +0,0789]` | tidak |
  | `hybrid - wavlm` | `1b_audio_only` | `+0,0065` | `[−0,0081, +0,0203]` | tidak |
  | `hybrid - wavlm` | `1c_early_fusion` | `+0,0008` | `[−0,0089, +0,0114]` | tidak |
  | `hybrid - wavlm` | `1d_late_fusion_weighted` | `+0,0130` | `[−0,0008, +0,0252]` | tidak |
  | `hybrid - wavlm` | `1d_late_fusion_stacking` | `+0,0016` | `[−0,0114, +0,0146]` | tidak |

- **Evaluasi 3 kelas agregasi (`arousal_3`, tanpa training ulang; baseline kelas terbesar `0,488`, tebakan konstan `0,333`):**
  - **`rule=argmax`:**

    | `audio` | Eksperimen | `bal_acc` | `acc` | `macro_f1` | `FEA→TENSE%` | `NEU→TENSE%` |
    | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
    | `egemaps` | `1b_audio_only` | `0,6123` | `0,6935` | `0,6249` | `53,3%` | `8,3%` |
    | `egemaps` | `1c_early_fusion` | `0,8047` | `0,8301` | `0,8237` | `69,5%` | `13,9%` |
    | `egemaps` | `1d_late_fusion_weighted` | `0,7579` | `0,8000` | `0,7871` | `50,0%` | `3,9%` |
    | `wavlm` | `1b_audio_only` | `0,7044` | `0,7504` | `0,7180` | `64,3%` | `3,3%` |
    | `wavlm` | `1c_early_fusion` | `0,8492` | `0,8553` | `0,8572` | **`72,9%`** | `3,3%` |
    | `wavlm` | `1d_late_fusion_weighted` | `0,7872` | `0,8179` | `0,8095` | `60,5%` | `2,2%` |
    | `hybrid` | `1b_audio_only` | `0,7084` | `0,7537` | `0,7240` | `63,3%` | `2,8%` |
    | **`hybrid`** | **`1c_early_fusion`** | **`0,8509`** | **`0,8626`** | **`0,8641`** | **`72,9%`** | **`1,7%`** |
    | `hybrid` | `1d_late_fusion_weighted` | `0,7798` | `0,8138` | `0,8050` | `56,2%` | `2,2%` |

  - **`rule=balanced_prior` (sensitivitas):**
    - `egemaps`: `1b` `0,6575` (`NEU→TENSE 12,2%`) | `1c` `0,8299` (`FEA 75,7%`, `NEU 17,2%`) | `1d_w` `0,8187` (`FEA 57,1%`, `NEU 8,9%`)
    - `wavlm`: `1b` `0,7047` (`NEU 5,0%`) | `1c` `0,8475` (`FEA 75,7%`, `NEU 5,0%`) | `1d_w` `0,8229` (`FEA 66,2%`, `NEU 7,2%`)
    - `hybrid`: `1b` `0,7075` (`NEU 6,1%`) | `1c` **`0,8607`** (`acc 0,8439`, `macro_f1 0,8450`, `FEA 73,8%`, `NEU 3,9%`) | `1d_w` `0,8456` (`FEA 68,6%`, `NEU 6,7%`)

- **Ringkasan temuan:**
  - **Peningkatan nyata terkonfirmasi secara statistik:** baik `wavlm` maupun `hybrid` mengungguli `egemaps` secara signifikan pada `audio_only` (`+11,6–12,3 pp`), `early_fusion` (`+6,2–6,3 pp`), dan `late_weighted` (`+4,7–6,0 pp`).
  - **`hybrid` vs `wavlm` tidak berbeda nyata** pada keempat eksperimen (`diff_ci95` semuanya melewati `0`). Artinya **`WavLM`** adalah pendorong utama; `eGeMAPS` hanya tambahan opsional tipis.
  - **Kabar terbaik untuk produk (`arousal_3`, `argmax`):** `early_fusion` naik ke `bal_acc 0,849–0,851`, **recall `FEA→TENSE` naik ke `72,9%`**, dan **false alarm `NEU→TENSE` anjlok ke `3,3%` (`wavlm`) / `1,7%` (`hybrid`)** dibanding `13,9%` pada `egemaps`!
  - Catatan: selama run di Colab CPU (tanpa `device="cuda"`), `XGBoost` pada `1.624` fitur `audio_hybrid` memakan `~1.190 s`/fold (`~20` menit/fold); checkpoint 2 level + log progres per fold ditambahkan pada `cremad_pipeline.py` & `cremad_audio_compare.py` untuk mencegah kehilangan progres saat disconnect.

- **Audit *domain shift* `RecruitView` (`n = 200` klip tanpa label emosi, `tau = 0,45`):**
  - **`Audio-Only` (raw `argmax`):**

    | `audio` | `ANG` | `DIS` | `FEA` | `HAP` | `NEU` | `SAD` |
    | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
    | `egemaps` | **`83,0%`** | `11,5%` | `2,5%` | `1,5%` | **`0,5%`** | `1,0%` |
    | `wavlm` | **`0,0%`** | `10,5%` | `5,5%` | **`31,0%`** | **`37,5%`** | `15,5%` |
    | `hybrid` | **`1,0%`** | `11,0%` | `10,0%` | **`26,0%`** | **`41,0%`** | `11,0%` |

  - **Mode fusion (6 kelas, `tau = 0,45`):**

    | Mode | `audio` | `NEU%` | `NEG%` | `ANG%` | `DIS%` | `FEA%` | `HAP%` | `SAD%` | `shift_rate` |
    | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
    | `late_weighted` | `egemaps` | `79,5%` | `20,5%` | `10,5%` | `9,5%` | `0,0%` | `0,0%` | `0,5%` | `0,795` |
    | `late_weighted` | `wavlm` | `89,0%` | `11,0%` | `0,0%` | `7,5%` | `0,0%` | `0,0%` | `3,5%` | `0,675` |
    | `late_weighted` | `hybrid` | `84,5%` | `15,5%` | `0,5%` | `13,0%` | `0,0%` | `0,0%` | `2,0%` | `0,650` |
    | `early_fusion` | `egemaps` | `15,0%` | `84,0%` | `46,0%` | `34,5%` | `2,0%` | `1,0%` | `1,5%` | `0,150` |
    | `early_fusion` | `wavlm` | `44,5%` | `55,0%` | `0,5%` | `17,0%` | `0,5%` | `0,5%` | `37,0%` | `0,145` |
    | `early_fusion` | `hybrid` | `45,0%` | `55,0%` | `1,5%` | `21,0%` | `1,5%` | `0,0%` | `31,0%` | `0,155` |
    | `late_stacking` | `egemaps` | `9,0%` | `91,0%` | `30,5%` | `58,5%` | `1,5%` | `0,0%` | `0,5%` | `0,090` |
    | `late_stacking` | `wavlm` | `40,5%` | `57,5%` | `0,0%` | `44,0%` | `0,5%` | `2,0%` | `13,0%` | `0,250` |
    | `late_stacking` | `hybrid` | `42,5%` | `54,5%` | `0,5%` | `41,0%` | `3,0%` | `3,0%` | `10,0%` | `0,250` |

  - **3 kelas agregasi (`arousal_3`, `argmax`, tanpa `tau`):**

    | Mode | `audio` | `CALM_FLAT` | `EXPRESSIVE` | `TENSE` |
    | :--- | :--- | :---: | :---: | :---: |
    | `late_weighted` | `egemaps` | `79,0%` | `0,0%` | `21,0%` |
    | `late_weighted` | `wavlm` | `99,5%` | `0,0%` | `0,5%` |
    | `late_weighted` | `hybrid` | `99,0%` | `0,0%` | `1,0%` |
    | `early_fusion` | `egemaps` | `45,0%` | `1,0%` | `54,0%` |
    | `early_fusion` | `wavlm` | `97,5%` | `0,5%` | `2,0%` |
    | `early_fusion` | `hybrid` | `96,5%` | `0,0%` | `3,5%` |

  - **Catatan kritis hasil audit:** `WavLM`/`hybrid` menghilangkan bug fatal audio `eGeMAPS` (`ANG 83,0% → 0,0–1,0%`) dan membuat `early_fusion` alami memprediksi `NEU 44,5–45,0%` (`shift_rate` rendah `0,145–0,155`). Namun **tanpa label ground-truth emosi**, `CALM_FLAT 96,5–99,5%` dan **`EXPRESSIVE 0,0–0,5%`** (padahal audio `WavLM` sendiri mendeteksi `HAP 26–31%`!) menunjukkan **bottleneck baru berada di modalitas visual** (menekan `HAP` & menyumbang `DIS/SAD`) serta risiko *under-detection* `TENSE`/`EXPRESSIVE` pada wawancara nyata.

### 1c.4 Belum Dikerjakan
- [ ] Uji pada **Golden Set Indonesia** berlabel (apakah `TENSE 2–3,5%` & `EXPRESSIVE 0–0,5%` terlalu konservatif pada wawancara Indonesia?) sebelum mengganti default produksi secara final.
- [ ] Evaluasi ulang modalitas **visual** (karena sekarang visual menekan `HAP` dan menyumbang `DIS/SAD` pada wawancara serius) bila ingin `EXPRESSIVE` tetap terbaca.
- [ ] Ukur biaya inferensi `WavLM` (CPU vs GPU) dan bobot dependensi (`torch` + `transformers` + `microsoft/wavlm-base-plus`) untuk keputusan produk (`wavlm` vs `hybrid` vs `egemaps`).
- [ ] (Opsional) catat F1 per kelas `late_fusion_weighted` (tadi terpotong di log), dan eksperimen `layers` (mis. `[12]` vs `[6, 9, 12]`) cukup dengan `model_names=["logistic_regression"]`.
- [ ] Catatan: pastikan encoder tidak pernah dilatih pada `CREMA-D` (cegah *leakage*).

---

## SPRINT 2 — Kalibrasi Kamera & Skor Ringkasan Wawancara (`RecruitView`)

### 2.1 Rancangan & Modul yang Sudah Dibangun di Lokal:
- [x] **Kunci 1 Ekstraktor Gaze (`mediapipe_iris_blendshapes`):** Diimplementasikan di `src/extractors/visual_mediapipe.py` (`compute_iris_gaze_features` untuk landmark iris `468` & `473` yang *roll-invariant* & aman dari kedipan) dan dikunci di `configs/extractors.yaml` tanpa mengubah perilaku Sprint 1.
- [x] **Desain & Modul Kalibrasi Kamera-vs-Layar (`src/extractors/gaze_calibration.py`):** `fit_camera_screen_calibration` dan `evaluate_calibrated_eye_contact` menghitung rasio kontak mata terkalibrasi, `look_down_ratio`, dan segmen waktu lepas pandangan (`off_screen_segments`).
- [x] **Pipeline & Config Training (`configs/training_recruitview.yaml`, `src/training/recruitview_pipeline.py`):**
  - Target prioritas: `Speaking Skills`, `Confidence Score`, `Facial Expression`, `Overall Performance` (`CC BY-NC 4.0`).
  - Fitur *rate-normalized* (`long_pause_per_min`, `speech_segment_per_min`, `active_speech_ratio`) + `compute_temporal_thirds_deltas` + *locked gaze* (membuang jumlah frame/durasi mentah dan pose kamera absolut).
  - Validasi `GroupShuffleSplit` (`18%` unseen `user_no`) + `5-Fold GroupKFold` (`user_no`), baseline wajib **`DummyRegressor`** & **`Ridge (5 fitur)`**, metrik Spearman $\rho$ & *Pairwise Concordance*, aturan pemilihan model sederhana (`gain < 0.03`), **`Grouped TreeSHAP`**, serta output persentil relatif (`0–100`).
- [x] **Notebook Colab `03_extract_recruitview_drive.ipynb` & `04_train_eval_recruitview.ipynb` + Unit Test (`tests/test_recruitview_pipeline.py`).**

- [x] **Push pembaruan Sprint 2 (commit `901f6fb`) & verifikasi unit test (`!python -m pytest -v`):** **`15 passed in 10.41s`** (`9` Sprint 1 + `6` Sprint 2, `0` failed/skipped).

### 2.2 Hasil Eksekusi Colab (`03_extract_recruitview_drive.ipynb` & `04_train_eval_recruitview.ipynb`):
- [x] **Ekstraksi Batch `03_extract_recruitview_drive.ipynb` (SELESAI 100%):**
  - Klip sukses diekstrak: **`2.011 / 2.011`** (`Error count: 0`), **`372` kolom** fitur + metadata target.
  - Rata-rata `face_detected_ratio`: **`0.9976`**
  - Median `active_speech_sec`: **`21.548` detik** (`~15x` lebih panjang daripada klip akting `CREMA-D` `1.468s`)
  - Klip `audio_valid == True`: **`2.011 / 2.011`**
  - Output tersimpan permanen di Drive: `/MyDrive/Cakap_ML/data/processed/recruitview_features.parquet` dan sampel uji *domain shift* `/MyDrive/Cakap_ML/data/processed/recruitview_sample_features.parquet`.
- [x] **Training & Evaluasi `04_train_eval_recruitview.ipynb` Cell 3 — Held-Out Test (`user_no` *unseen*):**
  - *Handcrafted 5 baseline features:* `['active_speech_ratio', 'long_pause_per_min', 'head_jitter_rms', 'vis_bs_mouthSmile_avg_mean', 'egemaps_F0semitoneFrom27_5Hz_sma3nz_stddevNorm']`.
  - **`prefer_simple_ridge5 = False` di semua `4` target:** Seluruh model terpilih melampaui *baseline minimal* `Ridge` `5` fitur sejauh `+0,118` s.d. `+0,167` Spearman $\rho$ pada **split internal `18% user_no`** (bukan split resmi `1.404/290/317` & `12` target) serta mengungguli `DummyRegressor` (`0,000` $\rho$ / `0,500` concordance); *strong baseline* berbasis *text transcript*/embedding belum dibandingkan:

  | Target Delivery | Model Terpilih (`Dev CV`) | Held-Out Spearman $\rho$ | Held-Out Concordance | Held-Out MAE | `Ridge 5 Fitur` ($\rho$ / Conc.) | `Dummy` MAE |
  | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
  | **`Overall Performance`** | **`random_forest`** (`xgboost`: `0,5023` / `lightgbm`: `0,4819` / `ridge`: `0,4057`) | **`0.517052`** | **`0.681331`** | **`0.749709`** | `0.372589` / `0.627255` (`0.798413`) | `0.875382` |
  | **`Facial Expression`** | **`random_forest`** (`lightgbm`: `0,4517` / `xgboost`: `0,4480` / `ridge`: `0,3943`) | **`0.515407`** | **`0.680373`** | **`0.669476`** | `0.397895` / `0.636238` (`0.704769`) | `0.777461` |
  | **`Speaking Skills`** | **`random_forest`** (`lightgbm`: `0,4934` / `xgboost`: `0,4793` / `ridge`: `0,4010`) | **`0.508069`** | **`0.676001`** | **`0.765483`** | `0.341363` / `0.616910` (`0.821640`) | `0.874266` |
  | **`Confidence Score`** | **`xgboost`** *(via Dev CV; `random_forest` test: `0.502365` / `0.673456`, `lightgbm`: `0.484832`, `ridge`: `0.435969`)* | **`0.457798`** | **`0.659263`** | **`0.714016`** | `0.322959` / `0.608960` (`0.761015`) | `0.801380` |

  - **Catatan Teknis:** `RandomForestRegressor` dominan pada `3` dari `4` target terpilih dan selisihnya dengan `XGBoost` pada `Confidence Score` berada dalam *noise* `~362` klip *held-out* (`~32–34%` pasangan kandidat masih salah urut, sehingga hanya layak untuk kategori/persentil kasar dan butuh validasi wawancara berbahasa Indonesia). Pemilihan `xgboost` tetap dikunci murni lewat `5-Fold GroupKFold` Dev CV tanpa mengintip Held-Out Test Set.
- [x] **Interpretabilitas `Grouped TreeSHAP` (`04_train_eval_recruitview.ipynb` Cell 4 — `method: treeshap`):**
  - `Speaking Skills` (`RandomForest`): didominasi `vocal_cadence_pauses` (**`24,9%`**), `facial_expressiveness` (**`23,4%`**), `vocal_pitch_energy` (**`19,5%`**), `gaze_eye_contact` (**`11,9%`**), & `vocal_spectral_quality` (**`10,9%`**). Top features: `active_speech_ratio` (`0,218`), `egemaps_equivalentSoundLevel_dBp` (`0,080`), `vis_bs_mouthStretch_avg_min` (`0,027`).
  - `Confidence Score` (`XGBoost`): hampir separuh kontribusi (`48,1%`) berasal dari ekspresi & tatapan mata — `facial_expressiveness` (**`30,3%`**), **`gaze_eye_contact` (`17,8%`**, termasuk `vis_eye_aspect_ratio_min` `0,019` & `vis_bs_eyeLookDown_avg_max` `0,017`), diikuti `vocal_pitch_energy` (`17,0%`) & `vocal_cadence_pauses` (`14,3%`).
  - `Facial Expression` (`RandomForest`): kelompok #1 tepat di **`facial_expressiveness` (`24,4%`)**, diikuti `vocal_cadence_pauses` (`21,7%`), `vocal_pitch_energy` (`19,6%`), & `gaze_eye_contact` (`13,7%`).
  - `Overall Performance` (`RandomForest`): didominasi `vocal_pitch_energy` (**`26,8%`**), `vocal_cadence_pauses` (**`22,8%`**), `facial_expressiveness` (**`20,7%`**), & `gaze_eye_contact` (**`12,2%`**).
  - **Insight Kritis *TreeSHAP*:** Tingginya `active_speech_ratio` dan `egemaps_equivalentSoundLevel_dBp` (termasuk di target `Facial Expression`) menunjukkan efek korelasi alami (*halo effect* pada kandidat yang bicara aktif dan bertenaga/puncak dinamis), menegaskan bahwa **SHAP Model 2 hanya untuk ringkasan konteks**, bukan sumber saran kausal bertimestamp (yang tetap berasal dari Lapis 1).

### 2.3 Demo Persentil, Ekspor Artefak, & Sisa Langkah Sprint 2:
- [x] **Jalankan Cell 6 Notebook 02 (`evaluate_domain_shift`) + diagnostik mode fusion:** Selesai (`n=200` klip `RecruitView`); hasil lengkap & perubahan default ke `late_fusion_weighted` tercatat pada bagian *Catatan Lanjutan Pasca-Sprint 1*.
- [x] **Jalankan Cell 5 `04_train_eval_recruitview.ipynb` (Demo Persentil 3 Klip & Ekspor Bundle `15 MB`):**
  - Demo fungsi `predict_recruitview_summary` (mengonversi *raw regression score* menjadi persentil `0–100` & label non-ofensif):
    - `clip_id=1 | user_no=147`: *Speaking* `-0.936` (**`14.2` pct**, *Perlu Latihan Intensif*), *Confidence* `-0.444` (**`27.8` pct**, *Cukup / Perlu Penguatan*), *Facial* `-0.771` (**`18.1` pct**, *Perlu Latihan Intensif*), *Overall* `-0.571` (**`24.0` pct**, *Perlu Latihan Intensif*).
    - `clip_id=2 | user_no=82`: *Speaking* `-0.377` (**`31.1` pct**), *Confidence* `-0.267` (**`35.7` pct**), *Facial* `-0.194` (**`40.5` pct**), *Overall* `-0.248` (**`35.6` pct** — seluruhnya *Cukup / Perlu Penguatan*).
    - `clip_id=3 | user_no=103`: *Speaking* `+0.296` (**`61.2` pct**), *Confidence* `+0.157` (**`57.2` pct**), *Facial* `+0.251` (**`61.7` pct**), *Overall* `+0.237` (**`58.3` pct** — seluruhnya *Menengah-Atas*).
  - Ekspor `save_recruitview_bundle` selesai di Colab (`/content/Cakap/ml/models/recruitview_evaluator`, **total `15 MB`**, juga tersimpan di Drive `MyDrive/Cakap_ML/models/recruitview_evaluator/`): `feature_schema.json` (`242K`), `metrics_summary.json` (`26K`), `model_confidence_score.joblib` (`325K`), `model_overall_performance.joblib` (`3.3M`), `model_facial_expression.joblib` (`5.5M`), dan `model_speaking_skills.joblib` (`5.6M`).
- [x] **Push ke `ml-tyan` (`052a746`) & Re-run `pytest` di Colab:** Seluruh **`15 passed in 8.71s`** (`9` Sprint 1 + `6` Sprint 2, `0` gagal/dilewati) setelah pembaruan default `late_fusion_weighted` dan dokumentasi Sprint 2.
- [x] **Salin Artefak `models/recruitview_evaluator/` ke Lokal:** Ke-6 file (`feature_schema.json`, `metrics_summary.json`, & 4 `.joblib`, `~15 MB` total; `2.007` klip lolos filter dari `331` user) sudah tersimpan lokal di `C:\Projecto\Cakap\ml\models\recruitview_evaluator/`.
- [x] **Bootstrap CI 95% & 5-Fold CV Penuh `91` Aktor Model 1 (`CREMA-D` Sel 1):** `Early Fusion` paling stabil (`71,33% ± 1,75%`), dan *paired bootstrap* `15` aktor test menunjukkan selisih 3 metode fusion tidak signifikan secara statistik (`CI 95%` melewati `0`).

---

## SPRINT 3 — STT Bahasa Indonesia, *Acoustic-First* Filler, & Rubrik Konten

### 3.1 Modul & Artefak yang Sudah Dibangun di Lokal (Menunggu Verifikasi `pytest` di Colab):
- [x] **Konfigurasi & Dependensi (`configs/extractors.yaml`, `configs/rubrics.yaml`, `requirements_*.txt`):**
  - Menambahkan bagian `stt` (`faster-whisper` bahasa `id`, `word_timestamps=True`, `initial_prompt` gumaman alami), `filler_detector`, dan rubrik deterministik per `question_id` (`intro`, `behavioral` STAR, `technical` non-STAR) + pengaturan `Ollama qwen2.5` lokal & gate UU PDP (`allow_cloud_api: false`).
- [x] **Ekstraksi Jeda Timestamp & STT (`src/extractors/audio_opensmile.py`, `src/extractors/stt_whisper.py`):**
  - Menambahkan `extract_long_pauses` untuk mengeluarkan jeda diam `>= 1,5s` bertimestamp, serta `IndonesianWhisperTranscriber` + `normalize_whisper_segments` (menghitung `speech_rate_wpm` & `articulation_wpm`).
- [x] **Acoustic-First Filler Detector (`src/extractors/filler_detector.py`):**
  - Menangkap segmen bicara aktif `Silero VAD` yang tak muncul pada transkrip STT + pemeriksaan kestabilan pitch (*autocorrelation*), vokal datar berkepanjangan pada token pendek, pengulangan kata umum seperti `"itu... itu..."` (tanpa false-positive `"itu"` tunggal), penggabungan event tumpang tindih (`acoustic_and_stt`), dan metrik event-level `evaluate_filler_events` (`Precision`/`Recall`/`F1`).
- [x] **Evaluator Rubrik & Konten Privasi-First (`src/content/rubric_evaluator.py`) + Golden Eval (`src/content/golden_eval.py`):**
  - Resolusi rubrik per `question_id`/`question_type`, jalur utama `Ollama` lokal (`temperature=0`), mekanisme `cloud_opt_in` dengan anonimisasi PII & peringatan UU PDP, validasi skema JSON ketat, *caching* SHA-256 lokal (`.cache/` di `.gitignore`), serta fallback deterministik jika LLM tidak aktif.
  - Menyediakan `05_eval_sprint3_content_id.ipynb` dan unit test [`tests/test_sprint3_content.py`](tests/test_sprint3_content.py).
- [ ] **Verifikasi Colab Sprint 3:** Push perubahan ke `ml-tyan`, jalankan `!python -m pytest -v` di Colab, serta siapkan klip nyata wawancara Bahasa Indonesia pada `MyDrive/Cakap_ML/data/golden_id/golden_manifest.json` untuk mengukur *Precision/Recall* nyata.

---

## SPRINT 4 — Rencana Integrasi Akhir *(Placeholder)*

- **Sprint 4 (Integrasi):** `infer_single.py`, `feedback_merger.py` (Lapis 1 Direct Indicators sebagai sumber utama feedback bertimestamp, Lapis 2 skor ringkasan kasar, Lapis 3 insight sekunder), dan `session_analyzer.py`.
