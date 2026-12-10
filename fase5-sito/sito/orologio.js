"use strict";
// Orologio impostabile (10/12/2026, richiesta di Paolo): data e ora del sole sopra una mappa.
//
// Componente riusabile, senza librerie: per ora solo in Territorio › Modelli 3D (sopra la mappa), poi nelle pagine di
// Edificio. Contiene:
//  - la data: campo data, frecce giorno −/+, «Oggi», solstizi ed equinozi dell'anno scelto (date medie di Meeus,
//    giusto il giorno);
//  - un quadrante analogico a 12 ore con le lancette delle ore e dei minuti, trascinabili col mouse e col dito: i minuti
//    oltre le 12 fanno avanzare (o tornare) l'ora, l'ora oltre la mezzanotte cambia il giorno. Mattina e pomeriggio sono
//    detti in tre modi: interruttore «0–12 / 12–24», numeri del quadrante (0 3 6 9 oppure 12 15 18 21) e arco del giorno
//    sul bordo (la parte della metà scelta in cui il sole è sopra l'orizzonte). Un quadrante a 24 ore muoverebbe la
//    lancetta delle ore di 15° all'ora (metà di un orologio vero), si leggerebbe peggio e col dito sarebbe meno preciso;
//  - l'ora in cifre (campo time, modificabile), alba e tramonto nel punto (zeri dell'altezza del sole di
//    EUGENIO_EDIFICI.sole, cioè centro del disco sull'orizzonte con la rifrazione), azimut e altezza del sole.
// Tastiera sul quadrante (role="slider"): frecce ±15 minuti, Maiuscolo+frecce o Pagina su/giù ±1 ora, Inizio 00:00,
// Fine 23:45. Colori come "var(--…)" nello stile degli elementi SVG: temi e vestiti cambiano da soli.
//
// Uso:
//   const o = EUGENIO_OROLOGIO.crea(box, {
//     giorno: "2026-06-21", minuti: 600,          // valore iniziale (ora italiana, minuti dalla mezzanotte)
//     posizione: () => ({ lat, lon }) | null,      // punto per alba, tramonto e sole (rilette a ogni disegno)
//     sole: (dataUTC, lat, lon) => ({ azimut, altezza }),   // facoltativo; predefinito EUGENIO_EDIFICI.sole
//   });
//   box.addEventListener("eugenio:ora", (ev) => ev.detail);   // { data: Date UTC, giorno, minuti, sole }
//   o.imposta({ giorno, minuti } | { data }, { silenzioso: true });   // valori dall'esterno (silenzioso: niente evento)
//   o.valore(); o.aggiornaSole();                // dopo uno spostamento del punto
// L'evento parte al più una volta per fotogramma (requestAnimationFrame), anche durante il trascinamento.
// I figli del box con l'attributo data-orologio-accanto (per esempio «Ciclo del giorno») vanno nella riga dell'ora.
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const GIORNO_MS = 86400000;
  const due = (n) => String(n).padStart(2, "0");
  const testoOra = (m) => `${due(Math.floor(m / 60))}:${due(Math.round(m % 60))}`;
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];

  // ------------------------------------------------------------------ date (giorno = "AAAA-MM-GG", ora italiana)
  const valido = (g) => /^\d{4}-\d{2}-\d{2}$/.test(g || "") && !Number.isNaN(Date.parse(`${g}T00:00:00Z`));
  const sposta = (g, n) => new Date(Date.parse(`${g}T00:00:00Z`) + n * GIORNO_MS).toISOString().slice(0, 10);
  const ROMA = (() => { try { return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }); } catch { return null; } })();
  // ora italiana → UTC, con la stessa regola di dataScelta() in edificio3d.js (ora legale dall'ultima domenica di marzo
  // all'ultima di ottobre, a giorni interi)
  function utc(giorno, minuti) {
    const [a, me, gi] = giorno.split("-").map(Number);
    const ultimaDom = (anno, mese) => { const d = new Date(Date.UTC(anno, mese + 1, 0)); return d.getUTCDate() - d.getUTCDay(); };
    const legale = (me > 3 && me < 10) || (me === 3 && gi >= ultimaDom(a, 2)) || (me === 10 && gi < ultimaDom(a, 9));
    return new Date(Date.UTC(a, me - 1, gi, 0, minuti) - (legale ? 2 : 1) * 3600000);
  }
  // Date (istante) → { giorno, minuti } in ora italiana
  function locale(data) {
    if (ROMA) {
      const p = Object.fromEntries(ROMA.formatToParts(data).map((x) => [x.type, x.value]));
      return { giorno: `${p.year}-${p.month}-${p.day}`, minuti: (+p.hour % 24) * 60 + +p.minute };
    }
    const d = new Date(data.getTime() + 3600000);   // senza Intl: ora solare
    return { giorno: d.toISOString().slice(0, 10), minuti: d.getUTCHours() * 60 + d.getUTCMinutes() };
  }
  const oggi = () => locale(new Date()).giorno;
  const testoGiorno = (g) => { const [a, m, d] = g.split("-"); return `${d}/${m}/${a}`; };
  // equinozi e solstizi: istanti medi di Meeus (Astronomical Algorithms, cap. 27, anni 2000–3000), bastano per il giorno
  function notevoli(anno) {
    const Y = (anno - 2000) / 1000;
    const jde = [
      ["Equinozio di primavera", 2451623.80984 + 365242.37404 * Y + 0.05169 * Y ** 2 - 0.00411 * Y ** 3 - 0.00057 * Y ** 4],
      ["Solstizio d'estate", 2451716.56767 + 365241.62603 * Y + 0.00325 * Y ** 2 + 0.00888 * Y ** 3 - 0.00030 * Y ** 4],
      ["Equinozio d'autunno", 2451810.21715 + 365242.01767 * Y - 0.11575 * Y ** 2 + 0.00337 * Y ** 3 + 0.00078 * Y ** 4],
      ["Solstizio d'inverno", 2451900.05952 + 365242.74049 * Y - 0.06223 * Y ** 2 - 0.00823 * Y ** 3 + 0.00032 * Y ** 4],
    ];
    return jde.map(([nome, j]) => ({ nome, giorno: locale(new Date((j - 2440587.5) * GIORNO_MS)).giorno }));
  }

  // ------------------------------------------------------------------ alba e tramonto: zeri dell'altezza del sole
  function albaTramonto(sole, giorno, lat, lon) {
    const f = (m) => sole(utc(giorno, m), lat, lon).altezza;
    const zero = (a, b, fa) => {
      for (let i = 0; i < 12; i++) { const c = (a + b) / 2, fc = f(c); if ((fc > 0) === (fa > 0)) { a = c; fa = fc; } else b = c; }
      return (a + b) / 2;
    };
    let alba = null, tramonto = null, p = f(0);
    const sempre = p > 0;
    for (let m = 15; m <= 1440; m += 15) {
      const v = f(m);
      if (p <= 0 && v > 0 && alba === null) alba = zero(m - 15, m, p);
      if (p > 0 && v <= 0 && tramonto === null && (alba !== null || sempre)) tramonto = zero(m - 15, m, p);
      p = v;
    }
    let tutto = null;
    if (alba === null && tramonto === null) tutto = sempre ? "giorno" : "notte";
    return { alba, tramonto, tutto };
  }
  const PUNTI = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"];
  const cardinale = (az) => PUNTI[Math.round(((az % 360) + 360) % 360 / 45) % 8];
  const numero = (v, d) => (window.EUGENIO_NUMERI ? window.EUGENIO_NUMERI.formato(v, d) : v.toFixed(d).replace(".", ","));

  // ------------------------------------------------------------------ elementi
  function el(tag, attr, padre, testo) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attr || {})) if (v !== null && v !== undefined) e.setAttribute(k, v);
    if (testo !== undefined) e.textContent = testo;
    if (padre) padre.appendChild(e);
    return e;
  }
  function sv(tag, attr, padre) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attr || {})) {
      // colori come var(--…) nello stile (gli attributi SVG non leggono le variabili CSS)
      if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style[k] = v; else e.setAttribute(k, v);
    }
    if (padre) padre.appendChild(e);
    return e;
  }
  const punto = (ang, r) => [Math.sin(ang) * r, -Math.cos(ang) * r];   // angolo da mezzogiorno, in senso orario
  function arco(r, a0, a1) {
    if (a1 - a0 >= 2 * Math.PI - 1e-6) a1 = a0 + 2 * Math.PI - 1e-4;
    const [x0, y0] = punto(a0, r), [x1, y1] = punto(a1, r);
    return `M${x0.toFixed(2)} ${y0.toFixed(2)}A${r} ${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
  }

  let conta = 0;
  function crea(box, opz = {}) {
    const id = `orologio-${++conta}`;
    const sole = opz.sole || ((d, la, lo) => window.EUGENIO_EDIFICI.sole(d, la, lo));
    const stato = { giorno: valido(opz.giorno) ? opz.giorno : oggi(), minuti: Number.isFinite(+opz.minuti) ? ((+opz.minuti % 1440) + 1440) % 1440 : 720,
      cache: null, fotogramma: 0, emetti: false, presa: null };
    const accanto = [...box.querySelectorAll(":scope > [data-orologio-accanto]")];
    box.classList.add("orologio");
    box.setAttribute("role", "group");
    if (!box.hasAttribute("aria-label")) box.setAttribute("aria-label", "Giorno e ora del sole");

    // quadrante
    const svg = sv("svg", { viewBox: "-50 -50 100 100", class: "orologio-quadrante", role: "slider", tabindex: "0",
      "aria-valuemin": "0", "aria-valuemax": "1439", "aria-labelledby": `${id}-etichetta`, "aria-describedby": `${id}-aiuto` });
    const faccia = sv("circle", { r: 47, fill: "var(--foglio)", stroke: "var(--bordo)", "stroke-width": 1.2 }, svg);
    sv("circle", { r: 43, fill: "none", stroke: "var(--rialzo)", "stroke-width": 4.5 }, svg);
    const giornoArco = sv("path", { fill: "none", stroke: "var(--attenzione)", "stroke-width": 4.5, "stroke-linecap": "butt" }, svg);
    for (let i = 0; i < 60; i++) {
      const grande = i % 5 === 0, a = i / 60 * 2 * Math.PI, [x0, y0] = punto(a, grande ? 34 : 37), [x1, y1] = punto(a, 39.5);
      sv("line", { x1: x0.toFixed(2), y1: y0.toFixed(2), x2: x1.toFixed(2), y2: y1.toFixed(2), stroke: grande ? "var(--inchiostro)" : "var(--tenue)",
        "stroke-width": grande ? 1.4 : 0.6 }, svg);
    }
    const numeri = [0, 3, 6, 9].map((k) => { const [x, y] = punto(k / 12 * 2 * Math.PI, 27);
      const t = sv("text", { x: x.toFixed(2), y: (y + 3.3).toFixed(2), "text-anchor": "middle", "font-size": 9.5, "font-weight": 600, fill: "var(--inchiostro)", class: "orologio-numero" }, svg);
      return [k, t]; });
    const astro = sv("g", { class: "orologio-astro", "aria-hidden": "true" }, svg);
    const lOre = sv("line", { x1: 0, y1: 4, x2: 0, y2: -22, stroke: "var(--inchiostro)", "stroke-width": 3.6, "stroke-linecap": "round", class: "orologio-ore" }, svg);
    const lMin = sv("line", { x1: 0, y1: 6, x2: 0, y2: -36, stroke: "var(--primario)", "stroke-width": 2.2, "stroke-linecap": "round", class: "orologio-minuti" }, svg);
    sv("circle", { r: 3, fill: "var(--primario)", stroke: "var(--foglio)", "stroke-width": 1 }, svg);

    // colonna a destra: data, ora, sole
    const colonna = el("div", { class: "orologio-colonna" });
    const etichetta = el("span", { id: `${id}-etichetta`, class: "solo-lettori" }, colonna, "Ora del giorno (ora italiana)");
    el("span", { id: `${id}-aiuto`, class: "solo-lettori" }, colonna,
      "Trascina le lancette; frecce: 15 minuti, Maiuscolo e frecce: un'ora.");
    const rigaData = el("div", { class: "orologio-riga orologio-data", role: "group", "aria-label": "Giorno" }, colonna);
    const prima = el("button", { type: "button", class: "bottone secondario piccolo orologio-freccia", "aria-label": "Giorno prima", title: "Giorno prima" }, rigaData, "‹");
    const campoData = el("input", { type: "date", class: "orologio-giorno", "aria-label": "Giorno", min: "1900-01-01", max: "2999-12-31" }, rigaData);
    const dopo = el("button", { type: "button", class: "bottone secondario piccolo orologio-freccia", "aria-label": "Giorno dopo", title: "Giorno dopo" }, rigaData, "›");
    const bOggi = el("button", { type: "button", class: "bottone secondario piccolo orologio-oggi" }, rigaData, "Oggi");
    const rigaNot = el("div", { class: "orologio-riga orologio-notevoli", role: "group", "aria-label": "Solstizi ed equinozi" }, colonna);
    const bNot = [0, 1, 2, 3].map(() => el("button", { type: "button", class: "orologio-notevole", "aria-pressed": "false" }, rigaNot));
    const rigaOra = el("div", { class: "orologio-riga orologio-tempo" }, colonna);
    // campo di testo (non type="time"): sempre a 24 ore, qualunque sia la lingua del browser
    const campoOra = el("input", { type: "text", inputmode: "numeric", autocomplete: "off", spellcheck: "false", maxlength: "5", size: "5",
      pattern: "[0-2]?[0-9][:.][0-5][0-9]", class: "orologio-ora", "aria-label": "Ora (ora italiana, hh:mm)", title: "Ora italiana (hh:mm); frecce su e giù: 15 minuti" }, rigaOra);
    const meta = el("div", { class: "orologio-meta", role: "radiogroup", "aria-label": "Metà del giorno" }, rigaOra);
    const bMat = el("button", { type: "button", role: "radio", "aria-label": "Prima di mezzogiorno (0–12)", title: "Prima di mezzogiorno" }, meta, "0–12");
    const bPom = el("button", { type: "button", role: "radio", "aria-label": "Dopo mezzogiorno (12–24)", title: "Dopo mezzogiorno" }, meta, "12–24");
    accanto.forEach((x) => rigaOra.appendChild(x));
    const info = el("p", { class: "orologio-sole", "aria-live": "polite" }, colonna);
    box.replaceChildren(svg, colonna);

    // ------------------------------------------------------------------ valore e disegno
    function datiSole() {
      let p = null;
      try { p = opz.posizione ? opz.posizione() : null; } catch { p = null; }
      if (!p || !Number.isFinite(p.lat) || !Number.isFinite(p.lon)) return null;
      const chiave = `${stato.giorno}|${p.lat.toFixed(2)}|${p.lon.toFixed(2)}`;
      if (!stato.cache || stato.cache.chiave !== chiave) {
        try { stato.cache = { chiave, ...albaTramonto(sole, stato.giorno, p.lat, p.lon) }; } catch { return null; }
      }
      let s;
      try { s = sole(utc(stato.giorno, stato.minuti), p.lat, p.lon); } catch { return null; }
      return { ...stato.cache, azimut: s.azimut, altezza: s.altezza };
    }
    function valore() {
      const d = datiSole();
      return { data: utc(stato.giorno, stato.minuti), giorno: stato.giorno, minuti: stato.minuti,
        sole: d ? { azimut: d.azimut, altezza: d.altezza } : null };
    }
    function disegna() {
      const m = stato.minuti, pom = m >= 720;
      lOre.setAttribute("transform", `rotate(${((m % 720) / 2).toFixed(2)})`);
      lMin.setAttribute("transform", `rotate(${((m % 60) * 6).toFixed(2)})`);
      numeri.forEach(([k, t]) => { t.textContent = String(k + (pom ? 12 : 0)); });
      svg.setAttribute("aria-valuenow", String(m));
      svg.setAttribute("aria-valuetext", `${testoOra(m)} del ${testoGiorno(stato.giorno)}`);
      bMat.setAttribute("aria-checked", String(!pom)); bPom.setAttribute("aria-checked", String(pom));
      bMat.tabIndex = pom ? -1 : 0; bPom.tabIndex = pom ? 0 : -1;
      if (document.activeElement !== campoOra) campoOra.value = testoOra(m);
      if (document.activeElement !== campoData || (valido(campoData.value) && campoData.value !== stato.giorno)) campoData.value = stato.giorno;
      const anno = +stato.giorno.slice(0, 4);
      notevoli(anno).forEach((n, k) => {
        const b = bNot[k], [, mm, dd] = n.giorno.split("-");
        b.textContent = `${+dd} ${MESI[+mm - 1]}`;
        b.title = `${n.nome}: ${testoGiorno(n.giorno)}`;
        b.setAttribute("aria-label", `${n.nome}, ${testoGiorno(n.giorno)}`);
        b.dataset.giorno = n.giorno;
        b.setAttribute("aria-pressed", String(n.giorno === stato.giorno));
      });
      const d = datiSole();
      const su = d ? d.altezza > 0 : true;
      faccia.style.fill = su ? "var(--foglio)" : "var(--rialzo)";
      // arco del giorno sulla metà scelta del quadrante
      let a0 = null, a1 = null;
      if (d) {
        const ini = pom ? 720 : 0, fin = ini + 720;
        const al = d.tutto === "giorno" ? 0 : d.tutto === "notte" ? null : (d.alba === null ? 0 : d.alba);
        const tr = d.tutto === "giorno" ? 1440 : d.tutto === "notte" ? null : (d.tramonto === null ? 1440 : d.tramonto);
        if (al !== null && tr !== null && Math.min(tr, fin) > Math.max(al, ini)) {
          a0 = (Math.max(al, ini) - ini) / 720 * 2 * Math.PI; a1 = (Math.min(tr, fin) - ini) / 720 * 2 * Math.PI;
        }
      }
      if (a0 === null) giornoArco.removeAttribute("d"); else giornoArco.setAttribute("d", arco(43, a0, a1));
      // sole o luna nel quadrante
      astro.replaceChildren();
      if (su) {
        sv("circle", { cy: 15, r: 3.6, fill: "var(--attenzione)" }, astro);
        for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, [x0, y0] = punto(a, 5.2), [x1, y1] = punto(a, 7.2);
          sv("line", { x1: x0.toFixed(2), y1: (15 + y0).toFixed(2), x2: x1.toFixed(2), y2: (15 + y1).toFixed(2), stroke: "var(--attenzione)", "stroke-width": 1, "stroke-linecap": "round" }, astro); }
      } else {
        sv("path", { d: "M1.8 10.2a5 5 0 1 0 0 9.6a4 4 0 1 1 0-9.6z", fill: "var(--tenue)" }, astro);
      }
      // testo del sole
      if (!d) info.textContent = "Alba, tramonto e sole: scegli un punto sulla mappa.";
      else {
        const at = d.tutto === "giorno" ? "il sole non tramonta" : d.tutto === "notte" ? "il sole non sorge"
          : `alba ${d.alba === null ? "—" : testoOra(Math.round(d.alba))} · tramonto ${d.tramonto === null ? "—" : testoOra(Math.round(d.tramonto))}`;
        const pos = d.altezza > 0 ? `sole a ${numero(d.azimut, 0)}° da nord (${cardinale(d.azimut)}), ${numero(d.altezza, 1)}° sull'orizzonte`
          : "sole sotto l'orizzonte";
        info.replaceChildren(el("span", { class: "orologio-alba" }, null, at[0].toUpperCase() + at.slice(1)), document.createTextNode(" "),
          el("span", { class: "orologio-posizione" }, null, `${pos[0].toUpperCase()}${pos.slice(1)}.`));
      }
    }
    // un disegno e un evento al più per fotogramma
    function programma(emetti) {
      if (emetti) stato.emetti = true;
      if (stato.fotogramma) return;
      stato.fotogramma = requestAnimationFrame(() => {
        stato.fotogramma = 0;
        disegna();
        if (stato.emetti) { stato.emetti = false; box.dispatchEvent(new CustomEvent("eugenio:ora", { bubbles: true, detail: valore() })); }
      });
    }
    // minuti assoluti (anche negativi o oltre il giorno): il giorno cambia di conseguenza
    function cambia(giorno, minuti, emetti = true) {
      let g = valido(giorno) ? giorno : stato.giorno, m = Math.round(minuti);
      while (m < 0) { m += 1440; g = sposta(g, -1); }
      while (m >= 1440) { m -= 1440; g = sposta(g, 1); }
      if (g === stato.giorno && m === stato.minuti) return;
      stato.giorno = g; stato.minuti = m;
      programma(emetti);
    }
    function imposta(v = {}, { silenzioso = false } = {}) {
      if (v.data instanceof Date && !Number.isNaN(v.data.getTime())) { const l = locale(v.data); cambia(l.giorno, l.minuti, !silenzioso); return; }
      const m = v.minuti === undefined || v.minuti === null || v.minuti === "" || !Number.isFinite(+v.minuti) ? stato.minuti : +v.minuti;
      cambia(valido(v.giorno) ? v.giorno : stato.giorno, m, !silenzioso);
    }

    // ------------------------------------------------------------------ comandi della data e dell'ora
    prima.addEventListener("click", () => cambia(sposta(stato.giorno, -1), stato.minuti));
    dopo.addEventListener("click", () => cambia(sposta(stato.giorno, 1), stato.minuti));
    bOggi.addEventListener("click", () => cambia(oggi(), stato.minuti));
    bNot.forEach((b) => b.addEventListener("click", () => cambia(b.dataset.giorno, stato.minuti)));
    campoData.addEventListener("change", () => { if (valido(campoData.value)) cambia(campoData.value, stato.minuti); });
    campoData.addEventListener("input", () => { if (valido(campoData.value)) cambia(campoData.value, stato.minuti); });
    // «10:30», «10.30», «1030» o «10»; un valore non valido torna com'era all'uscita dal campo
    const leggiOra = (fine) => {
      const t = campoOra.value.trim();
      const x = /^(\d{1,2})(?:[:.,h ]?(\d{2}))?$/.exec(t);
      const ok = x && +x[1] < 24 && +(x[2] || 0) < 60;
      // mentre si scrive vale solo un'ora completa («10:30», «1030»); all'uscita anche «10»
      if (ok && (fine || /^\d{1,2}[:.,h ]\d{2}$|^\d{4}$/.test(t))) cambia(stato.giorno, +x[1] * 60 + +(x[2] || 0));
      if (fine) campoOra.value = testoOra(stato.minuti);
    };
    campoOra.addEventListener("input", () => leggiOra(false));
    campoOra.addEventListener("change", () => leggiOra(true));
    campoOra.addEventListener("blur", () => leggiOra(true));
    campoOra.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") { leggiOra(true); return; }
      if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
      ev.preventDefault();
      const su = ev.key === "ArrowUp", passo = ev.shiftKey ? 60 : 15;
      const m = stato.minuti % passo ? (su ? Math.ceil(stato.minuti / passo) : Math.floor(stato.minuti / passo)) * passo : stato.minuti + (su ? passo : -passo);
      cambia(stato.giorno, m);
      campoOra.value = testoOra(((m % 1440) + 1440) % 1440);
    });
    const metaA = (pom) => { if ((stato.minuti >= 720) !== pom) cambia(stato.giorno, stato.minuti + (pom ? 720 : -720)); };
    bMat.addEventListener("click", () => metaA(false));
    bPom.addEventListener("click", () => metaA(true));
    meta.addEventListener("keydown", (ev) => {
      if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(ev.key)) return;
      ev.preventDefault();
      const pom = !(stato.minuti >= 720);
      metaA(pom); (pom ? bPom : bMat).focus();
    });

    // tastiera sul quadrante
    svg.addEventListener("keydown", (ev) => {
      const passo = ev.shiftKey ? 60 : 15;
      let m = null;
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") m = stato.minuti + passo;
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") m = stato.minuti - passo;
      else if (ev.key === "PageUp") m = stato.minuti + 60;
      else if (ev.key === "PageDown") m = stato.minuti - 60;
      else if (ev.key === "Home") m = 0;
      else if (ev.key === "End") m = 1425;
      if (m === null) return;
      ev.preventDefault();
      // con le frecce si resta sulla griglia dei 15 minuti
      if (ev.key.startsWith("Arrow") && !ev.shiftKey && stato.minuti % 15) m = ev.key === "ArrowRight" || ev.key === "ArrowUp"
        ? Math.ceil(stato.minuti / 15) * 15 : Math.floor(stato.minuti / 15) * 15;
      cambia(stato.giorno, m);
    });

    // trascinamento (mouse, penna, dito)
    function angolo(ev) {
      const r = svg.getBoundingClientRect();
      const x = (ev.clientX - r.left) / r.width * 100 - 50, y = (ev.clientY - r.top) / r.height * 100 - 50;
      return { a: (Math.atan2(x, -y) + 2 * Math.PI) % (2 * Math.PI), d: Math.hypot(x, y) };
    }
    const scarto = (a, b) => { const d = Math.abs(a - b) % (2 * Math.PI); return Math.min(d, 2 * Math.PI - d); };
    svg.addEventListener("pointerdown", (ev) => {
      if (ev.button !== undefined && ev.button !== 0) return;
      const p = angolo(ev);
      if (p.d > 50) return;
      ev.preventDefault();
      svg.focus({ preventScroll: true });
      const aOre = (stato.minuti % 720) / 720 * 2 * Math.PI, aMin = (stato.minuti % 60) / 60 * 2 * Math.PI;
      // la lancetta più vicina al puntatore; vicino al centro vince quella delle ore (è più corta)
      const sOre = scarto(p.a, aOre) - (p.d < 26 ? 0.6 : 0), sMin = scarto(p.a, aMin);
      stato.presa = { lancetta: sOre < sMin ? "ore" : "minuti", id: ev.pointerId, a: null, totale: stato.minuti };
      svg.classList.add("trascina");
      try { svg.setPointerCapture(ev.pointerId); } catch { /* puntatore già rilasciato */ }
      muovi(ev);
    });
    function muovi(ev) {
      const pr = stato.presa;
      if (!pr || ev.pointerId !== pr.id) return;
      const { a } = angolo(ev);
      const giro = pr.lancetta === "minuti" ? 60 : 720;
      const v = a / (2 * Math.PI) * giro;
      const attuale = pr.lancetta === "minuti" ? stato.minuti % 60 : stato.minuti % 720;
      let delta;
      if (pr.lancetta === "minuti") delta = Math.round(v) % 60 - attuale;
      else delta = Math.round(v / 5) * 5 % 720 - attuale;
      // il passaggio dalle 12 fa avanzare (o tornare) l'ora o la metà del giorno
      if (delta > giro / 2) delta -= giro;
      if (delta < -giro / 2) delta += giro;
      if (delta) cambia(stato.giorno, stato.minuti + delta);
    }
    svg.addEventListener("pointermove", muovi);
    const lascia = (ev) => {
      if (!stato.presa || ev.pointerId !== stato.presa.id) return;
      stato.presa = null; svg.classList.remove("trascina");
      try { svg.releasePointerCapture(ev.pointerId); } catch { /* già rilasciato */ }
    };
    svg.addEventListener("pointerup", lascia);
    svg.addEventListener("pointercancel", lascia);
    svg.addEventListener("lostpointercapture", lascia);

    disegna();
    const istanza = { box, imposta, valore, aggiornaSole: () => programma(false), disegna,
      get giorno() { return stato.giorno; }, get minuti() { return stato.minuti; } };
    box.orologio = istanza;
    return istanza;
  }

  window.EUGENIO_OROLOGIO = { crea, utc, locale, notevoli, albaTramonto, testoOra };
})();
