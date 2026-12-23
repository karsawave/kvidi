"""Paket video panjang. Test terakhir butuh ffmpeg, Node, dan engine/node_modules."""
import json

import pytest
from PIL import Image

import gate
import package
import render
import thumbnail
import validate
from test_validate import META

NASKAH = """---
slug: traefik-homelab
status: draft
---

## s01
narasi: Saya lupa port Jellyfin terus. [jeda panjang]
suara: rekaman

## s02
layar: Homelab tanpa nomor port

## s03
layar: Kenapa port bikin repot

## s04
narasi: Saya buka log | lalu ketemu *satu baris* yang salah.
suara: tts

## s05
layar: pemilik

## s06
layar: Pasang HTTPS tanpa buka port
"""


@pytest.fixture
def lf(p):
    p.brief(mode="longform")
    p.tulis("naskah.md", NASKAH)
    gate.setujui(p.dir, "pemilik")

    def kartu(i, template, layar):
        return {"id": i, "template": template, "layar": layar}

    bukti = ["bukti/dashboard.png"]
    p.sb.update(format="longform", scenes=[
        {"id": "s01", "template": "rekam", "suara": "rekaman", "text": "Saya lupa port Jellyfin terus.",
         "visual": "Wajah pemilik di meja kerja", "setup": "Kamera", "sumber": bukti},
        kartu("s02", "title", "Homelab tanpa nomor port"), kartu("s03", "chapter-card", "Kenapa port bikin repot"),
        {"id": "s04", "template": "rekam", "suara": "tts", "text": "Saya buka log | lalu ketemu satu baris yang salah.",
         "visual": "Terminal, log Traefik", "setup": "Rekam layar", "sumber": bukti},
        kartu("s05", "lower-third", "pemilik"), kartu("s06", "end-card", "Pasang HTTPS tanpa buka port")])
    p.sb["thumbnail"] = {"aset": "bukti/dashboard.png", "teks": "Tanpa nomor port", "redact": [], "aman": True}
    p.simpan()
    return p


def test_paket_teks(lf):
    package.teks(lf.dir)
    out = lf.dir / "out"
    av = (out / "naskah-av.md").read_text(encoding="utf-8")
    assert "### 00:00 Pembuka" in av and "Kenapa port bikin repot" in av
    assert "| Wajah pemilik di meja kerja | Saya lupa port Jellyfin terus. [jeda panjang] (rekam asli) |" in av
    assert r"Saya buka log \| lalu ketemu *satu baris* yang salah. (tts)" in av
    shot = (out / "shot-list.md").read_text(encoding="utf-8")
    assert "## Setup: Kamera" in shot and "- [ ] 1. Wajah pemilik di meja kerja (00:00)" in shot
    assert "Tidak untuk anak" in (out / "checklist-upload.md").read_text(encoding="utf-8")


def test_paket_tidak_menimpa_centang(lf):
    package.teks(lf.dir)
    package.teks(lf.dir)  # belum disentuh, jadi boleh ditulis ulang
    f = lf.dir / "out/shot-list.md"
    f.write_text(f.read_text(encoding="utf-8").replace("[ ]", "[x]", 1), encoding="utf-8")
    with pytest.raises(gate.Gagal, match="shot-list.md"):
        package.teks(lf.dir)
    assert "[x]" in f.read_text(encoding="utf-8")
    package.teks(lf.dir, timpa=True)
    assert "[x]" not in f.read_text(encoding="utf-8")


def test_paket_visual_wajib(lf):
    del lf.sb["scenes"][0]["visual"]
    lf.simpan()
    with pytest.raises(gate.Gagal, match="s01: visual"):
        package.teks(lf.dir)


def test_checklist_tujuan_umum():
    brief = {"mode": "shorts", "tujuan": "umum"}
    assert "Video terkait" not in package.checklist(brief)
    assert "Video terkait" in package.checklist({**brief, "related_video": "https://youtu.be/dQw4w9WgXcQ"})


def test_nama_channel_di_kartu(lf):
    c = gate.profil(lf.dir, gate.baca_brief(lf.dir))
    assert render.data_channel(c, lf.sb["scenes"][1], 3)["kanal"] == "Homelab Contoh"


def test_checklist_gameplay_dan_affiliate():
    teks = package.checklist({"mode": "shorts", "sumber_uang": "affiliate"}, gameplay=True)
    assert "cek per video" in teks and "affiliate" in teks and "Video terkait" in teks


def test_thumbnail(lf):
    Image.new("RGB", (1600, 900), "white").save(lf.dir / "bukti/dashboard.png")
    f = lf.dir / "out/thumbnail.jpg"

    def buram():
        thumbnail.buat(lf.dir)
        with Image.open(f) as im:
            return sum(n for n, c in im.convert("RGB").getcolors(1280 * 720) if min(c) > 100 and max(c) < 225 and c[2] > c[0] + 6)
    tanpa = buram()
    lf.sb["thumbnail"]["redact"] = [{"x": 1200, "y": 400, "w": 200, "h": 100}]
    lf.simpan()
    assert buram() > tanpa + 2000  # kotak sensor ikut tercetak
    assert validate.cek_thumbnail(f) == []
    with Image.open(f) as im:
        assert im.convert("RGB").getpixel((5, 5)) == pytest.approx((15, 23, 42), abs=6)
    with Image.open(lf.dir / "build/thumbnail-200.png") as im:
        assert im.width == 200


@pytest.mark.parametrize("ubah,potongan", [
    ({"teks": "satu dua tiga empat lima"}, "4 kata"), ({"aman": False}, "aman"),
    ({"aset": "brief.yaml"}, "bukti/"), ({"teks": "Wajib tahu"}, "wajib tahu"),
    ({"redact": [{"x": 9000, "y": 0, "w": 5, "h": 5}]}, "di luar"), ({"teks": ""}, "teks"),
    ({"teks": "Supercalifragilisticexpialidocious"}, "terlalu panjang"),
])
def test_thumbnail_ditolak(lf, ubah, potongan):
    lf.sb["thumbnail"].update(ubah)
    lf.simpan()
    with pytest.raises(gate.Gagal, match=potongan):
        thumbnail.buat(lf.dir)


def test_kartu_lengkap_atau_ditolak(lf):
    lf.sb["scenes"][1]["template"] = "end-card"
    lf.simpan()
    with pytest.raises(gate.Gagal, match="title"):
        render.kartu(lf.dir)


@pytest.mark.render
def test_longform_sampai_lolos_g6(lf):
    """Syarat selesai Fase 4."""
    assert len(render.kartu(lf.dir)["dirender"]) == 4
    assert render.kartu(lf.dir)["dirender"] == []
    thumbnail.buat(lf.dir)
    package.teks(lf.dir)
    (lf.dir / "out/metadata.md").write_text(META, encoding="utf-8")
    assert validate.periksa(lf.dir).gagal == []
