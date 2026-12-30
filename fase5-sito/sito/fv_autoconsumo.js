"use strict";
// Fotovoltaico › «Calcolo FV in autoconsumo» (fv-autoconsumo.html, fase 20, 26/12/2026). Contratto in fase20-fv-autoconsumo/CONTRATTO.md.
//  1. Luogo e meteo   comune (scelta_comune.js e mappa), anno tipo (/api/anno-tipo/{istat}/ore), anno reale (/api/edifici/clima-orario) o file tuo
//  2. Valori          tabella generata da dati/fv/campi.json, uguale al foglio «Dati»; curva di carico (curve_locali.js)
//  3. Risultati       EUGENIO_AUTOCONSUMO.calcola e .confronti (fv_autoconsumo_calcolo.js), grafici di fv_grafici.js
//  4. Sintesi         cifre, avvisi, ipotesi; Excel con le formule (xlsx_compila.js), dati in CSV, Excel, ODS e PDF (documenti_locali.js)
// RISERVATEZZA: al server vanno solo il codice del comune e le scelte del meteo. Consumi, curve e file restano nel browser: nessuna richiesta li
// contiene e il collegamento li esclude (NON_NEL_COLLEGAMENTO). Lo controlla tests/test_fv_autoconsumo_browser.py.
(function () {
  const $ = (id) => document.getElementById(id);
  const V = ((document.currentScript && document.currentScript.src.match(/\?v=\w+/)) || [""])[0];
  const E = window.EUGENIO, C = window.EUGENIO_CURVE, G = window.EUGENIO_FV_GRAFICI, COL = window.EUGENIO_COLLEGAMENTO;
  const PROVA = new URLSearchParams(location.search).get("prova") === "1";
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"], GIORNI = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const MESI_LUNGHI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const fin = Number.isFinite, fmt = (v, d = 0) => (v === null || v === undefined || !fin(+v) ? "–" : window.EUGENIO_NUMERI.formato(v, d).replace(/^-(?=[0,.]*$)/, "").replace(/^-/, "−"));
  const h = (tag, cls, t) => { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; };
  const messaggio = (id, t, errore = false) => { const m = $(id); m.textContent = t; m.classList.toggle("errore", errore); };
  const PRIMO_ANNO_REALE = 2023, ULTIMO_ANNO_REALE = new Date().getFullYear() - 1;

  // valori che la pagina riempie da sé: in tabella si leggono e si cambiano nella scheda 1
  const DA_PAGINA = new Set(["comune", "fonte_meteo", "riferimento_orario_meteo", "irradianza", "irradianza_diffusa", "temperatura", "radiazione_mensile"]);
  const NON_NEL_COLLEGAMENTO = new Set(["consumo_annuo", "consumi_f1", "consumi_f2", "consumi_f3", "produzione_misurata", "prelievo_misurato", "immissione_misurata", "spesa_annua",
    "pdc_fabbisogno", "acs_giorno", "profili_orari", "curva_consumi", "curva_membri", ...DA_PAGINA]);
  const NOMI_SCELTE = { anno_tipo: "anno tipo", anno_reale: "anno reale", pvgis: "PVGIS", file: "file tuo", haydavies: "Hay-Davies", perez: "Perez", utc: "UTC", ac: "in alternata (AC)", dc: "in continua (DC)",
    nord: "nord", centro: "centro", sud: "sud", abitazione_principale: "abitazione principale", altra_abitazione: "altra abitazione", ente_pubblico: "ente pubblico", ente_non_commerciale: "ente non commerciale",
    annuo: "totale dell'anno", mensili_fasce: "12 mesi per fascia (bollette)", curva: "curva di carico", universita: "università", automatico: "automatico", fatture: "dalle bollette", media_misurata: "media delle ore misurate",
    scaldacqua_pdc: "scaldacqua a pompa di calore", rid: "ritiro dedicato", mercato: "vendita a un trader", cer: "comunità energetica (CER)", ferx: "tariffa FER X", ssp: "scambio sul posto",
    autoconsumatore_a_distanza: "autoconsumatore a distanza", gruppo: "gruppo nello stesso edificio", domestica_bt: "domestica, bassa tensione", altre_bt: "altri usi, bassa tensione", altre_mt: "altri usi, media tensione", at: "alta tensione",
    b: "lettera b", c: "lettera c", nuova_costruzione: "nuova costruzione", demolizione_ricostruzione: "demolizione e ricostruzione", ristrutturazione_1: "ristrutturazione importante, 1° livello", ristrutturazione_2: "ristrutturazione importante, 2° livello",
    impianto_termico: "nuovo impianto termico" };
  const nomeScelta = (s) => NOMI_SCELTE[s] || String(s).replace(/_/g, " ");

  const st = { campi: [], per: new Map(), comuni: null, valori: {}, comune: null, meteo: null, giroMeteo: 0, caricando: false, curve: { curva_consumi: null, curva_membri: null }, file: {},
    ris: null, conf: null, erroreCalcolo: null, errori: new Map(), istat: null, percorsi: new Map(), pronto: false, giornoTipo: 6, settimana: 26, da: null, fileMeteo: null };
  const righe = new Map();                                  // id del campo → { mostra, riga, gruppo }

  // ================================================================== valori
  const uguali = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b);
  // il valore quando l'utente non tocca niente: dal catalogo, dal comune o dalla curva
  function base(c) {
    if (["lat", "lon", "quota"].includes(c.id) && st.comune && fin(st.comune[c.id])) return st.comune[c.id];
    if (c.id === "anno") return st.meteo && st.meteo.anno ? st.meteo.anno : st.curve.curva_consumi ? st.curve.curva_consumi.anno : c.predefinito;
    if (c.id === "fonte_meteo") return "anno_tipo";
    if (c.id === "zona_incentivi" && st.comune && st.comune.regione) return +st.comune.regione <= 8 ? "nord" : +st.comune.regione <= 13 ? "centro" : "sud";   // DM 414/2023, Allegato 1
    return c.predefinito;
  }
  // le serie vuote del catalogo sono matrici di null
  const pieno = (v) => (Array.isArray(v) ? v.some(pieno) : v !== null && v !== undefined && v !== "");
  const valore = (id) => (id in st.valori ? st.valori[id] : st.per.has(id) ? base(st.per.get(id)) : null);
  // consumi usati davvero: con «automatico» la curva se c'è, poi le bollette, poi il totale dell'anno
  const modoUsato = () => window.EUGENIO_AUTOCONSUMO.modoConsumi({ modo_consumi: valore("modo_consumi"), ...Object.fromEntries([1, 2, 3].map((f) => [`consumi_f${f}`, (valore(`consumi_f${f}`) || []).flat()])) }, { curva_consumi: st.curve.curva_consumi ? st.curve.curva_consumi.ore : null });
  const testoModo = () => { const m = modoUsato(), pr = `divisi nelle ore con il profilo «${nomeScelta(valore("profilo_f"))}»`; return m === "curva" ? "curva di carico" : m === "mensili_fasce" ? `bollette, ${pr}` : `totale dell'anno, ${pr}`; };
  const cambiato = (id) => id in st.valori && !DA_PAGINA.has(id);
  function imposta(id, v, { ridisegna = true } = {}) {
    const c = st.per.get(id);
    if (!c) return;
    st.errori.delete(id);
    if (v === null || v === undefined || v === "" || uguali(v, base(c))) delete st.valori[id]; else st.valori[id] = v;
    if (ridisegna && righe.has(id)) righe.get(id).mostra();
    segni(); programma();
    if (COL) COL.aggiorna();
  }
  // «1.500» vale 1500 solo dove i numeri possono essere grandi: per coordinate, prezzi e quote il punto è decimale
  function numero(t, max = Infinity) {
    t = String(t).trim().replace(/[\s\u00a0]/g, "").replace(/−/g, "-");
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    else if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(t) && (max === null || max >= 1000)) t = t.replace(/\./g, "");
    return /^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : NaN;
  }
  function controlla(c, x) {
    if (!fin(x)) return "scrivi un numero";
    if (c.min !== null && c.min !== undefined && x < c.min) return `almeno ${fmt(c.min, 4).replace(/,?0+$/, (s) => (s.startsWith(",") ? "" : s))}`;
    if (c.max !== null && c.max !== undefined && x > c.max) return `al massimo ${testoNumero(c.max)}`;
    return null;
  }
  const testoNumero = (v) => (v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(6)).replace(".", ",") : String(v));
  const testoLeggibile = (c, v) => (v === null || v === undefined || v === "" ? "automatico" : Array.isArray(v) ? "tabella" : typeof v === "number" ? (/^(lat|lon|anno|anno_spesa)$/.test(c.id) ? testoNumero(v) : window.EUGENIO_NUMERI.formato(v, 4, 0)) : c.tipo === "si_no" ? (v === "si" ? "sì" : "no")
    : c.tipo === "data" ? v.split("-").reverse().join("/") : c.tipo === "scelta" ? nomeScelta(v) : String(v));

  // ================================================================== ingressi e calcolo
  function ingressi() {
    const v = { ...st.valori }, m = st.meteo;
    for (const id of ["lat", "lon", "quota", "anno", "modo_consumi", "zona_incentivi"]) v[id] = valore(id);
    v.comune = st.comune ? st.comune.nome : null;
    if (m) { v.fonte_meteo = m.fonte; v.riferimento_orario_meteo = m.riferimento; if (st.per.has("radiazione_mensile")) v.radiazione_mensile = [m.mesi.ghi.map((x, i) => +(x / GIORNI[i]).toFixed(4))]; }
    const s = (k) => (st.curve[k] ? st.curve[k].ore : null);
    const q = st.curve.curva_consumi && st.curve.curva_consumi.quarti;
    return { valori: v, serie: { ...(q ? Object.fromEntries(q.map((x, j) => [`curva_quarto_${j + 1}`, x])) : {}), curva_consumi: s("curva_consumi"), curva_membri: s("curva_membri"), irradianza: m ? m.ghi : null, irradianza_diffusa: m ? m.dhi : null, temperatura: m ? m.t : null } };
  }
  let attesa = 0, attesaConf = 0;
  function programma() { clearTimeout(attesa); attesa = setTimeout(calcola, 120); }
  function calcola() {
    clearTimeout(attesaConf);
    st.ris = null; st.conf = null; st.erroreCalcolo = null;
    if (st.meteo) {
      try { st.ris = window.EUGENIO_AUTOCONSUMO.calcola(ingressi()); } catch (e) { console.error(e); st.erroreCalcolo = `Il calcolo si è fermato: ${e.message}`; }
      if (st.ris) attesaConf = setTimeout(() => {
        try { st.conf = window.EUGENIO_AUTOCONSUMO.confronti(ingressi()); } catch (e) { console.error(e); st.conf = null; }
        if (schede.scelta === "risultati") disegnaRisultati();
        document.documentElement.dataset.fvPronto = String(++giri);
      }, 60);
    }
    passaRisultati();
    lato(); scheda();
    if (!st.ris) document.documentElement.dataset.fvPronto = String(++giri);
  }
  // cifre per «Obbligo di rinnovabili» e «Dati per le certificazioni ambientali» (stessa scheda del browser); mai i consumi
  function passaRisultati() {
    try {
      const a = st.ris && st.ris.anno, e = (st.ris && st.ris.economia) || {}, n = (x) => (Number.isFinite(x) ? x : null);
      if (!a) { sessionStorage.removeItem("eugenio-fv-risultati"); return; }
      sessionStorage.setItem("eugenio-fv-risultati", JSON.stringify({ versione: 1, kwp: ["potenza_kwp", "potenza_kwp_2", "potenza_kwp_3"].reduce((s, k) => s + (+valore(k) || 0), 0), van: n(e.van), tir: n(e.tir), pbt: n(e.pbt),
        lcoe: n(e.lcoe), produzione: n(a.produzione), autoconsumo: n(a.autoconsumo), consumo: null }));
    } catch (x) { /* memoria del browser non disponibile: i numeri si scrivono a mano */ }
  }
  let giri = 0;
  const scheda = () => { if (schede.scelta === "risultati") disegnaRisultati(); if (schede.scelta === "sintesi") sintesi(); };

  // ================================================================== 1. luogo e meteo
  const mappe = window.EUGENIO_SCELTA_COMUNE.mappe(async (regione, ancora) => {
    const r = await fetch(`dati/mappa/${regione}.json`);
    if (!r.ok) throw new Error(`mappa non disponibile (${r.status})`);
    const m = await r.json();
    if (!ancora()) return;
    const svg = E.el("svg", { viewBox: m.viewBox.join(" "), role: "img", "aria-label": "Mappa dei comuni" });
    $("mappa").querySelectorAll("svg").forEach((s) => s.remove());
    st.percorsi.clear(); $("mappa").prepend(svg);
    const g = E.el("g", {}, svg);
    for (const c of m.comuni) {
      const p = E.el("path", { d: c.d, fill: E.fondoComuni(regione) }, g);
      p.dataset.nome = c.nome; p.dataset.prov = c.prov;
      p.addEventListener("click", () => scegli({ istat: c.istat, nome: c.nome, prov: c.prov, regione }));
      st.percorsi.set(c.istat, p);
    }
    if (m.province) { const gp = E.el("g", { class: "province" }, svg); for (const pr of m.province) E.el("path", { d: pr.d }, gp); }
    E.sfondoItalia(svg).catch(() => {});
    E.mappaGrande(svg, m.viewBox);
    evidenzia();
  });
  function evidenzia() {
    E.togliScelto(st.percorsi);
    const p = st.istat && st.percorsi.get(st.istat);
    if (p) { p.classList.add("scelto"); p.parentNode.appendChild(p); }
  }
  async function scegli(c) {
    if (c.istat === st.istat) return;
    const mio = (st.giroLuogo = (st.giroLuogo || 0) + 1);
    st.istat = c.istat; st.comune = { istat: c.istat, nome: c.nome, prov: c.prov, regione: c.regione };
    for (const id of st.da === c.istat ? [] : ["lat", "lon", "quota"]) delete st.valori[id];        // coordinate scritte per un altro comune
    campo.mostra(c.istat); mostraLuogo(); segni();
    if (COL) COL.aggiorna();
    mappe.apri(c.regione).then((ok) => { if (ok && mio === st.giroLuogo) evidenzia(); }, (e) => messaggio("fv-messaggio-luogo", `La mappa non si carica: ${e.message}`, true));
    st.meteo = st.fileMeteo;                                  // il file dell'utente resta, il meteo dell'altro comune no
    calcola(); mostraMeteo();
    if (!st.fileMeteo) await caricaMeteo(); else mostraLuogo();
  }
  function mostraLuogo() {
    for (const k of ["lat", "lon", "quota"]) { const i = $(`fv-${k}`); if (document.activeElement !== i) i.value = testoNumero(valoreLuogo(k)); i.setAttribute("aria-invalid", String(st.errori.has(k))); if (righe.has(k)) righe.get(k).mostra(); }
    if (righe.has("comune")) righe.get("comune").mostra();
  }
  // le coordinate del catalogo (Rimini) valgono solo dopo aver scelto un comune o un punto
  const valoreLuogo = (k) => (k in st.valori ? st.valori[k] : st.comune && fin(st.comune[k]) ? st.comune[k] : null);
  for (const k of ["lat", "lon", "quota"]) $(`fv-${k}`).addEventListener("change", (e) => { campoLuogo(k, e.target.value); });
  function campoLuogo(k, t) {
    const c = st.per.get(k); if (!c) return;
    if (!t.trim()) { imposta(k, null); mostraLuogo(); return; }
    const x = numero(t, c.max), err = controlla(c, x);
    if (err) { st.errori.set(k, err); messaggio("fv-messaggio-luogo", `${c.nome}: ${err}.`, true); $(`fv-${k}`).setAttribute("aria-invalid", "true"); return; }
    messaggio("fv-messaggio-luogo", ""); imposta(k, x); mostraLuogo();
  }

  const fonte = () => document.querySelector('input[name="fv-fonte"]:checked').value;
  function scegliFonte(f) { const r = document.querySelector(`input[name="fv-fonte"][value="${f}"]`); if (r) r.checked = true; opzioniFonte(); }
  function opzioniFonte() { for (const f of ["anno_tipo", "anno_reale", "file"]) $(`fv-opz-${f}`).hidden = fonte() !== f; }
  const fetchJson = async (u) => {
    let r; try { r = await fetch(u); } catch (e) { throw new Error("il server non risponde: controlla la connessione o usa un file tuo"); }
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : `il server non risponde (${r.status}): riprova tra poco`);
    return d;
  };
  // da valori con ora di fine in UTC (clima-orario) a 8.760 ore d'inizio UTC, 29 febbraio tolto
  function daUtc(d) {
    const t0 = Date.parse(/(Z|[+-]\d{2}:?\d{2})$/.test(d.inizio) ? d.inizio : `${d.inizio}Z`), out = { ghi: new Array(C.ORE).fill(null), dhi: new Array(C.ORE).fill(null), t: new Array(C.ORE).fill(null) };
    for (let i = 0; i < d.ghi.length; i++) { const x = new Date(t0 + (i - 1) * 3600000); if (x.getUTCFullYear() !== d.anno) continue; const s = C.slot(x.getUTCMonth() + 1, x.getUTCDate(), x.getUTCHours()); if (s >= 0) for (const k of ["ghi", "dhi", "t"]) out[k][s] = d[k] && fin(d[k][i]) ? d[k][i] : null; }
    out.ghi[C.ORE - 1] = out.ghi[C.ORE - 1] || 0; out.dhi[C.ORE - 1] = out.dhi[C.ORE - 1] || 0;      // l'ultima ora sta nell'anno dopo: è notte
    const buchi = Math.max(C.riempi(out.ghi), C.riempi(out.dhi)); C.riempi(out.t);
    return { ...out, buchi };
  }
  function mesiMeteo(m) {
    const o = { ghi: new Array(12).fill(0), dhi: new Array(12).fill(0), t: new Array(12).fill(0) }; let s = 0;
    for (let k = 0; k < 12; k++) { const n = GIORNI[k] * 24; for (let i = 0; i < n; i++, s++) { o.ghi[k] += m.ghi[s] / 1000; if (m.dhi) o.dhi[k] += m.dhi[s] / 1000; if (m.t) o.t[k] += m.t[s] / n; } }
    if (!m.dhi) o.dhi = null; if (!m.t) o.t = null;
    return o;
  }
  async function caricaMeteo() {
    const f = fonte(), mio = ++st.giroMeteo;
    if (f === "file") { st.meteo = st.fileMeteo; if (!st.meteo) messaggio("fv-messaggio-meteo", "Scegli il file con le ore di sole e di temperatura."); mostraMeteo(); calcola(); return; }
    st.meteo = null; mostraMeteo();
    if (!st.istat) { calcola(); messaggio("fv-messaggio-meteo", "Scegli prima il comune."); return; }
    st.caricando = true; messaggio("fv-messaggio-meteo", f === "anno_tipo" ? "Preparo l'anno tipo del comune…" : "Leggo le ore dell'anno…"); lato(); scheda();
    try {
      let m;
      if (PROVA) {
        const d = window.EUGENIO_EDIFICI.climaSintetico(+$("fv-anno-reale").value, 44.06, 12.57), x = daUtc(d);
        Object.assign(st.comune, { lat: 44.06, lon: 12.57, quota: 5 });
        m = { ...x, fonte: f, riferimento: "utc", anno: f === "anno_reale" ? d.anno : null, testo: "DATI SINTETICI DI PROVA, non reali", avvisi: ["Dati sintetici di prova (?prova=1): non sono reali."] };
      } else {
        // l'anno tipo dà anche coordinate e quota del comune: serve pure con l'anno reale
        if (f === "anno_tipo" || !fin(st.comune.lat)) {
          const q = new URLSearchParams(); if ($("fv-sole").value !== "media") q.set("estremi_rad", $("fv-sole").value); if ($("fv-periodo").value !== "10") q.set("periodo", $("fv-periodo").value); if ($("fv-terreno").checked) q.set("terreno", "1");
          const d = await fetchJson(`/api/anno-tipo/${st.istat}/ore${f === "anno_tipo" && q.size ? `?${q}` : ""}`);
          if (mio !== st.giroMeteo) return;
          Object.assign(st.comune, { lat: d.lat, lon: d.lon, quota: d.quota_m });
          if (f === "anno_tipo") m = { ghi: d.ghi, dhi: d.dhi, t: d.t, fonte: f, riferimento: "solare", anno: null, periodo: d.periodo, scarto: d.scarto_ghi_annuo_pct, testo: `Anno tipo di ${d.comune}, statistiche ${d.anni[0]}–${d.anni[1]}${$("fv-sole").value === "anno_p90" ? ", anno prudente P90" : ""}${d.con_orizzonte ? ", con l'ombra dei monti" : ""}. ${d.fonte}. ${d.licenza}`, avvisi: d.note || [] };
        }
        if (f === "anno_reale") {
          const anno = +$("fv-anno-reale").value, d = await fetchJson(`/api/edifici/clima-orario/${st.istat}?anno=${anno}`);
          if (mio !== st.giroMeteo) return;
          if (d.anno !== anno) throw new Error(`per ${d.comune} il ${anno} non c'è (c'è il ${d.anno}): scegli un altro anno o l'anno tipo`);
          const x = daUtc(d); if (x.buchi > 0.02 * C.ORE) throw new Error(`al ${anno} mancano ${fmt(x.buchi)} ore: scegli un altro anno o l'anno tipo`);
          m = { ...x, fonte: f, riferimento: "utc", anno, testo: `Ore del ${anno} a ${d.comune}. ${d.fonte}`, avvisi: x.buchi ? [`${fmt(x.buchi)} ore mancanti, riempite con la stessa ora del giorno più vicino.`] : [] };
        }
      }
      if (mio !== st.giroMeteo) return;
      st.meteo = { ...m, mesi: mesiMeteo(m) };
      messaggio("fv-messaggio-meteo", m.avvisi.join(" "));
      messaggio("fv-messaggio-luogo", "");
    } catch (e) { if (mio === st.giroMeteo) messaggio("fv-messaggio-meteo", `Meteo non disponibile: ${e.message}.`.replace(/\.\.$/, "."), true); } finally {
      if (mio === st.giroMeteo) { st.caricando = false; mostraLuogo(); for (const id of ["anno", "zona_incentivi", "fonte_meteo", "riferimento_orario_meteo"]) if (righe.has(id)) righe.get(id).mostra(); mostraMeteo(); proponiAnno(); segni(); calcola(); if (COL) COL.aggiorna(); }
    }
  }
  function mostraMeteo() {
    const m = st.meteo; $("fv-meteo-esito").hidden = !m;
    if (!m) return;
    const x = m.mesi, somma = (v) => v.reduce((a, b) => a + b, 0);
    G.mostra($("fv-grafico-meteo"), "Radiazione globale orizzontale di ogni mese", { tipo: "barre", etichette: MESI, titoli: MESI_LUNGHI, unita: "kWh/m²", dec: 0,
      pile: [{ serie: x.dhi ? [1, 0] : [0] }], serie: x.dhi ? [{ nome: "diretta", colore: "var(--serie-3)", valori: x.ghi.map((v, i) => v - x.dhi[i]) }, { nome: "diffusa", colore: "var(--serie-2)", valori: x.dhi }] : [{ nome: "globale", colore: "var(--serie-3)", valori: x.ghi }] }, { nomeFile: "fv-radiazione" });
    const t = tabella([["mese", "Mese"], ["ghi", "Globale (kWh/m²)", 1], ...(x.dhi ? [["dhi", "Diffusa (kWh/m²)", 1]] : []), ...(x.t ? [["t", "Temperatura (°C)", 1]] : [])],
      MESI_LUNGHI.map((mese, i) => ({ mese, ghi: x.ghi[i], dhi: x.dhi && x.dhi[i], t: x.t && x.t[i] })), "Meteo di ogni mese", [["anno"], [fmt(somma(x.ghi), 0)], ...(x.dhi ? [[fmt(somma(x.dhi), 0)]] : []), ...(x.t ? [[fmt(x.t.reduce((a, b, i) => a + b * GIORNI[i], 0) / 365, 1)]] : [])]);
    $("fv-tabella-meteo").replaceChildren(t);
    $("fv-fonte-meteo").textContent = m.testo;
  }
  // tabella ordinabile in un contenitore con il riquadro: colonne [chiave, titolo, decimali] (decimali assenti = testo)
  function tabella(colonne, dati, titolo, piede = null) {
    const t = window.EUGENIO_TABELLA_ORDINABILE.crea({ colonne: colonne.map(([chiave, tit, dec]) => (dec === undefined ? { chiave, titolo: tit } : { chiave, titolo: tit, tipo: "numero", formato: (v, r) => fmt(v, r && r.decimali !== undefined ? r.decimali : dec) })), righe: dati, didascalia: titolo, didascaliaNascosta: true, classe: "mensili" });
    if (piede) { const r = t.elemento.createTFoot().insertRow(); piede.forEach(([x], i) => { const c = h(i ? "td" : "th", i ? "num" : null, x); r.appendChild(c); }); }
    const b = h("div", "tabella-scorre"); b.dataset.titolo = titolo; b.appendChild(t.elemento);
    return b;
  }
  function proponiAnno() {
    const c = st.curve.curva_consumi, b = $("fv-proposta-anno"), si = c && fonte() === "anno_tipo" && c.anno >= PRIMO_ANNO_REALE && c.anno <= ULTIMO_ANNO_REALE;
    b.hidden = !si; if (!si) return;
    b.replaceChildren(proposta(c.anno));
  }
  function proposta(anno) {
    const d = h("div"), x = h("button", "bottone secondario piccolo", `Usa il meteo del ${anno}`); x.type = "button";
    d.append(`La curva di carico è del ${anno}: con l'anno tipo le giornate di sole non cadono negli stessi giorni dei consumi. `, h("br"), x);
    x.addEventListener("click", () => { $("fv-anno-reale").value = String(anno); scegliFonte("anno_reale"); caricaMeteo(); });
    return d;
  }
  for (let a = ULTIMO_ANNO_REALE; a >= PRIMO_ANNO_REALE; a--) { const o = h("option", null, String(a)); o.value = a; $("fv-anno-reale").appendChild(o); }
  document.querySelectorAll('input[name="fv-fonte"]').forEach((r) => r.addEventListener("change", () => { opzioniFonte(); caricaMeteo(); }));
  for (const id of ["fv-sole", "fv-periodo", "fv-terreno"]) $(id).addEventListener("change", () => { if (fonte() === "anno_tipo" && st.istat) caricaMeteo(); });
  $("fv-anno-reale").addEventListener("change", caricaMeteo);
  $("fv-riferimento").addEventListener("change", () => { if (st.fileMeteo) { st.fileMeteo.riferimento = $("fv-riferimento").value; calcola(); if (righe.has("riferimento_orario_meteo")) righe.get("riferimento_orario_meteo").mostra(); } });
  const libreria = (f) => (/\.(xlsx|ods)$/i.test(f.name) ? window.EUGENIO_XLSX.fflate() : Promise.resolve(window.fflate));
  $("fv-file-meteo").addEventListener("change", async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    messaggio("fv-messaggio-meteo", "Leggo il file…");
    try {
      const d = await C.leggiMeteo(f, { fflate: await libreria(f) }); if (d.riferimento) $("fv-riferimento").value = d.riferimento;
      st.fileMeteo = { ghi: d.ghi, dhi: d.dhi, t: d.t, fonte: "file", riferimento: $("fv-riferimento").value, anno: null, testo: `File dell'utente (${d.formato})`, avvisi: d.avvisi };
      st.fileMeteo.mesi = mesiMeteo(st.fileMeteo); st.meteo = st.fileMeteo; st.giroMeteo++;
      messaggio("fv-messaggio-meteo", [`Letto: ${d.formato}.`, ...d.avvisi, ...(valoreLuogo("lat") === null ? ["Scegli il comune o scrivi latitudine e longitudine."] : [])].join(" "));
    } catch (x) { messaggio("fv-messaggio-meteo", `File non letto: ${x.message}.`, true); }
    mostraMeteo(); mostraLuogo(); calcola();
  });

  // ================================================================== 2. valori
  const livello = () => document.querySelector('input[name="fv-livello"]:checked').value;
  function nota(c) {
    const n = h("span", "fv-nota", c.nota || "");
    if (c.fonte && !/^scelta o dato/.test(c.fonte)) { n.append(" Fonte: "); if (c.url) { const a = h("a", null, c.fonte); a.href = c.url; a.target = "_blank"; a.rel = "noopener"; n.appendChild(a); } else n.append(c.fonte); if (c.data_fonte) n.append(`, ${c.data_fonte}`); n.append("."); }
    if (c.stato === "da verificare") n.append(" ", h("span", "fv-segno verificare", "da verificare"));
    return n;
  }
  const limiti = (c) => [c.min, c.max].every((x) => x === null || x === undefined) ? "" : `da ${testoNumero(c.min)} a ${testoNumero(c.max)}`;
  function rigaCampo(c) {
    const tr = h("tr"), th = h("th"), td = h("td", "fv-valore"), idc = `v-${c.id}`, err = h("span", "fv-errore"); th.scope = "row"; tr.id = `riga-${c.id}`; tr.dataset.livello = c.livello; err.id = `${idc}-errore`; err.hidden = true;
    const matrice = c.righe * c.colonne > 1, l = h(matrice || c.tipo === "oraria" || DA_PAGINA.has(c.id) ? "span" : "label", matrice ? "fv-nome" : null, c.nome); if (l.tagName === "LABEL") l.htmlFor = idc; else l.className = "fv-nome";
    const rip = h("button", "fv-ripristina", "predefinito"); rip.type = "button"; rip.setAttribute("aria-label", `${c.nome}: rimetti il valore predefinito`); rip.addEventListener("click", () => { if (c.tipo === "oraria") togliCurva(c.id); imposta(c.id, null); });
    th.append(l, " ", rip, nota(c)); tr.append(th);
    const errore = (t) => { err.textContent = t || ""; err.hidden = !t; };
    let mostra;
    if (DA_PAGINA.has(c.id)) {
      const s = h("span", "fv-riga-fissa"), b = h("button", "fv-ripristina", "cambia"); b.type = "button"; b.setAttribute("aria-label", `${c.nome}: cambia nella scheda Luogo e meteo`); b.addEventListener("click", () => { schede.scegli("luogo", { fuoco: true }); });
      td.append(s, " ", b);
      mostra = () => { s.textContent = c.id === "comune" ? (st.comune ? st.comune.nome : "da scegliere") : c.id === "fonte_meteo" ? (st.meteo ? nomeScelta(st.meteo.fonte) : "–") : c.id === "riferimento_orario_meteo" ? (st.meteo ? nomeScelta(st.meteo.riferimento) : "–") : st.meteo ? "dal meteo scelto" : "–"; rip.hidden = true; };
    } else if (c.tipo === "oraria") {
      td.colSpan = 3; mostra = campoCurva(c, td); rip.hidden = true;
      const t2 = h("tr", "fv-larga"); th.colSpan = 4; tr.appendChild(th); t2.appendChild(td); td.colSpan = 4; tr.dataset.doppia = "1"; tr.seconda = t2; td.className = "";
    } else if (matrice) {
      const t2 = h("tr", "fv-larga"); td.className = ""; td.colSpan = 4; th.colSpan = 4; t2.appendChild(td); tr.seconda = t2;
      mostra = c.id === "mesi_chiusi" ? mesiChiusi(c, td) : griglia(c, td, errore); td.appendChild(err);
    } else {
      let e;
      if (c.tipo === "scelta" || c.tipo === "si_no") {
        e = h("select"); const b = base(c), voci = c.tipo === "si_no" ? ["si", "no"] : c.scelte;
        if (c.predefinito === null) e.append(new Option("automatico", "")); for (const v of voci) e.append(new Option(c.tipo === "si_no" ? (v === "si" ? "sì" : "no") : nomeScelta(v), v));
        e.addEventListener("change", () => imposta(c.id, e.value || null));
        mostra = () => { const v = valore(c.id); e.value = v === null ? "" : v; };
      } else if (c.tipo === "data") {
        e = h("input"); e.type = "date"; if (c.min) e.min = c.min; if (c.max) e.max = c.max;
        e.addEventListener("change", () => { const v = e.value, t = !v ? null : (c.min && v < c.min) || (c.max && v > c.max) ? `da ${testoLeggibile(c, c.min)} a ${testoLeggibile(c, c.max)}` : null; e.setAttribute("aria-invalid", String(!!t)); errore(t); if (t) { st.errori.set(c.id, t); segni(); } else imposta(c.id, v || null); });
        mostra = () => { e.value = valore(c.id) || ""; e.setAttribute("aria-invalid", "false"); errore(null); };
      } else {
        e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.autocomplete = "off"; e.placeholder = c.predefinito === null ? (/^Obbligator/.test(c.nota) ? "da scrivere" : "automatico") : ""; if (limiti(c)) e.title = limiti(c);
        const leggi = () => {
          if (!e.value.trim()) { e.setAttribute("aria-invalid", "false"); errore(null); return null; }
          const x = numero(e.value, c.max), t = controlla(c, x); e.setAttribute("aria-invalid", String(!!t)); errore(t);
          if (t) { st.errori.set(c.id, t); segni(); return undefined; }
          return x;
        };
        e.addEventListener("input", () => { const x = leggi(); if (x !== undefined) imposta(c.id, x, { ridisegna: false }); if (["lat", "lon", "quota"].includes(c.id)) mostraLuogo(); });
        e.addEventListener("blur", () => { if (e.getAttribute("aria-invalid") !== "true") mostra(true); });
        mostra = (forza) => { if (document.activeElement === e && forza !== true) return; e.value = testoNumero(["lat", "lon", "quota"].includes(c.id) ? valoreLuogo(c.id) : valore(c.id)); if (!st.errori.has(c.id)) { e.setAttribute("aria-invalid", "false"); errore(null); } };
      }
      e.id = idc; e.setAttribute("aria-describedby", err.id); td.append(e, err);
    }
    if (!tr.seconda) { tr.append(td, h("td", "fv-unita", c.unita || "")); const x = h("td", "fv-cella", c.cella); x.title = "cella del foglio «Dati»"; tr.append(x); } else { l.append(c.unita ? ` (${c.unita})` : ""); th.querySelector(".fv-nota").append(` Cella ${c.cella}.`); }
    righe.set(c.id, { mostra: (f) => { mostra(f); const k = cambiato(c.id) || !!st.curve[c.id]; tr.classList.toggle("cambiato", k); if (!DA_PAGINA.has(c.id) && c.tipo !== "oraria") rip.hidden = !k && !st.errori.has(c.id); }, tr, campo: c });
    return tr;
  }
  function mesiChiusi(c, td) {
    const box = h("div", "fv-mesi"); box.setAttribute("role", "group"); box.setAttribute("aria-label", c.nome);
    const ck = MESI.map((m, i) => { const l = h("label"), x = h("input"); x.type = "checkbox"; l.append(x, m); l.title = MESI_LUNGHI[i]; box.appendChild(l); x.addEventListener("change", () => { const v = ck.map((y) => (y.checked ? 1 : null)); imposta(c.id, v.some((y) => y) ? [v] : null); }); return x; });
    td.appendChild(box);
    return () => { const v = valore(c.id); ck.forEach((x, i) => { x.checked = !!(v && v[0] && v[0][i]); }); };
  }
  // tabella di numeri: si può incollare un blocco di celle da Excel
  function griglia(c, td, errore) {
    const box = h("div", "fv-griglia"), t = h("table"), testi = c.id === "festivi" || c.id === "giornate_tipo" || (c.id === "tab_ferx" || c.id === "tab_cusf"), inp = [];
    const teste = c.id === "profili_orari" && (st.per.get("profilo_f") || {}).scelte ? st.per.get("profilo_f").scelte.map(nomeScelta) : c.etichette_colonne && c.etichette_colonne.length === c.colonne ? c.etichette_colonne : null;
    if (teste) { const r = t.createTHead().insertRow(); r.appendChild(h("td")); teste.forEach((x) => { const y = h("th", null, x); y.scope = "col"; r.appendChild(y); }); }
    const corpo = t.createTBody();
    for (let i = 0; i < c.righe; i++) {
      const r = corpo.insertRow(), y = h("th", null, (c.etichette_righe || [])[i] || ""); y.scope = "row"; r.appendChild(y); inp.push([]);
      for (let j = 0; j < c.colonne; j++) { const e = h("input"); e.type = "text"; e.inputMode = testi ? "text" : "decimal"; e.autocomplete = "off"; e.setAttribute("aria-label", `${c.nome}${(c.etichette_righe || [])[i] ? `, ${c.etichette_righe[i]}` : ""}, ${teste ? teste[j] : j + 1}`); e.dataset.i = i; e.dataset.j = j; r.insertCell().appendChild(e); inp[i].push(e); }
    }
    box.appendChild(t);
    const leggi = () => {
      let t1 = null; const m = inp.map((r) => r.map((e) => { const s = e.value.trim(); if (!s) { e.setAttribute("aria-invalid", "false"); return null; } const x = numero(s, c.max); if (testi && !fin(x)) return s; const k = controlla(c, x); e.setAttribute("aria-invalid", String(!!k)); if (k) { t1 = k; return null; } return x; }));
      errore(t1); if (t1) { st.errori.set(c.id, t1); segni(); return; }
      imposta(c.id, m.flat().every((x) => x === null) ? null : m, { ridisegna: false }); righe.get(c.id).tr.classList.toggle("cambiato", cambiato(c.id));
    };
    box.addEventListener("change", leggi);
    box.addEventListener("paste", (ev) => {
      const testo = (ev.clipboardData || window.clipboardData).getData("text"), e = ev.target; if (!/[\t\n]/.test(testo.trim()) || e.tagName !== "INPUT") return;
      ev.preventDefault(); let b = testo.replace(/\r/g, "").replace(/\n$/, "").split("\n").map((x) => x.split("\t")); const i0 = +e.dataset.i, j0 = +e.dataset.j;
      if (c.righe === 1 && b.length > 1 && b.every((x) => x.length === 1)) b = [b.map((x) => x[0])];       // 12 mesi incollati in verticale
      b.forEach((r, i) => r.forEach((x, j) => { if (inp[i0 + i] && inp[i0 + i][j0 + j]) inp[i0 + i][j0 + j].value = x.trim(); })); leggi();
    });
    if (c.righe * c.colonne > 40) { const d = h("details"); d.append(h("summary", null, "Mostra la tabella"), box); td.appendChild(d); } else td.appendChild(box);
    return () => { const v = valore(c.id); inp.forEach((r, i) => r.forEach((e, j) => { if (document.activeElement !== e) { e.value = testoNumero(v && v[i] ? v[i][j] : null); e.setAttribute("aria-invalid", "false"); } })); errore(null); };
  }

  // ---- curve di carico
  function togliCurva(id) { st.curve[id] = null; st.file[id] = null; dopoCurva(id); }
  // con una curva caricata si usa la curva: una scelta diversa fatta prima torna ad «automatico»
  function dopoCurva(id) { if (id === "curva_consumi" && st.curve[id]) delete st.valori.modo_consumi; for (const k of [id, "modo_consumi", "anno"]) if (righe.has(k)) righe.get(k).mostra(); proponiAnno(); segni(); programma(); }
  function campoCurva(c, td) {
    const box = h("div", "fv-curva"), r = h("div", "riga-campi"), l = h("label", "bottone secondario carica-file", "Carica la curva"), f = h("input"), esito = h("div"), msg = h("div", "messaggio"); msg.setAttribute("role", "status");
    f.type = "file"; f.hidden = true; f.accept = ".csv,.txt,.xlsx,.ods"; f.id = `file-${c.id}`; l.appendChild(f);
    const fuso = h("select"); fuso.append(new Option("ora civile italiana", "civile"), new Option("ora solare tutto l'anno", "solare"), new Option("UTC", "utc")); fuso.id = `fuso-${c.id}`; const lf = h("label", null, "Orari del file "); lf.appendChild(fuso);
    r.append(l, lf);
    if (c.id === "curva_consumi") { const b = h("button", "bottone secondario", "Prova con una curva inventata"); b.type = "button"; b.id = "curva-esempio"; b.addEventListener("click", () => leggi(new File([C.esempio(ULTIMO_ANNO_REALE)], "esempio sintetico.csv", { type: "text/csv" }))); r.appendChild(b); }
    box.append(r, h("p", "aiuto", "CSV, Excel (.xlsx) o ODS con i kWh di ogni ora o quarto d'ora di almeno un anno: il file del portale e-distribuzione, quelli della skill load-curve, o una tabella con data, ora e kWh. Il file si legge nel tuo browser e non viene inviato."), msg, esito);
    td.appendChild(box);
    async function leggi(file, opz = {}) {
      msg.textContent = "Leggo la curva…"; msg.classList.remove("errore");
      try {
        const x = await C.leggi(file, { fflate: await libreria(file), fuso: fuso.value, ...opz }); st.curve[c.id] = x; st.file[c.id] = file; msg.textContent = "";
      } catch (e) { msg.textContent = `Curva non letta: ${e.message}.`; msg.classList.add("errore"); st.curve[c.id] = null; }
      dopoCurva(c.id); if (COL) COL.aggiorna();
    }
    f.addEventListener("change", () => { const x = f.files[0]; f.value = ""; if (x) leggi(x); });
    fuso.addEventListener("change", () => { if (st.file[c.id]) leggi(st.file[c.id]); });
    return () => {
      const x = st.curve[c.id]; esito.replaceChildren(); if (!x) return;
      const barra = h("div", "fv-curva-barra"), q = (n, col) => { const i = h("i"); i.style.width = `${100 * n / C.ORE}%`; i.style.background = col; barra.appendChild(i); };
      const R = st.ris && c.id === "curva_consumi" && st.ris.ore ? conta(st.ris.ore.origine_consumo) : null;
      q(x.misurate, "var(--serie-2)"); if (R) q(R.ricostruite, "var(--serie-1)");
      barra.setAttribute("role", "img"); barra.setAttribute("aria-label", `${fmt(x.misurate)} ore misurate su ${fmt(C.ORE)}`);
      const righeDati = [["File", st.file[c.id] ? st.file[c.id].name : "–"], ["Anno", String(x.anno) + (x.composta ? " (più anni uniti)" : "")], ["Totale misurato", `${fmt(x.kwh)} kWh`], ["Ore misurate", `${fmt(x.misurate)} (${fmt(100 * x.copertura, 1)} %)`],
        ["Ore mancanti", fmt(x.mancanti)], ...(R ? [["Ore ricostruite", fmt(R.ricostruite)]] : []), ["Passo del file", `${x.passoMinuti} minuti`]];
      const t = h("table", "mensili"); for (const [a, b] of righeDati) { const k = t.insertRow(), y = h("th", null, a); y.scope = "row"; k.append(y, h("td", null, b)); }
      const s = h("div", "tabella-scorre"); s.appendChild(t); const az = h("div", "riga-campi");
      const scelta = (testo, voci, ora, fai) => { const lb = h("label", null, `${testo} `), e = h("select"); voci.forEach(([v, n]) => e.append(new Option(n, v))); e.value = ora; e.addEventListener("change", () => fai(e.value)); lb.appendChild(e); az.appendChild(lb); };
      if (x.colonne.length > 1) scelta("Utenza", x.colonne.map((k) => [k, k || "senza nome"]), x.colonna, (v) => leggi(st.file[c.id], { colonna: v }));
      if (x.anni.length > 1) scelta("Anno", x.anni.map((a) => [a.anno, `${a.anno} (${fmt(100 * a.copertura)} %)`]), x.anno, (v) => leggi(st.file[c.id], { colonna: x.colonna, anno: +v }));
      const via = h("button", "bottone secondario piccolo", "Togli la curva"); via.type = "button"; via.addEventListener("click", () => togliCurva(c.id)); az.appendChild(via);
      const av = h("ul", "aiuto"); x.avvisi.forEach((a) => av.appendChild(h("li", null, a))); esito.append(barra, s, av, az);
      if (c.id === "curva_consumi" && fonte() === "anno_tipo" && x.anno >= PRIMO_ANNO_REALE && x.anno <= ULTIMO_ANNO_REALE) { const p = h("div", "messaggio attenzione"); p.appendChild(proposta(x.anno)); esito.appendChild(p); }
    };
  }
  const ORIGINI = ["misurato", "dalle bollette", "media", "profilo"];                // ore.origine_consumo del motore
  function conta(o) { let ricostruite = 0; for (const x of o || []) if (x > 0) ricostruite++; return { ricostruite }; }

  // ---- gruppi
  function costruisciValori() {
    const box = $("fv-gruppi"), gruppi = new Map();
    for (const c of st.campi) { if (/^curva_quarto_/.test(c.id)) continue; const m = gruppi.get(c.gruppo) || gruppi.set(c.gruppo, new Map()).get(c.gruppo); (m.get(c.sottogruppo) || m.set(c.sottogruppo, []).get(c.sottogruppo)).push(c); }
    // la curva di carico si carica dove servono i consumi, non in fondo alla tabella
    const orarie = st.campi.filter((c) => c.tipo === "oraria" && !DA_PAGINA.has(c.id));
    for (const [nome, sotto] of gruppi) {
      const d = h("details", "fv-gruppo"), s = h("summary"), titolo = h("span", null, nome.replace(/^(\d+) /, "$1. ")); d.dataset.gruppo = nome;
      const segC = h("span", "fv-segno cambiati"), segE = h("span", "fv-segno errori"), segV = h("span", "fv-segno verificare"); s.append(titolo, segC, segE, segV); d.appendChild(s);
      const az = h("div", "fv-gruppo-azioni"), b = h("button", "bottone secondario piccolo", "Predefiniti del gruppo"); b.type = "button"; b.addEventListener("click", () => { for (const { campo: c, tr } of righe.values()) { if (!d.contains(tr)) continue; st.errori.delete(c.id); delete st.valori[c.id]; if (c.tipo === "oraria" && !DA_PAGINA.has(c.id)) st.curve[c.id] = null; } tuttiMostra(); mostraLuogo(); segni(); programma(); if (COL) COL.aggiorna(); }); az.appendChild(b); d.appendChild(az);
      const t = h("table", "fv-valori"), hr = t.createTHead().insertRow(); ["Voce, nota e fonte", "Valore", "Unità", "Cella"].forEach((x) => { const y = h("th", null, x); y.scope = "col"; hr.appendChild(y); });
      for (const [sn, voci] of sotto) {
        const tb = t.createTBody(), rs = tb.insertRow(), y = h("th", null, sn); rs.className = "fv-sotto"; y.colSpan = 4; y.scope = "rowgroup"; rs.appendChild(y);
        for (const c of [...voci, ...(sn === "Curva di carico" && /^3/.test(nome) ? orarie.filter((o) => o.id === "curva_consumi" && !voci.includes(o)) : [])]) { if (righe.has(c.id)) { rimando(tb, c); continue; } const r = rigaCampo(c); tb.appendChild(r); if (r.seconda) tb.appendChild(r.seconda); }
      }
      d.appendChild(t); box.appendChild(d);
      d.segni = () => {
        const voci = [...righe.values()].filter((r) => d.contains(r.tr)).map((r) => r.campo), n = voci.filter((c) => cambiato(c.id) || st.curve[c.id]).length, e = voci.filter((c) => st.errori.has(c.id)).length, v = voci.filter((c) => c.stato === "da verificare" && !cambiato(c.id)).length;
        segC.textContent = n === 1 ? "1 cambiato" : `${n} cambiati`; segC.hidden = !n; segE.textContent = e === 1 ? "1 errore" : `${e} errori`; segE.hidden = !e; segV.textContent = `${v} da verificare`; segV.hidden = !v || livello() === "base"; b.disabled = !n && !e;
      };
    }
    tuttiMostra(); filtra();
    // le voci essenziali sono poche: i loro gruppi partono aperti
    box.querySelectorAll(".fv-gruppo:not([hidden])").forEach((d) => { d.open = true; }); $("fv-apri-tutti").textContent = "Chiudi tutti i gruppi";
  }
  function rimando(tb, c) { const r = tb.insertRow(), td = h("td"); td.colSpan = 4; const b = h("button", "fv-ripristina", `${c.nome}: si carica nel gruppo Consumi`); b.type = "button"; b.addEventListener("click", () => vaiAlCampo(c.id)); td.appendChild(b); r.appendChild(td); r.dataset.livello = c.livello; }
  const tuttiMostra = () => righe.forEach((r) => r.mostra(true));
  // con «Essenziali» restano le voci di base e quelle che hai cambiato
  function filtra() {
    const tutti = livello() === "avanzato";
    for (const { tr, campo: c } of righe.values()) { const si = tutti || c.livello === "base" || c.id === "curva_consumi" || cambiato(c.id) || st.errori.has(c.id) || !!st.curve[c.id]; tr.hidden = !si; if (tr.seconda) tr.seconda.hidden = !si; }
    document.querySelectorAll("#fv-gruppi tr[data-livello]").forEach((r) => { if (!r.id) r.hidden = !tutti; });
    document.querySelectorAll("#fv-gruppi .fv-valori > tbody").forEach((tb) => { tb.hidden = ![...tb.rows].some((r) => !r.classList.contains("fv-sotto") && !r.hidden); });
    document.querySelectorAll("#fv-gruppi .fv-gruppo").forEach((d) => { d.hidden = ![...d.querySelectorAll(".fv-valori > tbody")].some((t) => !t.hidden); });
    segni();
  }
  function segni() {
    document.querySelectorAll("#fv-gruppi .fv-gruppo").forEach((d) => d.segni && d.segni());
    const n = st.campi.filter((c) => cambiato(c.id) || st.curve[c.id]).length, e = st.errori.size;
    $("fv-conta").textContent = `${n === 0 ? "nessun valore cambiato" : n === 1 ? "1 valore cambiato" : `${n} valori cambiati`}${e ? `, ${e} ${e === 1 ? "errore" : "errori"}` : ""}`;
    messaggio("fv-messaggio-valori", e ? `I valori segnati in rosso non sono usati: ${[...st.errori].map(([id, t]) => `${st.per.get(id).nome} (${t})`).join("; ")}.` : "", !!e);
  }
  function vaiAlCampo(id) {
    const r = righe.get(id); if (!r) return;
    if (id === "comune" || DA_PAGINA.has(id)) { schede.scegli("luogo"); $("fv-comune").focus(); return; }
    schede.scegli("valori");
    if (r.tr.hidden) { document.querySelector('input[name="fv-livello"][value="avanzato"]').checked = true; filtra(); }
    const d = r.tr.closest("details"); d.open = true;
    const e = (r.tr.seconda || r.tr).querySelector("input, select") || r.tr.querySelector("button");
    r.tr.scrollIntoView({ block: "center" }); if (e) e.focus({ preventScroll: true });
  }
  document.querySelectorAll('input[name="fv-livello"]').forEach((r) => r.addEventListener("change", filtra));
  $("fv-apri-tutti").addEventListener("click", (e) => { const d = [...document.querySelectorAll("#fv-gruppi .fv-gruppo:not([hidden])")], apri = d.some((x) => !x.open); d.forEach((x) => { x.open = apri; }); e.target.textContent = apri ? "Chiudi tutti i gruppi" : "Apri tutti i gruppi"; });
  $("fv-azzera").addEventListener("click", () => { st.valori = {}; st.errori.clear(); st.curve = { curva_consumi: null, curva_membri: null }; tuttiMostra(); mostraLuogo(); filtra(); proponiAnno(); programma(); if (COL) COL.aggiorna(); });

  // ================================================================== risultati: cifre, grafici, tabelle
  const kwh = (v) => (Math.abs(v) >= 1e4 ? [fmt(v / 1000, Math.abs(v) < 1e5 ? 1 : 0), "MWh"] : [fmt(v), "kWh"]), unisci = ([a, b]) => `${a} ${b}`, energia = (v) => (fin(v) ? unisci(kwh(v)) : "–"), euro = (v) => (fin(v) ? `${fmt(v)} €` : "–");
  const potenza = () => ["", "_2", "_3"].reduce((s, k) => s + (+valore(`potenza_kwp${k}`) || 0), 0) * 1;
  function mancano() {
    const out = [];
    if (!st.meteo) out.push([st.istat || valoreLuogo("lat") !== null ? "il meteo" : "il comune", "comune"]);
    else if (valoreLuogo("lat") === null || valoreLuogo("lon") === null) out.push(["le coordinate (scegli il comune o scrivile)", "comune"]);
    const modo = modoUsato();
    if (modo === "curva" ? !st.curve.curva_consumi : modo === "mensili_fasce" ? !["consumi_f1", "consumi_f2", "consumi_f3"].some((k) => pieno(valore(k))) : valore("consumo_annuo") === null) out.push([modo === "curva" ? "la curva di carico" : modo === "mensili_fasce" ? "i consumi mensili delle bollette" : "il consumo annuo (o le bollette o la curva di carico)", modo === "curva" ? "curva_consumi" : modo === "mensili_fasce" ? "consumi_f1" : "consumo_annuo"]);
    if (valore("prezzo_f1") === null) out.push(["il prezzo dell'energia che compri", "prezzo_f1"]);
    // altri dati che servono allo scenario scelto (prezzo del trader, PUN…): li dice il motore
    for (const a of (st.ris && st.ris.avvisi) || []) if (a.codice === "dato_mancante" && st.per.has(a.campo) && !out.some(([, id]) => id === a.campo)) out.push([st.per.get(a.campo).nome.toLowerCase(), a.campo]);
    return out;
  }
  function richiesta(box, lista) {
    box.replaceChildren(); box.hidden = !lista.length && !st.erroreCalcolo; if (box.hidden) return;
    const d = h("div"); if (st.erroreCalcolo) d.append(h("p", null, st.erroreCalcolo));
    if (lista.length) { d.append(h("b", null, "Per il risultato completo manca ancora qualcosa. "), "Non lo inventiamo: scrivi tu ", h("br"));
      lista.forEach(([t, id]) => { const b = h("button", "bottone secondario piccolo", t); b.type = "button"; b.addEventListener("click", () => vaiAlCampo(id)); d.append(b, " "); }); }
    box.appendChild(d);
  }
  function cifra(v, u, t, s) { const c = h("div", "cifra"), b = h("b", null, v); if (u) b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (s) c.append(h("small", null, s)); return c; }
  const haConsumi = () => !mancano().some(([, id]) => /consum/.test(id));
  function cifre(tutte) {
    const r = st.ris; if (!r) return [];
    const a = r.anno, e = r.economia, out = [cifra(...kwh(a.produzione), "energia prodotta in un anno", `${fmt(a.resa)} kWh per kWp`)];
    if (haConsumi()) out.push(cifra(fmt(a.autoconsumo_pct), "%", "della produzione usata da te", energia(a.autoconsumo)), cifra(fmt(a.autosufficienza_pct), "%", "dei consumi coperti dal sole", `su ${energia(a.consumo)}`));
    if (tutte) { if (haConsumi()) out.push(cifra(...kwh(a.immissione), "energia venduta alla rete"), cifra(...kwh(a.prelievo), "energia ancora comprata", `picco del quarto d'ora ${fmt(a.picco_prelievo)} kW`)); }
    if (e) {
      const vita = valore("vita");
      if (tutte) out.push(cifra(fmt(e.investimento), "€", "investimento"), cifra(fmt(e.risparmio_1 + e.ricavi_1 - e.costi_1), "€", "beneficio netto del primo anno", `risparmio ${euro(e.risparmio_1)}`));
      out.push(cifra(fin(e.pbt) ? fmt(e.pbt, 1) : "mai", fin(e.pbt) ? "anni" : "", fin(e.pbt) ? "per ripagarsi" : `entro ${vita} anni non si ripaga`), cifra(fmt(e.van), "€", `guadagno in ${vita} anni (VAN)`, `al ${testoNumero(valore("tasso_sconto"))} % reale`));
      if (tutte) out.push(cifra(fmt(a.potenza_ac, 1), "kW", a.inverter_ottimizzato ? "inverter scelto dal calcolo" : "potenza dell'inverter", `moduli/inverter ${fmt(a.dc_ac, 2)}`));
      if (tutte) out.push(cifra(fin(e.tir) ? fmt(e.tir, 1) : "–", fin(e.tir) ? "%" : "", "rendimento annuo (TIR o IRR)"), cifra(fmt(e.lcoe, 3), "€/kWh", "costo dell'energia prodotta (LCOE)"));
    }
    if (tutte && r.ambiente) out.push(cifra(fmt(r.ambiente.co2_evitata, 1), "t", "di CO₂ evitate in un anno"));
    if (tutte && fin(a.condivisa)) out.push(cifra(...kwh(a.condivisa), "energia condivisa con la comunità", st.curve.curva_membri ? "ora per ora" : `stima: ${fmt(valore("quota_condivisa"))} % dell'immessa`));
    if (tutte && fin(a.ore_oltre_impegnata)) out.push(cifra(fmt(a.ore_oltre_impegnata), "ore", "oltre la potenza impegnata"));
    return out;
  }
  const serie = (nome, k, colore) => ({ nome, colore, valori: st.ris.mesi.map((m) => m[k]) });
  const S = { prod: "var(--serie-3)", cons: "var(--serie-2)", auto: "var(--serie-1)", batt: "var(--serie-4)", imm: "var(--serie-5)", prel: "var(--serie-6)", tagl: "var(--bordo)" };
  function lato() {
    const n = $("lato-numeri"), luogo = st.comune ? st.comune.nome : null;
    $("lato-riassunto").textContent = `${luogo || "Luogo da scegliere"} · ${fmt(potenza(), 1).replace(/,0$/, "")} kWp${valore("capacita") ? ` · batteria ${fmt(valore("capacita"))} kWh` : ""}${st.meteo ? ` · meteo: ${nomeScelta(st.meteo.fonte)}${st.meteo.anno ? ` ${st.meteo.anno}` : ""}` : ""}`;
    if (!st.ris) { n.replaceChildren(h("p", "aiuto", st.caricando ? "Preparo il meteo…" : st.erroreCalcolo || "Scegli il comune nella scheda «Luogo e meteo» per vedere i risultati.")); $("lato-grafico").replaceChildren(); const i = $("lato-grafico").nextElementSibling; if (i) i.hidden = true; return; }
    n.replaceChildren(...cifre(false));
    const m = mancano(); if (m.length) { const p = h("div", "messaggio attenzione"); richiesta(p, m); n.after(p); if (lato.box) lato.box.remove(); lato.box = p; } else if (lato.box) { lato.box.remove(); lato.box = null; }
    const conC = haConsumi();
    G.mostra($("lato-grafico"), "Produzione e consumo di ogni mese", { tipo: "barre", etichette: MESI, titoli: MESI_LUNGHI, unita: "kWh", dec: 0, pile: conC ? [{ serie: [0] }, { serie: [1] }] : [{ serie: [0] }], serie: [serie("produzione", "produzione", S.prod), ...(conC ? [serie("consumo", "consumo", S.cons)] : [])] }, { nomeFile: "fv-mesi" });
    $("lato-grafico").nextElementSibling.hidden = false;
    if (righe.has("curva_consumi") && st.curve.curva_consumi) righe.get("curva_consumi").mostra();
  }
  // ogni grafico: { id, titolo, testo, D, sceltaGiorno|sceltaSettimana }
  function grafici() {
    const r = st.ris, out = [], conC = haConsumi(), conf = st.conf || {}, e = r.economia;
    if (!r) return out;
    const batteria = r.mesi.some((m) => m.da_batteria > 0), taglio = r.anno.tagliata > 0;
    const M = { tipo: "barre", etichette: MESI, titoli: MESI_LUNGHI, unita: "kWh", dec: 0 };
    if (conC) {
      const s = [serie("usata subito", "autoconsumo", S.auto), ...(batteria ? [serie("dalla batteria", "da_batteria", S.batt)] : []), serie("venduta alla rete", "immissione", S.imm), ...(taglio ? [serie("persa per i limiti di potenza", "tagliata", S.tagl)] : []), serie("comprata dalla rete", "prelievo", S.prel)];
      if (batteria) s[0].valori = r.mesi.map((m) => diretta(m));
      const n = s.length;
      out.push({ id: "flussi", titolo: "Dove va l'energia prodotta e da dove viene quella consumata", testo: "In ogni mese la prima colonna è la produzione, la seconda sono i consumi.", D: { ...M, serie: s, pile: [{ serie: [...Array(n - 1).keys()] }, { serie: [0, ...(batteria ? [1] : []), n - 1] }] } });
      const g = st.giornoTipo, T = r.giorno_tipo;
      out.push({ id: "giorno", titolo: `Giorno medio di ${MESI_LUNGHI[g]}`, scelta: "giorno", testo: "Media di tutti i giorni del mese, feriali e festivi insieme.", D: { tipo: "linee", unita: "kWh", dec: 1, x: [...Array(24).keys()], tacche: [0, 3, 6, 9, 12, 15, 18, 21].map((x) => [x, String(x)]), titoloX: (i) => `ore ${i}–${i + 1}`,
        serie: [{ nome: "produzione", colore: S.prod, valori: T.produzione[g], area: true }, { nome: "consumo", colore: S.cons, valori: T.consumo[g], tratto: "tratteggio" }, { nome: "usata da te", colore: S.auto, valori: T.autoconsumo[g] }] } });
      out.push({ id: "ore-mesi", titolo: "Quando usi l'energia del sole", testo: "Energia usata da te nell'ora media di ogni mese.", D: { tipo: "mappa", unita: "kWh", dec: 1, righe: MESI, colonne: [...Array(24).keys()].map(String), titoloColonna: (j) => `ore ${j}–${j + 1}`, valori: T.autoconsumo } });
      const s0 = st.settimana * 168, n0 = Math.min(168, 8760 - s0), pez = (k) => r.ore[k].slice(s0, s0 + n0);
      out.push({ id: "settimana", titolo: `Settimana dal ${testoGiorno(s0 / 24)}`, scelta: "settimana", testo: "Ora per ora.", D: { tipo: "linee", unita: "kWh", dec: 1, x: [...Array(n0).keys()], tacche: [...Array(Math.floor(n0 / 24)).keys()].map((d) => [d * 24 + 12, testoGiorno(s0 / 24 + d, true)]), titoloX: (i) => `${testoGiorno(Math.floor((s0 + i) / 24), true)}, ore ${i % 24}–${i % 24 + 1}`,
        serie: [{ nome: "produzione", colore: S.prod, valori: Array.from(pez("produzione")), area: true }, { nome: "consumo", colore: S.cons, valori: Array.from(pez("consumo")), tratto: "tratteggio" }, ...(batteria ? [{ nome: "carica della batteria", colore: S.batt, valori: Array.from(pez("soc")), tratto: "punti" }] : [])] } });
      const ord = (v) => Float64Array.from(v).sort().reverse(), P = ord(r.ore.prelievo), I = ord(r.ore.immissione), idx = [...Array(219).keys()].map((i) => i * 40).concat(8759), imp = valore("potenza_impegnata");
      out.push({ id: "durata", titolo: "Potenza scambiata con la rete, dall'ora più alta alla più bassa", testo: imp ? `Per ${fmt(P.findIndex((v) => v <= imp) < 0 ? 8760 : P.findIndex((v) => v <= imp))} ore il prelievo supera la potenza impegnata.` : "Scrivi la potenza impegnata per confrontarla con il prelievo.", D: { tipo: "linee", unita: "kW", dec: 1, x: idx, tacche: [0, 2000, 4000, 6000, 8000].map((v) => [v, `${fmt(v)} h`]), titoloX: (i) => `per ${fmt(idx[i] + (i < idx.length - 1 ? 1 : 1))} ore almeno`,
        serie: [{ nome: "prelievo", colore: S.prel, valori: idx.map((i) => P[i]) }, { nome: "immissione", colore: S.imm, valori: idx.map((i) => I[i]), tratto: "tratteggio" }], orizzontali: imp ? [{ v: imp, nome: "potenza impegnata" }] : [] } });
    }
    const conVan = (l) => l && l.length > 1;
    const gruppo = (id, lista, chiave, unita, titolo, testo, dec = 0) => {
      if (!conVan(lista)) return;
      const et = lista.map((x) => fmt(x[chiave], dec)), M2 = { tipo: "barre", etichette: et, titoli: et.map((x) => `${x} ${unita}`) };
      return { et, M2, titolo, testo, id, lista };
    };
    if (conC) {
      const t = gruppo("taglie", conf.taglie, "potenza", "kWp");
      if (t) {
        const min = r.obbligo && fin(r.obbligo.potenza_minima) ? r.obbligo.potenza_minima : null, vani = t.lista.map((x) => x.van), iv = vani.every(fin) ? vani.indexOf(Math.max(...vani)) : -1, il = min ? t.lista.findIndex((x) => x.potenza >= min - 1e-6) : -1;
        out.push({ id: "taglie", titolo: "Quanto usi e quanto copri con impianti di taglia diversa", testo: "In ogni coppia: quota della produzione usata da te e quota dei consumi coperta. In basso la potenza in kWp.", D: { ...t.M2, unita: "%", dec: 0, pile: [{ serie: [0] }, { serie: [1] }], serie: [{ nome: "produzione usata da te", colore: S.auto, valori: t.lista.map((x) => x.autoconsumo_pct) }, { nome: "consumi coperti", colore: S.cons, valori: t.lista.map((x) => x.autosufficienza_pct) }] } });
        if (vani.some(fin)) out.push({ id: "taglie-van", titolo: "Guadagno (VAN) con impianti di taglia diversa", testo: min ? `Potenza minima di legge: ${fmt(min, 1)} kW.` : "", D: { ...t.M2, unita: "€", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "VAN", colore: S.prod, valori: vani }], segnate: [...(iv >= 0 ? [{ i: iv, testo: "guadagno più alto tra queste taglie", legenda: "guadagno più alto" }] : []), ...(il >= 0 ? [{ i: il, testo: "prima taglia che rispetta l'obbligo", legenda: "prima taglia che rispetta l'obbligo" }] : [])] } });
      }
      const c = gruppo("capacita", conf.capacita, "capacita", "kWh");
      if (c) {
        out.push({ id: "capacita", titolo: "Energia presa dalla batteria, per capacità", testo: `In basso la capacità utile in kWh.${conf.batteria && conf.batteria.capacita_suggerita > 0 ? ` Una misura ragionevole è circa ${fmt(conf.batteria.capacita_suggerita)} kWh: l'energia che avanza in un giorno medio e che serve quando non c'è sole.` : ""}`, D: { ...c.M2, unita: "kWh/anno", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "energia dalla batteria", colore: S.batt, valori: c.lista.map((x) => x.da_batteria) }] } });
        if (c.lista.some((x) => fin(x.van))) out.push({ id: "capacita-van", titolo: "Guadagno (VAN), per capacità della batteria", testo: "In basso la capacità utile in kWh.", D: { ...c.M2, unita: "€", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "VAN", colore: S.prod, valori: c.lista.map((x) => x.van) }] } });
      }
    }
    const d = gruppo("dc-ac", conf.dc_ac, "dc_ac", "di rapporto DC/AC", "", "", 2);
    if (d) {
      out.push({ id: "dc-ac", titolo: "Energia persa per i limiti di potenza, per rapporto tra moduli e inverter", testo: "In basso i kWp dei moduli divisi per i kW dell'inverter.", D: { ...d.M2, unita: "kWh/anno", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "energia persa", colore: S.imm, valori: d.lista.map((x) => x.tagliata) }] } });
      if (d.lista.some((x) => fin(x.van))) out.push({ id: "dc-ac-van", titolo: "Guadagno (VAN), per rapporto tra moduli e inverter", testo: "Solo fotovoltaico, senza batteria. In basso i kWp dei moduli divisi per i kW dell'inverter.", D: { ...d.M2, unita: "€", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "VAN", colore: S.prod, valori: d.lista.map((x) => x.van) }],
        segnate: r.anno.inverter_ottimizzato ? d.lista.map((x, i) => [x, i]).filter(([x]) => Math.abs(x.potenza_ac - r.anno.potenza_ac) < 1e-6).map(([, i]) => ({ i, testo: "inverter scelto", legenda: "inverter scelto" })) : [] } });
    }
    if (e) {
      const x = e.cumulato.map((_, i) => i);
      out.push({ id: "cassa", titolo: "Denaro speso e recuperato, anno per anno", testo: "Somma di spese e benefici dall'inizio. Dove la linea passa lo zero l'impianto si è ripagato.", D: { tipo: "linee", unita: "€", dec: 0, x, tacche: x.filter((i) => i % 5 === 0).map((i) => [i, String(i)]), titoloX: (i) => (i ? `anno ${i}` : "all'inizio"), serie: [{ nome: "somma dall'inizio", colore: S.prod, valori: e.cumulato }], righe: (i) => [[null, `flusso dell'anno: ${euro(e.flussi[i])}`]] } });
      if (conf.sensibilita && conf.sensibilita.length) out.push({ id: "sensibilita", titolo: "Che cosa cambia di più il guadagno (VAN)", testo: "Ogni riga cambia un solo valore, lasciando gli altri come li hai scelti.", D: { tipo: "tornado", unita: "€", dec: 0, base: e.van, voci: conf.sensibilita.map(voceSens).sort((a, b) => Math.abs(b.alto - b.basso) - Math.abs(a.alto - a.basso)) } });
    }
    if (conC) {
      const legge = r.mesi.map((m) => Math.min(m.produzione, m.consumo)), vera = r.mesi.map((m) => totaleUsata(m)), q = legge.reduce((a, b) => a + b, 0), v = vera.reduce((a, b) => a + b, 0);
      out.push({ id: "mensile-orario", titolo: "Conto mensile e conto a quarti d'ora dell'energia usata", testo: `Il conto mese per mese, come nelle verifiche di legge sugli edifici, confronta solo i totali: dà ${energia(q)}. Il conto a quarti d'ora dà ${energia(v)}${v > 0 ? `, il ${fmt(100 * (q / v - 1))} % in meno del primo` : ""}.`.replace(/il (\d+) % in meno del primo/, () => `cioè il ${fmt(100 * (1 - v / q))} % in meno`),
        D: { ...M, pile: [{ serie: [0] }, { serie: [1] }], serie: [{ nome: "conto mensile", colore: S.tagl, valori: legge }, { nome: "conto a quarti d'ora", colore: S.auto, valori: vera }] } });
      if (valore("scenario") === "cer" && r.mesi.some((m) => m.condivisa > 0)) out.push({ id: "condivisa", titolo: "Energia condivisa con la comunità", testo: st.curve.curva_membri ? "Calcolata ora per ora con la curva dei membri." : `Stimata: ${fmt(valore("quota_condivisa"))} % dell'energia immessa, perché manca la curva dei membri.`, D: { ...M, pile: [{ serie: [0, 1] }], serie: [serie("condivisa", "condivisa", S.batt), { nome: "immessa e non condivisa", colore: S.imm, valori: r.mesi.map((m) => m.immissione - m.condivisa) }] } });
    }
    return out;
  }
  // anno.autoconsumo e mesi.autoconsumo: totale (diretta + batteria) o sola diretta, secondo il bilancio del motore
  function totaleUsata(m) { return Math.abs(m.autoconsumo + m.prelievo - m.consumo) < Math.abs(m.autoconsumo + m.da_batteria + m.prelievo - m.consumo) + 1e-6 ? m.autoconsumo : m.autoconsumo + m.da_batteria; }
  function diretta(m) { return Math.max(0, totaleUsata(m) - m.da_batteria); }
  const voceSens = (x) => ({ nome: x.nome, basso: x.van_basso, alto: x.van_alto, testoBasso: x.testo_basso, testoAlto: x.testo_alto });
  const GIORNO = ["dom", "lun", "mar", "mer", "gio", "ven", "sab"];
  function testoGiorno(n, breve = false) {
    n = Math.floor(n); let m = 0, g = n; while (m < 11 && g >= GIORNI[m]) { g -= GIORNI[m]; m++; }
    const w = GIORNO[new Date(Date.UTC(valore("anno"), m, g + 1)).getUTCDay()];
    return breve ? `${w} ${g + 1}/${m + 1}` : `${g + 1} ${MESI_LUNGHI[m]}`;
  }
  // [nome, valore, unità, decimali, che cosa dice]
  function indicatori(e) {
    const vita = valore("vita"), debito = e.debito > 0;
    return [["Valore attuale netto (VAN)", e.van, "€", 0, `guadagno in ${vita} anni in euro di oggi, tolto l'investimento`], ["Rendimento annuo (TIR o IRR)", e.tir, "%", 1, "il tasso che porterebbe il VAN a zero: va confrontato con il costo del denaro"],
      ["TIR al netto dell'inflazione", e.tir_reale, "%", 1, "si confronta con il tasso di sconto, che è reale"], ["TIR modificato (MIRR)", e.tirm, "%", 1, "come il TIR, ma i guadagni si reinvestono al tasso di sconto: di solito è più realistico"],
      ...(debito ? [["TIR del progetto, prima del debito", e.tir_progetto, "%", 1, "rendimento dell'impianto, senza l'effetto del prestito"]] : []),
      ["Indice di profitto", e.indice_profitto, "€ per €", 2, "VAN diviso per l'investimento: serve a confrontare impianti di taglia diversa"], ["Rapporto benefici/costi", e.benefici_costi, "", 2, "valori di oggi, prima di imposte e debito: conviene sopra 1"],
      ["Rendita annua equivalente", e.rendita_annua, "€/anno", 0, "il VAN diviso in rate annue uguali, in euro di oggi"], ["Guadagno totale (ROI)", e.roi, "%", 0, `somma dei flussi di ${vita} anni divisa per l'investimento, senza sconto`],
      ["Tempo di ritorno", e.pbt, "anni", 1, "senza sconto"], ["Tempo di ritorno attualizzato", e.pbt_attualizzato, "anni", 1, "con il tasso di sconto"], ["Costo dell'energia prodotta (LCOE)", e.lcoe, "€/kWh", 3, "va confrontato con il prezzo dell'energia che compri"],
      ...(debito ? [["Copertura minima della rata (DSCR)", e.dscr_minimo, "", 2, "benefici dell'anno divisi per la rata: sotto 1 non bastano"], ["Copertura del debito su tutta la durata (LLCR)", e.llcr, "", 2, "benefici attesi negli anni del prestito, in valore di oggi, divisi per il debito"]] : [])];
  }
  function tabelle() {
    const r = st.ris, out = [], conC = haConsumi(), e = r.economia, tot = (k) => r.mesi.reduce((s, m) => s + (m[k] || 0), 0);
    const col = [["produzione", "Produzione"], ...(conC ? [["consumo", "Consumo"], ["usata", "Usata da te"], ["da_batteria", "di cui da batteria"]] : []), ["immissione", "Venduta"], ...(conC ? [["prelievo", "Comprata"]] : []), ["tagliata", "Persa"], ["irradiazione_piano", "Sole sui moduli (kWh/m²)", 1]];
    const mesi = r.mesi.map((m, i) => ({ ...m, mese: MESI_LUNGHI[i], usata: totaleUsata(m) }));
    out.push({ id: "mesi", titolo: "Bilancio di ogni mese (kWh)", colonne: [["mese", "Mese"], ...col.map(([k, t, d]) => [k, t, d || 0])], righe: mesi, piede: [["anno"], ...col.map(([k, , d]) => [fmt(k === "usata" ? mesi.reduce((s, m) => s + m.usata, 0) : tot(k), d || 0)])] });
    if (r.campi && r.campi.length > 1) out.push({ id: "campi", titolo: "I campi dell'impianto", colonne: [["campo", "Campo", 0], ["kwp", "Potenza (kWp)", 1], ["inclinazione", "Inclinazione (°)", 0], ["azimut", "Orientamento (°)", 0], ["produzione", "Produzione (kWh)", 0], ["resa", "Resa (kWh/kWp)", 0]], righe: r.campi });
    if (r.fasce && conC) out.push({ id: "fasce", titolo: "Bilancio per fascia oraria (kWh)", colonne: [["fascia", "Fascia"], ["consumo", "Consumo", 0], ["autoconsumo", "Usata da te", 0], ["immissione", "Venduta", 0], ["prelievo", "Comprata", 0]], righe: [0, 1, 2].map((i) => ({ fascia: `F${i + 1}`, ...Object.fromEntries(["consumo", "autoconsumo", "immissione", "prelievo"].map((k) => [k, r.fasce[k][i]])) })) });
    const mis = [["produzione_misurata", "produzione", "Produzione"], ["prelievo_misurato", "prelievo", "Energia comprata"], ["immissione_misurata", "immissione", "Energia venduta"]].filter(([id]) => pieno(valore(id)));
    if (mis.length) out.push({ id: "consuntivo", titolo: "Misurato e calcolato (kWh)", colonne: [["mese", "Mese"], ...mis.flatMap(([id, , t]) => [[`${id}_m`, `${t}, misurata`, 0], [`${id}_c`, `${t}, calcolata`, 0]])], righe: MESI_LUNGHI.map((mese, i) => ({ mese, ...Object.fromEntries(mis.flatMap(([id, k]) => [[`${id}_m`, valore(id)[0][i]], [`${id}_c`, r.mesi[i][k]]])) })) });
    if (e) {
      out.push({ id: "indicatori", titolo: "Indicatori economici", soloPagina: true, colonne: [["voce", "Indicatore"], ["valore", "Valore", 2], ["unita", "Unità"]], spiega: indicatori(e).map(([v, , , , s]) => [v, s]), righe: indicatori(e).map(([voce, v, unita, dec]) => ({ voce, valore: v, unita, decimali: dec })) });
      const k = Object.keys(NOMI_VOCI).filter((x) => e.voci.some((v) => fin(v[x]) && Math.abs(v[x]) > 1e-9));      // solo le voci che contano in questo caso
      const zero = { anno: 0, flusso: e.flussi[0], cumulato: e.cumulato[0] };
      out.push({ id: "cassa", titolo: "Conto economico anno per anno (€)", colonne: [["anno", "Anno", 0], ...k.map((x) => [x, NOMI_VOCI[x], 0]), ["flusso", "Flusso dell'anno", 0], ["cumulato", "Somma dall'inizio", 0]], righe: [zero, ...e.voci.map((v, i) => ({ ...v, cumulato: e.cumulato[i + 1] }))] });
      if (st.conf && st.conf.scenari && st.conf.scenari.length > 1) out.push({ id: "scenari", titolo: "Con altri tassi e altri prezzi", colonne: [["nome", "Caso"], ["tasso_sconto", "Tasso di sconto (%)", 1], ["crescita_prezzo", "Crescita del prezzo (%/anno)", 1], ["van", "VAN (€)", 0], ["tir", "TIR (%)", 1], ["pbt", "Rientro (anni)", 1]], righe: st.conf.scenari.map((x) => ({ ...x, nome: x.scenario ? `scenario ${x.scenario + 1}` : "le tue scelte" })) });
      if (r.terzo && r.terzo.ipotesi) out.push({ id: "terzo", titolo: "Se l'impianto lo paga un terzo", colonne: [["nome", "Ipotesi"], ["sconto", "Sconto (%)", 0], ["risparmio_cliente_1", "Risparmio tuo, primo anno (€)", 0], ["ricavo_1", "Ricavo del terzo, primo anno (€)", 0], ["van", "VAN del terzo (€)", 0], ["tir", "TIR del terzo (%)", 1], ["pbt", "Rientro del terzo (anni)", 1]], righe: r.terzo.ipotesi.filter((x) => !x.errore).map((x) => ({ ...x, nome: `ipotesi ${x.ipotesi}` })) });
      const bt = st.conf && st.conf.batteria; if (bt && fin(bt.van)) out.push({ id: "batteria", titolo: "La batteria da sola", colonne: [["voce", "Voce"], ["valore", "Valore", 1], ["unita", "Unità"]], righe: [["Investimento in più", bt.investimento, "€"], ["Guadagno in più (VAN)", bt.van, "€"], ["Rendimento annuo (TIR)", bt.tir, "%"], ["Tempo per ripagarsi", bt.pbt, "anni"], ["Durata prima della sostituzione", bt.durata, "anni"], ...(bt.stessa_spesa_moduli ? [["Guadagno in più spendendo lo stesso in moduli", bt.stessa_spesa_moduli.van, "€"]] : [])].filter((x) => fin(x[1])).map(([voce, valore1, unita]) => ({ voce, valore: valore1, unita })) });
    }
    const conf = st.conf || {};
    for (const [k, t, ch, tc, dec] of [["taglie", "Confronto fra taglie", "potenza", "Potenza (kWp)", 1], ["capacita", "Confronto fra batterie", "capacita", "Capacità (kWh)", 0], ["dc_ac", "Confronto fra inverter", "dc_ac", "Rapporto DC/AC", 2]]) if (conf[k] && conf[k].length && (conC || k === "dc_ac")) {
      const tutte = [["produzione", "Produzione (kWh)", 0], ["autoconsumo_pct", "Produzione usata (%)", 1], ["autosufficienza_pct", "Consumi coperti (%)", 1], ["da_batteria", "Dalla batteria (kWh)", 0], ["immissione", "Venduta (kWh)", 0], ["prelievo", "Comprata (kWh)", 0], ["tagliata", "Persa (kWh)", 0], ["investimento", "Investimento (€)", 0], ["van", "VAN (€)", 0], ["tir", "TIR (%)", 1], ["pbt", "Rientro (anni)", 1]];
      out.push({ id: `c-${k}`, titolo: t, colonne: [[ch, tc, dec], ...tutte.filter(([x]) => conf[k].some((y) => fin(y[x])))], righe: conf[k] });
    }
    if (e && conf.sensibilita && conf.sensibilita.length) out.push({ id: "sens", titolo: "Quanto cambia il VAN (€)", colonne: [["nome", "Valore cambiato"], ["testoBasso", "Più basso"], ["basso", "VAN", 0], ["testoAlto", "Più alto"], ["alto", "VAN", 0]], righe: conf.sensibilita.map(voceSens) });
    return out;
  }
  const NOMI_VOCI = { risparmio: "Risparmio in bolletta", vendita: "Vendita", incentivo: "Tariffa premio", valorizzazione: "Valorizzazione ARERA", detrazione: "Detrazione", altri_benefici: "Altri benefici", costi: "Costi annui", sostituzioni: "Sostituzioni", fine_vita: "Fine vita", imposte: "Imposte", rata: "Rata del debito" };
  function disegnaRisultati() {
    const box = $("fv-risultati"); richiesta($("fv-manca"), mancano());
    if (!st.ris) { box.replaceChildren(h("p", "aiuto", st.caricando ? "Preparo il meteo…" : "Scegli il comune e il meteo per vedere i risultati.")); return; }
    const lista = grafici(), tab = tabelle(), vecchi = new Map([...box.querySelectorAll("[data-blocco]")].map((x) => [x.dataset.blocco, x])), nodi = [];
    const blocco = (id, crea) => { let b = vecchi.get(id); if (!b) { b = h("section", "fv-blocco"); b.dataset.blocco = id; crea(b); } return b; };
    nodi.push(blocco("cifre", (b) => b.append(h("h2", null, "Risultati"), h("div", "cifre")))); nodi[0].querySelector(".cifre").replaceChildren(...cifre(true));
    if (r_obbligo()) nodi.push(r_obbligo());
    for (const g of lista) {
      const b = blocco(`g-${g.id}`, (x) => { x.append(h("h3")); if (g.scelta) x.append(sceltaGrafico(g.scelta)); x.append(h("div", "fv-tela"), h("p", "aiuto")); });
      b.querySelector("h3").textContent = g.titolo; nodi.push(b); g.b = b;
    }
    if (!st.conf) nodi.push(blocco("attesa", (b) => b.append(h("p", "aiuto", "Confronto taglie, batterie e inverter…"))));
    for (const t of tab) { const b = blocco(`t-${t.id}`, (x) => x.append(h("h3"), h("div", "fv-tab"))); b.querySelector("h3").textContent = t.titolo; b.querySelector(".fv-tab").replaceChildren(tabella(t.colonne, t.righe, t.titolo, t.piede)); if (t.spiega) { let d = b.querySelector(".fv-spiega"); if (!d) { d = h("details", "fv-spiega"); d.append(h("summary", null, "Che cosa dicono"), h("ul")); b.appendChild(d); } d.lastChild.replaceChildren(...t.spiega.map(([v, s]) => { const li = h("li"); li.append(h("b", null, v), `: ${s}.`); return li; })); } nodi.push(b); }
    // si toccano solo i blocchi che cambiano: chi sta muovendo un cursore non perde il fuoco
    const uguale = box.children.length === nodi.length && nodi.every((n, i) => box.children[i] === n); if (!uguale) box.replaceChildren(...nodi);
    for (const g of lista) { G.mostra(g.b.querySelector(".fv-tela"), g.titolo, g.D, { nomeFile: `fv-${g.id}` }); g.b.querySelector(":scope > p.aiuto").textContent = g.testo; }
  }
  function r_obbligo() {
    const o = st.ris && st.ris.obbligo; if (!o || !fin(o.potenza_minima)) return null;
    const b = h("section", "fv-blocco"); b.append(h("div", `messaggio ${o.rispettato ? "" : "attenzione"}`)); b.firstChild.textContent = `Obbligo di fonti rinnovabili: servono almeno ${fmt(o.potenza_minima, 1)} kW. ${o.rispettato ? "L'impianto li raggiunge." : "L'impianto non li raggiunge."}`;
    return b;
  }
  function sceltaGrafico(tipo) {
    const d = h("div", "fv-scelta-grafico"), l = h("label");
    if (tipo === "giorno") { const s = h("select"); s.id = "fv-mese"; MESI_LUNGHI.forEach((m, i) => s.append(new Option(m, i))); s.value = st.giornoTipo; s.addEventListener("change", () => { st.giornoTipo = +s.value; disegnaRisultati(); }); l.append("Mese ", s); } else {
      const s = h("input"); s.type = "range"; s.min = 0; s.max = 51; s.value = st.settimana; s.id = "fv-settimana"; s.addEventListener("input", () => { st.settimana = +s.value; s.setAttribute("aria-valuetext", `dal ${testoGiorno(st.settimana * 7)}`); disegnaRisultati(); }); l.append("Settimana ", s); }
    d.appendChild(l); return d;
  }

  // ================================================================== 4. sintesi e download
  function frase() {
    const r = st.ris; if (!r) return "Scegli il comune: la sintesi si scrive da sola.";
    const a = r.anno, e = r.economia, P = `${fmt(potenza(), 1).replace(/,0$/, "")} kWp`, dove = st.comune ? ` a ${st.comune.nome}` : "", b = valore("capacita");
    let t = `Un impianto da ${P}${dove}${b ? ` con una batteria da ${fmt(b)} kWh` : ""} produce circa ${energia(a.produzione)} l'anno.`;
    if (haConsumi()) t += ` Ne usi il ${fmt(a.autoconsumo_pct)} % e così copri il ${fmt(a.autosufficienza_pct)} % dei tuoi consumi; il resto, ${energia(a.immissione)}, va in rete.`;
    if (e) t += ` Costa circa ${euro(e.investimento)}. ${fin(e.pbt) ? `Si ripaga in ${fmt(e.pbt, 1)} anni` : `In ${valore("vita")} anni non si ripaga`} e in ${valore("vita")} anni ${e.van >= 0 ? "fa guadagnare" : "fa perdere"} ${euro(Math.abs(e.van))} rispetto a non farlo (valore attuale netto).`;
    else t += ` Per sapere quanto rende manca ${mancano().map(([x]) => x).join(" e ") || "qualche dato"}.`;
    return t;
  }
  const ordine = { errore: 0, avviso: 1, nota: 2 };
  const avvisi = () => { const x = [...((st.ris && st.ris.avvisi) || [])]; if (st.meteo && st.meteo.avvisi) st.meteo.avvisi.forEach((t) => x.push({ livello: "nota", testo: t })); const ts = st.conf && st.conf.tutto_sud; if (ts && fin(ts.differenza_pct) && ts.differenza_pct < -1) x.push({ livello: "nota", testo: `Rispetto alla stessa potenza tutta a sud l'impianto produce il ${fmt(-ts.differenza_pct)} % in meno${st.ris.campi && st.ris.campi.length > 1 ? ", ma con più orientamenti l'energia è distribuita meglio nella giornata" : ""}.` }); if (st.terra) x.push({ livello: "avviso", testo: "Impianto a terra: il fotovoltaico a terra non conta per l'obbligo di fonti rinnovabili degli edifici." }); return x.sort((a, b) => (ordine[a.livello] ?? 3) - (ordine[b.livello] ?? 3)); };
  // ipotesi: voci di base e voci cambiate, con il valore usato davvero
  const ipotesi = () => st.campi.filter((c) => c.tipo !== "oraria" && c.righe * c.colonne === 1 && (c.livello === "base" ? !(c.id === "consumo_annuo" && modoUsato() !== "annuo") && !(c.id === "quota_condivisa" && valore("scenario") !== "cer") : cambiato(c.id))).map((c) => ({ voce: c.nome, valore: c.id === "modo_consumi" ? testoModo() : testoLeggibile(c, c.id === "comune" ? (st.comune ? st.comune.nome : null) : c.id === "fonte_meteo" && st.meteo ? st.meteo.fonte : valore(c.id)), unita: c.unita || "", origine: cambiato(c.id) ? "scelto da te" : DA_PAGINA.has(c.id) ? "dal luogo" : "predefinito" }));
  const daVerificare = () => st.campi.filter((c) => c.stato === "da verificare" && !cambiato(c.id) && pieno(c.predefinito) && c.tipo !== "oraria");
  function fonti() {
    const m = new Map(); if (st.meteo) m.set("meteo", { testo: `Meteo: ${st.meteo.testo}`, url: st.meteo.fonte === "file" ? null : "https://open-meteo.com/" });
    for (const c of st.campi) if (c.url && c.fonte && !cambiato(c.id) && !m.has(c.fonte)) m.set(c.fonte, { testo: `${c.fonte}${c.data_fonte ? ` (${c.data_fonte})` : ""}`, url: c.url });
    return [...m.values()];
  }
  function sintesi() {
    $("fv-frase").textContent = frase().replace(/(\d) (%|€|kWh|MWh|kWp|anni)/g, "$1\u00a0$2"); $("fv-cifre").replaceChildren(...cifre(true));
    const a = avvisi(), ul = h("ul", "fv-avvisi");
    a.forEach((x) => { const li = h("li", `liv-${x.livello}`, x.testo); if (x.campo && righe.has(x.campo)) { const b = h("button", "fv-ripristina", "vai al valore"); b.type = "button"; b.addEventListener("click", () => vaiAlCampo(x.campo)); li.append(" ", b); } ul.appendChild(li); });
    $("fv-avvisi").replaceChildren(a.length ? ul : h("p", "aiuto", st.ris ? "Nessun avviso." : "Gli avvisi arrivano con il calcolo."));
    const i = tabella([["voce", "Voce"], ["valore", "Valore"], ["unita", "Unità"], ["origine", "Da dove viene"]], ipotesi(), "Ipotesi principali"), d = daVerificare(), v = tabella([["voce", "Voce"], ["valore", "Valore usato"], ["unita", "Unità"], ["nota", "Nota"]], d.map((c) => ({ voce: c.nome, valore: testoLeggibile(c, valore(c.id)), unita: c.unita || "", nota: c.nota })), "Valori da verificare");
    $("fv-ipotesi").className = $("fv-da-verificare").className = "fv-tabella-lista"; $("fv-ipotesi").replaceChildren(i);
    $("fv-da-verificare").replaceChildren(h("p", "aiuto", `${d.length} valori non hanno una fonte ufficiale o vanno controllati per il tuo caso: sostituiscili con quelli del preventivo o delle schede tecniche.`), v);
    $("fv-fonti").replaceChildren(...fonti().map((f) => { const li = h("li"); if (f.url) { const x = h("a", null, f.testo); x.href = f.url; x.rel = "noopener"; x.target = "_blank"; li.appendChild(x); } else li.textContent = f.testo; return li; }));
    $("fv-excel").disabled = !st.ris;
  }
  const nomeFile = () => `eugenio_fv_autoconsumo${st.comune ? `_${st.comune.nome.normalize("NFD").replace(/[^\w]+/g, "-").toLowerCase()}` : ""}_${new Date().toISOString().slice(0, 10)}`;
  $("fv-excel").addEventListener("click", async () => {
    const b = $("fv-excel"); if (!st.ris) return messaggio("fv-messaggio-excel", "Scegli prima il comune e il meteo.", true);
    b.disabled = true; b.setAttribute("aria-busy", "true"); messaggio("fv-messaggio-excel", "Preparo il foglio…");
    try {
      const r = await fetch(`strumenti/FV_autoconsumo.xlsx${V}`); if (!r.ok) throw new Error(`il modello non si scarica (${r.status}): riprova tra poco`);
      const ing = ingressi(), serieVere = Object.fromEntries(Object.entries(ing.serie).map(([k, v]) => [k, v ? Array.from(v) : null]));
      const { ore, giorno_tipo, ...leggero } = st.ris;                                  // nel controllo vanno solo i totali
      const byte = await window.EUGENIO_XLSX.scarica({ modello: await r.arrayBuffer(), campi: st.catalogo, ingressi: { valori: ing.valori, serie: serieVere }, risultati: JSON.parse(JSON.stringify(leggero)),
        testi: { c_fonte_meteo: st.meteo.testo, fonte_meteo: st.meteo.testo, c_compilato: compilato(), compilato: compilato() } });
      const nome = `${nomeFile()}.xlsx`; G.salva(new Blob([byte], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }), nome);
      messaggio("fv-messaggio-excel", `Download avviato: ${nome} (${fmt(byte.length / 1e6, 1)} MB).`);
    } catch (e) { console.error(e); messaggio("fv-messaggio-excel", `Foglio non preparato: ${e.message}.`, true); } finally { b.disabled = false; b.removeAttribute("aria-busy"); }
  });
  const compilato = () => `Compilato il ${new Date().toLocaleDateString("it-IT")} con eugenio.statocritico.it/fv-autoconsumo.html`;
  // documento con gli stessi blocchi dei report del server, ma scritto nel browser: contiene i consumi
  async function documento(conImmagini) {
    const e = st.ris.economia, a = st.ris.anno, voci = [["Potenza dell'impianto", potenza(), "kWp"], ["Produzione dell'anno", a.produzione, "kWh"], ["Resa", a.resa, "kWh/kWp"], ["Indice di prestazione (PR)", a.pr > 1.5 ? a.pr : a.pr * 100, "%"],
      ...(haConsumi() ? [["Consumo dell'anno", a.consumo, "kWh"], ["Produzione usata da te", a.autoconsumo_pct, "%"], ["Consumi coperti", a.autosufficienza_pct, "%"], ["Energia comprata", a.prelievo, "kWh"]] : []), ...(haConsumi() ? [["Energia venduta", a.immissione, "kWh"]] : []), ["Energia persa per i limiti di potenza", a.tagliata, "kWh"],
      ...(e ? [["Investimento", e.investimento, "€"], ["Potenza dell'inverter", a.potenza_ac, "kW"], ...indicatori(e).map(([n, v, u, d]) => [n, v, u, d])] : []), ["CO₂ evitata in un anno", st.ris.ambiente ? st.ris.ambiente.co2_evitata : null, "t"]].map(([nome, valore1, unita, decimali]) => ({ nome, valore: fin(valore1) ? valore1 : null, unita, ...(decimali === undefined ? {} : { decimali }) }));
    const sezioni = [{ titolo: "Sintesi", blocchi: [...(PROVA ? [{ tipo: "avvertenza", testo: "DATI SINTETICI DI PROVA (?prova=1): non reali." }] : []), { tipo: "paragrafo", testo: frase() }, { tipo: "avvertenza", testo: "Pagina sperimentale: stima da non usare al posto di un progetto o di un preventivo." }, { tipo: "chiave_valore", voci }] }];
    if (conImmagini) { const im = []; for (const g of grafici()) { const x = await G.immagine(g.D, g.titolo, "jpeg", { larghezza: 900, altezza: g.D.tipo === "tornado" ? 60 + 34 * g.D.voci.length : 330, scala: 1.5, fonte: false }); im.push({ tipo: "immagine", didascalia: g.titolo, jpeg: { byte: new Uint8Array(await x.arrayBuffer()), larghezza: x.larghezza, altezza: x.altezza } }); if (g.testo) im.push({ tipo: "paragrafo", testo: g.testo }); } sezioni.push({ titolo: "Grafici", blocchi: im }); }
    for (const t of tabelle().filter((x) => !x.soloPagina)) sezioni.push({ titolo: t.titolo, blocchi: [{ tipo: "tabella", intestazioni: t.colonne.map((c) => c[1]), decimali: t.colonne.map((c) => c[2]), righe: t.righe.map((r) => t.colonne.map(([k]) => (r[k] === undefined || (typeof r[k] === "number" && !fin(r[k])) ? null : r[k]))) }] });
    sezioni.push({ titolo: "Ipotesi principali", blocchi: [{ tipo: "tabella", intestazioni: ["Voce", "Valore", "Unità", "Da dove viene"], righe: ipotesi().map((x) => [x.voce, x.valore, x.unita, x.origine]) }] });
    const v = daVerificare(); if (v.length) sezioni.push({ titolo: "Valori da verificare", blocchi: [{ tipo: "tabella", intestazioni: ["Voce", "Valore usato", "Unità"], righe: v.map((c) => [c.nome, testoLeggibile(c, valore(c.id)), c.unita || ""]) }] });
    const av = avvisi(); if (av.length) sezioni.push({ titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: av.map((x) => x.testo) }] });
    return { titolo: "Calcolo FV in autoconsumo", sottotitolo: `${st.comune ? st.comune.nome : "Punto scelto"}, ${fmt(potenza(), 1).replace(/,0$/, "")} kWp`, sezioni, fonti: fonti() };
  }
  const cella = (v) => { const s = v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(6)).replace(".", ",") : String(v); return /[;"\n]/.test(s) || /^[=+@]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  function csv(doc) {
    const r = [`${window.EUGENIO_DOCUMENTI.CITA} (CC BY 4.0), dati estratti il ${new Date().toLocaleDateString("it-IT")}`];
    for (const s of doc.sezioni) for (const b of s.blocchi) { if (b.tipo === "chiave_valore") r.push("", s.titolo, "Voce;Valore;Unità", ...b.voci.map((v) => [v.nome, v.valore, v.unita].map(cella).join(";"))); if (b.tipo === "tabella") r.push("", cella(s.titolo), b.intestazioni.map(cella).join(";"), ...b.righe.map((x) => x.map(cella).join(";"))); if (b.tipo === "elenco") r.push("", s.titolo, ...b.voci.map(cella)); }
    r.push("", "Fonti", ...doc.fonti.map((f) => cella(`${f.testo}${f.url ? ` – ${f.url}` : ""}`)));
    return new Blob(["\ufeff" + r.join("\r\n")], { type: "text/csv;charset=utf-8" });
  }
  function csvOre() {
    const o = st.ris.ore, col = [["produzione", "produzione kWh"], ...(haConsumi() ? [["consumo", "consumo kWh"], ["origine_consumo", "origine del consumo"], ["autoconsumo", "usata da te kWh"], ["da_batteria", "dalla batteria kWh"], ["in_batteria", "in batteria kWh"], ["soc", "carica della batteria kWh"]] : []), ["immissione", "venduta kWh"], ...(haConsumi() ? [["prelievo", "comprata kWh"]] : []), ["tagliata", "persa kWh"]].filter(([k]) => o[k] && o[k].length), r = [`# ${window.EUGENIO_DOCUMENTI.CITA} (CC BY 4.0). Ore civili italiane, ora d'inizio, anno ${valore("anno")} senza il 29 febbraio`, `giorno;ora;${col.map((c) => c[1]).join(";")}`];
    let s = 0; for (let m = 0; m < 12; m++) for (let g = 1; g <= GIORNI[m]; g++) for (let x = 0; x < 24; x++, s++) r.push(`${String(g).padStart(2, "0")}/${String(m + 1).padStart(2, "0")}/${valore("anno")};${x};${col.map(([k]) => cella(k === "origine_consumo" ? ORIGINI[o[k][s]] : o[k][s])).join(";")}`);
    return new Blob(["\ufeff" + r.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
  }
  { const box = $("fv-scarica-dati"); box.appendChild(h("span", "scarica-titolo", "Scarica i risultati:"));
    const TIPI = { csv: ["CSV"], xlsx: ["Excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"], ods: ["ODS", "application/vnd.oasis.opendocument.spreadsheet"], pdf: ["PDF", "application/pdf"], ore: ["CSV delle ore"] };
    for (const [k, [nome, mime]] of Object.entries(TIPI)) {
      const b = h("button", "bottone secondario", nome); b.type = "button"; b.dataset.formato = k; b.addEventListener("click", async () => {
        if (!st.ris) return messaggio("fv-messaggio-dati", "Scegli prima il comune e il meteo.", true);
        b.disabled = true; messaggio("fv-messaggio-dati", `Preparo il file ${nome}…`);
        try {
          const file = `${nomeFile()}${k === "ore" ? "_ore.csv" : `_risultati.${k}`}`;
          const blob = k === "ore" ? csvOre() : k === "csv" ? csv(await documento(false)) : new Blob([window.EUGENIO_DOCUMENTI[k](await window.EUGENIO_XLSX.fflate(), await documento(k === "pdf"))], { type: mime });
          G.salva(blob, file); messaggio("fv-messaggio-dati", `Download avviato: ${file}.`);
        } catch (e) { console.error(e); messaggio("fv-messaggio-dati", `File non preparato: ${e.message}.`, true); } finally { b.disabled = false; }
      }); box.appendChild(b);
    } }

  // ================================================================== collegamento e passaggio da altre pagine
  // ?valori=id*valore*id*valore…; le tabelle hanno le celle separate da _ (vuota = niente). Solo ciò che differisce dai predefiniti.
  const scriviValori = () => Object.entries(st.valori).filter(([id]) => !NON_NEL_COLLEGAMENTO.has(id)).map(([id, v]) => `${id}*${Array.isArray(v) ? v.flat().map((x) => (x === null ? "" : x)).join("_") : v}`).join("*");
  function leggiValori(t) {
    const p = String(t || "").split("*");
    for (let i = 0; i + 1 < p.length; i += 2) {
      const c = st.per.get(p[i]), s = p[i + 1]; if (!c || NON_NEL_COLLEGAMENTO.has(c.id) || c.tipo === "oraria") continue;
      if (c.righe * c.colonne > 1) { const q = s.split("_"); if (q.length !== c.righe * c.colonne) continue; const v = q.map((x) => (x === "" ? null : fin(+x) ? +x : x)); if (v.some((x) => typeof x === "number" && controlla(c, x))) continue; st.valori[c.id] = [...Array(c.righe).keys()].map((r) => v.slice(r * c.colonne, (r + 1) * c.colonne)); } else if (c.tipo === "numero") { const x = +s; if (s !== "" && !controlla(c, x)) st.valori[c.id] = x; } else if (c.tipo === "si_no" ? /^(si|no)$/.test(s) : c.tipo === "data" ? /^\d{4}-\d\d-\d\d$/.test(s) : c.scelte.includes(s)) st.valori[c.id] = s;
    }
  }
  function numeroDa(p, k, id) { const c = st.per.get(id), x = p.has(k) && p.get(k).trim() !== "" ? numero(p.get(k), 1) : NaN; if (fin(x) && !controlla(c, x)) { st.valori[id] = x; return true; } return false; }
  // arrivo da Vincoli, Producibilità, Ombre: aree in sessionStorage oppure parametri kwp, incl, az, perdite
  function daAltraPagina(p) {
    const da = p.get("da"); if (!da && !p.has("kwp")) return null;
    const NOMI = { vincoli: "Valutazione vincoli", aree: "Producibilità con le ombre", producibilita: "Producibilità con le ombre", ombre: "Ombre", irradiazione: "Sole e irradiazione", pvgis: "Confronto con PVGIS" };
    let note = "", istat = null;
    if (da && da !== "vincoli") {
      let a = null; try { a = JSON.parse(sessionStorage.getItem("eugenio-fv-aree") || "null"); } catch (e) { a = null; }
      if (a && a.versione === 1 && Array.isArray(a.aree) && a.aree.length) {
        const ar = a.aree.filter((x) => +x.kwp > 0).sort((x, y) => y.kwp - x.kwp), usate = ar.slice(0, 3);
        // più di tre aree: le altre si uniscono alla terza, con inclinazione, orientamento e ombre medi pesati sulla potenza
        if (ar.length > 3) { const r = ar.slice(2), k = r.reduce((s, x) => s + +x.kwp, 0), med = (f) => r.reduce((s, x) => s + f(x) * x.kwp, 0) / k, sx = med((x) => Math.sin(x.azimut * Math.PI / 180)), cx = med((x) => Math.cos(x.azimut * Math.PI / 180)); usate[2] = { kwp: k, inclinazione: med((x) => +x.inclinazione), azimut: Math.atan2(sx, cx) * 180 / Math.PI, ombre: med((x) => +x.ombre || 0) }; note = ` Le aree sono ${ar.length}: dalla terza in poi le ho unite in una sola, con orientamento medio.`; }
        usate.forEach((x, i) => { const s = i ? `_${i + 1}` : ""; for (const [id, v] of [["potenza_kwp", x.kwp], ["inclinazione", x.inclinazione], ["azimut", x.azimut], ["ombre", x.ombre]]) { const c = st.per.get(id + s), y = +(+v || 0).toFixed(2); if (!controlla(c, y)) st.valori[id + s] = y; } });
        // coefficiente di temperatura e NOCT della pagina di prima (del modulo, dell'insieme o dell'area più grande): stessi moduli, stesso totale
        for (const k of ["gamma", "noct"]) { const x = [a.modulo, a, ar[0]].map((o) => (o && o[k] !== null && o[k] !== undefined ? +o[k] : NaN)).find(fin); if (x !== undefined && !controlla(st.per.get(k), x)) st.valori[k] = x; }
        if (a.perdite !== null && a.perdite !== undefined && !controlla(st.per.get("perdite"), +a.perdite)) st.valori.perdite = +a.perdite;
        note += " Il totale qui può cambiare di qualche decimo di punto (di solito meno dello 0,5 %): conta anche il rendimento dell'inverter ai diversi carichi.";
        if (fin(+a.lat) && a.lat && fin(+a.lon)) { st.valori.lat = +(+a.lat).toFixed(5); st.valori.lon = +(+a.lon).toFixed(5); } istat = a.comune && a.comune.istat;
      } else if (da === "aree") note = " Non trovo più le aree disegnate: torna alla pagina di prima e ripremi il pulsante.";
    }
    for (const [k, id] of [["kwp", "potenza_kwp"], ["incl", "inclinazione"], ["az", "azimut"], ["perdite", "perdite"], ["gamma", "gamma"], ["noct", "noct"], ["lat", "lat"], ["lon", "lon"]]) numeroDa(p, k, id);
    st.terra = p.get("tipo") === "terra" || p.get("tipo") === "agri"; if (st.terra) st.valori.posa = "terra";
    const b = $("fv-da-altra-pagina"), d = h("div"); d.append(`Dati arrivati da ${NOMI[da] || "un'altra pagina"}: ${fmt(potenza(), 1).replace(/,0$/, "")} kWp.${note} Controllali nella scheda «Valori».`);
    if (st.terra) d.append(" L'impianto è a terra: non conta per l'obbligo di fonti rinnovabili degli edifici.");
    if (da === "vincoli" && p.get("p")) { const a = h("a", null, "Torna alla valutazione dei vincoli"), q = new URLSearchParams({ p: p.get("p"), kwp: p.get("kwp") || "" }); a.href = `fv-vincoli.html?${q}`; d.append(" ", a, "."); }
    b.replaceChildren(d); b.hidden = false;
    return istat;
  }
  const ESTERNI = ["kwp", "incl", "az", "perdite", "gamma", "noct", "tipo", "istat", "lat", "lon", "da", "p"];
  if (COL) COL.registra({
    chiavi: ["comune", "fonte", "anno_meteo", "valori", ...ESTERNI], principali: ["comune", "fonte", "anno_meteo", "valori"], pronto: () => st.pronto,
    leggi: () => (st.pronto ? { comune: st.istat, fonte: fonte() === "anno_reale" ? "anno_reale" : null, anno_meteo: fonte() === "anno_reale" ? $("fv-anno-reale").value : null, valori: scriviValori() || null } : null),
    async applica(p) {
      leggiValori(p.get("valori"));
      const i2 = daAltraPagina(p), i = p.get("comune") || p.get("istat") || i2;
      if (p.get("fonte") === "anno_reale") { const a = p.get("anno_meteo"); if ([...$("fv-anno-reale").options].some((o) => o.value === a)) $("fv-anno-reale").value = a; scegliFonte("anno_reale"); }
      st.da = i; tuttiMostra(); filtra(); mostraLuogo();
      const c = i && await window.EUGENIO_SCELTA_COMUNE.trova(i).catch(() => null);
      if (c) await scegli(c); else calcola();
      st.da = null;
    },
  });

  // ================================================================== avvio
  const schede = window.EUGENIO_SCHEDE.crea($("schede"), { suCambio: (n) => { $("lato-luogo").hidden = n !== "luogo"; $("lato-cifre").hidden = n === "luogo"; if (st.pronto) { lato(); scheda(); } } });
  document.querySelectorAll("[data-vai]").forEach((b) => b.addEventListener("click", () => { schede.scegli(b.dataset.vai, { fuoco: true }); $("schede").scrollIntoView({ block: "nearest" }); }));
  const campo = window.EUGENIO_SCELTA_COMUNE.attacca($("fv-comune"), { suScelta: scegli });
  if (PROVA) { const p = h("div", "messaggio attenzione"); p.append(h("div", null, "Dati sintetici di prova (?prova=1): il sole è inventato, non reale.")); $("pannello-luogo").prepend(p); }
  opzioniFonte();
  mappe.vai(E.regione).catch((e) => messaggio("fv-messaggio-luogo", `La mappa non si carica: ${e.message}`, true));
  E.suRegione = () => mappe.vai(E.regione).catch((e) => messaggio("fv-messaggio-luogo", `La mappa non si carica: ${e.message}`, true));
  fetch(`dati/fv/campi.json${V}`).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).then((d) => {
    st.catalogo = d; st.campi = d.campi; st.per = new Map(d.campi.map((c) => [c.id, c])); window.EUGENIO_AUTOCONSUMO.prepara(d.campi); costruisciValori(); mostraLuogo(); calcola();
  }).catch((e) => { console.error(e); messaggio("fv-messaggio-valori", "L'elenco dei valori non si carica: ricarica la pagina.", true); }).finally(() => { st.pronto = true; });
  window.EUGENIO_FV_PAGINA = { st, ingressi, valore, imposta, calcola, NON_NEL_COLLEGAMENTO, vaiAlCampo };
})();
