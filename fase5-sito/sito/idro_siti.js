"use strict";
// Rinnovabili › «Siti idroelettrici» (idro-siti.html, 20/12/2026, richiesta di Paolo). Funziona come «Cabine primarie»
// (fv_cabine.js): una mappa con l'ortofoto, particelle ed edifici (strati_gl.js), frecce per spostare l'ortofoto, righello,
// confini ISTAT e minimappa accanto al titolo.
//  - Dati: GET /api/idro/siti (servizio/idro.py), tutte le centrali in Italia dall'unione degli archivi degli impianti
//    esistenti della fase 19 (CC BY e, a parte, OpenStreetMap senza doppioni), in colonne compatte. Potenza: installata
//    dove la fonte la dà, altrimenti nominale di concessione («conc.»). Tipologia: acqua fluente, a bacino (serbatoio),
//    pompaggio, non indicata. Il comune si ricalcola qui dai confini ISTAT del sito (confini_gl.js, comuniRegione) per la
//    regione del sito; dove il punto cade fuori dai confini generalizzati resta quello della fonte.
//  - Mappa: nazionale all'apertura; sotto lo zoom 9 un clic su una regione la porta in primo piano e la mette nel filtro
//    (anche dalla minimappa); «Tutta Italia» torna indietro e toglie il filtro. Ogni sito: punto pieno e cerchio
//    semitrasparente dello stesso colore (tipologia), il cerchio cresce con la potenza in scala logaritmica; i siti senza
//    potenza hanno solo il punto. Passaggio del mouse = riquadretto; clic = sito scelto (anello, riga evidenziata, scheda).
//  - A destra: slider a due indicatori della potenza (cursore_periodo.js) su gradini logaritmici dalla potenza più piccola
//    alla più grande dell'archivio (si scala da solo), casella «anche i siti senza potenza nota»; sotto, la ricerca con i
//    filtri regione, comune, potenza (gli stessi valori dello slider), nome e tipologia, che valgono insieme per mappa e
//    tabella; tabella ordinabile cliccando sulle intestazioni (tabella_ordinabile.js, ordinamento fatto qui su tutti i
//    siti trovati e prime righe mostrate a pagine), clic su una riga = mappa sul sito. Download CSV ed Excel della ricerca.
//  - Collegamento a questa simulazione: vista, potenze, tipologie, sito scelto, fonte dell'ortofoto scelta a mano; regione,
//    comune, nome e caselle sono controlli data-collegamento.
//  Con ?prova=1 niente server: siti SINTETICI generati qui dai confini ISTAT, dichiarati in pagina e nei file.
(function () {
  const $ = (id) => document.getElementById(id);
  const R = window.EUGENIO_RETE, C = window.EUGENIO_CONFINI, E = window.EUGENIO, T = window.EUGENIO_TABELLA_ORDINABILE;
  const PER = window.EUGENIO_PERIODO, NUM = window.EUGENIO_NUMERI;
  if (!$("mappa-siti") || !window.maplibregl || !C || !T || !PER) return;
  const ml = window.maplibregl;
  const q = new URLSearchParams(location.search);
  const PROVA = q.get("prova") === "1";
  const CONTESTO = "s2cloudless2016";
  const PASSO = 300;                            // righe della tabella mostrate per volta
  const MAX_EXCEL = 9500;                       // righe nel file Excel (servizio dei documenti: 10.000 in tutto)
  const TIPOLOGIE = [
    { id: "fluente", nome: "Acqua fluente", colore: "#1e88e5" },
    { id: "bacino", nome: "A bacino (serbatoio)", colore: "#d81b60" },
    { id: "pompaggio", nome: "Pompaggio", colore: "#ef6c00" },
    { id: "nd", nome: "Non indicata", colore: "#8d8d8d" },
  ];
  const TIPO = Object.fromEntries(TIPOLOGIE.map((t) => [t.id, t]));
  const REGIONI = { "01": "Piemonte", "02": "Valle d'Aosta", "03": "Lombardia", "04": "Trentino-Alto Adige", "05": "Veneto",
    "06": "Friuli-Venezia Giulia", "07": "Liguria", "08": "Emilia-Romagna", "09": "Toscana", 10: "Umbria", 11: "Marche", 12: "Lazio",
    13: "Abruzzo", 14: "Molise", 15: "Campania", 16: "Puglia", 17: "Basilicata", 18: "Calabria", 19: "Sicilia", 20: "Sardegna" };
  const piano = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const CODICI = Object.fromEntries(Object.entries(REGIONI).map(([c, n]) => [piano(n), c]));
  const codiceRegione = (nome) => {
    const p = piano(String(nome || "").split("/")[0]);
    if (!p) return "";
    if (CODICI[p]) return CODICI[p];
    const k = Object.keys(CODICI).find((x) => p.startsWith(x) || x.startsWith(p));
    return k ? CODICI[k] : "";
  };
  const NOMI_FONTI = { arpae_er: "Arpae Emilia-Romagna", rse: "RSE", jrc: "JRC", gem: "Global Energy Monitor", iarhp: "IAR-HP", polimi: "PoliMi",
    osm: "OpenStreetMap", atlaimpianti: "GSE Atlaimpianti" };
  const vuota = () => ({ type: "FeatureCollection", features: [] });
  const colore = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  const num = (x, d = 0) => NUM.formato(x, d, 0);
  const kw = (x) => (x === null || x === undefined || !Number.isFinite(+x) ? "–"
    : +x >= 1e6 ? `${num(x / 1e6, 2)} GW` : +x >= 1000 ? `${num(x / 1000, +x >= 1e5 ? 0 : 1)} MW` : `${num(x, +x < 10 ? 1 : 0)} kW`);
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  function messaggio(id, t, errore = false) { const m = $(id); if (!m) return; m.textContent = t; m.classList.toggle("errore", errore); }
  // raggio del cerchio in pixel allo zoom 9: logaritmico, 1 kW → 3, 1 MW → 10,8, 1 GW → 18,6; senza potenza nessun cerchio
  const raggio = (p) => (p > 0 ? Math.round((3 + 2.6 * Math.log10(Math.max(p, 1))) * 10) / 10 : 0);

  const st = {
    m: null, confini: null, siti: [], filtrati: [], ordinati: [], quanti: PASSO, sel: null, info: null,
    valori: [], cur: null, pmin: null, pmax: null, senza: true, tipi: new Set(TIPOLOGIE.map((t) => t.id)), reg: "", com: "", nome: "",
    ordine: { chiave: null, verso: null }, tabella: null, pronto: false, comuniFatti: false,
    fonti: [], fonte: null, contesto: null, manuale: false, sposta: null, strati: null, righello: null,
  };
  if (PROVA) {
    const p = h("div", "messaggio attenzione rete-prova"); p.setAttribute("role", "note");
    p.innerHTML = "<div><b>Dati sintetici di prova</b>Modo di prova (<code>?prova=1</code>): i siti sono inventati nel browser dai "
      + "confini ISTAT, non vengono dal server e non sono reali.</div>";
    document.querySelector(".pannello").prepend(p);
  }

  // ================================================================== dati
  function prepara(o, k) {
    const s = { ...o, k, potenza_kw: o.potenza_kw === null || o.potenza_kw === undefined ? null : +o.potenza_kw };
    s.tipologia = TIPO[s.tipologia] ? s.tipologia : "nd";
    s.tipNome = TIPO[s.tipologia].nome;
    s.cod = codiceRegione(s.regione);
    s.regNome = s.cod ? REGIONI[s.cod] : (s.regione || "");
    s.comuneFonte = s.comune || "";
    s.comune = s.comuneFonte;
    s.prov = "";
    s.fonteBase = NOMI_FONTI[s.fonte] || (st.info && st.info.fonti && st.info.fonti[s.fonte]) || s.fonte || "";
    s.fonteNome = s.fonteBase + (s.n_fonti > 1 ? ` (+${s.n_fonti - 1})` : "");
    s.nome = s.nome || "";
    s.rc = raggio(s.potenza_kw);
    return s;
  }
  async function carica() {
    if (PROVA) return sintetici();
    const r = await fetch("/api/idro/siti");
    if (!r.ok) throw new Error(r.status === 429 ? "troppe richieste, riprova fra qualche minuto" : `errore ${r.status}`);
    const d = await r.json();
    st.info = d;
    const col = d.colonne || [];
    return (d.righe || []).map((x, k) => prepara(Object.fromEntries(col.map((c, i) => [c, x[i]])), k));
  }
  // siti finti (?prova=1): dentro le regioni, con potenze da 5 kW a 1 GW e tutte le tipologie
  async function sintetici() {
    const it = await C.regioniItalia();
    let seme = 7;
    const caso = () => { seme = (seme * 16807) % 2147483647; return (seme - 1) / 2147483646; };
    const out = [];
    for (const f of it.features) {
      const [w, s, e, n] = f.bbox, quanti = 25 + Math.floor(caso() * 40);
      for (let i = 0, prove = 0; i < quanti && prove < 4000; prove++) {
        const lon = w + caso() * (e - w), lat = s + caso() * (n - s);
        if (!f.geometry.coordinates.some((pol) => dentro([lon, lat], pol[0]))) continue;
        const t = caso(), tip = t < 0.6 ? "fluente" : t < 0.8 ? "bacino" : t < 0.86 ? "pompaggio" : "nd";
        const p = caso() < 0.1 ? null : Math.round(Math.pow(10, 0.7 + caso() * (tip === "fluente" ? 4.5 : 5.3)) * 10) / 10;
        out.push({ id: `p${out.length}`, nome: `Centrale di prova ${out.length + 1}`, lon: +lon.toFixed(5), lat: +lat.toFixed(5), regione: REGIONI[f.properties.cod] || "",
          comune: "", potenza_kw: p, potenza_da: p ? (caso() < 0.3 ? "concessione" : "installata") : "", tipologia: tip,
          salto_m: Math.round(5 + caso() * 400), fonte: ["jrc", "rse", "osm", "arpae_er"][Math.floor(caso() * 4)], n_fonti: 1 + Math.floor(caso() * 3),
          stato: "", posizione: "esatta", licenza: "CC BY 4.0" });
        i++;
      }
    }
    st.info = { fonti: {}, edizioni: {}, nota: "Dati sintetici di prova." };
    return out.map((o, k) => prepara(o, k));
  }

  // comune dai confini ISTAT: per ogni regione dei siti i suoi comuni (file di mappa del sito), punto nel poligono
  function dentro([x, y], anello) {
    let d = false;
    for (let i = 0, j = anello.length - 1; i < anello.length; j = i++) {
      const [xi, yi] = anello[i], [xj, yj] = anello[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) d = !d;
    }
    return d;
  }
  function riquadroGeom(g) {
    let w = 180, s = 90, e = -180, n = -90;
    for (const p of g.coordinates) for (const [x, y] of p[0]) { if (x < w) w = x; if (x > e) e = x; if (y < s) s = y; if (y > n) n = y; }
    return [w, s, e, n];
  }
  async function comuniIstat() {
    for (const s of st.siti.filter((x) => !x.cod)) {         // siti senza regione dalla fonte: la regione dal punto
      try { s.cod = (await C.regioneNelPunto(s.lon, s.lat)) || ""; s.regNome = s.cod ? REGIONI[s.cod] : s.regNome; } catch { /* resta vuota */ }
    }
    const perReg = new Map();
    for (const s of st.siti) if (s.cod) (perReg.get(s.cod) || perReg.set(s.cod, []).get(s.cod)).push(s);
    for (const [cod, siti] of perReg) {
      let fc;
      try { fc = await C.comuniRegione(cod); } catch { continue; }
      const comuni = fc.features.map((f) => ({ f, b: riquadroGeom(f.geometry) }));
      for (const s of siti) {
        const c = comuni.find(({ f, b }) => s.lon >= b[0] && s.lon <= b[2] && s.lat >= b[1] && s.lat <= b[3]
          && f.geometry.coordinates.some((pol) => dentro([s.lon, s.lat], pol[0])));
        if (c) { s.comune = c.f.properties.nome; s.prov = c.f.properties.prov || ""; s.istat = c.f.properties.istat; }
      }
    }
    st.comuniFatti = true;
    elencoComuni();
    if (st.com) applica({ tabella: true });
    else mostraTabella();
  }

  // ================================================================== filtri
  const etComune = (s) => (s.comune ? `${s.comune}${s.prov ? ` (${s.prov})` : ""}` : "");
  function passaComune(s) {
    if (!st.com) return true;
    const c = piano(st.com);
    if (piano(etComune(s)) === c) return true;
    const m = /^(.*?)\s*\(([a-z]{2})\)$/i.exec(st.com.trim());
    if (m) return piano(s.comune) === piano(m[1]) && piano(s.prov) === piano(m[2]);
    return piano(s.comune).includes(c) || piano(s.comuneFonte).includes(c);
  }
  function passa(s, senzaPotenza = false) {
    if (!st.tipi.has(s.tipologia)) return false;
    if (st.reg && s.cod !== st.reg) return false;
    if (st.nome && !piano(s.nome).includes(piano(st.nome))) return false;
    if (!passaComune(s)) return false;
    if (senzaPotenza) return true;
    if (s.potenza_kw === null) return st.senza;
    if (st.pmin !== null && s.potenza_kw < st.pmin) return false;
    if (st.pmax !== null && s.potenza_kw > st.pmax) return false;
    return true;
  }
  let rafMappa = 0, timerTabella = 0;
  function applica({ tabella = true } = {}) {
    st.filtrati = st.siti.filter((s) => passa(s));
    if (st.sel !== null && !st.filtrati.some((s) => s.k === st.sel)) scegli(null);
    cancelAnimationFrame(rafMappa);
    rafMappa = requestAnimationFrame(disegnaSiti);
    conteggi();
    clearTimeout(timerTabella);
    if (tabella) timerTabella = setTimeout(() => { st.quanti = PASSO; ordina(); mostraTabella(); }, 60);
    $("inquadra").disabled = !st.filtrati.length;
    if (window.EUGENIO_COLLEGAMENTO && st.pronto) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function conteggi() {
    const n = st.filtrati.length, tot = st.filtrati.reduce((a, s) => a + (s.potenza_kw || 0), 0), senza = st.filtrati.filter((s) => s.potenza_kw === null).length;
    const box = $("riassunto-siti"); box.innerHTML = "";
    if (!st.siti.length) return;
    const b = h("b", null, `${num(n)} ${n === 1 ? "sito" : "siti"}`);
    box.append(b, ` su ${num(st.siti.length)}; potenza nota in tutto ${kw(tot)}`, senza ? ` (${num(senza)} senza potenza nota)` : "", ".");
    // numeri per tipologia accanto alle caselle (con gli altri filtri, potenza compresa)
    const perTipo = {};
    const tipi = new Set(st.tipi);
    st.tipi = new Set(TIPOLOGIE.map((t) => t.id));
    for (const s of st.siti) if (passa(s)) perTipo[s.tipologia] = (perTipo[s.tipologia] || 0) + 1;
    st.tipi = tipi;
    for (const t of TIPOLOGIE) { const sp = $(`n-tip-${t.id}`); if (sp) sp.textContent = `(${num(perTipo[t.id] || 0)})`; }
    const ns = st.siti.filter((s) => s.potenza_kw === null && passa(s, true)).length;
    $("n-senza-potenza").textContent = `(${num(ns)})`;
    legenda();
  }

  // ================================================================== slider della potenza (gradini logaritmici)
  function gradini(min, max) {
    const out = new Set([min, max]);
    const mant = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8];
    for (let e = Math.floor(Math.log10(min)); e <= Math.ceil(Math.log10(max)); e++) {
      for (const m of mant) { const v = +(m * 10 ** e).toPrecision(3); if (v > min && v < max) out.add(v); }
    }
    return [...out].sort((a, b) => a - b);
  }
  function preparaSlider() {
    const p = st.siti.map((s) => s.potenza_kw).filter((x) => x > 0);
    if (!p.length) { messaggio("messaggio-potenza", "Nessun sito con la potenza nota."); return; }
    let min = Math.min(...p), max = Math.max(...p);
    if (min === max) max = min * 1.0001;
    st.valori = gradini(min, max);
    st.cur = PER.crea({ inizio: $("potenza-da"), fine: $("potenza-a"), doppio: $("cursore-potenza"), etichetta: $("potenza-scelta"),
      testo: (a, b) => `da ${kw(a)} a ${kw(b)}`, cambia: (a, b, finale) => {
        st.pmin = a <= st.valori[0] ? null : a;
        st.pmax = b >= st.valori[st.valori.length - 1] ? null : b;
        campiPotenza();
        applica({ tabella: finale });
      } });
    st.cur.imposta(st.valori, st.valori[0], st.valori[st.valori.length - 1]);
    $("potenza-min").textContent = kw(st.valori[0]);
    $("potenza-max").textContent = kw(st.valori[st.valori.length - 1]);
    for (const [id, i] of [["potenza-da", 0], ["potenza-a", 1]]) {
      $(id).addEventListener("input", () => $(id).setAttribute("aria-valuetext", kw(i ? st.cur.fine : st.cur.inizio)));
    }
  }
  function campiPotenza() {
    $("filtro-pmin").value = st.pmin === null ? "" : String(st.pmin);
    $("filtro-pmax").value = st.pmax === null ? "" : String(st.pmax);
  }
  // potenza scritta nei campi della ricerca: filtro col valore esatto, slider sul gradino più vicino
  function daCampi() {
    const leggi = (id) => { const v = String($(id).value).replace(",", "."); return v.trim() === "" || !Number.isFinite(+v) || +v < 0 ? null : +v; };
    let a = leggi("filtro-pmin"), b = leggi("filtro-pmax");
    if (a !== null && b !== null && a > b) [a, b] = [b, a];
    st.pmin = a; st.pmax = b;
    if (st.cur && st.valori.length) {
      const v = st.valori;
      st.cur.imposta(v, a === null ? v[0] : Math.min(Math.max(a, v[0]), v[v.length - 1]), b === null ? v[v.length - 1] : Math.max(Math.min(b, v[v.length - 1]), v[0]));
    }
    campiPotenza();
    applica();
  }

  // ================================================================== mappa: siti
  function fcSiti() {
    return { type: "FeatureCollection", features: st.filtrati.map((s) => ({ type: "Feature", id: s.k, geometry: { type: "Point", coordinates: [s.lon, s.lat] },
      properties: { k: s.k, t: s.tipologia, rc: s.rc } })) };
  }
  function disegnaSiti() {
    const m = st.m; if (!m || !m.getSource("siti")) return;
    m.getSource("siti").setData(fcSiti());
    disegnaScelto();
    chiudiAttribuzione();
  }
  // attribuzione compatta chiusa (le fonti complete sono sotto la mappa): MapLibre la riapre quando arrivano fonti nuove
  function chiudiAttribuzione() {
    const m = st.m; if (!m) return;
    const t = () => m.getContainer().querySelectorAll(".maplibregl-compact-show").forEach((x) => x.classList.remove("maplibregl-compact-show"));
    t(); m.once("idle", t);
  }
  function disegnaScelto() {
    const m = st.m; if (!m || !m.getSource("siti-scelto")) return;
    const s = st.sel === null ? null : st.siti[st.sel];
    m.getSource("siti-scelto").setData(s ? { type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: [s.lon, s.lat] }, properties: {} }] } : vuota());
  }
  const coloreTipo = () => ["match", ["get", "t"], ...TIPOLOGIE.flatMap((t) => [t.id, t.colore]), "#8d8d8d"];
  function stratiSiti(m) {
    m.addSource("siti", { type: "geojson", data: vuota(), attribution: "Impianti: JRC, GEM, IAR-HP, PoliMi, RSE, Arpae ER, catasti regionali; © contributori OpenStreetMap (ODbL)" });
    m.addLayer({ id: "siti-cerchio", type: "circle", source: "siti", filter: [">", ["get", "rc"], 0],
      layout: { "circle-sort-key": ["-", 0, ["get", "rc"]] },
      paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, ["*", 0.5, ["get", "rc"]], 6, ["*", 0.7, ["get", "rc"]], 9, ["get", "rc"], 14, ["*", 1.8, ["get", "rc"]]],
        "circle-color": coloreTipo(), "circle-opacity": 0.22, "circle-stroke-color": coloreTipo(), "circle-stroke-width": 1, "circle-stroke-opacity": 0.6 } });
    m.addLayer({ id: "siti-punto", type: "circle", source: "siti", layout: { "circle-sort-key": ["-", 0, ["get", "rc"]] },
      paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, 1.8, 6, 2.4, 9, 3.6, 14, 5.5], "circle-color": coloreTipo(),
        "circle-stroke-color": "#1a1a1a", "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 4, 0.4, 9, 0.8] } });
    m.addSource("siti-scelto", { type: "geojson", data: vuota() });
    m.addLayer({ id: "siti-scelto", type: "circle", source: "siti-scelto", paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, 7, 9, 9, 14, 12],
      "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#ffffff", "circle-stroke-width": 3 } });
    m.addLayer({ id: "siti-scelto-bordo", type: "circle", source: "siti-scelto", paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, 9, 9, 11, 14, 14],
      "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#1a1a1a", "circle-stroke-width": 1.5 } });
    if (R && R.suggerimento) R.suggerimento(m, () => (m.getZoom() < 9 ? ["siti-punto"] : ["siti-punto", "siti-cerchio"]), (f) => {
      const s = st.siti[+f.properties.k];
      return s ? { titolo: s.nome || "Sito senza nome", righe: righeSito(s) } : null;
    });
    m.on("click", (e) => {
      if (st.righello && st.righello.attivo && st.righello.attivo()) return;
      const f = sitoSotto(e.point);
      if (f) scegli(+f.properties.k, { tabella: true });
    });
    aggiornaCerchi();
  }
  // sotto lo zoom 9 contano solo i punti (i cerchi coprono le regioni dense, come le Alpi: lì il clic va alla regione)
  function sitoSotto(punto, soloPunti = st.m && st.m.getZoom() < 9) {
    const m = st.m, strati = ["siti-punto", "siti-cerchio"].filter((id) => m.getLayer(id) && m.getLayoutProperty(id, "visibility") !== "none");
    if (!strati.length) return null;
    const box = [[punto.x - 4, punto.y - 4], [punto.x + 4, punto.y + 4]];
    const ff = m.queryRenderedFeatures(box, { layers: ["siti-punto"] });
    if (ff.length || soloPunti) return ff[0] || null;
    // nel cerchio: il sito col centro più vicino
    const cc = m.queryRenderedFeatures(punto, { layers: strati });
    let meglio = null, d0 = Infinity;
    for (const f of cc) { const p = m.project(f.geometry.coordinates), d = Math.hypot(p.x - punto.x, p.y - punto.y); if (d < d0) { d0 = d; meglio = f; } }
    return meglio;
  }
  function aggiornaCerchi() { const m = st.m; if (m && m.getLayer("siti-cerchio")) m.setLayoutProperty("siti-cerchio", "visibility", $("strato-cerchi").checked ? "visible" : "none"); legenda(); }
  function righeSito(s) {
    const r = [];
    r.push(`Potenza: ${s.potenza_kw === null ? "non nota" : `${kw(s.potenza_kw)}${s.potenza_da === "concessione" ? " (nominale di concessione)" : ""}`}`);
    r.push(`Tipologia: ${s.tipNome}`);
    const luogo = [etComune(s) || s.comuneFonte, s.regNome].filter(Boolean).join(" – ");
    if (luogo) r.push(luogo);
    if (s.salto_m) r.push(`Salto: ${num(s.salto_m, 1)} m`);
    r.push(`Fonte: ${s.fonteNome}${s.licenza ? ` (${s.licenza})` : ""}`);
    if (s.stato) r.push(`Stato: ${s.stato}`);
    if (s.posizione && s.posizione !== "esatta") r.push(`Posizione: ${s.posizione}`);
    return r;
  }
  function legenda() {
    const L = $("legenda-siti"); if (!L) return;
    L.innerHTML = "";
    const voce = (i, t) => { const s = h("span"); s.append(i, t); L.appendChild(s); };
    for (const t of TIPOLOGIE) {
      const i = h("i", "campione-rete cabina campione-sito"); i.setAttribute("aria-hidden", "true"); i.style.background = t.colore;
      i.style.boxShadow = `0 0 0 4px ${t.colore}38`;
      voce(i, t.nome);
    }
    if ($("strato-cerchi").checked) {
      const s = h("span", "scala-cerchi");
      s.append("cerchio della potenza:");
      for (const [p, et] of [[100, "100 kW"], [1e4, "10 MW"], [1e6, "1 GW"]]) {
        const i = h("i", "cerchio-scala"); i.setAttribute("aria-hidden", "true");
        const d = Math.round(2 * raggio(p) * (st.m ? fattoreZoom(st.m.getZoom()) : 1));
        i.style.width = i.style.height = `${d}px`;
        s.append(i, et);
      }
      L.appendChild(s);
    }
    const n = h("span", "legenda-nota", "Bordo bianco: il sito scelto. La potenza «conc.» è quella nominale di concessione.");
    L.appendChild(n);
  }
  const fattoreZoom = (z) => (z <= 4 ? 0.5 : z <= 6 ? 0.5 + (z - 4) * 0.1 : z <= 9 ? 0.7 + (z - 6) * 0.1 : z <= 14 ? 1 + (z - 9) * 0.16 : 1.8);

  // ================================================================== sito scelto
  function scegli(k, { vola = false, tabella = false } = {}) {
    st.sel = k === null || k === undefined ? null : k;
    disegnaScelto();
    if (st.tabella) st.tabella.evidenzia((r) => r.k === st.sel);
    const s = st.sel === null ? null : st.siti[st.sel];
    $("passo-scelto").hidden = !s;
    scheda(s);
    if (s && vola && st.m) st.m.flyTo({ center: [s.lon, s.lat], zoom: Math.max(st.m.getZoom(), 13), duration: 700 });
    if (s && tabella) {
      let i = st.ordinati.findIndex((x) => x.k === s.k);
      if (i >= st.quanti) { st.quanti = Math.ceil((i + 1) / PASSO) * PASSO; mostraTabella(); }
      const tr = [...document.querySelectorAll("#tabella-siti tbody tr.evidenziata")][0];
      if (tr) tr.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    if (window.EUGENIO_COLLEGAMENTO && st.pronto) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function scheda(s) {
    const box = $("scheda-sito"); box.innerHTML = "";
    if (!s) return;
    box.appendChild(h("h3", null, s.nome || "Sito senza nome"));
    const dl = h("dl", "scheda-dati");
    const riga = (k, v) => { if (v === null || v === undefined || v === "") return; dl.append(h("dt", null, k), h("dd", null, v)); };
    riga("Potenza", s.potenza_kw === null ? "non nota" : `${kw(s.potenza_kw)}${s.potenza_da === "concessione" ? " – potenza nominale di concessione, non della turbina" : " – installata"}`);
    riga("Tipologia", s.tipNome);
    riga("Comune", etComune(s) || s.comuneFonte || "–");
    if (s.comuneFonte && s.comune && piano(s.comuneFonte) !== piano(s.comune)) riga("Comune per la fonte", s.comuneFonte);
    riga("Regione", s.regNome || "–");
    riga("Salto", s.salto_m ? `${num(s.salto_m, 1)} m` : "");
    riga("Coordinate", `${num(s.lat, 5)} N, ${num(s.lon, 5)} E${s.posizione && s.posizione !== "esatta" ? ` (posizione ${s.posizione})` : ""}`);
    riga("Fonte", `${s.fonteBase}${s.n_fonti > 1 ? ` e altre ${s.n_fonti - 1} (${s.n_fonti} fonti fuse in un sito)` : ""}`);
    riga("Stato", s.stato);
    riga("Licenza", s.licenza);
    box.appendChild(dl);
    const r = h("div", "riga-campi");
    const vai = h("button", "bottone secondario", "Vai sulla mappa"); vai.type = "button";
    vai.addEventListener("click", () => st.m && st.m.flyTo({ center: [s.lon, s.lat], zoom: 16, duration: 700 }));
    const opp = h("a", "bottone secondario", "Opportunità idroelettriche nel comune"); opp.href = s.istat ? `idro.html?tipo=comune&comune=${s.istat}` : "idro.html";
    const togli = h("button", "bottone secondario", "Togli la scelta"); togli.type = "button"; togli.addEventListener("click", () => scegli(null));
    r.append(vai, opp, togli);
    box.appendChild(r);
  }

  // ================================================================== tabella
  const COLONNE = [
    { chiave: "nome", titolo: "Sito", formato: (v) => v || "(senza nome)" },
    { chiave: "regNome", titolo: "Regione", classe: "solo-largo" },
    { chiave: "comune", titolo: "Comune", formato: (v, r) => etComune(r) || r.comuneFonte || "" },
    { chiave: "potenza_kw", titolo: "Potenza (kW)", tipo: "numero", formato: (v, r) => (v === null ? "" : `${num(v, v < 10 ? 1 : 0)}${r.potenza_da === "concessione" ? " conc." : ""}`) },
    { chiave: "tipNome", titolo: "Tipologia" },
    { chiave: "salto_m", titolo: "Salto (m)", tipo: "numero", classe: "solo-largo", formato: (v) => (v ? num(v, 1) : "") },
    { chiave: "fonteNome", titolo: "Fonte", classe: "solo-largo" },
  ];
  const vuotoV = (v) => v === null || v === undefined || v === "" || (typeof v === "number" && !Number.isFinite(v));
  function ordina() {
    const { chiave, verso } = st.ordine;
    const righe = st.filtrati.slice();
    if (chiave && verso) {
      const col = COLONNE.find((c) => c.chiave === chiave), sgn = verso === "desc" ? -1 : 1;
      const val = (r) => (chiave === "comune" ? (etComune(r) || r.comuneFonte) : r[chiave]);
      righe.sort((a, b) => {
        const x = val(a), y = val(b), vx = vuotoV(x), vy = vuotoV(y);
        if (vx || vy) return vx === vy ? 0 : vx ? 1 : -1;
        if (col && col.tipo === "numero") return sgn * (x - y);
        return sgn * String(x).localeCompare(String(y), "it", { numeric: true, sensitivity: "base" });
      });
    }
    st.ordinati = righe;
  }
  function mostraTabella() {
    if (!st.tabella) {
      st.tabella = T.crea({ colonne: COLONNE, righe: [], didascalia: "Siti idroelettrici trovati", didascaliaNascosta: true,
        suOrdina: async (chiave, verso) => { st.ordine = { chiave: verso ? chiave : null, verso }; ordina(); mostraTabella(); },
        suRiga: (r) => scegli(r.k, { vola: true }) });
      $("tabella-siti").appendChild(st.tabella.elemento);
    }
    if (!st.ordinati.length && st.filtrati.length) ordina();
    const n = st.ordinati.length;
    st.tabella.imposta(st.ordinati.slice(0, st.quanti));
    st.tabella.evidenzia((r) => r.k === st.sel);
    const b = $("mostra-altri");
    b.hidden = n <= st.quanti;
    b.style.display = b.hidden ? "none" : "";          // .bottone ha un display suo: hidden da solo non basta
    b.textContent = `Mostra altri ${num(Math.min(PASSO, n - st.quanti))} (righe ${num(Math.min(st.quanti, n))} di ${num(n)})`;
    $("tabella-siti").hidden = !n;
    messaggio("messaggio-ricerca", !st.siti.length ? "" : n ? "" : "Nessun sito con questi filtri.");
  }

  // ================================================================== regioni, comuni e ricerca
  function elencoRegioni() {
    const sel = $("filtro-regione"), conta = {};
    for (const s of st.siti) if (s.cod) conta[s.cod] = (conta[s.cod] || 0) + 1;
    const val = sel.value;
    sel.innerHTML = "";
    const t = h("option", null, `tutta Italia (${num(st.siti.length)})`); t.value = ""; sel.appendChild(t);
    for (const [cod, nome] of Object.entries(REGIONI).sort((a, b) => a[1].localeCompare(b[1], "it"))) {
      const o = h("option", null, `${nome} (${num(conta[cod] || 0)})`); o.value = cod; sel.appendChild(o);
    }
    sel.value = val;
  }
  function elencoComuni() {
    const dl = $("elenco-comuni-siti"); dl.innerHTML = "";
    const nomi = new Set();
    for (const s of st.siti) if (!st.reg || s.cod === st.reg) { const c = etComune(s) || s.comuneFonte; if (c) nomi.add(c); }
    [...nomi].sort((a, b) => a.localeCompare(b, "it")).slice(0, 3000).forEach((c) => { const o = h("option"); o.value = c; dl.appendChild(o); });
  }
  function tipologieCaselle() {
    const fs = $("filtro-tipologie");
    for (const t of TIPOLOGIE) {
      const l = h("label", "casella-strato casella-tipologia"), c = h("input");
      c.type = "checkbox"; c.checked = st.tipi.has(t.id); c.id = `tip-${t.id}`; c.value = t.id;
      c.addEventListener("change", () => { if (c.checked) st.tipi.add(t.id); else st.tipi.delete(t.id); applica(); });
      const i = h("i", "campione-rete cabina"); i.setAttribute("aria-hidden", "true"); i.style.background = t.colore;
      const n = h("span", "aiuto-breve"); n.id = `n-tip-${t.id}`;
      l.append(c, " ", i, ` ${t.nome} `, n);
      fs.appendChild(l);
    }
  }
  function scriviTipi() { for (const t of TIPOLOGIE) $(`tip-${t.id}`).checked = st.tipi.has(t.id); }
  async function vaiRegione(cod, { vola = true } = {}) {
    st.reg = cod || "";
    $("filtro-regione").value = st.reg;
    if (st.confini) st.confini.scegliRegione(st.reg);
    if (E && E.seleziona && st.reg) E.seleziona(st.reg);
    elencoComuni();
    applica();
    if (!vola || !st.m) return;
    if (!st.reg) { vediItalia(st.m); return; }
    const b = await C.riquadroRegione(st.reg);
    if (b) st.m.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 20, duration: 600 });
  }
  function inquadra() {
    if (!st.filtrati.length || !st.m) return;
    let w = 180, s = 90, e = -180, n = -90;
    for (const x of st.filtrati) { if (x.lon < w) w = x.lon; if (x.lon > e) e = x.lon; if (x.lat < s) s = x.lat; if (x.lat > n) n = x.lat; }
    if (st.filtrati.length === 1) st.m.flyTo({ center: [w, s], zoom: 14, duration: 600 });
    else st.m.fitBounds([[w, s], [e, n]], { padding: 40, maxZoom: 14, duration: 600 });
  }
  function azzera() {
    st.tipi = new Set(TIPOLOGIE.map((t) => t.id)); scriviTipi();
    st.com = ""; st.nome = ""; $("filtro-comune").value = ""; $("filtro-nome").value = "";
    st.senza = true; $("senza-potenza").checked = true;
    st.pmin = st.pmax = null; campiPotenza();
    if (st.cur && st.valori.length) st.cur.imposta(st.valori, st.valori[0], st.valori[st.valori.length - 1]);
    vaiRegione("", { vola: false });
    messaggio("messaggio-ricerca", "Filtri azzerati.");
  }

  // ================================================================== mappa
  function vediItalia(m, durata = 600) {
    const c = m.cameraForBounds([[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], { padding: 10 });
    if (c) m.easeTo({ ...c, zoom: Math.max(5, c.zoom), bearing: 0, pitch: 0, duration: durata });
  }
  function primoSopra(m) { const l = m.getStyle().layers.find((x) => !["sfondo", "contesto", "ortofoto"].includes(x.id)); return l ? l.id : undefined; }
  async function mappa() {
    const m = new ml.Map({ container: "mappa-siti", bounds: [[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], fitBoundsOptions: { padding: 10 },
      maxZoom: 19, minZoom: 4, attributionControl: false, canvasContextAttributes: { preserveDrawingBuffer: true },
      style: { version: 8, sources: {}, layers: [{ id: "sfondo", type: "background", paint: { "background-color": colore("--carta") } }] } });
    st.m = m;
    if (window.EUGENIO_LIMITI) window.EUGENIO_LIMITI.collega(m);
    m.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new ml.ScaleControl({ unit: "metric" }), "bottom-left");
    m.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
    await new Promise((ok) => m.on("load", ok));
    m.resize(); vediItalia(m, 0);
    $("mappa-siti").querySelectorAll(".maplibregl-compact-show").forEach((x) => x.classList.remove("maplibregl-compact-show"));
    document.addEventListener("eugenio:ridimensiona", () => m.resize());
    document.addEventListener("eugenio:aspetto", () => m.setPaintProperty("sfondo", "background-color", colore("--carta")));
    if (window.pmtiles) { const proto = new window.pmtiles.Protocol(); ml.addProtocol("pmtiles", proto.tile); }
    if (window.EUGENIO_RIGHELLO) st.righello = window.EUGENIO_RIGHELLO.aggiungi(m, { dove: $("posto-righello") });
    if (window.EUGENIO_SPOSTA && $("sposta-ortofoto")) st.sposta = window.EUGENIO_SPOSTA.crea($("sposta-ortofoto"), { pagina: "idro-siti", suCambio: spostaTessere });
    // clic su una regione (sotto lo zoom 9) = regione in primo piano e nel filtro; non se sotto il mouse c'è un sito
    try {
      st.confini = await C.aggiungi(m, { suRegione: (cod) => vaiRegione(cod), attivo: (ev) => !sitoSotto(ev.point) && !(st.righello && st.righello.attivo && st.righello.attivo()),
        suggerimento: null });
    } catch { /* confini non disponibili */ }
    stratiSiti(m);
    if (window.EUGENIO_STRATI) { try { st.strati = await window.EUGENIO_STRATI.aggiungi(m, { caselle: $("caselle-strati"), legenda: $("legenda-strati"), sotto: () => primoSopra(m) }); } catch { /* niente */ } }
    $("caselle-strati").addEventListener("change", aggiornaSposta);
    m.on("zoomend", legenda);
    await ortofoto(m);
    if (window.EUGENIO_ESPORTA) window.EUGENIO_ESPORTA.pulsanti($("scarica-dettaglio"), m, () => opzioniImmagine(m), $("messaggio-dettaglio"));
    disegnaSiti();
  }

  // ---- ortofoto (come Ortofoto e Opportunità idroelettriche: fonti del server, migliore nel punto, scelta a mano)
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
    } catch { $("attribuzione-ortofoto").textContent = "Il servizio delle ortofoto non risponde: restano i confini e i siti."; return; }
    st.contesto = st.fonti.find((f) => f.id === CONTESTO) || null;
    if (st.contesto) { m.addSource("contesto", sorgente(st.contesto)); m.addLayer({ id: "contesto", type: "raster", source: "contesto", paint: { "raster-opacity": 0.95 } }, primoSopra(m)); }
    $("fonte-dettaglio").addEventListener("change", (e) => { st.manuale = true; scegliFonte(e.target.value); });
    await elencoFonti();
    m.on("moveend", elencoFonti);
  }
  let giroFonti = 0;
  const zonaVuota = (f, c) => { const n = 2 ** 12; return `${f.id}@${Math.floor((c.lng + 180) / 360 * n)}_${Math.floor((1 - Math.asinh(Math.tan(c.lat * Math.PI / 180)) / Math.PI) / 2 * n)}`; };
  st.vuote = new Set(); st.provate = new Set();
  async function elencoFonti() {
    const m = st.m, mio = ++giroFonti, c = m.getCenter();
    let qui;
    try { qui = C.fontiNelPunto ? await C.fontiNelPunto(st.fonti, c.lng, c.lat) : st.fonti; } catch { qui = st.fonti; }
    if (mio !== giroFonti) return;
    const sel = $("fonte-dettaglio"); sel.innerHTML = "";
    qui.forEach((f) => { const o = h("option", null, `${f.nome}${f.copia ? "" : " (solo consultazione)"}`); o.value = f.id; sel.appendChild(o); });
    const n = h("option", null, "nessuna ortofoto"); n.value = ""; sel.appendChild(n);
    if (st.manuale && st.fonte && !qui.some((f) => f.id === st.fonte.id)) st.manuale = false;
    const migliore = qui.find((f) => f.id !== CONTESTO && !st.vuote.has(zonaVuota(f, c))) || qui[0] || null;
    if (!st.manuale && (migliore ? migliore.id : "") !== (st.fonte ? st.fonte.id : "")) scegliFonte(migliore ? migliore.id : "");
    sel.value = st.fonte ? st.fonte.id : "";
    if (!st.manuale && st.fonte) provaVuota(st.fonte);
  }
  async function provaVuota(f) {
    const m = st.m, c = m.getCenter(), k = zonaVuota(f, c);
    if (!f.tessere || f.pmtiles || f.id === CONTESTO || st.provate.has(k) || m.getZoom() < 10) return;
    st.provate.add(k);
    const z = Math.max(f.zoom[0], Math.min(f.zoom[1], Math.floor(Math.max(m.getZoom(), 14)))), n = 2 ** z;
    const x = Math.floor((c.lng + 180) / 360 * n), y = Math.floor((1 - Math.asinh(Math.tan(c.lat * Math.PI / 180)) / Math.PI) / 2 * n);
    try {
      const r = await fetch(location.origin + f.tessere.replace("{z}", z).replace("{x}", x).replace("{y}", y));
      if (r.ok && r.headers.get("X-Ortofoto-Vuota") === "1") { st.vuote.add(k); if (!st.manuale && st.fonte && st.fonte.id === f.id) await elencoFonti(); }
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
    if (PROVA) righe.push("ATTENZIONE: DATI SINTETICI DI PROVA (?prova=1), non reali.");
    if (f) righe.push(`Ortofoto: ${f.citazione} – licenza ${f.licenza} (${f.scheda}).`);
    else if (st.contesto) righe.push(`Contesto: ${st.contesto.citazione} – licenza ${st.contesto.licenza} (${st.contesto.scheda}).`);
    if (st.strati) righe.push(...st.strati.righe());
    righe.push(`Siti idroelettrici (${num(st.filtrati.length)}): colore = tipologia (${TIPOLOGIE.map((t) => `${t.nome.toLowerCase()} ${t.colore}`).join(", ")}); cerchio = potenza in scala logaritmica.`);
    righe.push(`Filtri: ${testoFiltri()}.`);
    righe.push("Impianti: JRC, Global Energy Monitor, IAR-HP, PoliMi, RSE, Arpae Emilia-Romagna (CC BY 4.0); catasti delle derivazioni di Bolzano e Milano (CC0 1.0), Trento, Liguria, Piemonte, Toscana, Calabria (CC BY 4.0), Veneto e Friuli Venezia Giulia (IODL 2.0); © contributori OpenStreetMap (ODbL 1.0). Elaborazione EuGEnio – eugenio.statocritico.it.");
    righe.push(`${C.ATTRIBUZIONE}. Mappa: MapLibre GL JS (BSD-3).`);
    const c = m.getCenter();
    return { titolo: `Siti idroelettrici – ${c.lat.toFixed(5)} N, ${c.lng.toFixed(5)} E`, righe, nome: `siti_idroelettrici_${new Date().toISOString().slice(0, 10)}` };
  }
  function testoFiltri() {
    const t = [];
    t.push(st.reg ? REGIONI[st.reg] : "tutta Italia");
    if (st.com) t.push(`comune «${st.com}»`);
    if (st.nome) t.push(`nome «${st.nome}»`);
    if (st.pmin !== null || st.pmax !== null) t.push(`potenza ${st.pmin !== null ? `da ${kw(st.pmin)}` : ""}${st.pmin !== null && st.pmax !== null ? " " : ""}${st.pmax !== null ? `fino a ${kw(st.pmax)}` : ""}`);
    if (!st.senza) t.push("senza i siti con la potenza non nota");
    if (st.tipi.size < TIPOLOGIE.length) t.push(`tipologie: ${TIPOLOGIE.filter((x) => st.tipi.has(x.id)).map((x) => x.nome.toLowerCase()).join(", ") || "nessuna"}`);
    return t.join("; ");
  }

  // ================================================================== file
  function datiFile() {
    if (!st.filtrati.length) return "Nessun sito da scaricare con questi filtri.";
    ordina();
    const int = ["Sito", "Regione", "Comune", "Provincia", "Codice ISTAT del comune", "Comune per la fonte", "Potenza (kW)", "Potenza: tipo", "Tipologia",
      "Salto (m)", "Latitudine", "Longitudine", "Posizione", "Fonte", "Fonti fuse", "Stato", "Licenza della riga"];
    const righe = st.ordinati.map((s) => [s.nome, s.regNome, s.comune, s.prov, s.istat || "", s.comuneFonte, s.potenza_kw, s.potenza_da === "concessione" ? "nominale di concessione" : s.potenza_da ? "installata" : "",
      s.tipNome, s.salto_m, s.lat, s.lon, s.posizione, s.fonteNome, s.n_fonti, s.stato, s.licenza]);
    const osm = st.ordinati.some((s) => /odbl/i.test(s.licenza || ""));
    const piede = [
      ...(PROVA ? ["ATTENZIONE: DATI SINTETICI DI PROVA (?prova=1), non reali."] : []),
      `Filtri: ${testoFiltri()}.`,
      "Impianti: JRC Hydro-power plants database (European Commission – JRC), Global Energy Monitor – Global Hydropower Tracker, IAR-HP (Galletti et al., ESSD 2025), Italian Hydropower Programmable Plants Database v2 (Politecnico di Milano), RSE – Atlante Integrato, Arpae Emilia-Romagna – Osservatorio energia: CC BY 4.0.",
      "Catasti delle derivazioni: Provincia autonoma di Bolzano e Città metropolitana di Milano (CC0 1.0); Provincia autonoma di Trento, Regione Liguria, Regione Piemonte, Regione Toscana, Regione Calabria (CC BY 4.0); Regione del Veneto e Regione autonoma Friuli Venezia Giulia (IODL 2.0). Titolari e concessionari non riportati.",
      ...(osm ? ["Righe con licenza ODbL 1.0: © contributori OpenStreetMap (https://www.openstreetmap.org/copyright); restano sotto ODbL 1.0."] : []),
      "Dati modificati da EuGEnio: doppioni fra le fonti fusi, tipologia tradotta, comune dai confini ISTAT 2026 generalizzati (CC BY 4.0).",
      "Potenza: installata dove la fonte la dà, altrimenti nominale di concessione (non è la potenza della turbina). Copertura diversa da regione a regione.",
      "Licenza dell'elaborazione: CC BY 4.0 – Fonte: EuGEnio – eugenio.statocritico.it.",
    ];
    const nome = `siti_idroelettrici_${new Date().toISOString().slice(0, 10)}`;
    const doc = { titolo: "Siti idroelettrici", sottotitolo: `${num(righe.length)} siti – ${testoFiltri()}`, nome_file: nome,
      // il servizio dei documenti accetta al più 5.000 righe per tabella e 10.000 in tutto: tabelle da 4.000
      sezioni: [{ titolo: "Siti", blocchi: [
        ...(righe.length > MAX_EXCEL ? [{ tipo: "avvertenza", testo: `Nel file Excel ci sono le prime ${num(MAX_EXCEL)} righe su ${num(righe.length)}: il CSV le ha tutte.` }] : []),
        ...Array.from({ length: Math.ceil(Math.min(righe.length, MAX_EXCEL) / 4000) }, (_, i) => ({ tipo: "tabella", intestazioni: int, righe: righe.slice(i * 4000, Math.min((i + 1) * 4000, MAX_EXCEL)) }))] },
        { titolo: "Fonti e licenze", blocchi: piede.map((t) => ({ tipo: "paragrafo", testo: t })) }],
      fonti: [{ testo: "JRC Hydro-power plants database, CC BY 4.0", url: "https://github.com/energy-modelling-toolkit/hydro-power-database" },
        { testo: "Global Energy Monitor, Global Hydropower Tracker, CC BY 4.0", url: "https://globalenergymonitor.org/projects/global-hydropower-tracker/" },
        { testo: "RSE – Atlante Integrato, CC BY 4.0", url: "https://atlanteintegrato.rse-web.it/" },
        { testo: "© contributori OpenStreetMap, ODbL 1.0", url: "https://www.openstreetmap.org/copyright" }] };
    return { csv: [`${nome}.csv`, [{ titolo: "Siti idroelettrici", intestazioni: int, righe }], piede], doc };
  }

  // ================================================================== collegamento a questa simulazione
  // centro=lat*lon*zoom, pmin= pmax= (kW), tip=fluente_bacino… (solo se non tutte), sito=<id del server>, fonte=<ortofoto>;
  // regione (reg), comune (com), nome, casella dei siti senza potenza (senza) e dei cerchi (cerchi) dai controlli
  const sei = (x) => Number(x).toFixed(6);
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    regione: false,
    chiavi: ["centro", "pmin", "pmax", "tip", "sito", "fonte"],
    principali: ["pmin", "pmax", "tip", "sito"],
    pronto: () => st.pronto,
    leggi() {
      const m = st.m;
      if (!m || !st.pronto) return null;
      const c = m.getCenter(), s = st.sel === null ? null : st.siti[st.sel];
      return { centro: [sei(c.lat), sei(c.lng), m.getZoom().toFixed(2)].join("*"),
        pmin: st.pmin === null ? null : String(st.pmin), pmax: st.pmax === null ? null : String(st.pmax),
        tip: st.tipi.size === TIPOLOGIE.length ? null : ([...st.tipi].join("_") || "-"),
        sito: s ? s.id : null, fonte: st.manuale ? (st.fonte ? st.fonte.id : "nessuna") : null };
    },
    async applica(p) {
      if (p.has("tip")) { st.tipi = new Set(p.get("tip").split("_").filter((x) => TIPO[x])); scriviTipi(); }
      if (p.has("pmin") || p.has("pmax")) {
        $("filtro-pmin").value = p.get("pmin") || ""; $("filtro-pmax").value = p.get("pmax") || "";
        daCampi();
      } else applica();
      const s = p.get("sito") ? st.siti.find((x) => String(x.id) === p.get("sito")) : null;
      if (s) scegli(s.k, { tabella: true });
      const [lat, lon, z] = (p.get("centro") || "").split("*").map(Number);
      if ([lat, lon, z].every(Number.isFinite) && st.m) st.m.jumpTo({ center: [lon, lat], zoom: z });
      if (p.has("fonte")) {
        st.manuale = true;
        const id = p.get("fonte") === "nessuna" ? "" : p.get("fonte");
        if (!id || st.fonti.some((f) => f.id === id)) scegliFonte(id);
        await elencoFonti();
      }
    },
  });

  // ================================================================== avvio
  tipologieCaselle();
  legenda();
  if (R && R.pulsantiDati) R.pulsantiDati($("scarica-dati"), datiFile, $("messaggio-dati"), ["csv", "xlsx"]);
  $("tutta-italia").addEventListener("click", () => vaiRegione(""));
  $("strato-cerchi").addEventListener("change", aggiornaCerchi);
  $("senza-potenza").addEventListener("change", () => { st.senza = $("senza-potenza").checked; applica(); });
  $("filtro-regione").addEventListener("change", () => {
    const rip = window.EUGENIO_COLLEGAMENTO && window.EUGENIO_COLLEGAMENTO.inRipristino && window.EUGENIO_COLLEGAMENTO.inRipristino();
    vaiRegione($("filtro-regione").value, { vola: !rip });
  });
  let timerTesto = 0;
  for (const [id, k] of [["filtro-comune", "com"], ["filtro-nome", "nome"]]) {
    $(id).addEventListener("input", () => { clearTimeout(timerTesto); timerTesto = setTimeout(() => { st[k] = $(id).value.trim(); applica(); }, 250); });
    $(id).addEventListener("change", () => { clearTimeout(timerTesto); st[k] = $(id).value.trim(); applica(); });
  }
  for (const id of ["filtro-pmin", "filtro-pmax"]) $(id).addEventListener("change", daCampi);
  $("azzera-filtri").addEventListener("click", azzera);
  $("inquadra").addEventListener("click", inquadra);
  $("mostra-altri").addEventListener("click", () => { st.quanti += PASSO; mostraTabella(); });
  if (E) {
    E.suRegione = (cod) => vaiRegione(cod);
    E.suStessaRegione = (cod) => vaiRegione(cod);
    E.mappaPrincipale = { nazionale: () => vaiRegione("") };
  }

  messaggio("messaggio-ricerca", "Carico i siti idroelettrici…");
  const mappaPronta = mappa().catch((e) => messaggio("messaggio-dettaglio", `Mappa non disponibile: ${e.message}`, true));
  carica().then(async (siti) => {
    st.siti = siti;
    if (!siti.length) { messaggio("messaggio-ricerca", "L'archivio degli impianti non è ancora sul server: nessun sito da mostrare.", true); return; }
    messaggio("messaggio-ricerca", "");
    elencoRegioni(); elencoComuni(); preparaSlider();
    applica();
    await mappaPronta;
    disegnaSiti();
    comuniIstat().catch(() => { /* restano i comuni delle fonti */ });
  }).catch((e) => messaggio("messaggio-ricerca", `Siti non disponibili: ${e.message}.`, true))
    .finally(async () => {
      await mappaPronta;
      st.pronto = true;
      if (st.m && window.EUGENIO_COLLEGAMENTO) st.m.on("moveend", () => window.EUGENIO_COLLEGAMENTO.aggiorna());
    });
  window.EUGENIO_SITI_IDRO = { st, applica, scegli, vaiRegione, datiFile, gradini, raggio, codiceRegione, opzioniImmagine };
})();
