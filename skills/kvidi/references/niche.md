# Niche (G1)

> Belum lengkap. File sumber `aturan-pilih-niche.md` belum tersedia, jadi bagian ini hanya memuat Uji Lorong Sepi dari README. Kalau pemilik bertanya soal aturan niche lain, katakan sumbernya belum ada.

## Uji Lorong Sepi

Pemilik mengisi data secara manual. Jangan mengarang atau memperkirakan angka di CSV.

1. Pemilik mengetik kata kunci di pencarian YouTube. Kalau muncul di autocomplete, isi `autocomplete: ya` di `brief.yaml`.
2. Pemilik mencatat 10 hasil teratas di `lorong-sepi.csv` dengan kolom `judul,umur_bulan,subscriber,views`.
3. Hitung dengan urutan ini:

| Urutan | Kondisi | Hasil |
|---|---|---|
| 1 | `autocomplete` bukan `ya`, atau baris kurang dari 10 | Gagal, data belum cukup |
| 2 | Minimal 7 video dari channel di atas 100.000 subscriber | Gugur |
| 3 | Minimal 5 video berumur lebih dari 12 bulan | Lolos |
| 4 | Minimal 3 video dari channel di bawah 10.000 subscriber dengan views melebihi subscriber | Lolos |
| 5 | Selain itu | Gagal |

Aturan gugur dicek lebih dulu karena lorong yang dikuasai channel besar sulit ditembus walaupun videonya sudah lama.

Kalau gagal, usulkan 3 kata kunci yang lebih sempit dari bahan di `bukti/`, misalnya menambah versi, perangkat, atau pesan error yang persis.
