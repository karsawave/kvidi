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
def test_demo_sampai_lolos_g6(demo):
    """Syarat selesai Fase 5."""
    hasil = demo_capture.rekam(demo.dir)
    build, out = demo.dir / "build", demo.dir / "out"
    assert all(3 < t < 20 for t in hasil["detik"].values())
    # frame awal dashboard: desktop macOS (bilah menu terang, Dock di bawah), subtitle di bawah,
    # kotak sensor hitam pekat di kanan atas aplikasi, dan login tidak ikut
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.3", "-i", str(build / "demo.mp4"), "-frames:v", "1", str(build / "f.png")], check=True)
    with Image.open(build / "f.png") as im:
        im = im.convert("RGB")
        assert min(im.getpixel((960, 18))) > 200
        assert im.getpixel((60, 1060))[2] > im.getpixel((60, 1060))[0] + 20  # wallpaper biru di bawah Dock
        assert max(im.getpixel((960, 935))) < 90  # kotak subtitle
        kanan = im.crop((1650, 200, 1900, 260))
        assert sum(n for n, c in kanan.getcolors(250 * 60) if max(c) < 24) > 2000
    # akhir video vertikal: baris terakhir tabel diklik di bagian bawah, jadi subtitle pindah ke atas
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.2", "-i", str(build / "demo-vertikal.mp4"), "-frames:v", "1", str(build / "v.png")], check=True)
    with Image.open(build / "v.png") as im:
        im = im.convert("RGB")
        assert max(im.getpixel((450, 330))) < 90 and max(im.getpixel((450, 1200))) > 150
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
