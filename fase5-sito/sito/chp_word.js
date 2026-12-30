"use strict";
// Scheda in Word (.docx) scritta nel browser (30/12/2026): stesso modello di documento di documenti_locali.js, nessun dato al server.
//   EUGENIO_CHP_WORD.docx(fflate, doc) → Uint8Array      blocchi: paragrafo, avvertenza, elenco, chiave_valore, tabella, immagine (JPEG)
// A4 verticale, stili modificabili (Titolo, Titolo 1, Normale), elenchi puntati veri, intestazioni di tabella ripetute a ogni pagina, piè con la citazione.
(function (radice) {
  const NUM = () => radice.EUGENIO_NUMERI || require("./numeri.js");
  const CITA = "Fonte: EuGEnio – eugenio.statocritico.it", LICENZA = "CC BY 4.0";
  const AVVERTENZA = `Servizio gratuito e senza garanzia: dati calcolati o reperiti con sistemi automatici e verificati a campione; nessuna responsabilità per errori nei dati o nell'uso del documento. Riuso libero con licenza ${LICENZA} citando «${CITA}».`;
  const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main", R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships", LARGO = 9638;   // twip: A4 meno 2 cm per lato
  const esc = (s) => String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const oggi = () => { const d = new Date(), z = (n) => String(n).padStart(2, "0"); return `${z(d.getDate())}/${z(d.getMonth() + 1)}/${d.getFullYear()}`; };
  const testo = (v, d) => (v === null || v === undefined || v === "" ? "–" : typeof v === "number" ? NUM().formato(v, d === undefined || d === null ? (Number.isInteger(v) || Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 1 ? 2 : 4) : d).replace(/^-/, "−") : String(v));
  const run = (t, p = "") => `<w:r>${p ? `<w:rPr>${p}</w:rPr>` : ""}<w:t xml:space="preserve">${esc(t)}</w:t></w:r>`;
  const par = (dentro, stile = "", altro = "") => `<w:p>${stile || altro ? `<w:pPr>${stile ? `<w:pStyle w:val="${stile}"/>` : ""}${altro}</w:pPr>` : ""}${dentro}</w:p>`;

  function tabella(int, righe, dec) {
    const n = int.length, num = int.map((_, i) => righe.some((r) => typeof r[i] === "number") && !righe.some((r) => typeof r[i] === "string" && r[i].length > 14)), T = righe.map((r) => int.map((_, i) => testo(r[i], dec && dec[i])));
    // larghezze secondo il testo più lungo, tra un minimo e un massimo, portate a tutta pagina
    const peso = int.map((h, i) => Math.min(38, Math.max(6, ...String(h).split(" ").map((x) => x.length + 1), ...T.map((r) => Math.min(38, r[i].length + 1))))), tot = peso.reduce((a, b) => a + b, 0), L = peso.map((x) => Math.round(x / tot * LARGO)), dim = n > 8 ? 13 : n > 5 ? 15 : 18;
    const cella = (t, i, testa) => `<w:tc><w:tcPr><w:tcW w:w="${L[i]}" w:type="dxa"/>${testa ? '<w:shd w:val="clear" w:color="auto" w:fill="EDEDED"/>' : ""}</w:tcPr>${par(run(t, `${testa ? "<w:b/>" : ""}<w:sz w:val="${dim}"/>`), "Tabella", num[i] ? '<w:jc w:val="right"/>' : "")}</w:tc>`;
    const riga = (c, testa) => `<w:tr><w:trPr><w:cantSplit/>${testa ? "<w:tblHeader/>" : ""}</w:trPr>${c.map((t, i) => cella(t, i, testa)).join("")}</w:tr>`, bordo = ["top", "left", "bottom", "right", "insideH", "insideV"].map((b) => `<w:${b} w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>`).join("");
    return `<w:tbl><w:tblPr><w:tblW w:w="${LARGO}" w:type="dxa"/><w:tblBorders>${bordo}</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>${L.map((x) => `<w:gridCol w:w="${x}"/>`).join("")}</w:tblGrid>${riga(int, true)}${T.map((r) => riga(r, false)).join("")}</w:tbl>${par("", "Tabella")}`;
  }
  function docx(ff, doc) {
    const u = ff.strToU8, f = {}, rel = [], immagini = [], corpo = [];
    const immagine = (b) => {
      immagini.push(b.jpeg.byte); const k = immagini.length, cx = Math.round(17 * 360000), cy = Math.round(cx * b.jpeg.altezza / b.jpeg.larghezza); rel.push(`<Relationship Id="im${k}" Type="${R}/image" Target="media/grafico${k}.jpg"/>`);
      const A = "http://schemas.openxmlformats.org/drawingml/2006/main", P = "http://schemas.openxmlformats.org/drawingml/2006/picture";
      return par(`<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" distT="0" distB="0" distL="0" distR="0"><wp:extent cx="${cx}" cy="${cy}"/><wp:docPr id="${k}" name="Grafico ${k}" descr="${esc(b.didascalia || "")}"/><a:graphic xmlns:a="${A}"><a:graphicData uri="${P}"><pic:pic xmlns:pic="${P}"><pic:nvPicPr><pic:cNvPr id="${k}" name="grafico${k}.jpg"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="im${k}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${cx}" cy="${cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>`, "", "<w:keepNext/>");
    };
    corpo.push(par(run(doc.titolo), "Title"), ...(doc.sottotitolo ? [par(run(doc.sottotitolo), "Subtitle")] : []), par(run(`Calcolato il ${oggi()} con EuGEnio, nel browser di chi l'ha chiesto.`), "Nota"));
    for (const s of doc.sezioni) {
      corpo.push(par(run(s.titolo), "Heading1"));
      for (const b of s.blocchi) {
        if (b.tipo === "paragrafo") corpo.push(par(run(b.testo, b.forte ? '<w:b/><w:sz w:val="26"/>' : "")));
        if (b.tipo === "avvertenza") corpo.push(par(run(b.testo, "<w:i/>"), "Nota"));
        if (b.tipo === "elenco") for (const v of b.voci) corpo.push(par(run(v), "Elenco"));
        if (b.tipo === "chiave_valore") corpo.push(tabella(["Voce", "Valore"], b.voci.map((v) => [v.nome, `${testo(v.valore, v.decimali)}${v.unita && v.valore !== null && v.valore !== undefined ? ` ${v.unita}` : ""}`])));
        if (b.tipo === "tabella") corpo.push(...(b.titolo ? [par(run(b.titolo, "<w:b/>"), "", "<w:keepNext/>")] : []), tabella(b.intestazioni, b.righe, b.decimali));
        if (b.tipo === "immagine") corpo.push(immagine(b));                            // il titolo è già nel grafico
      }
    }
    corpo.push(par(run("Fonti"), "Heading1")); let n = 0;
    for (const x of doc.fonti) { if (!x.url) { corpo.push(par(run(x.testo), "Elenco")); continue; } rel.push(`<Relationship Id="url${++n}" Type="${R}/hyperlink" Target="${esc(x.url)}" TargetMode="External"/>`); corpo.push(par(`<w:hyperlink r:id="url${n}">${run(x.testo, '<w:color w:val="0B5394"/><w:u w:val="single"/>')}</w:hyperlink>`, "Elenco")); }
    corpo.push(par(run("Avvertenze"), "Heading1"), par(run(AVVERTENZA), "Nota"));
    const T = "application/vnd.openxmlformats-officedocument.wordprocessingml.";
    f["[Content_Types].xml"] = u(`${X}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="jpg" ContentType="image/jpeg"/><Override PartName="/word/document.xml" ContentType="${T}document.main+xml"/><Override PartName="/word/styles.xml" ContentType="${T}styles+xml"/><Override PartName="/word/numbering.xml" ContentType="${T}numbering+xml"/><Override PartName="/word/footer1.xml" ContentType="${T}footer+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>`);
    f["_rels/.rels"] = u(`${X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="${R}/officeDocument" Target="word/document.xml"/><Relationship Id="r2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>`);
    f["docProps/core.xml"] = u(`${X}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>${esc(doc.titolo)}</dc:title><dc:creator>EuGEnio – eugenio.statocritico.it</dc:creator><dc:language>it-IT</dc:language></cp:coreProperties>`);
    f["word/document.xml"] = u(`${X}<w:document xmlns:w="${W}" xmlns:r="${R}"><w:body>${corpo.join("")}<w:sectPr><w:footerReference w:type="default" r:id="pie"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>`);
    f["word/_rels/document.xml.rels"] = u(`${X}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="st" Type="${R}/styles" Target="styles.xml"/><Relationship Id="nu" Type="${R}/numbering" Target="numbering.xml"/><Relationship Id="pie" Type="${R}/footer" Target="footer1.xml"/>${rel.join("")}</Relationships>`);
    const st = (id, nome, ppr, rpr, base = "Normal") => `<w:style w:type="paragraph" w:styleId="${id}"><w:name w:val="${nome}"/>${base ? `<w:basedOn w:val="${base}"/>` : ""}<w:qFormat/><w:pPr>${ppr}</w:pPr><w:rPr>${rpr}</w:rPr></w:style>`;
    f["word/styles.xml"] = u(`${X}<w:styles xmlns:w="${W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial" w:eastAsia="Arial"/><w:sz w:val="20"/><w:lang w:val="it-IT"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:after="100" w:line="264" w:lineRule="auto"/></w:pPr></w:style>${st("Title", "Title", '<w:spacing w:after="60"/>', '<w:b/><w:sz w:val="36"/>')}${st("Subtitle", "Subtitle", '<w:spacing w:after="60"/>', '<w:color w:val="555555"/><w:sz w:val="22"/>')}${st("Heading1", "heading 1", '<w:keepNext/><w:spacing w:before="260" w:after="100"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="26"/>')}${st("Nota", "Nota", '<w:spacing w:after="100"/>', '<w:color w:val="555555"/><w:sz w:val="17"/>')}${st("Tabella", "Testo di tabella", '<w:spacing w:before="20" w:after="20" w:line="240" w:lineRule="auto"/>', '<w:sz w:val="18"/>')}${st("Elenco", "Elenco puntato", '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:spacing w:after="50"/>', "")}</w:styles>`);
    f["word/numbering.xml"] = u(`${X}<w:numbering xmlns:w="${W}"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="340" w:hanging="227"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>`);
    const campo = (c) => `<w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:instrText xml:space="preserve"> ${c} </w:instrText></w:r><w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:t>1</w:t></w:r><w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>`;
    f["word/footer1.xml"] = u(`${X}<w:ftr xmlns:w="${W}">${par(`${run(`${CITA} (${LICENZA}). Servizio gratuito e senza garanzia.`, '<w:sz w:val="16"/>')}<w:r><w:tab/></w:r>${run("Pagina ", '<w:sz w:val="16"/>')}${campo("PAGE")}${run(" di ", '<w:sz w:val="16"/>')}${campo("NUMPAGES")}`, "", `<w:tabs><w:tab w:val="right" w:pos="${LARGO}"/></w:tabs>`)}</w:ftr>`);
    immagini.forEach((b, i) => { f[`word/media/grafico${i + 1}.jpg`] = b; });
    return ff.zipSync(f, { level: 6 });
  }
  const API = { docx };
  radice.EUGENIO_CHP_WORD = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
