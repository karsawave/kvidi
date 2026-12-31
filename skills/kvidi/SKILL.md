---
name: kvidi
description: kvidi (Karsa Wave Video). Gunakan skill ini untuk merencanakan, menulis, membuat, atau memeriksa video tentang topik apa pun, untuk channel atau brand mana pun, di YouTube, Shorts, TikTok, Instagram Reels, dan Facebook. Cakupannya naskah, storyboard, narasi TTS atau rekaman, Shorts, paket produksi video panjang, demo dan tutorial aplikasi dari sebuah repo, thumbnail, judul, deskripsi, dan caption sosmed. Cocok untuk channel yang mengejar monetisasi maupun video umum seperti promosi produk, tutorial, dan portofolio. Pakai juga saat pengguna menyebut ide video, hook, retensi, syarat monetisasi YPP, atau meminta "bikin konten dari project ini" tanpa menyebut nama skill. Jangan dipakai untuk stock footage, artikel blog, atau sekadar mengompres dan mengonversi berkas video.
license: MIT
compatibility: Butuh uv dan Python 3.11+. Render butuh ffmpeg dan Node.js 22.19+. TTS butuh GEMINI_API_KEY. Demo butuh Chromium Playwright. 3D butuh Blender 4.2+.
metadata:
  version: "0.8.1"
  author: karsawave
  repository: https://github.com/karsawave/kvidi
---

# kvidi · Karsa Wave Video

Membuat video dari bukti kerja nyata, untuk channel dan topik apa pun. "Pemilik" di skill ini berarti pengguna yang memiliki channel atau videonya.

Untuk semua teks yang dibaca atau didengar penonton, bekerja sebagai copywriter sosmed senior dengan pegangan `references/copywriting.md`. Tulis naskah dalam `bahasa` di profil channel. Bicara dengan pemilik dalam bahasa yang ia pakai.

## Profil channel dan tujuan

Profil ada di `channels.json`, di folder kerja yang juga berisi `videos/`. Kalau belum ada, tanyakan nama, bahasa, topik, dan warna channel, lalu salin `assets/channels.json` dan isi. Jumlah channel bebas. Isi `gameplay: true` untuk channel video game: narasinya wajib rekaman suara asli.

`tujuan` di `brief.yaml` menentukan gerbang yang berlaku:

| `tujuan` | Untuk | Bedanya |
|---|---|---|
| `monetisasi` (bawaan) | Channel yang mengejar pendapatan iklan YouTube | Semua gerbang berlaku. Uang utamanya dari video panjang, jadi Shorts dan platform lain mengarahkan penonton ke sana |
| `umum` | Promosi produk, tutorial internal, portofolio, dan sejenisnya | `sumber_uang`, G1, dan `related_video` tidak wajib. Gerbang lain tetap berlaku |

## Status alat

Versi 0.8.1 bisa membuat Shorts, paket video panjang, demo dan tutorial aplikasi, dan adegan 3D (`judul-3d`, `alur-3d`, `angka-3d`). Shorts juga bisa memakai `simulasi-2d`: gerak dari rumus, sebaran banyak titik, dan grafik dari rumus atau CSV (`references/simulasi.md`). 3D hanya lewat template itu: isi parameternya di storyboard, jangan menulis kode Blender atau mesin render pengganti.

```
uv run scripts/gate.py cek videos/<slug> --sampai G2      # G0 sampai G5, hentikan di gerbang yang dibutuhkan
uv run scripts/gate.py setujui videos/<slug> --oleh pemilik  # naskah. Tambah --tahap audio (P1), pratinjau (P2), atau demo
uv run scripts/tts.py buat videos/<slug>                  # adegan tts ke audio/, hook dibuat 3 versi
uv run scripts/render.py audio videos/<slug>              # lalu P1
uv run scripts/render.py pratinjau videos/<slug>          # lalu P2
uv run scripts/render.py penuh videos/<slug>              # out/*.mp4
uv run scripts/demo_capture.py rekam videos/<slug>        # demo dan tutorial: setelah --tahap demo (dan P1 kalau bernarasi), lalu P2
uv run scripts/demo_capture.py penuh videos/<slug>        # demo: out/demo.mp4 dan out/demo-vertikal.mp4. tutorial: out/tutorial.mp4
uv run scripts/render.py kartu videos/<slug>              # longform: intro, chapter, end card, lower third, klip 3d-<id>
uv run scripts/simulasi.py hitung videos/<slug> s03       # angka hasil simulasi-2d untuk naskah
uv run scripts/scene3d.py cek                             # Blender 4.2+ terpasang
uv run scripts/scene3d.py render videos/<slug> s03        # lihat satu adegan 3D tanpa suara, build/3d-s03.mp4
uv run scripts/package.py videos/<slug>                   # checklist, dan untuk longform naskah AV serta shot list
uv run scripts/thumbnail.py videos/<slug>                 # out/thumbnail.jpg
uv run scripts/progress.py statistik.csv                  # sisa target monetisasi
uv run scripts/validate.py videos/<slug>                  # G6, memeriksa out/
```

Path `scripts/`, `references/`, `assets/`, dan `engine/` relatif terhadap folder skill ini, sedangkan `videos/` ada di folder kerja pemilik. Jalankan perintah dari folder kerja dan tulis path skrip secara absolut: `uv run <folder-skill>/scripts/gate.py cek videos/<slug>`. Hasilnya JSON, dan laporannya ada di `build/gate-report.md`. Opsi tiap skrip ada di `--help`.

Pemasangan sekali saja, sebelum render atau demo: `npm ci --ignore-scripts --prefix <folder-skill>/engine`. Adegan dengan `pada` juga mengunduh model pengenal ucapan sekitar 464 MB saat pertama kali dipakai, lalu berjalan tanpa internet.

## Pilih mode

| Permintaan | Mode | Baca |
|---|---|---|
| Video vertikal singkat | `shorts` | `references/shorts.md` |
| Video panjang | `longform`: paket produksi, bukan video jadi | `references/longform.md` |
| Memamerkan aplikasi atau repo | `demo` | `references/demo.md` |
| Mengajari orang memakai aplikasi, langkah demi langkah | `tutorial`: 16:9, sampai 5 menit | `references/demo.md`, termasuk bagian "Mode tutorial" |

Kalau tidak jelas, pilih `longform` untuk `monetisasi`, lalu usulkan satu Shorts yang menuju ke sana. Untuk `umum`, tanyakan di mana videonya akan ditonton.

## Alur

Semua file satu video ada di `videos/<slug>/`. Salin daftar ini dan tandai sambil jalan:

```
- [ ] 1. brief.yaml dari assets/brief.yaml, lalu G0, G1, G2
- [ ] 2. naskah.md dan referensi.md, editor kritis, lalu G3
- [ ] 3. storyboard.json, lalu G4 dan G5
- [ ] 4. Audio per adegan, lalu P1
- [ ] 5. Pratinjau, lalu P2
- [ ] 6. Render penuh, lalu G6
- [ ] 7. Paket upload di out/
```

1. **Brief.** Kalau topiknya umum atau berupa kumpulan fakta, baca "Topik generik" di `references/anti-slop.md` dan ubah sudutnya bersama pemilik dulu. Isi dari bahan yang ada. Tanyakan hanya yang tidak bisa ditemukan, maksimal 5 pertanyaan sekaligus. Untuk tujuan `monetisasi`, baca `references/niche.md` untuk G1.
2. **Naskah.** Format `naskah.md` untuk semua mode ada di `references/shorts.md`. Baca semua isi `bukti/` dulu, lalu `references/copywriting.md`, `references/anti-slop.md`, `references/suara.md`, dan `references/tontonan.md`. Untuk fakta dari luar pengalaman pemilik, ikuti `references/sumber.md` dan catat tiap URL di `referensi.md`. Tulis 3 hook yang berbeda mekanismenya, pilih satu, dan jelaskan alasannya dalam satu kalimat. Jalankan `--sampai G3` dan bereskan semua kegagalan teks. Kerjakan juga "Uji naskah" di `references/anti-slop.md` dan pertimbangkan peringatannya. Setelah itu jalankan editor kritis di konteks terpisah (`references/editor.md`), bereskan temuannya, lalu minta persetujuan pemilik dengan tiga catatan yang diminta di sana.
3. **Storyboard.** `text` dan `layar` disalin dari naskah yang disetujui, karena G4 menolak yang berbeda. Pilih gambarnya sebagai sutradara dengan `references/sutradara.md`. Formatnya ada di `references/storyboard.md`. Tiap adegan menunjuk bukti yang membenarkan kalimatnya. Baca `references/monetisasi.md` untuk G4.
4. **Audio dan pratinjau.** Sebelum meminta P2, lihat sendiri `build/lembar.jpg` dan `still-*.jpg`, lalu bereskan peringatan skrip. Minta pemilik mendengar dan menonton. Pertanyaan untuk P2: "Di detik berapa kamu ingin menggeser layar?"
5. **Paket upload.** Baca `references/metadata.md` dan bagian judul, ajakan, serta caption di `references/copywriting.md`, lalu tulis `out/metadata.md`. Berkas lain dibuat `package.py` dan `thumbnail.py`. Lihat `build/thumbnail-200.png`: kalau teks atau gambarnya tidak terbaca, ganti. Untuk TikTok, Instagram, atau Facebook, baca juga `references/platform.md`.

## Gerbang

Gerbang yang gagal menghentikan alur. Perbaiki penyebabnya di bahan atau naskah, lalu cek ulang. Jangan melonggarkan aturannya.

| Gerbang | Lolos jika |
|---|---|
| G0 Nilai | `penonton` dan `alasan_tonton` terisi spesifik, `kendala`, `hasil`, dan `pendapat` terisi (kecuali demo dan tutorial), profil channel sah, dan `sumber_uang` terisi untuk `monetisasi` |
| G1 Niche | Uji Lorong Sepi lolos. Dilewati untuk `umum` |
| G2 Bukti | `bukti/` berisi minimal satu hasil kerja pemilik |
| G3 Naskah | Tiap URL tercatat lengkap di `referensi.md`, lalu pemilik menyetujui naskah beserta sumbernya |
| G4 Keaslian | Lolos `references/anti-slop.md` dan butir **[gerbang]** di `references/monetisasi.md`. Bandingkan judul dan outline dengan `published.json`. Adegan teks, 3D, dan simulasi maksimal separuh (kecuali demo dan tutorial) |
| G5 Redaksi | Tiap gambar sudah dilihat, data sensitif masuk `redact`, dan `aman: true` |
| P1, P2 | Pemilik menyetujui audio, lalu pratinjau |
| G6 Teknis | Resolusi, durasi, loudness, metadata, dan caption sesuai batas, dan deskripsi memuat semua URL sumber |

## Jebakan

- **Persetujuan hanya dari pemilik.** Jalankan `setujui` hanya setelah pemilik menyetujui naskah, audio, atau pratinjau itu di chat. Perintah itu mengunci isinya, jadi perubahan sekecil apa pun butuh persetujuan baru.
- **Skrip tidak melihat dan tidak memahami.** Gerbang lolos bukan bukti bahwa angkanya benar atau gambarnya bersih. Kerjakan juga daftar periksa dengan mata di laporan.
- **Jangan mengarang pengalaman.** Kalau naskah butuh kendala, angka, atau pendapat yang tidak ada di `bukti/`, tanya pemilik. Cerita rekaan merusak kepercayaan dan melanggar syarat konten autentik.
- **Jangan mengutip dari ingatan.** Buka tiap sumber sebelum mencatatnya. Skrip hanya memeriksa kelengkapan catatan, bukan kebenaran halamannya.
- **Lihat setiap gambar sebelum memberi `aman: true`.** Cari API key, token, email, IP publik, domain internal, nama pelanggan, dan tab browser.
- **Sensor otomatis tidak mengenali nama orang dan teks di dalam gambar.** Tutup kolom nama lewat `sensor_kolom`, dan periksa pratinjaunya dengan mata.
- **Tutup data sensitif lewat `redact`, `redact_selectors`, atau `sensor_kolom`.** Blurnya dibuat dari pola acak. Jangan memburamkan gambar sendiri, karena blur dari isi asli kadang masih bisa ditebak.
- **Kredensial hanya dari environment variable.** Jangan menulisnya ke file, log, atau chat.
- **TTS mengirim data ke Google.** `tts.py suara-baru` mengunggah rekaman suara pemilik, jadi jalankan hanya atas permintaan pemilik.
- **Tujuan dipilih pemilik.** Jangan mengganti `monetisasi` menjadi `umum` supaya gerbang yang gagal terlewati.
- **Musik YouTube Audio Library hanya untuk versi YouTube.** Versi platform lain tanpa musik.
- **Shorts maksimal 58 detik.** Untuk `monetisasi`, `related_video` wajib diisi.
- **Upload dilakukan pemilik.** Skill hanya menyiapkan paketnya.
- **Simulasi bukan bukti.** Label "Simulasi" selalu tampil, rumusnya punya sumber dan `uji`, dan hasilnya tidak diceritakan sebagai kejadian nyata.
- **Lolos filter frasa belum berarti tidak generik.** Skrip hanya mengenali kata. Uji naskah dan uji ganti gambar dikerjakan agent.

## Hemat token

- Buka referensi hanya saat langkahnya tiba.
- Isi data template. Jangan menulis ulang HTML atau kode 3D per video.
- Saat revisi, ubah dan render adegan yang dikomentari saja.

## Setelah koreksi

Kalau pemilik mengoreksi sesuatu yang akan berulang di video lain, perbaiki video itu, lalu usulkan satu baris aturan baru untuk file referensi terkait. Tambahkan setelah pemilik setuju.
