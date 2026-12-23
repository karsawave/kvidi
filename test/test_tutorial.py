"""Mode tutorial: juklak aplikasi, 16:9, sampai 5 menit. Test bertanda render butuh ffmpeg dan Chromium Playwright."""
import subprocess

import pytest
from PIL import Image

import demo_capture
import gate
import package
import render
import validate
from test_demo import HALAMAN, MENU_KIRI, app, demo, gagal  # noqa: F401  fixture
from test_validate import META, klip

ADEGAN = [("chapter-card", "Menyiapkan laporan"), ("demo-clip", "Pilih jenis laporan yang akan dikirim ke pengurus."),
          ("demo-clip", "Unggah berkas simpanan bulan ini."), ("chapter-card", "Mengirim laporan"), ("demo-clip", "Tekan Kirim, lalu tunggu statusnya berubah.")]
FORMULIR = "<title>Kirim laporan</title>" + MENU_KIRI + """<main><h1>Kirim laporan</h1>
<select id=jenis><option>Harian<option>Bulanan</select>
<select id=tujuan style='position:absolute;width:1px;padding:0;border:0;clip-path:inset(50%)'></select><div class=ts-wrapper style='width:280px'><div class=ts-control style='border:1px solid #999;padding:8px'><input id=cari style='margin:0;width:100%'></div>
<div class=ts-dropdown style='background:#fff' hidden><div role=option>Pengurus Cabang</div><div role=option>Pengurus</div></div></div>
<input type=file id=berkas style='display:none'><label for=berkas id=pilih class=kartu style='display:block'>Pilih berkas</label>
<button id=kirim style='background:#444'>Kirim</button><p id=status>Belum dikirim</p><script>
const daftar = document.querySelector('.ts-dropdown');
cari.onfocus = () => { daftar.hidden = false; daftar.style.paddingTop = '60px'; };
cari.oninput = () => { clearTimeout(window.tunda); window.tunda = setTimeout(() => daftar.style.paddingTop = 0, 550); };
document.querySelectorAll('[role=option]').forEach((o) => o.onclick = () => { document.querySelector('.ts-control').textContent = o.textContent; o.parentElement.hidden = true; });
berkas.onchange = () => pilih.textContent = berkas.files[0].name;
kirim.onclick = () => document.querySelector('#status').textContent = 'Terkirim ' + jenis.value + ' ' + pilih.textContent + ' ' + document.querySelector('.ts-control').textContent;
</script></main>"""


@pytest.fixture
def tutorial(demo, monkeypatch):  # noqa: F811
    monkeypatch.setitem(HALAMAN, "/laporan", FORMULIR)
    demo.brief(mode="tutorial", tujuan="umum", kendala="", hasil="", pendapat="")
    demo.tulis("bukti/simpanan.csv", "nomor,jumlah\n1,250000\n")
    demo.tulis("naskah.md", "---\nstatus: draft\n---\n" + "".join(f"\n## s{n:02d}\nlayar: {t}\nsuara: tanpa\n" for n, (_, t) in enumerate(ADEGAN, 1)))
    gate.setujui(demo.dir, "pemilik")
    demo.sb |= {"format": "tutorial", "scenes": [{"id": f"s{n:02d}", "template": m, "suara": "tanpa", "text": "", "layar": t} for n, (m, t) in enumerate(ADEGAN, 1)]}
    demo.simpan()
    demo.setel(steps=[*demo.yaml["steps"][:4], {"bab": ADEGAN[0][1]}, {"goto": "/laporan"},
                      {"note": ADEGAN[1][1]}, {"pilih": {"selector": "#jenis", "text": "Bulanan"}}, {"pilih": {"selector": "#tujuan", "text": "Pengurus"}},
                      {"note": ADEGAN[2][1]}, {"upload": {"selector": "#berkas", "file": "bukti/simpanan.csv"}},
                      {"bab": ADEGAN[3][1]}, {"note": ADEGAN[4][1]}, {"click": "#kirim"}, {"scroll": "#status"}])
    return demo


def test_gerbang_tutorial(tutorial):
    for n in ("G0", "G3", "G4", "G5"):
        assert tutorial.hasil(n).gagal == [], n
    assert not any("related_video" in w for w in tutorial.hasil("G4").peringatan)
    # petunjuk butuh kalimat utuh, tapi tetap ada batasnya
    panjang = "Tekan Kirim lalu tunggu sampai status di bawah tombol itu berubah jadi terkirim ke pengurus."
    tutorial.naskah(ADEGAN[4][1], panjang)
    tutorial.sb["scenes"][4]["layar"] = panjang
    tutorial.simpan()
    assert any("maksimal 12" in g for g in tutorial.hasil("G4").gagal)


def test_skenario_tutorial_ditolak(tutorial, monkeypatch):
    monkeypatch.setattr(demo_capture, "sync_playwright", None)
    langkah = tutorial.yaml["steps"]
    for ganti, potongan in (({"upload": {"selector": "#berkas", "file": "../rahasia.csv"}}, "bukti/"), ({"upload": {"selector": "#berkas"}}, "upload butuh"),
                            ({"pilih": {"selector": "#jenis"}}, "pilih butuh"), ({"bab": "Bab lain"}, "urutan yang sama")):
        tutorial.setel(steps=[*langkah, ganti])
        gagal(tutorial, potongan)
    # bab harus memakai chapter-card, bukan demo-clip
    tutorial.setel(steps=langkah)
    tutorial.sb["scenes"][0]["template"] = "demo-clip"
    tutorial.simpan()
    gagal(tutorial, "chapter-card")


def test_nomor_bagian_dan_langkah():
    scenes = [{"id": f"s{n:02d}", "template": m, "layar": t} for n, (m, t) in enumerate(ADEGAN, 1)]
    batas = [(n * 90, n * 90 + 90) for n in range(len(scenes))]
    f = demo_capture.FORMAT["tutorial"]
    hasil = demo_capture.potongan_teks(f, scenes, [{"berkas": None}] * 5, batas, bernomor=True)
    assert [(t is None, f"{n}") for _, t, n in hasil] == [(True, "1"), (False, "1"), (False, "2"), (True, "2"), (False, "1")]
    assert {n for *_, n in demo_capture.potongan_teks(f, scenes[1:3], [{"berkas": None}] * 2, batas)} == {None}


def test_batas_durasi(tutorial, monkeypatch):
    kalimat = "Baca dulu semua petunjuk di halaman ini sampai selesai."
    n = 20  # sekitar 80 detik, lewat batas Shorts
    tutorial.tulis("naskah.md", "---\nstatus: draft\n---\n" + "".join(f"\n## s{i:02d}\nlayar: {kalimat}\nsuara: tanpa\n" for i in range(n)))
    gate.setujui(tutorial.dir, "pemilik")
    tutorial.sb["scenes"] = [{"id": f"s{i:02d}", "template": "demo-clip", "suara": "tanpa", "text": "", "layar": kalimat} for i in range(n)]
    tutorial.simpan()
    assert render.susun(tutorial.dir)["total"] > 60
    monkeypatch.setattr(render, "MAKS_TUTORIAL", 70)
    with pytest.raises(gate.Gagal, match="maksimal 70"):
        render.susun(tutorial.dir)


def test_g6_hanya_horizontal(tutorial, monkeypatch):
    out = tutorial.dir / "out"
    out.mkdir()
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("x", encoding="utf-8")
    klip(out / "tutorial.mp4", 1920, 1080)
    assert validate.periksa(tutorial.dir).gagal == []
    monkeypatch.setattr(validate, "MAKS_TUTORIAL", 0.5)
    assert any("durasi" in g for g in validate.periksa(tutorial.dir).gagal)
    klip(out / "tegak.mp4", 1080, 1920)
    assert any("resolusi" in g for g in validate.periksa(tutorial.dir).gagal)


def test_checklist_tutorial():
    assert "Video terkait" not in package.checklist({"mode": "tutorial", "tujuan": "monetisasi", "sumber_uang": "jasa"})


@pytest.mark.render
def test_tutorial_sampai_lolos_g6(tutorial, monkeypatch):
    rekaman = {}
    asli = demo_capture.rekam_satu
    monkeypatch.setattr(demo_capture, "rekam_satu", lambda *a: rekaman.setdefault("r", asli(*a)))
    akhir = {}
    cek = demo_capture.Perekam.cek_sensor
    monkeypatch.setattr(demo_capture.Perekam, "cek_sensor", lambda s: (cek(s), akhir.update(teks=s.h.inner_text("body"))))
    hasil = demo_capture.rekam(tutorial.dir)
    build, out = tutorial.dir / "build", tutorial.dir / "out"
    assert "Terkirim Bulanan simpanan.csv Pengurus" in akhir["teks"] and "Pengurus Cabang" not in akhir["teks"]
    assert [b["judul"] for b in hasil["bab"]] == ["Menyiapkan laporan", "Mengirim laporan"] and hasil["bab"][0]["mulai"] == "00:00"
    assert sorted(f.name for f in build.glob("*.mp4")) == ["tutorial.mp4"]

    def frame(detik, nama):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{detik:.2f}", "-i", str(build / "tutorial.mp4"), "-frames:v", "1", str(build / nama)], check=True)
        return Image.open(build / nama).convert("RGB")

    def mirip(im, warna, kotak=None):
        im = im.crop(kotak) if kotak else im
        return sum(n for n, c in im.getcolors(im.width * im.height) if all(abs(a - b) < 40 for a, b in zip(c, warna)))

    dasar, aksen = (15, 23, 42), (34, 211, 238)
    kartu = frame(0.5, "kartu.png")
    assert mirip(kartu, dasar) > 0.8 * 1920 * 1080
    # sorotan ada di sekitar tombol sesaat sebelum diklik, dan hilang setelahnya
    r = rekaman["r"]
    awal, selesai, _ = r["sorot"][-1]
    di = frame((awal + selesai) / 2 - r["mulai"][0], "sorot.png")
    sesudah = frame(selesai - r["mulai"][0] + 0.3, "sesudah.png")
    atas = (0, 160, 1920, 900)
    assert mirip(di, aksen, atas) > mirip(sesudah, aksen, atas) + 1500
    assert selesai - awal > 0.7
    gate.setujui_tahap(tutorial.dir, "pratinjau", "pemilik")
    demo_capture.penuh(tutorial.dir)
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("x", encoding="utf-8")
    assert validate.periksa(tutorial.dir).gagal == []


@pytest.mark.render
def test_pilihan_yang_tidak_terpasang(tutorial, monkeypatch):
    monkeypatch.setattr(demo_capture, "BATAS", 1)
    monkeypatch.setitem(HALAMAN, "/laporan", FORMULIR.replace("document.querySelector('.ts-control').textContent = o.textContent;", ""))
    gagal(tutorial, "pilih.*tidak terpasang")
