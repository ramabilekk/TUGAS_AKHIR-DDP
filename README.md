# 💎 SakuPintar v3.0 — Versi Python & Streamlit

Aplikasi pengelola keuangan pribadi berbasis **Python + Streamlit + SQLite** yang terinspirasi penuh dari aplikasi Android [SakuPintar (`ramabilekk/Saku-Pintar`)](https://github.com/ramabilekk/Saku-Pintar).

---

## ✨ Fitur Utama

1. **Autentikasi Lokal Multi-Pengguna (Login & Register)**
   - Penyimpanan permanen di SQLite lokal (`sakupintar.db`) dengan hashing kata sandi aman (`PBKDF2-HMAC-SHA256` + salt acak).
   - Opsi pengisian **Data Demo** otomatis saat mendaftar agar seluruh grafik & fitur langsung dapat dicoba.

2. **Beranda (Dashboard Liquid Glass)**
   - Kartu ringkasan sisa anggaran, status kesehatan (`AMAN` / `PERHATIAN` / `BOROS`), **Batas Aman Pengeluaran Harian**, target tabungan, dan kekayaan bersih.
   - Grafik pengeluaran **7 hari terakhir** dengan garis batas aman harian, **Donut distribusi kategori bulanan**, **tren 6 bulan terakhir**, progres alokasi per kategori, serta kartu **Wawasan Pintar Offline**.
   - **Ekspor Rekap Bulanan** ke **Excel (`.xlsx`)**, **PDF (`.pdf`)**, dan **CSV (`.csv`)**.

3. **Pengeluaran Harian, Kalender, Struk & Pengeluaran Rutin**
   - **Isi Cepat Pintar (Offline):** ketik kalimat singkat seperti `Makan siang geprek 28rb qris #kerja kemarin` untuk ekstraksi otomatis judul, nominal, kategori, metode bayar, tanggal, dan `#tag`.
   - Tambah/Edit/Hapus transaksi lengkap dengan lampiran **foto struk belanja** (`PNG`/`JPG`/`WEBP`), sub-kategori kustom, dan **Tag Acara (`#Tags`)**.
   - **Kalender Bulanan Interaktif**, **Pengeluaran Rutin + Auto-Log Tagihan Berulang**, serta **Impor CSV**.

4. **Perencana Anggaran Otomatis**
   - Strategi **Seimbang (50/30/20)**, **Hemat Maksimal (60/10/30)**, **Adaptif Berbasis Riwayat** (65% pola aktual + 35% baseline), dan **Kustom Manual**.
   - Pengaturan **Siklus Tanggal Gajian (1–28)**, **Rollover Sisa Bulan Lalu**, dan editor plafon manual per kategori.

5. **Dompet, Celengan Impian, Langganan, Utang/Piutang & Kekayaan Bersih**
   - Saldo dompet utama (`QRIS`, `Tunai`, `Transfer`, `Kartu`) + dompet kustom, catat pemasukan (*Income*) & transfer antar dompet.
   - **Celengan Impian** (*Savings Goals*) dengan setor/tarik dana dan riwayat.
   - **Pelacak Langganan** (Mingguan/Bulanan/Tahunan, ekuivalen bulanan & tahunan, hitung mundur jatuh tempo).
   - **Catatan Utang & Piutang** dan **Grafik Tren Kekayaan Bersih (*Net Worth Trend*)**.

6. **Asisten Keuangan Pintar (100% Offline) & Personalisasi**
   - Chat tanya-jawab keuangan berbasis data SQLite nyata tanpa API Key + Simulator Target Tabungan & Kalkulator Dana Darurat.
   - Tema **Gelap (*Deep Liquid Abyss*) / Terang (*Glacial Mist*)**, **8 Mata Uang** (`IDR`, `USD`, `EUR`, `SGD`, `MYR`, `JPY`, `SAR`, `AUD`), **Mode Privasi**, serta **Backup & Restore JSON**.

---

## 🚀 Cara Menjalankan Aplikasi

1. Pastikan dependensi terpasang:
   ```powershell
   pip install -r requirements.txt
   ```
2. Jalankan aplikasi Streamlit:
   ```powershell
   streamlit run app.py
   ```
   *(Jika `python` / `streamlit` tidak ada di PATH, jalankan dengan path Python Anda, misalnya:*
   `& "C:\Users\mgar0\AppData\Local\Python\bin\python.exe" -m streamlit run app.py`*)*

---

## 📁 Struktur Proyek

```text
TUGAS-AKHIR-DDP/
├── app.py                     # Entry point utama & navigasi Streamlit
├── requirements.txt           # Daftar dependensi Python
├── sakupintar.db              # Database SQLite lokal (terbuat otomatis saat dijalankan)
├── src/
│   ├── models.py              # Enum, mata uang, parser #tag, siklus gajian
│   ├── auth.py                # Registrasi, login, dan enkripsi kata sandi lokal
│   ├── database.py            # Skema & CRUD SQLite multi-user + demo seeder
│   ├── budget_engine.py       # Mesin penyusun anggaran otomatis & batas harian
│   ├── smart_assistant.py     # Analisis pintar offline, parser Isi Cepat, & chat
│   ├── exporters.py           # Ekspor Excel (.xlsx), PDF (.pdf), CSV & impor CSV
│   ├── ui_theme.py            # Tema Liquid Glass (Glassmorphism) Terang/Gelap
│   └── views/
│       ├── auth_view.py       # Halaman Login & Daftar Akun
│       ├── dashboard_view.py  # Halaman Beranda & Grafik
│       ├── expenses_view.py   # Halaman Pengeluaran, Kalender, Struk & Rutin
│       ├── budget_view.py     # Halaman Perencana Anggaran Otomatis
│       ├── savings_view.py    # Halaman Dompet, Celengan, Langganan, Utang & Net Worth
│       ├── assistant_view.py  # Halaman Asisten Pintar Offline & Simulator
│       └── settings_view.py   # Halaman Profil, Keamanan, & Backup/Restore JSON
└── tests/
    └── test_core.py           # Pengujian otomatis (unit test) modul inti
```
