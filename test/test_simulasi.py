"""Hitungan simulasi dibandingkan dengan nilai yang sudah diketahui, lalu aturan gerbangnya."""
import json
import math
import random
import re
import subprocess
import sys

import pytest

import gate
import render
import simulasi
import validate
from test_render import r  # noqa: F401  (fixture)
from test_validate import META

SUMBER = ["https://www.itu.int/rec/R-REC-P.525/"]
PARABOLA = {"jenis": "gerak", "penyederhanaan": "tanpa hambatan udara", "selama": 2, "satuan": "m", "tanah": True,
            "benda": [{"label": "Bola", "x": "v*cos(a*pi/180)*t", "y": "v*sin(a*pi/180)*t - g*t^2/2", "nilai": {"v": 14.142, "a": 45, "g": 10}}],
            "uji": [{"label": "Bola", "t": 1, "x": 10, "y": 5}, {"label": "Bola", "t": 2, "y": 0}]}
WIFI = {"jenis": "grafik", "penyederhanaan": "tiap tembok dianggap -8 dB", "rentang": [1, 10],
        "sumbu": {"x": "Jarak (meter)", "y": "Sinyal (dBm)"}, "penanda": [{"x": 3, "label": "Tembok 1"}],
        "garis": [{"label": "Perkiraan", "rumus": "p - (20*log10(x) + 20*log10(f) - 27.55) - 8*floor(x/3)", "nilai": {"p": 20, "f": 2400}}],
        "uji": [{"label": "Perkiraan", "x": 1, "y": -20.05}]}  # rugi ruang bebas 2,4 GHz di 1 m = 40,05 dB
MENULAR = {"jenis": "sebaran", "model": "menular", "penyederhanaan": "gerak acak", "titik": 60, "selama": 20,
           "kecepatan": 0.1, "jarak": 0.06, "peluang": 0.8}


def adegan(sim, **ubah):
    return {"id": "s01", "template": "simulasi-2d", "simulasi": sim, "sumber": SUMBER, "assets": [], **ubah}


def salah(sim, potongan, d=None, **ubah):
    pesan = simulasi.periksa(d, adegan(sim, **ubah))
    assert any(potongan in p for p in pesan), pesan


@pytest.mark.parametrize("teks,hasil", [("2^3 + 1", 9), ("-x*2", -6), ("sqrt(16)/4", 1), ("max(x, 5)", 5), ("log10(1000)", 3)])
def test_rumus(teks, hasil):
    assert simulasi.rumus(teks, {"x"})({"x": 3.0}) == pytest.approx(hasil)


@pytest.mark.parametrize("teks", ["__import__('os')", "x.real", "open(x)", "[1][0]", "x if x else 1", "lambda: 1", "'a'*9", "1 +", "z", None, "x" * 300])
def test_rumus_ditolak(teks):
    with pytest.raises(gate.Gagal):
        simulasi.rumus(teks, {"x"})


@pytest.mark.parametrize("teks", ["1/(x-3)", "sqrt(-x)", "9^9^9^9", "(-x)^0.5", "log(0)"])
def test_rumus_tanpa_hasil(teks):
    with pytest.raises(gate.Gagal, match="tidak punya hasil"):
        simulasi.rumus(teks, {"x"})({"x": 3.0})


def test_parabola():
    gambar, hasil = simulasi.hitung(None, adegan(PARABOLA))
    assert hasil["Bola"]["x_terjauh"] == pytest.approx(20, rel=0.001)
    assert hasil["Bola"]["y_tertinggi"] == pytest.approx(5, rel=0.001) and hasil["Bola"]["waktu_y_tertinggi"] == pytest.approx(1)
    assert gambar["catatan"] == "Simulasi, tanpa hambatan udara" and len(gambar["benda"][0]["jejak"]) == 301


def test_orbit_dengan_benda_diam():
    orbit = {"jenis": "gerak", "penyederhanaan": "orbit lingkaran", "selama": 365, "waktu": "hari", "satuan": "juta km",
             "benda": [{"label": "Matahari", "x": 0, "y": 0}, {"label": "Bumi", "x": "r*cos(2*pi*t/365)", "y": "r*sin(2*pi*t/365)", "nilai": {"r": 150}}],
             "uji": [{"label": "Bumi", "t": 182.5, "x": -150}]}
    assert simulasi.periksa(None, adegan(orbit)) == []


def test_grafik_wifi():
    _, hasil = simulasi.hitung(None, adegan(WIFI))
    assert hasil["Perkiraan"]["akhir"][1] == pytest.approx(20 - 60.05 - 24, abs=0.02)


def test_difusi_sesuai_teori():
    sim = {"titik": 150, "difusi": 2.0, "selama": 10.0}
    akhir = [simulasi.difusi(sim, random.Random(n))["hitung"][-1] ** 2 for n in range(8)]
    assert sum(akhir) / 8 == pytest.approx(4 * 2.0 * 10, rel=0.1)


@pytest.mark.parametrize("datang,layanan,pelayan,tunggu", [(0.5, 1, 1, 1.0), (1.5, 1, 2, 9 / 7)])
def test_antrean_sesuai_teori(datang, layanan, pelayan, tunggu):
    """Rata-rata waktu tunggu M/M/1 dan M/M/2 (rumus Erlang C)."""
    j = simulasi.jadwal_antrean(datang, layanan, pelayan, random.Random(3), maks=200_000)
    assert sum(mulai - tiba for tiba, mulai, *_ in j) / len(j) == pytest.approx(tunggu, rel=0.06)


def test_menular():
    def akhir(**ubah):
        g, _ = simulasi.hitung(None, adegan({**MENULAR, **ubah}))
        assert g["hitung"] == sorted(g["hitung"])  # yang pernah tertular tidak berkurang
        assert all(0 <= x <= 1 and 0 <= y <= 0.8 for b in g["bingkai"] for x, y, _ in b)
        return g["hitung"][-1]
    assert akhir(peluang=0) == 1 and akhir(jarak=0) == 1
    assert akhir(jarak=0.3, peluang=1) == 60
    assert akhir() == akhir()  # benih sama, hasil sama
    assert akhir(pulih=0.5) < akhir(jarak=0.2)


def test_antrean_gambar():
    sim = {"jenis": "sebaran", "model": "antrean", "penyederhanaan": "kedatangan acak", "datang": 2, "layanan": 1, "pelayan": 1, "selama": 40}
    g, hasil = simulasi.hitung(None, adegan(sim))
    assert hasil["Sedang antre"]["akhir"] > 5  # datang dua kali lebih cepat daripada dilayani
    salah({**sim, "selama": 500}, "maksimal 120")


def test_sumbu():
    assert simulasi.tik(0, 10) == [0, 5, 10] and simulasi.tik(-64, -20)[0] <= -64 and simulasi.tik(3, 3)[0] < 3


@pytest.mark.parametrize("ubah,potongan", [
    ({"uji": []}, "belum diuji"), ({"uji": [{"label": "Bola", "t": 1, "x": 12}]}, "seharusnya 12"),
    ({"uji": [{"label": "Bola", "t": 1}]}, "hasil yang diharapkan"), ({"uji": [{"label": "Lain", "t": 1, "x": 1}]}, "label"),
    ({"penyederhanaan": ""}, "penyederhanaan"), ({"selama": 0}, "selama"), ({"benda": []}, "benda"), ({"satuan": None}, "satuan"),
    ({"benda": [{"label": "A", "x": 1, "y": 1}]}, "tidak ada benda yang bergerak"),
    ({"benda": [{"label": "A", "x": "t", "y": 0, "nilai": {"t": 1}}]}, "sudah dipakai"), ({"jenis": "sulap"}, "jenis"),
])
def test_isian_salah(ubah, potongan):
    salah({**PARABOLA, **ubah}, potongan)


def test_wajib_sumber():
    salah(PARABOLA, "wajib punya sumber", sumber=[])


def test_contoh_di_dokumen(p):
    teks = (gate.REF / "simulasi.md").read_text(encoding="utf-8")
    contoh = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", teks, re.S)]
    assert len(contoh) == 2
    p.tulis("bukti/ukur-wifi.csv", "jarak,dbm\n1,-19\n9,-70\n")
    for c in contoh:
        assert simulasi.periksa(p.dir, c if "id" in c else adegan(c)) == []


# ---------- CSV dan gerbang ----------
UKUR = {"jenis": "grafik", "sumbu": {"x": "Jarak (meter)", "y": "Sinyal (dBm)"},
        "garis": [{"label": "Hasil ukur", "csv": "bukti/ukur.csv", "kolom_x": "jarak", "kolom_y": "dbm"}]}


def pasang(p, sim, **ubah):
    p.referensi(*SUMBER)
    p.sb["scenes"][0].update(template="simulasi-2d", simulasi=sim, **{"sumber": SUMBER, **ubah})
    p.simpan()


def test_csv(p):
    p.tulis("bukti/ukur.csv", "jarak;dbm\n5;-55,5\n1;-38\n")
    s = adegan(UKUR, assets=["bukti/ukur.csv"], sumber=[])
    gambar, hasil = simulasi.hitung(p.dir, s)
    assert hasil["Hasil ukur"]["awal"] == [1, -38] and hasil["Hasil ukur"]["akhir"] == [5, -55.5]
    assert gambar["catatan"] == "Data hasil ukur" and gambar["garis"][0]["rumus"] is False
    assert "assets" in simulasi.periksa(p.dir, {**s, "assets": []})[0]
    p.tulis("bukti/ukur.csv", "jarak;dbm\n5;kuat\n1;-38\n")
    assert "baris 2" in simulasi.periksa(p.dir, s)[0]
    p.tulis("bukti/ukur.csv", "a;b\n5;1\n1;-38\n")
    assert "kolom_x" in simulasi.periksa(p.dir, s)[0]


def test_g4_simulasi(p):
    pasang(p, PARABOLA)
    assert p.hasil("G4").gagal == []
    pasang(p, {**PARABOLA, "uji": []})
    assert any("s01: Bola belum diuji" in a for a in p.hasil("G4").gagal)
    pasang(p, {**PARABOLA, "penyederhanaan": "fakta unik"})
    assert any("fakta unik" in a for a in p.hasil("G4").gagal)


def test_g4_simulasi_bukan_bukti_tapi_data_ukur_bukti(p):
    p.sb["scenes"][1].update(template="kinetic-text")
    pasang(p, PARABOLA)
    assert any("maksimal separuh" in a for a in p.hasil("G4").gagal)
    p.tulis("bukti/ukur.csv", "jarak,dbm\n1,-38\n5,-55\n")
    pasang(p, UKUR, assets=["bukti/ukur.csv"], sumber=[])
    assert p.hasil("G4").gagal == [] and p.hasil("G5").gagal == []


def test_g4_simulasi_hanya_shorts(p):
    p.brief(mode="longform")
    p.sb["format"] = "longform"
    pasang(p, PARABOLA)
    assert any("baru tersedia untuk shorts" in a for a in p.hasil("G4").gagal)


def test_cli(p):
    pasang(p, MENULAR)
    r = subprocess.run([sys.executable, simulasi.__file__, "hitung", str(p.dir), "s01"], capture_output=True, text=True)
    hasil = json.loads(r.stdout)
    rendah, tinggi = hasil["kisaran_akhir_10_benih"]
    assert r.returncode == 0 and 1 <= rendah <= hasil["hasil"]["Pernah tertular"]["akhir"] <= tinggi <= 60
    assert subprocess.run([sys.executable, simulasi.__file__, "hitung", str(p.dir), "s02"], capture_output=True).returncode == 1
    assert math.isfinite(rendah)


@pytest.mark.render
def test_shorts_dengan_simulasi_sampai_lolos_g6(r):  # noqa: F811
    r.tulis("bukti/ukur.csv", "jarak,dbm\n1,-38\n4,-58\n8,-79\n")
    sim = {**WIFI, "garis": [*WIFI["garis"], *UKUR["garis"]]}
    pasang(r, sim, assets=["bukti/ukur.csv"])
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    assert render.pratinjau(r.dir)["dirender"] == ["s01", "s02"]
    gate.setujui_tahap(r.dir, "pratinjau", "pemilik")
    render.penuh(r.dir)
    (r.dir / "out/metadata.md").write_text(META.replace("## Tag", f"Sumber: {SUMBER[0]}\n\n## Tag"), encoding="utf-8")
    (r.dir / "out/checklist-upload.md").write_text("x", encoding="utf-8")
    assert validate.periksa(r.dir).gagal == []
    # Yang bergerak benar-benar bergerak: frame awal dan tengah harus berbeda.
    klip = next((r.dir / "build/adegan").glob("s01-*.mp4"))
    frame = [subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(klip), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                            capture_output=True).stdout for t in (0.2, 1.5)]
    assert sum(abs(a - b) > 60 for a, b in zip(*frame)) > 2000
