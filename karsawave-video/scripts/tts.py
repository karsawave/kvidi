# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "pillow>=10"]
# ///
"""Narasi ke audio per adegan dengan kloning suara pemilik (Gemini TTS).

  uv run scripts/tts.py suara-baru sampel.wav persetujuan.wav   sekali saja, menulis suara.json
  uv run scripts/tts.py buat videos/<slug> [--adegan s02]       --adegan memaksa rekam ulang satu adegan
  uv run scripts/tts.py pilih videos/<slug> s01 2               pakai versi 2 untuk hook

Butuh GEMINI_API_KEY dari akun berbayar. Naskah dan sampel suara dikirim ke Google.
Hanya adegan bersuara "tts" yang dibuat. Rekaman asli tidak pernah ditimpa.
Kode keluar: 0 berhasil, 1 gagal, 2 perintah salah.
"""
import argparse
import base64
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import wave

from gate import Gagal, adegan_naskah, baca_brief, baca_json, baca_naskah, baca_storyboard, wajib_lolos

URL = "https://generativelanguage.googleapis.com/v1beta"
MODEL = "gemini-3.8-flash-tts"
VERSI_HOOK = 3
TUNGGU = 5  # detik sebelum mencoba lagi, dikali nomor percobaan


def kirim(jalur, isi):
    kunci = os.environ.get("GEMINI_API_KEY")
    if not kunci:
        raise Gagal("GEMINI_API_KEY belum diatur sebagai environment variable")
    minta = urllib.request.Request(f"{URL}/{jalur}", json.dumps(isi).encode(),
                                   {"x-goog-api-key": kunci, "Content-Type": "application/json"})
    for coba in range(1, 4):
        try:
            with urllib.request.urlopen(minta, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            pesan = f"Gemini menolak permintaan ({e.code}): {e.read(500).decode(errors='replace')}"
            if e.code != 429 and e.code < 500:
                raise Gagal(pesan) from None
        except (urllib.error.URLError, TimeoutError) as e:
            pesan = f"Gemini tidak bisa dihubungi: {e}"
        if coba < 3:
            time.sleep(TUNGGU * coba)
    raise Gagal(pesan)


def detik_wav(isi, nama):
    try:
        with wave.open(io.BytesIO(isi)) as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError):
        raise Gagal(f"{nama} bukan WAV yang sah") from None


def daftar_suara(sampel, persetujuan, root):
    klip = {}
    for nama, f in (("source_audio", sampel), ("consent_audio", persetujuan)):
        if not f.is_file():
            raise Gagal(f"{f} belum ada")
        isi = f.read_bytes()
        detik = detik_wav(isi, f.name)
        if nama == "source_audio" and not 10 <= detik <= 30:
            raise Gagal(f"{f.name} berdurasi {detik:.1f} detik, sampel harus 10 sampai 30 detik")
        klip[nama] = {"mime_type": "audio/wav", "data": base64.b64encode(isi).decode()}
    balas = kirim("voices", {"store": True, "voice": {
        "model": MODEL, "type": "replicated", "display_name": "karsawave-video", "replicated": klip}})
    # Bentuk balasan REST belum didokumentasikan, jadi kedua kemungkinan diterima.
    id_suara = balas.get("id") or (balas.get("voice") or {}).get("id")
    if not id_suara:
        raise Gagal(f"balasan Gemini tidak berisi id suara, kuncinya: {', '.join(balas)}")
    (root / "suara.json").write_text(json.dumps({"id": id_suara, "model": MODEL}, indent=2), encoding="utf-8")
    return {"suara": str(root / "suara.json")}


def ucapan(narasi, pelafalan):
    """Penanda naskah ke bentuk yang dipahami Gemini."""
    teks = narasi.replace("[jeda panjang]", "<long pause>").replace("[jeda]", "<short pause>")
    teks = re.sub(r"\[[^\]]*\]", " ", teks).replace("*", "")
    for tulis, baca in pelafalan.items():
        teks = re.sub(rf"\b{re.escape(str(tulis))}\b", lambda _: str(baca), teks, flags=re.I)
    return " ".join(teks.split())


def sintesis(teks, gaya, suara):
    isi = {"type": "text", "text": teks}
    if gaya:
        isi["annotations"] = [{"type": "speech_metadata", "style": gaya}]
    balas = kirim("interactions", {
        "model": suara["model"], "input": [{"type": "user_input", "content": [isi]}],
        "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": suara["id"]}]}})
    for langkah in balas.get("steps") or []:
        for c in langkah.get("content") or [] if langkah.get("type") == "model_output" else []:
            if c.get("type") == "audio":
                audio = base64.b64decode(c["data"])
                return audio, detik_wav(audio, "audio dari Gemini")
    raise Gagal("balasan Gemini tidak berisi audio")


def tulis(f, isi):
    sementara = f.with_suffix(".part")
    sementara.write_bytes(isi)
    os.replace(sementara, f)


def buat(d, adegan=None):
    wajib_lolos(d)
    berkas_suara = d.resolve().parents[1] / "suara.json"
    if not berkas_suara.exists():
        raise Gagal("suara.json belum ada, jalankan suara-baru dulu")
    suara = baca_json(berkas_suara, dict)
    pelafalan = baca_brief(d).get("pelafalan") or {}
    scenes = baca_storyboard(d)["scenes"]
    naskah = adegan_naskah(baca_naskah(d)[1])  # penanda jeda hanya ada di naskah
    daftar = [s["id"] for s in scenes if s.get("suara") == "tts" and naskah[s["id"]].get("narasi")]
    if adegan and adegan not in daftar:
        raise Gagal(f"{adegan} bukan adegan tts, pilihannya: {', '.join(daftar) or 'tidak ada'}")

    folder = d / "audio"
    folder.mkdir(exist_ok=True)
    catatan_f = folder / "tts.json"
    catatan = baca_json(catatan_f, dict) if catatan_f.exists() else {}
    dibuat, total = [], 0.0
    for i in [adegan] if adegan else daftar:
        n = naskah[i]
        gaya = n.get("gaya", "")
        if "[pelan]" in n["narasi"]:
            gaya = f"{gaya}, tempo sedikit lebih lambat".strip(", ")
        teks = ucapan(n["narasi"], pelafalan)
        sidik = hashlib.sha256(json.dumps([teks, gaya, suara]).encode()).hexdigest()
        utama = folder / f"{i}.wav"
        if not adegan and catatan.get(i) == sidik and utama.exists():
            continue
        if utama.exists() and i not in catatan:
            raise Gagal(f"{i}: audio/{i}.wav bukan buatan skrip ini. Ubah suara menjadi rekaman, atau pindahkan berkasnya")
        for v in range(1, VERSI_HOOK + 1) if i == scenes[0]["id"] else [0]:
            audio, detik = sintesis(teks, gaya, suara)
            total += detik
            if v:
                tulis(folder / f"{i}-v{v}.wav", audio)
            if v < 2:
                tulis(utama, audio)
        catatan[i] = sidik
        catatan_f.write_text(json.dumps(catatan, indent=2), encoding="utf-8")
        dibuat.append(i)
    return {"dibuat": dibuat, "detik_audio_baru": round(total, 1)}


def pilih(d, adegan, versi):
    f = d / "audio" / f"{adegan}-v{versi}.wav"
    if not f.is_file():
        raise Gagal(f"{f.name} belum ada")
    shutil.copyfile(f, d / "audio" / f"{adegan}.wav")
    return {"dipakai": f.name}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="perintah", required=True)
    p = sub.add_parser("suara-baru", help="daftarkan suara pemilik dan rekaman persetujuannya")
    p.add_argument("sampel", type=pathlib.Path)
    p.add_argument("persetujuan", type=pathlib.Path)
    p.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd(), help="folder yang berisi videos/")
    p = sub.add_parser("buat", help="buat audio untuk adegan tts")
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("--adegan")
    p = sub.add_parser("pilih", help="pilih versi hook")
    p.add_argument("folder", type=pathlib.Path)
    p.add_argument("adegan")
    p.add_argument("versi", type=int)
    a = ap.parse_args()
    if a.perintah != "suara-baru" and not a.folder.is_dir():
        ap.error(f"folder {a.folder} tidak ada")
    try:
        if a.perintah == "suara-baru":
            hasil = daftar_suara(a.sampel, a.persetujuan, a.root)
        elif a.perintah == "buat":
            hasil = buat(a.folder, a.adegan)
        else:
            hasil = pilih(a.folder, a.adegan, a.versi)
    except Gagal as e:
        print(json.dumps({"berhasil": False, "alasan": str(e)}, indent=2))
        return 1
    print(json.dumps({"berhasil": True, **hasil}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
