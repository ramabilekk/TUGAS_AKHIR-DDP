# SakuPintar - Versi Python & Streamlit

Aplikasi web pengelola keuangan pribadi berbasis **Python**, **Streamlit**, dan **SQLite** yang dirancang untuk membantu mahasiswa perantau (terutama penerima beasiswa) memantau pengeluaran harian, menyusun anggaran otomatis, dan menjaga dana bulanan agar tidak habis sebelum pertengahan bulan. Proyek ini dikembangkan dengan referensi konsep dari aplikasi Android [SakuPintar (`ramabilekk/Saku-Pintar`)](https://github.com/ramabilekk/Saku-Pintar).

- **Tautan Aplikasi (Deploy):** https://saku-pintar.streamlit.app/
- **Kelompok:** Financial Crisis - Kelompok 23
  - `0110226180` - M.Ghazy Aulia Ramadhan (Pengembang Antarmuka & Deploy)
  - `0110226116` - Nayla Faarisha Amalia (Penguji & Dokumentasi)
  - `0110226012` - Muhammad Tegar Abdul Aziz (Analis & Perancang)
  - `0110226077` - Muhammad Fauzi (Pengembang Logika)

---

## Fitur Utama

1. **Autentikasi Lokal Multi-Pengguna (Login & Register)**
   - Penyimpanan data per pengguna di SQLite lokal (`sakupintar.db`) dengan hashing kata sandi `PBKDF2-HMAC-SHA256` (120.000 iterasi + salt acak).
   - Otomatis membuat 4 dompet default (`QRIS`, `Tunai`, `Transfer`, `Kartu`) saat pendaftaran akun baru.
   - Tersedia tombol **Isi Data Demo** pada halaman Beranda dan Pengaturan untuk uji coba cepat.

2. **Beranda (Dashboard Keuangan)**
   - Ringkasan sisa anggaran periode, status kesehatan (`AMAN` / `PERHATIAN` / `BOROS`), **Batas Aman Pengeluaran Harian**, target tabungan, dan kekayaan bersih.
   - Grafik interaktif Plotly: pengeluaran 7 hari terakhir dengan garis batas aman, donut distribusi kategori bulanan, tren pengeluaran vs anggaran 6 bulan terakhir, progres plafon per kategori, serta kartu **Wawasan Pintar Offline**.
   - Ekspor rekap laporan bulanan ke **Excel (`.xlsx`)**, **PDF (`.pdf`)**, dan **CSV (`.csv`)**.

3. **Pengeluaran Harian, Isi Cepat, Kalender, Foto Struk & Pengeluaran Rutin**
   - **Isi Cepat Pintar (Offline):** ketik kalimat singkat seperti `Makan siang geprek 28rb qris #kerja kemarin` untuk ekstraksi otomatis judul, nominal, kategori, metode bayar, tanggal, dan `#tag`.
   - Tambah, edit, dan hapus transaksi (dengan opsi potong/pengembalian saldo dompet otomatis), lampiran foto struk belanja (`PNG`/`JPG`/`WEBP` terkompresi via Pillow), sub-kategori kustom, dan **Tag Acara (`#Tags`)**.
   - **Kalender Bulanan**, **Pengeluaran Rutin + Auto-Log Tagihan Berulang** (otomatis tercatat sekali per sesi saat jatuh tempo), serta **Impor CSV**.

4. **Perencana Anggaran Otomatis**
   - Pilihan strategi **Seimbang (50/30/20)**, **Hemat Maksimal (60/10/30)**, **Adaptif Berbasis Riwayat** (65% pola belanja aktual + 35% baseline), dan **Kustom Manual**.
   - Pengaturan **Siklus Tanggal Gajian (1-28)**, **Rollover sisa anggaran bulan lalu**, grafik perbandingan Plafon vs Terpakai, serta editor plafon manual per kategori.

5. **Dompet, Celengan Impian, Pelacak Langganan, Utang/Piutang & Kekayaan Bersih**
   - Pengelolaan 4 dompet utama + dompet kustom, pencatatan pemasukan (*Income*) dan transfer antar dompet.
   - **Celengan Impian** (*Savings Goals*) lengkap dengan setor/tarik dana (dijaga minimal Rp0) dan riwayat mutasi.
   - **Pelacak Langganan** (siklus mingguan/bulanan/tahunan, ekuivalen biaya bulanan dan tahunan, hitung mundur jatuh tempo, dan tombol Catat Bayar).
   - **Catatan Utang & Piutang** serta grafik **Tren Kekayaan Bersih (*Net Worth*)**.

6. **Asisten Keuangan Pintar (100% Offline) & Personalisasi**
   - Chat tanya-jawab keuangan berbasis data SQLite nyata tanpa API Key, dilengkapi **Simulator Target Tabungan** dan **Kalkulator Dana Darurat Ideal**.
   - Tema **Gelap & Terang**, 8 pilihan mata uang (`IDR`, `USD`, `EUR`, `SGD`, `MYR`, `JPY`, `SAR`, `AUD`), **Mode Privasi** (sensor nominal), serta **Backup & Restore JSON**.

---

## Cara Menjalankan di Lokal

1. Pastikan Python 3.10+ sudah terpasang, lalu instal dependensi:
   ```powershell
   python -m pip install -r requirements.txt
   ```
2. Jalankan aplikasi Streamlit:
   ```powershell
   python -m streamlit run app.py
   ```
3. (Opsional) Jalankan pengujian otomatis (5 test case `unittest` + `Streamlit AppTest`):
   ```powershell
   python -m unittest discover -s tests -v
   ```

---

## Struktur Proyek

```text
TUGAS-AKHIR-DDP/
├── app.py                     # Entry point utama, sidebar navigasi & kontrol cepat
├── requirements.txt           # Daftar pustaka Python untuk lokal dan Streamlit Cloud
├── README.md                  # Dokumentasi proyek
├── src/
│   ├── models.py              # Enum domain, mata uang, format uang, #tag, siklus gajian
│   ├── auth.py                # Validasi akun, PBKDF2-HMAC-SHA256 hashing & verifikasi
│   ├── database.py            # Skema & CRUD SQLite multi-user, net worth, backup/restore
│   ├── budget_engine.py       # Mesin anggaran otomatis, rollover & batas aman harian
│   ├── smart_assistant.py     # Parser Isi Cepat offline, skor kesehatan & chat Q&A
│   ├── exporters.py           # Ekspor Excel/PDF/CSV, impor CSV & kompresi foto struk
│   ├── ui_theme.py            # Tema Light & Dark UI, komponen kartu KPI & gaya Plotly
│   └── views/                 # 7 modul tampilan Streamlit (auth, beranda, pengeluaran, dll.)
└── tests/
    └── test_core.py           # Pengujian otomatis logika inti dan render semua halaman
```

---

## Penggunaan AI dan Referensi

Pengembangan proyek ini memanfaatkan bantuan AI secara transparan sebagai alat bantu pemrograman, pengujian, dan dokumentasi, sementara perancangan kebutuhan, pengujian aplikasi deploy, serta penyesuaian akhir dilakukan oleh anggota kelompok.

| Sumber | Dipakai untuk | Bagian yang terdampak |
| --- | --- | --- |
| **Antigravity (AI Coding Assistant)** | Membantu penulisan dan refactor kode Python/Streamlit, perancangan struktur modul `src/`, pembuatan unit test dan `AppTest`, penyesuaian tema UI Light & Dark, serta pemeriksaan dan perapian dokumentasi/laporan | `app.py`, seluruh modul di `src/` dan `src/views/`, `tests/test_core.py`, `README.md`, dan Laporan Akhir Proyek |
| **Dokumentasi Streamlit (`docs.streamlit.io`)** | Referensi penggunaan `st.session_state`, form, tabs, `st.download_button`, serta `streamlit.testing.v1.AppTest` | `app.py`, `src/views/*`, `tests/test_core.py` |
| **Repositori SakuPintar (`https://github.com/ramabilekk/Saku-Pintar`)** | Referensi konsep fitur pengelola keuangan pribadi, strategi anggaran (`50/30/20`, `60/10/30`, Adaptif), dan struktur entitas data | Konsep aplikasi, fitur, dan struktur data |
| **Dokumentasi Python & Pustaka (`sqlite3`, `plotly`, `openpyxl`, `Pillow`)** | Pengelolaan database SQLite lokal, grafik interaktif, ekspor Excel 3 sheet, dan kompresi foto struk | `src/database.py`, `src/views/*`, `src/exporters.py` |
