"""Jalankan dari root repo:
uv run --with pytest --with pyyaml pytest karsawave-video/tests
"""
import json
import pathlib
import re

import yaml

SKILL = pathlib.Path(__file__).resolve().parents[1]
REPO = SKILL.parent
TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
_, FRONT, BODY = TEXT.split("---\n", 2)
META = yaml.safe_load(FRONT)


def milik_kita(*pola):
    """Berkas skill, tanpa paket pihak ketiga di engine/node_modules."""
    return [f for p in pola for f in SKILL.rglob(p) if "node_modules" not in f.parts]


def test_frontmatter_sesuai_spesifikasi():
    assert META["name"] == SKILL.name
    assert 0 < len(META["description"]) <= 1024
    assert len(META["compatibility"]) <= 500


def test_skill_md_ringkas():
    assert len(TEXT.splitlines()) < 500
    assert len(BODY) / 3 < 5000  # perkiraan konservatif: 3 karakter per token


def test_semua_referensi_ada_dan_disebut():
    dirujuk = set(re.findall(r"(?:references|assets)/[\w.-]+\.\w+", TEXT))
    for path in dirujuk:
        assert (SKILL / path).is_file(), path
    semua = "\n".join(p.read_text(encoding="utf-8") for p in milik_kita("*.md"))
    for path in (SKILL / "references").iterdir():
        if path.name != "kata-kasar.txt":  # dibaca gate.py, bukan Claude
            assert path.name in semua.replace(f"# {path.name}", ""), path.name


def test_channels():
    data = json.loads((SKILL / "references/channels.json").read_text(encoding="utf-8"))
    assert set(data["channels"]) == {"channel_a", "channel_b", "channel_c"}
    assert data["utama"] in data["channels"]
    for ch in data["channels"].values():
        assert ch["bahasa"] in {"id", "en"}
        assert set(ch["suara"]) <= {"rekaman", "tts"}
        for key in ("warna_dasar", "warna_aksen"):
            assert re.fullmatch(r"#[0-9A-F]{6}", ch[key])
    assert data["channels"]["channel_b"]["suara"] == ["rekaman"]


def test_kata_kasar_minimal_50_per_bahasa():
    daftar, aktif = {"id": [], "en": []}, None
    for line in (SKILL / "references/kata-kasar.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("["):
            aktif = line.strip("[]")
        elif line and not line.startswith("#"):
            daftar[aktif].append(line)
    for kata in daftar.values():
        assert len(kata) == len(set(kata)) >= 50


def test_skill_patuh_aturan_tanda_baca_sendiri():
    for path in milik_kita("*.md", "*.json", "*.yaml", "*.html", "*.py"):
        found = re.findall("[\u2013\u2014\u2026]", path.read_text(encoding="utf-8"))
        assert not found, path.name


def test_brief_memuat_isian_gerbang():
    brief = yaml.safe_load((SKILL / "assets/brief.yaml").read_text(encoding="utf-8"))
    assert {"penonton", "alasan_tonton", "sumber_uang", "autocomplete", "related_video"} <= set(brief)


def test_font_beserta_lisensi():
    for nama in ("Inter", "JetBrainsMono"):
        assert (SKILL / f"assets/fonts/{nama}.ttf").stat().st_size > 50_000
        assert "SIL OPEN FONT LICENSE" in (SKILL / f"assets/fonts/{nama}-OFL.txt").read_text(encoding="utf-8").upper()


def test_monetisasi_sama_dengan_sumber():
    sumber = REPO / "docs/ref/aturan-monetisasi-youTube.md"
    if sumber.exists():  # tidak ada saat skill dipasang terpisah
        assert sumber.read_text(encoding="utf-8") == (SKILL / "references/monetisasi.md").read_text(encoding="utf-8")
