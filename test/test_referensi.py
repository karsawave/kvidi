"""Catatan sumber di referensi.md: kelengkapan, kunci persetujuan, laporan, dan deskripsi."""
import datetime
import re

import pytest

import gate
import validate
from test_validate import META

URL = "https://contoh.id/data"


def pakai(p, url=URL):
    p.naskah("suara: tts", f"suara: tts\nbukti: bukti/dashboard.png, {url}")


def alasan(p):
    return p.hasil("G3").gagal


def test_url_naskah_wajib_dicatat(p):
    assert alasan(p) == []  # tanpa URL, referensi.md tidak dibutuhkan
    pakai(p)
    assert any(f"{URL} belum dicatat" in a for a in alasan(p))
    p.referensi(URL)
    assert alasan(p) == []


@pytest.mark.parametrize("ubah,potongan", [
    ({"kutipan": ""}, "kutipan masih kosong"),
    ({"penerbit": "", "mendukung": ""}, "penerbit, mendukung masih kosong"),
    ({"jenis": "blog"}, "jenis harus"),
    ({"dicek": "kemarin"}, "dicek harus tanggal"),
    ({"dicek": str(datetime.date.today() + datetime.timedelta(days=2))}, "belum terjadi"),
])
def test_isian_salah(p, ubah, potongan):
    pakai(p)
    p.referensi(URL, **ubah)
    assert any(potongan in a for a in alasan(p)), alasan(p)


@pytest.mark.parametrize("url,ditolak", [
    ("https://id.wikipedia.org/wiki/WiFi", True), ("https://chatgpt.com/share/x", True),
    ("https://www.google.com/search?q=wifi", True), ("https://www.google.co.id/search?q=wifi", True),
    ("https://support.google.com/youtube/answer/72851", False), ("https://notwikipedia.org/x", False),
])
def test_bukan_sumber_asli(p, url, ditolak):
    p.referensi(url)
    assert any("bukan sumber asli" in a for a in alasan(p)) is ditolak


def test_judul_bagian_harus_url(p):
    p.referensi("Buku lama")
    assert any("harus URL" in a for a in alasan(p))


def test_terkunci_bersama_naskah(p):
    pakai(p)
    p.referensi(URL)
    f = p.dir / "referensi.md"
    asli = f.read_text(encoding="utf-8")
    p.tulis("referensi.md", asli.replace("Kalimat persis", "Kalimat lain"))
    assert any("referensi.md berubah" in a for a in alasan(p))
    p.tulis("referensi.md", asli)
    assert alasan(p) == []
    f.unlink()
    assert any("belum dicatat" in a for a in alasan(p))


def test_referensi_bukan_bukti_pemilik(p):
    p.referensi(URL)
    (p.dir / "bukti/dashboard.png").unlink()
    assert p.hasil("G2").gagal


def test_laporan_menampilkan_kutipan(p):
    p.referensi(URL)
    gate.cek(p.dir)
    teks = (p.dir / "build/gate-report.md").read_text(encoding="utf-8")
    assert f"- {URL} (s01): Kalimat persis dari halaman itu" in teks


def test_deskripsi_mencantumkan_sumber(p):
    def kurang(tambahan):
        teks = META.replace("## Tag", f"{tambahan}\n\n## Tag")
        return [a for a in validate.cek_metadata(teks, "shorts", sumber={URL}) if "mencantumkan sumber" in a]
    assert kurang("") and kurang(f"{URL}-lain")
    assert kurang(f"Sumber: {URL}") == []
    p.sb["scenes"][0]["sumber"].append(URL)
    p.simpan()
    p.tulis("out/metadata.md", META)
    assert any("mencantumkan sumber" in a for a in validate.periksa(p.dir).gagal)


PANJANG = "Range is lower on the 5 GHz band \u2014 walls absorb more of the signal\u2026 " + "Place the access point in the open and away from metal objects. " * 2


def kutip(p, kutipan=PANJANG, sumber=(URL,), penerbit="Lembaga Contoh", **ubah):
    s = p.sb["scenes"][1]
    s.update({"template": "kutipan", "assets": [], "redact": [], "sumber": list(sumber), **ubah})
    p.sb["scenes"][0].update(template="screenshot-zoom", assets=["bukti/dashboard.png"])
    p.simpan()
    p.referensi(URL, "https://contoh.id/lain", kutipan=kutipan, penerbit=penerbit)
    return p.hasil("G4").gagal


def test_kutipan_lolos(p):
    # em dash dan elipsis milik sumbernya dibiarkan, karena kutipan harus persis
    assert kutip(p, potongan="lower on the 5 GHz band \u2014 walls absorb more of the signal\u2026",
                 stabilo={"teks": "walls absorb", "pada": "ketik"}) == []
    del p.sb["scenes"][1]["potongan"]
    assert kutip(p, kutipan="Range is lower.", stabilo={"teks": "lower"}) == []  # utuh, dan stabilo sejak awal


@pytest.mark.parametrize("ubah,potongan", [
    ({}, "huruf, maksimal 160"),
    ({"potongan": "Range is lower on the 6 GHz band"}, "tidak sama persis"),
    ({"potongan": "range is lower"}, "tidak sama persis"),
    ({"potongan": "ange is lower"}, "tidak sama persis"),  # terpotong di tengah kata
    ({"potongan": "Range is lower", "stabilo": {"teks": "higher"}}, "stabilo butuh teks"),
    ({"potongan": "Range is lower", "stabilo": {"teks": "low"}}, "stabilo butuh teks"),
    ({"potongan": "Range is lower", "stabilo": "lower"}, "stabilo butuh teks"),
    ({"potongan": "Range is lower", "stabilo": {"teks": "lower", "pada": "besok"}}, "tidak ada di text"),
    ({"potongan": "Range is lower", "sumber": (URL, "https://contoh.id/lain")}, "tepat satu URL"),
    ({"potongan": "Range is lower", "sumber": ("bukti/dashboard.png",)}, "tepat satu URL"),
    ({"potongan": "Range is lower", "sumber": ("https://contoh.id/baru",)}, "belum dicatat"),
    ({"potongan": "Range is lower", "layar": "Kata mereka"}, "tidak memakai layar"),
    ({"kutipan": "Hubungi budi@contoh.co.id"}, "s02 kutipan: ada"),
    ({"kutipan": "This is shit."}, "kata kasar"),
])
def test_kutipan_ditolak(p, ubah, potongan):
    assert any(potongan in a for a in kutip(p, **ubah)), kutip(p, **ubah)


def test_kutipan_bukan_bukti_pemilik(p):
    assert kutip(p, potongan="Range is lower") == []
    p.sb["scenes"][0].update(template="kinetic-text", assets=[])
    p.simpan()
    assert any("maksimal separuh" in a for a in p.hasil("G4").gagal)
    p.sb["scenes"][1]["text"] = ""
    p.simpan()
    assert any("narasi kosong" in a for a in p.hasil("G4").gagal)


def test_contoh_di_dokumen(p):
    contoh = re.search(r"```markdown\n(.*?)```", (gate.REF / "sumber.md").read_text(encoding="utf-8"), re.S)[1]
    p.tulis("referensi.md", contoh)
    assert gate.periksa_referensi(p.dir, {"https://www.itu.int/rec/R-REC-P.525/"}) == []
