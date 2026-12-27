# Spesifikasi kvidi · Karsa Wave Video

[English](specification.md) · **Bahasa Indonesia**

Dokumen kerja untuk pengembang skill. Panduan pemakaian ada di [README](../README.id.md).

Agent Skill untuk membuat video YouTube, Shorts, TikTok, Reels, dan Facebook untuk channel dan topik apa pun. Bisa dipakai untuk mengejar monetisasi (`tujuan: monetisasi`) atau untuk video umum seperti promosi produk dan tutorial (`tujuan: umum`). Bahan utamanya bukti kerja nyata, dan skill menegakkan aturan niche, monetisasi, serta anti-AI-slop lewat gerbang.

Untuk `monetisasi`, sumber uang utama adalah video panjang YouTube. Shorts dan platform lain mengarahkan penonton ke sana.

## Keputusan yang Sudah Dikunci

| Topik | Keputusan |
|---|---|
| Cakupan | Satu skill untuk channel mana pun. Profil channel milik pengguna, disimpan di luar skill |
| Tujuan | `monetisasi` (bawaan) memakai semua gerbang. `umum` tidak mewajibkan `sumber_uang`, G1, dan `related_video` |
| Platform | Satu render vertikal untuk YouTube Shorts, TikTok, Reels, dan Facebook. Caption, hashtag, dan checklist dibedakan per platform |
| Shorts | Dirender jadi oleh skill |
| Video panjang | Tidak dirender penuh. Skill membuat paket produksi, lalu pemilik merekam dan mengedit sendiri |
| Suara | TTS dengan kloning suara pemilik (calon: Gemini 3.8 Flash TTS, dikunci setelah pemilik menilai sampelnya) atau rekaman asli, dipilih per adegan. Tanpa avatar AI |
| Suara asli | Wajib untuk channel dengan `gameplay: true`. Disarankan untuk pembuka, opini, dan kesimpulan video panjang |
| Tanpa suara | Hanya untuk `demo` dan `tutorial`, dan wajib ada teks penjelasan di tiap langkah |
| Musik | Hanya file dari YouTube Audio Library yang disediakan pemilik. Versi untuk platform selain YouTube dirender tanpa musik |
| Mesin render | CLI HyperFrames (Apache-2.0) dengan versi dikunci. Skill bawaan HyperFrames tidak dipasang |
| 3D | Template Blender yang dijalankan di latar belakang dan diisi lewat JSON. Tanpa Blender MCP |
| Uji Lorong Sepi | Pemilik mengisi data secara manual, lalu skill menghitung hasilnya |
| Upload ke YouTube | Manual oleh pemilik. Skill hanya menyiapkan paket upload |

## Profil Channel

Disimpan di `channels.json`, di folder kerja yang berisi `videos/`. Salin dari `skills/kvidi/assets/channels.json`. Nama dan jumlah channel bebas.

| Isian | Aturan |
|---|---|
| `nama`, `handle` | Tampil di kartu dan end card. `handle` didahulukan kalau diisi |
| `bahasa` | Kode bahasa naskah, misalnya `id`. Filter kata kasar dan frasa klise baru mencakup `id` dan `en` |
| `niche` | Topik channel |
| `warna_dasar`, `warna_aksen` | Format `#RRGGBB`. Warna dasar harus gelap karena teks template putih |
| `suara` | `rekaman`, `tts`, atau keduanya (bawaan) |
| `gameplay` | `true` untuk channel video game: hanya `rekaman`, dan setelan penonton anak dicek per video |

Font yang dibundel di `assets/fonts/` (lisensi OFL): Inter untuk teks, JetBrains Mono untuk kode dan terminal.

## Mode

1. **shorts**: video 1080x1920, dirender penuh dari screenshot, rekaman, teks kinetik, dan narasi.
2. **longform**: paket produksi video panjang (naskah AV, shot list, aset grafis, thumbnail, metadata).
3. **demo**: membaca repo, menyusun skenario demo, merekam app otomatis dengan Playwright, lalu menghasilkan versi 1920x1080 dan 1080x1920.
4. **tutorial**: video petunjuk pemakaian aplikasi, direkam seperti demo. Hanya 1920x1080, maksimal 5 menit, dengan bagian dan nomor langkah.

## Alur dan Gerbang

```
brief.yaml
  -> G0 Nilai
  -> G1 Niche (Uji Lorong Sepi)
  -> G2 Bukti nyata
  -> naskah.md disusun Claude
  -> G3 Naskah disetujui pemilik
  -> storyboard.json
  -> G4 Keaslian dan monetisasi
  -> G5 Redaksi data sensitif
  -> audio per adegan
  -> P1 Audio disetujui pemilik
  -> pratinjau resolusi rendah
  -> P2 Pratinjau disetujui pemilik
  -> render penuh atau capture
  -> G6 Validasi teknis
  -> out/ (paket upload)
```

Gerbang yang gagal menghentikan proses, lalu menulis alasannya ke `build/gate-report.md`.

| Gerbang | Lolos jika |
|---|---|
| G0 Nilai | `brief.yaml` mengisi `penonton` dan `alasan_tonton`, profil channel sah, `kendala`, `hasil`, dan `pendapat` terisi (kecuali `demo` dan `tutorial`), dan untuk `monetisasi` juga `sumber_uang` (iklan, affiliate, jasa, atau produk) |
| G1 Niche | Dilewati untuk `umum`. `brief.yaml` berisi `autocomplete: ya` dan `lorong-sepi.csv` berisi 10 baris. Lolos jika minimal 5 video berumur lebih dari 12 bulan, ATAU minimal 3 video dari channel di bawah 10.000 subscriber yang views-nya melebihi jumlah subscriber. Gugur jika minimal 7 video dari channel di atas 100.000 subscriber. Aturan gugur mengalahkan aturan lolos |
| G2 Bukti | Folder `bukti/` berisi minimal satu file screenshot, konfigurasi, atau hasil kerja pemilik |
| G3 Naskah | Frontmatter `naskah.md` berisi `status: approved` dan `approved_by: pemilik`. Claude hanya mengisinya setelah pemilik menyetujui di chat. Persetujuan dikunci dengan sidik isi (`approved_sha256`) lewat `gate.py setujui`, jadi gugur kalau isi naskah berubah |
| P1 Audio | Pemilik sudah mendengar `build/audio-preview.wav` dan menyetujuinya |
| P2 Pratinjau | Pemilik sudah menonton `build/preview.mp4` dan menyetujuinya |
| G4 Keaslian | Lihat bagian "Aturan Konten" |
| G5 Redaksi | Tiap aset gambar di storyboard punya daftar `redact` dan bendera `aman: true`. Berkas teks bukti yang berisi rahasia atau data pribadi ditolak. `demo` dan `tutorial` memakai `redact_selectors` dan sensor data sensitif |
| G6 Teknis | Lihat bagian "Validasi Teknis" |

## Aturan Konten (G4)

Sumber lengkapnya ada di `references/monetisasi.md`, `references/niche.md`, `references/anti-slop.md`, dan `references/tontonan.md`.

- Isi utama harus berupa rekaman, screenshot, konfigurasi, atau hasil kerja pemilik sendiri. Template hanya untuk kemasan: title, chapter-card, lower-third, end-card.
- Konsep harus unik. Kemiripan judul plus outline dengan entri di `published.json` (Jaccard token kata) maksimal 0,6.
- Tidak boleh hanya berupa slideshow gambar atau teks bergulir tanpa narasi.
- Tanpa avatar atau persona AI.
- Teks (naskah, caption, judul, deskripsi, tag) tidak mengandung em dash, en dash, elipsis, kata di `references/kata-kasar.txt`, maupun frasa di `references/anti-slop.md`. Data pribadi (lihat "Sensor Data Sensitif") juga ditolak, kecuali nilai di `data_diizinkan`.
- Semua channel: tanpa crack, bypass lisensi, IPTV ilegal, media bajakan, atau cara masuk ke sistem tanpa izin.
- Video game: tanpa kekerasan grafis di thumbnail dan di 15 detik pertama, dan gameplay wajib disertai komentar suara.
- Shorts bertujuan `monetisasi` wajib punya `related_video` (URL video panjang terkait).
- Tiap adegan menunjuk file di `bukti/`, kecuali kartu kemasan dan adegan 3D yang menjelaskan konsep tak terlihat.
- Tiap angka di naskah punya sumber: file bukti atau URL. Tiap URL tercatat di `referensi.md` dengan penerbit, jenis, tanggal dicek, kutipan persis, dan klaim yang didukung (G3 dan G4). Jawaban AI, halaman pencarian, dan Wikipedia ditolak sebagai sumber.
- Teks layar maksimal 6 kata (12 untuk langkah `tutorial`) dan tidak menyalin narasi. Caption dikecualikan.
- Pembuka tanpa salam, logo, atau basa-basi. Hanya `tutorial` yang boleh dibuka dengan `chapter-card`.
- Teks `kutipan` diambil dari `referensi.md`: satu URL per adegan, maksimal 160 huruf, sama persis, dengan penerbit dan tanggal dicek di layar. Batas 6 kata, tanda baca, dan frasa terlarang tidak berlaku untuk isinya, tetapi data pribadi dan kata kasar tetap diperiksa. Khusus Shorts.
- Adegan `kinetic-text`, `kutipan`, 3D, dan `simulasi-2d` maksimal separuh dari semua adegan, kecuali `demo` dan `tutorial`.
- Topik umum atau kumpulan fakta diubah dulu menjadi hal yang diuji, diukur, atau dikerjakan pemilik. Bagian ini dikerjakan agent, tidak diperiksa skrip.

Peringatan (tidak menggagalkan): layar diam terlalu lama, durasi adegan seragam, template sama 3 kali berturut-turut, urutan template sama persis dengan salah satu dari 3 video terakhir di `published.json`, tempo bicara terlalu cepat, narasi tanpa jeda, volume terlalu datar. G3 juga memperingatkan pola "bukan X tapi Y", tiga serangkai, dan panjang kalimat yang seragam.

## Struktur Skill

```
skills/kvidi/
  SKILL.md
  references/
    niche.md              salinan aturan-pilih-niche.md dari project induk
    monetisasi.md         aturan monetisasi YouTube, satu-satunya sumber
    platform.md           syarat monetisasi dan paket untuk TikTok, Instagram, Facebook
    shorts.md             struktur naskah Shorts dan format naskah.md
    simulasi.md           isian simulasi-2d dan aturan kejujurannya
    storyboard.md         isian storyboard.json yang diperiksa gerbang
    longform.md           naskah AV dua kolom, chapter, shot list
    demo.md               cara membaca repo dan menyusun demo.yaml
    suara.md              naskah lisan, jeda, gaya, TTS, dan rekaman
    copywriting.md        cara kerja copywriter: hook, ajakan, caption
    editor.md             editor kritis di konteks terpisah, sebelum G3
    sumber.md             sumber yang layak dan format referensi.md
    sutradara.md          memilih gambar tiap adegan dan meminta rekaman
    tontonan.md           hook, ritme, visual, dan cek pratinjau
    anti-slop.md          uji naskah dan daftar frasa terlarang
    kata-kasar.txt        minimal 50 kata ID dan 50 kata EN
    metadata.md           aturan judul, deskripsi, chapter, tag
  assets/
    brief.yaml            kerangka brief untuk disalin
    channels.json         contoh profil channel untuk disalin
    fonts/
    templates/            shorts.html (Fase 3) dan kartu.html (Fase 4), berisi:
      title  kinetic-text  screenshot-zoom  code  terminal  kutipan
      chapter-card  lower-third  end-card  demo-clip  thumbnail
    blender/              template 3D (Fase 6)
  engine/                 versi HyperFrames dan GSAP yang dikunci (Fase 3)
  scripts/
    gate.py               G0 sampai G5 (Fase 2)
    validate.py           G6 (Fase 2)
    tts.py                naskah ke audio per adegan (Fase 3)
    render.py             storyboard.json ke HyperFrames lalu mp4 (Fase 3)
    waktu_kata.py         detik tiap kata di audio, dipanggil render.py
    thumbnail.py          (Fase 4)
    progress.py           sisa target monetisasi (Fase 4)
    demo_capture.py       demo.yaml ke rekaman app, demo atau tutorial (Fase 5)
    sensor.py, sensor.js  pola data sensitif untuk teks dan halaman yang direkam
    scene3d.py            JSON ke klip Blender (Fase 6)
    simulasi.py           hitungan simulasi-2d
    package.py            naskah AV, shot list, dan checklist upload (Fase 4)
  evals/
    evals.json            uji hasil dengan dan tanpa skill (Fase 7)
    eval_queries.json     uji pemicu description
    files/                bahan untuk evals.json
```

Test ada di `test/` di root repo, di luar skill, supaya tidak ikut terpasang.

## Folder Kerja per Video

```
videos/<slug>/
  brief.yaml
  lorong-sepi.csv        judul,umur_bulan,subscriber,views
  bukti/
  naskah.md
  referensi.md           sumber web beserta kutipan persis, hanya kalau memakai URL
  storyboard.json
  demo.yaml              khusus demo dan tutorial
  audio/s01.wav ...      satu file per adegan
  music/                 opsional
  build/                 file sementara
  out/                   paket upload
channels.json            profil channel pemilik
suara.json               id suara kloning, tidak ikut ke git
statistik.csv            angka YouTube Studio yang diisi pemilik, untuk progress.py
published.json           video terbit (slug, judul, outline, titik turun retensi)
```

## Format storyboard.json

```json
{
  "channel": "homelab",
  "format": "shorts",
  "slug": "traefik-homelab",
  "judul": "Semua App Homelab Pakai Domain Sendiri",
  "outline": ["lupa nomor port", "pasang Traefik", "buka lewat nama"],
  "related_video": "https://youtu.be/XXXXXXXXXXX",
  "music": "music/track.mp3",
  "scenes": [
    {
      "id": "s01",
      "template": "kinetic-text",
      "suara": "rekaman",
      "audio": "audio/s01.wav",
      "jeda_setelah": 0.6,
      "text": "Semua app di homelab bisa punya domain sendiri.",
      "layar": "Tanpa nomor port",
      "sumber": ["bukti/traefik-dashboard.png"],
      "assets": [],
      "redact": [],
      "aman": true
    },
    {
      "id": "s02",
      "template": "screenshot-zoom",
      "suara": "tts",
      "gaya": "lega setelah dua jam buntu",
      "audio": "audio/s02.wav",
      "jeda_setelah": 0.3,
      "text": "Ini dashboard Traefik yang saya pakai.",
      "assets": ["bukti/traefik-dashboard.png"],
      "zoom": { "x": 120, "y": 340, "w": 800, "h": 450 },
      "redact": [{ "x": 40, "y": 60, "w": 300, "h": 28 }],
      "aman": true
    }
  ]
}
```

- `text` adalah narasi dan `layar` adalah teks layar. Keduanya harus sama dengan `naskah.md` yang disetujui.
- `sumber` berisi berkas bukti atau URL yang membenarkan kalimat, tanpa ditampilkan. URL wajib ada di `referensi.md`, yang terkunci bersama naskah saat disetujui, dan di deskripsi (G6).
- `judul` dan `outline` dibandingkan dengan `published.json`, yaitu daftar objek berisi `slug`, `judul`, dan `outline`.

## Mesin Render

1. `render.py` menyusun proyek HyperFrames dari storyboard dan template. Claude mengisi data, tidak menulis ulang template.
2. Durasi adegan sama dengan durasi audio ditambah `jeda_setelah`: 0,1 detik untuk kalimat bersambung, 0,3 normal, 0,6 sampai 1,0 sebelum hasil atau kejutan. Adegan tanpa audio di mode demo mengikuti skenario.
3. `hyperframes check` wajib tanpa error sebelum render.
4. Hasil: H.264 yuv420p 30 fps. File ditulis ke nama sementara dan di-rename setelah proses selesai dengan kode 0.
5. Hanya adegan yang berubah yang dirender ulang saat revisi.
6. Audio: musik 18 dB di bawah suara, turun saat ada ucapan, dan turun 20 dB lagi selama jeda minimal 0,6 detik di antara ucapan. `efek` menambah satu suara asli dari `bukti/` per adegan Shorts sebelum P1, lebih pelan dari ucapan. Loudness dua tahap (ukur, lalu gain linear, limiter hanya untuk puncak) ke I=-14, TP=-1,5. Output AAC 48 kHz stereo 192 kbps.
7. Caption dibakar, maksimal 2 baris, 24 karakter per baris untuk Shorts dan 42 untuk 16:9. Waktunya mengikuti bagian yang diucapkan dengan mendeteksi jeda di audio.
8. Sebelum render penuh: 3 still terpadat, lembar cuplikan satu frame per detik, dan pratinjau resolusi rendah bersuara. Gambar yang diam lebih dari 4 detik dilaporkan dari hasil `freezedetect` pada area di atas caption.
9. `pada` di `zoom` (1 sampai 3 langkah), `sorot`, dan `stabilo` memulai gerakan saat kata itu diucapkan. `waktu_kata.py` menyelaraskan `text` ke audionya (faster-whisper `small`, lokal di CPU), dan hasilnya disimpan di `build/`. Kalau ucapannya tidak cocok, adegannya lebih dari 30 detik, atau modelnya tidak ada, detiknya diperkirakan dari bagian bersuara dan jumlah huruf, dengan peringatan. Cara ini berlaku untuk TTS dan rekaman.

Area teks yang bebas tombol di TikTok, Reels, dan Shorts sekaligus: y 288 sampai 1248, x 120 sampai 888 (sampai 780 di bawah y 840). Angkanya dari pemeriksa HyperFrames.

## Mode Demo

Input `demo.yaml`:

```yaml
base_url: http://localhost:8080
viewport: { width: 1920, height: 1080 }
login:
  user_env: DEMO_USER
  pass_env: DEMO_PASS
redact_selectors: [".user-email", "#api-key"]
steps:
  - goto: /login
  - fill: { selector: "#email", env: DEMO_USER }
  - fill: { selector: "#password", env: DEMO_PASS }
  - click: "button[type=submit]"
  - note: "Dashboard menampilkan ringkasan simpanan anggota."
  - click: "a[href='/laporan']"
  - pause: 1.5
```

- Kredensial hanya dari environment variable. Tidak pernah ditulis ke file atau log.
- Data yang dipakai hanya data seed atau dummy, tidak pernah data asli.
- `redact_selectors` ditutup blur tiruan sebelum halaman pertama digambar, lalu diperiksa ulang setelah tiap langkah. Blur asli tidak dipakai karena isinya kadang masih bisa ditebak.
- Teks diketik dengan jeda 80 ms per karakter supaya terbaca di video.
- Rekaman memakai CDP `Page.startScreencast` (JPEG kualitas 92) dengan timestamp per frame, lalu disusun ulang frame demi frame menjadi 30 fps konstan. Kerapatan piksel diatur lewat `--force-device-scale-factor`, karena screencast mengabaikan pengaturan skala Playwright.
- Log aksi (timestamp, jenis aksi, bounding box, titik baca) dipakai untuk zoom otomatis 1,6x ke area aksi (transisi 0,4 detik) dan potongan vertikal.
- Tampilan seperti rekaman layar penuh macOS, tanpa bodi laptop: bilah menu (Browser, File, Edit, View, History, Window, Help, ikon wifi dan baterai, tanggal-jam saat rekaman), browser yang dimaksimalkan (satu tab berisi judul halaman, tombol navigasi, gembok, path tanpa host), lalu Dock berisi siluet aplikasi programmer (folder, browser, terminal, editor kode, git, database, API), bukan logo produk. Tanpa logo Apple atau nama merek browser. Zoom adalah gerakan kamera, jadi seluruh desktop ikut membesar.
- Kursor berupa panah macOS dengan riak kecil saat klik.
- Teks `note` dan caption punya pita sendiri (putih di atas #14141a pekat), jadi tidak pernah menutupi aplikasi: di bawah Dock untuk 1920x1080, di atas aplikasi untuk 1080x1920, karena bagian bawahnya tertutup tombol dan caption platform. Maksimal 2 baris, 42 atau 26 karakter, dipecah setelah tanda baca atau sebelum kata sambung.
- Aplikasi direkam sekali dengan kerapatan 2,4x (1280 px halaman). Versi 1080x1920 adalah potongan desktop tanpa Dock, selebar 450 px halaman, yang bergeser halus ke area aksi dan menjaganya di atas tombol platform. Kalau tidak ada aksi, potongan diam di posisi terakhir.
- Untuk kolom yang lebih lebar dari potongan, kamera mulai dari tepi kiri kolom dan mengikuti ujung tulisan. Editor dengan textarea tersembunyi, misalnya CodeMirror, memakai kotaknya yang terlihat. Kursor berhenti di bawah tulisan.
- Agent membaca README, route, dan seeder di repo untuk menyusun draft `demo.yaml`. Draft itu wajib disetujui pemilik (setara G3).
- Langkah: `goto`, `fill`, `click`, `pilih` (memilih opsi, termasuk di TomSelect dan Select2), `upload` (berkas di `bukti/`), `press`, `scroll`, `pause`, `note`, dan `bab` (bagian tutorial).

## Mode Tutorial

`demo.yaml`, persetujuan, dan tampilannya sama dengan demo. Bedanya:

- Satu hasil, `tutorial.mp4`, 1920x1080, maksimal 300 detik. Pekerjaan yang lebih panjang dipecah jadi satu video per pekerjaan.
- `bab` memulai bagian: kartu satu layar penuh dengan warna channel, dipasangkan dengan adegan `chapter-card`. `note` dipasangkan dengan adegan `demo-clip`.
- Subtitle memuat nomor langkah yang mulai lagi dari 1 di tiap bagian.
- Garis berwarna aksen menandai elemen selama 0,9 detik sebelum dipakai.
- `rekam` mengembalikan waktu mulai tiap bagian (`bab`) untuk deskripsi.

## Sensor Data Sensitif

- Satu daftar pola di `sensor.py` dipakai untuk pemeriksaan teks dan halaman yang direkam: email, nomor HP, NIK atau nomor kartu, NPWP, token, dan IP publik. IP privat dibolehkan.
- Selama rekaman, `sensor.js` menutup data yang cocok dengan blur tiruan sebelum tiap frame digambar, termasuk di iframe, shadow DOM terbuka, isian, teks SVG, dan data yang datang belakangan. Data di judul tab dan alamat diganti kotak.
- Blurnya pola acak yang memenuhi seluruh kotak elemen. Isi dan bentuk hurufnya tidak dipakai, jadi dua data berbeda di kotak yang sama menghasilkan gambar yang sama. Data di tengah kalimat ditutup kotak abu-abu rata, karena highlight CSS tidak bisa buram. Lebar kotaknya tetap memberi petunjuk panjang datanya. Kotak `redact` di screenshot memakai pola sejenis.
- Halaman diperiksa lagi setelah tiap langkah. Kalau masih ada yang terlihat, rekaman dibatalkan.
- `sensor_kolom` di `demo.yaml` menutup kolom tabel atau isian formulir menurut labelnya, untuk data tanpa pola seperti nama. Label yang tidak pernah ditemukan membatalkan rekaman. `sensor_kecuali` berisi nilai atau jenis yang boleh tampil.
- Teks di dalam gambar tidak terbaca, jadi pemilik tetap memeriksa pratinjau.
- Laporan hanya berisi jumlah dan jenis, tidak pernah nilainya.

## Adegan 3D

- Tiga template: `judul-3d`, `alur-3d`, `angka-3d`. Agent hanya mengisi parameter di storyboard. Satu skrip Blender (`assets/blender/adegan.py`) membaca JSON, jadi tidak ada kode 3D yang ditulis per video.
- Blender 4.5 LTS dijalankan tanpa jendela dengan EEVEE (8 sampel), view transform `Standard` supaya warna latar sama persis dengan hex channel, satu lampu, bahan matte, tanpa partikel atau efek. Rahasia di environment dibuang sebelum Blender jalan.
- Kamera berakhir sedikit menyerong supaya ketebalan benda terlihat. Isi diletakkan di area aman di atas caption.
- Teks `layar` dan caption ditempel di atas frame Blender dengan Pillow, ukuran dan posisinya sama dengan `shorts.html`. Hasilnya di-encode sama dengan keluaran HyperFrames (H.264 High 4.0, tanpa B-frame, BT.709, timescale 15360), jadi bisa disambung tanpa encode ulang.
- Maksimal 6 detik per adegan, ditolak sejak `render.py audio`. Label `alur-3d` dan `angka-3d` harus disebut di narasi atau layar, dan `angka-3d` wajib punya `sumber` (G4).
- Render sekitar 25 detik per 2,5 detik klip di CPU. Hasilnya di-cache seperti adegan lain.

## Simulasi 2D

- Satu template, `simulasi-2d`, dengan tiga jenis: `gerak` (rumus terhadap waktu), `sebaran` (model `difusi`, `menular`, `antrean`), dan `grafik` (rumus atau CSV). Hanya untuk Shorts.
- `simulasi.py` menghitung 300 langkah tetap, jadi hasilnya tidak bergantung pada durasi narasi. `shorts.html` hanya menggambar.
- Rumus diurai dengan `ast` dan daftar fungsi yang diizinkan, tanpa `eval`.
- G4 mewajibkan `sumber`, `penyederhanaan`, dan `uji` dengan nilai yang sudah diketahui (toleransi sekitar 1%). Layar selalu menampilkan "Simulasi, <penyederhanaan>" atau "Data hasil ukur".
- Simulasi tidak dihitung sebagai bukti. Grafik yang semua garisnya dari CSV pemilik dihitung sebagai bukti.
- Model acak memakai `benih` tetap. `simulasi.py hitung` menampilkan kisaran hasil dari 10 benih.

## Paket Video Panjang

Isi `out/`:

- `naskah-av.md`: tabel dua kolom Visual dan Audio, plus penanda chapter
- `shot-list.md`: daftar shot bernomor, dikelompokkan per setup rekaman
- `intro.mp4` (maksimal 5 detik), `chapter-XX.mp4` (3 detik), `end-card.mp4` (20 detik): 1920x1080, H.264
- `lower-third.mov`: ProRes 4444 dengan alpha, 5 detik
- `thumbnail.jpg`
- `metadata.md`
- `checklist-upload.md`

## Validasi Teknis (G6)

| Item | Syarat |
|---|---|
| Shorts | 1080x1920, 30 fps, H.264 yuv420p, durasi maksimal 58 detik |
| Aset 16:9 | 1920x1080, 30 fps |
| Tutorial | 1920x1080, 30 fps, maksimal 300 detik |
| Audio | AAC 48 kHz, -14 LUFS (toleransi 1), true peak maksimal -1 dBTP |
| Thumbnail | 1280x720, JPG, di bawah 2 MB, teks maksimal 4 kata |
| Judul | Maksimal 70 karakter, janji di judul harus terjawab di naskah |
| Deskripsi | Maksimal 5.000 karakter. Pengungkapan affiliate ditulis tepat di atas link affiliate |
| Tag | Total maksimal 500 karakter |
| Caption (`tiktok.md`, `instagram.md`, `facebook.md`) | Maksimal 3 hashtag, tanpa frasa terlarang. Diperiksa kalau filenya ada |
| Chapter | Dimulai dari 00:00, minimal 3, tiap chapter minimal 10 detik. Wajib untuk video panjang |

`checklist-upload.md` untuk YouTube berisi setelan dari bagian 7 `references/monetisasi.md`: penonton (untuk anak), AI use, promosi berbayar, dan video terkait untuk Shorts.

## Kebutuhan Sistem

- uv dan Python 3.11+. Tiap skrip membawa daftar dependensinya sendiri (PEP 723) dan dijalankan dengan `uv run`
- Node.js 22.19+ untuk HyperFrames (Fase 3)
- ffmpeg dan ffprobe 6+ (Fase 2)
- `GEMINI_API_KEY` dari environment variable, akun berbayar (Fase 3)
- Chromium dari Playwright (Fase 5)
- Sekitar 464 MB untuk model pengenal ucapan, diunduh sekali dari Hugging Face saat `pada` pertama kali dipakai
- Blender (Fase 6)
- Berjalan di komputer pemilik (Windows atau Linux)

## Fase Pengerjaan

| Fase | Isi | Selesai jika |
|---|---|---|
| 1 | Kerangka skill, SKILL.md, references, channels.json, font | Test struktur dan `skills-ref validate` lulus |
| 2 | gate.py dan validate.py, test lebih dulu | Semua test gerbang dan validasi lulus |
| 3 | tts.py, render.py, dan template Shorts | Contoh storyboard 2 adegan menghasilkan mp4 yang lolos G6 |
| 4 | Paket video panjang, thumbnail.py, dan progress.py | `out/` lengkap dan lolos G6 |
| 5 | demo_capture.py | Demo app contoh menghasilkan versi 16:9 dan 9:16 yang lolos G6 |
| 6 | scene3d.py dan 3 template Blender | Tiap template menghasilkan klip dari satu file JSON |
| 7 | Uji dengan dan tanpa skill, dan `kvidi.skill` (zip berisi folder `kvidi/`) | File .skill terpasang dan berjalan dari awal sampai akhir |

## Test Wajib

- G0: isian wajib kosong (termasuk `kendala`, `hasil`, `pendapat`), `channels.json` hilang atau tidak sah, `tujuan` tidak dikenal, `sumber_uang` di luar pilihan
- G1: data lolos, gugur, gugur mengalahkan lolos, baris kurang dari 10, autocomplete tidak
- G2: folder bukti kosong
- G3: status belum approved, naskah berubah setelah disetujui, URL belum tercatat atau tidak lengkap di `referensi.md`, `referensi.md` berubah setelah disetujui
- G4: kemiripan di atas 0,6, ada em dash, en dash, atau elipsis, ada kata kasar, Shorts tanpa related_video, tanpa suara di luar `demo` dan `tutorial`, adegan tanpa bukti, angka tanpa sumber, teks layar lebih dari 6 kata (12 untuk langkah tutorial), data pribadi di naskah, lebih dari separuh adegan hanya teks, 3D, atau simulasi, `pada` yang tidak ada, tidak unik, atau tidak urut, `sorot` di luar baris, urutan template berulang, channel gameplay memakai TTS, tujuan umum tanpa related_video tetap lolos
- G5: gambar tanpa `aman: true`, selector redaksi tidak ditemukan di halaman, data pribadi di berkas teks bukti
- G6: resolusi salah, durasi lebih dari 58 detik, loudness di luar toleransi, thumbnail 2 MB atau lebih, chapter tidak dimulai dari 00:00, caption dengan lebih dari 3 hashtag, URL sumber tidak ada di deskripsi
- Simulasi: rumus berbahaya ditolak, hasil sesuai teori (parabola, rugi ruang bebas, difusi, antrean M/M/c), rumus tanpa uji, CSV rusak
- Render: file audio hilang, file audio rusak, aset gambar hilang, ffmpeg gagal di tengah (tidak ada file mp4 parsial yang tersisa), langkah zoom terlalu dekat, gambar baru terlihat setelah katanya diucapkan, gambar diam terdeteksi, musik tidak naik di jeda panjang, efek rusak, hening, atau lebih panjang dari adegannya
- Demo: tulisan yang diketik terlihat di versi vertikal (kolom selebar halaman, tulisan panjang, textarea tersembunyi), subtitle di dalam pitanya, elemen tidak ditemukan dalam batas waktu, environment variable kredensial kosong
- Tutorial: upload dari luar `bukti/`, `bab` tanpa `chapter-card`, lebih dari 300 detik, pilihan yang tidak terpasang
- Sensor: semua pola dikenali, angka biasa dibiarkan, data yang datang belakangan, iframe dan shadow DOM, kolom dan label, halaman yang membuang penutupnya, data berbeda menghasilkan blur yang sama (juga di teks SVG)

## Di Luar Cakupan

Avatar AI, footage buatan AI, pembuatan musik, render penuh video panjang, upload otomatis ke YouTube, dan pengambilan data YouTube otomatis.
