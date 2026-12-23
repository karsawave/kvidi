"""Adegan 3D. Validasi selalu jalan. Render butuh Blender 4.2+, ffmpeg, Node, dan engine/node_modules."""
import pytest

import gate
import package
import render
import scene3d
import thumbnail
import validate
from test_longform import lf  # noqa: F401  (fixture)
from test_render import r, suara  # noqa: F401  (r: fixture)
from test_validate import META


def blender_ada():
    try:
        scene3d.cek()
        return True
    except gate.Gagal:
        return False


perlu_blender = pytest.mark.skipif(not blender_ada(), reason="Blender 4.2+ belum terpasang (lihat scene3d.py cek)")
ALUR = {"id": "s02", "template": "alur-3d", "text": "Browser ke Traefik lalu ke App", "layar": "", "label": ["Browser", "Traefik", "App"]}

BUKTI = {"template": "screenshot-zoom", "assets": ["bukti/dashboard.png"]}  # G4: teks dan 3D maksimal separuh


@pytest.mark.parametrize("ubah, potongan", [
    ({"template": "judul-3d", "layar": ""}, "butuh layar"),
    ({"template": "judul-3d", "layar": "Satu dua tiga empat lima enam tujuh delapan sembilan"}, "terlalu panjang"),
    ({"label": ["Browser", "App"]}, "3 sampai 6"),
    ({"label": ["Browser", "Traefik", "Database"]}, "'Database' tidak disebut"),
    ({"label": ["Browser", "Traefik", "App"], "text": "Browser ke Traefik lalu ke App yang sangat panjang sekali",
      "layar": "", "template": "alur-3d"}, None),
    ({"template": "angka-3d", "batang": [{"label": "Browser", "nilai": 3}, {"label": "App", "nilai": 1}]}, "wajib punya sumber"),
    ({"template": "angka-3d", "sumber": ["bukti/x"], "batang": [{"label": "Browser", "nilai": 0}, {"label": "App", "nilai": 1}]}, "lebih dari 0"),
])
def test_periksa_parameter(ubah, potongan):
    salah = scene3d.periksa({**ALUR, **ubah})
    assert (potongan is None and salah == []) or any(potongan in s for s in salah), salah


def test_g4_menolak_label_di_luar_naskah(p):
    p.sb["scenes"][0].update(BUKTI)
    p.sb["scenes"][1] = {**p.sb["scenes"][1], "template": "alur-3d", "assets": [], "redact": [],
                         "label": ["Sekarang", "ketik", "Traefik"]}
    p.simpan()
    assert any("'Traefik' tidak disebut" in s for s in p.hasil("G4").gagal)
    p.sb["scenes"][1]["label"] = ["Sekarang", "ketik", "namanya"]
    p.simpan()
    assert p.hasil("G4").gagal == []


def test_adegan_3d_maksimal_6_detik(r):  # noqa: F811
    r.sb["scenes"][0].update(BUKTI)
    r.sb["scenes"][1] = {**r.sb["scenes"][1], "template": "alur-3d", "assets": [], "redact": [],
                         "label": ["Sekarang", "ketik", "namanya"]}
    r.simpan()
    suara(r.dir / "audio/s02.wav", [(6.5, 1)], vol=0.4)
    with pytest.raises(gate.Gagal, match="maksimal 6"):
        render.audio(r.dir)


@perlu_blender
def test_shorts_dengan_alur_3d_sampai_lolos_g6(r):  # noqa: F811
    r.sb["scenes"][0].update(BUKTI)
    r.sb["scenes"][1] = {**r.sb["scenes"][1], "template": "alur-3d", "assets": [], "redact": [],
                         "label": ["Sekarang", "ketik", "namanya"]}
    r.simpan()
    render.audio(r.dir)
    gate.setujui_tahap(r.dir, "audio", "pemilik")
    assert render.pratinjau(r.dir)["dirender"] == ["s01", "s02"]
    gate.setujui_tahap(r.dir, "pratinjau", "pemilik")
    render.penuh(r.dir)
    out = r.dir / "out"
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("x", encoding="utf-8")
    assert validate.periksa(r.dir).gagal == []
    assert render.pratinjau(r.dir)["dirender"] == []  # klip 3D ikut cache


@perlu_blender
def test_longform_judul_3d_jadi_intro(lf):  # noqa: F811
    lf.sb["scenes"][1]["template"] = "judul-3d"
    lf.simpan()
    assert "intro.mp4" in render.kartu(lf.dir)["dirender"]
    v = validate.probe(lf.dir / "out/intro.mp4")[0]
    assert (v["width"], v["height"], int(v["nb_frames"])) == (1920, 1080, 90)
    thumbnail.buat(lf.dir)
    package.teks(lf.dir)
    (lf.dir / "out/metadata.md").write_text(META, encoding="utf-8")
    assert validate.periksa(lf.dir).gagal == []
