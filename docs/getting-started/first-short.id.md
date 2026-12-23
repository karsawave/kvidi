# Shorts pertama

[English](first-short.md) · **Bahasa Indonesia**

Siapkan [kebutuhan](../../README.id.md#kebutuhan) untuk Shorts dan satu hasil kerja Anda: screenshot, file konfigurasi, atau rekaman.

1. Buat folder kerja dan buka agent di sana. Minta: "Bikin Shorts tentang cara saya membereskan 404 di Traefik. Bahannya di folder ini."
2. Jawab pertanyaan tentang channel Anda. Jawabannya disimpan di `channels.json`, jadi cukup sekali. Lihat [profil channel dan tujuan](../channels/channel-profile.id.md).
3. Untuk channel yang mengejar monetisasi, isi `lorong-sepi.csv` dengan 10 hasil teratas YouTube untuk kata kunci Anda. Skill tidak menebak angkanya.
4. Baca `naskah.md`. Minta perubahan, atau katakan setuju. Setiap perubahan setelah itu butuh persetujuan baru.
5. Rekam adegan bertanda `rekaman`, atau biarkan skill membuat suara untuk yang bertanda `tts`.
6. Dengarkan `build/audio-preview.wav`, lalu tonton `build/preview.mp4`. Setujui satu per satu.
7. Video jadi dan checklist upload ada di `out/`. Upload dilakukan sendiri.

```
video-saya/
  channels.json
  videos/
    traefik-404/
      brief.yaml         tujuan, penonton, dan cerita Anda
      bukti/             bukti kerja: screenshot, konfigurasi
      naskah.md          naskah yang Anda setujui
      referensi.md       sumber web dan kutipannya, kalau dipakai
      storyboard.json    satu isian per adegan
      audio/
      build/             pratinjau dan gate-report.md
      out/               file untuk diunggah
```

Kalau ada gerbang yang gagal, `build/gate-report.md` menyebut adegan dan alasannya.
