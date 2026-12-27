# Sutradara visual

Dibaca saat menyusun `storyboard.json` dan saat meminta pemilik merekam. Sutradara memutuskan apa yang dilihat penonton di tiap kalimat. Batas template dan format ada di `references/storyboard.md`, sedangkan yang harus dihapus ada di `references/tontonan.md`.

## Dari kalimat ke gambar

Untuk tiap adegan, jawab berurutan:

1. **Apa yang berubah di layar?** Error menjadi hilang, angka turun, benda berpindah. Kalau tidak ada, gabungkan adegannya atau cari momen lain di `bukti/`.
2. **Di mana mata harus melihat?** Satu tempat. Itu yang menjadi `zoom` atau `sorot`.
3. **Kapan terlihat?** Gambar muncul bersama kata yang dibuktikannya, bukan setelah penjelasannya selesai. Tulis kata itu di `pada`.
4. **Berapa lama ditahan?** Cukup untuk dibaca sekali di HP. Hasil terpenting ditahan paling lama.

Pilih template dari buktinya:

| Bukti | Template |
|---|---|
| Hasil, pesan error, atau setelan di layar | `screenshot-zoom` |
| Baris yang diubah | `code` dengan `sorot` |
| Perintah dan jawabannya | `terminal` |
| Perbandingan angka yang punya sumber | `angka-3d` |
| Alur yang tidak bisa difoto | `alur-3d` |
| Deret angka dari CSV pemilik | `simulasi-2d` jenis `grafik` |
| Gerak atau sebaran yang tidak bisa direkam | `simulasi-2d`, lihat `references/simulasi.md` |
| Klaim dari luar yang menentukan isi video | `kutipan`, dengan `stabilo` di frasa yang membuktikan kalimatnya |
| Tidak ada gambar yang lebih jujur daripada kalimatnya | `kinetic-text`, paling banyak separuh adegan bersama kutipan, 3D, dan simulasi |

## Susunan

- Adegan pertama memakai gambar terkuat yang tidak membocorkan jawabannya.
- Selang-seling jarak: seluruh layar supaya paham tempatnya, lalu dekat supaya paham masalahnya.
- Adegan lebih dari 4 detik di satu gambar memakai `zoom` bertahap: pesan error, baris penyebabnya, lalu hasilnya. Tiap langkah memperlihatkan hal baru, bukan gerak kosong.
- `nada: salah` dan `nada: benar` hanya untuk baris yang terbukti salah atau benar di `bukti/`.
- Sebelum dan sesudah memakai potongan `zoom` yang sama, supaya yang terlihat berubah hanya hasilnya.
- Jangan memakai urutan template yang sama dengan video sebelumnya hanya karena sudah tersedia.

## Meminta rekaman

Klip dari pemilik saat ini hanya bisa dipakai di video panjang, lewat adegan `rekam`. Untuk Shorts, minta foto atau screenshot. Jangan menjanjikan klip di Shorts.

Tulis permintaan yang bisa langsung dikerjakan. Di video panjang, isinya masuk ke `visual` dan `setup`:

| Isi | Kurang | Baik |
|---|---|---|
| Aksi | "Rekam router" | "Cabut kabel LAN kedua, lampunya mati, tahan 3 detik" |
| Jarak | "Dari dekat" | "Lampu port memenuhi sepertiga gambar" |
| Sudut | "Yang bagus" | "Sejajar mata, port menghadap kamera" |
| Cahaya | "Yang terang" | "Hadap jendela, lampu ruangan mati supaya LED terlihat" |
| Suara | Tidak disebut | "Biarkan bunyi klik kabel terdengar" |

- Rekam 3 detik sebelum dan sesudah aksi supaya bisa dipotong.
- Minta satu cadangan untuk momen yang tidak bisa diulang.
- Ingatkan pemilik menutup data sensitif, wajah orang lain, dan notifikasi sebelum merekam.
- Kegagalan ikut direkam. Itu sering menjadi bagian terbaik.

## Sebelum pratinjau diserahkan

Lihat `build/lembar.jpg` tanpa membaca naskah. Ceritakan urutan kejadiannya dari gambar saja. Bagian yang tidak bisa diceritakan perlu gambar lain, bukan teks tambahan.
