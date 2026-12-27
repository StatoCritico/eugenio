"use strict";
// Rinnovabili › «Opportunità idroelettriche» (idro.html, fase 19, 18/12/2026; contratto in fase19-idroelettrico/CONTRATTO.md).
// Struttura e mappa come «Valutazione vincoli per fotovoltaico a terra» (fv_vincoli.js) e «CER – Sviluppo impianti FV».
//
//  1. area dello scouting (decisione di Paolo del 18/12/2026: al massimo un comune): un comune scelto per nome (confine
//     ISTAT generalizzato dai file di mappa del sito, confini_gl.js), l'area convenzionale di una cabina primaria (clic
//     sulla mappa o codice COD_AC: il poligono lo legge il browser dal servizio del GSE con rete.js, va al server solo nel
//     corpo della richiesta per il calcolo, non torna indietro e non entra nel collegamento, nelle immagini né nei file:
//     lì c'è solo il codice), un tratto di fiume (linea disegnata, allargata di «fascia» metri) o un poligono disegnato, fino
//     all'area massima del server (300 km²);
//  2. parametri: lettura «prudente» (predefinita) o «norma», parametri tecnici con i predefiniti del server (H_min 5 m,
//     P_min 50 kW, η 0,80, 120 giorni, minimo tecnico 15 %, L_max 2 km) e il riquadro facoltativo «Valori economici
//     (tuoi)» (costo €/kW; ricavo €/MWh, predefinito dalla tariffa FER X della classe di potenza solo dove c'è un valore
//     verificabile, altrimenti «inserisci il tuo valore»; mai prezzi GME);
//  3. «Analizza» → POST /api/idro/scouting (al più 10 scouting all'ora; rivedere, approfondire o scaricare la relazione della
//     stessa analisi non conta di nuovo); esiti: riassunto, indice di sfruttamento con la copertura dichiarata, tabella delle
//     alternative ordinabile e filtrabile per tipo A–F e per classe, scheda dell'alternativa con i controlli H1–H11,
//     «Approfondisci» (POST /api/idro/approfondisci: profilo longitudinale, curva di durata, mese per mese con DE e
//     producibilità, turbina, iter, registro dei rischi), avvisi e licenze; relazione PDF e Word (POST /api/idro/relazione,
//     rifatta sul server) e CSV delle alternative.
// Mappa: ortofoto, particelle e edifici (strati_gl.js), righello, livelli accendibili: area, rete dei fiumi, impianti
// esistenti (CC BY e, a parte, OpenStreetMap ODbL), tratti sottesi (GET /api/idro/strati), alternative colorate per classe
// e con lo spessore per potenza, cabina primaria dell'alternativa scelta. AMBER solo elaborazioni: nessun punto AMBER.
// Collegamento a questa simulazione: tipo di area, comune, codice COD_AC, linea o poligono disegnati, parametri, alternativa;
// mai file, segreti o poligoni del GSE.
// Con ?prova=1 niente server: risposte SINTETICHE generate qui, dichiarate in pagina.
(function () {
  const $ = (id) => document.getElementById(id);
  const R = window.EUGENIO_RETE, C = window.EUGENIO_CONFINI, G = window.EUGENIO_GRAFICI, T = window.EUGENIO_TABELLA_ORDINABILE;
  if (!$("mappa-idro") || !window.maplibregl || !R || !C) return;
  const ml = window.maplibregl;
  const CONTESTO = "s2cloudless2016", ZOOM_STRATI = 11;
  const COLORE_AREA = "#ffd400", COLORE_DISEGNO = "#ff6f00", COLORE_RETE = "#1e88e5", COLORE_SOTTESI = "#c62828", COLORE_CABINA = "#6a1b9a";
  const COLORI_CLASSI = { "idonea speditiva": "#2e7d32", "da verificare": "#ef8f00", "non idonea": "#c62828" };
  const COLORI_IMPIANTI = { impianti: "#00897b", impianti_osm: "#8e24aa", canali_osm: "#0097a7" };
  const TIPI = { A: "salto esistente", B: "derivazione", C: "canale", D: "acquedotto", E: "rifacimento", F: "mulino" };
  const ESITI = { ok: "ok", segnala: "da verificare", condiziona: "condiziona", esclude: "esclude", non_disponibile: "dato non disponibile" };
  // nomi dei controlli (gli stessi di fase19 idro/scouting.py NOMI_CONTROLLI): titolo dei codici compatti nella tabella
  const NOMI_H = { H1: "Salto e lunghezza", H2: "Portata e potenza minima", H3: "Tratto già sotteso o impianto vicino", H4: "Stato del corpo idrico (ERA)",
    H5: "Aree non idonee e condizioni regionali", H6: "Natura 2000, parchi e riserve", H7: "Paesaggio, beni culturali e PAI", H8: "Sbarramento esistente",
    H9: "Regime amministrativo", H10: "Rete elettrica", H11: "Accesso" };
  const ORDINE_ESITI = ["esclude", "condiziona", "segnala", "non_disponibile"];
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const PREDEFINITI = { H_min_m: 5, P_min_kw: 50, rendimento: 0.8, giorni_progetto: 120, minimo_tecnico: 0.15, L_max_m: 2000, lettura: "prudente" };
  const CAMPI_PAR = { H_min_m: "par-hmin", P_min_kw: "par-pmin", rendimento: "par-eta", giorni_progetto: "par-giorni", minimo_tecnico: "par-minimo", L_max_m: "par-lmax" };
  const vuota = () => ({ type: "FeatureCollection", features: [] });
  const colore = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  const num = (x, d = 0) => (x === null || x === undefined || x === "" || !Number.isFinite(+x) ? "–" : window.EUGENIO_NUMERI.formato(+x, d));
  const kw = (x) => (x === null || x === undefined ? "–" : +x >= 1000 ? `${num(x / 1000, 2)} MW` : `${num(x)} kW`);
  const dist = (x) => (x === null || x === undefined ? "–" : +x >= 1000 ? `${num(x / 1000, 1)} km` : `${num(x)} m`);
  const vuoto = (v) => v === null || v === undefined || v === "";
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  function messaggio(id, t, errore = false) { const m = $(id); if (!m) return; m.textContent = t; m.classList.toggle("errore", errore); }
  const st = {
    m: null, fonti: [], fonte: null, contesto: null, manuale: false, sposta: null, strati: null, righello: null, pronto: false,
    modo: "comune", area: null, gse: null, disegno: [], chiuso: false, comuni: new Map(), info: null,
    esito: null, corpo: null, sel: null, appro: null, tabella: null, tipi: new Set(Object.keys(TIPI)), classe: "", pot: "sopra",
    caricati: new Map(), letturaScelta: false, selDaCollegamento: null,
  };
  R.avvisoProva(document.querySelector(".pannello"));

  // ================================================================== prova (?prova=1): risposte sintetiche
  const COMUNI_PROVA = [["034002", "Bardi", "PR"], ["034012", "Corniglio", "PR"], ["040001", "Bagno di Romagna", "FC"], ["040043", "Santa Sofia", "FC"]];
  const provaValutazioni = new Set();
  function centro(g) {
    let sx = 0, sy = 0, n = 0;
    const giro = (c) => { if (typeof c[0] === "number") { sx += c[0]; sy += c[1]; n++; } else c.forEach(giro); };
    giro(g.coordinates); return n ? [sx / n, sy / n] : [11, 44];
  }
  function riquadro(g) {
    let o = 180, s = 90, e = -180, n = -90;
    const giro = (c) => { if (typeof c[0] === "number") { o = Math.min(o, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]); } else c.forEach(giro); };
    giro(g.coordinates); return [o, s, e, n];
  }
  function alternativaProva(i, c) {
    const tipi = ["B", "B", "A", "B", "F", "C", "B", "A", "E", "D", "B", "B"];
    const tipo = tipi[i % tipi.length], k = 1 + (i % 5), lon = c[0] - 0.05 + i * 0.009, lat = c[1] + Math.sin(i) * 0.02;
    const salto = tipo === "A" || tipo === "F" ? 2 + k : 8 + k * 7, q = 0.4 + (i % 4) * 0.35, p = 0.8 * 9.81 * q * 0.8 * salto;
    const classe = i % 4 === 3 ? "non idonea" : i % 3 === 1 ? "da verificare" : "idonea speditiva";
    return { id: `${tipo}-${100 + i}`, tipo, tipo_nome: TIPI[tipo], fiume: i % 2 ? "Torrente di prova" : "Fiume di prova", presa: [lon, lat], restituzione: [lon + 0.008, lat - 0.004],
      tracciato: { type: "LineString", coordinates: [[lon, lat], [lon + 0.003, lat - 0.002], [lon + 0.008, lat - 0.004]] },
      salto_m: salto, lunghezza_m: tipo === "A" ? 50 : 900 + k * 200, area_km2: 20 + i * 4, q_media: q, q_progetto: q * 0.8,
      de: { metodo: "DMV PTA Emilia-Romagna (prova)", mensile: Array(12).fill(q * 0.1) }, potenza_kw: p, potenza_concessione_kw: p * 0.75,
      energia_mwh: p * 4.1, ore_equivalenti: 4100, regime: { derivazione: "piccola", titolo: p < 100 ? "attività libera" : "PAS", fer_x: p <= 1000 ? "accesso diretto" : "asta" },
      controlli: [{ id: "H1", esito: "ok", motivo: "salto sufficiente", fonte: "DTM (prova)" },
        { id: "H4", esito: classe === "idonea speditiva" ? "ok" : "segnala", motivo: "corpo idrico in stato buono: ERA «repulsione» (prova)", fonte: "PdG 2021 (prova)" },
        { id: "H6", esito: classe === "non idonea" ? "esclude" : "ok", motivo: classe === "non idonea" ? "zona A di un parco (prova)" : "nessun vincolo", fonte: "archivi dei vincoli (prova)" },
        { id: "H10", esito: "segnala", motivo: "cabina primaria CP DI PROVA a 6,2 km; saturazione gialla", fonte: "prova" }],
      classe, punteggio: 100 - i * 6, rete: { nome: "CP DI PROVA", codice_cp: "DP000", area_gse: "AC000PROVA", distanza_m: 6200, livello: "GIALLO", inversione: null, lon: c[0] + 0.04, lat: c[1] + 0.03 } };
  }
  function scoutingProva(b) {
    const g = b.area.geometria || b.area.linea;
    const c = g ? centro(g) : [9.75, 44.62];
    const alt = Array.from({ length: 12 }, (_, i) => alternativaProva(i, c));
    const par = { ...PREDEFINITI, ...Object.fromEntries(Object.entries(b.parametri || {}).filter(([, v]) => !vuoto(v))) };
    const ec = b.economia;
    if (ec) for (const a of alt) {
      const utente = !vuoto(ec.ricavo_eur_mwh), ric = utente ? ec.ricavo_eur_mwh : a.potenza_kw > 1000 ? 90 : null;
      const inv = vuoto(ec.costo_eur_kw) ? null : ec.costo_eur_kw * a.potenza_kw, an = ric ? ric * a.energia_mwh : null;
      a.economia = { costo_eur_kw: ec.costo_eur_kw, ricavo_eur_mwh: ric, investimento_eur: inv, ricavo_eur_anno: an, anni_ritorno_semplice: inv && an ? inv / an : null,
        fonte_ricavo: utente ? "valore inserito dall'utente" : ric ? "tariffa di riferimento FER X (DM 18/06/2026), da verificare con il GSE" : "inserisci il tuo valore" };
    }
    const tipo = b.area.tipo, area = { tipo, km2: 42.5, nome: tipo === "comune" ? b.area.comune : tipo === "cabina" ? `area convenzionale ${b.area.cod_ac}` : (b.area.nome || "area disegnata") };
    if (tipo === "cabina") Object.assign(area, { cod_ac: b.area.cod_ac, attribuzione: "© GSE S.p.A. – CC BY-NC-SA 3.0 IT", nota: "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE" });
    return { versione: 1, area_km2: 42.5, regione: "Emilia-Romagna", parametri: par, area, alternative: par.H_min_m > 30 ? alt.slice(0, 3) : alt,
      sfruttamento: { potenza_nota_mw: 6.4, potenziale_residuo_mw: 1.9, massimo_potenziale_mw: 8.3, indice: 0.77, copertura: 0.74 }, economia_attiva: !!ec,
      avvisi: ["DATI SINTETICI DI PROVA: nessun archivio reale", "Deflusso ecologico: regola del Piano di Tutela delle Acque dell'Emilia-Romagna (fattori dell'Allegato D posti a 1)"],
      licenze: [{ id: "prova", testo: "DATI SINTETICI DI PROVA: nessuna fonte reale" }, { id: "efas", testo: "Contains modified Copernicus Emergency Management Service information" }],
      avvertenza: "Scouting preliminare e indicativo (prova)." };
  }
  function approfondimentoProva(a) {
    const H = +a.salto_m || 10, n = 20, q = +a.q_media || 1, giorni = [...Array.from({ length: 36 }, (_, i) => (i + 1) * 10), 365];
    const turb = H > 60 ? "Pelton" : H > 15 ? "Francis" : H > 4 ? "Kaplan" : "coclea idraulica";
    return { versione: 1, lettura: "prudente", alternativa: a,
      profilo: { fonte: "DTM sintetico di prova", salto_m: H, punti: Array.from({ length: n + 1 }, (_, i) => ({ progressiva_m: i * (a.lunghezza_m || 1000) / n,
        quota_m: 600 - H * i / n + (i % 3 === 1 ? 1.2 : 0), quota_monotona_m: 600 - H * i / n })) },
      curva_durata: giorni.map((g, i) => ({ giorni: g, q_naturale: q * 2.6 * Math.exp(-i / 11), q_disponibile: Math.max(0, q * 2.6 * Math.exp(-i / 11) - q * 0.1) })),
      mesi: MESI.map((m, i) => ({ mese: m, q_naturale: q * [1.5, 1.6, 1.4, 1.3, 1.0, 0.6, 0.3, 0.2, 0.4, 0.9, 1.4, 1.6][i], de: q * 0.1,
        energia_mwh: [80, 82, 78, 70, 55, 30, 12, 8, 20, 50, 75, 80][i] * (+a.energia_mwh || 600) / 640 })),
      turbina: { scelta: { nome: turb, campo: "dal diagramma salto–portata (prova)" }, alternative: [], nota: "prova" },
      iter: [{ passo: "Concessione di derivazione d'acqua pubblica", norma: "R.D. 1775/1933", quando: "sempre", chi: "Regione" },
        { passo: "Valutazione ERA", norma: "Direttiva Derivazioni del distretto", quando: "nuova derivazione", chi: "Autorità di distretto" },
        { passo: "Titolo abilitativo dell'impianto", norma: "D.Lgs. 190/2024", quando: a.regime ? a.regime.titolo : "", chi: "Comune o Regione" }],
      registro_rischi: { righe: [{ controllo: "H4", rischio: "ERA «repulsione»: servono studi (prova)", effetto_testo: "da verificare", condizione: "studio di impatto sul corpo idrico", chi: "Autorità di distretto" },
        { controllo: "", rischio: "Portata reale diversa dal modello (prova)", effetto_testo: "da verificare", condizione: "misure di portata per un anno", chi: "progettista" }] },
      avvisi: [], nota: "Primo controllo indicativo (prova)." };
  }
  function stratoProva(id, bb) {
    const [o, s, e, n] = bb, fs = [];
    if (id === "rete") for (let i = 0; i < 6; i++) fs.push({ type: "Feature", properties: { nome: `Corso d'acqua di prova ${i + 1}`, area_km2: 5 + i * 30 },
      geometry: { type: "LineString", coordinates: Array.from({ length: 8 }, (_, k) => [o + (e - o) * k / 7, s + (n - s) * (0.15 + i * 0.13) + Math.sin(k + i) * (n - s) * 0.03]) } });
    if (id === "impianti" || id === "impianti_osm") for (let i = 0; i < 4; i++) fs.push({ type: "Feature", properties: { nome: `Impianto di prova ${i + 1}`, tipo: "centrale", fonte: id === "impianti" ? "jrc" : "osm" },
      geometry: { type: "Point", coordinates: [o + (e - o) * (0.2 + i * 0.2), s + (n - s) * (id === "impianti" ? 0.3 : 0.6)] } });
    return { type: "FeatureCollection", features: fs, strato: id, attribuzione: "DATI SINTETICI DI PROVA" };
  }
  async function finto(percorso, corpo) {
    await new Promise((ok) => setTimeout(ok, 120));
    if (percorso.startsWith("/api/idro/info")) return { disponibile: true, approfondimento: true, parametri: PREDEFINITI, area_max_km2: 300, valutazioni_ora: 10,
      fer_x: { fonte: "DM MASE 18/06/2026 (FER X definitivo), Allegato 1", classi: [{ id: "fino_1mw", a_kw: 1000, ricavo_eur_mwh: "", nota: "prezzo di aggiudicazione non ancora fissato da ARERA: inserisci il tuo valore" },
        { id: "oltre_1mw", da_kw: 1000, ricavo_eur_mwh: 90, nota: "prezzo di esercizio di riferimento oltre 1 MW, da verificare con il GSE" }] } };
    if (percorso.startsWith("/api/idro/scouting")) return scoutingProva(corpo);
    if (percorso.startsWith("/api/idro/approfondisci")) return approfondimentoProva(corpo.alternativa);
    if (percorso.startsWith("/api/idro/strati")) { const q = new URLSearchParams(percorso.split("?")[1]); return stratoProva(q.get("id"), q.get("bbox").split(",").map(Number)); }
    throw new Error(`percorso di prova sconosciuto: ${percorso}`);
  }

  // ================================================================== server
  function valutazioniRimaste(intestazione) {
    const m = /^(\d+)\/(\d+)$/.exec(intestazione || ""); if (!m) return;
    $("valutazioni-rimaste").textContent = `Scouting rimasti in quest'ora: ${m[1]} di ${m[2]}. Rivedere, approfondire o scaricare la relazione della stessa analisi non conta di nuovo.`;
  }
  function erroreRisposta(r, d) {
    if (r.status === 429) {
      const min = Math.max(1, Math.ceil((+r.headers.get("Retry-After") || 600) / 60));
      if (r.headers.get("X-EuGEnio-Limite") === "idro_valutazioni") { valutazioniRimaste("0/10"); return `Hai raggiunto i 10 scouting dell'ora: riprova tra ${min} minut${min === 1 ? "o" : "i"}`; }
      return `Hai raggiunto il limite delle richieste per ora: riprova tra ${min} minut${min === 1 ? "o" : "i"}`;
    }
    return d && typeof d.detail === "string" ? d.detail : `errore ${r.status}`;
  }
  async function api(percorso, corpo) {
    if (R.PROVA) {
      if (percorso === "/api/idro/scouting") { const k = JSON.stringify({ ...corpo, economia: undefined, parametri: { ...corpo.parametri, lettura: undefined } });
        if (!provaValutazioni.has(k) && provaValutazioni.size >= 10) { const e = new Error("Hai raggiunto i 10 scouting dell'ora: riprova tra 60 minuti (prova)"); e.stato = 429; throw e; }
        provaValutazioni.add(k); valutazioniRimaste(`${10 - provaValutazioni.size}/10`); }
      return finto(percorso, corpo);
    }
    const r = await fetch(percorso, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : undefined);
    const d = await r.json().catch(() => null);
    valutazioniRimaste(r.headers.get("X-EuGEnio-Valutazioni"));
    if (!r.ok) { const e = new Error(erroreRisposta(r, d)); e.stato = r.status; throw e; }
    return d;
  }

  // ================================================================== 1. area
  async function comuni() {
    const dl = $("elenco-comuni");
    try {
      const elenco = R.PROVA ? COMUNI_PROVA.map((c) => ({ istat: c[0], nome: c[1], provincia: c[2] })) : await (await fetch("/api/comuni")).json();
      const frag = document.createDocumentFragment();
      for (const c of elenco) {
        const t = `${c.nome} (${c.provincia || "–"})`;
        st.comuni.set(t.toLowerCase(), c.istat);
        if (!st.comuni.has(String(c.nome).toLowerCase())) st.comuni.set(String(c.nome).toLowerCase(), c.istat);
        const o = h("option"); o.value = t; frag.appendChild(o);
      }
      dl.appendChild(frag);
    } catch { /* senza elenco si scrive il codice ISTAT */ }
  }
  const codiceComune = (t) => { const s = String(t || "").trim(); return /^\d{6}$/.test(s) ? s : st.comuni.get(s.toLowerCase()) || null; };
  function scegliModo(modo) {
    st.modo = modo;
    for (const x of ["comune", "cabina", "fiume", "poligono"]) {
      $(`modo-${x}`).setAttribute("aria-pressed", String(x === modo));
      $(`campi-${x}`).hidden = x !== modo;
    }
    if (st.m) st.m.doubleClickZoom[modo === "fiume" || modo === "poligono" ? "disable" : "enable"]();
    if (modo !== "fiume" && modo !== "poligono") { st.disegno = []; st.chiuso = false; }
    disegna();
    aggiornaCollegamento();
  }
  function svuotaArea() {
    st.area = null; st.gse = null; st.disegno = []; st.chiuso = false;
    $("area-stato").textContent = "Nessuna area scelta.";
    invalida(); disegna(); aggiornaCollegamento();
  }
  function areaPronta(a, testo) {
    st.area = a; $("area-stato").textContent = testo;
    invalida(); disegna(); aggiornaCollegamento();
    const g = a.geometria || a.linea;
    if (g && st.m) { const b = riquadro(g); st.m.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 30, maxZoom: 14, duration: 0 }); }
  }
  async function trovaComune() {
    const istat = codiceComune($("comune").value);
    if (!istat) { messaggio("messaggio-area", "Comune non trovato: scegli un nome dall'elenco o scrivi il codice ISTAT.", true); return false; }
    messaggio("messaggio-area", "Leggo il confine del comune…");
    const c = C.comuneIntero ? await C.comuneIntero(istat) : null;
    if (!c) { messaggio("messaggio-area", "Confine del comune non disponibile.", true); return false; }
    areaPronta({ tipo: "comune", comune: istat, nome: c.nome, geometria: c.geometry }, `Comune di ${c.nome} (ISTAT ${istat}); confine ISTAT generalizzato (CC BY 4.0).`);
    messaggio("messaggio-area", "");
    return true;
  }
  async function trovaCabina(cod, lonlat) {
    messaggio("messaggio-area", "Leggo l'area convenzionale dal servizio del GSE…");
    try {
      let codice = cod;
      if (!codice && lonlat) { const a = await R.gse.areaNelPunto(lonlat[0], lonlat[1]); codice = a ? a.COD_AC : null; }
      if (!codice) { messaggio("messaggio-area", "Nessuna area convenzionale in questo punto.", true); return false; }
      const fc = await R.gse.aree([codice]);
      const f = fc.features && fc.features[0];
      if (!f) { messaggio("messaggio-area", `Area ${codice} non trovata nel servizio del GSE.`, true); return false; }
      st.gse = fc; $("cod-ac").value = codice;
      areaPronta({ tipo: "cabina", cod_ac: codice, geometria: f.geometry }, `Area convenzionale ${codice}${f.properties && f.properties.RAG_SOC ? ` (${f.properties.RAG_SOC})` : ""}: ${R.GSE.NOTA_FILE}.`);
      messaggio("messaggio-area", "");
      return true;
    } catch (e) { messaggio("messaggio-area", `Area convenzionale non letta: ${e.message}.`, true); return false; }
  }
  const arrot = (c) => [Math.round(c[0] * 1e5) / 1e5, Math.round(c[1] * 1e5) / 1e5];
  const fascia = () => Math.min(3000, Math.max(50, +$("fiume-fascia").value || 500));
  function lunghezza(p) { let s = 0; for (let i = 1; i < p.length; i++) { const k = Math.cos(p[i][1] * Math.PI / 180); s += Math.hypot((p[i][0] - p[i - 1][0]) * 111320 * k, (p[i][1] - p[i - 1][1]) * 110574); } return s; }
  function chiudiDisegno() {
    const p = st.disegno;
    if (st.modo === "fiume") {
      if (p.length < 2) { messaggio("messaggio-area", "Servono almeno due punti lungo il fiume.", true); return; }
      st.chiuso = true;
      areaPronta({ tipo: "fiume", linea: { type: "LineString", coordinates: p.map(arrot) }, fascia_m: fascia(), nome: $("fiume-nome").value.trim() || null },
        `Tratto di fiume di ${num(lunghezza(p) / 1000, 1)} km, fascia di ${num(fascia())} m per parte.`);
    } else {
      if (p.length < 3) { messaggio("messaggio-area", "Servono almeno tre vertici.", true); return; }
      st.chiuso = true;
      areaPronta({ tipo: "poligono", geometria: { type: "Polygon", coordinates: [[...p.map(arrot), arrot(p[0])]] }, nome: null }, `Poligono di ${p.length} vertici.`);
    }
    messaggio("messaggio-area", "");
  }
  async function clicMappa(ev) {
    if (st.righello && st.righello.attivo && st.righello.attivo()) return;
    const ll = [ev.lngLat.lng, ev.lngLat.lat];
    if (st.modo === "cabina") { await trovaCabina(null, ll); return; }
    if (st.modo === "fiume" || st.modo === "poligono") {
      if (st.chiuso) { st.disegno = []; st.chiuso = false; st.area = null; invalida(); }
      if (st.modo === "poligono" && st.disegno.length >= 3) {
        const p0 = st.m.project(st.disegno[0]); if (Math.hypot(p0.x - ev.point.x, p0.y - ev.point.y) < 10) { chiudiDisegno(); return; }
      }
      st.disegno.push(ll); disegna();
      $("area-stato").textContent = `${st.disegno.length} punti: ${st.modo === "fiume" ? "doppio clic o «Fine» per finire" : "clic sul primo vertice o «Fine» per chiudere"}.`;
      return;
    }
    // modo comune: clic su un'alternativa = la sceglie
    const f = st.m.queryRenderedFeatures(ev.point, { layers: ["idro-alt-linea", "idro-alt-presa"].filter((l) => st.m.getLayer(l)) })[0];
    if (f && f.properties && f.properties.id) scegli(String(f.properties.id));
  }

  // ================================================================== 2. parametri
  function parametri() {
    const p = { lettura: $("lettura").value };
    for (const [k, id] of Object.entries(CAMPI_PAR)) { const v = $(id).value; p[k] = v === "" || !Number.isFinite(+v) ? null : +v; }
    if (p.minimo_tecnico !== null) p.minimo_tecnico = Math.round(p.minimo_tecnico * 10) / 1000;
    if (p.giorni_progetto !== null) p.giorni_progetto = Math.round(p.giorni_progetto);
    return p;
  }
  function economia() {
    if (!$("economia-attiva").checked) return null;
    const c = $("costo-kw").value, r = $("ricavo-mwh").value;
    return { costo_eur_kw: c === "" ? null : +c, ricavo_eur_mwh: r === "" ? null : +r };
  }
  function predefiniti(p) {
    for (const [k, id] of Object.entries(CAMPI_PAR)) {
      const e = $(id), v = k === "minimo_tecnico" ? Math.round(p[k] * 1000) / 10 : p[k];
      if (e.value === "" || e.dataset.predefinito === e.value) { e.value = v; e.dataset.predefinito = String(v); }
    }
    if (!st.letturaScelta && p.lettura) $("lettura").value = p.lettura;
  }
  function notaFerX(info) {
    const cl = (info && info.fer_x && info.fer_x.classi) || [];
    const righe = cl.map((c) => `${c.id === "fino_1mw" ? "fino a 1 MW" : "oltre 1 MW"}: ${vuoto(c.ricavo_eur_mwh) ? "nessun valore verificabile (inserisci il tuo)" : `${num(c.ricavo_eur_mwh)} €/MWh`}`);
    $("nota-fer-x").textContent = `Se lasci vuoto il ricavo vale la tariffa di riferimento FER X (DM 18/06/2026${info && info.fer_x && info.fer_x.fonte ? `, ${info.fer_x.fonte}` : ""}) della classe di potenza di ogni alternativa – ${righe.join("; ") || "non disponibile"}; da verificare con il GSE. Il costo per kW non ha un predefinito. Nessun prezzo di mercato (GME).`;
  }
  function corpo() {
    if (!st.area) throw new Error("scegli prima l'area dello scouting");
    const a = { tipo: st.area.tipo };
    if (a.tipo === "comune") Object.assign(a, { comune: st.area.comune, geometria: st.area.geometria });
    else if (a.tipo === "cabina") Object.assign(a, { cod_ac: st.area.cod_ac, geometria: st.area.geometria });     // solo per il calcolo
    else if (a.tipo === "fiume") Object.assign(a, { linea: st.area.linea, fascia_m: st.area.fascia_m, nome: st.area.nome || null });
    else Object.assign(a, { geometria: st.area.geometria });
    const b = { area: a, parametri: parametri() }, e = economia();
    if (e) b.economia = e;
    return b;
  }
  function invalida() {
    if (!st.esito) return;
    for (const id of ["scarica-relazione", "scarica-relazione-docx", "scarica-csv"]) $(id).disabled = true;
    messaggio("messaggio-relazione", "Hai cambiato area o parametri: premi di nuovo «Analizza» per la relazione e i file.");
  }

  // ================================================================== 3. scouting ed esiti
  async function analizza() {
    let b;
    try {
      if (!st.area && st.modo === "comune" && $("comune").value.trim()) await trovaComune();
      if (!st.area && (st.modo === "fiume" || st.modo === "poligono") && st.disegno.length) chiudiDisegno();
      b = corpo();
    } catch (e) { messaggio("messaggio-analisi", `Non posso analizzare: ${e.message}.`, true); return; }
    const bt = $("analizza"); bt.disabled = true; $("avanzamento").hidden = false;
    messaggio("messaggio-analisi", "Cerco i salti, le portate e i vincoli nell'area…");
    try {
      st.esito = await api("/api/idro/scouting", b); st.corpo = b; st.appro = null;
      const voluta = st.selDaCollegamento; st.selDaCollegamento = null;
      st.sel = voluta && st.esito.alternative.some((a) => a.id === voluta) ? voluta : null;
      messaggio("messaggio-analisi", `${num(st.esito.alternative.length)} alternative trovate.`);
      for (const id of ["scarica-relazione", "scarica-relazione-docx", "scarica-csv"]) $(id).disabled = false;
      messaggio("messaggio-relazione", "");
      esiti(); disegna();
      if (st.sel) scegli(st.sel, true);
    } catch (e) { messaggio("messaggio-analisi", `Scouting non riuscito: ${e.message}.`, true); }
    finally { bt.disabled = false; $("avanzamento").hidden = true; aggiornaCollegamento(); }
  }
  // (19/12/2026, Paolo) schede per potenza sopra la tabella: «≥ P_min» (predefinita), «< P_min» e, se ce ne sono,
  // «senza stima» (alternative senza portata o salto); la soglia è la potenza minima usata nell'analisi
  const pMin = () => { const v = st.esito && st.esito.parametri ? +st.esito.parametri.P_min_kw : NaN; return Number.isFinite(v) ? v : PREDEFINITI.P_min_kw; };
  const fasciaPot = (a) => (vuoto(a.potenza_kw) ? "ns" : +a.potenza_kw >= pMin() ? "sopra" : "sotto");
  const filtrate = () => (st.esito ? st.esito.alternative.filter((a) => st.tipi.has(String(a.tipo)) && (!st.classe || a.classe === st.classe) && fasciaPot(a) === st.pot) : []);
  // numeri accanto ai tipi: alternative di quel tipo nella scheda della potenza scelta
  function contaTipi() {
    document.querySelectorAll("#esiti .conta-tipo").forEach((e) => {
      e.textContent = num(st.esito.alternative.filter((x) => x.tipo === e.dataset.tipo && fasciaPot(x) === st.pot).length);
    });
  }
  function schedePotenza() {
    const box = $("schede-potenza"); if (!box || !st.esito) return; box.innerHTML = "";
    const tutte = st.esito.alternative, n = (k) => tutte.filter((a) => fasciaPot(a) === k).length, kw = num(pMin());
    const voci = [["sopra", `≥ ${kw} kW`], ["sotto", `< ${kw} kW`]].concat(n("ns") ? [["ns", "potenza non stimata"]] : []);
    for (const [k, t] of voci) {
      const b = h("button", null, `${t} (${num(n(k))})`); b.type = "button"; b.setAttribute("role", "tab"); b.id = `scheda-pot-${k}`;
      b.setAttribute("aria-selected", String(st.pot === k)); b.tabIndex = st.pot === k ? 0 : -1;
      b.addEventListener("click", () => { st.pot = k; schedePotenza(); contaTipi(); tabella(); disegna(); aggiornaCollegamento(); });
      box.appendChild(b);
    }
  }
  const motivi = (a) => (a.controlli || []).filter((c) => c.esito && c.esito !== "ok").map((c) => `${c.id} ${ESITI[c.esito] || c.esito}`).join(", ");
  function classeSpan(c) { const s = h("span", "classe-idro", c || "–"); s.style.background = COLORI_CLASSI[c] || "#757575"; return s; }
  function esiti() {
    const box = $("esiti"); box.innerHTML = "";
    const d = st.esito;
    if (!d) { box.appendChild(h("p", "aiuto", "Scegli l'area e premi «Analizza».")); return; }
    const a = d.area || {};
    const r = h("div", "riquadro-esito");
    const conte = {}; d.alternative.forEach((x) => { conte[x.classe || "–"] = (conte[x.classe || "–"] || 0) + 1; });
    r.appendChild(h("p", null, `${a.tipo === "cabina" ? `Area convenzionale ${a.cod_ac}` : a.tipo === "comune" ? `Comune di ${a.nome}` : a.nome || "Area"}: ${num(a.km2 || d.area_km2, 1)} km²${d.regione ? `, ${d.regione}` : ""}. Lettura «${d.parametri.lettura}».`));
    r.appendChild(h("p", null, `Alternative: ${num(d.alternative.length)} – ${Object.entries(conte).map(([k, n]) => `${num(n)} ${k}`).join(", ") || "nessuna"}.`));
    if (a.tipo === "cabina") r.appendChild(h("p", "aiuto", `${a.attribuzione || "© GSE S.p.A. – CC BY-NC-SA 3.0 IT"}; ${a.nota || R.GSE.NOTA_FILE}. Il poligono serve solo per il calcolo: nei file c'è solo il codice.`));
    box.appendChild(r);
    const sf = d.sfruttamento;
    if (sf) {
      const s = h("div", "riquadro-esito"); s.appendChild(h("h3", null, "Indice di sfruttamento"));
      s.appendChild(R.tabella(["Voce", "Valore"], [["Potenza degli impianti noti", `${num(sf.potenza_nota_mw, 2)} MW`], ["Potenziale residuo (alternative)", `${num(sf.potenziale_residuo_mw, 2)} MW`],
        ["Indice di sfruttamento", num(sf.indice, 2)], ["Copertura dei dati sugli impianti", vuoto(sf.copertura) ? "non nota" : `${num(100 * Math.min(1, +sf.copertura))} % degli impianti della regione localizzati`]]));
      s.appendChild(h("p", "aiuto", sf.nota || "Copertura: impianti localizzati dalle fonti aperte rispetto al numero di impianti idroelettrici della regione (Fonte: Terna S.p.A., solo elaborazione). Sotto il 70 % un tratto senza impianti noti è «da verificare», non «libero»."));
      box.appendChild(s);
    }
    const sp = h("div", "schede schede-potenza"); sp.id = "schede-potenza"; sp.setAttribute("role", "tablist"); sp.setAttribute("aria-label", "Alternative per potenza");
    box.appendChild(sp);
    if (!["sopra", "sotto", "ns"].includes(st.pot) || (st.pot === "ns" && !d.alternative.some((a) => fasciaPot(a) === "ns"))) st.pot = "sopra";
    schedePotenza();
    const f = h("div", "filtri-idro"); f.setAttribute("role", "group"); f.setAttribute("aria-label", "Filtra le alternative");
    for (const [k, n] of Object.entries(TIPI)) {
      const l = h("label", "casella"), c = h("input"); c.type = "checkbox"; c.checked = st.tipi.has(k); c.dataset.tipo = k;
      c.addEventListener("change", () => { if (c.checked) st.tipi.add(k); else st.tipi.delete(k); tabella(); disegna(); aggiornaCollegamento(); });
      const conta = h("span", "conta-tipo"); conta.dataset.tipo = k;
      l.append(c, ` ${k} ${n} (`, conta, ")"); f.appendChild(l);
    }
    const sl = h("label", null, "Classe "), sc = h("select"); sc.id = "filtro-classe";
    for (const [v, t] of [["", "tutte"], ["idonea speditiva", "idonea speditiva"], ["da verificare", "da verificare"], ["non idonea", "non idonea"]]) { const o = h("option", null, t); o.value = v; sc.appendChild(o); }
    sc.value = st.classe; sc.addEventListener("change", () => { st.classe = sc.value; tabella(); disegna(); aggiornaCollegamento(); });
    sl.appendChild(sc); f.appendChild(sl);
    box.appendChild(f); contaTipi();
    box.appendChild(h("p", "aiuto", "")).id = "conta-alternative";
    const leg = h("p", "aiuto legenda-codici");
    leg.append("Clic su una riga: motivi per esteso. Doppio clic (o Invio): sceglie l'alternativa. Codici: ");
    [["esclude", "esclude"], ["condiziona", "condiziona"], ["segnala", "da verificare"], ["non_disponibile", "dato non disponibile"]]
      .forEach(([k, t]) => { leg.appendChild(h("span", `codice-h esito-${k}`, t)); leg.append(" "); });
    leg.append(`– ${Object.entries(NOMI_H).map(([k, v]) => `${k} ${v.toLowerCase()}`).join("; ")}.`);
    box.appendChild(leg);
    const tb = h("div", "tabella-scorre"); tb.id = "tabella-alternative"; box.appendChild(tb);
    st.tabella = null; tabella();
    const sch = h("div"); sch.id = "scheda-alternativa"; box.appendChild(sch);
    const ap = h("div"); ap.id = "approfondimento"; box.appendChild(ap);
    if (d.avvisi && d.avvisi.length) {
      const av = h("div", "riquadro-esito"); av.appendChild(h("h3", null, "Avvisi"));
      const ul = h("ul"); d.avvisi.forEach((x) => ul.appendChild(h("li", null, x))); av.appendChild(ul); box.appendChild(av);
    }
    const lic = h("details", "riquadro-esito"); lic.appendChild(h("summary", null, "Licenze e fonti"));
    const ul = h("ul");
    (d.licenze || []).forEach((x) => { const li = h("li", null, typeof x === "string" ? x : x.testo || x.attribuzione || x.nome || ""); if (x && x.url) { li.append(" – "); const l = h("a", null, "scheda"); l.href = x.url; l.rel = "noopener"; li.appendChild(l); } ul.appendChild(li); });
    lic.appendChild(ul); box.appendChild(lic);
    box.appendChild(h("p", "aiuto", d.avvertenza || ""));
    scheda();
  }
  // (19/12/2026, Paolo) colonna «Motivi» compatta: solo i codici dei controlli non «ok», colorati per esito; il testo per
  // esteso si apre con un clic sulla riga, il doppio clic (o Invio) sceglie l'alternativa
  const nonOk = (a) => (a.controlli || []).filter((c) => c.esito && c.esito !== "ok")
    .sort((x, y) => ORDINE_ESITI.indexOf(x.esito) - ORDINE_ESITI.indexOf(y.esito) || (+x.id.slice(1)) - (+y.id.slice(1)));
  function codici(a) {
    const box = h("span", "codici-h");
    nonOk(a).forEach((c) => { const s = h("span", `codice-h esito-${c.esito}`, c.id); s.title = `${c.id} ${NOMI_H[c.id] || ""}: ${ESITI[c.esito] || c.esito}`; box.appendChild(s); });
    if (!box.childNodes.length) box.appendChild(h("span", "codice-h esito-ok", "tutti ok"));
    return box;
  }
  function dettaglioRiga(r) {
    const a = st.esito && st.esito.alternative.find((x) => x.id === r.id); const d = h("div", "dettaglio-alternativa");
    if (!a) return d;
    const ul = h("ul");
    nonOk(a).forEach((c) => {
      const li = h("li"); li.appendChild(h("span", `codice-h esito-${c.esito}`, c.id));
      li.append(` ${NOMI_H[c.id] || ""} – ${ESITI[c.esito] || c.esito}: ${c.motivo || ""}${c.fonte ? ` (${c.fonte})` : ""}`); ul.appendChild(li);
    });
    if (!ul.childNodes.length) ul.appendChild(h("li", null, "Tutti i controlli H1–H11 sono «ok»."));
    d.appendChild(ul);
    const b = h("button", "bottone piccolo", "Scegli e apri la scheda"); b.type = "button";
    b.addEventListener("click", (ev) => { ev.stopPropagation(); scegli(a.id); vaiAllaScheda(); });
    d.appendChild(b);
    return d;
  }
  function tabella() {
    const box = $("tabella-alternative"); if (!box) return;
    const righe = filtrate().map((a) => ({ id: a.id, tipo: `${a.tipo} ${TIPI[a.tipo] || ""}`, fiume: a.fiume || "–", salto_m: a.salto_m, q_media: a.q_media, potenza_kw: a.potenza_kw,
      energia_mwh: a.energia_mwh, classe: a.classe || "–", motivi: motivi(a), punteggio: a.punteggio, _a: a }));
    if (!T) { box.innerHTML = ""; box.appendChild(R.tabella(["Id", "Tipo", "Corso d'acqua", "Salto m", "kW", "MWh/anno", "Classe"], righe.map((r) => [r.id, r.tipo, r.fiume, num(r.salto_m, 1), num(r.potenza_kw), num(r.energia_mwh), r.classe]))); return; }
    if (!st.tabella) {
      st.tabella = T.crea({
        colonne: [{ chiave: "id", titolo: "Id" }, { chiave: "tipo", titolo: "Tipo" }, { chiave: "fiume", titolo: "Corso d'acqua", classe: "solo-largo" },
          { chiave: "salto_m", titolo: "Salto (m)", tipo: "numero", formato: (v) => num(v, 1) }, { chiave: "q_media", titolo: "Q media (m³/s)", tipo: "numero", formato: (v) => num(v, 3), classe: "solo-largo" },
          { chiave: "potenza_kw", titolo: "Potenza (kW)", tipo: "numero", formato: (v) => num(v) }, { chiave: "energia_mwh", titolo: "Energia (MWh/anno)", tipo: "numero", formato: (v) => num(v) },
          { chiave: "classe", titolo: "Classe" }, { chiave: "motivi", titolo: "Motivi", classe: "solo-largo colonna-codici", formato: (v, r) => codici(r._a) },
          { chiave: "punteggio", titolo: "Punteggio", tipo: "numero", formato: (v) => num(v) }],
        righe, didascalia: "Alternative dello scouting: clic su una riga per i motivi, doppio clic per sceglierla", ordine: { chiave: "punteggio", verso: "desc" },
        chiave: (r) => r.id, dettaglio: dettaglioRiga, suDoppioClic: (r) => scegli(r.id),
      });
      box.innerHTML = ""; box.appendChild(st.tabella.elemento);
    } else st.tabella.imposta(righe);
    st.tabella.evidenzia((r) => r.id === st.sel);
    if ($("conta-alternative")) $("conta-alternative").textContent = `${num(righe.length)} di ${num(st.esito.alternative.length)} alternative mostrate (scheda della potenza e filtri per tipo e classe).`;
  }
  const altSel = () => (st.esito && st.sel ? st.esito.alternative.find((a) => a.id === st.sel) : null);
  // (19/12/2026, Paolo) scelta un'alternativa, un riquadro flottante offre di scendere alla scheda (con Approfondisci)
  function vaiAllaScheda() {
    const box = $("scheda-alternativa"); if (box) box.scrollIntoView({ behavior: "smooth", block: "start" });
    chiudiAvvisoScelta();
  }
  function chiudiAvvisoScelta() { const t = $("avviso-scelta"); if (t) t.remove(); clearTimeout(st.timerAvviso); }
  function avvisoScelta(a) {
    chiudiAvvisoScelta();
    const t = h("div", "avviso-scelta"); t.id = "avviso-scelta"; t.setAttribute("role", "status");
    const testo = h("span", null, `Alternativa ${a.id} scelta (${TIPI[a.tipo] || a.tipo}, ${a.classe || "–"}).`);
    const vai = h("button", "bottone piccolo", "Vai alla scheda ↓"); vai.type = "button"; vai.addEventListener("click", vaiAllaScheda);
    const x = h("button", "chiudi", "×"); x.type = "button"; x.setAttribute("aria-label", "Chiudi"); x.addEventListener("click", chiudiAvvisoScelta);
    t.append(testo, vai, x); document.body.appendChild(t);
    st.timerAvviso = setTimeout(chiudiAvvisoScelta, 10000);
  }
  function scegli(id, silenzioso = false) {
    st.sel = id; st.appro = null;
    const x = st.esito && st.esito.alternative.find((a) => a.id === id);
    if (x && fasciaPot(x) !== st.pot) { st.pot = fasciaPot(x); schedePotenza(); contaTipi(); tabella(); }
    if (st.tabella) st.tabella.evidenzia((r) => r.id === id);
    scheda(); disegna(); aggiornaCollegamento();
    const a = altSel();
    if (a && !silenzioso) avvisoScelta(a);
    if (a && st.m && !silenzioso) { const c = a.tracciato ? riquadro(a.tracciato) : [...a.presa, ...a.presa]; st.m.fitBounds([[c[0], c[1]], [c[2], c[3]]], { padding: 80, maxZoom: 15, duration: 300 }); }
  }
  function scheda() {
    const box = $("scheda-alternativa"); if (!box) return; box.innerHTML = "";
    const ap = $("approfondimento"); if (ap) ap.innerHTML = "";
    const a = altSel();
    if (!a) { box.appendChild(h("p", "aiuto", "Scegli un'alternativa nella tabella o sulla mappa per vederne la scheda.")); return; }
    const s = h("div", "riquadro-esito scheda-idro");
    const t = h("h3", null, `Alternativa ${a.id} – ${TIPI[a.tipo] || a.tipo} `); t.appendChild(classeSpan(a.classe)); s.appendChild(t);
    const reg = a.regime || {};
    const deMedio = a.de && Array.isArray(a.de.mensile) ? a.de.mensile.reduce((x, y) => x + (+y || 0), 0) / 12 : null;
    s.appendChild(R.tabella(["Voce", "Valore"], [["Corso d'acqua", a.fiume || "–"], ["Salto", `${num(a.salto_m, 1)} m`], ["Lunghezza", dist(a.lunghezza_m)],
      ["Area drenata alla presa", `${num(a.area_km2, 1)} km²`], ["Portata media", `${num(a.q_media, 3)} m³/s`], ["Portata di progetto", `${num(a.q_progetto, 3)} m³/s`],
      ["Deflusso ecologico", a.de ? `${a.de.metodo || ""}${deMedio !== null ? `, media ${num(deMedio, 3)} m³/s` : ""}` : "–"],
      ["Potenza installata", kw(a.potenza_kw)], ["Potenza nominale di concessione", kw(a.potenza_concessione_kw)], ["Energia", `${num(a.energia_mwh)} MWh/anno (${num(a.ore_equivalenti)} ore equivalenti)`],
      ["Regime", `derivazione ${reg.derivazione || "–"}; ${reg.titolo || "–"}; FER X ${reg.fer_x || "–"}`],
      ["Cabina primaria", a.rete ? `${a.rete.nome || a.rete.codice_cp || "–"} a ${dist(a.rete.distanza_m)}, saturazione ${a.rete.livello ? (R.NOMI[a.rete.livello] || a.rete.livello) : "non nota"}${a.rete.inversione ? `, inversione di flusso ${a.rete.inversione}` : ""}; area GSE (solo codice) ${a.rete.area_gse || "–"}` : "–"]]));
    if (a.economia) {
      const e = a.economia;
      s.appendChild(R.tabella(["Valori economici (tuoi)", ""], [["Costo", !vuoto(e.costo_eur_kw) ? `${num(e.costo_eur_kw)} €/kW → ${num(e.investimento_eur)} €` : "non inserito"],
        ["Ricavo", !vuoto(e.ricavo_eur_mwh) ? `${num(e.ricavo_eur_mwh, 1)} €/MWh → ${num(e.ricavo_eur_anno)} €/anno` : "–"], ["Fonte del ricavo", e.fonte_ricavo || "–"],
        ["Ritorno semplice", e.anni_ritorno_semplice ? `${num(e.anni_ritorno_semplice, 1)} anni` : "–"]]));
    }
    s.appendChild(h("h4", null, "Controlli H1–H11"));
    s.appendChild(R.tabella(["Controllo", "Esito", "Motivo"], (a.controlli || []).map((c) => [c.id, ESITI[c.esito] || c.esito, `${c.motivo || ""}${c.fonte ? ` (${c.fonte})` : ""}`]), { titolo: "Controlli H1–H11" }));
    const riga = h("div", "riga-campi"), b = h("button", "bottone", "Approfondisci"); b.type = "button"; b.id = "approfondisci";
    b.addEventListener("click", approfondisci); riga.appendChild(b);
    s.appendChild(riga);
    s.appendChild(h("p", "aiuto", "«Approfondisci» rifà profilo e portate con i dati migliori disponibili, deflusso ecologico mese per mese, turbina, producibilità mensile, iter e registro dei rischi. Non conta come uno scouting nuovo."));
    const msg = h("div", "messaggio"); msg.id = "messaggio-approfondisci"; msg.setAttribute("role", "status"); s.appendChild(msg);
    box.appendChild(s);
  }
  async function approfondisci() {
    const a = altSel(); if (!a) return;
    const b = $("approfondisci"); b.disabled = true;
    messaggio("messaggio-approfondisci", "Approfondisco l'alternativa…");
    try {
      const e = economia();
      st.appro = await api("/api/idro/approfondisci", { alternativa: a, parametri: parametri(), ...(e ? { economia: e } : {}) });
      messaggio("messaggio-approfondisci", ""); mostraApprofondimento();
    } catch (ex) { messaggio("messaggio-approfondisci", `Approfondimento non riuscito: ${ex.message}.`, true); }
    finally { b.disabled = false; }
  }

  // ---- grafici dell'approfondimento (grafici.js: pulsante ↗ e riquadro)
  function svg(tag, attrs, padre) { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v); if (padre) padre.appendChild(e); return e; }
  function assi(s, W, H, m, x0, x1, y0, y1, fx, fy) {
    const X = (x) => m.s + (x - x0) / (x1 - x0 || 1) * (W - m.s - m.d), Y = (y) => H - m.g - (y - y0) / (y1 - y0 || 1) * (H - m.g - m.a);
    for (let i = 0; i <= 4; i++) {
      const yv = y0 + (y1 - y0) * i / 4, xv = x0 + (x1 - x0) * i / 4;
      svg("line", { x1: m.s, x2: W - m.d, y1: Y(yv), y2: Y(yv), stroke: "currentColor", "stroke-opacity": 0.15, "stroke-width": 1 }, s);
      svg("text", { x: m.s - 6, y: Y(yv) + 4, "text-anchor": "end", "font-size": 12, fill: "currentColor" }, s).textContent = fy(yv);
      if (fx) svg("text", { x: X(xv), y: H - m.g + 16, "text-anchor": "middle", "font-size": 12, fill: "currentColor" }, s).textContent = fx(xv);
    }
    return { X, Y };
  }
  function graficoLinee(dest, misure, serie, opz) {
    const W = misure && misure.riquadro ? misure.larghezza : 640, H = misure && misure.riquadro ? misure.altezza : 260, m = { s: 66, d: 14, a: 12, g: 30 };
    const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opz.titolo }, dest);
    const xs = serie.flatMap((x) => x.punti.map((p) => p[0])), ys = serie.flatMap((x) => x.punti.map((p) => p[1])).filter(Number.isFinite);
    let y0 = Math.min(...ys), y1 = Math.max(...ys); if (opz.daZero) y0 = 0; if (y1 - y0 < 1e-9) y1 = y0 + 1;
    const { X, Y } = assi(s, W, H, m, Math.min(...xs), Math.max(...xs), y0, y1, opz.fx, opz.fy);
    serie.forEach((x, i) => svg("path", { d: x.punti.filter((p) => Number.isFinite(p[1])).map((p, k) => `${k ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(""), fill: "none",
      stroke: x.colore || `var(--serie-${i + 1})`, "stroke-width": x.spessore || 2, "stroke-dasharray": x.tratto || "" }, s));
    const p0 = serie[0].punti;
    G.osserva(s, p0.map((p, k) => ({ x: X(p[0]), titolo: opz.fx ? opz.fx(p[0]) : String(p[0]), righe: serie.map((x) => [x.colore, `${x.nome}: ${opz.fy(x.punti[k] ? x.punti[k][1] : null)}`]),
      segni: serie.filter((x) => x.punti[k] && Number.isFinite(x.punti[k][1])).map((x) => [X(p[0]), Y(x.punti[k][1]), x.colore]) })), { area: [m.s, m.a, W - m.d, H - m.g] });
    const leg = h("p", "legenda-grafico"); serie.forEach((x) => { const c = h("span", "campione"); c.style.background = x.colore; leg.append(c, ` ${x.nome}  `); }); dest.appendChild(leg);
  }
  function graficoMesi(dest, misure, barre, linea, opz) {
    const W = misure && misure.riquadro ? misure.larghezza : 640, H = misure && misure.riquadro ? misure.altezza : 240, m = { s: 62, d: 14, a: 12, g: 30 };
    const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opz.titolo }, dest);
    const val = barre.valori.map((v) => +v || 0), max = Math.max(1e-9, ...val);
    const { Y } = assi(s, W, H, m, 0, 12, 0, max, null, (v) => num(v, max < 10 ? 1 : 0));
    const passo = (W - m.s - m.d) / 12;
    const punti = val.map((v, i) => {
      const x = m.s + passo * (i + 0.5);
      const r = svg("rect", { x: x - passo * 0.3, y: Y(v), width: passo * 0.6, height: Math.max(0, Y(0) - Y(v)), fill: "var(--primario)" }, s);
      svg("text", { x, y: H - m.g + 16, "text-anchor": "middle", "font-size": 12, fill: "currentColor" }, s).textContent = MESI[i];
      const righe = [["var(--primario)", `${barre.nome}: ${num(v, 1)}`]];
      if (linea) righe.push([linea.colore, `${linea.nome}: ${num(linea.valori[i], 3)}`]);
      return { x, titolo: MESI[i], elementi: [r], righe };
    });
    if (linea) {
      const lmax = Math.max(1e-9, ...linea.valori.map((v) => +v || 0)), Y2 = (v) => H - m.g - (+v || 0) / lmax * (H - m.g - m.a);
      svg("path", { d: linea.valori.map((v, i) => `${i ? "L" : "M"}${(m.s + passo * (i + 0.5)).toFixed(1)},${Y2(v).toFixed(1)}`).join(""), fill: "none", stroke: linea.colore, "stroke-width": 2.2, "stroke-dasharray": "6 3" }, s);
    }
    G.osserva(s, punti, { area: [m.s, m.a, W - m.d, H - m.g], guida: false });
    dest.appendChild(h("p", "legenda-grafico", `Barre: ${barre.nome}${linea ? `; linea tratteggiata: ${linea.nome} (scala propria)` : ""}.`));
  }
  // forme del motore (contratto § 4): curva_durata [{giorni, q_naturale, q_disponibile, q_turbinata}], mesi [{mese, q_naturale, de, energia_mwh}]
  function durataDi(ap) {
    const d = ap.curva_durata || ap.durata;
    if (Array.isArray(d) && d.length && typeof d[0] === "object") return d.map((x) => ({ g: +x.giorni, nat: +x.q_naturale, disp: vuoto(x.q_disponibile) ? null : +x.q_disponibile, turb: vuoto(x.q_turbinata) ? null : +x.q_turbinata }));
    if (Array.isArray(d) && d.length === 37) return d.map((q, i) => ({ g: i < 36 ? (i + 1) * 10 : 365, nat: +q, disp: null, turb: null }));
    return null;
  }
  const mesiDi = (ap, campo) => (Array.isArray(ap.mesi) && ap.mesi.length === 12 && ap.mesi.some((m) => !vuoto(m[campo])) ? ap.mesi.map((m) => (vuoto(m[campo]) ? null : +m[campo])) : null);
  function mostraApprofondimento() {
    const box = $("approfondimento"); box.innerHTML = "";
    const ap = st.appro, a = altSel(); if (!ap || !a) return;
    const alt = ap.alternativa && ap.alternativa.id === a.id ? { ...a, ...ap.alternativa } : a;
    const r = h("div", "riquadro-esito"); r.appendChild(h("h3", null, `Approfondimento di ${a.id}`)); box.appendChild(r);
    r.appendChild(R.tabella(["Voce", "Valore"], [["Salto", `${num(alt.salto_m, 1)} m`], ["Potenza installata", kw(alt.potenza_kw)], ["Energia", `${num(alt.energia_mwh)} MWh/anno`], ["Classe", alt.classe || "–"]]));
    if (G) {
      const pr = ap.profilo && (Array.isArray(ap.profilo) ? ap.profilo : ap.profilo.punti);
      if (pr && pr.length > 1) {
        const g = h("div", "grafico"); g.id = "grafico-profilo"; r.appendChild(h("h4", null, `Profilo longitudinale (${(ap.profilo && ap.profilo.fonte) || "DTM"})`)); r.appendChild(g);
        const serie = [{ nome: "quota del DTM", colore: "#9e9e9e", spessore: 1.5, punti: pr.map((p) => [+p.progressiva_m, +(vuoto(p.quota_m) ? p.quota_monotona_m : p.quota_m)]) },
          { nome: "profilo monotono", colore: "#1565c0", spessore: 2.6, punti: pr.map((p) => [+p.progressiva_m, +(vuoto(p.quota_monotona_m) ? p.quota_m : p.quota_monotona_m)]) }];
        G.registra(g, (dest, mis) => graficoLinee(dest, mis, serie, { titolo: "Profilo longitudinale", fx: (v) => `${num(v)} m`, fy: (v) => `${num(v, 1)} m` }), { titolo: `Profilo longitudinale di ${a.id}` });
      }
      const du = durataDi(ap);
      if (du) {
        const g = h("div", "grafico"); g.id = "grafico-durata"; r.appendChild(h("h4", null, "Curva di durata delle portate (EFAS)")); r.appendChild(g);
        const serie = [{ nome: "portata naturale", colore: "#1565c0", punti: du.map((x) => [x.g, x.nat]) }];
        if (du.some((x) => x.disp !== null)) serie.push({ nome: "disponibile (meno il deflusso ecologico)", colore: "#c62828", tratto: "6 3", punti: du.map((x) => [x.g, x.disp]) });
        if (du.some((x) => x.turb !== null)) serie.push({ nome: "turbinata", colore: "#2e7d32", tratto: "2 3", punti: du.map((x) => [x.g, x.turb]) });
        G.registra(g, (dest, mis) => graficoLinee(dest, mis, serie, { titolo: "Curva di durata", daZero: true, fx: (v) => `${num(v)} giorni`, fy: (v) => `${num(v, 3)} m³/s` }), { titolo: `Curva di durata di ${a.id}` });
      }
      const prod = mesiDi(ap, "energia_mwh"), de = mesiDi(ap, "de") || (alt.de && alt.de.mensile);
      if (prod || de) {
        const g = h("div", "grafico"); g.id = "grafico-mesi"; r.appendChild(h("h4", null, "Mese per mese: producibilità e deflusso ecologico")); r.appendChild(g);
        G.registra(g, (dest, mis) => graficoMesi(dest, mis, prod ? { nome: "producibilità (MWh)", valori: prod } : { nome: "deflusso ecologico (m³/s)", valori: de },
          prod && de ? { nome: "deflusso ecologico (m³/s)", valori: de, colore: "#c62828" } : null, { titolo: "Producibilità mensile" }), { titolo: `Mese per mese di ${a.id}` });
      }
    }
    const tu = ap.turbina;
    if (tu && typeof tu === "object") {
      const sc = tu.scelta || {};
      r.appendChild(R.tabella(["Turbina", ""], [["Indicata", sc.nome ? `${sc.nome}${sc.campo ? ` (${sc.campo})` : ""}` : "non scelta"],
        ["Altre possibili", (tu.alternative || []).map((x) => x.nome).join(", ") || "–"], ["Nota", tu.nota || sc.nota || "–"]]));
    }
    if (Array.isArray(ap.iter) && ap.iter.length) r.appendChild(h("h4", null, "Iter autorizzativo"));
    if (Array.isArray(ap.iter) && ap.iter.length) r.appendChild(R.tabella(["Passo", "Norma", "Quando", "Chi"], ap.iter.map((x) => [x.passo || "", x.norma || "", x.quando || "", x.chi || ""]), { titolo: "Iter autorizzativo" }));
    const rr = ap.registro_rischi;
    const righe = rr && Array.isArray(rr.righe) ? rr.righe : [];
    if (righe.length) r.appendChild(h("h4", null, "Registro dei rischi"));
    if (righe.length) r.appendChild(R.tabella(["Rischio", "Effetto", "Condizione per procedere", "Chi"], righe.map((x) => [x.rischio || "", x.effetto_testo || x.effetto || "", x.condizione || "", x.chi || ""]), { titolo: "Registro dei rischi" }));
    else if (rr && rr.nessuno) r.appendChild(h("p", null, rr.nessuno));
    if (ap.avvisi && ap.avvisi.length) { const ul = h("ul"); ap.avvisi.forEach((x) => ul.appendChild(h("li", null, x))); r.appendChild(ul); }
    if (ap.economia) r.appendChild(h("p", "aiuto", `Economia con i numeri dell'approfondimento: investimento ${num(ap.economia.investimento_eur)} €, ricavo ${num(ap.economia.ricavo_eur_anno)} €/anno (${ap.economia.fonte_ricavo}).`));
    r.appendChild(h("p", "aiuto", `${ap.nota || ""} La relazione PDF o Word con l'alternativa scelta contiene profilo, portate, deflusso ecologico, energia, turbina, iter e registro dei rischi.`));
  }

  // ---- relazione e CSV
  async function scaricaRelazione(formato) {
    if (!st.corpo) return;
    const b = $(formato === "docx" ? "scarica-relazione-docx" : "scarica-relazione"); b.disabled = true;
    messaggio("messaggio-relazione", `Preparo la relazione in ${formato === "docx" ? "Word" : "PDF"}…`);
    try {
      const corpoR = { ...st.corpo, parametri: { ...st.corpo.parametri, lettura: $("lettura").value }, ...(st.sel ? { alternativa_id: st.sel } : {}) };
      if (R.PROVA) { st.ultimaRelazione = corpoR; messaggio("messaggio-relazione", "Modo di prova: la relazione la prepara solo il server (nessun file scaricato)."); return; }
      const r = await fetch(`/api/idro/relazione?formato=${formato}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpoR) });
      valutazioniRimaste(r.headers.get("X-EuGEnio-Valutazioni"));
      if (!r.ok) { const d = await r.json().catch(() => null); throw new Error(erroreRisposta(r, d)); }
      const blob = await r.blob(), RP = window.EUGENIO_REPORT;
      const nome = (RP && RP.nomeDaIntestazione && RP.nomeDaIntestazione(r.headers.get("Content-Disposition"))) || `idroelettrico.${formato}`;
      R.scaricaBlob(blob, nome); messaggio("messaggio-relazione", `Download avviato: ${nome}.`);
    } catch (e) { messaggio("messaggio-relazione", `Relazione non preparata: ${e.message}.`, true); }
    finally { b.disabled = false; }
  }
  function scaricaCsv() {
    const d = st.esito; if (!d) return;
    const a = d.area || {};
    const righe = filtrate().map((x) => [x.id, x.tipo, TIPI[x.tipo] || "", x.fiume || "", x.presa ? x.presa[0] : null, x.presa ? x.presa[1] : null,
      x.restituzione ? x.restituzione[0] : null, x.restituzione ? x.restituzione[1] : null, x.salto_m, x.lunghezza_m, x.area_km2, x.q_media, x.q_progetto,
      x.potenza_kw, x.potenza_concessione_kw, x.energia_mwh, x.ore_equivalenti, x.classe || "", motivi(x), x.punteggio,
      x.economia ? x.economia.ricavo_eur_mwh : null, x.economia ? x.economia.fonte_ricavo : ""]);
    R.csv(`idroelettrico_${a.istat || a.cod_ac || a.tipo || "area"}.csv`, [{ titolo: `Opportunità idroelettriche – ${a.tipo === "cabina" ? `area convenzionale ${a.cod_ac}` : a.nome || a.tipo} – lettura ${d.parametri.lettura}`,
      intestazioni: ["id", "tipo", "tipo (nome)", "corso d'acqua", "presa lon", "presa lat", "restituzione lon", "restituzione lat", "salto m", "lunghezza m", "area drenata km²",
        "Q media m³/s", "Q progetto m³/s", "potenza kW", "potenza di concessione kW", "energia MWh/anno", "ore equivalenti", "classe", "motivi", "punteggio", "ricavo €/MWh", "fonte del ricavo"], righe }],
    ["Licenza: CC BY 4.0 (elaborazione EuGEnio). Portate: Contains modified Copernicus Emergency Management Service information. Quote: HR-DTM-5m CNR-IRPI (CC BY 4.0).",
      a.tipo === "cabina" ? `Area convenzionale: solo il codice ${a.cod_ac} (© GSE S.p.A. – CC BY-NC-SA 3.0 IT; ${R.GSE.NOTA_FILE}).` : "",
      "Ricavo: valore inserito dall'utente o tariffa di riferimento FER X (DM 18/06/2026), da verificare con il GSE. Nessun prezzo di mercato.",
      "Scouting preliminare e indicativo: non sostituisce misure, rilievi e pareri degli enti."].filter(Boolean));
  }

  // ================================================================== mappa
  function stratiIdro(m) {
    m.addSource("idro-area", { type: "geojson", data: vuota() });
    m.addLayer({ id: "idro-area-fondo", type: "fill", source: "idro-area", filter: ["!=", ["geometry-type"], "LineString"], paint: { "fill-color": COLORE_AREA, "fill-opacity": 0.08 } });
    m.addLayer({ id: "idro-area-alone", type: "line", source: "idro-area", paint: { "line-color": "#1a1a1a", "line-width": 4.5 } });
    m.addLayer({ id: "idro-area-linea", type: "line", source: "idro-area", paint: { "line-color": COLORE_AREA, "line-width": 2.2 } });
    m.addSource("idro-gse", { type: "geojson", data: vuota(), attribution: "Aree convenzionali: © GSE S.p.A. (CC BY-NC-SA 3.0 IT)" });
    m.addLayer({ id: "idro-gse-linea", type: "line", source: "idro-gse", paint: { "line-color": colore("--primario"), "line-width": 2.5, "line-dasharray": [3, 2] } });
    for (const id of ["rete", "sottesi", "canali_osm", "impianti", "impianti_osm"]) m.addSource(`idro-s-${id}`, { type: "geojson", data: vuota() });
    m.addLayer({ id: "idro-s-rete", type: "line", source: "idro-s-rete", layout: { visibility: "none" }, paint: { "line-color": COLORE_RETE,
      "line-width": ["interpolate", ["linear"], ["ln", ["+", 1, ["coalesce", ["get", "area_km2"], 2]]], 1, 0.8, 7, 5] } });
    m.addLayer({ id: "idro-s-canali_osm", type: "line", source: "idro-s-canali_osm", layout: { visibility: "none" }, paint: { "line-color": COLORI_IMPIANTI.canali_osm, "line-width": 2, "line-dasharray": [2, 1] } });
    m.addLayer({ id: "idro-s-sottesi", type: "line", source: "idro-s-sottesi", filter: ["!=", ["get", "condotta"], true], layout: { visibility: "none" }, paint: { "line-color": COLORE_SOTTESI, "line-width": 4, "line-opacity": 0.75 } });
    // condotte forzate delle centrali (dove la fonte le pubblica): stesso colore, tratteggio sottile
    m.addLayer({ id: "idro-s-condotte", type: "line", source: "idro-s-sottesi", filter: ["==", ["get", "condotta"], true], layout: { visibility: "none" }, paint: { "line-color": COLORE_SOTTESI, "line-width": 2, "line-dasharray": [1.5, 1.5] } });
    for (const id of ["impianti", "impianti_osm"]) m.addLayer({ id: `idro-s-${id}`, type: "circle", source: `idro-s-${id}`, layout: { visibility: "none" }, paint: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 3.5, 14, 7], "circle-color": COLORI_IMPIANTI[id], "circle-stroke-color": "#fff", "circle-stroke-width": 1.2 } });
    m.addSource("idro-alt", { type: "geojson", data: vuota() });
    const colClasse = ["match", ["get", "classe"], ...Object.entries(COLORI_CLASSI).flat(), "#757575"];
    const spessore = ["interpolate", ["linear"], ["get", "potenza_kw"], 0, 2, 200, 4, 1000, 7, 5000, 10];
    m.addLayer({ id: "idro-alt-alone", type: "line", source: "idro-alt", filter: ["==", ["geometry-type"], "LineString"], paint: { "line-color": "#ffffff", "line-opacity": 0.8, "line-width": ["+", 3, spessore] } });
    m.addLayer({ id: "idro-alt-linea", type: "line", source: "idro-alt", filter: ["==", ["geometry-type"], "LineString"], paint: { "line-color": colClasse, "line-width": spessore } });
    m.addLayer({ id: "idro-alt-presa", type: "circle", source: "idro-alt", filter: ["==", ["geometry-type"], "Point"], paint: { "circle-color": colClasse,
      "circle-radius": ["case", ["get", "scelta"], 9, ["interpolate", ["linear"], ["get", "potenza_kw"], 0, 4, 1000, 7, 5000, 9]], "circle-stroke-color": ["case", ["get", "scelta"], "#111111", "#ffffff"], "circle-stroke-width": ["case", ["get", "scelta"], 3, 1.5] } });
    m.addSource("idro-cabina", { type: "geojson", data: vuota(), attribution: "Cabine primarie: © contributori OpenStreetMap (ODbL 1.0)" });
    m.addLayer({ id: "idro-cabina", type: "circle", source: "idro-cabina", paint: { "circle-radius": 8, "circle-color": COLORE_CABINA, "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
    m.addSource("idro-disegno", { type: "geojson", data: vuota() });
    m.addLayer({ id: "idro-disegno-linea", type: "line", source: "idro-disegno", filter: ["!=", ["geometry-type"], "Point"], paint: { "line-color": COLORE_DISEGNO, "line-width": 2.5, "line-dasharray": [2, 1] } });
    m.addLayer({ id: "idro-disegno-punti", type: "circle", source: "idro-disegno", filter: ["==", ["geometry-type"], "Point"], paint: { "circle-radius": 5, "circle-color": COLORE_DISEGNO, "circle-stroke-color": "#fff", "circle-stroke-width": 1.5 } });
    R.suggerimento(m, () => ["idro-alt-presa", "idro-alt-linea", "idro-s-impianti", "idro-s-impianti_osm", "idro-s-rete", "idro-s-canali_osm", "idro-s-sottesi", "idro-s-condotte", "idro-cabina"], (f) => {
      const p = f.properties || {};
      if (f.layer.id.startsWith("idro-alt")) return { titolo: `Alternativa ${p.id}`, righe: [`${TIPI[p.tipo] || p.tipo}, classe ${p.classe}`, `salto ${num(+p.salto_m, 1)} m, ${kw(+p.potenza_kw)}`] };
      if (f.layer.id === "idro-s-rete") return { titolo: p.nome || "corso d'acqua senza nome", righe: [`area drenata ${num(+p.area_km2, 1)} km²`, "Rete EuGEnio da HR-DTM-5m (CC BY 4.0)"], cursore: false };
      if (f.layer.id === "idro-s-condotte") return { titolo: "Condotta", righe: [p.impianto || "", p.lunghezza_m ? `${num(+p.lunghezza_m, 0)} m` : ""].filter(Boolean), cursore: false };
      if (f.layer.id === "idro-s-sottesi") return { titolo: "Tratto sotteso", righe: [p.impianto || "", p.stato || ""], cursore: false };
      if (f.layer.id === "idro-s-canali_osm") return { titolo: p.nome || "Canale", righe: ["© contributori OpenStreetMap (ODbL 1.0)"], cursore: false };
      if (f.layer.id === "idro-cabina") return { titolo: `Cabina primaria ${p.nome || ""}`, righe: [`area GSE (solo codice) ${p.area_gse || "–"}`, "© contributori OpenStreetMap (ODbL 1.0)"], cursore: false };
      return { titolo: p.nome || "Impianto", righe: [[p.tipo, p.potenza_mw ? `${num(+p.potenza_mw, 2)} MW` : ""].filter(Boolean).join(", "), f.layer.id.endsWith("osm") ? "© contributori OpenStreetMap (ODbL 1.0)" : "JRC, GEM, IAR-HP, PoliMi, RSE, Arpae Emilia-Romagna, catasti regionali (licenze aperte)"], cursore: false };
    });
    document.addEventListener("eugenio:aspetto", () => m.setPaintProperty("idro-gse-linea", "line-color", colore("--primario")));
  }
  function disegna() {
    const m = st.m; if (!m || !m.getSource("idro-area")) return;
    const a = st.area, vis = $("strato-area").checked;
    const geo = !a || !vis ? null : a.tipo === "cabina" ? null : a.tipo === "fiume" ? a.linea : a.geometria;
    m.getSource("idro-area").setData(geo ? { type: "Feature", properties: {}, geometry: geo } : vuota());
    m.getSource("idro-gse").setData(vis && st.gse && a && a.tipo === "cabina" ? st.gse : vuota());
    const ag = $("attribuzione-gse"); ag.hidden = !(st.gse && a && a.tipo === "cabina");
    ag.textContent = ag.hidden ? "" : `${R.ATTR.gse} (${R.GSE.SCHEDA}); area semplificata, letta dal tuo browser: va al server solo per il calcolo e non entra nelle immagini, nella relazione né nel collegamento (solo il codice).`;
    const p = st.disegno, fs = p.map((c) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } }));
    if (p.length > 1) fs.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: p } });
    m.getSource("idro-disegno").setData({ type: "FeatureCollection", features: st.chiuso ? [] : fs });
    const alt = $("strato-alternative").checked ? filtrate() : [];
    m.getSource("idro-alt").setData({ type: "FeatureCollection", features: alt.flatMap((x) => {
      const pr = { id: x.id, tipo: x.tipo, classe: x.classe || "", potenza_kw: +x.potenza_kw || 0, salto_m: +x.salto_m || 0, scelta: x.id === st.sel };
      return [...(x.tracciato ? [{ type: "Feature", properties: pr, geometry: x.tracciato }] : []), ...(x.presa ? [{ type: "Feature", properties: pr, geometry: { type: "Point", coordinates: x.presa } }] : [])];
    }) });
    const s = altSel(), c = s && s.rete && Number.isFinite(+s.rete.lon) && !vuoto(s.rete.lon) ? s.rete : null;
    m.getSource("idro-cabina").setData(c && $("strato-cabina").checked ? { type: "Feature", properties: { nome: c.nome, area_gse: c.area_gse }, geometry: { type: "Point", coordinates: [+c.lon, +c.lat] } } : vuota());
    legenda();
  }
  function legenda() {
    const l = $("legenda-idro"); l.innerHTML = "";
    const voce = (col, t) => { const v = h("span", "voce-legenda"), c = h("span", "campione"); c.style.background = col; v.append(c, ` ${t}`); l.appendChild(v); };
    if (st.area) voce(COLORE_AREA, "area dello scouting");
    if (st.esito && $("strato-alternative").checked) { for (const [k, c] of Object.entries(COLORI_CLASSI)) voce(c, `alternativa ${k}`); l.appendChild(h("span", "voce-legenda", "spessore = potenza")); }
    if ($("strato-rete").checked) voce(COLORE_RETE, "rete dei fiumi (spessore = area drenata)");
    if ($("strato-impianti").checked) voce(COLORI_IMPIANTI.impianti, "impianti esistenti (JRC, GEM, IAR-HP, PoliMi, RSE, Arpae ER, catasti regionali)");
    if ($("strato-osm").checked) voce(COLORI_IMPIANTI.impianti_osm, "impianti, sbarramenti e mulini (OpenStreetMap)");
    if ($("strato-canali").checked) voce(COLORI_IMPIANTI.canali_osm, "canali (OpenStreetMap)");
    if ($("strato-sottesi").checked) voce(COLORE_SOTTESI, "tratti sottesi (tratteggio: condotte)");
    if (altSel() && $("strato-cabina").checked) voce(COLORE_CABINA, "cabina primaria dell'alternativa");
  }
  const CASELLE = { rete: "strato-rete", impianti: "strato-impianti", impianti_osm: "strato-osm", canali_osm: "strato-canali", sottesi: "strato-sottesi" };
  let giroStrati = 0;
  async function stratiServer() {
    const m = st.m; if (!m || !m.getSource("idro-area")) return;
    const mio = ++giroStrati, z = m.getZoom(), b = m.getBounds();
    const bb = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map((x) => Math.round(x * 1e4) / 1e4);
    const nota = [];
    for (const [id, casella] of Object.entries(CASELLE)) {
      const acceso = $(casella).checked;
      m.setLayoutProperty(`idro-s-${id}`, "visibility", acceso && z >= ZOOM_STRATI ? "visible" : "none");
      if (id === "sottesi") m.setLayoutProperty("idro-s-condotte", "visibility", acceso && z >= ZOOM_STRATI ? "visible" : "none");
      if (!acceso) continue;
      if (z < ZOOM_STRATI) { nota.push("avvicinati (zoom 11) per vedere rete, impianti, canali e tratti sottesi"); continue; }
      const k = `${id}|${bb.join(",")}`;
      try {
        let gj = st.caricati.get(k);
        if (!gj) { gj = await api(`/api/idro/strati?id=${id}&bbox=${bb.join(",")}`); st.caricati.set(k, gj); if (st.caricati.size > 60) st.caricati.delete(st.caricati.keys().next().value); }
        if (mio !== giroStrati) return;
        m.getSource(`idro-s-${id}`).setData(gj);
        if (gj.troppi) nota.push(`${gj.nome || id}: troppi elementi, avvicinati`);
        else if (gj.disponibile === false) nota.push(`${gj.nome || id}: archivio non ancora sul server`);
      } catch (e) { nota.push(`${id}: ${e.message}`); }
    }
    if (mio === giroStrati) messaggio("messaggio-dettaglio", [...new Set(nota)].join("; "));
    legenda();
  }
  function primoSopra(m) { const l = m.getStyle().layers.find((x) => !["sfondo", "contesto", "ortofoto"].includes(x.id)); return l ? l.id : undefined; }
  async function mappa() {
    const m = new ml.Map({ container: "mappa-idro", bounds: [[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], fitBoundsOptions: { padding: 10 },
      maxZoom: 19, minZoom: 4, attributionControl: false, canvasContextAttributes: { preserveDrawingBuffer: true },
      style: { version: 8, sources: {}, layers: [{ id: "sfondo", type: "background", paint: { "background-color": colore("--carta") } }] } });
    st.m = m;
    if (window.EUGENIO_LIMITI) window.EUGENIO_LIMITI.collega(m);
    m.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new ml.ScaleControl({ unit: "metric" }), "bottom-left");
    m.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
    await new Promise((ok) => m.on("load", ok));
    m.resize();
    document.addEventListener("eugenio:ridimensiona", () => m.resize());
    document.addEventListener("eugenio:aspetto", () => m.setPaintProperty("sfondo", "background-color", colore("--carta")));
    if (window.pmtiles) { const proto = new window.pmtiles.Protocol(); ml.addProtocol("pmtiles", proto.tile); }
    if (window.EUGENIO_RIGHELLO) st.righello = window.EUGENIO_RIGHELLO.aggiungi(m, { dove: $("posto-righello") });
    if (window.EUGENIO_SPOSTA && $("sposta-ortofoto")) st.sposta = window.EUGENIO_SPOSTA.crea($("sposta-ortofoto"), { pagina: "idro", suCambio: spostaTessere });
    try { await C.aggiungi(m, { clic: false }); } catch { /* confini non disponibili */ }
    stratiIdro(m);
    if (window.EUGENIO_STRATI) { try { st.strati = await window.EUGENIO_STRATI.aggiungi(m, { caselle: $("caselle-strati"), legenda: $("legenda-strati"), sotto: () => primoSopra(m) }); } catch { /* niente */ } }
    $("caselle-strati").addEventListener("change", aggiornaSposta);
    await ortofoto(m);
    if (window.EUGENIO_ESPORTA) window.EUGENIO_ESPORTA.pulsanti($("scarica-dettaglio"), m, () => opzioniImmagine(m), $("messaggio-dettaglio"));
    m.on("click", clicMappa);
    m.on("dblclick", (e) => { if ((st.modo === "fiume" || st.modo === "poligono") && !st.chiuso && st.disegno.length >= (st.modo === "fiume" ? 2 : 3)) { e.preventDefault(); chiudiDisegno(); } });
    m.on("moveend", stratiServer);
    if (st.modo === "fiume" || st.modo === "poligono") m.doubleClickZoom.disable();
    disegna();
    if (st.area) { const g = st.area.geometria || st.area.linea, bb = riquadro(g); m.fitBounds([[bb[0], bb[1]], [bb[2], bb[3]]], { padding: 30, maxZoom: 14, duration: 0 }); }
  }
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
    } catch { $("attribuzione-ortofoto").textContent = "Il servizio delle ortofoto non risponde: restano i confini, l'area e gli esiti."; return; }
    st.contesto = st.fonti.find((f) => f.id === CONTESTO) || null;
    if (st.contesto) { m.addSource("contesto", sorgente(st.contesto)); m.addLayer({ id: "contesto", type: "raster", source: "contesto", paint: { "raster-opacity": 0.95 } }, primoSopra(m)); }
    $("fonte-dettaglio").addEventListener("change", (e) => { st.manuale = true; scegliFonte(e.target.value); });
    await elencoFonti();
    m.on("moveend", elencoFonti);
  }
  let giroFonti = 0;
  async function elencoFonti() {
    const m = st.m, mio = ++giroFonti, c = m.getCenter();
    let qui;
    try { qui = C.fontiNelPunto ? await C.fontiNelPunto(st.fonti, c.lng, c.lat) : st.fonti; } catch { qui = st.fonti; }
    if (mio !== giroFonti) return;
    const sel = $("fonte-dettaglio"); sel.innerHTML = "";
    qui.forEach((f) => { const o = h("option", null, `${f.nome}${f.copia ? "" : " (solo consultazione)"}`); o.value = f.id; sel.appendChild(o); });
    const n = h("option", null, "nessuna ortofoto"); n.value = ""; sel.appendChild(n);
    if (st.manuale && st.fonte && !qui.some((f) => f.id === st.fonte.id)) st.manuale = false;
    // (20/12/2026, Bardi) le fonti che il server dichiara vuote qui (X-Ortofoto-Vuota: la RER 2023-24 non ha immagini
    // nella val Ceno) non si scelgono da sole: prima si vedeva solo il contesto Sentinel-2, sfocato. Come ortofoto.js.
    const migliore = qui.find((f) => f.id !== CONTESTO && !st.vuote.has(zonaVuota(f, c))) || qui[0] || null;
    if (!st.manuale && (migliore ? migliore.id : "") !== (st.fonte ? st.fonte.id : "")) scegliFonte(migliore ? migliore.id : "");
    sel.value = st.fonte ? st.fonte.id : "";
    if (!st.manuale && st.fonte) provaVuota(st.fonte);
  }
  const zonaVuota = (f, c) => { const n = 2 ** 12; return `${f.id}@${Math.floor((c.lng + 180) / 360 * n)}_${Math.floor((1 - Math.asinh(Math.tan(c.lat * Math.PI / 180)) / Math.PI) / 2 * n)}`; };
  st.vuote = new Set(); st.provate = new Set();
  async function provaVuota(f) {
    const m = st.m, c = m.getCenter(), k = zonaVuota(f, c);
    if (!f.tessere || f.pmtiles || f.id === CONTESTO || st.provate.has(k)) return;
    st.provate.add(k);
    const z = Math.max(f.zoom[0], Math.min(f.zoom[1], Math.floor(Math.max(m.getZoom(), 14)))), n = 2 ** z;
    const x = Math.floor((c.lng + 180) / 360 * n), y = Math.floor((1 - Math.asinh(Math.tan(c.lat * Math.PI / 180)) / Math.PI) / 2 * n);
    try {
      const r = await fetch(location.origin + f.tessere.replace("{z}", z).replace("{x}", x).replace("{y}", y));
      if (r.ok && r.headers.get("X-Ortofoto-Vuota") === "1") {
        st.vuote.add(k);
        if (!st.manuale && st.fonte && st.fonte.id === f.id) await elencoFonti();
      }
    } catch { /* resta la fonte scelta */ }
  }
  function scegliFonte(id) {
    const m = st.m, f = st.fonti.find((x) => x.id === id) || null;
    if (m.getLayer("ortofoto")) m.removeLayer("ortofoto");
    if (m.getSource("ortofoto")) m.removeSource("ortofoto");
    st.fonte = f;
    if (f && f.id !== CONTESTO) { m.addSource("ortofoto", sorgente(f, true)); m.addLayer({ id: "ortofoto", type: "raster", source: "ortofoto" }, primoSopra(m)); }
    aggiornaSposta();
    const a = $("attribuzione-ortofoto"); a.innerHTML = "";
    if (!f) a.textContent = st.contesto ? `Nessuna ortofoto: sotto si vede il contesto ${st.contesto.citazione} (${st.contesto.licenza}).` : "Nessuna ortofoto.";
    else { a.append("Ortofoto: ", f.citazione, " – licenza "); const l = h("a", null, f.licenza); l.href = f.scheda; a.appendChild(l); a.append(f.copia ? "." : ". Solo consultazione dal vivo: non entra nelle immagini scaricate."); }
  }
  function aggiornaSposta() { const s = st.strati && st.strati.stato; if (st.sposta) st.sposta.fonte(st.fonte, { vettori: !!(s && (s.particelle || s.edifici)) }); }
  function spostaTessere() { const src = st.m && st.m.getSource("ortofoto"), f = st.fonte; if (src && f && !f.pmtiles && src.setTiles) src.setTiles([tessere(f, true)]); }
  function opzioniImmagine(m) {
    const righe = [], f = st.fonte;
    if (f && !f.copia) return `«${f.nome}» è solo in consultazione dal vivo: per scaricare l'immagine scegli un'altra ortofoto.`;
    if (f) righe.push(`Ortofoto: ${f.citazione} – licenza ${f.licenza} (${f.scheda}).`);
    if (st.strati) righe.push(...st.strati.righe());
    if (st.esito) righe.push("Alternative (colore = classe, spessore = potenza): elaborazione EuGEnio, CC BY 4.0; portate: Contains modified Copernicus Emergency Management Service information.");
    if ($("strato-rete").checked) righe.push("Rete dei fiumi: elaborazione EuGEnio da HR-DTM-5m (CNR-IRPI, CC BY 4.0) e HydroBASINS.");
    if ($("strato-impianti").checked) righe.push("Impianti esistenti: JRC, Global Energy Monitor, IAR-HP, PoliMi, RSE, Arpae Emilia-Romagna (CC BY 4.0); catasti delle derivazioni di Bolzano e Milano (CC0 1.0), Trento, Liguria, Piemonte, Toscana, Calabria (CC BY 4.0), Veneto e Friuli Venezia Giulia (IODL 2.0).");
    if ($("strato-sottesi").checked) righe.push("Tratti sottesi: elaborazione EuGEnio; condotte: Arpae Emilia-Romagna (CC BY 4.0).");
    if ($("strato-osm").checked || $("strato-canali").checked) righe.push("Impianti, sbarramenti, mulini e canali: © contributori OpenStreetMap (ODbL 1.0).");
    if (altSel() && $("strato-cabina").checked) righe.push("Cabina primaria: posizione © contributori OpenStreetMap (ODbL 1.0).");
    righe.push(`${R.ATTR.confini}. Mappa: MapLibre GL JS (BSD-3).`);
    if (R.PROVA) righe.unshift("ATTENZIONE: DATI SINTETICI DI PROVA (?prova=1), non reali.");
    // l'area convenzionale del GSE non entra nell'immagine (licenza CC BY-NC-SA)
    const accesa = m.getLayoutProperty("idro-gse-linea", "visibility") !== "none";
    m.setLayoutProperty("idro-gse-linea", "visibility", "none");
    if (st.gse) righe.push("L'area convenzionale del GSE non entra nell'immagine (licenza CC BY-NC-SA).");
    const c = m.getCenter();
    return { titolo: `Opportunità idroelettriche – ${c.lat.toFixed(5)} N, ${c.lng.toFixed(5)} E`, righe, nome: `idroelettrico_${new Date().toISOString().slice(0, 10)}`,
      dopo: () => { if (accesa) m.setLayoutProperty("idro-gse-linea", "visibility", "visible"); } };
  }

  // ================================================================== collegamento a questa simulazione
  // tipo=comune|cabina|fiume|poligono, comune=<ISTAT>, cod=<COD_AC> (solo il codice: il poligono si rilegge dal GSE),
  // lin= / pol= vertici «lon,lat;lon,lat» (5 decimali, disegnati dall'utente), alt=<id>, tipi=ABF, classe=, pot=sotto|ns
  // (scheda della potenza; senza = «≥ P_min»), calcolato=1;
  // i parametri con data-collegamento nei campi (lettura, hmin, pmin, eta, giorni, minimo, lmax, eco, costo, ricavo, fascia)
  function aggiornaCollegamento() { if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }
  const vertici = (cs) => cs.map((c) => `${c[0]},${c[1]}`).join(";");
  const daVertici = (t) => String(t || "").split(";").map((x) => x.split(",").map(Number)).filter((c) => c.length === 2 && c.every(Number.isFinite));
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi: ["tipo", "comune", "cod", "lin", "pol", "alt", "tipi", "classe", "pot", "calcolato"], principali: ["tipo", "comune", "cod"], regione: false,
    pronto: () => st.pronto,
    leggi: () => {
      if (!st.pronto) return null;
      const a = st.area;
      return { tipo: st.modo, comune: a && a.tipo === "comune" ? a.comune : null, cod: a && a.tipo === "cabina" ? a.cod_ac : null,
        lin: a && a.tipo === "fiume" ? vertici(a.linea.coordinates) : null, pol: a && a.tipo === "poligono" ? vertici(a.geometria.coordinates[0].slice(0, -1)) : null,
        alt: st.sel, tipi: st.tipi.size === 6 ? null : [...st.tipi].sort().join("") || "-", classe: st.classe || null, pot: st.pot === "sopra" ? null : st.pot,
        calcolato: st.esito && !$("scarica-relazione").disabled ? "1" : null };
    },
    applica: async (q) => {
      const tipo = q.get("tipo");
      if (tipo && ["comune", "cabina", "fiume", "poligono"].includes(tipo)) scegliModo(tipo);
      if (q.get("tipi")) st.tipi = new Set(q.get("tipi").split("").filter((x) => TIPI[x]));
      if (q.get("classe")) st.classe = q.get("classe");
      if (["sotto", "ns"].includes(q.get("pot"))) st.pot = q.get("pot");
      st.selDaCollegamento = q.get("alt") || null;
      if (tipo === "comune" && q.get("comune")) { $("comune").value = q.get("comune"); await trovaComune(); }
      else if (tipo === "cabina" && q.get("cod")) { $("cod-ac").value = q.get("cod"); await trovaCabina(q.get("cod")); }
      else if ((tipo === "fiume" && q.get("lin")) || (tipo === "poligono" && q.get("pol"))) { st.disegno = daVertici(q.get(tipo === "fiume" ? "lin" : "pol")); chiudiDisegno(); }
      if (q.get("calcolato") === "1" && st.area) await analizza();
    },
  });

  // ================================================================== avvio
  for (const x of ["comune", "cabina", "fiume", "poligono"]) $(`modo-${x}`).addEventListener("click", () => scegliModo(x));
  $("trova-comune").addEventListener("click", trovaComune);
  $("comune").addEventListener("change", () => { if (codiceComune($("comune").value)) trovaComune(); });
  $("trova-cabina").addEventListener("click", () => { const v = $("cod-ac").value.trim(); if (/^[A-Za-z0-9_-]{3,20}$/.test(v)) trovaCabina(v); else messaggio("messaggio-area", "Codice COD_AC non valido.", true); });
  for (const id of ["fine-fiume", "fine-poligono"]) $(id).addEventListener("click", chiudiDisegno);
  $("cancella-area").addEventListener("click", svuotaArea);
  $("analizza").addEventListener("click", analizza);
  $("lettura").addEventListener("change", () => { st.letturaScelta = true; if (st.esito) messaggio("messaggio-analisi", "Lettura cambiata: premi «Analizza» per rifare le classi (non conta come uno scouting nuovo)."); });
  $("economia-attiva").addEventListener("change", () => { $("campi-economia").hidden = !$("economia-attiva").checked; invalida(); });
  for (const id of [...Object.values(CAMPI_PAR), "costo-kw", "ricavo-mwh"]) $(id).addEventListener("change", invalida);
  $("scarica-relazione").addEventListener("click", () => scaricaRelazione("pdf"));
  $("scarica-relazione-docx").addEventListener("click", () => scaricaRelazione("docx"));
  $("scarica-csv").addEventListener("click", scaricaCsv);
  for (const id of ["strato-area", "strato-alternative", "strato-cabina"]) $(id).addEventListener("change", disegna);
  for (const id of Object.values(CASELLE)) $(id).addEventListener("change", stratiServer);
  $("campi-economia").hidden = !$("economia-attiva").checked;
  scegliModo("comune");
  esiti();
  comuni();
  (async () => {
    try { st.info = await api("/api/idro/info"); } catch { st.info = null; }
    predefiniti({ ...PREDEFINITI, ...((st.info && st.info.parametri) || {}) });
    notaFerX(st.info);
    if (st.info && st.info.disponibile === false) messaggio("messaggio-analisi", "Il motore delle opportunità idroelettriche non è ancora installato su questo server.", true);
    if (st.info && st.info.area_max_km2) $("nota-area-max").textContent = `${num(st.info.area_max_km2)} km²`;
  })();
  mappa().catch((e) => messaggio("messaggio-dettaglio", `Mappa non disponibile: ${e.message}`, true)).finally(() => { st.pronto = true; });
  window.EUGENIO_IDRO = { st, analizza, corpo, scegli, approfondisci, trovaComune, trovaCabina, vaiAllaScheda };
})();
