({ gaya, ragam, pola, kolom, izin }) => {
  // Elemen yang isinya hanya data, isian, SVG, dan sel ditutup utuh dengan buram palsu (sensor.py).
  // Data di tengah kalimat ditutup dengan CSS Custom Highlight supaya halaman tidak diubah. Highlight tidak bisa buram, jadi warnanya rata.
  const TANDA = "data-kvidi-sensor", NAMA = "kvidi-sensor";
  const RATA = "rgb(203, 207, 214)";
  const POLA = pola.map(([jenis, p]) => [jenis, new RegExp(p, "gi")]);
  const IZIN = new Set(izin);
  const MUNGKIN = /[@\d]|\w{20}|PRIVATE KEY/i;
  const DILEWATI = /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TITLE|OPTION|TEXTAREA)$/i;
  const SEBARIS = /^(A|ABBR|B|BDI|BDO|CITE|CODE|EM|FONT|I|INS|KBD|LABEL|MARK|Q|S|SMALL|SPAN|STRONG|SUB|SUP|TIME|U|WBR)$/i;
  const ISIAN = "input:not([type=hidden]), textarea, select";
  const TABEL = 'table, [role="table"], [role="grid"], [role="treegrid"]';
  const SEL = '[role="cell"], [role="gridcell"], [role="columnheader"], [role="rowheader"]';

  const rapi = (t) => (t || "").replace(/\s+/g, " ").trim().replace(/[\s:*]+$/, "").toLowerCase();
  const LABEL = new Map(kolom.map((k) => [rapi(k), k]));
  const TITIK_DUA = kolom.map((k) => [k, new RegExp(
    `(?:^|[\\s|,;(])${rapi(k).replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "\\s+")}\\s*:\\s*(\\S[\\s\\S]*)$`, "i")]);

  const kunci = (jenis, nilai) => {
    if (jenis !== "nomor HP") return nilai.trim().toLowerCase();
    const angka = nilai.replace(/[^0-9]/g, "");
    return angka.startsWith("0") ? "62" + angka.slice(1) : angka;
  };
  const cocok = (t) => {
    if (!t || !MUNGKIN.test(t)) return [];
    return POLA.flatMap(([jenis, p]) => [...t.matchAll(p)].map((m) => [jenis, kunci(jenis, m[0]), m.index, m.index + m[0].length]))
      .filter(([jenis, k]) => !IZIN.has(jenis.toLowerCase()) && !IZIN.has(k));
  };

  const akar = new Set(), sorot = new Highlight();
  sorot.priority = 1e6;
  const isi = (e) => e.tagName === "SELECT" ? [...e.selectedOptions].map((o) => o.text).join(" ")
    : e.type === "password" ? "" : e.value || e.placeholder || "";

  // ---------- mencari ----------
  const cariTeks = (a, hasil) => {
    const jalan = document.createTreeWalker(a, NodeFilter.SHOW_TEXT);
    let grup = [], blok = null;
    const selesai = () => {
      if (!grup.length) return;
      const mulai = [];
      let gabungan = "";
      for (const n of grup) { mulai.push(gabungan.length); gabungan += n.data; }
      const letak = (i, akhir) => {
        let k = grup.length - 1;
        while (k && (akhir ? mulai[k] >= i : mulai[k] > i)) k--;
        return [grup[k], i - mulai[k]];
      };
      const tambah = (jenis, k, awal, akhir) => {
        const e = grup.length === 1 && grup[0].parentElement;
        if (e && jenis && !e.childElementCount && e.textContent.trim() === gabungan.slice(awal, akhir)) {
          hasil.elemen.push({ e, jenis, k });
          return;
        }
        const r = new Range();
        r.setStart(...letak(awal));
        r.setEnd(...letak(akhir, true));
        hasil.rentang.push({ r, jenis, k });
      };
      // Data bisa terpotong tag (<b>budi</b>@...), dan bisa menempel pada teks sebelahnya, jadi keduanya dicari.
      for (const [j, k, x, y] of cocok(gabungan)) tambah(j, k, x, y);
      if (grup.length > 1) grup.forEach((n, i) => { for (const [j, k, x, y] of cocok(n.data)) tambah(j, k, mulai[i] + x, mulai[i] + y); });
      for (const [k, p] of TITIK_DUA) {
        const m = p.exec(gabungan);
        if (!m) continue;
        hasil.label.add(k);
        tambah(null, k, m.index + m[0].length - m[1].length, m.index + m[0].length);
      }
      grup = [];
    };
    for (let n; (n = jalan.nextNode());) {
      let b = n.parentElement;
      if (b && DILEWATI.test(b.tagName)) continue;
      if (b && b.namespaceURI.endsWith("/svg")) {
        const t = b.closest("text") || b;
        for (const [j, k] of cocok(t.textContent)) hasil.elemen.push({ e: t, jenis: j, k });
        continue;
      }
      while (b && SEBARIS.test(b.tagName)) b = b.parentElement;
      if (b !== blok) { selesai(); blok = b; }
      grup.push(n);
    }
    selesai();
  };

  const labelDari = (e) => {
    const jalan = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    for (let n; (n = jalan.nextNode());) if (LABEL.has(rapi(n.data))) return LABEL.get(rapi(n.data));
    return LABEL.get(rapi(e.textContent));
  };

  // Filter mengurung z-index, jadi menutup wadah akan menenggelamkan daftar pilihan yang mengambang di dalamnya.
  // Wadah seperti itu ditutup per bagian. Wadah yang punya teks langsung tetap ditutup utuh.
  const bagian = (e) => {
    const polos = ![...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim());
    const mengambang = polos && [...e.querySelectorAll("*")].some((x) => /absolute|fixed/.test(getComputedStyle(x).position));
    return mengambang ? [...e.children].flatMap(bagian) : [e];
  };

  const cariKolom = (a, hasil) => {
    const tambah = (asal, k) => { for (const e of bagian(asal)) hasil.elemen.push({ e, jenis: null, k, asal }); };
    const tabel = [...a.querySelectorAll(TABEL)].map((t) => {
      const baris = [...t.querySelectorAll('tr, [role="row"]')].filter((r) => r.parentElement.closest(TABEL) === t);
      const kisi = baris.map(() => []);
      baris.forEach((r, i) => {
        let x = 0;
        for (const c of r.cells || [...r.querySelectorAll(SEL)].filter((c) => c.closest('[role="row"]') === r)) {
          while (kisi[i][x]) x++;
          const awal = Number(c.getAttribute("aria-colindex")) - 1;
          if (awal >= 0) x = awal;
          const lebar = c.colSpan || 1, tinggi = Math.min(c.rowSpan || (c.rowSpan === 0 ? Infinity : 1), baris.length - i);
          for (let j = i; j < i + tinggi; j++) for (let y = x; y < x + lebar; y++) kisi[j][y] = c;
          x += lebar;
        }
      });
      return kisi;
    });
    const kepala = (c) => c.tagName === "TH" || /^(column|row)header$/.test(c.getAttribute("role") || "");
    tabel.forEach((kisi, n) => {
      const adaKepala = kisi.flat().some((c) => c && kepala(c));
      const kebawah = (i, c, k) => {
        const kena = c.closest("thead") || kisi.slice(i + 1).some((b) => b.some((x) => x && !kepala(x))) ? kisi.slice(i + 1) : [];
        // Kepala yang dibekukan sering berupa tabel tersendiri, isinya di tabel berikutnya.
        const isiTabel = kisi.some((b) => b.some((x) => x && x.closest("thead") === null && !kepala(x)));
        const lanjut = !isiTabel && tabel[n + 1] && !tabel[n + 1].flat().some((x) => x && kepala(x)) ? tabel[n + 1] : [];
        kisi[i].forEach((x, kol) => {
          if (x === c) for (const b of [...kena, ...lanjut]) if (b[kol] && b[kol] !== c && !b[kol].closest("thead")) tambah(b[kol], k);
        });
      };
      kisi.forEach((b, i) => new Set(b).forEach((c) => {
        const k = c && (adaKepala ? kepala(c) : i === 0 || b.indexOf(c) === 0) && labelDari(c);
        if (!k) return;
        hasil.label.add(k);
        const kesamping = !c.closest("thead") && c.getAttribute("role") !== "columnheader" && b.some((x) => x && x !== c && !kepala(x));
        if (kesamping || !adaKepala) for (const x of new Set(b.slice(b.lastIndexOf(c) + 1))) if (x) tambah(x, k);
        if (!kesamping || i === 0) kebawah(i, c, k);
      }));
    });
    for (const l of a.querySelectorAll("label, dt")) {
      const k = labelDari(l);
      if (!k) continue;
      hasil.label.add(k);
      const sesudah = [];
      for (let e = l.nextElementSibling; e && e.tagName !== l.tagName; e = e.nextElementSibling) sesudah.push(e);
      const berisi = (e) => e.matches(ISIAN) || e.querySelector(ISIAN);
      const pilihan = sesudah.filter(berisi);
      if (l.control && l.contains(l.control)) {
        const anak = [...l.children];
        pilihan.push(...anak.slice(anak.findIndex((e) => e.contains(l.control))));
      } else if (l.control && !pilihan.some((e) => e.contains(l.control))) pilihan.push(l.control);
      for (const e of pilihan.length ? pilihan : sesudah) tambah(e, k);
    }
    for (const e of a.querySelectorAll("[aria-label], [placeholder]")) {
      const k = e.matches(ISIAN) && (LABEL.get(rapi(e.getAttribute("aria-label"))) || LABEL.get(rapi(e.placeholder)));
      if (k) { hasil.label.add(k); tambah(e, k); }
    }
  };

  const cari = () => {
    const hasil = { rentang: [], elemen: [], label: new Set() };
    for (const a of akar) {
      if (a !== document && !a.host.isConnected) continue;
      cariTeks(a, hasil);
      for (const e of a.querySelectorAll(ISIAN)) for (const [j, k] of cocok(isi(e))) hasil.elemen.push({ e, jenis: j, k });
      if (kolom.length) cariKolom(a, hasil);
    }
    return hasil;
  };

  // ---------- menutup ----------
  // Tanda tidak pernah dicabut otomatis: isian yang sedang dihapus masih memperlihatkan sebagian datanya.
  let urutan = 0;
  const tutup = (e, asal) => {
    if (!(e.getAttribute(TANDA) in gaya)) {
      // Isian dan daftar yang mengambang butuh dasar yang tidak tembus pandang.
      const padat = e.matches(ISIAN) || /absolute|fixed/.test(getComputedStyle(e).position);
      e.setAttribute(TANDA, (padat ? "p" : "t") + urutan++ % ragam);
    }
    if (getComputedStyle(e).display === "contents") [...e.children].forEach((x) => tutup(x));
    // Kecuali wadah yang baru punya bagian mengambang: semua bagiannya sudah ditutup di putaran yang sama.
    if (asal && asal !== e) for (let x = e.parentElement; x; x = x === asal ? null : x.parentElement) x.removeAttribute(TANDA);
  };
  const terapkan = () => {
    for (const a of akar) for (const e of a.querySelectorAll("*")) if (e.shadowRoot && !akar.has(e.shadowRoot)) pasang(e.shadowRoot);
    const { rentang, elemen } = cari();
    sorot.clear();
    for (const { r } of rentang) sorot.add(r);
    for (const { e, asal } of elemen) tutup(e, asal);
  };
  const isianBaru = (e) => { if (e.matches?.(ISIAN) && cocok(isi(e)).length) tutup(e); };
  const pengamat = new MutationObserver(terapkan);  // berjalan sebelum frame digambar
  function pasang(a) {
    akar.add(a);
    const lembar = new CSSStyleSheet();
    for (const [nama, isiGaya] of Object.entries(gaya)) lembar.insertRule(`[${TANDA}="${nama}"] { ${isiGaya} }`);
    lembar.insertRule(`::highlight(${NAMA}) { background-color: ${RATA}; color: ${RATA}; -webkit-text-fill-color: ${RATA}; text-shadow: none; text-decoration: none; }`);
    a.adoptedStyleSheets = [...a.adoptedStyleSheets, lembar];
    pengamat.observe(a, { subtree: true, childList: true, characterData: true, attributes: true,
      attributeFilter: [TANDA, "value", "placeholder", "aria-label", "type", "role"] });
  }
  CSS.highlights.set(NAMA, sorot);
  pasang(document);

  const lampir = Element.prototype.attachShadow;
  Element.prototype.attachShadow = function (...x) {
    const a = lampir.apply(this, x);
    pasang(a);
    return a;
  };
  // Nilai isian yang diganti lewat JavaScript tidak memicu mutasi maupun event.
  for (const [K, sifat] of [[HTMLInputElement, "value"], [HTMLTextAreaElement, "value"], [HTMLSelectElement, "value"], [HTMLSelectElement, "selectedIndex"]]) {
    const d = Object.getOwnPropertyDescriptor(K.prototype, sifat);
    Object.defineProperty(K.prototype, sifat, { ...d, set(v) { d.set.call(this, v); isianBaru(this); } });
  }
  for (const nama of ["input", "change"]) addEventListener(nama, (e) => isianBaru(e.composedPath()[0]), true);
  const tiapFrame = () => {
    for (const a of akar) a.querySelectorAll(ISIAN).forEach(isianBaru);
    requestAnimationFrame(tiapFrame);
  };
  requestAnimationFrame(tiapFrame);

  // ---------- pemeriksaan akhir, tidak memperbaiki apa pun ----------
  const tertutup = (e) => {
    for (; e; e = e.parentElement || e.getRootNode().host) {
      const g = getComputedStyle(e);
      if (g.filter.startsWith("brightness(0)") && g.display !== "contents") return true;
    }
    return false;
  };
  const tersorot = (r) => CSS.highlights.get(NAMA) === sorot
    && [...sorot].some((x) => x.startContainer === r.startContainer && x.startOffset === r.startOffset && x.endContainer === r.endContainer && x.endOffset === r.endOffset)
    && [r.startContainer, r.endContainer].every((n) => {
      const g = getComputedStyle(n.parentElement || n.getRootNode().host, `::highlight(${NAMA})`);
      return g.backgroundColor === RATA && g.color === RATA;
    });
  const terlihat = (e) => !e || e.checkVisibility({ visibilityProperty: true });
  const periksa = () => {
    const { rentang, elemen, label } = cari();
    const bocor = [], nilai = [], sel = {}, sudah = new Set();
    const catat = (jenis, k, aman, asal) => {
      if (jenis) nilai.push([jenis, k]);
      else if (!sudah.has(asal)) sel[k] = (sel[k] || 0) + 1;
      if (asal) sudah.add(asal);
      if (!aman) bocor.push(jenis || `kolom ${k}`);
    };
    for (const { r, jenis, k } of rentang) {
      const e = r.startContainer.parentElement;
      if (terlihat(e)) catat(jenis, k, tertutup(e) && tertutup(r.endContainer.parentElement) || tersorot(r));
    }
    for (const { e, jenis, k, asal } of elemen) {
      if (terlihat(e)) catat(jenis, k, tertutup(e) || getComputedStyle(e).display === "contents" && [...e.children].every(tertutup), asal);
    }
    return { bocor, nilai, sel, label: [...label] };
  };
  Object.defineProperty(window, "__kvidi", { value: Object.freeze({ periksa, tutup }) });
}
