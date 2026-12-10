"use strict";
// Statistiche › «Carichi elettrici» (carichi.html, 20/11/2026, richiesta di Paolo; sperimentale).
// Pagina a tutta larghezza, senza mappa grande. (22/11/2026 b, Paolo) Sotto il titolo la pagina è divisa in due metà
// (divisore.js; dal 10/12/2026 senza barre proprie, la pagina scorre tutta insieme) con le stesse scelte e gli stessi grafici, per confrontare due zone
// o due periodi: creaLato(0) e creaLato(1); la metà destra la copia copiaMeta() dalla sinistra (identificativi «-2»).
// Zona: casella a discesa di ogni metà (Italia e le sette zone) o piccola mappa accanto al titolo, una sola (zone al posto
// delle regioni; dati/mappa/zone.json, costruito da costruisci_zone.py): il clic su una zona la sceglie in tutte e due le
// metà, un secondo clic torna all'Italia; le zone delle due metà sono evidenziate con due stili spiegati sotto la mappa.
// Periodo: due date (predefinito gli ultimi 12 mesi), «Ultimi 12 mesi», anno intero (menu e «‹ ›»); casella «Quarti
// d'ora» (senza: ore, media dei quattro quarti d'ora).
// Grafici (SVG disegnato a ogni vista, con percorsi aggregati per pixel: decine di migliaia di quarti d'ora restano
// leggeri):
//   1. profilo giornaliero: per ogni quarto d'ora (o ora) del giorno minimo, media e massimo della potenza richiesta;
//   2. curva di durata: le potenze del periodo dalla più alta alla più bassa;
//   3. potenza per fonte in MW, aree impilate per quarto d'ora (o ora), solo Italia (Terna non pubblica la produzione per
//      zona), con le caselle per accendere e spegnere le fonti (22/11/2026);
//   4. fonti: barre al 100 % per quarto d'ora (o ora), solo Italia; le fonti spente restano al loro posto, color sfondo.
// I grafici 3 e 4 hanno la stessa vista (gruppo st.finestra): pulsanti «Ieri» … «Ultimo anno», «Tutto il periodo» e
// cursore «Sposta di un mese» sopra il grafico 3 (22/11/2026, richiesta di Paolo), su tutto l'archivio (22/11/2026 b):
// quando la finestra esce dal periodo, il periodo si sposta. I tratti senza dati sono tratteggiati («dati mancanti»).
// Ogni grafico si ingrandisce con la rotella e si sposta trascinando (asse orizzontale) nella pagina e nel riquadro
// grande di grafici.js (svg.__zoomProprio: grafici.js gli passa rotella, tasti e «Vista iniziale").
// Dati: dati/carichi/indice.json, carico_AAAA-MM.json, fonti_AAAA-MM.json (fase 15, elettricita/carichi.py, costruiti
// dal worker con i dati di Terna). Decisione di Paolo (20/11/2026): i dati non si scaricano.
// (10/12/2026, richiesta di Paolo) Intensità di carbonio oraria (g CO2/kWh) della produzione e del consumo della zona
// (grafico 5, stessa finestra dei grafici delle fonti, con le medie del periodo) e schema dei flussi fisici tra le zone e
// alle frontiere nell'ora scelta (frecce SVG sulle zone di dati/mappa/zone.json, spessore proporzionale ai MW, zone
// colorate con l'intensità del consumo): dati/carichi/intensita_AAAA-MM.json (fase 15, elettricita/intensita.py, A75 e
// A11 della ENTSO-E e fattori ISPRA). L'ora segue il puntatore sul grafico 5 (un clic la fissa) o il cursore «Ora» e
// sta nell'indirizzo (ora=AAAA-MM-GGTHH, ora italiana; ora2 per la metà destra) solo se scelta.
// Le scelte stanno nell'indirizzo: ?zona=NORD&da=AAAA-MM-GG&a=AAAA-MM-GG&passo=60&finestra=AAAA-MM-GG_AAAA-MM-GG&spente=fv,eol
// e per la metà destra gli stessi con «2» (zona2, da2, …) (history.replaceState; finestra e spente dal 22/11/2026, solo se
// diverse dal predefinito); il riquadro
// «Collegamento a questa simulazione» in fondo alla pagina lo mostra e lo copia (collegamento.js).
// (21/11/2026, Paolo) all'apertura: ultimi 12 mesi che finiscono all'ultimo giorno con i dati, già scritti nelle caselle
// Dal/al, e quarti d'ora accesi. I valori predefiniti non vanno nell'indirizzo (Italia = niente zona, quarti d'ora =
// niente passo; passo=15 dei collegamenti già salvati vale ancora). Senza dati restano solo il titolo e il messaggio.
(function () {
  const $ = (id) => document.getElementById(id);
  const G = window.EUGENIO_GRAFICI, E = window.EUGENIO;
  const V = (document.currentScript && /[?&]v=([\w-]+)/.exec(document.currentScript.src) || [])[1] || "";
  const conV = (u) => (V ? `${u}?v=${V}` : u);
  const CARTELLA = "dati/carichi/";
  const NS = "http://www.w3.org/2000/svg";
  const ORA = 3600000, GIORNO = 86400000, Q = 900000;
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  function s(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if ((k === "fill" || k === "stroke") && typeof v === "string" && v.startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    }
    if (parent) parent.appendChild(e);
    return e;
  }
  // numeri all'italiana, sempre con il punto delle migliaia (anche a 4 cifre: 4.063): modulo comune numeri.js
  const num = (v, d = 0) => EUGENIO_NUMERI.formato(v, d);
  const MW = (v) => `${num(v)} MW`;
  const pc = (v) => `${num(v, v < 10 ? 1 : 0)} %`;
  const limita = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
  const COLORE_ZONA = { NORD: "03", CNOR: "09", CSUD: "12", SUD: "16", CALA: "18", SICI: "19", SARD: "20" };

  // dati comuni alle due metà (indice, mesi, file già letti); ogni metà ha il suo stato (creaLato)
  const D = { ix: null, mesi: [], file: new Map(), lati: [], pronto: false, percorsi: null };
  // dati non disponibili: via comandi, piccola mappa e metà (titoli senza grafici), resta il messaggio
  function senzaDati(t) {
    const m = $("stato-carichi"); m.textContent = t; m.classList.add("errore");
    const meta = $("carichi-meta");
    if (meta) meta.after(m);
    document.querySelectorAll(".comandi-carichi, .carichi-sezione, #minimappa-zone, .minimappa-con-legenda, #carichi-meta, .carichi-riga-meta").forEach((e) => { e.hidden = true; });
  }

  // ------------------------------------------------------------------ tempo (ora italiana)
  // fuso di un istante (minuti dall'UTC) dai cambi d'ora scritti nell'indice; fuori dai mesi, con Intl
  const fmtFuso = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Rome", hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  function fusoIntl(ms) {
    const p = Object.fromEntries(fmtFuso.formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
    return Math.round((Date.UTC(+p.year, p.month - 1, +p.day, +p.hour, +p.minute) - Math.floor(ms / 60000) * 60000) / 60000);
  }
  function fuso(ms) {
    const M = D.mesi;
    let lo = 0, hi = M.length - 1;
    if (!M.length || ms < M[0].t0 || ms >= M[hi].t0 + M[hi].n * Q) return fusoIntl(ms);
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (M[m].t0 <= ms) lo = m; else hi = m - 1; }
    const i = Math.floor((ms - M[lo].t0) / Q);
    let off = M[lo].ora_legale[0][1];
    for (const [k, o] of M[lo].ora_legale) if (k <= i) off = o;
    return off;
  }
  const locale = (ms) => new Date(ms + fuso(ms) * 60000);          // campi UTC = ora italiana
  const due = (n) => String(n).padStart(2, "0");
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const dataIso = (ms) => { const d = locale(ms); return `${d.getUTCFullYear()}-${due(d.getUTCMonth() + 1)}-${due(d.getUTCDate())}`; };
  const dataBreve = (ms) => { const d = locale(ms); return `${d.getUTCDate()} ${MESI[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const oraBreve = (ms) => { const d = locale(ms); return `${due(d.getUTCHours())}:${due(d.getUTCMinutes())}`; };
  // mezzanotte italiana del giorno AAAA-MM-GG, in ms UTC
  function mezzanotte(iso) {
    const [y, m, d] = iso.split("-").map(Number), g = Date.UTC(y, m - 1, d);
    let t = g - 60 * 60000;
    t = g - fuso(t) * 60000;
    return g - fuso(t) * 60000;
  }
  const giornoDopo = (iso) => { const [y, m, d] = iso.split("-").map(Number); const x = new Date(Date.UTC(y, m - 1, d + 1)); return x.toISOString().slice(0, 10); };

  // ------------------------------------------------------------------ dati
  async function json(u) { const r = await fetch(conV(CARTELLA + u)); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); }
  function file(nome) { if (!D.file.has(nome)) D.file.set(nome, json(nome).catch((e) => { D.file.delete(nome); throw e; })); return D.file.get(nome); }
  // ------------------------------------------------------------------ grafici con zoom proprio (asse orizzontale)
  // grafico(box, cfg): cfg.dominio() → [x0, x1]; cfg.disegna(g, v) disegna il contenuto della vista v = { x0, x1, X, Xi,
  // area, W, H }; cfg.punto(x, v) → { titolo, righe, segni: [[xSvg, ySvg, colore]] } per il suggerimento; cfg.legenda(dest).
  // La vista è comune alla pagina e al riquadro: ogni cambio ridisegna tutte le copie del grafico.
  const sugg = h("div", "grafico-suggerimento");
  sugg.setAttribute("aria-hidden", "true");
  function mostraSugg(svg, p, cx, cy) {
    const casa = svg.closest("dialog") || document.body;
    if (sugg.parentNode !== casa) casa.appendChild(sugg);
    sugg.innerHTML = "";
    sugg.appendChild(h("b", null, p.titolo));
    for (const [c, t] of p.righe) { const d = h("div"), q = h("i"); if (c) q.style.background = c; else q.className = "vuoto"; d.append(q, t); sugg.appendChild(d); }
    sugg.style.display = "block";
    const w = sugg.offsetWidth, hh = sugg.offsetHeight;
    let x = cx + 14, y = cy + 14;
    if (x + w > innerWidth - 4) x = cx - 14 - w;
    if (y + hh > innerHeight - 4) y = cy - 14 - hh;
    sugg.style.left = `${Math.max(4, x)}px`; sugg.style.top = `${Math.max(4, y)}px`;
  }
  const nascondiSugg = () => { sugg.style.display = "none"; document.querySelectorAll(".carichi-cursore").forEach((g) => g.replaceChildren()); };
  addEventListener("scroll", nascondiSugg, { passive: true, capture: true });

  // cfg.gruppo = { vista, grafici: [], suCambio() }: grafici con la stessa vista (i due delle fonti, 22/11/2026): zoom,
  // trascinamento, tasti e doppio clic in uno spostano anche gli altri; suCambio() dopo ogni cambio della vista.
  // (10/12/2026, 12:57, Paolo) «stessa vista nell'altra metà»: zoom e posizione del grafico `chiave` della metà `da` nel
  // grafico corrispondente dell'altra metà, senza cambiarne il periodo. Profilo (ore del giorno): stessa vista. Curva di
  // durata: stessa parte del dominio (le due metà possono avere periodi lunghi in modo diverso). Grafici nel tempo: stesso
  // scostamento dall'inizio del periodo e stessa durata (gli stessi giorni di un altro anno o mese, se i periodi partono
  // dallo stesso giorno). Vista intera → vista intera.
  function propagaVista(da, chiave) {
    const verso = D.lati.find((L) => L !== da);
    const a = da.grafici[chiave], b = verso && verso.grafici[chiave];
    if (!a || !b) return;
    const v = a.vista;
    if (!v) { b.reset(); return; }
    const [d0, d1] = a.dominio(), [e0, e1] = b.dominio();
    if (chiave === "profilo") b.imposta(v[0], v[1]);
    else if (chiave === "durata") { const f = (e1 - e0) / (d1 - d0); b.imposta(e0 + (v[0] - d0) * f, e0 + (v[1] - d0) * f); }
    else b.imposta(e0 + (v[0] - d0), e0 + (v[1] - d0));
  }

  function grafico(box, cfg) {
    const gr = { cfg, copie: new Set(), lato: cfg.lato, propaga: cfg.propaga };
    const gruppo = cfg.gruppo || null;
    let propria = null;
    Object.defineProperty(gr, "vista", { get: () => (gruppo ? gruppo.vista : propria), set: (x) => { if (gruppo) gruppo.vista = x; else propria = x; } });
    if (gruppo) gruppo.grafici.push(gr);
    gr.dominio = () => cfg.dominio();
    gr.reset = () => { gr.vista = null; aggiorna(); };
    function vista() { const d = gr.dominio(); return gr.vista || d; }
    function imposta(a, b) {
      const [d0, d1] = gr.dominio(), min = cfg.minimo ? cfg.minimo() : (d1 - d0) / 2000;
      let w = limita(b - a, min, d1 - d0);
      let x0 = limita(a, d0, d1 - w);
      gr.vista = Math.abs(w - (d1 - d0)) < 1e-9 && x0 === d0 ? null : [x0, x0 + w];
      aggiorna();
    }
    gr.aggiornaCopie = () => { for (const c of [...gr.copie]) { if (!c.svg.isConnected) gr.copie.delete(c); else c.disegna(); } };
    function aggiorna() {
      for (const g of gruppo ? gruppo.grafici : [gr]) g.aggiornaCopie();
      if (gruppo && gruppo.suCambio) gruppo.suCambio();
    }
    gr.imposta = imposta;
    gr.zoom = (f, xData) => { const [a, b] = vista(); const x = xData === undefined ? (a + b) / 2 : xData; imposta(x - (x - a) / f, x + (b - x) / f); };
    gr.monta = (dest, mis) => {
      // (10/12/2026, 12:57, Paolo) pulsante che porta zoom e posizione nel grafico affiancato dell'altra metà (solo nella
      // pagina e solo con due metà affiancate: col telefono è nascosto dal CSS)
      if (gr.propaga && !(mis && mis.riquadro)) {
        const sx = !gr.lato;
        const b = h("button", "grafico-propaga");
        b.type = "button";
        b.textContent = sx ? "→" : "←";
        const t = `Stessa vista nel grafico ${sx ? "a destra" : "a sinistra"}: zoom e posizione, senza cambiare il periodo dell'altra metà`;
        b.title = t; b.setAttribute("aria-label", t);
        b.addEventListener("click", gr.propaga);
        dest.prepend(b);
      }
      const W = Math.max(280, (mis && mis.larghezza) || box.clientWidth || 720);
      const H = mis && mis.riquadro ? mis.altezza : Math.round(limita(W * 0.4, 230, 340));
      const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": cfg.titolo(), class: "zoom-proprio", tabindex: "0" }, dest);
      const sx = W < 480 ? 48 : 60, dx = 10, su = 18, gi = 26, area = [sx, su, W - dx, H - gi];
      const id = `taglio-${Math.random().toString(36).slice(2, 9)}`;
      s("rect", { x: area[0], y: area[1] - 2, width: area[2] - area[0], height: area[3] - area[1] + 2 }, s("clipPath", { id }, s("defs", {}, svg)));
      const fondo = s("g", {}, svg), corpo = s("g", { "clip-path": `url(#${id})` }, svg), assi = s("g", {}, svg), cursore = s("g", { class: "carichi-cursore" }, svg);
      const copia = { svg, cursore };
      let vs = null;
      copia.disegna = () => {
        const [x0, x1] = vista();
        const X = (x) => area[0] + (x - x0) / (x1 - x0) * (area[2] - area[0]);
        const Xi = (px) => x0 + (px - area[0]) / (area[2] - area[0]) * (x1 - x0);
        vs = { x0, x1, X, Xi, area, W, H, fondo, corpo, assi, zoom: !!gr.vista };
        fondo.replaceChildren(); corpo.replaceChildren(); assi.replaceChildren(); cursore.replaceChildren();
        cfg.disegna(vs);
        svg.classList.toggle("ingrandito", !!gr.vista);
      };
      gr.copie.add(copia);
      copia.disegna();
      if (cfg.legenda) cfg.legenda(dest);
      // ---- coordinate
      const pxSvg = (e) => { const m = svg.getScreenCTM(); if (!m) return null; const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse()); return p; };
      const pxPerUnita = () => { const r = svg.getBoundingClientRect(); return r.width / W; };
      // ---- suggerimento
      let attivo = null;
      function accendi(xData, cx, cy) {
        const p = cfg.punto(xData, vs);
        cursore.replaceChildren();
        if (!p) { sugg.style.display = "none"; attivo = null; return; }
        attivo = xData;
        const xs = vs.X(p.x !== undefined ? p.x : xData);
        s("line", { class: "guida", x1: xs, x2: xs, y1: area[1], y2: area[3] }, cursore);
        const k = 1 / (pxPerUnita() || 1);
        for (const [x, y, c] of p.segni || []) s("circle", { cx: vs.X(x), cy: y, r: 4.5 * k, fill: c || "var(--inchiostro)", stroke: "var(--foglio)", "stroke-width": 1.5 * k }, cursore);
        if (cx === undefined) { const r = svg.getBoundingClientRect(); cx = r.left + xs * pxPerUnita(); cy = r.top + area[1] * pxPerUnita(); }
        mostraSugg(svg, p, cx, cy);
      }
      // ---- rotella, trascinamento, pizzico, doppio clic
      svg.addEventListener("wheel", (e) => {
        const p = pxSvg(e); if (!p) return;
        e.preventDefault(); e.stopPropagation();
        const d = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1);
        nascondiSugg();
        gr.zoom(Math.exp(-d * 0.0015), vs.Xi(limita(p.x, area[0], area[2])));
      }, { passive: false });
      const dita = new Map();
      let inizio = null;
      const avvia = () => {
        const q = [...dita.values()], v = vista();
        if (q.length === 1) inizio = { v, x: q[0].x, mosso: false };
        else if (q.length >= 2) inizio = { v, d: Math.abs(q[0].x - q[1].x) || 1, c: (q[0].x + q[1].x) / 2, mosso: true };
      };
      svg.addEventListener("pointerdown", (e) => {
        if (e.pointerType === "mouse" && e.button !== 0) return;
        e.stopPropagation();
        dita.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (e.pointerType !== "touch" || dita.size > 1) try { svg.setPointerCapture(e.pointerId); } catch (err) { /* già rilasciato */ }
        avvia();
      });
      svg.addEventListener("pointermove", (e) => {
        if (dita.has(e.pointerId) && inizio) {
          dita.set(e.pointerId, { x: e.clientX, y: e.clientY });
          const q = [...dita.values()], u = pxPerUnita(), [a, b] = inizio.v, scala = (b - a) / ((area[2] - area[0]) * u);
          if (q.length === 1) {
            const dxp = e.clientX - inizio.x;
            if (!inizio.mosso && Math.abs(dxp) < 4) return;
            inizio.mosso = true; svg.classList.add("trascina"); nascondiSugg();
            imposta(a - dxp * scala, b - dxp * scala);
          } else if (q.length >= 2) {
            const d = Math.abs(q[0].x - q[1].x) || 1, r = svg.getBoundingClientRect();
            const xc = a + ((inizio.c - r.left) / u - area[0]) * (b - a) / (area[2] - area[0]);
            const f = d / inizio.d; nascondiSugg();
            imposta(xc - (xc - a) / f, xc + (b - xc) / f);
          }
          return;
        }
        if (e.pointerType === "touch") return;
        const p = pxSvg(e);
        if (!p || p.x < area[0] - 4 || p.x > area[2] + 4 || p.y < area[1] - 8 || p.y > area[3] + 8) { if (attivo !== null) { nascondiSugg(); attivo = null; } return; }
        accendi(vs.Xi(limita(p.x, area[0], area[2])), e.clientX, e.clientY);
      });
      const fine = (e) => {
        if (!dita.has(e.pointerId)) return;
        const tocco = inizio && !inizio.mosso && dita.size === 1;
        dita.delete(e.pointerId); svg.classList.remove("trascina");
        if (tocco) { const p = pxSvg(e); if (p && p.x >= area[0] && p.x <= area[2]) accendi(vs.Xi(p.x), e.clientX, e.clientY); }
        if (dita.size) avvia(); else inizio = null;
      };
      svg.addEventListener("pointerup", fine);
      svg.addEventListener("pointercancel", fine);
      svg.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch" && !dita.size) { nascondiSugg(); attivo = null; } });
      svg.addEventListener("dblclick", (e) => { e.preventDefault(); e.stopPropagation(); nascondiSugg(); gr.reset(); });
      svg.addEventListener("keydown", (e) => {
        if (e.defaultPrevented) return;          // + − 0 nel riquadro: li gestisce grafici.js (e li passa a __zoomProprio)
        const [a, b] = vista(), passo = cfg.passoTasti ? cfg.passoTasti() : (b - a) / 50;
        let x = attivo === null ? (a + b) / 2 : attivo;
        switch (e.key) {
          case "ArrowRight": x = Math.min(b, x + passo); break;
          case "ArrowLeft": x = Math.max(a, x - passo); break;
          case "Home": x = a; break;
          case "End": x = b; break;
          case "+": case "=": gr.zoom(1.25, attivo === null ? undefined : attivo); e.preventDefault(); return;
          case "-": case "_": gr.zoom(0.8, attivo === null ? undefined : attivo); e.preventDefault(); return;
          case "0": gr.reset(); e.preventDefault(); return;
          default: return;
        }
        e.preventDefault(); e.stopPropagation();
        accendi(x);
        const p = cfg.punto(x, vs);
        if (p) annuncio.textContent = `${p.titolo}: ${p.righe.map((r) => r[1]).join("; ")}`;
      });
      svg.addEventListener("blur", () => { nascondiSugg(); attivo = null; });
      // per il riquadro di grafici.js: rotella, + − 0 e «Vista iniziale» passano da qui
      svg.__zoomProprio = {
        zoom: (f, cx) => { const r = svg.getBoundingClientRect(); const px = cx === undefined ? undefined : vs.Xi(limita((cx - r.left) / pxPerUnita(), area[0], area[2])); gr.zoom(f, px); },
        vistaIniziale: () => gr.reset(),
      };
    };
    G.registra(box, (dest, mis) => gr.monta(dest, mis), { titolo: cfg.titolo(), adatta: true });
    gr.ridisegna = () => G.registra(box, (dest, mis) => gr.monta(dest, mis), { titolo: cfg.titolo(), adatta: true });
    return gr;
  }
  const annuncio = h("div", "solo-lettori");
  annuncio.setAttribute("role", "status"); annuncio.setAttribute("aria-live", "polite");
  document.body.appendChild(annuncio);

  // assi
  function scala(max) {
    const p = 10 ** Math.floor(Math.log10(max || 1)), passo = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => max / k <= 5) || p * 10;
    return { passo, top: Math.ceil(max / passo) * passo || 1 };
  }
  // asseY(v, top, unita, fmt, bot): da bot (0 se manca) a top; con il grafico ingrandito bot può essere più alto di 0
  function asseY(v, top, unita, fmt = num, bot = 0) {
    const { area, fondo, assi } = v, Y = (y) => area[3] - (area[3] - area[1]) * (y - bot) / (top - bot || 1), { passo } = scala(top - bot);
    for (let y = Math.ceil(bot / passo) * passo; y <= top + 1e-9; y += passo) {
      const base = Math.abs(y - bot) < 1e-9;
      s("line", { x1: area[0], x2: area[2], y1: Y(y), y2: Y(y), stroke: base ? "var(--inchiostro)" : "var(--linea)", "stroke-width": base ? 1 : 0.6 }, fondo);
      s("text", { x: area[0] - 5, y: Y(y) + 4, "text-anchor": "end" }, assi).textContent = fmt(y);
    }
    s("text", { x: 4, y: 12 }, assi).textContent = unita;
    return Y;
  }
  function asseX(v, ticks) {
    const { area, assi, fondo } = v;
    for (const [x, t, forte] of ticks) {
      const px = v.X(x);
      if (px < area[0] - 0.5 || px > area[2] + 0.5) continue;
      s("line", { x1: px, x2: px, y1: area[1], y2: area[3], stroke: "var(--linea)", "stroke-width": forte ? 0.8 : 0.4 }, fondo);
      s("text", { x: px, y: area[3] + 16, "text-anchor": "middle" }, assi).textContent = t;
    }
  }
  // intervallo verticale: da 0 nella vista intera; ingrandito, attorno ai valori visibili
  function intervallo(v, mn, mx) {
    if (!v.zoom || !Number.isFinite(mn)) return [0, scala(mx * 1.04 || 1).top];
    const marg = Math.max(1, (mx - mn) * 0.08), { passo } = scala(Math.max(1, mx - mn + 2 * marg));
    return [Math.max(0, Math.floor((mn - marg) / passo) * passo), Math.ceil((mx + marg) / passo) * passo];
  }
  // tacche dell'asse dei tempi, in ora italiana
  function tackeTempo(x0, x1, largo) {
    const max = Math.max(2, Math.floor(largo / 56)), span = x1 - x0;   // (22/11/2026) 56 px: una settimana col telefono ha le date
    const passi = [[15 * 60000, "m"], [30 * 60000, "m"], [ORA, "h"], [3 * ORA, "h"], [6 * ORA, "h"], [12 * ORA, "h"], [GIORNO, "g"], [2 * GIORNO, "g"], [3 * GIORNO, "g"],
      [7 * GIORNO, "g"], [14 * GIORNO, "g"], [1, "M"], [2, "M"], [3, "M"], [6, "M"], [12, "M"]];
    const [p, tipo] = passi.find(([q, t]) => (t === "M" ? span / (q * 30.4 * GIORNO) : span / q) <= max) || [12, "M"];
    const out = [];
    if (tipo === "M") {
      const d = locale(x0); let y = d.getUTCFullYear(), m = d.getUTCMonth();
      m = Math.ceil(m / p) * p;
      for (let k = 0; k < 400; k++) {
        const yy = y + Math.floor(m / 12), mm = m % 12, t = mezzanotte(`${yy}-${due(mm + 1)}-01`);
        if (t > x1) break;
        if (t >= x0) out.push([t, mm === 0 ? String(yy) : MESI[mm], mm === 0]);
        m += p;
      }
      return out;
    }
    // giorni e ore: allineati alla mezzanotte italiana
    let t = mezzanotte(dataIso(x0));
    if (tipo === "g") {
      for (let k = 0; k < 400 && t <= x1; k++) {
        const d = locale(t);
        const giorno = Math.round((Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) / GIORNO));
        if (t >= x0 && giorno % (p / GIORNO) === 0) out.push([t, `${d.getUTCDate()} ${MESI[d.getUTCMonth()]}`, d.getUTCDate() === 1]);
        t = mezzanotte(giornoDopo(dataIso(t + ORA)));
      }
      return out;
    }
    for (let k = 0; k < 2000 && t <= x1; k++, t += p) {
      if (t < x0) continue;
      const d = locale(t), mezzo = d.getUTCHours() === 0 && d.getUTCMinutes() === 0;
      out.push([t, mezzo ? `${d.getUTCDate()} ${MESI[d.getUTCMonth()]}` : oraBreve(t), mezzo]);
    }
    return out;
  }

  function cerca(T, x) { let lo = 0, hi = T.length; while (lo < hi) { const m = (lo + hi) >> 1; if (T[m] < x) lo = m + 1; else hi = m; } return lo; }
  const oraDelGiorno = (o) => { const m = Math.round(o * 60); return `${due(Math.floor(m / 60))}:${due(m % 60)}`; };
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888";
  function voce(colore, testo, tipo) {
    const sp = h("span"), i = h("i", tipo === "linea" || tipo === "linea tratto" ? `linea ${tipo === "linea tratto" ? "tratto" : ""}` : "");
    if (tipo === "fascia") { i.style.background = colore; i.style.opacity = ".35"; } else if (tipo && tipo.startsWith("linea")) i.style.color = colore; else i.style.background = colore;
    sp.append(i, testo); return sp;
  }
  // giorno AAAA-MM-GG spostato di k mesi indietro (giorno del mese tenuto, o l'ultimo del mese se non c'è; k < 0 = avanti)
  function mesiIndietro(iso, k) {
    const [y, m, d] = iso.split("-").map(Number), fine = new Date(Date.UTC(y, m - 1 - k + 1, 0)).getUTCDate();
    return new Date(Date.UTC(y, m - 1 - k, Math.min(d, fine))).toISOString().slice(0, 10);
  }
  const giorniIndietro = (iso, k) => { const [y, m, d] = iso.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d - k)).toISOString().slice(0, 10); };
  const giorniTra = (a, b) => Math.round((Date.UTC(...b.split("-").map((x, i) => +x - (i === 1))) - Date.UTC(...a.split("-").map((x, i) => +x - (i === 1)))) / GIORNO);
  const aMezzanotte = (t) => { const d = locale(t); return d.getUTCHours() === 0 && d.getUTCMinutes() === 0; };
  function testoFinestra(a, b) {
    const ini = aMezzanotte(a) ? dataBreve(a) : `${dataBreve(a)}, ${oraBreve(a)}`;
    const fin = aMezzanotte(b) ? dataBreve(b - 1) : `${dataBreve(b)}, ${oraBreve(b)}`;
    return ini === fin ? ini : `dal ${ini} al ${fin}`;
  }
  function leggiFinestra(t) {
    const m = /^(\d{4}-\d\d-\d\d)(?:T(\d\d)(\d\d))?_(\d{4}-\d\d-\d\d)(?:T(\d\d)(\d\d))?$/.exec(t || "");
    if (!m) return null;
    const a = mezzanotte(m[1]) + (m[2] ? (+m[2] * 60 + +m[3]) * 60000 : 0);
    const b = m[5] ? mezzanotte(m[4]) + (+m[5] * 60 + +m[6]) * 60000 : mezzanotte(giornoDopo(m[4]));
    return Number.isFinite(a) && Number.isFinite(b) && b > a ? [a, b] : null;
  }
  const SFONDO = "var(--sfondo-grafico, var(--carta))";
  const rettangolo = (x, larg, y0, y1) => `M${x.toFixed(2)},${y1.toFixed(2)}h${larg.toFixed(2)}V${y0.toFixed(2)}h${(-larg).toFixed(2)}z`;
  const nomeLegenda = (q) => (q.id === "saldo" ? "saldo con l'estero, pompaggi e accumuli (quando positivo)" : q.nome);


  // ================================================================== una metà della pagina
  // (22/11/2026, Paolo) la pagina è divisa in due metà con le loro scelte e i loro grafici: k = 0 (sinistra, identificativi
  // di sempre, parametri ?zona=&da=…) e k = 1 (destra, identificativi con «-2», parametri ?zona2=&da2=…). Dentro, «st» è
  // lo stato della metà (con ix, mesi, primo e ultimo giorno comuni) e «$» trova gli elementi della metà.
  function creaLato(k) {
    const suf = k ? "-2" : "", P = k ? "2" : "";
    const $ = (id) => document.getElementById(id + suf);
    const st = { k, P, zona: "ITA", da: null, a: null, passo: 15, giro: 0, serie: null, grafici: {}, spente: new Set(), spenteProf: new Set(),
      get ix() { return D.ix; }, get mesi() { return D.mesi; }, get primoGiorno() { return D.primoGiorno; },
      get ultimoGiorno() { return D.ultimoGiorno; }, get passoFonti60() { return D.passoFonti60; }, get pronto() { return D.pronto; } };
    const radice = $("carichi-lato");
    function stato(t, errore = false) { const m = $("stato-carichi"); m.textContent = t; m.classList.toggle("errore", errore); }


  // serie del periodo: istanti, potenza della zona e fonti dell'Italia, al passo scelto
  async function serie() {
    const T0 = mezzanotte(st.da), T1 = mezzanotte(giornoDopo(st.a));
    const mesi = st.mesi.filter((m) => m.t0 < T1 && m.t0 + m.n * Q > T0);
    // (04/12/2026) con una zona scelta, le fonti della zona dalla ENTSO-E (fonti_zone_AAAA-MM.json) se ci sono nel periodo
    const zonaFonti = st.zona !== "ITA" && mesi.some((m) => (m.fonti_zone || []).includes(st.zona));
    const caricati = await Promise.all(mesi.map((m) => Promise.all([file(`carico_${m.mese}.json`),
      zonaFonti ? ((m.fonti_zone || []).includes(st.zona) ? file(`fonti_zone_${m.mese}.json`).then((d) => ({ voci: d.zone[st.zona] })).catch(() => null) : Promise.resolve(null))
        : m.fonti ? file(`fonti_${m.mese}.json`).catch(() => null) : Promise.resolve(null)])));
    const voci = st.ix.voci.map((v) => v.id);
    let n = 0;
    const pezzi = mesi.map((m, j) => {
      const i0 = Math.max(0, Math.ceil((T0 - m.t0) / Q)), i1 = Math.min(m.n, Math.floor((T1 - m.t0) / Q));
      n += Math.max(0, i1 - i0);
      const car = caricati[j][0].zone[st.zona] || [];
      return { m, i0, i1, car, carIt: zonaFonti ? car : caricati[j][0].zone.ITA || [], fon: caricati[j][1] && caricati[j][1].voci };
    });
    const T = new Float64Array(n), L = new Float32Array(n).fill(NaN), LI = new Float32Array(n).fill(NaN), F = {};
    voci.forEach((k) => { F[k] = new Float32Array(n).fill(NaN); });
    let p = 0;
    for (const { m, i0, i1, car, carIt, fon } of pezzi) {
      for (let i = i0; i < i1; i++, p++) {
        T[p] = m.t0 + i * Q;
        const v = car[i]; if (v !== null && v !== undefined) L[p] = v;
        const w = carIt[i]; if (w !== null && w !== undefined) LI[p] = w;
        if (fon) for (const k of voci) { const x = fon[k] && fon[k][i]; if (x !== null && x !== undefined) F[k][p] = x; }
      }
    }
    const S = st.passo === 60 ? orarie(T, L, LI, F, voci) : { T, L, LI, F, passo: 15 };
    S.zonaFonti = zonaFonti;
    return S;
  }
  // (04/12/2026) dove sono le fonti dei grafici 3 e 4: la zona scelta (ENTSO-E) o l'Italia (Terna)
  const luogoFonti = () => (st.serie && st.serie.zonaFonti ? nomeZona() : "Italia");
  // ore: media dei quarti d'ora con un valore (i mesi iniziano a mezzanotte italiana, cioè a un'ora piena UTC)
  function orarie(T, L, LI, F, voci) {
    const n = T.length, out = [];
    for (let i = 0; i < n;) {
      const ora = Math.floor(T[i] / ORA); let j = i;
      while (j < n && Math.floor(T[j] / ORA) === ora) j++;
      out.push([i, j]); i = j;
    }
    const m = out.length, T2 = new Float64Array(m), L2 = new Float32Array(m), LI2 = new Float32Array(m), F2 = {};
    const media = (a, i, j) => { let t = 0, c = 0; for (let k = i; k < j; k++) if (!Number.isNaN(a[k])) { t += a[k]; c++; } return c ? t / c : NaN; };
    voci.forEach((k) => { F2[k] = new Float32Array(m); });
    out.forEach(([i, j], q) => {
      T2[q] = Math.floor(T[i] / ORA) * ORA; L2[q] = media(L, i, j); LI2[q] = media(LI, i, j);
      for (const k of voci) F2[k][q] = media(F[k], i, j);
    });
    return { T: T2, L: L2, LI: LI2, F: F2, passo: 60 };
  }

  // ------------------------------------------------------------------ elaborazioni
  // (10/12/2026, 13:04 e 13:26, Paolo) profilo giornaliero e curva di durata hanno le loro caselle delle fonti (sotto il
  // profilo; quelle della potenza per fonte valgono solo per i due grafici delle fonti): con tutte accese sono della
  // potenza richiesta della zona (come prima); con qualche fonte spenta mostrano la somma delle sole fonti accese, del
  // luogo delle fonti (la zona con i dati ENTSO-E, altrimenti l'Italia), insieme a minimo e massimo (o curva) del totale.
  // Il saldo conta solo quando è positivo, come nella pila dei grafici delle fonti; un quarto d'ora con una fonte accesa
  // senza dato resta fuori.
  const filtrate = () => st.ix && st.spenteProf.size > 0;
  function serieScelta(S) {
    if (!filtrate()) return S;
    const voci = st.ix.voci.filter((q) => !st.spenteProf.has(q.id)), n = S.T.length, L = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      let t = voci.length ? 0 : NaN;
      for (const q of voci) {
        const v = S.F[q.id] ? S.F[q.id][i] : NaN;
        if (Number.isNaN(v)) { t = NaN; break; }
        t += q.id === "saldo" ? Math.max(0, v) : v;
      }
      L[i] = t;
    }
    return { T: S.T, L, passo: S.passo };
  }
  // «della potenza richiesta – Nord» oppure «di fotovoltaico + eolico – Italia»
  function grandezzaScelta() {
    if (!filtrate()) return { nome: "potenza richiesta", di: "della potenza richiesta", luogo: nomeZona() };
    const voci = st.ix.voci.filter((q) => !st.spenteProf.has(q.id)).map((q) => (q.id === "saldo" ? "saldo positivo" : q.nome.replace(/ \(.*\)$/, "")).toLowerCase());
    const elenco = !voci.length ? "nessuna fonte" : voci.length <= 4 ? voci.join(" + ") : `${num(voci.length)} fonti accese`;
    return { nome: `potenza di ${elenco}`, di: `di ${elenco}`, luogo: luogoFonti() };
  }
  function titoliScelta() {
    const g = grandezzaScelta(), filtro = filtrate();
    $("titolo-profilo").textContent = filtro ? `Profilo giornaliero ${g.di} – ${g.luogo}` : `Profilo giornaliero – ${g.luogo}`;
    $("titolo-durata").textContent = filtro ? `Curva di durata ${g.di} – ${g.luogo}` : `Curva di durata – ${g.luogo}`;
  }
  function rifaiScelta() {
    if (!st.serie) return;
    const S = serieScelta(st.serie);
    st.profTot = profilo(st.serie); st.durTot = durata(st.serie);
    st.prof = profilo(S); st.dur = durata(S);
    titoliScelta();
    const g = st.grafici;
    if (g.durata && g.durata.vista && g.durata.vista[1] > g.durata.dominio()[1]) g.durata.vista = null;
    for (const x of [g.profilo, g.durata]) if (x) x.ridisegna();
  }
  function accendiProfilo(ids, si) {
    for (const id of ids) { if (si) st.spenteProf.delete(id); else st.spenteProf.add(id); }
    rifaiScelta();
    document.querySelectorAll(`input[data-fonte-profilo][data-lato="${k}"]`).forEach((c) => { c.checked = !st.spenteProf.has(c.dataset.fonteProfilo); });
    const n = st.spenteProf.size, tutte = st.ix.voci.length;
    annuncio.textContent = n === 0 ? "Profilo e curva di durata della potenza richiesta" : `Profilo e curva di durata ${grandezzaScelta().di}`;
    scriviPresto();
  }
  // caselle del profilo e della curva di durata, sotto il profilo giornaliero (anche nel riquadro grande)
  function caselleProfilo(dest) {
    const L = h("div", "legenda legenda-grafico legenda-caselle legenda-caselle-profilo");
    L.setAttribute("role", "group"); L.setAttribute("aria-label", "Fonti del profilo giornaliero e della curva di durata");
    L.appendChild(h("span", "legenda-titolo", "Fonti del profilo e della curva di durata:"));
    st.ix.voci.slice().reverse().forEach((q) => {
      const lab = h("label", "casella-fonte"), c = h("input"), i = h("i");
      c.type = "checkbox"; c.dataset.fonteProfilo = q.id; c.dataset.lato = k; c.checked = !st.spenteProf.has(q.id);
      i.style.background = q.colore;
      lab.append(c, i, nomeLegenda(q));
      c.addEventListener("change", () => accendiProfilo([q.id], c.checked));
      L.appendChild(lab);
    });
    const b = h("div", "legenda-tutte");
    for (const [t, si] of [["Accendi tutte", true], ["Spegni tutte", false]]) {
      const x = h("button", "filtro", t); x.type = "button"; x.dataset.tutteProfilo = si ? "1" : "0";
      x.addEventListener("click", () => accendiProfilo(st.ix.voci.map((q) => q.id), si));
      b.appendChild(x);
    }
    L.appendChild(b);
    dest.appendChild(L);
  }
  function profilo(S) {
    const K = 1440 / S.passo, mn = new Array(K).fill(Infinity), mx = new Array(K).fill(-Infinity), tot = new Array(K).fill(0), c = new Array(K).fill(0);
    const tmin = new Array(K).fill(null), tmax = new Array(K).fill(null);
    for (let i = 0; i < S.T.length; i++) {
      const v = S.L[i]; if (Number.isNaN(v)) continue;
      const t = S.T[i], k = Math.floor((((t + fuso(t) * 60000) % GIORNO) + GIORNO) % GIORNO / (S.passo * 60000));
      if (v < mn[k]) { mn[k] = v; tmin[k] = t; }
      if (v > mx[k]) { mx[k] = v; tmax[k] = t; }
      tot[k] += v; c[k]++;
    }
    return { K, passo: S.passo, mn, mx, media: tot.map((x, k) => (c[k] ? x / c[k] : NaN)), c, tmin, tmax };
  }
  function durata(S) {
    const v = Array.from(S.L).filter((x) => !Number.isNaN(x));
    return Float32Array.from(v.sort((a, b) => b - a));
  }
  function riepilogo(S) {
    let mx = -Infinity, mn = Infinity, tmx = null, tmn = null, tot = 0, c = 0, ren = 0, cRen = 0, carRen = 0;
    const R = ["bio", "idro", "geo", "eol", "fv"];
    for (let i = 0; i < S.T.length; i++) {
      const v = S.L[i]; if (Number.isNaN(v)) continue;
      c++; tot += v;
      if (v > mx) { mx = v; tmx = S.T[i]; }
      if (v < mn) { mn = v; tmn = S.T[i]; }
    }
    // (22/11/2026 c, Paolo) energia rinnovabile del periodo: sempre dell'Italia (Terna pubblica le fonti solo per l'Italia),
    // per tutte le fonti (le caselle accese/spente non contano), solo nei quarti d'ora con tutte le fonti. Rinnovabili:
    // bioenergie, idroelettrico (come lo pubblica Terna, pompaggi compresi: non li separa), geotermico, eolico,
    // fotovoltaico; fuori: termoelettrico tradizionale e saldo (estero, pompaggi e accumuli). Denominatore: la produzione
    // nazionale (rinnovabili + termoelettrico) negli stessi quarti d'ora; in più la quota sulla potenza richiesta dell'Italia.
    let prod = 0, carIt = 0, cRenL = 0;
    for (let i = 0; i < S.T.length; i++) {
      if (R.some((k) => Number.isNaN(S.F[k][i])) || Number.isNaN(S.F.termo[i])) continue;
      const r = R.reduce((t, k) => t + Math.max(0, S.F[k][i]), 0);
      ren += r; prod += r + Math.max(0, S.F.termo[i]); cRen++;
      if (!Number.isNaN(S.LI[i])) { carRen += r; carIt += S.LI[i]; cRenL++; }
    }
    const h = S.passo / 60;
    return { c, n: S.T.length, mx, mn, tmx, tmn, media: c ? tot / c : NaN, energia: tot * h,
      ren: cRen ? { energia: ren * h, suProduzione: prod ? 100 * ren / prod : null, suRichiesta: carIt ? 100 * carRen / carIt : null, quarti: cRen } : null };
  }
  // ------------------------------------------------------------------ grafico 1: profilo giornaliero
  function cfgProfilo() {
    return {
      titolo: () => `Profilo giornaliero ${grandezzaScelta().di} – ${grandezzaScelta().luogo} – ${periodoTesto()}`,
      dominio: () => [0, 24],
      minimo: () => 1,
      passoTasti: () => st.passo / 60,
      disegna(v) {
        const P = st.prof; if (!P) return;
        const T = filtrate() && st.profTot ? st.profTot : null;       // totale (potenza richiesta) accanto alla selezione
        const w = st.passo / 60, xc = (k) => k * w + w / 2;
        let top = 0, bot = Infinity;
        for (let k = 0; k < P.K; k++) if (xc(k) >= v.x0 - w && xc(k) <= v.x1 + w && P.c[k]) { top = Math.max(top, P.mx[k]); bot = Math.min(bot, P.mn[k]); }
        if (T) for (let k = 0; k < T.K; k++) if (xc(k) >= v.x0 - w && xc(k) <= v.x1 + w && T.c[k]) { top = Math.max(top, T.mx[k]); bot = Math.min(bot, T.mn[k]); }
        if (bot === Infinity) bot = 0;
        const [y0, y1] = intervallo(v, bot, top);
        const Y = asseY(v, y1, "MW", num, y0);
        const quante = Math.max(3, (v.area[2] - v.area[0]) / 55);
        const passoOre = [0.25, 0.5, 1, 2, 3, 6].find((p) => (v.x1 - v.x0) / p <= quante) || 6;
        const tk = [];
        for (let o = Math.ceil(v.x0 / passoOre - 1e-9) * passoOre; o <= v.x1 + 1e-9; o += passoOre) tk.push([o, oraDelGiorno(o), Math.abs(o % 6) < 1e-9]);
        asseX(v, tk);
        if (T) {                                  // massimo e minimo del totale: solo linee, senza riempimento
          const okT = [...Array(T.K).keys()].filter((k) => T.c[k]);
          const lineaT = (arr, attrs) => s("polyline", { points: okT.map((k) => `${v.X(xc(k)).toFixed(1)},${Y(arr[k]).toFixed(1)}`).join(" "), fill: "none", stroke: "var(--tenue)", "stroke-width": 1.2, ...attrs }, v.corpo);
          if (okT.length) { lineaT(T.mx, {}); lineaT(T.mn, { "stroke-dasharray": "4 3" }); }
        }
        const ok = [...Array(P.K).keys()].filter((k) => P.c[k]);
        if (!ok.length) { v.Y = Y; return; }
        const banda = ok.map((k) => `${v.X(xc(k)).toFixed(1)},${Y(P.mx[k]).toFixed(1)}`).concat(ok.slice().reverse().map((k) => `${v.X(xc(k)).toFixed(1)},${Y(P.mn[k]).toFixed(1)}`));
        s("polygon", { points: banda.join(" "), fill: "var(--primario)", "fill-opacity": 0.22 }, v.corpo);
        const linea = (arr, attrs) => s("polyline", { points: ok.map((k) => `${v.X(xc(k)).toFixed(1)},${Y(arr[k]).toFixed(1)}`).join(" "), fill: "none", ...attrs }, v.corpo);
        linea(P.mx, { stroke: "var(--primario)", "stroke-width": 1.2 });
        linea(P.mn, { stroke: "var(--primario)", "stroke-width": 1.2, "stroke-dasharray": "4 3" });
        linea(P.media, { stroke: "var(--inchiostro)", "stroke-width": 2 });
        v.Y = Y;
      },
      punto(x, v) {
        const P = st.prof; if (!P || !v.Y) return null;
        const w = st.passo / 60, k = limita(Math.floor(x / w), 0, P.K - 1);
        if (!P.c[k]) return null;
        const xc = k * w + w / 2;
        const T = filtrate() && st.profTot ? st.profTot : null;
        const righe = [["var(--primario)", `massimo: ${MW(P.mx[k])} (${dataBreve(P.tmax[k])})`], [css("--inchiostro"), `media: ${MW(P.media[k])}`],
          ["var(--primario)", `minimo: ${MW(P.mn[k])} (${dataBreve(P.tmin[k])})`]];
        const segni = [[xc, v.Y(P.mx[k]), "var(--primario)"], [xc, v.Y(P.media[k]), "var(--inchiostro)"], [xc, v.Y(P.mn[k]), "var(--primario)"]];
        if (T && T.c[k]) {
          righe.unshift([null, `${grandezzaScelta().nome}:`]);
          righe.push([css("--tenue"), `potenza richiesta, massimo: ${MW(T.mx[k])}`], [css("--tenue"), `potenza richiesta, minimo: ${MW(T.mn[k])}`]);
          segni.push([xc, v.Y(T.mx[k]), "var(--tenue)"], [xc, v.Y(T.mn[k]), "var(--tenue)"]);
        }
        righe.push([null, `${num(P.c[k])} ${st.passo === 15 ? "quarti d'ora" : "ore"} nel periodo`]);
        return { x: xc, titolo: `${oraDelGiorno(k * w)}–${oraDelGiorno((k + 1) * w)}`, segni, righe };
      },
      legenda(dest) {
        const L = h("div", "legenda legenda-grafico");
        const sel = filtrate() ? ` (${grandezzaScelta().nome})` : "";
        L.append(voce("var(--primario)", `fascia tra minimo e massimo${sel}`, "fascia"), voce("var(--inchiostro)", `media${sel}`, "linea"),
          voce("var(--primario)", "massimo", "linea"), voce("var(--primario)", "minimo", "linea tratto"));
        if (filtrate()) L.append(voce("var(--tenue)", "massimo della potenza richiesta", "linea"), voce("var(--tenue)", "minimo della potenza richiesta", "linea tratto"));
        dest.appendChild(L);
        if (st.ix) caselleProfilo(dest);
      },
    };
  }
  // ------------------------------------------------------------------ grafico 2: curva di durata
  function cfgDurata() {
    return {
      titolo: () => `Curva di durata ${grandezzaScelta().di} – ${grandezzaScelta().luogo} – ${periodoTesto()}`,
      dominio: () => [0, Math.max(1, Math.max(st.dur ? st.dur.length : 1, filtrate() && st.durTot ? st.durTot.length : 0) * st.passo / 60)],
      minimo: () => Math.max(1, st.passo / 60 * 8),
      passoTasti: () => st.passo / 60,
      disegna(v) {
        const D = st.dur; if (!D || !D.length) return;
        const Dt = filtrate() && st.durTot && st.durTot.length ? st.durTot : null;     // totale: solo la linea
        const w = st.passo / 60, idx = (x) => limita(Math.floor(x / w), 0, D.length - 1);
        const idxT = (x) => limita(Math.floor(x / w), 0, Dt.length - 1);
        const [y0, y1] = intervallo(v, Math.min(D[idx(v.x1)], Dt ? Dt[idxT(v.x1)] : Infinity), Math.max(D[idx(v.x0)], Dt ? Dt[idxT(v.x0)] : -Infinity));
        const Y = asseY(v, y1, "MW", num, y0);
        v.Y = Y;
        const span = v.x1 - v.x0, largo = v.area[2] - v.area[0];
        const p = 10 ** Math.floor(Math.log10(span / Math.max(2, largo / 90))), passo = [1, 2, 5, 10].map((k) => k * p).find((k) => span / k <= Math.max(2, largo / 90)) || p * 10;
        const tk = [];
        for (let x = Math.ceil(v.x0 / passo) * passo; x <= v.x1 + 1e-9; x += passo) tk.push([x, `${num(x, passo < 1 ? 2 : 0)} h`, false]);
        asseX(v, tk);
        // un punto per pixel (la curva è monotona: basta il valore all'inizio di ogni colonna)
        const pts = [], colonne = Math.ceil(largo);
        for (let c = 0; c <= colonne; c++) {
          const x = v.x0 + span * c / colonne;
          if (x > D.length * w) break;
          pts.push(`${(v.area[0] + c * largo / colonne).toFixed(1)},${Y(D[idx(x)]).toFixed(1)}`);
        }
        const xFine = Math.min(v.area[2], v.X(D.length * w));
        s("polygon", { points: `${v.area[0]},${Y(y0)} ${pts.join(" ")} ${xFine.toFixed(1)},${Y(y0)}`, fill: "var(--primario)", "fill-opacity": Dt ? 0.45 : 0.18 }, v.corpo);
        s("polyline", { points: pts.join(" "), fill: "none", stroke: "var(--primario)", "stroke-width": 2 }, v.corpo);
        if (Dt) {
          const ptsT = [];
          for (let c = 0; c <= colonne; c++) {
            const x = v.x0 + span * c / colonne;
            if (x > Dt.length * w) break;
            ptsT.push(`${(v.area[0] + c * largo / colonne).toFixed(1)},${Y(Dt[idxT(x)]).toFixed(1)}`);
          }
          s("polyline", { points: ptsT.join(" "), fill: "none", stroke: "var(--tenue)", "stroke-width": 1.5 }, v.corpo);
        }
      },
      punto(x, v) {
        const D = st.dur; if (!D || !D.length || !v.Y) return null;
        const w = st.passo / 60, i = limita(Math.floor(x / w), 0, D.length - 1), ore = (i + 1) * w;
        const Dt = filtrate() && st.durTot && st.durTot.length ? st.durTot : null;
        const righe = [["var(--primario)", `${Dt ? `${grandezzaScelta().nome}: ` : "potenza "}almeno ${MW(D[i])}`]];
        const segni = [[ore, v.Y(D[i]), "var(--primario)"]];
        if (Dt) { const j = limita(i, 0, Dt.length - 1); righe.push([css("--tenue"), `potenza richiesta: almeno ${MW(Dt[j])}`]); segni.push([ore, v.Y(Dt[j]), "var(--tenue)"]); }
        righe.push([null, `${num(i + 1)} ${st.passo === 15 ? "quarti d'ora" : "ore"} su ${num(D.length)}`]);
        return { x: ore, titolo: `${num(ore, w < 1 ? 2 : 0)} ore (${pc(100 * (i + 1) / D.length)} del periodo)`, segni, righe };
      },
      legenda(dest) {
        const L = h("div", "legenda legenda-grafico");
        L.append(voce("var(--primario)", `${grandezzaScelta().nome}, dalla più alta alla più bassa`, filtrate() ? "fascia" : "linea"));
        if (filtrate()) L.append(voce("var(--tenue)", "potenza richiesta, dalla più alta alla più bassa", "linea"));
        dest.appendChild(L);
      },
    };
  }

  // ------------------------------------------------------------------ grafici 3 e 4: fonti, in MW e al 100 %
  // (22/11/2026, richiesta di Paolo) prima delle barre al 100 % la potenza per fonte in valore assoluto, stessa scomposizione
  // e stessi colori; i due grafici hanno la stessa vista (st.finestra, gruppo di grafico()), i pulsanti della finestra e
  // il cursore «Sposta di un mese». Le fonti spente (st.spente, caselle sotto il grafico in MW) escono dalla pila del grafico
  // in MW; in quello al 100 % restano al loro posto, del colore dello sfondo (--sfondo-grafico: --carta nella pagina,
  // --foglio nel riquadro grande).
  const dominioFonti = () => (st.serieIt && st.serieIt.T.length ? [st.serieIt.T[0], st.serieIt.T[st.serieIt.T.length - 1] + st.passo * 60000] : [0, 1]);
  function colonneFonti(S, v, fa) {
    const voci = st.ix.voci, dt = st.passo * 60000;
    const i0 = Math.max(0, cerca(S.T, v.x0 - dt)), i1 = Math.min(S.T.length, cerca(S.T, v.x1) + 1);
    const largo = v.area[2] - v.area[0], perPx = (i1 - i0) / largo, perPixel = perPx > 0.5;
    const passi = perPixel ? Math.ceil(largo) : i1 - i0;
    for (let c = 0; c < passi; c++) {
      let a, b, xa, xb;
      if (perPixel) { xa = v.Xi(v.area[0] + c); xb = v.Xi(v.area[0] + c + 1); a = Math.max(i0, cerca(S.T, xa)); b = Math.min(i1, cerca(S.T, xb)); }
      else { a = i0 + c; b = a + 1; xa = S.T[a]; xb = S.T[a] + dt; }
      const tot = voci.map(() => 0); let n = 0;
      for (let i = a; i < b; i++) {
        if (voci.some((q) => Number.isNaN(S.F[q.id][i]))) continue;
        voci.forEach((q, j) => { tot[j] += Math.max(0, S.F[q.id][i]); });
        n++;
      }
      if (!n) continue;
      const pxa = v.X(xa), pxb = v.X(xb);
      fa(pxa, Math.max(0.6, pxb - pxa - (perPixel ? 0 : Math.min(1, (pxb - pxa) * 0.12))), tot.map((t) => t / n));
    }
  }
  const passoNome = () => (st.passo === 15 ? "quarto d'ora" : "ora");

  function cfgAssoluti() {
    return {
      gruppo: st.finestra,
      titolo: () => `Potenza per fonte, MW medi per ${passoNome()} – ${luogoFonti()} – ${periodoTesto()}`,
      dominio: dominioFonti,
      minimo: () => st.passo * 60000 * 6,
      passoTasti: () => st.passo * 60000,
      disegna(v) {
        const S = st.serieIt; if (!S || !S.T.length) return;
        const voci = st.ix.voci, accesa = voci.map((q) => !st.spente.has(q.id));
        const col = [];
        let max = 0;
        colonneFonti(S, v, (x, larg, m) => {
          const tot = m.reduce((t, y, j) => t + (accesa[j] ? y : 0), 0);
          if (tot > max) max = tot;
          col.push([x, larg, m]);
        });
        const Y = asseY(v, scala(max * 1.04 || 1000).top, "MW");
        asseX(v, tackeTempo(v.x0, v.x1, v.area[2] - v.area[0]));
        v.Y = Y;
        if (!accesa.some(Boolean)) {
          s("text", { x: (v.area[0] + v.area[2]) / 2, y: (v.area[1] + v.area[3]) / 2, "text-anchor": "middle", class: "carichi-vuoto" }, v.assi).textContent = "Nessuna fonte accesa";
          return;
        }
        const d = voci.map(() => []);
        for (const [x, larg, m] of col) {
          let acc = 0;
          voci.forEach((q, j) => {
            if (!accesa[j] || !m[j]) return;
            const y0 = Y(acc); acc += m[j];
            d[j].push(rettangolo(x, larg, y0, Y(acc)));
          });
        }
        voci.forEach((q, j) => { if (d[j].length) s("path", { d: d[j].join(""), fill: q.colore, "shape-rendering": "crispEdges", "data-fonte": q.id }, v.corpo); });
        tratteggia(v, S, mancaFonti);
      },
      punto(x, v) {
        const S = st.serieIt; if (!S || !S.T.length || !v.Y) return null;
        const dt = st.passo * 60000, i = limita(cerca(S.T, x + 1) - 1, 0, S.T.length - 1);
        const t = S.T[i], voci = st.ix.voci;
        const titolo = `${dataBreve(t)}, ${oraBreve(t)}–${oraBreve(t + dt)}`;
        if (voci.some((q) => Number.isNaN(S.F[q.id][i]))) return { x: t + dt / 2, titolo, righe: [[null, "dati mancanti: Terna non ha pubblicato la produzione per fonte"], [null, "(il server riprova a scaricarli ogni giorno)"]] };
        const accese = voci.filter((q) => !st.spente.has(q.id));
        const tot = accese.reduce((tt, q) => tt + Math.max(0, S.F[q.id][i]), 0);
        const righe = voci.slice().reverse().map((q) => [st.spente.has(q.id) ? null : q.colore,
          `${q.nome}: ${MW(S.F[q.id][i])}${st.spente.has(q.id) ? " (spenta)" : ""}`]);
        righe.push([null, `fonti accese, in tutto: ${MW(tot)}`]);
        if (!Number.isNaN(S.L[i])) righe.push([null, `potenza richiesta (${luogoFonti()}): ${MW(S.L[i])}`]);
        if (S.passo === 15 && st.passoFonti60 && st.passoFonti60(t)) righe.push([null, "dati orari di Terna: uguali nei quattro quarti d'ora"]);
        return { x: t + dt / 2, titolo, righe, segni: accese.length ? [[t + dt / 2, v.Y(tot), "var(--inchiostro)"]] : [] };
      },
      // caselle per fonte (anche nel riquadro grande: tutte le copie restano allineate), «Accendi tutte», «Spegni tutte»
      legenda(dest) {
        const L = h("div", "legenda legenda-grafico legenda-caselle");
        L.setAttribute("role", "group"); L.setAttribute("aria-label", "Fonti accese nel grafico della potenza");
        st.ix.voci.slice().reverse().forEach((q) => {
          const lab = h("label", "casella-fonte"), c = h("input"), i = h("i"), e = h("small", "energia-fonte");
          c.type = "checkbox"; c.dataset.fonte = q.id; c.dataset.lato = k; c.checked = !st.spente.has(q.id);
          i.style.background = q.colore; e.dataset.energia = q.id; e.dataset.lato = k;
          lab.append(c, i, nomeLegenda(q), e);
          c.addEventListener("change", () => accendiFonti([q.id], c.checked));
          L.appendChild(lab);
        });
        const b = h("div", "legenda-tutte");
        for (const [t, si] of [["Accendi tutte", true], ["Spegni tutte", false]]) {
          const x = h("button", "filtro", t); x.type = "button"; x.dataset.tutte = si ? "1" : "0";
          x.addEventListener("click", () => accendiFonti(st.ix.voci.map((q) => q.id), si));
          b.appendChild(x);
        }
        L.appendChild(b);
        dest.appendChild(L);
        scriviEnergie();
      },
    };
  }

  function cfgFonti() {
    return {
      gruppo: st.finestra,
      titolo: () => `Fonti di produzione, quota per ${passoNome()} – ${luogoFonti()} – ${periodoTesto()}`,
      dominio: dominioFonti,
      minimo: () => st.passo * 60000 * 6,
      passoTasti: () => st.passo * 60000,
      disegna(v) {
        const S = st.serieIt; if (!S || !S.T.length) return;
        const Y = asseY(v, 100, "%", (y) => `${num(y)}`);
        asseX(v, tackeTempo(v.x0, v.x1, v.area[2] - v.area[0]));
        const voci = st.ix.voci, d = voci.map(() => []);
        colonneFonti(S, v, (x, larg, m) => {
          const somma = m.reduce((t, y) => t + y, 0);
          if (!somma) return;
          // (10/12/2026, 13:26, Paolo) le fonti accese si impilano da zero, ognuna con la sua quota del totale; sopra resta
          // lo sfondo (prima le spente restavano al loro posto e le accese sembravano lineette sparse)
          let acc = 0;
          voci.forEach((q, j) => {
            if (!m[j] || st.spente.has(q.id)) return;
            const y0 = Y(100 * acc / somma); acc += m[j];
            d[j].push(rettangolo(x, larg, y0, Y(100 * acc / somma)));
          });
        });
        voci.forEach((q, j) => {
          if (!d[j].length) return;
          s("path", { d: d[j].join(""), fill: q.colore, "shape-rendering": "crispEdges", "data-fonte": q.id }, v.corpo);
        });
        tratteggia(v, S, mancaFonti);
        v.Y = Y;
      },
      punto(x, v) {
        const S = st.serieIt; if (!S || !S.T.length) return null;
        const dt = st.passo * 60000, i = limita(cerca(S.T, x + 1) - 1, 0, S.T.length - 1);
        const t = S.T[i], voci = st.ix.voci;
        const titolo = `${dataBreve(t)}, ${oraBreve(t)}–${oraBreve(t + dt)}`;
        if (voci.some((q) => Number.isNaN(S.F[q.id][i]))) return { x: t + dt / 2, titolo, righe: [[null, "dati mancanti: Terna non ha pubblicato la produzione per fonte"], [null, "(il server riprova a scaricarli ogni giorno)"]] };
        const pos = voci.reduce((tt, q) => tt + Math.max(0, S.F[q.id][i]), 0);
        const righe = voci.slice().reverse().map((q) => [st.spente.has(q.id) ? null : q.colore,
          `${q.nome}: ${MW(S.F[q.id][i])}${S.F[q.id][i] > 0 ? ` (${pc(100 * S.F[q.id][i] / pos)})` : ""}${st.spente.has(q.id) ? " (spenta)" : ""}`]);
        if (!Number.isNaN(S.L[i])) righe.push([null, `potenza richiesta (${luogoFonti()}): ${MW(S.L[i])}`]);
        if (S.passo === 15 && st.passoFonti60 && st.passoFonti60(t)) righe.push([null, "dati orari di Terna: uguali nei quattro quarti d'ora"]);
        return { x: t + dt / 2, titolo, righe };
      },
      legenda(dest) {
        const L = h("div", "legenda legenda-grafico");
        st.ix.voci.slice().reverse().forEach((q) => {
          const v = voce(q.colore, nomeLegenda(q));
          v.dataset.fonteLegenda = q.id; v.dataset.lato = k; v.classList.toggle("spenta", st.spente.has(q.id));
          L.append(v);
        });
        dest.appendChild(L);
      },
    };
  }

  // ------------------------------------------------------------------ (10/12/2026) intensità di carbonio e flussi
  // serie oraria del periodo: istanti (inizio dell'ora, UTC), intensità della produzione e del consumo della zona scelta,
  // intensità del consumo di tutte le zone (colori dello schema) e flussi netti per collegamento (MW, positivi da «da» ad «a»)
  const conIntensita = () => !!(D.ix && D.ix.intensita);
  async function serieIntensita() {
    const T0 = mezzanotte(st.da), T1 = mezzanotte(giornoDopo(st.a)), n = Math.max(0, Math.round((T1 - T0) / ORA));
    const mesi = st.mesi.filter((m) => m.intensita && m.t0 < T1 && m.t0 + m.intensita * ORA > T0);
    const dati = await Promise.all(mesi.map((m) => file(`intensita_${m.mese}.json`).catch(() => null)));
    const T = new Float64Array(n), vuota = () => new Float32Array(n).fill(NaN);
    for (let i = 0; i < n; i++) T[i] = T0 + i * ORA;
    const out = { T, prod: vuota(), cons: vuota(), consZ: {}, flussi: {}, incompleti: 0, ore: 0 };
    for (const z of D.ix.zone) out.consZ[z.id] = vuota();
    for (const c of D.ix.intensita.collegamenti) out.flussi[c.id] = vuota();
    const metti = (arr, dst, j0, k0, k1) => { if (!arr) return; for (let k = k0; k < k1; k++) { const v = arr[k]; if (v !== null && v !== undefined) dst[j0 + k] = v; } };
    dati.forEach((d, j) => {
      if (!d) return;
      const t0 = Date.parse(d.inizio), j0 = Math.round((t0 - T0) / ORA), k0 = Math.max(0, -j0), k1 = Math.min(d.n, n - j0);
      if (k1 <= k0) return;
      const z = d.zone[st.zona] || {};
      metti(z.prod, out.prod, j0, k0, k1); metti(z.cons, out.cons, j0, k0, k1);
      for (const id of Object.keys(out.consZ)) metti((d.zone[id] || {}).cons, out.consZ[id], j0, k0, k1);
      for (const id of Object.keys(out.flussi)) metti(d.flussi[id], out.flussi[id], j0, k0, k1);
      out.incompleti += mesi[j].ore_flussi_incompleti || 0;
    });
    const media = (a) => { let t = 0, c = 0; for (const v of a) if (!Number.isNaN(v)) { t += v; c++; } return c ? t / c : NaN; };
    out.mediaProd = media(out.prod); out.mediaCons = media(out.cons);
    out.ore = out.cons.reduce((c, v) => c + !Number.isNaN(v), 0);
    out.oreProd = out.prod.reduce((c, v) => c + !Number.isNaN(v), 0);
    // massimo dei flussi del periodo (per lo spessore delle frecce, uguale in tutte le ore)
    let mx = 0;
    for (const a of Object.values(out.flussi)) for (const v of a) if (Math.abs(v) > mx) mx = Math.abs(v);
    out.maxFlusso = mx;
    return out;
  }
  const gkwh = (v) => (Number.isNaN(v) || v === null || v === undefined ? "–" : `${num(v)} g/kWh`);
  const COLORE_PROD = "#8a8f99", COLORE_CONS = "var(--primario)";
  // una linea con un punto per pixel (media dei valori della colonna) o per ora; i buchi interrompono la linea
  function lineaOraria(v, T, A, Y) {
    const i0 = Math.max(0, cerca(T, v.x0 - ORA)), i1 = Math.min(T.length, cerca(T, v.x1) + 1);
    const largo = v.area[2] - v.area[0], perPixel = (i1 - i0) / largo > 1;
    let d = "", su = false;
    const punto = (x, y) => { d += `${su ? "L" : "M"}${x.toFixed(1)},${Y(y).toFixed(1)}`; su = true; };
    if (!perPixel) {
      for (let i = i0; i < i1; i++) { if (Number.isNaN(A[i])) { su = false; continue; } punto(v.X(T[i] + ORA / 2), A[i]); }
      return d;
    }
    for (let c = 0; c < Math.ceil(largo); c++) {
      const a = Math.max(i0, cerca(T, v.Xi(v.area[0] + c))), b = Math.min(i1, cerca(T, v.Xi(v.area[0] + c + 1)));
      let t = 0, k = 0;
      for (let i = a; i < b; i++) if (!Number.isNaN(A[i])) { t += A[i]; k++; }
      if (!k) { if (b > a) su = false; continue; }
      punto(v.area[0] + c + 0.5, t / k);
    }
    return d;
  }
  function cfgIntensita() {
    return {
      gruppo: st.finestra,
      titolo: () => `Intensità di carbonio, g CO₂/kWh per ora – ${nomeZona()} – ${periodoTesto()}`,
      dominio: dominioFonti,
      minimo: () => ORA * 6,
      passoTasti: () => ORA,
      disegna(v) {
        const C = st.ci; if (!C || !C.T.length) return;
        const i0 = Math.max(0, cerca(C.T, v.x0 - ORA)), i1 = Math.min(C.T.length, cerca(C.T, v.x1) + 1);
        let mx = 0;
        for (let i = i0; i < i1; i++) for (const a of [C.prod, C.cons]) if (a[i] > mx) mx = a[i];
        for (const m of [C.mediaProd, C.mediaCons]) if (m > mx) mx = m;
        const Y = asseY(v, scala(mx * 1.06 || 100).top, "g/kWh");
        asseX(v, tackeTempo(v.x0, v.x1, v.area[2] - v.area[0]));
        v.Y = Y;
        for (const [m, col] of [[C.mediaProd, COLORE_PROD], [C.mediaCons, COLORE_CONS]]) {
          if (Number.isFinite(m)) s("line", { x1: v.area[0], x2: v.area[2], y1: Y(m), y2: Y(m), stroke: col, "stroke-width": 1.2, "stroke-dasharray": "6 4", class: "media-intensita" }, v.corpo);
        }
        s("path", { d: lineaOraria(v, C.T, C.prod, Y), fill: "none", stroke: COLORE_PROD, "stroke-width": 1.4, "data-serie": "prod" }, v.corpo);
        s("path", { d: lineaOraria(v, C.T, C.cons, Y), fill: "none", stroke: COLORE_CONS, "stroke-width": 2, "data-serie": "cons" }, v.corpo);
      },
      punto(x, v) {
        const C = st.ci; if (!C || !C.T.length || !v.Y) return null;
        const i = limita(cerca(C.T, x + 1) - 1, 0, C.T.length - 1), t = C.T[i];
        mostraOra(t, false);
        const segni = [];
        if (!Number.isNaN(C.prod[i])) segni.push([t + ORA / 2, v.Y(C.prod[i]), COLORE_PROD]);
        if (!Number.isNaN(C.cons[i])) segni.push([t + ORA / 2, v.Y(C.cons[i]), COLORE_CONS]);
        return { x: t + ORA / 2, titolo: `${dataBreve(t)}, ${oraBreve(t)}–${oraBreve(t + ORA)}`, segni,
          righe: [[COLORE_CONS, `consumo: ${gkwh(C.cons[i])}`], [COLORE_PROD, `produzione: ${gkwh(C.prod[i])}`],
            [null, `medie del periodo: consumo ${gkwh(C.mediaCons)}, produzione ${gkwh(C.mediaProd)}`]] };
      },
      legenda(dest) {
        const L = h("div", "legenda legenda-grafico");
        L.append(voce(COLORE_CONS, `intensità del consumo (${nomeZona()})`, "linea"), voce(COLORE_PROD, `intensità della produzione (${nomeZona()})`, "linea"),
          voce(COLORE_CONS, "media del periodo, consumo", "linea tratto"), voce(COLORE_PROD, "media del periodo, produzione", "linea tratto"));
        dest.appendChild(L);
      },
    };
  }
  function scriviIntensita() {
    const C = st.ci, dl = $("riepilogo-intensita"), nota = $("nota-intensita-mancante");
    dl.replaceChildren();
    const riga = (t, v, n) => { const d = h("div"); d.append(h("dt", null, t)); const dd = h("dd", null, v); if (n) dd.appendChild(h("small", null, n)); d.appendChild(dd); dl.appendChild(d); };
    const vuoto = !C || (!C.ore && !C.oreProd);
    nota.hidden = !vuoto && !(C && C.incompleti);
    nota.textContent = vuoto ? "Per questo periodo non ci sono ancora i dati della ENTSO-E per l'intensità di carbonio (il server li scarica un po' al giorno, partendo dai mesi più vecchi)."
      : C.incompleti ? `In ${num(C.incompleti)} ore dei mesi del periodo mancava il flusso di almeno un collegamento: in quelle ore conta zero.` : "";
    if (vuoto) return;
    riga(`Intensità media del consumo (${nomeZona()})`, gkwh(C.mediaCons), "media delle ore del periodo");
    riga(`Intensità media della produzione (${nomeZona()})`, gkwh(C.mediaProd), "media delle ore del periodo");
    riga("Ore con l'intensità del consumo", num(C.ore), C.ore < C.T.length ? `${num(C.T.length - C.ore)} ore senza tutti i dati` : "tutte");
  }

  // ---- schema dei flussi: zone di dati/mappa/zone.json (viewBox 0 0 1000 1288), nodi esteri fuori dall'Italia
  const NODI = { NORD: [260, 190], CNOR: [400, 420], CSUD: [545, 590], SUD: [815, 640], CALA: [845, 885], SICI: [630, 1060],
    SARD: [195, 790], FR: [-95, 250], CH: [225, -60], AT: [520, -60], SI: [690, 120], COR: [170, 545], GR: [1110, 830],
    ME: [905, 400], MT: [700, 1335] };
  const SIGLE = { NORD: "Nord", CNOR: "C.-Nord", CSUD: "C.-Sud", SUD: "Sud", CALA: "Calabria", SICI: "Sicilia", SARD: "Sardegna" };
  // scala dei colori dell'intensità (g CO2/kWh): verde → giallo → rosso scuro
  const SCALA_CI = [[0, [46, 139, 87]], [150, [156, 195, 90]], [300, [232, 197, 71]], [450, [217, 130, 43]], [600, [163, 58, 43]]];
  function coloreIntensita(g) {
    if (g === null || g === undefined || Number.isNaN(g)) return null;
    const x = limita(g, 0, 600);
    let k = 0; while (k < SCALA_CI.length - 2 && x > SCALA_CI[k + 1][0]) k++;
    const [a, ca] = SCALA_CI[k], [b, cb] = SCALA_CI[k + 1], f = (x - a) / (b - a);
    return `rgb(${ca.map((c, j) => Math.round(c + (cb[j] - c) * f)).join(",")})`;
  }
  const nomeNodo = (id) => (SIGLE[id] ? (D.ix.zone.find((z) => z.id === id) || { nome: id }).nome : ((D.ix.intensita.esteri.find((e) => e.id === id) || {}).nome || id));
  // collegamenti raggruppati per coppia di nodi (Sardegna–Corsica ha due cavi): [[a, b, [[id, segno]]]]
  function coppie() {
    const m = new Map();
    for (const c of D.ix.intensita.collegamenti) {
      const [a, b] = [c.da, c.a].sort(), k = `${a}|${b}`;
      if (!m.has(k)) m.set(k, [a, b, []]);
      m.get(k)[2].push([c.id, c.da === a ? 1 : -1]);
    }
    return [...m.values()];
  }
  async function schemaFlussi() {
    const box = $("schema-flussi");
    if (st.schema && st.schema.svg.isConnected) return st.schema;
    const m = await zoneMappa();
    box.replaceChildren();
    const svg = s("svg", { viewBox: "-200 -140 1420 1540", role: "img", "aria-label": "Flussi tra le zone", class: "flussi-svg" }, box);
    const gz = s("g", { class: "flussi-zone" }, svg), gl = s("g", { class: "flussi-linee" }, svg), gf = s("g", { class: "flussi-frecce" }, svg), gn = s("g", { class: "flussi-nodi" }, svg);
    const zone = new Map();
    if (m) for (const z of m.zone) { const p = s("path", { d: z.d, class: "flussi-zona" }, gz); p.dataset.zona = z.id; zone.set(z.id, p); }
    const etichette = new Map();
    for (const [id, [x, y]] of Object.entries(NODI)) {
      const estero = !SIGLE[id];
      if (estero) {
        const e = D.ix.intensita.esteri.find((q) => q.id === id) || {};
        const c = s("circle", { cx: x, cy: y, r: 46, class: "flussi-estero", fill: coloreIntensita(e.g_kwh) || "var(--linea)" }, gn);
        s("title", {}, c).textContent = `${e.nome || id}: ${gkwh(e.g_kwh)} (media annua ${e.anno || ""}${e.come ? ", come la Francia" : ""})`;
        s("text", { x, y: y + 12, "text-anchor": "middle", class: "flussi-sigla" }, gn).textContent = id === "COR" ? "Cors." : id;
      } else {
        const t = s("text", { x, y: y - 8, "text-anchor": "middle", class: "flussi-nome" }, gn);
        t.textContent = SIGLE[id];
        const v = s("text", { x, y: y + 30, "text-anchor": "middle", class: "flussi-valore" }, gn);
        etichette.set(id, v);
      }
    }
    st.schema = { svg, zone, gl, gf, etichette };
    return st.schema;
  }
  // freccia piena (asta + punta) da p a q, larga w (unità del viewBox)
  function freccia(p, q, w, g, titolo) {
    const dx = q[0] - p[0], dy = q[1] - p[1], L = Math.hypot(dx, dy) || 1, u = [dx / L, dy / L], n = [-u[1], u[0]];
    const hl = Math.min(L * 0.45, Math.max(26, w * 2.2)), hw = Math.max(26, w * 2.4), b = [q[0] - u[0] * hl, q[1] - u[1] * hl];
    const P = (o, k) => `${(o[0] + n[0] * k).toFixed(1)},${(o[1] + n[1] * k).toFixed(1)}`;
    const poly = s("polygon", { points: [P(p, w / 2), P(b, w / 2), P(b, hw / 2), `${q[0].toFixed(1)},${q[1].toFixed(1)}`, P(b, -hw / 2), P(b, -w / 2), P(p, -w / 2)].join(" "), class: "flussi-freccia" }, g);
    s("title", {}, poly).textContent = titolo;
    return poly;
  }
  const raggio = (id) => (SIGLE[id] ? 70 : 58);
  async function disegnaFlussi(t) {
    const C = st.ci; if (!C || !C.T.length || !conIntensita()) return;
    const S = await schemaFlussi();
    if (st.ci !== C) return;
    const i = limita(Math.round((t - C.T[0]) / ORA), 0, C.T.length - 1);
    for (const [id, p] of S.zone) {
      const g = C.consZ[id] ? C.consZ[id][i] : NaN, col = coloreIntensita(g);
      p.style.fill = col || ""; p.classList.toggle("senza-dati", !col);
      p.classList.toggle("scelta", id === st.zona);
      const e = S.etichette.get(id); if (e) e.textContent = Number.isNaN(g) ? "–" : `${num(g)} g`;
    }
    S.gl.replaceChildren(); S.gf.replaceChildren();
    const righe = [];
    for (const [a, b, ids] of coppie()) {
      const pa = NODI[a], pb = NODI[b]; if (!pa || !pb) continue;
      let v = 0, c = 0;
      for (const [id, segno] of ids) { const x = C.flussi[id] ? C.flussi[id][i] : NaN; if (!Number.isNaN(x)) { v += segno * x; c++; } }
      s("line", { x1: pa[0], y1: pa[1], x2: pb[0], y2: pb[1], class: c ? "flussi-collegamento" : "flussi-collegamento senza-dati" }, S.gl);
      if (!c || Math.abs(v) < 1) continue;
      const [da, verso, mw] = v > 0 ? [a, b, v] : [b, a, -v];
      const P = NODI[da], Q = NODI[verso], L = Math.hypot(Q[0] - P[0], Q[1] - P[1]);
      const u = [(Q[0] - P[0]) / L, (Q[1] - P[1]) / L];
      const p0 = [P[0] + u[0] * raggio(da), P[1] + u[1] * raggio(da)], q0 = [Q[0] - u[0] * raggio(verso), Q[1] - u[1] * raggio(verso)];
      const w = 4 + 34 * mw / (C.maxFlusso || mw);
      const testo = `${nomeNodo(da)} → ${nomeNodo(verso)}: ${MW(mw)}`;
      const f = freccia(p0, q0, w, S.gf, testo);
      f.dataset.da = da; f.dataset.a = verso; f.dataset.mw = String(Math.round(mw));
      const mid = [(p0[0] + q0[0]) / 2 - u[1] * (w / 2 + 26), (p0[1] + q0[1]) / 2 + u[0] * (w / 2 + 26)];
      s("text", { x: mid[0], y: mid[1] + 10, "text-anchor": "middle", class: "flussi-mw" }, S.gf).textContent = num(mw);
      righe.push(testo);
    }
    const quando = `${dataBreve(C.T[i])}, ${oraBreve(C.T[i])}–${oraBreve(C.T[i] + ORA)}`;
    S.svg.setAttribute("aria-label", `Flussi tra le zone, ${quando}: ${righe.join("; ") || "nessun flusso con i dati"}`);
    $("carichi-ora-testo").textContent = `${quando}${Number.isNaN(C.cons[i]) ? "" : ` · consumo ${nomeZona()}: ${gkwh(C.cons[i])}`}`;
  }
  // ora mostrata: quella sotto il puntatore del grafico 5 (temporanea) o quella scelta (cursore, clic, indirizzo)
  function oraPredefinita() {
    const C = st.ci; if (!C || !C.T.length) return null;
    for (let i = C.T.length - 1; i >= 0; i--) if (!Number.isNaN(C.cons[i])) return C.T[i];
    for (let i = C.T.length - 1; i >= 0; i--) if (!Number.isNaN(C.prod[i])) return C.T[i];
    return C.T[C.T.length - 1];
  }
  let timerOra = 0;
  function mostraOra(t, fissa) {
    if (!st.ci || t === null) return;
    if (fissa) { st.oraScelta = t; scriviPresto(); }
    st.oraVista = t;
    const cur = $("carichi-ora"); cur.value = String(Math.round((t - st.ci.T[0]) / ORA));
    clearTimeout(timerOra);
    timerOra = setTimeout(() => disegnaFlussi(t), fissa ? 0 : 30);
  }
  const oraTesto = () => { if (st.oraScelta === null || st.oraScelta === undefined) return null; const d = locale(st.oraScelta); return `${dataIso(st.oraScelta)}T${due(d.getUTCHours())}`; };
  function leggiOra(x) {
    const m = /^(\d{4}-\d\d-\d\d)T(\d\d)$/.exec(x || ""); if (!m) return null;
    const t0 = mezzanotte(m[1]); let t = t0 + +m[2] * ORA;
    t -= (fuso(t) - fuso(t0)) * 60000;
    return Number.isFinite(t) ? t : null;
  }
  async function calcolaIntensita() {
    const sez = [radice.querySelector(".carichi-intensita"), radice.querySelector(".carichi-flussi")];
    sez.forEach((x) => { if (x) x.hidden = !conIntensita(); });
    if (!conIntensita()) { st.ci = null; return; }
    st.ci = await serieIntensita();
    const C = st.ci, cur = $("carichi-ora");
    cur.max = String(Math.max(0, C.T.length - 1));
    if (st.oraScelta !== null && st.oraScelta !== undefined && (st.oraScelta < C.T[0] || st.oraScelta > C.T[C.T.length - 1])) st.oraScelta = null;
    $("titolo-intensita").textContent = `Intensità di carbonio – ${nomeZona()}`;
    scriviIntensita();
    mostraOra(st.oraScelta !== null && st.oraScelta !== undefined ? st.oraScelta : oraPredefinita(), false);
  }
  function fattoriTesto() {
    const I = D.ix.intensita, box = $("fattori-intensita"); if (!box || box.childElementCount) return;
    const tab = (testa, righe) => {
      const t = h("table", "tabella tabella-fattori"), tr = h("tr");
      testa.forEach((x) => tr.appendChild(h("th", null, x)));
      t.appendChild(h("thead")).appendChild(tr);
      const tb = t.appendChild(h("tbody"));
      righe.forEach((r) => { const x = h("tr"); r.forEach((c) => x.appendChild(h("td", null, c))); tb.appendChild(x); });
      return t;
    };
    box.append(h("p", null, `Fattori diretti (solo combustione) per tipo di produzione, produzione ${I.base === "lorda" ? "lorda" : "netta"}, ultimo anno della serie (per ogni ora vale l'anno più vicino):`),
      tab(["Tipo", "g CO₂/kWh", "Anno", "Fonte"], I.fattori.map((f) => [f.nome, num(f.g_kwh), String(f.anno), f.tabella])),
      h("p", null, "Estero: intensità media annua della produzione del paese (prima versione; la Corsica fa da passaggio tra la Sardegna e il Centro-Nord e vale come la Francia solo per quello che manda in più):"),
      tab(["Paese", "g CO₂/kWh", "Anno", "Fonte"], I.esteri.map((e) => [e.nome, num(e.g_kwh), String(e.anno), e.come ? "come la Francia" : e.fonte])),
      h("p", null, "Metodo del consumo: in ogni zona la produzione e l'energia arrivata dalle altre zone e dall'estero si mescolano; tutto quello che esce, consumo della zona compreso, ha la stessa intensità («flow-tracing», come la metodologia pubblica di Electricity Maps). Idroelettrico da pompaggio a zero (l'energia per pompare è già contata nel consumo della zona quando viene assorbita); accumuli esclusi; rifiuti con la sola parte non rinnovabile, stimata sui dati ISPRA 2024. Un collegamento senza dati in un'ora conta zero."));
    $("fonte-intensita").textContent = "Fonte: elaborazione EuGEnio su dati ENTSO-E/Terna e fattori ISPRA (Rapporto 430/2026, CC BY 4.0); estero: EEA ed Ember (CC BY 4.0). Produzione per tipo (A75) e flussi fisici (A11) della ENTSO-E Transparency Platform, trasmessi da Terna: solo per questa elaborazione, non si scaricano.";
    const L = $("legenda-flussi"); L.replaceChildren();
    const sc = h("span", "scala-intensita"), barra = h("i", "barra-intensita");
    barra.style.background = `linear-gradient(to right, ${SCALA_CI.map(([g]) => `${coloreIntensita(g)} ${100 * g / 600}%`).join(", ")})`;
    sc.append("intensità del consumo: ", h("small", null, "0"), barra, h("small", null, "600+ g CO₂/kWh"));
    const fr = h("span"), fi = h("i", "freccia-legenda"); fr.append(fi, "flusso nel verso della freccia, largo in proporzione ai MW (numero: MW medi dell'ora)");
    const gr = h("span"), gi = h("i", "linea tratto"); gi.style.color = "var(--tenue)"; gr.append(gi, "collegamento senza dati nell'ora");
    L.append(sc, fr, gr);
  }

  // ---- tratti senza dati (22/11/2026, Paolo: il buco del 14–15 gennaio 2026): rettangoli tratteggiati con la scritta
  // «dati mancanti» al posto di un vuoto che non si capisce; elenco dei tratti nella nota sotto lo stato della metà
  const mancaFonti = (i) => st.ix.voci.some((q) => Number.isNaN(st.serieIt.F[q.id][i]));
  function tratti(S, manca) {
    const out = [];
    for (let i = 0; i < S.T.length;) {
      if (!manca(i)) { i++; continue; }
      let j = i; while (j < S.T.length && manca(j)) j++;
      out.push([i, j]); i = j;
    }
    return out;
  }
  function tratteggia(v, S, manca) {
    const dt = st.passo * 60000, i0 = Math.max(0, cerca(S.T, v.x0 - dt)), i1 = Math.min(S.T.length, cerca(S.T, v.x1) + 1);
    let pid = null;
    for (let i = i0; i < i1;) {
      if (!manca(i)) { i++; continue; }
      let j = i; while (j < i1 && manca(j)) j++;
      if (!pid) {
        pid = `tratteggio-${Math.random().toString(36).slice(2, 9)}`;
        const pat = s("pattern", { id: pid, patternUnits: "userSpaceOnUse", width: 8, height: 8, patternTransform: "rotate(45)" }, s("defs", {}, v.corpo));
        s("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "var(--tenue)", "stroke-width": 2.5 }, pat);
      }
      const xa = Math.max(v.area[0], v.X(S.T[i])), xb = Math.min(v.area[2], v.X(S.T[j - 1] + dt));
      s("rect", { x: xa, y: v.area[1], width: Math.max(1.5, xb - xa), height: v.area[3] - v.area[1], fill: `url(#${pid})`, "fill-opacity": 0.6, class: "carichi-mancanti-area" }, v.corpo);
      if (xb - xa > 96) s("text", { x: (xa + xb) / 2, y: (v.area[1] + v.area[3]) / 2, "text-anchor": "middle", class: "carichi-mancanti-testo" }, v.corpo).textContent = "dati mancanti";
      i = j;
    }
  }
  function scriviMancanti(S) {
    const dt = st.passo * 60000, nota = $("carichi-mancanti");
    const testo = (tt) => { const p = tt.slice(0, 4).map(([i, j]) => testoFinestra(S.T[i], S.T[j - 1] + dt)); if (tt.length > 4) p.push(`e altri ${num(tt.length - 4)} tratti`); return p.join("; "); };
    const car = tratti(S, (i) => Number.isNaN(S.L[i])), fon = tratti(S, mancaFonti), righe = [];
    if (car.length) righe.push(`potenza richiesta (${nomeZona()}): ${testo(car)}`);
    if (fon.length) righe.push(`produzione per fonte: ${testo(fon)}`);
    nota.hidden = !righe.length;
    nota.textContent = righe.length ? `Dati mancanti nel periodo – ${righe.join("; ")}. Terna non li ha pubblicati: il server riprova a scaricarli ogni giorno e i grafici delle fonti li mostrano tratteggiati.` : "";
  }

  // ---- fonti accese e spente
  function accendiFonti(ids, si) {
    for (const id of ids) { if (si) st.spente.delete(id); else st.spente.add(id); }
    document.querySelectorAll(`input[data-fonte][data-lato="${k}"]`).forEach((c) => { c.checked = !st.spente.has(c.dataset.fonte); });
    document.querySelectorAll(`[data-fonte-legenda][data-lato="${k}"]`).forEach((e) => e.classList.toggle("spenta", st.spente.has(e.dataset.fonteLegenda)));
    st.finestra.grafici.forEach((g) => g.aggiornaCopie());
    const n = st.spente.size, tutte = st.ix.voci.length;
    annuncio.textContent = n === 0 ? "Tutte le fonti accese" : n === tutte ? "Tutte le fonti spente" : `${num(tutte - n)} fonti accese su ${num(tutte)}`;
    scriviPresto();
  }
  // energia di ogni fonte nella finestra visibile (quarti d'ora che cominciano dentro la finestra), accanto alle caselle
  function scriviEnergie() {
    const S = st.serieIt; if (!S || !S.T.length) return;
    const [x0, x1] = st.finestra.vista || dominioFonti(), i0 = cerca(S.T, x0), i1 = cerca(S.T, x1), h0 = st.passo / 60;
    for (const q of st.ix.voci) {
      let e = 0, c = 0;
      const a = S.F[q.id];
      for (let i = i0; i < i1; i++) if (!Number.isNaN(a[i])) { e += a[i] * h0; c++; }
      const g = e / 1000, t = c ? ` · ${num(g, Math.abs(g) >= 100 ? 0 : Math.abs(g) >= 10 ? 1 : 2)} GWh` : "";
      document.querySelectorAll(`[data-energia="${q.id}"][data-lato="${k}"]`).forEach((x) => { x.textContent = t; });
    }
  }

  // ---- finestra dei due grafici delle fonti: pulsanti e cursore «Sposta di un mese»
  // giorno AAAA-MM-GG spostato di k mesi indietro (giorno del mese tenuto, o l'ultimo del mese se non c'è)
  // ultimo giorno con i dati delle fonti nel periodo (tutte le fonti), altrimenti l'ultimo del periodo
  // ultimo giorno con i dati di tutte le fonti: nella serie, se il periodo arriva in fondo all'archivio; altrimenti quello
  // dell'archivio (dall'indice: ultimo mese con le fonti)
  function ultimoGiornoFonti() {
    const S = st.serieIt, voci = st.ix.voci;
    if (S && S.T.length && st.a >= st.ultimoGiorno) {
      for (let i = S.T.length - 1; i >= 0; i--) if (!voci.some((q) => Number.isNaN(S.F[q.id][i]))) return dataIso(S.T[i]);
    }
    return D.ultimoGiornoFonti || st.ultimoGiorno;
  }
  const FINESTRE = { giorno: (u) => u, settimana: (u) => giorniIndietro(u, 6), mese: (u) => mesiIndietro(giornoDopo(u), 1),
    trimestre: (u) => mesiIndietro(giornoDopo(u), 3), anno: (u) => mesiIndietro(giornoDopo(u), 12) };
  const archivio = () => [mezzanotte(st.primoGiorno), mezzanotte(giornoDopo(st.ultimoGiorno))];
  // finestra di un pulsante, in tutto l'archivio (22/11/2026 b): dall'ultimo giorno con i dati delle fonti indietro
  function finestraDi(tipo) {
    if (tipo === "tutto" || !FINESTRE[tipo]) return dominioFonti();
    const u = ultimoGiornoFonti();
    return [Math.max(archivio()[0], mezzanotte(FINESTRE[tipo](u))), mezzanotte(giornoDopo(u))];
  }
  // finestra dentro il periodo scelto
  function vaiFinestra(a, b) {
    const g = st.finestra.grafici[0]; if (!g) return;
    const [d0, d1] = dominioFonti();
    if (b - a >= d1 - d0 - 1000) g.reset(); else g.imposta(a, b);
  }
  // (22/11/2026 b, Paolo: «tornare indietro a tutti gli anni») pulsanti e cursore scorrono su tutto l'archivio: se la
  // finestra esce dal periodo Dal/al, il periodo si sposta con la stessa lunghezza in giorni (più lungo se la finestra non
  // ci sta), si ricalcola e la finestra si rimette dopo il calcolo
  function vaiA(a, b) {
    const [d0, d1] = dominioFonti();
    if (st.serieIt && st.serieIt.T.length && a >= d0 - 1000 && b <= d1 + 1000) { vaiFinestra(a, b); return; }
    const n = giorniTra(st.da, st.a) + 1;
    let fine = dataIso(b - 1), ini = giorniIndietro(fine, n - 1);
    if (ini > dataIso(a)) ini = dataIso(a);
    if (ini < st.primoGiorno) { ini = st.primoGiorno; const f = giorniIndietro(ini, -(n - 1)); if (f > fine) fine = f; }
    if (fine > st.ultimoGiorno) fine = st.ultimoGiorno;
    st.da = ini; st.a = fine; st.finestraIniziale = [a, b];
    scriviDate(); indirizzo(); calcola();
  }
  const vistaFonti = () => st.finestra.vista || dominioFonti();
  // posizioni del cursore in tutto l'archivio: la finestra con la larghezza di adesso (tutto il periodo, se non è
  // ingrandita), che finisce alla fine dell'archivio e poi un mese prima a ogni scatto; l'ultima comincia all'inizio
  // dell'archivio. Dalla più vecchia alla più recente.
  function posizioni() {
    const [A0, A1] = archivio(), [a, b] = vistaFonti(), w = b - a;
    if (w >= A1 - A0 - 1000) return [];
    const out = [];
    for (let j = 0; j < 1200; j++) {
      const e = j === 0 ? A1 : mezzanotte(mesiIndietro(dataIso(A1), j));
      if (e - w <= A0) break;
      out.push([e - w, e]);
    }
    out.push([A0, A0 + w]);
    return out.reverse();
  }
  function scriviFinestra() {
    if (!st.serieIt || !st.serieIt.T.length) return;
    const [a, b] = vistaFonti(), cur = $("carichi-scorri"), out = $("carichi-scorri-testo");
    $("carichi-finestre").querySelectorAll("[data-finestra]").forEach((x) => {
      const [p, q] = finestraDi(x.dataset.finestra);
      x.setAttribute("aria-pressed", String(x.dataset.finestra === "tutto" ? !st.finestra.vista : Math.abs(p - a) < 60000 && Math.abs(q - b) < 60000));
    });
    st.posizioni = posizioni();
    const P = st.posizioni, testo = testoFinestra(a, b);
    if (P.length < 2) {
      cur.disabled = true; cur.max = "0"; cur.value = "0";
      cur.setAttribute("aria-valuetext", `tutto l'archivio, ${testo}`);
      out.textContent = testo;
    } else {
      let j = 0;
      P.forEach(([, e], i) => { if (Math.abs(e - b) < Math.abs(P[j][1] - b)) j = i; });
      cur.disabled = false; cur.max = String(P.length - 1); cur.value = String(j);
      cur.setAttribute("aria-valuetext", testo);
      out.textContent = testo;
    }
    scriviEnergie();
  }
  let timerIndirizzo = 0;
  function scriviPresto() {
    clearTimeout(timerIndirizzo);
    timerIndirizzo = setTimeout(() => { if (st.pronto) { indirizzo(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); } }, 300);
  }
  st.finestra = { vista: null, grafici: [], suCambio: () => { scriviFinestra(); scriviPresto(); } };
  // finestra nell'indirizzo: finestra=AAAA-MM-GG_AAAA-MM-GG (giorni interi, fine compresa) o con l'ora, AAAA-MM-GGTHHMM
  // (l'istante esatto, ora italiana); niente parametro = tutto il periodo
  function finestraTesto() {
    if (!st.finestra.vista) return null;
    const [a, b] = st.finestra.vista.map((t) => Math.round(t / 60000) * 60000);
    const ora = (t) => { const d = locale(t); return `T${due(d.getUTCHours())}${due(d.getUTCMinutes())}`; };
    return `${dataIso(a)}${aMezzanotte(a) ? "" : ora(a)}_${aMezzanotte(b) ? dataIso(b - 1) : dataIso(b) + ora(b)}`;
  }
  // ------------------------------------------------------------------ testo
  const nomeZona = () => (st.ix.zone.find((z) => z.id === st.zona) || { nome: "Italia" }).nome;
  const periodoTesto = () => `dal ${dataBreve(mezzanotte(st.da))} al ${dataBreve(mezzanotte(st.a))}`;
  function scriviRiepilogo(R) {
    const dl = $("riepilogo-carichi"); dl.replaceChildren();
    const riga = (t, v, nota) => { const d = h("div"); d.append(h("dt", null, t)); const dd = h("dd", null, v); if (nota) dd.appendChild(h("small", null, nota)); d.appendChild(dd); dl.appendChild(d); };
    const unita = st.passo === 15 ? "quarti d'ora" : "ore";
    riga("Energia richiesta", R.energia >= 1e6 ? `${num(R.energia / 1e6, 2)} TWh` : `${num(R.energia / 1e3, 1)} GWh`);
    riga("Potenza massima", MW(R.mx), R.tmx !== null ? `${dataBreve(R.tmx)}, ${oraBreve(R.tmx)}` : "");
    riga("Potenza minima", MW(R.mn), R.tmn !== null ? `${dataBreve(R.tmn)}, ${oraBreve(R.tmn)}` : "");
    riga("Potenza media", MW(R.media), Number.isFinite(R.mx) && R.mx ? `${pc(100 * R.media / R.mx)} della massima` : "");
    const energiaTesto = (e) => (e >= 1e6 ? `${num(e / 1e6, 2)} TWh` : `${num(e / 1e3, 1)} GWh`);
    const lf = luogoFonti(), zf = lf !== "Italia";
    if (R.ren) riga(`Energia da fonti rinnovabili (${lf})`, energiaTesto(R.ren.energia),
      `${pc(R.ren.suProduzione)} della produzione ${zf ? "della zona" : "nazionale"}${R.ren.suRichiesta !== null ? ` · ${pc(R.ren.suRichiesta)} della richiesta ${zf ? "della zona" : "dell'Italia"}` : ""}`);
    else riga(`Energia da fonti rinnovabili (${lf})`, "–", "produzione per fonte non disponibile nel periodo");
    const nota = $("nota-rinnovabili");
    nota.textContent = `Fonti rinnovabili: bioenergie, idroelettrico (come lo pubblica Terna nella produzione rinnovabile: comprende `
      + `la parte da pompaggio, che Terna non separa), geotermico, eolico e fotovoltaico, autoconsumi compresi; esclusi il `
      + `termoelettrico tradizionale e il saldo con l'estero, i pompaggi e gli accumuli. La percentuale è sulla produzione `
      + `nazionale (rinnovabili più termoelettrico) negli stessi quarti d'ora; c'è anche quella sulla potenza richiesta `
      + `${zf ? "della zona" : "dell'Italia"}. ${zf ? "Valori della zona dalla ENTSO-E Transparency Platform (dati di Terna)" : "Valori dell'Italia (Terna); per una zona servono i dati ENTSO-E del periodo"}, e per tutte `
      + `le fonti, anche quelle spente nei grafici.${R.ren && R.ren.quarti < R.n ? ` Contano i ${num(R.ren.quarti)} ${unita} con tutte le fonti.` : ""}`;
    riga(st.passo === 15 ? "Quarti d'ora" : "Ore", num(R.c), R.c < R.n ? `${num(R.n - R.c)} ${unita} senza dati` : "tutti con i dati");
  }

  // ------------------------------------------------------------------ calcolo e disegno
  async function calcola() {
    const mio = ++st.giro;
    stato("Calcolo…");
    scriviAnno();
    try {
      const S = await serie();
      if (mio !== st.giro) return;
      st.serie = S; st.serieIt = { ...S, L: S.LI };
      await calcolaIntensita();
      if (mio !== st.giro) return;
      st.profTot = profilo(S); st.durTot = durata(S);           // totale: potenza richiesta della zona
      st.prof = profilo(serieScelta(S)); st.dur = durata(serieScelta(S));
      scriviRiepilogo(riepilogo(S));
      titoliScelta();
      $("titolo-assoluti").textContent = `Potenza per fonte – ${luogoFonti()}`;
      $("titolo-fonti").textContent = `Fonti di produzione – ${luogoFonti()}`;
      $("nota-zona-fonti").hidden = st.zona === "ITA" || S.zonaFonti;
      const g = st.grafici, periodo = `${st.da}|${st.a}`;
      if (!g.profilo) {
        const conVista = (cfg, chiave) => Object.assign(cfg, { lato: st.k, propaga: () => propagaVista(st, chiave) });
        g.profilo = grafico($("grafico-profilo"), conVista(cfgProfilo(), "profilo"));
        g.durata = grafico($("grafico-durata"), conVista(cfgDurata(), "durata"));
        g.assoluti = grafico($("grafico-assoluti"), conVista(cfgAssoluti(), "assoluti"));
        g.fonti = grafico($("grafico-fonti"), conVista(cfgFonti(), "fonti"));
        if (conIntensita()) {
          g.intensita = grafico($("grafico-intensita"), conVista(cfgIntensita(), "intensita"));
          fattoriTesto();
          const box = $("grafico-intensita");
          box.addEventListener("pointerleave", () => { if (st.ci) mostraOra(st.oraScelta ?? oraPredefinita(), false); });
          let xGiu = 0;                     // un clic fissa l'ora; un trascinamento (spostamento del grafico) no
          box.addEventListener("pointerdown", (e) => { xGiu = e.clientX; }, true);
          box.addEventListener("click", (e) => { if (Math.abs(e.clientX - xGiu) <= 4 && st.ci && st.oraVista !== null && st.oraVista !== undefined) mostraOra(st.oraVista, true); });
        }
      } else {
        g.profilo.vista = g.profilo.vista && st.passoPrima === st.passo ? g.profilo.vista : null;
        g.durata.vista = null;
        // (22/11/2026) la finestra delle fonti (tempi, sempre dell'Italia) resta col cambio di zona o di passo
        if (st.periodoPrima !== periodo) st.finestra.vista = null;
        Object.values(g).forEach((x) => x.ridisegna());
      }
      // finestra dell'indirizzo o di un pulsante / del cursore fuori dal periodo di prima: dentro il periodo nuovo
      if (st.finestraIniziale) { const [a, b] = st.finestraIniziale; st.finestraIniziale = null; vaiFinestra(a, b); }
      st.passoPrima = st.passo; st.periodoPrima = periodo;
      scriviFinestra();
      scriviMancanti(S);
      const senza = S.T.length && Array.from(S.L).every(Number.isNaN);
      const ultimo = st.mesi[st.mesi.length - 1];
      stato(senza ? "Nessun dato nel periodo scelto." : `Dati di Terna fino al ${dataBreve(ultimo.t0 + (ultimo.n - 1) * Q)}, ${oraBreve(ultimo.t0 + (ultimo.n - 1) * Q)} (aggiornati il ${new Date(st.ix.aggiornato).toLocaleDateString("it-IT")}).`, !!senza);
    } catch (e) {
      if (mio === st.giro) stato(`Errore nel caricamento dei dati: ${e.message}`, true);
    }
  }

  const spenteTesto = () => (st.ix ? st.ix.voci.filter((q) => st.spente.has(q.id)).map((q) => q.id).join(",") : "") || null;
  // parametri della metà nell'indirizzo (la destra con «2» in fondo: zona2, da2, …); i predefiniti no (Italia, quarti
  // d'ora, tutto il periodo, tutte le fonti accese); prima dei grafici la finestra dell'indirizzo resta
  function parametri() {
    return { [`zona${P}`]: st.zona === "ITA" ? null : st.zona, [`da${P}`]: st.da, [`a${P}`]: st.a,
      [`passo${P}`]: st.passo === 15 ? null : String(st.passo),
      [`finestra${P}`]: st.grafici.assoluti ? finestraTesto() : undefined, [`spente${P}`]: spenteTesto(),
      [`spenteprof${P}`]: (st.ix ? st.ix.voci.filter((q) => st.spenteProf.has(q.id)).map((q) => q.id).join(",") : "") || null,
      [`ora${P}`]: st.ci ? oraTesto() : (st.oraIniziale || null) };
  }
  function scegliZona(id, perMappa = false) {
    if (!st.ix.zone.some((z) => z.id === id)) id = "ITA";
    st.zona = id;
    $("carichi-zona").value = id;
    evidenzia(); if (!perMappa) indirizzo(); calcola();
  }
  // ------------------------------------------------------------------ comandi
  function periodoValido(da, a) {
    const min = st.primoGiorno, max = st.ultimoGiorno;
    const ok = (x) => /^\d{4}-\d\d-\d\d$/.test(x || "");
    da = ok(da) ? da : null; a = ok(a) ? a : null;
    if (!a || a > max) a = max;
    if (a < min) a = min;
    if (!da) { const [y, m, d] = a.split("-").map(Number); da = new Date(Date.UTC(y - 1, m - 1, d + 1)).toISOString().slice(0, 10); }
    if (da < min) da = min;
    if (da > a) [da, a] = [a, da];
    return [da, a];
  }
  function ultimi12() { [st.da, st.a] = periodoValido(null, st.ultimoGiorno); scriviDate(); indirizzo(); calcola(); }
  function scriviDate() {
    for (const [id, v] of [["carichi-da", st.da], ["carichi-a", st.a]]) { const i = $(id); i.min = st.primoGiorno; i.max = st.ultimoGiorno; i.value = v; }
    scriviAnno();
  }
  // (22/11/2026 b, Paolo) anno intero: menu dell'anno e «‹ ›» (anno precedente e successivo) che scrivono Dal/al
  const anniArchivio = () => { const out = []; for (let y = +st.primoGiorno.slice(0, 4); y <= +st.ultimoGiorno.slice(0, 4); y++) out.push(y); return out; };
  const limitiAnno = (y) => [`${y}-01-01` < st.primoGiorno ? st.primoGiorno : `${y}-01-01`, `${y}-12-31` > st.ultimoGiorno ? st.ultimoGiorno : `${y}-12-31`];
  function annoScelto() {
    const y = +st.da.slice(0, 4), [a, b] = limitiAnno(y);
    return st.da === a && st.a === b ? y : null;
  }
  function scegliAnno(y) {
    if (!anniArchivio().includes(y)) return;
    [st.da, st.a] = limitiAnno(y); scriviDate(); indirizzo(); calcola();
  }
  const annoPrima = () => { const y = annoScelto(); return y !== null ? y - 1 : +st.a.slice(0, 4) - 1; };
  const annoDopo = () => { const y = annoScelto(); return y !== null ? y + 1 : +st.a.slice(0, 4); };
  function scriviAnno() {
    if (!st.da || !D.ix) return;
    const sel = $("carichi-anno"), y = annoScelto(), anni = anniArchivio();
    if (sel.options.length !== anni.length + 1) {
      sel.replaceChildren(new Option("Anno…", ""), ...anni.map((x) => new Option(String(x), String(x))));
    }
    sel.value = y === null ? "" : String(y);
    $("anno-prima").disabled = !anni.includes(annoPrima());
    $("anno-dopo").disabled = !anni.includes(annoDopo()) || annoDopo() === y;
  }

  // ------------------------------------------------------------------ avvio della metà
  function avvia(q) {
    const z = (q.get(`zona${P}`) || "").toUpperCase();
    st.zona = st.ix.zone.some((x) => x.id === z) ? z : "ITA";
    st.passo = q.get(`passo${P}`) === "60" ? 60 : 15;
    [st.da, st.a] = periodoValido(q.get(`da${P}`), q.get(`a${P}`));
    (q.get(`spente${P}`) || "").split(",").forEach((id) => { if (st.ix.voci.some((v) => v.id === id)) st.spente.add(id); });
    (q.get(`spenteprof${P}`) || "").split(",").forEach((id) => { if (st.ix.voci.some((v) => v.id === id)) st.spenteProf.add(id); });
    st.finestraIniziale = leggiFinestra(q.get(`finestra${P}`));
    st.oraScelta = leggiOra(q.get(`ora${P}`)); st.oraIniziale = st.oraScelta === null ? null : q.get(`ora${P}`);
    $("carichi-ora").addEventListener("input", (e) => { if (st.ci) mostraOra(st.ci.T[+e.target.value], true); });
    const sel = $("carichi-zona");
    sel.replaceChildren(...st.ix.zone.map((x) => new Option(x.id === "ITA" ? "Italia (tutte le zone)" : x.nome, x.id)));
    sel.value = st.zona;
    sel.addEventListener("change", () => scegliZona(sel.value));
    $("carichi-quarti").checked = st.passo === 15;
    scriviDate();
    const date = () => { [st.da, st.a] = periodoValido($("carichi-da").value || st.da, $("carichi-a").value || st.a); scriviDate(); indirizzo(); calcola(); };
    $("carichi-da").addEventListener("change", date);
    $("carichi-a").addEventListener("change", date);
    $("ultimi-12").addEventListener("click", ultimi12);
    $("carichi-anno").addEventListener("change", (e) => { if (e.target.value) scegliAnno(+e.target.value); });
    $("anno-prima").addEventListener("click", () => scegliAnno(annoPrima()));
    $("anno-dopo").addEventListener("click", () => scegliAnno(annoDopo()));
    $("carichi-quarti").addEventListener("change", (e) => { st.passo = e.target.checked ? 15 : 60; indirizzo(); calcola(); });
    $("carichi-finestre").querySelectorAll("[data-finestra]").forEach((b) => b.addEventListener("click", () => vaiA(...finestraDi(b.dataset.finestra))));
    $("carichi-scorri").addEventListener("input", (e) => { const p = st.posizioni && st.posizioni[+e.target.value]; if (p) vaiA(p[0], p[1]); });
  }
  Object.assign(st, { calcola, avvia, parametri, scegliZona, finestraDi, finestraTesto, spenteTesto, nomeZona, stato,
    posizioniCursore: () => st.posizioni, radice, mostraOra, oraTesto });
  return st;
  }   // fine di creaLato

  // ================================================================== parti comuni alle due metà
  function indirizzo() {
    const u = new URL(location.href);
    for (const L of D.lati) {
      for (const [k, v] of Object.entries(L.parametri())) {
        if (v === undefined) continue;                     // finestra prima dei grafici: resta com'è
        if (v === null || v === "") u.searchParams.delete(k); else u.searchParams.set(k, v);
      }
    }
    if (u.href !== location.href) history.replaceState(null, "", u);
  }

  // metà destra: copia della sinistra (comandi, sezioni, grafici vuoti) con gli identificativi e i riferimenti con «-2»
  function copiaMeta() {
    const sx = $("carichi-lato"), dx = $("carichi-lato-2");
    if (!sx || !dx || dx.childElementCount) return;
    const c = sx.cloneNode(true);
    const rinomina = (v) => v.split(/\s+/).map((x) => (x ? `${x}-2` : x)).join(" ");
    c.querySelectorAll("[id]").forEach((e) => { e.id += "-2"; });
    for (const a of ["for", "aria-labelledby", "aria-describedby", "aria-controls"]) {
      c.querySelectorAll(`[${a}]`).forEach((e) => e.setAttribute(a, rinomina(e.getAttribute(a))));
    }
    c.querySelector(".comandi-carichi").setAttribute("aria-label", "Scelte della metà destra");
    dx.append(...c.childNodes);
  }

  // ------------------------------------------------------------------ piccola mappa delle zone (comune alle due metà)
  // (22/11/2026 b, Paolo) il clic su una zona la sceglie in tutte e due le metà (un secondo clic, con la zona già in tutte
  // e due, torna all'Italia); le zone delle due metà sono evidenziate con due stili (sinistra: bordo pieno scuro, destra:
  // bordo tratteggiato colorato; la stessa zona in tutte e due: bordo pieno colorato e spesso) e spiegate sotto la mappa
  // zone.json letto una volta sola (piccola mappa e schemi dei flussi delle due metà); null se non c'è
  function zoneMappa() {
    if (!D.zoneMappa) D.zoneMappa = fetch(conV("dati/mappa/zone.json")).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).catch(() => null);
    return D.zoneMappa;
  }
  async function minimappa() {
    const box = $("minimappa-zone");
    const m = await zoneMappa();
    if (!m) { box.remove(); return; }
    box.innerHTML = '<div class="minimappa-etichetta" role="status"></div>' +
      '<div class="minimappa-comandi"><button type="button" data-z="1.6" title="Ingrandisci" aria-label="Ingrandisci la piccola mappa">+</button>' +
      '<button type="button" data-z="0.625" title="Rimpicciolisci" aria-label="Rimpicciolisci la piccola mappa">−</button>' +
      '<button type="button" data-z="0" title="Ripristina la vista" aria-label="Ripristina la vista della piccola mappa">⟲</button></div>';
    const et = box.querySelector(".minimappa-etichetta");
    const svg = s("svg", { viewBox: m.viewBox.join(" "), role: "group", "aria-label": "Scegli la zona di mercato (per tutte e due le metà)" });
    box.prepend(svg);
    const g = s("g", {}, svg);
    D.percorsi = new Map();
    const tutte = (id) => D.lati.every((L) => L.zona === id);
    const scegli = (id) => { const n = tutte(id) ? "ITA" : id; D.lati.forEach((L) => L.scegliZona(n, true)); indirizzo(); };
    for (const z of m.zone) {
      const p = s("path", { d: z.d, fill: `var(--reg-${COLORE_ZONA[z.id] || "08"})`, tabindex: "0", role: "button", "aria-label": `Zona ${z.nome}` }, g);
      p.dataset.zona = z.id;
      D.percorsi.set(z.id, p);
      const nomeEt = () => (tutte(z.id) ? `${z.nome}: clic per tornare all'Italia` : `Zona ${z.nome}`);
      p.addEventListener("mousemove", (e) => {
        const b = box.getBoundingClientRect();
        et.textContent = nomeEt(); et.style.display = "block";
        et.style.left = `${Math.max(0, Math.min(e.clientX - b.left + 10, b.width - et.offsetWidth))}px`;
        et.style.top = `${Math.max(0, e.clientY - b.top - 28)}px`;
      });
      p.addEventListener("mouseleave", () => { et.style.display = "none"; });
      p.addEventListener("focus", () => { et.textContent = nomeEt(); et.style.display = "block"; et.style.left = "0"; et.style.top = "0"; });
      p.addEventListener("blur", () => { et.style.display = "none"; });
      p.addEventListener("click", () => scegli(z.id));
      p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); scegli(z.id); } });
    }
    if (E && E.zoomabile) {
      const vb = m.viewBox.map(Number);
      const z = E.zoomabile(svg, { limiti: () => vb, ritorno: () => vb, minimo: 1 / 12,
        suCambio: (f) => { svg.style.setProperty("--tratto-mm", (1.2 * f).toFixed(3)); box.classList.toggle("ingrandita", f < 0.999); } });
      box.querySelectorAll(".minimappa-comandi button[data-z]").forEach((b) => b.addEventListener("click", () => z.zoom(+b.dataset.z)));
    } else box.querySelector(".minimappa-comandi").remove();
    evidenzia();
  }
  function evidenzia() {
    const [s0, s1] = D.lati.map((L) => L.zona);
    const leg = $("minimappa-legenda");
    if (leg && D.lati.length === 2) {
      const nome = (id) => (D.ix.zone.find((z) => z.id === id) || { nome: "Italia" }).nome;
      const voceL = (cls, t) => { const sp = h("span", "voce-meta"); sp.append(h("i", cls), t); return sp; };
      leg.replaceChildren();
      if (s0 === s1) leg.append(voceL(s0 === "ITA" ? "meta-italia" : "meta-tutte", s0 === "ITA" ? "Tutte e due le metà: Italia (tutte le zone)" : `Tutte e due le metà: ${nome(s0)}`));
      else leg.append(voceL(s0 === "ITA" ? "meta-italia" : "meta-sx", `Sinistra: ${s0 === "ITA" ? "Italia (tutte le zone)" : nome(s0)}`),
        voceL(s1 === "ITA" ? "meta-italia" : "meta-dx", `Destra: ${s1 === "ITA" ? "Italia (tutte le zone)" : nome(s1)}`));
    }
    if (!D.percorsi) return;
    D.percorsi.forEach((p, id) => {
      const a = id === s0, b = id === s1;
      p.classList.toggle("attiva", a || b);
      p.classList.toggle("meta-sx", a && !b); p.classList.toggle("meta-dx", b && !a); p.classList.toggle("meta-tutte", a && b);
      p.setAttribute("aria-pressed", String(a && b));
      p.setAttribute("aria-label", `Zona ${(D.ix.zone.find((z) => z.id === id) || {}).nome || id}${a && b ? " (scelta in tutte e due le metà)" : a ? " (scelta nella metà sinistra)" : b ? " (scelta nella metà destra)" : ""}`);
    });
    for (const id of [s0, s1]) { const p = D.percorsi.get(id); if (p) p.parentNode.appendChild(p); }
    const box = $("minimappa-zone");
    if (box) { box.classList.toggle("tutta-italia", s0 === "ITA" && s1 === "ITA"); box.classList.toggle("con-scelta", s0 !== "ITA" || s1 !== "ITA"); }
  }

  // (10/12/2026, 12:26, Paolo) una pagina sola che scorre tutta insieme: le due metà restano affiancate ma non hanno più
  // barre proprie; tolti «Riallinea le due metà» (22/11 c) e «Scorri insieme le due metà» (10/12, 08:34).
  // (10/12/2026, 12:39, Paolo: «se muovo lo zoom in un grafico le due metà si disallineano») i pezzi corrispondenti delle
  // due metà (scelte e sezioni, figli diretti nello stesso ordine) hanno la stessa altezza, la più alta delle due: una
  // legenda o una nota che va a capo da una parte sola non sposta più tutto quello che c'è sotto. Si rifà a ogni cambio
  // d'altezza (ResizeObserver); col telefono, una metà sotto l'altra, niente.
  const unaColonna = window.matchMedia("(max-width: 860px)");
  let allineaInAttesa = false;
  function allineaMeta() {
    allineaInAttesa = false;
    const sx = $("carichi-lato"), dx = $("carichi-lato-2");
    if (!sx || !dx) return;
    const a = [...sx.children], b = [...dx.children];
    for (const e of [...a, ...b]) e.style.minHeight = "";
    if (unaColonna.matches) return;
    const n = Math.min(a.length, b.length), alte = [];
    for (let i = 0; i < n; i++) alte.push(a[i].hidden || b[i].hidden ? 0 : Math.max(a[i].offsetHeight, b[i].offsetHeight));
    for (let i = 0; i < n; i++) if (alte[i]) { a[i].style.minHeight = `${alte[i]}px`; b[i].style.minHeight = `${alte[i]}px`; }
  }
  function allineaPresto() { if (!allineaInAttesa) { allineaInAttesa = true; requestAnimationFrame(allineaMeta); } }
  function osservaMeta() {
    const sx = $("carichi-lato"), dx = $("carichi-lato-2");
    if (!sx || !dx || !window.ResizeObserver) return;
    const ro = new ResizeObserver(allineaPresto);       // un pezzo che cresce (immagini, grafici, larghezza della finestra)
    for (const e of [...sx.children, ...dx.children]) ro.observe(e);
    // un pezzo che si accorcia non cambia altezza (la tiene il min-height): lo dice il cambio di contenuto
    if (window.MutationObserver) {
      const mo = new MutationObserver(allineaPresto);
      for (const L of [sx, dx]) mo.observe(L, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["hidden", "class"] });
    }
    unaColonna.addEventListener("change", allineaPresto);
    allineaPresto();
  }

  async function avvio() {
    try { D.ix = await json("indice.json"); } catch {
      senzaDati("I dati di Terna non sono ancora disponibili su questo server (li prepara il worker una volta al giorno).");
      return;
    }
    D.mesi = (D.ix.mesi || []).map((m) => ({ ...m, t0: Date.parse(m.inizio) }));
    if (!D.mesi.length) { senzaDati("Nessun dato di Terna disponibile su questo server."); return; }
    const ult = D.mesi[D.mesi.length - 1], ultF = D.mesi.filter((m) => m.fonti).pop();
    D.primoGiorno = dataIso(D.mesi[0].t0);
    D.ultimoGiorno = dataIso(ult.t0 + (ult.n - 1) * Q);
    D.ultimoGiornoFonti = ultF ? dataIso(ultF.t0 + (ultF.n - 1) * Q) : D.ultimoGiorno;
    D.passoFonti60 = (t) => { const m = D.mesi.find((x) => t >= x.t0 && t < x.t0 + x.n * Q); return m && m.passo_fonti === 60; };
    copiaMeta();
    const q = new URLSearchParams(location.search);
    D.lati = [creaLato(0), creaLato(1)];
    osservaMeta();
    D.lati.forEach((L) => L.avvia(q));
    window.EUGENIO_CARICHI = { stato: D.lati[0], destra: D.lati[1], lati: D.lati, dati: D, scegliZona: (id) => D.lati[0].scegliZona(id),
      calcola: () => D.lati[0].calcola(), finestraDi: (t) => D.lati[0].finestraDi(t), posizioni: () => D.lati[0].posizioniCursore() };   // per le prove
    indirizzo();
    minimappa();
    evidenzia();
    await Promise.all(D.lati.map((L) => L.calcola()));
    indirizzo();                     // con la finestra dell'indirizzo, rimessa dopo il primo calcolo
  }
  avvio().catch((e) => { const m = $("stato-carichi"); m.textContent = `Errore: ${e.message}`; m.classList.add("errore"); })
    .finally(() => { D.pronto = true; });

  // collegamento a questa simulazione (20/11/2026, collegamento.js): l'avvio legge già i parametri delle due metà (dal
  // 22/11/2026 b: zona, da, a, passo, finestra, spente e gli stessi con «2» per la metà destra), quindi basta dire al
  // modulo quali sono e quando la pagina è pronta.
  const CHIAVI = ["zona", "da", "a", "passo", "finestra", "spente", "spenteprof", "ora"];      // spenteprof: 10/12/2026      // ora: 10/12/2026 (schema dei flussi)
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    regione: false,
    chiavi: [...CHIAVI, ...CHIAVI.map((c) => `${c}2`)],
    principali: [...CHIAVI, ...CHIAVI.map((c) => `${c}2`)],
    pronto: () => D.pronto,
    leggi: () => {
      if (!D.pronto || !D.ix || D.lati.length !== 2 || !D.lati[0].da) return null;
      const out = {};
      for (const L of D.lati) for (const [k, v] of Object.entries(L.parametri())) out[k] = v === undefined ? null : v;
      return out;
    },
  });
})();
