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
        data = render.siapkan_gambar(p.dir / "bukti/dashboard.png", [{"x": 10, "y": 10, "w": 50, "h": 20}], None, tmp_path)
        with Image.open(tmp_path / data["gambar"]["src"]) as im:
            hasil.append(im.convert("RGB"))
    assert hasil[0].tobytes() == hasil[1].tobytes()
    assert len(hasil[0].crop((10, 10, 60, 30)).getcolors()) > 20 and hasil[0].getpixel((200, 200)) == (255, 255, 255)
    with pytest.raises(gate.Gagal, match="zoom"):
        render.siapkan_gambar(p.dir / "bukti/dashboard.png", [], {"x": 700, "y": 0, "w": 200, "h": 100}, tmp_path)


def test_kode_terlalu_panjang(p):
    p.tulis("bukti/a.yml", "\n".join(["x"] * 30))
    s = {"id": "s01", "assets": ["bukti/a.yml"]}
    with pytest.raises(gate.Gagal, match="14 baris"):
        render.siapkan_kode(p.dir, s)
    assert len(render.siapkan_kode(p.dir, {**s, "baris": [3, 8], "sorot": [4]})["baris"]) == 6
    p.tulis("bukti/a.yml", "x" * 90)
    with pytest.raises(gate.Gagal, match="kolom"):
        render.siapkan_kode(p.dir, s)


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
