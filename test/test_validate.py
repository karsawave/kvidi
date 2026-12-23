"""Butuh ffmpeg di PATH. Klip dibuat dari sumber sintetis."""
import json
import pathlib
import subprocess
import sys

import pytest
from PIL import Image

import validate

META = """## Judul
App Homelab Pakai Domain Sendiri

## Janji terjawab
00:12

## Teks thumbnail
Tanpa nomor port

## Deskripsi
Saya lupa port Jellyfin. Sekarang cukup ketik namanya.

00:00 Masalah
00:10 Percobaan
01:05 Hasil

## Tag
traefik, homelab, reverse proxy
"""


def klip(path, w=1080, h=1920, detik=1, fps=30, vol=0.2, audio=True, extra=()):
    path.parent.mkdir(exist_ok=True)
    nada = f"{vol}*sin(2*PI*1000*t)"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=s={w}x{h}:r={fps}:d={detik}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"aevalsrc={nada}|{nada}:s=48000:d={detik}", "-c:a", "aac", "-b:a", "192k"]
    subprocess.run([*cmd, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", *extra, str(path)], check=True)


@pytest.fixture
def v(p):
    out = p.dir / "out"
    out.mkdir()
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("- [ ] Penonton", encoding="utf-8")
    p.out = out
    return p


def gagal(v, potongan):
    alasan = validate.periksa(v.dir).gagal
    assert any(potongan in a for a in alasan), alasan


def test_shorts_lolos_lewat_cli(v):
    klip(v.out / "shorts.mp4", detik=3)
    (v.dir / "build").mkdir()
    (v.dir / "build/gate-report.md").write_text("# Laporan\n\n## G6 Teknis\nlama", encoding="utf-8")
    r = subprocess.run([sys.executable, validate.__file__, str(v.dir)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads(r.stdout)["lolos"] is True
    laporan = (v.dir / "build/gate-report.md").read_text(encoding="utf-8")
    assert "# Laporan" in laporan and "LOLOS" in laporan and "lama" not in laporan


@pytest.mark.parametrize("opsi,potongan", [
    ({"w": 720, "h": 1280}, "720x1280"),
    ({"w": 1920, "h": 1080}, "1920x1080"),
    ({"fps": 25}, "fps"),
    ({"vol": 0.1}, "LUFS"),
    ({"vol": 0.4}, "LUFS"),
    ({"vol": 0.95}, "dBTP"),
    ({"audio": False}, "audio"),
    ({"extra": ("-ar", "44100")}, "48 kHz"),
    ({"extra": ("-pix_fmt", "yuv444p")}, "yuv420p"),
    ({"detik": 58.5}, "58 detik"),
])
def test_shorts_gagal(v, opsi, potongan):
    klip(v.out / "shorts.mp4", **{"detik": 3, **opsi})
    gagal(v, potongan)


def test_berkas_hilang_atau_rusak(v):
    gagal(v, "belum ada video")
    (v.out / "shorts.mp4").write_bytes(b"bukan video")
    gagal(v, "tidak terbaca")
    (v.out / "metadata.md").unlink()
    gagal(v, "metadata.md")


def test_demo_tanpa_suara_wajib_dua_orientasi(v):
    v.brief(mode="demo")
    for s in v.sb["scenes"]:
        s["suara"] = "tanpa"
    v.simpan()
    klip(v.out / "demo-vertikal.mp4", audio=False)
    gagal(v, "1920x1080")
    klip(v.out / "demo.mp4", w=1920, h=1080, audio=False)
    assert validate.periksa(v.dir).gagal == []


def test_longform(v):
    v.brief(mode="longform")
    gagal(v, "intro.mp4")
    for nama, detik in (("intro", 5), ("chapter-01", 3), ("end-card", 20)):
        klip(v.out / f"{nama}.mp4", 1920, 1080, detik, audio=False)
    for nama in ("naskah-av.md", "shot-list.md"):
        (v.out / nama).write_text("x", encoding="utf-8")
    Image.new("RGB", (1280, 720)).save(v.out / "thumbnail.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black@0.5:s=1920x1080:r=30:d=5,format=yuva444p10le",
                    "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", str(v.out / "lower-third.mov")], check=True)
    assert validate.periksa(v.dir).gagal == []
    klip(v.out / "chapter-01.mp4", 1920, 1080, 4, audio=False)
    gagal(v, "chapter-01.mp4")


def test_thumbnail(tmp_path):
    f = tmp_path / "thumbnail.jpg"
    Image.new("RGB", (1280, 720)).save(f)
    assert validate.cek_thumbnail(f) == []
    f.write_bytes(f.read_bytes() + b"\0" * (2_000_000 - f.stat().st_size))
    assert "2 MB" in str(validate.cek_thumbnail(f))
    Image.new("RGB", (1280, 700)).save(f)
    assert "1280x700" in str(validate.cek_thumbnail(f))
    Image.new("RGB", (1280, 720)).save(f, "PNG")
    assert "JPG" in str(validate.cek_thumbnail(f))


@pytest.mark.parametrize("lama,baru,potongan", [
    ("App Homelab Pakai", "A" * 60, "judul"),
    ("00:12", "", "janji"),
    ("Tanpa nomor port", "satu dua tiga empat lima", "thumbnail"),
    ("traefik, homelab", "x" * 500, "tag"),
    ("Saya lupa", "x" * 5000, "deskripsi"),
    ("00:00 Masalah", "00:05 Masalah", "00:00"),
    ("00:10 Percobaan\n", "", "minimal 3"),
    ("00:10", "00:09", "10 detik"),
    ("01:05", "00:08", "10 detik"),
    ("Saya lupa", "Saya \u2014 lupa", "em dash"),
    ("00:00 Masalah", "https://s.shopee.co.id/abc\n\n00:00 Masalah", "affiliate"),
])
def test_metadata_gagal(lama, baru, potongan):
    assert lama in META
    alasan = validate.cek_metadata(META.replace(lama, baru, 1), "longform")
    assert any(potongan in a for a in alasan), alasan


def test_metadata_lolos():
    assert validate.cek_metadata(META, "longform") == []
    tanpa_chapter = "\n".join(b for b in META.splitlines() if not b.startswith(("00:00", "00:10", "01:05")))
    assert validate.cek_metadata(tanpa_chapter, "shorts") == []
    assert "minimal 3" in str(validate.cek_metadata(tanpa_chapter, "longform"))
    affiliate = "Link di bawah adalah link affiliate.\nhttps://s.shopee.co.id/a\nhttps://amzn.to/b\n\n00:00 Masalah"
    assert validate.cek_metadata(META.replace("00:00 Masalah", affiliate), "longform") == []


@pytest.mark.parametrize("isi,potongan", [
    ("Dua jam saya salah menuduh DNS. #traefik #homelab #selfhosted", None),
    ("# TikTok\n\nDua jam saya salah menuduh DNS.\n\n- [ ] Cek warna #22d3ee di https://x.id/#a", None),
    ("Lupa port? #a #b #c #d", "4 hashtag"),
    ("Yuk simak caranya", "yuk simak"),
    ("Port \u2014 lupa", "em dash"),
])
def test_caption_platform(v, isi, potongan):
    (v.out / "tiktok.md").write_text(isi, encoding="utf-8")
    alasan = [a for a in validate.periksa(v.dir).gagal if "tiktok.md" in a]
    assert (alasan == []) if potongan is None else any(potongan in a for a in alasan), alasan
