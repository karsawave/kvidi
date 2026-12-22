# Mode longform

Hasilnya paket produksi. Pemilik merekam dan mengedit sendiri, jadi paket harus bisa dipakai tanpa bertanya lagi.

## Susun cerita dulu

1. Tulis satu kalimat janji: "Setelah menonton, penonton bisa ...".
2. Cari titik balik di `bukti/`: asumsi yang salah, error yang menyesatkan, atau keputusan yang diubah. Itu tulang punggung video.
3. Urutkan menjadi masalah, percobaan, kendala, hasil. Tutorial berisi langkah saja bisa digantikan dokumentasi resmi.
4. Panjang mengikuti isi. Jangan menambah bagian demi durasi, karena penonton yang pergi merugikan jam tonton.

Janji judul harus terlihat dalam 15 detik pertama. Tiap chapter menjawab satu pertanyaan dan membuka pertanyaan berikutnya.

Tulis dulu `naskah.md` dengan format adegan di `references/shorts.md`, karena itu yang disetujui pemilik dan diperiksa gerbang. `package.py` menurunkan `naskah-av.md` dan `shot-list.md` dari sana, jadi jangan menulisnya sendiri.

## Adegan di storyboard

- Yang direkam pemilik memakai `template: "rekam"` dengan `visual` (apa yang terlihat, cukup rinci untuk langsung direkam) dan `setup` (alat atau layar yang dipakai). `assets` kosong, `sumber` menunjuk bukti.
- Wajib ada tepat satu `title`, `lower-third`, dan `end-card`, dan minimal satu `chapter-card`. Isinya hanya `layar`, tanpa `suara`.
- `title` diletakkan setelah hook. Bingkai di `end-card` adalah tempat video dan tombol subscribe dari End screen YouTube.

## naskah-av.md

```markdown
### 02:10 Kenapa sertifikatnya gagal

| Visual | Audio |
|---|---|
| Rekaman terminal, log Traefik, sorot baris `acme: error` | Saya kira DNS-nya salah. [jeda] Ternyata bukan. |
| Wajah pemilik, shot 4 | Ini bagian yang bikin saya buang dua jam. |
```

- Pembuka, opini, dan kesimpulan memakai `suara: rekaman`. Langkah teknis boleh `tts`.
- Waktunya perkiraan dari jumlah kata. Cocokkan chapter di `metadata.md` setelah video diedit.
- Tiap baris Visual bisa direkam atau sudah ada di `bukti/`. "Ilustrasi jaringan" bukan visual yang bisa direkam.

## shot-list.md

Kelompokkan per setup, bukan per urutan video, supaya pemilik tidak bolak-balik memasang alat:

```markdown
## Setup: rekam layar, terminal font 20
- [ ] 3. Log error Traefik, jalankan `docker logs traefik` (02:10)
- [ ] 7. Perintah perbaikan sampai status 200 muncul (05:40)
```

## Isi out/

`naskah-av.md`, `shot-list.md`, `intro.mp4` (maksimal 5 detik), `chapter-XX.mp4` (3 detik), `end-card.mp4` (20 detik), `lower-third.mov` (ProRes 4444 dengan alpha, 5 detik), `thumbnail.jpg`, `metadata.md`, dan `checklist-upload.md`.

Intro dipasang setelah hook, bukan di detik pertama.

## Turunan Shorts

Usulkan 1 sampai 3 momen yang bisa berdiri sendiri. Tiap momen punya masalah dan hasil yang berbeda, karena varian dari potongan yang sama dihitung konten berulang.
