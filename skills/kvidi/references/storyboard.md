# storyboard.json

```json
{
  "channel": "homelab",
  "format": "shorts",
  "slug": "traefik-homelab",
  "judul": "Semua App Homelab Pakai Domain Sendiri",
  "outline": ["lupa nomor port", "pasang Traefik", "buka lewat nama"],
  "related_video": "https://youtu.be/<id video panjang>",
  "scenes": [
    {
      "id": "s01",
      "template": "screenshot-zoom",
      "suara": "tts",
      "gaya": "lega setelah dua jam buntu",
      "audio": "audio/s01.wav",
      "jeda_setelah": 0.3,
      "text": "Sekarang cukup ketik namanya.",
      "layar": "",
      "assets": ["bukti/dashboard.png"],
      "sumber": [],
      "zoom": { "x": 120, "y": 340, "w": 800, "h": 450 },
      "redact": [{ "x": 40, "y": 60, "w": 300, "h": 28 }],
      "aman": true
    }
  ]
}
```

| Isian | Aturan |
|---|---|
| `channel` | Sama dengan `channel` di `brief.yaml`, yaitu kunci di `channels.json` |
| `related_video` | URL video panjang YouTube. Wajib untuk Shorts bertujuan `monetisasi` |
| `format` | Sama dengan `mode` di `brief.yaml` |
| `judul`, `outline` | Dibandingkan dengan `published.json` supaya konsep tidak berulang |
| `template` | `kinetic-text`, `screenshot-zoom`, `code`, `terminal`, `rekam`, `demo-clip`, `kutipan`, 3D: `judul-3d`, `alur-3d`, `angka-3d`, 2D: `simulasi-2d`, atau kemasan: `title`, `chapter-card`, `lower-third`, `end-card` |
| `label` | Untuk `alur-3d`: 3 sampai 6 nama kotak berurutan, maksimal 16 karakter, tiap kata harus ada di `text` atau `layar` adegan itu |
| `batang` | Untuk `angka-3d`: 2 sampai 4 `{"label": "Sebelum", "nilai": 45, "teks": "45 dtk"}`. Batang terakhir berwarna aksen. Wajib punya `sumber` |
| `simulasi` | Untuk `simulasi-2d`, lihat `references/simulasi.md`. Wajib punya `sumber`, kecuali grafik dari CSV pemilik |
| `potongan`, `stabilo` | Untuk `kutipan` (khusus Shorts). `sumber` berisi tepat satu URL, dan teksnya diambil dari `kutipan` di `referensi.md`. `potongan` memilih bagian yang sama persis, wajib kalau kutipannya lebih dari 160 huruf. `stabilo` opsional: `{"teks": "walls absorb", "pada": "dinding"}`. `teks` harus muncul tepat sekali di kutipan yang tampil. Tanpa `pada`, stabilo tampil sejak awal |
| `baris`, `sorot` | Untuk `code` dan `terminal`: `baris` berisi `[awal, akhir]` (maksimal 14 baris, 40 kolom), `sorot` berisi nomor baris, atau `{"baris": 4, "pada": "label", "nada": "salah"}`. `nada` opsional: `salah` atau `benar`, tampil sebagai warna dan tanda, dan membuat batasnya 38 kolom. Baris terminal berawalan `$ ` tampil sebagai perintah |
| `visual`, `setup` | Untuk `rekam` di video panjang, lihat `references/longform.md` |
| `thumbnail` | Di tingkat atas: `{"aset": "bukti/x.png", "teks": "Tanpa nomor port", "redact": [], "aman": true, "zoom": {...}}`. Teks maksimal 4 kata, `zoom` opsional |
| `zoom` | Bagian gambar yang dibesarkan, dalam piksel gambar asli. Satu kotak, atau daftar 1 sampai 3 kotak yang dilewati berurutan |
| `pada` | Di kotak `zoom` dan di `sorot`: kata atau potongan kalimat di `text` yang memicu gerakannya. Harus muncul tepat sekali. Wajib untuk kotak `zoom` kedua dan ketiga. Tanpa `pada`, zoom mulai di awal adegan dan sorotan menyala sejak awal |
| `efek` | Khusus Shorts, opsional, maksimal satu per adegan: `{"berkas": "bukti/klik-kabel.wav", "pada": "colok"}`. Suara asli pemilik yang berbunyi di kata itu, lebih pelan dari ucapan. Hening di awal rekaman dibuang |
| `jeda_setelah` | 0,1 bersambung, 0,3 normal, 0,6 sampai 1,0 sebelum hasil |
| `durasi` | Hanya untuk kartu tanpa narasi, dalam detik |
| `suara` | `rekaman` atau `tts`. `tanpa` hanya untuk mode demo dan tutorial, dan wajib punya `layar` |
| `text`, `layar` | Sama dengan `narasi` dan `layar` di naskah yang disetujui |
| `assets` | Yang tampil di layar, harus dari `bukti/` |
| `sumber` | Berkas `bukti/` atau URL yang membenarkan kalimat tanpa ditampilkan. URL wajib tercatat di `referensi.md` |
| `redact` | Piksel pada gambar asli. Satu gambar per adegan kalau ada kotak. Tulis `[]` kalau tidak ada |
| `aman` | `true` hanya setelah asetnya dilihat |

- Contoh kutipan: `{"id": "s04", "template": "kutipan", "suara": "tts", "text": "Dokumentasinya bilang dinding menyerap sinyal.", "layar": "", "sumber": ["https://contoh.id/data"], "potongan": "walls absorb more of the signal", "stabilo": {"teks": "absorb more", "pada": "menyerap"}}`
- Contoh zoom bertahap: `"zoom": [{"x": 0, "y": 0, "w": 800, "h": 450}, {"x": 40, "y": 300, "w": 400, "h": 225, "pada": "satu label"}]`
- Detik `pada` dicari di audionya, di komputer ini, untuk TTS dan rekaman. Pemakaian pertama mengunduh model sekitar 464 MB. Kalau ucapannya tidak cocok dengan `text`, adegannya lebih dari 30 detik, atau modelnya tidak bisa diunduh, `render.py audio` memberi peringatan dan memakai perkiraan yang bisa meleset 2 detik: perbaiki sebabnya, atau periksa waktunya di pratinjau. Jarak antar langkah zoom minimal 0,7 detik, dan terlalu dekat ditolak `render.py audio`.
- Kartu kemasan dan adegan 3D boleh tanpa bukti dan tanpa narasi, tetapi angka di dalamnya tetap butuh `sumber`.
- Adegan 3D maksimal 6 detik. Pakai hanya untuk yang tidak bisa direkam: alur data, perbandingan angka, judul pembuka.
  - `judul-3d`: teks dari `layar`, maksimal 3 baris x 14 karakter. Di video panjang menggantikan `title` sebagai `out/intro.mp4`.
  - `alur-3d`: kotak bersusun ke bawah (Shorts) atau berderet (16:9), panah, dan satu titik yang berjalan dari awal ke akhir.
  - `angka-3d`: batang yang tumbuh beserta angkanya.
  - Di video panjang, `alur-3d` dan `angka-3d` menjadi `out/3d-<id>.mp4` (lama dari `durasi`, bawaan 5 detik) untuk disisipkan pemilik.
  - Contoh: `{"id": "s03", "template": "alur-3d", "suara": "tts", "text": "Browser ke Traefik, lalu ke app.", "layar": "", "label": ["Browser", "Traefik", "App"]}`
- Adegan pertama bukan kartu kemasan, kecuali di mode tutorial. Tutorial hanya memakai `demo-clip` dan `chapter-card`.
- `kutipan` wajib bernarasi dan tidak memakai `layar`. Penerbit dan tanggal dicek selalu tampil.
- `kinetic-text` dan `end-card` wajib punya `layar`. `screenshot-zoom`, `code`, dan `terminal` wajib punya satu berkas di `assets`.
- `music` (opsional, di tingkat atas) menunjuk berkas di `music/`. Hasilnya dua video: versi YouTube bermusik dan versi tanpa musik untuk platform lain.
- Yang sudah bisa dirender: `kinetic-text`, `screenshot-zoom`, `code`, `terminal`, `end-card`, `kutipan`, `simulasi-2d`, dan ketiga template 3D untuk Shorts, serta semua kemasan dan template 3D untuk video panjang.
- Berkas teks yang tampil di layar dan berisi password, token, email, atau data pribadi lain (nomor HP, NIK, NPWP, nomor kartu, IP publik) ditolak. Buat salinan di `bukti/` dengan nilai `<disembunyikan>`.
