# Simulasi 2D

Template `simulasi-2d` untuk Shorts. Angkanya dihitung `scripts/simulasi.py`, lalu digambar template. Isi parameternya saja, jangan menulis animasi per video.

## Kapan dipakai

Pakai kalau penonton perlu melihat sesuatu yang tidak bisa direkam: terlalu cepat, terlalu besar, tidak terlihat, atau terjadi pada banyak hal sekaligus. Kalau pemilik bisa merekam atau mengukurnya, itu lebih baik.

Simulasi adalah penjelasan, bukan bukti. Pasangkan dengan hasil ukur atau percobaan pemilik, dan tunjukkan bedanya. Beda itu sering menjadi isi terbaik video. Di G4, simulasi dihitung bersama teks dan 3D: maksimal separuh adegan. Grafik yang semua garisnya dari CSV pemilik dihitung sebagai bukti.

## Aturan untuk semua jenis

- `sumber` wajib: URL atau berkas tempat rumus, model, dan nilainya berasal. Jangan memakai rumus dari ingatan tanpa sumber. URL dicatat di `referensi.md` sejak tahap naskah (`references/sumber.md`).
- `penyederhanaan` wajib, maksimal 60 karakter. Tampil di layar sebagai "Simulasi, <penyederhanaan>". Sebut yang paling memengaruhi hasil, misalnya "tanpa hambatan udara".
- `uji` wajib untuk tiap rumus: titik yang hasilnya sudah diketahui **dari sumber**, bukan dari rumus itu sendiri. Meleset lebih dari sekitar 1% ditolak.
- Angka di narasi disalin dari `simulasi.py hitung videos/<slug> s03`, bukan dikira-kira dari gambar.
- Label maksimal 16 karakter, dan paling banyak 3 garis atau benda.
- Animasi selesai di 85% adegan, sisanya menahan hasil akhir. Beri minimal 4 detik.

Rumus memakai `+ - * / ^`, `pi`, dan fungsi `sin cos tan asin acos atan sqrt exp log log10 floor abs min max`. Sudut dalam radian. `log` adalah logaritma natural.

## grafik

Garis yang tumbuh dari rumus, CSV, atau keduanya. Garis rumus putus-putus, garis data utuh.

```json
{
  "id": "s03", "template": "simulasi-2d", "suara": "tts", "layar": "Tiga tembok",
  "text": "Perkiraannya turun di tiap tembok, tapi hasil ukur saya turun lebih jauh.",
  "assets": ["bukti/ukur-wifi.csv"], "redact": [], "aman": true,
  "sumber": ["https://www.itu.int/rec/R-REC-P.525/"],
  "simulasi": {
    "jenis": "grafik",
    "penyederhanaan": "tiap tembok dianggap -8 dB",
    "sumbu": {"x": "Jarak (meter)", "y": "Sinyal (dBm)"},
    "rentang": [1, 10],
    "penanda": [{"x": 3, "label": "Tembok 1"}],
    "garis": [
      {"label": "Perkiraan", "rumus": "p - (20*log10(x) + 20*log10(f) - 27.55) - 8*floor(x/3)", "nilai": {"p": 20, "f": 2400}},
      {"label": "Hasil ukur", "csv": "bukti/ukur-wifi.csv", "kolom_x": "jarak", "kolom_y": "dbm"}
    ],
    "uji": [{"label": "Perkiraan", "x": 1, "y": -20.05}]
  }
}
```

- CSV punya baris judul dan 2 sampai 500 baris angka, serta ditulis di `assets` supaya ikut diperiksa G5.
- Kalau semua garis dari CSV, `rentang`, `uji`, `sumber`, dan `penyederhanaan` tidak dibutuhkan. Tulisan di layar menjadi "Data hasil ukur".

## gerak

Benda yang bergerak menurut rumus terhadap waktu `t`. Skala x dan y selalu sama.

```json
{
  "jenis": "gerak", "penyederhanaan": "tanpa hambatan udara",
  "selama": 2, "waktu": "detik", "satuan": "m", "tanah": true,
  "benda": [{"label": "Bola", "x": "v*cos(a*pi/180)*t", "y": "v*sin(a*pi/180)*t - g*t^2/2", "nilai": {"v": 14.142, "a": 45, "g": 10}}],
  "uji": [{"label": "Bola", "t": 1, "x": 10, "y": 5}]
}
```

- `selama` adalah waktu di simulasi, bukan durasi adegan. Orbit setahun ditulis `"selama": 365, "waktu": "hari"`.
- Benda diam, misalnya Matahari, memakai angka tetap dan tidak butuh `uji`.
- Ukuran bola di layar tidak mengikuti skala. Sebut di `penyederhanaan` kalau bisa disalahpahami.

## sebaran

Banyak titik sekaligus. Pilih `model`:

| `model` | Isian | Yang dihitung |
|---|---|---|
| `difusi` | `titik` (20 sampai 150), `difusi`, `satuan` | Jarak rata-rata (RMS) dari titik awal |
| `menular` | `titik`, `awal`, `kecepatan`, `jarak`, `peluang`, `pulih` (opsional) | Jumlah yang pernah tertular |
| `antrean` | `datang`, `layanan` (per pelayan), `pelayan` (1 sampai 4) | Jumlah yang sedang antre |

Semua memakai `selama` dan `waktu`. Di `menular`, kotaknya selebar 1, jadi `kecepatan` dan `jarak` adalah bagian dari lebar kotak, dan `peluang` berlaku per satuan waktu selama dua titik berdekatan.

- Hasilnya acak tetapi bisa diulang lewat `benih` (bawaan 1). Jangan mencoba-coba benih sampai hasilnya dramatis.
- `simulasi.py hitung` juga menampilkan `kisaran_akhir_10_benih`. Kalau kisarannya lebar, narasi menyebut kisaran, bukan satu angka.
- Model `menular` tidak meniru penyakit tertentu. Jangan menyebut nama penyakit atau memberi saran kesehatan darinya.

## Batas

- Belum bisa untuk video panjang dan belum ada simulasi 3D.
- `uji` membuktikan rumus cocok di titik itu, bukan bahwa rumusnya tepat untuk kejadian ini. Pemilik tetap menilai saat menyetujui.
