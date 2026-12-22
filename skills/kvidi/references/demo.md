# Mode demo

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
- Teks tampil sebagai subtitle di tengah bawah, dan pindah ke atas kalau aksi ada di bagian bawah. Subtitle tetap menutup sebagian kecil layar, jadi jangan taruh angka penting tepat di bawah tengah layar tanpa aksi.
- Langkah yang tersedia: `goto`, `fill`, `click`, `press`, `scroll`, `pause`, dan `note`.
- Field yang diisi dari `env` ikut disensor otomatis. Rekaman batal kalau ada selector redaksi yang tidak pernah ditemukan.
- Hanya pakai data seed atau dummy. Kalau app berisi data asli, berhenti dan minta pemilik menyiapkan database demo.
- `note` menjelaskan akibat dari aksi, bukan menamai tombolnya. "Laporan keluar tanpa hitung manual" lebih berguna daripada "Klik menu Laporan".
- Beri `pause` setelah hasil muncul supaya penonton sempat membaca.
- Login dipotong di video akhir kecuali login itu yang dibahas.
- Versi vertikal adalah potongan layar (tanpa Dock) selebar sekitar 365 px halaman yang mengikuti klik, ketikan, dan scroll. Taruh aksi penting dekat isi yang ingin ditunjukkan. Tabel lebar hanya terlihat sebagian, jadi tunjukkan totalnya dengan `click` atau `scroll` ke sel itu.
- Shorts demo boleh tanpa suara hanya jika tiap langkah punya `note`.
