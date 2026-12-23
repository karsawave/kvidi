# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Hitungan untuk template simulasi-2d: gerak, sebaran, dan grafik. Template hanya menggambar hasilnya.

  uv run scripts/simulasi.py hitung videos/<slug> s03    angka hasil simulasi, untuk dicocokkan dengan naskah

Hitungannya selalu 300 langkah, jadi hasilnya tidak berubah kalau durasi narasi berubah.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import ast
import csv
import json
import math
import operator
import pathlib
import random
import sys

from gate import Gagal, baca, baca_storyboard, di_bukti

LANGKAH = 300
WARNA_MAKS = 3  # benda atau garis yang masih bisa dibedakan di HP
FUNGSI = {n: getattr(math, n) for n in ("sin", "cos", "tan", "asin", "acos", "atan", "sqrt", "exp", "log", "log10", "floor")}
FUNGSI |= {"abs": abs, "min": min, "max": max}
OPERASI = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}


# ---------- rumus ----------
def rumus(teks, nama):
    """Ubah teks menjadi fungsi(dict) -> float. Hanya aritmetika dan FUNGSI, tidak memakai eval."""
    if not isinstance(teks, (str, int, float)) or len(str(teks)) > 200:
        raise Gagal("rumus harus teks, maksimal 200 karakter")
    try:
        pohon = ast.parse(str(teks).replace("^", "**").strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise Gagal(f'rumus "{teks}" tidak terbaca') from None

    def periksa_simpul(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return
        if isinstance(n, ast.Name):
            if n.id not in nama:
                raise Gagal(f'rumus "{teks}": {n.id} belum ada di nilai')
        elif isinstance(n, ast.BinOp) and type(n.op) in OPERASI:
            periksa_simpul(n.left)
            periksa_simpul(n.right)
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            periksa_simpul(n.operand)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNGSI and n.args and not n.keywords:
            for a in n.args:
                periksa_simpul(a)
        else:
            raise Gagal(f'rumus "{teks}": hanya boleh + - * / ^, angka, nama nilai, dan {", ".join(sorted(FUNGSI))}')

    periksa_simpul(pohon)

    def nilai(n, v):
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.Name):
            return v[n.id]
        if isinstance(n, ast.BinOp):
            return OPERASI[type(n.op)](nilai(n.left, v), nilai(n.right, v))
        if isinstance(n, ast.UnaryOp):
            x = nilai(n.operand, v)
            return -x if isinstance(n.op, ast.USub) else x
        return FUNGSI[n.func.id](*(nilai(a, v) for a in n.args))

    def jalan(v):
        try:
            hasil = nilai(pohon, v)
            if isinstance(hasil, complex) or not math.isfinite(hasil):
                raise ValueError
            return float(hasil)
        except (ArithmeticError, ValueError, TypeError):
            di = ", ".join(f"{k}={v[k]:g}" for k in ("t", "x") if k in v)
            raise Gagal(f'rumus "{teks}" tidak punya hasil di {di}') from None
    return jalan


# ---------- isian ----------
def angka(data, kunci, bawah, atas, bawaan=None):
    x = data.get(kunci, bawaan)
    if type(x) not in (int, float) or not bawah <= x <= atas:
        raise Gagal(f"{kunci} harus angka {bawah:g} sampai {atas:g}")
    return x


def teks_pendek(x, nama, maks):
    if not isinstance(x, str) or not 0 < len(x.strip()) <= maks:
        raise Gagal(f"{nama} harus teks 1 sampai {maks} karakter")
    return x.strip()


def nilai_tetap(b, variabel):
    nilai = b.get("nilai") or {}
    if not isinstance(nilai, dict) or any(type(x) not in (int, float) or not str(k).isidentifier() for k, x in nilai.items()):
        raise Gagal("nilai harus berisi nama dan angka, misalnya {\"v\": 10}")
    if bentrok := (set(nilai) & {*variabel, "pi", *FUNGSI}):
        raise Gagal(f"nama nilai {', '.join(sorted(bentrok))} sudah dipakai, ganti namanya")
    return {**{k: float(x) for k, x in nilai.items()}, "pi": math.pi}


def daftar_bernama(sim, kunci):
    isi = sim.get(kunci)
    if not isinstance(isi, list) or not 1 <= len(isi) <= WARNA_MAKS or not all(isinstance(b, dict) for b in isi):
        raise Gagal(f"{kunci} harus berisi 1 sampai {WARNA_MAKS} data")
    label = [teks_pendek(b.get("label"), f"label di {kunci}", 16) for b in isi]
    if len(set(label)) < len(label):
        raise Gagal(f"label di {kunci} tidak boleh sama")
    return list(zip(label, isi))


def uji_rumus(sim, dengan_rumus, variabel, hitung):
    """Bandingkan dengan nilai yang sudah diketahui. dengan_rumus: {label: {sumbu: rentang}}."""
    uji = sim.get("uji")
    uji = uji if isinstance(uji, list) else []
    for u in uji:
        if not isinstance(u, dict) or u.get("label") not in dengan_rumus or type(u.get(variabel)) not in (int, float):
            raise Gagal(f"tiap uji butuh label yang memakai rumus, {variabel}, dan hasil yang diharapkan")
        rentang = dengan_rumus[u["label"]]
        sumbu = [k for k in rentang if k in u]
        if not sumbu:
            raise Gagal(f"uji {u['label']}: tulis hasil yang diharapkan di {' atau '.join(rentang)}")
        for k in sumbu:
            harap = angka(u, k, -1e12, 1e12)
            dapat = hitung(u["label"], k, u[variabel])
            if abs(dapat - harap) > 0.01 * max(abs(harap), 0.1 * rentang[k]):
                raise Gagal(f"uji {u['label']} di {variabel}={u[variabel]:g}: {k} seharusnya {harap:g}, rumus menghasilkan {dapat:g}")
    if belum := [k for k in dengan_rumus if k not in {u["label"] for u in uji}]:
        raise Gagal(f"{', '.join(belum)} belum diuji. Isi uji dengan nilai yang sudah diketahui dari sumbernya")


# ---------- grafik ----------
def tik(a, b):
    """Angka bulat untuk sumbu, 3 sampai 7 buah, menutup a sampai b."""
    if a == b:
        a, b = a - 1, b + 1
    kasar = (b - a) / 4
    besar = 10 ** math.floor(math.log10(kasar))
    jarak = next(m * besar for m in (1, 2, 5, 10) if m * besar >= kasar * 0.999)
    awal, akhir = math.floor(a / jarak + 1e-9), math.ceil(b / jarak - 1e-9)
    return [round(n * jarak, 10) for n in range(awal, akhir + 1)]


def baca_csv(d, s, b):
    nama = b["csv"]
    if nama not in (s.get("assets") or []) or not di_bukti(d, nama):
        raise Gagal(f"{nama} harus ada di bukti/ dan ditulis di assets")
    teks = baca(d / nama)
    pemisah = ";" if ";" in teks.partition("\n")[0] else ","
    pembaca = csv.DictReader(teks.splitlines(), delimiter=pemisah)
    kolom = [b.get("kolom_x"), b.get("kolom_y")]
    if any(k not in (pembaca.fieldnames or []) for k in kolom):
        raise Gagal(f"{nama}: kolom_x dan kolom_y harus salah satu dari {', '.join(pembaca.fieldnames or [])}")
    titik = []
    for baris in pembaca:
        try:
            x, y = (float((baris[k] or "").strip().replace(",", ".")) for k in kolom)
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError
        except ValueError:
            raise Gagal(f"{nama} baris {pembaca.line_num}: bukan angka") from None
        titik.append([x, y])
    if not 2 <= len(titik) <= 500:
        raise Gagal(f"{nama}: butuh 2 sampai 500 baris data, sekarang {len(titik)}")
    return sorted(titik)


def grafik(d, s, sim):
    garis = daftar_bernama(sim, "garis")
    sumbu = sim.get("sumbu") if isinstance(sim.get("sumbu"), dict) else {}
    sumbu = {k: teks_pendek(sumbu.get(k), f"sumbu {k}", 28) for k in "xy"}
    data = {label: baca_csv(d, s, b) for label, b in garis if b.get("csv")}
    fungsi = {}
    if len(data) < len(garis):
        r = sim.get("rentang")
        if not isinstance(r, list) or len(r) != 2 or any(type(n) not in (int, float) for n in r) or not r[0] < r[1]:
            raise Gagal("grafik dengan rumus butuh rentang [awal, akhir] untuk sumbu x")
        for label, b in garis:
            if label not in data:
                tetap = nilai_tetap(b, "x")
                f = rumus(b.get("rumus"), {*tetap, "x"})
                fungsi[label] = lambda x, f=f, tetap=tetap: f({**tetap, "x": x})
                data[label] = [[x, fungsi[label](x)] for x in (r[0] + (r[1] - r[0]) * n / LANGKAH for n in range(LANGKAH + 1))]
    if fungsi:
        rentang = {k: {"y": max(y for _, y in data[k]) - min(y for _, y in data[k])} for k in fungsi}
        uji_rumus(sim, rentang, "x", lambda label, _, x: fungsi[label](float(x)))
    xs, ys = ([p[n] for t in data.values() for p in t] for n in (0, 1))
    tik_x, tik_y = tik(min(xs), max(xs)), tik(min(ys), max(ys))
    penanda = sim.get("penanda") or []
    if not isinstance(penanda, list) or len(penanda) > 3 or not all(isinstance(p, dict) for p in penanda):
        raise Gagal("penanda maksimal 3, masing-masing berisi x dan label")
    penanda = [{"x": angka(p, "x", min(xs), max(xs)), "label": teks_pendek(p.get("label"), "label penanda", 12)} for p in penanda]
    gambar = {"tik_x": tik_x, "tik_y": tik_y, "x": [min(xs), max(xs)], "sumbu": sumbu, "penanda": penanda,
              "garis": [{"label": k, "rumus": k in fungsi, "titik": [[float(f"{x:.6g}"), float(f"{y:.6g}")] for x, y in data[k]]} for k, _ in garis]}
    hasil = {}
    for k, t in data.items():
        rendah, tinggi = min(t, key=lambda p: p[1]), max(t, key=lambda p: p[1])
        hasil[k] = {"awal": t[0], "akhir": t[-1], "terendah": rendah, "tertinggi": tinggi}
    return gambar, hasil


# ---------- gerak ----------
def gerak(d, s, sim):
    selama = angka(sim, "selama", 0.001, 1e9)
    fungsi, jejak = {}, {}
    benda = daftar_bernama(sim, "benda")
    for label, b in benda:
        tetap = nilai_tetap(b, "t")
        fx, fy = (rumus(b.get(k), {*tetap, "t"}) for k in "xy")
        fungsi[label] = lambda k, t, f={"x": fx, "y": fy}, tetap=tetap: f[k]({**tetap, "t": float(t)})
        jejak[label] = [[fungsi[label](k, selama * n / LANGKAH) for k in "xy"] for n in range(LANGKAH + 1)]
    semua = [p for j in jejak.values() for p in j]
    kiri, kanan = min(p[0] for p in semua), max(p[0] for p in semua)
    bawah, atas = min(p[1] for p in semua), max(p[1] for p in semua)
    besar = max(kanan - kiri, atas - bawah)
    if not besar:
        raise Gagal("tidak ada benda yang bergerak")
    diam = {k for k, j in jejak.items() if all(p == j[0] for p in j)}  # misalnya matahari di tengah orbit
    uji_rumus(sim, {k: {"x": besar, "y": besar} for k in jejak if k not in diam}, "t", lambda label, k, t: fungsi[label](k, t))
    skala = tik(0, besar)[1]
    gambar = {"kotak": [kiri, bawah, kanan, atas], "selama": selama, "waktu": teks_pendek(sim.get("waktu", "detik"), "waktu", 8),
              "satuan": teks_pendek(sim.get("satuan"), "satuan", 8), "skala": skala, "tanah": bawah >= -1e-9 * besar and sim.get("tanah") is True,
              "benda": [{"label": k, "jejak": [[float(f"{x:.6g}"), float(f"{y:.6g}")] for x, y in jejak[k]]} for k, _ in benda]}
    hasil = {k: {"akhir": j[-1], "x_terjauh": max(p[0] for p in j), "y_tertinggi": max(p[1] for p in j),
                 "waktu_y_tertinggi": selama * max(range(len(j)), key=lambda n: j[n][1]) / LANGKAH} for k, j in jejak.items()}
    return gambar, hasil


# ---------- sebaran ----------
def difusi(sim, acak):
    """Gerak acak dari satu titik. Rata-rata kuadrat jarak = 4 x D x t."""
    n, D, selama = int(angka(sim, "titik", 20, 150)), angka(sim, "difusi", 1e-12, 1e12), angka(sim, "selama", 0.001, 1e9)
    langkah = math.sqrt(2 * D * selama / LANGKAH)
    pos = [[0.0, 0.0] for _ in range(n)]
    bingkai = [[[0.0, 0.0, 0]] * n]
    for _ in range(LANGKAH):
        for p in pos:
            p[0] += acak.gauss(0, langkah)
            p[1] += acak.gauss(0, langkah)
        bingkai.append([[*p, 0] for p in pos])
    jarak = [math.sqrt(sum(x * x + y * y for x, y, _ in b) / n) for b in bingkai]
    r = 2.6 * math.sqrt(2 * D * selama)  # hampir semua titik ada di dalam
    return {"kotak": [-r, -r * 0.8, r, r * 0.8], "bingkai": bingkai, "hitung": jarak, "nama": "Jarak rata-rata", "nama_warna": []}


def menular(sim, acak):
    """Titik berjalan di dalam kotak 1 x 0,8. Yang tertular menulari titik lain yang cukup dekat."""
    n, awal = int(angka(sim, "titik", 20, 150)), int(angka(sim, "awal", 1, 20, 1))
    selama, laju = angka(sim, "selama", 1, 1000), angka(sim, "kecepatan", 0, 1)
    jarak, peluang = angka(sim, "jarak", 0, 0.3), angka(sim, "peluang", 0, 1)
    pulih = angka(sim, "pulih", 0.1, 1e6) if sim.get("pulih") is not None else math.inf
    dt = selama / LANGKAH
    p_langkah = 1 - (1 - peluang) ** dt  # peluang ditulis per satuan waktu
    titik = []
    for i in range(n):
        arah = acak.random() * 2 * math.pi
        titik.append([acak.random(), acak.random() * 0.8, math.cos(arah) * laju, math.sin(arah) * laju, int(i < awal), 0.0])
    bingkai, jumlah = [[[p[0], p[1], p[4]] for p in titik]], [awal]
    for k in range(1, LANGKAH + 1):
        for p in titik:
            for a, batas in ((0, 1), (1, 0.8)):
                p[a] += p[a + 2] * dt
                if not 0 <= p[a] <= batas:
                    p[a + 2] = -p[a + 2]
                    p[a] = min(batas, max(0, -p[a] if p[a] < 0 else 2 * batas - p[a]))
        sakit = [p for p in titik if p[4] == 1]
        for q in [q for q in titik if q[4] == 0]:
            if any((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 <= jarak ** 2 and acak.random() < p_langkah for p in sakit):
                q[4], q[5] = 1, k * dt
        for p in sakit:
            if k * dt - p[5] >= pulih:
                p[4] = 2
        bingkai.append([[p[0], p[1], p[4]] for p in titik])
        jumlah.append(sum(p[4] > 0 for p in titik))
    nama_warna = ["Belum tertular", "Tertular"] + (["Pulih"] if pulih < math.inf else [])
    return {"kotak": [0, 0, 1, 0.8], "bingkai": bingkai, "hitung": jumlah, "nama": "Pernah tertular", "nama_warna": nama_warna}


def jadwal_antrean(datang, layanan, pelayan, acak, selama=math.inf, maks=10**9):
    """[(datang, mulai dilayani, selesai)] untuk antrean M/M/c, yang datang duluan dilayani duluan."""
    kosong, t, hasil = [0.0] * pelayan, 0.0, []
    while len(hasil) < maks:
        t += acak.expovariate(datang)
        if t > selama:
            break
        i = min(range(pelayan), key=kosong.__getitem__)
        mulai = max(t, kosong[i])
        kosong[i] = mulai + acak.expovariate(layanan)
        hasil.append((t, mulai, kosong[i], i))
    return hasil


def antrean(sim, acak):
    datang, layanan = angka(sim, "datang", 0.001, 1000), angka(sim, "layanan", 0.001, 1000)
    c, selama = int(angka(sim, "pelayan", 1, 4)), angka(sim, "selama", 0.1, 1e6)
    if datang * selama > 120:
        raise Gagal(f"sekitar {datang * selama:.0f} kedatangan, maksimal 120. Kurangi datang atau selama")
    orang = jadwal_antrean(datang, layanan, c, acak, selama, 150)
    if not orang:
        raise Gagal("tidak ada kedatangan, perpanjang selama")
    loket = [[0.9, 0.4 + (i - (c - 1) / 2) * 0.16] for i in range(c)]
    pos, bingkai, jumlah = [[-0.08, 0.4] for _ in orang], [], []
    for k in range(LANGKAH + 1):
        t, antre, isi = selama * k / LANGKAH, 0, []
        for (tiba, mulai, selesai, i), p in zip(orang, pos):
            if t < tiba:
                isi.append([*p, -1])
                continue
            if t < mulai:
                kolom, baris = divmod(antre, 10)
                tujuan, warna = [0.76 - kolom * 0.06, 0.13 + baris * 0.06], 0
                antre += 1
            elif t < selesai:
                tujuan, warna = loket[i], 1
            else:
                tujuan, warna = [1.1, p[1]], -1 if p[0] > 1 else 2
            p[0] += (tujuan[0] - p[0]) * 0.3
            p[1] += (tujuan[1] - p[1]) * 0.3
            isi.append([*p, warna])
        bingkai.append(isi)
        jumlah.append(antre)
    return {"kotak": [0, 0, 1, 0.8], "bingkai": bingkai, "hitung": jumlah, "nama": "Sedang antre", "nama_warna": ["Antre", "Dilayani"], "loket": loket}


MODEL = {"difusi": difusi, "menular": menular, "antrean": antrean}


def sebaran(d, s, sim):
    model = MODEL.get(str(sim.get("model")))
    if not model:
        raise Gagal(f"model harus salah satu dari {', '.join(MODEL)}")
    benih = int(angka(sim, "benih", 0, 10**6, 1))
    g = model(sim, random.Random(benih))
    koma = 4 - math.ceil(math.log10(g["kotak"][2]))  # ketelitian mengikuti besar kotaknya
    g["bingkai"] = [[[round(x, koma), round(y, koma), w] for x, y, w in b] for b in g["bingkai"]]
    g["hitung"] = [float(f"{x:.3g}") for x in g["hitung"]]
    satuan = teks_pendek(sim.get("satuan"), "satuan", 8) if sim["model"] == "difusi" else ""
    gambar = {**g, "selama": sim["selama"], "waktu": teks_pendek(sim.get("waktu", "detik"), "waktu", 8), "satuan": satuan}
    return gambar, {g["nama"]: {"akhir": g["hitung"][-1], "tertinggi": max(g["hitung"])}}


JENIS = {"gerak": gerak, "sebaran": sebaran, "grafik": grafik}


# ---------- dipakai gate.py dan render.py ----------
def dari_data(s):
    """Grafik yang semua garisnya dari CSV pemilik adalah bukti, bukan simulasi."""
    sim = s.get("simulasi")
    garis = sim.get("garis") if isinstance(sim, dict) and sim.get("jenis") == "grafik" else None
    return isinstance(garis, list) and bool(garis) and all(isinstance(b, dict) and b.get("csv") for b in garis)


def hitung(d, s):
    """Return (data untuk template, angka hasil)."""
    i, sim = s.get("id"), s.get("simulasi")
    try:
        if not isinstance(sim, dict) or sim.get("jenis") not in JENIS:
            raise Gagal(f"simulasi.jenis harus salah satu dari {', '.join(JENIS)}")
        if not s.get("sumber") and not dari_data(s):
            raise Gagal("simulasi wajib punya sumber untuk rumus atau modelnya")
        catatan = "Data hasil ukur" if dari_data(s) else "Simulasi, " + teks_pendek(sim.get("penyederhanaan"), "penyederhanaan", 60)
        gambar, hasil = JENIS[sim["jenis"]](d, s, sim)
    except Gagal as e:
        raise Gagal(f"{i}: {e}") from None
    return {"jenis": sim["jenis"], "catatan": catatan, **gambar}, hasil


def teks_tampil(s):
    """Semua teks simulasi yang muncul di layar, untuk filter kata."""
    sim = s.get("simulasi") if isinstance(s.get("simulasi"), dict) else {}
    isi = [sim.get("penyederhanaan"), *(sim["sumbu"].values() if isinstance(sim.get("sumbu"), dict) else [])]
    for k in ("garis", "benda", "penanda"):
        isi += [b.get("label") for b in sim.get(k) or [] if isinstance(b, dict)]
    return " | ".join(str(x) for x in isi if x)


def periksa(d, s):
    try:
        hitung(d, s)
    except Gagal as e:
        return [str(e)]
    return []


def kisaran(d, s):
    """Hasil akhir dari 10 benih berbeda, supaya kebetulan tidak diceritakan sebagai kepastian."""
    akhir = [next(iter(hitung(d, {**s, "simulasi": {**s["simulasi"], "benih": n}})[1].values()))["akhir"] for n in range(1, 11)]
    return [min(akhir), max(akhir)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("perintah", choices=["hitung"])
    ap.add_argument("folder", type=pathlib.Path)
    ap.add_argument("adegan")
    a = ap.parse_args()
    try:
        s = next((x for x in baca_storyboard(a.folder)["scenes"] if x.get("id") == a.adegan), None)
        if not s or s.get("template") != "simulasi-2d":
            raise Gagal(f"{a.adegan} bukan adegan simulasi-2d di storyboard.json")
        gambar, hasil = hitung(a.folder, s)
        lanjut = {"kisaran_akhir_10_benih": kisaran(a.folder, s)} if gambar["jenis"] == "sebaran" else {}
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, "hasil": hasil, **lanjut}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
