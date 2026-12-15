# Cakap ML Pipeline — AI Interview Coach (Sprint 1: CREMA-D Multimodal Emotion)

Platform latihan wawancara kerja berbahasa Indonesia berbasis video (**Cakap**), dirancang dengan arsitektur **Opsi A (Modular Dual-Model + Direct Behavioral Measurements)**:
1. **Direct Behavioral Measurements (Sumber Utama Feedback & Timestamp — Sprint 2–4):** Pengukuran langsung jeda macet (`Silero VAD`), filler words, kontak mata terkalibrasi layar vs kamera, dan *head jitter*.
2. **Model Suite 1 (`CREMA-D` — Sprint 1 / Target Mata Kuliah ML):** Classical ML deteksi emosi multimodal (Wajah + Suara) dengan *Held-Out Actor Test Set*, *5-Fold GroupKFold* tuning, `CalibratedClassifierCV`, serta eksperimen *Visual-Only vs Audio-Only vs Early Fusion vs Late Fusion*. *(Di produk akhir, hasil emosi hanya menjadi insight sekunder yang dipetakan ke indikator ekspresivitas/rileks vs tegang).*
3. **Model Suite 2 (`RecruitView` — Sprint 2):** Classical ML skor performa wawancara sebagai ringkasan kasar (*benchmark wajib terhadap `DummyRegressor` & `Ridge` 5 fitur*).
4. **Modul Konten Bahasa Indonesia (Sprint 3–4):** `faster-whisper` (`initial_prompt` filler) + Acoustic-First Filler Detector + Rubrik per `question_id` & Free LLM (dengan jalur privat lokal `Ollama`).

> Dokumen desain, proposal, dan progres (`ML_PIPELINE_DESIGN.md`, `PROPOSAL_PROYEK_ML.md`, `Latar_Belakang.txt`, `LOCAL_PROGRESS.md`, `RINGKASAN_PIPELINE.md`) ikut tersimpan di repo GitHub.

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

### Hasil Sprint 1 (`CREMA-D`, Skenario `all` & Ablasi — `1.230` Klip / `15` Aktor *Unseen*)
- **Ekstraksi Batch (`01_extract_cremad_drive.ipynb`):** `7.442 / 7.442` klip sukses (`0` error), rata-rata `face_detected_ratio = 0.9998`, median `active_speech_sec = 1.468s` (`7.441` klip lolos filter kualitas training).
- **Hasil *Held-Out Test* (`Dev CV 5-Fold GroupKFold`):**
  - `Visual-Only` (`202` fitur, & *visual fallback*): **`LogisticRegression` (`C=0.2`)** — **`65,94%`** (`Macro-F1: 0,6615`).
  - `Audio-Only` (`88` fitur): **`XGBoost`** (`300` trees) — **`53,90%`** (`Macro-F1: 0,5389`).
  - `Early Fusion` (`290` fitur): **`LightGBM`** (`300` trees) — **`71,79%`** (`Macro-F1: 0,7205`), dan `73,53%` pada subset `high_rater_agreement` *(subset lebih mudah karena `agreement >= 0,5` disaring sebelum split)*.
  - `Late Fusion Weighted` (**Default Inferensi Produksi Lintas Domain**): Pembobotan CV **`0,58 × P_visual + 0,42 × P_audio`** $\rightarrow$ **`71,22%`** (`Macro-F1: 0,7152`; `71,08%` pada `drop_hi`).
  - `Late Fusion Stacking` (meta **`LogisticRegression`**): **`72,68%`** (`894/1.230`, `Macro-F1: 0,7296`), serta `72,03%` pada `drop_hi`.
  - **Catatan Kritis:** Selisih antar tiga model *fusion* (`11–18` klip pada `15` aktor) berada dalam *sampling noise* sehingga setara secara statistik; angka `~71–73%` sebanding dengan referensi *crowd-sourced* `CREMA-D` (`~63,6%`, Cao et al., 2014) tanpa mengklaim melampaui manusia secara umum maupun menyamai SOTA *deep learning* modern (`80%+`), dan bootstrap CI per aktor / breakdown gender belum ditambahkan.
- **Artefak Lokal (`models/cremad_emotion/`):** Ketujuh file skenario `all` sudah tersimpan di lokal (`feature_schema.json`, `metrics_summary.json`, serta 5 `.joblib` yang diabaikan `.gitignore`).

### Audit Perilaku Lintas Domain (`RecruitView`, `n = 200` Klip Tanpa Label Emosi)
- Ketika Model 1 diuji *out-of-domain* pada `200` klip sampel `RecruitView` (`evaluate_domain_shift`, klip penuh `median active_speech_sec = 21,548s`, `tau = 0,45`):
  - `Audio-Only` (`XGBoost`) memprediksi **`83,0%` `ANG`** + `11,5%` `DIS` (`0,5% NEU`); `Visual-Only` (`LogReg`) memprediksi mentah **`67,5%` `DIS`** + `26,5%` `SAD` (`1,5% NEU` mentah; `33,5%` terkalibrasi).
  - **`late_fusion_stacking`** memprediksi **`91,0%` klip sebagai emosi negatif** (`DIS 58,5%`, `ANG 30,5%`, `NEU 9,0%`, `shift_rate = 0,09`); **`early_fusion`** menghasilkan **`84,0%` negatif** (`NEU 15,0%`).
  - **`late_fusion_weighted`** (`0,58 Vis + 0,42 Aud`): perataan bobot menurunkan puncak kelas negatif ke bawah `tau = 0,45`, menggeser **`79,5%` klip ke `NEU`** (`ANG 10,5%`, `DIS 9,5%`, `SAD 0,5%`; `shift_rate = 0,795`). Karena `RecruitView` tidak memiliki label ground-truth emosi, pemilihan `default_fusion_mode: "late_fusion_weighted"` bersifat **mitigasi risiko konservatif *post-hoc*** (dengan risiko *collapse* ke `NEU` dan kebutuhan validasi pada klip Indonesia berlabel di Sprint 3–4).

### Hasil Sprint 2 (`AI4A-lab/RecruitView` — Training Model 2 Selesai)
- **Ekstraksi Batch (`03_extract_recruitview_drive.ipynb`):** `2.011 / 2.011` klip sukses (`0` error), rata-rata `face_detected_ratio = 0.9976`, `audio_valid = 2.011/2.011`, median `active_speech_sec = 21.548s` (`372` kolom), plus sampel `recruitview_sample_features.parquet`.
- **Hasil Held-Out Test (`GroupShuffleSplit` internal `18% user_no`, `~362` klip pada `4` target; *bukan* split resmi `1.404/290/317` & `12` target):**
  - `Overall Performance`: **`RandomForest`** — Spearman $\rho$ **`0,517`** (`Concordance 68,13%` vs baseline minimal `Ridge 5 Fitur` `0,373` / `62,73%`).
  - `Facial Expression`: **`RandomForest`** — Spearman $\rho$ **`0,515`** (`Concordance 68,04%` vs `Ridge 5 Fitur` `0,398` / `63,62%`).
  - `Speaking Skills`: **`RandomForest`** — Spearman $\rho$ **`0,508`** (`Concordance 67,60%` vs `Ridge 5 Fitur` `0,341` / `61,69%`).
  - `Confidence Score`: **`XGBoost`** *(via Dev CV; RF test `0,502` dalam noise sampel)* — Spearman $\rho$ **`0,458`** (`Concordance 65,93%` vs `Ridge 5 Fitur` `0,323` / `60,90%`).
  - **Keterbatasan:** Concordance `~66–68%` berarti **~1 dari 3 pasangan salah urut** (hanya untuk kategori/persentil indikatif), baseline kuat berbasis *text transcript* (`Whisper`) / *embedding pre-trained* belum dibandingkan, dan data berlabel dari wawancara bahasa Inggris.
- **`Grouped TreeSHAP` (`04_train_eval_recruitview.ipynb` Sel 4, `method: treeshap`):** `Speaking Skills` dipimpin `vocal_cadence_pauses` (`24,9%`), `Confidence Score` oleh `facial_expressiveness` + `gaze_eye_contact` (`30,3%` + `17,8%` = `48,1%`), `Facial Expression` oleh `facial_expressiveness` (`24,4%`), dan `Overall Performance` oleh `vocal_pitch_energy` (`26,8%`) + `vocal_cadence_pauses` (`22,8%`). Tingginya `active_speech_ratio` & `egemaps_equivalentSoundLevel_dBp` lintas target menjadi pengingat bahwa SHAP Model 2 bersifat observasional (*summary context*), sementara umpan balik kausal ber-timestamp tetap berada di **Lapis 1**.
- **Demo Persentil, Ekspor *Bundle*, & Artefak:** Pengujian 3 sampel memetakan skor mentah (`-0,94` s.d. `+0,30`) ke persentil `0–100` (`clip_id=1`: `14,2–27,8`; `clip_id=2`: `31,1–40,5`; `clip_id=3`: `57,2–61,7`), ke-6 file *bundle* Model 2 (`15 MB`) kini tersimpan di Drive & lokal (`models/recruitview_evaluator/`), dan `15 passed in 8.71s` (`pytest` Colab).

### Modul Sprint 3 (`STT` Bahasa Indonesia, *Acoustic-First Filler*, & Rubrik `Ollama Qwen2.5` — Siap Uji Colab)
- **STT & Jeda (`src/extractors/stt_whisper.py`, `audio_opensmile.py`):** Pembungkus `faster-whisper` berbahasa Indonesia (`word_timestamps=True`, `initial_prompt` gumaman alami, `WPM`), ditambah `extract_long_pauses` bertimestamp (`>= 1,5s`).
- **Acoustic-First Filler Detector (`src/extractors/filler_detector.py`):** Mendeteksi segmen suara aktif `Silero VAD` tanpa kata di transkrip + kestabilan pitch (*normalized autocorrelation*) + pengulangan beruntun (mis. `"itu... itu..."`, tanpa menandai `"itu"` tunggal), serta metrik event-level `Precision/Recall/F1`.
- **Rubrik & Evaluator Privasi-First (`configs/rubrics.yaml`, `src/content/rubric_evaluator.py`):** Mendukung tipe soal `intro`, `behavioral` (**STAR**), dan `technical` (**non-STAR**), jalur privat lokal `Ollama Qwen2.5` (`temperature=0`), gerbang UU PDP (`allow_cloud_api=false` default + anonimisasi PII bila *opt-in*), validasi JSON ketat, *cache* SHA-256, & *fallback* aturan deterministik.
- **Evaluasi Golden Set Indonesia (`src/content/golden_eval.py`, `notebooks_colab/05_eval_sprint3_content_id.ipynb`, `tests/test_sprint3_content.py`):** Menunggu push ke `ml-tyan` dan eksekusi `!python -m pytest -v` di Colab.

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

---

## Eksperimen Lanjutan: Training Langsung 3 Kelas (Notebook 06)

Pipeline, fitur, split aktor, dan hyperparameter grid sama dengan Notebook 02. **Hanya target yang berubah**, dari 6 emosi menjadi 3 kelompok. Skema `arousal_3` ada di `configs/training_cremad.yaml` dan diaktifkan lewat `grouping.active` (default `null` berarti 6 kelas, perilaku lama tidak berubah):

| Kelompok | Emosi | Makna produk |
| :--- | :--- | :--- |
| `EXPRESSIVE` | `HAP` | Ekspresif |
| `CALM_FLAT` | `NEU`, `SAD`, `DIS` | Tenang/datar (energi rendah) |
| `TENSE` | `ANG`, `FEA` | Tegang |

- **`ml/notebooks_colab/06_train_eval_cremad_3class.ipynb`** melatih model 3 kelompok langsung, lalu membandingkannya dengan model 6 kelas dari Notebook 02 (probabilitas dijumlahkan per kelompok) pada 15 aktor held-out yang sama. Kesamaan aktor dicek otomatis lewat `expected_heldout_actor_ids`. Prasyarat: Notebook 02 skenario `all` sudah tersimpan di Drive.
- Metrik utama: *balanced accuracy* `exp_1d_late_fusion_weighted` dengan CI95 bootstrap per aktor, dibandingkan tebakan konstan `1/3`. Akurasi dibandingkan dengan baseline kelas terbesar (`~49%`).
- Artefak ke `ml/models/cremad_emotion_3class/` (file `.joblib` diabaikan `.gitignore`).
- Fungsi inferensi `predict_emotion_*` belum disesuaikan untuk kelas kelompok (logika netral `tau` mencari kelas `NEU`).
- Unit test: `tests/test_cremad_grouping.py`.

## Eksperimen Audio: eGeMAPSv02 vs WavLM (Notebook 07)

Cara menaikkan modalitas audio (paling lemah: `53,90%` held-out) dengan mengganti fitur handcrafted `eGeMAPSv02` memakai **embedding WavLM** (encoder dibekukan, classifier tetap *Classical ML*):

- **Ekstraktor:** `src/extractors/audio_wavlm.py` (`WavLMEmbeddingExtractor`, `extract_wavlm_embeddings_for_manifest`).
- **Config:** bagian `wavlm` di `configs/extractors.yaml` (default `enabled: false` → perilaku lama tidak berubah).
- **Perbandingan:** `src/training/cremad_audio_compare.py` menjalankan tiga variasi (`egemaps`, `wavlm`, `hybrid`) dengan split aktor & kalibrasi identik.
- **Notebook:** `ml/notebooks_colab/07_audio_wavlm_compare.ipynb`.
- Fitur `wavlm_*` otomatis masuk ke blok audio di `split_feature_columns`; **hybrid** = eGeMAPS + WavLM.
- Default `layers: [12]`, `pooling: ["mean","std"]` → `1536` dimensi; naikkan `layers` (mis. `[6, 9, 12]`) untuk embedding lebih kaya.
- `normalize_rms: false` untuk SSL (loudness absolut adalah isyarat *arousal*). Pastikan encoder **tidak** pernah dilatih pada `CREMA-D` (cegah *leakage*).
- Unit test: `tests/test_wavlm_extractor.py`.
