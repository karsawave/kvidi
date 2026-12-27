"""Butuh ffmpeg, Node, dan engine/node_modules."""
import json
import subprocess

import pytest
from PIL import Image

import gate
import render
import validate
from test_validate import META


def suara(path, pola, vol=0.1):
    """pola: daftar (detik, bersuara)."""
    path.parent.mkdir(exist_ok=True)
    total = sum(d for d, _ in pola)
    aktif, t = [], 0
    for d, bunyi in pola:
        if bunyi:
            aktif.append(f"between(t,{t},{t + d})")
        t += d
    # nada naik turun, supaya tidak dianggap datar
    ekspresi = f"{vol}*(0.6+0.4*sin(2*PI*1.3*t))*sin(2*PI*300*t)*({'+'.join(aktif) or '0'})"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='{ekspresi}':s=24000:d={total}", str(path)], check=True)


@pytest.fixture(autouse=True)
def tanpa_model(monkeypatch):
    """Test tidak mengunduh model. Yang butuh hasil dengar mengganti fungsi ini sendiri."""
    monkeypatch.setattr(render, "dengar", lambda tugas, bahasa: None)


@pytest.fixture
def r(p):
    suara(p.dir / "audio/s01.wav", [(0.8, 0), (1.2, 1), (0.5, 0), (1.0, 1), (0.8, 0)])
    suara(p.dir / "audio/s02.wav", [(1.5, 1)], vol=0.4)
    return p


def test_waktu_ucapan(tmp_path):
    f = tmp_path / "a.wav"
    suara(f, [(0.5, 0), (1, 1), (0.5, 0), (1, 1)])
    bagian = render.ucapan(f).bagian
    assert [round(x, 1) for b in bagian for x in b] == [0.5, 1.5, 2.0, 3.0]


def test_caption_batas_dan_waktu():
    teks = "Saya lupa port Jellyfin terus setiap minggu sampai kesal sendiri. Sekarang cukup namanya."
    caption = render.susun_caption(teks, [(0.0, 3.0), (3.6, 5.0)], 6.0)
    assert " ".join(c["teks"].replace("\n", " ") for c in caption) == teks
    for c in caption:
        baris = c["teks"].split("\n")
        assert len(baris) <= 2 and all(len(b) <= 24 for b in baris)
    assert caption[0]["mulai"] == 0 and caption[-1]["mulai"] == 3.6  # menempel ke awal ucapan setelah jeda
    assert caption[-1]["mulai"] + caption[-1]["lama"] == pytest.approx(6.0)
    for a, b in zip(caption, caption[1:]):
        assert a["mulai"] + a["lama"] == pytest.approx(b["mulai"])


def test_redaksi_dibakar_ke_gambar(p, tmp_path):
    hasil = []
    for isi in ("white", "red"):  # isi di balik kotaknya berbeda, buramnya harus persis sama
        asli = Image.new("RGB", (800, 600), "white")
        asli.paste(isi, (10, 10, 60, 30))
        asli.save(p.dir / "bukti/dashboard.png")
        data = render.siapkan_gambar(p.dir / "bukti/dashboard.png", [{"x": 10, "y": 10, "w": 50, "h": 20}], [], tmp_path)
        with Image.open(tmp_path / data["gambar"]["src"]) as im:
            hasil.append(im.convert("RGB"))
    assert hasil[0].tobytes() == hasil[1].tobytes()
    assert len(hasil[0].crop((10, 10, 60, 30)).getcolors()) > 20 and hasil[0].getpixel((200, 200)) == (255, 255, 255)
    with pytest.raises(gate.Gagal, match="zoom"):
        render.siapkan_gambar(p.dir / "bukti/dashboard.png", [], [{"x": 700, "y": 0, "w": 200, "h": 100}], tmp_path)


def test_kode_terlalu_panjang(p):
    p.tulis("bukti/a.yml", "\n".join(["x"] * 30))
    s = {"id": "s01", "assets": ["bukti/a.yml"]}
    with pytest.raises(gate.Gagal, match="14 baris"):
        render.siapkan_kode(p.dir, s, {})
    assert len(render.siapkan_kode(p.dir, {**s, "baris": [3, 8]}, {4: {"t": 0, "nada": None}})["baris"]) == 6
    p.tulis("bukti/a.yml", "x" * 90)
    with pytest.raises(gate.Gagal, match="kolom"):
        render.siapkan_kode(p.dir, s, {})
    p.tulis("bukti/a.yml", "x" * 40)
    assert render.siapkan_kode(p.dir, s, {1: {"t": 0, "nada": None}})["ukuran"] == 26
    with pytest.raises(gate.Gagal, match="maksimal 38"):  # tanda salah dan benar butuh dua kolom
        render.siapkan_kode(p.dir, s, {1: {"t": 0, "nada": "salah"}})


KOTAK = {"x": 0, "y": 0, "w": 100, "h": 100}


def test_detik_kata():
    teks, bagian = "Saya buka log. [jeda] Barisnya *merah* semua.", [(0.1, 1.1), (2.1, 4.1)]
    assert render.detik_kata(teks, "Barisnya", bagian) == 2.1  # menempel ke awal ucapan setelah jeda
    assert render.detik_kata(teks, "saya", bagian) == pytest.approx(0.1)
    assert 2.1 < render.detik_kata(teks, "merah semua", bagian) < 4.1
    assert render.detik_kata("Saya buka log lama", "log", [(0, 1), (1.3, 2)]) not in (1.3, 0)  # bukan setelah jeda, jadi tidak ditarik


def test_waktu_gerak():
    s = {"id": "s01", "template": "screenshot-zoom", "text": "Buka log. Lihat merah. Sekarang hijau.", "zoom": KOTAK}
    bagian = [(0.1, 1.1), (1.7, 2.7), (3.3, 4.3)]
    assert render.waktu_gerak(s, 6, bagian)[0] == [{**KOTAK, "t": 0.5}]  # format lama tidak berubah
    s["zoom"] = [KOTAK, {**KOTAK, "pada": "Lihat"}, {**KOTAK, "pada": "Sekarang"}]
    zoom, _, peringatan = render.waktu_gerak(s, 6, bagian)
    assert [z["t"] for z in zoom] == [0.5, 1.4, 3.0] and peringatan == []
    assert "kurang dari 1 detik" in render.waktu_gerak(s, 4.5, bagian)[2][0]
    s["zoom"][1]["pada"] = "log"
    with pytest.raises(gate.Gagal, match="terlalu dekat"):
        render.waktu_gerak(s, 6, bagian)
    kutipan = {"id": "s01", "template": "kutipan", "text": s["text"], "stabilo": {"teks": "red", "pada": "Lihat"}}
    assert render.waktu_gerak(kutipan, 6, bagian)[1] == {"stabilo": {"t": 1.7, "teks": "red"}}
    kode = {"id": "s01", "template": "code", "text": s["text"], "sorot": [3, {"baris": 4, "pada": "Lihat", "nada": "salah"}]}
    assert render.waktu_gerak(kode, 6, bagian)[1] == {3: {"t": 0, "nada": None}, 4: {"t": 1.7, "nada": "salah"}}


def test_gambar_diam(tmp_path):
    def video(nama, isi):
        f = tmp_path / nama
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x0F172A:s=1080x1920:r=30:d=6",
                        "-f", "lavfi", "-i", "color=c=white:s=36x36:r=30:d=6", "-filter_complex", isi,
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(f)], check=True)
        return {"id": nama[:3], "video": f, "detik": 6.0}
    # caption berganti tiap detik, gambarnya diam. Lalu satu titik kecil yang bergerak seperti di simulasi
    diam = video("s01.mp4", "[0][1]overlay=x=300:y='1150+40*mod(floor(t),2)':eval=frame")
    gerak = video("s02.mp4", "[0][1]overlay=x='200+60*t':y=600:eval=frame")
    pesan = render.gambar_diam([diam, gerak])
    assert len(pesan) == 1 and pesan[0].startswith("s01: gambar diam 6.0 detik"), pesan


def test_audio_hilang_rusak_hening(r):
    (r.dir / "audio/s02.wav").unlink()
    with pytest.raises(gate.Gagal, match="s02.wav belum ada"):
        render.audio(r.dir)
    (r.dir / "audio/s02.wav").write_bytes(b"rusak")
    with pytest.raises(gate.Gagal, match="s02.wav"):
        render.audio(r.dir)
    suara(r.dir / "audio/s02.wav", [(1, 0)])
    with pytest.raises(gate.Gagal, match="hening"):
        render.audio(r.dir)
    assert not list((r.dir / "build").glob("*.wav"))


def test_durasi_total(r):
    suara(r.dir / "audio/s02.wav", [(57, 1)])
    with pytest.raises(gate.Gagal, match="detik"):
        render.audio(r.dir)


def volume(f, a, b):
    """Rata-rata volume detik a sampai b, dalam dB."""
    db = render.volume_jendela(f, 48000)[round(a / render.LANGKAH):round(b / render.LANGKAH)]
    return sum(db) / len(db)


@pytest.mark.parametrize("keras", [0.1, 0.3, 0.6])
def test_musik_turun_di_jeda_panjang(tmp_path, keras):
    (tmp_path / "music").mkdir()
    suara(tmp_path / "s.wav", [(3, 1), (1, 0), (3, 1)], vol=keras)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=2000:r=48000:d=2", str(tmp_path / "music/m.wav")], check=True)
    adegan = [{"bagian": [(0.0, 3.0)], "detik": 3.2}, {"bagian": [(0.8, 3.8)], "detik": 3.8}]
    jeda = render.jeda_panjang(adegan)
    assert jeda == [(3.0, 4.0)]

    def musik(jeda, nama):  # buang ucapan (300 Hz), sisakan musik (2 kHz)
        render.campur_musik(tmp_path, tmp_path / "s.wav", "m.wav", tmp_path / nama, jeda)
        render.ff("-i", tmp_path / nama, "-af", "highpass=f=1500,highpass=f=1500,highpass=f=1500", tmp_path / f"m-{nama}")
        return tmp_path / f"m-{nama}"
    lama, baru = musik((), "lama.wav"), musik(jeda, "baru.wav")
    saat_bicara = volume(baru, 2, 2.8)
    assert volume(lama, 3.6, 3.85) > saat_bicara + 5  # masalah yang diperbaiki
    assert all(volume(baru, t, t + 0.1) < saat_bicara for t in (3.2, 3.4, 3.6, 3.8, 3.9, 4.0, 4.1))
    assert volume(baru, 5, 6) == pytest.approx(volume(lama, 5, 6), abs=0.5)  # setelah jeda sama seperti dulu


def test_jeda_panjang():
    a = {"bagian": [(0.1, 1.0), (1.4, 2.0)], "detik": 2.45}  # jeda pendek dan jeda antar adegan biasa: 0,55 detik
    assert render.jeda_panjang([a, a]) == []
    assert render.jeda_panjang([{**a, "detik": 3.0}, a]) == [(2.0, 3.1)]
    kartu = {"bagian": [], "detik": 2.0}
    assert render.jeda_panjang([kartu, a, kartu, a, kartu]) == []


def test_cocokkan_kata_dengan_audio():
    teks, bagian = "Lalu jalankan npm install. [jeda] *Tunggu* sampai sepuluh menit.", [(0, 1.8), (2, 4)]
    audio = [(" Lalu", 0.0), (" jalankan", 0.4), (" npm", 0.9), (" install.", 1.3), (" Tunggu", 1.85), (" sampai", 2.6), (" 10", 3.0), (" menit.", 9.0)]
    assert render.cocokkan(teks, ["npm install", "Tunggu", "sampai"], audio, bagian) == {
        "npm install": 0.9, "Tunggu": 2, "sampai": 2.6}  # kata di tengah hening pindah ke awal ucapan
    assert render.cocokkan(teks, ["sepuluh", "menit"], audio, bagian) == {}  # salah dengar, dan di luar durasi


def test_waktu_kata_disimpan_dan_cadangan(r, monkeypatch):
    s = r.sb["scenes"][1]
    s["zoom"] = [{**KOTAK, "pada": "ketik"}]
    r.simpan()
    info = render.susun(r.dir)  # model tidak ada: tetap jalan dengan perkiraan
    assert [p for p in info["peringatan"] if "s02" in p and "ketik" in p and "perkiraan" in p]
    assert not list((r.dir / "build").glob("kata-*"))  # kegagalan tidak disimpan

    dipanggil = []

    def dengar(tugas, bahasa):
        dipanggil.append((len(tugas), bahasa))
        return [[[" Sekarang", 0.0], [" cukup", 0.3], [" ketik", 1.0], [" namanya.", 1.2]]]
    monkeypatch.setattr(render, "dengar", dengar)
    for _ in range(2):
        info = render.susun(r.dir)
        assert info["adegan"][1]["zoom"][0]["t"] == pytest.approx(0.7) and "perkiraan" not in " ".join(info["peringatan"])
    assert dipanggil == [(1, "id")]  # hanya adegan dengan pada, dan hanya sekali
    suara(r.dir / "audio/s02.wav", [(1.6, 1)], vol=0.4)
    render.susun(r.dir)
    assert len(dipanggil) == 2  # audio berubah, dihitung ulang
    del s["zoom"]
    r.simpan()
    render.susun(r.dir)
    assert len(dipanggil) == 2

    s["zoom"] = [{**KOTAK, "pada": "namanya"}]
    r.simpan()
    suara(r.dir / "audio/s02.wav", [(1.7, 1)], vol=0.4)
    monkeypatch.setattr(render, "dengar", lambda tugas, bahasa: ["ada di adegan yang ucapannya tidak cocok dengan text"])
    assert "tidak cocok dengan text, waktunya perkiraan" in " ".join(render.susun(r.dir)["peringatan"])


def test_alat_waktu_kata_tidak_ada(monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.setenv("UV", str(tmp_path / "tidak-ada"))
    assert render.dengar([], "id") is None


def test_efek(r):
    polos = render.susun(r.dir)
    tanpa = polos["suara"].read_bytes()
    klik = r.dir / "bukti/klik.wav"
    suara(klik, [(1, 0), (5, 1)], vol=0.9)  # hening dulu, dan jauh lebih panjang dari adegannya
    r.sb["scenes"][0]["efek"] = {"berkas": "bukti/klik.wav", "pada": "terus"}
    r.simpan()
    info = render.susun(r.dir)
    e = info["adegan"][0]["efek"]
    assert e["awal"] == pytest.approx(1, abs=0.05) and e["t"] + e["lama"] == pytest.approx(info["adegan"][0]["detik"])
    assert info["total"] == polos["total"] and info["sidik"] != polos["sidik"]  # ikut P1
    # di jeda setelah ucapan hanya efeknya yang terdengar, lebih pelan dari ucapan
    akhir = info["adegan"][0]["bagian"][-1][1]
    efek, bicara = volume(info["suara"], akhir + 0.1, akhir + 0.35), volume(info["suara"], akhir - 0.4, akhir)
    assert -40 < efek < bicara - 3
    klik.write_bytes(b"rusak")
    with pytest.raises(gate.Gagal, match="rusak"):
        render.susun(r.dir)
    suara(klik, [(1, 0)])
    with pytest.raises(gate.Gagal, match="hening"):
        render.susun(r.dir)
    del r.sb["scenes"][0]["efek"]
    r.simpan()
    assert render.susun(r.dir)["suara"].read_bytes() == tanpa


def test_kunci_p1_dan_p2(r):
    with pytest.raises(gate.Gagal, match="P1"):
        render.pratinjau(r.dir)
    with pytest.raises(gate.Gagal, match="render.py audio"):
        gate.setujui_tahap(r.dir, "audio", "pemilik")
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    render.wajib_disetujui(r.dir, "audio", render.susun(r.dir)["sidik"])
    suara(r.dir / "audio/s02.wav", [(2, 1)])
    with pytest.raises(gate.Gagal, match="P1"):
        render.pratinjau(r.dir)
    with pytest.raises(gate.Gagal):
        render.penuh(r.dir)


def test_aset_hilang(r):
    (r.dir / "bukti/dashboard.png").unlink()
    r.tulis("bukti/lain.txt", "x")
    with pytest.raises(gate.Gagal, match="dashboard.png"):
        render.audio(r.dir)


@pytest.mark.render
def test_gagal_di_tengah_tanpa_sisa(r, monkeypatch):
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")

    def rusak(perintah, folder, *arg):
        if perintah == "render":
            render.pathlib.Path(arg[arg.index("-o") + 1]).write_bytes(b"setengah")
            raise gate.Gagal("render berhenti")
        return {"ok": True}

    monkeypatch.setattr(render, "hyperframes", rusak)
    with pytest.raises(gate.Gagal, match="berhenti"):
        render.pratinjau(r.dir)
    assert not list(r.dir.rglob("*.mp4"))


def test_env_tanpa_rahasia(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("DEMO_PASS", "x")
    env = render.lingkungan()
    assert "GEMINI_API_KEY" not in env and "DEMO_PASS" not in env
    assert env["HYPERFRAMES_NO_TELEMETRY"] == "1" and "PATH" in {k.upper() for k in env}


@pytest.mark.render
def test_dua_adegan_sampai_lolos_g6(r):
    """Syarat selesai Fase 3."""
    suara(r.dir / "music/latar.wav", [(2, 1)])
    r.sb["music"] = "music/latar.wav"
    r.sb["scenes"][1]["zoom"] = {"x": 0, "y": 0, "w": 400, "h": 300}
    r.simpan()
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    assert render.pratinjau(r.dir)["dirender"] == ["s01", "s02"]
    for nama in ("preview.mp4", "lembar.jpg", "still-1.jpg"):
        assert (r.dir / "build" / nama).stat().st_size > 1000
    with pytest.raises(gate.Gagal, match="P2"):
        render.penuh(r.dir)
    gate.setujui_tahap(r.dir, "pratinjau", "pemilik")
    render.penuh(r.dir)
    out = r.dir / "out"
    assert sorted(f.name for f in out.iterdir()) == ["shorts-tanpa-musik.mp4", "shorts-youtube.mp4"]
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("x", encoding="utf-8")
    assert validate.periksa(r.dir).gagal == []

    # revisi satu adegan: yang lain diambil dari cache
    r.sb["scenes"][1]["zoom"]["w"] = 500
    r.simpan()
    with pytest.raises(gate.Gagal, match="P2"):
        render.penuh(r.dir)
    assert render.pratinjau(r.dir)["dirender"] == ["s02"]


@pytest.mark.render
def test_gerak_mengikuti_kata(r, tmp_path):
    """Gambar baru terlihat setelah katanya diucapkan, bukan sebelumnya."""
    r.naskah("Saya lupa port Jellyfin terus. [jeda]", "Labelnya hilang. [jeda] Lalu saya pasang.")
    r.naskah("Sekarang cukup ketik *namanya*.", "Merah dulu. Lalu hijau. Akhirnya biru.")
    r.tulis("bukti/a.yml", "labels:\n  - salah\n  - benar\n")
    pita = Image.new("RGB", (900, 300))
    for n, w in enumerate(["red", "lime", "blue"]):
        pita.paste(w, (n * 300, 0, n * 300 + 300, 300))
    pita.save(r.dir / "bukti/dashboard.png")
    suara(r.dir / "audio/s02.wav", [(1.2, 1), (0.6, 0), (1.2, 1), (0.6, 0), (1.5, 1)], vol=0.4)
    a, b = r.sb["scenes"]
    a.update(template="code", text="Labelnya hilang. Lalu saya pasang.", assets=["bukti/a.yml"],
             sorot=[{"baris": 2, "pada": "hilang", "nada": "salah"}, {"baris": 3, "pada": "Lalu", "nada": "benar"}])
    kotak = [{"x": n * 300, "y": 0, "w": 300, "h": 300} for n in range(3)]
    b.update(text="Merah dulu. Lalu hijau. Akhirnya biru.", redact=[],
             zoom=[kotak[0], {**kotak[1], "pada": "Lalu"}, {**kotak[2], "pada": "Akhirnya"}])
    r.simpan()
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    render.pratinjau(r.dir)
    info = render.susun(r.dir)
    kode, zoom = info["adegan"]

    def frame(a, t):
        f = tmp_path / "f.png"
        video = next((r.dir / "build/adegan").glob(f"{a['id']}-*.mp4"))
        render.ff("-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-update", "1", f)
        with Image.open(f) as im:
            return im.convert("RGB")

    def utama(t):
        piksel = frame(zoom, t).getpixel((540, 680))
        return piksel.index(max(piksel))

    t = [z["t"] for z in zoom["zoom"]]
    assert [utama(x) for x in (t[1] - 0.05, t[1] + 0.75, t[2] - 0.05, t[2] + 0.75)] == [0, 1, 1, 2]

    def ada(im, uji):  # warna tanda di kolom kiri kode
        return any(uji(*c) for _, c in im.crop((110, 300, 200, 1060)).getcolors(100_000))
    merah, hijau = (lambda r, g, b: r > 200 and g < 150), (lambda r, g, b: g > 180 and r < 120)
    awal, kedua = kode["sorot"][2]["t"], kode["sorot"][3]["t"]
    assert awal < kedua
    f = [frame(kode, x) for x in (awal - 0.1, awal + 0.3, kedua + 0.3)]
    assert [(ada(x, merah), ada(x, hijau)) for x in f] == [(False, False), (True, False), (True, True)]


@pytest.mark.render
def test_kutipan(r, tmp_path):
    """Kartu terpanjang tidak menyentuh caption, dan stabilonya baru muncul saat katanya diucapkan."""
    isi = "Signals on the 5 GHz band are absorbed by walls \u2014 so range indoors is shorter than on 2.4 GHz, and every additional wall reduces the usable range even further."
    assert 150 <= len(isi) <= gate.MAKS_KUTIPAN
    r.naskah("Sekarang cukup ketik *namanya*.", "Dindingnya menyerap. Jadi jaraknya pendek.")
    a, b = r.sb["scenes"]
    a.update(template="screenshot-zoom", assets=["bukti/dashboard.png"])
    b.update(template="kutipan", text="Dindingnya menyerap. Jadi jaraknya pendek.", assets=[], redact=[], sumber=["https://contoh.id/data"],
             stabilo={"teks": "range indoors is shorter", "pada": "Jadi"})
    r.simpan()
    r.referensi("https://contoh.id/data", kutipan=isi)
    suara(r.dir / "audio/s02.wav", [(1.2, 1), (0.6, 0), (1.5, 1)], vol=0.4)
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    render.pratinjau(r.dir)
    t = render.susun(r.dir)["adegan"][1]["sorot"]["stabilo"]["t"]

    def frame(x):
        f = tmp_path / "f.png"
        render.ff("-ss", f"{x:.3f}", "-i", next((r.dir / "build/adegan").glob("s02-*.mp4")), "-frames:v", "1", "-update", "1", f)
        with Image.open(f) as im:
            return im.convert("RGB")

    def warna(im, uji):
        return sum(n for n, c in im.getcolors(3_000_000) if uji(*c))
    sebelum, sesudah = frame(t - 0.1), frame(t + 0.7)
    stabilo = lambda r, g, b: 110 < r < 180 and g > 200 and b > 200  # aksen #22D3EE yang dimudakan
    kartu = lambda r, g, b: min(r, g, b) > 235
    assert warna(sesudah, stabilo) > warna(sebelum, stabilo) + 5000
    assert warna(sesudah.crop((130, 296, 770, 1064)), kartu) > 100_000
    assert warna(sesudah.crop((0, 1066, 1080, 1100)), kartu) == 0  # ada jarak ke caption di y 1104
