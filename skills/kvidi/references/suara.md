# Suara

Naskah ditulis untuk diucapkan. Baca dalam hati dengan tempo bicara. Kalau napas habis sebelum titik, pecah kalimatnya.

## Menulis untuk telinga

- Satu kalimat satu gagasan. Campur kalimat pendek dan panjang, karena panjang yang seragam terdengar seperti membaca daftar.
- Pakai kata yang pemilik ucapkan sehari-hari, "pakai" bukan "menggunakan".
- Angka ditulis seperti diucapkan kalau bentuk tulisnya membingungkan.
- Istilah yang rawan salah baca dicatat di `pelafalan` pada `brief.yaml`.

## Penanda

| Penanda | Arti | Pakai untuk |
|---|---|---|
| `[jeda]` | Sekitar 0,3 detik | Pergantian gagasan |
| `[jeda panjang]` | 0,6 sampai 1,0 detik | Sebelum hasil atau kejutan |
| `*kata*` | Tekanan | Satu kata penentu dalam kalimat |
| `[pelan]` | Tempo turun | Bagian yang perlu dicerna |

Di TTS, jeda dan `[pelan]` diteruskan ke mesin suara, sedangkan `*kata*` belum didukung dan hanya berguna untuk rekaman. Kalau videonya bermusik, musik ikut turun selama jeda minimal 0,6 detik di antara ucapan, jadi `[jeda panjang]` sebelum hasil terdengar benar-benar hening. Penanda tidak tampil di caption. Pakai hanya di titik penting. Kalau setiap kalimat diberi jeda, hasilnya kembali datar.

```
Saya kira masalahnya di DNS. [jeda]
Ternyata bukan. [jeda panjang]
Yang salah *satu baris* di config ini. [pelan]
```

## Gaya per adegan

`gaya` menyebut keadaan dan alasannya, karena kata sifat umum menghasilkan akting umum.

- Kurang: "semangat", "ramah", "profesional"
- Baik: "kesal karena dua jam buntu", "lega tapi masih belum percaya"

Gaya boleh berubah antar adegan, tetapi tetap satu orang yang sama.

## Rekaman atau TTS

| Adegan | Pilihan |
|---|---|
| Komentar gameplay (`gameplay: true`) | Rekaman, wajib |
| Pembuka, opini, dan kesimpulan video panjang | Rekaman, disarankan |
| Penjelasan langkah dan Shorts | TTS kloning suara pemilik atau rekaman |

- Kloning hanya untuk suara pemilik, dengan rekaman persetujuan dari pemilik sendiri.
- Untuk TTS, buat 3 versi untuk hook dan 1 untuk adegan lain. Ulangi hanya adegan yang kurang pas.
- Tag tawa atau helaan napas maksimal 1 per Shorts, dan hanya kalau adegannya memang lucu atau melelahkan.

## Mendaftarkan suara pemilik

Sekali saja, dari dua rekaman asli pemilik berformat WAV (24 kHz mono 16-bit disarankan):

1. `sampel.wav`: 10 sampai 30 detik bicara santai, tanpa musik dan gema.
2. `persetujuan.wav`: pemilik membaca persis kalimat resmi dari Google: "Saya pemilik suara ini dan saya menyetujui Google menggunakan suara ini untuk membuat model suara sintetis."

Jalankan `uv run scripts/tts.py suara-baru sampel.wav persetujuan.wav` dari folder yang berisi `videos/`. Hasilnya `suara.json`. Suara yang tidak dipakai setahun dihapus Google.

## Panduan rekam

Kalau ada adegan `rekaman`, buat `panduan-rekam.md`: nama file, teks dengan penanda, `gaya`, dan satu kalimat konteks. Minta pemilik merekam 2 versi untuk hook.

## Saat mendengar ulang (P1)

Minta pemilik menilai: ada kata yang salah baca, bagian yang datar, jeda yang janggal, efek suara yang mengganggu, atau kalimat yang tidak akan pernah pemilik ucapkan. Claude tidak bisa mendengar audio, jadi jangan menyatakan suaranya sudah enak.
