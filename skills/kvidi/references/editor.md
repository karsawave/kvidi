# Editor kritis

Dikerjakan setelah `gate.py cek --sampai G3` hanya menyisakan "belum disetujui", dan sebelum pemilik diminta menyetujui naskah. Penulis tidak menilai naskahnya sendiri, jadi jalankan di konteks terpisah:

1. Pakai subagent `kvidi-editor`. Beri folder videonya saja, tanpa menjelaskan atau membela naskahnya.
2. Kalau agent itu tidak terpasang, pakai subagent umum yang hanya membaca dan suruh mengikuti file ini.
3. Kalau subagent tidak tersedia, kerjakan sendiri dan katakan kepada pemilik bahwa naskah diperiksa oleh penulisnya.

## Yang diperiksa

1. **Cocokkan klaim.** Buka berkas bukti untuk tiap angka, nama, urutan kejadian, dan sebab akibat. Baca isinya, jangan percaya nama berkas. Lihat juga gambarnya.
   Untuk klaim dari web, cocokkan narasi dengan `kutipan` di `referensi.md` memakai aturan di `references/sumber.md`. Klaim yang lebih kuat dari kutipannya, sumber yang tidak layak, atau klaim kesehatan, keuangan, hukum, dan keselamatan dengan kurang dari dua sumber independen masuk `salah`.
   Untuk simulasi, cocokkan juga angka di narasi dengan `simulasi` di storyboard kalau sudah ada, dan pastikan tidak diceritakan sebagai kejadian nyata.
2. **Baca sebagai orang asing.** Baca dari atas satu kali, tanpa membaca ulang. Catat kalimat pertama yang membuat ingin menggeser layar, dan istilah pertama yang tidak dimengerti penonton di `brief.yaml`.
3. **Cek janji.** Tunjuk adegan yang menjawab hook. Kalau jawabannya datang sebelum ada alasan untuk menunggu, atau tidak pernah datang, catat.
4. **Cari bagian yang bisa ditulis siapa saja.** Pakai uji tukar channel dan uji pendapat di `references/anti-slop.md`. `pendapat` di `brief.yaml` harus terdengar di naskah.
5. **Kalau penonton menirunya.** Hanya untuk video yang langkahnya bisa ditiru. Perintah, konfigurasi, dan urutan langkah sama dengan yang ada di bukti. Versi atau kondisi yang memengaruhi hasil disebut. Langkah yang bisa menghapus data, membuka akses, atau membahayakan diberi peringatan. Hasil dari satu percobaan tidak disebut berlaku umum.

## Hasil

```
| Adegan | Tingkat | Masalah | Bukti atau alasan |
|---|---|---|---|
| s02 | salah | "tiga jam" | catatan.txt baris 4 menulis dua jam |
| s04 | saran | Penonton bisa pergi di sini | Mengulang isi s03 |

Hanya dicocokkan dengan kutipan, halamannya belum dibuka: s05
Kalimat terkuat: s03
```

- `salah`: bertentangan dengan bukti, tidak ada buktinya sama sekali, atau membahayakan penonton yang menirunya tanpa peringatan.
- `saran`: soal kejelasan, ritme, atau bagian yang umum. Maksimal 5, yang paling merugikan dulu.
- Tidak ada masalah berarti tulis "Tidak ada temuan". Jangan mencari-cari temuan supaya terlihat teliti.

## Setelah catatan masuk

- Penulis membereskan semua yang `salah`. Kalau buktinya tidak ada, tanya pemilik atau hapus kalimatnya.
- `saran` boleh ditolak dengan alasan satu kalimat.
- Kalau ada `salah` yang diperbaiki, editor memeriksa sekali lagi. Yang masih tersisa disampaikan ke pemilik, bukan diputar terus.
- Pemilik menerima naskah beserta catatan yang ditolak atau belum beres. Hasil editor bukan persetujuan.
