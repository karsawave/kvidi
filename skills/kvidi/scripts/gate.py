# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Gerbang G0 sampai G5 untuk satu folder video.

  uv run scripts/gate.py cek videos/<slug> [--sampai G3]
  uv run scripts/gate.py setujui videos/<slug> --oleh pemilik [--tahap audio|pratinjau|demo]

"cek" berhenti di gerbang pertama yang gagal, menulis build/gate-report.md, dan mencetak JSON.
"setujui" hanya dijalankan setelah pemilik menyetujui naskah, audio, atau pratinjau itu di chat.
Kode keluar: 0 lolos, 1 gerbang gagal, 2 perintah salah.
"""
import argparse
import csv
import datetime
import functools
import hashlib
import json
import pathlib
import re
import sys
import urllib.parse
from dataclasses import dataclass, field

import yaml
from PIL import Image

import sensor

REF = pathlib.Path(__file__).resolve().parents[1] / "references"
KEMASAN = {"title", "chapter-card", "lower-third", "end-card"}
TEMPLATE3D = {"judul-3d", "alur-3d", "angka-3d"}  # dirender oleh scene3d.py
SIMULASI = "simulasi-2d"  # dihitung oleh simulasi.py
KUTIPAN, MAKS_KUTIPAN = "kutipan", 160  # huruf
TANPA_BUKTI = KEMASAN | TEMPLATE3D | {SIMULASI, KUTIPAN}
CERITA = ("kendala", "hasil", "pendapat")  # tanpa ini naskah bisa ditulis siapa saja
SUMBER_UANG = {"iklan", "affiliate", "jasa", "produk"}
MODE = {"shorts", "longform", "demo", "tutorial"}
REKAM_APP = {"demo", "tutorial"}  # direkam dari aplikasinya lewat demo.yaml
TUJUAN = {"monetisasi", "umum"}
SUARA = ["rekaman", "tts"]
GAMBAR = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
BINER = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".wav", ".mp3", ".m4a", ".pdf", ".zip"}
ANGKA = re.compile(
    r"\d|\b(dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|seratus|seribu|belas|puluh|ratus|ribu|juta"
    r"|two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|thousand|million)\b", re.I)
SALAM = re.compile(r"\W*(halo|hallo|hai|hi|hello|hey|assalamu\w*|selamat (pagi|siang|sore|malam|datang)|welcome)\b", re.I)
POLA_SLOP = (
    ("bukan X tapi Y", re.compile(
        r"\b(bukan|tidak hanya|nggak cuma|not only|not just)\b[^.?!]{1,60}\b(tapi|tetapi|melainkan|but)\b"
        r"|\bini bukan\b[^.?!]{1,60}, ini\b|\b(it's|this is) not\b[^.?!]{1,60}, (it's|this is)\b", re.I)),
    ("tiga serangkai", re.compile(r"\b\w+, \w+,? (dan|and) \w+", re.I)),
)
VIDEO_YT = re.compile(r"https?://(?:www\.|m\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})(?![\w-])")
RAWAN = re.compile(r"\b(crack\w*|keygen|iptv|bajakan|torrent|bypass|warez)\b", re.I)
RAHASIA = re.compile(
    r"AKIA[0-9A-Z]{16}|AIza[\w-]{30,}|gh[pousr]_\w{30,}|github_pat_\w{30,}|\bsk-[\w-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY"
    r"|(?:password|passwd|secret|token|api[_-]?key)[\"']?\s*[:=]\s*[\"']?[^\s\"'$<{*]{4,}"
    r"|[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
ISI_REFERENSI = ("judul", "penerbit", "jenis", "dicek", "kutipan", "mendukung")
JENIS_SUMBER = ("dokumentasi", "standar", "makalah", "data", "lembaga")
BUKAN_SUMBER = re.compile(  # jawaban AI, hasil pencarian, dan rangkuman yang isinya bisa diubah siapa saja
    r"(^|\.)(wikipedia\.org|quora\.com|brainly\.\w+|chatgpt\.com|chat\.openai\.com|gemini\.google\.com|claude\.ai"
    r"|perplexity\.ai|copilot\.microsoft\.com|bing\.com|duckduckgo\.com)$|^(www\.)?google\.[a-z.]+$")
CEK_MATA = [
    "Semua data sensitif di gambar sudah tertutup (API key, email, IP publik, nama pelanggan).",
    "Angka di naskah benar-benar cocok dengan sumbernya. Skrip hanya memeriksa bahwa sumber tercantum.",
    "Tiap URL di referensi.md dibuka pemilik: halamannya ada, kutipannya sama persis, dan narasinya tidak lebih kuat dari kutipan.",
    "Tidak ada avatar AI, materi bajakan, atau cara masuk sistem tanpa izin.",
    "Video game: tanpa kekerasan grafis di thumbnail dan 15 detik pertama.",
]


class Gagal(Exception):
    """Masalah pada bahan. Pesannya langsung dibaca Claude dan pemilik."""


@dataclass
class Hasil:
    gagal: list = field(default_factory=list)
    peringatan: list = field(default_factory=list)
    dilewati: bool = False


# ---------- membaca berkas ----------
def baca(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise Gagal(f"{path.name} belum ada") from None
    except UnicodeDecodeError:
        raise Gagal(f"{path.name} bukan UTF-8, simpan ulang sebagai UTF-8") from None


def baca_yaml(teks, nama):
    try:
        data = yaml.safe_load(teks) or {}
    except yaml.YAMLError as e:
        raise Gagal(f"{nama} tidak terbaca: {str(e).splitlines()[0]}") from None
    if not isinstance(data, dict):
        raise Gagal(f"{nama} harus berisi pasangan kunci dan nilai")
    return data


def baca_json(path, jenis):
    try:
        data = json.loads(baca(path))
    except json.JSONDecodeError as e:
        raise Gagal(f"{path.name} tidak terbaca: baris {e.lineno}, {e.msg}") from None
    if not isinstance(data, jenis) or (jenis is list and not all(isinstance(x, dict) for x in data)):
        raise Gagal(f"{path.name} bentuknya salah")
    return data


def baca_brief(d):
    return baca_yaml(baca(d / "brief.yaml"), "brief.yaml")


def monetisasi(brief):
    """Tujuan kosong atau salah tulis tetap memakai aturan monetisasi, supaya gerbang tidak longgar diam-diam."""
    return str(brief.get("tujuan") or "").strip().lower() != "umum"


def kontras(a, b):
    """Rasio kontras WCAG dua warna #RRGGBB."""
    def terang(w):
        c = [int(w[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    x, y = sorted((terang(a), terang(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def baca_channel(root):
    """Semua profil di channels.json milik pemilik, di folder yang berisi videos/."""
    f = root / "channels.json"
    if not f.exists():
        raise Gagal(f"{f} belum ada. Salin dari assets/channels.json di folder skill, lalu isi profil channel pemilik")
    semua = baca_json(f, dict).get("channels")
    if not isinstance(semua, dict) or not semua:
        raise Gagal("channels.json: channels harus berisi minimal satu profil")
    hasil = {}
    for nama, c in semua.items():
        salah = f"channels.json, {nama}: "
        if not isinstance(c, dict):
            raise Gagal(salah + "profil harus berisi pasangan kunci dan nilai")
        if not re.fullmatch(r"[a-z]{2,3}", str(c.get("bahasa"))):
            raise Gagal(salah + "bahasa harus kode seperti id atau en")
        for kunci in ("warna_dasar", "warna_aksen"):
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(c.get(kunci))):
                raise Gagal(salah + f"{kunci} harus seperti #0F172A")
        if kontras(c["warna_dasar"], "#F8FAFC") < 4.5:
            raise Gagal(salah + "warna_dasar terlalu terang, teks template berwarna putih")
        gameplay = c.get("gameplay", False)
        if not isinstance(gameplay, bool):
            raise Gagal(salah + "gameplay harus true atau false")
        suara = c.get("suara", SUARA)
        if not isinstance(suara, list) or not suara or any(s not in SUARA for s in suara):
            raise Gagal(salah + f"suara harus daftar berisi {' atau '.join(SUARA)}")
        if gameplay:  # komentar gameplay wajib suara asli
            suara = ["rekaman"]
        hasil[nama] = {**c, "nama": str(c.get("handle") or c.get("nama") or nama), "gameplay": gameplay, "suara": suara}
    return hasil


def profil(d, brief):
    """Profil channel untuk satu folder video."""
    semua, nama = baca_channel(d.resolve().parents[1]), str(brief.get("channel"))
    if nama not in semua:
        raise Gagal(f"brief.yaml: channel harus salah satu dari {', '.join(sorted(semua))}")
    return semua[nama]


def baca_naskah(d):
    """Return (frontmatter, isi)."""
    m = re.match(r"---\n(.*?)\n---\n(.*)", baca(d / "naskah.md"), re.S)
    if not m:
        raise Gagal("naskah.md belum punya frontmatter di antara dua baris ---")
    return m.groups()


def adegan_naskah(isi):
    """{id: {narasi, layar, ...}} dari bagian '## s01'."""
    hasil = {}
    for blok in re.split(r"^## ", isi, flags=re.M)[1:]:
        judul, _, sisa = blok.partition("\n")
        data, kunci = {}, None
        for baris in sisa.splitlines():
            m = re.match(r"(narasi|layar|bukti|suara|gaya|sumber):\s*(.*)", baris)
            if m:
                kunci = m[1]
                data[kunci] = m[2].strip()
            elif kunci and baris.strip():
                data[kunci] += " " + baris.strip()
        hasil[judul.strip()] = data
    return hasil


def url_naskah(isi):
    """URL yang dipakai sebagai bukti di naskah."""
    return {u.rstrip(".,;") for a in adegan_naskah(isi).values() for k in ("bukti", "sumber")
            for u in re.findall(r"https?://\S+", a.get(k, ""))}


def url_storyboard(scenes):
    return {f for s in scenes for k in ("assets", "sumber") for f in s.get(k) or [] if f.startswith(("http://", "https://"))}


def baca_referensi(d):
    """[(url, isian)] dari bagian '## https://...' di referensi.md. Kosong kalau berkasnya belum ada."""
    if not (d / "referensi.md").exists():
        return []
    hasil = []
    for blok in re.split(r"^## ", baca(d / "referensi.md"), flags=re.M)[1:]:
        url, _, sisa = blok.partition("\n")
        data, kunci = {}, None
        for baris in sisa.splitlines():
            if m := re.match(rf"({'|'.join(ISI_REFERENSI)}):\s*(.*)", baris):
                kunci = m[1]
                data[kunci] = m[2].strip()
            elif kunci and baris.strip():
                data[kunci] = f"{data[kunci]} {baris.strip()}".strip()
        hasil.append((url.strip(), data))
    return hasil


def periksa_referensi(d, dipakai):
    """Kelengkapan catatan sumber. Benar tidaknya isi halaman tetap diperiksa editor dan pemilik."""
    catatan = baca_referensi(d)
    gagal = [f"{u} belum dicatat di referensi.md" for u in sorted(dipakai - {u for u, _ in catatan})]
    for url, data in catatan:
        salah = f"referensi.md, {url}: "
        host = urllib.parse.urlsplit(url).hostname if re.fullmatch(r"https?://\S+", url) else None
        if not host:
            gagal.append(salah + "judul bagian harus URL")
        elif BUKAN_SUMBER.search(host):
            gagal.append(salah + "bukan sumber asli, telusuri dan catat sumber aslinya")
        if kosong := [k for k in ISI_REFERENSI if not data.get(k)]:
            gagal.append(salah + f"{', '.join(kosong)} masih kosong")
        if data.get("jenis") and data["jenis"].lower() not in JENIS_SUMBER:
            gagal.append(salah + f"jenis harus salah satu dari {', '.join(JENIS_SUMBER)}")
        if data.get("dicek"):
            try:
                if datetime.date.fromisoformat(data["dicek"]) > datetime.date.today():
                    gagal.append(salah + "tanggal dicek belum terjadi")
            except ValueError:
                gagal.append(salah + "dicek harus tanggal seperti 2026-12-23")
    return gagal


def baca_storyboard(d):
    sb = baca_json(d / "storyboard.json", dict)
    scenes = sb.get("scenes")
    if not isinstance(scenes, list) or not scenes or not all(isinstance(s, dict) for s in scenes):
        raise Gagal("storyboard.json: scenes harus berisi daftar adegan")
    for s in scenes:
        for kunci in ("assets", "sumber"):
            nilai = s.get(kunci) or []
            if not isinstance(nilai, list) or not all(isinstance(x, str) for x in nilai):
                raise Gagal(f"storyboard.json, {s.get('id')}: {kunci} harus daftar teks")
    return sb


# ---------- teks ----------
def kata(teks):
    """Kata yang diucapkan, tanpa penanda [jeda], <short pause>, dan *tekanan*."""
    return re.findall(r"\w+", re.sub(r"\[[^\]]*\]|<[^>]*>", " ", str(teks or "")).lower())


def letak_kata(teks, pada):
    """Tiap kemunculan `pada` di narasi: (bagian huruf yang sudah lewat, 0 sampai 1, dan apakah tepat setelah jeda)."""
    teks = re.sub(r"\[jeda[^\]]*\]|<[^>]*pause>", "\n", str(teks or ""))
    teks = re.sub(r"[ \t]+", " ", re.sub(r"\[[^\]]*\]|<[^>]*>|\*", "", teks)).strip()
    if not (cari := kata(pada)):
        return []
    def huruf(t):
        return len(t.replace("\n", ""))
    frasa = r"\W+".join(map(re.escape, cari))
    return [(huruf(teks[:m.start()]) / huruf(teks), teks[:m.start()].rstrip(" ")[-1:] in tuple(".!?,:;\n"))
            for m in re.finditer(rf"(?<!\w){frasa}(?!\w)", teks, re.I)]


def cek_pada(s, pada):
    """Return (letaknya di narasi, pesan salah). Salah satunya None."""
    i = s.get("id")
    if s.get("suara") not in SUARA:
        return None, f"{i}: pada hanya untuk adegan bersuara"
    ada = letak_kata(s.get("text"), pada)
    if len(ada) == 1:
        return ada[0][0], None
    return None, f'{i}: pada "{pada}" ' + ("muncul lebih dari sekali, tulis potongan kalimat yang unik" if ada else "tidak ada di text")


def periksa_efek(d, s, mode):
    i, efek = s.get("id"), s.get("efek")
    if not efek:
        return []
    if mode != "shorts":
        return [f"{i}: efek baru tersedia untuk shorts"]
    if not isinstance(efek, dict) or not efek.get("pada"):
        return [f"{i}: efek harus satu pasangan berkas dan pada"]
    salah = [] if di_bukti(d, str(efek.get("berkas"))) else [f"{i}: efek {efek.get('berkas')} harus rekaman pemilik di dalam bukti/"]
    pesan = cek_pada(s, efek["pada"])[1]
    return salah + ([pesan] if pesan else [])


def catatan_kutipan(d, s):
    """(teks yang tampil, catatan sumbernya) untuk template kutipan. Teksnya selalu dari referensi.md."""
    url = [f for f in s.get("sumber") or [] if f.startswith(("http://", "https://"))]
    catatan = dict(baca_referensi(d)).get(url[0], {}) if len(url) == 1 else {}
    return " ".join(str(s.get("potongan") or catatan.get("kutipan") or "").split()), catatan


def di_dalam(cari, isi):
    """Letak `cari` di `isi`, persis dan tidak terpotong di tengah kata."""
    return [m.start() for m in re.finditer(rf"(?<!\w){re.escape(cari)}(?!\w)", isi)] if cari else []


def periksa_kutipan(d, s, mode, peringatan, izin):
    i, stabilo = s.get("id"), s.get("stabilo")
    if mode != "shorts":
        return [f"{i}: {KUTIPAN} baru tersedia untuk shorts"]
    if sum(f.startswith(("http://", "https://")) for f in s.get("sumber") or []) != 1:
        return [f"{i}: {KUTIPAN} butuh tepat satu URL di sumber"]
    teks, catatan = catatan_kutipan(d, s)
    if not catatan.get("kutipan"):
        return []  # sudah ditolak periksa_referensi
    salah = periksa_teks(f"{teks} | {catatan.get('penerbit')}", f"{i} kutipan", peringatan, izin, persis=True)
    if kata(s.get("layar")):
        salah.append(f"{i}: {KUTIPAN} tidak memakai layar, kutipannya sudah menjadi teks layar")
    if s.get("potongan") and not di_dalam(teks, " ".join(catatan["kutipan"].split())):
        salah.append(f"{i}: potongan tidak sama persis dengan kutipan di referensi.md")
    if len(teks) > MAKS_KUTIPAN:
        salah.append(f"{i}: kutipan {len(teks)} huruf, maksimal {MAKS_KUTIPAN}. Pilih satu bagian utuh di potongan")
    if stabilo:
        if not isinstance(stabilo, dict) or len(di_dalam(str(stabilo.get("teks") or ""), teks)) != 1:
            return [*salah, f"{i}: stabilo butuh teks yang muncul tepat sekali di kutipan yang tampil"]
        if stabilo.get("pada") and (pesan := cek_pada(s, stabilo["pada"])[1]):
            salah.append(pesan)
    return salah


def periksa_gerak(d, s):
    """Isian zoom dan sorot, termasuk kata pemicunya. Jarak waktunya baru diketahui dari audio, di render.py."""
    i, template, salah, langkah, sorot = s.get("id"), s.get("template"), [], [], []
    if template == "screenshot-zoom":
        zoom = s.get("zoom") or []
        langkah = zoom if isinstance(zoom, list) else [zoom]
        if len(langkah) > 3 or not all(isinstance(z, dict) for z in langkah):
            return [f"{i}: zoom harus satu kotak atau daftar 1 sampai 3 kotak"]
        if any(not z.get("pada") for z in langkah[1:]):
            salah.append(f"{i}: langkah zoom kedua dan seterusnya wajib punya pada")
    elif template in {"code", "terminal"} and s.get("sorot"):
        if not isinstance(s["sorot"], list):
            return [f"{i}: sorot harus daftar"]
        sorot = [x if isinstance(x, dict) else {"baris": x} for x in s["sorot"]]
        nomor, batas = [x.get("baris") for x in sorot], s.get("baris")
        if not batas and s.get("assets") and di_bukti(d, s["assets"][0]):
            batas = [1, len(baca(d / s["assets"][0]).splitlines())]
        if not all(type(n) is int for n in nomor) or len(set(nomor)) < len(nomor):
            salah.append(f"{i}: sorot harus nomor baris yang berbeda-beda")
        elif isinstance(batas, list) and len(batas) == 2 and all(type(n) is int for n in batas):
            salah += [f"{i}: sorot baris {n} di luar baris {batas[0]} sampai {batas[1]}" for n in nomor if not batas[0] <= n <= batas[1]]
        if any(x.get("nada") not in (None, "salah", "benar") for x in sorot):
            salah.append(f"{i}: nada harus salah atau benar")
    letak = []
    for pada in (x["pada"] for x in langkah + sorot if x.get("pada")):
        di, pesan = cek_pada(s, pada)
        if pesan:
            salah.append(pesan)
        else:
            letak.append(di)
    if langkah and any(b <= a for a, b in zip(letak, letak[1:])):
        salah.append(f"{i}: urutan langkah zoom berbeda dengan urutan ucapannya")
    return salah


def jaccard(a, b):
    a, b = set(kata(a)), set(kata(b))
    return len(a & b) / len(a | b) if a | b else 0.0


def _rata(teks):
    return " ".join(re.sub(r"[^\w\s'-]", " ", teks.lower().replace("\u2019", "'")).split())


@functools.cache
def daftar_terlarang():
    kasar = [b.strip() for b in baca(REF / "kata-kasar.txt").splitlines() if b.strip() and b[0] not in "#["]
    frasa = re.findall(r"^- (.+)$", baca(REF / "anti-slop.md").split("## Frasa terlarang")[1], re.M)
    return kasar, [_rata(f) for f in frasa]


def periksa_teks(teks, asal, peringatan=None, diizinkan=(), persis=False):
    """Tanda baca, kata kasar, frasa terlarang, dan data pribadi. Isi URL hanya diperiksa untuk data pribadi.
    persis: kutipan orang lain, jadi tanda baca dan gaya bahasanya dibiarkan."""
    # Nilainya sengaja tidak ditampilkan.
    pribadi = [f"{asal}: ada {jenis}, hapus atau tulis di data_diizinkan atas persetujuan pemilik" for jenis in sensor.temukan(teks, diizinkan)]
    teks = re.sub(r"https?://\S+", " ", str(teks or ""))
    gagal = pribadi + [f"{asal}: ada {nama}" for pola, nama in
             (("\u2014", "em dash"), ("\u2013", "en dash"), (r"\u2026|\.\.\.", "elipsis")) if not persis and re.search(pola, teks)]
    rata = _rata(teks)
    kasar, frasa = daftar_terlarang()
    for k in kasar:
        if re.search(rf"\b{re.escape(k)}\b", rata):
            if k in diizinkan:
                if peringatan is not None:
                    peringatan.append(f'{asal}: kata "{k}" diizinkan lewat brief.yaml')
            else:
                gagal.append(f'{asal}: kata kasar "{k}"')
    if persis:
        return gagal
    # batas kata hanya di depan, supaya "unleash" juga menangkap "unleashed"
    return gagal + [f'{asal}: frasa slop "{f}"' for f in frasa if re.search(rf"(?<!\w){re.escape(f)}", rata)]


def pola_slop(narasi):
    """Pola yang sering dipakai AI. Hanya peringatan, karena kadang memang wajar. narasi: {id adegan: teks}."""
    bersih = {i: " ".join(re.sub(r"\[[^\]]*\]|<[^>]*>|[*|]", " ", t).replace("\u2019", "'").split()) for i, t in narasi.items()}
    pesan = [f"naskah.md {i}: pola {nama}, tulis ulang kalau tidak perlu"
             for i, t in bersih.items() for nama, pola in POLA_SLOP if pola.search(t)]
    panjang = [n for k in re.split(r"[.?!]+", " ".join(bersih.values())) if (n := len(kata(k)))]
    if len(panjang) >= 5 and max(panjang) - min(panjang) <= 2:
        pesan.append(f"naskah.md: panjang kalimat seragam ({min(panjang)} sampai {max(panjang)} kata), campur pendek dan panjang")
    return pesan


def izin_kata(brief):
    """Kata dan data (misalnya kontak usaha pemilik) yang boleh tampil di video ini."""
    nilai = [brief.get(k) or [] for k in ("kata_diizinkan", "data_diizinkan")]
    return [str(k).lower() for daftar in nilai if isinstance(daftar, list) for k in daftar]


# ---------- gerbang ----------
def g0(d):
    b, h = baca_brief(d), Hasil()
    cerita = CERITA if b.get("mode") not in REKAM_APP else ()  # bercerita lewat aplikasinya
    for kunci in ("penonton", "alasan_tonton", *cerita, *(["sumber_uang"] if monetisasi(b) else [])):
        if not str(b.get(kunci) or "").strip():
            h.gagal.append(f"brief.yaml: {kunci} masih kosong")
    for kunci in ("penonton", "alasan_tonton"):
        if 0 < len(kata(b.get(kunci))) < 4:
            h.peringatan.append(f"brief.yaml: {kunci} terlalu singkat, buat lebih spesifik")
    uang = b.get("sumber_uang") or ""
    uang = uang if isinstance(uang, list) else str(uang).split(",")
    for u in (str(x).strip().lower() for x in uang):
        if u and u not in SUMBER_UANG:
            h.gagal.append(f'brief.yaml: sumber_uang "{u}" tidak dikenal, pilih {", ".join(sorted(SUMBER_UANG))}')
    for kunci, nilai, pilihan in (("mode", b.get("mode"), MODE),
                                  ("tujuan", str(b.get("tujuan") or "monetisasi").strip().lower(), TUJUAN)):
        if str(nilai) not in pilihan:
            h.gagal.append(f"brief.yaml: {kunci} harus salah satu dari {', '.join(sorted(pilihan))}")
    try:
        c = profil(d, b)
    except Gagal as e:
        h.gagal.append(str(e))
        return h
    if c["bahasa"] not in {"id", "en"}:
        h.peringatan.append(f"bahasa {c['bahasa']}: filter kata kasar dan frasa klise baru mencakup id dan en, periksa sendiri")
    if kontras(c["warna_dasar"], c["warna_aksen"]) < 3:
        h.peringatan.append("warna_aksen kurang kontras dengan warna_dasar, teks aksen sulit dibaca")
    return h


def baca_angka(teks):
    teks = (teks or "").strip()
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", teks):  # 12.500 atau 12,500
        teks = re.sub(r"[.,]", "", teks)
    return int(teks) if re.fullmatch(r"[0-9]+", teks) else None


def g1(d):
    h, brief = Hasil(), baca_brief(d)
    if not monetisasi(brief):
        return Hasil(dilewati=True)
    auto = brief.get("autocomplete")
    if auto is not True and str(auto).strip().lower() != "ya":
        h.gagal.append("brief.yaml: autocomplete belum ya, kata kunci harus muncul di pencarian YouTube")
    teks = baca(d / "lorong-sepi.csv")
    awal = teks.partition("\n")[0]
    pembaca = csv.DictReader(teks.splitlines(), delimiter=";" if ";" in awal else ",")  # Excel Indonesia memakai ;
    kolom = ["umur_bulan", "subscriber", "views"]
    if kurang := [k for k in kolom if k not in (pembaca.fieldnames or [])]:
        raise Gagal(f"lorong-sepi.csv: kolom {', '.join(kurang)} tidak ada")
    data = []
    for baris in pembaca:
        nilai = [baca_angka(baris[k]) for k in kolom]
        if None in nilai:
            h.gagal.append(f"lorong-sepi.csv baris {pembaca.line_num}: tulis angka bulat tanpa singkatan, misalnya 12500")
        else:
            data.append(nilai)
    if h.gagal:
        return h
    if len(data) < 10:
        h.gagal.append(f"lorong-sepi.csv: baru {len(data)} baris, butuh 10")
        return h
    if len(data) > 10:
        h.peringatan.append("lorong-sepi.csv: hanya 10 baris teratas yang dihitung")
        data = data[:10]
    besar = sum(s > 100_000 for _, s, _ in data)
    tua = sum(u > 12 for u, _, _ in data)
    kecil = sum(s < 10_000 and v > s for _, s, v in data)
    if besar >= 7:
        h.gagal.append(f"Uji Lorong Sepi gugur: {besar} dari 10 video milik channel di atas 100.000 subscriber")
    elif tua < 5 and kecil < 3:
        h.gagal.append(f"Uji Lorong Sepi gagal: {tua} video lebih dari 12 bulan (butuh 5), "
                       f"{kecil} video channel kecil dengan views di atas subscriber (butuh 3)")
    return h


def g2(d):
    ada = any(f.is_file() and f.stat().st_size and not f.name.startswith(".")
              and f.name.lower() not in {"thumbs.db", "desktop.ini"} for f in (d / "bukti").rglob("*"))
    return Hasil([] if ada else ["bukti/ kosong, isi minimal satu screenshot, konfigurasi, atau hasil kerja pemilik"])


def sidik(isi):
    return hashlib.sha256("\n".join(b.rstrip() for b in isi.strip().splitlines()).encode()).hexdigest()


def sidik_referensi(d):
    """None kalau video ini tidak memakai sumber dari luar."""
    return sidik(baca(d / "referensi.md")) if (d / "referensi.md").exists() else None


def g3(d):
    depan, isi = baca_naskah(d)
    meta, b, h = baca_yaml(depan, "frontmatter naskah.md"), baca_brief(d), Hasil()
    adegan = adegan_naskah(isi)
    if not adegan:
        h.gagal.append("naskah.md belum punya adegan (## s01)")
    for i, a in adegan.items():
        if not a.get("narasi") and not a.get("layar"):
            h.gagal.append(f"naskah.md {i}: narasi dan layar kosong")
    # Teks dicek di sini juga, supaya pemilik tidak menyetujui naskah yang pasti gugur di G4.
    h.gagal += periksa_teks(isi, "naskah.md", h.peringatan, izin_kata(b))
    h.peringatan += pola_slop({i: a.get("narasi", "") for i, a in adegan.items()})
    h.gagal += periksa_referensi(d, url_naskah(isi))
    if meta.get("status") != "approved" or str(meta.get("approved_by")).lower() != "pemilik":
        h.gagal.append("naskah.md belum disetujui pemilik")
    elif meta.get("approved_sha256") != sidik(isi):
        h.gagal.append("naskah.md berubah setelah disetujui, minta persetujuan pemilik lagi")
    elif meta.get("approved_referensi_sha256") != sidik_referensi(d):
        h.gagal.append("referensi.md berubah setelah naskah disetujui, minta persetujuan pemilik lagi")
    return h


def setujui(d, oleh):
    if oleh != "pemilik":
        raise Gagal("hanya pemilik yang bisa menyetujui naskah")
    depan, isi = baca_naskah(d)
    baris = [b for b in depan.splitlines() if not re.match(r"(status|approved_by|approved_sha256|approved_referensi_sha256):", b)]
    baris += ["status: approved", "approved_by: pemilik", f"approved_sha256: {sidik(isi)}"]
    if referensi := sidik_referensi(d):
        baris.append(f"approved_referensi_sha256: {referensi}")
    (d / "naskah.md").write_text("---\n" + "\n".join(baris) + "\n---\n" + isi, encoding="utf-8", newline="\n")


def sidik_berkas(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def setujui_tahap(d, tahap, oleh):
    """P1 dan P2: kunci sidik yang dicatat skrip render untuk versi yang baru didengar atau ditonton.
    Demo: kunci isi demo.yaml."""
    if oleh != "pemilik":
        raise Gagal(f"hanya pemilik yang bisa menyetujui {tahap}")
    f = d / "build/sidik.json"
    sidik = baca_json(f, dict) if f.exists() else {}
    if tahap == "demo":
        baca(d / "demo.yaml")
        sidik["demo"] = sidik_berkas(d / "demo.yaml")
    if tahap not in sidik:
        raise Gagal(f"belum ada {tahap} untuk disetujui, jalankan render.py {tahap} dulu")
    (d / "build").mkdir(exist_ok=True)
    f = d / "build/persetujuan.json"
    lama = baca_json(f, dict) if f.exists() else {}
    f.write_text(json.dumps(lama | {tahap: sidik[tahap]}, indent=2), encoding="utf-8")


def di_bukti(d, path):
    f = (d / path).resolve()
    return f.is_relative_to((d / "bukti").resolve()) and f.is_file()


def resep_sama(d, sb, terbit):
    """Slug dari 3 video terakhir yang terbit dengan urutan template persis sama."""
    def resep(x):
        return x.get("format"), [s.get("template") for s in x["scenes"]]
    lain = [str(v["slug"]) for v in terbit if v.get("slug") and v["slug"] != d.resolve().name]
    sama = []
    for slug in lain[-3:]:
        try:
            if len(sb["scenes"]) >= 3 and resep(baca_storyboard(d.resolve().parent / slug)) == resep(sb):
                sama.append(slug)
        except Gagal:  # storyboard lama sudah dihapus atau rusak, bukan urusan video ini
            continue
    return sama


def g4(d):
    b, sb, h = baca_brief(d), baca_storyboard(d), Hasil()
    salah, izin = h.gagal.append, izin_kata(b)
    channel, mode, scenes = b.get("channel"), b.get("mode"), sb["scenes"]
    for kunci, nilai in (("channel", channel), ("format", mode)):
        if sb.get(kunci) != nilai:
            salah(f"storyboard.json: {kunci} berbeda dengan brief.yaml")

    # konsep unik
    terbit = d.resolve().parents[1] / "published.json"
    terbit = baca_json(terbit, list) if terbit.exists() else []
    for slug in resep_sama(d, sb, terbit):
        h.peringatan.append(f"urutan template sama persis dengan video {slug}, ubah susunannya")
    judul, outline = sb.get("judul"), sb.get("outline")
    if not judul or not isinstance(outline, list) or not outline:
        salah("storyboard.json: judul dan outline (daftar) wajib diisi untuk cek kemiripan")
    else:
        ini = " ".join([str(judul), *map(str, outline)])
        h.gagal += periksa_teks(ini, "storyboard.json judul dan outline", h.peringatan, izin)
        for v in terbit:
            if v.get("slug") == d.resolve().name:
                continue
            isi = v.get("outline") or []
            lama = " ".join([str(v.get("judul") or ""), *([isi] if isinstance(isi, str) else map(str, isi))])
            if (mirip := jaccard(ini, lama)) > 0.6:
                salah(f"konsep terlalu mirip dengan video {v.get('slug')} ({mirip:.2f}, maksimal 0,60)")

    m = VIDEO_YT.match(str(sb.get("related_video") or ""))
    if not m or len(set(m[1])) == 1:
        if not monetisasi(b):
            if sb.get("related_video"):
                h.peringatan.append("related_video bukan URL video YouTube")
        elif mode == "shorts":
            salah("storyboard.json: related_video harus URL video panjang YouTube")
        elif mode == "demo":
            h.peringatan.append("related_video kosong, versi vertikal demo tidak mengarahkan penonton ke mana pun")

    # storyboard harus sama dengan naskah yang disetujui
    naskah = adegan_naskah(baca_naskah(d)[1])
    if [s.get("id") for s in scenes] != list(naskah):
        salah("storyboard.json: urutan adegan berbeda dengan naskah.md")

    h.gagal += periksa_referensi(d, url_storyboard(scenes))

    c = profil(d, b)
    suara_boleh = c["suara"]
    berturut, data_ukur = 0, []  # data_ukur: satu per adegan simulasi, True kalau grafiknya dari CSV pemilik
    for n, s in enumerate(scenes):
        i, teks, layar = str(s.get("id")), str(s.get("text") or ""), str(s.get("layar") or "")
        template, suara = str(s.get("template")), s.get("suara")
        kemasan = template in TANPA_BUKTI - {KUTIPAN}  # kartu dan 3D boleh tanpa narasi
        for kunci, di_naskah in (("text", "narasi"), ("layar", "layar")):
            if kata(s.get(kunci)) != kata(naskah.get(i, {}).get(di_naskah)):
                salah(f"{i}: {kunci} berbeda dengan {di_naskah} di naskah yang disetujui")
        h.gagal += periksa_teks(f"{teks} | {layar}", i, h.peringatan, izin)
        if RAWAN.search(f"{teks} {layar}"):
            h.peringatan.append(f"{i}: menyebut topik rawan, pastikan bukan cara membajak atau menembus akses")

        if suara == "tanpa":
            if mode not in REKAM_APP or c["gameplay"]:
                salah(f"{i}: tanpa suara hanya boleh di mode demo dan tutorial, dan tidak untuk channel gameplay")
            elif not layar.strip():
                salah(f"{i}: tanpa suara wajib punya layar")
        elif suara in suara_boleh:
            if not kata(teks) and not kemasan:
                salah(f"{i}: narasi kosong")
        elif not (kemasan and suara is None and not kata(teks)):  # kartu tanpa narasi tidak butuh suara
            salah(f"{i}: suara {suara} tidak boleh untuk channel {channel}, pilih {', '.join(suara_boleh)}")

        if template in TEMPLATE3D:  # parameter 3D diperiksa sebelum audio dibuat
            from scene3d import periksa  # di dalam fungsi: scene3d juga mengimpor gate
            for pesan in periksa(s):
                salah(pesan)

        h.gagal += periksa_gerak(d, s) + periksa_efek(d, s, mode)

        if template == KUTIPAN:
            h.gagal += periksa_kutipan(d, s, mode, h.peringatan, izin)

        if template == SIMULASI:
            import simulasi  # di dalam fungsi: simulasi juga mengimpor gate
            if mode != "shorts":
                salah(f"{i}: {SIMULASI} baru tersedia untuk shorts")
            h.gagal += simulasi.periksa(d, s) + periksa_teks(simulasi.teks_tampil(s), f"{i} simulasi", h.peringatan, izin)
            data_ukur.append(simulasi.dari_data(s))

        aset, sumber = s.get("assets") or [], s.get("sumber") or []
        bersumber = any(f.startswith(("http://", "https://")) or di_bukti(d, f) for f in aset + sumber)
        # Rekaman demo dibuat dari aplikasinya sendiri, jadi buktinya adalah rekaman itu.
        if template not in TANPA_BUKTI and not (template == "demo-clip" and mode in REKAM_APP):
            for f in aset:
                if not di_bukti(d, f):
                    salah(f"{i}: aset {f} harus ada di dalam bukti/")
            if not any(di_bukti(d, f) for f in aset + sumber):
                salah(f"{i}: tidak menunjuk berkas di bukti/ (isi assets atau sumber)")
        for f in sumber:
            if not f.startswith(("http://", "https://")) and not di_bukti(d, f):
                salah(f"{i}: sumber {f} tidak ditemukan di bukti/")
        if ANGKA.search(f"{teks} {layar}") and not bersumber:
            salah(f"{i}: ada angka tanpa sumber (berkas bukti atau URL)")

        kl, kt = kata(layar), kata(teks)
        maks = 12 if mode == "tutorial" and template == "demo-clip" else 6  # petunjuk langkah butuh kalimat utuh
        if len(layar.split()) > maks:
            salah(f"{i}: teks layar {len(layar.split())} kata, maksimal {maks}")
        if len(kl) >= 3 and any(kt[j:j + len(kl)] == kl for j in range(len(kt))):
            salah(f"{i}: teks layar menyalin narasi")

        berturut = berturut + 1 if n and s.get("template") == scenes[n - 1].get("template") else 1
        if berturut == 3 and template not in {"rekam", "demo-clip"}:
            h.peringatan.append(f"{i}: template {template} dipakai 3 kali berturut-turut")

    if SALAM.match(str(scenes[0].get("text") or "")):
        salah("pembuka memakai salam, mulai dari masalah atau hasil")
    if str(scenes[0].get("template")) in KEMASAN and mode != "tutorial":  # tutorial boleh dibuka judul bagiannya
        salah("pembuka memakai kartu kemasan, mulai dari bukti atau teks hook")
    if all(str(s.get("template")) in TANPA_BUKTI for s in scenes) and not any(data_ukur):
        salah("semua adegan hanya kemasan, isi utama harus hasil kerja pemilik")
    teks_saja = sum(str(s.get("template")) in TEMPLATE3D | {"kinetic-text", SIMULASI, KUTIPAN} for s in scenes) - sum(data_ukur)
    if mode not in REKAM_APP and teks_saja * 2 > len(scenes):
        salah(f"{teks_saja} dari {len(scenes)} adegan hanya teks, kutipan, 3D, atau simulasi, maksimal separuh. Tambah adegan yang memperlihatkan bukti")
    if len(scenes) > 2 and not any("[jeda" in a.get("narasi", "") for a in naskah.values()):
        h.peringatan.append("narasi tanpa satu pun [jeda], kemungkinan terdengar datar")
    return h


def cek_kotak(d, i, f, kotak, h):
    try:
        with Image.open(d / f) as im:
            lebar, tinggi = im.size
    except OSError:
        h.gagal.append(f"{i}: gambar {f} tidak terbaca")
        return
    for k in kotak:
        nilai = [k.get(n) for n in "xywh"] if isinstance(k, dict) else [None]
        if not all(type(n) in (int, float) for n in nilai) or min(nilai) < 0 or 0 in nilai[2:]:
            h.gagal.append(f"{i}: kotak redact tidak sah, butuh x, y, w, h dalam piksel")
        elif nilai[0] + nilai[2] > lebar or nilai[1] + nilai[3] > tinggi:
            h.gagal.append(f"{i}: kotak redact di luar gambar {lebar}x{tinggi}")


def g5(d):
    h, izin = Hasil(), izin_kata(baca_brief(d))
    for s in baca_storyboard(d)["scenes"]:
        i, aset, kotak = s.get("id"), s.get("assets") or [], s.get("redact")
        if not aset:
            continue
        if s.get("aman") is not True:
            h.gagal.append(f"{i}: aman belum true, lihat tiap aset dulu")
        if not isinstance(kotak, list):
            h.gagal.append(f"{i}: redact wajib berupa daftar, tulis [] kalau tidak ada yang ditutup")
            kotak = []
        gambar = [f for f in aset if pathlib.Path(f).suffix.lower() in GAMBAR]
        if kotak and len(gambar) != 1:
            h.gagal.append(f"{i}: redact butuh tepat satu gambar per adegan")
        for f in gambar:
            cek_kotak(d, i, f, kotak, h)
        for f in aset:
            # Selain gambar, video, dan audio, semua dianggap teks yang bisa tampil di layar.
            if pathlib.Path(f).suffix.lower() in GAMBAR | BINER or not (d / f).is_file():
                continue
            for n, baris in enumerate(baca(d / f).splitlines(), 1):
                if RAHASIA.search(baris) or sensor.temukan(baris, izin):  # nilainya sengaja tidak ditampilkan
                    h.gagal.append(f"{i}: {f} baris {n} tampak berisi rahasia atau data pribadi")
    if baca_brief(d).get("mode") in REKAM_APP:
        demo = baca_yaml(baca(d / "demo.yaml"), "demo.yaml")
        if not isinstance(demo.get("redact_selectors"), list):
            h.gagal.append("demo.yaml: redact_selectors wajib berupa daftar, tulis [] kalau tidak ada")
        h.gagal += sensor.salah_aturan(demo)
        langkah = demo.get("steps")
        if not isinstance(langkah, list) or not langkah:
            h.gagal.append("demo.yaml: steps wajib berupa daftar langkah")
            langkah = []
        for n, isi in enumerate((x.get("fill") if isinstance(x, dict) else None for x in langkah), 1):
            if isinstance(isi, dict) and not isi.get("env") and re.search(
                    r"pass|token|secret|otp|key", str(isi.get("selector")), re.I):
                h.gagal.append(f"demo.yaml langkah {n}: kredensial harus memakai env")
    return h


NAMA = {"G0": "Nilai", "G1": "Niche", "G2": "Bukti", "G3": "Naskah", "G4": "Keaslian", "G5": "Redaksi"}


def _aman(fungsi):
    def jalan(d):
        try:
            return fungsi(d)
        except Gagal as e:
            return Hasil([str(e)])
    return jalan


GERBANG = {k: _aman(f) for k, f in zip(NAMA, (g0, g1, g2, g3, g4, g5))}


def daftar(judul, butir):
    return [f"\n{judul}\n", *[f"- {b}" for b in butir]] if butir else []


def cek(d, sampai="G5"):
    hasil = {}
    for k, jalan in GERBANG.items():
        hasil[k] = jalan(d)
        if hasil[k].gagal or k == sampai:
            break
    baris = ["# Laporan gerbang", "", "| Gerbang | Hasil |", "|---|---|"]
    for k, nama in NAMA.items():
        status = "belum dicek" if k not in hasil else "GAGAL" if hasil[k].gagal else "DILEWATI" if hasil[k].dilewati else "LOLOS"
        baris.append(f"| {k} {nama} | {status} |")
    baris += daftar("## Alasan gagal", [f"{k}: {a}" for k, r in hasil.items() for a in r.gagal])
    baris += daftar("## Peringatan", [f"{k}: {a}" for k, r in hasil.items() for a in r.peringatan])
    try:
        baris += daftar("## Sumber yang perlu dibuka pemilik",
                        [f"{u} ({r.get('mendukung')}): {r.get('kutipan')}" for u, r in baca_referensi(d)])
    except Gagal:  # sudah dilaporkan G3
        pass
    baris += daftar("## Tidak bisa dicek skrip, periksa dengan mata", CEK_MATA)
    (d / "build").mkdir(exist_ok=True)
    (d / "build/gate-report.md").write_text("\n".join(baris) + "\n", encoding="utf-8")
    return hasil


def wajib_lolos(d):
    """Dipanggil tts.py dan render.py, supaya gerbang tidak bisa dilompati."""
    for k, r in cek(d).items():
        if r.gagal:
            raise Gagal(f"{k} gagal: {'; '.join(r.gagal)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="perintah", required=True)
    p = sub.add_parser("cek", help="periksa G0 sampai G5")
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("--sampai", choices=NAMA, default="G5")
    p = sub.add_parser("setujui", help="kunci naskah setelah pemilik menyetujui di chat")
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("--oleh", required=True)
    p.add_argument("--tahap", choices=["naskah", "audio", "pratinjau", "demo"], default="naskah")
    a = ap.parse_args()
    if not a.folder.is_dir():
        ap.error(f"folder {a.folder} tidak ada")
    if a.perintah == "setujui":
        try:
            setujui(a.folder, a.oleh) if a.tahap == "naskah" else setujui_tahap(a.folder, a.tahap, a.oleh)
        except Gagal as e:
            ap.error(str(e))
        print(json.dumps({"disetujui": a.tahap}))
        return 0
    hasil = cek(a.folder, a.sampai)
    lolos = not any(r.gagal for r in hasil.values())
    print(json.dumps({"lolos": lolos, "gerbang": {k: vars(r) for k, r in hasil.items()},
                      "laporan": str(a.folder / "build/gate-report.md")}, indent=2))
    return 0 if lolos else 1


if __name__ == "__main__":
    sys.exit(main())
