# /// script
# requires-python = ">=3.11"
# dependencies = ["faster-whisper==1.2.1", "numpy>=2,<3"]
# ///
"""Detik tiap kata di dalam audio, dihitung di komputer ini. Dipanggil render.py, tidak perlu dijalankan sendiri.

Masukan lewat stdin: {"bahasa": "id", "tugas": [{"audio": path, "teks": narasi}]}. Keluaran: satu isi per tugas,
[[kata, detik], ...] atau kalimat sebab kalau tidak bisa.
Model sekitar 464 MB diunduh dari Hugging Face saat pertama kali dipakai. Audionya tidak dikirim ke mana pun.
"""
import json
import re
import statistics
import subprocess
import sys

import numpy as np
from faster_whisper import WhisperModel
from faster_whisper.audio import pad_or_trim
from faster_whisper.tokenizer import Tokenizer

MODEL, REVISI = "small", "536b0662742c02347bc0e980a01041f333bce120"
YAKIN = 0.6  # median keyakinan per kata: teks yang benar di atas 0,9, yang separuhnya salah di bawah 0,57


def muat():
    try:  # yang sudah terunduh dipakai tanpa menghubungi internet
        return WhisperModel(MODEL, device="cpu", compute_type="int8", revision=REVISI, local_files_only=True)
    except Exception:
        return WhisperModel(MODEL, device="cpu", compute_type="int8", revision=REVISI)


def selaraskan(model, pcm, teks, bahasa):
    """[[kata, detik], ...], atau kalimat sebab kalau hasilnya tidak bisa dipercaya."""
    if len(pcm) > 30 * 16000:
        return "ada di adegan lebih dari 30 detik"
    fitur = model.feature_extractor(pcm)
    tok = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task="transcribe", language=bahasa)
    # find_alignment bukan API resmi, jadi versi faster-whisper dikunci di atas
    hasil = model.find_alignment(tok, [tok.encode(" " + teks.strip())], model.encode(pad_or_trim(fitur)), fitur.shape[-1])[0]
    hasil = [k for k in hasil if re.search(r"\w", k["word"])]
    # Penyelarasan selalu memberi waktu, juga untuk teks yang tidak diucapkan. Yang membedakan hanya keyakinannya.
    if not hasil or statistics.median(float(k["probability"]) for k in hasil) < YAKIN:
        return "ada di adegan yang ucapannya tidak cocok dengan text"
    return [[k["word"], round(float(k["start"]), 2)] for k in hasil]


def main():
    masukan = json.loads(sys.stdin.buffer.read())
    model, hasil = muat(), []
    for t in masukan["tugas"]:
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", t["audio"], "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        hasil.append(selaraskan(model, np.frombuffer(pcm, "<f4"), t["teks"], masukan["bahasa"]))
    print(json.dumps(hasil))


if __name__ == "__main__":
    main()
