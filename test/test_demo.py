"""Demo app contoh berisi data dummy. Butuh ffmpeg dan Chromium Playwright."""
import http.server
import subprocess
import threading

import pytest
import yaml
from PIL import Image

import demo_capture
import gate
import render
import validate
from test_render import suara
from test_validate import META

GAYA = """<meta name="viewport" content="width=device-width"><style>
body{font:15px system-ui,sans-serif;margin:0;background:#f6f7f9;color:#111827;display:flex;min-height:100vh}
nav{width:200px;background:#fff;border-right:1px solid #e5e7eb;padding:20px 12px}nav b{display:block;margin:0 8px 20px;color:#0f766e}
nav a{display:block;padding:8px;border-radius:6px;color:#374151;text-decoration:none}main{flex:1;padding:28px 36px}
header{display:flex;justify-content:space-between;align-items:center}h1{font-size:24px;margin:0 0 20px}
.kartu{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:18px 20px;margin-bottom:16px;max-width:520px}
.kartu small{color:#6b7280}.kartu p{font-size:26px;font-weight:700;margin:6px 0 0}
input,button,a.b{font:15px system-ui;padding:10px 12px;display:block;margin:10px 0;width:280px;box-sizing:border-box;border:1px solid #d1d5db;border-radius:8px}
button,a.b{background:#0f766e;color:#fff;border:0;text-decoration:none;text-align:center;width:auto;display:inline-block}
table{background:#fff;border:1px solid #e5e7eb;border-radius:10px;border-collapse:separate;width:520px}td{padding:10px 16px;border-bottom:1px solid #f0f1f3}
.user-email{color:#6b7280}</style>"""
MENU_KIRI = "<nav><b>Koperasi Contoh</b><a href='/dashboard'>Ringkasan</a><a href='/laporan'>Laporan</a><a>Anggota</a></nav>"
HALAMAN = {
    "/login": "<title>Masuk</title><main><div class='kartu'><h1>Masuk</h1><form action='/dashboard'><input id='email' placeholder='Email'>"
              "<input id='password' type='password' placeholder='Kata sandi'><button type='submit'>Masuk</button></form></div></main>",
    "/dashboard": "<title>Ringkasan · Koperasi Contoh</title>" + MENU_KIRI + "<main><header><h1>Ringkasan</h1><span class='user-email'>budi@contoh.test</span></header>"
                  "<div class='kartu'><small>Total simpanan</small><p>Rp 4.250.000</p></div><a class='b' href='/laporan'>Buka laporan</a></main>",
    "/laporan": "<title>Laporan · Koperasi Contoh</title>" + MENU_KIRI + "<main><h1>Laporan simpanan</h1><table>"
                + "".join(f"<tr><td>Anggota {i}<td>Rp {i}00.000" for i in range(1, 9)) + "</table></main>",
}


@pytest.fixture
def app():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            isi = HALAMAN.get(self.path.split("?")[0])
            self.send_response(200 if isi else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((GAYA + (isi or "")).encode())

        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()


@pytest.fixture
def demo(p, app, monkeypatch):
    monkeypatch.setenv("DEMO_USER", "budi@contoh.test")
    monkeypatch.setenv("DEMO_PASS", "rahasia-sekali")
    p.brief(mode="demo")
    p.tulis("naskah.md", "---\nstatus: draft\n---\n\n## s01\nlayar: Simpanan anggota langsung terjumlah.\nsuara: tanpa\n\n"
            "## s02\nlayar: Laporan keluar tanpa hitung manual.\nsuara: tanpa\n")
    gate.setujui(p.dir, "pemilik")
    p.sb["format"] = "demo"
    p.sb["scenes"] = [{"id": i, "template": "demo-clip", "suara": "tanpa", "text": "", "layar": t}
                      for i, t in (("s01", "Simpanan anggota langsung terjumlah."), ("s02", "Laporan keluar tanpa hitung manual."))]
    p.simpan()
    p.yaml = {"base_url": app, "nama_aplikasi": "Koperasi Contoh", "viewport": {"width": 1280, "height": 720}, "login": {"user_env": "DEMO_USER", "pass_env": "DEMO_PASS"},
              "redact_selectors": [".user-email"], "steps": [
                  {"goto": "/login"}, {"fill": {"selector": "#email", "env": "DEMO_USER"}},
                  {"fill": {"selector": "#password", "env": "DEMO_PASS"}}, {"click": "button[type=submit]"},
                  {"note": "Simpanan anggota langsung terjumlah."}, {"click": "a[href='/laporan']"},
                  {"note": "Laporan keluar tanpa hitung manual."}, {"click": "tr:last-child td"}, {"pause": 0.3}]}

    def setel(setujui=True, **ubah):
        p.yaml.update(ubah)
        p.tulis("demo.yaml", yaml.safe_dump(p.yaml))
        if setujui:
            gate.setujui_tahap(p.dir, "demo", "pemilik")

    p.setel = setel
    setel()
    return p


def gagal(demo, potongan):
    with pytest.raises(gate.Gagal, match=potongan) as e:
        demo_capture.rekam(demo.dir)
    assert "rahasia-sekali" not in str(e.value)
    assert not list((demo.dir / "build").glob("*.mp4"))


def pita_subtitle(im, nama):
    """Pita berwarna rata, teksnya putih, rata tengah, dan tidak menyentuh tepi."""
    f = demo_capture.FORMAT[nama]
    pita = im.crop(f["pita"]).convert("L")
    kiri, atas, kanan, bawah = pita.point(lambda v: 255 if v > 60 else 0).getbbox()
    return (abs((kiri + kanan) / 2 - f["teks"][0]) < 12 and min(kiri, atas, pita.width - kanan, pita.height - bawah) > 8
            and pita.getextrema()[1] > 240)


def test_baris_subtitle():
    pecah = demo_capture.pecah_seimbang
    assert pecah("Isi judulnya, pilih Email, lalu tulis pesannya.", 26) == ["Isi judulnya, pilih Email,", "lalu tulis pesannya."]
    assert pecah("Dua orang belum punya alamat email.", 42) == ["Dua orang belum punya alamat email."]
    for kalimat in ("Panel ini memberi tahu siapa saja yang tidak akan menerima pesannya.", "Lengkapi dulu kontaknya, atau tetap kirim ke yang lain."):
        baris = pecah(kalimat, 26)
        assert " ".join(baris) == kalimat and all(len(b) <= 26 and " " in b for b in baris)
    assert pecah("Pertanggungjawabankeuanganbulanan selesai.", 20)[0] == "Pertanggungjawabankeuanganbulanan"  # kata yang terlalu panjang tidak hilang


def test_bidikan_vertikal():
    f, k = demo_capture.FORMAT["demo-vertikal"], 2.4
    bw, bh, lw, atas, maks = 450 * k, 600 * k, 1280 * k, 102 * k, 560 * k

    def tepi(kotak, baca):
        cx, cy = demo_capture.bidik(f, (kotak, baca), k, atas, bw, bh, lw, maks)
        return (cx - bw / 2) / k, (cy - bh / 2) / k - 102  # kiri dan atas potongan, dalam px halaman
    assert 300 < tepi((330, 200, 900, 40), (330, 220))[0] < 330  # kolom lebar: dari tepi kirinya
    kiri, _ = tepi((330, 200, 900, 40), (1100, 220))  # tulisan panjang: ujungnya ikut terlihat
    assert kiri < 1100 < kiri + 450
    assert abs(tepi((600, 200, 100, 40), None)[0] - (650 - 225)) < 1  # tombol: tetap di tengah
    _, y = tepi((600, 430, 100, 28), None)  # tombol paling bawah: di atas area tombol platform
    assert 444 - y <= 0.5 * 600


ISIAN_LEBAR = """<title>Formulir</title><style>main input{width:100%;color:#f0f}.ed{position:relative;border:1px solid #999;height:110px;overflow:hidden;color:#0a0;background:#fff}
.ed div{overflow:hidden;position:absolute;width:3px;height:0;top:8px;left:4px}.ed textarea{position:absolute;bottom:-1em;padding:0;width:1000px;height:1em;outline:none}</style>""" + MENU_KIRI + """
<main><h1>Formulir</h1><label>Judul</label><input id=judul><label>Catatan</label><input id=catatan><label>Pesan</label>
<div class=ed><div><textarea id=pesan></textarea></div><span id=isi></span></div><script>
pesan.oninput = () => { isi.textContent = pesan.value; pesan.parentElement.style.left = isi.offsetWidth + 'px'; };</script></main>"""


@pytest.mark.render
def test_tulisan_isian_terlihat_di_vertikal(demo, monkeypatch):
    """Kolom selebar halaman, tulisan yang lebih panjang dari potongan, dan editor bertextarea tersembunyi (CodeMirror)."""
    monkeypatch.setitem(HALAMAN, "/laporan", ISIAN_LEBAR)
    rekaman = {}
    asli = demo_capture.rekam_satu
    monkeypatch.setattr(demo_capture, "rekam_satu", lambda *a: rekaman.setdefault("r", asli(*a)))
    panjang = "Catatan rapat pengurus yang sengaja dibuat panjang supaya melewati lebar potongan"
    demo.setel(redact_selectors=[], steps=[*demo.yaml["steps"][:6], {"fill": {"selector": "#judul", "text": "Jadwal gajian"}}, {"pause": 0.8},
               {"note": "Laporan keluar tanpa hitung manual."}, {"fill": {"selector": "#pesan", "text": "Gaji cair Rabu"}}, {"pause": 0.8},
               {"fill": {"selector": "#catatan", "text": panjang}}, {"pause": 0.8}])
    demo_capture.rekam(demo.dir)
    r, build = rekaman["r"], demo.dir / "build"
    akhir = {}  # aksi terakhir tiap kolom, menurut tinggi kotaknya di halaman
    for _, selesai, kotak, _ in r["aksi"][-(len(panjang.split()) + 20):]:
        akhir[round(kotak[1])] = selesai

    def tinta(detik, warna):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{detik - r['mulai'][0]:.2f}", "-i", str(build / "demo-vertikal.mp4"), "-frames:v", "1", str(build / "i.png")], check=True)
        with Image.open(build / "i.png") as im:
            im = im.convert("RGB").crop((0, 480, 1080, 1248))
            tutup = Image.frombytes("L", im.size, bytes(255 if warna(*c) else 0 for c in zip(*[iter(im.tobytes())] * 3)))
        return tutup.getbbox()

    ungu, hijau = (lambda a, b, c: a > 180 and b < 110 and c > 180), (lambda a, b, c: b > 120 and a < 90 and c < 90)
    judul, catatan, pesan = (akhir[y] for y in sorted(y for y in akhir if any(kotak[2] > 700 and round(kotak[1]) == y for *_, kotak, _ in r["aksi"])))
    x0, _, x1, _ = tinta(judul + 0.6, ungu)
    assert 20 < x0 < 250 and x1 - x0 > 150 and x1 < 1060  # utuh dari huruf pertama
    x0, _, x1, _ = tinta(pesan + 0.6, hijau)
    assert 0 < x0 < 250 and x1 - x0 > 150 and x1 < 1060
    x0, _, x1, _ = tinta(catatan + 0.6, ungu)
    assert 700 < x1 < 1060  # ujung tulisan yang panjang


def test_skenario_ditolak_sebelum_browser_dibuka(demo, monkeypatch):
    monkeypatch.setattr(demo_capture, "sync_playwright", None)  # meledak kalau sampai dipanggil
    langkah = demo.yaml["steps"]
    demo.setel(steps=[x for x in langkah if x.get("note") != "Laporan keluar tanpa hitung manual."])
    gagal(demo, "note")
    demo.setel(steps=[{"goto": "https://contoh.id/"}, *langkah])
    gagal(demo, "base_url")
    demo.setel(steps=[{"klik": "x"}, *langkah])
    gagal(demo, "langkah 1")
    demo.setel(setujui=False, steps=langkah, base_url=demo.yaml["base_url"] + "/")
    gagal(demo, "demo")
    demo.setel()
    monkeypatch.setenv("DEMO_PASS", "")
    gagal(demo, "DEMO_PASS")


@pytest.mark.render
def test_elemen_dan_sensor_tidak_ditemukan(demo, monkeypatch):
    monkeypatch.setattr(demo_capture, "BATAS", 1)
    langkah = demo.yaml["steps"]
    demo.setel(steps=[*langkah[:5], {"click": "#tidak-ada"}, *langkah[6:]])
    gagal(demo, "langkah 6: click #tidak-ada tidak ditemukan")
    demo.setel(steps=langkah, redact_selectors=[".user-email", "#api-key"])
    gagal(demo, "#api-key")
    demo.setel(redact_selectors=["..rusak"])
    gagal(demo, "rusak")


@pytest.mark.render
def test_sensor_membatalkan_rekaman(demo, monkeypatch):
    langkah = demo.yaml["steps"]
    demo.setel(sensor_kolom=["Nama Anggota"])
    gagal(demo, "Nama Anggota")
    # halaman yang membuang penutupnya, saat jeda sebelum rekaman selesai
    monkeypatch.setitem(HALAMAN, "/laporan", HALAMAN["/laporan"] + "<p>ani@contoh.test</p><script>setTimeout(() => { document.adoptedStyleSheets = []; }, 700)</script>")
    demo.setel(sensor_kolom=[], steps=langkah)
    gagal(demo, "sensor.*email")


@pytest.mark.render
def test_sensor_bilah_dan_ketikan(demo, monkeypatch):
    """Judul tab, alamat, dan teks yang sedang diketik ikut ditutup. Laporannya hanya jumlah."""
    monkeypatch.setitem(HALAMAN, "/laporan/ani@contoh.test", "<title>Profil ani@contoh.test</title><input id='cari'>")
    dilihat = []
    asli = demo_capture.bilah
    monkeypatch.setattr(demo_capture, "bilah", lambda r, lebar, tab: dilihat.append(tab) or asli(r, lebar, tab))
    demo.setel(sensor_kolom=[], steps=[*demo.yaml["steps"][:6], {"goto": "/laporan/ani@contoh.test"},
               {"fill": {"selector": "#cari", "text": "0812-3456-7890"}}, {"note": "Laporan keluar tanpa hitung manual."}, {"pause": 0.3}])
    hasil = demo_capture.rekam(demo.dir)
    assert any("Profil" in j for _, j in dilihat) and "contoh.test" not in str(dilihat)
    assert hasil["sensor"]["email"] == 2 and hasil["sensor"]["nomor HP"] == 1
    assert "contoh.test" not in str(hasil) and "3456" not in str(hasil)


@pytest.mark.render
def test_demo_sampai_lolos_g6(demo):
    """Syarat selesai Fase 5."""
    hasil = demo_capture.rekam(demo.dir)
    build, out = demo.dir / "build", demo.dir / "out"
    assert all(3 < t < 20 for t in hasil["detik"].values())
    # frame awal dashboard: desktop macOS (bilah menu terang, Dock), subtitle di pita di bawahnya,
    # sensor buram (bukan teks, bukan hitam) di kanan atas aplikasi, dan login tidak ikut
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.3", "-i", str(build / "demo.mp4"), "-frames:v", "1", str(build / "f.png")], check=True)
    with Image.open(build / "f.png") as im:
        im = im.convert("RGB")
        assert min(im.getpixel((960, 18))) > 200
        assert im.getpixel((60, 925))[2] > im.getpixel((60, 925))[0] + 20  # wallpaper biru di bawah Dock
        assert pita_subtitle(im, 'demo')
        kanan = im.crop((1650, 200, 1900, 260)).getcolors(250 * 60)
        assert min(min(c) for _, c in kanan) > 90 and sum(n for n, c in kanan if max(c) < 225) > 1500
    # akhir video vertikal: baris terakhir tabel diklik di bagian bawah, tetap di atas tombol platform (y 1248)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.2", "-i", str(build / "demo-vertikal.mp4"), "-frames:v", "1", str(build / "v.png")], check=True)
    with Image.open(build / "v.png") as im:
        im = im.convert("RGB")
        assert pita_subtitle(im, 'demo-vertikal') and min(im.getpixel((540, 1190))) > 200
    with pytest.raises(gate.Gagal, match="P2"):
        demo_capture.penuh(demo.dir)
    gate.setujui_tahap(demo.dir, "pratinjau", "pemilik")
    demo_capture.penuh(demo.dir)
    (out / "metadata.md").write_text(META, encoding="utf-8")
    (out / "checklist-upload.md").write_text("x", encoding="utf-8")
    assert validate.periksa(demo.dir).gagal == []


@pytest.mark.render
def test_demo_bernarasi(demo):
    demo.tulis("naskah.md", (demo.dir / "naskah.md").read_text(encoding="utf-8").replace("suara: tanpa", "narasi: Semua simpanan sudah terjumlah sendiri.\nsuara: rekaman", 1))
    gate.setujui(demo.dir, "pemilik")
    demo.sb["scenes"][0].update(suara="rekaman", text="Semua simpanan sudah terjumlah sendiri.")
    demo.simpan()
    suara(demo.dir / "audio/s01.wav", [(4, 1)])
    with pytest.raises(gate.Gagal, match="P1"):
        demo_capture.rekam(demo.dir)
    render.audio(demo.dir)
    gate.setujui_tahap(demo.dir, "audio", "pemilik")
    demo_capture.rekam(demo.dir)
    for nama in ("demo", "demo-vertikal"):
        f = demo.dir / "build" / f"{nama}.mp4"
        assert validate.cek_video(f, "demo", False) == []
