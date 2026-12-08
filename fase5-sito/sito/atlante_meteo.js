"use strict";
// Clima e meteo › «Atlante meteo dettagliato» (atlante-meteo.html, 06/12/2026, richiesta di Paolo).
//
// Mappa a colori («heatmap», un diagramma a superficie) di una grandezza meteo su un periodo scelto, con TUTTI i punti
// meteo del server (uno per comune, nel baricentro degli edifici: /api/atlante/punti), non un colore per comune.
//  - Mappa a sinistra, scelte a destra (struttura delle altre pagine). Si apre su tutta Italia; la piccola mappa accanto al
//    titolo porta a una regione; zoom con la rotella e spostamento col mouse.
//  - Strati dal basso: contesto Sentinel-2 e ortofoto (fonte migliore nel punto, casella «Ortofoto»), colori della
//    grandezza (sorgente «image» ridisegnata a ogni fine movimento, opacità 0–100 %, predefinita 40 %), particelle
//    catastali e contorni degli edifici (strati_gl.js), confini di comuni, province e regioni (confini_gl.js, casella),
//    nomi (marcatori HTML, casella).
//  - Nomi a un solo livello: regioni sotto lo zoom 6,8, province fino al 9, comuni oltre. Un clic su un nome lo apre: la
//    mappa va lì e mostra solo i nomi del livello sotto (Toscana → le sue province, Firenze → i comuni della provincia);
//    tornando indietro con lo zoom o uscendo dalla zona si torna ai nomi della vista. I nomi che si sovrappongono si
//    saltano (prima i più grandi).
//  - Colori: da lontano ogni pixel prende il valore del punto meteo più vicino; dallo zoom 8 (ZOOM_INTERP) si interpola
//    (media pesata con 1/d² degli 8 punti più vicini) e in basso a sinistra compare «Interpolazione attiva». Oltre 25 km
//    dal punto più vicino o fuori dall'Italia (maschera con i confini delle regioni) niente colore.
//  - Scala graduata orizzontale sopra la mappa (valori ↔ colori): sequenziale a una tinta (chiaro → scuro) per ogni
//    famiglia; per le temperature divergente blu – grigio – rosso con il grigio a metà tra minimo e massimo.
//  - Fermando il mouse per almeno 0,1 s, sotto la mappa il valore nel punto (con il punto meteo più vicino).
//  - A destra (interfaccia rivista da Paolo il 06/12/2026 alle 09:25): grandezza (una sola); periodo di ogni vista
//    (settimana, mese, anno di calendario); calcolo sui giorni del periodo (media, picco massimo, picco minimo,
//    confidenza 95 % e 99 % = percentile, totale per le grandezze che si sommano); cursore a due indicatori con i periodi
//    da mostrare (da N periodi fa a quello in corso, al più 60); «Calcola» (chiede tutte le viste in una volta e mostra la
//    più recente), «Indietro» e «Avanti» (una vista), «Anima» (in ciclo, ogni «Step» secondi, predefinito 1); scala dei
//    colori comune a tutte le viste; riepilogo della vista, CSV con una colonna per periodo, collegamento salvabile.
//  - Soglie (Paolo, 06/12/2026 alle 15:01): inferiore e/o superiore; si colorano solo le zone sotto l'inferiore o sopra la
//    superiore (con tutte e due: fuori dalla fascia); parte nascosta grigia sulla scala; subito, senza ricalcolare.
//  - Contagocce (Paolo, 06/12/2026 alle 15:03): pulsante sotto la mappa; un clic sceglie il punto meteo più vicino e a
//    destra compare la sequenza dei suoi valori in tutte le viste, con il CSV. Col contagocce acceso la mappa mostra le
//    croci dei punti meteo con un valore (15:45): da lontano solo quelle che non si sovrappongono, da vicino tutte.
//  Rotte: /api/atlante/catalogo, /api/atlante/punti, /api/atlante/valori (fase4-server/servizio/atlante.py).
(function () {
  const $ = (id) => document.getElementById(id);
  const box = $("mappa-atlante");
  const C = window.EUGENIO_CONFINI, E = window.EUGENIO, ml = window.maplibregl, N = window.EUGENIO_NUMERI;
  if (!box || !ml || !C) return;

  const ZOOM_INTERP = 8;                    // da qui in su si interpola (e compare l'avviso)
  const ZOOM_PROVINCE = 6.8, ZOOM_COMUNI = 9;
  const DIST_MAX = 25000;                   // m: oltre, nessun colore
  const VICINI = 8;                         // punti dell'interpolazione
  const MARGINE = 0.15;                     // quota della vista disegnata in più per lato (spostamenti brevi senza bordi vuoti)
  const SOSTA = 100;                        // ms di mouse fermo prima di leggere il valore
  const MONDO = 40075016.686;               // m all'equatore in Web Mercator
  const CELLA = DIST_MAX / (MONDO * Math.cos(47.5 * Math.PI / 180));   // lato della griglia dei punti (unità mercator)
  const CONTESTO = "s2cloudless2016";
  const FONTE = "Fonte: EuGEnio – eugenio.statocritico.it";

  // scale di colore (chiaro → scuro; temperature: blu – grigio – rosso). Tinte dalla tavolozza di riferimento del sito
  // (blu, arancio, acqua, viola, verde, rosso), una sola tinta per scala sequenziale.
  const SCALE = {
    temperatura: ["#0e3d7e", "#2370cd", "#6aabf1", "#cce3fd", "#efefef", "#fbd0cf", "#f07a7a", "#dc3c3d", "#8b1a1b"],
    pioggia: ["#e6f1fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"],
    radiazione: ["#fef0e4", "#fde4cf", "#fbc79b", "#f8a466", "#f47230", "#d9561a", "#b04212", "#7f2e0c"],
    vento: ["#e2f8f2", "#c9f2e8", "#91e2cf", "#4fcdb1", "#00b894", "#00957a", "#00735f", "#004f42"],
    neve: ["#f1eefd", "#e4defb", "#c7bbf6", "#a491ef", "#8165e8", "#6a4ce2", "#5136b8", "#3a2585"],
    umidita: ["#edf7ec", "#d7f0d4", "#addfa7", "#7cc874", "#4fae46", "#2e8f2a", "#1d6f1e", "#104d13"],
    nuvole: ["#f2f4f7", "#e6e9ee", "#c8ced8", "#a5afbe", "#8390a3", "#647389", "#4a586d", "#323d4f"],
    caldo: ["#fde8e8", "#fbd0cf", "#f7a8a7", "#f07a7a", "#ec4647", "#c9302f", "#9c2122", "#6b1415"],
  };
  const SCALA_DI = { t_media: "temperatura", t_min: "temperatura", t_max: "temperatura", ur_media: "umidita",
    rad_globale_kwh_m2: "radiazione", rad_diffusa_kwh_m2: "radiazione", vento_medio_kmh: "vento", nuvolosita_media: "nuvole",
    pioggia_mm: "pioggia", neve_cm: "neve", gg20: "pioggia", gc24: "caldo" };

  const st = {
    mappa: null, cat: null, punti: null, firma: "", val: null, grandezza: "t_media", tipo: "mese", da: 12, a: 1,
    dati: null, i: 0, vecchi: true, anima: false, timerAnima: 0, cursore: null, giro: 0, griglia: null, lut: null, lo: 0, hi: 1,
    tela: document.createElement("canvas"), ultima: null, timer: 0, regioni: null,
    fuoco: null, etichette: [], giroNomi: 0, mouse: null, soglie: { sotto: null, sopra: null }, timerSoglie: 0, contagocce: false, goccia: null, segnoGoccia: null, chiaveCroci: "", pronto: false, strati: null, righello: null,
  };
  const h = (tag, cls, t) => { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; };
  const messaggio = (id, t, errore = false) => { const m = $(id); if (m) { m.textContent = t; m.classList.toggle("errore", errore); } };
  const colore = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  const acceso = (id) => !!($(id) && $(id).checked);
  const num = (v, d = 0) => (N ? N.formato(v, d) : (Number.isFinite(v) ? v.toFixed(d).replace(".", ",") : "–"));
  const dataIt = (s) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : "–");
  const iso = (d) => d.toISOString().slice(0, 10);
  const giornoDa = (s) => new Date(`${s}T00:00:00Z`);
  const piu = (s, n) => { const d = giornoDa(s); d.setUTCDate(d.getUTCDate() + n); return iso(d); };

  // ------------------------------------------------------------------ Web Mercator (0–1)
  const mx = (lon) => (lon + 180) / 360;
  const my = (lat) => { const s = Math.sin(lat * Math.PI / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
  const lonDi = (x) => x * 360 - 180;
  const latDi = (y) => 90 - 360 * Math.atan(Math.exp((y - 0.5) * 2 * Math.PI)) / Math.PI;

  async function json(u) {
    const r = await fetch(u);
    if (!r.ok) {
      let t = `${r.status}`;
      try { const j = await r.json(); if (j && j.detail) t = String(j.detail); } catch { /* niente testo */ }
      throw new Error(t);
    }
    return r.json();
  }

  // ------------------------------------------------------------------ punti e griglia
  function indicizza() {
    const P = st.punti, v = st.val ? st.val.valori : null, g = new Map();
    if (!P || !v) { st.griglia = null; return; }
    for (let i = 0; i < P.n; i++) {
      if (v[i] === null || v[i] === undefined) continue;
      const k = `${Math.floor(P.x[i] / CELLA)},${Math.floor(P.y[i] / CELLA)}`;
      let c = g.get(k); if (!c) g.set(k, c = []); c.push(i);
    }
    st.griglia = g;
  }
  // valore in un punto (x, y in mercator): più vicino o interpolato; null oltre dmax; vicino = indice del punto più vicino
  function stima(x, y, interp, dmax, out) {
    const P = st.punti, v = st.val.valori, g = st.griglia;
    const ix = Math.floor(x / CELLA), iy = Math.floor(y / CELLA), d2max = dmax * dmax;
    const kd = out && out.kd ? out.kd : new Float64Array(VICINI), ki = out && out.ki ? out.ki : new Int32Array(VICINI);
    let n = 0;
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
      const c = g.get(`${ix + a},${iy + b}`);
      if (!c) continue;
      for (const i of c) {
        const dx = P.x[i] - x, dy = P.y[i] - y, d2 = dx * dx + dy * dy;
        if (d2 > d2max) continue;
        const K = interp ? VICINI : 1;
        if (n < K) { let j = n++; while (j > 0 && kd[j - 1] > d2) { kd[j] = kd[j - 1]; ki[j] = ki[j - 1]; j--; } kd[j] = d2; ki[j] = i; }
        else if (d2 < kd[K - 1]) { let j = K - 1; while (j > 0 && kd[j - 1] > d2) { kd[j] = kd[j - 1]; ki[j] = ki[j - 1]; j--; } kd[j] = d2; ki[j] = i; }
      }
    }
    if (!n) return null;
    if (out) out.vicino = ki[0], out.d2 = kd[0];
    if (!interp || kd[0] < 1e-18) return v[ki[0]];
    let sw = 0, s = 0;
    for (let j = 0; j < n; j++) { const w = 1 / kd[j]; sw += w; s += w * v[ki[j]]; }
    return s / sw;
  }

  // ------------------------------------------------------------------ colori e scala
  function rgb(hx) { const n = parseInt(hx.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; }
  function tavola(nome) {
    const s = SCALE[nome].map(rgb), lut = new Uint8ClampedArray(256 * 3);
    for (let i = 0; i < 256; i++) {
      const t = i / 255 * (s.length - 1), a = Math.min(s.length - 2, Math.floor(t)), f = t - a;
      for (let c = 0; c < 3; c++) lut[i * 3 + c] = Math.round(s[a][c] + (s[a + 1][c] - s[a][c]) * f);
    }
    return lut;
  }
  function passoBello(span, n = 5) {
    const grezzo = span / n, p = 10 ** Math.floor(Math.log10(grezzo || 1));
    return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => grezzo <= k) || 10 * p;
  }
  function estremi() {
    const v = st.val;
    let lo = v.min, hi = v.max;
    if (lo === null || hi === null) { lo = 0; hi = 1; }
    if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
    const p = passoBello(hi - lo);
    st.lo = Math.floor(lo / p) * p; st.hi = Math.ceil(hi / p) * p; st.passoScala = p;
    st.lut = tavola(SCALE_DI_VAR());
  }
  const SCALE_DI_VAR = () => SCALA_DI[st.grandezza] || "pioggia";
  const indiceColore = (v) => Math.max(0, Math.min(255, Math.round((v - st.lo) / (st.hi - st.lo) * 255)));
  const coloreCss = (v) => { const i = indiceColore(v) * 3, l = st.lut; return `rgb(${l[i]},${l[i + 1]},${l[i + 2]})`; };

  // ------------------------------------------------------------------ soglie (Paolo, 06/12/2026 alle 15:01)
  // Solo inferiore: zone con valore < soglia; solo superiore: valore > soglia; tutte e due: fuori dalla fascia.
  function leggiSoglia(id) {
    const t = String($(id).value || "").trim().replace(/\s/g, "").replace(",", ".");
    if (!t) return null;
    const v = Number(t);
    return Number.isFinite(v) ? v : NaN;
  }
  function soglie() {
    const sotto = leggiSoglia("soglia-min"), sopra = leggiSoglia("soglia-max");
    st.soglie = { sotto: Number.isFinite(sotto) ? sotto : null, sopra: Number.isFinite(sopra) ? sopra : null };
    const err = [];
    if (Number.isNaN(sotto)) err.push("la soglia inferiore non è un numero");
    if (Number.isNaN(sopra)) err.push("la soglia superiore non è un numero");
    const { sotto: a, sopra: b } = st.soglie;
    if (a !== null && b !== null && a >= b) err.push("la soglia inferiore è sopra la superiore: si vede tutta la mappa");
    messaggio("messaggio-soglie", err.length ? `Attenzione: ${err.join("; ")}.` : "", err.length > 0);
    return st.soglie;
  }
  const conSoglie = () => !!(st.soglie && (st.soglie.sotto !== null || st.soglie.sopra !== null));
  function passa(v) {
    const s_ = st.soglie;
    if (!conSoglie()) return true;
    return (s_.sotto !== null && v < s_.sotto) || (s_.sopra !== null && v > s_.sopra);
  }
  function testoSoglie(u) {
    const s_ = st.soglie, d = st.val ? st.val.decimali : 1, p = [];
    if (s_.sotto !== null) p.push(`sotto ${num(s_.sotto, d)} ${u}`);
    if (s_.sopra !== null) p.push(`sopra ${num(s_.sopra, d)} ${u}`);
    return p.join(" o ");
  }
  function applicaSoglie() {
    soglie();
    if (!st.val) return;
    scala(); disegna(); riepilogo(); mostraGoccia();
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function unitaSoglie() {
    const u = st.val ? st.val.unita : (grandezza() || {}).unita || "";
    document.querySelectorAll(".unita-soglia").forEach((x) => { x.textContent = u; });
  }

  function scala() {
    const s = $("scala-atlante"); s.innerHTML = "";
    const v = st.val;
    if (!v) return;
    const g = grandezza();
    s.appendChild(h("p", "scala-titolo", `${g ? g.nome : v.nome} – ${v.aggregazione}, ${v.unita} · ${v.etichetta}`));
    const barra = h("div", "scala-barra");
    const stops = [];
    for (let i = 0; i <= 10; i++) { const x = st.lo + (st.hi - st.lo) * i / 10; stops.push(`${coloreCss(x)} ${i * 10}%`); }
    barra.style.background = `linear-gradient(to right, ${stops.join(", ")})`;
    barra.setAttribute("role", "img");
    barra.setAttribute("aria-label", `Scala dei colori da ${num(st.lo, v.decimali)} a ${num(st.hi, v.decimali)} ${v.unita}`);
    const tacche = h("div", "scala-tacche");
    const dec = Math.max(0, -Math.floor(Math.log10(st.passoScala) + 1e-9));
    for (let x = st.lo; x <= st.hi + st.passoScala / 1000; x += st.passoScala) {
      const t = h("span", "scala-tacca", num(x, dec));
      t.style.left = `${(x - st.lo) / (st.hi - st.lo) * 100}%`;
      tacche.appendChild(t);
    }
    barra.style.position = "relative";
    if (conSoglie()) {
      // parte nascosta della scala in grigio, con il segno delle soglie
      const pos = (x) => Math.max(0, Math.min(100, (x - st.lo) / (st.hi - st.lo) * 100));
      const { sotto: a, sopra: b } = st.soglie;
      const da = a !== null ? pos(a) : 0, fino = b !== null ? pos(b) : 100;
      if (fino > da) { const g_ = h("span", "scala-nascosta"); g_.style.left = `${da}%`; g_.style.width = `${fino - da}%`; barra.appendChild(g_); }
      for (const x of [a, b]) if (x !== null) { const m_ = h("span", "scala-soglia"); m_.style.left = `${pos(x)}%`; barra.appendChild(m_); }
    }
    s.append(barra, tacche);
    if (conSoglie()) s.appendChild(h("p", "aiuto scala-nota", `Soglie: colorate solo le zone ${testoSoglie(v.unita)}; la parte grigia della scala è nascosta.`));
    if (v.con_valore < v.punti) s.appendChild(h("p", "aiuto scala-nota", `Senza colore: fuori dall'Italia, a più di 25 km da un punto meteo o dove i dati del periodo non bastano (${num(v.punti - v.con_valore)} punti su ${num(v.punti)}).`));
  }

  // ------------------------------------------------------------------ contagocce (Paolo, 06/12/2026 alle 15:03)
  // Con il pulsante acceso un clic sulla mappa sceglie il punto meteo più vicino; a destra la sequenza dei suoi valori in
  // tutte le viste della selezione (grandezza, calcolo, periodi), da scaricare in CSV.
  function piuVicino(lon, lat) {
    const P = st.punti; if (!P) return null;
    const c = Math.cos(lat * Math.PI / 180);
    let best = -1, bd = Infinity;
    for (let i = 0; i < P.n; i++) { const dx = (P.lon[i] - lon) * c, dy = P.lat[i] - lat, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = i; } }
    return best < 0 ? null : { i: best, km: Math.sqrt(bd) * 111.2 };
  }
  // croci dei punti meteo con un valore (Paolo, 06/12/2026 alle 15:45): solo col contagocce acceso; strato «symbol» con
  // un'icona disegnata qui (nessun font serve) e senza sovrapposizioni, così da lontano MapLibre ne mostra una parte e
  // avvicinandosi compaiono tutte
  function iconaCroce(m) {
    if (m.hasImage("croce-punto")) return;
    const r = window.devicePixelRatio > 1 ? 2 : 1, n = 11 * r, c = document.createElement("canvas");
    c.width = c.height = n;
    const x = c.getContext("2d");
    const segno = (col, w) => { x.strokeStyle = col; x.lineWidth = w; x.lineCap = "round"; x.beginPath(); x.moveTo(n / 2, 1.5 * r); x.lineTo(n / 2, n - 1.5 * r); x.moveTo(1.5 * r, n / 2); x.lineTo(n - 1.5 * r, n / 2); x.stroke(); };
    segno("rgba(255,255,255,.95)", 3.2 * r);
    segno("#1b1b1f", 1.4 * r);
    m.addImage("croce-punto", x.getImageData(0, 0, n, n), { pixelRatio: r });
  }
  function aggiornaCroci() {
    const m = st.mappa;
    if (!m || !m.getLayer("punti-meteo")) return;
    m.setLayoutProperty("punti-meteo", "visibility", st.contagocce ? "visible" : "none");
    if (!st.contagocce || !st.punti) return;
    const P = st.punti, v = st.val ? st.val.valori : null, f = [];
    for (let i = 0; i < P.n; i++) {
      if (v && (v[i] === null || v[i] === undefined)) continue;
      f.push({ type: "Feature", properties: { i }, geometry: { type: "Point", coordinates: [P.lon[i], P.lat[i]] } });
    }
    const chiave = `${st.firma}|${f.length}|${st.dati ? st.dati.variabile : ""}|${st.i}`;
    if (chiave === st.chiaveCroci) return;
    st.chiaveCroci = chiave;
    m.getSource("punti-meteo").setData({ type: "FeatureCollection", features: f });
  }
  function contagocce(attivo) {
    st.contagocce = attivo === undefined ? !st.contagocce : attivo;
    const b = $("contagocce"); b.setAttribute("aria-pressed", String(st.contagocce));
    if (st.mappa) st.mappa.getCanvas().style.cursor = st.contagocce ? "crosshair" : "";
    box.classList.toggle("con-contagocce", st.contagocce);
    aggiornaCroci(); aggiornaNomi();
  }
  async function goccia(lon, lat) {
    const v = piuVicino(lon, lat);
    if (!v) return;
    st.goccia = { lon, lat, i: v.i, km: v.km };
    const P = st.punti;
    if (st.segnoGoccia) st.segnoGoccia.remove();
    const el = h("span", "segno-goccia"); el.title = `Contagocce: ${P.nome[v.i]}`;
    st.segnoGoccia = new ml.Marker({ element: el, anchor: "bottom" }).setLngLat([P.lon[v.i], P.lat[v.i]]).addTo(st.mappa);
    if (!(await pronti())) return;
    mostraGoccia();
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function mostraGoccia() {
    const g = st.goccia, d = st.dati, box_ = $("goccia");
    if (!g || !d || !st.punti) return;
    const P = st.punti, i = g.i, gr = grandezza();
    box_.innerHTML = "";
    box_.appendChild(h("p", null, `Punto scelto ${num(g.lat, 4)} N, ${num(g.lon, 4)} E → punto meteo di ${P.nome[i]}${P.prov[i] ? ` (${P.prov[i]})` : ""}, a ${num(g.km, g.km < 10 ? 1 : 0)} km.`));
    box_.appendChild(h("p", "aiuto", `${gr ? gr.nome : d.nome} – ${d.nome_calcolo} (${d.unita}), ${num(d.viste.length)} ${NOMI_TIPO[d.periodo][d.viste.length === 1 ? 0 : 1]}.`));
    const tab = h("table", "tabella tabella-goccia"), th = h("tr");
    for (const t of ["Periodo", `Valore (${d.unita})`, "Giorni misurati / previsti / clima medio"]) th.appendChild(h("th", null, t));
    const thead = h("thead"); thead.appendChild(th); tab.appendChild(thead);
    const tb = h("tbody");
    d.viste.forEach((x, k) => {
      const r = h("tr"), v = x.valori[i];
      if (k === st.i) r.className = "vista-attuale";
      const oltre = v !== null && conSoglie() && passa(v) ? " ●" : "";
      r.append(h("td", null, x.etichetta), h("td", "numero", v === null ? "–" : `${num(v, d.decimali)}${oltre}`), h("td", "numero", `${x.giorni_misurati} / ${x.giorni_previsti} / ${x.giorni_clima}`));
      r.addEventListener("click", () => mostraVista(k));
      tb.appendChild(r);
    });
    tab.appendChild(tb);
    box_.appendChild(tab);
    if (conSoglie()) box_.appendChild(h("p", "aiuto", `● = oltre le soglie (${testoSoglie(d.unita)}).`));
    $("scarica-goccia").disabled = false;
  }
  function scaricaGoccia() {
    const g = st.goccia, d = st.dati, P = st.punti;
    if (!g || !d || !P) return;
    const i = g.i, gr = grandezza();
    const cella = (x) => (x === null || x === undefined ? "" : typeof x === "number" ? String(x).replace(".", ",") : /[;"\n]/.test(x) ? `"${String(x).replace(/"/g, '""')}"` : String(x));
    const righe = [`${FONTE} (dati estratti il ${dataIt(iso(new Date()))})`,
      cella(`${gr ? gr.nome : d.nome} – ${d.nome_calcolo} (${d.unita}), sequenza per ${NOMI_TIPO[d.periodo][0]}`),
      cella(`Punto scelto: ${g.lat.toFixed(5)} N, ${g.lon.toFixed(5)} E; punto meteo più vicino: ${P.nome[i]} (${P.prov[i]}, ISTAT ${P.istat[i]}), ${P.lat[i]} N, ${P.lon[i]} E, a ${g.km.toFixed(2)} km`),
      ...(conSoglie() ? [cella(`Soglie: ${testoSoglie(d.unita)}`)] : []),
      "", ["periodo", "dal", "al", `valore (${d.unita})`, ...(conSoglie() ? ["oltre le soglie"] : []), "giorni misurati", "giorni previsti", "giorni di clima medio"].map(cella).join(";")];
    for (const x of d.viste) {
      const v = x.valori[i];
      righe.push([x.etichetta, x.dal, x.al, v, ...(conSoglie() ? [v === null ? "" : passa(v) ? "sì" : "no"] : []), x.giorni_misurati, x.giorni_previsti, x.giorni_clima].map(cella).join(";"));
    }
    righe.push("", cella(d.fonte), cella("Licenza dei dati: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.it), citando EuGEnio come fonte."),
      cella("Valore del punto meteo più vicino al punto scelto (baricentro degli edifici del comune, ISTAT 2021), non interpolato. Valore vuoto = dati del periodo insufficienti."),
      cella("Confidenza 95 % / 99 %: valore non superato nel 95 % / 99 % dei giorni del periodo (percentile dei valori giornalieri)."));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + righe.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    a.download = `atlante_${d.variabile}_${d.calcolo}_${d.periodo}_${P.istat[i]}_${d.viste[0].dal}_${d.viste[d.viste.length - 1].al}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  // ------------------------------------------------------------------ disegno della superficie
  function disegna() {
    const m = st.mappa, src = m && m.getSource("atlante");
    if (!src) return;
    const interp = m.getZoom() >= ZOOM_INTERP;
    $("avviso-interpolazione").hidden = !(interp && st.val);
    if (!st.val || !st.griglia) { src.updateImage({ url: vuota(), coordinates: angoli(0, 0.3, 0.001, 0.301) }); st.ultima = null; return; }
    const W = box.clientWidth || 600, H = box.clientHeight || 400, passo = interp ? 3 : 2;
    const b = m.getBounds();
    let x0 = mx(b.getWest()), x1 = mx(b.getEast()), y0 = my(Math.min(85, b.getNorth())), y1 = my(Math.max(-85, b.getSouth()));
    const ex = (x1 - x0) * MARGINE, ey = (y1 - y0) * MARGINE;
    x0 -= ex; x1 += ex; y0 = Math.max(0.001, y0 - ey); y1 = Math.min(0.999, y1 + ey);
    const w = Math.max(2, Math.round(W * (1 + 2 * MARGINE) / passo)), hh = Math.max(2, Math.round(H * (1 + 2 * MARGINE) / passo));
    const tela = st.tela; tela.width = w; tela.height = hh;
    const ctx = tela.getContext("2d");
    const img = ctx.createImageData(w, hh), d = img.data, lut = st.lut;
    const latC = m.getCenter().lat, dmax = DIST_MAX / (MONDO * Math.cos(latC * Math.PI / 180));
    const tmp = { kd: new Float64Array(VICINI), ki: new Int32Array(VICINI) };
    for (let j = 0; j < hh; j++) {
      const y = y0 + (j + 0.5) / hh * (y1 - y0);
      for (let i = 0; i < w; i++) {
        const x = x0 + (i + 0.5) / w * (x1 - x0);
        const v = stima(x, y, interp, dmax, tmp);
        if (v === null || !passa(v)) continue;
        const k = (j * w + i) * 4, c = indiceColore(v) * 3;
        d[k] = lut[c]; d[k + 1] = lut[c + 1]; d[k + 2] = lut[c + 2]; d[k + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    // maschera: solo dentro i confini delle regioni (fuori dall'Italia, mare compreso, niente colore)
    if (st.regioni) {
      ctx.globalCompositeOperation = "destination-in";
      ctx.beginPath();
      const px = (lon) => (mx(lon) - x0) / (x1 - x0) * w, py = (lat) => (my(lat) - y0) / (y1 - y0) * hh;
      for (const f of st.regioni.features) {
        const bb = f.bbox;
        if (mx(bb[2]) < x0 || mx(bb[0]) > x1 || my(bb[1]) < y0 || my(bb[3]) > y1) continue;
        for (const pol of f.geometry.coordinates) {
          const r = pol[0];
          ctx.moveTo(px(r[0][0]), py(r[0][1]));
          for (let k = 1; k < r.length; k++) ctx.lineTo(px(r[k][0]), py(r[k][1]));
          ctx.closePath();
        }
      }
      ctx.fillStyle = "#000"; ctx.fill("nonzero");
      ctx.globalCompositeOperation = "source-over";
    }
    st.ultima = { x0, x1, y0, y1, w, hh, interp };
    src.updateImage({ url: tela.toDataURL("image/png"), coordinates: angoli(x0, y0, x1, y1) });
  }
  const angoli = (x0, y0, x1, y1) => [[lonDi(x0), latDi(y0)], [lonDi(x1), latDi(y0)], [lonDi(x1), latDi(y1)], [lonDi(x0), latDi(y1)]];
  let vuotaUrl = "";
  function vuota() { if (!vuotaUrl) { const c = document.createElement("canvas"); c.width = c.height = 1; vuotaUrl = c.toDataURL(); } return vuotaUrl; }
  function opacita() {
    const v = Math.max(0, Math.min(100, +$("opacita").value || 0));
    $("opacita-valore").textContent = `${v} %`;
    if (st.mappa && st.mappa.getLayer("atlante")) st.mappa.setPaintProperty("atlante", "raster-opacity", v / 100);
  }

  // ------------------------------------------------------------------ valore sotto il mouse
  function testoValore(lon, lat, v, vicino, dkm, interp, nome) {
    const val = st.val, P = st.punti;
    const dove = nome || `${num(lat, 4)} N, ${num(lon, 4)} E`;
    if (v === null) return `${dove}: nessun valore (fuori dall'Italia, lontano dai punti meteo o dati del periodo insufficienti).`;
    const vic = vicino >= 0 ? `punto meteo più vicino: ${P.nome[vicino]}${P.prov[vicino] ? ` (${P.prov[vicino]})` : ""}, a ${num(dkm, dkm < 10 ? 1 : 0)} km` : "";
    const fuori = conSoglie() && !passa(v) ? " – entro le soglie, non colorato" : "";
    return `${dove}: ${num(v, val.decimali)} ${val.unita} (${val.aggregazione}${interp ? ", stima interpolata" : ""})${fuori}${vic ? ` – ${vic}` : ""}.`;
  }
  async function leggiValore(lon, lat, nome) {
    const p = $("valore-punto");
    if (!st.val || !st.griglia) { p.textContent = "Scegli una grandezza e un periodo: i valori compaiono qui."; return; }
    const reg = await C.regioneNelPunto(lon, lat);
    const interp = st.mappa.getZoom() >= ZOOM_INTERP;
    const dmax = DIST_MAX / (MONDO * Math.cos(lat * Math.PI / 180));
    const out = { vicino: -1, d2: 0 };
    const v = reg ? stima(mx(lon), my(lat), interp, dmax, out) : null;
    const dkm = Math.sqrt(out.d2) * MONDO * Math.cos(lat * Math.PI / 180) / 1000;
    p.textContent = testoValore(lon, lat, v, v === null ? -1 : out.vicino, dkm, interp, nome);
  }

  // ------------------------------------------------------------------ nomi a un livello
  function centro(geom) {         // baricentro dell'anello più grande (formula dell'area con segno)
    let migliore = null, amax = -1;
    for (const pol of geom.coordinates) {
      const r = pol[0]; let a = 0, cx = 0, cy = 0;
      for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
        const f = r[j][0] * r[i][1] - r[i][0] * r[j][1];
        a += f; cx += (r[j][0] + r[i][0]) * f; cy += (r[j][1] + r[i][1]) * f;
      }
      if (Math.abs(a) > amax && a !== 0) { amax = Math.abs(a); migliore = [cx / (3 * a), cy / (3 * a)]; }
    }
    return { c: migliore || geom.coordinates[0][0][0], area: amax };
  }
  function riquadroGeom(geom) {
    let w = 180, s = 90, e = -180, n = -90;
    for (const p of geom.coordinates) for (const [x, y] of p[0]) { if (x < w) w = x; if (x > e) e = x; if (y < s) s = y; if (y > n) n = y; }
    return [w, s, e, n];
  }
  const cacheProv = new Map(), cacheCom = new Map();
  async function provinceDi(reg) {
    if (!cacheProv.has(reg)) cacheProv.set(reg, C.provinceRegione(reg).then((fc) => fc.features.map((f) => {
      const { c, area } = centro(f.geometry);
      return { livello: "provincia", cod: f.properties.cod, regione: reg, nome: f.properties.nome, c, area, bbox: riquadroGeom(f.geometry) };
    })).catch(() => []));
    return cacheProv.get(reg);
  }
  async function comuniDi(reg) {
    if (!cacheCom.has(reg)) cacheCom.set(reg, C.comuniRegione(reg).then((fc) => fc.features.map((f) => {
      const { c, area } = centro(f.geometry), i = st.punti ? st.punti.pos.get(f.properties.istat) : undefined;
      return { livello: "comune", cod: f.properties.istat, prov: f.properties.istat.slice(0, 3), regione: reg, nome: f.properties.nome,
        sigla: f.properties.prov || "", c: i !== undefined ? [st.punti.lon[i], st.punti.lat[i]] : c, area, bbox: riquadroGeom(f.geometry) };
    })).catch(() => []));
    return cacheCom.get(reg);
  }
  function regioniCandidati() {
    return (st.regioni ? st.regioni.features : []).map((f) => {
      const { c, area } = centro(f.geometry);
      return { livello: "regione", cod: f.properties.cod, nome: String(f.properties.nome).split("/")[0], c, area, bbox: f.bbox };
    });
  }
  const dentroVista = (bb, b) => bb[0] < b.getEast() && bb[2] > b.getWest() && bb[1] < b.getNorth() && bb[3] > b.getSouth();
  async function aggiornaNomi() {
    const mio = ++st.giroNomi, m = st.mappa;
    if (!m) return;
    if (!acceso("strato-nomi") || !st.regioni) { togliNomi(); return; }
    const z = m.getZoom(), b = m.getBounds(), cen = m.getCenter();
    const livello = z < ZOOM_PROVINCE ? "regione" : z < ZOOM_COMUNI ? "provincia" : "comune";
    // il fuoco (nome cliccato) vale finché si resta al livello dei suoi figli e dentro la sua zona
    const f = st.fuoco;
    if (f) {
      const dentro = (bb) => { const dx = (bb[2] - bb[0]) * 0.3, dy = (bb[3] - bb[1]) * 0.3; return cen.lng >= bb[0] - dx && cen.lng <= bb[2] + dx && cen.lat >= bb[1] - dy && cen.lat <= bb[3] + dy; };
      if (f.livello === "regione" && (livello !== "provincia" || !dentro(f.bbox))) st.fuoco = null;
      else if (f.livello === "provincia" && (livello !== "comune" || !dentro(f.bbox))) st.fuoco = null;
    }
    let cand = [];
    const viste = regioniCandidati().filter((r) => dentroVista(r.bbox, b)).map((r) => r.cod);
    if (livello === "regione") cand = regioniCandidati();
    else if (livello === "provincia") {
      const regs = st.fuoco ? [st.fuoco.cod] : viste.slice(0, 8);
      cand = (await Promise.all(regs.map(provinceDi))).flat();
      if (!st.fuoco) cand = cand.filter((p) => dentroVista(p.bbox, b));
    } else {
      const regs = st.fuoco ? [st.fuoco.regione] : viste.slice(0, 4);
      cand = (await Promise.all(regs.map(comuniDi))).flat();
      cand = st.fuoco ? cand.filter((c) => c.prov === st.fuoco.cod) : cand.filter((c) => dentroVista(c.bbox, b));
    }
    if (mio !== st.giroNomi) return;
    mettiNomi(cand);
  }
  function togliNomi() { st.etichette.forEach((x) => x.remove()); st.etichette = []; }
  function mettiNomi(cand) {
    togliNomi();
    const m = st.mappa, W = box.clientWidth, H = box.clientHeight, posti = [];
    const larg = { regione: 8.2, provincia: 7.4, comune: 6.6 }, alt = { regione: 22, provincia: 20, comune: 18 };
    cand.sort((a, b) => b.area - a.area);
    for (const c of cand) {
      if (!c.c) continue;
      const p = m.project(c.c);
      const w = c.nome.length * larg[c.livello] + 14, hh = alt[c.livello];
      // col contagocce acceso il nome del comune va sotto il punto meteo, così la croce resta visibile
      const giu = st.contagocce && c.livello === "comune" ? hh / 2 + 7 : 0;
      // se il posto è occupato si prova un po' sopra, sotto, a destra e a sinistra (le regioni piccole accanto alle grandi)
      const prove = [[0, 0], [0, -hh - 2], [0, hh + 2], [w * 0.55, 0], [-w * 0.55, 0], [w * 0.4, -hh - 2], [-w * 0.4, hh + 2], [w * 0.55, hh + 2], [-w * 0.55, -hh - 2], [0, -2 * hh - 4], [0, 2 * hh + 4]];
      let r = null, off = null;
      for (const [dx, dy] of prove) {
        const q = [p.x + dx - w / 2, p.y + giu + dy - hh / 2, p.x + dx + w / 2, p.y + giu + dy + hh / 2];
        if (q[2] < 0 || q[0] > W || q[3] < 0 || q[1] > H) continue;
        if (posti.some((z) => q[0] < z[2] + 2 && q[2] > z[0] - 2 && q[1] < z[3] + 2 && q[3] > z[1] - 2)) continue;
        r = q; off = [dx, dy + giu]; break;
      }
      if (!r) continue;
      posti.push(r);
      const el = h("button", `etichetta-atlante livello-${c.livello}`, c.nome);
      el.type = "button";
      el.title = c.livello === "comune" ? `${c.nome}: valore nel punto meteo del comune` : `Apri ${c.livello === "regione" ? "le province" : "i comuni"} di ${c.nome}`;
      el.addEventListener("click", (e) => { e.stopPropagation(); apri(c); });
      el.addEventListener("mousedown", (e) => e.stopPropagation());
      st.etichette.push(new ml.Marker({ element: el, anchor: "center", offset: off }).setLngLat(c.c).addTo(m));
    }
  }
  function vai(bbox, zmin, zmax) {
    const m = st.mappa, cam = m.cameraForBounds([[bbox[0], bbox[1]], [bbox[2], bbox[3]]], { padding: 30 });
    const z = Math.max(zmin, Math.min(zmax, cam ? cam.zoom : zmin));
    m.easeTo({ center: cam ? cam.center : [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2], zoom: z, duration: 700 });
  }
  function apri(c) {
    if (c.livello === "regione") { st.fuoco = { livello: "regione", cod: c.cod, bbox: c.bbox }; if (E && E.seleziona) E.seleziona(c.cod); vai(c.bbox, ZOOM_PROVINCE + 0.2, ZOOM_COMUNI - 0.3); }
    else if (c.livello === "provincia") { st.fuoco = { livello: "provincia", cod: c.cod, regione: c.regione, bbox: c.bbox }; vai(c.bbox, ZOOM_COMUNI + 0.1, 12); }
    else { st.mouse = null; clearTimeout(st.timer); vai(c.bbox, ZOOM_COMUNI + 1, 13.5); leggiValore(c.c[0], c.c[1], c.nome); }   // il valore del comune resta finché il mouse non si muove
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  // piccola mappa accanto al titolo: un clic su una regione la apre come il suo nome
  async function vaiRegione(cod) {
    const r = regioniCandidati().find((x) => x.cod === cod);
    if (r) apri(r);
  }
  if (E) {
    E.suRegione = (cod) => vaiRegione(cod);
    E.suStessaRegione = (cod) => vaiRegione(cod);
    E.mappaPrincipale = { nazionale: () => { st.fuoco = null; vediItalia(600); } };
  }
  function vediItalia(durata = 0) {
    const m = st.mappa, c = m.cameraForBounds([[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], { padding: 10 });
    if (c) m.easeTo({ ...c, zoom: Math.max(4.5, c.zoom), bearing: 0, pitch: 0, duration: durata });
  }

  // ------------------------------------------------------------------ grandezza, periodo, calcolo
  const grandezza = () => (st.cat ? st.cat.grandezze.find((g) => g.id === st.grandezza) : null);
  const scelto = (nome) => { const r = document.querySelector(`input[name=${nome}]:checked`); return r ? r.value : null; };
  function sceltaGrandezze() {
    const box_ = $("grandezze"); box_.innerHTML = "";
    let gruppo = "", ul = null;
    for (const g of st.cat.grandezze) {
      if (g.gruppo !== gruppo) { gruppo = g.gruppo; box_.appendChild(h("p", "scelta-gruppo", gruppo)); ul = h("div", "scelta-voci"); box_.appendChild(ul); }
      const l = h("label", "casella-strato"), i = h("input");
      i.type = "radio"; i.name = "grandezza"; i.value = g.id; i.checked = g.id === st.grandezza; i.dataset.collegamento = "grandezza";
      i.addEventListener("change", () => {
        if (!i.checked) return;
        st.grandezza = g.id; calcoliPossibili();
        // le soglie erano nell'unità della grandezza di prima
        if (conSoglie()) { $("soglia-min").value = ""; $("soglia-max").value = ""; soglie(); messaggio("messaggio-soglie", "Soglie tolte: la grandezza è cambiata."); }
        unitaSoglie(); cambiata();
      });
      l.append(i, ` ${g.nome} `, h("span", "aiuto-breve", `(${g.unita})`));
      ul.appendChild(l);
    }
  }
  // «Totale» solo per le grandezze che si sommano; se era scelto e non vale più si torna alla media
  function calcoliPossibili() {
    const g = grandezza(), ok = new Set(g ? g.calcoli : ["media"]);
    for (const r of document.querySelectorAll("input[name=calcolo]")) {
      r.disabled = !ok.has(r.value);
      r.closest("label").classList.toggle("spento", r.disabled);
      if (r.disabled && r.checked) document.querySelector("input[name=calcolo][value=media]").checked = true;
    }
  }
  // periodi come sul server (servizio/atlante.py, periodo): 0 = in corso, k = k periodi prima
  const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  function etichettaPeriodo(tipo, k) {
    const o = giornoDa(st.cat.oggi);
    if (tipo === "anno") return String(o.getUTCFullYear() - k);
    if (tipo === "mese") { const m = o.getUTCFullYear() * 12 + o.getUTCMonth() - k; return `${MESI[((m % 12) + 12) % 12]} ${Math.floor(m / 12)}`; }
    const lun = new Date(o); lun.setUTCDate(o.getUTCDate() - ((o.getUTCDay() + 6) % 7) - 7 * k);
    const dom = new Date(lun); dom.setUTCDate(lun.getUTCDate() + 6);
    return `${dataIt(iso(lun)).slice(0, 5)} – ${dataIt(iso(dom))}`;
  }
  const NOMI_TIPO = { settimana: ["settimana", "settimane"], mese: ["mese", "mesi"], anno: ["anno", "anni"] };
  const massimoK = () => (st.cat.periodi[st.tipo] || { massimo: 0 }).massimo;
  // il cursore va da sinistra (periodo più lontano) a destra (in corso); valori da 1 (cursore_periodo.js tratta 0 come
  // «non dato»): posizione v ↔ k = massimo + 1 − v
  const kDi = (v) => massimoK() + 1 - v, vDi = (k) => massimoK() + 1 - k;
  function testoViste(a, b) {
    if (!st.cat) return "–";
    const ka = kDi(a), kb = kDi(b), n = b - a + 1, [uno, piu_] = NOMI_TIPO[st.tipo];
    const qui = (k) => (k === 0 ? `${uno === "settimana" ? "quella" : "quello"} in corso` : `${k} ${k === 1 ? uno : piu_} fa`);
    return `${qui(ka)} a ${qui(kb)}: ${etichettaPeriodo(st.tipo, ka)} … ${etichettaPeriodo(st.tipo, kb)} (${num(n)} ${n === 1 ? "vista" : "viste"})`;
  }
  function impostaViste(da, a) {          // da, a: periodi indietro (da ≥ a)
    const vs = []; for (let v = 1; v <= massimoK() + 1; v++) vs.push(v);
    const [x, y] = st.cursore.imposta(vs, vDi(Math.min(massimoK(), da)), vDi(Math.max(0, a)));
    st.da = kDi(x); st.a = kDi(y);
    $("viste-min").textContent = etichettaPeriodo(st.tipo, massimoK());
  }
  function cambiata() {                   // una scelta cambiata: i dati mostrati non sono più quelli delle scelte
    ferma();
    if (st.dati) messaggio("messaggio-periodo", "Scelte cambiate: premi «Calcola» (o «Anima») per aggiornare la mappa.");
    st.vecchi = true;
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }

  // ------------------------------------------------------------------ dati e viste
  async function calcola(vista = "ultima") {
    const mio = ++st.giro;
    ferma();
    const calcolo = scelto("calcolo") || "media";
    messaggio("messaggio-periodo", "Calcolo i periodi…");
    $("scarica-csv").disabled = true;
    let d;
    try {
      d = await json(`/api/atlante/valori?variabile=${encodeURIComponent(st.grandezza)}&calcolo=${calcolo}&periodo=${st.tipo}&da=${st.a}&a=${st.da}`);
    } catch (e) {
      if (mio !== st.giro) return false;
      messaggio("messaggio-periodo", `Valori non disponibili (${e.message}): riprova più tardi.`, true);
      return false;
    }
    if (mio !== st.giro) return false;
    if (d.firma !== st.firma) await caricaPunti();
    st.dati = d; st.vecchi = false;
    messaggio("messaggio-periodo", "");
    mostraVista(vista === "ultima" ? d.viste.length - 1 : Math.max(0, Math.min(d.viste.length - 1, vista)));
    $("scarica-csv").disabled = !d.viste.some((x) => x.con_valore);
    return true;
  }
  function mostraVista(i) {
    const d = st.dati;
    if (!d || !d.viste.length) return;
    st.i = i;
    st.val = { ...d, ...d.viste[i], min: d.min, max: d.max, aggregazione: d.nome_calcolo, punti: d.punti };
    soglie(); unitaSoglie();
    indicizza(); estremi(); scala(); disegna(); riepilogo();
    mostraGoccia(); aggiornaCroci();
    $("vista-corrente").textContent = `Vista ${num(i + 1)} di ${num(d.viste.length)}: ${d.viste[i].etichetta}`;
    $("indietro").disabled = i <= 0; $("avanti").disabled = i >= d.viste.length - 1;
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  async function pronti() { return st.dati && !st.vecchi ? true : calcola(); }
  async function passo(dir) {
    if (!(await pronti())) return;
    const n = st.dati.viste.length;
    mostraVista(Math.max(0, Math.min(n - 1, st.i + dir)));
  }
  const secondi = () => { const v = parseFloat(String($("step").value).replace(",", ".")); return Number.isFinite(v) ? Math.min(10, Math.max(0.2, v)) : 1; };
  async function anima() {
    if (st.anima) { ferma(); return; }
    if (!(await pronti())) return;
    if (st.dati.viste.length < 2) { messaggio("messaggio-periodo", "Con un solo periodo non c'è niente da animare: allarga la scelta."); return; }
    st.anima = true;
    $("anima").textContent = "❚❚ Ferma"; $("anima").setAttribute("aria-pressed", "true");
    mostraVista(0);
    const giro = () => {
      if (!st.anima) return;
      st.timerAnima = setTimeout(() => { if (!st.anima) return; mostraVista((st.i + 1) % st.dati.viste.length); giro(); }, secondi() * 1000);
    };
    giro();
  }
  function ferma() {
    st.anima = false; clearTimeout(st.timerAnima);
    const b = $("anima"); if (b) { b.textContent = "▶ Anima"; b.setAttribute("aria-pressed", "false"); }
  }
  async function caricaPunti() {
    const j = await json("/api/atlante/punti");
    const n = j.punti.length, P = { n, istat: [], nome: [], prov: [], lat: new Float64Array(n), lon: new Float64Array(n), x: new Float64Array(n), y: new Float64Array(n), pos: new Map() };
    j.punti.forEach((r, i) => {
      P.istat.push(r[0]); P.nome.push(r[1]); P.prov.push(r[2]); P.lat[i] = r[3]; P.lon[i] = r[4];
      P.x[i] = mx(r[4]); P.y[i] = my(r[3]); P.pos.set(r[0], i);
    });
    st.punti = P; st.firma = j.firma;
    cacheCom.clear();
  }
  function riepilogo() {
    const v = st.val, dl = $("riepilogo-atlante"); dl.innerHTML = "";
    const riga = (k, t) => dl.append(h("dt", null, k), h("dd", null, t));
    const g = grandezza();
    riga("Grandezza", `${g ? g.nome : v.nome}: ${v.nome_calcolo} (${v.unita})`);
    riga("Periodo", `${v.etichetta}: dal ${dataIt(v.dal)} al ${dataIt(v.al)}, ${num(v.giorni)} giorni`);
    const parti = [];
    if (v.giorni_misurati) parti.push(`${num(v.giorni_misurati)} misurati (ERA5 corretta)`);
    if (v.giorni_previsti) parti.push(`${num(v.giorni_previsti)} con la previsione del sito dove c'è`);
    if (v.giorni_clima) parti.push(`${num(v.giorni_clima)} con il clima medio degli ultimi 10 anni${v.giorni_previsti ? " dove manca la previsione" : ""}`);
    riga("Giorni", parti.join("; ") || "–");
    riga("Punti meteo", `${num(v.con_valore)} con un valore su ${num(v.punti)}`);
    const P = st.punti, vv = st.dati.viste[st.i], i0 = v.valori.indexOf(vv.min), i1 = v.valori.indexOf(vv.max);
    const dove = (i) => (i >= 0 && P ? ` (${P.nome[i]}${P.prov[i] ? `, ${P.prov[i]}` : ""})` : "");
    if (vv.min !== null) riga("Minimo", `${num(vv.min, v.decimali)} ${v.unita}${dove(i0)}`);
    if (vv.max !== null) riga("Massimo", `${num(vv.max, v.decimali)} ${v.unita}${dove(i1)}`);
    if (conSoglie()) {
      const n_ = v.valori.filter((x) => x !== null && passa(x)).length;
      riga("Soglie", `colorate solo le zone ${testoSoglie(v.unita)}: ${num(n_)} punti meteo su ${num(v.con_valore)} con un valore`);
    }
    riga("Scala dei colori", `uguale per tutte le ${num(st.dati.viste.length)} viste: da ${num(st.lo, v.decimali)} a ${num(st.hi, v.decimali)} ${v.unita}`);
    riga("Fonte", "Open-Meteo.com (ERA5 Copernicus, ICON DWD, ICON-2I Arpae, IFS ECMWF), elaborazioni EuGEnio – CC BY 4.0");
  }
  function scaricaCsv() {
    const d = st.dati, P = st.punti;
    if (!d || !P) return;
    const cella = (x) => (x === null || x === undefined ? "" : typeof x === "number" ? String(x).replace(".", ",") : /[;"\n]/.test(x) ? `"${String(x).replace(/"/g, '""')}"` : String(x));
    const g = grandezza();
    const righe = [`${FONTE} (dati estratti il ${dataIt(iso(new Date()))})`,
      cella(`${g ? g.nome : d.nome} – ${d.nome_calcolo} (${d.unita}), un periodo per colonna (${NOMI_TIPO[d.periodo][1]})`),
      cella(`Giorni misurati / previsti / di clima medio per periodo: ${d.viste.map((x) => `${x.etichetta} ${x.giorni_misurati}/${x.giorni_previsti}/${x.giorni_clima}`).join(", ")}`),
      "", ["istat", "comune", "provincia", "lat", "lon", ...d.viste.map((x) => `${x.etichetta} (${x.dal} – ${x.al})`)].map(cella).join(";")];
    for (let i = 0; i < P.n; i++) righe.push([P.istat[i], P.nome[i], P.prov[i], P.lat[i], P.lon[i], ...d.viste.map((x) => x.valori[i])].map(cella).join(";"));
    righe.push("", cella(d.fonte), cella("Licenza dei dati: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.it), citando EuGEnio come fonte."),
      cella("Punto meteo: baricentro degli edifici delle sezioni di censimento ISTAT 2021 (CC BY 4.0). Valore vuoto = dati del periodo insufficienti."),
      cella("Confidenza 95 % / 99 %: valore non superato nel 95 % / 99 % dei giorni del periodo (percentile dei valori giornalieri)."));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + righe.join("\r\n")], { type: "text/csv;charset=utf-8" }));
    a.download = `atlante_${d.variabile}_${d.calcolo}_${d.periodo}_${d.viste[0].dal}_${d.viste[d.viste.length - 1].al}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    messaggio("messaggio-dati", "File CSV avviato: lo trovi nei download del browser.");
  }

  // ------------------------------------------------------------------ ortofoto sotto (fonte migliore nel punto)
  const orto = { fonti: [], fonte: null, contesto: null, giro: 0 };
  const primoSopra = (m) => { const l = m.getStyle().layers.find((x) => !["sfondo", "contesto", "ortofoto"].includes(x.id)); return l ? l.id : undefined; };
  const primoConfine = (m) => { const l = m.getStyle().layers.find((x) => x.id.startsWith("confini-")); return l ? l.id : undefined; };
  const sorgenteOrto = (f) => ({ type: "raster", tiles: [location.origin + f.tessere], tileSize: 256, minzoom: f.zoom[0], maxzoom: f.zoom[1],
    ...(Array.isArray(f.riquadro) && f.riquadro.length === 4 ? { bounds: f.riquadro } : {}), attribution: f.citazione });
  const citOrto = (f) => (window.EUGENIO_ORTOFOTO_ANNI && st.mappa ? window.EUGENIO_ORTOFOTO_ANNI.citazione(f, st.mappa) : f.citazione);
  async function ortofoto(m) {
    try {
      const r = await fetch("/api/ortofoto/fonti");
      if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) throw new Error(String(r.status));
      orto.fonti = ((await r.json()).fonti || []).filter((f) => f && f.tessere && Array.isArray(f.zoom) && !f.pmtiles);
    } catch { orto.fonti = []; attribuzioneOrto(); return; }
    orto.contesto = orto.fonti.find((f) => f.id === CONTESTO) || null;
    if (orto.contesto) {
      m.addSource("contesto", sorgenteOrto(orto.contesto));
      m.addLayer({ id: "contesto", type: "raster", source: "contesto", layout: { visibility: acceso("strato-ortofoto") ? "visible" : "none" }, paint: { "raster-opacity": 0.95 } }, primoSopra(m));
    }
    m.on("moveend", () => { if (acceso("strato-ortofoto")) sceltaOrto(); });
    if (window.EUGENIO_ORTOFOTO_ANNI) window.EUGENIO_ORTOFOTO_ANNI.segui(m, "ortofoto", () => attribuzioneOrto());
    if (acceso("strato-ortofoto")) await sceltaOrto();
    attribuzioneOrto();
  }
  async function sceltaOrto() {
    const m = st.mappa, mio = ++orto.giro, c = m.getCenter();
    let qui;
    try { qui = C.fontiNelPunto ? await C.fontiNelPunto(orto.fonti, c.lng, c.lat) : orto.fonti; } catch { qui = orto.fonti; }
    if (mio !== orto.giro) return;
    const f = qui.find((x) => x.id !== CONTESTO) || null;
    if ((f ? f.id : "") === (orto.fonte ? orto.fonte.id : "") && (!f || m.getSource("ortofoto"))) { attribuzioneOrto(); return; }
    if (m.getLayer("ortofoto")) m.removeLayer("ortofoto");
    if (m.getSource("ortofoto")) m.removeSource("ortofoto");
    orto.fonte = f;
    if (f) {
      m.addSource("ortofoto", sorgenteOrto(f));
      m.addLayer({ id: "ortofoto", type: "raster", source: "ortofoto", layout: { visibility: acceso("strato-ortofoto") ? "visible" : "none" } }, primoSopra(m));
    }
    attribuzioneOrto();
  }
  function attribuzioneOrto() {
    const a = $("attribuzione-ortofoto");
    a.innerHTML = "";
    if (!acceso("strato-ortofoto")) return;
    if (!orto.fonti.length) { a.textContent = "Il servizio delle ortofoto non risponde: restano i colori, i confini e gli altri livelli."; return; }
    const f = orto.fonte, z = st.mappa ? st.mappa.getZoom() : 0, parti = [];
    if (f) parti.push([`Ortofoto: ${citOrto(f)} – licenza `, f.licenza, f.scheda, f.zoom[0] > z ? ` (si vede dallo zoom ${f.zoom[0]}: avvicinati)` : ""]);
    if (orto.contesto) parti.push([`${f ? "Da lontano, contesto" : "Contesto"}: ${orto.contesto.citazione} – licenza `, orto.contesto.licenza, orto.contesto.scheda, ""]);
    parti.forEach(([t, lic, url, dopo], i) => { if (i) a.append(" "); a.append(t); const l = h("a", null, lic); if (url) l.href = url; a.append(l, `${dopo}.`); });
  }
  function livelli() {
    const m = st.mappa;
    for (const id of ["contesto", "ortofoto"]) if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", acceso("strato-ortofoto") ? "visible" : "none");
    if (acceso("strato-ortofoto") && orto.fonti.length) sceltaOrto();
    for (const l of m.getStyle().layers) if (l.id.startsWith("confini-")) m.setLayoutProperty(l.id, "visibility", acceso("strato-confini") ? "visible" : "none");
    attribuzioneOrto();
    aggiornaNomi();
  }

  // ------------------------------------------------------------------ immagine scaricata
  function opzioniImmagine() {
    const v = st.val, righe = [];
    if (acceso("strato-ortofoto") && orto.fonte && !orto.fonte.copia) return `«${orto.fonte.nome}» è solo in consultazione dal vivo: per scaricare l'immagine spegni la casella «Ortofoto».`;
    if (v) {
      const g = grandezza();
      righe.push(`${g ? g.nome : v.nome} – ${v.aggregazione}, ${v.unita}, ${v.etichetta} (dal ${dataIt(v.dal)} al ${dataIt(v.al)}): colori da ${num(st.lo, v.decimali)} (chiaro${SCALE_DI_VAR() === "temperatura" ? ", blu" : ""}) a ${num(st.hi, v.decimali)} (scuro${SCALE_DI_VAR() === "temperatura" ? ", rosso" : ""}); opacità ${$("opacita").value} %.`);
      righe.push(`Giorni: ${v.giorni_misurati} misurati, ${v.giorni_previsti} previsti, ${v.giorni_clima} di clima medio. ${st.mappa.getZoom() >= ZOOM_INTERP ? "Valori interpolati tra i punti meteo (1/d²)." : "Ogni zona ha il valore del punto meteo più vicino."}`);
      if (conSoglie()) righe.push(`Soglie: colorate solo le zone ${testoSoglie(v.unita)}.`);
      righe.push(v.fonte);
    }
    if (acceso("strato-ortofoto") && orto.fonte) righe.push(`Ortofoto: ${citOrto(orto.fonte)} – licenza ${orto.fonte.licenza} (${orto.fonte.scheda}).`);
    else if (acceso("strato-ortofoto") && orto.contesto) righe.push(`Contesto: ${orto.contesto.citazione} – licenza ${orto.contesto.licenza} (${orto.contesto.scheda}).`);
    if (st.strati) righe.push(...st.strati.righe());
    righe.push(`${C.ATTRIBUZIONE}. Mappa: MapLibre GL JS (BSD-3).`);
    return { titolo: `Atlante meteo dettagliato${v ? ` – ${v.nome}, ${v.aggregazione}, ${v.etichetta}` : ""}`, righe, nome: `atlante_${v ? `${v.variabile}_${v.calcolo}_${v.dal}_${v.al}` : "meteo"}` };
  }

  // ------------------------------------------------------------------ avvio
  async function avvio() {
    const lat0 = Number(new URLSearchParams(location.search).get("lat")), lon0 = Number(new URLSearchParams(location.search).get("lon"));
    const z0 = Number(new URLSearchParams(location.search).get("z"));
    const conVista = Number.isFinite(lat0) && Number.isFinite(lon0) && lat0 && lon0;
    const m = new ml.Map({ container: box, ...(conVista ? { center: [lon0, lat0], zoom: Number.isFinite(z0) && z0 ? z0 : 9 } : { bounds: [[C.ITALIA[0], C.ITALIA[1]], [C.ITALIA[2], C.ITALIA[3]]], fitBoundsOptions: { padding: 10 } }),
      maxZoom: 19, minZoom: 4, attributionControl: false, dragRotate: false, pitchWithRotate: false, touchPitch: false,
      canvasContextAttributes: { preserveDrawingBuffer: true },
      style: { version: 8, sources: {}, layers: [{ id: "sfondo", type: "background", paint: { "background-color": colore("--carta") } }] } });
    st.mappa = m;
    m.touchZoomRotate.disableRotation();
    m.addControl(new ml.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new ml.ScaleControl({ unit: "metric" }), "bottom-left");
    m.addControl(new ml.AttributionControl({ compact: true }), "bottom-right");
    await new Promise((ok) => m.on("load", ok));
    if (!conVista) { m.resize(); vediItalia(0); }
    box.querySelectorAll(".maplibregl-compact-show").forEach((x) => x.classList.remove("maplibregl-compact-show"));
    document.addEventListener("eugenio:ridimensiona", () => { m.resize(); disegna(); aggiornaNomi(); });
    document.addEventListener("eugenio:aspetto", () => m.setPaintProperty("sfondo", "background-color", colore("--carta")));
    if (window.EUGENIO_RIGHELLO) st.righello = window.EUGENIO_RIGHELLO.aggiungi(m, { dove: $("posto-righello") });
    try { await C.aggiungi(m, { clic: false }); } catch { messaggio("messaggio-mappa", "Confini non disponibili."); }
    try { st.regioni = await C.regioniItalia(); } catch { st.regioni = null; }
    m.addSource("atlante", { type: "image", url: vuota(), coordinates: angoli(0.4, 0.3, 0.41, 0.31) });
    m.addLayer({ id: "atlante", type: "raster", source: "atlante", paint: { "raster-opacity": 0.4, "raster-fade-duration": 0, "raster-resampling": "linear" } }, primoConfine(m));
    iconaCroce(m);
    m.addSource("punti-meteo", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    m.addLayer({ id: "punti-meteo", type: "symbol", source: "punti-meteo",
      layout: { visibility: "none", "icon-image": "croce-punto", "icon-allow-overlap": false, "icon-ignore-placement": false, "icon-padding": 3 } });
    if (window.EUGENIO_STRATI) {
      try { st.strati = await window.EUGENIO_STRATI.aggiungi(m, { caselle: $("caselle-strati"), legenda: $("legenda-strati"), sotto: () => primoConfine(m) }); } catch { /* strati non disponibili */ }
    }
    await ortofoto(m);
    for (const id of ["strato-ortofoto", "strato-confini", "strato-nomi"]) $(id).addEventListener("change", livelli);
    $("opacita").addEventListener("input", opacita);
    opacita();
    m.on("moveend", () => { disegna(); aggiornaNomi(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); });
    m.on("zoom", () => { $("avviso-interpolazione").hidden = !(st.val && m.getZoom() >= ZOOM_INTERP); });
    // valore sotto il mouse: sul contenitore della mappa, così vale anche sopra i nomi; dopo uno zoom o uno spostamento
    // con il mouse fermo si rilegge nello stesso punto dello schermo
    const sosta = () => {
      clearTimeout(st.timer);
      if (!st.mouse) return;
      st.timer = setTimeout(() => { const ll = m.unproject(st.mouse); leggiValore(ll.lng, ll.lat); }, SOSTA);
    };
    box.addEventListener("mousemove", (e) => {
      const r = box.getBoundingClientRect();
      st.mouse = [e.clientX - r.left, e.clientY - r.top];
      sosta();
    });
    box.addEventListener("mouseleave", () => { st.mouse = null; clearTimeout(st.timer); });
    m.on("moveend", sosta);
    if (window.EUGENIO_ESPORTA) window.EUGENIO_ESPORTA.pulsanti($("scarica-mappa"), m, opzioniImmagine, $("messaggio-mappa"));
    $("scarica-csv").addEventListener("click", scaricaCsv);
    for (const id of ["soglia-min", "soglia-max"]) {
      $(id).addEventListener("input", () => { clearTimeout(st.timerSoglie); st.timerSoglie = setTimeout(applicaSoglie, 300); });
      $(id).addEventListener("change", applicaSoglie);
    }
    $("contagocce").addEventListener("click", () => contagocce());
    $("scarica-goccia").addEventListener("click", scaricaGoccia);
    m.on("click", (e) => { if (st.contagocce) goccia(e.lngLat.lng, e.lngLat.lat); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && st.contagocce) contagocce(false); });
    $("soglie-via").addEventListener("click", () => { $("soglia-min").value = ""; $("soglia-max").value = ""; applicaSoglie(); });

    // catalogo, punti, cursore
    try {
      st.cat = await json("/api/atlante/catalogo");
      await caricaPunti();
    } catch (e) {
      messaggio("messaggio-periodo", `L'atlante non è disponibile su questo server (${e.message}): riprova più tardi.`, true);
      $("riepilogo-atlante").innerHTML = "<dt>Stato</dt><dd>dati non disponibili</dd>";
      aggiornaNomi();
      return;
    }
    const qs = new URLSearchParams(location.search);
    const g0 = qs.get("grandezza");
    if (g0 && st.cat.grandezze.some((x) => x.id === g0)) st.grandezza = g0;
    sceltaGrandezze();
    calcoliPossibili();
    st.tipo = scelto("periodo") || "mese";
    if (qs.get("periodo") && st.cat.periodi[qs.get("periodo")]) { st.tipo = qs.get("periodo"); document.querySelector(`input[name=periodo][value=${st.tipo}]`).checked = true; }
    if (qs.get("calcolo")) { const r = document.querySelector(`input[name=calcolo][value="${qs.get("calcolo").replace(/\W/g, "")}"]`); if (r && !r.disabled) r.checked = true; }
    st.cursore = window.EUGENIO_PERIODO.crea({ inizio: $("vista-da"), fine: $("vista-a"), doppio: $("cursore-doppio"),
      etichetta: $("viste-scelte"), testo: testoViste,
      cambia: (a, b, finale) => {
        // al più max_viste periodi: l'indicatore fermo segue quello che si muove
        if (b - a + 1 > st.cat.max_viste) {
          if (kDi(a) !== st.da) b = a + st.cat.max_viste - 1; else a = b - st.cat.max_viste + 1;
          impostaViste(kDi(a), kDi(b));
        } else { st.da = kDi(a); st.a = kDi(b); }
        if (finale) cambiata();
      } });
    // (08/12/2026, Paolo) in partenza le viste finiscono sull'ultimo periodo con i dati di tutti i punti
    // (catalogo: periodi[tipo].ultimo_completo, dati completi fino a completo_fino); quanti periodi: 12 settimane,
    // 12 mesi, 10 anni
    const QUANTI = { settimana: 12, mese: 12, anno: 10 };
    const predefiniti = (tipo) => {
      const a = (st.cat.periodi[tipo] || {}).ultimo_completo ?? 1;
      return [a + QUANTI[tipo] - 1, a];
    };
    if (st.cat.completo_fino) $("completo-fino").textContent = `Dati di tutti i punti meteo fino al ${dataIt(st.cat.completo_fino)}: i periodi dopo sono in parte da previsioni e clima medio o senza dati in alcune zone.`;
    const daQ = parseInt(qs.get("da"), 10), aQ = parseInt(qs.get("a"), 10);
    const [da0, a0] = predefiniti(st.tipo);
    impostaViste(Number.isFinite(daQ) ? daQ : da0, Number.isFinite(aQ) ? aQ : a0);
    for (const r of document.querySelectorAll("input[name=periodo]")) r.addEventListener("change", () => {
      if (!r.checked) return;
      st.tipo = r.value; impostaViste(...predefiniti(st.tipo)); cambiata();
    });
    for (const r of document.querySelectorAll("input[name=calcolo]")) r.addEventListener("change", () => { if (r.checked) cambiata(); });
    $("calcola").addEventListener("click", () => calcola());
    $("avanti").addEventListener("click", () => passo(1));
    $("indietro").addEventListener("click", () => passo(-1));
    $("anima").addEventListener("click", anima);
    aggiornaNomi();
    if (qs.get("sotto") !== null) $("soglia-min").value = qs.get("sotto");
    if (qs.get("sopra") !== null) $("soglia-max").value = qs.get("sopra");
    soglie(); unitaSoglie();
    const vQ = parseInt(qs.get("vista"), 10);
    st.pronto = true;
    await calcola(Number.isFinite(vQ) ? vQ - 1 : "ultima");
    const gQ = qs.get("goccia");
    if (gQ && st.punti && st.punti.pos.has(gQ)) { const i = st.punti.pos.get(gQ); goccia(st.punti.lon[i], st.punti.lat[i]); }
  }

  // collegamento a questa simulazione: grandezza, periodo, calcolo, step, caselle e opacità sono controlli data-collegamento;
  // qui i periodi scelti (da, a: periodi indietro), la vista mostrata e la zona della mappa
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi: ["da", "a", "vista", "goccia", "lat", "lon", "z"], principali: ["da", "a"],
    leggi: () => {
      if (!st.pronto) return null;
      const m = st.mappa, c = m.getCenter(), italia = m.getZoom() < ZOOM_PROVINCE && !st.fuoco;
      return { da: st.da, a: st.a, vista: st.dati && !st.vecchi ? st.i + 1 : null, goccia: st.goccia && st.punti ? st.punti.istat[st.goccia.i] : null,
        lat: italia ? null : c.lat.toFixed(4), lon: italia ? null : c.lng.toFixed(4), z: italia ? null : m.getZoom().toFixed(1) };
    },
    applica: async () => { /* già letti all'avvio, prima del primo calcolo */ },
    pronto: () => st.pronto,
  });

  // per le prove
  window.EUGENIO_ATLANTE = { stato: st, disegna, stima: (lon, lat, interp) => stima(mx(lon), my(lat), interp, DIST_MAX / (MONDO * Math.cos(lat * Math.PI / 180))),
    leggiValore, aggiornaNomi, calcola, mostraVista };
  avvio().catch((e) => messaggio("messaggio-mappa", `La mappa non si è aperta: ${e.message}`, true));
})();
