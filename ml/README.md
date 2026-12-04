# Cakap ML Pipeline — AI Interview Coach (Sprint 1: CREMA-D Multimodal Emotion)

Platform latihan wawancara kerja berbahasa Indonesia berbasis video (**Cakap**), dirancang dengan arsitektur **Opsi A (Modular Dual-Model + Direct Behavioral Measurements)**:
1. **Direct Behavioral Measurements (Sumber Utama Feedback & Timestamp — Sprint 2–4):** Pengukuran langsung jeda macet (`Silero VAD`), filler words, kontak mata terkalibrasi layar vs kamera, dan *head jitter*.
2. **Model Suite 1 (`CREMA-D` — Sprint 1 / Target Mata Kuliah ML):** Classical ML deteksi emosi multimodal (Wajah + Suara) dengan *Held-Out Actor Test Set*, *5-Fold GroupKFold* tuning, `CalibratedClassifierCV`, serta eksperimen *Visual-Only vs Audio-Only vs Early Fusion vs Late Fusion*. *(Di produk akhir, hasil emosi hanya menjadi insight sekunder yang dipetakan ke indikator ekspresivitas/rileks vs tegang).*
3. **Model Suite 2 (`RecruitView` — Sprint 2):** Classical ML skor performa wawancara sebagai ringkasan kasar (*benchmark wajib terhadap `DummyRegressor` & `Ridge` 5 fitur*).
4. **Modul Konten Bahasa Indonesia (Sprint 3–4):** `faster-whisper` (`initial_prompt` filler) + Acoustic-First Filler Detector + Rubrik per `question_id` & Free LLM (dengan jalur privat lokal `Ollama`).

> Dokumen desain & proposal internal (`ML_PIPELINE_DESIGN.md`, `PROPOSAL_PROYEK_ML.md`, `Latar_Belakang.txt`, `LOCAL_PROGRESS.md`) bersifat lokal dan dikecualikan dari repo GitHub lewat `.gitignore`.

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

### Hasil Terbaru Sprint 1 (`CREMA-D`, Skenario `all` & Ablasi)
- **Ekstraksi Batch (`01_extract_cremad_drive.ipynb`):** `7.442 / 7.442` klip sukses (`0` error), rata-rata `face_detected_ratio = 0.9998`, median `active_speech_sec = 1.468s` (`7.441` klip lolos filter kualitas training).
- **Model Terpilih per Jalur (`Dev CV 5-Fold GroupKFold`):**
  - `Visual-Only` (`202` fitur, & *visual fallback*): **`LogisticRegression` (`C=0.2`)** — Held-Out **`65,94%`** (`F1: 0,6615`).
  - `Audio-Only` (`88` fitur): **`XGBoost`** (`300` trees) — Held-Out **`53,90%`** (`F1: 0,5389`).
  - `Early Fusion` (`290` fitur): **`LightGBM`** (`300` trees) — Held-Out **`71,79%`** (`F1: 0,7205`), dan tertinggi pada `high_rater_agreement` (**`73,53%`**).
  - `Late Fusion Stacking` (**Juara *In-Domain* Skenario `all`**): Meta-model **`LogisticRegression`** menggabungkan `visual_model` + `audio_model` $\rightarrow$ Held-Out **`72,68%`** (`F1: 0,7296`), serta **`72,03%`** pada `drop_hi` (seluruh hasil melampaui benchmark penilai manusia `~63,6%`).
  - `Late Fusion Weighted` (**Default Inferensi Produksi Lintas Domain**): Pembobotan CV **`0,58 × P_visual + 0,42 × P_audio`** $\rightarrow$ Held-Out **`71,22%`** (`F1: 0,7152`; `73,42%` pada `high_rater_agreement`). Dipilih sebagai *default* inferensi di `configs/extractors.yaml` & `cremad_pipeline.py` pasca-audit *domain shift*.
- **Artefak Lokal (`models/cremad_emotion/`):** Ketujuh file skenario `all` sudah tersimpan di lokal (`feature_schema.json`, `metrics_summary.json`, serta 5 `.joblib` yang diabaikan `.gitignore`).

### Audit *Domain Shift* Model 1 pada Video Wawancara Nyata (`RecruitView`, `n = 200` Klip)
- Ketika Model 1 diuji *out-of-domain* pada `200` klip sampel `RecruitView` (`evaluate_domain_shift`, klip penuh `median active_speech_sec = 21,548s`, `tau = 0,45`):
  - `Audio-Only` (`XGBoost`) memprediksi **`83,0%` `ANG`** + `11,5%` `DIS` (`0,5% NEU`); `Visual-Only` (`LogReg`) memprediksi mentah **`67,5%` `DIS`** + `26,5%` `SAD` (`1,5% NEU` mentah; `33,5%` terkalibrasi).
  - **`late_fusion_stacking`** (*juara in-domain* `72,68%`): menguatkan ketidaksepakatan visual (`DIS`) & audio (`ANG`) hingga melabeli **`91,0%` klip wawancara sebagai emosi negatif** (`DIS 58,5%`, `ANG 30,5%`, `NEU 9,0%`, `shift_rate = 0,09`). **`early_fusion`** (`LightGBM`) masih menghasilkan **`84,0%` negatif** (`ANG 46,0%`, `DIS 34,5%`, `NEU 15,0%`).
  - **`late_fusion_weighted`** (`0,58 Vis + 0,42 Aud`): ketidaksepakatan modalitas teredam ke bawah `tau = 0,45` sehingga **`79,5%` klip diselamatkan sebagai `NEU` (*Tenang / Fokus*)** (`ANG 10,5%`, `DIS 9,5%`, `SAD 0,5%`; `shift_rate = 0,795`). Karena itu, `default_fusion_mode` resmi diubah menjadi **`late_fusion_weighted`** (korban akurasi studio hanya `-1,46%`, menekan negatif palsu wawancara dari **`91,0%` $\rightarrow$ `20,5%`**; uji per *window* `4,0s` dijadwalkan pada *Golden Set* Sprint 4).

### Hasil Terbaru Sprint 2 (`AI4A-lab/RecruitView` — Training Model 2 Selesai)
- **Ekstraksi Batch (`03_extract_recruitview_drive.ipynb`):** `2.011 / 2.011` klip sukses (`0` error), rata-rata `face_detected_ratio = 0.9976`, `audio_valid = 2.011/2.011`, median `active_speech_sec = 21.548s` (`372` kolom), plus sampel `recruitview_sample_features.parquet`.
- **Hasil Held-Out Test (`04_train_eval_recruitview.ipynb`, *unseen* `user_no`, `prefer_simple_ridge5 = False` di semua target):**
  - `Overall Performance`: **`RandomForest`** — Spearman $\rho$ **`0,517`** (`Concordance 68,13%` vs `Ridge 5 Fitur` `0,373` / `62,73%`).
  - `Facial Expression`: **`RandomForest`** — Spearman $\rho$ **`0,515`** (`Concordance 68,04%` vs `Ridge 5 Fitur` `0,398` / `63,62%`).
  - `Speaking Skills`: **`RandomForest`** — Spearman $\rho$ **`0,508`** (`Concordance 67,60%` vs `Ridge 5 Fitur` `0,341` / `61,69%`).
  - `Confidence Score`: **`XGBoost`** *(via Dev CV; RF test `0,502`)* — Spearman $\rho$ **`0,458`** (`Concordance 65,93%` vs `Ridge 5 Fitur` `0,323` / `60,90%`).
- **`Grouped TreeSHAP` (`04_train_eval_recruitview.ipynb` Sel 4, `method: treeshap`):** `Speaking Skills` dipimpin `vocal_cadence_pauses` (`24,9%`), `Confidence Score` oleh `facial_expressiveness` + `gaze_eye_contact` (`30,3%` + `17,8%` = `48,1%`), `Facial Expression` oleh `facial_expressiveness` (`24,4%`), dan `Overall Performance` oleh `vocal_pitch_energy` (`26,8%`) + `vocal_cadence_pauses` (`22,8%`). Tingginya `active_speech_ratio` & `egemaps_equivalentSoundLevel_dBp` lintas target menjadi pengingat bahwa SHAP Model 2 bersifat observasional (*summary context*), sementara umpan balik kausal ber-timestamp tetap berada di **Lapis 1**.
- **Demo Persentil & Ekspor *Bundle* (`Sel 5`, `15 MB`):** Pengujian 3 sampel memetakan skor mentah (`-0,94` s.d. `+0,30`) ke persentil `0–100` (`clip_id=1`: `14,2–27,8`; `clip_id=2`: `31,1–40,5`; `clip_id=3`: `57,2–61,7`), dan seluruh 6 file artefak (`feature_schema.json` `242K`, `metrics_summary.json` `26K`, plus 4 `.joblib` `325K`–`5,6M`) telah diekspor di Colab & Drive (*tinggal disalin ke lokal `models/recruitview_evaluator/` + verifikasi `pytest` Colab*).

---

## Cara Push Pembaruan ke GitHub (Branch `ml-tyan`)

Jalankan di terminal PowerShell pada root repo `C:\Projecto\Cakap`:

```powershell
cd C:\Projecto\Cakap
git status
git add ml/
git commit -m "docs(ml): record Sprint 2 RecruitView training results and update pipeline docs"
git push origin ml-tyan
```

---

## Cara Menjalankan Sprint 1 di Google Colab

1. Siapkan dataset **`CREMA-D`** lengkap (`VideoFlash/`, `AudioWAV/`, serta opsional `processedResults/summaryTable.csv` & `tabulatedVotes.csv`) di Google Drive pada path:
   `/MyDrive/Cakap_ML/data/raw/crema_d/`
2. Buka **`ml/notebooks_colab/01_extract_cremad_drive.ipynb`** di Google Colab (sudah dikonfigurasi untuk clone `https://github.com/navsters04/Cakap.git` branch `ml-tyan` lalu masuk ke `/content/Cakap/ml`), dan jalankan semua sel untuk menghasilkan:
   `/MyDrive/Cakap_ML/data/processed/cremad_features.parquet`
3. Buka **`ml/notebooks_colab/02_train_eval_cremad.ipynb`** di Colab untuk menjalankan eksperimen Exp 1A–1D dengan held-out actor split, kalibrasi probabilitas, grafik evaluasi vs *human benchmark* (Cao et al., 2014), dan ekspor artefak ke `ml/models/cremad_emotion/`.
4. Untuk memverifikasi unit test di Google Colab (dari dalam folder `/content/Cakap/ml`):
   ```bash
   !pytest -v
   ```
