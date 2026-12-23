"""Sensor data sensitif: satu daftar pola untuk teks (gate, validate) dan untuk halaman yang direkam (sensor.js).

Dipakai skrip lain, tidak dijalankan langsung. Nilai yang ditemukan tidak pernah ditulis ke layar, file, atau pesan gagal.
Penutupnya tampak seperti blur, tetapi buramnya dibuat dari pola acak. Blur dari teks asli kadang masih bisa ditebak.
Nama orang tidak punya pola, jadi ditutup lewat sensor_kolom di demo.yaml. Teks di dalam gambar tidak terbaca.
"""
import json
import pathlib
import re
import urllib.parse
from collections import Counter
from dataclasses import dataclass, field

# Sintaks yang sama artinya di Python dan JavaScript. Huruf besar dan kecil dianggap sama.
SELA = "[ \u00a0.()-]{0,2}"
OKTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
POLA = [
    ("email", r"[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}"),
    ("NPWP", r"(?<!\d)\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}(?!\d)"),
    ("NIK atau nomor kartu", r"(?<!\d)(?:\d{16}|[3-6]\d{3}[ -]\d{4}[ -]\d{4}[ -]\d{4})(?!\d)"),
    ("token", r"\bAKIA[0-9A-Z]{16}|\bAIza[\w-]{30,}|\bgh[pousr]_\w{30,}|\bgithub_pat_\w{30,}|\bxox[abprs]-[\w-]{10,}"
              r"|\bsk-(?:[a-z0-9]{1,8}-){0,3}[a-z0-9_]{20,}|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+|-----BEGIN [A-Z ]*PRIVATE KEY"
              r"|\b(?=[a-f]*\d)[0-9a-f]{32,}\b"),
    ("nomor HP", rf"(?<!\d)(?:\+?62{SELA}|\(?0)8\d{{1,3}}(?:{SELA}\d{{3,5}}){{2,3}}(?!\d)"
                 rf"|\(0\d{{2,3}}\) ?\d{{3,4}}[ -]?\d{{3,4}}(?!\d)|(?<!\d)0[2-9]\d{{1,2}}[ -]\d{{3,4}}[ -]?\d{{3,4}}(?!\d)"
                 r"|(?<![\w+])\+(?=(?:[ ()-]{0,2}\d){9})\d{1,3}(?:[ ()-]{0,2}\d{2,5}){2,5}(?!\d)"),
    ("IP publik", rf"(?<![\d.])(?<!Rp)(?<!Rp )(?!(?:0|10|127|255)\.|192\.168\.|169\.254\.|172\.(?:1[6-9]|2\d|3[01])\.)(?:{OKTET}\.){{3}}{OKTET}(?!\.?\d)"
                  r"|(?<![\w:])2[0-9a-f]{3}:(?:[0-9a-f]{0,4}:){2,6}[0-9a-f]{0,4}"),
]
_POLA = [(jenis, re.compile(pola, re.I | re.A)) for jenis, pola in POLA]
KOTAK = "\u25a0" * 6  # pengganti di judul tab dan bilah alamat, digambar buram oleh demo_capture.py
RAGAM = 3  # pola buram yang bergantian, supaya baris tabel tidak tampak kembar
CEK = "() => window.__kvidi ? window.__kvidi.periksa() : null"


def _saring(padat, benih):
    """Filter SVG yang memenuhi seluruh kotak elemen. Isi dan bentuknya tidak dipakai: teks SVG tidak punya latar,
    jadi filter yang mengikuti bentuk elemen akan memperlihatkan hurufnya."""
    dasar = "#eceef2' flood-opacity='1" if padat else "#8b93a1' flood-opacity='.2"
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg'><filter id='f' x='0' y='0' width='1' height='1' color-interpolation-filters='sRGB'>"
           f"<feTurbulence type='fractalNoise' baseFrequency='.045 .05' numOctaves='1' seed='{benih}'/>"
           "<feColorMatrix values='0 0 0 0 .42 0 0 0 0 .46 0 0 0 0 .53 1.9 0 0 0 -.62'/><feGaussianBlur stdDeviation='3' result='b'/>"
           f"<feFlood flood-color='{dasar}' result='d'/><feMerge><feMergeNode in='d'/><feMergeNode in='b'/></feMerge></filter></svg>")
    return f'url("data:image/svg+xml,{urllib.parse.quote(svg)}#f")'


def gaya(padat=False, ragam=0):
    """CSS penutup. brightness(0) lebih dulu: kalau filter SVG gagal dimuat, hasilnya kotak hitam, bukan datanya.
    fill dan stroke hanya berlaku di SVG, yang tidak punya background: hurufnya tetap hilang kalau filternya gagal."""
    return ("background: #000 !important; opacity: 1 !important; overflow: clip !important; fill: transparent !important; stroke: none !important; "
            f"filter: brightness(0) {_saring(padat, 3 + ragam * 8)} !important;")


def gambar_buram(ukuran, dasar=(236, 238, 242), noda=(107, 117, 135)):
    """Kotak buram untuk gambar diam. Tidak dibuat dari isi gambarnya."""
    import random

    from PIL import Image, ImageFilter
    w, h = max(1, ukuran[0]), max(1, ukuran[1])
    sel = max(6, min(h / 2, 40))
    acak = random.Random(7)
    kisi = Image.new("L", (max(2, round(w / sel)), max(2, round(h / sel))))
    kisi.putdata([acak.randint(0, 170) for _ in range(kisi.width * kisi.height)])
    pola = kisi.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(sel / 5))
    return Image.composite(Image.new("RGB", (w, h), noda), Image.new("RGB", (w, h), dasar), pola)


def kunci(jenis, nilai):
    """Bentuk baku satu nilai. Sama dengan kunci() di sensor.js."""
    nilai = nilai.strip().lower()
    if jenis != "nomor HP":
        return nilai
    angka = re.sub(r"[^0-9]", "", nilai)
    return "62" + angka[1:] if angka.startswith("0") else angka


def cocok(teks, izin=()):
    """[(jenis, kunci, awal, akhir)] tanpa nilai dan jenis yang diizinkan."""
    izin = {str(x).strip().lower() for x in izin} | {kunci("nomor HP", str(x)) for x in izin} - {""}
    hasil = [(jenis, kunci(jenis, m[0]), *m.span()) for jenis, pola in _POLA for m in pola.finditer(str(teks or ""))]
    return [x for x in hasil if x[0].lower() not in izin and x[1] not in izin]


def temukan(teks, izin=()):
    return Counter(jenis for jenis, *_ in cocok(teks, izin))


def samarkan(teks, izin=()):
    """Judul atau alamat dengan data yang diganti kotak. Alamat dibaca setelah %40 dan sejenisnya diurai."""
    urai = urllib.parse.unquote(teks)
    ada = cocok(urai, izin)
    for _, _, awal, akhir in sorted(ada, key=lambda x: -x[2]):
        urai = urai[:awal] + KOTAK + urai[akhir:]
    return urai if ada else teks


def salah_aturan(demo):
    return [f"demo.yaml: {k} wajib berupa daftar teks" for k in ("sensor_kolom", "sensor_kecuali")
            if not isinstance(demo.get(k) or [], list) or not all(isinstance(x, (str, int)) and str(x).strip() for x in demo.get(k) or [])]


def skrip(demo):
    """Init script untuk Playwright, dipasang sebelum halaman digambar di semua frame."""
    izin = [str(x) for x in demo.get("sensor_kecuali") or []]
    data = {"gaya": {f"{'p' if padat else 't'}{n}": gaya(padat, n) for padat in (False, True) for n in range(RAGAM)}, "ragam": RAGAM, "pola": POLA, "kolom": [str(x) for x in demo.get("sensor_kolom") or []],
            "izin": sorted({x.strip().lower() for x in izin} | {kunci("nomor HP", x) for x in izin} - {""})}
    return f"({pathlib.Path(__file__).with_suffix('.js').read_text(encoding='utf-8')})({json.dumps(data)})"


@dataclass
class Temuan:
    """Rekap untuk pemilik. `nilai` hanya ada di memori, yang dilaporkan jumlahnya."""
    bocor: list = field(default_factory=list)
    label: set = field(default_factory=set)
    nilai: set = field(default_factory=set)
    sel: Counter = field(default_factory=Counter)

    def teks(self, teks, izin):
        self.nilai |= {(jenis, k) for jenis, k, *_ in cocok(teks, izin)}

    @property
    def jumlah(self):
        return {**Counter(jenis for jenis, _ in sorted(self.nilai)), **{f"kolom {k}": n for k, n in self.sel.items() if n}}


def gabung(hasil, ke=None):
    """Satukan hasil CEK dari semua frame. Frame tanpa sensor dianggap bocor."""
    t = ke or Temuan()
    sel = Counter()
    for h in hasil:
        if h is None:
            t.bocor.append("sensor tidak terpasang")
            continue
        t.bocor += h["bocor"]
        t.label |= set(h["label"])
        t.nilai |= {tuple(x) for x in h["nilai"]}
        sel.update(h["sel"])
    t.sel |= sel  # kolom yang sama terlihat berkali-kali, jadi diambil yang terbanyak
    return t
