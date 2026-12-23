# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14", "playwright==1.66.1"]
# ///
"""Rekam aplikasi dari demo.yaml. Mode demo: 1920x1080 dan 1080x1920. Mode tutorial: 1920x1080, sampai 5 menit.

  uv run scripts/demo_capture.py rekam videos/<slug>   build/demo.mp4 dan demo-vertikal.mp4, atau tutorial.mp4, lalu P2
  uv run scripts/demo_capture.py penuh videos/<slug>   salin ke out/ setelah P2

Sebelum rekam: demo.yaml disetujui (gate.py setujui --tahap demo), dan P1 kalau ada narasi.
Pemasangan browser, sekali saja: uv run --with playwright==1.66.1 playwright install chromium
Tiap "note" atau "bab" memulai satu adegan. Langkah sebelum yang pertama, misalnya login, tidak masuk video.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import base64
import functools
import hashlib
import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Error, TimeoutError as WaktuHabis, sync_playwright

import sensor
from gate import REKAM_APP, Gagal, baca, baca_brief, baca_yaml, di_bukti, kata, kontras, profil, sidik_berkas
from package import jam
from render import (FPS, MAKS_DETIK, SKILL, catat_sidik, ff, lingkungan, master, susun, susun_caption, tulis_audio,
                    wajib_disetujui)
from validate import MAKS_TUTORIAL, probe

LANGKAH = {"goto", "fill", "click", "pilih", "upload", "press", "scroll", "pause", "note", "bab"}
ISI_WAJIB = {"fill": ("env", "text"), "pilih": ("text",), "upload": ("file",)}  # selain selector, salah satu dari ini
BATAS = 10  # detik menunggu elemen
GESER = 300  # px dari tepi kiri: kursor di elemen lebar tetap masuk potongan vertikal
# Satu rekaman disusun jadi desktop macOS penuh: bilah menu, browser yang dimaksimalkan, Dock.
# Subtitle punya pita sendiri di luar `layar`, jadi tidak pernah menutupi aplikasi. Vertikal: pitanya di atas,
# karena bagian bawah tertutup tombol dan caption platform. `teks` = titik tengah subtitle.
# Horizontal memperbesar ke aksi (zoom). Vertikal memotong selebar `potong` px halaman dan ikut aksi: titiknya di `fokus`
# (bagian dari tinggi layar), dan tidak lebih rendah dari `bebas`, batas tombol platform.
FORMAT = {
    "demo": dict(video=(1920, 1080), layar=(0, 0, 1920, 944), pita=(0, 944, 1920, 1080), teks=(960, 1012), huruf=44, kolom=42, zoom=1.6, halus=0.2),
    "demo-vertikal": dict(video=(1080, 1920), layar=(0, 480, 1080, 1920), pita=(0, 0, 1080, 480), teks=(540, 372), huruf=54, kolom=26, potong=450, fokus=0.3, bebas=0.5, halus=0.1),
}
FORMAT["tutorial"] = FORMAT["demo"]
MENU, TAB, ALAMAT, DOCK = 24, 38, 40, 70  # tinggi, dalam px halaman
ZOOM = FORMAT["demo"]["zoom"]
PITA = "#14141a"
# Baris subtitle dipecah sebelum kata sambung, bukan sesudah kata depan.
SAMBUNG = {"dan", "atau", "tapi", "tetapi", "lalu", "kemudian", "karena", "supaya", "agar", "kalau", "jika", "saat", "yang", "untuk", "sampai", "sebelum", "setelah",
           "and", "or", "but", "then", "because", "so", "if", "when", "that", "which", "to", "until", "before", "after"}
MENGIKAT = SAMBUNG | {"di", "ke", "dari", "pada", "dengan", "oleh", "tidak", "belum", "sudah", "akan", "the", "a", "an", "in", "on", "at", "of", "for", "with", "not"}
HARI, BULAN = "Sen Sel Rab Kam Jum Sab Min".split(), "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()

# Dipasang sebelum halaman digambar, di semua frame. Gaya penutup dari sensor.py menghapus seluruh isi elemen, termasuk gambar.
# Kursor: panah ala macOS (titik tajam = posisi mouse) dan riak kecil saat klik.
PASANG = """([selectors, aksen, tembus, padat]) => {
  const sheet = new CSSStyleSheet();
  for (const s of selectors) {
    sheet.insertRule(`${s} { ${tembus} }`);
    sheet.insertRule(`:is(${s}):is(input, textarea, select) { ${padat} }`);
  }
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
# Input file sering disembunyikan di balik label atau kotak unggah, jadi yang ditunjuk adalah bagian yang terlihat.
YANG_TERLIHAT = """(e) => { const lihat = (x) => x && x.checkVisibility() && x.getBoundingClientRect().width > 1;
  if (lihat(e)) return e;
  const label = [...(e.labels || [])].find(lihat);
  if (label) return label;
  while (e && !lihat(e)) e = e.parentElement;
  return e; }"""
# <select> yang diganti TomSelect, Select2, dan sejenisnya: yang diklik adalah kotak penggantinya.
# Select aslinya sering hanya dikecilkan jadi 1 px, jadi pengganti di sebelahnya diperiksa lebih dulu.
KOTAK_PILIHAN = """(e) => { const lihat = (x) => x && x.checkVisibility() && x.getBoundingClientRect().width > 2 ? x : null;
  const ganti = ".ts-control, .select2-selection, [role=combobox]";
  return e.tagName === "SELECT" && lihat(e.nextElementSibling?.querySelector(ganti)) || lihat(e) || lihat(e.parentElement.querySelector(ganti)); }"""
# Kotak isian yang terlihat dan letak ujung teksnya. Editor seperti CodeMirror memakai textarea tersembunyi yang
# menempel di karet, jadi kotaknya diambil dari wadah yang terlihat. Yang dikembalikan hanya posisi, bukan isinya.
ISIAN = """(e) => {
  let r = e.getBoundingClientRect(), w = r.right, h = r.bottom, x = r.left, y = r.top;
  for (let p = e.parentElement; p; p = p.parentElement) {
    if (getComputedStyle(p).overflowX === "visible" || p === document.documentElement || p === document.body) continue;
    const b = p.getBoundingClientRect();
    x = Math.max(x, b.left); y = Math.max(y, b.top); w = Math.min(w, b.right); h = Math.min(h, b.bottom);
  }
  if (w - x < 8 || h - y < 8) {
    let p = e.parentElement, b;
    for (; p; p = p.parentElement) { b = p.getBoundingClientRect(); if (b.width >= 40 && b.height >= 20) break; }
    if (p) return [[b.x, b.y, b.width, b.height], [Math.min(Math.max(r.left, b.left), b.right), Math.min(Math.max(r.top, b.top + 12), b.bottom)]];
  }
  const g = getComputedStyle(e), angka = (v) => parseFloat(v) || 0;
  const kiri = r.left + angka(g.borderLeftWidth) + angka(g.paddingLeft), atas = r.top + angka(g.borderTopWidth) + angka(g.paddingTop);
  let kx = kiri, ky = r.top + Math.min(r.height / 2, 24);
  if (e.value !== undefined) {
    const c = document.createElement("canvas").getContext("2d");
    c.font = g.font;
    const isi = (e.type === "password" ? "\\u2022".repeat(e.value.length) : e.value).split("\\n");
    const muat = Math.max(1, e.clientWidth - angka(g.paddingLeft) - angka(g.paddingRight));
    if (e.tagName === "TEXTAREA") {
      const lebar = isi.map((b) => c.measureText(b).width), baris = angka(g.lineHeight) || angka(g.fontSize) * 1.2;
      const lewat = lebar.slice(0, -1).reduce((n, l) => n + Math.max(1, Math.ceil(l / muat)), 0) + Math.floor(lebar.at(-1) / muat);
      kx += lebar.at(-1) % muat;
      ky = atas + (lewat + 0.5) * baris - e.scrollTop;
    } else kx += c.measureText(isi.at(-1)).width - e.scrollLeft;
  } else {
    const s = getSelection(), k = s.rangeCount && e.contains(s.focusNode) ? s.getRangeAt(0).getBoundingClientRect() : null;
    if (k && k.height) { kx = k.right; ky = k.top + k.height / 2; }
  }
  return [[r.x, r.y, r.width, r.height], [Math.min(Math.max(kx, r.left), r.right), Math.min(Math.max(ky, r.top), r.bottom)]];
}"""
CEK_SENSOR = """(s) => { const e = [...document.querySelectorAll(s)];
  return [e.length, e.every((x) => getComputedStyle(x).filter.startsWith("brightness(0)") && getComputedStyle(x).display !== "contents")]; }"""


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
        if jenis in ISI_WAJIB:
            if not isinstance(isi, dict) or not isi.get("selector") or not any(isi.get(k) for k in ISI_WAJIB[jenis]):
                raise Gagal(f"demo.yaml langkah {n}: {jenis} butuh selector, dan {' atau '.join(ISI_WAJIB[jenis])}")
            if jenis == "upload" and not di_bukti(d, str(isi["file"])):
                raise Gagal(f"demo.yaml langkah {n}: berkas upload harus ada di dalam bukti/")
            env |= {isi["env"]} if jenis == "fill" and isi.get("env") else set()
        elif jenis == "pause" and (type(isi) not in (int, float) or not 0 <= isi <= 10):
            raise Gagal(f"demo.yaml langkah {n}: pause 0 sampai 10 detik")
        elif jenis == "goto" and urllib.parse.urlsplit(urllib.parse.urljoin(s["base_url"], str(isi))).netloc != dasar.netloc:
            raise Gagal(f"demo.yaml langkah {n}: goto tidak boleh keluar dari base_url")
        elif jenis in {"note", "bab"}:
            note.append((jenis, str(isi)))
    if kosong := sorted(e for e in env if not os.environ.get(str(e))):
        raise Gagal(f"environment variable kosong: {', '.join(map(str, kosong))}")
    if [kata(x) for _, x in note] != [kata(x.get("layar")) for x in scenes]:
        raise Gagal("tiap note dan bab di demo.yaml harus sama dengan layar adegan di storyboard.json, dengan urutan yang sama")
    if [jenis == "bab" for jenis, _ in note] != [x["template"] == "chapter-card" for x in scenes]:
        raise Gagal("bab di demo.yaml memakai template chapter-card, dan note memakai demo-clip")
    s["lebar"] = lebar
    s |= {k: s.get(k) or [] for k in ("sensor_kolom", "sensor_kecuali")}
    return s


# ---------- rekam ----------
class Perekam:
    def __init__(self, halaman, cdp, folder, skenario, minimal):
        self.h, self.folder, self.s, self.minimal = halaman, folder, skenario, minimal
        self.frame, self.aksi, self.mulai = [], [], []  # [(waktu, berkas)], [(awal, akhir, kotak, baca)], waktu tiap note dan bab
        self.sorot = []  # tutorial: [(awal, akhir, kotak)] garis di sekitar elemen yang akan dipakai
        self.terlihat, self.posisi, self.temuan = set(), (0, 0), sensor.Temuan()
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

    def arahkan(self, target, geser=None, isian=False):
        """target: selector, locator, atau elemen. geser: jarak kursor dari tepi kiri elemen lebar, bawaannya di tengah.
        isian: kotaknya kotak isian yang terlihat, dan kursor di bawah tulisannya."""
        e = self.h.locator(target).first if isinstance(target, str) else target
        if hasattr(e, "wait_for"):
            e.wait_for(state="visible", timeout=BATAS * 1000)
        e.scroll_into_view_if_needed(timeout=BATAS * 1000)
        for _ in range(5):  # diulang kalau halaman bergeser selama kursor berjalan
            k = self.letak(e, isian)
            if not k:
                raise Gagal(f"{target if isinstance(target, str) else 'elemen'} hilang dari layar sebelum sempat dipakai")
            x0, y0 = self.posisi
            x1, y1 = k["x"] + min(k["width"] / 2, geser or k["width"]), k["y"] + k["height"] / 2
            if isian:
                y1 = min(k["y"] + k["height"] - 4, k["karet"][1] + 32)
            for i in range(1, 19):
                p = i / 18
                p = p * p * (3 - 2 * p)
                self.h.mouse.move(x0 + (x1 - x0) * p, y0 + (y1 - y0) * p)
                self.tunggu(0.016)
            self.posisi = (x1, y1)
            if self.letak(e, isian) == k:
                break
        return e, (k["x"], k["y"], k["width"], k["height"])

    @staticmethod
    def letak(e, isian=False):
        if not isian:
            return e.bounding_box()
        (x, y, w, h), karet = e.evaluate(ISIAN)
        return {"x": x, "y": y, "width": w, "height": h, "karet": karet}

    def tunjuk(self, target, geser=None, isian=False):
        """Kursor ke elemen. Tutorial: elemennya digarisi dulu supaya penonton sempat menemukannya."""
        e, kotak = self.arahkan(target, geser, isian)
        if self.s["tutorial"]:
            awal = time.time()
            self.tunggu(0.9)
            self.sorot.append((awal, time.time(), kotak))
        return e, kotak

    def klik(self):
        self.h.mouse.down()
        self.tunggu(0.12)
        self.h.mouse.up()
        self.tunggu(0.4)

    def ada(self, selector, state="attached"):
        e = self.h.locator(selector).first
        e.wait_for(state=state, timeout=BATAS * 1000)
        return e

    def ketik(self, e, teks, rahasia=False, ikuti=False):
        if not rahasia and sensor.temukan(teks, self.s["sensor_kecuali"]):
            # Diisi sekaligus, karena ketikan yang belum lengkap belum dikenali pola.
            e.evaluate("(x) => window.__kvidi.tutup(x)")
            e.fill(teks)
        else:
            e.fill("")
            for potong in re.findall(r"\s*\S+\s*", teks) or [teks]:  # per kata, supaya kamera bisa mengikuti
                awal = time.time()
                e.press_sequentially(potong, delay=80)
                if ikuti:
                    self.catat_isian(e, awal)

    def catat_isian(self, e, awal):
        try:
            kotak, karet = e.evaluate(ISIAN, timeout=1000)
        except Error:  # isian bisa hilang setelah diketik, misalnya kotak pencarian yang langsung berpindah halaman
            return
        self.aksi.append((awal, time.time(), tuple(kotak), tuple(karet)))

    def pilih(self, selector, teks):
        asal = self.ada(selector)
        kotak_pilihan = asal.evaluate_handle(KOTAK_PILIHAN).as_element()
        if not kotak_pilihan:
            raise Gagal(f"pilih {selector}: kotak pilihannya tidak terlihat")
        e, kotak = self.tunjuk(kotak_pilihan, GESER)
        if e.evaluate("(x) => x.tagName") == "SELECT":
            asal.select_option(label=teks, timeout=BATAS * 1000)
            self.tunggu(0.4)
            return kotak
        self.klik()
        cari = self.h.locator("input:focus, textarea:focus")
        if cari.count():  # pilihan yang dicari dari server baru muncul setelah diketik
            self.ketik(cari.first, teks)
            self.tunggu(0.4)
        semua = self.h.locator('[role="option"]').filter(visible=True)
        semua.filter(has_text=teks).first.wait_for(state="visible", timeout=BATAS * 1000)
        persis = semua.filter(has_text=re.compile(rf"^\s*{re.escape(teks)}\s*$"))
        opsi = (persis if persis.count() else semua.filter(has_text=teks)).first
        letak = None
        for _ in range(BATAS * 2):  # daftar masih bergeser atau diganti selama jawaban server ditunggu
            lama, letak = letak, opsi.bounding_box(timeout=BATAS * 1000)
            if letak == lama:
                break
            self.tunggu(0.5)
        self.arahkan(opsi, GESER)
        self.klik()
        for _ in range(20):
            if teks.lower() in e.evaluate("(x) => x.tagName === 'INPUT' ? x.value : x.innerText").lower():
                return kotak
            self.tunggu(0.1)
        raise Gagal(f"pilih {selector}: pilihannya tidak terpasang setelah diklik")

    def jalankan(self, jenis, isi):
        awal = time.time()
        if jenis in {"note", "bab"}:
            self.tutup_adegan()
            self.mulai.append(time.time())
            if jenis == "note":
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
                self.aksi.append((awal, time.time(), (k["x"], k["y"], k["width"], k["height"]), (k["x"], k["y"] + k["height"] / 2)))
        elif jenis == "fill":
            e, kotak = self.tunjuk(isi["selector"], 160, isian=True)
            self.aksi.append((awal, time.time(), kotak, (kotak[0], self.posisi[1])))
            sebelum = time.time()
            self.ketik(e, os.environ[isi["env"]] if isi.get("env") else str(isi["text"]), rahasia=bool(isi.get("env")), ikuti=True)
            self.catat_isian(e, sebelum if self.aksi[-1][0] < sebelum else self.aksi[-1][0])
        else:
            baca = True
            if jenis == "click":
                baca = False
                _, kotak = self.tunjuk(str(isi))
                self.klik()
            elif jenis == "pilih":
                kotak = self.pilih(isi["selector"], str(isi["text"]))
            else:
                e = self.ada(isi["selector"])
                _, kotak = self.tunjuk(e.evaluate_handle(YANG_TERLIHAT).as_element(), GESER)
                e.set_input_files(self.s["folder"] / str(isi["file"]))
                self.tunggu(0.6)
            self.aksi.append((awal, time.time(), kotak, (kotak[0], kotak[1] + kotak[3] / 2) if baca else None))
        self.cek_sensor()
        self.temuan.teks(f"{self.h.title()} | {urllib.parse.unquote(self.alamat[-1][1])}", self.s["sensor_kecuali"])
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
        for f in self.h.frames:
            try:
                sensor.gabung([f.evaluate(sensor.CEK)], self.temuan)
            except Error as e:
                if not (f.is_detached() or "context was destroyed" in str(e)):
                    raise
        if self.temuan.bocor:  # jenisnya saja, nilainya tidak ditampilkan
            raise Gagal(f"sensor: {', '.join(sorted(set(self.temuan.bocor)))} terlihat tanpa penutup, rekaman dibatalkan")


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
        konteks = browser.new_context(no_viewport=True, bypass_csp=True)  # CSP yang ketat menolak filter SVG
        konteks.add_init_script(f"({PASANG})({json.dumps([skenario['sensor'], aksen, sensor.gaya(), sensor.gaya(True, 1)])})")
        konteks.add_init_script(sensor.skrip(skenario))
        h = konteks.new_page()
        if h.evaluate("innerWidth") != lebar:
            raise Gagal(f"{nama}: ukuran browser tidak sesuai")
        r = Perekam(h, konteks.new_cdp_session(h), folder, skenario, minimal)
        for n, langkah in enumerate(skenario["steps"], 1):
            (jenis, isi), = langkah.items()
            try:
                r.jalankan(jenis, isi)
            except WaktuHabis:
                target = isi["selector"] if isinstance(isi, dict) else isi
                raise Gagal(f"{nama}, langkah {n}: {jenis} {target} tidak ditemukan dalam {BATAS} detik") from None
            except Error as e:
                raise Gagal(f"{nama}, langkah {n}: {jenis} gagal, {tanpa_rahasia(skenario, str(e).splitlines()[0])}") from None
        r.tutup_adegan()
        r.tunggu(1.5)  # hasil akhir ditahan supaya sempat dibaca
        selesai = time.time()
        r.cek_sensor()  # data yang datang selama jeda terakhir
        if kurang := [s for s in skenario["redact_selectors"] if s not in r.terlihat]:
            raise Gagal(f"{nama}: selector redaksi tidak ditemukan di halaman mana pun: {', '.join(kurang)}")
        if kurang := [k for k in map(str, skenario["sensor_kolom"]) if k not in r.temuan.label]:
            raise Gagal(f"{nama}: sensor_kolom tidak ditemukan di halaman mana pun: {', '.join(kurang)}")
    finally:
        browser.close()
    return {"sensor": r.temuan.jumlah, "sorot": r.sorot, "frame": r.frame, "aksi": r.aksi, "mulai": r.mulai, "selesai": selesai, "lebar": lebar, "tinggi": tinggi,
            "rapat": rapat, "alamat": [(w, tuple(sensor.samarkan(x, skenario["sensor_kecuali"]) for x in (p, r.judul.get(p, "")))) for w, p in r.alamat], "aksen": aksen, "jam": (lambda w: f"{HARI[w.tm_wday]} {w.tm_mday} {BULAN[w.tm_mon - 1]} {w.tm_hour:02d}.{w.tm_min:02d}")(time.localtime()), "nama": skenario.get("nama_aplikasi") or ""}


def tanpa_rahasia(skenario, teks):
    nama = {x["fill"].get("env") for x in skenario["steps"] if "fill" in x} - {None}
    for n in nama:
        teks = teks.replace(os.environ.get(n) or "\0", "***")
    return teks


# ---------- susun video ----------
def pecah_seimbang(kalimat, lebar):
    """Baris subtitle maksimal `lebar` karakter, 2 baris sekali tampil. Dipilih yang barisnya paling sedikit dan seimbang,
    dipecah setelah tanda baca atau sebelum kata sambung, tanpa satu kata yang tertinggal sendirian."""
    k = kalimat.split()
    rapi = [w.strip('.,!?;:"').lower() for w in k]

    @functools.cache
    def terbaik(i, genap):  # (nilai, baris dari kata ke-i). genap: baris berikutnya membuka tampilan baru
        if i == len(k):
            return (0 if genap else 0.05), ()
        pilihan = []
        for j in range(i + 1, len(k) + 1):
            isi = " ".join(k[i:j])
            if len(isi) > lebar and j > i + 1:
                break
            nilai = 1 + max(0, 1 - len(isi) / lebar) ** 2
            if j < len(k):
                nilai -= 0.3 if k[j - 1][-1] in ",;:" else 0.15 if rapi[j] in SAMBUNG else 0
                nilai += 0.4 if rapi[j - 1] in MENGIKAT else 0
                nilai += 0.1 if not genap else 0  # tampilan berganti di tengah kalimat
            if j - i == 1 and len(k) > 1:
                nilai += 0.5
            sisa, ekor = terbaik(j, not genap)
            pilihan.append((nilai + sisa, (isi, *ekor)))
        return min(pilihan)

    return list(terbaik(0, True)[1])


def gambar_teks(f, teks, nomor=None, aksen="#ffffff"):
    """Satu pita penuh: teks putih di atas hitam pekat. Tutorial: nomor langkah di kiri teksnya."""
    x0, y0, x1, y1 = f["pita"]
    im = Image.new("RGB", (x1 - x0, y1 - y0), PITA)
    d, font, tinggi_baris = ImageDraw.Draw(im), huruf(f["huruf"], 600), f["huruf"] * 1.3
    baris = teks.split("\n")
    kiri = font.getlength(f"{nomor}") + f["huruf"] * 0.6 if nomor else 0
    x, y = f["teks"][0] - x0 + kiri / 2, f["teks"][1] - y0
    if nomor:
        d.text((x - max(font.getlength(b) for b in baris) / 2 - kiri, y), f"{nomor}", font=font,
               fill=aksen if kontras(PITA, aksen) >= 4.5 else "#ffffff", anchor="lm")
    for i, b in enumerate(baris):
        d.text((x, y + (i - (len(baris) - 1) / 2) * tinggi_baris), b, font=font, fill="#ffffff", anchor="mm")
    return im


def bidik(f, aksi, k, atas, bw, bh, lw, maks):
    """Titik tengah potongan vertikal untuk satu aksi, dalam px rekaman. maks: tepi bawah aplikasi."""
    (x, y, w, h), baca = aksi
    tx, y = (x + w / 2) * k, (baca[1] if baca else y + h / 2) * k + atas
    if baca and w * k > bw * 0.9:  # kolom lebar: mulai dari tepi kirinya, lalu ikuti ujung tulisannya
        kiri = max(x * k - bw * 0.05, baca[0] * k - bw * 0.85)
        tx = kiri + bw / 2
    sy = min(max(y - f["fokus"] * bh, 0), max(0, maks - bh))
    sy = max(sy, y + min(h * k / 2, bh * 0.06) - f["bebas"] * bh)  # boleh lewat tepi bawah aplikasi
    return min(max(tx, bw / 2), lw - bw / 2), sy + bh / 2


def gambar_kartu(f, channel, nomor, judul):
    """Judul bagian tutorial, satu layar penuh dengan warna channel."""
    w, h = f["video"]
    im = Image.new("RGB", (w, h), channel["warna_dasar"])
    d = ImageDraw.Draw(im)
    warna = max(("#ffffff", "#111111"), key=lambda x: kontras(x, channel["warna_dasar"]))
    besar, baris = huruf(92, 700), [""]
    for k in judul.split():
        if baris[-1] and besar.getlength(f"{baris[-1]} {k}") > w * 0.8:
            baris.append("")
        baris[-1] = f"{baris[-1]} {k}".strip()
    y = h / 2 - len(baris) * 56
    d.text((w * 0.1, y - 20), f"{'Bagian' if channel['bahasa'] == 'id' else 'Part'} {nomor}", font=huruf(44, 600), fill=channel["warna_aksen"], anchor="ls")
    for i, b in enumerate(baris):
        d.text((w * 0.1, y + 56 + i * 112), b, font=besar, fill=warna, anchor="lm")
    return im


def potongan_teks(f, scenes, adegan, batas, bernomor=False):
    """[(frame mulai, teks, nomor)]. Adegan bernarasi menampilkan caption, adegan hening menampilkan note.
    Kartu bagian: teks None dan nomor bagiannya. Nomor langkah tutorial mulai lagi dari 1 di tiap bagian."""
    hasil, langkah, bagian = [], 0, 0
    for s, a, (awal, akhir) in zip(scenes, adegan, batas):
        if s["template"] == "chapter-card":
            langkah, bagian = 0, bagian + 1
            hasil.append((awal, None, bagian))
            continue
        langkah += 1
        if a["berkas"]:
            isi = susun_caption(" ".join(s["text"].replace("*", "").split()), a["bagian"], (akhir - awal) / FPS, f["kolom"], pecah_seimbang)
        else:
            isi = susun_caption(s["layar"], [(0, 1)], (akhir - awal) / FPS, f["kolom"], pecah_seimbang)
            if len(isi) > 1:
                raise Gagal(f"{s['id']}: layar terlalu panjang untuk 2 baris x {f['kolom']} karakter")
        hasil += [(awal + round(c["mulai"] * FPS), c["teks"], langkah if bernomor else None) for c in isi]
    return hasil


def huruf(ukuran, tebal=500):
    font = ImageFont.truetype(str(SKILL / "assets/fonts/Inter.ttf"), round(ukuran))
    font.set_variation_by_axes([min(ukuran, 32), tebal] if len(font.get_variation_axes()) == 2 else [tebal])
    return font


def tulis_buram(im, xy, teks, font, warna):
    """Teks satu baris, rata kiri tengah. Bagian yang disamarkan digambar buram."""
    x, y = xy
    for potong in re.split(f"({sensor.KOTAK[0]}+)", teks):
        lebar = font.getlength(potong)
        if potong.startswith(sensor.KOTAK[0]):
            tinggi = round(font.size * 1.25)
            im.paste(sensor.gambar_buram((round(lebar), tinggi)), (round(x), round(y - tinggi / 2)))
        elif potong:
            ImageDraw.Draw(im).text((x, y), potong, font=font, fill=warna, anchor="lm")
        x += lebar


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
    tulis_buram(im, (t0 + 34 * k, y), judul, kecil, "#1d1d1f")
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
    tulis_buram(im, (x0 + 34 * k, y), path, kecil, "#202124")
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
    if tanda[-1] / FPS > MAKS_TUTORIAL:
        raise Gagal(f"rekaman {tanda[-1] / FPS:.0f} detik, maksimal {MAKS_TUTORIAL}. Pecah jadi satu video per pekerjaan")
    teks = potongan_teks(f, scenes, adegan, batas, nama == "tutorial")
    judul = {awal: s["layar"] for (awal, _), s in zip(batas, scenes)}
    kartu = {awal: gambar_kartu(f, channel, nomor, judul[awal]).tobytes() for awal, isi, nomor in teks if isi is None}
    aksi = [x for x in r["aksi"] if x[0] >= t0]  # login dan persiapan dipotong, jadi tidak ikut kamera
    ax, ay, lebar, tinggi = f["layar"][0], f["layar"][1], f["layar"][2] - f["layar"][0], f["layar"][3] - f["layar"][1]
    k, atas = r["rapat"], round((MENU + TAB + ALAMAT) * r["rapat"])
    with Image.open(r["frame"][0][1]) as im:
        lw, tinggi_app = im.width, im.height
    gambar_dock = dock(r, lw)
    lh = atas + tinggi_app + gambar_dock.height  # ukuran desktop dalam px rekaman
    if "potong" in f:  # vertikal: jendela tetap seukuran `potong` px halaman, mulai dari pojok kiri atas
        # Dock tidak ikut: ikonnya lebih lebar dari potongan, jadi yang tersisa hanya strip wallpaper kosong.
        bw = f["potong"] * k
        bh = bw * tinggi / lebar
        maks = atas + tinggi_app
        lh = round(maks + bh)  # di bawah aplikasi: warna pita
    z, cx, cy = 1.0, lw / 2, lh / 2
    if "potong" in f:
        cx, cy = bw / 2, bh / 2
    kanvas = Image.new("RGB", f["video"], PITA)
    proses = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "{}x{}".format(*f["video"]), "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(tujuan)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    sumber, n_sumber, lama, data, bilah_ini, subtitle = None, None, None, b"", {}, {}
    idx = 0
    try:
        for nf in range(tanda[-1]):
            t = t0 + nf / FPS
            while idx + 1 < len(r["frame"]) and r["frame"][idx + 1][0] <= t:
                idx += 1
            path = [p for w, p in r["alamat"] if w <= t][-1]
            tz, tx, ty = (1.0 if "zoom" in f else z), cx, cy
            for awal, akhir, (x, y, w, h), baca in aksi:
                if not awal - 0.2 <= t <= akhir + 0.5:
                    continue
                if "potong" in f:
                    tx, ty = bidik(f, ((x, y, w, h), baca), k, atas, bw, bh, lw, maks)
                elif w * f["zoom"] < r["lebar"]:  # elemen lebar tidak di-zoom, karena tepinya akan terpotong
                    tz, tx, ty = f["zoom"], (x + w / 2) * k, (y + h / 2) * k + atas
            z, cx, cy = (a + (b - a) * f["halus"] for a, b in ((z, tz), (cx, tx), (cy, ty)))
            if z < 1.004 and tz == 1:
                z = 1.0
            n = max((i for i, (m, *_) in enumerate(teks) if m <= nf), default=0)
            if teks[n][1] is None:  # kartu bagian menutup layar, langkah di baliknya tidak terlihat
                data, lama = kartu[teks[n][0]], None
                proses.stdin.write(data)
                continue
            garis = next((i for i, (awal, akhir, _) in enumerate(r["sorot"]) if awal <= t <= akhir), None)
            kini = (idx, path, n, round(z, 4), round(cx, 1), round(cy, 1), garis)
            if kini != lama:
                if (idx, path) != n_sumber:
                    if path not in bilah_ini:
                        bilah_ini[path] = bilah(r, lw, path)
                    sumber = Image.new("RGB", (lw, lh), PITA)
                    sumber.paste(bilah_ini[path], (0, 0))
                    with Image.open(r["frame"][idx][1]) as im:
                        sumber.paste(im.convert("RGB"), (0, atas))
                    if "potong" not in f:
                        sumber.paste(gambar_dock, (0, atas + tinggi_app))
                    n_sumber = idx, path
                sw, sh = (bw, bh) if "potong" in f else (lw / z, lh / z)
                sx = min(max(cx - sw / 2, 0), lw - sw)
                sy = min(max(cy - sh / 2, 0), lh - sh)
                kanvas.paste(sumber.resize((lebar, tinggi), Image.BICUBIC, box=(sx, sy, sx + sw, sy + sh)), (ax, ay))
                if garis is not None:
                    x, y, w, h = r["sorot"][garis][2]
                    skala = lebar / sw
                    x0, y0 = ax + (x * k - sx) * skala, ay + (y * k + atas - sy) * skala
                    ImageDraw.Draw(kanvas).rounded_rectangle((x0 - 9, y0 - 9, x0 + w * k * skala + 9, y0 + h * k * skala + 9),
                                                             radius=12, outline=channel["warna_aksen"], width=6)
                if n not in subtitle:
                    subtitle[n] = gambar_teks(f, *teks[n][1:], channel["warna_aksen"])
                kanvas.paste(subtitle[n], f["pita"][:2])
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


def format_video(brief):
    return ["tutorial"] if brief["mode"] == "tutorial" else ["demo", "demo-vertikal"]


def rekam(d):
    info = susun(d)
    scenes, mode = info["sb"]["scenes"], info["brief"]["mode"]
    if mode not in REKAM_APP:
        raise Gagal("demo_capture.py hanya untuk mode demo dan tutorial")
    skenario = baca_skenario(d, scenes) | {"tutorial": mode == "tutorial", "folder": d}
    wajib_disetujui(d, "demo", sidik_berkas(d / "demo.yaml"))
    if bersuara := any(a["berkas"] for a in info["adegan"]):
        wajib_disetujui(d, "audio", info["sidik"])
    # Nilai yang diketik dari environment variable ikut ditutup, walaupun lupa dicantumkan.
    skenario["sensor"] = list(dict.fromkeys([*skenario["redact_selectors"], *(
        x["fill"]["selector"] for x in skenario["steps"] if "fill" in x and x["fill"].get("env"))]))
    channel = profil(d, info["brief"])
    build, hasil = d / "build", {}
    for nama in FORMAT:  # video lama tidak boleh tertukar dengan rekaman yang gagal
        (build / f"{nama}.mp4").unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        tmp = pathlib.Path(tmp)
        (tmp / "frame").mkdir()
        r = rekam_satu(p, skenario, [a["detik"] for a in info["adegan"]], channel["warna_aksen"], tmp / "frame")
        for nama in sorted(format_video(info["brief"]), reverse=True):  # vertikal dulu: batas durasinya paling ketat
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
            hasil[nama] = (folder / "jadi.mp4", sum(detik), detik)
        for nama, (f, *_) in hasil.items():  # keduanya baru muncul setelah keduanya berhasil
            sementara = build / f"{nama}.part.mp4"
            shutil.copyfile(f, sementara)
            os.replace(sementara, build / f"{nama}.mp4")
    for nama, (_, detik, _) in hasil.items():
        tiap = 3 if mode == "tutorial" else 1  # detik per gambar
        ff("-i", build / f"{nama}.mp4", "-vf", f"fps=1/{tiap}:round=up,scale={200 if 'potong' in FORMAT[nama] else 320}:-2,tile=6x{-(-int(detik / tiap + 1) // 6)}",
           "-frames:v", "1", "-update", "1", build / f"lembar-{nama}.jpg")
    catat_sidik(d, pratinjau=sidik_video(d))
    peringatan = info["peringatan"]
    if urllib.parse.urlsplit(skenario["base_url"]).hostname not in {"localhost", "127.0.0.1", "::1"}:
        peringatan.append("base_url bukan localhost, pastikan isinya data dummy")
    mulai = itertools.accumulate([0, *next(iter(hasil.values()))[2]])
    bab = [{"mulai": jam(t), "judul": s["layar"]} for t, s in zip(mulai, scenes) if s["template"] == "chapter-card"]
    return {"tonton": [str(build / f"{n}.mp4") for n in hasil], **({"bab": bab} if bab else {}), "detik": {n: round(t, 1) for n, (_, t, _) in hasil.items()},
            "sensor": r["sensor"], "peringatan": peringatan}


def sidik_video(d):
    berkas = [d / "build" / f"{n}.mp4" for n in format_video(baca_brief(d))]
    if not all(f.is_file() for f in berkas):
        raise Gagal("rekaman belum ada, jalankan demo_capture.py rekam dulu")
    return hashlib.sha256("".join(map(sidik_berkas, berkas)).encode()).hexdigest()


def penuh(d):
    wajib_disetujui(d, "pratinjau", sidik_video(d))
    out = d / "out"
    out.mkdir(exist_ok=True)
    nama_video = format_video(baca_brief(d))
    for nama in nama_video:
        probe(d / "build" / f"{nama}.mp4")
        shutil.copyfile(d / "build" / f"{nama}.mp4", out / f"{nama}.mp4")
    return {"video": [str(out / f"{n}.mp4") for n in nama_video], "lanjut": "lengkapi metadata, lalu jalankan validate.py"}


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
