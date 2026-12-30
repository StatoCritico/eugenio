"use strict";
// Risultati in Excel, ODS e PDF scritti nel browser (26/12/2026): stesso modello di documento di POST /api/report (fase 4,
// servizio/report.py), ma senza server, perché in «Calcolo FV in autoconsumo» i consumi non devono uscire dal computer dell'utente.
//   EUGENIO_DOCUMENTI.xlsx(fflate, doc) · .ods(fflate, doc) · .pdf(fflate, doc) → Uint8Array
//   doc = { titolo, sottotitolo, sezioni: [{ titolo, blocchi: [
//            { tipo: "paragrafo"|"avvertenza", testo } | { tipo: "elenco", voci: [testi] } | { tipo: "tabella", titolo?, intestazioni, righe, decimali?: [n per colonna] } |
//            { tipo: "chiave_valore", voci: [{ nome, valore, unita?, decimali? }] } | { tipo: "immagine", jpeg: { byte, larghezza, altezza }, didascalia } ] }],
//          fonti: [{ testo, url? }] }
//   Nei fogli i numeri restano numeri, la citazione apre ogni foglio e il piè di stampa (regola della licenza del 16/11/2026); le immagini
//   vanno solo nel PDF.
(function (radice) {
  const CITA = "Fonte: EuGEnio – eugenio.statocritico.it", LICENZA = "CC BY 4.0";
  const AVVERTENZA = "Servizio gratuito e senza garanzia: dati calcolati o reperiti con sistemi automatici e verificati a campione; nessuna responsabilità per errori nei dati o nell'uso del documento. "
    + `Sviluppato anche con l'intelligenza artificiale. Riuso libero con licenza ${LICENZA} citando «${CITA}». Segnala gli errori: eugenio.statocritico.it/contatti.html`;
  const NUM = () => radice.EUGENIO_NUMERI || require("./numeri.js");
  const due = (n) => String(n).padStart(2, "0");
  const oggi = () => { const d = new Date(); return `${due(d.getDate())}/${due(d.getMonth() + 1)}/${d.getFullYear()}`; };
  const esc = (s) => String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const decimaliDi = (v) => (Number.isInteger(v) ? 0 : Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 1 ? 2 : 4);
  const testoCella = (v, d) => (v === null || v === undefined || v === "" ? "–" : typeof v === "number" ? NUM().formato(v, d === undefined || d === null ? decimaliDi(v) : d) : String(v));

  // ------------------------------------------------------------------ fogli di calcolo
  // una sezione con dati = un foglio: elenco di righe, ogni cella { v, s } (s: 0 normale, 1 titolo, 2 intestazione, 3 citazione, 4 numero con 2 decimali, 5 migliaia)
  function fogli(doc) {
    const usati = new Set(), out = [];
    const nome = (t) => { const b = t.replace(/[\\/?*[\]:']/g, " ").trim().slice(0, 28) || "Foglio"; let n = b, k = 2; while (usati.has(n.toLowerCase())) n = `${b} ${k++}`; usati.add(n.toLowerCase()); return n; };
    const num = (v, d) => (typeof v !== "number" ? { v: v === null || v === undefined ? "" : v, s: 0 } : { v, s: (d === undefined || d === null ? decimaliDi(v) : d) ? (d > 2 || (d === undefined && Math.abs(v) < 1) ? 0 : 4) : 5 });
    for (const s of doc.sezioni) {
      const dati = s.blocchi.filter((b) => b.tipo === "tabella" || b.tipo === "chiave_valore");
      if (!dati.length) continue;
      const r = [[{ v: `${CITA} (${LICENZA}), ${oggi()}`, s: 3 }], [], [{ v: s.titolo, s: 1 }]];
      for (const b of s.blocchi) {
        if (b.tipo === "paragrafo" || b.tipo === "avvertenza") r.push([{ v: b.testo, s: 0 }]);
        if (b.tipo === "chiave_valore") { r.push([], ["Voce", "Valore", "Unità"].map((v) => ({ v, s: 2 }))); for (const v of b.voci) r.push([{ v: v.nome, s: 0 }, num(v.valore, v.decimali), { v: v.unita || "", s: 0 }]); }
        if (b.tipo === "tabella") { r.push([]); if (b.titolo) r.push([{ v: b.titolo, s: 1 }]); r.push(b.intestazioni.map((v) => ({ v, s: 2 }))); for (const x of b.righe) r.push(x.map((v, i) => num(v, b.decimali && b.decimali[i]))); }
      }
      out.push({ nome: nome(s.titolo), righe: r });
    }
    const info = [[{ v: `${CITA} (${LICENZA}), ${oggi()}`, s: 3 }], [], [{ v: doc.titolo, s: 1 }], [{ v: doc.sottotitolo || "", s: 0 }], []];
    for (const s of doc.sezioni) for (const b of s.blocchi) if (b.tipo === "elenco") { info.push([{ v: s.titolo, s: 1 }], ...b.voci.map((v) => [{ v, s: 0 }]), []); }
    info.push([{ v: "Fonti", s: 1 }], ...doc.fonti.map((f) => [{ v: f.testo, s: 0 }, { v: f.url || "", s: 0 }]), [], [{ v: "Avvertenze", s: 1 }], [{ v: AVVERTENZA, s: 0 }]);
    out.push({ nome: nome("Info"), righe: info });
    return out;
  }
  const colonna = (i) => (i < 26 ? String.fromCharCode(65 + i) : String.fromCharCode(64 + Math.floor(i / 26)) + String.fromCharCode(65 + (i % 26)));
  const larghezze = (righe) => { const l = []; righe.forEach((r) => r.forEach((c, i) => { if (r.length > 1) l[i] = Math.min(46, Math.max(l[i] || 10, String(c.v).length * (typeof c.v === "number" ? 0.7 : 1) + 2)); })); return l.length ? l.map((x) => x || 10) : [60]; };
  function xlsx(ff, doc) {
    const F = fogli(doc), u = ff.strToU8, X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
    const piede = esc(`&8${CITA} (${LICENZA}). Servizio gratuito e senza garanzia. Vedi foglio Info.&R&8&P di &N`), f = {};
    f["[Content_Types].xml"] = u(`${X}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${F.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join("")}</Types>`);
    f["_rels/.rels"] = u(`${X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${R}/officeDocument" Target="xl/workbook.xml"/></Relationships>`);
    f["xl/workbook.xml"] = u(`${X}<workbook xmlns="${M}" xmlns:r="${R}"><sheets>${F.map((s, i) => `<sheet name="${esc(s.nome)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join("")}</sheets></workbook>`);
    f["xl/_rels/workbook.xml.rels"] = u(`${X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${F.map((_, i) => `<Relationship Id="rId${i + 1}" Type="${R}/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join("")}<Relationship Id="rId${F.length + 1}" Type="${R}/styles" Target="styles.xml"/></Relationships>`);
    f["xl/styles.xml"] = u(`${X}<styleSheet xmlns="${M}"><fonts count="4"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="13"/><name val="Arial"/></font><font><b/><sz val="10"/><name val="Arial"/></font><font><i/><sz val="9"/><name val="Arial"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFEDEDED"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="6"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" applyFont="1"/><xf numFmtId="0" fontId="2" fillId="2" borderId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf><xf numFmtId="0" fontId="3" fillId="0" borderId="0" applyFont="1"/><xf numFmtId="4" fontId="0" fillId="0" borderId="0" applyNumberFormat="1"/><xf numFmtId="3" fontId="0" fillId="0" borderId="0" applyNumberFormat="1"/></cellXfs></styleSheet>`);
    F.forEach((s, i) => { f[`xl/worksheets/sheet${i + 1}.xml`] = u(`${X}<worksheet xmlns="${M}"><cols>${larghezze(s.righe).map((l, k) => `<col min="${k + 1}" max="${k + 1}" width="${l.toFixed(1)}" customWidth="1"/>`).join("")}</cols><sheetData>${s.righe.map((r, j) => `<row r="${j + 1}">${r.map((c, k) => (c.v === "" ? "" : typeof c.v === "number" ? `<c r="${colonna(k)}${j + 1}" s="${c.s}"><v>${c.v}</v></c>` : `<c r="${colonna(k)}${j + 1}" s="${c.s}" t="inlineStr"><is><t xml:space="preserve">${esc(c.v)}</t></is></c>`)).join("")}</row>`).join("")}</sheetData><pageSetup paperSize="9" orientation="landscape" fitToHeight="0"/><headerFooter><oddFooter>&amp;L${piede}</oddFooter></headerFooter></worksheet>`); });
    return ff.zipSync(f, { level: 6 });
  }
  function ods(ff, doc) {
    const F = fogli(doc), u = ff.strToU8, X = '<?xml version="1.0" encoding="UTF-8"?>\n', NS = ["office", "style", "text", "table", "number"].map((k) => `xmlns:${k}="urn:oasis:names:tc:opendocument:xmlns:${k === "number" ? "datastyle" : k}:1.0"`).join(" ") + ' xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"';
    const n = (k, d) => `<number:number-style style:name="${k}"><number:number number:decimal-places="${d}" number:min-decimal-places="${d}" number:min-integer-digits="1" number:grouping="true"/></number:number-style>`;
    const cella = (c) => (c.v === "" ? "<table:table-cell/>" : typeof c.v === "number" ? `<table:table-cell table:style-name="c${c.s}" office:value-type="float" office:value="${c.v}"><text:p>${esc(testoCella(c.v))}</text:p></table:table-cell>` : `<table:table-cell table:style-name="c${c.s}" office:value-type="string"><text:p>${esc(c.v)}</text:p></table:table-cell>`);
    const tab = F.map((s, i) => `<table:table table:name="${esc(s.nome)}" table:style-name="ta">${larghezze(s.righe).map((l) => `<table:table-column table:style-name="l${Math.round(l)}"/>`).join("")}${s.righe.map((r) => `<table:table-row>${r.map(cella).join("") || "<table:table-cell/>"}</table:table-row>`).join("")}</table:table>`).join("");
    const lar = [...new Set(F.flatMap((s) => larghezze(s.righe).map(Math.round)))];
    const stile = (k, p, d = "", cel = "") => `<style:style style:name="${k}" style:family="table-cell"${d}>${cel}<style:text-properties ${p}/></style:style>`;
    return ff.zipSync({
      mimetype: [u("application/vnd.oasis.opendocument.spreadsheet"), { level: 0 }],
      "META-INF/manifest.xml": u(`${X}<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>`),
      "styles.xml": u(`${X}<office:document-styles ${NS} office:version="1.2"><office:automatic-styles><style:page-layout style:name="pl"><style:page-layout-properties fo:page-width="29.7cm" fo:page-height="21cm" style:print-orientation="landscape"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="pl"><style:footer><text:p>${esc(`${CITA} (${LICENZA})`)} – <text:page-number>1</text:page-number></text:p></style:footer></style:master-page></office:master-styles></office:document-styles>`),
      "content.xml": u(`${X}<office:document-content ${NS} office:version="1.2"><office:automatic-styles>${lar.map((l) => `<style:style style:name="l${l}" style:family="table-column"><style:table-column-properties style:column-width="${(l * 0.19).toFixed(2)}cm"/></style:style>`).join("")}<style:style style:name="ta" style:family="table" style:master-page-name="Default"><style:table-properties table:display="true"/></style:style>${n("n2", 2)}${n("n0", 0)}${stile("c0", 'fo:font-size="10pt"')}${stile("c1", 'fo:font-size="13pt" fo:font-weight="bold"')}${stile("c2", 'fo:font-size="10pt" fo:font-weight="bold"', "", '<style:table-cell-properties fo:background-color="#ededed" fo:wrap-option="wrap"/>')}${stile("c3", 'fo:font-size="9pt" fo:font-style="italic"')}${stile("c4", 'fo:font-size="10pt"', ' style:data-style-name="n2"')}${stile("c5", 'fo:font-size="10pt"', ' style:data-style-name="n0"')}</office:automatic-styles><office:body><office:spreadsheet>${tab}</office:spreadsheet></office:body></office:document-content>`),
    }, { level: 6 });
  }

  // ------------------------------------------------------------------ PDF (A4, Helvetica con la codifica di Windows)
  const WIN = { "€": 128, "‚": 130, "„": 132, "…": 133, "‘": 145, "’": 146, "“": 147, "”": 148, "•": 149, "–": 150, "—": 151, "™": 153 };
  const CAMBI = { "₂": "2", "−": "-", "→": "->", "≥": ">=", "≤": "<=", "▼": "v", "\u202f": " ", "ρ": "ro", "η": "eta" };
  function codifica(t) { let o = ""; for (const ch of String(t)) { const c = CAMBI[ch] || ch; for (const x of c) { const k = WIN[x] || x.codePointAt(0); o += k < 256 ? String.fromCharCode(k) : "?"; } } return o; }
  let tela = null;
  function misura(t, dim, forte) {                 // Arial e Liberation Sans hanno le stesse larghezze di Helvetica
    if (tela === null) { try { tela = document.createElement("canvas").getContext("2d"); } catch (e) { tela = false; } }
    if (!tela) return String(t).length * dim * 0.52;
    tela.font = `${forte ? "bold " : ""}100px Helvetica, Arial, "Liberation Sans", sans-serif`;
    return tela.measureText([...String(t)].map((c) => CAMBI[c] || c).join("")).width * dim / 100;
  }
  function spezza(t, largo, dim, forte) {
    const out = [];
    for (const par of String(t).split("\n")) {
      let riga = "";
      for (let p of par.split(" ")) {
        while (misura(p, dim, forte) > largo && p.length > 1) { let k = p.length; while (k > 1 && misura((riga ? `${riga} ` : "") + p.slice(0, k), dim, forte) > largo) k--; if (k <= 1 && riga) { out.push(riga); riga = ""; continue; } out.push((riga ? `${riga} ` : "") + p.slice(0, k)); riga = ""; p = p.slice(k); }
        const n = riga ? `${riga} ${p}` : p;
        if (misura(n, dim, forte) > largo && riga) { out.push(riga); riga = p; } else riga = n;
      }
      out.push(riga);
    }
    return out;
  }
  function pdf(ff, doc) {
    const W = 595.28, H = 841.89, SX = 42, DX = W - 42, ALTO = H - 62, BASSO = 62, pagine = [], immagini = [];
    let c = null, y = 0;
    const lat = (s) => { const b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); return b; };
    const stringa = (t) => `(${codifica(t).replace(/[\\()]/g, "\\$&")})`;
    const testo = (x, yy, t, dim, forte = false, grigio = 0) => c.push(`${grigio} g BT /${forte ? "F2" : "F1"} ${dim} Tf ${x.toFixed(2)} ${yy.toFixed(2)} Td ${stringa(t)} Tj ET`);
    const linea = (yy, g = 0.8, x0 = SX, x1 = DX) => c.push(`${g} G 0.5 w ${x0.toFixed(2)} ${yy.toFixed(2)} m ${x1.toFixed(2)} ${yy.toFixed(2)} l S`);
    function pagina() { c = []; pagine.push(c); y = ALTO; testo(SX, H - 36, "EuGEnio", 12, true); const t = doc.titolo; testo((W - misura(t, 9, false)) / 2, H - 36, t, 9); linea(H - 44, 0.6); }
    const spazio = (h) => { if (y - h < BASSO) pagina(); };
    function paragrafo(t, dim = 9.5, forte = false, x = SX, largo = DX - SX) { for (const r of spezza(t, largo, dim, forte)) { spazio(dim * 1.35); y -= dim * 1.35; testo(x, y, r, dim, forte); } }
    function tabella(int, righe, dec) {
      const n = int.length, dim = n > 9 ? 6.5 : n > 6 ? 7.5 : 8.5, pad = 3, numerica = int.map((_, i) => righe.some((r) => typeof r[i] === "number") && righe.every((r) => typeof r[i] !== "string"));
      const T = righe.map((r) => int.map((_, i) => testoCella(r[i], dec && dec[i])));
      const vuole = int.map((h, i) => Math.max(...String(h).split(" ").map((p) => misura(p, dim, true)), Math.min(260, Math.max(0, ...T.map((r) => misura(r[i], dim, false))))) + 2 * pad + 1), tot = vuole.reduce((a, b) => a + b, 0), L = vuole.map((v) => (tot > DX - SX ? v * (DX - SX) / tot : v + (DX - SX - tot) * v / tot));
      const riga = (celle, forte) => {
        const s = celle.map((t, i) => spezza(t, L[i] - 2 * pad, dim, forte)), h = Math.max(...s.map((k) => k.length)) * dim * 1.25 + 4;
        if (y - h < BASSO) { pagina(); if (!forte) riga(int, true); }
        if (forte) c.push(`0.93 g ${SX} ${(y - h).toFixed(2)} ${(DX - SX).toFixed(2)} ${h.toFixed(2)} re f`);
        let x = SX;
        s.forEach((k, i) => { k.forEach((t, j) => testo(numerica[i] ? x + L[i] - pad - misura(t, dim, forte) : x + pad, y - dim * (1.1 + 1.25 * j), t, dim, forte)); x += L[i]; });
        y -= h; linea(y);
      };
      y -= 4; riga(int, true); T.forEach((r) => riga(r, false)); y -= 8;
    }
    pagina();
    y -= 8; paragrafo(doc.titolo, 17, true); if (doc.sottotitolo) paragrafo(doc.sottotitolo, 10.5); paragrafo(`Calcolato il ${oggi()} nel browser di chi l'ha chiesto.`, 8.5); y -= 6;
    for (const s of doc.sezioni) {
      spazio(70); y -= 8; paragrafo(s.titolo, 13, true); y -= 3;
      for (const b of s.blocchi) {
        if (b.tipo === "paragrafo") { paragrafo(b.testo); y -= 4; }
        if (b.tipo === "avvertenza") { paragrafo(b.testo, 9, false, SX + 10, DX - SX - 10); y -= 4; }
        if (b.tipo === "elenco") { for (const v of b.voci) { spazio(14); testo(SX + 2, y - 12.8, "•", 9.5); paragrafo(v, 9.5, false, SX + 12, DX - SX - 12); y -= 1; } y -= 4; }
        if (b.tipo === "chiave_valore") tabella(["Voce", "Valore"], b.voci.map((v) => [v.nome, `${testoCella(v.valore, v.decimali)}${v.unita && v.valore !== null && v.valore !== undefined ? ` ${v.unita}` : ""}`]));
        if (b.tipo === "tabella") { if (b.titolo) { spazio(40); paragrafo(b.titolo, 10, true); } tabella(b.intestazioni, b.righe, b.decimali); }
        if (b.tipo === "immagine") { const w = DX - SX, h = w * b.jpeg.altezza / b.jpeg.larghezza; spazio(h + 8); y -= h; immagini.push(b.jpeg); c.push(`q ${w.toFixed(2)} 0 0 ${h.toFixed(2)} ${SX} ${y.toFixed(2)} cm /I${immagini.length} Do Q`); y -= 8; }
      }
    }
    spazio(60); y -= 8; paragrafo("Fonti", 13, true); y -= 3;
    for (const f of doc.fonti) { paragrafo(`${f.testo}${f.url ? ` – ${f.url}` : ""}`, 8.5); y -= 2; }
    y -= 6; paragrafo("Avvertenze", 13, true); y -= 3; paragrafo(AVVERTENZA, 8.5);
    pagine.forEach((p, i) => { c = p; linea(50, 0.6); testo(SX, 40, `${CITA} (${LICENZA}). Servizio gratuito e senza garanzia: usa i risultati come stima.`, 7.5, false, 0.3); const n = `${i + 1} di ${pagine.length}`; testo(DX - misura(n, 7.5), 40, n, 7.5, false, 0.3); });
    // oggetti: 1 catalogo, 2 pagine, 3-4 caratteri, poi immagini, poi pagina + contenuto
    const parti = [], pos = []; let lung = 0;
    const metti = (x) => { const b = typeof x === "string" ? lat(x) : x; parti.push(b); lung += b.length; };
    const oggetto = (k, testa, flusso) => { pos[k] = lung; metti(`${k} 0 obj\n`); if (flusso) { metti(`<<${testa}/Length ${flusso.length}>>\nstream\n`); metti(flusso); metti("\nendstream"); } else metti(testa); metti("\nendobj\n"); };
    const p0 = 5 + immagini.length;
    metti("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
    oggetto(1, "<</Type/Catalog/Pages 2 0 R/Lang(it-IT)>>");
    oggetto(2, `<</Type/Pages/Count ${pagine.length}/Kids[${pagine.map((_, i) => `${p0 + 2 * i} 0 R`).join(" ")}]>>`);
    oggetto(3, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"); oggetto(4, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica-Bold/Encoding/WinAnsiEncoding>>");
    immagini.forEach((m, i) => oggetto(5 + i, `/Type/XObject/Subtype/Image/Width ${m.larghezza}/Height ${m.altezza}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode`, m.byte));
    const ris = `<</Font<</F1 3 0 R/F2 4 0 R>>${immagini.length ? `/XObject<<${immagini.map((_, i) => `/I${i + 1} ${5 + i} 0 R`).join("")}>>` : ""}>>`;
    pagine.forEach((p, i) => { oggetto(p0 + 2 * i, `<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${W} ${H}]/Resources${ris}/Contents ${p0 + 2 * i + 1} 0 R>>`); oggetto(p0 + 2 * i + 1, "/Filter/FlateDecode", ff.zlibSync(lat(p.join("\n")))); });
    const k = p0 + 2 * pagine.length, inizio = lung;
    metti(`xref\n0 ${k}\n0000000000 65535 f \n`); for (let i = 1; i < k; i++) metti(`${String(pos[i]).padStart(10, "0")} 00000 n \n`);
    metti(`trailer\n<</Size ${k}/Root 1 0 R/Info<</Title${stringa(doc.titolo)}/Producer(EuGEnio)>>>>\nstartxref\n${inizio}\n%%EOF\n`);
    const out = new Uint8Array(lung); let o = 0; for (const b of parti) { out.set(b, o); o += b.length; }
    return out;
  }
  const api = { xlsx, ods, pdf, CITA, AVVERTENZA };
  radice.EUGENIO_DOCUMENTI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
