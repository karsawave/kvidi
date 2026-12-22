# Profil channel dan tujuan

[English](channel-profile.md) · **Bahasa Indonesia**

## channels.json

Letaknya di sebelah `videos/`, di luar skill. Salin [contohnya](../../skills/kvidi/assets/channels.json), atau biarkan agent mengisinya dari jawaban Anda. Jumlah channel bebas. Kunci tiap profil adalah nilai `channel` di `brief.yaml`.

| Isian | Arti |
|---|---|
| `nama`, `handle` | Tampil di kartu. `handle` didahulukan kalau diisi |
| `bahasa` | Kode bahasa naskah, misalnya `id` atau `en` |
| `niche` | Topik channel |
| `warna_dasar` | Warna latar, `#RRGGBB`. Harus gelap karena teks template putih |
| `warna_aksen` | Warna aksen, `#RRGGBB` |
| `suara` | `rekaman`, `tts`, atau keduanya. Bawaan: keduanya |
| `gameplay` | `true` untuk channel video game. Narasinya wajib rekaman suara sendiri |

## Tujuan

Isi `tujuan` di `brief.yaml`:

| Nilai | Untuk | Aturan |
|---|---|---|
| `monetisasi` (bawaan) | channel yang mengejar pendapatan iklan YouTube | semua gerbang berlaku |
| `umum` | promosi produk, tutorial internal, portofolio | tanpa uji niche, `sumber_uang`, dan `related_video` |

Bukti, persetujuan Anda, penutupan data sensitif, dan cek teknis berlaku untuk keduanya.
