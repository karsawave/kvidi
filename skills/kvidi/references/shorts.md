# Mode shorts

Satu Shorts menjawab satu pertanyaan sampai tuntas, lalu memberi alasan untuk menonton video panjangnya. Untuk tujuan `umum` tanpa video panjang, arahkan ke langkah berikutnya, misalnya mencoba produknya. Jawaban yang sengaja dipotong membuat penonton merasa ditipu.

## Struktur

| Bagian | Waktu | Isi |
|---|---|---|
| Hook | 0 sampai 3 detik | Hasil atau masalah nyata terlihat di layar, bukan hanya diucapkan |
| Percobaan | sampai sekitar 60% | Dugaan awal yang ternyata salah, lalu apa yang dicoba dan kendalanya |
| Hasil | sampai sekitar 90% | Bukti bahwa masalah selesai, ditahan minimal 1,5 detik |
| Arah | sisanya | Satu kalimat menuju `related_video` yang menyebut isi lanjutannya |

Dugaan awal adalah tebakan yang masuk akal dan diperlihatkan gagal di layar, misalnya "Saya kira DNS" lalu log yang membantahnya. Tulis hanya kalau pemilik benar-benar mengalaminya dan buktinya ada di `bukti/`. Kalau tidak ada, langsung ke percobaan.

Durasi mengikuti isi, maksimal 58 detik.

## Format naskah.md

```markdown
---
slug: traefik-homelab
channel: homelab
mode: shorts
status: draft
approved_by:
---

## s01
narasi: Semua app di homelab saya dulu dibuka pakai nomor port. [jeda]
layar: Port 8096? 3000? 9443?
bukti: bukti/bookmark-lama.png
suara: rekaman
gaya: agak malu mengakui

## s02
narasi: Sekarang cukup ketik namanya.
layar:
bukti: bukti/traefik-dashboard.png
suara: tts
gaya: santai, puas
```

Format ini dipakai semua mode. Yang diucapkan ada di `narasi`, dan berkas di `bukti` pindah ke `assets` atau `sumber` di storyboard. `bukti` juga boleh memuat URL, dipisah koma dan spasi, asalkan tercatat di `referensi.md` (`references/sumber.md`).

`layar` boleh kosong. Kalau gambar sudah jelas, teks tambahan hanya mengganggu.

## Layar

- 1080x1920. Template menaruh teks di area yang bebas tombol di TikTok, Reels, dan Shorts: y 288 sampai 1248, x 120 sampai 888.
- Caption maksimal 2 baris, 24 karakter per baris.
- Screenshot desktop di-zoom ke bagian yang dibahas. Layar penuh 16:9 di video vertikal tidak terbaca di HP.

## Contoh arah ke video panjang

- Kurang: "Tonton video lengkapnya di channel saya."
- Baik: "Cara pasang HTTPS-nya tanpa buka port ada di video terkait."
