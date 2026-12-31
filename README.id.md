# kvidi

[![check](https://github.com/karsawave/kvidi/actions/workflows/check.yml/badge.svg)](https://github.com/karsawave/kvidi/actions/workflows/check.yml)
[![release](https://github.com/karsawave/kvidi/actions/workflows/release.yml/badge.svg)](https://github.com/karsawave/kvidi/releases)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[English](README.md) · **Bahasa Indonesia**

kvidi (Karsa Wave Video) adalah Agent Skill untuk membuat video dari pekerjaan yang benar-benar Anda kerjakan. Skill ini menyusun rencana, menulis naskah, merender Shorts, menyiapkan paket produksi video panjang, dan merekam demo serta tutorial aplikasi web. Proses berhenti kalau ada klaim tanpa bukti, screenshot masih memuat data sensitif, atau naskah belum Anda setujui.

Cocok untuk channel dan topik apa pun. Instruksi, perintah, dan laporannya berbahasa Indonesia. Naskah boleh memakai bahasa lain, tetapi filter kata kasar dan frasa klise baru mencakup Indonesia dan Inggris.

## Isi

- [Yang dihasilkan](#yang-dihasilkan)
- [Contoh laporan gerbang](#contoh-laporan-gerbang)
- [Pasang](#pasang)
- [Kebutuhan](#kebutuhan)
- [Pemakaian](#pemakaian)
- [Dokumentasi](#dokumentasi)
- [Batasan](#batasan)
- [Skill terkait](#skill-terkait)
- [Berkontribusi](#berkontribusi)

## Yang dihasilkan

| Mode | Hasil |
|---|---|
| `shorts` | Video jadi 1080x1920 untuk YouTube Shorts, TikTok, Reels, dan Facebook |
| `shorts` dengan `simulasi-2d` | Simulasi dan grafik 2D di dalam Shorts: gerak dari rumus, banyak titik bergerak, atau CSV Anda sendiri. Rumus diuji dengan nilai yang sudah diketahui dan diberi label simulasi |
| `longform` | Paket produksi: naskah dua kolom, shot list, intro, kartu bab, end card, thumbnail, dan metadata. Anda yang merekam dan mengedit |
| `demo` | Rekaman aplikasi web Anda dalam 1920x1080 dan 1080x1920, dengan isian sensitif ditutup |
| `tutorial` | Video petunjuk pemakaian aplikasi web Anda dalam 1920x1080, sampai 5 menit, dengan nomor langkah, judul bagian, dan garis di sekitar elemen yang akan diklik |

## Contoh laporan gerbang

Dari proyek Shorts yang adegan pertamanya tidak punya sumber:

```
| Gerbang | Hasil |
|---|---|
| G0 Nilai | LOLOS |
| G1 Niche | LOLOS |
| G2 Bukti | LOLOS |
| G3 Naskah | LOLOS |
| G4 Keaslian | GAGAL |
| G5 Redaksi | belum dicek |

- G4: s01: tidak menunjuk berkas di bukti/ (isi assets atau sumber)
- G4: s01: ada angka tanpa sumber (berkas bukti atau URL)
```

## Pasang

### Claude Code (plugin)

```
/plugin marketplace add karsawave/kvidi
/plugin install kvidi@kvidi
```

### Agent lain

Salin `skills/kvidi` ke folder yang dibaca agent Anda, misalnya `~/.agents/skills/`, atau `~/.claude/skills/` untuk Claude Code tanpa plugin:

```bash
git clone https://github.com/karsawave/kvidi.git
mkdir -p ~/.agents/skills
cp -r kvidi/skills/kvidi ~/.agents/skills/
```

Kalau skill lama `karsawave-video` sudah terpasang, hapus dulu foldernya.

## Kebutuhan

| Untuk | Yang dibutuhkan |
|---|---|
| Semua | [uv](https://docs.astral.sh/uv/) dan Python 3.11+ |
| Render dan cek teknis | ffmpeg dan ffprobe 6+ di `PATH` |
| Shorts, kartu, demo, dan tutorial | Node.js 22.19+, lalu sekali saja `npm ci --ignore-scripts --prefix <folder-skill>/engine` |
| Demo dan tutorial | Chromium: `uv run --with playwright==1.66.1 playwright install chromium` |
| Narasi buatan | `GEMINI_API_KEY` dari akun berbayar. Naskah dan sampel suara Anda dikirim ke Google |
| Gambar atau suara di kata tertentu (`pada`) | Sekitar 464 MB untuk model pengenal ucapan, diunduh saat pertama dipakai. Audio Anda tetap di komputer Anda |
| Adegan 3D | Blender 4.2+ |

Dibuat untuk Windows dan Linux.

## Pemakaian

Buka folder tempat Anda menyimpan video, lalu minta ke agent, misalnya:

- "Bikin Shorts dari setup Traefik di folder ini"
- "Siapkan video panjang tentang migrasi Nextcloud kami"
- "Rekam demo aplikasi yang jalan di localhost:8080"
- "Bikin tutorial untuk staf tentang cara mengirim laporan bulanan di aplikasi ini"

Skill menanyakan yang tidak bisa ditemukannya, lalu berhenti menunggu persetujuan Anda untuk naskah, audio, dan pratinjau. Upload selalu Anda lakukan sendiri.

### Dari kwav, di dalam subagent

Plugin ini berisi subagent `kvidi-runner` ([agents/kvidi-runner.md](agents/kvidi-runner.md)). [kwav](https://github.com/karsawave/kwav) memakainya untuk `/kwav video`: output render tidak masuk ke percakapan Anda, dan kwav meminta setiap persetujuan kepada Anda. Kalau Anda menyalin folder skill, salin juga isi `agents/` ke `~/.claude/agents/`.

Subagent kedua, `kvidi-editor` ([agents/kvidi-editor.md](agents/kvidi-editor.md)), mencocokkan tiap naskah dengan bukti Anda sebelum Anda diminta menyetujuinya. Subagent ini hanya bisa membaca file.

Fakta dari web butuh sumber yang benar-benar dibuka: penerbit, tanggal, dan kutipan persisnya masuk ke `referensi.md`, dan URL-nya masuk ke deskripsi video. Gerbang memeriksa kelengkapan catatannya, bukan kebenaran halamannya, jadi buka sendiri tiap URL sebelum menyetujui naskah.

### Data sensitif di rekaman aplikasi

Selama merekam demo atau tutorial, kvidi menutup alamat email, nomor HP, NIK, NPWP, nomor kartu, token, dan IP publik dengan blur. Blurnya tiruan: dibuat dari pola acak, bukan dari teks aslinya, jadi tidak ada yang bisa dipulihkan. Kalau masih ada yang terlihat, rekamannya dibatalkan. Nama orang tidak dikenali dan teks di dalam gambar tidak terbaca: daftarkan kolom nama di `sensor_kolom` pada `demo.yaml`, dan rekam dengan data dummy. Pola yang sama ditolak di naskah, deskripsi, dan caption, kecuali Anda mengizinkan nilainya di `data_diizinkan` pada `brief.yaml`.

## Dokumentasi

1. [Shorts pertama](docs/getting-started/first-short.id.md)
2. [Profil channel dan tujuan](docs/channels/channel-profile.id.md)
3. [Spesifikasi](docs/specification.id.md), untuk yang mengubah skill

Perubahan tiap versi: [CHANGELOG.md](CHANGELOG.md).

## Batasan

- Tanpa avatar AI, footage buatan AI, pembuatan musik, atau upload otomatis.
- Video panjang tidak dirender penuh.
- Lolos gerbang tidak menjamin lolos monetisasi. YouTube yang memutuskan, dan aturannya berubah. Aturan di skill ini dicek 20 Desember 2026.

## Skill terkait

kvidi bisa dipakai sendiri. Skill lain dari keluarga yang sama ini opsional, masing-masing di repo sendiri:

| Skill | Kegunaan |
|---|---|
| [kwav](https://github.com/karsawave/kwav) | Mengaudit seluruh proyek atau satu bidang, lalu menyimpan laporan |
| [kvgate](https://github.com/karsawave/kvgate) | Verdict atas perubahan sebelum merge atau deploy |
| [kvemo](https://github.com/karsawave/kvemo) | Riwayat temuan audit: terbuka, diperbaiki, muncul lagi |
| [kvmap](https://github.com/karsawave/kvmap) | Apa saja yang terkena perubahan sebuah fungsi atau file |
| [GuShot](https://github.com/karsawave/gushot) | Screenshot untuk buku panduan |
| [kvarti](https://github.com/karsawave/kvarti) | Artikel untuk blog atau website, dengan metadata SEO dan GEO |

## Berkontribusi

Aturan kerja dan perintah test ada di [AGENTS.md](AGENTS.md).

## Lisensi

[MIT](LICENSE). Font Inter dan JetBrains Mono yang dibundel memakai SIL Open Font License. HyperFrames dan GSAP dipasang dari npm dengan lisensinya masing-masing.
