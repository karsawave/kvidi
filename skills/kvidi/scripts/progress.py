# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Sisa target monetisasi YouTube dari statistik.csv yang diisi pemilik.

  uv run scripts/progress.py statistik.csv

channels.json harus ada di folder yang sama dengan berkas itu.
Kolom: tanggal (2026-12-20), channel, subscriber, jam_tonton, views_shorts_90, upload_90.
jam_tonton: video panjang publik 12 bulan terakhir. Tambahkan baris baru tiap kali mencatat, misalnya mingguan.
Kode keluar: 0 berhasil, 1 data salah, 2 perintah salah.
"""
import argparse
import csv
import datetime as dt
import json
import math
import pathlib
import sys

from gate import Gagal, baca, baca_angka, baca_channel

KOLOM = ["subscriber", "jam_tonton", "views_shorts_90", "upload_90"]
BERUBAH = dt.date(2027, 2, 1)
CATATAN = ("Perkiraan memakai laju rata-rata antara catatan pertama dan terakhir dalam 90 hari. "
           "Jam tonton yang lewat 12 bulan ikut hilang, jadi kenyataannya bisa lebih lama.")


def syarat(tingkat, hari):
    """Sumber: bagian 1 references/monetisasi.md."""
    if tingkat == "fan_funding":
        return {"subscriber": 500, "jam_tonton": 3000, "views_shorts_90": 3_000_000, "upload_90": 3}
    baru = hari >= BERUBAH
    return {"subscriber": 1000, "jam_tonton": 8000 if baru else 4000, "views_shorts_90": 20_000_000 if baru else 10_000_000, "upload_90": 0}


def muat(f):
    teks = baca(f)
    pembaca = csv.DictReader(teks.splitlines(), delimiter=";" if ";" in teks.partition("\n")[0] else ",")
    if kurang := [k for k in ["tanggal", "channel", *KOLOM] if k not in (pembaca.fieldnames or [])]:
        raise Gagal(f"{f.name}: kolom {', '.join(kurang)} tidak ada")
    channel, data = baca_channel(f.resolve().parent), {}
    for b in pembaca:
        n = pembaca.line_num
        try:
            tanggal = dt.date.fromisoformat((b["tanggal"] or "").strip())
        except ValueError:
            raise Gagal(f"{f.name} baris {n}: tanggal harus seperti 2026-12-20") from None
        if b["channel"] not in channel:
            raise Gagal(f"{f.name} baris {n}: channel harus {', '.join(channel)}")
        nilai = {k: baca_angka(b[k]) for k in KOLOM}
        if None in nilai.values():
            raise Gagal(f"{f.name} baris {n}: tulis angka bulat tanpa singkatan")
        data.setdefault(b["channel"], []).append((tanggal, nilai))
    if not data:
        raise Gagal(f"{f.name} belum berisi data")
    return {c: sorted(b, key=lambda x: x[0]) for c, b in data.items()}


def hari_lagi(sisa, laju):
    """Subscriber wajib, ditambah salah satu dari jam tonton atau views Shorts."""
    def butuh(k):
        return 0 if not sisa[k] else math.ceil(sisa[k] / laju[k]) if laju[k] > 0 else math.inf
    return max(butuh("subscriber"), min(butuh("jam_tonton"), butuh("views_shorts_90")))


def hitung(f, hari):
    hasil = {}
    for c, baris in muat(f).items():
        tanggal, kini = baris[-1]
        awal, lama = next(b for b in baris if (tanggal - b[0]).days <= 90)
        jarak = (tanggal - awal).days
        laju = {k: (kini[k] - lama[k]) / jarak if jarak else 0 for k in KOLOM}
        hasil[c] = {"dicatat": tanggal.isoformat(), "kini": kini}
        for tingkat in ("fan_funding", "iklan"):
            def hitung_sisa(pada):
                return {k: max(0, v - kini[k]) for k, v in syarat(tingkat, pada).items() if v}
            sisa = hitung_sisa(hari)
            tercapai = not sisa["subscriber"] and not sisa.get("upload_90") and (not sisa["jam_tonton"] or not sisa["views_shorts_90"])
            perkiraan = None
            if not tercapai and (n := hari_lagi(sisa, laju)) < 3650:
                if tanggal + dt.timedelta(n) >= BERUBAH:  # keburu syarat baru berlaku
                    n = hari_lagi(hitung_sisa(BERUBAH), laju)
                perkiraan = (tanggal + dt.timedelta(n)).isoformat() if n < 3650 else None
            hasil[c][tingkat] = {"tercapai": tercapai, "sisa": sisa, "perkiraan": perkiraan}
        if hari < BERUBAH:
            baru = syarat("iklan", BERUBAH)
            hasil[c]["mulai_1_feb_2027"] = f"{baru['jam_tonton']} jam tonton atau {baru['views_shorts_90']} views Shorts"
    return hasil


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("berkas", type=pathlib.Path)
    try:
        hasil = hitung(ap.parse_args().berkas, dt.date.today())
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, "channel": hasil, "catatan": CATATAN}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
