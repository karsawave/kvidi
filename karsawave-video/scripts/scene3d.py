# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "pillow>=10"]
# ///
"""Adegan 3D dari parameter storyboard, dirender Blender tanpa jendela. Template: judul-3d, alur-3d, angka-3d.

  uv run scripts/scene3d.py cek                         Blender terpasang dan versinya cukup
  uv run scripts/scene3d.py render videos/<slug> s03    build/3d-s03.mp4 tanpa suara, untuk dilihat cepat

Di alur biasa, render.py (Shorts) dan render.py kartu (video panjang) memanggil modul ini sendiri.
Pemasangan: winget install --id BlenderFoundation.Blender.LTS.4.5 -e
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import glob
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

from PIL import Image, ImageDraw, ImageFont

from gate import REF, TEMPLATE3D, Gagal, baca_brief, baca_json, baca_storyboard, kata

SKILL = REF.parent
FPS = 30
MAKS_DETIK = 6.0
VERSI_MIN = (4, 2)
PASANG = "Blender belum terpasang. Pasang dengan: winget install --id BlenderFoundation.Blender.LTS.4.5 -e"
# kotak isi 3D: Shorts di atas caption dan di dalam area aman; 16:9 menyisakan tepi 160 px
KOTAK = {(1080, 1920): (120, 296, 888, 1064), (1920, 1080): (160, 140, 1760, 940)}


# ---------- validasi (dipakai juga oleh G4) ----------
def periksa(s):
    """Daftar kesalahan parameter adegan 3D. Kosong berarti boleh dirender."""
    i, t = s.get("id"), s.get("template")
    salah = []
    di_naskah = set(kata(f"{s.get('text') or ''} {s.get('layar') or ''}"))

    def tidak_disebut(label):
        return not set(kata(label)) <= di_naskah

    if t == "judul-3d":
        layar = str(s.get("layar") or "").strip()
        if not layar:
            salah.append(f"{i}: judul-3d butuh layar")
        elif len(textwrap.wrap(layar, 14)) > 3:
            salah.append(f"{i}: layar judul-3d terlalu panjang, maksimal 3 baris x 14 karakter")
    elif t == "alur-3d":
        label = s.get("label")
        if not isinstance(label, list) or not 3 <= len(label) <= 6 or not all(isinstance(x, str) and x.strip() for x in label):
            salah.append(f"{i}: alur-3d butuh label berisi 3 sampai 6 teks")
        else:
            salah += [f"{i}: label '{x}' lebih dari 16 karakter" for x in label if len(x) > 16]
            salah += [f"{i}: label '{x}' tidak disebut di narasi atau layar" for x in label if tidak_disebut(x)]
    elif t == "angka-3d":
        batang = s.get("batang")
        if not isinstance(batang, list) or not 2 <= len(batang) <= 4:
            salah.append(f"{i}: angka-3d butuh batang berisi 2 sampai 4 data")
        else:
            for b in batang:
                if not isinstance(b, dict) or not str(b.get("label") or "").strip() or type(b.get("nilai")) not in (int, float) or b["nilai"] <= 0:
                    salah.append(f"{i}: tiap batang butuh label dan nilai angka lebih dari 0")
                    break
                if len(b["label"]) > 14 or len(str(b.get("teks") or "")) > 10:
                    salah.append(f"{i}: label batang maksimal 14 karakter, teks angka maksimal 10")
                if tidak_disebut(b["label"]):
                    salah.append(f"{i}: label '{b['label']}' tidak disebut di narasi atau layar")
        if not (s.get("sumber") or s.get("assets")):
            salah.append(f"{i}: angka-3d wajib punya sumber, angkanya harus bisa dibuktikan")
    return salah


# ---------- Blender ----------
def cari_blender():
    for k in (os.environ.get("KARSAWAVE_BLENDER"), shutil.which("blender"),
              *sorted(glob.glob("C:/Program Files/Blender Foundation/Blender*/blender.exe"), reverse=True)):
        if k and pathlib.Path(k).is_file():
            return k
    raise Gagal(PASANG)


def lingkungan():
    """Blender menjalankan Python, jadi rahasia di environment tidak ikut."""
    return {k: v for k, v in os.environ.items() if not re.search(r"KEY|TOKEN|SECRET|PASS|CREDENTIAL", k, re.I)}


def cek():
    b = cari_blender()
    r = subprocess.run([b, "-b", "--factory-startup", "--version"], capture_output=True, text=True, timeout=120, env=lingkungan())
    m = re.search(r"Blender (\d+)\.(\d+)\.(\d+)", r.stdout)
    if not m:
        raise Gagal(f"versi Blender tidak terbaca dari {b}")
    if tuple(map(int, m.groups()[:2])) < VERSI_MIN:
        raise Gagal(f"Blender {m[0]} terlalu lama, minimal {VERSI_MIN[0]}.{VERSI_MIN[1]}. {PASANG}")
    return {"blender": b, "versi": ".".join(m.groups())}


# ---------- teks di atas gambar (sama dengan shorts.html) ----------
def huruf(ukuran, tebal):
    f = ImageFont.truetype(str(SKILL / "assets/fonts/Inter.ttf"), ukuran)
    f.set_variation_by_axes([min(ukuran, 32), tebal] if len(f.get_variation_axes()) == 2 else [tebal])
    return f


def bungkus(teks, font, lebar):
    baris = []
    for k in teks.split():
        if baris and font.getlength(f"{baris[-1]} {k}") <= lebar:
            baris[-1] += f" {k}"
        else:
            baris.append(k)
    return baris


def gambar_layar(ukuran, layar):
    """Teks layar di atas isi 3D, seperti #layar di shorts.html. Mengembalikan (gambar, tinggi)."""
    im = Image.new("RGBA", ukuran)
    if not layar:
        return im, 0
    tegak = ukuran[1] > ukuran[0]
    x, y, lebar, besar = (120, 296, 768, 80) if tegak else (160, 96, 1600, 72)
    font = huruf(besar, 800)
    baris = bungkus(layar, font, lebar)
    for n, b in enumerate(baris):
        ImageDraw.Draw(im).text((x, y + (n + 0.5) * besar * 1.08), b, font=font, fill="#f8fafc", anchor="lm")
    return im, round(len(baris) * besar * 1.08)


def gambar_caption(ukuran, teks):
    """Caption seperti .caption di shorts.html: kiri 120, atas 1104, 48 px, tinggi baris 1,3."""
    im = Image.new("RGBA", ukuran)
    font = huruf(48, 700)
    for n, b in enumerate(teks.split("\n")):
        ImageDraw.Draw(im).text((120, 1104 + (n + 0.5) * 48 * 1.3), b, font=font, fill="#f8fafc", anchor="lm")
    return im


# ---------- proyek ----------
def tulis(folder, s, ukuran, frame, channel, caption=()):
    """Tulis params.json, skrip Blender, dan font ke folder. Isi folder sekaligus menjadi kunci cache."""
    if salah := periksa(s):
        raise Gagal("; ".join(salah))
    if frame / FPS > MAKS_DETIK + 1e-6:
        raise Gagal(f"{s['id']}: adegan 3D {frame / FPS:.1f} detik, maksimal {MAKS_DETIK:.0f}. Pecah narasinya jadi dua adegan")
    t = s["template"]
    layar = "" if t == "judul-3d" else str(s.get("layar") or "").strip()
    x0, y0, x1, y1 = KOTAK[ukuran]
    _, tinggi_layar = gambar_layar(ukuran, layar)
    if tinggi_layar:
        y0 += tinggi_layar + 48
    p = {"template": t, "ukuran": list(ukuran), "frame": frame, "font": "Inter.ttf", "kotak": [x0, y0, x1, y1],
         "dasar": channel["warna_dasar"], "aksen": channel["warna_aksen"], "layar": layar, "caption": list(caption)}
    if t == "judul-3d":
        p["baris"] = textwrap.wrap(s["layar"].strip(), 14)
    elif t == "alur-3d":
        p["label"] = [x.strip() for x in s["label"]]
    else:
        p["batang"] = [{"label": b["label"].strip(), "nilai": b["nilai"], "teks": str(b.get("teks") or f"{b['nilai']:g}")} for b in s["batang"]]
    (folder / "params.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(SKILL / "assets/blender/adegan.py", folder)
    shutil.copy(SKILL / "assets/fonts/Inter.ttf", folder)
    return len(layar) + len(" ".join(p.get("baris") or p.get("label") or [b["label"] for b in p.get("batang", [])]))


def render(folder, tujuan):
    """Blender menggambar frame, lalu layar dan caption ditempel, lalu di-encode seperti keluaran HyperFrames."""
    p = baca_json(folder / "params.json", dict)
    frame_dir = pathlib.Path(tempfile.mkdtemp(prefix="frame-", dir=folder.parent if folder.parent.exists() else None))
    try:
        r = subprocess.run([cari_blender(), "-b", "--factory-startup", "-noaudio", "-P", str(folder / "adegan.py"), "--",
                            str(folder / "params.json"), str(frame_dir)], capture_output=True, text=True, timeout=1800, env=lingkungan())
        gambar = sorted(frame_dir.glob("f_*.png"))
        if r.returncode or len(gambar) != p["frame"]:
            ekor = "\n".join((r.stdout + r.stderr).strip().splitlines()[-6:])
            raise Gagal(f"Blender gagal ({len(gambar)} dari {p['frame']} frame): {ekor[-500:]}")
        ukuran = tuple(p["ukuran"])
        layar, _ = gambar_layar(ukuran, p["layar"])
        sementara = tujuan.with_suffix(".part.mp4")
        proses = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "{}x{}".format(*ukuran), "-r", str(FPS), "-i", "-",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
             "-bf", "0", "-preset", "veryfast", "-crf", "16", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-video_track_timescale", "15360", "-an", str(sementara)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        cache = {}
        try:
            for n, f in enumerate(gambar):
                detik = n / FPS
                aktif = next((c["teks"] for c in p["caption"] if c["mulai"] <= detik < c["mulai"] + c["lama"]), None)
                if aktif not in cache:
                    cache[aktif] = Image.alpha_composite(layar, gambar_caption(ukuran, aktif)) if aktif else layar
                with Image.open(f) as im:
                    hasil = im.convert("RGBA")
                proses.stdin.write(Image.alpha_composite(hasil, cache[aktif]).convert("RGB").tobytes())
            _, galat = proses.communicate()
        except OSError:
            _, galat = proses.communicate()
        finally:
            if proses.poll() is None:
                proses.kill()
        if proses.returncode:
            sementara.unlink(missing_ok=True)
            raise Gagal(f"ffmpeg gagal: {galat.decode(errors='replace')[-400:]}")
        os.replace(sementara, tujuan)
    finally:
        shutil.rmtree(frame_dir, ignore_errors=True)


# ---------- perintah ----------
def render_satu(d, i):
    """Lihat satu adegan 3D tanpa suara dan tanpa P1: durasi dari 'durasi' atau 4 detik."""
    brief, sb = baca_brief(d), baca_storyboard(d)
    s = next((x for x in sb["scenes"] if x.get("id") == i), None)
    if not s or s.get("template") not in TEMPLATE3D:
        raise Gagal(f"{i} bukan adegan 3D di storyboard.json")
    channel = baca_json(REF / "channels.json", dict)["channels"][brief["channel"]]
    ukuran = (1080, 1920) if brief["mode"] == "shorts" else (1920, 1080)
    detik = s.get("durasi", 4)
    if type(detik) not in (int, float) or not 1 <= detik <= MAKS_DETIK:
        raise Gagal(f"{i}: durasi 1 sampai {MAKS_DETIK:.0f} detik")
    (d / "build").mkdir(exist_ok=True)
    tujuan = d / "build" / f"3d-{i}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp) / "proyek"
        folder.mkdir()
        tulis(folder, s, ukuran, round(detik * FPS), channel)
        render(folder, tujuan)
    return {"tonton": str(tujuan)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("perintah", choices=["cek", "render"])
    ap.add_argument("folder", type=pathlib.Path, nargs="?")
    ap.add_argument("adegan", nargs="?")
    a = ap.parse_args()
    if a.perintah == "render" and (not a.folder or not a.folder.is_dir() or not a.adegan):
        ap.error("render butuh folder video dan id adegan")
    if a.perintah == "render" and not shutil.which("ffmpeg"):
        ap.error("ffmpeg tidak ditemukan di PATH")
    try:
        hasil = cek() if a.perintah == "cek" else render_satu(a.folder, a.adegan)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
