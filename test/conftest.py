import json
import pathlib
import sys

import pytest
import yaml
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills/kvidi/scripts"))
import gate  # noqa: E402

BRIEF = {
    "slug": "traefik-homelab", "channel": "homelab", "mode": "shorts",
    "penonton": "pemilik homelab yang lupa nomor port",
    "alasan_tonton": "bisa membuka semua app lewat nama domain",
    "sumber_uang": "iklan, affiliate", "autocomplete": "ya",
    "kendala": "router tidak ditemukan karena label belum dipasang", "hasil": "semua app dibuka lewat nama",
    "pendapat": "tidak layak kalau appnya cuma satu",
}
NASKAH = """---
slug: traefik-homelab
channel: homelab
mode: shorts
status: draft
approved_by:
---

## s01
narasi: Saya lupa port Jellyfin terus. [jeda]
layar: Port 8096? 3000? 9443?
suara: rekaman

## s02
narasi: Sekarang cukup ketik *namanya*.
layar:
suara: tts
"""
STORYBOARD = {
    "channel": "homelab", "format": "shorts", "slug": "traefik-homelab",
    "judul": "App Homelab Pakai Domain Sendiri",
    "outline": ["lupa port", "pasang traefik", "buka lewat nama"],
    "related_video": "https://youtu.be/dQw4w9WgXcQ",
    "scenes": [
        {"id": "s01", "template": "kinetic-text", "suara": "rekaman", "jeda_setelah": 0.6,
         "text": "Saya lupa port Jellyfin terus.", "layar": "Port 8096? 3000? 9443?",
         "sumber": ["bukti/dashboard.png"], "assets": [], "redact": [], "aman": True},
        {"id": "s02", "template": "screenshot-zoom", "suara": "tts", "jeda_setelah": 0.3,
         "text": "Sekarang cukup ketik namanya.", "assets": ["bukti/dashboard.png"],
         "redact": [{"x": 10, "y": 10, "w": 50, "h": 20}], "aman": True},
    ],
}


CHANNELS = {"channels": {
    "homelab": {"nama": "Homelab Contoh", "bahasa": "id", "warna_dasar": "#0F172A", "warna_aksen": "#22D3EE"},
    "game": {"nama": "Game Contoh", "bahasa": "en", "warna_dasar": "#111111", "warna_aksen": "#F97316", "gameplay": True},
}}


class Proyek:
    """Satu folder video yang lolos G0 sampai G5. Tiap test merusak satu hal."""

    def __init__(self, root):
        self.root = root
        self.dir = root / "videos" / "traefik-homelab"
        (self.dir / "bukti").mkdir(parents=True)
        Image.new("RGB", (800, 600)).save(self.dir / "bukti/dashboard.png")
        self.channels()
        self.brief()
        self.csv([(24, 50_000, 100)] * 10)
        self.tulis("naskah.md", NASKAH)
        gate.setujui(self.dir, "pemilik")
        self.sb = json.loads(json.dumps(STORYBOARD))
        self.simpan()

    def tulis(self, nama, isi):
        path = self.dir / nama
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(isi, encoding="utf-8")

    def channels(self, **ubah):
        """Tulis channels.json, dengan perubahan pada profil homelab."""
        data = json.loads(json.dumps(CHANNELS))
        data["channels"]["homelab"].update(ubah)
        (self.root / "channels.json").write_text(json.dumps(data), encoding="utf-8")

    def brief(self, **ubah):
        self.tulis("brief.yaml", yaml.safe_dump({**BRIEF, **ubah}))

    def csv(self, baris, pemisah=","):
        isi = [pemisah.join(["judul", "umur_bulan", "subscriber", "views"])]
        isi += [pemisah.join(["video", *map(str, b)]) for b in baris]
        self.tulis("lorong-sepi.csv", "\n".join(isi))

    def simpan(self):
        self.tulis("storyboard.json", json.dumps(self.sb))

    def naskah(self, lama, baru):
        """Ubah naskah lalu setujui ulang, supaya yang diuji bukan G3."""
        self.tulis("naskah.md", (self.dir / "naskah.md").read_text(encoding="utf-8").replace(lama, baru))
        gate.setujui(self.dir, "pemilik")

    def referensi(self, *url, **ubah):
        """Catat sumber lengkap untuk tiap URL, lalu setujui ulang."""
        isian = {"judul": "Dokumen contoh", "penerbit": "Lembaga Contoh", "jenis": "standar", "dicek": "2026-12-20",
                 "kutipan": "Kalimat persis dari halaman itu", "mendukung": "s01", **ubah}
        self.tulis("referensi.md", "\n\n".join(
            "\n".join([f"## {u}", *[f"{k}: {v}" for k, v in isian.items()]]) for u in url) + "\n")
        gate.setujui(self.dir, "pemilik")

    def hasil(self, nama):
        return gate.GERBANG[nama](self.dir)


@pytest.fixture
def p(tmp_path):
    return Proyek(tmp_path)
