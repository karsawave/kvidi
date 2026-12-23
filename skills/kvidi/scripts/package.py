# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Berkas teks paket produksi dari naskah yang disetujui dan storyboard.

  uv run scripts/package.py videos/<slug> [--timpa]

Longform: out/naskah-av.md, out/shot-list.md, dan out/checklist-upload.md. Mode lain: hanya checklist.
Berkas yang sudah diubah pemilik, misalnya dicentang, tidak ditimpa tanpa --timpa.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import hashlib
import json
import pathlib
import sys

from gate import Gagal, adegan_naskah, baca_brief, baca_json, baca_naskah, baca_storyboard, kata, monetisasi, profil, wajib_lolos

KATA_PER_DETIK = 2.3  # patokan awal, ganti setelah ada rekaman pemilik
DETIK_KARTU = {"title": 3, "chapter-card": 3, "end-card": 20, "lower-third": 0}


def jam(detik):
    return f"{int(detik) // 60:02d}:{int(detik) % 60:02d}"


def sel(teks):
    return " ".join(str(teks).split()).replace("|", r"\|")


def naskah_dan_shot(d):
    """Return (naskah-av, shot-list, perkiraan detik)."""
    scenes, naskah = baca_storyboard(d)["scenes"], adegan_naskah(baca_naskah(d)[1])
    tabel = ["", "| Visual | Audio |", "|---|---|"]
    av, setup, t, nomor = ["### 00:00 Pembuka", *tabel], {}, 0.0, 0
    for s in scenes:
        i, template, layar = s["id"], s.get("template"), s.get("layar") or ""
        narasi = naskah[i].get("narasi", "")
        if template == "chapter-card":
            av += ["", f"### {jam(t)} {layar}", *tabel]
        if template in DETIK_KARTU:
            visual = f"Kartu {template}: {layar}"
        elif template == "rekam":
            visual = str(s.get("visual") or "").strip()
            if not visual or not s.get("setup"):
                raise Gagal(f"{i}: visual dan setup wajib diisi untuk adegan yang direkam")
            nomor += 1
            setup.setdefault(str(s["setup"]), []).append(f"- [ ] {nomor}. {sel(visual)} ({jam(t)})")
        else:
            visual = s.get("visual") or f"{template}: {', '.join(s.get('assets') or [])}"
        asal = {"rekaman": " (rekam asli)", "tts": " (tts)"}.get(s.get("suara"), "") if narasi else ""
        av.append(f"| {sel(visual)} | {sel(narasi)}{asal} |")
        t += (len(kata(narasi)) / KATA_PER_DETIK + 0.8 * narasi.count("[jeda panjang]") + 0.3 * narasi.count("[jeda]")
              + DETIK_KARTU.get(template, 0.3))
    kepala = f"Waktu di berkas ini perkiraan dari jumlah kata (total {jam(t)}). Cocokkan lagi setelah diedit."
    shot = [b for nama, daftar in setup.items() for b in ["", f"## Setup: {nama}", *daftar]]
    return "\n".join(["# Naskah AV", "", kepala, "", *av]), "\n".join(["# Shot list", "", kepala, *shot])


def checklist(brief, gameplay=False):
    """Nilai dari bagian 7 references/monetisasi.md."""
    uang = str(brief.get("sumber_uang"))
    butir = [
        "Penonton: cek per video, \"Untuk anak\" kalau gamenya menyasar anak" if gameplay
        else "Penonton: Tidak untuk anak, kecuali videonya memang menyasar anak",
        "AI use: Tidak. Pilih Ya kalau ada musik AI, adegan realistis AI, atau suara AI bawaan (kloning suara pemilik tidak termasuk)",
        "Promosi berbayar: centang kalau ada sponsor, bayaran, endorsement, atau produk gratis dari brand",
    ]
    if "affiliate" in uang:
        butir.append("Kalimat pengungkapan affiliate ada tepat di atas link")
    if brief["mode"] != "longform":
        if monetisasi(brief) and brief["mode"] != "tutorial" or brief.get("related_video"):
            butir.append("Video terkait dipasang, menuju video panjang")
    else:
        butir += ["Waktu chapter di deskripsi dicocokkan dengan video yang sudah diedit", "End screen dipasang di 20 detik terakhir"]
    butir += ["Judul, deskripsi, dan tag disalin dari metadata.md", "Thumbnail terpasang", "Musik hanya dari YouTube Audio Library",
              "Setelah terbit: tambahkan slug, judul, dan outline ke published.json"]
    kepala = [] if monetisasi(brief) else ["Lewati butir khusus YouTube kalau videonya tidak diunggah ke sana.", ""]
    return "\n".join(["# Checklist upload", "", *kepala, *[f"- [ ] {b}" for b in butir]])


def teks(d, timpa=False):
    wajib_lolos(d)
    brief = baca_brief(d)
    isi = {"checklist-upload.md": checklist(brief, profil(d, brief)["gameplay"])}
    if brief["mode"] == "longform":
        isi["naskah-av.md"], isi["shot-list.md"] = naskah_dan_shot(d)
    out, catatan_f = d / "out", d / "build/paket.json"
    out.mkdir(exist_ok=True)
    catatan = baca_json(catatan_f, dict) if catatan_f.exists() else {}

    def sidik(b):
        return hashlib.sha256(b).hexdigest()

    diubah = [n for n in isi if (out / n).exists() and sidik((out / n).read_bytes()) != catatan.get(n)]
    if diubah and not timpa:
        raise Gagal(f"{', '.join(diubah)} sudah diubah tangan. Pakai --timpa hanya kalau pemilik setuju isinya diganti")
    for n, t in isi.items():
        data = (t + "\n").encode()
        (out / n).write_bytes(data)
        catatan[n] = sidik(data)
    catatan_f.write_text(json.dumps(catatan, indent=2), encoding="utf-8")
    return {"ditulis": [str(out / n) for n in isi]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=pathlib.Path)
    ap.add_argument("--timpa", action="store_true", help="ganti berkas yang sudah diubah tangan")
    a = ap.parse_args()
    if not a.folder.is_dir():
        ap.error(f"folder {a.folder} tidak ada")
    try:
        hasil = teks(a.folder, a.timpa)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
