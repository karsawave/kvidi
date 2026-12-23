# Mode demo dan tutorial

Tunjukkan satu pekerjaan yang selesai dari awal sampai akhir. Tur menu membosankan karena tidak ada yang dipertaruhkan.

## Dari repo ke skenario

1. Baca README, daftar route, dan seeder. Cari siapa penggunanya dan pekerjaan apa yang paling sering mereka lakukan.
2. Pilih satu alur yang hasilnya terlihat di layar, misalnya laporan yang tadinya kosong menjadi terisi.
3. Pastikan data seed cukup dan masuk akal. Nama seperti "test123" membuat app terlihat belum jadi.
4. Tulis `demo.yaml`, lalu minta persetujuan pemilik dan jalankan `uv run scripts/gate.py setujui videos/<slug> --oleh pemilik --tahap demo`. Setara dengan G3.

## demo.yaml

```yaml
base_url: http://localhost:8080
nama_aplikasi: Koperasi Contoh   # di bilah menu, maksimal 40 karakter
viewport: { width: 1280 }
login:
  user_env: DEMO_USER
  pass_env: DEMO_PASS
redact_selectors: [".user-email", "#api-key"]
sensor_kolom: ["Nama Anggota"]          # opsional, kolom tabel atau label isian yang ditutup
sensor_kecuali: ["halo@koperasi.test"]  # opsional, nilai atau jenis yang boleh tampil
steps:
  - goto: /login
  - fill: { selector: "#email", env: DEMO_USER }
  - fill: { selector: "#password", env: DEMO_PASS }
  - click: "button[type=submit]"
  - note: "Simpanan anggota langsung terjumlah."
  - click: "a[href='/laporan']"
  - pause: 1.5
```

- Tiap `note` memulai satu adegan, dan teksnya harus sama dengan `layar` adegan `demo-clip` di storyboard, berurutan. Langkah sebelum `note` pertama (biasanya login) dipotong.
- Adegan hening menampilkan `note`. Adegan bernarasi menampilkan caption, dan rekamannya menunggu sampai narasinya selesai.
- `viewport` hanya dibaca `width`-nya (960 sampai 1920, paling mudah dibaca 1280).
- Video tampil seperti rekaman layar penuh macOS: bilah menu, browser yang dimaksimalkan (tab berisi `<title>` halaman, path tanpa host), lalu Dock. Tanggal dan jam diambil saat rekaman, jadi rekam pada jam yang wajar. Isi `<title>` di aplikasi supaya tab tidak kosong. Kalau kosong, tab memakai `nama_aplikasi`.
- Teks tampil sebagai subtitle di pita gelap tersendiri: di bawah Dock (mendatar) atau di atas aplikasi (vertikal). Aplikasi tidak pernah tertutup subtitle. Maksimal 2 baris, 42 karakter per baris di versi mendatar dan 26 di versi vertikal.
- Langkah yang tersedia: `goto`, `fill`, `click`, `pilih`, `upload`, `press`, `scroll`, `pause`, `note`, dan `bab` (khusus tutorial).
- `pilih: { selector: "#tujuan", text: "Pengurus" }` memilih opsi menurut teksnya, juga di kotak pilihan TomSelect dan Select2. `upload: { selector: "#berkas", file: "bukti/simpanan.csv" }` hanya menerima berkas di `bukti/`.
- Field yang diisi dari `env` ikut disensor otomatis. Rekaman batal kalau ada selector redaksi yang tidak pernah ditemukan.
- Hanya pakai data seed atau dummy. Kalau app berisi data asli, berhenti dan minta pemilik menyiapkan database demo.
- `note` menjelaskan akibat dari aksi, bukan menamai tombolnya. "Laporan keluar tanpa hitung manual" lebih berguna daripada "Klik menu Laporan".
- Beri `pause` setelah hasil muncul supaya penonton sempat membaca.
- Login dipotong di video akhir kecuali login itu yang dibahas.
- Versi vertikal adalah potongan layar (tanpa Dock) selebar 450 px halaman yang mengikuti klik, ketikan, dan scroll. Saat mengisi kolom yang lebih lebar, potongannya mulai dari tepi kiri kolom, lalu mengikuti ujung tulisan. Taruh aksi penting dekat isi yang ingin ditunjukkan. Tabel lebar hanya terlihat sebagian, jadi tunjukkan totalnya dengan `click` atau `scroll` ke sel itu.
- Demo dan tutorial boleh tanpa suara hanya jika tiap langkah punya `note`.

## Mode tutorial

Untuk mengajari orang memakai aplikasi. Isi `mode: tutorial` di `brief.yaml`. Semua aturan di atas berlaku, kecuali yang disebut di sini.

```yaml
steps:
  - goto: /login               # sebelum bab atau note pertama, dipotong
  - bab: "Menyiapkan laporan"
  - goto: /laporan
  - note: "Pilih jenis laporan yang akan dikirim ke pengurus."
  - pilih: { selector: "#jenis", text: "Bulanan" }
  - bab: "Mengirim laporan"
  - note: "Tekan Kirim, lalu tunggu statusnya berubah."
  - click: "#kirim"
```

- Hasilnya hanya `tutorial.mp4`, 1920x1080, maksimal 5 menit. Lebih dari itu, pecah jadi satu video per pekerjaan.
- `bab` memakai adegan `chapter-card` dan `note` memakai `demo-clip`, berurutan, dengan `layar` yang sama. Video boleh dibuka dengan `bab`. Nomor langkah mulai lagi dari 1 di tiap `bab`.
- `note` boleh sampai 12 kata dan berupa petunjuk, jadi menyebut tombolnya justru benar: "Tekan Kirim, lalu tunggu statusnya berubah." `bab` tetap maksimal 6 kata.
- Elemen yang akan dipakai diberi garis warna aksen sebentar sebelum diklik atau diisi.
- `rekam` mengembalikan waktu mulai tiap bagian di `bab`. Pakai untuk daftar waktu di deskripsi.

## Sensor data sensitif

Berlaku otomatis untuk demo dan tutorial. Email, nomor HP, NIK, NPWP, nomor kartu, token, dan IP publik ditutup blur dari pola acak, termasuk di judul tab dan alamat. Kalau ada yang masih terlihat, rekaman dibatalkan.

- Nama orang tidak punya pola. Tulis judul kolom atau label isiannya di `sensor_kolom`. Rekaman batal kalau labelnya tidak pernah ditemukan.
- Teks di dalam gambar (foto, PDF, grafik kanvas) tidak terbaca. Pakai `redact_selectors`.
- `sensor_kecuali` berisi nilai (`halo@koperasi.test`) atau jenis (`IP publik`) yang boleh tampil. Minta persetujuan pemilik dulu.
- Hasil `rekam` menyebut jumlah yang ditutup per jenis di `sensor`. Sampaikan ke pemilik saat meminta P2.
- Sensor adalah cadangan. Data dummy tetap wajib.
