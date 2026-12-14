# Design Contract — Belajar CPNS SKD (Light Dashboard + Blue 3D Folder Edition)

Kontrak desain ini memadukan struktur dashboard Onlook (menu bar atas, jendela preview interaktif Grid/Detail, ringkasan statistik, log aktivitas, katalog paket, workspace CAT, pembahasan, FAQ, dan footer) dengan **mode terang murni**, ikon **folder 3D biru** khas `Side Folder Feature Card.html`, serta **radius sudut presisi (`6px–10px`)** tanpa kartu membulat berlebihan.

## 1. Palet Warna (Mode Terang Saja)

- `--bg-canvas`: `#ffffff`
- `--bg-section-alt`: `#f8fafc`
- `--bg-section-deep`: `#f1f5f9`
- `--bg-card`: `#ffffff`
- `--bg-muted`: `#f1f5f9`
- `--border-hairline`: `#e2e8f0`
- `--border-strong`: `#cbd5e1`
- `--text-primary`: `#09090b`
- `--text-secondary`: `#475569`
- `--text-muted`: `#64748b`

### Aksen Utama & Folder Biru
- `--primary`: `#2563eb`
- `--primary-hover`: `#1d4ed8`
- `--primary-soft`: `rgba(37, 99, 235, 0.08)`
- `--folder-front`: `#2563eb` (Folder 3D biru utama)
- `--folder-back`: `#1d4ed8`
- `--success`: `#15803d` (`#dcfce7` latar)
- `--warning`: `#b45309` (`#fef3c7` latar)
- `--danger`: `#b91c1c` (`#fee2e2` latar)
- `--live-accent`: `#e11d48` (Indikator sesi aktif)

## 2. Tipografi & Geometri Presisi

- Sans: `system-ui, -apple-system, BlinkMacSystemFont, 'Plus Jakarta Sans', 'Segoe UI', Roboto, sans-serif`
- Mono: `ui-monospace, 'SF Mono', 'JetBrains Mono', Menlo, Consolas, monospace` (`font-variant-numeric: tabular-nums`)
- **Geometri Anti-Slop (Tanpa Radius Berlebihan):**
  - `--radius-card`: `10px` (kartu paket, jendela dashboard, panel soal, modal, tabel riwayat)
  - `--radius-inner`: `6px` (tombol, opsi jawaban, input pencarian, tab filter, sub-kartu)
  - `--radius-nav`: `6px` (sel nomor soal & badge)

## 3. Aturan Konsistensi

- Seluruh aplikasi hanya menggunakan mode terang (`color-scheme: light`), tanpa toggle mode gelap atau kartu dark-glass.
- Kartu paket soal menampilkan ikon folder 3D biru (`.ui-sf`) dengan animasi dokumen halus saat hover.
- Semua target sentuh minimal `44px` dan bebas overflow horizontal hingga lebar `<= 390px`.
