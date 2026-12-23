"""Sensor data sensitif. Semua data di sini karangan. Test bertanda render butuh Chromium Playwright."""
import io

import pytest
from PIL import Image
from playwright.sync_api import sync_playwright

import sensor
import validate

SENSITIF = {
    "email": ["budi.santoso+kerja@contoh.co.id"],
    "nomor HP": ["081234567890", "0812-3456-7890", "+62 812 3456 7890", "6281234567890", "(0812) 3456 7890", "(021) 5551234", "+1 415 555 2671"],
    "NIK atau nomor kartu": ["3201234567890001", "4111 1111 1111 1111", "5500-0000-0000-0004"],
    "NPWP": ["01.234.567.8-901.000"],
    "token": ["ghp_" + "a1B2" * 9, "sk-ant-api03-" + "x9" * 15, "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJl", "d41d8cd98f00b204e9800998ecf8427e"],
    "IP publik": ["8.8.4.4", "2404:6800:4003:c00::8a"],
}
BIASA = ["Rp 4.250.000", "Rp 1.250.000.000", "Rp 1.100.200.150", "2026-12-23 10:15:30", "23/12/2026", "NIP 12345", "192.168.1.10", "10.0.0.5",
         "127.0.0.1:8000", "172.20.0.3", "versi 12.55.1", "100.000 subscriber", "Campaign 0042", "50%", "sk-pengangkatan-direktur-2025", "@budi", "10:15"]


@pytest.mark.parametrize("jenis,teks", [(j, t) for j, daftar in SENSITIF.items() for t in daftar])
def test_pola_mengenali(jenis, teks):
    assert set(sensor.temukan(f"Hubungi {teks}, segera")) == {jenis}


@pytest.mark.parametrize("teks", BIASA)
def test_pola_tidak_salah_tangkap(teks):
    assert not sensor.temukan(teks)


def test_samarkan_dan_pengecualian():
    assert sensor.samarkan("Profil budi@contoh.id") == "Profil " + sensor.KOTAK
    assert sensor.samarkan("/user/budi%40contoh.id/edit") == f"/user/{sensor.KOTAK}/edit"
    assert sensor.samarkan("/laporan%20bulanan") == "/laporan%20bulanan"
    izin = ["Halo@Contoh.id", "0812-3456-7890", "IP publik"]
    assert not sensor.temukan("halo@contoh.id 6281234567890 8.8.4.4", izin)
    assert sensor.temukan("halo@contoh.id budi@contoh.id", izin) == {"email": 1}


def test_aturan_demo_yaml():
    assert sensor.salah_aturan({}) == []
    assert sensor.salah_aturan({"sensor_kolom": ["Name"], "sensor_kecuali": ["halo@contoh.id"]}) == []
    assert "sensor_kolom" in sensor.salah_aturan({"sensor_kolom": "Name"})[0]
    assert "sensor_kecuali" in sensor.salah_aturan({"sensor_kecuali": [None]})[0]


# ---------- gerbang ----------
def test_g3_dan_g4_menolak_data_pribadi(p):
    p.naskah("layar: Port 8096? 3000? 9443?", "layar: Hubungi 0812-3456-7890")
    pesan = " ".join(p.hasil("G3").gagal)
    assert "nomor HP" in pesan and "3456" not in pesan
    p.sb["scenes"][0]["layar"] = "Hubungi 0812-3456-7890"
    p.simpan()
    assert any("nomor HP" in g for g in p.hasil("G4").gagal)
    p.brief(data_diizinkan=["081234567890"])
    assert p.hasil("G3").gagal == [] and p.hasil("G4").gagal == []


def test_g5_teks_dan_aturan_sensor(p):
    p.tulis("bukti/data.txt", "nik = 3201234567890001")
    p.sb["scenes"][1]["assets"].append("bukti/data.txt")
    p.simpan()
    pesan = " ".join(p.hasil("G5").gagal)
    assert "data.txt baris 1" in pesan and "3201" not in pesan


def test_g6_metadata_dan_caption():
    assert "email" in validate.cek_caption("Tanya ke budi@contoh.id", "tiktok.md")[0]
    assert validate.cek_caption("Tanya ke halo@contoh.id", "tiktok.md", ["halo@contoh.id"]) == []
    assert validate.cek_caption("https://wa.me/6281234567890", "tiktok.md")


# ---------- browser ----------
@pytest.fixture(scope="module")
def chromium():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def buka(chromium):
    konteks = []

    def jalan(html, kolom=(), kecuali=(), lain=None):
        k = chromium.new_context(viewport={"width": 900, "height": 600})
        konteks.append(k)
        k.add_init_script(sensor.skrip({"sensor_kolom": list(kolom), "sensor_kecuali": list(kecuali)}))
        isi = {"/": html, **(lain or {})}
        k.route("**/*", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=isi.get("/" + r.request.url.split("/", 3)[3], "")))
        h = k.new_page()
        h.goto("http://app.test/")
        return h

    yield jalan
    for k in konteks:
        k.close()


def potret(h, selector, frame=None):
    kotak = (frame or h).locator(selector).first.bounding_box()
    im = Image.open(io.BytesIO(h.screenshot(clip={**kotak}))).convert("RGB")
    return im.crop((2, 2, im.width - 2, im.height - 2))


def buram(h, selector, frame=None):
    """Tidak ada tinta teks yang tersisa, dan kotaknya bukan hitam pekat."""
    im = potret(h, selector, frame)
    return min(min(c) for _, c in im.getcolors(im.width * im.height)) > 90


def periksa(h):
    return sensor.gabung([f.evaluate(sensor.CEK) for f in h.frames])


@pytest.mark.render
def test_teks_tertutup_tepat_di_datanya(buka):
    h = buka("<p>Kirim ke <span id=e>budi@contoh.id</span> <span id=n>sebelum jam lima</span></p>"
             "<p id=p style='width:max-content'><b>0812</b>-<i>3456</i>-7890</p><p id=r style='width:max-content'>Rp 4.250.000</p>")
    assert buram(h, "#e") and buram(h, "#p") and not buram(h, "#n") and not buram(h, "#r")
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.jumlah == {"email": 1, "nomor HP": 1}


@pytest.mark.render
def test_isian_pilihan_dan_svg(buka):
    h = buka("<input id=a value='budi@contoh.id'><textarea id=b>0812-3456-7890</textarea><select id=c><option>Rapat<option selected>ani@contoh.id</select>"
             "<input id=d placeholder='nama@contoh.id'><input id=x value='Rapat bulanan'><br><svg width=200 height=30><text id=s y=20>8.8.4.4</text></svg>")
    assert all(buram(h, s) for s in ("#a", "#b", "#c", "#d")) and not buram(h, "#x")
    # nilai yang diganti lewat JavaScript tidak memicu event apa pun
    h.evaluate("x.value = 'tono@contoh.id'")
    assert buram(h, "#x")
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.jumlah["IP publik"] == 1


@pytest.mark.render
def test_data_yang_datang_belakangan_tidak_pernah_terlihat(buka):
    """Diperiksa tepat sebelum tiap frame digambar, bukan sesudahnya."""
    h = buka("""<div id=t style='width:max-content'></div><script>
      window.bocor = 0;
      let n = 0;
      const ulang = () => {
        t.innerHTML = `<table><tr><td>budi${n}@contoh.id</table>`;
        // pesan dari MessageChannel berjalan setelah frame ini digambar
        const c = new MessageChannel();
        c.port1.onmessage = () => { if (__kvidi.periksa().bocor.length) bocor++; };
        c.port2.postMessage(0);
        if (++n < 40) requestAnimationFrame(ulang);
      };
      setTimeout(ulang, 50);
    </script>""")
    h.wait_for_function("n >= 40")
    assert h.evaluate("bocor") == 0 and buram(h, "#t td")
    assert periksa(h).jumlah["email"] == 1


@pytest.mark.render
def test_iframe_dan_shadow_dom(buka):
    h = buka("<iframe src='/dalam' width=400 height=80></iframe><iframe srcdoc=\"<b id=s style='display:block;width:max-content'>ani@contoh.id</b>\"></iframe><x-kartu></x-kartu><script>"
             "customElements.define('x-kartu', class extends HTMLElement { connectedCallback() {"
             "this.attachShadow({mode: 'open'}).innerHTML = '<p id=k style=\"width:max-content\">0812-3456-7890</p>'; } });</script>",
             lain={"/dalam": "<input id=d value='budi@contoh.id'>"})
    h.wait_for_load_state("load")
    assert buram(h, "#d", h.frames[1]) and buram(h, "#s", h.frames[2]) and buram(h, "#k")
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.jumlah == {"email": 2, "nomor HP": 1}


TABEL = ("<table><thead><tr><td><input type=checkbox><th><div><a>Name</a><svg></svg></div><th>Status</thead><tbody>"
         "<tr><td><input type=checkbox><td id=n1>Budi Santoso<td id=s1>Terkirim<tr><td><td id=n2>Ani Wijaya<td id=s2>Gagal</table>")


@pytest.mark.render
def test_kolom_tabel(buka):
    h = buka(TABEL, kolom=["name"])
    assert buram(h, "#n1") and buram(h, "#n2") and not buram(h, "#s1") and not buram(h, "#s2") and not buram(h, "th a")
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.jumlah == {"kolom name": 2} and hasil.label == {"name"}
    # baris baru dari pencarian atau halaman berikutnya
    h.evaluate("document.querySelector('tbody').innerHTML = '<tr><td><td id=n3>Tono<td>Terkirim'")
    assert buram(h, "#n3")


@pytest.mark.render
def test_kolom_dengan_colspan_rowspan_dan_kepala_terpisah(buka):
    h = buka("<table><tr><th colspan=2>Waktu<th rowspan=2>Name<tr><th>Mulai<th>Selesai<tr><td id=a rowspan=2>1<td>2<td id=b>Budi<tr><td id=c>3<td id=d>Ani</table>"
             "<div><table><thead><tr><th>No<th>Name</table></div><div><table><tr><td id=e>1<td id=f>Tono</table></div>"
             "<div role=grid><div role=row><span role=columnheader>Name</span></div><div role=row><span id=g role=gridcell>Sari</span></div></div>", kolom=["Name"])
    assert all(buram(h, s) for s in ("#b", "#d", "#f", "#g")) and not any(buram(h, s) for s in ("#a", "#c", "#e"))
    assert periksa(h).bocor == []


@pytest.mark.render
def test_label_formulir_dan_rincian(buka):
    h = buka("<div><label for=i>Name <sup>*</sup></label><div><input id=i value='Budi'></div><small id=h>Sesuai KTP</small></div>"
             "<div><label for=q>Recipient</label><div id=w><select id=q hidden></select><div class=ts-wrapper>Ani</div></div></div>"
             "<table><tr><th>Name<td id=t>Budi<tr><th>Status<td id=u>Aktif</table><dl><dt>Name<dd id=dd>Budi<dt>Status<dd id=de>Aktif</dl>"
             "<div>Name: <span id=v>Budi Santoso</span></div><input id=al aria-label=Name value=Budi><p id=bukan>Name saja</p>", kolom=["Name", "Recipient"])
    assert all(buram(h, s) for s in ("#i", "#w", "#t", "#dd", "#v", "#al"))
    assert not any(buram(h, s) for s in ("#h", "#u", "#de", "#bukan", "label"))
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.label == {"Name", "Recipient"}


@pytest.mark.render
def test_daftar_pilihan_tidak_tertindih(buka):
    """Penutup tidak boleh mengubah susunan halaman: daftar mengambang tetap di atas isian berikutnya dan bisa diklik."""
    h = buka("<style>.w{position:relative;width:300px}.k{position:relative;border:1px solid;padding:8px}.d{position:absolute;top:100%;left:0;right:0;z-index:10;background:#fff}</style>"
             "<div><label for=q>Recipient</label><div id=isi><select id=q></select></div></div><div class=w><div class=k id=bawah>Rapat bulanan</div></div>", kolom=["Recipient"])
    assert periksa(h).jumlah == {"kolom Recipient": 1}
    h.evaluate("""() => { q.style.cssText = 'position:absolute;width:1px;clip-path:inset(50%)';
      isi.insertAdjacentHTML('beforeend', '<div class=w><div class=k id=dipilih>Ani</div><div class=d id=daftar><div role=option>Budi Santoso</div></div></div>');
      daftar.onclick = () => dipilih.textContent = 'Budi Santoso'; }""")
    assert buram(h, "#dipilih") and buram(h, "#daftar")
    h.locator("[role=option]").click(timeout=1000)
    assert h.inner_text("#dipilih") == "Budi Santoso" and buram(h, "#dipilih") and not buram(h, "#bawah", None)
    hasil = periksa(h)
    assert hasil.bocor == [] and hasil.jumlah == {"kolom Recipient": 1}


@pytest.mark.render
def test_buram_tidak_berasal_dari_data(buka):
    """Dua data yang berbeda harus menghasilkan gambar yang persis sama, jadi tidak ada yang bisa ditebak dari buramnya."""
    isi = ("<table><tr><th>Name<tr><td id=a style='width:200px;height:30px'>{0}</table><input id=b value='{1}' style='width:200px'>"
           "<div style='width:60px;white-space:nowrap'><p id=c style='width:60px'>{1}</p></div>")
    satu, dua = (buka(isi.format(*x), kolom=["Name"]) for x in (("Budi Santoso", "budi@contoh.id"), ("Tri", "maria.wulandari@contoh.id")))
    for s in ("#a", "#b", "#c"):
        assert potret(satu, s).tobytes() == potret(dua, s).tobytes(), s
        assert len(potret(satu, s).getcolors(10 ** 6)) > 20, s  # bertekstur, bukan warna rata
    # teks yang lebih panjang dari kotaknya tidak menjulur keluar
    k = dua.locator("#c").bounding_box()
    sisi = Image.open(io.BytesIO(dua.screenshot(clip={"x": k["x"] + k["width"] + 1, "y": k["y"], "width": 100, "height": k["height"]}))).convert("RGB")
    assert sisi.getcolors() == [(sisi.width * sisi.height, (255, 255, 255))]


@pytest.mark.render
def test_bentuk_huruf_svg_tidak_terlihat(buka):
    """Teks SVG tidak punya latar. Kalau penutupnya mengikuti bentuk huruf, putih halaman tampak di sela hurufnya."""
    h = buka(f"<style>.r {{ {sensor.gaya()} }}</style>" + "".join(f"<svg width=400 height=40>{x}</svg>" for x in (
        "<text id=a x=4 y=28>budi@contoh.test</text>", "<text id=b x=4 y=28>Ke <tspan fill=red>0812-3456-7890</tspan></text>",
        "<text class=r id=c x=4 y=28 fill=blue>Budi Santoso</text>", "<text id=d x=4 y=28><tspan class=r>Budi Santoso</tspan></text>")))
    assert periksa(h).bocor == [] and periksa(h).jumlah == {"email": 1, "nomor HP": 1}
    for s in ("#a", "#b", "#c", "#d"):
        warna = potret(h, s).getcolors(10 ** 6)
        assert max(min(c) for _, c in warna) < 250 and len(warna) > 20, s


def test_kotak_buram_gambar():
    im = sensor.gambar_buram((200, 40))
    assert im.size == (200, 40) and len(im.getcolors(10 ** 5)) > 20 and im.tobytes() == sensor.gambar_buram((200, 40)).tobytes()
    assert sensor.gambar_buram((1, 1)).size == (1, 1)


@pytest.mark.render
def test_pengecualian_dan_kebocoran(buka):
    h = buka("<p id=a style='width:max-content'>halo@contoh.id</p><p>Tanya <span><b id=b>budi</b>@contoh.id</span> dulu</p><input id=c value='ani@contoh.id'>", kecuali=["halo@contoh.id"])
    assert not buram(h, "#a") and buram(h, "#b") and buram(h, "#c")
    assert periksa(h).bocor == []
    h.evaluate("CSS.highlights.clear()")
    assert periksa(h).bocor == ["email"]
    h.reload()
    h.evaluate("document.adoptedStyleSheets = []")
    assert periksa(h).bocor == ["email", "email"]


@pytest.mark.render
def test_sensor_mati_berarti_gagal(chromium):
    h = chromium.new_page()
    assert sensor.gabung([h.evaluate(sensor.CEK)]).bocor
