# Metadata dan paket upload

## Batas

| Item | Batas |
|---|---|
| Judul | Maksimal 70 karakter |
| Deskripsi | Maksimal 5.000 karakter |
| Tag | Total maksimal 500 karakter |
| Chapter | Mulai 00:00, minimal 3, tiap chapter minimal 10 detik |
| Thumbnail | 1280x720 JPG di bawah 2 MB, maksimal 4 kata |

## Format metadata.md

`validate.py` membaca nama bagian ini persis:

```markdown
## Judul
Semua App Homelab Pakai Domain Sendiri

## Janji terjawab
05:40

## Teks thumbnail
Tanpa nomor port

## Deskripsi
Isi yang disalin ke YouTube, termasuk baris chapter seperti 00:00 Masalah

## Tag
traefik, homelab, reverse proxy
```

`Janji terjawab` berisi waktu atau id adegan, misalnya `s04`.

## Judul

Tulis 5 judul dan pilih satu. Judul memuat kata kunci dari G1 dan hasil yang spesifik. Catat di `Janji terjawab` kapan janjinya terbukti. Kalau tidak ada, judulnya diganti.

- Kurang: "Cara Setting Traefik Terbaru 2026 Lengkap"
- Baik: "Semua App Homelab Pakai Domain Sendiri Tanpa Buka Port"

- Kurang: "5 Fakta Unik WiFi yang Jarang Diketahui"
- Baik: "WiFi Saya Hilang di Tembok Ketiga"

Judul yang bisa dipasang di video channel lain ditulis ulang.

## Thumbnail

Teks thumbnail tidak mengulang judul. Pakai satu gambar dari `bukti/` dengan satu fokus, lalu cek pada lebar 200 px. Video game: tanpa kekerasan grafis.

## Deskripsi

1. Dua kalimat pertama: masalah dan hasil, karena hanya bagian ini yang terlihat sebelum dibuka.
2. Chapter.
3. Link ke konfigurasi dan video terkait.
4. "Sumber:" lalu semua URL di `sumber` pada storyboard, satu per baris dengan judulnya. G6 menolak kalau ada yang kurang.
5. Link affiliate kalau ada, dengan kalimat pengungkapan **tepat di atasnya**: "Link di bawah adalah link affiliate. Saya mendapat komisi kalau kamu membeli lewat link ini, tanpa biaya tambahan."

## checklist-upload.md

Dibuat oleh `package.py` dari bagian 7 `references/monetisasi.md`. Bentuknya kurang lebih:

```markdown
- [ ] Penonton: Tidak untuk anak (cek per video untuk game atau video yang menyasar anak)
- [ ] AI use: Tidak (Ya kalau ada suara AI bawaan, musik AI, atau adegan realistis AI)
- [ ] Promosi berbayar: sesuai sponsor
- [ ] Video terkait dipasang (Shorts)
- [ ] Judul, deskripsi, tag, dan chapter disalin dari metadata.md
- [ ] Thumbnail terpasang
- [ ] Setelah terbit: tambahkan ke published.json
```
