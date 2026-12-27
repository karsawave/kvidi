# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6,<7", "pillow>=10,<14"]
# ///
"""Storyboard ke video. Untuk Shorts, jalankan berurutan dengan persetujuan pemilik di antaranya.

  uv run scripts/render.py audio videos/<slug>       build/audio-preview.wav, lalu P1
  uv run scripts/render.py pratinjau videos/<slug>   build/preview.mp4, lembar.jpg, still-N.jpg, lalu P2
  uv run scripts/render.py penuh videos/<slug>       out/*.mp4

Untuk video panjang, hanya kartu kemasannya:
  uv run scripts/render.py kartu videos/<slug>       out/intro.mp4, chapter-XX.mp4, end-card.mp4, lower-third.mov

Butuh ffmpeg, Node.js 22.19+, dan: npm ci --ignore-scripts --prefix engine
Adegan yang tidak berubah diambil dari cache. Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import array
import difflib
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from dataclasses import dataclass

from PIL import Image

import scene3d
import sensor
import simulasi
from gate import (KUTIPAN, REKAM_APP, REF, SIMULASI, Gagal, baca, baca_brief, baca_json, baca_storyboard, catatan_kutipan, di_dalam,
                  kata, letak_kata, profil, wajib_lolos)
from validate import MAKS_TUTORIAL, jalankan, loudness, probe

SKILL = REF.parent
ENGINE = SKILL / "engine/node_modules"
FPS = 30
MAKS_DETIK = 57.9  # batas 58 dikurangi bantalan akhir AAC
TEMPLATE = {"kinetic-text", "screenshot-zoom", "code", "terminal", "end-card", SIMULASI, KUTIPAN} | scene3d.TEMPLATE3D
KARTU = {"title": ("intro", 3), "chapter-card": ("chapter", 3), "end-card": ("end-card", 20), "lower-third": ("lower-third", 5)}
PASANG = f"mesin render belum dipasang, jalankan: npm ci --ignore-scripts --prefix {SKILL / 'engine'}"
LANGKAH = 0.02  # detik per jendela analisis suara
GERAK = 0.7  # detik per gerakan zoom, sama dengan durasinya di shorts.html
MAKS_DIAM = 4  # detik
JEDA_PANJANG = 0.6  # detik tanpa ucapan sebelum musik ikut turun
TURUN_MUSIK = 20  # dB selama jeda panjang, karena kompresor yang lepas menaikkannya 10 sampai 16 dB
EFEK_DB = -24  # bagian terkeras efek suara, sekitar 6 sampai 10 dB di bawah ucapan


# ---------- alat luar ----------
def ff(*arg):
    r = jalankan("ffmpeg", "-hide_banner", "-v", "error", "-y", *arg)
    if r.returncode:
        raise Gagal(f"ffmpeg gagal: {r.stderr.strip()[-400:]}")


def lingkungan():
    """HyperFrames bisa membaca kunci API, jadi semua rahasia dibuang dari environment-nya."""
    env = {k: v for k, v in os.environ.items() if not re.search(r"KEY|TOKEN|SECRET|PASS|CREDENTIAL", k, re.I)}
    return env | {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1",
                  "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_NO_AUTO_INSTALL": "1"}


def hyperframes(perintah, folder, *arg):
    cli = ENGINE / "hyperframes/bin/hyperframes.mjs"
    if not cli.exists():
        raise Gagal(PASANG)
    try:
        r = subprocess.run(["node", str(cli), perintah, str(folder), "--json", *map(str, arg)], env=lingkungan(),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    except subprocess.TimeoutExpired:
        raise Gagal(f"hyperframes {perintah} tidak selesai dalam 15 menit") from None
    try:
        hasil = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        hasil = {}
    if r.returncode:
        pesan = [f"{t.get('code')}: {t.get('message')}" for b in hasil.values() if isinstance(b, dict)
                 for t in b.get("findings") or [] if t.get("severity") == "error"]
        raise Gagal(f"hyperframes {perintah} gagal: {'; '.join(pesan) or (r.stderr or r.stdout).strip()[-500:]}")
    return hasil


# ---------- audio ----------
@dataclass
class Ucapan:
    bagian: list  # [(mulai, selesai)] bagian yang bersuara
    variasi: float  # simpangan volume antar potongan 0,4 detik, dalam dB


def volume_jendela(f, hz=8000):
    """Volume tiap LANGKAH detik dalam dB, atau None kalau berkasnya bukan audio."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", str(hz), "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        return None
    sampel, n = array.array("h", r.stdout), int(hz * LANGKAH)
    return [20 * math.log10(max(1, math.sqrt(sum(x * x for x in sampel[i:i + n]) / n)) / 32768)
            for i in range(0, len(sampel) - n + 1, n)]


def siapkan_efek(d, s, detik, bagian, waktu={}):
    """Mulai tepat di bunyinya (hening di awal rekaman dibuang), lebih pelan dari ucapan, dan tidak lewat dari adegannya."""
    if not (efek := s.get("efek")):
        return None
    f = d / efek["berkas"]
    db = volume_jendela(f, 48000)  # klik pendek kehilangan nada tingginya di 8 kHz
    if not db:
        raise Gagal(f"{s['id']}: efek {efek['berkas']} rusak atau bukan audio")
    if max(db) < -55:
        raise Gagal(f"{s['id']}: efek {efek['berkas']} hening")
    awal = next(i for i, v in enumerate(db) if v > max(db) - 25) * LANGKAH
    t = detik_kata(s["text"], efek["pada"], bagian, waktu)
    return {"berkas": f, "awal": awal, "t": t, "lama": min(len(db) * LANGKAH - awal, detik - t), "gain": EFEK_DB - max(db)}


def ucapan(f):
    """Cari bagian yang diucapkan dari volume, relatif terhadap volume terkerasnya."""
    if not f.is_file():
        raise Gagal(f"audio/{f.name} belum ada")
    db = volume_jendela(f)
    if db is None:
        raise Gagal(f"audio/{f.name} rusak atau bukan audio")
    keras = sorted(db)[int(len(db) * 0.95)] if db else -99
    if keras < -55:
        raise Gagal(f"audio/{f.name} hening")
    bagian = []
    for i, v in enumerate(db):
        if v > keras - 30:
            t = i * LANGKAH
            if bagian and t - bagian[-1][1] < 0.14:  # celah antar suku kata, bukan jeda
                bagian[-1][1] = t + LANGKAH
            else:
                bagian.append([t, t + LANGKAH])
    lantang = [statistics.fmean(p) for j in range(0, len(db), 20) if (p := [v for v in db[j:j + 20] if v > keras - 30])]
    return Ucapan([tuple(b) for b in bagian], statistics.pstdev(lantang))


def pecah_penuh(kalimat, lebar):
    baris = []
    for k in kalimat.split():
        if baris and len(baris[-1]) + 1 + len(k) <= lebar:
            baris[-1] += " " + k
        else:
            baris.append(k)
    return baris


def waktu_ucap(bagian, porsi, toleransi=0.7):
    """Perkiraan detik saat `porsi` narasi (0 sampai 1) sudah diucapkan, dan awal ucapan setelah jeda terdekat."""
    sisa, t = sum(b - a for a, b in bagian) * porsi, 0.0
    for a, b in bagian:
        if sisa <= b - a:
            t = a + sisa
            break
        sisa -= b - a
    dekat = min((a for a, _ in bagian[1:]), key=lambda a: abs(a - t), default=None)
    return t, dekat if dekat is not None and abs(dekat - t) < toleransi else None


def dengar(tugas, bahasa):
    """Kata dan detiknya untuk tiap {"audio", "teks"}, dari waktu_kata.py. None kalau alatnya tidak bisa jalan."""
    skrip = pathlib.Path(__file__).with_name("waktu_kata.py")
    try:
        r = subprocess.run([os.environ.get("UV") or "uv", "run", "--no-project", "--script", str(skrip)],
                           input=json.dumps({"bahasa": bahasa, "tugas": tugas}).encode(), capture_output=True, timeout=1800,
                           env=lingkungan() | {"HF_HUB_DISABLE_TELEMETRY": "1"})
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def daftar_pada(s):
    zoom = s.get("zoom") or []
    isi = [*(zoom if isinstance(zoom, list) else [zoom]), *(s.get("sorot") or []), s.get("stabilo"), s.get("efek")]
    return list(dict.fromkeys(x["pada"] for x in isi if isinstance(x, dict) and x.get("pada")))


def cocokkan(teks, daftar, terdengar, bagian):
    """{pada: detik} untuk kata yang dikenali di audio. `terdengar` dan `bagian` memakai awal waktu yang sama."""
    naskah = kata(teks)
    audio = [(k, t) for tulisan, t in terdengar for k in kata(tulisan)]
    pasangan = {b.a + i: audio[b.b + i][1] for b in
                difflib.SequenceMatcher(None, naskah, [k for k, _ in audio], autojunk=False).get_matching_blocks()
                for i in range(b.size)}
    hasil = {}
    for pada in daftar:
        cari = kata(pada)
        n = next((i for i in range(len(naskah)) if naskah[i:i + len(cari)] == cari), None)
        t = pasangan.get(n)
        # Kata di tengah hening sebenarnya baru mulai di bagian bersuara berikutnya. Di luar audio berarti salah dengar.
        mulai = next((a for a, b in bagian if b > t + 0.1), None) if t is not None and t >= 0 else None
        if mulai is not None:
            hasil[pada] = max(t, mulai)
    return hasil


def waktu_kata(d, adegan, bahasa):
    """Isi a["waktu"] = {pada: detik di adegan}. Hasilnya disimpan di build/, supaya sama di ketiga perintah."""
    tugas = []
    for a in adegan:
        a["waktu"] = {}
        if a["berkas"] and daftar_pada(a["scene"]):
            teks = re.sub(r"\[[^\]]*\]|<[^>]*>|\*", "", a["scene"]["text"])
            alat = pathlib.Path(__file__).with_name("waktu_kata.py").read_bytes()
            sidik = hashlib.sha256(b"|".join([a["berkas"].read_bytes(), teks.encode(), bahasa.encode(), alat])).hexdigest()[:16]
            tugas.append((a, teks, d / f"build/kata-{sidik}.json"))
    baru = [t for t in tugas if not t[2].is_file()]
    if baru:
        hasil = dengar([{"audio": str(a["berkas"].resolve()), "teks": teks} for a, teks, _ in baru], bahasa)
        for (_, _, f), isi in zip(baru, hasil or []):
            f.parent.mkdir(exist_ok=True)
            sementara = f.with_suffix(".part")
            sementara.write_text(json.dumps(isi, ensure_ascii=False), encoding="utf-8")
            os.replace(sementara, f)
    peringatan = []
    for a, _, f in tugas:
        s = a["scene"]
        isi = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else "tidak bisa dicari di audio (waktu_kata.py gagal, cek internet)"
        if isinstance(isi, list):
            a["waktu"] = cocokkan(s["text"], daftar_pada(s), [(k, t - a["awal"]) for k, t in isi], a["bagian"])
        if lewat := [p for p in daftar_pada(s) if p not in a["waktu"]]:
            sebab = isi if isinstance(isi, str) else "tidak ditemukan di audio"
            peringatan.append(f'{a["id"]}: pada "{", ".join(lewat)}" {sebab}, waktunya perkiraan dan bisa meleset 2 detik')
    return peringatan


def detik_kata(teks, pada, bagian, waktu={}):
    """Dari audionya kalau dikenali. Kalau tidak, perkiraan dari jumlah huruf."""
    if pada in waktu:
        return waktu[pada]
    porsi, setelah_jeda = letak_kata(teks, pada)[0]
    t, dekat = waktu_ucap(bagian, porsi, 1.2)  # lebih longgar dari caption, karena katanya pasti setelah jeda
    return dekat if setelah_jeda and dekat is not None else t


def waktu_gerak(s, detik, bagian, waktu={}):
    """Return (langkah zoom, {nomor baris: sorotan}, peringatan). Tiap langkah dan sorotan punya detik mulai `t`."""
    zoom, sorot, peringatan = [], {}, []
    if s["template"] == "screenshot-zoom" and s.get("zoom"):
        for z in s["zoom"] if isinstance(s["zoom"], list) else [s["zoom"]]:
            # Kamera berangkat sedikit lebih awal, supaya sampai saat katanya diucapkan.
            t = max(0, detik_kata(s["text"], z["pada"], bagian, waktu) - 0.3) if z.get("pada") else min(0.5, detik * 0.2)
            if zoom and t - zoom[-1]["t"] < GERAK:
                raise Gagal(f"{s['id']}: langkah zoom ke-{len(zoom) + 1} terlalu dekat dengan sebelumnya, beri jarak minimal {GERAK} detik")
            zoom.append({**z, "t": round(t, 3)})
        if zoom[-1].get("pada") and zoom[-1]["t"] + GERAK + 1 > detik:
            peringatan.append(f"{s['id']}: zoom terakhir ditahan kurang dari 1 detik, hampir tidak sempat dibaca")
    elif s["template"] in {"code", "terminal"}:
        for x in s.get("sorot") or []:
            x = x if isinstance(x, dict) else {"baris": x}
            t = detik_kata(s["text"], x["pada"], bagian, waktu) if x.get("pada") else 0
            sorot[x["baris"]] = {"t": round(t, 3), "nada": x.get("nada")}
    elif s["template"] == KUTIPAN and (x := s.get("stabilo")):
        t = detik_kata(s["text"], x["pada"], bagian, waktu) if x.get("pada") else 0
        sorot["stabilo"] = {"t": round(t, 3), "teks": x["teks"]}
    return zoom, sorot, peringatan


def susun_caption(teks, bagian, durasi, lebar=24, pecah=pecah_penuh):
    """Pecah per kalimat, maksimal 2 baris x lebar karakter. Waktunya dibagi menurut jumlah huruf
    di sepanjang bagian bersuara, lalu ditempelkan ke awal ucapan setelah jeda terdekat."""
    potongan = []
    for kalimat in re.split(r"(?<=[.!?])\s+", teks.strip()):
        baris = pecah(kalimat, lebar)
        potongan += ["\n".join(baris[i:i + 2]) for i in range(0, len(baris), 2)]
    total_huruf = sum(map(len, potongan))
    mulai, lewat = [], 0
    for p in potongan:
        t, dekat = waktu_ucap(bagian, lewat / total_huruf)
        if mulai and dekat is not None and dekat > mulai[-1] + 0.3:
            t = dekat
        mulai.append(round(t, 3) if mulai else 0)
        lewat += len(p)
    akhir = [*mulai[1:], durasi]
    return [{"mulai": a, "lama": round(max(0.05, b - a), 3), "teks": p} for a, b, p in zip(mulai, akhir, potongan)]


def tulis_audio(adegan, tujuan):
    """Sambung audio semua adegan. Tiap adegan tepat sepanjang detik-nya, sisanya hening."""
    # Rekaman dan TTS disamakan per kelompok, supaya beda volume antar emosi tetap ada.
    gain = {j: -18 - statistics.median(a["lufs"] for a in adegan if a["berkas"] and a["suara"] == j)
            for j in {a["suara"] for a in adegan if a["berkas"]}}
    masukan, saring = [], []
    for n, a in enumerate(adegan):
        if a["berkas"]:
            masukan += ["-ss", f"{a['awal']:.3f}", "-t", f"{a['bicara']:.3f}", "-i", a["berkas"]]
            proses = f"volume={gain[a['suara']]:.2f}dB,afade=t=in:d=0.01,"
        else:
            masukan += ["-f", "lavfi", "-t", "0.1", "-i", "anullsrc=r=48000:cl=mono"]
            proses = ""
        sampel = round(a["detik"] * 48000)
        saring.append(f"[{n}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,{proses}"
                      f"apad=whole_len={sampel},atrim=end_sample={sampel}[{'u' if a.get('efek') else 'a'}{n}]")
    for n, a in enumerate(adegan):
        if e := a.get("efek"):
            pudar = min(0.15, e["lama"] / 2)
            saring.append(f"[{masukan.count('-i')}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono,volume={e['gain']:.2f}dB,"
                          f"afade=t=out:st={e['lama'] - pudar:.3f}:d={pudar:.3f},adelay={round(e['t'] * 1000)}[e{n}];"
                          f"[u{n}][e{n}]amix=inputs=2:duration=first:normalize=0[a{n}]")
            masukan += ["-ss", f"{e['awal']:.3f}", "-t", f"{e['lama']:.3f}", "-i", e["berkas"]]
    gabung = "".join(f"[a{n}]" for n in range(len(adegan))) + f"concat=n={len(adegan)}:v=0:a=1,pan=stereo|c0=c0|c1=c0[o]"
    sementara = tujuan.with_suffix(".part.wav")
    try:
        ff(*masukan, "-filter_complex", ";".join([*saring, gabung]), "-map", "[o]", "-bitexact", "-c:a", "pcm_s24le", sementara)
        os.replace(sementara, tujuan)
    finally:
        sementara.unlink(missing_ok=True)


def susun(d):
    """Ukur semua audio dan tulis build/audio-preview.wav. Dipakai ketiga perintah."""
    wajib_lolos(d)
    sb, brief = baca_storyboard(d), baca_brief(d)
    if brief["mode"] not in {"shorts", "demo", "tutorial"}:
        raise Gagal("audio dan pratinjau hanya untuk mode shorts, demo, dan tutorial. Untuk longform pakai perintah kartu")
    boleh = {"shorts": TEMPLATE, "demo": {"demo-clip"}, "tutorial": {"demo-clip", "chapter-card"}}[brief["mode"]]
    maks = MAKS_TUTORIAL if brief["mode"] == "tutorial" else MAKS_DETIK
    adegan, peringatan = [], []
    for s in sb["scenes"]:
        i = s["id"]
        if s.get("template") not in boleh:
            raise Gagal(f"{i}: template {s.get('template')} belum tersedia, pilih {', '.join(sorted(boleh))}")
        jeda = s.get("jeda_setelah", 0.3)
        if type(jeda) not in (int, float) or not 0 <= jeda <= 3:
            raise Gagal(f"{i}: jeda_setelah harus angka 0 sampai 3")
        a = {"id": i, "scene": s, "suara": s.get("suara")}
        if s.get("suara") is None:  # kartu tanpa narasi
            a.update(berkas=None, detik=float(s.get("durasi", 2)), bagian=[])
        elif s["suara"] == "tanpa":  # demo dan tutorial: minimal sepanjang waktu membaca teksnya
            a.update(berkas=None, detik=max(1.5, len(kata(s["layar"])) / 2.5 + 0.5), bagian=[])
        else:
            f = d / "audio" / pathlib.Path(s.get("audio") or f"{i}.wav").name
            u = ucapan(f)
            awal = max(0, u.bagian[0][0] - 0.1)  # hening di ujung rekaman dibuang
            bicara = u.bagian[-1][1] + 0.15 - awal
            a.update(berkas=f, awal=awal, detik=bicara + jeda, bicara=bicara, lufs=loudness(f)[0],
                     bagian=[(x - awal, y - awal) for x, y in u.bagian])
            tempo = len(kata(s.get("text"))) / sum(y - x for x, y in u.bagian)
            if tempo > 3.5:
                peringatan.append(f"{i}: tempo {tempo:.1f} kata per detik, terlalu cepat untuk dicerna")
            if bicara > 4 and len(u.bagian) == 1:
                peringatan.append(f"{i}: {bicara:.0f} detik tanpa jeda")
            if bicara > 2 and u.variasi < 1.5:
                peringatan.append(f"{i}: volume terlalu datar")
        a["frame"] = math.ceil(a["detik"] * FPS - 1e-6)
        a["detik"] = a["frame"] / FPS
        if s["template"] in scene3d.TEMPLATE3D and a["detik"] > scene3d.MAKS_DETIK:
            raise Gagal(f"{i}: adegan 3D {a['detik']:.1f} detik, maksimal {scene3d.MAKS_DETIK:.0f}. Pecah narasinya jadi dua adegan")
        adegan.append(a)
    peringatan += waktu_kata(d, adegan, profil(d, brief)["bahasa"])
    for a in adegan:
        i, s = a["id"], a["scene"]
        a["zoom"], a["sorot"], pesan = waktu_gerak(s, a["detik"], a["bagian"], a["waktu"])
        peringatan += pesan
        a["efek"] = siapkan_efek(d, s, a["detik"], a["bagian"], a["waktu"])
        diam = s["template"] in {"code", "kinetic-text", "end-card", KUTIPAN} or s["template"] == "screenshot-zoom" and not s.get("zoom")
        if diam and a["detik"] > 5 and not any(x["t"] for x in a["sorot"].values()):
            peringatan.append(f"{i}: layar diam {a['detik']:.0f} detik, pecah adegan, atau tambahkan zoom, sorot, atau stabilo dengan pada")
    total = sum(a["detik"] for a in adegan)
    if total > maks:
        raise Gagal(f"total {total:.1f} detik, maksimal {maks}. Potong naskah, jangan percepat suara")
    if len(adegan) > 3 and max(a["detik"] for a in adegan) - min(a["detik"] for a in adegan) < 0.8:
        peringatan.append("durasi semua adegan hampir sama, ritmenya monoton")

    build = d / "build"
    build.mkdir(exist_ok=True)
    suara = build / "audio-preview.wav"
    tulis_audio(adegan, suara)
    return {"adegan": adegan, "peringatan": peringatan, "total": total, "suara": suara, "brief": brief, "sb": sb,
            "sidik": hashlib.sha256(suara.read_bytes()).hexdigest()}


def jeda_panjang(adegan):
    """[(mulai, selesai)] jeda di antara dua ucapan. Kartu tanpa narasi bukan jeda, musiknya tetap terdengar."""
    hasil, awal, akhir = [], 0.0, None
    for a in adegan:
        if not a["bagian"]:
            akhir = None
        for x, y in a["bagian"]:
            if akhir is not None and awal + x - akhir >= JEDA_PANJANG:
                hasil.append((round(akhir, 3), round(awal + x, 3)))
            akhir = awal + y
        awal += a["detik"]
    return hasil


def campur_musik(d, suara, nama, tujuan, jeda=()):
    """Musik 18 dB di bawah suara, turun lagi saat ada ucapan, dan paling pelan di jeda panjang. Tanpa itu kompresornya
    melepas musik tepat sebelum hasil diperlihatkan."""
    musik = d / "music" / pathlib.Path(nama).name
    if not musik.is_file():
        raise Gagal(f"music/{musik.name} belum ada")
    gain = loudness(suara)[0] - 18 - loudness(musik)[0]
    # Dilepas setelah ucapan mulai lagi, saat kompresor sudah menekan. Kalau lebih awal, musik melonjak sesaat.
    lereng = "+".join(f"clip(min((t-{a})/0.15,({b}+0.2-t)/0.2),0,1)" for a, b in jeda)
    turun = f",volume='pow(10,-{TURUN_MUSIK}/20*({lereng}))':eval=frame" if jeda else ""
    ff("-i", suara, "-stream_loop", "-1", "-i", musik, "-filter_complex",
       f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB[m];[0:a]asplit[s][k];"
       f"[m][k]sidechaincompress=threshold=0.02:ratio=3:attack=80:release=600{turun}[md];"
       "[s][md]amix=inputs=2:duration=first:normalize=0[o]", "-map", "[o]", "-c:a", "pcm_s24le", tujuan)


def master(masuk, tujuan):
    """Ukur, beri gain linear, lalu ukur hasilnya. Limiter hanya menahan puncak."""
    gain = -14 - loudness(masuk)[0]
    for _ in range(5):
        ff("-i", masuk, "-af", f"volume={gain:.2f}dB,aresample=192000,alimiter=limit=0.78:level=false:attack=5:release=60,"
           "aresample=48000", "-c:a", "aac", "-b:a", "192k", "-ac", "2", tujuan)
        lufs, _ = loudness(tujuan)
        if abs(lufs + 14) <= 0.4:
            return
        gain += -14 - lufs
    raise Gagal(f"loudness berhenti di {lufs} LUFS, puncak suara terlalu tajam. Rekam ulang dengan jarak mik lebih stabil")


# ---------- gambar ----------
def siapkan_gambar(f, redact, zoom, tujuan):
    """zoom: daftar kotak, boleh kosong. Kotak redaksi dibakar ke salinan gambar, jadi isi aslinya tidak pernah sampai ke browser."""
    with Image.open(f) as im:
        im = im.convert("RGBA")
    latar = Image.new("RGB", im.size, "white")
    latar.paste(im, mask=im.getchannel("A"))
    for k in redact or []:  # buram dari pola acak, bukan dari isi gambarnya
        x, y = math.floor(k["x"]), math.floor(k["y"])
        latar.paste(sensor.gambar_buram((math.ceil(k["x"] + k["w"]) - x + 1, math.ceil(k["y"] + k["h"]) - y + 1)), (x, y))
    w, h = latar.size
    for kotak in zoom:
        z = [kotak.get(n) for n in "xywh"] if isinstance(kotak, dict) else [None]
        if not all(type(n) in (int, float) for n in z) or min(z) < 0 or 0 in z[2:] or z[0] + z[2] > w or z[1] + z[3] > h:
            raise Gagal(f"zoom harus x, y, w, h di dalam gambar {w}x{h}")
    skala = min(1, 3200 / max(w, h))
    if skala < 1:
        latar = latar.resize((round(w * skala), round(h * skala)), Image.LANCZOS)
        zoom = [{**z, **{n: z[n] * skala for n in "xywh"}} for z in zoom]
    latar.save(tujuan / "gambar.png")
    return {"gambar": {"src": "gambar.png", "w": latar.width, "h": latar.height}, "zoom": zoom}


def siapkan_kode(d, s, sorot):
    semua = baca(d / s["assets"][0]).expandtabs(2).splitlines()
    a, b = s.get("baris") or [1, len(semua)]
    if not 1 <= a <= b <= len(semua):
        raise Gagal(f"{s['id']}: baris harus di antara 1 dan {len(semua)}")
    if b - a + 1 > 14:
        raise Gagal(f"{s['id']}: maksimal 14 baris supaya terbaca di HP, isi baris dengan [awal, akhir]")
    potong = semua[a - 1:b]
    lekuk = min((len(t) - len(t.lstrip()) for t in potong if t.strip()), default=0)
    kolom = max((len(t) - lekuk for t in potong), default=1)
    tanda = 2 if any(x["nada"] for x in sorot.values()) else 0  # kolom untuk tanda salah dan benar
    ukuran = min(44, int(634 / (max(1, kolom + tanda) * 0.6)))
    if ukuran < 26:
        raise Gagal(f"{s['id']}: {kolom} kolom terlalu lebar, maksimal {40 - tanda}. Pilih baris lain")
    return {"ukuran": ukuran, "baris": [{"teks": t[lekuk:], "sorot": sorot.get(n)} for n, t in enumerate(potong, a)]}


def data_channel(channel, s, detik):
    return {"template": s["template"], "layar": (s.get("layar") or "").strip(), "durasi": detik,
            "warna_dasar": channel["warna_dasar"], "warna_aksen": channel["warna_aksen"], "kanal": channel["nama"]}


def isi_template(nama, data, frame, channel, folder):
    for f in ("Inter", "JetBrainsMono"):
        shutil.copy(SKILL / f"assets/fonts/{f}.ttf", folder)
    gsap = ENGINE / "gsap/dist/gsap.min.js"
    if not gsap.exists():
        raise Gagal(PASANG)
    shutil.copy(gsap, folder)
    html = (SKILL / "assets/templates" / nama).read_text(encoding="utf-8")
    isi = json.dumps(data).replace("<", "\\u003c")  # teks naskah tidak bisa menutup <script>
    # HyperFrames membulatkan ke atas, jadi setengah frame lebih pendek menghasilkan jumlah frame yang tepat.
    for kunci, nilai in (("__DURASI__", f"{(frame - 0.5) / FPS:.4f}"), ("__BAHASA__", channel["bahasa"]), ("__DATA__", isi)):
        kepala, _, ekor = html.rpartition(kunci)  # yang pertama hanya komentar
        html = kepala + nilai + ekor
    (folder / "index.html").write_text(html, encoding="utf-8")


def tulis_proyek(d, a, pertama, channel, folder):
    s = a["scene"]
    template = s["template"]
    teks = re.sub(r"\[[^\]]*\]|<[^>]*>|\*", "", s.get("text") or "")
    data = {**data_channel(channel, s, a["detik"]), "pertama": pertama,
            "caption": susun_caption(" ".join(teks.split()), a["bagian"], a["detik"]) if teks.strip() else []}
    if template in scene3d.TEMPLATE3D:
        return scene3d.tulis(folder, s, (1080, 1920), a["frame"], channel, data["caption"])
    if template in {"kinetic-text", "end-card"} and not data["layar"]:
        raise Gagal(f"{a['id']}: template {template} butuh layar")
    if template in {"screenshot-zoom", "code", "terminal"} and len(s.get("assets") or []) != 1:
        raise Gagal(f"{a['id']}: template {template} butuh tepat satu berkas di assets")
    if template == "screenshot-zoom":
        data |= siapkan_gambar(d / s["assets"][0], s.get("redact"), a["zoom"], folder)
    elif template in {"code", "terminal"}:
        data |= siapkan_kode(d, s, a["sorot"])
    elif template == SIMULASI:
        data["sim"] = simulasi.hitung(d, s)[0]
    elif template == KUTIPAN:
        isi, catatan = catatan_kutipan(d, s)
        stabilo = a["sorot"].get("stabilo", {"t": 0, "teks": ""})
        awal = di_dalam(stabilo["teks"], isi)[0] if stabilo["teks"] else len(isi)
        akhir = awal + len(stabilo["teks"])
        data["kutipan"] = {"isi": [isi[:awal], isi[awal:akhir], isi[akhir:]], "t": stabilo["t"],
                           "penerbit": catatan["penerbit"], "dicek": catatan["dicek"]}
    isi_template("shorts.html", data, a["frame"], channel, folder)
    return len(teks) + len(data["layar"]) + sum(len(b["teks"]) for b in data.get("baris", [])) + len("".join(data.get("kutipan", {}).get("isi", [])))


def nama_cache(i, folder, ekstensi="mp4"):
    h = hashlib.sha256((SKILL / "engine/package.json").read_bytes())
    for f in sorted(folder.iterdir()):
        h.update(f.name.encode() + f.read_bytes())
    return f"{i}-{h.hexdigest()[:16]}.{ekstensi}"


def render_proyek(folder, tujuan, frame, *arg):
    """Periksa lalu render satu proyek. Berkas tujuan baru muncul setelah jumlah frame-nya cocok."""
    hyperframes("check", folder, "--no-craft")
    sementara = tujuan.with_suffix(f".part{tujuan.suffix}")
    try:
        # Mode software: di PC pemilik tangkapan lewat GPU jauh lebih lambat, dan hasilnya kurang seragam.
        hyperframes("render", folder, "-o", sementara, "-q", "delivery", "--no-browser-gpu", "--no-best-effort", *arg)
        if int(probe(sementara)[0].get("nb_frames", 0)) != frame:
            raise Gagal(f"{tujuan.stem}: jumlah frame hasil render tidak sesuai")
        os.replace(sementara, tujuan)
    finally:
        sementara.unlink(missing_ok=True)


def render_adegan(d, info, hanya_cache=False):
    channel = profil(d, info["brief"])
    simpan = d / "build/adegan"
    simpan.mkdir(exist_ok=True)
    dirender, pakai = [], set()
    for n, a in enumerate(info["adegan"]):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            a["padat"] = tulis_proyek(d, a, n == 0, channel, folder)
            a["video"] = simpan / nama_cache(a["id"], folder)
            pakai.add(a["video"])
            if a["video"].exists():
                continue
            if hanya_cache:  # ada yang berubah sejak pratinjau, jadi P2 pasti gugur
                wajib_disetujui(d, "pratinjau", None)
            if a["scene"]["template"] in scene3d.TEMPLATE3D:
                scene3d.render(folder, a["video"])
            else:
                render_proyek(folder, a["video"], a["frame"])
            dirender.append(a["id"])
    for f in simpan.glob("*.mp4"):
        if f not in pakai:
            f.unlink()
    return dirender


def gambar_diam(adegan):
    """Bagian yang gambarnya benar-benar tidak berubah, diukur dari videonya. Area caption (mulai y 1104) tidak ikut."""
    pesan = []
    for a in adegan:
        r = jalankan("ffmpeg", "-hide_banner", "-nostats", "-i", a["video"], "-vf",
                     f"crop=1080:1100:0:0,freezedetect=n=-60dB:d={MAKS_DIAM}", "-an", "-f", "null", "-")
        if r.returncode:
            raise Gagal(f"{a['id']}: gambar diam tidak bisa diperiksa: {r.stderr.strip()[-300:]}")
        akhir = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r.stderr)] + [a["detik"]]
        for mulai, selesai in zip(re.findall(r"freeze_start: ([\d.]+)", r.stderr), akhir):
            pesan.append(f"{a['id']}: gambar diam {selesai - float(mulai):.1f} detik mulai detik {float(mulai):.1f} adegan itu, "
                         "tambah langkah zoom, sorot dengan pada, atau potong")
    return pesan


# ---------- persetujuan ----------
def catat_sidik(d, **sidik):
    f = d / "build/sidik.json"
    lama = baca_json(f, dict) if f.exists() else {}
    f.write_text(json.dumps(lama | sidik, indent=2), encoding="utf-8")


def wajib_disetujui(d, tahap, sidik):
    f = d / "build/persetujuan.json"
    if not sidik or not f.exists() or baca_json(f, dict).get(tahap) != sidik:
        nama = {"audio": "P1 (audio)", "pratinjau": "P2 (pratinjau)", "demo": "demo.yaml"}[tahap]
        raise Gagal(f"{nama} belum disetujui untuk versi ini. Tunjukkan versi terbarunya ke pemilik, "
                    f"lalu jalankan gate.py setujui --tahap {tahap}")


def sidik_video(d, info):
    musik = info["sb"].get("music")
    f = d / "music" / pathlib.Path(musik).name if musik else None
    isi = [a["video"].name for a in info["adegan"]] + [info["sidik"]]
    if f and f.is_file():
        isi += [hashlib.sha256(f.read_bytes()).hexdigest(), f"turun {TURUN_MUSIK}"]  # aturan musik berubah, P2 diulang
    return hashlib.sha256("|".join(isi).encode()).hexdigest()


def gabung(d, info, musik, tujuan, *video):
    """Sambung adegan dan audio. Berkas tujuan baru muncul setelah semuanya berhasil."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        sumber = info["suara"]
        if musik:
            campur_musik(d, sumber, musik, tmp / "campur.wav", jeda_panjang(info["adegan"]))
            sumber = tmp / "campur.wav"
        master(sumber, tmp / "audio.m4a")
        daftar = tmp / "daftar.txt"
        daftar.write_text("".join("file '{}'\n".format(a["video"].resolve().as_posix().replace("'", "'\\''"))
                                  for a in info["adegan"]), encoding="utf-8")
        sementara = tujuan.with_suffix(".part.mp4")
        try:
            ff("-f", "concat", "-safe", "0", "-i", daftar, "-i", tmp / "audio.m4a", "-map", "0:v", "-map", "1:a",
               *(video or ("-c:v", "copy")), "-c:a", "copy", "-t", f"{info['total']:.4f}", "-movflags", "+faststart", sementara)
            os.replace(sementara, tujuan)
        finally:
            sementara.unlink(missing_ok=True)


# ---------- perintah ----------
def audio(d):
    info = susun(d)
    catat_sidik(d, audio=info["sidik"])
    return {"dengarkan": str(info["suara"]), "detik": round(info["total"], 1), "peringatan": info["peringatan"]}


def khusus_shorts(d):
    if baca_brief(d).get("mode") in REKAM_APP:
        raise Gagal("mode demo dan tutorial memakai demo_capture.py rekam, lalu demo_capture.py penuh")


def pratinjau(d):
    khusus_shorts(d)
    info = susun(d)
    wajib_disetujui(d, "audio", info["sidik"])
    dirender = render_adegan(d, info)
    build = d / "build"
    gabung(d, info, info["sb"].get("music"), build / "preview.mp4",
           "-vf", "scale=540:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p")
    kolom = min(10, math.ceil(info["total"]))
    ff("-i", build / "preview.mp4", "-vf", f"fps=1:round=up,scale=200:-2,tile={kolom}x{math.ceil(math.ceil(info['total']) / kolom)}",
       "-frames:v", "1", "-update", "1", build / "lembar.jpg")
    for f in build.glob("still-*.jpg"):
        f.unlink()
    for n, a in enumerate(sorted(info["adegan"], key=lambda a: -a["padat"])[:3], 1):
        ff("-ss", f"{a['detik'] * 0.6:.3f}", "-i", a["video"], "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt601",
           "-frames:v", "1", "-update", "1", "-q:v", "2", build / f"still-{n}.jpg")
    catat_sidik(d, pratinjau=sidik_video(d, info))
    return {"tonton": str(build / "preview.mp4"), "dirender": dirender, "peringatan": info["peringatan"] + gambar_diam(info["adegan"])}


def penuh(d):
    khusus_shorts(d)
    info = susun(d)
    wajib_disetujui(d, "audio", info["sidik"])
    render_adegan(d, info, hanya_cache=True)
    wajib_disetujui(d, "pratinjau", sidik_video(d, info))
    out = d / "out"
    out.mkdir(exist_ok=True)
    musik = info["sb"].get("music")
    hasil = {"shorts-youtube.mp4": musik, "shorts-tanpa-musik.mp4": None} if musik else {"shorts.mp4": None}
    for nama in {"shorts.mp4", "shorts-youtube.mp4", "shorts-tanpa-musik.mp4"} - set(hasil):
        (out / nama).unlink(missing_ok=True)  # sisa versi lama
    for nama, m in hasil.items():
        gabung(d, info, m, out / nama)
    return {"video": [str(out / n) for n in hasil], "lanjut": "lengkapi metadata, lalu jalankan validate.py"}


def kartu(d):
    """Kartu 16:9 video panjang. Pemilik yang merekam dan mengedit, jadi tidak ada P1 dan P2.
    judul-3d menggantikan title sebagai intro. alur-3d dan angka-3d menjadi klip 3d-<id>.mp4 untuk disisipkan pemilik."""
    wajib_lolos(d)
    brief, scenes = baca_brief(d), [s for s in baca_storyboard(d)["scenes"] if s.get("template") in KARTU.keys() | scene3d.TEMPLATE3D]
    if brief["mode"] != "longform":
        raise Gagal("kartu hanya untuk mode longform")
    jumlah = ["title" if s["template"] == "judul-3d" else s["template"] for s in scenes]
    for t in KARTU:
        if t not in jumlah or t != "chapter-card" and jumlah.count(t) > 1:
            raise Gagal(f"storyboard.json: butuh {'minimal' if t == 'chapter-card' else 'tepat'} satu adegan {t}")
    channel = profil(d, brief)
    out, f = d / "out", d / "build/kartu.json"
    out.mkdir(exist_ok=True)
    cache = baca_json(f, dict) if f.exists() else {}
    dirender, pakai, bab = [], set(), 0
    for s in scenes:
        if s["template"] in scene3d.TEMPLATE3D:
            nama = "intro" if s["template"] == "judul-3d" else f"3d-{s['id']}"
            detik = KARTU["title"][1] if nama == "intro" else s.get("durasi", 5)
            if type(detik) not in (int, float) or not 1 <= detik <= scene3d.MAKS_DETIK:
                raise Gagal(f"{s['id']}: durasi 1 sampai {scene3d.MAKS_DETIK:.0f} detik")
            tujuan = out / f"{nama}.mp4"
            pakai.add(tujuan.name)
            with tempfile.TemporaryDirectory() as tmp:
                folder = pathlib.Path(tmp) / "proyek"
                folder.mkdir()
                scene3d.tulis(folder, s, (1920, 1080), round(detik * FPS), channel)
                sidik = nama_cache(nama, folder)
                if tujuan.exists() and cache.get(tujuan.name) == sidik:
                    continue
                scene3d.render(folder, tujuan)
            cache[tujuan.name] = sidik
            f.write_text(json.dumps(cache, indent=2), encoding="utf-8")
            dirender.append(tujuan.name)
            continue
        nama, detik = KARTU[s["template"]]
        if not (s.get("layar") or "").strip():
            raise Gagal(f"{s['id']}: template {s['template']} butuh layar")
        data = data_channel(channel, s, detik)
        if nama == "chapter":
            bab += 1
            nama = f"chapter-{bab:02d}"
            data["nomor"] = str(bab)
        tujuan = out / (nama + (".mov" if nama == "lower-third" else ".mp4"))
        pakai.add(tujuan.name)
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            isi_template("kartu.html", data, detik * FPS, channel, folder)
            sidik = nama_cache(nama, folder)
            if tujuan.exists() and cache.get(tujuan.name) == sidik:
                continue
            render_proyek(folder, tujuan, detik * FPS, *(("--format", "mov") if nama == "lower-third" else ()))
        cache[tujuan.name] = sidik
        f.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        dirender.append(tujuan.name)
    for sisa in [*out.glob("chapter-*.mp4"), *out.glob("3d-*.mp4")]:
        if sisa.name not in pakai and sisa.name in cache:  # bab yang dihapus dari storyboard
            sisa.unlink()
    return {"dirender": dirender, "kartu": sorted(pakai)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("perintah", choices=["audio", "pratinjau", "penuh", "kartu"])
    ap.add_argument("folder", type=pathlib.Path)
    a = ap.parse_args()
    if not a.folder.is_dir():
        ap.error(f"folder {a.folder} tidak ada")
    if hilang := [n for n in ("ffmpeg", "ffprobe", "node") if not shutil.which(n)]:
        ap.error(f"{', '.join(hilang)} tidak ditemukan di PATH")
    try:
        hasil = {"audio": audio, "pratinjau": pratinjau, "penuh": penuh, "kartu": kartu}[a.perintah](a.folder)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
