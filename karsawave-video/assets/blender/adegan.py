"""Dijalankan di dalam Blender oleh scripts/scene3d.py. Jangan diubah per video: isi lewat parameter JSON.

  blender -b --factory-startup -P adegan.py -- params.json folder_keluaran

Aturan gaya: latar polos warna channel, satu lampu, bahan matte, gerak kamera pelan, tanpa partikel atau efek.
"""
import json
import math
import pathlib
import sys

import bpy

ARG = sys.argv[sys.argv.index("--") + 1:]
P = json.loads(pathlib.Path(ARG[0]).read_text(encoding="utf-8"))
KELUAR = pathlib.Path(ARG[1])
W, H = P["ukuran"]
FPS, N = 30, P["frame"]
S = max(W, H) / 8.64  # piksel per unit di bidang y = 0 saat kamera di posisi akhir
JARAK = 12.0


# ---------- dasar ----------
def linear(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def campur(a, b, t):
    """Campuran di ruang sRGB (seperti mata melihat hex), baru diubah ke linear."""
    c = [round(int(a[i:i + 2], 16) + (int(b[i:i + 2], 16) - int(a[i:i + 2], 16)) * t) for i in (1, 3, 5)]
    return linear("#%02x%02x%02x" % tuple(c))


def dunia(px, py):
    """Piksel video ke koordinat dunia (x, z) di bidang y = 0."""
    return (px - W / 2) / S, (H / 2 - py) / S


def bahan(nama, warna, kasar=0.55):
    m = bpy.data.materials.new(nama)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*warna, 1)
    b.inputs["Roughness"].default_value = kasar
    return m


def kunci(obj, jalur, nilai, detik):
    setattr(obj, jalur, nilai)
    obj.keyframe_insert(jalur, frame=1 + round(detik * FPS))


def siapkan():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for mesin in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = mesin
            break
        except TypeError:
            continue
    sc.eevee.taa_render_samples = 8
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, N
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = str(KELUAR / "f_")
    sc.view_settings.view_transform = "Standard"  # warna latar sama persis dengan hex channel
    sc.world = bpy.data.worlds.new("latar")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (*linear(P["dasar"]), 1)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    # satu lampu kunci dari kiri atas depan
    lampu = bpy.data.objects.new("lampu", bpy.data.lights.new("lampu", "AREA"))
    lampu.data.energy, lampu.data.size = 2200, 8
    lampu.location = (-5, -9, 7)
    lampu.rotation_euler = (math.radians(55), 0, math.radians(-28))
    sc.collection.objects.link(lampu)

    # kamera di poros: dolly dan sedikit memutar, berhenti tepat di posisi yang dipakai untuk tata letak
    poros = bpy.data.objects.new("poros", None)
    sc.collection.objects.link(poros)
    kam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
    kam.data.lens, kam.data.sensor_width, kam.data.sensor_fit = 50, 36, "AUTO"
    kam.parent = poros
    kam.rotation_euler = (math.radians(90), 0, 0)
    sc.collection.objects.link(kam)
    sc.camera = kam
    akhir = min(N / FPS, P.get("gerak_kamera", 2.4))
    kunci(kam, "location", (0, -JARAK * 1.1, 0), 0)
    kunci(kam, "location", (0, -JARAK, 0), akhir)
    # berakhir sedikit menyerong supaya sisi tebal benda terlihat; tata letak tetap di area aman
    kunci(poros, "rotation_euler", (math.radians(-4), 0, math.radians(-16)), 0)
    kunci(poros, "rotation_euler", (math.radians(-2), 0, math.radians(-7)), akhir)
    return sc


def teks(isi, ukuran, mat, tebal=0.06, x=0.0, z=0.0, rata="CENTER"):
    c = bpy.data.curves.new("teks", "FONT")
    c.body = isi
    c.font = bpy.data.fonts.load(str(pathlib.Path(ARG[0]).parent / P["font"]), check_existing=True)
    c.size, c.align_x, c.align_y = ukuran, rata, "CENTER"
    c.space_line = 1.05
    # Font variabel dimuat di bobot regular. Bevel menebalkannya tanpa permukaan bertumpuk (offset membuat bintik).
    c.extrude, c.bevel_depth, c.bevel_resolution = ukuran * tebal, ukuran * 0.022, 2
    o = bpy.data.objects.new("teks", c)
    o.data.materials.append(mat)
    o.location = (x, 0, z)
    o.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.collection.objects.link(o)
    return o


def balok(lebar, tinggi, dalam, mat, x=0.0, z=0.0, bulat=0.08, dasar=False):
    """Kotak bersudut bulat. dasar=True: titik asal di sisi bawah, supaya bisa tumbuh ke atas."""
    m = bpy.data.meshes.new("balok")
    x0, x1, y0, y1 = -lebar / 2, lebar / 2, -dalam / 2, dalam / 2
    z0, z1 = (0, tinggi) if dasar else (-tinggi / 2, tinggi / 2)
    v = [(a, b, c) for a in (x0, x1) for b in (y0, y1) for c in (z0, z1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    m.from_pydata(v, [], f)
    o = bpy.data.objects.new("balok", m)
    o.data.materials.append(mat)
    o.location = (x, 0, z)
    mod = o.modifiers.new("bulat", "BEVEL")
    mod.width, mod.segments = min(bulat, lebar / 3, tinggi / 3), 4
    bpy.context.scene.collection.objects.link(o)
    return o


def ukur(o):
    bpy.context.view_layer.update()
    return o.dimensions.x, o.dimensions.y if o.type == "FONT" else o.dimensions.z


def muncul(o, detik, lama=0.45, skala=None):
    """Membesar dari 0 dengan ease bawaan Bezier."""
    akhir = tuple(skala or o.scale)
    kunci(o, "scale", (0.001, 0.001, 0.001), detik)
    kunci(o, "scale", akhir, detik + lama)


# ---------- template ----------
def judul():
    x0, y0, x1, y1 = P["kotak"]
    cx, cz = dunia((x0 + x1) / 2, (y0 + y1) / 2)
    putih = bahan("putih", linear("#f8fafc"))
    aksen = bahan("aksen", linear(P["aksen"]), 0.45)
    o = teks("\n".join(P["baris"]), 1.0, putih, x=cx, z=cz)
    lebar, tinggi = ukur(o)
    s = min((x1 - x0) * 0.94 / S / lebar, (y1 - y0) * 0.7 / S / tinggi)
    o.data.size = s
    o.data.extrude, o.data.bevel_depth = s * 0.12, s * 0.022
    lebar, tinggi = ukur(o)
    garis = balok(lebar * 0.35, s * 0.09, s * 0.09, aksen, x=cx - lebar * 0.325, z=cz - tinggi / 2 - s * 0.35, bulat=s * 0.03)
    # teks naik dan berdiri dari miring; frame pertama sudah terbaca
    kunci(o, "location", (cx, 0, cz - s * 0.5), 0)
    kunci(o, "location", (cx, 0, cz), 0.8)
    kunci(o, "rotation_euler", (math.radians(62), 0, 0), 0)
    kunci(o, "rotation_euler", (math.radians(90), 0, 0), 0.8)
    kunci(garis, "scale", (0.001, 1, 1), 0.5)
    kunci(garis, "scale", (1, 1, 1), 1.1)


def panah(a, b, mat, tebal):
    """Panah dari titik a ke titik b (x, z)."""
    (ax, az), (bx, bz) = a, b
    panjang = math.hypot(bx - ax, bz - az)
    sudut = math.atan2(bx - ax, bz - az)
    bpy.ops.mesh.primitive_cylinder_add(radius=tebal, depth=panjang - tebal * 3, location=(0, 0, (panjang - tebal * 3) / 2))
    batang = bpy.context.object
    bpy.ops.mesh.primitive_cone_add(radius1=tebal * 2.6, depth=tebal * 3.2, location=(0, 0, panjang - tebal * 1.6))
    ujung = bpy.context.object
    induk = bpy.data.objects.new("panah", None)
    bpy.context.scene.collection.objects.link(induk)
    for o in (batang, ujung):
        o.data.materials.append(mat)
        o.parent = induk
    induk.location = (ax, 0, az)
    induk.rotation_euler = (0, sudut, 0)
    return induk


def alur():
    x0, y0, x1, y1 = P["kotak"]
    n = len(P["label"])
    tegak = H > W  # Shorts: kotak bersusun ke bawah; 16:9: berderet ke kanan
    panel = bahan("panel", campur(P["dasar"], "#ffffff", 0.16))
    putih = bahan("putih", linear("#f8fafc"))
    aksen = bahan("aksen", linear(P["aksen"]), 0.4)
    if tegak:
        langkah = (y1 - y0) / n
        pusat = [dunia((x0 + x1) / 2, y0 + langkah * (i + 0.5)) for i in range(n)]
        bw, bh = (x1 - x0) * 0.62 / S, min(langkah * 0.62, (x1 - x0) * 0.3) / S
    else:
        langkah = (x1 - x0) / n
        pusat = [dunia(x0 + langkah * (i + 0.5), (y0 + y1) / 2) for i in range(n)]
        bw, bh = langkah * 0.72 / S, (y1 - y0) * 0.32 / S
    jeda = min(0.3, (N / FPS - 1.2) / (2 * n))
    huruf = min(bh * 0.36, bw / 5.5)
    for i, ((x, z), label) in enumerate(zip(pusat, P["label"])):
        kotak = balok(bw, bh, bh * 0.5, panel, x=x, z=z, bulat=bh * 0.18)
        t = teks(label, huruf, putih, tebal=0.04, x=x, z=z)
        t.location.y = -bh * 0.26
        lebar, _ = ukur(t)
        if lebar > bw * 0.86:
            t.data.size *= bw * 0.86 / lebar
        if i:  # kotak pertama langsung terlihat
            muncul(kotak, i * jeda)
            muncul(t, i * jeda)
    tebal = min(bw, bh) * 0.045
    titik = []
    for i in range(n - 1):
        (ax, az), (bx, bz) = pusat[i], pusat[i + 1]
        if tegak:
            a, b = (ax, az - bh / 2 - tebal * 2), (bx, bz + bh / 2 + tebal * 2)
        else:
            a, b = (ax + bw / 2 + tebal * 2, az), (bx - bw / 2 - tebal * 2, bz)
        p = panah(a, b, aksen, tebal)
        muncul(p, (i + 1) * jeda + 0.15, 0.3)
        titik += [a, b]
    # paket berjalan dari kotak pertama ke terakhir setelah semuanya terlihat
    bpy.ops.mesh.primitive_uv_sphere_add(radius=tebal * 3, location=(pusat[0][0], -bh * 0.5, pusat[0][1]))
    paket = bpy.context.object
    paket.data.materials.append(aksen)
    mulai = n * jeda + 0.3
    sisa = max(0.6, N / FPS - mulai - 0.4)
    for j, (x, z) in enumerate([pusat[0], *[titik[k] for k in range(1, len(titik), 2)]]):
        kunci(paket, "location", (x, -bh * 0.5, z), mulai + sisa * j / max(1, n - 1))
    muncul(paket, mulai - 0.2, 0.2)


def angka():
    x0, y0, x1, y1 = P["kotak"]
    data = P["batang"]
    n = len(data)
    panel = bahan("panel", campur(P["dasar"], "#ffffff", 0.22))
    aksen = bahan("aksen", linear(P["aksen"]), 0.4)
    putih = bahan("putih", linear("#f8fafc"))
    langkah = (x1 - x0) / n
    lebar = langkah * 0.56 / S
    huruf = min(lebar * 0.34, 64 / S * (1 if H > W else 1.2))
    tinggi_maks = (y1 - y0) / S - huruf * 4.2
    puncak = max(b["nilai"] for b in data)
    _, dasar_z = dunia(0, y1)
    dasar_z += huruf * 1.8
    for i, b in enumerate(data):
        x, _ = dunia(x0 + langkah * (i + 0.5), 0)
        h = max(tinggi_maks * b["nilai"] / puncak, huruf * 0.4)
        o = balok(lebar, h, lebar * 0.6, aksen if i == n - 1 else panel, x=x, z=dasar_z, bulat=lebar * 0.08, dasar=True)
        mulai = 0.2 + i * 0.25
        kunci(o, "scale", (1, 1, 0.001), mulai)
        kunci(o, "scale", (1, 1, 1), mulai + 0.9)
        label = teks(b["label"], huruf * 0.8, putih, tebal=0.03, x=x, z=dasar_z - huruf * 1.0)
        lw, _ = ukur(label)
        if lw > langkah / S * 0.95:
            label.data.size *= langkah / S * 0.95 / lw
        nilai = teks(b["teks"], huruf, putih, tebal=0.05, x=x, z=dasar_z + h + huruf * 0.9)
        muncul(nilai, mulai + 0.8, 0.3)


siapkan()
{"judul-3d": judul, "alur-3d": alur, "angka-3d": angka}[P["template"]]()
bpy.ops.render.render(animation=True)
