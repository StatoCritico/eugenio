"use strict";
// Fotovoltaico › «Valutazione vincoli per fotovoltaico a terra» (fv-vincoli.html, fase 18, 30/11/2026; contratto in
// fase18-fv-vincoli/CONTRATTO.md). Struttura e mappa come «CER – Sviluppo impianti FV» (fv_cer.js).
//
//  1. terreno: righe di dati catastali (comune con ricerca, sezione, foglio, particella; «+ aggiungi particella») lette con
//     GET /api/fv-vincoli/particella, oppure «Scegli sulla mappa»: clic = la particella che contiene il punto
//     (GET /api/fv-vincoli/particella/punto), Maiuscolo + clic = la aggiunge; più particelle = un solo terreno;
//  2. impianto: potenza di riferimento (kWp o MWp), casella CER attiva SOLO sotto 1 MWp (sopra spenta e disabilitata, con la
//     spiegazione), agrivoltaico, raggio del cumulo (1–50 km, 30 di predefinito);
//  3. «Analizza» → POST /api/fv-vincoli/analisi: giudizio, esiti per gruppo con i semafori, aree idonee (in evidenza con la
//     CER, insieme all'area convenzionale del GSE letta DAL BROWSER come in rete.js: poligono solo sulla mappa, al server e nei
//     file solo il codice), superficie utilizzabile, potenza installabile, cumulo, rete; «Scarica la relazione (PDF)» →
//     POST /api/fv-vincoli/relazione?formato=pdf con lo stesso corpo.
// Mappa: ortofoto, particelle catastali (strati_gl.js), strati «mostrabili» dei vincoli (/api/fv-vincoli/strati), impianti FV
// esistenti, cerchio del cumulo, righello. Collegamento salvabile: solo dati catastali e opzioni (mai file).
// Con ?prova=1 niente server: risposte SINTETICHE generate qui (e dati di rete sintetici di rete.js), dichiarate in pagina.
(function () {
  const $ = (id) => document.getElementById(id);
  const R = window.EUGENIO_RETE, C = window.EUGENIO_CONFINI;
  if (!$("mappa-dettaglio") || !window.maplibregl || !R || !C) return;
  const ml = window.maplibregl;
  const LIMITE_CER_KWP = 1000, ZOOM_VINCOLI = 12, CONTESTO = "s2cloudless2016";
  const COLORE_TERRENO = "#ffd400", COLORE_UTILE = "#2e9d4f", COLORE_IMPIANTI = "#f08a00", COLORE_RAGGIO = "#7b1fa2";
  const COLORI_VINCOLI = ["#c62828", "#7b1fa2", "#1565c0", "#00838f", "#6d4c41", "#ad1457", "#2e7d32", "#ef6c00"];
  const SEMAFORI = { rosso: "#d32f2f", giallo: "#f5c400", verde: "#2e9d4f", grigio: "#9a9a9a" };
  const NOMI_SEMAFORI = { rosso: "esclude parte del terreno", giallo: "condizioni o verifiche", verde: "nessuna interferenza", grigio: "dati non ancora disponibili" };
  const ESITI = { interferenza: "interferisce", fascia: "nella fascia di rispetto", vicino: "vicino", nessuna: "nessuna interferenza", non_disponibile: "dato non ancora disponibile" };
  const EFFETTI = { esclude: "esclude", condiziona: "condiziona", segnala: "da verificare", idonea: "area idonea", informa: "informativo" };
  const CLASSI = { idonea: "idonea", non_idonea: "non idonea", ordinaria: "ordinaria (né idonea né non idonea)", da_verificare: "da verificare" };
  const GIUDIZI = { "fattibile": "verde", "fattibile con condizioni": "giallo", "critico": "arancione", "non fattibile": "rosso" };
  const vuota = () => ({ type: "FeatureCollection", features: [] });
  const colore = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(+x) ? "–" : window.EUGENIO_NUMERI.formato(+x, d));
  const kw = (x) => (+x >= 1000 ? `${num(x / 1000, 2)} MWp` : `${num(x)} kWp`);
  const m2 = (x) => `${num(x)} m² (${num(x / 10000, 2)} ha)`;
  const dist = (x) => (x === null || x === undefined ? "–" : +x >= 1000 ? `${num(x / 1000, 1)} km` : `${num(x)} m`);
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  function messaggio(id, t, errore = false) { const m = $(id); if (!m) return; m.textContent = t; m.classList.toggle("errore", errore); }
  const st = {
    det: null, fonti: [], fonte: null, contesto: null, manuale: false, sposta: null, strati: null, righello: null, pronto: false,
    modo: "catasto", righe: [], info: null, esito: null, corpo: null, area: null, areaGeo: null, comuni: new Map(),
    vincoliAccesi: new Set(), vincoli: new Map(),
  };
  R.avvisoProva(document.querySelector(".pannello"));

  // ================================================================== prova (?prova=1): risposte sintetiche
  const COMUNI_PROVA = [["099014", "Rimini", "RN", 12.5657, 44.0594, "H294"], ["040007", "Cesena", "FC", 12.2431, 44.1394, "C573"],
    ["037006", "Bologna", "BO", 11.3426, 44.4949, "A944"], ["039014", "Ravenna", "RA", 12.1997, 44.4175, "H199"]];
  const hash = (s) => { let x = 2166136261; for (const c of String(s)) { x ^= c.charCodeAt(0); x = Math.imul(x, 16777619); } return x >>> 0; };
  const quadrato = (lon, lat, mx, my = mx) => {
    const dx = mx / (111320 * Math.cos(lat * Math.PI / 180)), dy = my / 110574;
    return { type: "Polygon", coordinates: [[[lon - dx, lat - dy], [lon + dx, lat - dy], [lon + dx, lat + dy], [lon - dx, lat + dy], [lon - dx, lat - dy]]] };
  };
  function comuneProva(q) {
    const t = String(q || "").trim().toLowerCase();
    return COMUNI_PROVA.find((c) => c[0] === t || c[5].toLowerCase() === t || c[1].toLowerCase() === t || `${c[1]} (${c[2]})`.toLowerCase() === t) || null;
  }
  function featureProva(c, sezione, foglio, particella, geometria) {
    const ref = `${c[5]}${sezione || "_"}${String(foglio).padStart(4, "0")}00.${particella}`;
    return { type: "Feature", geometry: geometria, properties: { riferimento: ref, belfiore: c[5], sezione: sezione || "", foglio: String(+foglio || foglio),
      particella: String(particella), comune: c[1], istat: c[0], provincia: c[2], area_m2: areaGeo(geometria), fonte: "DATI SINTETICI DI PROVA", origine: "prova" } };
  }
  function areaGeo(g) {
    const anelli = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    let a = 0;
    for (const pol of anelli) {
      pol.forEach((r, i) => {
        const lat0 = r[0][1] * Math.PI / 180, kx = 111320 * Math.cos(lat0), ky = 110574;
        let s = 0; for (let k = 0; k < r.length - 1; k++) s += r[k][0] * kx * r[k + 1][1] * ky - r[k + 1][0] * kx * r[k][1] * ky;
        a += (i ? -1 : 1) * Math.abs(s) / 2;
      });
    }
    return Math.round(a);
  }
  function centro(gs) {
    let o = 180, s = 90, e = -180, n = -90;
    for (const g of gs) for (const pol of (g.type === "Polygon" ? [g.coordinates] : g.coordinates)) for (const [x, y] of pol[0]) { o = Math.min(o, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y); }
    return { lon: (o + e) / 2, lat: (s + n) / 2, bbox: [o, s, e, n] };
  }
  async function finto(percorso, corpo) {
    await new Promise((ok) => setTimeout(ok, 150));
    const u = new URL(percorso, location.origin), q = u.searchParams;
    if (u.pathname.endsWith("/info")) {
      return { disponibile: true, versione: "prova", limite_cer_kwp: LIMITE_CER_KWP, strati: [
        { id: "prova_natura2000", nome: "Rete Natura 2000 (prova)", gruppo: "ambiente", effetto: "esclude", mostrabile: true, pronto: true, licenza: "CC BY 4.0", attribuzione: "DATI SINTETICI DI PROVA" },
        { id: "prova_fiumi", nome: "Corsi d'acqua e fasce di 150 m (prova)", gruppo: "paesaggio", effetto: "condiziona", mostrabile: true, pronto: true, licenza: "CC BY 4.0", attribuzione: "DATI SINTETICI DI PROVA" },
        { id: "prova_chiuso", nome: "Strato con licenza chiusa (prova)", gruppo: "rischi", effetto: "esclude", mostrabile: false, pronto: true, licenza: "riservata" }] };
    }
    if (u.pathname.endsWith("/particella/punto")) {
      const lon = +q.get("lon"), lat = +q.get("lat");
      let c = COMUNI_PROVA[0], d = Infinity;
      for (const x of COMUNI_PROVA) { const e = (x[3] - lon) ** 2 + (x[4] - lat) ** 2; if (e < d) { d = e; c = x; } }
      const passo = 0.004, i = Math.floor(lon / passo), j = Math.floor(lat / passo);
      const g = quadrato((i + 0.5) * passo, (j + 0.5) * passo, 150, 210);
      return featureProva(c, "", 10 + (hash(`${i}`) % 90), 100 + (hash(`${i},${j}`) % 400), g);
    }
    if (u.pathname.endsWith("/particella")) {
      const c = comuneProva(q.get("comune"));
      if (!c) throw new Error(`Comune «${q.get("comune")}» non trovato (prova: Rimini, Cesena, Bologna, Ravenna).`);
      // particelle dello stesso foglio una accanto all'altra (larghe 300 m), il foglio a qualche km dal centro del comune
      const f = (+q.get("foglio") || hash(q.get("foglio"))) % 7, n = (+q.get("particella") || hash(q.get("particella"))) % 10;
      const dx = 300 / (111320 * Math.cos(c[4] * Math.PI / 180));
      return featureProva(c, (q.get("sezione") || "").toUpperCase(), q.get("foglio"), q.get("particella"), quadrato(c[3] + 0.03 + f * 0.03 + n * dx, c[4] - 0.02, 150, 210));
    }
    if (u.pathname.endsWith("/strati")) {
      const [o, s, e, n] = q.get("bbox").split(",").map(Number), x = (o + e) / 2, y = (s + n) / 2;
      const g = q.get("id") === "prova_fiumi" ? quadrato(x + 0.004, y, 40, 900) : quadrato(x - 0.005, y + 0.003, 400, 300);
      return { type: "FeatureCollection", disponibile: true, attribuzione: "DATI SINTETICI DI PROVA", features: [{ type: "Feature", geometry: g, properties: { nome: q.get("id") === "prova_fiumi" ? "Fiume di prova" : "ZSC di prova", tipo: "prova" } }] };
    }
    if (u.pathname.endsWith("/analisi")) return analisiProva(corpo);
    throw new Error("rotta di prova sconosciuta");
  }
  function analisiProva(b) {
    const gs = st.righe.filter((r) => r.feature).map((r) => r.feature.geometry);
    if (!gs.length) throw new Error("Indica il terreno: dati catastali di almeno una particella o un poligono.");
    const sup = gs.reduce((a, g) => a + areaGeo(g), 0), c = centro(gs);
    const kwp = +b.potenza_kwp, cer = !!b.cer && kwp < LIMITE_CER_KWP, ha = b.agrivoltaico ? 2.5 : 1.4;
    const utile = Math.round(sup * 0.78), inst = utile / 10000 / ha * 1000;
    const esiti = [
      { strato: "prova_natura2000", nome: "Rete Natura 2000 (prova)", gruppo: "ambiente", effetto: "esclude", esito: "interferenza", area_m2: Math.round(sup * 0.18), quota: 0.18, distanza_m: 0, elementi: [{ nome: "ZSC di prova", tipo: "ZSC", distanza_m: 0, area_m2: Math.round(sup * 0.18) }], norma: "Dir. 92/43/CEE", fonte: "prova", licenza: "CC BY 4.0", anno: "2025", nota: "" },
      { strato: "prova_parchi", nome: "Parchi e riserve (prova)", gruppo: "ambiente", effetto: "esclude", esito: "nessuna", area_m2: 0, quota: 0, distanza_m: null, elementi: [], norma: "L. 394/1991", fonte: "prova", licenza: "CC BY 4.0", anno: "2025", nota: "" },
      { strato: "prova_fiumi", nome: "Corsi d'acqua e fasce di 150 m (prova)", gruppo: "paesaggio", effetto: "condiziona", esito: "vicino", area_m2: 0, quota: 0, distanza_m: 320, elementi: [{ nome: "Fiume di prova", tipo: "fiume", distanza_m: 320, area_m2: 0 }], norma: "D.Lgs. 42/2004 art. 142 c. 1 lett. c", fonte: "prova", licenza: "CC BY 4.0", anno: "2024", nota: "" },
      { strato: "prova_frane", nome: "Frane (prova)", gruppo: "rischi", effetto: "esclude", esito: "non_disponibile", area_m2: 0, quota: 0, distanza_m: null, elementi: [], norma: "", fonte: "prova", licenza: "CC BY 4.0", anno: "", nota: "archivio non ancora preparato sul server" },
    ];
    const gruppi = [{ gruppo: "ambiente", nome: "Ambiente", semaforo: "rosso", n: 2, non_disponibili: 0 }, { gruppo: "paesaggio", nome: "Paesaggio", semaforo: "giallo", n: 1, non_disponibili: 0 },
      { gruppo: "rischi", nome: "Rischi naturali", semaforo: "grigio", n: 1, non_disponibili: 1 }];
    const fasce = [1, 3, 5, 10, 20, 30].filter((k) => k <= b.raggio_cumulo_km || k === 1).map((k, i) => ({ km: k, n: i * 2, area_m2: i * 2 * 21000, potenza_kwp: i * 2 * 1500 }));
    const impianti = [0, 1, 2, 3, 4, 5].map((i) => { const a = i * 1.1, d = 1500 + i * 2600; return { nome: `Impianto di prova ${i + 1}`, distanza_m: d, area_m2: 18000 + i * 4000, potenza_kwp: 1300 + i * 280,
      lon: c.lon + Math.cos(a) * d / (111320 * Math.cos(c.lat * Math.PI / 180)), lat: c.lat + Math.sin(a) * d / 110574, fonte: "DATI SINTETICI DI PROVA" }; });
    const giudizio = inst < kwp ? "critico" : "fattibile con condizioni";
    const motivi = [...(inst < kwp ? [`la superficie utilizzabile basta per ${kw(inst)}, meno della potenza di riferimento (${kw(kwp)})`] : []),
      "«Rete Natura 2000 (prova)» copre il 18 % del terreno (parte esclusa)", "«Corsi d'acqua e fasce di 150 m (prova)» a 320 m dal terreno",
      "dati non ancora disponibili sul server per 1 strati: controllo incompleto"];
    return { terreno: gs.length === 1 ? gs[0] : { type: "MultiPolygon", coordinates: gs.flatMap((g) => (g.type === "Polygon" ? [g.coordinates] : g.coordinates)) },
      utilizzabile: gs[0], superficie_m2: sup, utilizzabile_m2: utile, margine_m: 5, potenza_kwp: kwp, cer, agrivoltaico: !!b.agrivoltaico, ha_mwp: ha,
      potenza_installabile_kwp: Math.round(inst * 10) / 10, superficie_necessaria_m2: Math.round(kwp / 1000 * ha * 10000), basta: inst >= kwp,
      giudizio, motivi, esiti, gruppi, centroide: [c.lon, c.lat],
      particelle: st.righe.filter((r) => r.feature).map((r) => ({ ...r.feature.properties, area_m2: r.feature.properties.area_m2 })), comune: { nome: st.righe[0] && st.righe[0].feature ? st.righe[0].feature.properties.comune : "Rimini" },
      idoneita: { regime: cer ? "cer" : "ordinario", classe: "idonea", procedura: "PAS", criteri: [{ codice: "art. 11-bis c. 1 lett. c", testo: "aree agricole entro 500 m da zone industriali (prova)", soddisfatto: true, misura: "distanza 230 m" }], nota: "regole SINTETICHE di prova" },
      cumulo: { disponibile: true, raggio_km: +b.raggio_cumulo_km, fasce, impianti },
      rete: { disponibile: true, cabine: [{ nome: "CP DI PROVA", codice_cp: "DP000", area_gse: "AC000PROVA", gestore: "prova", distanza_m: 3400, livello: "GIALLO" }] },
      sole: { kwh_kwp: 1259, energia_mwh_riferimento: Math.round(kwp * 1.259), energia_mwh_installabile: Math.round(inst * 1.259), metodo: "stima indicativa per latitudine (prova)" },
      fonti: [{ testo: "DATI SINTETICI DI PROVA: nessuna fonte reale" }], area_gse: b.area_gse || null,
      nota_area_gse: "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE",
      avvertenza: "Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione degli strumenti di pianificazione e il parere degli enti." };
  }
  function pdfProva() {
    // PDF minimo valido (una pagina di testo) per provare lo scarico senza server
    const testo = "Relazione di prova - DATI SINTETICI (?prova=1), non reali";
    const ogg = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
      null, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"];
    const flusso = `BT /F1 14 Tf 60 780 Td (${testo}) Tj ET`;
    ogg[3] = `<< /Length ${flusso.length} >>\nstream\n${flusso}\nendstream`;
    let s = "%PDF-1.4\n"; const pos = [];
    ogg.forEach((o, i) => { pos.push(s.length); s += `${i + 1} 0 obj\n${o}\nendobj\n`; });
    const xref = s.length;
    s += `xref\n0 ${ogg.length + 1}\n0000000000 65535 f \n${pos.map((p) => `${String(p).padStart(10, "0")} 00000 n \n`).join("")}`;
    s += `trailer\n<< /Size ${ogg.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
    return new Blob([s], { type: "application/pdf" });
  }
  async function api(percorso, corpo) {
    if (R.PROVA) return finto(percorso, corpo);
    const r = await fetch(percorso, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : undefined);
    const d = await r.json().catch(() => null);
    if (!r.ok) {
      const e = new Error(r.status === 429 ? "Hai raggiunto il limite delle richieste per ora: riprova tra qualche minuto." : (d && typeof d.detail === "string" ? d.detail : `errore ${r.status}`));
      e.stato = r.status; throw e;
    }
    return d;
  }

  // ================================================================== 1. terreno
  async function comuni() {
    const dl = $("elenco-comuni");
    try {
      const elenco = R.PROVA ? COMUNI_PROVA.map((c) => ({ istat: c[0], nome: c[1], provincia: c[2] })) : await (await fetch("/api/comuni")).json();
      const frag = document.createDocumentFragment();
      for (const c of elenco) {
        const t = `${c.nome} (${c.provincia || "–"})`;
        st.comuni.set(t.toLowerCase(), c.istat);
        const o = h("option"); o.value = t; frag.appendChild(o);
      }
      dl.appendChild(frag);
    } catch { /* senza elenco si scrive il nome, il codice ISTAT o il codice catastale */ }
  }
  const codiceComune = (t) => st.comuni.get(String(t || "").trim().toLowerCase()) || String(t || "").trim();
  function nuovaRiga(v = {}, feature = null) {
    const r = { el: h("div", "riga-particella"), feature: null };
    const campo = (cls, etichetta, valore, attr = {}) => {
      const l = h("label", cls); l.append(etichetta);
      const i = h("input"); i.type = "text"; i.value = valore || ""; Object.entries(attr).forEach(([k, x]) => i.setAttribute(k, x));
      i.addEventListener("input", () => { r.feature = null; r.el.classList.remove("trovata"); disegnaTerreno(); invalida(); });
      l.appendChild(i); r.el.appendChild(l); return i;
    };
    r.comune = campo("campo-comune", "Comune", v.comune, { list: "elenco-comuni", autocomplete: "off", placeholder: "nome, ISTAT o codice catastale" });
    r.sezione = campo("campo-breve", "Sezione", v.sezione, { maxlength: "2", inputmode: "text", placeholder: "–" });
    r.foglio = campo("campo-breve", "Foglio", v.foglio, { maxlength: "6", inputmode: "numeric" });
    r.particella = campo("campo-breve", "Particella", v.particella, { maxlength: "10", inputmode: "numeric" });
    const via = h("button", "bottone secondario piccolo togli-particella", "×"); via.type = "button";
    via.title = "Togli questa particella"; via.setAttribute("aria-label", "Togli questa particella");
    via.addEventListener("click", () => { st.righe = st.righe.filter((x) => x !== r); r.el.remove(); if (!st.righe.length) aggiungiRiga(); disegnaTerreno(); invalida(); aggiornaCollegamento(); });
    r.el.appendChild(via);
    r.esito = h("p", "aiuto esito-particella"); r.el.appendChild(r.esito);
    if (feature) metti(r, feature);
    return r;
  }
  function aggiungiRiga(v, feature) { const r = nuovaRiga(v, feature); st.righe.push(r); $("righe-particelle").appendChild(r.el); return r; }
  function metti(r, f) {
    const p = f.properties;
    r.feature = f;
    r.comune.value = p.comune ? `${p.comune} (${p.provincia || "–"})` : p.istat || p.belfiore;
    if (p.comune && p.istat) st.comuni.set(r.comune.value.toLowerCase(), p.istat);
    r.sezione.value = p.sezione || ""; r.foglio.value = p.foglio || ""; r.particella.value = p.particella || "";
    r.el.classList.add("trovata");
    r.esito.textContent = `${p.riferimento} – ${num(p.area_m2)} m² – ${p.origine === "parquet" ? "particelle sul server" : p.origine === "prova" ? "DATI DI PROVA" : "cartografia catastale AdE"}`;
  }
  const righeValide = () => st.righe.filter((r) => r.foglio.value.trim() && r.particella.value.trim() && r.comune.value.trim());
  async function trova(inquadra = true) {
    const valide = righeValide();
    if (!valide.length) { messaggio("messaggio-terreno", "Scrivi comune, foglio e particella di almeno un terreno, o sceglilo sulla mappa.", true); return false; }
    let errori = 0;
    $("trova-particelle").disabled = true;
    try {
      for (const r of valide) {
        if (r.feature) continue;
        r.esito.textContent = "Cerco la particella nella cartografia catastale…"; r.esito.classList.remove("errore");
        const q = new URLSearchParams({ comune: codiceComune(r.comune.value), sezione: r.sezione.value.trim(), foglio: r.foglio.value.trim(), particella: r.particella.value.trim() });
        try { metti(r, await api(`/api/fv-vincoli/particella?${q}`)); }
        catch (e) { errori++; r.esito.textContent = e.message; r.esito.classList.add("errore"); }
      }
    } finally { $("trova-particelle").disabled = false; }
    disegnaTerreno(inquadra);
    const n = st.righe.filter((r) => r.feature).length;
    messaggio("messaggio-terreno", errori ? `${errori} particelle non trovate: correggi i dati o scegli il terreno sulla mappa.` : `${n === 1 ? "Particella trovata" : `${n} particelle trovate`}: ${num(superficie())} m² in tutto.`, !!errori);
    aggiornaCollegamento();
    return !errori && n > 0;
  }
  const superficie = () => st.righe.filter((r) => r.feature).reduce((a, r) => a + (+r.feature.properties.area_m2 || 0), 0);
  $("aggiungi-particella").addEventListener("click", () => { const p = st.righe[st.righe.length - 1]; const r = aggiungiRiga({ comune: p ? p.comune.value : "" }); r.foglio.focus(); });
  $("trova-particelle").addEventListener("click", () => trova());
  $("svuota-particelle").addEventListener("click", () => { svuota(); aggiungiRiga(); invalida(); aggiornaCollegamento(); });
  function svuota() { st.righe.forEach((r) => r.el.remove()); st.righe = []; disegnaTerreno(); }
  function modo(m) {
    st.modo = m;
    $("modo-catasto").setAttribute("aria-pressed", String(m === "catasto")); $("modo-mappa").setAttribute("aria-pressed", String(m === "mappa"));
    $("aiuto-catasto").hidden = m !== "catasto"; $("aiuto-mappa").hidden = m !== "mappa";
    $("mappa-dettaglio").classList.toggle("modo-scegli", m === "mappa");
    if (m === "mappa" && st.strati && $("strato-particelle") && !$("strato-particelle").checked && !$("strato-particelle").disabled) { $("strato-particelle").checked = true; $("strato-particelle").dispatchEvent(new Event("change")); }
    messaggio("messaggio-terreno", m === "mappa" ? "Fai clic sul terreno; Maiuscolo + clic per aggiungere una particella." : "");
  }
  $("modo-catasto").addEventListener("click", () => modo("catasto"));
  $("modo-mappa").addEventListener("click", () => modo("mappa"));
  async function clicMappa(e) {
    if (st.modo !== "mappa" || (st.righello && st.righello.attivo && st.righello.attivo())) return;
    const aggiungi = !!(e.originalEvent && e.originalEvent.shiftKey);
    messaggio("messaggio-terreno", "Cerco la particella in quel punto…");
    try {
      const f = await api(`/api/fv-vincoli/particella/punto?lon=${e.lngLat.lng.toFixed(7)}&lat=${e.lngLat.lat.toFixed(7)}`);
      const gia = st.righe.find((r) => r.feature && r.feature.properties.riferimento === f.properties.riferimento);
      if (gia && aggiungi) { messaggio("messaggio-terreno", `La particella ${f.properties.riferimento} c'è già.`); return; }
      if (!aggiungi) svuota();
      const vuota_ = st.righe.find((r) => !r.feature && !r.foglio.value.trim());
      if (vuota_) metti(vuota_, f); else aggiungiRiga({}, f);
      disegnaTerreno(false); invalida(); aggiornaCollegamento();
      const n = st.righe.filter((r) => r.feature).length;
      messaggio("messaggio-terreno", `${f.properties.comune || ""} foglio ${f.properties.foglio} particella ${f.properties.particella}: ${num(f.properties.area_m2)} m²${n > 1 ? ` (${n} particelle, ${num(superficie())} m² in tutto)` : ""}.`);
    } catch (x) { messaggio("messaggio-terreno", x.message, true); }
  }

  // ================================================================== 2. impianto
  const potenzaKwp = () => { const v = Number($("potenza").value); return Number.isFinite(v) && v > 0 ? v * ($("unita").value === "mwp" ? 1000 : 1) : 0; };
  function aggiornaCer() {
    const sopra = potenzaKwp() >= LIMITE_CER_KWP, c = $("cer");
    if (sopra && c.checked) { c.checked = false; c.dispatchEvent(new Event("change")); }
    c.disabled = sopra;
    c.closest("label").classList.toggle("disattiva", sopra);
    $("nota-cer").textContent = sopra ? `Con ${kw(potenzaKwp())} la casella CER non vale: gli incentivi del GSE per le comunità energetiche riguardano impianti sotto 1 MWp. Le aree idonee si valutano comunque, come informazione.`
      : "La casella CER vale solo sotto 1 MWp (limite degli incentivi del GSE per le CER): spuntala per valutare in evidenza le aree idonee e l'area convenzionale del GSE del terreno.";
  }
  for (const id of ["potenza", "unita"]) { $(id).addEventListener("input", () => { aggiornaCer(); invalida(); }); $(id).addEventListener("change", () => { aggiornaCer(); invalida(); }); }
  for (const id of ["cer", "agrivoltaico", "raggio"]) $(id).addEventListener("change", invalida);
  function invalida() { if (st.esito) { $("scarica-relazione").disabled = true; messaggio("messaggio-relazione", "Hai cambiato i dati: premi di nuovo «Analizza» per la relazione."); } }

  // area convenzionale del GSE dal browser (solo con la CER): codice al server, poligono solo sulla mappa
  async function areaGse() {
    st.area = null; st.areaGeo = null;
    const gs = st.righe.filter((r) => r.feature).map((r) => r.feature.geometry);
    if (!$("cer").checked || !gs.length) return null;
    const c = centro(gs);
    try {
      st.area = await R.gse.areaNelPunto(c.lon, c.lat);
      if (st.area) st.areaGeo = await R.gse.aree([st.area.COD_AC]);
    } catch (e) { messaggio("messaggio-dettaglio", `Area convenzionale del GSE non letta: ${e.message}.`, true); }
    return st.area ? st.area.COD_AC : null;
  }
  function corpo() {
    return { particelle: st.righe.filter((r) => r.feature).map((r) => ({ comune: r.feature.properties.istat || codiceComune(r.comune.value),
      sezione: r.feature.properties.sezione || "", foglio: String(r.feature.properties.foglio), particella: String(r.feature.properties.particella) })),
    potenza_kwp: potenzaKwp(), cer: $("cer").checked && potenzaKwp() < LIMITE_CER_KWP, agrivoltaico: $("agrivoltaico").checked,
    raggio_cumulo_km: Math.min(50, Math.max(1, Number($("raggio").value) || 30)), area_gse: st.area ? st.area.COD_AC : null };
  }
  $("analizza").addEventListener("click", () => analizza());
  async function analizza() {
    if (!potenzaKwp()) { messaggio("messaggio-analisi", "Scrivi la potenza di riferimento.", true); return; }
    $("analizza").disabled = true; $("avanzamento-analisi").hidden = false; $("barra-analisi").style.width = "15%";
    try {
      if (st.righe.some((r) => !r.feature && r.foglio.value.trim())) { messaggio("messaggio-analisi", "Cerco le particelle…"); if (!(await trova(false))) throw new Error("prima correggi le particelle non trovate"); }
      if (!st.righe.some((r) => r.feature)) throw new Error("indica il terreno: dati catastali o «Scegli sulla mappa»");
      $("barra-analisi").style.width = "35%";
      if ($("cer").checked) { messaggio("messaggio-analisi", "Leggo l'area convenzionale del GSE…"); await areaGse(); } else { st.area = null; st.areaGeo = null; }
      $("barra-analisi").style.width = "55%";
      messaggio("messaggio-analisi", "Analisi dei vincoli…");
      st.corpo = corpo();
      st.esito = await api("/api/fv-vincoli/analisi", st.corpo);
      $("barra-analisi").style.width = "100%";
      messaggio("messaggio-analisi", `Analisi fatta: ${st.esito.giudizio}.`);
      $("scarica-relazione").disabled = false; messaggio("messaggio-relazione", "");
      esiti(); disegna(); inquadra();
    } catch (e) {
      messaggio("messaggio-analisi", `Analisi non riuscita: ${e.message}`, true);
    } finally { $("analizza").disabled = false; $("avanzamento-analisi").hidden = true; aggiornaCollegamento(); }
  }

  // ================================================================== 3. esiti
  function pallino(sem) { const i = h("i", "semaforo"); i.style.background = SEMAFORI[sem] || SEMAFORI.grigio; i.setAttribute("aria-hidden", "true"); return i; }
  function chiaveValore(righe) {
    const dl = h("dl", "scheda-rete scheda-vincoli");
    for (const [k, v] of righe) { dl.append(h("dt", null, k)); const dd = h("dd"); if (v instanceof Node) dd.appendChild(v); else dd.textContent = v; dl.append(dd); }
    return dl;
  }
  function esiti() {
    const d = st.esito, box = $("esiti"); box.innerHTML = "";
    if (!d) { box.appendChild(h("p", "aiuto", "Indica il terreno e premi «Analizza».")); return; }
    // giudizio
    const g = h("div", `giudizio giudizio-${GIUDIZI[d.giudizio] || "giallo"}`); g.setAttribute("role", "status");
    g.append(h("p", "giudizio-titolo", `Giudizio sintetico: ${d.giudizio}`));
    const ul = h("ul"); (d.motivi || []).forEach((m) => ul.appendChild(h("li", null, m[0].toUpperCase() + m.slice(1)))); g.appendChild(ul);
    box.appendChild(g);
    // superficie e potenza
    box.appendChild(h("h3", null, "Superficie e potenza"));
    box.appendChild(chiaveValore([
      ["Terreno", `${(d.particelle || []).map((p) => `${p.comune}${p.sezione ? ` sez. ${p.sezione}` : ""} fg. ${p.foglio} part. ${p.particella}`).join("; ") || "particelle della mappa"}`],
      ["Superficie del terreno", m2(d.superficie_m2)],
      ["Superficie utilizzabile", `${m2(d.utilizzabile_m2)}, ${num(100 * d.utilizzabile_m2 / (d.superficie_m2 || 1))} %`],
      ["Potenza installabile", `${kw(d.potenza_installabile_kwp)} (${num(d.ha_mwp, 1)} ha/MWp, ${d.agrivoltaico ? "agrivoltaico" : "a terra"})`],
      ["Potenza di riferimento", `${kw(d.potenza_kwp)}: ${d.basta ? "la superficie basta" : `la superficie non basta (ne servono ${m2(d.superficie_necessaria_m2)})`}`],
      ["Producibilità", d.sole && d.sole.kwh_kwp ? `${num(d.sole.kwh_kwp)} kWh/kWp all'anno, ${num(d.sole.energia_mwh_riferimento)} MWh con la potenza di riferimento (${d.sole.metodo || ""})` : "–"]]));
    // aree idonee (in evidenza con la CER)
    const i = d.idoneita || {};
    const id = h("div", d.cer ? "riquadro-idonee in-evidenza" : "riquadro-idonee");
    id.appendChild(h("h3", null, d.cer ? "Aree idonee e area del GSE (CER)" : "Aree idonee"));
    const righeI = [["Classe", CLASSI[i.classe] || i.classe || "–"], ["Regime", { cer: "CER (sotto 1 MWp)", aree_idonee: "aree idonee", ordinario: "ordinario" }[i.regime] || i.regime || "–"], ["Procedura indicativa", i.procedura || "–"]];
    if (d.cer) righeI.push(["Area convenzionale GSE", d.area_gse ? `${d.area_gse} (${d.nota_area_gse || "verifica ufficiale: GSE"})` : "non letta dal servizio del GSE"]);
    id.appendChild(chiaveValore(righeI));
    if ((i.criteri || []).length) id.appendChild(R.tabella(["Criterio", "Testo", "Soddisfatto", "Misura"], i.criteri.map((x) => [x.codice || "", x.testo || "", x.soddisfatto === true ? "sì" : x.soddisfatto === false ? "no" : "–", x.misura || ""]), { titolo: "Criteri delle aree idonee" }));
    if (i.nota) id.appendChild(h("p", "aiuto", i.nota));
    box.appendChild(id);
    // vincoli per gruppo
    box.appendChild(h("h3", null, "Vincoli per gruppo"));
    for (const gr of d.gruppi || []) {
      const det = h("details", "gruppo-vincoli"); det.open = gr.semaforo === "rosso" || gr.semaforo === "giallo";
      const s = h("summary"); s.append(pallino(gr.semaforo), ` ${gr.nome} `, h("span", "aiuto-breve", `– ${NOMI_SEMAFORI[gr.semaforo]} (${gr.n} ${gr.n === 1 ? "strato" : "strati"})`));
      det.appendChild(s);
      const es = d.esiti.filter((e) => e.gruppo === gr.gruppo);
      det.appendChild(R.tabella(["Strato", "Esito", "Quota", "Distanza", "Norma"], es.map((e) => [
        e.nome || e.strato, `${ESITI[e.esito] || e.esito} (${EFFETTI[e.effetto] || e.effetto})${e.nota ? ` – ${e.nota}` : ""}`,
        e.esito === "non_disponibile" ? "–" : `${num(100 * (e.quota || 0), 1)} %`, dist(e.distanza_m), e.norma || ""]), { titolo: gr.nome, num: [2, 3] }));
      det.appendChild(h("p", "aiuto", es.map((e) => `${e.nome}: ${e.fonte || ""}${e.licenza ? ` (${e.licenza})` : ""}${e.anno ? `, ${e.anno}` : ""}`).join(" · ")));
      box.appendChild(det);
    }
    if (!(d.gruppi || []).length) box.appendChild(h("p", "aiuto", "Nessuno strato di vincoli è ancora nel registro di questo server."));
    // cumulo
    const cu = d.cumulo || {};
    box.appendChild(h("h3", null, `Impianti FV esistenti entro ${num(cu.raggio_km || +$("raggio").value)} km`));
    if ((cu.fasce || []).length) {
      box.appendChild(R.tabella(["Entro", "Impianti", "Superficie", "Potenza stimata"], cu.fasce.map((f) => [`${num(f.km)} km`, num(f.n), `${num((f.area_m2 || 0) / 10000, 1)} ha`, kw(f.potenza_kwp || 0)]), { titolo: "Cumulo per fascia", num: [1, 2, 3] }));
      if ((cu.impianti || []).length) box.appendChild(R.tabella(["Impianto", "Distanza", "Superficie", "Potenza stimata"], cu.impianti.slice(0, 10).map((x) => [x.nome || "–", dist(x.distanza_m), `${num((x.area_m2 || 0) / 10000, 2)} ha`, kw(x.potenza_kwp || 0)]), { titolo: "Impianti più vicini", num: [1, 2, 3] }));
    } else box.appendChild(h("p", "aiuto", cu.nota || "Censimento degli impianti non ancora disponibile."));
    // rete
    const re = d.rete || {};
    box.appendChild(h("h3", null, "Rete elettrica"));
    if ((re.cabine || []).length) box.appendChild(R.tabella(["Cabina primaria", "Area GSE (codice)", "Distanza", "Saturazione"], re.cabine.map((x) => [x.nome || x.codice_cp || "–", x.area_gse || "–", dist(x.distanza_m), x.livello ? R.NOMI[x.livello] || x.livello : "senza dato"]), { titolo: "Cabine primarie più vicine", num: [2] }));
    else box.appendChild(h("p", "aiuto", re.nota || "Dati della rete non disponibili."));
    // fonti e avvertenza
    const fonti = h("details", "fonti-vincoli"); fonti.appendChild(h("summary", null, "Fonti e licenze"));
    const fl = h("ul"); (d.fonti || []).forEach((f) => { const li = h("li"); if (f.url) { const a = h("a", null, f.testo); a.href = f.url; li.appendChild(a); } else li.textContent = f.testo; fl.appendChild(li); });
    fonti.appendChild(fl); box.appendChild(fonti);
    box.appendChild(h("p", "aiuto avvertenza-vincoli", d.avvertenza || ""));
  }
  $("scarica-relazione").addEventListener("click", async () => {
    if (!st.esito || !st.corpo) return;
    const b = $("scarica-relazione"); b.disabled = true;
    messaggio("messaggio-relazione", "Preparo la relazione in PDF…");
    try {
      let blob, nome = "vincoli_fv.pdf";
      if (R.PROVA) blob = pdfProva();
      else {
        const r = await fetch("/api/fv-vincoli/relazione?formato=pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(st.corpo) });
        if (!r.ok) { const d = await r.json().catch(() => null); throw new Error(r.status === 429 ? "hai raggiunto il limite delle richieste per ora" : (d && typeof d.detail === "string" ? d.detail : `errore ${r.status}`)); }
        blob = await r.blob();
        const RP = window.EUGENIO_REPORT; nome = (RP && RP.nomeDaIntestazione(r.headers.get("Content-Disposition"))) || nome;
      }
      R.scaricaBlob(blob, nome);
      messaggio("messaggio-relazione", `Download avviato: ${nome}.`);
    } catch (e) { messaggio("messaggio-relazione", `Relazione non preparata: ${e.message}.`, true); }
    finally { b.disabled = false; }
  });

  // ================================================================== mappa
  function fcTerreno() { return { type: "FeatureCollection", features: st.righe.filter((r) => r.feature).map((r) => r.feature) }; }
  function cerchio(lon, lat, km, n = 96) {
    const kx = 111.32 * Math.cos(lat * Math.PI / 180), ky = 110.574, c = [];
    for (let i = 0; i <= n; i++) { const a = 2 * Math.PI * i / n; c.push([lon + km * Math.cos(a) / kx, lat + km * Math.sin(a) / ky]); }
    return { type: "Feature", geometry: { type: "LineString", coordinates: c }, properties: { km } };
  }
  function disegnaTerreno(inquadraTerreno = false) {
    const m = st.det; if (!m || !m.getSource("fv-terreno")) return;
    m.getSource("fv-terreno").setData(fcTerreno());
    if (inquadraTerreno) inquadra(true);
  }
  function disegna() {
    const m = st.det; if (!m || !m.getSource("fv-terreno")) return;
    const d = st.esito;
    disegnaTerreno();
    m.getSource("fv-utile").setData(d && d.utilizzabile ? { type: "Feature", geometry: d.utilizzabile, properties: {} } : vuota());
    const imp = d && d.cumulo ? (d.cumulo.impianti || []).filter((x) => Number.isFinite(+x.lon) && Number.isFinite(+x.lat)) : [];
    m.getSource("fv-impianti").setData({ type: "FeatureCollection", features: imp.map((x, i) => ({ type: "Feature", geometry: { type: "Point", coordinates: [+x.lon, +x.lat] }, properties: { i } })) });
    m.getSource("fv-raggio").setData(d && d.centroide ? { type: "FeatureCollection", features: [cerchio(d.centroide[0], d.centroide[1], (d.cumulo && d.cumulo.raggio_km) || +$("raggio").value)] } : vuota());
    m.getSource("fv-area-gse").setData(st.areaGeo || vuota());
    const a = $("attribuzione-gse"); a.hidden = !st.areaGeo;
    a.textContent = st.areaGeo ? `${R.ATTR.gse} (${R.GSE.SCHEDA}); area semplificata, letta dal tuo browser. Non entra nelle immagini scaricate né nella relazione (solo il codice).` : "";
    vediLivelli(); legenda(); chiudiAttribuzione();
  }
  // attribuzione compatta chiusa (le fonti complete sono sotto la mappa), come in «CER – Sviluppo impianti FV»
  function chiudiAttribuzione() {
    const m = st.det; if (!m) return;
    const t = () => m.getContainer().querySelectorAll(".maplibregl-compact-show").forEach((x) => x.classList.remove("maplibregl-compact-show"));
    t(); m.once("idle", t);
  }
  function inquadra(soloTerreno = false) {
    const m = st.det, fs = fcTerreno().features; if (!m || !fs.length) return;
    const c = centro(fs.map((f) => f.geometry)), [o, s, e, n] = c.bbox;
    const dx = Math.max((e - o) * (soloTerreno ? 0.6 : 0.9), 0.002), dy = Math.max((n - s) * (soloTerreno ? 0.6 : 0.9), 0.0015);
    m.fitBounds([[o - dx, s - dy], [e + dx, n + dy]], { padding: 30, maxZoom: 17, duration: 600 });
  }
  function vediLivelli() {
    const m = st.det; if (!m || !m.getLayer("fv-utile")) return;
    const vedi = (id, si) => m.getLayer(id) && m.setLayoutProperty(id, "visibility", si ? "visible" : "none");
    vedi("fv-utile", $("strato-utilizzabile").checked);
    vedi("fv-impianti", $("strato-impianti").checked);
    vedi("fv-raggio", $("strato-raggio").checked);
  }
  for (const id of ["strato-utilizzabile", "strato-impianti", "strato-raggio"]) $(id).addEventListener("change", () => { vediLivelli(); legenda(); });
  function legenda() {
    const L = $("legenda-vincoli"); L.innerHTML = "";
    const voce = (col, t, tipo = "area") => { const s = h("span"), i = h("i", "campione-rete"); i.setAttribute("aria-hidden", "true");
      if (tipo === "punto") { i.style.background = col; i.style.borderRadius = "50%"; } else if (tipo === "linea") { i.style.background = "transparent"; i.style.border = `2px dashed ${col}`; }
      else { i.style.background = `${col}55`; i.style.border = `2px solid ${col}`; }
      s.append(i, t); L.appendChild(s); };
    voce(COLORE_TERRENO, "terreno");
    if (st.esito && $("strato-utilizzabile").checked) voce(COLORE_UTILE, "superficie utilizzabile");
    if (st.esito && $("strato-impianti").checked && st.det && st.det.getSource("fv-impianti")) voce(COLORE_IMPIANTI, "impianti FV esistenti", "punto");
    if (st.esito && $("strato-raggio").checked) voce(COLORE_RAGGIO, `raggio del cumulo (${num((st.esito.cumulo && st.esito.cumulo.raggio_km) || +$("raggio").value)} km)`, "linea");
    if (st.areaGeo) voce(colore("--primario"), "area convenzionale del GSE (dal vivo)");
    for (const sid of st.vincoliAccesi) { const s = (st.info && st.info.strati || []).find((x) => x.id === sid); const v = st.vincoli.get(sid);
      if (s) voce(s.colore, `${s.nome}${v && v.troppi ? ": troppi elementi, avvicinati" : st.det && st.det.getZoom() < ZOOM_VINCOLI ? `: dallo zoom ${ZOOM_VINCOLI}` : ""}`); }
  }
  // strati «mostrabili» dei vincoli (licenza che permette di mostrarli): caselle e GeoJSON della zona sullo schermo
  function caselleVincoli() {
    const box = $("caselle-vincoli"); box.innerHTML = "";
    const mostrabili = (st.info && st.info.strati || []).filter((s) => s.mostrabile && s.pronto);
    mostrabili.forEach((s, i) => {
      s.colore = COLORI_VINCOLI[i % COLORI_VINCOLI.length];
      const l = h("label", "casella-strato"), c = h("input"); c.type = "checkbox"; c.id = `vincolo-${s.id}`; c.dataset.strato = s.id;
      const seg = h("i", "segno-vincolo"); seg.style.background = s.colore; seg.setAttribute("aria-hidden", "true");
      l.append(c, " ", seg, ` ${s.nome}`); box.appendChild(l);
      c.addEventListener("change", () => { if (c.checked) st.vincoliAccesi.add(s.id); else st.vincoliAccesi.delete(s.id); stratiVincoli(true); });
      const m = st.det;
      m.addSource(`fv-v-${s.id}`, { type: "geojson", data: vuota(), attribution: s.attribuzione || `${s.fonte || ""} (${s.licenza})` });
      m.addLayer({ id: `fv-v-${s.id}-fondo`, type: "fill", source: `fv-v-${s.id}`, paint: { "fill-color": s.colore, "fill-opacity": 0.2 } }, "fv-terreno-fondo");
      m.addLayer({ id: `fv-v-${s.id}-linea`, type: "line", source: `fv-v-${s.id}`, paint: { "line-color": s.colore, "line-width": 1.4 } }, "fv-terreno-fondo");
    });
    if (!mostrabili.length && st.info && st.info.disponibile) box.appendChild(h("span", "aiuto-breve", "Nessuno strato dei vincoli da mostrare su questo server."));
  }
  let attesaVincoli = 0;
  function stratiVincoli(subito = false) {
    clearTimeout(attesaVincoli);
    attesaVincoli = setTimeout(async () => {
      const m = st.det; if (!m) return;
      const b = m.getBounds(), bb = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
      const lontano = m.getZoom() < ZOOM_VINCOLI || (bb[2] - bb[0]) * (bb[3] - bb[1]) > 0.25;
      for (const s of (st.info && st.info.strati || []).filter((x) => x.mostrabile && x.pronto)) {
        const src = m.getSource(`fv-v-${s.id}`); if (!src) continue;
        const acceso = st.vincoliAccesi.has(s.id);
        for (const k of ["fondo", "linea"]) m.setLayoutProperty(`fv-v-${s.id}-${k}`, "visibility", acceso ? "visible" : "none");
        if (!acceso || lontano) { src.setData(vuota()); st.vincoli.delete(s.id); continue; }
        const k = bb.map((x) => x.toFixed(3)).join(",");
        if ((st.vincoli.get(s.id) || {}).chiave === k) continue;
        try { const d = await api(`/api/fv-vincoli/strati?id=${encodeURIComponent(s.id)}&bbox=${k}`); st.vincoli.set(s.id, { chiave: k, troppi: !!d.troppi }); src.setData(d.features ? d : vuota()); }
        catch (e) { messaggio("messaggio-dettaglio", `Strato «${s.nome}» non letto: ${e.message}`, true); }
      }
      legenda();
    }, subito ? 0 : 400);
  }
  function stratiFv(m, prima) {
    m.addSource("fv-area-gse", { type: "geojson", data: vuota(), attribution: R.ATTR.gse });
    m.addLayer({ id: "fv-area-gse-fondo", type: "fill", source: "fv-area-gse", paint: { "fill-color": colore("--primario"), "fill-opacity": 0.06 } }, prima);
    m.addLayer({ id: "fv-area-gse-linea", type: "line", source: "fv-area-gse", paint: { "line-color": colore("--primario"), "line-width": 2.4 } }, prima);
    m.addSource("fv-raggio", { type: "geojson", data: vuota() });
    m.addLayer({ id: "fv-raggio", type: "line", source: "fv-raggio", paint: { "line-color": COLORE_RAGGIO, "line-width": 2, "line-dasharray": [3, 2] } }, prima);
    m.addSource("fv-utile", { type: "geojson", data: vuota() });
    m.addLayer({ id: "fv-utile", type: "fill", source: "fv-utile", paint: { "fill-color": COLORE_UTILE, "fill-opacity": 0.35 } }, prima);
    m.addSource("fv-terreno", { type: "geojson", data: vuota(), attribution: "Particelle: Agenzia delle Entrate (CC BY 4.0)" });
    m.addLayer({ id: "fv-terreno-fondo", type: "fill", source: "fv-terreno", paint: { "fill-color": COLORE_TERRENO, "fill-opacity": 0.12 } }, prima);
    m.addLayer({ id: "fv-terreno-alone", type: "line", source: "fv-terreno", paint: { "line-color": "#1a1a1a", "line-width": 5 } }, prima);
    m.addLayer({ id: "fv-terreno-linea", type: "line", source: "fv-terreno", paint: { "line-color": COLORE_TERRENO, "line-width": 2.6 } }, prima);
    m.addSource("fv-impianti", { type: "geojson", data: vuota() });
    m.addLayer({ id: "fv-impianti", type: "circle", source: "fv-impianti", paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 4, 14, 8],
      "circle-color": COLORE_IMPIANTI, "circle-stroke-color": "#1a1a1a", "circle-stroke-width": 1.5 } }, prima);
    R.suggerimento(m, () => ["fv-impianti", "fv-terreno-fondo", ...[...st.vincoliAccesi].map((s) => `fv-v-${s}-fondo`)], (f) => {
      const p = f.properties || {};
      if (f.layer.id === "fv-impianti") { const x = ((st.esito && st.esito.cumulo && st.esito.cumulo.impianti) || [])[p.i] || {};
        return { titolo: x.nome || "Impianto FV", righe: [`A ${dist(x.distanza_m)} dal terreno`, `Superficie ${num((x.area_m2 || 0) / 10000, 2)} ha, potenza stimata ${kw(x.potenza_kwp || 0)}`, x.fonte || ""].filter(Boolean), cursore: false }; }
      if (f.layer.id === "fv-terreno-fondo") return { titolo: `Particella ${p.riferimento || ""}`, righe: [`${p.comune || ""} foglio ${p.foglio || "–"} particella ${p.particella || "–"}`, `${num(p.area_m2)} m²`], cursore: false };
      const sid = f.layer.id.replace(/^fv-v-/, "").replace(/-fondo$/, ""), s = (st.info && st.info.strati || []).find((x) => x.id === sid) || {};
      return { titolo: s.nome || sid, righe: [p.nome, p.tipo, s.attribuzione || s.licenza].filter(Boolean), cursore: false };
    });
    document.addEventListener("eugenio:aspetto", () => {
      m.setPaintProperty("fv-area-gse-fondo", "fill-color", colore("--primario"));
      m.setPaintProperty("fv-area-gse-linea", "line-color", colore("--primario"));
    });
  }
  function primoSopra(m) { const l = m.getStyle().layers.find((x) => !["sfondo", "contesto", "ortofoto"].includes(x.id)); return l ? l.id : undefined; }
  async function mappa() {
    const m = new ml.Map({ container: "mappa-dettaglio", bounds: [[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], fitBoundsOptions: { padding: 10 },
      // boxZoom spento: Maiuscolo + clic aggiunge una particella (con boxZoom MapLibre lo prende per lo zoom a riquadro)
      maxZoom: 21, minZoom: 4, attributionControl: false, boxZoom: false, canvasContextAttributes: { preserveDrawingBuffer: true },
      style: { version: 8, sources: {}, layers: [{ id: "sfondo", type: "background", paint: { "background-color": colore("--carta") } }] } });
    st.det = m;
    if (window.EUGENIO_LIMITI) window.EUGENIO_LIMITI.collega(m);
    m.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new ml.ScaleControl({ unit: "metric" }), "bottom-left");
    m.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
    await new Promise((ok) => m.on("load", ok));
    m.resize();
    const cam = m.cameraForBounds([[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], { padding: 10 });
    if (cam) m.jumpTo({ ...cam, zoom: Math.max(5, cam.zoom) });
    document.addEventListener("eugenio:ridimensiona", () => m.resize());
    document.addEventListener("eugenio:aspetto", () => m.setPaintProperty("sfondo", "background-color", colore("--carta")));
    if (window.pmtiles) { const proto = new window.pmtiles.Protocol(); ml.addProtocol("pmtiles", proto.tile); }
    if (window.EUGENIO_RIGHELLO) st.righello = window.EUGENIO_RIGHELLO.aggiungi(m, { dove: $("posto-righello") });
    if (window.EUGENIO_SPOSTA && $("sposta-ortofoto")) st.sposta = window.EUGENIO_SPOSTA.crea($("sposta-ortofoto"), { pagina: "fv-vincoli", suCambio: spostaTessere });
    try { await C.aggiungi(m, { clic: false }); } catch { /* confini non disponibili */ }
    stratiFv(m);
    try { st.info = await api("/api/fv-vincoli/info"); } catch { st.info = null; }
    if (st.info && st.info.disponibile) caselleVincoli();
    else messaggio("messaggio-dettaglio", "La valutazione dei vincoli non è ancora attiva su questo server.", true);
    if (window.EUGENIO_STRATI) {
      try { st.strati = await window.EUGENIO_STRATI.aggiungi(m, { caselle: $("caselle-strati"), legenda: $("legenda-strati"), sotto: () => primoSopra(m) }); } catch { /* strati non disponibili */ }
    }
    $("caselle-strati").addEventListener("change", aggiornaSposta);
    await ortofoto(m);
    if (window.EUGENIO_ESPORTA) window.EUGENIO_ESPORTA.pulsanti($("scarica-dettaglio"), m, () => opzioniImmagine(m), $("messaggio-dettaglio"));
    m.on("click", clicMappa);
    m.on("moveend", () => stratiVincoli());
    disegna();
  }
  // ---- ortofoto (come in «CER – Sviluppo impianti FV»)
  const tessere = (f, spostata) => location.origin + (spostata && st.sposta ? st.sposta.url(f.tessere) : f.tessere);
  function sorgente(f, spostata = false) {
    return f.pmtiles ? { type: "raster", url: `pmtiles://${location.origin}${f.pmtiles}`, tileSize: 256, attribution: f.citazione }
      : { type: "raster", tiles: [tessere(f, spostata)], tileSize: 256, minzoom: f.zoom[0], maxzoom: f.zoom[1], bounds: f.riquadro, attribution: f.citazione };
  }
  async function ortofoto(m) {
    try {
      const r = await fetch("/api/ortofoto/fonti");
      if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) throw new Error(String(r.status));
      st.fonti = (await r.json()).fonti || [];
    } catch { $("attribuzione-ortofoto").textContent = "Il servizio delle ortofoto non risponde: restano i confini, le particelle e il terreno."; return; }
    st.contesto = st.fonti.find((f) => f.id === CONTESTO) || null;
    if (st.contesto) { m.addSource("contesto", sorgente(st.contesto)); m.addLayer({ id: "contesto", type: "raster", source: "contesto", paint: { "raster-opacity": 0.95 } }, primoSopra(m)); }
    $("fonte-dettaglio").addEventListener("change", (e) => { st.manuale = true; scegliFonte(e.target.value); });
    if (window.EUGENIO_ORTOFOTO_ANNI) window.EUGENIO_ORTOFOTO_ANNI.segui(m, "ortofoto", () => { const f = st.fonte; if (f && f.anni && citOrto(f) !== st.citazioneOrto) attribuzioneOrto(); });
    await elencoFonti();
    m.on("moveend", elencoFonti);
  }
  let giroFonti = 0;
  async function elencoFonti() {
    const m = st.det, mio = ++giroFonti, c = m.getCenter();
    let qui;
    try { qui = C.fontiNelPunto ? await C.fontiNelPunto(st.fonti, c.lng, c.lat) : st.fonti; } catch { qui = st.fonti; }
    if (mio !== giroFonti) return;
    const sel = $("fonte-dettaglio"); sel.innerHTML = "";
    qui.forEach((f) => { const o = h("option", null, `${f.nome}${f.copia ? "" : " (solo consultazione)"}`); o.value = f.id; sel.appendChild(o); });
    const n = h("option", null, "nessuna ortofoto"); n.value = ""; sel.appendChild(n);
    if (st.manuale && st.fonte && !qui.some((f) => f.id === st.fonte.id)) st.manuale = false;
    const migliore = qui.find((f) => f.id !== CONTESTO) || qui[0] || null;
    if (!st.manuale && (migliore ? migliore.id : "") !== (st.fonte ? st.fonte.id : "")) scegliFonte(migliore ? migliore.id : "");
    sel.value = st.fonte ? st.fonte.id : "";
  }
  function scegliFonte(id) {
    const m = st.det, f = st.fonti.find((x) => x.id === id) || null;
    if (m.getLayer("ortofoto")) m.removeLayer("ortofoto");
    if (m.getSource("ortofoto")) m.removeSource("ortofoto");
    st.fonte = f;
    if (f && f.id !== CONTESTO) { m.addSource("ortofoto", sorgente(f, true)); m.addLayer({ id: "ortofoto", type: "raster", source: "ortofoto" }, primoSopra(m)); }
    aggiornaSposta(); attribuzioneOrto();
  }
  function citOrto(f) { return window.EUGENIO_ORTOFOTO_ANNI && st.det ? window.EUGENIO_ORTOFOTO_ANNI.citazione(f, st.det) : f.citazione; }
  function attribuzioneOrto() {
    const f = st.fonte, a = $("attribuzione-ortofoto"); a.innerHTML = "";
    if (!f) a.textContent = st.contesto ? `Nessuna ortofoto: sotto si vede il contesto ${st.contesto.citazione} (${st.contesto.licenza}).` : "Nessuna ortofoto.";
    else { a.append("Ortofoto: ", citOrto(f), " – licenza "); const l = h("a", null, f.licenza); l.href = f.scheda; a.appendChild(l); a.append(f.copia ? "." : ". Solo consultazione dal vivo: non entra nelle immagini scaricate."); }
    st.citazioneOrto = f ? citOrto(f) : "";
  }
  function vettoriAccesi() { const s = st.strati && st.strati.stato; return !!(s && (s.particelle || s.edifici)); }
  function aggiornaSposta() { if (st.sposta) st.sposta.fonte(st.fonte, { vettori: vettoriAccesi() }); }
  function spostaTessere() { const src = st.det && st.det.getSource("ortofoto"), f = st.fonte; if (src && f && !f.pmtiles && src.setTiles) src.setTiles([tessere(f, true)]); }
  function opzioniImmagine(m) {
    const righe = [], f = st.fonte;
    if (f && !f.copia) return `«${f.nome}» è solo in consultazione dal vivo: per scaricare l'immagine scegli un'altra ortofoto.`;
    if (f) righe.push(`Ortofoto: ${citOrto(f)} – licenza ${f.licenza} (${f.scheda}).`);
    else if (st.contesto) righe.push(`Contesto: ${st.contesto.citazione} – licenza ${st.contesto.licenza} (${st.contesto.scheda}).`);
    if (st.strati) righe.push(...st.strati.righe());
    righe.push("Terreno (bordo giallo): particelle dell'Agenzia delle Entrate (CC BY 4.0); superficie utilizzabile in verde: elaborazione EuGEnio.");
    for (const sid of st.vincoliAccesi) { const s = (st.info.strati || []).find((x) => x.id === sid); if (s) righe.push(`${s.nome}: ${s.attribuzione || s.fonte || ""} (${s.licenza}).`); }
    if (st.esito && $("strato-impianti").checked) righe.push("Impianti FV esistenti (punti arancioni): vedi le fonti della relazione.");
    righe.push(`${R.ATTR.confini}. Mappa: MapLibre GL JS (BSD-3).`);
    if (st.areaGeo) righe.push("L'area convenzionale del GSE non entra nell'immagine (licenza CC BY-NC-SA).");
    if (R.PROVA) righe.unshift("ATTENZIONE: DATI SINTETICI DI PROVA (?prova=1), non reali.");
    const accese = ["fv-area-gse-fondo", "fv-area-gse-linea"].filter((id) => m.getLayer(id) && m.getLayoutProperty(id, "visibility") !== "none");
    accese.forEach((id) => m.setLayoutProperty(id, "visibility", "none"));
    const c = m.getCenter();
    return { titolo: `Valutazione vincoli per fotovoltaico a terra – ${c.lat.toFixed(5)} N, ${c.lng.toFixed(5)} E`, righe, nome: `vincoli_fv_${new Date().toISOString().slice(0, 10)}`,
      dopo: () => accese.forEach((id) => { if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", "visible"); }) };
  }

  // ================================================================== collegamento a questa simulazione
  // p = comune*sezione*foglio*particella, più particelle separate da «_» (comune: codice ISTAT se noto); calcolato=1 rifà l'analisi
  function aggiornaCollegamento() { if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi: ["p", "calcolato"], principali: ["p"], regione: false,
    pronto: () => st.pronto,
    leggi: () => {
      if (!st.pronto) return null;
      const p = righeValide().map((r) => [r.feature ? r.feature.properties.istat || codiceComune(r.comune.value) : codiceComune(r.comune.value), r.sezione.value.trim(), r.foglio.value.trim(), r.particella.value.trim()]
        .map((x) => String(x).replace(/[*_]/g, " ")).join("*")).join("_");
      return { p: p || null, calcolato: st.esito && $("scarica-relazione").disabled === false ? "1" : null };
    },
    applica: async (q) => {
      const p = q.get("p");
      if (!p) return;
      svuota();
      for (const x of p.split("_")) { const [comune, sezione, foglio, particella] = x.split("*"); if (foglio && particella) aggiungiRiga({ comune, sezione, foglio, particella }); }
      if (!st.righe.length) aggiungiRiga();
      aggiornaCer();
      if (q.get("calcolato") === "1") await analizza(); else await trova();
    },
  });

  // ================================================================== avvio
  aggiungiRiga();
  aggiornaCer();
  comuni();
  mappa().catch((e) => messaggio("messaggio-dettaglio", `Mappa non disponibile: ${e.message}`, true)).finally(() => { st.pronto = true; });
  window.EUGENIO_FV_VINCOLI = { st, analizza, trova, corpo, potenzaKwp };
})();
