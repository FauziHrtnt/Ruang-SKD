# Ruang-SKD — Aplikasi Latihan & Simulasi CAT CPNS

**Ruang-SKD** adalah aplikasi latihan soal SKD CPNS (**TWK, TIU, dan TKP**) yang berjalan langsung di komputer Anda (**100% offline / lokal**), lengkap dengan:
- **25 paket soal** (**1.837 soal asli**), terdiri dari 10 paket Simulasi SKD lengkap dan 15 paket HOTS per subtes.
- **Mode Simulasi CAT** dengan penghitung waktu mundur, navigasi nomor soal, tombol *Ragu-ragu*, serta perhitungan **Passing Grade** resmi (`TWK >= 65`, `TIU >= 80`, `TKP >= 166`).
- **Mode Belajar** untuk mengecek jawaban dan membaca pembahasan secara langsung per nomor soal.
- **Ilustrasi Diagram Visual (SVG)** pada soal matematika & deret (panah lompatan deret, garis bilangan, diagram skala, perbandingan, dan alur hitungan).
- **Riwayat Pengerjaan Otomatis** yang tersimpan aman di komputer Anda sendiri.

---

## Cara Menggunakan (Sangat Mudah — Tanpa Perlu Bisa Coding)

Anda **tidak perlu memasang bahasa pemrograman atau aplikasi tambahan apa pun** di Windows.

### Langkah 1 — Unduh / Buka Folder Proyek
Pastikan seluruh isi folder proyek sudah diekstrak di satu folder (berisi `Mulai Ruang-SKD.cmd`, `ruang-skd.exe`, folder `data`, dan folder `static`).

### Langkah 2 — Jalankan Aplikasi
1. Klik dua kali (**double-click**) file **`Mulai Ruang-SKD.cmd`**.
2. Akan muncul jendela hitam (*Command Prompt*), lalu browser (Chrome / Edge) Anda akan **terbuka otomatis** ke alamat:
   `http://127.0.0.1:3000`
3. *(Alternatif)* Anda juga bisa langsung klik dua kali **`ruang-skd.exe`**, lalu buka browser dan ketik `http://127.0.0.1:3000`.

> **Penting:** Biarkan jendela hitam (*Command Prompt*) tetap terbuka selama Anda belajar (boleh di-*minimize*).

### Langkah 3 — Mulai Belajar
- Pilih **Simulasi CAT** jika ingin latihan seperti ujian sungguhan dengan timer.
- Pilih **Mode Belajar** jika ingin santai belajar sambil klik **Cek Jawaban & Pembahasan** di tiap soal.
- Buka menu **Riwayat** di bagian atas kapan saja untuk melihat skor sebelumnya dan mengulang pembahasan soal yang masih salah.

### Cara Menutup Aplikasi
Setelah selesai belajar, tutup tab browser lalu **tutup jendela hitam (`Mulai Ruang-SKD`)** atau tekan `Ctrl + C`. Semua riwayat nilai Anda sudah tersimpan otomatis di `data/cpns.db`.

---

## Pertanyaan Umum (Troubleshooting)

1. **Muncul peringatan biru "Windows protected your PC" (SmartScreen)?**
   Klik **More info** (Info selengkapnya), lalu klik **Run anyway** (Tetap jalankan). Peringatan ini wajar muncul pada file `.exe` lokal yang tidak bertanda tangan komersial.
2. **Browser tidak terbuka otomatis?**
   Buka browser Anda secara manual (Chrome, Edge, atau Firefox), lalu ketik di kolom alamat: `http://127.0.0.1:3000` dan tekan Enter.
3. **Muncul pesan gagal membuka port 3000?**
   Artinya **Ruang-SKD** sudah sedang berjalan di jendela lain. Cukup buka `http://127.0.0.1:3000` di browser, atau tutup jendela Ruang-SKD yang lama terlebih dahulu.

---

## Untuk Pengembang (Opsional)

Dibangun dengan **Rust (`axum` + `rusqlite`)** dan **Vanilla JS modular** tanpa bundler.

```powershell
# Menjalankan unit & HTTP integration test
cargo test

# Menjalankan dari source code
cargo run

# Membangun ulang executable rilis (ruang-skd.exe)
cargo build --release
Copy-Item -Force target\release\belajar-cpns.exe .\ruang-skd.exe
```

---

## Hak Cipta & Lisensi

Copyright © 2026 **Fauzi Hartanto**.  
Kode sumber aplikasi ini dilisensikan di bawah **MIT License** — lihat berkas [LICENSE](LICENSE) untuk detail lengkap.

