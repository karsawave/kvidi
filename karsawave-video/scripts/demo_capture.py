# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "pillow>=10", "playwright==1.66.1"]
# ///
"""Rekam demo aplikasi dari demo.yaml, versi 1920x1080 dan 1080x1920.

  uv run scripts/demo_capture.py rekam videos/<slug>   build/demo.mp4 dan build/demo-vertikal.mp4, lalu P2
  uv run scripts/demo_capture.py penuh videos/<slug>   salin ke out/ setelah P2

Sebelum rekam: demo.yaml disetujui (gate.py setujui --tahap demo), dan P1 kalau ada narasi.
Pemasangan browser, sekali saja: uv run --with playwright==1.66.1 playwright install chromium
Tiap "note" memulai satu adegan. Langkah sebelum note pertama, misalnya login, tidak masuk video.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import base64
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Error, TimeoutError as WaktuHabis, sync_playwright

from gate import REF, Gagal, baca, baca_json, baca_yaml, kata, sidik_berkas
from render import (FPS, MAKS_DETIK, SKILL, catat_sidik, ff, lingkungan, master, susun, susun_caption, tulis_audio,
                    wajib_disetujui)
from validate import probe

LANGKAH = {"goto", "fill", "click", "press", "scroll", "pause", "note"}
BATAS = 10  # detik menunggu elemen
# Satu rekaman disusun jadi desktop macOS penuh: bilah menu, browser yang dimaksimalkan, Dock.
# Subtitle di atas gambar: bawah (y = tepi bawah kotak) atau atas (y = tepi atas) kalau aksi ada di bawah.
# Horizontal memperbesar ke aksi (zoom). Vertikal memotong selebar `potong` px halaman dan ikut aksi.
FORMAT = {
    "demo": dict(video=(1920, 1080), layar=(0, 0, 1920, 1080), bawah=951, atas=177, tengah=960, huruf=40, kolom=48, zoom=1.6, halus=0.2),
    "demo-vertikal": dict(video=(1080, 1920), layar=(0, 0, 1080, 1920), bawah=1240, atas=300, tengah=450, huruf=46, kolom=22, potong=450, halus=0.1),
}
MENU, TAB, ALAMAT, DOCK = 24, 38, 40, 70  # tinggi, dalam px halaman
ZOOM = FORMAT["demo"]["zoom"]
HARI, BULAN = "Sen Sel Rab Kam Jum Sab Min".split(), "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()

# Dipasang sebelum halaman digambar, di semua frame. Filter menghitamkan seluruh isi elemen, termasuk gambar.
# Kursor: panah ala macOS (titik tajam = posisi mouse) dan riak kecil saat klik.
PASANG = """([selectors, aksen]) => {
  const sheet = new CSSStyleSheet();
  for (const s of selectors) sheet.insertRule(`${s} { background: #000 !important; filter: brightness(0) !important; opacity: 1 !important; }`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  if (window !== window.top) return;
  const c = document.createElement("div");
  c.innerHTML = '<svg width="22" height="32" viewBox="0 0 22 32"><path d="M2 2v24l6-6 4.5 10 4-1.8-4.4-9.8H20z" fill="#000" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>';
  c.style.cssText = "position:fixed;left:-2px;top:-2px;pointer-events:none;z-index:2147483647;display:none;filter:drop-shadow(0 1px 2px rgba(0,0,0,.4))";
  const pasang = (x) => { if (!x.isConnected) document.documentElement.appendChild(x); };
  addEventListener("mousemove", (e) => {
    pasang(c);
    c.style.display = "block";
    c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
  }, true);
  addEventListener("mousedown", (e) => {
    const r = document.createElement("div");
    r.style.cssText = `position:fixed;left:${e.clientX - 18}px;top:${e.clientY - 18}px;width:36px;height:36px;border-radius:50%;` +
      `background:${aksen};opacity:.45;pointer-events:none;z-index:2147483646;transition:transform .45s ease-out,opacity .45s ease-out;transform:scale(.3)`;
    pasang(r);
    requestAnimationFrame(() => requestAnimationFrame(() => { r.style.transform = "scale(1.4)"; r.style.opacity = "0"; }));
    setTimeout(() => r.remove(), 600);
  }, true);
}"""
CEK_SENSOR = """(s) => { const e = [...document.querySelectorAll(s)];
  return [e.length, e.every((x) => getComputedStyle(x).filter === "brightness(0)")]; }"""


# ---------- skenario ----------
def baca_skenario(d, scenes):
    """Validasi penuh sebelum browser dibuka."""
    s = baca_yaml(baca(d / "demo.yaml"), "demo.yaml")
    dasar = urllib.parse.urlsplit(str(s.get("base_url") or ""))
    if dasar.scheme not in {"http", "https"} or not dasar.hostname:
        raise Gagal("demo.yaml: base_url harus URL http")
    lebar = (s.get("viewport") or {}).get("width", 1280)
    if type(lebar) is not int or not 960 <= lebar <= 1920:
        raise Gagal("demo.yaml: viewport.width harus 960 sampai 1920. 1280 paling mudah dibaca")
    if not isinstance(s.get("nama_aplikasi", ""), str) or len(s.get("nama_aplikasi", "")) > 40:
        raise Gagal("demo.yaml: nama_aplikasi berupa teks, maksimal 40 karakter")
    note, env = [], set((s.get("login") or {}).values())
    for n, langkah in enumerate(s.get("steps") or [], 1):
        if not isinstance(langkah, dict) or len(langkah) != 1 or not LANGKAH & set(langkah):
            raise Gagal(f"demo.yaml langkah {n}: harus satu dari {', '.join(sorted(LANGKAH))}")
        (jenis, isi), = langkah.items()
        if jenis == "fill":
            if not isinstance(isi, dict) or not isi.get("selector") or not (isi.get("env") or isi.get("text")):
                raise Gagal(f"demo.yaml langkah {n}: fill butuh selector, dan env atau text")
            env |= {isi["env"]} if isi.get("env") else set()
        elif jenis == "pause" and (type(isi) not in (int, float) or not 0 <= isi <= 10):
            raise Gagal(f"demo.yaml langkah {n}: pause 0 sampai 10 detik")
        elif jenis == "goto" and urllib.parse.urlsplit(urllib.parse.urljoin(s["base_url"], str(isi))).netloc != dasar.netloc:
            raise Gagal(f"demo.yaml langkah {n}: goto tidak boleh keluar dari base_url")
        elif jenis == "note":
            note.append(str(isi))
    if kosong := sorted(e for e in env if not os.environ.get(str(e))):
        raise Gagal(f"environment variable kosong: {', '.join(map(str, kosong))}")
    if any(x.get("template") != "demo-clip" for x in scenes):
        raise Gagal("storyboard.json: mode demo hanya memakai template demo-clip")
    if [kata(x) for x in note] != [kata(x.get("layar")) for x in scenes]:
        raise Gagal("tiap note di demo.yaml harus sama dengan layar adegan di storyboard.json, dengan urutan yang sama")
    s["lebar"] = lebar
    return s


# ---------- rekam ----------
class Perekam:
    def __init__(self, halaman, cdp, folder, skenario, minimal):
        self.h, self.folder, self.s, self.minimal = halaman, folder, skenario, minimal
        self.frame, self.aksi, self.mulai = [], [], []  # [(waktu, berkas)], [(awal, akhir, kotak)], waktu tiap note
        self.terlihat, self.posisi = set(), (0, 0)
        self.alamat, self.judul = [(0, "/")], {}  # [(waktu, path)] dan {path: judul} untuk tab dan bilah alamat
        halaman.on("framenavigated", lambda fr: fr == halaman.main_frame and self.alamat.append(
            (time.time(), urllib.parse.urlsplit(fr.url).path or "/")))  # host disembunyikan

        def terima(e):
            f = folder / f"{len(self.frame):06d}.jpg"
            f.write_bytes(base64.b64decode(e["data"]))
            self.frame.append((e["metadata"]["timestamp"], f))
            cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})

        cdp.on("Page.screencastFrame", terima)
        cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 4096, "maxHeight": 4096})

    def tunggu(self, detik):
        if detik > 0:
            self.h.wait_for_timeout(detik * 1000)  # bukan time.sleep, supaya frame tetap diterima

    def tutup_adegan(self):
        """Adegan minimal sepanjang narasi atau waktu bacanya."""
        if self.mulai:
            self.tunggu(self.mulai[-1] + self.minimal[len(self.mulai) - 1] + 0.05 - time.time())

    def arahkan(self, selector):
        e = self.h.locator(selector).first
        e.wait_for(state="visible", timeout=BATAS * 1000)
        e.scroll_into_view_if_needed(timeout=BATAS * 1000)
        k = e.bounding_box()
        x0, y0 = self.posisi
        x1, y1 = k["x"] + k["width"] / 2, k["y"] + k["height"] / 2
        for i in range(1, 19):
            p = i / 18
            p = p * p * (3 - 2 * p)
            self.h.mouse.move(x0 + (x1 - x0) * p, y0 + (y1 - y0) * p)
            self.tunggu(0.016)
        self.posisi = (x1, y1)
        return e, (k["x"], k["y"], k["width"], k["height"])

    def jalankan(self, jenis, isi):
        awal = time.time()
        if jenis == "note":
            self.tutup_adegan()
            self.mulai.append(time.time())
            self.tunggu(1.0)  # penonton membaca dulu, baru ada aksi
        elif jenis == "goto":
            self.h.goto(urllib.parse.urljoin(self.s["base_url"], str(isi)), timeout=30_000)
        elif jenis == "pause":
            self.tunggu(isi)
        elif jenis == "press":
            self.h.keyboard.press(str(isi))
        elif jenis == "scroll":
            self.h.locator(str(isi)).first.wait_for(state="attached", timeout=BATAS * 1000)
            self.h.locator(str(isi)).first.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
            self.tunggu(0.8)
            if k := self.h.locator(str(isi)).first.bounding_box():  # potongan vertikal ikut ke sini
                self.aksi.append((awal, time.time(), (k["x"], k["y"], k["width"], k["height"])))
        else:
            e, kotak = self.arahkan(isi["selector"] if jenis == "fill" else str(isi))
            if jenis == "click":
                self.h.mouse.down()
                self.tunggu(0.12)
                self.h.mouse.up()
                self.tunggu(0.4)
            else:
                e.fill("")
                e.press_sequentially(os.environ[isi["env"]] if isi.get("env") else str(isi["text"]), delay=80)
            self.aksi.append((awal, time.time(), kotak))
        self.cek_sensor()
        self.judul[self.alamat[-1][1]] = self.h.title()

    def cek_sensor(self):
        self.h.wait_for_load_state("domcontentloaded")
        for s in self.s["sensor"]:
            for f in self.h.frames:
                try:
                    jumlah, tertutup = f.evaluate(CEK_SENSOR, s)
                except Error as e:
                    if "not a valid selector" in str(e):
                        raise Gagal(f"demo.yaml: selector {s} tidak sah") from None
                    if f.is_detached() or "context was destroyed" in str(e):
                        continue
                    raise
                if not tertutup:
                    raise Gagal(f"sensor {s} tidak menutup elemennya, rekaman dibatalkan")
                if jumlah:
                    self.terlihat.add(s)


def rekam_satu(p, skenario, minimal, aksen, folder):
    """Satu rekaman untuk kedua format. Kerapatan tinggi supaya zoom dan potongan vertikal tetap tajam."""
    x0, y0, x1, y1 = FORMAT["demo"]["layar"]
    lebar = skenario["lebar"]
    rapat = (x1 - x0) / lebar * ZOOM
    tinggi = round((y1 - y0) * lebar / (x1 - x0)) - MENU - TAB - ALAMAT - DOCK
    nama = "rekaman"
    try:
        # Perekam CDP mengabaikan device_scale_factor milik Playwright, jadi kerapatan diatur dari browser-nya.
        browser = p.chromium.launch(env=lingkungan(), args=[f"--force-device-scale-factor={rapat}", f"--window-size={lebar},{tinggi}", "--hide-scrollbars"])
    except Error as e:
        raise Gagal(f"Chromium tidak bisa dibuka. Pasang dengan: uv run --with playwright==1.66.1 playwright install chromium ({str(e)[:120]})") from None
    try:
        konteks = browser.new_context(no_viewport=True)
        konteks.add_init_script(f"({PASANG})({json.dumps([skenario['sensor'], aksen])})")
        h = konteks.new_page()
        if h.evaluate("innerWidth") != lebar:
            raise Gagal(f"{nama}: ukuran browser tidak sesuai")
        r = Perekam(h, konteks.new_cdp_session(h), folder, skenario, minimal)
        for n, langkah in enumerate(skenario["steps"], 1):
            (jenis, isi), = langkah.items()
            try:
                r.jalankan(jenis, isi)
            except WaktuHabis:
                target = isi["selector"] if jenis == "fill" else isi
                raise Gagal(f"{nama}, langkah {n}: {jenis} {target} tidak ditemukan dalam {BATAS} detik") from None
            except Error as e:
                raise Gagal(f"{nama}, langkah {n}: {jenis} gagal, {tanpa_rahasia(skenario, str(e).splitlines()[0])}") from None
        r.tutup_adegan()
        r.tunggu(1.5)  # hasil akhir ditahan supaya sempat dibaca
        selesai = time.time()
        if kurang := [s for s in skenario["redact_selectors"] if s not in r.terlihat]:
            raise Gagal(f"{nama}: selector redaksi tidak ditemukan di halaman mana pun: {', '.join(kurang)}")
    finally:
        browser.close()
    return {"frame": r.frame, "aksi": r.aksi, "mulai": r.mulai, "selesai": selesai, "lebar": lebar, "tinggi": tinggi,
            "rapat": rapat, "alamat": [(w, (p, r.judul.get(p, ""))) for w, p in r.alamat], "aksen": aksen, "jam": (lambda w: f"{HARI[w.tm_wday]} {w.tm_mday} {BULAN[w.tm_mon - 1]} {w.tm_hour:02d}.{w.tm_min:02d}")(time.localtime()), "nama": skenario.get("nama_aplikasi") or ""}


def tanpa_rahasia(skenario, teks):
    nama = {x["fill"].get("env") for x in skenario["steps"] if "fill" in x} - {None}
    for n in nama:
        teks = teks.replace(os.environ.get(n) or "\0", "***")
    return teks


# ---------- susun video ----------
def gambar_teks(f, teks):
    """Subtitle: teks putih tebal di kotak hitam transparan bersudut bulat."""
    font, tinggi_baris = huruf(f["huruf"], 650), f["huruf"] * 1.3
    baris = teks.split("\n")
    lebar = max(font.getlength(b) for b in baris)
    px, py = f["huruf"] * 0.6, f["huruf"] * 0.35
    im = Image.new("RGBA", (round(lebar + 2 * px), round(len(baris) * tinggi_baris + 2 * py)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=f["huruf"] * 0.35, fill=(10, 12, 16, 190))
    for i, b in enumerate(baris):
        d.text((im.width / 2, py + (i + 0.5) * tinggi_baris), b, font=font, fill="#ffffff", anchor="mm")
    return im


def potongan_teks(f, scenes, adegan, batas):
    """[(frame mulai, teks)]. Adegan bernarasi menampilkan caption, adegan hening menampilkan note."""
    hasil = []
    for s, a, (awal, akhir) in zip(scenes, adegan, batas):
        if a["berkas"]:
            isi = susun_caption(" ".join(s["text"].replace("*", "").split()), a["bagian"], (akhir - awal) / FPS, f["kolom"])
        else:
            isi = susun_caption(s["layar"], [(0, 1)], (akhir - awal) / FPS, f["kolom"])
            if len(isi) > 1:
                raise Gagal(f"{s['id']}: layar terlalu panjang untuk 2 baris x {f['kolom']} karakter")
        hasil += [(awal + round(c["mulai"] * FPS), c["teks"]) for c in isi]
    return hasil


def huruf(ukuran, tebal=500):
    font = ImageFont.truetype(str(SKILL / "assets/fonts/Inter.ttf"), round(ukuran))
    font.set_variation_by_axes([min(ukuran, 32), tebal] if len(font.get_variation_axes()) == 2 else [tebal])
    return font


def bilah(r, lebar_px, tab):
    """Bilah menu macOS dan browser (tab, navigasi, alamat tanpa host). Tanpa logo atau nama merek."""
    k, (path, judul) = r["rapat"], tab
    im = Image.new("RGB", (lebar_px, round((MENU + TAB + ALAMAT) * k)), "#dfe1e5")
    d = ImageDraw.Draw(im)
    kecil, tebal = huruf(13 * k), huruf(13 * k, 700)
    # bilah menu
    d.rectangle((0, 0, lebar_px, MENU * k), fill="#e9e9ec")
    y = MENU * k / 2
    x = 18 * k
    for i, m in enumerate(("Browser", "File", "Edit", "View", "History", "Window", "Help")):
        d.text((x, y), m, font=tebal if i == 0 else kecil, fill="#1d1d1f", anchor="lm")
        x += (tebal if i == 0 else kecil).getlength(m) + 20 * k
    x = lebar_px - 16 * k
    d.text((x, y), r["jam"], font=kecil, fill="#1d1d1f", anchor="rm")
    x -= kecil.getlength(r["jam"]) + 22 * k  # baterai
    d.rounded_rectangle((x - 22 * k, y - 5.5 * k, x, y + 5.5 * k), radius=3 * k, outline="#1d1d1f", width=max(1, round(k)))
    d.rectangle((x - 19 * k, y - 3 * k, x - 6 * k, y + 3 * k), fill="#1d1d1f")
    x -= 40 * k  # wifi
    for i, rad in enumerate((10, 6.5, 3)):
        kotak = (x - rad * k, y + 5 * k - rad * k, x + rad * k, y + 5 * k + rad * k)
        (d.pieslice if i == 2 else d.arc)(kotak, 225, 315, fill="#1d1d1f", **({} if i == 2 else {"width": max(1, round(1.8 * k))}))
    d.line((0, MENU * k, lebar_px, MENU * k), fill="#c8c9cc", width=max(1, round(k)))
    # bilah tab
    y = (MENU + TAB / 2) * k
    for i, warna in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        cx = (20 + i * 20) * k
        d.ellipse((cx - 6 * k, y - 6 * k, cx + 6 * k, y + 6 * k), fill=warna)
    t0, t1 = 84 * k, min(84 + 240, lebar_px / k - 60) * k
    d.rounded_rectangle((t0, (MENU + 6) * k, t1, (MENU + TAB + 8) * k), radius=8 * k, fill="#ffffff")
    d.rounded_rectangle((t0 + 12 * k, y - 7 * k, t0 + 26 * k, y + 7 * k), radius=3 * k, fill=r["aksen"])
    judul = judul or r["nama"] or path
    while kecil.getlength(judul) > t1 - t0 - 64 * k and len(judul) > 4:
        judul = judul.removesuffix("...")[:-1].rstrip() + "..."
    d.text((t0 + 34 * k, y), judul, font=kecil, fill="#1d1d1f", anchor="lm")
    d.text((t1 - 14 * k, y), "×", font=kecil, fill="#5f6368", anchor="mm")
    d.text((t1 + 18 * k, y), "+", font=huruf(17 * k), fill="#5f6368", anchor="mm")
    # bilah alamat
    a0 = (MENU + TAB) * k
    d.rectangle((0, a0, lebar_px, im.height), fill="#ffffff")
    y = a0 + ALAMAT * k / 2
    for i, simbol in enumerate(("‹", "›", "↻")):
        d.text(((22 + i * 28) * k, y), simbol, font=huruf(20 * k), fill="#9aa0a6" if i == 1 else "#5f6368", anchor="mm")
    x0 = 112 * k
    d.rounded_rectangle((x0, y - 14 * k, lebar_px - 20 * k, y + 14 * k), radius=14 * k, fill="#f1f3f4")
    gx, gy = x0 + 18 * k, y + 1.5 * k  # gembok
    d.arc((gx - 4 * k, gy - 10 * k, gx + 4 * k, gy - 2 * k), 180, 360, fill="#5f6368", width=max(1, round(1.6 * k)))
    d.rounded_rectangle((gx - 5.5 * k, gy - 5 * k, gx + 5.5 * k, gy + 4 * k), radius=1.5 * k, fill="#5f6368")
    d.text((x0 + 34 * k, y), path, font=kecil, fill="#202124", anchor="lm")
    d.line((0, im.height - 1, lebar_px, im.height - 1), fill="#dadce0", width=max(1, round(k)))
    return im


def siluet(d, jenis, cx, cy, u):
    """Siluet putih sederhana di tengah ikon Dock berukuran u."""
    p, g = (255, 255, 255), max(2, round(u * 0.07))  # warna, tebal garis
    s = u * 0.26  # setengah lebar siluet
    if jenis == "folder":
        d.rounded_rectangle((cx - s, cy - s * 0.75, cx - s * 0.1, cy - s * 0.35), radius=g, fill=p)
        d.rounded_rectangle((cx - s, cy - s * 0.5, cx + s, cy + s * 0.75), radius=g, fill=p)
    elif jenis == "browser":
        d.ellipse((cx - s, cy - s, cx + s, cy + s), outline=p, width=g)
        d.ellipse((cx - s * 0.45, cy - s, cx + s * 0.45, cy + s), outline=p, width=g)
        d.line((cx - s, cy, cx + s, cy), fill=p, width=g)
    elif jenis == "terminal":
        d.line((cx - s, cy - s * 0.6, cx - s * 0.3, cy, cx - s, cy + s * 0.6), fill=p, width=g, joint="curve")
        d.line((cx, cy + s * 0.6, cx + s, cy + s * 0.6), fill=p, width=g)
    elif jenis == "kode":
        d.line((cx - s * 0.45, cy - s * 0.6, cx - s * 1.05, cy, cx - s * 0.45, cy + s * 0.6), fill=p, width=g, joint="curve")
        d.line((cx + s * 0.45, cy - s * 0.6, cx + s * 1.05, cy, cx + s * 0.45, cy + s * 0.6), fill=p, width=g, joint="curve")
        d.line((cx + s * 0.2, cy - s * 0.8, cx - s * 0.2, cy + s * 0.8), fill=p, width=g)
    elif jenis == "git":
        titik = ((cx - s * 0.5, cy - s * 0.75), (cx - s * 0.5, cy + s * 0.75), (cx + s * 0.55, cy - s * 0.2))
        d.line((*titik[0], *titik[1]), fill=p, width=g)
        d.line((titik[2][0], titik[2][1], titik[2][0], cy + s * 0.1, cx - s * 0.5, cy + s * 0.45), fill=p, width=g, joint="curve")
        for tx, ty in titik:
            d.ellipse((tx - g * 1.3, ty - g * 1.3, tx + g * 1.3, ty + g * 1.3), fill=p)
    elif jenis == "database":
        d.ellipse((cx - s * 0.8, cy - s * 0.97, cx + s * 0.8, cy - s * 0.53), outline=p, width=g)  # tutup tabung
        for dy in (-0.05, 0.65):  # lengkung bawah tiap lapis
            d.arc((cx - s * 0.8, cy + s * (dy - 0.22), cx + s * 0.8, cy + s * (dy + 0.22)), 0, 180, fill=p, width=g)
        d.line((cx - s * 0.8, cy - s * 0.75, cx - s * 0.8, cy + s * 0.65), fill=p, width=g)
        d.line((cx + s * 0.8, cy - s * 0.75, cx + s * 0.8, cy + s * 0.65), fill=p, width=g)
    else:  # api: kurung kurawal
        d.text((cx, cy), "{ }", font=huruf(u * 0.5, 700), fill=p, anchor="mm")


def dock(r, lebar_px):
    """Wallpaper di bawah jendela dan Dock berisi ikon generik."""
    k = r["rapat"]
    h = round(DOCK * k)
    gradasi = Image.linear_gradient("L").rotate(90).resize((lebar_px, h))
    im = Image.composite(Image.new("RGB", (lebar_px, h), "#3b2f6b"), Image.new("RGB", (lebar_px, h), "#1f4e79"), gradasi)
    lapis = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(lapis)
    n, ukuran, jarak = 7, 48 * k, 10 * k
    lebar = n * ukuran + (n + 1) * jarak
    x0 = (lebar_px - lebar) / 2
    d.rounded_rectangle((x0, 6 * k, x0 + lebar, h - 4 * k), radius=18 * k, fill=(255, 255, 255, 70), outline=(255, 255, 255, 110), width=max(1, round(k)))
    # Siluet aplikasi programmer generik, bukan logo produk: folder, browser, terminal, editor kode, git, database, API.
    ikon = (("#3b82f6", "folder"), ("#0ea5e9", "browser"), ("#1f2937", "terminal"), ("#4f46e5", "kode"),
            ("#ea580c", "git"), ("#16a34a", "database"), ("#db2777", "api"))
    for i, (w, jenis) in enumerate(ikon):
        x = x0 + jarak + i * (ukuran + jarak)
        y = (h - ukuran) / 2 + k
        d.rounded_rectangle((x, y, x + ukuran, y + ukuran), radius=11 * k, fill=w)
        siluet(d, jenis, x + ukuran / 2, y + ukuran / 2, ukuran)
    ImageDraw.Draw(lapis).ellipse((x0 + jarak + ukuran / 2 - 2 * k, h - 9 * k, x0 + jarak + ukuran / 2 + 2 * k, h - 5 * k), fill=(255, 255, 255, 230))
    im.paste(lapis, (0, 0), lapis)
    return im


def susun_video(nama, r, scenes, adegan, channel, tujuan):
    """Satu frame tiap 1/30 detik: desktop (bilah + frame browser terakhir + Dock), kamera halus ke aksi, subtitle."""
    f = FORMAT[nama]
    t0 = r["mulai"][0]
    tanda = [round((t - t0) * FPS) for t in [*r["mulai"], r["selesai"]]]
    batas = list(zip(tanda, tanda[1:]))
    if tanda[-1] / FPS > MAKS_DETIK and nama == "demo-vertikal":
        raise Gagal(f"versi vertikal {tanda[-1] / FPS:.1f} detik, maksimal {MAKS_DETIK}. Kurangi langkah atau pause")
    teks = potongan_teks(f, scenes, adegan, batas)
    aksi = [x for x in r["aksi"] if x[0] >= t0]  # login dan persiapan dipotong, jadi tidak ikut kamera
    ax, ay, lebar, tinggi = f["layar"][0], f["layar"][1], f["layar"][2] - f["layar"][0], f["layar"][3] - f["layar"][1]
    k, atas = r["rapat"], round((MENU + TAB + ALAMAT) * r["rapat"])
    with Image.open(r["frame"][0][1]) as im:
        lw, tinggi_app = im.width, im.height
    gambar_dock = dock(r, lw)
    lh = atas + tinggi_app + gambar_dock.height  # ukuran desktop dalam px rekaman
    if "potong" in f:  # vertikal: jendela tetap seukuran `potong` px halaman, mulai dari pojok kiri atas
        # Dock tidak ikut: ikonnya lebih lebar dari potongan, jadi yang tersisa hanya strip wallpaper kosong.
        bw = min(f["potong"] * k, (lh - gambar_dock.height) * lebar / tinggi)
        bh = bw * tinggi / lebar
    z, cx, cy = 1.0, lw / 2, lh / 2
    if "potong" in f:
        cx, cy = bw / 2, bh / 2
    kanvas = Image.new("RGB", f["video"], channel["warna_dasar"])
    proses = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "{}x{}".format(*f["video"]), "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(tujuan)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    sumber, n_sumber, lama, data, bilah_ini, subtitle = None, None, None, b"", {}, {}
    di_atas = False
    idx = 0
    try:
        for nf in range(tanda[-1]):
            t = t0 + nf / FPS
            while idx + 1 < len(r["frame"]) and r["frame"][idx + 1][0] <= t:
                idx += 1
            path = [p for w, p in r["alamat"] if w <= t][-1]
            tz, tx, ty = (1.0 if "zoom" in f else z), cx, cy
            for awal, akhir, (x, y, w, h) in aksi:
                # Horizontal: elemen lebar tidak di-zoom, karena tepinya akan terpotong. Vertikal: selalu ikut.
                if awal - 0.2 <= t <= akhir + 0.5 and ("potong" in f or w * f["zoom"] < r["lebar"]):
                    tz, tx, ty = f.get("zoom", 1.0), (x + w / 2) * k, (y + h / 2) * k + atas
                if awal - 0.2 <= t <= akhir + 0.5:
                    # Subtitle menyingkir kalau aksi akan berada di bagian bawah video, dihitung dari posisi akhir kamera
                    # (bukan frame ini) supaya tidak melompat-lompat selama kamera bergerak.
                    ay_ = (y + h / 2) * k + atas
                    th = bh if "potong" in f else lh / (tz if tz > 1 else 1)
                    batas_y = lh - (gambar_dock.height if "potong" in f else 0)
                    di_atas = (ay_ - min(max(ay_ - th / 2, 0), batas_y - th)) / th > 0.6
            if "potong" in f:  # target di luar jangkauan membuat kamera terlambat berhenti
                tx, ty = min(max(tx, bw / 2), lw - bw / 2), min(max(ty, bh / 2), lh - gambar_dock.height - bh / 2)
            z, cx, cy = (a + (b - a) * f["halus"] for a, b in ((z, tz), (cx, tx), (cy, ty)))
            if z < 1.004 and tz == 1:
                z = 1.0
            n = max((i for i, (m, _) in enumerate(teks) if m <= nf), default=0)
            kini = (idx, path, n, di_atas, round(z, 4), round(cx, 1), round(cy, 1))
            if kini != lama:
                if (idx, path) != n_sumber:
                    if path not in bilah_ini:
                        bilah_ini[path] = bilah(r, lw, path)
                    sumber = Image.new("RGB", (lw, lh))
                    sumber.paste(bilah_ini[path], (0, 0))
                    with Image.open(r["frame"][idx][1]) as im:
                        sumber.paste(im.convert("RGB"), (0, atas))
                    sumber.paste(gambar_dock, (0, atas + tinggi_app))
                    n_sumber = idx, path
                sw, sh = (bw, bh) if "potong" in f else (lw / z, lh / z)
                sx = min(max(cx - sw / 2, 0), lw - sw)
                sy = min(max(cy - sh / 2, 0), lh - sh - (gambar_dock.height if "potong" in f else 0))
                kanvas.paste(sumber.resize((lebar, tinggi), Image.BICUBIC, box=(sx, sy, sx + sw, sy + sh)), (ax, ay))
                if n not in subtitle:
                    subtitle[n] = gambar_teks(f, teks[n][1])
                s = subtitle[n]
                kanvas.paste(s, (round(f["tengah"] - s.width / 2), f["atas"] if di_atas else f["bawah"] - s.height), s)
                data, lama = kanvas.tobytes(), kini
            proses.stdin.write(data)
        _, salah = proses.communicate()
    except OSError:  # ffmpeg mati di tengah
        _, salah = proses.communicate()
    finally:
        if proses.poll() is None:
            proses.kill()
    if proses.returncode:
        raise Gagal(f"ffmpeg gagal: {salah.decode(errors='replace')[-400:]}")
    return [(b - a) / FPS for a, b in batas]


def rekam(d):
    info = susun(d)
    scenes = info["sb"]["scenes"]
    if info["brief"]["mode"] != "demo":
        raise Gagal("demo_capture.py hanya untuk mode demo")
    skenario = baca_skenario(d, scenes)
    wajib_disetujui(d, "demo", sidik_berkas(d / "demo.yaml"))
    if bersuara := any(a["berkas"] for a in info["adegan"]):
        wajib_disetujui(d, "audio", info["sidik"])
    # Nilai yang diketik dari environment variable ikut ditutup, walaupun lupa dicantumkan.
    skenario["sensor"] = list(dict.fromkeys([*skenario["redact_selectors"], *(
        x["fill"]["selector"] for x in skenario["steps"] if "fill" in x and x["fill"].get("env"))]))
    channel = baca_json(REF / "channels.json", dict)["channels"][info["brief"]["channel"]]
    build, hasil = d / "build", {}
    for nama in FORMAT:  # video lama tidak boleh tertukar dengan rekaman yang gagal
        (build / f"{nama}.mp4").unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        tmp = pathlib.Path(tmp)
        (tmp / "frame").mkdir()
        r = rekam_satu(p, skenario, [a["detik"] for a in info["adegan"]], channel["warna_aksen"], tmp / "frame")
        for nama in sorted(FORMAT, reverse=True):  # vertikal dulu: batas durasinya paling ketat
            folder = tmp / nama
            folder.mkdir()
            detik = susun_video(nama, r, scenes, info["adegan"], channel, folder / "video.mp4")
            masukan = ["-i", folder / "video.mp4"]
            if bersuara:
                adegan = [{**a, "detik": t} for a, t in zip(info["adegan"], detik)]
                tulis_audio(adegan, folder / "suara.wav")
                master(folder / "suara.wav", folder / "suara.m4a")
                masukan += ["-i", folder / "suara.m4a"]
            ff(*masukan, "-c", "copy", "-t", f"{sum(detik):.4f}", "-movflags", "+faststart", folder / "jadi.mp4")
            hasil[nama] = (folder / "jadi.mp4", sum(detik))
        for nama, (f, _) in hasil.items():  # keduanya baru muncul setelah keduanya berhasil
            sementara = build / f"{nama}.part.mp4"
            shutil.copyfile(f, sementara)
            os.replace(sementara, build / f"{nama}.mp4")
    for nama, (_, detik) in hasil.items():
        ff("-i", build / f"{nama}.mp4", "-vf", f"fps=1:round=up,scale={320 if nama == 'demo' else 200}:-2,tile=6x{-(-int(detik + 1) // 6)}",
           "-frames:v", "1", "-update", "1", build / f"lembar-{nama}.jpg")
    catat_sidik(d, pratinjau=sidik_video(d))
    peringatan = info["peringatan"]
    if urllib.parse.urlsplit(skenario["base_url"]).hostname not in {"localhost", "127.0.0.1", "::1"}:
        peringatan.append("base_url bukan localhost, pastikan isinya data dummy")
    return {"tonton": [str(build / f"{n}.mp4") for n in FORMAT], "detik": {n: round(t, 1) for n, (_, t) in hasil.items()}, "peringatan": peringatan}


def sidik_video(d):
    berkas = [d / "build" / f"{n}.mp4" for n in FORMAT]
    if not all(f.is_file() for f in berkas):
        raise Gagal("rekaman belum ada, jalankan demo_capture.py rekam dulu")
    return hashlib.sha256("".join(map(sidik_berkas, berkas)).encode()).hexdigest()


def penuh(d):
    wajib_disetujui(d, "pratinjau", sidik_video(d))
    out = d / "out"
    out.mkdir(exist_ok=True)
    for nama in FORMAT:
        probe(d / "build" / f"{nama}.mp4")
        shutil.copyfile(d / "build" / f"{nama}.mp4", out / f"{nama}.mp4")
    return {"video": [str(out / f"{n}.mp4") for n in FORMAT], "lanjut": "lengkapi metadata, lalu jalankan validate.py"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("perintah", choices=["rekam", "penuh"])
    ap.add_argument("folder", type=pathlib.Path)
    a = ap.parse_args()
    if not a.folder.is_dir():
        ap.error(f"folder {a.folder} tidak ada")
    if not shutil.which("ffmpeg"):
        ap.error("ffmpeg tidak ditemukan di PATH")
    try:
        hasil = {"rekam": rekam, "penuh": penuh}[a.perintah](a.folder)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
