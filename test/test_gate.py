import json
import pathlib
import subprocess
import sys

import pytest

import gate

GATE = pathlib.Path(gate.__file__)


def gagal(p, nama, potongan):
    alasan = p.hasil(nama).gagal
    assert any(potongan in a for a in alasan), alasan


def lolos(p, nama):
    assert p.hasil(nama).gagal == []


def cli(*arg):
    return subprocess.run([sys.executable, str(GATE), *map(str, arg)],
                          capture_output=True, text=True, encoding="utf-8")


def test_proyek_lengkap_lolos_semua(p):
    r = cli("cek", p.dir)
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads(r.stdout)["lolos"] is True
    assert "| G5 Redaksi | LOLOS |" in (p.dir / "build/gate-report.md").read_text(encoding="utf-8")


def test_gerbang_gagal_menghentikan_berikutnya(p):
    p.csv([(24, 50_000, 100)] * 9)
    r = cli("cek", p.dir)
    assert r.returncode == 1
    laporan = (p.dir / "build/gate-report.md").read_text(encoding="utf-8")
    assert "| G1 Niche | GAGAL |" in laporan and "| G2 Bukti | belum dicek |" in laporan


def test_sampai(p):
    (p.dir / "storyboard.json").unlink()
    assert cli("cek", p.dir, "--sampai", "G3").returncode == 0
    assert cli("cek", p.dir).returncode == 1


def test_folder_tidak_ada(tmp_path):
    r = cli("cek", tmp_path / "xx")
    assert r.returncode == 2 and "Traceback" not in r.stderr


# G0
@pytest.mark.parametrize("kolom", ["penonton", "alasan_tonton", "sumber_uang"])
@pytest.mark.parametrize("nilai", [None, "  "])
def test_g0_kosong(p, kolom, nilai):
    p.brief(**{kolom: nilai})
    gagal(p, "G0", kolom)


def test_g0_sumber_uang_di_luar_pilihan(p):
    p.brief(sumber_uang="iklan, donasi")
    gagal(p, "G0", "donasi")


def test_g0_channel_dan_mode(p):
    p.brief(channel="lain", mode="podcast")
    gagal(p, "G0", "channel")
    gagal(p, "G0", "mode")


def test_g0_channels_json_belum_ada(p):
    (p.root / "channels.json").unlink()
    gagal(p, "G0", "assets/channels.json")


@pytest.mark.parametrize("ubah,potongan", [
    ({"bahasa": '"><script>'}, "bahasa"), ({"bahasa": None}, "bahasa"), ({"warna_dasar": "biru"}, "warna_dasar"),
    ({"warna_dasar": "#FFFFFF"}, "terlalu terang"), ({"warna_aksen": None}, "warna_aksen"),
    ({"suara": ["robot"]}, "suara"), ({"suara": []}, "suara"), ({"gameplay": "ya"}, "gameplay"),
])
def test_g0_profil_tidak_sah(p, ubah, potongan):
    p.channels(**ubah)
    gagal(p, "G0", potongan)


def test_g0_peringatan_profil(p):
    p.channels(bahasa="ja", warna_aksen="#1E293B")
    hasil = p.hasil("G0")
    assert not hasil.gagal
    assert any("bahasa ja" in w for w in hasil.peringatan) and any("kontras" in w for w in hasil.peringatan)


def test_g0_tujuan(p):
    p.brief(tujuan="hobi")
    gagal(p, "G0", "tujuan")
    p.brief(tujuan="monetisasi", sumber_uang=None)
    gagal(p, "G0", "sumber_uang")
    p.brief(tujuan="umum", sumber_uang=None)
    lolos(p, "G0")


def test_tujuan_umum_tanpa_niche_dan_related_video(p):
    p.brief(tujuan="umum", sumber_uang=None, autocomplete="tidak")
    (p.dir / "lorong-sepi.csv").unlink()
    del p.sb["related_video"]
    p.simpan()
    r = cli("cek", p.dir)
    assert r.returncode == 0, r.stdout
    laporan = (p.dir / "build/gate-report.md").read_text(encoding="utf-8")
    assert "| G1 Niche | DILEWATI |" in laporan and "| G4 Keaslian | LOLOS |" in laporan


def test_tujuan_umum_tetap_butuh_bukti_dan_persetujuan(p):
    p.brief(tujuan="umum")
    path = p.dir / "naskah.md"
    path.write_text(path.read_text(encoding="utf-8").replace("lupa", "ingat"), encoding="utf-8")
    gagal(p, "G3", "berubah")
    (p.dir / "bukti/dashboard.png").unlink()
    gagal(p, "G2", "bukti/")


@pytest.mark.parametrize("kolom", ["kendala", "hasil", "pendapat"])
def test_g0_cerita(p, kolom):
    for mode in ("shorts", "longform"):
        p.brief(mode=mode, **{kolom: " "})
        gagal(p, "G0", kolom)
    p.brief(mode="demo", **{kolom: None})
    lolos(p, "G0")


def test_g0_yaml_rusak(p):
    p.tulis("brief.yaml", "a: [1")
    gagal(p, "G0", "brief.yaml")


# G1: (umur_bulan, subscriber, views)
TUA, KECIL, BIASA, BESAR = (13, 50_000, 1), (3, 9_999, 10_000), (3, 50_000, 1), (24, 100_001, 1)


@pytest.mark.parametrize("baris,ok", [
    ([TUA] * 5 + [BIASA] * 5, True),
    ([TUA] * 4 + [BIASA] * 6, False),
    ([(12, 50_000, 1)] * 10, False),
    ([KECIL] * 3 + [BIASA] * 7, True),
    ([KECIL] * 2 + [BIASA] * 8, False),
    ([(3, 9_999, 9_999)] * 10, False),
    ([(3, 10_000, 99_999)] * 10, False),
    ([BESAR] * 7 + [KECIL] * 3, False),  # gugur mengalahkan lolos
    ([BESAR] * 6 + [BIASA] * 4, True),
    ([(24, 100_000, 1)] * 10, True),
    ([TUA] * 9, False),
])
def test_g1(p, baris, ok):
    p.csv(baris)
    assert (p.hasil("G1").gagal == []) is ok


def test_g1_autocomplete(p):
    p.brief(autocomplete="tidak")
    gagal(p, "G1", "autocomplete")


def test_g1_csv_excel_indonesia(p):
    p.csv([(13, "50.000", "1.200")] * 10, ";")
    lolos(p, "G1")


@pytest.mark.parametrize("angka", ["10K", "12.5", "", "-3"])
def test_g1_angka_tidak_terbaca(p, angka):
    p.csv([TUA] * 9 + [(13, angka, 1)])
    gagal(p, "G1", "baris 11")


# G2
def test_g2_kosong(p):
    (p.dir / "bukti/dashboard.png").unlink()
    gagal(p, "G2", "bukti/")
    (p.dir / "bukti/.gitkeep").touch()
    (p.dir / "bukti/kosong.png").touch()
    gagal(p, "G2", "bukti/")


# G3
def test_g3_draft(p):
    p.tulis("naskah.md", (p.dir / "naskah.md").read_text(encoding="utf-8").replace("status: approved", "status: draft"))
    gagal(p, "G3", "belum disetujui")


def test_g3_berubah_setelah_disetujui(p):
    path = p.dir / "naskah.md"
    path.write_text(path.read_text(encoding="utf-8").replace("lupa", "ingat"), encoding="utf-8")
    gagal(p, "G3", "berubah")


def test_g3_status_ditulis_tangan_tanpa_sidik(p):
    import re
    path = p.dir / "naskah.md"
    path.write_text(re.sub(r"approved_sha256:.*\n", "", path.read_text(encoding="utf-8")), encoding="utf-8")
    gagal(p, "G3", "berubah")


def test_g3_akhir_baris_windows_tidak_menggugurkan(p):
    path = p.dir / "naskah.md"
    path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    lolos(p, "G3")


def test_g3_hanya_roma(p):
    with pytest.raises(gate.Gagal):
        gate.setujui(p.dir, "claude")


def test_g3_teks_dicek_sebelum_persetujuan(p):
    p.naskah("Sekarang", "Tanpa berlama-lama")
    gagal(p, "G3", "tanpa berlama-lama")


@pytest.mark.parametrize("narasi,potongan", [
    ("Ini bukan soal harga, tapi soal waktu.", "bukan X tapi Y"),
    ("Ini bukan proxy biasa, ini revolusi.", "bukan X tapi Y"),
    ("It's not a tool, it's a habit.", "bukan X tapi Y"),
    ("Hasilnya cepat, mudah, dan aman.", "tiga serangkai"),
    ("Saya buka log server. Saya cari baris merah. Saya ubah satu label. Saya jalankan ulang container. Saya buka lagi browser.",
     "panjang kalimat"),
])
def test_g3_pola_slop_jadi_peringatan(p, narasi, potongan):
    p.naskah("Sekarang cukup ketik *namanya*.", narasi)
    hasil = p.hasil("G3")
    assert not hasil.gagal and any(potongan in w for w in hasil.peringatan), hasil


@pytest.mark.parametrize("narasi", [
    "Saya kira DNS. [jeda] Ternyata bukan.",
    "Bukan DNS. Saya buang dua jam di situ, tapi lognya jelas.",
    "Saya buka log. Kosong. Lalu saya baca ulang semua label di file compose dari atas. Ketemu. Satu baris hilang.",
])
def test_g3_narasi_wajar(p, narasi):
    p.naskah("Sekarang cukup ketik *namanya*.", narasi)
    assert p.hasil("G3").peringatan == []


# G4
def isi_adegan(p, templates):
    """Ganti seluruh naskah dan storyboard dengan adegan bertemplate itu."""
    adegan = [f"## s{n:02}\nnarasi: Kalimat ke {'x' * n}.\nsuara: tts\n" for n in range(1, len(templates) + 1)]
    p.tulis("naskah.md", "---\nstatus: draft\n---\n" + "\n".join(adegan))
    gate.setujui(p.dir, "pemilik")
    p.sb["scenes"] = [{"id": f"s{n:02}", "template": t, "suara": "tts", "text": f"Kalimat ke {'x' * n}.",
                       "assets": ["bukti/dashboard.png"], "redact": [], "aman": True} for n, t in enumerate(templates, 1)]
    p.simpan()


def test_g4_kebanyakan_teks(p):
    isi_adegan(p, ["kinetic-text", "screenshot-zoom", "kinetic-text", "code"])
    lolos(p, "G4")  # tepat separuh
    isi_adegan(p, ["kinetic-text", "screenshot-zoom", "kinetic-text"])
    gagal(p, "G4", "2 dari 3 adegan")
    p.brief(mode="demo")
    p.sb["format"] = "demo"
    p.simpan()
    lolos(p, "G4")


def test_g4_resep_sama(p):
    resep = ["screenshot-zoom", "code", "terminal"]
    isi_adegan(p, resep)
    slug = ["a", "b", "c", "d"]
    for s in slug:
        isi = {"format": "shorts", "scenes": [{"template": t} for t in (resep if s in "ad" else resep[::-1])]}
        (p.root / "videos" / s).mkdir()
        (p.root / "videos" / s / "storyboard.json").write_text(json.dumps(isi), encoding="utf-8")

    def terbit(*slug):
        (p.root / "published.json").write_text(json.dumps([{"slug": s} for s in slug]), encoding="utf-8")
        hasil = p.hasil("G4")
        assert not hasil.gagal
        return [w for w in hasil.peringatan if "urutan template" in w]

    assert any("video d" in w for w in terbit(*slug))
    assert terbit("a", "b", "c", "b") == []  # yang sama sudah lebih lama dari 3 video terakhir
    assert terbit("traefik-homelab", "tidak-ada-foldernya") == []


@pytest.mark.parametrize("teks,potongan", [
    ("Port \u2014 lupa", "em dash"), ("Port \u2013 lupa", "en dash"),
    ("Port\u2026", "elipsis"), ("Port...", "elipsis"),
    ("dasar Goblok", "goblok"), ("Halo, guys", "halo guys"),
    ("You won\u2019t believe", "you won't believe"), ("unleashed", "unleash"),
])
def test_teks(teks, potongan):
    assert any(potongan in a for a in gate.periksa_teks(teks, "x"))


@pytest.mark.parametrize("teks", ["shell script di bash", "lihat https://x.id/a...b", "satu-dua"])
def test_teks_wajar(teks):
    assert gate.periksa_teks(teks, "x") == []


def test_g4_teks_judul(p):
    p.sb["judul"] = "Traefik \u2014 lengkap"
    p.simpan()
    gagal(p, "G4", "em dash")


def test_kata_diizinkan_jadi_peringatan(p):
    p.naskah("Sekarang", "Anjing saya")
    gagal(p, "G3", "anjing")
    p.brief(kata_diizinkan=["anjing"])
    hasil = p.hasil("G3")
    assert not hasil.gagal and any("anjing" in w for w in hasil.peringatan)


def test_g4_mirip(p):
    sama = {"slug": "lama", "judul": p.sb["judul"], "outline": p.sb["outline"]}
    terbit = p.root / "published.json"
    terbit.write_text(json.dumps([sama]), encoding="utf-8")
    gagal(p, "G4", "lama")
    terbit.write_text(json.dumps([{**sama, "slug": "traefik-homelab"}]), encoding="utf-8")
    lolos(p, "G4")  # video itu sendiri
    terbit.write_text("{rusak", encoding="utf-8")
    gagal(p, "G4", "published.json")


def test_jaccard_batas():
    assert gate.jaccard("a b c", "a b c d e") == pytest.approx(0.6)  # tepat 0,6 masih lolos


@pytest.mark.parametrize("url", [None, "", "https://youtu.be/XXXXXXXXXXX", "https://youtube.com/shorts/dQw4w9WgXcQ"])
def test_g4_related_video(p, url):
    p.sb["related_video"] = url
    p.simpan()
    gagal(p, "G4", "related_video")


def test_g4_tanpa_suara_di_luar_demo(p):
    p.sb["scenes"][0]["suara"] = "tanpa"
    p.simpan()
    gagal(p, "G4", "s01: tanpa suara")


def test_g4_demo_tanpa_suara_wajib_teks(p):
    p.brief(mode="demo")
    p.sb["format"] = "demo"
    p.sb["scenes"][1]["suara"] = "tanpa"
    p.simpan()
    gagal(p, "G4", "s02: tanpa suara wajib punya layar")


@pytest.mark.parametrize("sumber", [[], ["bukti/tidak-ada.png"], ["bukti/../brief.yaml"], ["https://contoh.id"]])
def test_g4_tanpa_bukti(p, sumber):
    p.sb["scenes"][0]["sumber"] = sumber
    p.simpan()
    gagal(p, "G4", "s01")


def test_g4_aset_dari_luar_bukti(p):
    p.tulis("stok.png", "x")
    p.sb["scenes"][1]["assets"].append("stok.png")
    p.simpan()
    gagal(p, "G4", "stok.png")


def test_g4_angka_tanpa_sumber(p):
    """Kartu kemasan boleh tanpa bukti, tetapi angkanya tetap butuh sumber."""
    p.naskah("Sekarang cukup ketik *namanya*.", "Hemat dua jam.")
    p.sb["scenes"][1].update(template="end-card", text="Hemat dua jam.", assets=[], redact=[])
    p.simpan()
    gagal(p, "G4", "s02: ada angka")
    p.sb["scenes"][1]["sumber"] = ["https://contoh.id/data"]
    p.simpan()
    gagal(p, "G4", "https://contoh.id/data belum dicatat")
    p.referensi("https://contoh.id/data")
    lolos(p, "G4")


def test_g4_teks_layar(p):
    def ganti(baru):
        s = p.sb["scenes"][0]
        p.naskah(f"layar: {s['layar']}", f"layar: {baru}")
        s["layar"] = baru
        p.simpan()

    ganti("satu kata lebih dari enam kata")
    lolos(p, "G4")
    ganti("satu kata lebih dari enam kata ya")
    gagal(p, "G4", "7 kata")
    ganti("Lupa port Jellyfin")
    gagal(p, "G4", "menyalin narasi")


def test_g4_gameplay_tts(p):
    p.brief(channel="game")
    p.sb["channel"] = "game"
    p.simpan()
    gagal(p, "G4", "s02: suara tts")


def test_g4_storyboard_menyimpang_dari_naskah(p):
    p.sb["scenes"][1]["text"] = "Kalimat yang tidak pernah disetujui."
    p.simpan()
    gagal(p, "G4", "s02: text berbeda")
    p.sb["scenes"].pop()
    p.simpan()
    gagal(p, "G4", "urutan adegan")


def test_g4_pembuka(p):
    p.naskah("Saya lupa port", "Halo, saya lupa port")
    p.sb["scenes"][0].update(text="Halo, saya lupa port Jellyfin terus.", template="title")
    p.simpan()
    gagal(p, "G4", "salam")
    gagal(p, "G4", "kartu kemasan")


@pytest.mark.parametrize("ubah,potongan", [
    ({"zoom": {"x": 0, "y": 0, "w": 9, "h": 9}}, None),  # format lama
    ({"zoom": [{}, {"pada": "ketik"}, {"pada": "namanya"}]}, None),
    ({"zoom": [{"pada": "cukup ketik"}]}, None),
    ({"zoom": [{}, {}]}, "wajib punya pada"),
    ({"zoom": [{}] * 4}, "1 sampai 3"),
    ({"zoom": "x"}, "1 sampai 3"),
    ({"zoom": [{"pada": "tidak ada"}]}, "tidak ada di text"),
    ({"zoom": [{"pada": "nama"}]}, "tidak ada di text"),  # harus kata utuh
    ({"zoom": [{"pada": "namanya"}, {"pada": "ketik"}]}, "urutan"),
    ({"template": "code", "sorot": [1, 2]}, None),
    ({"template": "code", "sorot": [1, {"baris": 2, "pada": "ketik", "nada": "benar"}]}, None),
    ({"template": "code", "sorot": [3]}, "di luar baris 1 sampai 2"),
    ({"template": "code", "baris": [2, 2], "sorot": [1]}, "di luar baris 2 sampai 2"),
    ({"template": "code", "sorot": 1}, "daftar"),
    ({"template": "code", "sorot": [1, {"baris": 1}]}, "berbeda-beda"),
    ({"template": "code", "sorot": [{"baris": 1, "nada": "merah"}]}, "nada"),
])
def test_g4_gerak(p, ubah, potongan):
    s = p.sb["scenes"][1]
    s.update(ubah)
    if s["template"] == "code":
        p.tulis("bukti/a.yml", "a\nb\n")
        s.update(assets=["bukti/a.yml"], redact=[])
    p.simpan()
    lolos(p, "G4") if potongan is None else gagal(p, "G4", potongan)


@pytest.mark.parametrize("efek,potongan", [
    ({"berkas": "bukti/klik.wav", "pada": "ketik"}, None),
    ({"berkas": "bukti/tidak-ada.wav", "pada": "ketik"}, "tidak-ada.wav"),
    ({"berkas": "music/pustaka.wav", "pada": "ketik"}, "di dalam bukti/"),
    ({"berkas": "bukti/klik.wav", "pada": "klik"}, "tidak ada di text"),
    ({"berkas": "bukti/klik.wav"}, "berkas dan pada"),
    ([{"berkas": "bukti/klik.wav", "pada": "ketik"}] * 2, "harus satu"),
])
def test_g4_efek(p, efek, potongan):
    p.tulis("bukti/klik.wav", "x")
    p.tulis("music/pustaka.wav", "x")
    p.sb["scenes"][1]["efek"] = efek
    p.simpan()
    lolos(p, "G4") if potongan is None else gagal(p, "G4", potongan)
    if potongan is None:
        p.brief(mode="longform")
        p.sb["format"] = "longform"
        p.simpan()
        gagal(p, "G4", "efek baru tersedia untuk shorts")


def test_g4_pada_harus_unik_dan_bersuara(p):
    p.naskah("Sekarang cukup ketik *namanya*.", "Ketik, lalu ketik lagi.")
    p.sb["scenes"][1].update(text="Ketik, lalu ketik lagi.", zoom=[{"pada": "ketik"}])
    p.simpan()
    gagal(p, "G4", "lebih dari sekali")
    p.sb["scenes"][1]["zoom"] = [{"pada": "ketik lagi"}]
    p.simpan()
    lolos(p, "G4")
    p.sb["scenes"][1]["suara"] = "tanpa"
    p.simpan()
    gagal(p, "G4", "hanya untuk adegan bersuara")


@pytest.mark.parametrize("isi", ["{", "[]", '{"scenes": ["x"]}', "{}"])
def test_g4_storyboard_rusak(p, isi):
    p.tulis("storyboard.json", isi)
    gagal(p, "G4", "storyboard")


# G5
@pytest.mark.parametrize("aman", [None, False, "true"])
def test_g5_tanpa_aman(p, aman):
    p.sb["scenes"][1]["aman"] = aman
    p.simpan()
    gagal(p, "G5", "s02: aman")


def test_g5_redact(p):
    s = p.sb["scenes"][1]
    s["redact"] = [{"x": 790, "y": 0, "w": 50, "h": 20}]
    p.simpan()
    gagal(p, "G5", "di luar gambar")
    s["redact"] = [{"x": 1, "y": 1, "w": 0, "h": 20}]
    p.simpan()
    gagal(p, "G5", "tidak sah")
    del s["redact"]
    p.simpan()
    gagal(p, "G5", "redact")


@pytest.mark.parametrize("isi,rahasia", [
    ("password: hunter2rahasia", True), ("key = AIzaSyA1234567890abcdefghijklmnopqrstuv", True),
    ("email: orang@perusahaan.co.id", True), ("DB_PASSWORD: ${DB_PASSWORD}", False),
    ("api_key: <disembunyikan>", False), ("image: traefik:v3", False),
])
def test_g5_rahasia_di_berkas_teks(p, isi, rahasia):
    p.tulis("bukti/config.yml", isi)
    p.sb["scenes"][1].update(template="code", assets=["bukti/config.yml"], redact=[])
    p.simpan()
    alasan = p.hasil("G5").gagal
    assert bool(alasan) is rahasia
    assert "hunter2" not in str(alasan)  # nilainya tidak boleh bocor ke laporan


def test_g5_demo(p):
    p.brief(mode="demo")
    gagal(p, "G5", "demo.yaml")
    p.tulis("demo.yaml", "steps:\n  - fill: {selector: '#password', text: abc}\n")
    gagal(p, "G5", "redact_selectors")
    gagal(p, "G5", "env")
    p.tulis("demo.yaml", "redact_selectors: []\nsteps:\n  - fill: {selector: '#password', env: DEMO_PASS}\n")
    lolos(p, "G5")
