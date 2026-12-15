# PROPOSAL PROYEK MACHINE LEARNING
## Cakap: Platform Pelatih Wawancara Kerja (*AI Interview Coach*) Berbahasa Indonesia Berbasis Analisis Multimodal Video, Audio, dan Teks

**Dokumen Terkait:** [Latar_Belakang.txt](Latar_Belakang.txt) · [ML_PIPELINE_DESIGN.md](ML_PIPELINE_DESIGN.md) · [README.md](README.md)

---

## BAB I. PENDAHULUAN

### 1.1 Latar Belakang
Persiapan menghadapi wawancara kerja merupakan tahapan krusial bagi pencari kerja, namun akses terhadap sarana latihan yang terukur dan objektif masih terbatas. Berdasarkan rumusan kebutuhan pada [Latar_Belakang.txt](Latar_Belakang.txt), terdapat tiga permasalahan utama yang dihadapi kandidat di Indonesia:

1. **Minimnya Sarana Latihan yang Terjangkau dan Terukur:** Berlatih bersama *career coach* manusia memerlukan biaya tinggi dan waktu terbatas, sedangkan berlatih mandiri di depan cermin tidak menghasilkan evaluasi kuantitatif yang objektif mengenai cara kandidat menjawab.
2. **Kurangnya Kesadaran Kandidat terhadap Kebiasaan Buruk Saat Menjawab:** Banyak pelamar kerja tidak menyadari kelemahan penyampaian maupun struktur jawabannya, antara lain:
   - Cerita berbelit-belit tanpa menyebutkan hasil (*result*) atau pencapaian nyata;
   - Penggunaan kata gumaman/pengisi (*filler words* seperti *"eh"*, *"em"*, *"anu"*) yang berlebihan;
   - Jeda diam canggung (*awkward pause*) yang terlalu lama di tengah kalimat;
   - Pandangan mata yang sering terlepas dari lawan bicara/kamera (misalnya terlalu sering menunduk membaca catatan).
3. **Ketiadaan Evaluasi Khusus Konteks Bahasa Indonesia:** Sebagian besar perangkat latihan wawancara berbasis AI yang tersedia saat ini dirancang untuk bahasa Inggris serta norma komunikasi global, sehingga belum memadai untuk gaya tutur dan disfluensi alami Bahasa Indonesia.

Untuk menjawab permasalahan tersebut, proyek **Cakap** dikembangkan sebagai **teman latihan mandiri berbasis video** (*AI Interview Coach*) dengan tiga prinsip batasan (*Scope & Non-Goals*):
- **Hanya untuk Latihan Mandiri (Bukan Alat Seleksi HRD):** Sistem dirancang untuk melatih kandidat, bukan untuk memutuskan kelulusan pelamar kerja di perusahaan.
- **Menilai Cara Menyampaikan dan Struktur Komunikasi:** Sistem mengevaluasi alur jawaban, penyampaian vokal, dan bahasa tubuh, bukan memvalidasi kebenaran riwayat hidup pengguna.
- **Perlindungan Data Biometrik (UU PDP):** Karena melibatkan rekaman wajah dan suara yang tergolong **Data Pribadi yang Bersifat Spesifik** pada **Pasal 4 ayat (2) huruf b Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP)**, video mentah pengguna diproses secara lokal/*ephemeral* dan tidak diunggah ke pihak ketiga secara sewenang-wenang.

---

### 1.2 Rumusan Masalah
1. Bagaimana merancang *pipeline* analisis video, audio, dan teks berbahasa Indonesia yang memberikan umpan balik konkret bertimestamp (*actionable feedback*) serta memisahkan pengukuran perilaku langsung (*direct measurements*) dari skor model ML agar umpan balik tetap jujur?
2. Bagaimana melatih model *Classical Machine Learning* multimodal (pengenalan ekspresi/emosi dan evaluasi ringkasan wawancara) tanpa kebocoran data pembicara (*speaker leakage*) dan bebas *training–serving skew* antara data studio pelatihan dengan rekaman *webcam* pengguna?
3. Bagaimana mengukur perilaku kontak mata pengguna tanpa salah mengira aktivitas membaca teks pertanyaan di layar laptop sebagai kecurangan?

---

### 1.3 Tujuan Proyek
1. **Menyediakan Simulasi Wawancara Multi-Pertanyaan yang Realistis:** Mendukung beberapa tipe pertanyaan wawancara terstruktur (*perkenalan diri/`intro`*, *pengalaman kerja/`behavioral`* dengan kerangka STAR, serta *pertanyaan teknis/`technical`*).
2. **Mengevaluasi Tiga Pilar Komunikasi Secara Objektif (*Measurement-First*):**
   - **Konten & Struktur:** Relevansi jawaban terhadap soal dan kelengkapan komponen argumen sesuai rubrik tipe soal.
   - **Vokal & *Delivery*:** Kecepatan bicara (*Words Per Minute* / WPM), frekuensi jeda macet (`> 1,5` detik), kata pengisi (*filler*), dan variasi intonasi suara.
   - **Visual & Bahasa Tubuh:** Kontak mata yang telah dikalibrasi terhadap posisi lensa kamera vs tengah layar soal, serta kestabilan gerak kepala (*head jitter*).
3. **Menghasilkan *Actionable Feedback* Bertimestamp & Pola Lintas Soal:** Menunjukkan waktu kejadian spesifik (misal detik terjadinya jeda macet, lonjakan *filler*, atau pandangan lepas dari area layar) serta mendeteksi pola masalah berulang dari gabungan 4–6 jawaban dalam satu sesi.
4. **Membangun Pipeline Classical ML yang Valid Secara Akademis & Terukur:** Melatih model klasifikasi emosi multimodal (`CREMA-D`) dan regresor ringkasan wawancara (`AI4A-lab/RecruitView`) dengan pembagian *group-independent*, kalibrasi probabilitas, dan pengujian ketat terhadap *baseline* sederhana.

---

## BAB II. DASAR TEORI

### 2.1 Pembelajaran Mesin Multimodal (*Early Fusion* vs *Late Fusion*)
Komunikasi manusia selama wawancara kerja melibatkan sinyal simultan lintas modalitas: ekspresi wajah dan postur (*visual*), prosodi suara (*audio*), serta isi tuturan (*teks*). Pembelajaran mesin multimodal menggabungkan berbagai sinyal tersebut sehingga lebih tangguh terhadap keterbatasan masing-masing modalitas tunggal (Baltrušaitis et al., 2019). Dua strategi penggabungan utama yang diuji pada proyek ini adalah:
- ***Early Fusion* (Penggabungan Tingkat Fitur):** Menggabungkan vektor fitur visual dan akustik menjadi satu representasi gabungan sebelum dimasukkan ke satu model klasifikasi atau regresi.
- ***Late Fusion* (Penggabungan Tingkat Keputusan):** Melatih model terpisah per modalitas untuk menghasilkan probabilitas masing-masing, lalu menggabungkannya melalui pembobotan (*weighted blending*) atau *meta-classifier* (*stacking*).

### 2.2 Deteksi Geometri Wajah, *Blendshapes*, & Kalibrasi Arah Tatapan (`MediaPipe`)
Kerangka kerja **MediaPipe** (Lugaresi et al., 2019) dan model estimasi permukaan wajah 3D *real-time* dari video monokuler (Kartynnik et al., 2019) digunakan dalam modul **`MediaPipe Face Landmarker`** untuk mengekstrak:
- **478 titik penanda wajah (*landmarks*)**, termasuk titik iris mata kiri dan kanan (`landmarks 468 & 473`) guna mengestimasi arah pandangan mata (*gaze*) secara ringan di CPU.
- **52 koefisien ekspresi *ARKit blendshapes*** yang dihitung simetri kiri–kanan (*symmetric averaging*) untuk menekan multikolinearitas fitur wajah.
- **Dinamika gerak kepala relatif** (`std`, `iqr`, *velocity*, dan *head jitter* dari rotasi `yaw`, `pitch`, `roll`). Pada pelatihan model emosi, sudut pose absolut sengaja dibuang agar model tidak menghafal perbedaan posisi kamera studio dan *webcam* laptop.

### 2.3 Deteksi Aktivitas Suara (*VAD*) & Parameter Akustik (`openSMILE eGeMAPSv02`)
1. **Voice Activity Detection (`Silero VAD`):** Model deteksi suara pra-latih **Silero VAD** (`snakers4/silero-vad`) memisahkan segmen bicara aktif dari bagian diam/hening untuk menghitung durasi bicara aktif serta mendeteksi jeda diam panjang (`> 1,5` detik). Masking berbasis VAD memastikan fitur akustik hanya dihitung ketika kandidat benar-benar berbicara.
2. **Normalisasi Energi (*RMS Gain Normalization*):** Amplitudo gelombang suara dinormalisasi ke energi *Root Mean Square* yang seragam (`target_rms = 0.08`) baik saat pelatihan maupun inferensi untuk menghilangkan perbedaan sensitivitas mikrofon.
3. **openSMILE & `eGeMAPSv02`:** Perangkat lunak **openSMILE** (Eyben et al., 2010) mengekstrak set fitur **eGeMAPSv02** (*Extended Geneva Minimalistic Acoustic Parameter Set*), yakni **88 fitur akustik standar** untuk analisis afektif dan paralinguistik suara (Eyben et al., 2016), mencakup pitch ($F_0$), kenyaringan (*loudness*), parameter spektral/MFCC, kualitas suara (*jitter*, *shimmer*, HNR), dan panjang segmen *voiced/unvoiced*.

### 2.4 Pengenalan Ucapan (*Whisper*) & Deteksi Disfluency Bahasa Indonesia
Untuk menyalin ucapan menjadi teks beserta penanda waktu per kata (*word timestamps*), digunakan **`faster-whisper`** berbasis arsitektur **Whisper** yang dilatih dengan *weak supervision* skala besar pada **680.000 jam** audio multibahasa (Radford et al., 2023). Karena model STT umum kerap membersihkan gumaman alami (*eh*, *emm*, *anu*), Cakap mengombinasikan `initial_prompt` Bahasa Indonesia dengan jalur **Acoustic-First Filler Detector** yang memantau segmen suara aktif `Silero VAD` tanpa kata pada transkrip serta vokal bervariansi pitch rendah.

### 2.5 Algoritma *Classical Machine Learning* yang Digunakan
Pada arsitektur **Two-Stage Hybrid**, fitur tabular ringkasan dari `MediaPipe` dan `openSMILE` dilatih dengan algoritma **Classical ML**:
1. **Regresi Logistik Multikelas (*Logistic Regression*):** Model probabilistik linear dengan regularisasi $L_2$ (Cox, 1958) yang unggul pada data berdimensi menengah hasil standardisasi dan berfungsi ganda di Model 1 sebagai pengklasifikasi visual serta *meta-classifier* pada *Late Fusion Stacking*.
2. **Regresi *Ridge*:** Regresi linear dengan penalti regularisasi $L_2$ untuk menangani multikolinearitas fitur (Hoerl & Kennard, 1970), dipakai sebagai *baseline* wajib (`5` fitur utama) sekaligus kandidat model regresi pada Model 2.
3. ***Random Forest*:** Metode *ensemble* berbasis *bagging* yang menggabungkan banyak pohon keputusan acak untuk menekan variansi (Breiman, 2001).
4. ***XGBoost*:** Kerangka kerja *Gradient Boosted Decision Trees* (GBDT) teregulasi dengan pemisahan berbasis histogram dan pembobotan sampel seimbang (Chen & Guestrin, 2016).
5. ***LightGBM*:** Varian GBDT efisien dengan *Gradient-based One-Side Sampling* (GOSS) dan *Exclusive Feature Bundling* (EFB) serta pertumbuhan pohon *leaf-wise* (Ke et al., 2017).
6. **Kandidat Pembanding Tambahan (Sprint 1):** *Support Vector Machine* kernel RBF (Cortes & Vapnik, 1995) dan *CatBoost* dengan *ordered boosting* (Prokhorenkova et al., 2018) ikut dievaluasi sebagai pembanding *cross-validation* sebelum model terbaik dipilih.

### 2.6 Kalibrasi Probabilitas, Validasi Tanpa Kebocoran, & Interpretabilitas (`SHAP`)
- **Kalibrasi Probabilitas (*Platt Scaling*):** Pengklasifikasi seperti SVM dan model pohon sering menghasilkan probabilitas mentah yang terdistorsi (Niculescu-Mizil & Caruana, 2005). Melalui *Platt Scaling* (Platt, 1999) via `CalibratedClassifierCV(method="sigmoid")`, keluaran probabilitas modalitas wajah dan suara disetarakan terlebih dahulu sebelum digabungkan pada *Late Fusion*.
- **Validasi Berbasis Grup (*Speaker-Independent Splitting*):** Untuk mencegah kebocoran identitas pembicara antara data latih dan uji, digunakan **`GroupShuffleSplit`** (*Lockbox Held-Out Test Set*) dan **`GroupKFold`** berdasarkan `actor_id` / `user_no`.
- **Interpretabilitas (`SHAP`):** Menggunakan *SHapley Additive exPlanations* berbasis teori permainan kooperatif (Lundberg & Lee, 2017) melalui `TreeExplainer` dan `LinearExplainer` untuk meringkas kontribusi kelompok konsep perilaku (`Grouped TreeSHAP`).

### 2.7 Evaluasi Konten dengan LLM Lokal Privat (`Qwen2.5`)
Untuk menilai kelengkapan poin rubrik jawaban secara semantik sambil menjaga privasi data pengguna sesuai UU PDP, Cakap memprioritaskan eksekusi LLM secara lokal menggunakan keluarga model **`Qwen2.5`** (Qwen Team, 2024) melalui `Ollama` dengan validasi keluaran JSON terstruktur.

---

## BAB III. DATASET & SUMBER DATA YANG DIGUNAKAN

Agar jelas membedakan komponen yang dilatih dari nol dari komponen validasi maupun *pretrained tools*, berikut pemetaan seluruh dataset dan sumber data pada proyek Cakap:

| Dataset / Sumber Data | Skala, Domain, & Karakteristik | Digunakan untuk Apa? | Model / Output yang Dihasilkan | Status |
| :--- | :--- | :--- | :--- | :--- |
| **`CREMA-D`** *(Cao et al., 2014)* | **`7.442` klip video + audio** (`7.441` lolos filter kualitas), **`91` aktor**, `12` kalimat, **`6` kelas emosi** (`ANG`, `DIS`, `FEA`, `HAP`, `NEU`, `SAD`), intensitas `LO/MD/HI/XX`, serta `summaryTable.csv` & `tabulatedVotes.csv`. Domain: ekspresi berakting. | **Melatih Model 1 — Klasifikasi Emosi Multimodal** (*Lapis 3 & Proyek Inti Kuliah ML*) dengan split `16%` (`15` aktor) *Held-Out Test* + `5-Fold GroupKFold` (`actor_id`) + kalibrasi `sigmoid`. | `models/cremad_emotion/`: **`visual_model.joblib`** (`LogisticRegression`), **`audio_model.joblib`** (`XGBoost`), **`early_fusion_model.joblib`** (`LightGBM`), dan **`late_fusion_meta_model.joblib`** (`Stacking` — `72,68%` *in-domain*; produksi memakai `late_fusion_weighted` `71,22%`). | **Selesai Training & Evaluasi (`Sprint 1`)** |
| **`AI4A-lab/RecruitView`** *(Gupta et al., 2025; lisensi **`CC BY-NC 4.0`**)* | **`2.011` klip video wawancara kerja naturalistik** dari `331` sesi (`>300` partisipan), dilengkapi `27.000+` penilaian komparatif berpasangan psikolog klinis (`12` target; split resmi `1.404/290/317`). | **1) Melatih Model 2 — Regresor Ringkasan Wawancara** (*Lapis 2*) berbasis fitur *full-clip* + iris *gaze* pada **split internal `GroupShuffleSplit` `18% user_no`** (`4` target prioritas).<br>**2) Audit *Domain Shift* Model 1** (`recruitview_sample_features.parquet`, tanpa label emosi). | `models/recruitview_evaluator/`: Model terpilih `RandomForestRegressor` (`Overall Performance`, `Facial Expression`, `Speaking Skills` — Held-Out $\rho$ `0,508–0,517`) & `XGBRegressor` (`Confidence Score` — $\rho$ `0,458`), mengungguli *baseline* minimal `DummyRegressor` & `Ridge 5 fitur`. | **Ekstraksi & Training Selesai (`Sprint 2`)** |
| **Kalibrasi Tatapan Awal Sesi** *(Ephemeral per User)* | Video singkat **`3–5` detik** di awal sesi (menatap lensa kamera vs tengah layar soal), diproses lokal tanpa disimpan permanen. | **Kalibrasi *Direct Eye Contact* per Sesi** (*Lapis 1*) lewat `fit_camera_screen_calibration` — **bukan** data training model ML global. | Parameter jangkar geometris untuk menghitung `calibrated_eye_contact_ratio`, `look_down_ratio`, dan segmen waktu `off_screen_segments`. | **Kode Siap Uji (`Sprint 2`)** |
| **Golden Test Set Indonesia** *(Kurasi Lokal Tim)* | **`15–20` klip simulasi wawancara Bahasa Indonesia** lengkap dengan anotasi stempel waktu kejadian (*filler*, jeda diam, lepas layar). | **Hanya untuk Validasi & Uji (`Testing Only`)**, **tidak** digunakan untuk melatih Model 1/Model 2 atau menyetel ambang $\tau$. | Mengukur *event-level* **Precision/Recall** detektor *filler* & Lapis 1 serta *end-to-end smoke test* rubrik `configs/rubrics.yaml`. | **Rencana (`Sprint 3–4`)** |

> **Komponen *Pretrained* & Deterministik (Tanpa Pelatihan Ulang):** `MediaPipe Face Landmarker`, `Silero VAD`, dan `openSMILE eGeMAPSv02` berfungsi sebagai ekstraktor fitur terpadu, sedangkan `faster-whisper`, rubrik statis per `question_id`, dan `Ollama` (`Qwen2.5`) menjalankan transkripsi serta evaluasi konten tanpa *fine-tuning*.

---

## BAB IV. RANCANGAN PIPELINE (*PIPELINE DESIGN* V3)

### 4.1 Prinsip Pemisahan Tegas 3 Lapis (*Measurement-First*)
Untuk menjaga agar umpan balik kepada pengguna jujur, konkret, dan dapat dipertanggungjawabkan secara ilmiah, sistem **V3 (Opsi A)** memisahkan peran komponen ke dalam tiga lapis utama ditambah modul konten:

1. **Lapis 1 — Pengukuran Perilaku Langsung (*Sumber Utama Saran & Timestamp*):** Menggunakan `Silero VAD`, *Acoustic-First Filler Detector*, kalibrasi kamera-vs-layar `gaze_calibration.py`, dan `MediaPipe` *head jitter* untuk menghasilkan bukti faktual bertimestamp (misalnya *"detik 00:14 jeda diam 2,2 detik"*, *"pandangan keluar area layar detik 00:30–00:33"*, *"142 WPM"*).
2. **Lapis 2 — Model 2 (*RecruitView Interview Summary Regressors*):** Berjalan 1 kali di akhir klip penuh untuk memberikan **skor ringkasan dan persentil relatif (`0–100`)** atas performa penyampaian, dengan `Grouped TreeSHAP` hanya sebagai pendukung ringkasan.
3. **Lapis 3 — Model 1 (*CREMA-D Multimodal Emotion Classifier*):** Berjalan pada *sliding window* `4,0s` (langkah `1,5s`) sebagai **proyek inti kuliah ML** sekaligus **insight sekunder suasana penyampaian** di UI. Label mentah `CREMA-D` (seperti `"DIS"`) dilarang tampil ke pengguna dan dipetakan aman menjadi *Ekspresif / Hangat*, *Tenang / Fokus*, atau *Terlihat Tegang / Kurang Rileks*.
4. **Modul Evaluasi Konten Bahasa Indonesia:** Memetakan `question_id` ke rubrik deterministik (`intro`, `behavioral` STAR, `technical`) dan dievaluasi dengan `Ollama` (`Qwen2.5`) lokal berformat JSON.

### 4.2 Diagram Alur Pipeline Penuh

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

### 4.3 Mitigasi *Training–Serving Skew*
Beberapa langkah teknis diterapkan agar model tidak menurun performanya saat berpindah dari video studio pelatihan ke kamera *webcam* kandidat:
- **Bebas Sudut Kamera Absolut:** Menghapus fitur `vis_{yaw,pitch,roll}_deg_{mean,min,max}` pada pelatihan Model 1 & 2, sehingga model hanya membaca gerak relatif (`std`, `iqr`, *velocity*, `head_jitter_rms`) dan *blendshapes* simetris.
- **Keseragaman Audio Training vs Inferensi:** Baik klip latihan maupun *sliding window* `4,0s` wawancara dinormalisasi ke `target_rms = 0.08` dan diekstrak `eGeMAPSv02`-nya **hanya pada segmen bicara aktif (*VAD-masked*)**.
- **Ambang Bicara & *Fallback* Otomatis:** Pada jendela `4,0s`, *fusion* audio-visual baru diaktifkan jika bicara aktif $\ge 1{,}5$ detik dan $\ge 40\%$; jika kandidat diam berpikir, sistem otomatis beralih ke jalur **`visual_fallback`** (`visual_model.joblib`), lalu memperhalus prediksi pada `3` jendela berurutan (*temporal smoothing*) dengan margin netral ($\tau = 0{,}45$).

---

## BAB V. MODEL YANG DILATIH, HASIL EKSPERIMEN, & EVALUASI KRITIS

### 5.1 Ringkasan Algoritma *Classical ML* yang Dilatih & Digunakan

| Algoritma / Metode | Dipakai di Model Apa | Perannya Apa |
| :--- | :--- | :--- |
| **`LogisticRegression`** | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif* (`visual_model.joblib` & opsi `late_fusion_meta_model.joblib`) | **1.** Sebagai pengklasifikasi ekspresi **visual** dari `202` fitur *ARKit blendshapes* simetris & gerak kepala relatif (sekaligus *fallback* saat kandidat diam dan komponen $P_{\text{visual}}$ berbobot **`0,58`** di mode *default* `late_fusion_weighted`).<br>**2.** Sebagai *meta-classifier* mode alternatif `late_fusion_stacking` (skor titik tertinggi *in-domain* `72,68%`, namun rentan *overconfident* ke label negatif pada uji wawancara tanpa label `RecruitView`). |
| **`XGBClassifier`** (*XGBoost*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif* (`audio_model.joblib`) | Sebagai pengklasifikasi emosi dari `88` fitur **audio/suara** (`eGeMAPSv02` pada segmen bicara aktif), lalu memasok probabilitas suara berbobot **`0,42`** untuk digabungkan dengan prediksi wajah. |
| **`LGBMClassifier`** (*LightGBM*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Dipakai Aktif — Mode Alternatif* (`early_fusion_model.joblib`) | Sebagai model penggabungan awal (*Early Fusion*) yang membaca seluruh `290` fitur wajah dan suara sekaligus (`71,79%` pada skenario `all`), tersedia sebagai mode alternatif 1-tahap. |
| **`CalibratedClassifierCV`** (*Platt Scaling*) | **Model 1 (`CREMA-D` — Emosi/Suasana)**<br>*Aktif di Semua Jalur (Kunci Default `late_fusion_weighted`)* | Menyelaraskan skor probabilitas wajah & suara secara *out-of-fold* per `actor_id` sebelum penggabungan berbobot **`0,58 × P_visual + 0,42 × P_audio`** (`71,22%` *in-domain*) sebagai mitigasi risiko konservatif lintas domain dengan margin $\tau = 0,45$. |
| **`RandomForestRegressor`** | **Model 2 (`RecruitView` — Skor Ringkasan)**<br>*Dipakai Aktif — 3 Target (Sprint 2)* | Memprediksi skor ringkasan dan peringkat relatif kasar pada target **`Overall Performance`** (Spearman $\rho$ **`0,517`**, Concordance **`68,13%`**), **`Facial Expression`** ($\rho$ **`0,515`**, Conc. **`68,04%`**), dan **`Speaking Skills`** ($\rho$ **`0,508`**, Conc. **`67,60%`**) pada split internal `18% user_no`. |
| **`XGBRegressor`** (*XGBoost*) | **Model 2 (`RecruitView` — Skor Ringkasan)**<br>*Dipakai Aktif — `Confidence Score` (Sprint 2)* | Dipilih murni melalui *5-Fold Dev CV* untuk target **`Confidence Score`** (Held-Out $\rho$ **`0,458`**, Concordance **`65,93%`**). |
| **`Grouped TreeSHAP`** | **Model 2 (`RecruitView` — Skor Ringkasan)**<br>*Penjelas Ringkasan (Sprint 2)* | Merangkum asosiasi kelompok fitur observasional (*gaze*, kelancaran jeda, ekspresi) terhadap skor akhir model terpilih melalui `TreeExplainer`. |

*(Model pembanding eksperimen yang diuji saat validasi silang namun tidak terpilih di produk akhir meliputi `SVC` kernel RBF, `RandomForestClassifier`, dan `CatBoostClassifier` pada Sprint 1, serta baseline minimal `DummyRegressor`, `Ridge` 5 fitur/full, dan `LGBMRegressor` pada Sprint 2.)*

---

### 5.2 Model 1 (`CREMA-D` — Selesai Training & Evaluasi Sprint 1)

1. **Ekstraksi & Verifikasi Kebebasan *Data Leakage*:**
   - Dari `7.442` klip `CREMA-D` yang diekstrak (`0` error, rata-rata `face_detected_ratio = 0,9998`, median bicara aktif `1,468` detik), sebanyak **`7.441` klip** lolos filter kualitas dan dibagi menjadi **Dev Set (`76` aktor, `6.211` klip)** dengan `5-Fold GroupKFold` serta **Lockbox Held-Out Test Set (`15` aktor *unseen*, `1.230` klip)**.
   - Tidak ada kebocoran data uji ke proses pelatihan: `SimpleImputer` dan `StandardScaler` berada di dalam `Pipeline` tiap fold CV, pembagian *lockbox* `test_df` dilakukan sebelum tuning, dan kalibrasi *sigmoid* serta meta-model *stacking* dilatih murni di atas prediksi *out-of-fold* per `actor_id`.
2. **Hasil Eksperimen `Exp 1A–1D` pada Held-Out Test Set (`15` Aktor *Unseen*):**

| Eksperimen & Model Terpilih | Fitur Input | Held-Out `all` (Acc / Macro-F1) | Held-Out `drop_hi` (Acc) | Subset `high_rater_agreement`* (Acc) |
| :--- | :--- | :---: | :---: | :---: |
| **`Exp 1A`: Visual-Only** (`LogisticRegression`, `C=0.2`) | `202` fitur *blendshape*/gerak | `65,94%` / `0,6615` | `65,45%` | `68,80%` |
| **`Exp 1B`: Audio-Only** (`XGBoost`, `300 trees`) | `88` fitur akustik | `53,90%` / `0,5389` | `52,29%` | `55,46%` |
| **`Exp 1C`: Early Fusion** (`LightGBM`, `300 trees`) | `290` gabungan | `71,79%` / `0,7205` | `69,87%` | **`73,53%`** |
| **`Exp 1D`: Late Fusion Weighted** (`0,58 Vis + 0,42 Aud`) | Prob. terkalibrasi | `71,22%` / `0,7152` | `71,08%` | `73,42%` |
| **`Exp 1D`: Late Fusion Stacking** (`LogisticRegression`, `C=1.0`) | `12` prob. (`Vis+Aud`) | **`72,68%`** (`894/1.230`) / **`0,7296`** | **`72,03%`** | `73,00%` |
| *Referensi Literatur: Rater Manusia `CREMA-D` (Cao et al., 2014)* | *Crowd-sourced raters* | *Audio `~40,9%` · Wajah `~58,2%` · Audio-Visual `~63,6%`* | — | — |

*\*Catatan pada `high_rater_agreement`: penyaringan `agreement >= 0,5` dilakukan sebelum pemisahan test set, sehingga data uji pada subset ini memang berisi klip yang paling mudah ditebak—bukan indikasi peningkatan kemampuan model.*

3. ***Confusion Matrix* `6×6` & F1 per Kelas (`Late Fusion Stacking`, Held-Out `all`, `n = 1.230` Klip):**

| Kelas Asli \ Prediksi | `ANG` | `DIS` | `FEA` | `HAP` | `NEU` | `SAD` | Total Klip | **F1 Kelas** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`ANG`** (*Marah*) | **`168`** | `4` | `17` | `8` | `10` | `3` | `210` | **`0,800`** |
| **`DIS`** (*Jijik*) | `7` | **`147`** | `8` | `4` | `6` | `38` | `210` | `0,754` |
| **`FEA`** (*Takut*) | `14` | `9` | **`132`** | `5` | `3` | `47` | `210` | **`0,635`** *(lemah)* |
| **`HAP`** (*Senang*) | `7` | `10` | `11` | **`173`** | `4` | `5` | `210` | **`0,865`** *(terkuat)* |
| **`NEU`** (*Netral*) | `9` | `1` | `17` | `0` | **`114`** | `39` | `180` | `0,687` |
| **`SAD`** (*Sedih*) | `5` | `9` | `21` | `0` | `15` | **`160`** | `210` | **`0,637`** *(lemah)* |

*(Pada jalur default produksi `Late Fusion Weighted` [`71,22%`, `876/1.230`], F1 per kelas: `HAP 0,859`, `ANG 0,793`, `DIS 0,715`, `NEU 0,710`, `SAD 0,610`, `FEA 0,604`.)*

4. **Keseimbangan Fitur Terpenting (`Early Fusion`):** Top 10 fitur terbagi **5 fitur Audio (`egemaps_*`) + 5 fitur Visual (`vis_*`)** dengan dominasi konsep `mouth_jaw` (`28,8%`), `eye_blink_gaze` (`14,8%`), `audio_spectral_mfcc` (`14,8%`), dan `head_pose_motion` (`8,2%`).

5. **Evaluasi Kritis, Keterbatasan Statistik, & Audit *Domain Shift* (`RecruitView`, `n = 200`):**
   - **Perbedaan Antar Model Berada dalam *Sampling Noise*:** Dengan `1.230` klip yang terkumpul dalam **`15` klaster aktor**, perbedaan `Late Fusion Stacking` (`894` benar / `72,68%`), `Early Fusion` (`883` / `71,79%`, selisih `11` klip), dan `Late Fusion Weighted` (`876` / `71,22%`, selisih `18` klip) serta CV OOF (`70,15%` vs `70,13%`) **tidak bermakna secara statistik** — ketiga pendekatan *fusion* memiliki performa yang setara.
   - **Posisi Terhadap Literatur & Benchmark Manusia:** Angka `~71–73%` sebanding dengan referensi *crowd-sourced* `CREMA-D` (`63,6%`) maupun model audio-visual *speaker-independent* dasar (~`70%`), namun **tidak dapat diklaim "mengalahkan manusia" secara umum** karena rater manusia mengevaluasi seluruh dataset tanpa *training* pada distribusi 12 skrip berulang `CREMA-D`. Dibandingkan metode *deep learning* mutakhir dengan *pre-trained embeddings* yang mencapai `~80–89%` pada literatur (dengan protokol split berbeda), model Classical ML kami sengaja diposisikan sebagai **kompromi arsitektur ringan berbasis CPU**, bukan SOTA akurasi absolut.
   - **Kelemahan Kelas & Pengukuran yang Belum Dilakukan:** Kelas `FEA` (`0,635`) dan `SAD` (`0,637`) lemah dan kerap saling tertukar dengan `NEU`/`DIS`. Selain itu, **interval kepercayaan bootstrap per aktor**, *GroupKFold* penuh pada seluruh `91` aktor (`mean ± std`), dan **analisis bias per gender** belum diukur dalam tahap ini.
   - **Celah Metodologis Audit *Domain Shift* (`RecruitView`, `n = 200` Klip Tanpa Label Emosi):** Saat diuji pada klip wawancara kerja nyata (tanpa *ground truth* emosi), `Audio-Only` memprediksi `ANG 83,0%` (`NEU 0,5%`) dan `Visual-Only` memprediksi mentah `DIS 67,5%` + `SAD 26,5%` (`NEU` mentah `1,5%`, terkalibrasi `33,5%`). Akibatnya, `late_fusion_stacking` memprediksi **`91,0%` klip sebagai emosi negatif** (`NEU 9,0%`) dan `early_fusion` **`84,0%` negatif** (`NEU 15,0%`). Dengan beralih ke **`late_fusion_weighted`** (`71,22%` *in-domain*), ketidaksepakatan dua modalitas teredam ke bawah $\tau = 0,45$ sehingga distribusi bergeser menjadi **`79,5% NEU`** dan `20,5%` negatif (`shift_rate = 0,795`). **Catatan kritis:** karena `RecruitView` tidak berlabel emosi dan berbeda bahasa/konteks (*akting Inggris Amerika* vs *wawancara kerja Bahasa Indonesia*), pemilihan `late_fusion_weighted` ini harus dipahami sebagai **mitigasi risiko konservatif berbasis asumsi (*heuristik pasca-uji*)** — masih berisiko mengalami keruntuhan prediksi ke `NEU`, dan pemetaan `NEU` menjadi *"Tenang / Fokus"* baru akan tervalidasi secara empiris bila diuji pada klip wawancara Indonesia yang diberi label oleh penilai manusia.

---

### 5.3 Model 2 (`RecruitView`) & Kalibrasi Kamera *(Sprint 2 — Ekstraksi & Training Selesai)*
- **Kalibrasi & Ekstraktor Gaze (`mediapipe_iris_blendshapes`):** `src/extractors/visual_mediapipe.py` menambahkan fitur iris `landmarks 468 & 473` yang *roll-invariant* dan aman dari kedipan (`include_gaze_landmarks=True`), dipadukan dengan `src/extractors/gaze_calibration.py` (`fit_camera_screen_calibration` dan `evaluate_calibrated_eye_contact`) untuk memisahkan fokus lensa kamera, area baca layar, dan kejadian *off-screen* bertimestamp.
- **Protokol Split & Hasil Training Model 2 (`src/training/recruitview_pipeline.py`):**
  - Ekstraksi `2.011 / 2.011` klip (`0` error, rata-rata `face_detected_ratio = 0,9976`, `audio_valid = 2.011 / 2.011`, median bicara aktif `21,548` detik) menghasilkan `372` kolom fitur *full-clip* ter-normalisasi laju waktu (`long_pause_per_min`, `speech_segment_per_min`, `active_speech_ratio`), tren awal–tengah–akhir (`compute_temporal_thirds_deltas`), dan fitur *gaze*.
  - Evaluasi menggunakan **split internal `GroupShuffleSplit(0,18)`** berdasarkan `user_no` (~`362` klip *held-out*) pada **`4` target prioritas**, bukan split resmi dataset (`1.404 train / 290 val / 317 test`) untuk keseluruhan `12` target seperti Gupta et al. (2025):

| Target Delivery | Model Terpilih (`Dev CV`) | Held-Out Spearman $\rho$ | Held-Out Concordance | Baseline Minimal `Ridge 5 Fitur` ($\rho$ / Conc.) | `DummyRegressor` MAE |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`Overall Performance`** | **`RandomForest`** | **`0,517`** (`0,5171`) | **`68,13%`** | `0,373` / `62,73%` | `0,875` |
| **`Facial Expression`** | **`RandomForest`** | **`0,515`** (`0,5154`) | **`68,04%`** | `0,398` / `63,62%` | `0,777` |
| **`Speaking Skills`** | **`RandomForest`** | **`0,508`** (`0,5081`) | **`67,60%`** | `0,341` / `61,69%` | `0,874` |
| **`Confidence Score`** | **`XGBoost`** *(RF test: `0,502`)* | **`0,458`** (`0,4578`) | **`65,93%`** | `0,323` / `60,90%` | `0,801` |

  - **Interpretasi Kritis & Keterbatasan Model 2:**
    - Rentang $\rho = 0,46\text{–}0,52$ memang berada di kisaran angka laporan *RecruitView* (`macro Spearman ~0,49–0,51` pada `12` target), namun **tidak sebanding langsung** karena berbeda komposisi split dan jumlah target. Concordance `~66–68%` berarti sekitar **1 dari 3 pasangan kandidat (`~32–34%`) masih keliru urutan peringkatnya** — cukup untuk **kategori peringkat kasar / persentil relatif (`0–100`)**, **tidak memadai untuk keputusan presisi atau penilaian individual mutlak**.
    - Perbedaan tipis antar target maupun antara `RandomForest` (`0,502`) dan `XGBoost` (`0,458`) pada `Confidence Score` berada dalam ketidakpastian sampel `~362` klip dari partisipan berkorelasi (dan keempat target saling berkorelasi); seleksi model tetap dikunci lewat *Dev CV*.
    - `DummyRegressor` dan `Ridge 5 fitur` merupakan **baseline minimal (*sanity check*)**; Model 2 **belum** dibandingkan melawan *baseline* kuat seperti *embedding pre-trained* atau fitur **teks transkrip** (`Whisper`), serta belum diuji apakah prediksi emosi Model 1 menambah sinyal baru atau sekadar redundan. Selain itu, anotasi *RecruitView* berasal dari wawancara **berbahasa Inggris**, sehingga validitas lintas budaya untuk penutur Indonesia tetap harus diuji pada data lokal.
  - **Validasi *Grouped TreeSHAP* (`method: treeshap`):** `Speaking Skills` dipimpin `vocal_cadence_pauses` (`24,9%`), `Confidence Score` oleh kombinasi `facial_expressiveness` + `gaze_eye_contact` (`30,3%` + `17,8%` = `48,1%`, termasuk `vis_eye_aspect_ratio_min` & `vis_bs_eyeLookDown_avg_max`), `Facial Expression` oleh `facial_expressiveness` (`24,4%`), dan `Overall Performance` oleh `vocal_pitch_energy` (`26,8%`), `vocal_cadence_pauses` (`22,8%`), serta `facial_expressiveness` (`20,7%`). Namun, kemunculan kuat fitur observasional seperti `active_speech_ratio` (`0,183` bahkan pada *Facial Expression*) dan `egemaps_equivalentSoundLevel_dBp` (`0,051–0,172`) menegaskan *halo effect* observasional pada pembicara aktif — sehingga `TreeSHAP` hanya dipakai untuk ringkasan konteks model, bukan saran kausal bertimestamp (**Lapis 1**).
  - **Demo Kalibrasi Persentil & Ekspor Artefak (`Cell 5`):** `predict_recruitview_summary` memetakan skor regresi mentah (`-0,94` s.d. `+0,30`) ke persentil `0–100` dan pita umpan balik indikatif (`clip_id=1`: `14,2–27,8` pct; `clip_id=2`: `31,1–40,5` pct; `clip_id=3`: `57,2–61,7` pct). Seluruh *bundle* **`15 MB`** (`feature_schema.json` `242K`, `metrics_summary.json` `26K`, dan `4` file `.joblib` `325K`–`5,6M`) telah diekspor di Colab & Google Drive.

---

## BAB VI. RENCANA KERJA (*ROADMAP*) & STATUS PROGRES

| Sprint | Ruang Lingkup Pekerjaan | Status Saat Ini |
| :--- | :--- | :--- |
| **Sprint 1** | Ekstraksi `CREMA-D` (`7.442` klip), penghapusan *skew*, eksperimen `Exp 1A–1D` (3 skenario), kalibrasi, ekspor artefak `models/cremad_emotion/`, dan *unit tests*. | **Selesai 100%** (`~71–73%` held-out; Bootstrap CI 95% `15` aktor & CV `91` aktor `Early Fusion 71,33% ± 1,75%` selesai). |
| **Sprint 2** | Implementasi `mediapipe_iris_blendshapes`, `gaze_calibration.py`, ekstraksi `AI4A-lab/RecruitView` (`2.011` klip / `2.007` valid), training & evaluasi Model 2 vs *baselines* minimal, `Grouped TreeSHAP`, ekspor *bundle*, serta audit *domain shift* Model 1 (`n=200`). | **Selesai** (`models/recruitview_evaluator/` tersimpan di Drive & lokal; opsional Bootstrap CI user & split resmi menyusul). |
| **Sprint 3** | Integrasi `faster-whisper` (`initial_prompt` Bahasa Indonesia), *Acoustic-First Filler Detector*, `configs/rubrics.yaml` per `question_id`, `Ollama Qwen2.5` + validasi JSON & *cache* + gate UU PDP, serta evaluator *Golden Set* Indonesia (`05_eval_sprint3_content_id.ipynb`). | **Implementasi Kode & Unit Test Selesai**; menunggu eksekusi `pytest` & uji klip nyata *Golden Set* Indonesia di Colab. |
| **Sprint 4** | Integrasi `infer_single.py`, `feedback_merger.py` (Lapis 1 utama + Model 2 + Model 1 + konten), `session_analyzer.py` (pola lintas 4–6 soal), serta dokumentasi integrasi API/UI. | **Direncanakan**. |

---

## DAFTAR PUSTAKA

1. Baltrušaitis, T., Ahuja, C., & Morency, L.-P. (2019). Multimodal Machine Learning: A Survey and Taxonomy. *IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI)*, 41(2), 423–443. DOI: `10.1109/TPAMI.2018.2798607`.
2. Breiman, L. (2001). Random Forests. *Machine Learning*, 45(1), 5–32. DOI: `10.1023/A:1010933404324`.
3. Cao, H., Cooper, D. G., Keutmann, M. K., Gur, R. C., Nenkova, A., & Verma, R. (2014). CREMA-D: Crowd-sourced Emotional Multimodal Actors Dataset. *IEEE Transactions on Affective Computing*, 5(4), 377–390. DOI: `10.1109/TAFFC.2014.2336244`.
4. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD '16)*, 785–794.
5. Cortes, C., & Vapnik, V. (1995). Support-Vector Networks. *Machine Learning*, 20(3), 273–297. DOI: `10.1007/BF00994018`.
6. Cox, D. R. (1958). The Regression Analysis of Binary Sequences. *Journal of the Royal Statistical Society: Series B (Methodological)*, 20(2), 215–232. DOI: `10.1111/j.2517-6161.1958.tb00292.x`.
7. Eyben, F., Scherer, K. R., Schuller, B. W., Sundberg, J., André, E., Busso, C., Devillers, L., Epps, E., Laukka, P., Narayanan, S., & Truong, K. (2016). The Geneva Minimalistic Acoustic Parameter Set (GeMAPS) for Voice Research and Affective Computing. *IEEE Transactions on Affective Computing*, 7(2), 190–202. DOI: `10.1109/TAFFC.2015.2457417`.
8. Eyben, F., Wöllmer, M., & Schuller, B. (2010). openSMILE – The Munich Versatile and Fast Open-Source Audio Feature Extractor. *Proceedings of the 18th ACM International Conference on Multimedia (MM '10)*, 1459–1462. DOI: `10.1145/1873951.1874246`.
9. Gupta, A. K., Sheth, F., Shaikh, H., Kumar, D., Puniya, A., Panwar, D., Chaurasia, S., & Mathur, P. (2025). RecruitView: A Multimodal Dataset for Predicting Personality and Interview Performance for Human Resources Applications. *arXiv preprint arXiv:2512.00450*.
10. Hoerl, A. E., & Kennard, R. W. (1970). Ridge Regression: Biased Estimation for Nonorthogonal Problems. *Technometrics*, 12(1), 55–67. DOI: `10.1080/00401066.1970.10486627`.
11. Kartynnik, Y., Ablavatski, A., Grishchenko, I., & Grundmann, M. (2019). Real-time Facial Surface Geometry from Monocular Video on Mobile GPUs. *CVPR Workshop on Computer Vision for Augmented and Virtual Reality*, `arXiv:1907.06724`. DOI: `10.48550/arXiv.1907.06724`.
12. Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A Highly Efficient Gradient Boosting Decision Tree. *Advances in Neural Information Processing Systems 30 (NIPS 2017)*.
13. Lugaresi, C., Tang, J., Nash, H., McClanahan, C., Uboweja, E., Hays, M., Zhang, F., Chang, C.-L., Yong, M. G., Lee, J., Chang, W.-T., Hua, W., Georg, M., & Grundmann, M. (2019). MediaPipe: A Framework for Building Perception Pipelines. *arXiv preprint arXiv:1906.08172*. DOI: `10.48550/arXiv.1906.08172`.
14. Lundberg, S. M., & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. *Advances in Neural Information Processing Systems 30 (NIPS 2017)*.
15. Niculescu-Mizil, A., & Caruana, R. (2005). Predicting Good Probabilities with Supervised Learning. *Proceedings of the 22nd International Conference on Machine Learning (ICML '05)*, 625–632.
16. Platt, J. C. (1999). Probabilistic Outputs for Support Vector Machines and Comparisons to Regularized Likelihood Methods. Dalam *Advances in Large Margin Classifiers*, MIT Press.
17. Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A. (2018). CatBoost: Unbiased Boosting with Categorical Features. *Advances in Neural Information Processing Systems (NeurIPS 2018)*.
18. Qwen Team. (2024). Qwen2.5 Technical Report. *arXiv preprint arXiv:2412.15115*.
19. Radford, A., Kim, J. W., Xu, T., Brockman, G., McLeavey, C., & Sutskever, I. (2023). Robust Speech Recognition via Large-Scale Weak Supervision. *International Conference on Machine Learning (ICML 2023)*.
20. Republik Indonesia. (2022). *Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi (UU PDP)*, Pasal 4 ayat (2) huruf b (Data Pribadi yang Bersifat Spesifik: Data Biometrik).
21. Silero Team. *Silero VAD: Pre-trained Enterprise-grade Voice Activity Detector*. GitHub Repository (`snakers4/silero-vad`).
