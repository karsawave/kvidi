# AGENTS.md

Repo ini berisi satu Agent Skill: `skills/kvidi/`. Untuk membuat video, ikuti [SKILL.md](skills/kvidi/SKILL.md)-nya. Aturan di bawah berlaku untuk mengubah skill itu sendiri.

## Cara kerja

1. Baca [docs/spesifikasi.md](docs/spesifikasi.md) sebelum menulis kode.
2. Ajukan rencana arsitektur per fase (alur data, struktur file, dampak, edge case). Tunggu kata **APPROVED** sebelum menulis kode.
3. Kerjakan satu fase sampai selesai beserta test-nya, baru lanjut ke fase berikutnya.
4. Jangan menghapus atau melewati test yang gagal. Perbaiki akar masalahnya.
5. Setelah tiap fase, beri ringkasan: alasan teknis, lalu risiko yang perlu dicek manual.
6. Kalau ada spesifikasi yang ambigu, tanya dulu. Jangan berasumsi.

## Aturan repo

- Isi skill berbahasa Indonesia, dan `SKILL.md` di bawah 500 baris. Skill ini umum: jangan menulis nama channel, brand, atau pemilik tertentu di dalamnya.
- `agents/kvidi-runner.md` dipakai kwav untuk `/kwav video`. Kalau format ringkasan atau statusnya berubah, sesuaikan juga "Video delegation" di SKILL.md kwav. Runner tidak pernah menyetujui sendiri.
- Dokumen pengguna berpasangan: `nama.md` (Inggris) dan `nama.id.md` (Indonesia). `docs/spesifikasi.md` hanya bahasa Indonesia.
- Tanpa em dash, en dash, karakter elipsis, atau kutip melengkung di mana pun. CI gagal kalau ada.
- Perubahan yang terasa oleh pengguna dicatat di `## Unreleased` pada `CHANGELOG.md`.
- `channels.json` di root adalah profil pribadi dan tidak ikut ke git.

## Test

```
uv run --no-project --with pytest --with "pyyaml<7" --with "pillow<14" --with playwright==1.66.1 pytest -m "not render"
```

Tanpa `-m "not render"`, test ikut merender video sungguhan. Itu butuh `npm ci --ignore-scripts --prefix skills/kvidi/engine`, ffmpeg, dan Chromium Playwright. Jalankan versi lengkap setelah mengubah `render.py`, `demo_capture.py`, `scene3d.py`, atau template, karena CI tidak merender.

## Rilis

Hanya saat diminta.

1. Naikkan versi di `skills/kvidi/SKILL.md` (frontmatter dan bagian "Status alat") dan `.claude-plugin/plugin.json`.
2. Ganti `## Unreleased` di `CHANGELOG.md` menjadi `## kvidi X.Y.Z · YYYY-MM-DD`.
3. Commit `Release X.Y.Z`, tag `vX.Y.Z`, lalu push keduanya. Workflow `release` membuat `kvidi.skill` dan menerbitkannya.
