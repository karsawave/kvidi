"""Jalankan dari root repo:
uv run --no-project --with pytest --with "pyyaml<7" --with "pillow<14" --with playwright==1.66.1 pytest
"""
import json
import pathlib
import re

import yaml

import gate

REPO = pathlib.Path(__file__).resolve().parents[1]
SKILL = REPO / "skills/kvidi"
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


def test_contoh_channels(tmp_path):
    (tmp_path / "channels.json").write_text((SKILL / "assets/channels.json").read_text(encoding="utf-8"), encoding="utf-8")
    assert gate.baca_channel(tmp_path)["contoh"]["suara"] == ["rekaman", "tts"]


def test_evals():
    data = json.loads((SKILL / "evals/evals.json").read_text(encoding="utf-8"))
    assert data["skill_name"] == SKILL.name
    assert len({e["id"] for e in data["evals"]}) == len(data["evals"])
    for e in data["evals"]:
        assert e["prompt"] and e["expected_output"]
        assert all((SKILL / f).is_file() for f in e["files"])
    soal = json.loads((SKILL / "evals/eval_queries.json").read_text(encoding="utf-8"))
    assert {type(s["should_trigger"]) for s in soal} == {bool}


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
    assert {"penonton", "alasan_tonton", "sumber_uang", "autocomplete", "related_video", *gate.CERITA} <= set(brief)


def test_font_beserta_lisensi():
    for nama in ("Inter", "JetBrainsMono"):
        assert (SKILL / f"assets/fonts/{nama}.ttf").stat().st_size > 50_000
        assert "SIL OPEN FONT LICENSE" in (SKILL / f"assets/fonts/{nama}-OFL.txt").read_text(encoding="utf-8").upper()


def test_agent():
    for f in (REPO / "agents").glob("*.md"):
        meta = yaml.safe_load(f.read_text(encoding="utf-8").split("---\n")[1])
        assert meta["name"] == f.stem and meta["skills"] == META["name"]
    editor = yaml.safe_load((REPO / "agents/kvidi-editor.md").read_text(encoding="utf-8").split("---\n")[1])
    assert editor["tools"] == "Read, Glob, Grep"  # editor tidak boleh mengubah naskah atau menyetujui


def test_versi_sama():
    plugin = json.loads((REPO / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert plugin["name"] == META["name"] and plugin["version"] == META["metadata"]["version"]


def test_tautan_dokumen():
    for f in [*REPO.glob("*.md"), *(REPO / "docs").rglob("*.md")]:
        for tujuan in re.findall(r"\]\(([^)#\s]+)[^)]*\)", f.read_text(encoding="utf-8")):
            if not tujuan.startswith("http"):
                assert (f.parent / tujuan).exists(), f"{f.name}: {tujuan}"
