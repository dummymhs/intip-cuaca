# Intip Cuaca

**Intip Cuaca** adalah aplikasi web peta cuaca Indonesia berbasis data BMKG
(2010–2020) dan model *multi-target Random Forest*. Pengguna bisa menjelajahi
peta interaktif 173 stasiun, melihat meteogram per stasiun, membandingkan data
observasi dengan prakiraan 7 hari, dan membaca proyeksi musiman mingguan
sampai 3 tahun.

> **Catatan penting:** data berhenti pada 31 Des 2020. "Prakiraan" di aplikasi
> ini adalah simulasi untuk 7 hari setelah tanggal tersebut, **bukan prakiraan
> cuaca BMKG hari ini**. Proyeksi 1–3 tahun adalah pola klimatologi, bukan
> ramalan cuaca harian.

---

## ✨ Fitur utama

- **Peta interaktif** dengan 9 lapisan: Tavg, Tn, Tx, RR, RH, penyinaran,
  angin, kondisi cuaca, dan arah mata angin. Titik stasiun bisa diklik.
- **Garis waktu** 4.018 hari observasi + 7 hari prakiraan, bisa digeser,
  di-langkah, atau diputar sebagai animasi.
- **Meteogram stasiun**: suhu (Tn/Tavg/Tx), hujan, kelembapan, angin &
  penyinaran, dengan pita ketidakpastian 80% pada bagian prakiraan.
- **Kartu “INTINYA”** — ringkasan 7 hari dalam bahasa sehari-hari (suhu,
  kemungkinan hujan, hari paling basah, kondisi dominan).
- **Tombol “Cara membaca”** — panduan singkat untuk pembaca awam: arti warna,
  garis putus, pita, ikon cuaca, singkatan, dan alasan prakiraan dibatasi 7 hari.
- **Proyeksi musiman 1 / 2 / 3 tahun** berupa deret waktu mingguan (52/104/156
  minggu) dari rata-rata historis, lengkap dengan pita variasi P10–P90.
- **Peta angin beranimasi** serta panel performa model dan metrik evaluasi.
- **API JSON** untuk lapisan peta, data stasiun, arah angin, proyeksi musiman,
  ketidakpastian, dan metrik.

---

## 🛠️ Tech stack

| Bagian | Teknologi |
| --- | --- |
| Backend | Python 3.11+ dan **Flask 3** (`run.py` → `weather/server.py`) |
| Data | `pandas`, `numpy`, CSV lokal (`climate_data.csv`, 589.265 baris) |
| Model | `scikit-learn` Random Forest, `joblib` (file `.pkl` sudah disertakan) |
| Render peta | `Pillow` untuk lapisan PNG; Leaflet.js yang sudah di-*vendor* (tanpa CDN) |
| Frontend | HTML, CSS, dan JavaScript murni (tanpa framework/build tool) |
| Basemap | Tile publik Esri World Imagery lewat Leaflet (butuh internet) |
| Uji UI | Playwright (opsional) |
| Prototipe lama | Streamlit + Folium + Plotly lewat `app.py` (opsional) |

Tidak ada **Node.js**, **npm**, **API key**, atau file **`.env`** yang
diperlukan untuk menjalankan aplikasi utama.

---

## ✅ Prasyarat

- **Python 3.11 atau lebih baru** (dikembangkan dan diuji pada Python 3.12.10).
- `pip` dan koneksi internet untuk `pip install` (sekali saat instalasi).
- Browser modern (Chrome/Edge/Firefox) dengan dukungan canvas/SVG.
- Koneksi internet saat memakai aplikasi jika ingin menampilkan tile basemap;
  grafik dan data tetap bisa dibaca tanpa basemap.
- Opsional: Playwright + browser Chrome/Edge jika ingin menjalankan uji UI.

Data dan model sudah ikut di repositori (sekitar 120 MB), sehingga tidak perlu
mengunduh dataset atau melatih ulang model sebelum menjalankan aplikasi. Proses
`git clone` therefore bisa memakan waktu beberapa menit.

---

## 🚀 Instalasi & menjalankan secara lokal

### 1. Clone repositori

```bash
git clone https://github.com/dummymhs/intip-cuaca.git
cd intip-cuaca
```

### 2. Buat lingkungan virtual Python

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Jika PowerShell menolak aktivasi, jalankan
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` lebih dulu.

### 3. Pasang dependensi

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Jalankan server

```bash
python run.py
```

Akan muncul pesan:

```text
IntipCuaca · prakiraan 7 hari + proyeksi musiman 1–3 tahun
Buka:  http://127.0.0.1:5000
```

### 5. Buka aplikasi

Buka <http://127.0.0.1:5000> di browser. Halaman pertama memuat data dan model
sekitar 8–10 detik; setelah itu permintaan dilayani dengan cepat.

### 6. Menghentikan server

Tekan `Ctrl+C` di terminal.

### Menjalankan prototipe Streamlit (opsional)

```bash
python -m pip install -r requirements-streamlit.txt
streamlit run app.py
```

---

## 📁 Struktur proyek

```text
intip-cuaca/
├─ run.py                     # titik masuk aplikasi Flask
├─ requirements.txt           # dependensi inti
├─ requirements-streamlit.txt # dependensi opsional untuk app.py
├─ climate_data.csv           # data BMKG 2010–2020 (589.265 baris)
├─ station_detail.csv         # 192 stasiun + koordinat
├─ province_detail.csv        # 34 provinsi
├─ app.py                     # prototipe Streamlit (opsional)
├─ UAS_ABD.ipynb              # notebook analisis
├─ models/
│  ├─ model_rf_regressor.pkl  # model utama (Tavg, Tx, Tn, RR)
│  ├─ model_aux_multi.pkl     # model tambahan (RH, ss, ff)
│  ├─ climatology.npz
│  ├─ uncertainty.json        # pita ketidakpastian h1–h7
│  └─ app_metrics.json        # metrik evaluasi
├─ weather/
│  ├─ config.py               # konstanta & konfigurasi path
│  ├─ data.py                 # pembersihan data + feature engineering
│  ├─ train.py                # pelatihan/evaluasi model
│  ├─ calibrate.py            # backtest -> pita ketidakpastian
│  ├─ forecast.py             # mesin prakiraan autoregresif 7 hari
│  ├─ seasonal.py             # proyeksi musiman mingguan 1–3 tahun
│  ├─ field.py                # render lapisan peta PNG
│  └─ server.py               # rute Flask + API
├─ web/
│  ├─ templates/index.html
│  └─ static/{css,js,vendor}  # vendor berisi Leaflet & batas wilayah
└─ tools/ui_test.py           # uji antarmuka otomatis (Playwright)
```

---

## 🧠 Cara kerja singkat

1. Data harian dibersihkan, nilai hilang diinterpolasi, lalu dibangun fitur
   lag dan rata-rata bergerak 7 hari.
2. Random Forest memprediksi satu hari ke depan. Hasilnya dipakai sebagai input
   hari berikutnya (autoregresif), **maksimal 7 hari** — setelah itu galat
   menumpuk dan prediksi cenderung kembali ke rata-rata.
3. Pita ketidakpastian dihitung dari backtest out-of-sample (fit & verifikasi
   dipisah), bukan dari sebaran pohon yang terlalu optimistis.
4. Untuk 1–3 tahun, aplikasi tidak melanjutkan model harian. Yang dipakai adalah
   klimatologi mingguan 2010–2020: rata-rata per minggu, `RR` sebagai total mm
   per minggu, dan pita P10–P90 antar-tahun.

Akurasi kondisi cuaca (derivasi ambang BMKG) ≈ **60%**; baseline "selalu Hujan
Ringan" ≈ 46%. Curah hujan paling sulit diprediksi (R² ≈ 0,35).

### Latih ulang / kalibrasi ulang (opsional)

```bash
python -m weather.train       # menghasilkan model & metrik baru
python -m weather.calibrate   # menghasilkan uncertainty.json untuk h1–h7
```

Jalankan kalibrasi setelah melatih ulang model. Berkas hasil sudah tersedia di
repositori, jadi dua perintah ini tidak diperlukan untuk pemakaian biasa.

---

## 🌐 Endpoint API

| Endpoint | Keterangan |
| --- | --- |
| `GET /` | Antarmuka peta |
| `GET /api/bootstrap` | Katalog stasiun, variabel, dan rentang tanggal |
| `GET /api/layer?var=Tavg&date=2020-12-31` | Nilai per stasiun + legenda |
| `GET /api/layer.png?var=Tavg&date=...` | Gambar lapisan peta (PNG) |
| `GET /api/station/<id>?date=...&days=7` | Historis 30 hari + prakiraan (maks. 7 hari) |
| `GET /api/station/<id>/at?date=...` | Semua variabel satu tanggal |
| `GET /api/station/<id>/seasonal?years=1` | Proyeksi musiman mingguan 1–3 tahun |
| `GET /api/dirs?date=...` | Arah mata angin (derajat + kardinal) |
| `GET /api/uncertainty` | Pita ketidakpastian hasil backtest |
| `GET /api/metrics` | Metrik evaluasi model |
| `GET /api/health` | Status kesiapan |

Tanggal di luar cakupan `2010-01-01` … `2021-01-07` menghasilkan **400** dengan
pesan yang menjelaskan rentang yang berlaku.

Contoh:

```bash
curl "http://127.0.0.1:5000/api/station/96001?date=2020-12-31&days=7"
```

---

## 🧪 Uji antarmuka (opsional)

```bash
python -m pip install playwright
python -m playwright install chromium
python tools/ui_test.py
```

Skrip memeriksa lapisan peta, pencarian stasiun, kartu “INTINYA”, modal
panduan, meteogram 7 hari, proyeksi musiman, pita ketidakpastian, animasi
angin, dan modal metrik. Tangkapan layar tersimpan di `cache/shots/`.

---

## ⚠️ Keterbatasan

- Prakiraan harian dibatasi 7 hari karena sifat autoregresif model.
- Proyeksi 1–3 tahun adalah pola musiman yang berulang; tidak merespons anomali
  seperti El Niño pada tahun tertentu.
- Cakupan hanya Indonesia (94,5°–141,2° BT, 11,2° LS–6,2° LU).
- Data berakhir 2020, jadi hasilnya bersifat demonstrasi akademik.
- Lapisan peta adalah interpolasi antarstasiun, bukan model numerik atmosfer.

Dibuat sebagai projek UAS Analisa Big Data.
