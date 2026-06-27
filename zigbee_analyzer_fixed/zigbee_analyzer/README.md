# ZigBee WSN QoS Analyzer — IEEE 802.15.4
## Untuk Skripsi Wireless Sensor Network

Program Python modular untuk menganalisis data QoS dari pengujian ZigBee berbasis CoolTerm logging.

---

## Struktur Folder

```
zigbee_analyzer/
├── main.py                  ← Entry point utama
├── rssi_data.json           ← Data RSSI tersimpan (otomatis dibuat)
├── core/
│   ├── parser.py            ← Baca CSV, ekstrak sampel, hitung statistik
│   ├── exporter.py          ← Ekspor ke Excel (.xlsx)
│   ├── charts.py            ← Buat grafik PNG 300 dpi
│   ├── rssi_store.py        ← Simpan/muat data RSSI manual
│   └── session.py           ← Kelola sesi kerja
└── gui/
    └── app.py               ← Antarmuka tkinter
```

---

## Instalasi Dependensi

```bash
pip install pandas numpy matplotlib openpyxl
```

Untuk GUI (tkinter biasanya sudah termasuk di Python):
```bash
# Ubuntu/Debian
sudo apt-get install python3-tk

# Windows/macOS: sudah termasuk di installer Python resmi
```

---

## Cara Menggunakan

### Mode GUI (Direkomendasikan)
```bash
python main.py
```

**Alur kerja GUI:**

1. **Tab "Muat Data CSV"**
   - Pilih Topologi, Jarak, dan Waktu
   - Klik "Pilih & Proses File CSV"
   - Ulangi untuk semua file CSV (P2P/Star/Mesh/Tree × 5m/10m/15m × Pagi/Siang)

2. **Tab "Input RSSI"**
   - Masukkan nilai RSSI yang diperoleh dari XCTU secara manual
   - Pilih Topologi, Jarak, Waktu, Node → isi nilai RSSI → Simpan
   - Klik "Terapkan RSSI ke Hasil" setelah semua RSSI diisi

3. **Tab "Ekspor & Grafik"**
   - Pilih folder output
   - Centang Excel dan/atau Grafik
   - Klik "Ekspor Sekarang"

---

### Mode CLI (Batch/Otomasi)
```bash
python main.py --cli --file "STAR_Uji_5m_Siang.csv" \
               --topology Star --distance "5 m" --time Siang \
               --output ./Hasil_Analisis
```

**Argumen CLI:**
| Argumen      | Pilihan                        | Default          |
|--------------|-------------------------------|------------------|
| `--file`     | Path ke file CSV              | (wajib di CLI)   |
| `--topology` | P2P / Star / Mesh / Tree      | Star             |
| `--distance` | "5 m" / "10 m" / "15 m"      | 5 m              |
| `--time`     | Pagi / Siang                  | Pagi             |
| `--output`   | Path folder output            | Hasil_Analisis   |

---

## Format Nama File CSV yang Disarankan

Agar mudah diidentifikasi:
```
<TOPOLOGI>_Uji_<JARAK>_<WAKTU>.csv

Contoh:
  STAR_Uji_5m_Pagi.csv
  STAR_Uji_5m_Siang.csv
  MESH_Uji_10m_Pagi.csv
  P2P_Uji_15m_Siang.csv
```

---

## Output yang Dihasilkan

```
Hasil_Analisis/
├── Analisis_QoS_ZigBee.xlsx       ← Sheet: Summary + Data Mentah (kini termasuk Suhu, Kelembaban, LDR)
├── session.json                   ← Backup data session
└── Grafik_Hasil/
    ├── delay_vs_jarak.png         ← 300 dpi
    ├── throughput_vs_jarak.png    ← 300 dpi
    ├── pdr_vs_jarak.png           ← 300 dpi
    ├── rssi_vs_jarak.png          ← 300 dpi
    ├── suhu_vs_jarak.png          ← 300 dpi (BARU)
    └── ldr_vs_jarak.png           ← 300 dpi (BARU)
```

---

## Definisi Sampel & Logika Parsing

- **1 Siklus** = SEQ 1 sampai SEQ 28
- **Pemisah siklus** = marker `WAKE_UP` atau `NODE_RESET` di kolom pertama CSV
- **1 Sampel Valid** = baris dengan SEQ 28 di akhir siklus
- **1 Sampel Lost** = siklus tanpa SEQ 28 (Delay=0, PDR=0, Throughput=0)
- **Target** = tepat 20 sampel per node per kondisi

---

## Catatan RSSI

RSSI **tidak tersedia** di file CSV CoolTerm. Nilai RSSI diperoleh terpisah dari software XCTU dan diinput manual melalui form di Tab "Input RSSI". Data RSSI disimpan di file `rssi_data.json` dan otomatis dimuat saat program dibuka kembali.

### Jalur RSSI untuk topologi Mesh & Tree (multi-hop)

Pada topologi **Mesh**, sebagian End Device bisa terhubung langsung ke Coordinator dan sebagian lewat Router yang berbeda-beda (misalnya ED1 lewat R1, ED2 langsung ke Coordinator, ED3 lewat R2). Pada topologi **Tree**, semua End Device wajib lewat Router. Karena XCTU hanya bisa mengukur RSSI pada link fisik langsung, RSSI End Device yang multi-hop tidak terbaca langsung dari Coordinator ke End Device.

Untuk itu, Tab "Input RSSI" punya dua field tambahan saat menyimpan nilai RSSI per Node:

- **Jalur RSSI** — pilih salah satu:
  - `Langsung (C→ED)` — dipakai kalau ED terhubung langsung ke Coordinator (semua node di P2P/Star, dan node tertentu di Mesh yang langsung ke C).
  - `Via Router (C→R)` — dipakai kalau ED terhubung lewat Router. Nilai RSSI yang diinput adalah RSSI hop terakhir Coordinator↔Router (C→R), bukan C→ED, karena itu yang bisa diukur lewat XCTU.
- **Router** — muncul otomatis kalau jalur dipilih "Via Router (C→R)". Pilih router yang dilewati node tersebut (R1 / R2), supaya tiap ED bisa punya nilai RSSI berbeda sesuai router masing-masing.
- **Jarak C→R (m)** — muncul otomatis kalau jalur dipilih "Via Router (C→R)". **Bersifat opsional.** Isi kalau posisi Router berubah-ubah tiap kondisi uji (misalnya pada topologi Tree, Router tidak selalu di posisi yang sama jaraknya dari Coordinator). Kosongkan saja kalau posisi Router selalu konsisten (misalnya selalu tepat di tengah, seperti pada sebagian setup Mesh).

Metadata ini ikut tersimpan di `rssi_data.json` per kombinasi Topologi+Jarak+Waktu+Node, dan otomatis muncul sebagai kolom **Jalur RSSI**, **Router**, dan **Jarak C-R (m)** di sheet Summary dan Data Mentah pada file Excel hasil ekspor — siap dijadikan catatan/lampiran metodologi di skripsi.

File `rssi_data.json` **lama** (dari versi sebelum fitur ini) tetap otomatis terbaca; entri lama akan dianggap berjalur "Langsung (C→ED)" secara default.

## Catatan Suhu, Kelembaban & LDR

Berbeda dengan RSSI, kolom **Temp**, **Hum**, dan **LDR** sudah tersedia langsung di file CSV CoolTerm (dibaca dari baris SEQ 28 tiap sampel valid). Program otomatis menghitung rata-rata Suhu (°C), Kelembaban (%), dan LDR per kondisi pengujian, lalu menampilkannya di:
- Sheet **Summary** (kolom rata-rata per node & rata-rata topologi)
- Sheet **Data Mentah** (nilai per sampel)
- Grafik **suhu_vs_jarak.png** dan **ldr_vs_jarak.png** di folder `Grafik_Hasil/`
