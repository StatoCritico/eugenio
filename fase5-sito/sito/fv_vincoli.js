"use strict";
// Fotovoltaico › «Valutazione vincoli per fotovoltaico a terra» (fv-vincoli.html, fase 18, 30/11/2026; contratto in
// fase18-fv-vincoli/CONTRATTO.md). Struttura e mappa come «CER – Sviluppo impianti FV» (fv_cer.js).
//
//  1. terreno: righe di dati catastali (comune con ricerca, sezione, foglio, particella; «+ aggiungi particella») lette con
//     GET /api/fv-vincoli/particella, oppure «Scegli sulla mappa»: clic = la particella che contiene il punto
//     (GET /api/fv-vincoli/particella/punto), Maiuscolo + clic = la aggiunge; più particelle = un solo terreno;
//  2. impianto: potenza di riferimento (kWp o MWp), casella CER attiva SOLO sotto 1 MWp (sopra spenta e disabilitata, con la
//     spiegazione), agrivoltaico, lettura dei vincoli «norma» / «prudente» (V1: predefinita «prudente»; l'analisi le calcola
//     tutte e due, il menu cambia gli esiti senza rifarla), fasce del cumulo in km scritte dall'utente (predefinite 1, 3, 5,
//     10, 20; al più 8 e 50 km); parametri modificabili: margine dai confini (5 m), pezzo minimo utile (V7: vuoto = 20 %
//     della superficie necessaria, almeno 2.000 m²), soglie di pendenza delle due letture (20 % e 15 %), casella «Considera
//     i SIN aree idonee» (predefinita sì; Paolo 30/11 ore 21:38);
//  3. «Analizza» → POST /api/fv-vincoli/analisi; esiti in tre blocchi come le tre domande del webinar: «Si può fare?» (aree
//     idonee, in evidenza con la CER insieme all'area convenzionale del GSE letta DAL BROWSER come in rete.js: poligono solo
//     sulla mappa, al server e nei file solo il codice; area utile nei due scenari FV a terra / agrivoltaico; tabella per
//     particella), «Dove sono i vincoli?» (gruppi con i semafori), «Cosa c'è intorno?» (impianti esistenti per fascia, OSM
//     e TZ-SAM sommati senza doppioni; cabina primaria più vicina; producibilità); poi le verifiche NON fatte e le fonti.
//     «Scarica la relazione (PDF)» e, dall'08/12/2026, «(Word)» → POST /api/fv-vincoli/relazione?formato=pdf|docx con lo stesso corpo (e la lettura scelta);
//     «Scarica i numeri (CSV)» con la licenza scritta nel file (CC BY 4.0, CC BY-SA 4.0 solo se alluvioni ISPRA o IFFI
//     trovano qualcosa, D16; con numeri TZ-SAM «CC BY 4.0*» e la nota CC BY-NC) e la concorrenza (D4: solo numeri aggregati);
//     «Scarica l'area utile (GeoJSON)» solo se nessuno strato a licenza chiusa la taglia (V3). Classi delle aree idonee
//     con testi e colori distinti (V4).
// Mappa: ortofoto, particelle catastali (strati_gl.js), strati «mostrabili» dei vincoli (/api/fv-vincoli/strati), area utile
// (solo se nessuno strato a licenza chiusa la taglia), cerchi delle fasce, impianti FV esistenti OSM e TZ-SAM come strati
// accendibili distinti (POST /api/fv-vincoli/impianti, cerchio della fascia più lontana; TZ-SAM con nota NC e modifiche), altri
// impianti da fonti rinnovabili di Global Energy Monitor (POST /api/fv-vincoli/impianti-gem, cerchi colorati per fonte), cabina primaria più vicina, righello. Collegamento
// salvabile: solo dati catastali e opzioni (mai file).
// Con ?prova=1 niente server: risposte SINTETICHE generate qui (e dati di rete sintetici di rete.js), dichiarate in pagina.
// Tappa 5 (01/12/2026), strumenti dell'analista: riquadro «Personalizza» (effetto per gruppo o strato rispetto alla lettura:
// `effetti_utente` nel corpo, `eu=id.e~id.c` nel collegamento; decisione di Paolo del 02/12/2026, D17: gli effetti imposti
// dalla legge non si allentano, lucchetto con la norma, opzioni sotto il minimo di legge spente; il server ignora o riduce le
// scelte sotto la legge con un avviso), riquadro «In breve» con le risposte alle tre domande, tabella
// delle scelte dell'analista, area utile in GeoJSON per scenario (spiegazione quando non si può), confronto tra al più 5
// analisi della sessione (in memoria) con l'appendice «Confronto» nel PDF a richiesta.
// (sessione = finché la pagina è aperta: niente archivi del browser)
(function () {
  const $ = (id) => document.getElementById(id);
  const R = window.EUGENIO_RETE, C = window.EUGENIO_CONFINI;
  if (!$("mappa-dettaglio") || !window.maplibregl || !R || !C) return;
  const ml = window.maplibregl;
  const LIMITE_CER_KWP = 1000, ZOOM_VINCOLI = 12, CONTESTO = "s2cloudless2016";
  const COLORE_TERRENO = "#ffd400", COLORE_UTILE = "#2e9d4f", COLORE_RAGGIO = "#7b1fa2", COLORE_CABINA = "#6a1b9a", COLORE_ESCLUSA = "#d32f2f";
  // altri impianti da fonti rinnovabili di Global Energy Monitor (06/12/2026): punti colorati per fonte, bordo scuro se in progetto
  const GEM = { id: "gem_impianti", casella: "strato-gem", attribuzione: "Global Energy Monitor (CC BY 4.0)",
    colori: { eolico: "#1e88e5", idro: "#00897b", bio: "#7cb342", geo: "#8d6e63", fv: "#f9a825" },
    nomi: { eolico: "eolico", idro: "idroelettrico", bio: "bioenergia", geo: "geotermia", fv: "FV in progetto (≥ 20 MW)" } };
  const IMPIANTI = [{ id: "impianti_fv_osm", fonte: "osm", casella: "strato-osm", colore: "#f08a00", sigla: "OSM", attribuzione: "© contributori OpenStreetMap (ODbL 1.0)" },
    { id: "impianti_fv_tzsam", fonte: "tzsam", casella: "strato-tzsam", colore: "#d81b60", sigla: "TZ-SAM", attribuzione: "TZ-SAM © TransitionZero (CC BY-NC 4.0, uso non commerciale)" }];
  const FASCE_PREDEFINITE = [1, 3, 5, 10, 20], FASCE_MAX_KM = 50, FASCE_MAX_N = 8;
  const SCENARI = { terra: "FV a terra", agrivoltaico: "agrivoltaico" };
  const COLORI_VINCOLI = ["#c62828", "#7b1fa2", "#1565c0", "#00838f", "#6d4c41", "#ad1457", "#2e7d32", "#ef6c00"];
  const SEMAFORI = { rosso: "#d32f2f", arancione: "#f08a00", giallo: "#f5c400", verde: "#2e9d4f", grigio: "#9a9a9a" };
  // tappa 5: effetti che l'utente può scegliere, forma compatta del collegamento, confronto tra analisi
  const EFFETTI_UTENTE = ["esclude", "condiziona", "segnala"], SIGLE = { esclude: "e", condiziona: "c", segnala: "s" };
  const DA_SIGLA = { e: "esclude", c: "condiziona", s: "segnala" };
  const CONFRONTO_MAX = 5;
  const NOMI_GRUPPI = { ambiente: "Ambiente", paesaggio: "Paesaggio", beni_culturali: "Beni culturali", rischi: "Rischi naturali", suolo: "Suolo e uso agricolo",
    idonee: "Aree idonee", cumulo: "Impianti esistenti e cumulo", rete: "Rete elettrica", sole: "Sole e producibilità" };
  const NOMI_SEMAFORI = { rosso: "esclude parte del terreno", giallo: "condizioni o verifiche", verde: "nessuna interferenza", grigio: "dati non ancora disponibili" };
  const ESITI = { interferenza: "interferisce", fascia: "nella fascia di rispetto", vicino: "vicino", nessuna: "nessuna interferenza", non_disponibile: "dato non ancora disponibile" };
  const EFFETTI = { esclude: "esclude", condiziona: "condiziona", segnala: "da verificare", idonea: "area idonea", informa: "informativo" };
  // V4 (Paolo 30/11 ore 21:31): cinque classi con testi e colori distinti (stile.css, .classe-idonee-*; gli stessi nel PDF)
  const CLASSI = { idonea: "idonea", non_idonea: "non idonea", ordinaria: "ordinaria (né idonea né non idonea)", da_verificare: "da verificare (dati mancanti o norma incerta)",
    idonea_da_confermare: "idonea, da confermare (fonte non ufficiale o dipendente dal piano comunale: effetti al condizionale)" };
  const PENDENZA = { norma: 20, prudente: 15 };
  // 10/12/2026 (richiesta di Paolo): esiti della scheda riassuntiva per tema, con le classi e i colori delle aree idonee
  const COLORI_PENDENZA = ["#1b5e20", "#2e7d32", "#33691e", "#5d6400", "#7a5200", "#8a4b00"];   // fasce sotto la soglia: testo bianco leggibile
  const CLASSI_SCHEDA = { idonea: "idonea", idonea_da_confermare: "idonea da confermare", da_verificare: "da verificare", non_idonea: "non idonea", ordinaria: "ordinaria" };
  const GIUDIZI = { "fattibile": "verde", "fattibile con condizioni": "giallo", "da verificare": "blu", "critico": "arancione", "non fattibile": "rosso" };
  // verifiche che il controllo NON fa (le stesse di fv_vincoli.analisi.VERIFICHE_NON_FATTE): sempre in pagina
  const VERIFICHE = [{ voce: "Destinazione urbanistica", come: "certificato di destinazione urbanistica (CDU) e norme del piano comunale", chi: "Comune" },
    { voce: "Usi civici", come: "quasi mai cartografati: chiederli subito", chi: "Comune e Regione" },
    { voce: "Linee elettriche di media e bassa tensione (MT/BT)", come: "tracciati e fasce non aperti", chi: "gestore della rete di distribuzione" },
    { voce: "Gasdotti", come: "tracciati e fasce di rispetto non aperti", chi: "gestore della rete del gas" },
    { voce: "Acquedotti e fognature", come: "tracciati e fasce non aperti", chi: "gestore del servizio idrico" }];
  const vuota = () => ({ type: "FeatureCollection", features: [] });
  const colore = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  const num = (x, d = 0) => (x === null || x === undefined || !Number.isFinite(+x) ? "–" : window.EUGENIO_NUMERI.formato(+x, d));
  const kw = (x) => (+x >= 1000 ? `${num(x / 1000, 2)} MWp` : `${num(x)} kWp`);
  const m2 = (x) => `${num(x)} m² (${num(x / 10000, 2)} ha)`;
  const dist = (x) => (x === null || x === undefined ? "–" : +x >= 1000 ? `${num(x / 1000, 1)} km` : `${num(x)} m`);
  // 18/12/2026 (decisione di Paolo, opzione B): diciture fisse della linea AT/AAT e della stazione RTN più vicine
  const RTN_NOTA = "Distanza in linea d'aria; posizioni da OpenStreetMap (ODbL), indicative";
  const RTN_CAPACITA = "Capacità di connessione: non ancora pubblicata da Terna";
  const RTN_ATTR = "© contributori OpenStreetMap (ODbL 1.0), www.openstreetmap.org/copyright";
  const testoLinea = (l) => (l ? `${[l.tipo_testo || "linea AT", l.tensione].filter(Boolean).join(" ")}${l.nome ? ` «${l.nome}»` : ""}${l.gestore ? ` (${l.gestore})` : ""}` : "non trovata");
  const testoStazione = (s) => (s ? `${s.nome || "senza nome"}${[s.tensione, s.gestore].filter(Boolean).length ? ` (${[s.tensione, s.gestore].filter(Boolean).join(", ")})` : ""}` : "non trovata");
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  function messaggio(id, t, errore = false) { const m = $(id); if (!m) return; m.textContent = t; m.classList.toggle("errore", errore); }
  const st = {
    det: null, fonti: [], fonte: null, contesto: null, manuale: false, sposta: null, strati: null, righello: null, pronto: false,
    modo: "catasto", righe: [], info: null, esito: null, corpo: null, area: null, areaGeo: null, comuni: new Map(),
    vincoliAccesi: new Set(), vincoli: new Map(), impianti: new Map(), gem: null, effetti: {}, confronto: [],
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
        { id: "prova_natura2000", nome: "Rete Natura 2000 (prova)", gruppo: "ambiente", effetto: "esclude", mostrabile: true, pronto: true, licenza: "CC BY 4.0", attribuzione: "DATI SINTETICI DI PROVA",
          origine_effetto: "decisione", effetto_legge: "condiziona", norma_legge: "D.P.R. 357/1997 art. 5 (valutazione di incidenza)" },
        { id: "prova_fiumi", nome: "Corsi d'acqua e fasce di 150 m (prova)", gruppo: "paesaggio", effetto: "condiziona", effetto_prudente: "esclude", mostrabile: true, pronto: true, licenza: "CC BY 4.0", attribuzione: "DATI SINTETICI DI PROVA",
          origine_effetto: "legge", effetto_legge: "condiziona", norma_legge: "D.Lgs. 42/2004 art. 146" },
        { id: "prova_chiuso", nome: "Strato con licenza chiusa (prova)", gruppo: "rischi", effetto: "esclude", mostrabile: false, pronto: true, licenza: "riservata", origine_effetto: "legge", effetto_legge: "esclude", norma_legge: "PAI (prova)", bloccato: true },
        { id: "prova_parchi", nome: "Parchi e riserve (prova)", gruppo: "ambiente", effetto: "esclude", mostrabile: false, pronto: true, licenza: "CC BY 4.0",
          origine_effetto: "decisione", effetto_legge: "condiziona", norma_legge: "L. 394/1991 art. 13 (nulla osta)" },
        { id: "prova_beni", nome: "Beni culturali (prova)", gruppo: "beni_culturali", effetto: "condiziona", effetto_prudente: "esclude", mostrabile: false, pronto: false, licenza: "non dichiarata",
          origine_effetto: "legge", effetto_legge: "condiziona", norma_legge: "D.Lgs. 42/2004 art. 21" },
        { id: "prova_frane", nome: "Frane (prova)", gruppo: "rischi", effetto: "esclude", mostrabile: false, pronto: false, licenza: "CC BY 4.0", origine_effetto: "legge", effetto_legge: "esclude", norma_legge: "PAI, norme di attuazione (prova)", bloccato: true },
        { id: "prova_uso_suolo", nome: "Uso del suolo agricolo (prova)", gruppo: "suolo", effetto: "informa", mostrabile: false, pronto: true, licenza: "CC BY 4.0", origine_effetto: "legge" }].map((x) => ({
          effetto_prudente: x.effetto, effetto_legge: "", bloccato: false, personalizzabile: EFFETTI_UTENTE.includes(x.effetto) || EFFETTI_UTENTE.includes(x.effetto_prudente), ...x })),
        alias_strati: { pug_pptr_ucp: ["pug_pptr_ucp_esclude", "pug_pptr_ucp_condiziona", "pug_pptr_ucp_segnala"], er_ps267: ["er_ps267_z1", "er_ps267_z2"] }, fascia_strade_senza_classifica_m: 20,
        cumulo: IMPIANTI.map((x) => ({ id: x.id, sigla: x.sigla, attribuzione: x.attribuzione, pronto: true, mostrabile: true })) };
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
    if (u.pathname.endsWith("/impianti-gem")) {
      const x = st.esito.centroide[0], y = st.esito.centroide[1];
      const features = [["eolico", "esercizio", 24], ["eolico", "annunciato", 80], ["idro", "esercizio", 12], ["fv", "pre_costruzione", 45]].map(([f, s, mw], i) => { const a = i * 1.7 + 0.3, d = 2500 + i * 3000;
        return { type: "Feature", geometry: { type: "Point", coordinates: [x + Math.cos(a) * d / (111320 * Math.cos(y * Math.PI / 180)), y + Math.sin(a) * d / 110574] },
          properties: { nome: `Impianto ${GEM.nomi[f]} di prova ${i + 1}`, fonte: f, fonte_nome: GEM.nomi[f], mw, stato: s, stato_nome: s === "esercizio" ? "in esercizio" : s.replace("_", "-"), in_progetto: s !== "esercizio", distanza_m: d } }; });
      return { type: "FeatureCollection", disponibile: true, attribuzione: "DATI SINTETICI DI PROVA", licenza: "CC BY 4.0", features };
    }
    if (u.pathname.endsWith("/impianti")) {
      const x = st.esito.centroide[0], y = st.esito.centroide[1], tz = corpo.fonte === "tzsam";
      const features = [0, 1, 2, 3, 4, 5].map((i) => { const a = i * 1.1 + (tz ? 0.5 : 0), d = (1500 + i * 2600) * (tz ? 1.3 : 1);
        return { type: "Feature", geometry: quadrato(x + Math.cos(a) * d / (111320 * Math.cos(y * Math.PI / 180)), y + Math.sin(a) * d / 110574, 90 + i * 20, 70 + i * 15), properties: { nome: `Impianto di prova ${i + 1}`, tipo: "fv" } }; });
      return { type: "FeatureCollection", disponibile: true, attribuzione: "DATI SINTETICI DI PROVA", nota: tz ? "include dati TZ-SAM, CC BY-NC 4.0 (solo uso non commerciale)" : "",
        modifiche: tz ? "dati modificati da EuGEnio: ritaglio sull'Italia, impianti già in OpenStreetMap esclusi (prova)" : "", features };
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
    const righe = st.righe.filter((r) => r.feature), gs = righe.map((r) => r.feature.geometry);
    if (!gs.length) throw new Error("Indica il terreno: dati catastali di almeno una particella o un poligono.");
    const sup = gs.reduce((a, g) => a + areaGeo(g), 0), c = centro(gs);
    const kwp = +b.potenza_kwp, cer = !!b.cer && kwp < LIMITE_CER_KWP, tipo = b.agrivoltaico ? "agrivoltaico" : "terra";
    const HA = { terra: 1.4, agrivoltaico: 2.5 }, quote = { norma: { terra: 0.78, agrivoltaico: 0.8 }, prudente: { terra: 0.6, agrivoltaico: 0.62 } };
    // tappa 5 (prova): Natura 2000 senza esclusione per scelta dell'utente = +18 % di area utile; D17: esclude per decisione
    // (V5), per legge «condiziona» (VIncA): «da verificare» vale solo fino a «condiziona», con l'avviso
    const eu = b.effetti_utente || {}, sceltaN = eu.prova_natura2000 || eu.ambiente, liberaN = !!sceltaN && sceltaN !== "esclude";
    if (liberaN) for (const l of ["norma", "prudente"]) for (const sc of ["terra", "agrivoltaico"]) quote[l][sc] += 0.18;
    const LEGGE_PROVA = { prova_natura2000: ["decisione", "condiziona", "D.P.R. 357/1997 art. 5 (valutazione di incidenza)"], prova_parchi: ["decisione", "condiziona", "L. 394/1991 art. 13 (nulla osta)"],
      prova_fiumi: ["legge", "condiziona", "D.Lgs. 42/2004 art. 146"], prova_beni: ["legge", "condiziona", "D.Lgs. 42/2004 art. 21"], prova_frane: ["legge", "esclude", "PAI, norme di attuazione (prova)"],
      prova_alluvioni: ["legge", "esclude", "PAI, norme di attuazione (prova)"] };
    // DE (Paolo, 02/12/2026): nota quando l'analista abbassa i parchi (come `nota_scelta` del registro)
    const NOTA_SCELTA_PROVA = { prova_parchi: "Parchi e riserve abbassati dall'analista: in zona A (riserva integrale) gli impianti non sono ammessi: verificare la zonizzazione del piano del parco (prova)." };
    const aree = {}, giudizi = {};
    for (const l of ["norma", "prudente"]) {
      aree[l] = {};
      for (const sc of ["terra", "agrivoltaico"]) {
        const u = Math.round(sup * quote[l][sc]);
        aree[l][sc] = { utile_m2: u, quota_utile: quote[l][sc], vincoli_m2: Math.round(sup * (l === "norma" ? 0.18 : 0.36)), margine_m2: Math.round(sup * 0.02),
          scartata_m2: Math.round(sup * 0.02), pezzi: 1, pezzi_scartati: 1, condizionata_m2: l === "norma" ? Math.round(sup * 0.1) : 0, stima: false,
          potenza_kwp: Math.round(u / 10000 / HA[sc] * 1000 * 10) / 10, ha_mwp: HA[sc], motivi: ["Rete Natura 2000 (prova)"],
          geometria: l === "norma" ? gs[0] : null, geometria_riservata: l === "prudente",
          tagliata_da: [{ strato: "prova_natura2000", nome: "Rete Natura 2000 (prova)", licenza: "CC BY 4.0", attribuzione: "DATI SINTETICI DI PROVA", mostrabile: true }],
          motivo_non_scaricabile: l === "prudente" ? "la tagliano strati con licenza chiusa o non dichiarata: se ne danno solo le superfici, non la geometria (decisione V3)" : "", pezzo_min_m2: b.pezzo_min_m2 === null || b.pezzo_min_m2 === undefined ? Math.max(2000, Math.round(0.2 * kwp / 1000 * HA[sc] * 10000)) : +b.pezzo_min_m2,
          esclusa_geometria: ((g) => { const r = g.coordinates[0], o = Math.min(...r.map((p) => p[0])), e = Math.max(...r.map((p) => p[0])), s_ = Math.min(...r.map((p) => p[1])), n = Math.max(...r.map((p) => p[1])), x = o + (e - o) * (l === "norma" ? 0.18 : 0.36);
            return { type: "Polygon", coordinates: [[[o, s_], [x, s_], [x, n], [o, n], [o, s_]]] }; })(gs[0].type === "Polygon" ? gs[0] : { coordinates: gs[0].coordinates[0] }) };
      }
      const inst = aree[l][tipo].potenza_kwp;
      giudizi[l] = { giudizio: inst < kwp ? "critico" : "da verificare", motivi: [...(inst < kwp ? [`la superficie utilizzabile basta per ${kw(inst)}, meno della potenza di riferimento (${kw(kwp)})`] : []),
        "vincoli paesaggistici e beni culturali non ancora verificati (strati non disponibili su questo server): il giudizio non può essere migliore di «da verificare»",
        liberaN ? "«Rete Natura 2000 (prova)»: servono autorizzazioni o condizioni particolari" : "«Rete Natura 2000 (prova)» copre il 18 % del terreno (parte esclusa)", "«Corsi d'acqua e fasce di 150 m (prova)» a 320 m dal terreno",
        "dati non ancora disponibili sul server per 1 strati: controllo incompleto", ...(cer ? ["aree idonee: nessuna area idonea riconosciuta negli strati disponibili"] : [])] };
    }
    const esiti = [
      { strato: "prova_natura2000", nome: "Rete Natura 2000 (prova)", gruppo: "ambiente", effetto: "esclude", effetto_prudente: "esclude", esito: "interferenza", area_m2: Math.round(sup * 0.18), quota: 0.18, distanza_m: 0, elementi: [{ nome: "ZSC di prova", tipo: "ZSC", distanza_m: 0, area_m2: Math.round(sup * 0.18) }], norma: "Dir. 92/43/CEE", fonte: "prova", licenza: "CC BY 4.0", anno: "2025", nota: "" },
      { strato: "prova_parchi", nome: "Parchi e riserve (prova)", gruppo: "ambiente", effetto: "esclude", effetto_prudente: "esclude", esito: "nessuna", area_m2: 0, quota: 0, distanza_m: null, elementi: [], norma: "L. 394/1991", fonte: "prova", licenza: "CC BY 4.0", anno: "2025", nota: "" },
      { strato: "prova_fiumi", nome: "Corsi d'acqua e fasce di 150 m (prova)", gruppo: "paesaggio", effetto: "condiziona", effetto_prudente: "esclude", esito: "vicino", area_m2: 0, quota: 0, distanza_m: 320, elementi: [{ nome: "Fiume di prova", tipo: "fiume", distanza_m: 320, area_m2: 0 }], norma: "D.Lgs. 42/2004 art. 142 c. 1 lett. c", fonte: "prova", licenza: "CC BY 4.0", anno: "2024", nota: "" },
      { strato: "prova_beni", nome: "Beni culturali (prova)", gruppo: "beni_culturali", effetto: "condiziona", effetto_prudente: "esclude", esito: "non_disponibile", area_m2: 0, quota: 0, distanza_m: null, elementi: [], norma: "D.Lgs. 42/2004 artt. 10 e 45", fonte: "prova", licenza: "non dichiarata", anno: "", nota: "archivio non ancora preparato sul server" },
      { strato: "prova_frane", nome: "Frane (prova)", gruppo: "rischi", effetto: "esclude", effetto_prudente: "esclude", esito: "non_disponibile", area_m2: 0, quota: 0, distanza_m: null, elementi: [], norma: "", fonte: "prova", licenza: "CC BY 4.0", anno: "", nota: "archivio non ancora preparato sul server" },
      { strato: "prova_alluvioni", nome: "Alluvioni P3 (prova)", gruppo: "rischi", effetto: "esclude", effetto_prudente: "esclude", esito: "vicino", area_m2: 0, quota: 0, distanza_m: 420, elementi: [], norma: "D.Lgs. 49/2010", fonte: "prova", licenza: "CC BY-SA 4.0", anno: "2020", nota: "" },
      { strato: "prova_uso_suolo", nome: "Uso del suolo agricolo (prova)", gruppo: "suolo", effetto: "informa", effetto_prudente: "informa", esito: "interferenza", area_m2: sup, quota: 1, distanza_m: 0, elementi: [], norma: "", fonte: "prova", licenza: "CC BY 4.0", anno: "2023", nota: "" },
    ];
    const scelte = [], G = { segnala: 1, condiziona: 2, esclude: 3 };
    for (const e of esiti) {
      const [origine, minimo, normaL] = LEGGE_PROVA[e.strato] || ["decisione", "", ""];
      Object.assign(e, { origine_effetto: origine, effetto_legge: minimo, norma_legge: normaL });
      const scelto = eu[e.strato] || eu[e.gruppo];
      if (!scelto || !(EFFETTI_UTENTE.includes(e.effetto) || EFFETTI_UTENTE.includes(e.effetto_prudente))) continue;
      const orig = { norma: e.effetto, prudente: e.effetto_prudente }, L0 = b.lettura || "prudente";
      const app = { norma: G[scelto] >= (G[minimo] || 0) ? scelto : minimo, prudente: G[scelto] >= (G[minimo] || 0) ? scelto : minimo };
      const blocca = G[scelto] < (G[minimo] || 0);
      const diff = (a, x) => (a === x ? "uguale" : (G[x] > G[a] ? "più severa" : "meno severa"));
      const avviso = !blocca ? "" : app.norma === orig.norma && app.prudente === orig.prudente ? `scelta ignorata: «${e.nome}» ${EFFETTI[minimo]} per legge (${normaL}), effetto non modificabile`
        : `scelta applicata solo fino all'effetto di legge: «${e.nome}» ${EFFETTI[minimo]} per legge (${normaL})`;
      scelte.push({ strato: e.strato, nome: e.nome, gruppo: e.gruppo, gruppo_nome: e.gruppo, scelta_da: eu[e.strato] ? "strato" : "gruppo", chiave: eu[e.strato] ? e.strato : e.gruppo,
        norma: orig.norma, prudente: orig.prudente, scelto, applicato: app, bloccata: { norma: blocca, prudente: blocca }, legge: { origine, effetto: minimo, norma: normaL },
        differenza: { norma: diff(orig.norma, app.norma), prudente: diff(orig.prudente, app.prudente) }, differenza_lettura: diff(orig[L0], app[L0]), esito: e.esito, avviso, nota: avviso,
        nota_scelta: NOTA_SCELTA_PROVA[e.strato] && ["norma", "prudente"].some((l) => G[app[l]] < G[orig[l]]) ? NOTA_SCELTA_PROVA[e.strato] : "" });
      Object.assign(e, { effetti_originali: orig, effetto: app.norma, effetto_prudente: app.prudente, effetto_utente: scelto, scelta_da: eu[e.strato] ? "strato" : "gruppo" });
    }
    const gr = (l) => [{ gruppo: "ambiente", nome: "Ambiente", semaforo: "rosso", n: 2, non_disponibili: 0, domanda: "vincoli" }, { gruppo: "paesaggio", nome: "Paesaggio", semaforo: l === "prudente" ? "rosso" : "giallo", n: 1, non_disponibili: 0, domanda: "vincoli" },
      { gruppo: "beni_culturali", nome: "Beni culturali", semaforo: "grigio", n: 1, non_disponibili: 1, domanda: "vincoli" }, { gruppo: "rischi", nome: "Rischi naturali", semaforo: "giallo", n: 2, non_disponibili: 1, domanda: "vincoli" },
      { gruppo: "suolo", nome: "Suolo e uso agricolo", semaforo: "verde", n: 1, non_disponibili: 0, domanda: "si_puo_fare" }];
    const fasce = (b.fasce_km || FASCE_PREDEFINITE).map((k, i) => ({ km: k, n: i * 2 + 1, n_osm: i + 1, n_tzsam: i, ettari: (i * 2 + 1) * 2.1, mwp: (i * 2 + 1) * 1.3 }));
    const lettura = b.lettura || "prudente";
    const particelle = righe.map((r) => { const p = r.feature.properties, a = +p.area_m2 || 0, L = {};
      for (const l of ["norma", "prudente"]) L[l] = { esclusa_m2: Math.round(a * (l === "norma" ? 0.18 : 0.36)), motivi: l === "norma" ? ["Rete Natura 2000 (prova)"] : ["Rete Natura 2000 (prova)", "Corsi d'acqua e fasce di 150 m (prova)"],
        condizionata_m2: l === "norma" ? Math.round(a * 0.1) : 0, motivi_condizione: [], stima: false, utile_terra_m2: Math.round(a * quote[l].terra), utile_agrivoltaico_m2: Math.round(a * quote[l].agrivoltaico) };
      return { riferimento: p.riferimento, comune: p.comune, sezione: p.sezione, foglio: p.foglio, particella: p.particella, superficie_m2: a, letture: L }; });
    const scelta = aree[lettura][tipo];
    const out = { terreno: gs.length === 1 ? gs[0] : { type: "MultiPolygon", coordinates: gs.flatMap((g) => (g.type === "Polygon" ? [g.coordinates] : g.coordinates)) },
      utilizzabile: scelta.geometria, esclusa: scelta.esclusa_geometria, superficie_m2: sup, utilizzabile_m2: scelta.utile_m2, margine_m: +b.margine_m,
      pezzo_min_m2: b.pezzo_min_m2 === null ? scelta.pezzo_min_m2 : +b.pezzo_min_m2, pezzo_min_automatico: b.pezzo_min_m2 === null, pezzo_min_regola: "20 % della superficie necessaria per la potenza di riferimento, almeno 2.000 m²",
      parametri: { margine_m: +b.margine_m, pendenza_norma_pct: b.pendenza_norma_pct, pendenza_prudente_pct: b.pendenza_prudente_pct, sin_idonei: b.sin_idonei !== false, fasce_km: b.fasce_km,
        fascia_strade_senza_classifica_m: b.fascia_strade_senza_classifica_m ?? 20 }, potenza_kwp: kwp, cer, agrivoltaico: !!b.agrivoltaico, tipo, ha_mwp: HA[tipo],
      potenza_installabile_kwp: scelta.potenza_kwp, superficie_necessaria_m2: Math.round(kwp / 1000 * HA[tipo] * 10000), basta: scelta.potenza_kwp >= kwp,
      lettura, aree, giudizi, giudizio: giudizi[lettura].giudizio, motivi: giudizi[lettura].motivi, paesaggio_verificato: false,
      esiti, gruppi: gr(lettura), gruppi_letture: { norma: gr("norma"), prudente: gr("prudente") }, centroide: [c.lon, c.lat], particelle_tabella: particelle,
      particelle: righe.map((r) => ({ ...r.feature.properties })), comune: { nome: righe[0].feature.properties.comune },
      idoneita: { regime: cer ? "cer" : "ordinario", classe: cer ? "idonea_da_confermare" : "ordinaria", classe_testo: cer ? "Area idonea da confermare" : "Area ordinaria", condizionale: cer, procedura: "PAS", in_evidenza: cer,
        motivi: cer ? ["entro 300 m da un'autostrada secondo OpenStreetMap (prova): sarebbe area idonea, da confermare"] : ["nessuna area idonea riconosciuta negli strati disponibili"],
        effetti: cer ? ["sarebbe ammessa la procedura semplificata (prova)"] : [], avvertenze: ["non controllato: siti FS (prova)", ...(b.sin_idonei === false ? ["scelta dell'utente: i siti di interesse nazionale (SIN) non sono considerati aree idonee"] : [])],
        agricolo: { fv_a_terra: cer ? "ammesso_cer" : "da_verificare", nota: cer ? "FV a terra in zona agricola ammesso perché il progetto è finalizzato a una CER (prova)" : "zona agricola o eccezioni non accertate: verificare CDU e titolarità prima del FV a terra (prova)" },
        criteri: [{ codice: "art. 11-bis c. 1 lett. c", testo: "aree agricole entro 500 m da zone industriali (prova)", soddisfatto: false, misura: "distanza 830 m" }], nota: "regole SINTETICHE di prova" },
      cumulo: { disponibile: true, cabina_primaria: { nome: "CP DI PROVA", distanza_m: 3400, livello: "GIALLO" }, fasce_km: b.fasce_km || FASCE_PREDEFINITE, fasce, doppioni: 2, piu_vicino_m: 1500, nota_nc: "include dati TZ-SAM (TransitionZero), CC BY-NC 4.0, uso non commerciale",
        archivi: IMPIANTI.map((x) => ({ id: x.id, sigla: x.sigla, attribuzione: x.attribuzione, disponibile: true, nota: x.sigla === "TZ-SAM" ? "CC BY-NC 4.0, uso non commerciale" : "" })),
        metodo: "impianti FV a terra già realizzati entro la fascia (prova)" },
      concorrenza: { disponibile: true, fasce_km: b.fasce_km || FASCE_PREDEFINITE, doppioni_via: 1, nota: "",
        fasce: (b.fasce_km || FASCE_PREDEFINITE).map((k, i) => ({ km: k, n_comuni: 1 + i, stima_mw: 40 * (i + 1), fonte_prevalente: { econnextion: 1, via: i, puglia: 0 },
          econnextion: { mw: 30 * (i + 1), per_stato: [{ stato: "STMG accettate", mw: 20 * (i + 1) }, { stato: "STMD/Contratti", mw: 10 * (i + 1) }] },
          via: { n: i + 1, mw: 25 * (i + 1), per_stato: [{ stato: "preliminare", n: 0, mw: 0 }, { stato: "in_corso", n: i + 1, mw: 20 * (i + 1) }, { stato: "positivo", n: 1, mw: 5 * (i + 1) }],
            a_parte: [{ stato: "scaduto", nome: "VIA favorevoli scadute (più di 5 anni)", n: 1, mw: 12 }, { stato: "sconosciuto", nome: "esito non noto", n: i, mw: 3 * i }] }, puglia: null,
          gem: { n: i > 0 ? 1 : 0, mw: i > 0 ? 45 : 0, per_stato: [{ stato: "pre_costruzione", nome: "in pre-costruzione", n: i > 0 ? 1 : 0, mw: i > 0 ? 45 : 0 }] } })),
        cabina_primaria: { nome: "CP DI PROVA", distanza_m: 3400, livello: "GIALLO" },
        archivi: [{ id: "econnextion", attribuzione: "Elaborazione su dati Terna (prova)" }, { id: "progetti_via_mase", attribuzione: "Elaborazione su dati del portale VIA del MASE (prova)" }] },
      impianti_fer: { disponibile: true, fasce_km: b.fasce_km || FASCE_PREDEFINITE, segnaposto_esclusi: 2, metodo: "impianti di Global Energy Monitor (prova)", nota: "2 impianti con posizione «segnaposto» non contati (prova)",
        fasce: (b.fasce_km || FASCE_PREDEFINITE).map((k, i) => ({ km: k, eolico: { esercizio: { n: i, mw: 24 * i }, in_progetto: { n: i > 1 ? 1 : 0, mw: i > 1 ? 80 : 0 }, in_progetto_mare: { n: 0, mw: 0 }, altri: { n: 0, mw: 0 } },
          idro: { esercizio: { n: i > 2 ? 1 : 0, mw: i > 2 ? 12 : 0 }, in_progetto: { n: 0, mw: 0 } }, bio: { esercizio: { n: 0, mw: 0 }, in_progetto: { n: 0, mw: 0 } }, geo: { esercizio: { n: 0, mw: 0 }, in_progetto: { n: 0, mw: 0 } },
          fv_in_progetto: { n: i > 0 ? 1 : 0, mw: i > 0 ? 45 : 0, per_stato: [] } })),
        vicini: [{ nome: "Parco eolico di prova", fonte: "eolico", fonte_nome: "eolico", mw: 24, stato: "esercizio", stato_nome: "in esercizio", distanza_m: 2500, fasi: 1 }],
        fonti: [{ testo: "Global Energy Monitor (DATI SINTETICI DI PROVA)", licenza: "CC BY 4.0" }] },
      rete: { disponibile: true, cabine: [{ nome: "CP DI PROVA", codice_cp: "DP000", area_gse: "AC000PROVA", gestore: "prova", distanza_m: 3400, livello: "GIALLO", lon: c.lon + 0.03, lat: c.lat + 0.02 },
        { nome: "CP DI PROVA 2", codice_cp: "DP001", area_gse: "AC001PROVA", gestore: "prova", distanza_m: 7900, livello: null, lon: c.lon - 0.08, lat: c.lat + 0.05 }] },
      // 18/12/2026: linea AT/AAT e stazione RTN più vicine (prova)
      rete_rtn: { disponibile: true, nota: "", nota_distanza: RTN_NOTA, nota_capacita: RTN_CAPACITA, attribuzione: RTN_ATTR,
        linea: { tipo: "linea_at", tipo_testo: "linea AT", nome: "Linea di prova", tensione: "132 kV", gestore: "prova", distanza_m: 2350, lon: c.lon + 0.02, lat: c.lat },
        stazione: { nome: "SE DI PROVA", tensione: "380/132 kV", gestore: "prova", distanza_m: 18400, lon: c.lon + 0.2, lat: c.lat + 0.1 } },
      sole: { kwh_kwp: 1259, energia_mwh_riferimento: Math.round(kwp * 1.259), energia_mwh_installabile: Math.round(scelta.potenza_kwp * 1.259), inclinazione: 30, orientamento: 180, perdite_pct: 14,
        anni: [2016, 2025], n_anni: 10, ghi_kwh_m2: 1380, irradiazione_piano_kwh_m2: 1610, metodo: "storico meteo del comune (prova), media di 10 anni; moduli a 30° verso sud, perdite 14 %",
        fonte: "DATI SINTETICI DI PROVA", nota: "Stima indicativa, non sostituisce un calcolo di producibilità." },
      // 10/12/2026: quota, pendenza media e superficie per fasce di pendenza (prova)
      pendenza: ((pn, pp) => { const lim = [...new Set([5, 10, 15, 20, pn, pp])].sort((a, x) => a - x), q = [0.42, 0.24, 0.16, 0.1, 0.08];
        const fs = [0, ...lim].map((da, i) => ({ da, a: i < lim.length ? lim[i] : null, etichetta: i < lim.length ? `${num(da)}–${num(lim[i])} %` : `oltre ${num(da)} %`, quota: q[Math.min(i, q.length - 1)] / (lim.length > 4 ? 1.2 : 1) }));
        fs.forEach((f) => { f.area_m2 = Math.round(sup * f.quota); f.ettari = sup * f.quota / 10000; f.oltre_norma = f.da >= pn; f.oltre_prudente = f.da >= pp; f.oltre_lettura = f.da >= (lettura === "norma" ? pn : pp); });
        return { disponibile: true, quota_media_m: 214, quota_min_m: 196, quota_max_m: 238, pendenza_media_pct: 8.4, pendenza_p90_pct: 19.1, superficie_m2: sup, fasce: fs,
          soglia_norma_pct: pn, soglia_prudente_pct: pp, lettura, attribuzione: "DATI SINTETICI DI PROVA (nella versione vera: HR-DTM-5m – CNR-IRPI, CC BY 4.0; DTM regionali)", nota: "Pendenze sintetiche di prova." }; })(+b.pendenza_norma_pct || 20, +b.pendenza_prudente_pct || 15),
      domande: [{ id: "si_puo_fare", titolo: "Si può fare?", gruppi: ["suolo", "idonee"] }, { id: "vincoli", titolo: "Dove sono i vincoli?", gruppi: ["ambiente", "paesaggio", "beni_culturali", "rischi"] }, { id: "intorno", titolo: "Cosa c'è intorno?", gruppi: ["cumulo", "rete", "sole"] }],
      verifiche_non_fatte: VERIFICHE,
      allegati: { versione: "prova", regione: "Emilia-Romagna",
        legislazione: { titolo: "Allegato 1 – Nota sulla legislazione regionale", regione: "Emilia-Romagna", verificata: "prova", affidabilita: "dati di prova",
          voci: [{ tema: "Legge regionale sulle aree idonee", testo: "L.R. di prova (prova)" }], cartografie: [{ classe: "ufficiale", strati: [{ nome: "Parco di prova", trovato: true }] }],
          // 18/12/2026: registro normativo (prova)
          norme: { regione: "Emilia-Romagna", verificato: "prova", senza_atto: null,
            atti: [{ id: "prova_lr", estremi: "L.R. di prova 01/01/2026 n. 1 (BUR di prova)", oggetto: "Legge di prova", stato: "in vigore", entrata_in_vigore: "02/01/2026", url: "https://www.example.org/", verificato: "prova", scadenza: { data: "01/03/2026", cosa: "scadenza di prova", fonte: "prova" }, altre_scadenze: [] }],
            nazionali: [{ id: "prova_naz", estremi: "D.Lgs. di prova", oggetto: "", stato: "in vigore", url: "", verificato: "da confermare", scadenza: { data: "", cosa: "", fonte: "" }, altre_scadenze: [] }] } },
        verifiche: { titolo: "Allegato 2 – Verifiche non fatte automaticamente", voci: VERIFICHE.map((x) => ({ categoria: "dati_non_aperti", categoria_nome: "Controlli senza dati aperti", voce: x.voce, motivo: x.come, chi: x.chi })) },
        licenze: { titolo: "Allegato 3 – Nota sulle licenze", licenza: "CC BY-SA 4.0", asterisco: true, testo_licenza: "licenza di prova", aggregati: [{ nome: "Elaborazione su dati Terna (prova)", licenza: "dati Terna: solo elaborazioni", motivo: "decisione del 20/11/2026 (prova)" }], non_mostrati: [], note: [] },
        // 10/12/2026: Allegato 4 – Registro dei rischi (prova)
        rischi: ((rr) => ({ titolo: "Allegato 4 – Registro dei rischi", introduzione: "Registro dei rischi (prova).", lettura, righe: rr, letture: { norma: rr, prudente: rr } }))([
          { strato: "prova_natura2000", rischio: "Rete Natura 2000 (prova): copre il 18 % del terreno – ZSC di prova", fonte: "Rete Natura 2000 (prova) – prova (CC BY 4.0)", norma: "Dir. 92/43/CEE", effetto: "esclude", effetto_testo: "esclude",
            condizione: "Tenere la parte coperta fuori dall'impianto (è già tolta dall'area utile); in ogni caso: valutazione d'incidenza (VIncA) sul sito Natura 2000 (prova)", ufficio_nome: "Regione Emilia-Romagna", in_allegato_2: true },
          { strato: "prova_fiumi", rischio: "Corsi d'acqua e fasce di 150 m (prova): a 320 m dal terreno", fonte: "Corsi d'acqua (prova) – prova (CC BY 4.0)", norma: "D.Lgs. 42/2004 art. 142 c. 1 lett. c", effetto: "condiziona", effetto_testo: "condiziona",
            condizione: "Il terreno è vicino ma non dentro: verificare se serve comunque autorizzazione paesaggistica (prova)", ufficio_nome: "Soprintendenza archeologia, belle arti e paesaggio", in_allegato_2: false }]) },
      fonti: [{ testo: "DATI SINTETICI DI PROVA: nessuna fonte reale" }], area_gse: b.area_gse || null,
      note_gruppi: { paesaggio: { testo: "Cartografia ricognitiva, non certificativa (prova); per il vincolo vero: visualizzatore del MiC / geoportale regionale.", collegamenti: [{ testo: "SITAP – visualizzatore del Ministero della cultura", url: "https://sitap.cultura.gov.it/" }] },
        beni_culturali: { testo: "Cartografia ricognitiva, non certificativa (prova); per il vincolo vero: visualizzatore del MiC / geoportale regionale.", collegamenti: [{ testo: "Vincoli in Rete – Ministero della cultura", url: "https://cultura.gov.it/vincoli-in-rete-ricerca-sia-di-tipo-alfanumerico-che-cartografico" }] } },
      licenze: { relazione: "CC BY-SA 4.0", numeri: "CC BY-SA 4.0", area_utile: "CC BY-SA 4.0", url: "https://creativecommons.org/licenses/by-sa/4.0/deed.it", nc: true, asterisco: true,
        strati_sa: [{ strato: "prova_alluvioni", nome: "Alluvioni P3 (prova)", licenza: "CC BY-SA 4.0" }],
        nota_nc: "* I numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: quella parte si può riusare solo per scopi non commerciali.",
        testo: "Licenza dei risultati: CC BY-SA 4.0*, perché strati distribuiti con licenza CC BY-SA 4.0 (Alluvioni P3 (prova)) trovano vincoli sul terreno o vicino: chi riusa o modifica la relazione, la pagina, il CSV o il GeoJSON dell'area utile deve distribuirli con la stessa licenza. * I numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: quella parte si può riusare solo per scopi non commerciali." },
      effetti_utente: { ...eu }, scelte_analista: scelte, avvisi_scelte: [...new Set(scelte.map((r) => r.avviso).filter(Boolean))], note_scelte: [...new Set(scelte.map((r) => r.nota_scelta).filter(Boolean))],
      proprieta_area_utile: { titolo: "Area utile per fotovoltaico a terra o agrivoltaico calcolata da EuGEnio", fonte: "EuGEnio – https://eugenio.statocritico.it",
        particelle: righe.map((r) => { const p = r.feature.properties; return `${p.comune} fg. ${p.foglio} part. ${p.particella}`; }), superficie_terreno_m2: sup, potenza_riferimento_kwp: kwp,
        margine_m: +b.margine_m, pezzo_min_automatico: b.pezzo_min_m2 === null, pendenza_norma_pct: b.pendenza_norma_pct, pendenza_prudente_pct: b.pendenza_prudente_pct, sin_idonei: b.sin_idonei !== false,
        effetti_utente: Object.entries(eu).map(([k, v]) => `${k}=${v}`).join("; "), fonti: ["DATI SINTETICI DI PROVA: nessuna fonte reale"],
        attribuzione_particelle: "Particelle: Agenzia delle Entrate – cartografia catastale (CC BY 4.0)", avvertenza: "Primo controllo indicativo (DATI DI PROVA).", versione: "prova" },
      nota_area_gse: "area convenzionale proposta dalla mappa del GSE; verifica ufficiale: GSE",
      avvertenza: "Primo controllo indicativo, non sostituisce il certificato di destinazione urbanistica, la consultazione degli strumenti di pianificazione e il parere degli enti." };
    const risp = (l) => [
      { id: "si_puo_fare", titolo: "Si può fare?", semaforo: giudizi[l].giudizio === "critico" ? "arancione" : "giallo",
        risposta: giudizi[l].giudizio === "critico" ? "Con forti limiti: giudizio «critico» (i motivi sono nel giudizio sintetico)." : "Probabilmente sì, con verifiche: idoneità o zona agricola da confermare.",
        punti: [`Area utile FV a terra: ${num(aree[l].terra.utile_m2)} m², ${kw(aree[l].terra.potenza_kwp)}.`, `Area utile agrivoltaico: ${num(aree[l].agrivoltaico.utile_m2)} m², ${kw(aree[l].agrivoltaico.potenza_kwp)}.`] },
      { id: "vincoli", titolo: "Dove sono i vincoli?", semaforo: liberaN ? "giallo" : "rosso", risposta: liberaN ? "Nessuna esclusione, ma vincoli che chiedono autorizzazioni o verifiche." : `Vincoli che escludono parte del terreno (${num(aree[l][tipo].vincoli_m2)} m² nello scenario scelto).`,
        punti: ["Dati non ancora disponibili per 2 strati: non vuol dire «nessun vincolo»."] },
      { id: "intorno", titolo: "Cosa c'è intorno?", semaforo: "giallo", risposta: `${fasce[fasce.length - 1].n} impianti FV a terra entro ${fasce[fasce.length - 1].km} km; cabina primaria più vicina a 3,4 km.`, punti: ["Impianto più vicino a 1,5 km."] }];
    out.risposte = { norma: risp("norma"), prudente: risp("prudente") };
    // 10/12/2026: scheda riassuntiva per tema (prova; nella versione vera la calcola il server, analisi.scheda_riassuntiva)
    const sch = (l) => [["paesaggio", "Vincoli paesaggistici e culturali", "da_verificare", "Corsi d'acqua e fasce di 150 m (prova) a 320 m; beni culturali non disponibili."],
      ["ambiente", "Aree protette e Natura 2000", liberaN ? "da_verificare" : "da_verificare", "«Rete Natura 2000 (prova)» esclude il 18 % del terreno."],
      ["rischi", "Rischio idrogeologico, alluvioni e frane", "da_verificare", "Alluvioni P3 (prova) a 420 m; 1 strato non disponibile."],
      ["pendenza", "Pendenza del terreno", "da_verificare", `Pendenza media 8,4 %, quota media 214 m; parte oltre il ${num(l === "norma" ? +b.pendenza_norma_pct || 20 : +b.pendenza_prudente_pct || 15)} % tolta dall'area utile.`],
      ["suolo", "Uso del suolo e zona agricola", cer ? "idonea" : "da_verificare", out.idoneita.agricolo.nota + "."],
      ["idonee", "Aree idonee (regole nazionali e regionali)", out.idoneita.classe, out.idoneita.motivi[0] + "."],
      ["rete", "Rete elettrica e cabina primaria più vicina", "ordinaria", "Cabina CP DI PROVA a 3,4 km in linea d'aria, saturazione giallo."],
      ["cumulo", "Impianti esistenti, concorrenza e cumulo", "da_verificare", `${fasce[0].n} impianto FV entro ${fasce[0].km} km; valutare gli impatti cumulativi.`]]
      .map(([id, tema, classe, frase]) => ({ id, tema, classe, classe_testo: CLASSI_SCHEDA[classe], frase }));
    out.scheda = { norma: sch("norma"), prudente: sch("prudente") };
    return out;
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
  // al più 10 valutazioni all'ora per IP (decisione di Paolo, 01/12/2026): il server dice quante ne restano
  // (X-EuGEnio-Valutazioni «rimaste/limite»); la relazione e il confronto di analisi già fatte non le contano di nuovo
  const provaValutazioni = new Set();
  function valutazioniRimaste(intestazione) {
    const m = /^(\d+)\/(\d+)$/.exec(intestazione || ""); if (!m) return;
    const el = $("valutazioni-rimaste"); if (!el) return;
    el.textContent = `Valutazioni rimaste in quest'ora: ${m[1]} di ${m[2]}.`; el.hidden = false;
  }
  function erroreRisposta(r, d) {
    if (r.status === 429) {
      const min = Math.max(1, Math.ceil((+r.headers.get("Retry-After") || 600) / 60));
      if (r.headers.get("X-EuGEnio-Limite") === "fv_vincoli_valutazioni") { valutazioniRimaste(`0/${(d && /massimo (\d+)/.exec(d.detail || "") || [0, 10])[1]}`);
        return `Hai raggiunto le 10 valutazioni dell'ora: riprova tra ${min} minut${min === 1 ? "o" : "i"}`; }
      return `Hai raggiunto il limite delle richieste per ora: riprova tra ${min} minut${min === 1 ? "o" : "i"}`;
    }
    return d && typeof d.detail === "string" ? d.detail : `errore ${r.status}`;
  }
  async function api(percorso, corpo) {
    if (R.PROVA) {
      if (percorso.endsWith("/analisi")) { const k = JSON.stringify({ ...corpo, lettura: undefined });
        if (!provaValutazioni.has(k) && provaValutazioni.size >= 10) { const e = new Error("Hai raggiunto le 10 valutazioni dell'ora: riprova tra 60 minuti (prova)"); e.stato = 429; throw e; }
        provaValutazioni.add(k); valutazioniRimaste(`${10 - provaValutazioni.size}/10`); }
      return finto(percorso, corpo);
    }
    const r = await fetch(percorso, corpo ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo) } : undefined);
    const d = await r.json().catch(() => null);
    valutazioniRimaste(r.headers.get("X-EuGEnio-Valutazioni"));
    if (!r.ok) { const e = new Error(erroreRisposta(r, d)); e.stato = r.status; throw e; }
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
  // (07/12/2026, Paolo) «Trova sulla mappa» con il solo comune (senza foglio e particella): la mappa si ingrandisce sui suoi
  // confini, disegnati con un bordo; poi si sceglie la particella con un clic o si scrivono foglio e particella
  function istatDi(testo) {
    const t = String(testo || "").trim(), k = t.toLowerCase();
    if (/^\d{6}$/.test(t)) return t;
    if (st.comuni.has(k)) return st.comuni.get(k);
    const simili = [...st.comuni.keys()].filter((x) => x === k || x.startsWith(`${k} (`));
    return simili.length === 1 ? st.comuni.get(simili[0]) : null;
  }
  async function trovaComune() {
    const r = st.righe.find((x) => x.comune.value.trim());
    if (!r) return false;
    const istat = istatDi(r.comune.value);
    if (!istat) { messaggio("messaggio-terreno", `Comune «${r.comune.value.trim()}» non riconosciuto: sceglilo dall'elenco che compare scrivendo.`, true); return true; }
    messaggio("messaggio-terreno", "Cerco il comune…");
    let c = null;
    try { c = C && C.comuneIntero ? await C.comuneIntero(istat) : null; } catch { c = null; }
    if (!c) { messaggio("messaggio-terreno", "Confini del comune non trovati.", true); return true; }
    const m = st.det;
    if (m && m.getSource("fv-comune")) {
      m.getSource("fv-comune").setData({ type: "Feature", properties: {}, geometry: c.geometry });
      m.fitBounds([[c.bbox[0], c.bbox[1]], [c.bbox[2], c.bbox[3]]], { padding: 30, duration: 600 });
    }
    messaggio("messaggio-terreno", `Comune di ${c.nome}: scegli la particella sulla mappa («Scegli sulla mappa») o scrivi foglio e particella.`);
    return true;
  }
  // (08/12/2026, Paolo) senza dati catastali «Trova sulla mappa» cerca l'indirizzo come nelle pagine degli edifici
  // (cerca_luogo.js, /api/patrimonio): trovato → la mappa va lì con lo zoom della ricerca e un segnaposto; non trovato →
  // centro del comune; più vie possibili → si sceglie. Poi la particella si prende con un clic («Scegli sulla mappa»).
  async function trovaIndirizzo() {
    const ind = $("terreno-indirizzo").value.trim();
    const r = st.righe.find((x) => x.comune.value.trim());
    const comune = r ? r.comune.value.trim().replace(/\s*\([A-Z]{2}\)\s*$/, "") : "";
    const CE = window.EUGENIO_CERCA, m = st.det;
    if (!ind || !CE || !m) return false;
    messaggio("messaggio-terreno", "Cerco l'indirizzo…");
    const vai = (lon, lat, riga, testo) => {
      CE.inquadra(m, lon, lat, riga || {});
      if (!st.segnaposto) st.segnaposto = new maplibregl.Marker({ color: "#e5533d" });
      st.segnaposto.setLngLat([lon, lat]).addTo(m);
      modo("mappa");
      messaggio("messaggio-terreno", `${testo} Fai clic sul terreno per prendere la particella (Maiuscolo + clic per aggiungerne altre).`);
    };
    let x = null;
    try { x = await CE.cerca({ indirizzo: ind, comune }, (lon, lat, riga) => vai(lon, lat, riga, `Scelta: ${riga.indirizzo_trovato || ind}.`)); } catch { x = null; }
    if (x && x.scelta) {
      const box = $("messaggio-terreno"); box.textContent = `«${ind}» non è una sola via${comune ? ` a ${comune}` : ""}: scegli quella giusta. `;
      box.classList.remove("errore");
      x.scelta.forEach((c) => { const b = h("button", "bottone secondario", c.testo); b.type = "button"; b.addEventListener("click", () => vai(c.lon, c.lat, c.riga, `Scelta: ${c.testo}.`)); box.appendChild(b); });
      return true;
    }
    if (!x || !Number.isFinite(+x.lon) || !Number.isFinite(+x.lat)) {
      if (comune) { await trovaComune(); messaggio("messaggio-terreno", `Indirizzo «${ind}» non trovato (o senza coordinate): la mappa è sul comune. Scegli il terreno sulla mappa.`, true); }
      else messaggio("messaggio-terreno", `Indirizzo «${ind}» non trovato: scrivi anche il comune.`, true);
      return true;
    }
    const riga = x.riga || {};
    if (riga.centro_comune) { await trovaComune(); messaggio("messaggio-terreno", `Indirizzo «${ind}» non trovato (o senza coordinate): la mappa è sul comune. Scegli il terreno sulla mappa.`, true); return true; }
    const dove = [riga.indirizzo_trovato, riga.comune_catasto].filter(Boolean).join(", ") || ind;
    vai(+x.lon, +x.lat, riga, `Trovato: ${dove}${riga.fonte_testo ? ` (fonte: ${riga.fonte_testo})` : ""}.`);
    return true;
  }
  async function trova(inquadra = true) {
    const valide = righeValide();
    if (!valide.length && inquadra && $("terreno-indirizzo").value.trim()) { await trovaIndirizzo(); return false; }
    if (!valide.length && inquadra && st.righe.some((r) => r.comune.value.trim() && !r.foglio.value.trim() && !r.particella.value.trim())) { await trovaComune(); return false; }
    if (!valide.length) { messaggio("messaggio-terreno", "Scrivi comune, foglio e particella di almeno un terreno (o l'indirizzo, o solo il comune, per vederli sulla mappa), o sceglilo sulla mappa.", true); return false; }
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
  $("svuota-particelle").addEventListener("click", () => { svuota(); $("terreno-indirizzo").value = ""; if (st.segnaposto) st.segnaposto.remove(); aggiungiRiga(); invalida(); aggiornaCollegamento(); });
  $("terreno-indirizzo").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); trova(); } });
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
  for (const id of ["cer", "agrivoltaico", "fasce", "margine", "pezzo", "pendenza-norma", "pendenza-prudente", "sin-idonei", "fascia-strade"]) $(id).addEventListener("change", invalida);
  // la lettura non rifà l'analisi: le aree e i giudizi ci sono già per tutte e due
  // (con soglie di pendenza diverse dalle predefinite la soglia passata al server è quella della lettura scelta: si rifà l'analisi)
  $("lettura").addEventListener("change", () => {
    if (st.corpo) st.corpo.lettura = lettura();
    if (st.esito) { esiti(); disegna(); if (pendenzaCambiata()) invalida(); }
  });
  const pendenzaCambiata = () => ["norma", "prudente"].some((l) => numeroCampo(`pendenza-${l}`, PENDENZA[l], 1, 100) !== PENDENZA[l]);
  const lettura = () => ($("lettura").value === "norma" ? "norma" : "prudente");
  function fasceKm() {
    const t = String($("fasce").value || "").trim();
    if (!t) return { valori: FASCE_PREDEFINITE.slice() };
    const v = t.split(/[\s;,]+/).filter(Boolean).map(Number);
    if (v.some((x) => !Number.isFinite(x) || x < 0.1 || x > FASCE_MAX_KM)) return { errore: `Le fasce del cumulo sono distanze in km tra 0,1 e ${FASCE_MAX_KM}, separate da virgole.` };
    const u = [...new Set(v.map((x) => Math.round(x * 100) / 100))].sort((a, b) => a - b);
    if (u.length > FASCE_MAX_N) return { errore: `Al più ${FASCE_MAX_N} fasce del cumulo.` };
    return { valori: u };
  }
  const numeroCampo = (id, def, min, max) => { const v = Number($(id).value); return Number.isFinite(v) && $(id).value !== "" ? Math.min(max, Math.max(min, v)) : def; };
  function invalida() { if (st.esito) { $("verso-autoconsumo-box").hidden = true; for (const id of ["scarica-relazione", "scarica-relazione-docx", "scarica-numeri", "scarica-utile"]) $(id).disabled = true; $("confronto-pdf").disabled = true; $("motivo-utile").textContent = ""; messaggio("messaggio-relazione", "Hai cambiato i dati: premi di nuovo «Analizza» per la relazione e i file."); } }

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
  // (04/12/2026, confronto AUSL) area convenzionale del punto di consumo: indirizzo → punto (ricerca del sito) → codice GSE
  async function areaConsumo() {
    st.consumo = null;
    const ind = $("consumo-indirizzo").value.trim(), com = $("consumo-comune").value.trim();
    if (!$("cer").checked || !ind || !window.EUGENIO_CERCA) return null;
    const x = await window.EUGENIO_CERCA.cerca({ indirizzo: ind, comune: com });
    const testo = [ind, com].filter(Boolean).join(", ");
    if (!x || !Number.isFinite(+x.lon) || !Number.isFinite(+x.lat)) {
      st.consumo = { indirizzo: testo, area_gse: null, nota: x && x.scelta ? "indirizzo ambiguo: scrivi la via completa e il comune" : "indirizzo non trovato" };
      return st.consumo;
    }
    let a = null;
    try { a = await R.gse.areaNelPunto(+x.lon, +x.lat); } catch (e) { messaggio("messaggio-dettaglio", `Area convenzionale del punto di consumo non letta: ${e.message}.`, true); }
    const trovato = [x.riga && x.riga.indirizzo_trovato, x.riga && x.riga.comune_catasto].filter(Boolean).join(", ") || testo;
    st.consumo = { indirizzo: trovato, area_gse: a ? a.COD_AC : null, nota: a ? "" : "area convenzionale non letta dal servizio del GSE" };
    return st.consumo;
  }
  function corpo() {
    return { particelle: st.righe.filter((r) => r.feature).map((r) => ({ comune: r.feature.properties.istat || codiceComune(r.comune.value),
      sezione: r.feature.properties.sezione || "", foglio: String(r.feature.properties.foglio), particella: String(r.feature.properties.particella) })),
    potenza_kwp: potenzaKwp(), cer: $("cer").checked && potenzaKwp() < LIMITE_CER_KWP, agrivoltaico: $("agrivoltaico").checked,
    fasce_km: fasceKm().valori || FASCE_PREDEFINITE.slice(), lettura: lettura(), margine_m: numeroCampo("margine", 5, 0, 100),
    pezzo_min_m2: $("pezzo").value === "" ? null : numeroCampo("pezzo", null, 0, 1000000), area_gse: st.area ? st.area.COD_AC : null,
    consumo: st.consumo && $("cer").checked ? { ...st.consumo } : null,
    pendenza_norma_pct: numeroCampo("pendenza-norma", PENDENZA.norma, 1, 100), pendenza_prudente_pct: numeroCampo("pendenza-prudente", PENDENZA.prudente, 1, 100),
    sin_idonei: $("sin-idonei").checked, effetti_utente: Object.keys(st.effetti).length ? { ...st.effetti } : null,
    // D13 (decisione di Paolo, 02/12/2026): fascia delle strade senza classifica, predefinita 20 m
    fascia_strade_senza_classifica_m: numeroCampo("fascia-strade", 20, 0, 100) };
  }

  // ================================================================== 2b. «Personalizza» (tappa 5): effetto per gruppo o strato
  const strPersonalizzabili = () => ((st.info && st.info.strati) || []).filter((s) => s.personalizzabile !== undefined ? s.personalizzabile
    : EFFETTI_UTENTE.includes(s.effetto) || EFFETTI_UTENTE.includes(s.effetto_prudente));
  // D17 (decisione di Paolo, 02/12/2026): gli effetti imposti dalla legge non si allentano. Le opzioni sotto il minimo di legge
  // sono spente (con il motivo); uno strato che esclude per legge in tutte e due le letture ha il menu spento e il lucchetto.
  const GRAVITA = { segnala: 1, condiziona: 2, esclude: 3 };
  function lucchetto(s) {
    const l = h("span", "lucchetto-legge"); l.setAttribute("role", "img");
    l.setAttribute("aria-label", "effetto di legge"); l.title = `${EFFETTI[s.effetto_legge] || s.effetto_legge} per legge: ${s.norma_legge || "norma"}`;
    l.innerHTML = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path fill="currentColor" d="M4 7V5a4 4 0 0 1 8 0v2h1v8H3V7h1zm2 0h4V5a2 2 0 0 0-4 0v2z"/></svg>';
    return l;
  }
  function menuEffetto(id, etichetta, nota, s = null) {
    const sel = h("select"); sel.dataset.effetto = id; sel.setAttribute("aria-label", etichetta);
    const o0 = h("option", null, nota); o0.value = ""; sel.appendChild(o0);
    const minimo = s ? GRAVITA[s.effetto_legge] || 0 : 0;
    for (const e of EFFETTI_UTENTE) { const o = h("option", null, EFFETTI[e] + (GRAVITA[e] < minimo ? " (non sotto la legge)" : "")); o.value = e; o.disabled = GRAVITA[e] < minimo; sel.appendChild(o); }
    if (s && s.bloccato) sel.disabled = true;
    sel.value = st.effetti[id] || "";
    sel.addEventListener("change", () => { if (sel.value) st.effetti[id] = sel.value; else delete st.effetti[id]; segnaPersonalizza(); invalida(); aggiornaCollegamento(); });
    return sel;
  }
  function personalizza() {
    const box = $("personalizza"); if (!box) return;
    box.innerHTML = "";
    const strati = strPersonalizzabili();
    if (!strati.length) { box.appendChild(h("p", "aiuto", st.info ? "Nessuno strato dei vincoli nel registro di questo server." : "Gli strati arrivano dal server…")); segnaPersonalizza(); return; }
    const gruppi = [...new Set(strati.map((s) => s.gruppo))];
    for (const g of gruppi) {
      const nome = (st.info.gruppi && st.info.gruppi[g]) || NOMI_GRUPPI[g] || g, del = strati.filter((s) => s.gruppo === g);
      const div = h("div", "gruppo-effetto"), riga = h("div", "riga-effetto gruppo"); riga.dataset.id = g;
      riga.append(h("span", null, `${nome} (tutto il gruppo)`), menuEffetto(g, `Effetto del gruppo ${nome}`, "come la lettura"));
      div.appendChild(riga);
      const det = h("details"); det.appendChild(h("summary", null, `uno strato alla volta (${del.length})`));
      det.open = del.some((s) => st.effetti[s.id]);
      for (const s of del) {
        const r = h("div", "riga-effetto"); r.dataset.id = s.id;
        const t = h("span", null, s.nome);
        if (s.effetto_legge) t.prepend(lucchetto(s), " ");
        t.appendChild(h("small", null, `lettura «norma»: ${EFFETTI[s.effetto] || s.effetto}; «prudente»: ${EFFETTI[s.effetto_prudente || s.effetto] || s.effetto_prudente}`));
        if (s.effetto_legge) t.appendChild(h("small", "legge-nota", `per legge ${EFFETTI[s.effetto_legge] || s.effetto_legge} (${s.norma_legge || "norma"})${s.bloccato ? ": non modificabile" : ": si può cambiare solo la parte decisa da EuGEnio"}`));
        else if (s.origine_effetto === "decisione") t.appendChild(h("small", "legge-nota", "decisione di EuGEnio: modificabile"));
        r.append(t, menuEffetto(s.id, `Effetto dello strato ${s.nome}`, "come il gruppo", s)); det.appendChild(r);
      }
      div.appendChild(det); box.appendChild(div);
    }
    segnaPersonalizza();
  }
  function segnaPersonalizza() {
    const n = Object.keys(st.effetti).length;
    $("conta-personalizza").textContent = n ? `(${n} ${n === 1 ? "scelta" : "scelte"})` : "";
    document.querySelectorAll("#personalizza .riga-effetto").forEach((r) => r.classList.toggle("cambiata", !!st.effetti[r.dataset.id]));
    $("azzera-personalizza").disabled = !n;
  }
  $("azzera-personalizza").addEventListener("click", () => { st.effetti = {}; personalizza(); invalida(); aggiornaCollegamento(); });
  const effettiInCollegamento = () => Object.entries(st.effetti).map(([k, v]) => `${k}.${SIGLE[v]}`).join("~") || null;
  function effettiDaCollegamento(t) {
    const out = {};
    // alias dei vecchi id (D19: «pug_pptr_ucp» ora sono tre strati; DB: «er_ps267» due, per zona), per i collegamenti
    // salvati prima del 02/12/2026
    const alias = (st.info && st.info.alias_strati) || { pug_pptr_ucp: ["pug_pptr_ucp_esclude", "pug_pptr_ucp_condiziona", "pug_pptr_ucp_segnala"], er_ps267: ["er_ps267_z1", "er_ps267_z2"] };
    for (const x of String(t || "").split("~")) { const [k, v] = x.split("."); if (/^[a-z0-9_]{1,40}$/.test(k || "") && DA_SIGLA[v]) for (const id of alias[k] || [k]) if (!alias[k] || !(id in out)) out[id] = DA_SIGLA[v]; }
    return out;
  }
  $("analizza").addEventListener("click", () => analizza());
  async function analizza() {
    if (!potenzaKwp()) { messaggio("messaggio-analisi", "Scrivi la potenza di riferimento.", true); return; }
    const fk = fasceKm(); if (fk.errore) { messaggio("messaggio-analisi", fk.errore, true); return; }
    $("analizza").disabled = true; $("avanzamento-analisi").hidden = false; $("barra-analisi").style.width = "15%";
    try {
      if (st.righe.some((r) => !r.feature && r.foglio.value.trim())) { messaggio("messaggio-analisi", "Cerco le particelle…"); if (!(await trova(false))) throw new Error("prima correggi le particelle non trovate"); }
      if (!st.righe.some((r) => r.feature)) throw new Error("indica il terreno: dati catastali o «Scegli sulla mappa»");
      $("barra-analisi").style.width = "35%";
      if ($("cer").checked) { messaggio("messaggio-analisi", "Leggo l'area convenzionale del GSE…"); await areaGse(); await areaConsumo(); } else { st.area = null; st.areaGeo = null; st.consumo = null; }
      $("barra-analisi").style.width = "55%";
      messaggio("messaggio-analisi", "Analisi dei vincoli…");
      st.corpo = corpo();
      st.esito = await api("/api/fv-vincoli/analisi", st.corpo);
      st.impianti.clear(); st.gem = null;
      $("barra-analisi").style.width = "100%";
      messaggio("messaggio-analisi", `Analisi fatta: ${st.esito.giudizio}.`);
      $("scarica-relazione").disabled = false; $("scarica-relazione-docx").disabled = false; $("scarica-numeri").disabled = false; messaggio("messaggio-relazione", "");
      nelConfronto(st.esito, st.corpo);
      esiti(); disegna(); inquadra();
    } catch (e) {
      messaggio("messaggio-analisi", `Analisi non riuscita: ${e.message}`, true);
    } finally { $("analizza").disabled = false; $("avanzamento-analisi").hidden = true; aggiornaCollegamento(); }
  }

  // ================================================================== 3. esiti
  function pallino(sem) { const i = h("i", "semaforo"); i.style.background = SEMAFORI[sem] || SEMAFORI.grigio; i.setAttribute("aria-hidden", "true"); return i; }
  // «Concorrenza sulla rete» (tappa 4): progetti FV in iter nei comuni dentro le fasce, solo numeri aggregati
  // altri impianti da fonti rinnovabili di Global Energy Monitor (06/12/2026): numeri per fascia e i più vicini (CC BY 4.0)
  function altriImpianti(b, g) {
    b.appendChild(h("h4", null, "Altri impianti da fonti rinnovabili"));
    if (!g || !g.disponibile || !(g.fasce || []).length) { b.appendChild(h("p", "aiuto", (g && g.nota) || "Archivio di Global Energy Monitor non ancora disponibile su questo server.")); return; }
    const mw = (x) => `${num(x, x < 10 ? 1 : 0)} MW`, nmw = (x) => (x && x.n ? `${num(x.n)} · ${mw(x.mw)}` : "–");
    b.appendChild(R.tabella(["Entro", "Eolico", "Eolico in progetto", "Idro", "Bio", "Geo"], g.fasce.map((f) => [`${num(f.km, f.km % 1 ? 1 : 0)} km`,
      nmw(f.eolico.esercizio), nmw(f.eolico.in_progetto), nmw(f.idro.esercizio), nmw(f.bio.esercizio), nmw(f.geo.esercizio)]),
      { titolo: "Altri impianti da fonti rinnovabili per fascia (numero · MW)" }));
    b.appendChild(h("p", "aiuto", "Numero di impianti · MW, in esercizio salvo la colonna «Eolico in progetto»; Idro = idroelettrico, Bio = bioenergia, Geo = geotermia."));
    const v = g.vicini || [];
    if (v.length) b.appendChild(R.tabella(["Impianto", "Fonte", "Stato", "Potenza", "Distanza"], v.slice(0, 10).map((x) => [x.nome || "–", `${x.fonte_nome}${x.offshore ? " in mare" : ""}`, x.stato_nome || "", x.mw ? mw(x.mw) : "–", dist(x.distanza_m)]),
      { titolo: "Impianti più vicini", num: [3, 4] }));
    const note = ["Global Energy Monitor (CC BY 4.0): potenze e stati come li pubblica GEM, «in progetto» = annunciato, in pre-costruzione o in costruzione",
      "il fotovoltaico in esercizio è nella tabella sopra (OpenStreetMap e TZ-SAM); i progetti FV da 20 MW in su sono nella concorrenza sulla rete"];
    if (g.nota) note.push(g.nota);
    b.appendChild(h("p", "aiuto", `${note.join("; ")}. Accendi lo strato «Altri impianti da fonti rinnovabili» sulla mappa per vederli.`));
  }
  function concorrenzaRete(b, c) {
    b.appendChild(h("h4", null, "Concorrenza sulla rete"));
    const box = h("div", "concorrenza-rete"); b.appendChild(box);
    if (!c || !c.disponibile || !(c.fasce || []).length) { box.appendChild(h("p", "aiuto", (c && c.nota) || "Progetti in iter non ancora disponibili su questo server.")); return; }
    const mw = (x) => (x === null || x === undefined ? "–" : `${num(x, x < 10 ? 1 : 0)} MW`);
    const pu = c.fasce.some((f) => f.puglia), via = c.fasce.some((f) => f.via), gm = c.fasce.some((f) => f.gem);
    const nmw = (x) => (x ? `${num(x.n)} · ${mw(x.mw)}` : "–");
    // decisione di Paolo, 02/12/2026 (D1): niente stima pesata, solo totali lordi divisi per stato
    const righe = c.fasce.map((f) => [`${num(f.km, f.km % 1 ? 1 : 0)} km`, num(f.n_comuni), mw(f.stima_mw), f.econnextion ? mw(f.econnextion.mw) : "–",
      f.via ? `${num(f.via.n)} · ${mw(f.via.mw)}` : "–", ...(pu ? [f.puglia ? `${num(f.puglia.n)} · ${mw(f.puglia.mw)}` : "–"] : []),
      ...(gm ? [f.gem && f.gem.n ? nmw(f.gem) : "–"] : [])]);
    box.appendChild(R.tabella(["Entro", "Comuni", "MW in iter", "Terna", "VIA", ...(pu ? ["Puglia"] : []), ...(gm ? ["GEM"] : [])], righe,
      { titolo: "Progetti FV in iter nei comuni dentro le fasce", num: [1, 2, 3] }));
    if (via) {   // D2: VIA favorevoli scadute ed esito non noto a parte, fuori dal totale
      const st_ = (f, k) => ((f.via || {}).per_stato || []).find((x) => x.stato === k), ap = (f, k) => ((f.via || {}).a_parte || []).find((x) => x.stato === k);
      box.appendChild(R.tabella(["Entro", "Preliminare", "In corso", "Favorevole", "Scadute*", "Esito non noto*"], c.fasce.map((f) => [`${num(f.km, f.km % 1 ? 1 : 0)} km`,
        nmw(st_(f, "preliminare")), nmw(st_(f, "in_corso")), nmw(st_(f, "positivo")), nmw(ap(f, "scaduto")), nmw(ap(f, "sconosciuto"))]),
      { titolo: "Progetti in VIA per stato (numero · MW)" }));
      box.appendChild(h("p", "aiuto", "* Fuori dal totale: VIA favorevoli di più di 5 anni (il provvedimento può essere scaduto o l'impianto già realizzato) e procedure concluse senza esito noto."));
    }
    const ult = c.fasce[c.fasce.length - 1], dett = [];
    if (ult.econnextion && ult.econnextion.per_stato.length) dett.push(`richieste di connessione a Terna: ${ult.econnextion.per_stato.map((x) => `${x.stato} ${mw(x.mw)}`).join(", ")}`);
    if (ult.puglia) dett.push(`anagrafe FER della Puglia: ${ult.puglia.per_categoria.map((x) => `${x.nome} ${num(x.n)}, ${mw(x.mw)}`).join("; ")}`);
    if (ult.gem && ult.gem.n) dett.push(`Global Energy Monitor: ${(ult.gem.per_stato || []).filter((x) => x.n).map((x) => `${x.nome} ${num(x.n)}, ${mw(x.mw)}`).join("; ")}`);
    if (dett.length) box.appendChild(h("p", "aiuto", `Entro ${num(ult.km, ult.km % 1 ? 1 : 0)} km, per stato dell'iter – ${dett.join(" · ")}.`));
    const note = ["Colonne: MW in iter (per ogni comune il massimo tra le fonti); richieste di connessione a Terna (MW); progetti in VIA (numero · MW)" + (pu ? "; Puglia: autorizzati e in valutazione dell'anagrafe FER (numero · MW)" : "") + (gm ? "; GEM: progetti FV da 20 MW in su di Global Energy Monitor, annunciati, in pre-costruzione o in costruzione, per distanza dal terreno (numero · MW)" : ""),
      `MW in iter: per ogni comune il massimo tra le fonti (richieste di connessione a Terna, procedure di VIA del MASE e delle regioni${pu ? ", anagrafe FER della Puglia" : ""}${gm ? ", Global Energy Monitor" : ""}), non la somma, perché vedono in buona parte gli stessi progetti; i comuni contano per la quota della loro superficie dentro la fascia`,
      "progetti in VIA: un progetto su più comuni si divide in parti uguali",
      "totali lordi per stato, senza pesi"];
    if (c.doppioni_via) note.push(`${num(c.doppioni_via)} ${c.doppioni_via === 1 ? "progetto presente" : "progetti presenti"} in due portali VIA ${c.doppioni_via === 1 ? "contato" : "contati"} una volta`);
    if (c.nota) note.push(c.nota);
    box.appendChild(h("p", "aiuto", `${note.join("; ")}. Solo numeri elaborati: le fonti non permettono di mostrare i singoli progetti.`));
    const cc = c.cabina_primaria;
    if (cc) box.appendChild(h("p", "aiuto", `Cabina primaria più vicina: ${cc.nome || cc.codice_cp || "senza nome"} a ${dist(cc.distanza_m)}, saturazione ${cc.livello ? R.NOMI[cc.livello] || cc.livello : "senza dato"}${c.criticita_comune && c.criticita_comune.livello ? `; criticità del comune ${R.NOMI[c.criticita_comune.livello] || c.criticita_comune.livello}` : ""}.`));
    if ((c.archivi || []).length) box.appendChild(h("p", "aiuto", `Fonti: ${c.archivi.map((a) => a.attribuzione || a.nome).join("; ")}.`));
  }

  function chiaveValore(righe) {
    const dl = h("dl", "scheda-rete scheda-vincoli");
    for (const [k, v] of righe) { dl.append(h("dt", null, k)); const dd = h("dd"); if (v instanceof Node) dd.appendChild(v); else dd.textContent = v; dl.append(dd); }
    return dl;
  }
  const effetto = (e, L) => (L === "prudente" ? e.effetto_prudente || e.effetto : e.effetto);
  const m2breve = (x) => `${num(x)} m²`;
  function gruppiDomanda(box, d, L, domanda) {
    const gruppi = ((d.gruppi_letture && d.gruppi_letture[L]) || d.gruppi || []).filter((g) => (g.domanda || "vincoli") === domanda);
    for (const gr of gruppi) {
      const det = h("details", "gruppo-vincoli"); det.open = gr.semaforo === "rosso" || gr.semaforo === "giallo";
      const s = h("summary"); s.append(pallino(gr.semaforo), ` ${gr.nome} `, h("span", "aiuto-breve", `– ${NOMI_SEMAFORI[gr.semaforo]} (${gr.n} ${gr.n === 1 ? "strato" : "strati"})`));
      det.appendChild(s);
      const es = d.esiti.filter((e) => e.gruppo === gr.gruppo);
      const testoEffetto = (e) => (e.effetto_utente ? `${EFFETTI[e.effetto_utente] || e.effetto_utente}, scelta dell'analista; lettura «${L}»: ${EFFETTI[(e.effetti_originali || {})[L]] || (e.effetti_originali || {})[L] || "–"}`
        : `${EFFETTI[effetto(e, L)] || effetto(e, L)}${effetto(e, "prudente") !== e.effetto ? `; lettura «norma»: ${EFFETTI[e.effetto] || e.effetto}` : ""}`)
        + (e.origine_effetto === "legge" && e.effetto_legge ? "; effetto di legge" : e.origine_effetto === "decisione" && EFFETTI_UTENTE.includes(e.effetto) ? `; decisione di EuGEnio${e.effetto_legge ? `, per legge ${EFFETTI[e.effetto_legge]}` : ""}` : "");
      det.appendChild(R.tabella(["Strato", "Esito", "Quota", "Distanza", "Norma"], es.map((e) => [
        e.nome || e.strato, `${ESITI[e.esito] || e.esito} (${testoEffetto(e)})${e.nota ? ` – ${e.nota}` : ""}`,
        e.esito === "non_disponibile" ? "–" : `${num(100 * (e.quota || 0), 1)} %`, dist(e.distanza_m), e.norma || ""]), { titolo: gr.nome, num: [2, 3] }));
      det.appendChild(h("p", "aiuto", es.map((e) => `${e.nome}: ${e.fonte || ""}${e.licenza ? ` (${e.licenza})` : ""}${e.anno ? `, ${e.anno}` : ""}`).join(" · ")));
      notaGruppo(det, d, gr.gruppo);
      box.appendChild(det);
    }
    return gruppi.length;
  }
  // tappa 2: paesaggio e beni culturali, «cartografia ricognitiva, non certificativa» con i collegamenti per il vincolo vero
  function notaGruppo(det, d, gruppo) {
    const n = d.note_gruppi && d.note_gruppi[gruppo]; if (!n) return;
    const p = h("p", "aiuto nota-ricognitiva"); p.append(n.testo || "");
    (n.collegamenti || []).filter((c) => /^https?:\/\//.test(c.url || "")).forEach((c, k) => { p.append(k ? " · " : " Dove verificarlo: "); const a = h("a", null, c.testo || c.url); a.href = c.url; a.rel = "noopener"; a.target = "_blank"; p.appendChild(a); });
    det.appendChild(p);
  }
  function blocco(box, n, titolo, testo) {
    const sec = h("section", "domanda-vincoli"); sec.setAttribute("aria-label", titolo);
    const t = h("h3"); t.append(h("span", "n-domanda", String(n)), titolo); sec.appendChild(t);
    if (testo) sec.appendChild(h("p", "aiuto", testo));
    box.appendChild(sec); return sec;
  }
  function verificheNonFatte(box, d) {
    const v = h("section", "verifiche-non-fatte"); v.id = "verifiche-non-fatte";
    v.appendChild(h("h3", null, "Verifiche che questo controllo non fa"));
    v.appendChild(h("p", "aiuto", "Dati non aperti o non cartografati: vanno chiesti a chi li ha, in ogni caso."));
    const ul = h("ul"); ((d && d.verifiche_non_fatte) || VERIFICHE).forEach((x) => { const li = h("li"); li.append(h("b", null, x.voce), `: ${x.come} – ${x.chi}.`); ul.appendChild(li); });
    v.appendChild(ul); box.appendChild(v);
  }
  // 18/12/2026 (decisione di Paolo, opzione A): «Norme regionali e scadenze» – atti della regione del terreno e nazionali dal
  // registro normativo (fv_vincoli/norme.toml, nell'analisi in allegati.legislazione.norme): solo estremi, stato, prossima
  // scadenza e link ufficiali, nessuna interpretazione
  function normeRegionali(box, d) {
    const n = d && d.allegati && d.allegati.legislazione && d.allegati.legislazione.norme; if (!n) return;
    const s = h("section", "norme-regionali"); s.id = "norme-regionali"; s.setAttribute("aria-label", "Norme regionali e scadenze");
    s.appendChild(h("h3", null, "Norme regionali e scadenze"));
    s.appendChild(h("p", "aiuto", `Regione del terreno: ${n.regione || "non riconosciuta"}. Estremi degli atti, stato e prossima scadenza nota, dal registro di EuGEnio${n.verificato ? ` (aggiornato al ${n.verificato})` : ""}: fa fede il testo ufficiale.`));
    const link = (a) => { const u = a.url || a.url_copia; if (!u) return `verificato: ${a.verificato || "da confermare"}`;
      const x = h("a", null, a.url ? "testo ufficiale" : "copia non ufficiale"); x.href = u; x.rel = "noopener"; x.target = "_blank";
      const sp = h("span"); sp.append(x, ` (verificato: ${a.verificato || "da confermare"})`); return sp; };
    const scad = (a) => { const sc = a.scadenza || {}, t = [sc.data, sc.cosa].filter(Boolean).join(" – ");
      const altre = (a.altre_scadenze || []).map((x) => `${x.data} – ${x.cosa}`); return [t, ...altre].filter(Boolean).join("; ") || "–"; };
    const righe = (xs) => xs.map((a) => [a.estremi + (a.oggetto ? ` – «${a.oggetto}»` : ""), h("span", `stato-norma stato-norma-${String(a.stato || "").replace(/\W+/g, "-")}`, a.stato || "–"), scad(a), link(a)]);
    s.appendChild(h("h4", null, `Atti della regione${n.regione ? ` ${n.regione}` : ""}`));
    if ((n.atti || []).length) s.appendChild(R.tabella(["Atto", "Stato", "Prossima scadenza", "Testo"], righe(n.atti), { titolo: `Atti della regione ${n.regione || ""}` }));
    else s.appendChild(h("p", "aiuto", n.senza_atto ? `Nessun atto regionale sulle aree idonee: ${n.senza_atto.nota} (verificato il ${n.senza_atto.verificato}).` : "Nessun atto regionale nel registro per questa regione."));
    if ((n.nazionali || []).length) s.appendChild(h("h4", null, "Atti nazionali"));
    if ((n.nazionali || []).length) s.appendChild(R.tabella(["Atto", "Stato", "Prossima scadenza", "Testo"], righe(n.nazionali), { titolo: "Atti nazionali" }));
    box.appendChild(s);
  }
  // D9 (decisione di Paolo, 02/12/2026): i tre allegati della relazione anche nella pagina, in un riquadro a scomparsa
  // (legislazione regionale, verifiche non fatte automaticamente, licenze); testi da fv_vincoli/allegati.toml
  function allegatiPagina(box, d) {
    const a = d && d.allegati; if (!a || !a.legislazione) return;
    const det = h("details", "allegati-relazione"); det.id = "allegati-relazione";
    det.appendChild(h("summary", null, "Allegati della relazione: legislazione regionale, verifiche non fatte, licenze, registro dei rischi"));
    const g = a.legislazione, v = a.verifiche || {}, l = a.licenze || {};
    det.appendChild(h("h4", null, g.titolo));
    det.appendChild(h("p", "aiuto", `Regione del terreno: ${g.regione || "non riconosciuta"}. ${g.verificata ? `Testi verificati il ${g.verificata}` : "Testo generico"}${g.affidabilita ? `; fonti: ${g.affidabilita}` : ""}. Sintesi, non parere legale.`));
    det.appendChild(chiaveValore((g.voci || []).map((x) => [x.tema, x.testo])));
    if (g.ancora_da_verificare) det.appendChild(h("p", "aiuto", `Ancora da verificare presso la Regione: ${Array.isArray(g.ancora_da_verificare) ? g.ancora_da_verificare.join("; ") : g.ancora_da_verificare}.`));
    if ((g.cartografie || []).length) det.appendChild(R.tabella(["Valore", "Strati che trovano qualcosa"], g.cartografie.map((c) => {
      const t = c.strati.filter((x) => x.trovato !== false).map((x) => x.nome), n = c.strati.length - t.length;
      return [c.classe, `${t.join(", ")}${n ? `${t.length ? " · " : ""}${n} senza trovare nulla` : ""}`]; }), { titolo: "Valore legale delle cartografie" }));
    det.appendChild(h("h4", null, v.titolo || "Allegato 2"));
    if ((v.voci || []).length) det.appendChild(R.tabella(["Tipo", "Verifica", "Perché", "A chi chiedere"], v.voci.map((x) => [x.categoria_nome || x.categoria, x.voce, x.motivo, x.chi]), { titolo: "Verifiche non fatte automaticamente" }));
    det.appendChild(h("h4", null, l.titolo || "Allegato 3"));
    det.appendChild(h("p", "aiuto", `Licenza: ${l.licenza || "CC BY 4.0"}${l.asterisco ? "*" : ""}. ${l.testo_licenza || ""}`));
    if ((l.aggregati || []).length) det.appendChild(R.tabella(["Dato", "Licenza", "Perché solo numeri"], l.aggregati.map((x) => [x.nome, x.licenza, x.motivo]), { titolo: "Solo numeri aggregati" }));
    if ((l.non_mostrati || []).length) det.appendChild(R.tabella(["Strato", "Licenza", "Perché non si mostra"], l.non_mostrati.map((x) => [x.nome, x.licenza, x.motivo]), { titolo: "Usati nei calcoli, mai mostrati" }));
    (l.note || []).forEach((n) => det.appendChild(h("p", "aiuto", n)));
    // 10/12/2026: Allegato 4 – Registro dei rischi, nella lettura scelta
    const rr = a.rischi;
    if (rr) {
      const L = lettura(), righe = (rr.letture && rr.letture[L]) || rr.righe || [];
      det.appendChild(h("h4", null, rr.titolo || "Allegato 4 – Registro dei rischi"));
      det.appendChild(h("p", "aiuto", rr.introduzione || ""));
      if (righe.length) { const t = R.tabella(["Rischio", "Fonte (strato e licenza)", "Norma", "Effetto", "Condizione per procedere", "Ufficio da interpellare"],
        righe.map((x) => [x.rischio, x.fonte, x.norma || "–", h("span", `classe-idonee classe-idonee-${x.effetto === "esclude" ? "non_idonea" : "da_verificare"}`, x.effetto_testo || x.effetto), x.condizione,
          `${x.ufficio_nome}${x.in_allegato_2 ? " (vedi anche Allegato 2)" : ""}`]), { titolo: `Registro dei rischi (lettura «${L}»)` });
        t.classList.add("registro-rischi"); det.appendChild(t); }
      else det.appendChild(h("p", "aiuto", rr.nessuno || "Nessun elemento da registrare."));
    }
    box.appendChild(det);
  }
  // 10/12/2026 (richiesta di Paolo): scheda riassuntiva per tema in cima ai risultati (la stessa della prima pagina della
  // relazione): riassume gli esiti e il giudizio sintetico, non li sostituisce
  function schedaRiassuntiva(box, d, L) {
    const sch = d.scheda && (d.scheda[L] || d.scheda[d.lettura]); if (!sch || !sch.length) return;
    const sr = h("section", "scheda-riassuntiva"); sr.id = "scheda-riassuntiva"; sr.setAttribute("aria-label", "Scheda riassuntiva per tema");
    sr.appendChild(h("h3", null, `Scheda riassuntiva per tema (lettura «${L}»)`));
    sr.appendChild(R.tabella(["Tema", "Esito", "In breve"], sch.map((x) => [x.tema, h("span", `classe-idonee classe-idonee-${CLASSI_SCHEDA[x.classe] ? x.classe : "ordinaria"}`, x.classe_testo || CLASSI_SCHEDA[x.classe] || x.classe), x.frase]),
      { titolo: "Scheda riassuntiva per tema" }));
    sr.appendChild(h("p", "aiuto", "Riassume gli esiti e il giudizio sintetico, non li sostituisce: i dettagli sono più sotto e nell'allegato «Registro dei rischi»."));
    box.appendChild(sr);
  }
  // 10/12/2026: quota, pendenza media e superficie per fasce di pendenza; in evidenza la parte oltre la soglia della lettura
  function pendenzaPagina(b, d, L) {
    const p = d.pendenza; if (!p) return;
    b.appendChild(h("h4", null, "Pendenza del terreno"));
    if (!p.disponibile) { b.appendChild(h("p", "aiuto", `Pendenza non calcolata: ${p.nota || "quote del DTM non disponibili"}.`)); return; }
    const sg = L === "norma" ? +p.soglia_norma_pct : +p.soglia_prudente_pct, fs = (p.fasce || []).map((f) => ({ ...f, oltre: f.da >= sg }));
    const oltre = fs.filter((f) => f.oltre), qo = oltre.reduce((a, f) => a + (+f.quota || 0), 0), ao = oltre.reduce((a, f) => a + (+f.area_m2 || 0), 0);
    b.appendChild(chiaveValore([["Quota media", `${num(p.quota_media_m)} m (da ${num(p.quota_min_m)} a ${num(p.quota_max_m)} m)`],
      ["Pendenza media", `${num(p.pendenza_media_pct, 1)} % (90° percentile ${num(p.pendenza_p90_pct, 1)} %)`],
      [`Oltre la soglia «${L}» (${num(sg)} %)`, `${num(100 * qo, 1)} % del terreno, ${num(ao / 10000, 2)} ha: tolta dall'area utile`]]));
    const barra = h("div", "barra-pendenza"); barra.setAttribute("role", "img");
    barra.setAttribute("aria-label", `Superficie per fasce di pendenza: ${fs.map((f) => `${f.etichetta} ${num(100 * f.quota)} %`).join(", ")}`);
    fs.forEach((f, i) => { if (!(f.quota > 0)) return; const x = h("span", `fascia-pendenza${f.oltre ? " oltre-soglia" : ""}`); x.style.width = `${100 * f.quota}%`;
      if (!f.oltre) x.style.background = COLORI_PENDENZA[Math.min(i, COLORI_PENDENZA.length - 1)]; x.title = `${f.etichetta}: ${num(100 * f.quota, 1)} %`; if (f.quota >= 0.08) x.textContent = f.etichetta; barra.appendChild(x); });
    b.appendChild(barra);
    b.appendChild(R.tabella(["Pendenza", "Quota del terreno", "Ettari", "m²", `Soglia «${L}» (${num(sg)} %)`], fs.map((f) => [f.etichetta, `${num(100 * f.quota, 1)} %`, num(f.ettari, 2), num(f.area_m2), f.oltre ? "oltre la soglia: tolta dall'area utile" : ""]),
      { titolo: "Superficie per fasce di pendenza", num: [1, 2, 3] }));
    b.appendChild(h("p", "aiuto", `Soglie modificabili qui sopra («norma» ${num(p.soglia_norma_pct)} %, «prudente» ${num(p.soglia_prudente_pct)} %). ${p.nota || ""} Quote: ${p.attribuzione || ""}.`));
  }
  function producibilitaPagina(b, d) {
    const so = d.sole || {};
    b.appendChild(h("h4", null, "Producibilità stimata"));
    if (!so.kwh_kwp) { b.appendChild(h("p", "aiuto", so.nota || "Producibilità non disponibile.")); return; }
    const r = [["Producibilità specifica", `${num(so.kwh_kwp)} kWh/kWp all'anno`], [`Con la potenza di riferimento (${kw(d.potenza_kwp)})`, `${num(so.energia_mwh_riferimento, 1)} MWh all'anno`]];
    if (so.energia_mwh_installabile !== undefined) r.push([`Con la potenza installabile (${kw(d.potenza_installabile_kwp)})`, `${num(so.energia_mwh_installabile, 1)} MWh all'anno`]);
    if (so.inclinazione !== undefined && so.inclinazione !== null) r.push(["Moduli", `fissi, inclinati di ${num(so.inclinazione)}° ${so.orientamento === undefined || so.orientamento === null || +so.orientamento === 180 ? "verso sud" : `con orientamento ${num(so.orientamento)}° da nord`}`]);
    if (so.perdite_pct !== undefined && so.perdite_pct !== null) r.push(["Perdite di sistema", `${num(so.perdite_pct)} %`]);
    if (so.anni && so.anni[0]) r.push(["Anni del clima", `${so.anni[0]}–${so.anni[1]}${so.n_anni ? ` (${so.n_anni} anni)` : ""}`]);
    if (so.ghi_kwh_m2) r.push(["Radiazione globale orizzontale", `${num(so.ghi_kwh_m2)} kWh/m² all'anno${so.irradiazione_piano_kwh_m2 ? `; sul piano dei moduli ${num(so.irradiazione_piano_kwh_m2)} kWh/m²` : ""}`]);
    r.push(["Metodo", so.metodo || "–"]);
    if (so.fonte) r.push(["Fonte", so.fonte]);
    b.appendChild(chiaveValore(r));
    b.appendChild(h("p", "aiuto avvertenza-vincoli nota-producibilita", so.nota || "Stima indicativa, non sostituisce un calcolo di producibilità."));
  }
  function esiti() {
    const d = st.esito, box = $("esiti"); box.innerHTML = "";
    if (!d) { $("verso-autoconsumo-box").hidden = true; box.appendChild(h("p", "aiuto", "Indica il terreno e premi «Analizza».")); verificheNonFatte(box, null); return; }
    const L = d.giudizi && d.giudizi[lettura()] ? lettura() : (d.lettura || "norma"), tipo = d.tipo || (d.agrivoltaico ? "agrivoltaico" : "terra");
    const G = (d.giudizi && d.giudizi[L]) || { giudizio: d.giudizio, motivi: d.motivi }, par = d.parametri || {};
    const A = (d.aree && d.aree[L]) || null, scelta = A ? A[tipo] : { utile_m2: d.utilizzabile_m2, potenza_kwp: d.potenza_installabile_kwp, ha_mwp: d.ha_mwp };
    // giudizio
    const g = h("div", `giudizio giudizio-${GIUDIZI[G.giudizio] || "giallo"}`); g.setAttribute("role", "status");
    g.append(h("p", "giudizio-titolo", `Giudizio sintetico: ${G.giudizio}`));
    const altra = L === "norma" ? "prudente" : "norma";
    if (d.giudizi && d.giudizi[altra]) g.append(h("p", "aiuto nota-lettura-esiti", `Lettura «${L}» dei vincoli; con la lettura «${altra}»: ${d.giudizi[altra].giudizio}.`));
    const ul = h("ul"); (G.motivi || []).forEach((m) => ul.appendChild(h("li", null, m[0].toUpperCase() + m.slice(1)))); g.appendChild(ul);
    box.appendChild(g);
    schedaRiassuntiva(box, d, L);
    // tappa 5: «In breve», la risposta a ciascuna delle tre domande (come la pagina di riassunto della relazione)
    const rs = d.risposte && d.risposte[L];
    if (rs && rs.length) {
      const ib = h("section", "in-breve"); ib.setAttribute("aria-label", "In breve: le tre domande");
      rs.forEach((x, k) => { const c = h("div", `risposta sem-${x.semaforo || "grigio"}`); c.append(h("b", null, `${k + 1}. ${x.titolo}`), h("p", null, x.risposta)); ib.appendChild(c); });
      box.appendChild(ib);
    }
    // tappa 5: scelte dell'analista con la differenza rispetto alla lettura
    const sa = d.scelte_analista || [];
    if (sa.length) {
      const sc = h("details", "scelte-analista"); sc.open = true;
      sc.appendChild(h("summary", null, `Scelte dell'analista (${sa.length} ${sa.length === 1 ? "strato" : "strati"} con l'effetto cambiato)`));
      const ori = (r) => ({ norma: r.norma, prudente: r.prudente })[L], app = (r) => (r.applicato || {})[L] || r.scelto;
      const diff = (r) => (ori(r) === app(r) ? "uguale" : (GRAVITA[app(r)] > (GRAVITA[ori(r)] || 0) ? "più severa" : "meno severa"));
      const legge = (r) => { const g = r.legge || {}; return g.effetto ? `${EFFETTI[g.effetto] || g.effetto} (${g.norma || "norma"})` : g.origine === "decisione" ? "nessuno (decisione)" : "–"; };
      sc.appendChild(R.tabella(["Strato", "Scelta per", `Lettura «${L}»`, "Scelta", "Applicata", "Minimo di legge", "Differenza", "Sul terreno"], sa.map((r) => [r.nome || r.strato,
        r.scelta_da === "strato" ? "strato" : `gruppo «${NOMI_GRUPPI[r.gruppo] || r.gruppo}»`, EFFETTI[ori(r)] || ori(r) || "–", EFFETTI[r.scelto] || r.scelto, EFFETTI[app(r)] || app(r),
        legge(r), diff(r), ESITI[r.esito] || r.esito || "–"]),
      { titolo: "Scelte dell'analista" }));
      // D17: le scelte sotto il minimo di legge sono ignorate o applicate solo fino alla legge (lo dice il server)
      const avv = [...new Set(sa.map((r) => r.avviso).filter(Boolean))];
      if (avv.length) sc.appendChild(h("p", "aiuto avvertenza-vincoli", `Effetti di legge: ${avv.join("; ")}.`));
      // DA–DE (Paolo, 02/12/2026): nota degli strati abbassati dall'analista (aree PAI, PS267 zona 2, fasce stradali, parchi)
      const ns = [...new Set(sa.map((r) => r.nota_scelta).filter(Boolean))];
      if (ns.length) sc.appendChild(h("p", "aiuto avvertenza-vincoli nota-scelte", `Effetti abbassati dall'analista: ${ns.join(" ")}`));
      box.appendChild(sc);
    }
    box.appendChild(chiaveValore([
      ["Terreno", `${(d.particelle || []).map((p) => `${p.comune}${p.sezione ? ` sez. ${p.sezione}` : ""} fg. ${p.foglio} part. ${p.particella}`).join("; ") || "particelle della mappa"}`],
      ["Superficie del terreno", m2(d.superficie_m2)]]));

    // 1. Si può fare?
    let b = blocco(box, 1, "Si può fare?", "Aree idonee, zona agricola, uso del suolo e superficie utile nei due scenari.");
    const i = d.idoneita || {};
    const id = h("div", d.cer ? "riquadro-idonee in-evidenza" : "riquadro-idonee");
    id.appendChild(h("h4", null, d.cer ? "Aree idonee e area del GSE (CER)" : "Aree idonee (informazione)"));
    const cl = h("span", `classe-idonee classe-idonee-${CLASSI[i.classe] ? i.classe : "ordinaria"}`, i.classe_testo || CLASSI[i.classe] || i.classe || "–");
    if (i.classe_testo && CLASSI[i.classe]) cl.title = CLASSI[i.classe];
    const righeI = [["Classe", cl], ["Regime", { cer: "CER (sotto 1 MWp)", aree_idonee: "aree idonee", ordinario: "ordinario" }[i.regime] || i.regime || "–"], ["Procedura indicativa", i.procedura || "–"]];
    if (i.agricolo && i.agricolo.nota) righeI.push(["Zona agricola", i.agricolo.nota]);
    if (d.cer) righeI.push(["Area convenzionale GSE", d.area_gse ? `${d.area_gse} (${d.nota_area_gse || "verifica ufficiale: GSE"})` : "non letta dal servizio del GSE"]);
    if (d.cer && d.consumo) righeI.push(["Punto di consumo", `${d.consumo.indirizzo || "–"}: ${d.consumo.testo || "–"}`]);
    id.appendChild(chiaveValore(righeI));
    if (i.classe === "idonea_da_confermare" || i.condizionale) id.appendChild(h("p", "aiuto avvertenza-vincoli", "Il criterio è soddisfatto secondo i dati disponibili, ma la fonte non è ufficiale (per esempio OpenStreetMap) o dipende dal piano comunale: gli effetti dell'area idonea valgono solo se confermati."));
    if ((i.motivi || []).length) { const u = h("ul"); i.motivi.forEach((m) => u.appendChild(h("li", null, String(m)[0].toUpperCase() + String(m).slice(1)))); id.appendChild(u); }
    if ((i.effetti || []).length) id.appendChild(h("p", "aiuto", `Effetti: ${i.effetti.join("; ")}.`));
    if ((i.criteri || []).length) id.appendChild(R.tabella(["Criterio", "Testo", "Soddisfatto", "Misura"], i.criteri.map((x) => [x.codice || "", x.testo || "", x.soddisfatto === true ? "sì" : x.soddisfatto === false ? "no" : "–", x.misura || ""]), { titolo: "Criteri delle aree idonee" }));
    if ((i.avvertenze || []).length) id.appendChild(h("p", "aiuto", `Avvertenze: ${i.avvertenze.join("; ")}.`));
    else if (i.nota && !(i.motivi || []).length) id.appendChild(h("p", "aiuto", i.nota));
    if (d.cer) id.appendChild(h("p", "aiuto", "Per la CER l'area idonea non serve per la deroga al divieto del FV a terra in area agricola."));
    b.appendChild(id);
    gruppiDomanda(b, d, L, "si_puo_fare");
    b.appendChild(h("h4", null, `Area utile (lettura «${L}»)`));
    if (A) {
      b.appendChild(R.tabella(["Scenario", "Utile", "Quota", "di cui condizionata", "Esclusa dai vincoli", "Potenza installabile"], ["terra", "agrivoltaico"].map((sc) => { const x = A[sc];
        return [`${SCENARI[sc]}${sc === tipo ? " (scelto)" : ""}`, m2breve(x.utile_m2), `${num(100 * x.utile_m2 / (d.superficie_m2 || 1))} %`, m2breve(x.condizionata_m2), m2breve(x.vincoli_m2), `${kw(x.potenza_kwp)} (${num(x.ha_mwp, 1)} ha/MWp)`]; }),
        { titolo: "Area utile nei due scenari", num: [1, 2, 3, 4, 5] }));
    }
    b.appendChild(chiaveValore([
      ["Potenza di riferimento", `${kw(d.potenza_kwp)}: ${scelta.potenza_kwp >= d.potenza_kwp ? "la superficie utile basta" : `la superficie utile non basta (ne servono ${m2(d.superficie_necessaria_m2)})`}`],
      ["Pendenza esclusa", `oltre il ${num(par.pendenza_norma_pct ?? 20)} % nella lettura «norma», oltre il ${num(par.pendenza_prudente_pct ?? 15)} % nella «prudente»`],
      ["SIN", par.sin_idonei === false ? "non considerati aree idonee (scelta dell'utente)" : "considerati aree idonee (art. 11-bis D.Lgs. 190/2024)"],
      ["Strade senza classifica", `fascia di ${num(par.fascia_strade_senza_classifica_m ?? 20)} m (DBTR dell'Emilia-Romagna; predefinita 20 m)`],
      ["Parametri", `margine dai confini ${num(d.margine_m)} m, pezzo minimo ${num(A ? A[tipo].pezzo_min_m2 || d.pezzo_min_m2 : d.pezzo_min_m2)} m²${d.pezzo_min_automatico ? ` (${d.pezzo_min_regola || "dalla potenza"})` : ""}${A && A[tipo].pezzi_scartati ? ` (${num(A[tipo].pezzi_scartati)} pezzi scartati, ${m2breve(A[tipo].scartata_m2)})` : ""}`]]));
    if (A && A[tipo].geometria_riservata) b.appendChild(h("p", "aiuto", "L'area utile non si disegna sulla mappa e non si scarica: la tagliano strati con licenza chiusa, di cui si danno solo le superfici."));
    pendenzaPagina(b, d, L);
    statoUtile();
    const tab = d.particelle_tabella || [];
    if (tab.length) b.appendChild(h("h4", null, `Per particella (lettura «${L}»)`));
    if (tab.length) b.appendChild(R.tabella(["Particella", "Superficie", "Esclusa", "Motivo", "Condizionata", "Utile a terra", "Utile agrivoltaico"], tab.map((p) => { const x = p.letture[L];
      return [p.foglio ? `${p.comune || ""} fg. ${p.foglio} part. ${p.particella}` : p.riferimento, m2breve(p.superficie_m2), m2breve(x.esclusa_m2), x.motivi.join("; ") || "–", m2breve(x.condizionata_m2), m2breve(x.utile_terra_m2), m2breve(x.utile_agrivoltaico_m2)]; }),
      { titolo: "Per particella", num: [1, 2, 4, 5, 6] }));

    // 2. Dove sono i vincoli?
    b = blocco(box, 2, "Dove sono i vincoli?", "Ambiente, paesaggio, beni culturali e pericolosità: esito sul terreno, quota coperta, distanza e norma.");
    if (!gruppiDomanda(b, d, L, "vincoli")) b.appendChild(h("p", "aiuto", "Nessuno strato di vincoli è ancora nel registro di questo server."));
    if (d.paesaggio_verificato === false) b.appendChild(h("p", "aiuto avvertenza-vincoli", "Paesaggio e beni culturali non sono ancora verificati (strati non disponibili): il giudizio non può essere migliore di «da verificare»."));

    // 3. Cosa c'è intorno?
    b = blocco(box, 3, "Cosa c'è intorno?", "Impianti FV già realizzati nelle fasce scelte, concorrenza sulla rete (progetti in iter), cabina primaria più vicina, producibilità.");
    const cu = d.cumulo || {};
    b.appendChild(h("h4", null, "Impianti FV esistenti per fascia"));
    if ((cu.fasce || []).length && cu.disponibile !== false) {
      b.appendChild(R.tabella(["Entro", "Impianti", "OSM", "TZ-SAM", "Superficie", "MWp stimati dalla superficie"], cu.fasce.map((f) => [`${num(f.km, f.km % 1 ? 1 : 0)} km`, num(f.n), num(f.n_osm), num(f.n_tzsam), `${num(f.ettari, 1)} ha`, `${num(f.mwp, 1)} MWp`]),
        { titolo: "Cumulo per fascia", num: [1, 2, 3, 4, 5] }));
      // D16: nota di licenza TZ-SAM sotto la tabella del cumulo (spiega l'asterisco della licenza dei risultati)
      if (cu.nota_nc) b.appendChild(h("p", "aiuto nota-tzsam", (d.licenze && d.licenze.nota_nc) || "* I numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: quella parte si può riusare solo per scopi non commerciali."));
      const note = [`Numeri sommati senza doppioni${cu.doppioni ? ` (${num(cu.doppioni)} impianti TZ-SAM già contati con OSM)` : ""}`];
      if (cu.piu_vicino_m !== null && cu.piu_vicino_m !== undefined) note.push(`impianto più vicino a ${dist(cu.piu_vicino_m)}`);
      note.push("MWp stimati dalla superficie degli impianti");
      const cc = cu.cabina_primaria; if (cc && cc.distanza_m !== undefined) note.push(`cabina primaria più vicina (${cc.nome || cc.codice_cp || "senza nome"}) a ${dist(cc.distanza_m)}`);
      if (cu.nota) note.push(cu.nota);
      b.appendChild(h("p", "aiuto", `${note.join("; ")}. Accendi gli strati «Impianti FV esistenti» sulla mappa per vederli.`));
    } else b.appendChild(h("p", "aiuto", cu.nota || "Censimento degli impianti non ancora disponibile."));
    const ipc = (cu.indici || {}).ipc_puglia;          // IPC del Criterio A: solo per i terreni in Puglia (regola pugliese)
    if (ipc && ipc.applicabile && ipc.valore !== null && ipc.valore !== undefined)
      b.appendChild(h("p", "aiuto ipc-puglia", `Indice di pressione cumulativa (IPC, Criterio A della D.G.R. Puglia 2122/2012 e D.D. 162/2014), indicativo: ${num(ipc.valore, 2)} senza l'impianto in progetto, ${num(ipc.valore_con_progetto, 2)} con l'impianto (soglia ${num(ipc.soglia)}; raggio dell'area di valutazione ${dist(ipc.r_ava_m)})${ipc.supera || ipc.supera_con_progetto ? " – oltre la soglia: possibile criticità" : ""}. ${ipc.nota || ""}.`));
    altriImpianti(b, d.impianti_fer);
    concorrenzaRete(b, d.concorrenza);
    const re = d.rete || {}, cp = re.piu_vicina || (re.cabine || [])[0];
    b.appendChild(h("h4", null, "Cabina primaria più vicina"));
    if (cp) {
      b.appendChild(chiaveValore([["Cabina", `${cp.nome || cp.codice_cp || "–"}${cp.gestore ? ` (${cp.gestore})` : ""}`], ["Distanza dal terreno", `${dist(cp.distanza_m)} in linea d'aria`],
        ["Saturazione", cp.livello ? R.NOMI[cp.livello] || cp.livello : "senza dato"], ["Area GSE (solo codice)", cp.area_gse || "–"]]));
      if ((re.cabine || []).length > 1) b.appendChild(R.tabella(["Altre cabine", "Area GSE (codice)", "Distanza", "Saturazione"], re.cabine.slice(1).map((x) => [x.nome || x.codice_cp || "–", x.area_gse || "–", dist(x.distanza_m), x.livello ? R.NOMI[x.livello] || x.livello : "senza dato"]), { titolo: "Altre cabine primarie vicine", num: [2] }));
    } else b.appendChild(h("p", "aiuto", re.nota || "Dati della rete non disponibili."));
    reteRtn(b, d.rete_rtn);
    gruppiDomanda(b, d, L, "intorno");
    // (18/12/2026, opzione A di Paolo) famiglie raggiunte da FTTH nel comune del terreno: SOLO A VIDEO (licenza AGCOM da
    // confermare), mai nella relazione, nel CSV o nel confronto; un numero per comune, niente legame con le particelle
    if (window.EUGENIO_BANDA_LARGA) EUGENIO_BANDA_LARGA.riquadro(b, ((st.corpo && st.corpo.particelle) || []).map((p) => p.comune), { prova: R.PROVA });
    producibilitaPagina(b, d);

    normeRegionali(box, d);
    verificheNonFatte(box, d);
    allegatiPagina(box, d);
    // fonti e avvertenza
    const fonti = h("details", "fonti-vincoli"); fonti.appendChild(h("summary", null, "Fonti e licenze"));
    const fl = h("ul"); (d.fonti || []).forEach((f) => { const li = h("li"); if (f.url) { const a = h("a", null, f.testo); a.href = f.url; li.appendChild(a); } else li.textContent = f.testo; fl.appendChild(li); });
    fonti.appendChild(fl);
    if (d.licenze && d.licenze.testo) { const pl = h("p", `aiuto licenza-risultati${d.licenze.relazione === "CC BY-SA 4.0" ? " licenza-sa" : ""}`); pl.append(d.licenze.testo, " ");
      if (d.licenze.url) { const a = h("a", null, d.licenze.relazione); a.href = d.licenze.url; a.rel = "noopener"; a.target = "_blank"; pl.appendChild(a); } fonti.appendChild(pl); if (d.licenze.relazione === "CC BY-SA 4.0") fonti.open = true; }
    box.appendChild(fonti);
    box.appendChild(h("p", "aiuto avvertenza-vincoli", d.avvertenza || ""));
    versoAutoconsumo(d, scelta, L, tipo);
    confronto();
  }
  // 26/12/2026: passaggio a «Calcolo FV in autoconsumo» con comune, centro del terreno, moduli e potenza (la minore tra quella di
  // riferimento e quella installabile nella lettura scelta). Con p e kwp la pagina torna qui senza rifare l'analisi
  function versoAutoconsumo(d, scelta, L, tipo) {
    const so = d.sole || {}, rif = +d.potenza_kwp || 0, inst = scelta && Number.isFinite(+scelta.potenza_kwp) ? +scelta.potenza_kwp : null, kwp = inst === null ? rif : Math.min(rif || inst, inst);
    const box = $("verso-autoconsumo-box"), c = d.centroide || [], istat = (d.particelle && d.particelle[0] && d.particelle[0].istat) || (d.comune && d.comune.istat);
    box.hidden = !(kwp > 0) || !istat;
    if (box.hidden) return;
    const q = new URLSearchParams({ istat, kwp: String(Math.round(kwp * 10) / 10) });
    if (Number.isFinite(c[0]) && Number.isFinite(c[1])) { q.set("lat", c[1].toFixed(5)); q.set("lon", c[0].toFixed(5)); }
    if (Number.isFinite(so.inclinazione)) q.set("incl", so.inclinazione);
    if (Number.isFinite(so.orientamento)) q.set("az", so.orientamento - 180);       // qui 180 = sud, là 0 = sud
    if (Number.isFinite(so.perdite_pct)) q.set("perdite", so.perdite_pct);
    q.set("tipo", tipo === "agrivoltaico" ? "agri" : "terra"); q.set("da", "vincoli");
    const p = new URLSearchParams(location.search).get("p"); if (p) q.set("p", p);
    $("verso-autoconsumo").href = `fv-autoconsumo.html?${q}`;
    $("verso-autoconsumo-nota").textContent = `Apre «Calcolo FV in autoconsumo» con ${kw(kwp)}: ${inst !== null && inst < rif ? `la potenza che sta nell'area utile (lettura «${L}»), minore di quella di riferimento` : "la potenza di riferimento, che sta nell'area utile"}.`;
  }
  // 18/12/2026 (decisione di Paolo, opzione B): linea AT/AAT e stazione RTN più vicine a qualunque distanza; solo
  // informazione (gli effetti degli strati non cambiano), niente cavidotto stimato; posizioni OpenStreetMap (ODbL)
  function reteRtn(b, r) {
    if (!r) return;
    b.appendChild(h("h4", null, "Rete di trasmissione nazionale (RTN)"));
    if (!r.disponibile) { b.appendChild(h("p", "aiuto rete-rtn", `Linea AT/AAT e stazione RTN più vicine: ${r.nota || "dati non disponibili"}.`)); return; }
    const box = h("div", "rete-rtn"); b.appendChild(box);
    box.appendChild(chiaveValore([["Linea AT/AAT più vicina", testoLinea(r.linea)], ["Distanza dalla linea", r.linea ? `${dist(r.linea.distanza_m)} in linea d'aria` : "–"],
      ["Stazione RTN più vicina", testoStazione(r.stazione)], ["Distanza dalla stazione", r.stazione ? `${dist(r.stazione.distanza_m)} in linea d'aria` : "–"]]));
    box.appendChild(h("p", "aiuto nota-rtn", `${r.nota_distanza || RTN_NOTA}. ${r.nota_capacita || RTN_CAPACITA}.${r.nota ? ` ${r.nota[0].toUpperCase()}${r.nota.slice(1)}.` : ""} Posizioni: ${r.attribuzione || RTN_ATTR}.`));
  }
  // (08/12/2026, Paolo: «permetti anche di scaricare la relazione in docx») stessa relazione anche in Word, da completare
  async function scaricaRelazione(formato) {
    if (!st.esito || !st.corpo) return;
    const b = $(formato === "docx" ? "scarica-relazione-docx" : "scarica-relazione"); b.disabled = true;
    messaggio("messaggio-relazione", `Preparo la relazione in ${formato === "docx" ? "Word" : "PDF"}…`);
    try {
      let blob, nome = `vincoli_fv.${formato}`;
      if (R.PROVA) { st.ultimaRelazione = corpoRelazione(); st.ultimoFormato = formato; blob = formato === "docx" ? new Blob(["PK prova"], { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" }) : pdfProva(); }
      else {
        const r = await fetch(`/api/fv-vincoli/relazione?formato=${formato}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpoRelazione()) });
        valutazioniRimaste(r.headers.get("X-EuGEnio-Valutazioni"));
        if (!r.ok) { const d = await r.json().catch(() => null); throw new Error(erroreRisposta(r, d)); }
        blob = await r.blob();
        const RP = window.EUGENIO_REPORT; nome = (RP && RP.nomeDaIntestazione(r.headers.get("Content-Disposition"))) || nome;
      }
      R.scaricaBlob(blob, nome);
      messaggio("messaggio-relazione", `Download avviato: ${nome}.`);
    } catch (e) { messaggio("messaggio-relazione", `Relazione non preparata: ${e.message}.`, true); }
    finally { b.disabled = false; }
  }
  $("scarica-relazione").addEventListener("click", () => scaricaRelazione("pdf"));
  $("scarica-relazione-docx").addEventListener("click", () => scaricaRelazione("docx"));

  // ================================================================== file scaricabili (V3 e V6)
  // numeri dell'analisi (area utile, per particella, cumulo per fascia, concorrenza, cabina): decisione di Paolo, 02/12/2026
  // (D16): CC BY 4.0, CC BY-SA 4.0 solo se uno strato CC BY-SA (alluvioni ISPRA, IFFI) trova qualcosa; con numeri TZ-SAM
  // «CC BY 4.0*» e la nota CC BY-NC per quella parte. L'area utile in GeoJSON ha la stessa licenza della relazione, solo se
  // non la taglia nessuno strato con licenza chiusa (V3)
  const licenzaNumeri = () => { const d = st.esito || {}, nc = !!(d.cumulo && d.cumulo.nota_nc), sa = !!(d.licenze && d.licenze.numeri === "CC BY-SA 4.0");
    const nomi = sa ? (d.licenze.strati_sa || []).map((x) => x.nome).join(", ") : "";
    const nota = nc ? `; ${(d.licenze && d.licenze.nota_nc) || "* i numeri degli impianti FV esistenti includono dati TZ-SAM di TransitionZero, con licenza CC BY-NC 4.0: quella parte si può riusare solo per scopi non commerciali"}` : "";
    if (sa) return `CC BY-SA 4.0${nc ? "*" : ""} (strati CC BY-SA 4.0 trovano vincoli sul terreno o vicino: ${nomi}; chi lo riusa o lo modifica lo distribuisce con la stessa licenza)${nota}`;
    return `CC BY 4.0${nc ? "*" : ""}${nota}`; };
  const nomeBase = () => { const p = (st.esito && st.esito.particelle) || []; return `vincoli_fv_${p.length ? String(p[0].riferimento).toLowerCase().replace(/[^a-z0-9]+/g, "_") : "terreno"}`; };
  $("scarica-numeri").addEventListener("click", () => {
    const d = st.esito; if (!d) return;
    const L = lettura(), A = d.aree && d.aree[L], cu = d.cumulo || {}, re = d.rete || {}, cp = re.piu_vicina || (re.cabine || [])[0], par = d.parametri || {};
    const sez = [{ titolo: `Area utile (lettura «${L}»)`, intestazioni: ["Scenario", "Utile m²", "Esclusa dai vincoli m²", "Condizionata m²", "Potenza installabile kWp"],
      righe: A ? ["terra", "agrivoltaico"].map((sc) => [SCENARI[sc], A[sc].utile_m2, A[sc].vincoli_m2, A[sc].condizionata_m2, A[sc].potenza_kwp]) : [] },
    { titolo: `Per particella (lettura «${L}»)`, intestazioni: ["Particella", "Superficie m²", "Esclusa m²", "Motivo", "Condizionata m²", "Utile FV a terra m²", "Utile agrivoltaico m²"],
      righe: (d.particelle_tabella || []).map((p) => { const x = p.letture[L]; return [p.foglio ? `${p.comune || ""} fg. ${p.foglio} part. ${p.particella}` : p.riferimento, p.superficie_m2, x.esclusa_m2, x.motivi.join("; "), x.condizionata_m2, x.utile_terra_m2, x.utile_agrivoltaico_m2]; }) },
    { titolo: "Impianti FV esistenti per fascia (OSM e TZ-SAM sommati senza doppioni)", intestazioni: ["Entro km", "Impianti", "di cui OSM", "di cui TZ-SAM", "Ettari", "MWp stimati"],
      righe: (cu.fasce || []).map((f) => [f.km, f.n, f.n_osm, f.n_tzsam, f.ettari, f.mwp]) },
    { titolo: "Cabina primaria più vicina", intestazioni: ["Cabina", "Distanza m", "Saturazione", "Area GSE (solo codice)"], righe: cp ? [[cp.nome || cp.codice_cp || "", cp.distanza_m, cp.livello || "", cp.area_gse || ""]] : [] },
    ...sezioniRtn(d.rete_rtn),
    ...sezioniGem(d.impianti_fer),
    ...sezioniConcorrenza(d.concorrenza),
    { titolo: "Giudizio e parametri", intestazioni: ["Voce", "Valore"], righe: [["Giudizio", (d.giudizi && d.giudizi[L] || d).giudizio], ["Classe delle aree idonee", (d.idoneita || {}).classe || ""],
      ["Lettura", L], ["Margine dai confini m", d.margine_m], ["Pezzo minimo m²", A ? A[d.tipo].pezzo_min_m2 : d.pezzo_min_m2], ["Pendenza esclusa norma %", par.pendenza_norma_pct], ["Pendenza esclusa prudente %", par.pendenza_prudente_pct],
      ["SIN aree idonee", par.sin_idonei === false ? "no" : "sì"], ["Fascia strade senza classifica m", par.fascia_strade_senza_classifica_m ?? 20]] },
    // D9: l'allegato 2 della relazione come elenco (gemella di fv_vincoli.allegati.righe_csv)
    { titolo: "Allegato 2 – Verifiche non fatte automaticamente", intestazioni: ["Tipo", "Verifica", "Perché", "A chi chiedere"],
      righe: ((d.allegati && d.allegati.verifiche && d.allegati.verifiche.voci) || []).map((x) => [x.categoria_nome || x.categoria, x.voce, x.motivo, x.chi]) },
    { titolo: "Scelte dell'analista (effetto cambiato rispetto alla lettura; mai sotto il minimo di legge)", intestazioni: ["Strato", "Scelta per", "Lettura norma", "Lettura prudente", "Scelta",
      "Applicata norma", "Applicata prudente", "Minimo di legge", "Norma del minimo", `Rispetto a «${L}»`, "Avviso"],
      righe: (d.scelte_analista || []).map((r) => [r.nome || r.strato, r.scelta_da === "strato" ? "strato" : `gruppo ${r.gruppo}`, r.norma, r.prudente, r.scelto,
        (r.applicato || {}).norma || r.scelto, (r.applicato || {}).prudente || r.scelto, (r.legge || {}).effetto || "", (r.legge || {}).norma || "", (r.differenza || {})[L] || r.differenza_lettura, [r.avviso || r.nota, r.nota_scelta].filter(Boolean).join(" ")]) }];
    R.csv(`${nomeBase()}_numeri.csv`, sez, [`Licenza di questo file: ${licenzaNumeri()}`,
      ...(d.concorrenza && d.concorrenza.disponibile ? ["Concorrenza sulla rete: solo numeri aggregati per fascia (fonti con licenza non dichiarata o riservata: Terna, MASE, portali regionali, SIT Puglia); nessun dato dei singoli progetti"] : []),
      ...(d.rete_rtn && d.rete_rtn.disponibile ? [`Linea AT/AAT e stazione RTN: ${d.rete_rtn.nota_distanza || RTN_NOTA}; ${d.rete_rtn.nota_capacita || RTN_CAPACITA}; posizioni ${d.rete_rtn.attribuzione || RTN_ATTR}`] : []),
      ...(d.fonti || []).map((f) => `Fonte: ${f.testo}`), d.avvertenza || ""]);
  });
  // area utile in GeoJSON (V3, tappa 5): un elemento per scenario dove la geometria si può dare; gemella di
  // fv_vincoli.analisi.area_utile_geojson (stesse proprietà). Licenza CC BY 4.0, CC BY-SA 4.0 se la tagliano strati CC BY-SA.
  // D16: stessa licenza della relazione (CC BY-SA 4.0 solo se uno strato CC BY-SA trova qualcosa)
  const licenzaUtile = (a) => { const l = st.esito && st.esito.licenze && st.esito.licenze.area_utile;
    return l === "CC BY 4.0" || l === "CC BY-SA 4.0" ? l : (a.tagliata_da || []).some((t) => /SA/i.test(t.licenza || "")) ? "CC BY-SA 4.0" : "CC BY 4.0"; };
  // D4 (decisione di Paolo, 02/12/2026): concorrenza nel CSV, solo numeri aggregati per fascia (colonne per stato, righe a
  // parte D2, Econnextion, fonte prevalente) e una riga per la cabina primaria (distanza, saturazione)
  // altri impianti da fonti rinnovabili di Global Energy Monitor (CC BY 4.0, 06/12/2026): numeri per fascia nel CSV
  // 18/12/2026: linea AT/AAT e stazione RTN più vicine nel CSV (distanze come numeri, in metri)
  function sezioniRtn(r) {
    if (!r || !r.disponibile) return [];
    const l = r.linea, s = r.stazione;
    return [{ titolo: `Rete di trasmissione nazionale: linea AT/AAT e stazione RTN più vicine (${r.nota_distanza || RTN_NOTA}; ${r.nota_capacita || RTN_CAPACITA})`,
      intestazioni: ["Elemento", "Nome", "Tipo", "Tensione", "Gestore", "Distanza m"],
      righe: [["Linea AT/AAT più vicina", l ? l.nome || "" : "non trovata", l ? l.tipo_testo || "" : "", l ? l.tensione || "" : "", l ? l.gestore || "" : "", l ? l.distanza_m : null],
        ["Stazione RTN più vicina", s ? s.nome || "" : "non trovata", s ? "stazione RTN" : "", s ? s.tensione || "" : "", s ? s.gestore || "" : "", s ? s.distanza_m : null]] }];
  }
  function sezioniGem(g) {
    if (!g || !g.disponibile || !(g.fasce || []).length) return [];
    const nm = (x) => [(x || {}).n, (x || {}).mw];
    return [{ titolo: "Altri impianti da fonti rinnovabili per fascia (Global Energy Monitor, CC BY 4.0)", intestazioni: ["Entro km", "Eolico in esercizio n", "Eolico in esercizio MW",
      "Eolico in progetto n", "Eolico in progetto MW", "di cui in mare MW", "Idroelettrico n", "Idroelettrico MW", "Bioenergia n", "Bioenergia MW", "Geotermia n", "Geotermia MW", "FV in progetto da 20 MW n", "FV in progetto da 20 MW MW"],
      righe: g.fasce.map((f) => [f.km, ...nm(f.eolico.esercizio), ...nm(f.eolico.in_progetto), (f.eolico.in_progetto_mare || {}).mw, ...nm(f.idro.esercizio), ...nm(f.bio.esercizio), ...nm(f.geo.esercizio), ...nm(f.fv_in_progetto)]) }];
  }
  function sezioniConcorrenza(c) {
    if (!c || !c.disponibile || !(c.fasce || []).length) return [];
    const stv = (f, k) => ((f.via || {}).per_stato || []).find((x) => x.stato === k) || {}, ap = (f, k) => ((f.via || {}).a_parte || []).find((x) => x.stato === k) || {};
    const stati = [...new Set(c.fasce.flatMap((f) => ((f.econnextion || {}).per_stato || []).map((x) => x.stato)))];
    const pu = c.fasce.some((f) => f.puglia), cat = (f, k) => ((f.puglia || {}).per_categoria || []).find((x) => x.categoria === k) || {};
    const gm = c.fasce.some((f) => f.gem);
    const righe = c.fasce.map((f) => { const fp = f.fonte_prevalente || {};
      return [f.km, f.n_comuni, f.stima_mw, stv(f, "preliminare").n, stv(f, "preliminare").mw, stv(f, "in_corso").n, stv(f, "in_corso").mw, stv(f, "positivo").n, stv(f, "positivo").mw,
        ap(f, "scaduto").n, ap(f, "scaduto").mw, ap(f, "sconosciuto").n, ap(f, "sconosciuto").mw, (f.econnextion || {}).mw,
        ...stati.map((k) => (((f.econnextion || {}).per_stato || []).find((x) => x.stato === k) || {}).mw),
        ...(pu ? [cat(f, "in_valutazione").n, cat(f, "in_valutazione").mw, cat(f, "autorizzato").n, cat(f, "autorizzato").mw] : []),
        fp.econnextion, fp.via, fp.puglia, ...(gm ? [(f.gem || {}).n, (f.gem || {}).mw, fp.gem] : [])]; });
    const cc = c.cabina_primaria;
    return [{ titolo: "Concorrenza sulla rete: progetti FV in iter per fascia (totali lordi, solo numeri aggregati)", intestazioni: ["Entro km", "Comuni", "MW in iter (massimo tra le fonti)",
      "VIA preliminare n", "VIA preliminare MW", "VIA in corso n", "VIA in corso MW", "VIA favorevole n", "VIA favorevole MW",
      "VIA favorevoli scadute (più di 5 anni) n, fuori totale", "VIA favorevoli scadute MW, fuori totale", "Esito non noto n, fuori totale", "Esito non noto MW, fuori totale",
      "Richieste a Terna MW", ...stati.map((k) => `Terna ${k} MW`), ...(pu ? ["Puglia in valutazione n", "Puglia in valutazione MW", "Puglia autorizzati n", "Puglia autorizzati MW"] : []),
      "Comuni con fonte prevalente Terna", "Comuni con fonte prevalente VIA", "Comuni con fonte prevalente Puglia",
      ...(gm ? ["GEM progetti FV da 20 MW n", "GEM progetti FV da 20 MW MW", "Comuni con fonte prevalente GEM"] : [])], righe },
    { titolo: "Concorrenza: cabina primaria più vicina", intestazioni: ["Cabina", "Distanza m", "Saturazione"], righe: cc ? [[cc.nome || cc.codice_cp || "", cc.distanza_m, cc.livello || ""]] : [] }];
  }
  function geojsonUtile() {
    const d = st.esito; if (!d || !d.aree) return null;
    const L = lettura(), A = d.aree[L] || {}, pr = d.proprieta_area_utile || {}, features = [], fuori = [];
    for (const sc of ["terra", "agrivoltaico"]) {
      const a = A[sc] || {};
      if (!a.geometria) { fuori.push({ scenario: SCENARI[sc], motivo: a.motivo_non_scaricabile || "geometria non disponibile" }); continue; }
      const attr = [pr.attribuzione_particelle, ...(a.tagliata_da || []).map((t) => t.attribuzione || `${t.nome} (${t.licenza || ""})`)].filter(Boolean);
      features.push({ type: "Feature", geometry: a.geometria, properties: { scenario: sc, scenario_nome: SCENARI[sc], lettura: L, particelle: (pr.particelle || []).join("; "),
        superficie_terreno_m2: pr.superficie_terreno_m2 ?? d.superficie_m2, superficie_utile_m2: a.utile_m2, quota_utile: a.quota_utile, condizionata_m2: a.condizionata_m2, pezzi: a.pezzi,
        potenza_installabile_kwp: a.potenza_kwp, ha_mwp: a.ha_mwp, potenza_riferimento_kwp: pr.potenza_riferimento_kwp ?? d.potenza_kwp, margine_m: pr.margine_m ?? d.margine_m,
        pezzo_min_m2: a.pezzo_min_m2, pendenza_norma_pct: pr.pendenza_norma_pct, pendenza_prudente_pct: pr.pendenza_prudente_pct, sin_idonei: pr.sin_idonei,
        effetti_utente: pr.effetti_utente || "", tagliata_da: (a.tagliata_da || []).map((t) => t.nome).join("; "), fonti: (pr.fonti || (d.fonti || []).map((f) => f.testo)).join(" · "),
        attribuzioni: [...new Set(attr)].join(" · "), licenza: licenzaUtile(a), fonte: pr.fonte || "EuGEnio – https://eugenio.statocritico.it", avvertenza: pr.avvertenza || d.avvertenza || "",
        versione: pr.versione || d.versione || "", ...(R.PROVA ? { attenzione: "DATI SINTETICI DI PROVA (?prova=1), non reali" } : {}) } });
    }
    return { type: "FeatureCollection", name: `area_utile_${L}`, titolo: pr.titolo || "Area utile calcolata da EuGEnio", lettura: L,
      licenza: features.some((f) => f.properties.licenza === "CC BY-SA 4.0") ? "CC BY-SA 4.0" : "CC BY 4.0", fonte: pr.fonte || "EuGEnio", avvertenza: pr.avvertenza || "", non_inclusi: fuori, features };
  }
  function statoUtile() {
    const b = $("scarica-utile"), m = $("motivo-utile"), d = st.esito;
    if (!d || $("scarica-relazione").disabled) { b.disabled = true; b.title = ""; m.textContent = ""; return; }
    const g = geojsonUtile(), L = lettura();
    b.disabled = !g || !g.features.length;
    const fuori = g ? g.non_inclusi : [];
    m.textContent = !g ? "" : !g.features.length ? `Area utile non scaricabile (lettura «${L}»): ${[...new Set(fuori.map((x) => x.motivo))].join("; ")}.`
      : fuori.length ? `Nel file solo ${g.features.map((f) => f.properties.scenario_nome).join(" e ")}: ${fuori.map((x) => `${x.scenario}, ${x.motivo}`).join("; ")}.`
        : `Area utile scaricabile per FV a terra e agrivoltaico (lettura «${L}», ${g.licenza}).`;
    b.title = m.textContent;
  }
  $("scarica-utile").addEventListener("click", () => {
    const g = geojsonUtile(); if (!g || !g.features.length) return;
    R.scaricaBlob(new Blob([JSON.stringify(g)], { type: "application/geo+json" }), `${nomeBase()}_area_utile_${lettura()}.geojson`);
  });

  // ================================================================== confronto tra analisi (tappa 5)
  // una voce per analisi (al più 5, solo in memoria finché la pagina è aperta: niente archivi del browser, come il resto
  // della pagina): numeri ridotti delle due letture e il corpo della richiesta, che la relazione manda al server per rifare
  // le altre analisi (appendice «Confronto»: nel PDF mai numeri presi dal browser)
  const salvaConfronto = () => {};
  const chiaveTerreno = (c) => JSON.stringify([(c.particelle || []).map((p) => [p.comune, p.sezione || "", p.foglio, p.particella]).sort(), c.potenza_kwp, c.agrivoltaico, c.cer,
    c.margine_m, c.pezzo_min_m2, c.pendenza_norma_pct, c.pendenza_prudente_pct, c.sin_idonei, c.effetti_utente || null, c.fasce_km]);
  function nelConfronto(d, c) {
    if (!d || !c) return;
    const L = {}; for (const l of ["norma", "prudente"]) { const A = (d.aree || {})[l] || {}; L[l] = { terra: (A.terra || {}).utile_m2, agrivoltaico: (A.agrivoltaico || {}).utile_m2, giudizio: ((d.giudizi || {})[l] || d).giudizio }; }
    const cu = d.cumulo || {}, cp = cu.cabina_primaria || (d.rete || {}).piu_vicina || {};
    const v = { chiave: chiaveTerreno(c), corpo: { ...c }, terreno: (d.particelle || []).map((p) => `${p.comune} fg. ${p.foglio} part. ${p.particella}`).join("; ") || "terreno della mappa",
      superficie_m2: d.superficie_m2, potenza_kwp: d.potenza_kwp, letture: L, classe: (d.idoneita || {}).classe || "", fasce: (cu.fasce || []).map((f) => ({ km: f.km, n: f.n, mwp: f.mwp })),
      cabina_m: cp.distanza_m ?? null, scelte: (d.scelte_analista || []).length, nc: !!cu.nota_nc,
      // 18/12/2026: linea AT/AAT e stazione RTN più vicine (gemella di riga_confronto)
      linea_at_m: ((d.rete_rtn || {}).linea || {}).distanza_m ?? null, stazione_rtn_m: ((d.rete_rtn || {}).stazione || {}).distanza_m ?? null };
    delete v.corpo.lettura;
    st.confronto = st.confronto.filter((x) => x.chiave !== v.chiave).concat([v]).slice(-CONFRONTO_MAX);
    st.attuale = v.chiave; salvaConfronto();
  }
  // gemella di fv_vincoli.analisi.riga_confronto (fascia predefinita: 5 km se c'è, altrimenti la più lontana)
  function fasciaDi(v, km) { const fs = v.fasce || []; if (!fs.length) return null; return km === null ? fs.find((f) => +f.km === 5) || fs[fs.length - 1] : fs.find((f) => Math.abs(+f.km - km) < 1e-6) || null; }
  function confronto() {
    const box = $("confronto-box"), n = st.confronto.length; box.hidden = !n;
    if (!n) return;
    const sel = $("confronto-fascia"), prima = sel.value;
    const km = [...new Set(st.confronto.flatMap((v) => (v.fasce || []).map((f) => +f.km)))].sort((a, b) => a - b);
    sel.innerHTML = ""; km.forEach((k) => { const o = h("option", null, `${num(k, k % 1 ? 1 : 0)} km`); o.value = String(k); sel.appendChild(o); });
    sel.value = km.map(String).includes(prima) ? prima : String(km.includes(5) ? 5 : km[km.length - 1] ?? "");
    const k = sel.value === "" ? null : +sel.value, L = lettura();
    const righe = st.confronto.map((v) => { const f = fasciaDi(v, k), x = v.letture[L] || {}, via = h("button", "bottone secondario piccolo", "×");
      via.type = "button"; via.title = "Togli dal confronto"; via.setAttribute("aria-label", `Togli ${v.terreno} dal confronto`);
      via.addEventListener("click", () => { st.confronto = st.confronto.filter((y) => y !== v); salvaConfronto(); confronto(); });
      return [`${v.terreno}${v.chiave === st.attuale ? " (questa analisi)" : ""} – ${kw(v.potenza_kwp)}${v.scelte ? `, ${v.scelte} scelte dell'analista` : ""}`, m2breve(v.superficie_m2),
        m2breve(x.terra), m2breve(x.agrivoltaico), (CLASSI[v.classe] || v.classe || "–").split(" (")[0], x.giudizio || "–",
        f ? `${num(f.n)} (${num(f.mwp, 1)} MWp)` : "–", dist(v.cabina_m), dist(v.linea_at_m), dist(v.stazione_rtn_m), via]; });
    const t = $("confronto-tabella"); t.innerHTML = "";
    t.appendChild(R.tabella(["Terreno", "Superficie", "Utile a terra", "Utile agrivoltaico", "Aree idonee", "Giudizio", `Impianti entro ${k === null ? "–" : `${num(k, k % 1 ? 1 : 0)} km`}`, "Cabina primaria", "Linea AT/AAT", "Stazione RTN", ""], righe,
      { titolo: "Confronto tra i terreni", num: [1, 2, 3, 7, 8, 9] }));
    t.querySelectorAll("tbody tr").forEach((tr, i) => tr.classList.toggle("questa", st.confronto[i].chiave === st.attuale));
    if (st.confronto.some((v) => v.linea_at_m !== null && v.linea_at_m !== undefined || v.stazione_rtn_m !== null && v.stazione_rtn_m !== undefined))
      t.appendChild(h("p", "aiuto nota-rtn", `Linea AT/AAT e stazione RTN: ${RTN_NOTA}; © contributori OpenStreetMap (ODbL 1.0). ${RTN_CAPACITA}.`));
    if (st.confronto.some((v) => v.nc)) t.appendChild(h("p", "aiuto", "I numeri degli impianti includono dati TZ-SAM (TransitionZero), CC BY-NC 4.0, uso non commerciale."));
    const altre = st.confronto.filter((v) => v.chiave !== st.attuale).length;
    $("confronto-pdf").disabled = !altre || !st.esito; if (!altre) $("confronto-pdf").checked = false;
  }
  $("confronto-fascia").addEventListener("change", confronto);
  $("svuota-confronto").addEventListener("click", () => { st.confronto = []; salvaConfronto(); confronto(); });
  function corpoRelazione() {
    const c = { ...st.corpo };
    if ($("confronto-pdf").checked) {
      const altre = st.confronto.filter((v) => v.chiave !== st.attuale).slice(-(CONFRONTO_MAX - 1)).map((v) => ({ ...v.corpo }));
      if (altre.length) { c.confronto = altre; const k = $("confronto-fascia").value; if (k !== "") c.confronto_fascia_km = +k; }
    }
    return c;
  }

  // ================================================================== mappa
  function fcTerreno() { return { type: "FeatureCollection", features: st.righe.filter((r) => r.feature).map((r) => r.feature) }; }
  const fasceAnalisi = () => { const d = st.esito, c = d && d.cumulo; return (c && (c.fasce_km || (c.fasce || []).map((f) => f.km))) || (st.corpo && st.corpo.fasce_km) || FASCE_PREDEFINITE; };
  const esclusaGeo = () => { const d = st.esito; if (!d) return null; const L = lettura(), t = d.tipo || (d.agrivoltaico ? "agrivoltaico" : "terra");
    return d.aree && d.aree[L] ? d.aree[L][t].esclusa_geometria : d.esclusa; };
  const utileGeo = () => { const d = st.esito; if (!d) return null; const L = lettura(), t = d.tipo || (d.agrivoltaico ? "agrivoltaico" : "terra");
    return d.aree && d.aree[L] ? d.aree[L][t].geometria : d.utilizzabile; };
  // impianti FV esistenti (OSM e TZ-SAM, strati distinti): tutto il cerchio della fascia più lontana, una volta per analisi
  async function stratiImpianti() {
    const m = st.det, d = st.esito; if (!m) return;
    for (const x of IMPIANTI) {
      const src = m.getSource(`fv-imp-${x.id}`); if (!src) continue;
      const acceso = $(x.casella).checked && !!d && !!d.centroide;
      for (const k of ["fondo", "linea"]) m.setLayoutProperty(`fv-imp-${x.id}-${k}`, "visibility", acceso ? "visible" : "none");
      if (!acceso) continue;
      // POST /api/fv-vincoli/impianti: impianti della fonte nel cerchio della fascia più lontana attorno al terreno
      // (cumulo.strato_mappa: TZ-SAM senza gli impianti già in OSM, con nota NC e modifiche ai dati)
      const chiave = `${d.centroide.join(",")}|${fasceAnalisi().join(",")}`;
      if ((st.impianti.get(x.id) || {}).chiave === chiave) continue;
      try {
        const r = await api("/api/fv-vincoli/impianti", { terreno: d.terreno, fonte: x.fonte, fasce_km: fasceAnalisi() });
        st.impianti.set(x.id, { chiave, n: (r.features || []).length, troppi: !!r.troppi, disponibile: r.disponibile !== false, nota: r.nota || "", modifiche: r.modifiche || "" });
        src.setData(r.features ? r : vuota());
      } catch (e) { st.impianti.set(x.id, { chiave, errore: e.message }); src.setData(vuota()); messaggio("messaggio-dettaglio", `Impianti ${x.sigla} non letti: ${e.message}`, true); }
    }
    legenda();
  }
  // altri impianti da fonti rinnovabili (Global Energy Monitor): punti nel cerchio della fascia più lontana, una volta per analisi
  async function stratoGem() {
    const m = st.det, d = st.esito; if (!m || !m.getSource("fv-gem")) return;
    const acceso = $(GEM.casella).checked && !!d && !!d.centroide;
    m.setLayoutProperty("fv-gem", "visibility", acceso ? "visible" : "none");
    if (acceso) {
      const chiave = `${d.centroide.join(",")}|${fasceAnalisi().join(",")}`;
      if ((st.gem || {}).chiave !== chiave) {
        try {
          const r = await api("/api/fv-vincoli/impianti-gem", { terreno: d.terreno, fasce_km: fasceAnalisi() });
          st.gem = { chiave, n: (r.features || []).length, troppi: !!r.troppi, disponibile: r.disponibile !== false };
          m.getSource("fv-gem").setData(r.features ? r : vuota());
        } catch (e) { st.gem = { chiave, errore: e.message }; m.getSource("fv-gem").setData(vuota()); messaggio("messaggio-dettaglio", `Altri impianti non letti: ${e.message}`, true); }
      }
    }
    legenda();
  }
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
    m.getSource("fv-utile").setData(utileGeo() ? { type: "Feature", geometry: utileGeo(), properties: {} } : vuota());
    m.getSource("fv-esclusa").setData(esclusaGeo() ? { type: "Feature", geometry: esclusaGeo(), properties: {} } : vuota());
    // cerchi delle fasce: attorno al centro, col raggio equivalente del terreno aggiunto (distanze dal bordo)
    const r0 = d ? Math.sqrt((d.superficie_m2 || 0) / Math.PI) / 1000 : 0;
    m.getSource("fv-raggio").setData(d && d.centroide ? { type: "FeatureCollection", features: fasceAnalisi().map((k) => cerchio(d.centroide[0], d.centroide[1], k + r0)) } : vuota());
    const cp = d && d.rete ? d.rete.piu_vicina || (d.rete.cabine || [])[0] : null;
    m.getSource("fv-cabina").setData(cp && Number.isFinite(+cp.lon) && Number.isFinite(+cp.lat) ? { type: "Feature", geometry: { type: "Point", coordinates: [+cp.lon, +cp.lat] }, properties: { nome: cp.nome || cp.codice_cp || "" } } : vuota());
    stratiImpianti();
    stratoGem();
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
    vedi("fv-esclusa", $("strato-esclusa").checked);
    vedi("fv-esclusa-linea", $("strato-esclusa").checked);
    vedi("fv-raggio", $("strato-raggio").checked);
    vedi("fv-cabina", $("strato-cabina").checked);
  }
  for (const id of ["strato-utilizzabile", "strato-esclusa", "strato-raggio", "strato-cabina"]) $(id).addEventListener("change", () => { vediLivelli(); legenda(); });
  for (const x of IMPIANTI) $(x.casella).addEventListener("change", () => stratiImpianti());
  $(GEM.casella).addEventListener("change", () => stratoGem());
  function legenda() {
    const L = $("legenda-vincoli"); L.innerHTML = "";
    const voce = (col, t, tipo = "area") => { const s = h("span"), i = h("i", "campione-rete"); i.setAttribute("aria-hidden", "true");
      if (tipo === "punto") { i.style.background = col; i.style.borderRadius = "50%"; }
      else if (tipo === "retino") { i.style.background = `repeating-linear-gradient(-45deg, ${col} 0 2px, transparent 2px 6px)`; i.style.border = `2px solid ${col}`; } else if (tipo === "linea") { i.style.background = "transparent"; i.style.border = `2px dashed ${col}`; }
      else { i.style.background = `${col}55`; i.style.border = `2px solid ${col}`; }
      s.append(i, t); L.appendChild(s); };
    voce(COLORE_TERRENO, "terreno");
    if (st.esito && $("strato-utilizzabile").checked) voce(COLORE_UTILE, utileGeo() ? `area utile (${lettura()}, ${SCENARI[st.esito.tipo] || "FV a terra"})` : "area utile: non disegnata (strati a licenza chiusa)");
    if (st.esito && $("strato-esclusa").checked && esclusaGeo()) voce(COLORE_ESCLUSA, "parte esclusa dai vincoli (tutti insieme)", "retino");
    if (st.esito && $("strato-raggio").checked) voce(COLORE_RAGGIO, `fasce del cumulo (${fasceAnalisi().map((k) => num(k, k % 1 ? 1 : 0)).join(", ")} km)`, "linea");
    for (const x of IMPIANTI) if (st.esito && $(x.casella).checked) { const v = st.impianti.get(x.id) || {};
      voce(x.colore, `impianti FV esistenti – ${x.sigla}${v.errore ? ": non letti" : v.disponibile === false ? ": archivio non ancora sul server" : v.troppi ? ": troppi, non disegnati" : v.n !== undefined ? ` (${num(v.n)} nel cerchio)` : ""}${x.sigla === "TZ-SAM" ? `, CC BY-NC 4.0, uso non commerciale${v.modifiche ? `; ${v.modifiche}` : ""}` : ""}`); }
    if (st.esito && $(GEM.casella).checked) { const v = st.gem || {};
      const stato = v.errore ? ": non letti" : v.disponibile === false ? ": archivio non ancora sul server" : v.troppi ? ": troppi, disegnati in parte" : v.n !== undefined ? ` (${num(v.n)} nel cerchio)` : "";
      for (const [k, col] of Object.entries(GEM.colori)) voce(col, GEM.nomi[k], "punto");
      voce("#9e9e9e", `altri impianti rinnovabili, Global Energy Monitor${stato}; bordo scuro = in progetto`, "punto"); }
    if (st.esito && $("strato-cabina").checked && st.det && st.det.getSource("fv-cabina")) voce(COLORE_CABINA, "cabina primaria più vicina", "punto");
    if (st.areaGeo) voce(colore("--primario"), "area convenzionale del GSE (dal vivo)");
    for (const sid of st.vincoliAccesi) { const s = (st.info && st.info.strati || []).find((x) => x.id === sid); const v = st.vincoli.get(sid);
      if (s) voce(s.colore, `${s.nome}${v && v.troppi ? ": troppi elementi, avvicinati" : st.det && st.det.getZoom() < ZOOM_VINCOLI ? `: dallo zoom ${ZOOM_VINCOLI}` : ""}`); }
  }
  // strati «mostrabili» dei vincoli (licenza che permette di mostrarli): caselle e GeoJSON della zona sullo schermo
  function caselleVincoli() {
    const box = $("caselle-vincoli"); box.innerHTML = "";
    const mostrabili = (st.info && st.info.strati || []).filter((s) => s.mostrabile && s.pronto && s.id !== GEM.id);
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
      for (const s of (st.info && st.info.strati || []).filter((x) => x.mostrabile && x.pronto && x.id !== GEM.id)) {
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
    // V2: parte esclusa come UN retino cumulativo (unione di tutti i vincoli che escludono: non si risale ai singoli strati)
    const tela = document.createElement("canvas"); tela.width = tela.height = 12;
    const cx = tela.getContext("2d"); cx.strokeStyle = COLORE_ESCLUSA; cx.lineWidth = 2;
    cx.beginPath(); cx.moveTo(0, 12); cx.lineTo(12, 0); cx.moveTo(-6, 6); cx.lineTo(6, -6); cx.moveTo(6, 18); cx.lineTo(18, 6); cx.stroke();
    if (!m.hasImage("retino-escluso")) m.addImage("retino-escluso", cx.getImageData(0, 0, 12, 12));
    m.addSource("fv-esclusa", { type: "geojson", data: vuota() });
    m.addLayer({ id: "fv-esclusa", type: "fill", source: "fv-esclusa", paint: { "fill-pattern": "retino-escluso", "fill-opacity": 0.9 } }, prima);
    m.addLayer({ id: "fv-esclusa-linea", type: "line", source: "fv-esclusa", paint: { "line-color": COLORE_ESCLUSA, "line-width": 1.5 } }, prima);
    // confine del comune cercato col solo nome (07/12/2026)
    m.addSource("fv-comune", { type: "geojson", data: vuota() });
    m.addLayer({ id: "fv-comune-alone", type: "line", source: "fv-comune", paint: { "line-color": "#ffffff", "line-width": 5, "line-opacity": 0.85 } });
    m.addLayer({ id: "fv-comune", type: "line", source: "fv-comune", paint: { "line-color": "#111111", "line-width": 2.2, "line-dasharray": [3, 2] } });
    m.addSource("fv-terreno", { type: "geojson", data: vuota(), attribution: "Particelle: Agenzia delle Entrate (CC BY 4.0)" });
    m.addLayer({ id: "fv-terreno-fondo", type: "fill", source: "fv-terreno", paint: { "fill-color": COLORE_TERRENO, "fill-opacity": 0.12 } }, prima);
    // (08/12/2026, Paolo) con i confini delle particelle accesi il terreno scelto ha il retino pieno (strati_gl.js)
    if (window.EUGENIO_STRATI && window.EUGENIO_STRATI.riempi) window.EUGENIO_STRATI.riempi(m, "fv-terreno-fondo", 0.12, 0.5);
    m.addLayer({ id: "fv-terreno-alone", type: "line", source: "fv-terreno", paint: { "line-color": "#1a1a1a", "line-width": 5 } }, prima);
    m.addLayer({ id: "fv-terreno-linea", type: "line", source: "fv-terreno", paint: { "line-color": COLORE_TERRENO, "line-width": 2.6 } }, prima);
    for (const x of IMPIANTI) {
      m.addSource(`fv-imp-${x.id}`, { type: "geojson", data: vuota(), attribution: x.attribuzione });
      m.addLayer({ id: `fv-imp-${x.id}-fondo`, type: "fill", source: `fv-imp-${x.id}`, layout: { visibility: "none" }, paint: { "fill-color": x.colore, "fill-opacity": 0.45 } }, prima);
      m.addLayer({ id: `fv-imp-${x.id}-linea`, type: "line", source: `fv-imp-${x.id}`, layout: { visibility: "none" }, paint: { "line-color": x.colore, "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1.5, 14, 2.5] } }, prima);
    }
    m.addSource("fv-gem", { type: "geojson", data: vuota(), attribution: GEM.attribuzione });
    m.addLayer({ id: "fv-gem", type: "circle", source: "fv-gem", layout: { visibility: "none" }, paint: {
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 3.5, 14, 8],
      "circle-color": ["match", ["get", "fonte"], ...Object.entries(GEM.colori).flat(), "#757575"],
      "circle-stroke-color": ["case", ["get", "in_progetto"], "#1a1a1a", "#ffffff"], "circle-stroke-width": ["case", ["get", "in_progetto"], 2.2, 1.2] } }, prima);
    m.addSource("fv-cabina", { type: "geojson", data: vuota(), attribution: "Cabine primarie: © contributori OpenStreetMap (ODbL 1.0)" });
    m.addLayer({ id: "fv-cabina", type: "circle", source: "fv-cabina", paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 5, 14, 9],
      "circle-color": COLORE_CABINA, "circle-stroke-color": "#ffffff", "circle-stroke-width": 2 } }, prima);
    R.suggerimento(m, () => ["fv-cabina", "fv-gem", ...IMPIANTI.map((x) => `fv-imp-${x.id}-fondo`), "fv-terreno-fondo", ...[...st.vincoliAccesi].map((s) => `fv-v-${s}-fondo`)], (f) => {
      const p = f.properties || {};
      if (f.layer.id === "fv-cabina") { const re = (st.esito && st.esito.rete) || {}, cp = re.piu_vicina || (re.cabine || [])[0] || {};
        return { titolo: `Cabina primaria ${p.nome || ""}`, righe: [`A ${dist(cp.distanza_m)} dal terreno`, `Saturazione: ${cp.livello ? R.NOMI[cp.livello] || cp.livello : "senza dato"}`, cp.area_gse ? `Area GSE (codice): ${cp.area_gse}` : ""].filter(Boolean), cursore: false }; }
      if (f.layer.id === "fv-gem") return { titolo: p.nome || "Impianto", righe: [`${p.fonte_nome || ""}, ${p.stato_nome || ""}${p.mw ? `, ${num(+p.mw, +p.mw < 10 ? 1 : 0)} MW` : ""}`,
        `A ${dist(+p.distanza_m)} dal terreno`, GEM.attribuzione], cursore: false };
      const imp = IMPIANTI.find((x) => f.layer.id === `fv-imp-${x.id}-fondo`);
      if (imp) return { titolo: p.nome || "Impianto FV esistente", righe: [imp.attribuzione], cursore: false };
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
    if (st.info && st.info.disponibile) { caselleVincoli(); personalizza(); }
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
    righe.push("Terreno (bordo giallo): particelle dell'Agenzia delle Entrate (CC BY 4.0); area utile in verde e parte esclusa a retino rosso (tutti i vincoli insieme): elaborazione EuGEnio.");
    for (const sid of st.vincoliAccesi) { const s = (st.info.strati || []).find((x) => x.id === sid); if (s) righe.push(`${s.nome}: ${s.attribuzione || s.fonte || ""} (${s.licenza}).`); }
    for (const x of IMPIANTI) if (st.esito && $(x.casella).checked) righe.push(`Impianti FV esistenti ${x.sigla}: ${x.attribuzione}.`);
    if (st.esito && $(GEM.casella).checked) righe.push(`Altri impianti da fonti rinnovabili: ${GEM.attribuzione}, dati modificati da EuGEnio (solo Italia, posizioni segnaposto scartate).`);
    if (st.esito && $("strato-cabina").checked) righe.push("Cabina primaria più vicina: posizione © contributori OpenStreetMap (ODbL 1.0).");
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
    chiavi: ["p", "calcolato", "eu"], principali: ["p"], regione: false,
    pronto: () => st.pronto,
    leggi: () => {
      if (!st.pronto) return null;
      const p = righeValide().map((r) => [r.feature ? r.feature.properties.istat || codiceComune(r.comune.value) : codiceComune(r.comune.value), r.sezione.value.trim(), r.foglio.value.trim(), r.particella.value.trim()]
        .map((x) => String(x).replace(/[*_]/g, " ")).join("*")).join("_");
      return { p: p || null, calcolato: st.esito && $("scarica-relazione").disabled === false ? "1" : null, eu: effettiInCollegamento() };
    },
    applica: async (q) => {
      if (q.get("eu")) { st.effetti = effettiDaCollegamento(q.get("eu")); personalizza(); }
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
  esiti();
  comuni();
  mappa().catch((e) => messaggio("messaggio-dettaglio", `Mappa non disponibile: ${e.message}`, true)).finally(() => { st.pronto = true; });
  confronto();
  window.EUGENIO_FV_VINCOLI = { st, analizza, trova, corpo, potenzaKwp, fasceKm, geojsonUtile, corpoRelazione };
})();
