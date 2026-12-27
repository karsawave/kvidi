# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Thumbnail 1280x720 dari satu gambar di bukti/ dan teks maksimal 4 kata.

  uv run scripts/thumbnail.py videos/<slug>

Isian "thumbnail" di storyboard.json: aset, teks, redact, aman, dan zoom (opsional, bagian gambar yang dipakai).
Hasil: out/thumbnail.jpg dan build/thumbnail-200.png untuk cek keterbacaan.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import json
import os
import pathlib
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from gate import (Gagal, Hasil, baca_brief, baca_storyboard, cek_kotak, di_bukti, izin_kata, periksa_teks, profil,
                  wajib_lolos)
from render import SKILL, siapkan_gambar

PANEL = 560  # lebar panel teks di kiri. Kanan bawah tertutup label durasi YouTube


def tata_teks(teks, lebar, tinggi):
    """Ukuran terbesar yang muat, satu kata pun tidak dipotong."""
    for ukuran in range(150, 71, -4):
        font = ImageFont.truetype(str(SKILL / "assets/fonts/Inter.ttf"), ukuran)
        font.set_variation_by_axes([32, 800] if len(font.get_variation_axes()) == 2 else [800])
        baris = []
        for k in teks.split():
            if baris and font.getlength(f"{baris[-1]} {k}") <= lebar:
                baris[-1] += f" {k}"
            else:
                baris.append(k)
        if max(map(font.getlength, baris)) <= lebar and len(baris) * ukuran * 1.08 <= tinggi:
            return font, baris, ukuran * 1.08
    raise Gagal("thumbnail: teks terlalu panjang, pakai kata yang lebih pendek")


def buat(d):
    wajib_lolos(d)
    brief, t = baca_brief(d), baca_storyboard(d).get("thumbnail")
    if not isinstance(t, dict):
        raise Gagal("storyboard.json: thumbnail belum diisi")
    teks, aset, h = str(t.get("teks") or "").strip(), str(t.get("aset") or ""), Hasil()
    if not 1 <= len(teks.split()) <= 4:
        h.gagal.append("thumbnail: teks harus 1 sampai 4 kata")
    h.gagal += periksa_teks(teks, "thumbnail", diizinkan=izin_kata(brief))
    if t.get("aman") is not True:
        h.gagal.append("thumbnail: aman belum true, lihat gambarnya dulu")
    if not isinstance(t.get("redact"), list):
        h.gagal.append("thumbnail: redact wajib berupa daftar")
    if not di_bukti(d, aset):
        h.gagal.append("thumbnail: aset harus berkas di bukti/")
    elif isinstance(t.get("redact"), list):
        cek_kotak(d, "thumbnail", aset, t["redact"], h)
    if t.get("zoom") and not isinstance(t["zoom"], dict):
        h.gagal.append("thumbnail: zoom harus satu kotak")
    if h.gagal:
        raise Gagal("; ".join(h.gagal))

    warna = profil(d, brief)
    font, baris, langkah = tata_teks(teks, PANEL - 100, 600)
    with tempfile.TemporaryDirectory() as tmp:
        data = siapkan_gambar(d / aset, t["redact"], [t["zoom"]] if t.get("zoom") else [], pathlib.Path(tmp))
        with Image.open(pathlib.Path(tmp) / data["gambar"]["src"]) as im:
            for z in data["zoom"]:
                im = im.crop((round(z["x"]), round(z["y"]), round(z["x"] + z["w"]), round(z["y"] + z["h"])))
            foto = ImageOps.fit(im.convert("RGB"), (1280 - PANEL, 720), Image.LANCZOS)
    kanvas = Image.new("RGB", (1280, 720), warna["warna_dasar"])
    kanvas.paste(foto, (PANEL, 0))
    gambar = ImageDraw.Draw(kanvas)
    y = (720 - len(baris) * langkah) / 2
    for n, b in enumerate(baris):
        gambar.text((50, y), b, font=font, fill=warna["warna_aksen"] if n == len(baris) - 1 and n else "#f8fafc")
        y += langkah
    for folder in ("out", "build"):
        (d / folder).mkdir(exist_ok=True)
    sementara = d / "out/thumbnail.part"
    kanvas.save(sementara, "JPEG", quality=92, subsampling=0)
    os.replace(sementara, d / "out/thumbnail.jpg")
    kanvas.resize((200, 112), Image.LANCZOS).save(d / "build/thumbnail-200.png")
    return {"thumbnail": str(d / "out/thumbnail.jpg"), "cek_kecil": str(d / "build/thumbnail-200.png")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=pathlib.Path)
    d = ap.parse_args().folder
    if not d.is_dir():
        ap.error(f"folder {d} tidak ada")
    try:
        hasil = buat(d)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
