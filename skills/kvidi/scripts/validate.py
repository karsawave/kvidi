# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""G6: periksa isi out/ sebelum diunggah. Butuh ffmpeg dan ffprobe di PATH.

  uv run scripts/validate.py videos/<slug>

Hasilnya dicetak sebagai JSON dan ditulis ke bagian G6 di build/gate-report.md.
Kode keluar: 0 lolos, 1 gagal, 2 perintah salah.
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image

from gate import REKAM_APP, Gagal, Hasil, baca, baca_brief, baca_storyboard, daftar, izin_kata, kata, periksa_teks, url_storyboard

KARTU = {"intro": ("maksimal", 5), "chapter": ("tepat", 3), "end-card": ("tepat", 20)}
MAKS_TUTORIAL = 300  # detik. Lebih panjang dari ini, pecah per pekerjaan
AFFILIATE = re.compile(
    r"https?://\S*(shopee\.|shope\.ee|tokopedia\.link|amzn\.to|amazon\.\S+[?&]tag=|[?&](ref|aff|aff_id|affiliate)=)", re.I)
WAKTU = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+\S")


def jalankan(*cmd):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(f):
    r = jalankan("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f)
    if r.returncode:
        raise Gagal(f"{f.name}: tidak terbaca, berkas rusak atau belum selesai")
    data = json.loads(r.stdout)
    jenis = {s["codec_type"]: s for s in reversed(data["streams"])}
    if "video" not in jenis:
        raise Gagal(f"{f.name}: tidak terbaca sebagai video")
    return jenis["video"], jenis.get("audio"), float(data["format"].get("duration", 0))


def loudness(f):
    r = jalankan("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-map", "0:a:0",
                 "-af", "loudnorm=print_format=json", "-f", "null", "-")
    blok = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if r.returncode or not blok:
        raise Gagal(f"{f.name}: audio tidak bisa diukur")
    data = json.loads(blok[0])
    return float(data["input_i"]), float(data["input_tp"])


def cek_video(f, mode, boleh_diam):
    v, a, detik = probe(f)
    salah = []
    jenis = next((k for k in KARTU if re.fullmatch(rf"{k}(-\d+)?", f.stem)), None)
    ukuran = (v["width"], v["height"])
    boleh = [(1920, 1080)] if jenis or mode in {"longform", "tutorial"} else [(1080, 1920)]
    if mode == "demo" and not jenis:
        boleh.append((1920, 1080))
    if ukuran not in boleh:
        salah.append(f"resolusi {ukuran[0]}x{ukuran[1]}, harus {' atau '.join(f'{w}x{t}' for w, t in boleh)}")
    if {v["r_frame_rate"], v["avg_frame_rate"]} != {"30/1"}:
        salah.append(f"fps {v['avg_frame_rate']}, harus 30 konstan")
    if v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p":
        salah.append(f"{v['codec_name']} {v['pix_fmt']}, harus H.264 yuv420p")
    if jenis:
        aturan, batas = KARTU[jenis]
        if detik > batas + 0.05 or (aturan == "tepat" and detik < batas - 0.05):
            salah.append(f"durasi {detik:.2f} detik, {aturan} {batas} detik")
        return [f"{f.name}: {s}" for s in salah]
    if ukuran[1] > ukuran[0] and detik > 58:
        salah.append(f"durasi {detik:.2f}, maksimal 58 detik")
    if mode == "tutorial" and detik > MAKS_TUTORIAL + 0.1:
        salah.append(f"durasi {detik:.0f} detik, maksimal {MAKS_TUTORIAL}")
    if not a:
        if not boleh_diam:
            salah.append("tidak punya audio")
    else:
        if a["codec_name"] != "aac" or a["sample_rate"] != "48000":
            salah.append(f"audio {a['codec_name']} {a['sample_rate']} Hz, harus AAC 48 kHz")
        lufs, puncak = loudness(f)
        if not (boleh_diam and lufs < -60) and not -15 <= lufs <= -13:
            salah.append(f"loudness {lufs} LUFS, harus -14 dengan toleransi 1")
        if puncak > -1:
            salah.append(f"true peak {puncak} dBTP, maksimal -1")
    return [f"{f.name}: {s}" for s in salah]


def cek_lower_third(f):
    v, _, detik = probe(f)
    ok = (v["codec_name"] == "prores" and v["pix_fmt"].startswith("yuva444")
          and (v["width"], v["height"]) == (1920, 1080) and v["avg_frame_rate"] == "30/1" and abs(detik - 5) <= 0.05)
    return [] if ok else [f"{f.name}: harus ProRes 4444 dengan alpha, 1920x1080, 30 fps, 5 detik"]


def cek_thumbnail(f):
    try:
        with Image.open(f) as im:
            fmt, ukuran = im.format, im.size
    except OSError:
        return [f"{f.name}: tidak terbaca"]
    salah = []
    if fmt != "JPEG":
        salah.append(f"{f.name}: format {fmt}, harus JPG")
    if ukuran != (1280, 720):
        salah.append(f"{f.name}: {ukuran[0]}x{ukuran[1]}, harus 1280x720")
    if f.stat().st_size >= 2_000_000:
        salah.append(f"{f.name}: harus di bawah 2 MB")
    return salah


def cek_chapter(deskripsi, wajib):
    mulai = []
    for baris in deskripsi.splitlines():
        if m := WAKTU.match(baris.strip()):
            mulai.append(int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]))
    if not mulai and not wajib:
        return []
    salah = []
    if len(mulai) < 3:
        salah.append(f"chapter baru {len(mulai)}, minimal 3")
    if mulai and mulai[0]:
        salah.append("chapter harus dimulai dari 00:00")
    if any(b - a < 10 for a, b in zip(mulai, mulai[1:])):
        salah.append("chapter harus urut dan masing-masing minimal 10 detik")
    return salah


def cek_affiliate(deskripsi):
    diungkap = False
    for baris in filter(str.strip, deskripsi.splitlines()):
        if AFFILIATE.search(baris):
            if not diungkap:
                return ["pengungkapan affiliate harus tepat di atas link affiliate"]
        else:  # satu pengungkapan berlaku untuk link affiliate yang berurutan di bawahnya
            diungkap = bool(re.search(r"affiliate|afiliasi", baris, re.I))
    return []


def cek_metadata(teks, mode, diizinkan=(), sumber=()):
    bagian = {}
    for blok in re.split(r"^## ", teks, flags=re.M)[1:]:
        nama, _, isi = blok.partition("\n")
        bagian[nama.strip().lower()] = isi.strip()
    judul, deskripsi = bagian.get("judul", ""), bagian.get("deskripsi", "")
    tag = [t.strip() for t in bagian.get("tag", "").replace("\n", ",").split(",") if t.strip()]
    salah = []
    if not judul or "\n" in judul or len(judul) > 70:
        salah.append(f"judul harus satu baris, 1 sampai 70 karakter (sekarang {len(judul)})")
    if not re.search(r"\d{1,2}:\d{2}|\bs\d{2}\b", bagian.get("janji terjawab", "")):
        salah.append("janji terjawab harus menyebut waktu atau id adegan tempat janji judul terbukti")
    if not deskripsi or len(deskripsi) > 5000:
        salah.append(f"deskripsi harus 1 sampai 5.000 karakter (sekarang {len(deskripsi)})")
    # YouTube ikut menghitung koma, dan tanda kutip untuk tag yang berisi spasi
    panjang = sum(len(t) + 2 * (" " in t) for t in tag) + max(0, len(tag) - 1)
    if panjang > 500:
        salah.append(f"tag {panjang} karakter, maksimal 500")
    thumb = bagian.get("teks thumbnail", "")
    if len(thumb.split()) > 4:
        salah.append(f"teks thumbnail {len(thumb.split())} kata, maksimal 4")
    if thumb and kata(thumb) == kata(judul):
        salah.append("teks thumbnail mengulang judul")
    salah += cek_chapter(deskripsi, mode == "longform") + cek_affiliate(deskripsi)
    tertulis = {u.rstrip(".,;") for u in re.findall(r"https?://\S+", deskripsi)}
    salah += [f"deskripsi belum mencantumkan sumber {u}" for u in sorted(set(sumber) - tertulis)]
    for nama in ("judul", "deskripsi", "tag", "teks thumbnail"):
        salah += periksa_teks(bagian.get(nama), nama, diizinkan=diizinkan)
    return [f"metadata.md: {s}" for s in salah]


def cek_caption(teks, nama, diizinkan=()):
    """Caption TikTok, Instagram, dan Facebook."""
    n = len(re.findall(r"(?<!\S)#(?![0-9a-fA-F]{6}\b)\w+", teks))  # kode warna bukan hashtag
    return ([f"{nama}: {n} hashtag, maksimal 3"] if n > 3 else []) + periksa_teks(teks, nama, diizinkan=diizinkan)


def periksa(d):
    h, out = Hasil(), d / "out"
    try:
        brief = baca_brief(d)
        mode = brief.get("mode")
        scenes = baca_storyboard(d)["scenes"]
        boleh_diam = mode in REKAM_APP and all(s.get("suara") == "tanpa" for s in scenes)
    except Gagal as e:
        return Hasil([str(e)])

    def coba(fungsi, *arg):
        try:
            h.gagal.extend(fungsi(*arg))
        except Gagal as e:
            h.gagal.append(str(e))

    wajib = ["metadata.md", "checklist-upload.md"]
    if mode == "longform":
        wajib += ["naskah-av.md", "shot-list.md", "intro.mp4", "chapter-01.mp4", "end-card.mp4",
                  "lower-third.mov", "thumbnail.jpg"]
    h.gagal += [f"out/{n} belum ada" for n in wajib if not (out / n).is_file()]
    video = sorted(out.glob("*.mp4"))
    if not video:
        h.gagal.append("out/ belum ada video mp4")
    for f in video:
        coba(cek_video, f, mode, boleh_diam)
    if mode == "demo" and video:
        ukuran = set()
        for f in video:
            try:
                v = probe(f)[0]
                ukuran.add((v["width"], v["height"]))
            except Gagal:
                pass  # sudah dilaporkan cek_video
        h.gagal += [f"demo butuh versi {w}x{t}" for w, t in ((1920, 1080), (1080, 1920)) if (w, t) not in ukuran]
    if (f := out / "lower-third.mov").is_file():
        coba(cek_lower_third, f)
    if (f := out / "thumbnail.jpg").is_file():
        coba(cek_thumbnail, f)
    if (f := out / "metadata.md").is_file():
        coba(lambda: cek_metadata(baca(f), mode, izin_kata(brief), url_storyboard(scenes)))
    for platform in ("tiktok", "instagram", "facebook"):
        if (f := out / f"{platform}.md").is_file():
            coba(lambda: cek_caption(baca(f), f.name, izin_kata(brief)))
    return h


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=pathlib.Path)
    d = ap.parse_args().folder
    if not d.is_dir():
        ap.error(f"folder {d} tidak ada")
    if hilang := [n for n in ("ffmpeg", "ffprobe") if not shutil.which(n)]:
        ap.error(f"{' dan '.join(hilang)} tidak ditemukan di PATH. Pasang ffmpeg, lalu buka ulang terminal")
    h = periksa(d)
    laporan = d / "build/gate-report.md"
    laporan.parent.mkdir(exist_ok=True)
    lama = laporan.read_text(encoding="utf-8").split("\n## G6 ")[0].rstrip() if laporan.exists() else "# Laporan gerbang"
    baru = [f"\n## G6 Teknis: {'GAGAL' if h.gagal else 'LOLOS'}", *daftar("Alasan:", h.gagal)]
    laporan.write_text(lama + "\n" + "\n".join(baru) + "\n", encoding="utf-8")
    print(json.dumps({"lolos": not h.gagal, **vars(h), "laporan": str(laporan)}, indent=2))
    return 1 if h.gagal else 0


if __name__ == "__main__":
    sys.exit(main())
