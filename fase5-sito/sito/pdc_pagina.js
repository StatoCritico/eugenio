"use strict";
// Ossatura comune delle pagine «Pompe di calore» (pdc-*.html): ogni pagina raccoglie più calcoli, uno alla volta. Chi aggiunge
// un calcolo scrive solo la sua dichiarazione (campi, calcola(), metodo, fonti); qui stanno controlli, errori, scelta del comune,
// cifre, tabelle, grafici, CSV, PDF e collegamento. Contratto completo in formule_pdc/CONTRATTO.md.
//
//  EUGENIO_PDC_PAGINA.crea(strumenti)             nella pagina; nei test in node si usano valori(s) e controlla(s, v)
//  strumento = { id, titolo, domanda, clima: false | true | (v) => sì o no, gruppi: [{ titolo, nota, se, campi: [campo…] }],
//                calcola(v, ctx) → risultato, metodo: [testi], limiti: [testi], fonti: [[testo, url]] }
//  campo:  N(chiave, etichetta, valore|null, min, max, decimali, { aiuto, facoltativo, se })   numero; facoltativo e vuoto = null
//          S(chiave, etichetta, [[valore, testo]…], valore, { aiuto, se })                     scelta
//          C(chiave, etichetta, vero|falso, { se })                                            casella
//          T(chiave, etichetta, testo, { aiuto, facoltativo, se })                             testo (non va nel collegamento se personale: true)
//          R(chiave, etichetta, [{ k, et, tipo: "num"|"testo"|"scelta", min, max, dec, voci, facoltativo }…], [[…]…], { max, aiuto, se })  righe
//          F(chiave, etichetta, async (file) => dati, { accetta, aiuto, se })                  file letto solo nel browser
//  se(v) = mostra il campo o il gruppo solo con questi valori (v = valori grezzi); un campo nascosto vale comunque il suo valore
//  ctx = { serie, serieReale, ore, oreReali, anni, comune, zona }  (solo con clima: true; serie per ore ed energia, serieReale per il progetto)
//  risultato = { errore: testo | [testi] }  oppure  { frase, cifre: [{ v, dec, u, et, nota }], avvisi: [{ testo, grave }],
//    tabelle: [{ titolo, testa: [testi], righe: [[testo, numero…]], dec: [null, 0, 1…], nota }],
//    grafici: [{ titolo, tipo: "linee"|"barre"|"punti", x: [numeri o etichette], serie: [{ nome, y: [], tratto, colore: 1-6, punti }], assex, assey, decx, decy, zero, nota }],
//    personali: [testi] (nomi letti da un file: con quelli dei campi personale: true nel PDF diventano «nome 1», «nome 2»… salvo consenso),
//    dati: { nome, testa, righe } }    dati = CSV lungo facoltativo (per esempio ora per ora)
(function (radice) {
  const fin = Number.isFinite;
  const N = (k, et, val, min, max, dec = 0, o = {}) => ({ tipo: "num", k, et, val, min, max, dec, ...o });
  const S = (k, et, voci, val, o = {}) => ({ tipo: "scelta", k, et, voci, val, ...o });
  const C = (k, et, val, o = {}) => ({ tipo: "casella", k, et, val: !!val, ...o });
  const T = (k, et, val, o = {}) => ({ tipo: "testo", k, et, val, ...o });
  const R = (k, et, colonne, val, o = {}) => ({ tipo: "righe", k, et, colonne, val, max: 60, ...o });
  const F = (k, et, leggi, o = {}) => ({ tipo: "file", k, et, leggi, val: null, ...o });
  const campiDi = (s) => s.gruppi.flatMap((g) => g.campi.map((c) => ({ ...c, seGruppo: g.se })));
  // righe: array di oggetti { chiave di colonna: valore }
  const inOggetti = (c, righe) => righe.map((r) => Object.fromEntries(c.colonne.map((x, i) => [x.k, r[i] === undefined ? null : r[i]])));
  const valori = (s, cambi = {}) => ({ ...Object.fromEntries(campiDi(s).map((c) => [c.k, c.tipo === "righe" ? inOggetti(c, c.val) : c.val])), ...cambi });

  function leggiNum(testo) {
    let t = String(testo).trim().replace(/\s/g, "").replace(/^[−–]/, "-");
    if (t === "") return null;
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", "."); else if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return Number(t);
  }
  const numTesto = (v, d) => (radice.EUGENIO_NUMERI ? radice.EUGENIO_NUMERI.formato(v, d) : v.toFixed(d).replace(".", ",")).replace(/^-/, "−");
  const fmt = (v, d = 0) => (fin(v) ? numTesto(Object.is(v, -0) ? 0 : v, d) : v === Infinity ? "mai" : "—");
  const usaClima = (s, v) => (typeof s.clima === "function" ? !!s.clima(v) : !!s.clima);
  const visibile = (c, v) => (!c.seGruppo || !!c.seGruppo(v)) && (!c.se || !!c.se(v));
  // errori di intervallo sui campi visibili: [{ k, testo }]
  function controlla(s, v) {
    const e = [];
    for (const c of campiDi(s)) {
      if (!visibile(c, v)) continue;
      const x = v[c.k];
      if (c.tipo === "num" && !((x === null && c.facoltativo) || (fin(x) && x >= c.min && x <= c.max))) e.push({ k: c.k, testo: `${c.et}: scrivi un numero fra ${fmt(c.min, c.dec)} e ${fmt(c.max, c.dec)}.` });
      if (c.tipo === "testo" && !c.facoltativo && !String(x || "").trim()) e.push({ k: c.k, testo: `${c.et}: manca.` });
      if (c.tipo === "righe") x.forEach((r, i) => c.colonne.forEach((q) => {
        if (q.tipo !== "testo" && q.tipo !== "scelta" && !((r[q.k] === null && q.facoltativo) || (fin(r[q.k]) && r[q.k] >= q.min && r[q.k] <= q.max))) e.push({ k: c.k, testo: `${c.et}, riga ${i + 1}, ${q.et}: scrivi un numero fra ${fmt(q.min, q.dec)} e ${fmt(q.max, q.dec)}.` });
      }));
    }
    return e;
  }
  const API = { N, S, C, T, R, F, campiDi, valori, controlla, visibile, leggiNum, fmt };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  radice.EUGENIO_PDC_PAGINA = API;
  if (typeof document === "undefined") return;

  // ================================================================== pagina
  const NS = "http://www.w3.org/2000/svg", $ = (id) => document.getElementById(id);
  const h = (tag, cls, testo) => { const e = document.createElement(tag); if (cls) e.className = cls; if (testo !== undefined && testo !== null) e.textContent = testo; return e; };
  const scritto = (v, d) => (fin(v) ? radice.EUGENIO_NUMERI.formato(v, d, 0).replace(/\./g, "") : "");
  const COLORI = (i) => `var(--serie-${i})`, CARTA = ["", "#C0392B", "#1F5FA8", "#9A6F00", "#A03A7C", "#47721F", "#5F5F5F"];
  const PAGINA = { ink: "var(--inchiostro)", tenue: "var(--tenue)", linea: "var(--linea)", serie: COLORI }, STAMPA = { ink: "#1a1a1a", tenue: "#5a5a5a", linea: "#c8c8c8", serie: (i) => CARTA[i] };

  // ------------------------------------------------------------------ grafici
  function el(tag, a, padre, testo) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(a)) if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    if (testo !== undefined) e.textContent = testo;
    padre.appendChild(e); return e;
  }
  function scala(min, max, n) {
    const d0 = (max - min) / n || 1, p = 10 ** Math.floor(Math.log10(d0)), d = [1, 2, 2.5, 5, 10].map((x) => x * p).find((x) => x >= d0 - 1e-12) || 10 * p;
    return { a: Math.floor(min / d + 1e-9) * d, b: Math.ceil(max / d - 1e-9) * d, d, dec: Math.max(0, Math.min(4, -Math.floor(Math.log10(d) + 1e-9) + (d / 10 ** Math.floor(Math.log10(d) + 1e-9) % 1 > 1e-9 ? 1 : 0))) };
  }
  function disegna(g, dest, mis, P) {
    const W = Math.max(300, mis.larghezza || 640), barre = g.tipo === "barre", cat = barre || typeof g.x[0] === "string";
    const nomi = g.serie.map((s, i) => [P.serie(s.colore || (i % 6) + 1), s.nome, s.tratto]);
    const H = mis.riquadro ? mis.altezza - (P === PAGINA ? 30 : 0) : Math.round(Math.max(230, Math.min(340, W * 0.46))), su = 24, gi = 44, dx = 14;
    const ys = g.serie.flatMap((s) => Array.from(s.y).filter(fin)); if (!ys.length) return;
    let y0 = ys.reduce((a, b) => Math.min(a, b)), y1 = ys.reduce((a, b) => Math.max(a, b));
    if (barre || g.zero !== false) { y0 = Math.min(0, y0); y1 = Math.max(0, y1); }
    if (y1 - y0 < 1e-9) { y1 += Math.abs(y1) * 0.1 || 1; if (y0) y0 -= Math.abs(y0) * 0.1; }
    const sy = scala(y0, y1, 5), ety = (v) => fmt(v, fin(g.decy) ? g.decy : sy.dec), sx = 14 + 7.2 * Math.max(ety(sy.a).length, ety(sy.b).length);
    const svg = el("svg", { xmlns: NS, viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": g.titolo }, dest);
    const txt = (x, y, t, o = {}) => el("text", { x, y, "font-size": 12, fill: P.ink, ...o }, svg, t);
    const Y = (v) => su + (H - su - gi) * (1 - (v - sy.a) / (sy.b - sy.a)), pw = W - sx - dx;
    for (let v = sy.a; v <= sy.b + sy.d / 1e6; v += sy.d) { el("line", { x1: sx, x2: W - dx, y1: Y(v), y2: Y(v), stroke: Math.abs(v) < sy.d / 1e6 ? P.tenue : P.linea, "stroke-width": 1 }, svg); txt(sx - 6, Y(v) + 4, ety(v), { "text-anchor": "end", fill: P.tenue }); }
    if (g.assey) txt(4, 13, g.assey, { fill: P.tenue });
    if (g.assex) txt(sx + pw / 2, H - 5, g.assex, { "text-anchor": "middle", fill: P.tenue });
    const fy = (v) => fmt(v, fin(g.decy) ? g.decy : Math.min(3, sy.dec + 1)), punti = [];
    if (cat) {
      const n = g.x.length, pas = pw / n, ogni = Math.max(1, Math.ceil(Math.max(...g.x.map((t) => String(t).length)) * 6.6 / pas)), b = Math.min(38, pas * 0.8 / (barre ? g.serie.length : 1));
      const X = (i) => sx + pas * (i + 0.5);
      if (ogni <= 2 || n > 14) g.x.forEach((t, i) => { if (i % ogni === 0) txt(X(i), H - gi + 16, String(t), { "text-anchor": "middle" }); });
      else g.x.forEach((t, i) => { const max = Math.max(3, Math.floor(pas / 6.4) * 1), s = String(t); txt(X(i), H - gi + 16 + (i % 2) * 12, s.length > 2 * max ? `${s.slice(0, 2 * max - 1)}…` : s, { "text-anchor": "middle", "font-size": 11 }); });
      if (barre) g.x.forEach((t, i) => punti.push({ x: X(i), titolo: String(t), righe: g.serie.map((s, j) => [nomi[j][0], `${s.nome}: ${fy(s.y[i])}`]),
        elementi: g.serie.map((s, j) => { const v = fin(s.y[i]) ? s.y[i] : 0; return el("rect", { x: X(i) + (j - g.serie.length / 2) * b + 1, y: Math.min(Y(v), Y(0)), width: Math.max(1, b - 2), height: Math.abs(Y(v) - Y(0)), fill: nomi[j][0] }, svg); }) }));
      else curve(X);
    } else {
      const xs = Array.from(g.x).filter(fin), a = xs.reduce((m, v) => Math.min(m, v)), z = xs.reduce((m, v) => Math.max(m, v)), q = scala(a, z > a ? z : a + 1, W < 480 ? 4 : 8), X = (i) => sx + pw * (g.x[i] - a) / ((z > a ? z : a + 1) - a);
      for (let v = Math.ceil(a / q.d - 1e-9) * q.d; v <= z + q.d / 1e6; v += q.d) { const x = sx + pw * (v - a) / ((z > a ? z : a + 1) - a); el("line", { x1: x, x2: x, y1: H - gi, y2: H - gi + 4, stroke: P.tenue, "stroke-width": 1 }, svg); txt(x, H - gi + 16, fmt(v, fin(g.decx) ? g.decx : q.dec), { "text-anchor": "middle", fill: P.tenue }); }
      curve(X, (i) => `${g.assex ? `${g.assex}: ` : ""}${fmt(g.x[i], fin(g.decx) ? g.decx : Math.min(2, q.dec + 1))}`);
    }
    function curve(X, titolo = (i) => String(g.x[i])) {
      g.serie.forEach((s, j) => {
        const nube = g.tipo === "punti" && s.punti !== false;
        if (nube) { const passo = Math.max(1, Math.ceil(s.y.length / 2500)); for (let i = 0; i < s.y.length; i += passo) if (fin(s.y[i])) el("circle", { cx: X(i).toFixed(1), cy: Y(s.y[i]).toFixed(1), r: s.y.length > 300 ? 1.8 : 3.5, fill: nomi[j][0], "fill-opacity": s.y.length > 300 ? 0.45 : 1 }, svg); return; }
        let d = "", su_ = false; const ordine = Array.from(s.y, (_, i) => i).filter((i) => fin(s.y[i])); if (g.tipo === "punti") ordine.sort((a, b) => g.x[a] - g.x[b]); let prima = -2;
        for (const i of ordine) { su_ = g.tipo === "punti" || i === prima + 1 ? su_ : false; d += `${su_ ? "L" : "M"}${X(i).toFixed(1)} ${Y(s.y[i]).toFixed(1)}`; su_ = true; prima = i; }
        el("path", { d, fill: "none", stroke: nomi[j][0], "stroke-width": 2.2, "stroke-linejoin": "round", ...(s.tratto ? { "stroke-dasharray": s.tratto } : {}) }, svg);
      });
      if (g.x.length <= 1500) for (let i = 0; i < g.x.length; i++) { const r = g.serie.map((s, j) => (fin(s.y[i]) ? [nomi[j][0], `${s.nome}: ${fy(s.y[i])}`] : null)).filter(Boolean); if (r.length) punti.push({ x: X(i), titolo: titolo(i), righe: r, segni: g.serie.map((s, j) => (fin(s.y[i]) ? [X(i), Y(s.y[i]), nomi[j][0]] : null)).filter(Boolean) }); }
    }
    if (P === PAGINA) {
      if (punti.length) radice.EUGENIO_GRAFICI.osserva(svg, punti, { area: [sx, su, W - dx, H - gi], guida: !barre });
      if (g.serie.length > 1 || g.legenda) { const l = h("div", "pdc-legenda"); nomi.forEach(([c, t, tr]) => { const s = h("span"), i = h("i", barre || g.tipo === "punti" ? "pieno" : null); i.style[barre || g.tipo === "punti" ? "background" : "borderColor"] = c; if (tr) i.style.borderTopStyle = "dashed"; s.append(i, t); l.appendChild(s); }); dest.appendChild(l); }
    }
  }

  // ------------------------------------------------------------------ pagina intera
  API.crea = function (strumenti) {
    const pagina = document.querySelector("main").dataset.pagina, titoloPagina = document.querySelector("h1").textContent, url = new URLSearchParams(location.search);
    const st = { s: null, v: new Map(), r: null, attesa: 0, comune: null, zona: null, serie: new Map(), prova: 0 }, stretto = matchMedia("(max-width: 860px)");
    const box = { scelta: $("pdc-scelta"), domanda: $("pdc-domanda"), comune: $("passo-comune"), mappa: $("mappa"), campi: $("pdc-campi"), errori: $("pdc-errori"), ris: $("pdc-risultati"), sin: $("pdc-sinistra"), des: $("pdc-destra"), nCampi: $("pdc-n-campi") };
    const clima = strumenti.some((s) => s.clima) && radice.EUGENIO_SCELTA_ARIA ? radice.EUGENIO_SCELTA_ARIA.crea({ mappa: "#mappa", passo: "#scelta-aria", annoTipo: true }) : null;
    const testoRighe = (c, v) => v.map((r) => c.colonne.map((q) => { const x = r[q.k]; return x === null ? "" : typeof x === "number" ? String(+x.toFixed(6)) : String(x).replace(/[;|]/g, " "); }).join(";")).join("|");
    const daTestoRighe = (c, t) => (t ? t.split("|") : []).slice(0, c.max).map((r) => { const p = r.split(";"); return Object.fromEntries(c.colonne.map((q, i) => { const x = p[i] === undefined ? "" : p[i].slice(0, 80); return [q.k, q.tipo === "testo" ? x : q.tipo === "scelta" ? (q.voci.some(([a]) => a === x) ? x : q.voci[0][0]) : x === "" ? null : Number(x)]; })); });
    function valoriIniziali(s) {
      if (st.v.has(s.id)) return st.v.get(s.id);
      const v = valori(s); if (url.get("strumento") === s.id || (!url.has("strumento") && s === strumenti[0])) for (const c of campiDi(s)) {
        if (!url.has(c.k) || c.tipo === "file") continue;
        const t = url.get(c.k);
        if (c.tipo === "num") v[c.k] = t === "" ? null : Number(t); else if (c.tipo === "casella") v[c.k] = t === "1";
        else if (c.tipo === "scelta") { if (c.voci.some(([a]) => String(a) === t)) v[c.k] = t; } else if (c.tipo === "testo") v[c.k] = t.slice(0, 200); else v[c.k] = daTestoRighe(c, t);
      }
      st.v.set(s.id, v); return v;
    }

    // ---- campi
    let nodi = [];
    function programma() { clearTimeout(st.attesa); st.attesa = setTimeout(calcola, 200); }
    function cambia(c, x) { st.v.get(st.s.id)[c.k] = x; mostraCampi(); programma(); }
    function mostraCampi() { const v = st.v.get(st.s.id), cl = usaClima(st.s, v); if (box.comune) box.comune.hidden = !cl; if (box.mappa) box.mappa.hidden = !cl; box.nCampi.textContent = cl ? "2" : "1"; $("pdc-n-ris").textContent = cl ? "3" : "2"; nodi.forEach(({ c, g, casa }) => { casa.hidden = c ? !visibile(c, v) : !!(g.se && !g.se(v)); }); }
    function numero(val, dec, su, et) {
      const i = h("input"); Object.assign(i, { type: "text", inputMode: "decimal", autocomplete: "off", value: val === null ? "" : scritto(val, dec) });
      if (et) i.setAttribute("aria-label", et);
      i.addEventListener("input", () => su(leggiNum(i.value))); return i;
    }
    function scelta(voci, val, su, et) { const s = h("select"); voci.forEach(([a, t]) => { const o = h("option", null, t); o.value = a; s.appendChild(o); }); s.value = val; if (et) s.setAttribute("aria-label", et); s.addEventListener("change", () => su(s.value)); return s; }
    function campo(c, v) {
      const id = `pdc-${st.s.id}-${c.k}`;
      if (c.tipo === "casella") { const l = h("label", "pdc-casella"), i = h("input"); i.type = "checkbox"; i.id = id; i.checked = v[c.k]; i.addEventListener("change", () => cambia(c, i.checked)); l.append(i, h("span", null, c.et)); return l; }
      if (c.tipo === "righe") return righe(c, v, id);
      const l = h("label", `aria-campo pdc-campo${c.tipo === "testo" ? " largo" : ""}`); l.appendChild(h("span", null, c.et)); let i;
      if (c.tipo === "num") i = numero(v[c.k], c.dec, (x) => cambia(c, x));
      else if (c.tipo === "scelta") i = scelta(c.voci, v[c.k], (x) => cambia(c, x));
      else if (c.tipo === "testo") { i = h("input"); i.type = "text"; i.maxLength = 200; i.value = v[c.k] || ""; i.addEventListener("input", () => cambia(c, i.value)); }
      else {
        i = h("input"); i.type = "file"; i.accept = c.accetta || ".csv,.txt,.xlsx,.ods"; const esito = h("small", "aiuto", v[c.k] ? "File già letto." : "Il file resta nel tuo browser.");
        i.addEventListener("change", async () => { const f = i.files[0]; if (!f) { cambia(c, null); return; } esito.textContent = "Leggo il file…"; try { const d = await c.leggi(f); esito.textContent = `${f.name}: ${d && d.esito ? d.esito : "letto"}.`; cambia(c, d); } catch (e) { esito.textContent = `File non letto: ${e.message}`; cambia(c, null); } });
        i.id = id; l.classList.add("largo"); l.append(i, esito); if (c.aiuto) l.appendChild(h("small", "aiuto", c.aiuto)); return l;
      }
      i.id = id; if (c.aiuto) i.title = c.aiuto; l.appendChild(i); if (c.aiuto) l.appendChild(h("small", "aiuto", c.aiuto)); return l;
    }
    function righe(c, v, id) {
      const casa = h("div", "pdc-righe"); casa.id = id;
      function rifai() {
        casa.textContent = ""; casa.appendChild(h("p", "pdc-righe-titolo", c.et)); if (c.aiuto) casa.appendChild(h("p", "aiuto", c.aiuto));
        const sc = h("div", "pdc-righe-scorre"), t = h("table"), tr = h("tr"), th = h("thead"), tb = h("tbody");
        c.colonne.forEach((q) => tr.appendChild(h("th", null, q.et))); tr.appendChild(h("th", "solo-lettori", "Togli")); th.appendChild(tr);
        v[c.k].forEach((r, n) => { const riga = h("tr"); c.colonne.forEach((q) => { const d = h("td"), et = `${q.et}, riga ${n + 1}`, su = (x) => { r[q.k] = x; cambia(c, v[c.k]); };
          if (q.tipo === "scelta") d.appendChild(scelta(q.voci, r[q.k], su, et)); else if (q.tipo === "testo") { const i = h("input"); i.type = "text"; i.maxLength = 80; i.value = r[q.k] || ""; i.setAttribute("aria-label", et); i.addEventListener("input", () => su(i.value)); d.appendChild(i); } else d.appendChild(numero(r[q.k], q.dec || 0, su, et));
          riga.appendChild(d); });
          const d = h("td"), b = h("button", "bottone secondario piccolo", "×"); b.type = "button"; b.setAttribute("aria-label", `Togli la riga ${n + 1}`); b.addEventListener("click", () => { v[c.k].splice(n, 1); rifai(); cambia(c, v[c.k]); }); d.appendChild(b); riga.appendChild(d); tb.appendChild(riga); });
        t.append(th, tb); sc.appendChild(t); casa.appendChild(sc);
        const b = h("button", "bottone secondario piccolo", "Aggiungi una riga"); b.type = "button"; b.disabled = v[c.k].length >= c.max;
        b.addEventListener("click", () => { const u = v[c.k][v[c.k].length - 1]; v[c.k].push(u ? { ...u } : inOggetti(c, [c.val[0] || c.colonne.map(() => null)])[0]); rifai(); cambia(c, v[c.k]); }); casa.appendChild(b);
      }
      rifai(); return casa;
    }

    // ---- scelta del calcolo
    const bottoni = strumenti.map((s) => { const b = h("button", "pdc-voce", s.titolo); b.type = "button"; b.dataset.strumento = s.id; b.addEventListener("click", () => apri(s)); box.scelta.appendChild(b); return b; });
    function apri(s) {
      st.s = s; const v = valoriIniziali(s);
      bottoni.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.strumento === s.id)));
      box.domanda.textContent = s.domanda; 
      box.campi.textContent = ""; nodi = [];
      for (const g of s.gruppi) {
        const f = h("fieldset", "pdc-blocco"), r = h("div", "aria-campi"); f.append(h("legend", null, g.titolo), r);
        g.campi.forEach((c) => { const casa = campo(c, v); casa.dataset.campo = c.k; r.appendChild(casa); nodi.push({ c: { ...c, seGruppo: null }, casa }); });
        if (g.nota) f.appendChild(h("p", "aiuto", g.nota)); box.campi.appendChild(f); nodi.push({ g, casa: f });
      }
      if (v && campiDi(s).some((c) => c.tipo !== "file")) { const b = h("button", "bottone secondario piccolo", "Rimetti i valori di partenza"); b.type = "button"; b.addEventListener("click", () => { st.v.set(s.id, valori(s)); apri(s); }); box.campi.appendChild(b); }
      mostraCampi(); calcola(); if (radice.EUGENIO_COLLEGAMENTO) radice.EUGENIO_COLLEGAMENTO.aggiorna();
    }

    // ---- calcolo e risultati
    function contesto() {
      const serie = clima && clima.serie(); if (!serie) return null;
      const reale = clima.serieReale ? clima.serieReale() || serie : serie, ORE = radice.EUGENIO_GRUPPI_ORE;
      return { serie, serieReale: reale, ore: ORE.campiOrari(serie), oreReali: ORE.campiOrari(reale), anni: Math.max(ORE.anniSerie(serie), 0.1), comune: st.comune || serie.comune, zona: st.zona };
    }
    function calcola() {
      clearTimeout(st.attesa); const s = st.s, v = st.v.get(s.id), e = controlla(s, v); st.r = null; st.ctx = null;
      box.campi.querySelectorAll("[data-campo]").forEach((n) => n.querySelectorAll("input[type=text]").forEach((i) => i.setAttribute("aria-invalid", String(e.some((x) => x.k === n.dataset.campo) && !n.classList.contains("pdc-righe")))));
      if (e.length) return mostra(e.map((x) => x.testo));
      if (usaClima(s, v)) { st.ctx = contesto(); if (!st.ctx) return mostra(null, "Scegli un comune al passo 1: i risultati compaiono qui."); }
      let r; try { r = s.calcola(v, st.ctx); } catch (x) { console.error(s.id, x); return mostra(["Il calcolo non è riuscito con questi valori: controlla i dati inseriti."]); }
      if (r.errore) return mostra([].concat(r.errore));
      st.r = r; mostra();
    }
    function tabella(t) {
      const sc = h("div", "tabella-scorre"), tb = h("table", "mensili pdc-tabella"), tr = h("tr"), th = h("thead"), b = h("tbody"); sc.dataset.titolo = t.titolo;
      const num = t.testa.map((_, i) => t.righe.some((r) => typeof r[i] === "number"));
      t.testa.forEach((x, i) => tr.appendChild(h("th", num[i] ? "num" : null, x))); th.appendChild(tr);
      t.righe.forEach((r) => { const q = h("tr"); r.forEach((x, i) => q.appendChild(h(i ? "td" : "th", num[i] ? "num" : null, cella(t, x, i, r)))); b.appendChild(q); });
      tb.append(th, b); sc.appendChild(tb); const f = [h("h3", null, t.titolo), sc]; if (t.nota) f.push(h("p", "aiuto", t.nota)); return f;
    }
    const cella = (t, x, i) => (x === null || x === undefined ? "—" : typeof x === "number" ? fmt(x, (t.dec && fin(t.dec[i]) ? t.dec[i] : Math.abs(x) >= 100 ? 0 : 1)) : String(x));
    function metodo(s) {
      const d = h("details", "pdc-metodo"); d.appendChild(h("summary", null, "Come è fatto il calcolo, limiti e fonti")); (s.metodo || []).forEach((x) => d.appendChild(h("p", null, x)));
      if ((s.limiti || []).length) { d.appendChild(h("p", null, "Limiti:")); const u = h("ul"); s.limiti.forEach((x) => u.appendChild(h("li", null, x))); d.appendChild(u); }
      if ((s.fonti || []).length) { d.appendChild(h("p", null, "Fonti:")); const u = h("ul"); s.fonti.forEach(([x, l]) => { const li = h("li"); if (l) { const a = h("a", null, x); a.href = l; li.appendChild(a); } else li.textContent = x; u.appendChild(li); }); d.appendChild(u); }
      return d;
    }
    function mostra(errori, attesa) {
      const r = st.r, s = st.s; box.errori.textContent = ""; box.ris.textContent = ""; (errori || []).forEach((x) => box.errori.appendChild(h("p", "messaggio errore", x)));
      if (!r) { if (attesa) box.ris.appendChild(h("p", "aiuto", attesa)); box.ris.appendChild(metodo(s)); return; }
      if (st.ctx && st.ctx.serie.sintetica) box.ris.appendChild(h("p", "messaggio attenzione", "Dati sintetici di prova, non reali."));
      if (r.frase) box.ris.appendChild(h("p", "pdc-frase", r.frase));
      if ((r.cifre || []).length) { const c = h("div", "cifre"); r.cifre.forEach((x) => { const d = h("div", "cifra"), b = h("b", null, typeof x.v === "string" ? x.v : fmt(x.v, x.dec || 0)); if (x.u && (typeof x.v === "string" || fin(x.v))) b.appendChild(h("small", null, ` ${x.u}`)); d.append(b, h("span", null, x.et)); if (x.nota) d.appendChild(h("small", null, x.nota)); c.appendChild(d); }); box.ris.appendChild(c); }
      (r.avvisi || []).forEach((a) => box.ris.appendChild(h("p", a.grave ? "messaggio attenzione" : "messaggio", a.testo)));
      const grafici = (r.grafici || []).filter((g) => g.x.length && g.serie.some((q) => Array.from(q.y).some(fin))), caselle = [];
      grafici.forEach((g) => { const f = h("section", "pdc-figura"), d = h("div"); f.append(h("h3", null, g.titolo), d); if (g.nota) f.appendChild(h("p", "aiuto", g.nota)); box.ris.appendChild(f); caselle.push([g, d]); });
      (r.tabelle || []).forEach((t) => box.ris.append(...tabella(t)));
      const sca = h("div", "scarica"), esito = h("p", "aiuto"); esito.id = "pdc-esito"; esito.setAttribute("role", "status");
      const voci = [["csv", "Risultati (CSV)", csv], ["pdf", "Relazione (PDF)", pdf]]; if (r.dati) voci.push(["dati", "Dati di dettaglio (CSV)", csvDati]);
      voci.forEach(([id, n, f]) => { const b = h("button", "bottone secondario", n); b.type = "button"; b.id = `pdc-${id}`; b.addEventListener("click", f); sca.appendChild(b); });
      if (personali().length) { const l = h("label", "pdc-casella"), i = h("input"); i.type = "checkbox"; i.id = "pdc-nomi"; l.append(i, h("span", null, "Metti anche i nomi nel PDF: lo prepara il server, che quindi li riceve. Senza la spunta restano nel browser e nel PDF c'è un numero. Il CSV li contiene sempre e si prepara qui.")); box.ris.append(sca, l, esito, metodo(s)); } else
      box.ris.append(sca, esito, metodo(s)); if (st.ctx) box.ris.appendChild(h("p", "fonti", fonteSerie()));
      caselle.forEach(([g, d]) => radice.EUGENIO_GRAFICI.registra(d, (dest, mis) => disegna(g, dest, mis, PAGINA), { titolo: g.titolo, adatta: true }));
    }
    const fonteSerie = () => `Serie meteo: ${st.ctx.serie.fonte}${st.ctx.serie.licenza && st.ctx.serie.licenza !== "—" ? ` (${st.ctx.serie.licenza})` : ""}. ${st.ctx.comune}, ${st.ctx.serie.annoTipo ? "anno tipo" : `media di ${fmt(st.ctx.anni, st.ctx.anni < 2 ? 1 : 0)} anni`}.`;

    // ---- CSV, PDF
    const nomeFile = () => `EuGEnio_${pagina}_${st.s.id}`.replace(/[^A-Za-z0-9_-]/g, "_");
    function salva(blob, nome) { const a = h("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }
    const q = (x) => { const t = x === null || x === undefined ? "" : typeof x === "number" ? (fin(x) ? String(+x.toFixed(6)).replace(".", ",") : "") : String(x).replace(/^([=+@-])(?=[A-Za-z(=+@])/, "'$1"); return /[;"\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    const testoCsv = (righe_) => new Blob([`\ufeff${righe_.map((r) => r.map(q).join(";")).join("\r\n")}\r\n`], { type: "text/csv;charset=utf-8" });
    const inseriti = () => { const v = st.v.get(st.s.id); return campiDi(st.s).filter((c) => c.tipo !== "file" && visibile(c, v)).map((c) => [c.et, c.tipo === "num" ? (v[c.k] === null ? "—" : fmt(v[c.k], c.dec)) : c.tipo === "casella" ? (v[c.k] ? "sì" : "no") : c.tipo === "scelta" ? (c.voci.find(([a]) => String(a) === String(v[c.k])) || ["", "—"])[1]
      : c.tipo === "righe" ? v[c.k].map((r) => c.colonne.map((x) => (x.tipo === "scelta" ? x.voci.find(([a]) => a === r[x.k])[1] : typeof r[x.k] === "number" ? fmt(r[x.k], x.dec || 0) : r[x.k] || "—")).join(", ")).join(" | ") || "—" : v[c.k] || "—"]); };
    const capo = () => [["Fonte: EuGEnio – eugenio.statocritico.it"], ...(st.ctx && st.ctx.serie.sintetica ? [["ATTENZIONE: DATI SINTETICI DI PROVA, non reali"]] : []), [`${titoloPagina} – ${st.s.titolo}`], ...(st.ctx ? [[fonteSerie()]] : []), []];
    const coda = () => [[], ["Avvertenza", "Stima di massima, non un progetto. Pagina sperimentale."], ["Licenza", "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.it)"], ["Dati estratti il", new Date().toLocaleDateString("it-IT")]];
    function csv() { const r = st.r; salva(testoCsv([...capo(), ...(r.cifre || []).map((x) => [x.et, x.v, x.u || "", x.nota || ""]), ...(r.tabelle || []).flatMap((t) => [[], [t.titolo], t.testa, ...t.righe]), [], ["Dati inseriti"], ...inseriti(), ...((r.avvisi || []).length ? [[], ["Avvisi"], ...r.avvisi.map((a) => [a.testo])] : []), ...coda()]), `${nomeFile()}.csv`); }
    function csvDati() { const d = st.r.dati; salva(testoCsv([...capo(), d.testa, ...Array.from(d.righe), ...coda()]), `${nomeFile()}_${d.nome || "dati"}.csv`); }
    function immagine(g) {
      const pn = $("pdc-nomi"), nn = pn && !pn.checked ? personali() : []; if (nn.length) g = { ...senzaNomi({ ...g, serie: g.serie.map((x) => ({ nome: x.nome, colore: x.colore, tratto: x.tratto, punti: x.punti })) }, nn), x: typeof g.x[0] === "string" ? senzaNomi([...g.x], nn) : g.x, serie: g.serie.map((x) => ({ ...x, nome: senzaNomi([x.nome], nn)[0] })), tipo: g.tipo };
      const d = h("div"); disegna(g, d, { larghezza: 640, riquadro: false }, STAMPA); const svg = d.querySelector("svg"); svg.removeAttribute("aria-label"); svg.removeAttribute("role"); svg.querySelectorAll("text").forEach((x) => x.setAttribute("font-family", "sans-serif"));
      const b = new TextEncoder().encode(new XMLSerializer().serializeToString(svg)); let t = ""; b.forEach((x) => { t += String.fromCharCode(x); });
      const nomi = ["rosso", "blu", "ocra", "viola", "verde", "grigio"]; return { tipo: "immagine", formato: "svg", dati: btoa(t), larghezza_cm: 16, didascalia: `${g.titolo}${g.serie.length > 1 ? `. ${g.serie.map((x, i) => `${nomi[(x.colore || (i % 6) + 1) - 1]}: ${x.nome}`).join("; ")}` : ""}`.slice(0, 290) };
    }
    function documento() {
      const r = st.r, s = st.s, tab = (t) => ({ tipo: "tabella", titolo: t.titolo, intestazioni: t.testa, righe: t.righe.slice(0, 400).map((x) => x.map((y, i) => cella(t, y, i))) });
      return { titolo: `${titoloPagina}: ${s.titolo}`.slice(0, 300), sottotitolo: st.ctx ? st.ctx.comune : undefined, nome_file: nomeFile(), sezioni: [
        { titolo: "Risultati", blocchi: [...(st.ctx && st.ctx.serie.sintetica ? [{ tipo: "avvertenza", testo: "DATI SINTETICI DI PROVA, non reali." }] : []), { tipo: "avvertenza", testo: "Pagina sperimentale: stima di massima, non un progetto." }, ...(r.frase ? [{ tipo: "paragrafo", testo: r.frase }] : []),
          ...((r.cifre || []).length ? [{ tipo: "chiave_valore", voci: r.cifre.map((x) => ({ chiave: x.et, valore: `${typeof x.v === "string" ? x.v : fmt(x.v, x.dec || 0)}${x.u ? ` ${x.u}` : ""}${x.nota ? ` (${x.nota})` : ""}` })) }] : []),
          ...(r.grafici || []).filter((g) => g.x.length && g.serie.some((y) => Array.from(y.y).some(fin))).map(immagine), ...(r.tabelle || []).filter((t) => t.righe.length).map(tab)] },
        ...((r.avvisi || []).length ? [{ titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: r.avvisi.map((a) => a.testo) }] }] : []),
        { titolo: "Dati inseriti", blocchi: [{ tipo: "chiave_valore", voci: inseriti().map(([a, b]) => ({ chiave: a, valore: String(b) })) }] },
        { titolo: "Metodo e limiti", blocchi: [{ tipo: "elenco", voci: [...(s.metodo || []), ...(s.limiti || [])] }] }],
      fonti: [...(st.ctx ? [{ testo: fonteSerie() }] : []), ...(s.fonti || []).map(([testo, u]) => (u ? { testo, url: u } : { testo }))] };
    }
    // il PDF lo prepara il server: nomi, sedi e utenze partono solo se l'utente lo chiede con la casella
    function personali() {
      const v = st.v.get(st.s.id), t = new Set(st.r && st.r.personali ? st.r.personali : []);
      for (const c of campiDi(st.s)) { if (!c.personale) continue; if (c.tipo === "testo") t.add(v[c.k]); else if (c.tipo === "righe") v[c.k].forEach((r) => c.colonne.forEach((q) => { if (q.tipo === "testo" && !q.pubblica) t.add(r[q.k]); })); }
      return [...t].map((x) => String(x || "").trim()).filter(Boolean);
    }
    function senzaNomi(doc, nomi) {
      const m = new Map(nomi.map((x, i) => [x, `nome ${i + 1}`])), lunghi = nomi.filter((x) => x.length > 2).sort((a, b) => b.length - a.length);
      const giro = (x, k) => (typeof x === "string" ? (["url", "dati", "tipo", "formato", "nome_file"].includes(k) ? x : m.get(x.trim()) || lunghi.reduce((t, n) => (t.includes(n) ? t.split(n).join(m.get(n)) : t), x)) : Array.isArray(x) ? x.map((y) => giro(y)) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([a, b]) => [a, giro(b, a)])) : x);
      return giro(doc);
    }
    function documentoDaInviare() { const n = personali(), c = $("pdc-nomi"); return n.length && !(c && c.checked) ? senzaNomi(documento(), n) : documento(); }
    async function pdf() {
      const e = $("pdc-esito"), b = $("pdc-pdf"); b.disabled = true; e.textContent = "Preparo il PDF…";
      try {
        let r; try { r = await fetch("/api/report?formato=pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(documentoDaInviare()) }); } catch { throw new Error("Server non raggiungibile: riprova più tardi. Il CSV si prepara anche senza server."); }
        if (r.status === 429) throw new Error("Hai raggiunto il limite dei file per ora: riprova tra qualche minuto.");
        if (!r.ok || !/pdf/i.test(r.headers.get("Content-Type") || "")) throw new Error(`PDF non preparato (errore ${r.status}). Il CSV si prepara anche senza server.`);
        const n = radice.EUGENIO_REPORT.nomeDaIntestazione(r.headers.get("Content-Disposition")) || `${nomeFile()}.pdf`; salva(await r.blob(), n); e.textContent = `Download avviato: ${n}.`;
      } catch (x) { e.textContent = x.message; } finally { b.disabled = false; }
    }

    // ---- collegamento: il calcolo scelto e solo i valori diversi da quelli di partenza (mai file)
    if (radice.EUGENIO_COLLEGAMENTO) {
      const chiavi = ["strumento", ...new Set(strumenti.flatMap((s) => campiDi(s).filter((c) => c.tipo !== "file").map((c) => c.k)))];
      radice.EUGENIO_COLLEGAMENTO.registra({ chiavi, principali: ["strumento"], applica: async () => {}, leggi: () => {
        const s = st.s, v = st.v.get(s.id), o = Object.fromEntries(chiavi.map((k) => [k, null])), p = valori(s); o.strumento = s === strumenti[0] ? null : s.id;
        for (const c of campiDi(s)) { if (c.tipo === "file" || c.personale) continue; const x = v[c.k]; if (c.tipo === "righe") { const t = testoRighe(c, x); if (t !== testoRighe(c, p[c.k])) o[c.k] = t || null; } else if (x !== p[c.k] && !(typeof x === "number" && !fin(x))) o[c.k] = c.tipo === "casella" ? (x ? "1" : "0") : x; }
        return o; } });
    }
    function posto() { if (stretto.matches) box.des.appendChild(box.ris); else box.domanda.after(box.ris); }
    stretto.addEventListener("change", posto); posto();
    apri(strumenti.find((s) => s.id === url.get("strumento")) || strumenti[0]);
    if (clima) clima.su((d) => { st.comune = d.comune || null; st.zona = d.zona || null; if (st.s.clima) calcola(); });
    radice.EUGENIO_PDC_STATO = { strumenti, apri: (id) => apri(strumenti.find((s) => s.id === id)), stato: () => st, documento, documentoDaInviare, calcola };
  };
})(typeof self !== "undefined" ? self : globalThis);
