# Cakap ML Pipeline — AI Interview Coach (Sprint 1: CREMA-D Multimodal Emotion)

Platform latihan wawancara kerja berbahasa Indonesia berbasis video (**Cakap**), dirancang dengan arsitektur **Opsi A (Modular Dual-Model + Direct Behavioral Measurements)**:
1. **Direct Behavioral Measurements (Sumber Utama Feedback & Timestamp — Sprint 2–4):** Pengukuran langsung jeda macet (`Silero VAD`), filler words, kontak mata terkalibrasi layar vs kamera, dan *head jitter*.
2. **Model Suite 1 (`CREMA-D` — Sprint 1 / Target Mata Kuliah ML):** Classical ML deteksi emosi multimodal (Wajah + Suara) dengan *Held-Out Actor Test Set*, *5-Fold GroupKFold* tuning, `CalibratedClassifierCV`, serta eksperimen *Visual-Only vs Audio-Only vs Early Fusion vs Late Fusion*. *(Di produk akhir, hasil emosi hanya menjadi insight sekunder yang dipetakan ke indikator ekspresivitas/rileks vs tegang).*
3. **Model Suite 2 (`RecruitView` — Sprint 2):** Classical ML skor performa wawancara sebagai ringkasan kasar (*benchmark wajib terhadap `DummyRegressor` & `Ridge` 5 fitur*).
4. **Modul Konten Bahasa Indonesia (Sprint 3–4):** `faster-whisper` (`initial_prompt` filler) + Acoustic-First Filler Detector + Rubrik per `question_id` & Free LLM (dengan jalur privat lokal `Ollama`).

Dokumen desain lengkap tersedia di [ML_PIPELINE_DESIGN.md](ML_PIPELINE_DESIGN.md).

---

## Cakupan Sprint 1 (Milestone 1)

- **Ekstraktor Visual (`src/extractors/visual_mediapipe.py`):** MediaPipe Face Landmarker (`478` landmarks, `52` ARKit blendshapes dengan *symmetric left/right merging*, dan gerak kepala relatif — **tanpa sudut pose absolut** untuk mencegah skew posisi kamera).
- **Ekstraktor Audio (`src/extractors/audio_opensmile.py`):** `Silero VAD` + normalisasi RMS waveform yang identik di training dan inference + **`openSMILE eGeMAPSv02` (88 fitur)** yang dihitung **hanya pada segmen bicara aktif (*VAD-masked*)**.
- **Sliding Window & Smoothing (`src/extractors/feature_aggregator.py`):** Window `4.0s` (step `1.5s`), syarat bicara aktif minimal `>= 1.5s` (`>= 40%`), fallback ke **Visual-Only** pada segmen hening, dan temporal smoothing `3` window.
- **Pipeline Training `CREMA-D` (`src/training/cremad_pipeline.py`):**
  - Parsing filename `<ActorID>_<Statement>_<Emotion>_<Intensity>` + `summaryTable.csv` & `tabulatedVotes.csv` (case-insensitive).
  - Ekstraksi batch dengan **checkpoint & resume otomatis ke Google Drive**.
  - **Lockbox Held-Out Test Set (`~16%` aktor)** terpisah sejak awal + **5-Fold `GroupKFold(groups=actor_id)`** + hyperparameter tuning ringan + **`CalibratedClassifierCV` (`sigmoid`)**.
  - Perbandingan 4 eksperimen: **Exp 1A (Visual-Only)**, **Exp 1B (Audio-Only)**, **Exp 1C (Early Fusion)**, **Exp 1D (Late Fusion)** + ablation `all` vs `drop_hi` vs `high_rater_agreement`.
- **Colab Notebooks (`notebooks_colab/`) & Tests (`tests/test_cremad_pipeline.py`).**

---

## Cara Push Sprint 1 ke GitHub (Branch `machine-learning`)

> Catatan: Nama branch di Git tidak boleh memakai spasi, jadi gunakan **`machine-learning`** (atau `machine_learning`).

Jalankan di terminal PowerShell di folder `C:\Projecto\Cakap_Final`:

**Opsi 1 — Jika repo GitHub sudah ada (sudah punya `main`, misalnya dari tim/backend):**
```powershell
git init
git remote add origin https://github.com/<USERNAME>/<REPO_NAME>.git
git fetch origin
git checkout -b machine-learning
git add .
git commit -m "feat(sprint-1): CREMA-D pipeline with held-out actor split, calibration, and skew fixes"
git push -u origin machine-learning
```

**Opsi 2 — Jika repo GitHub masih kosong (baru dibuat):**
```powershell
git init
git checkout -b machine-learning
git add .
git commit -m "feat(sprint-1): CREMA-D pipeline with held-out actor split, calibration, and skew fixes"
git remote add origin https://github.com/<USERNAME>/<REPO_NAME>.git
git push -u origin machine-learning
```

---

## Cara Menjalankan Sprint 1 di Google Colab

1. Siapkan dataset **`CREMA-D`** lengkap (`VideoFlash/`, `AudioWAV/`, serta opsional `processedResults/summaryTable.csv` & `tabulatedVotes.csv`) di Google Drive pada path:
   `/MyDrive/Cakap_ML/data/raw/crema_d/`
2. Buka **`notebooks_colab/01_extract_cremad_drive.ipynb`** di Google Colab, isi `GITHUB_REPO_URL`, lalu jalankan semua sel untuk menghasilkan:
   `/MyDrive/Cakap_ML/data/processed/cremad_features.parquet`
3. Buka **`notebooks_colab/02_train_eval_cremad.ipynb`** di Colab untuk menjalankan eksperimen Exp 1A–1D dengan held-out actor split, kalibrasi probabilitas, grafik evaluasi vs *human benchmark* (Cao et al., 2014), dan ekspor artefak ke `models/cremad_emotion/`.
4. Untuk memverifikasi unit test di Google Colab:
   ```bash
   !pytest -v
   ```
