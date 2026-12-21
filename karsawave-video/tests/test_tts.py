import base64
import http.server
import io
import json
import threading
import wave

import pytest

import gate
import tts

SUARA = {"id": "voice_uji", "model": tts.MODEL}


def wav(detik=1.0):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(b"\x01\x20" * int(24000 * detik))
    return buf.getvalue()


@pytest.fixture
def server(monkeypatch, p):
    """Server tiruan. Tidak ada yang dikirim ke Google."""
    catatan = {"minta": [], "status": []}

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            isi = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            catatan["minta"].append((self.path, isi, self.headers["x-goog-api-key"]))
            kode = catatan["status"].pop(0) if catatan["status"] else 200
            if self.path.endswith("/voices"):
                balas = {"id": "voice_baru"}
            else:
                balas = {"steps": [{"type": "model_output", "content": [
                    {"type": "audio", "data": base64.b64encode(wav()).decode()}]}]}
            self.send_response(kode)
            self.end_headers()
            self.wfile.write(json.dumps(balas if kode == 200 else {"error": {"message": "sibuk"}}).encode())

        def log_message(self, *a):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(tts, "URL", f"http://127.0.0.1:{s.server_port}")
    monkeypatch.setattr(tts, "TUNGGU", 0)
    monkeypatch.setenv("GEMINI_API_KEY", "kunci-rahasia")
    (p.root / "suara.json").write_text(json.dumps(SUARA), encoding="utf-8")
    yield catatan
    s.shutdown()


def test_ucapan():
    hasil = tts.ucapan("Pakai nginx. [jeda] Ternyata *bukan*. [jeda panjang] [pelan]", {"nginx": "enjin eks"})
    assert hasil == "Pakai enjin eks. <short pause> Ternyata bukan. <long pause>"


def test_buat_lalu_cache(p, server):
    assert tts.buat(p.dir)["dibuat"] == ["s02"]
    assert (p.dir / "audio/s02.wav").read_bytes()[:4] == b"RIFF"
    path, isi, kunci = server["minta"][0]
    assert kunci == "kunci-rahasia" and isi["generation_config"]["speech_config"] == [{"voice": "voice_uji"}]
    assert isi["input"][0]["content"][0]["text"] == "Sekarang cukup ketik namanya."
    assert tts.buat(p.dir)["dibuat"] == [] and len(server["minta"]) == 1
    p.naskah("namanya", "alamatnya")
    p.sb["scenes"][1]["text"] = "Sekarang cukup ketik alamatnya."
    p.simpan()
    assert tts.buat(p.dir)["dibuat"] == ["s02"]


def test_ulang_satu_adegan(p, server):
    tts.buat(p.dir)
    assert tts.buat(p.dir, adegan="s02")["dibuat"] == ["s02"]
    with pytest.raises(gate.Gagal, match="s01"):
        tts.buat(p.dir, adegan="s01")  # rekaman asli tidak boleh ditimpa


def test_hook_tiga_versi_dan_pilih(p, server):
    p.naskah("suara: rekaman", "suara: tts")
    p.sb["scenes"][0]["suara"] = "tts"
    p.simpan()
    tts.buat(p.dir)
    assert sorted(f.name for f in (p.dir / "audio").glob("s01*")) == ["s01-v1.wav", "s01-v2.wav", "s01-v3.wav", "s01.wav"]
    (p.dir / "audio/s01-v2.wav").write_bytes(wav(2))
    tts.pilih(p.dir, "s01", 2)
    assert (p.dir / "audio/s01.wav").read_bytes() == wav(2)
    assert tts.buat(p.dir)["dibuat"] == []


def test_coba_lagi_lalu_menyerah(p, server):
    server["status"] = [429, 503]
    tts.buat(p.dir)
    assert len(server["minta"]) == 3
    server["status"] = [400]
    with pytest.raises(gate.Gagal, match="400") as e:
        tts.buat(p.dir, adegan="s02")
    assert len(server["minta"]) == 4 and "kunci-rahasia" not in str(e.value)


def test_syarat(p, server, monkeypatch):
    p.tulis("naskah.md", (p.dir / "naskah.md").read_text(encoding="utf-8").replace("lupa", "ingat"))
    with pytest.raises(gate.Gagal, match="G3"):
        tts.buat(p.dir)
    gate.setujui(p.dir, "pemilik")
    p.sb["scenes"][0]["text"] = "Saya ingat port Jellyfin terus."
    p.simpan()
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(gate.Gagal, match="GEMINI_API_KEY"):
        tts.buat(p.dir)
    (p.root / "suara.json").unlink()
    with pytest.raises(gate.Gagal, match="suara.json"):
        tts.buat(p.dir)
    assert server["minta"] == []


def test_daftar_suara(p, server, tmp_path):
    sampel, izin = tmp_path / "a.wav", tmp_path / "b.wav"
    sampel.write_bytes(wav(5))
    izin.write_bytes(wav(6))
    with pytest.raises(gate.Gagal, match="10 sampai 30"):
        tts.daftar_suara(sampel, izin, p.root)
    sampel.write_bytes(wav(12))
    tts.daftar_suara(sampel, izin, p.root)
    assert json.loads((p.root / "suara.json").read_text(encoding="utf-8"))["id"] == "voice_baru"
