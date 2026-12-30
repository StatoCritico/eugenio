"use strict";
// Grafici di «Calcolo FV in autoconsumo» (26/12/2026) sopra grafici.js: riquadro ↗, valori al passaggio, legenda, immagini.
//   EUGENIO_FV_GRAFICI.mostra(box, titolo, definizione, { nota })     definizione.tipo = "barre" | "linee" | "mappa" | "tornado"
//    barre    { etichette, pile: [{ nome, serie: [i, …] }], serie: [{ nome, colore, valori }], unita, dec, linee: [{ nome, colore, valori, tratto }],
//               segnate: [{ i, testo }] }        una pila per gruppo di serie impilate; i valori null non si disegnano
//    linee    { x: [numeri], titoloX: (i) => testo, tacche: [[x, testo]], serie: [{ nome, colore, valori, area, tratto }], unita, dec, orizzontali: [{ v, nome, colore }],
//               verticali: [{ x, nome }], zero }
//    mappa    { righe: [testi], colonne: [testi], valori: [[…]], unita, dec, titoloColonna: (j) => testo }
//    tornado  { voci: [{ nome, basso, alto, testoBasso, testoAlto }], base, unita, dec }
//   await EUGENIO_FV_GRAFICI.immagine(definizione, titolo, "svg"|"png"|"jpeg", { larghezza, altezza }) → Blob, sempre su fondo bianco
(function () {
  const G = window.EUGENIO_GRAFICI, NS = "http://www.w3.org/2000/svg";
  const f = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(v) ? "–" : window.EUGENIO_NUMERI.formato(v, d).replace(/^-(?=[0,.]*$)/, "").replace(/^-/, "−"));
  const fin = Number.isFinite;
  function el(tag, a = {}, p) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(a)) { if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v); }
    if (p) p.appendChild(e);
    return e;
  }
  // tacche tonde che coprono [lo, hi], zero compreso se `zero`
  function scala(lo, hi, zero = true, n = 5) {
    if (zero) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    if (!fin(lo) || !fin(hi)) { lo = 0; hi = 1; }
    if (hi - lo < 1e-9) hi = lo + 1;
    const g = (hi - lo) / n, p = 10 ** Math.floor(Math.log10(g)), passo = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= g * 0.999);
    const a = Math.floor(lo / passo + 1e-9) * passo, b = Math.ceil(hi / passo - 1e-9) * passo, t = [];
    for (let v = a; v <= b + passo / 1000; v += passo) t.push(Math.abs(v) < passo / 1e6 ? 0 : v);
    return { a, b, t, dec: passo >= 1 && passo !== 2.5 ? 0 : Math.max(0, Math.ceil(-Math.log10(passo) + (/^[^1-9]*25/.test(String(passo)) ? 1 : 0))) };
  }
  // assi comuni; restituisce X e Y dell'area
  function telaio(dest, m, nome, sc, unita, { gi = 26, destra = 10 } = {}) {
    const W = m && m.larghezza ? Math.max(300, m.riquadro ? m.larghezza : Math.min(1000, m.larghezza)) : 620, H = m && m.altezza ? m.altezza : 250;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest);
    const sx = 14 + 6.6 * Math.max(...sc.t.map((v) => f(v, sc.dec).length)), su = 24, dx = W - destra, giu = H - gi, Y = (v) => giu - (giu - su) * (v - sc.a) / (sc.b - sc.a);
    const scritta = (x, y, t, a = "middle", extra = {}) => { const e = el("text", { x: x.toFixed(1), y: y.toFixed(1), "text-anchor": a, "font-size": 12, fill: "var(--tenue)", ...extra }, svg); e.textContent = t; return e; };
    for (const v of sc.t) { el("line", { x1: sx, x2: dx, y1: Y(v).toFixed(1), y2: Y(v).toFixed(1), stroke: v === 0 ? "var(--bordo)" : "var(--linea)", "stroke-width": 1 }, svg); scritta(sx - 6, Y(v) + 4, f(v, sc.dec), "end"); }
    scritta(4, 13, unita, "start");
    return { svg, W, H, sx, su, dx, giu, Y, scritta };
  }
  const TRATTI = { linea: "", tratteggio: "7 4", punti: "2 3" };

  function barre(dest, m, D, nome) {
    const n = D.etichette.length, somma = (p, i, segno) => p.serie.reduce((s, k) => { const v = D.serie[k].valori[i]; return s + (fin(v) && Math.sign(v) === segno ? v : 0); }, 0);
    const tutti = D.pile.flatMap((p) => D.etichette.map((_, i) => [somma(p, i, 1), somma(p, i, -1)])).flat().concat((D.linee || []).flatMap((l) => l.valori.filter(fin)));
    const T = telaio(dest, m, nome, scala(Math.min(...tutti), Math.max(...tutti)), D.unita), passo = (T.dx - T.sx) / n, q = D.pile.length;
    const largo = Math.min(passo * 0.8, 64 * q), bx = largo / q, punti = [], salto = Math.ceil(Math.max(...D.etichette.map((e) => String(e).length)) * 6.8 / passo);
    D.etichette.forEach((e, i) => {
      const x = T.sx + passo * (i + 0.5), elementi = [], righe = [], segni = [];
      D.pile.forEach((p, k) => {
        let su = 0, giu = 0;
        for (const s of p.serie) {
          const S = D.serie[s], v = S.valori[i];
          righe.push([S.colore, `${S.nome}: ${f(v, D.dec)}${fin(v) ? ` ${D.unita}` : ""}`]);
          if (!fin(v) || v === 0) continue;
          const da = v > 0 ? su : giu, a = da + v; if (v > 0) su = a; else giu = a;
          const y0 = T.Y(Math.max(da, a)), h = Math.abs(T.Y(da) - T.Y(a));
          elementi.push(el("rect", { x: (x - largo / 2 + bx * k + 0.75).toFixed(1), y: y0.toFixed(1), width: Math.max(1, bx - 1.5).toFixed(1), height: Math.max(0.5, h).toFixed(1), fill: typeof S.colore === "function" ? S.colore(i) : S.colore, stroke: "var(--foglio)", "stroke-width": 0.5 }, T.svg));
        }
      });
      for (const l of D.linee || []) if (fin(l.valori[i])) { righe.push([l.colore, `${l.nome}: ${f(l.valori[i], D.dec)} ${D.unita}`]); segni.push([x, T.Y(l.valori[i]), l.colore]); }
      if (i % Math.max(1, salto) === 0) T.scritta(x, T.H - 8, e);
      const s = (D.segnate || []).filter((z) => z.i === i);
      if (s.length) T.scritta(x, 20, "▼", "middle", { fill: "var(--segno)" });
      s.forEach((z) => righe.push([null, z.testo]));
      punti.push({ x, titolo: D.titoli ? D.titoli[i] : e, righe, elementi, segni });
    });
    for (const l of D.linee || []) {
      const d = l.valori.map((v, i) => (fin(v) ? [T.sx + passo * (i + 0.5), T.Y(v)] : null)).filter(Boolean).map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join("");
      el("path", { d, fill: "none", stroke: l.colore, "stroke-width": 2, ...(TRATTI[l.tratto] ? { "stroke-dasharray": TRATTI[l.tratto] } : {}) }, T.svg);
    }
    if (G && !(m && m.immagine)) G.osserva(T.svg, punti, { area: [T.sx, T.su, T.dx, T.giu], guida: false });
    return [...D.serie.filter((s) => !s.senzaLegenda).map((s) => [s.nome, typeof s.colore === "function" ? s.campione : s.colore]), ...(D.linee || []).map((l) => [l.nome, l.colore, l.tratto || "linea"]), ...[...new Set((D.segnate || []).map((s) => s.legenda))].filter(Boolean).map((t) => [`▼ ${t}`, null])];
  }

  function linee(dest, m, D, nome) {
    const val = D.serie.flatMap((s) => s.valori.filter(fin)).concat((D.orizzontali || []).map((o) => o.v)), min = val.reduce((a, b) => Math.min(a, b), Infinity), max = val.reduce((a, b) => Math.max(a, b), -Infinity);
    const T = telaio(dest, m, nome, scala(min, max, D.zero !== false), D.unita), x0 = D.x[0], x1 = D.x[D.x.length - 1], X = (v) => T.sx + (T.dx - T.sx) * (x1 === x0 ? 0.5 : (v - x0) / (x1 - x0));
    let ultimo = -1e9;
    for (const [v, t] of D.tacche) { const x = X(v), l = String(t).length * 3.4; if (x - l < ultimo + 4 || x < T.sx - 1) continue; const xx = Math.min(T.W - l - 1, x); T.scritta(xx, T.H - 8, t); ultimo = xx + l; el("line", { x1: x, x2: x, y1: T.giu, y2: T.giu + 4, stroke: "var(--bordo)" }, T.svg); }
    for (const v of D.verticali || []) el("line", { x1: X(v.x), x2: X(v.x), y1: T.su, y2: T.giu, stroke: "var(--segno)", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, T.svg);
    for (const s of D.serie) {
      let d = "", dentro = false, primo = null, fine = null; const zero = T.giu;
      s.valori.forEach((v, i) => { if (!fin(v)) { dentro = false; return; } const p = `${X(D.x[i]).toFixed(1)} ${T.Y(v).toFixed(1)}`; if (primo === null) primo = X(D.x[i]); fine = X(D.x[i]); d += `${dentro ? "L" : "M"}${p}`; dentro = true; });
      if (!d) continue;
      if (s.area) el("path", { d: `${d}L${fine.toFixed(1)} ${zero.toFixed(1)}L${primo.toFixed(1)} ${zero.toFixed(1)}Z`, fill: s.colore, "fill-opacity": 0.22, stroke: "none" }, T.svg);
      el("path", { d, fill: "none", stroke: s.colore, "stroke-width": 2, "stroke-linejoin": "round", ...(TRATTI[s.tratto] ? { "stroke-dasharray": TRATTI[s.tratto] } : {}) }, T.svg);
    }
    for (const o of D.orizzontali || []) el("line", { x1: T.sx, x2: T.dx, y1: T.Y(o.v), y2: T.Y(o.v), stroke: o.colore || "var(--segno)", "stroke-width": 1.5, "stroke-dasharray": "7 4" }, T.svg);
    const punti = D.x.map((v, i) => ({ x: X(v), titolo: D.titoloX(i), righe: [...D.serie.map((s) => [s.colore, `${s.nome}: ${f(s.valori[i], D.dec)}${fin(s.valori[i]) ? ` ${s.unita || D.unita}` : ""}`]), ...(D.righe ? D.righe(i) : [])],
      segni: D.serie.filter((s) => fin(s.valori[i])).map((s) => [X(v), T.Y(s.valori[i]), s.colore]) }));
    if (G && !(m && m.immagine)) G.osserva(T.svg, punti, { area: [T.sx, T.su, T.dx, T.giu] });
    return [...D.serie.map((s) => [s.nome, s.colore, s.tratto || "linea"]), ...(D.orizzontali || []).map((o) => [o.nome, o.colore || "var(--segno)", "tratteggio"]), ...(D.verticali || []).filter((v) => v.nome).map((v) => [v.nome, "var(--segno)", "tratteggio"])];
  }

  function mappa(dest, m, D, nome) {
    const W = m && m.larghezza ? Math.max(300, m.riquadro ? m.larghezza : Math.min(1000, m.larghezza)) : 620, H = m && m.altezza ? m.altezza : 290;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest), sx = 34, su = 22, dx = W - 6, giu = H - 24, nr = D.righe.length, nc = D.colonne.length;
    const cw = (dx - sx) / nc, ch = (giu - su) / nr, max = Math.max(1e-9, ...D.valori.flat().filter(fin)), punti = [];
    const scritta = (x, y, t, a = "middle") => { el("text", { x: x.toFixed(1), y: y.toFixed(1), "text-anchor": a, "font-size": 12, fill: "var(--tenue)" }, svg).textContent = t; };
    scritta(4, 13, D.unita, "start");
    D.righe.forEach((r, i) => scritta(sx - 5, su + ch * (i + 0.5) + 4, r, "end"));
    const salto = Math.ceil(24 / cw);
    for (let j = 0; j < nc; j++) {
      if (j % salto === 0) scritta(sx + cw * (j + 0.5), H - 8, D.colonne[j]);
      const elementi = [], righe = [];
      for (let i = 0; i < nr; i++) {
        const v = D.valori[i][j];
        el("rect", { x: (sx + cw * j).toFixed(1), y: (su + ch * i).toFixed(1), width: (cw - 1).toFixed(1), height: (ch - 1).toFixed(1), fill: "var(--linea)", "fill-opacity": 0.5 }, svg);
        if (fin(v) && v > 0) elementi.push(el("rect", { x: (sx + cw * j).toFixed(1), y: (su + ch * i).toFixed(1), width: (cw - 1).toFixed(1), height: (ch - 1).toFixed(1), fill: "var(--primario)", "fill-opacity": (0.08 + 0.92 * v / max).toFixed(3) }, svg));
        righe.push([null, `${D.righe[i]}: ${f(v, D.dec)} ${D.unita}`]);
      }
      punti.push({ x: sx + cw * (j + 0.5), titolo: D.titoloColonna(j), righe, elementi });
    }
    if (G && !(m && m.immagine)) G.osserva(svg, punti, { area: [sx, su, dx, giu], guida: false });
    return [[`più intenso = di più (massimo ${f(max, D.dec)} ${D.unita})`, "var(--primario)"]];
  }

  function tornado(dest, m, D, nome) {
    const W = m && m.larghezza ? Math.max(300, m.riquadro ? m.larghezza : Math.min(1000, m.larghezza)) : 620, n = D.voci.length, stretto = W < 480, riga = stretto ? 44 : 30, H = m && m.altezza ? m.altezza : 44 + n * riga;
    const val = D.voci.flatMap((v) => [v.basso, v.alto]).filter(fin).concat([D.base]), sc = scala(Math.min(...val), Math.max(...val), false, stretto ? 3 : W < 640 ? 4 : 6);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest), sx = stretto ? 8 : Math.min(W * 0.36, 230), dx = W - 14, su = 22, giu = H - 22, r = (giu - su) / n, X = (v) => sx + (dx - sx) * (v - sc.a) / (sc.b - sc.a);
    const scritta = (x, y, t, a, c = "var(--tenue)") => { el("text", { x: x.toFixed(1), y: y.toFixed(1), "text-anchor": a, "font-size": 12, fill: c }, svg).textContent = t; };
    let fine = -1;
    sc.t.forEach((v, i) => { el("line", { x1: X(v), x2: X(v), y1: su, y2: giu, stroke: "var(--linea)" }, svg); const t = f(v, sc.dec), l = t.length * 6.8, x0 = i === 0 ? X(v) : i === sc.t.length - 1 ? X(v) - l : X(v) - l / 2; if (x0 > fine && (i === sc.t.length - 1 || x0 + l < X(sc.b) - 60)) { scritta(X(v), H - 6, t, i === 0 ? "start" : i === sc.t.length - 1 ? "end" : "middle"); fine = x0 + l + 6; } });
    scritta(stretto ? sx : dx, 13, D.unita, stretto ? "start" : "end");
    // ogni voce è un piccolo SVG a sé: così osserva(), che guarda in orizzontale, mostra i valori della riga sotto il puntatore
    D.voci.forEach((v, i) => {
      const y = su + r * i, h = stretto ? r * 0.42 : r * 0.62, yb = stretto ? r * 0.5 : (r - h) / 2, due = Math.sign(v.basso - D.base) === Math.sign(v.alto - D.base);
      const g = el("svg", { x: 0, y: y.toFixed(1), width: W, height: r.toFixed(1), viewBox: `0 0 ${W} ${r.toFixed(1)}`, style: `width:${W}px;height:${r.toFixed(1)}px` }, svg), barre2 = [];
      el("text", { x: stretto ? sx : sx - 8, y: (stretto ? r * 0.38 : r / 2 + 4).toFixed(1), "text-anchor": stretto ? "start" : "end", "font-size": 12, fill: "var(--inchiostro)" }, g).textContent = v.nome;
      [[v.basso, "var(--serie-3)"], [v.alto, "var(--serie-1)"]].forEach(([x, c], k) => { if (fin(x)) barre2.push(el("rect", { x: Math.min(X(x), X(D.base)).toFixed(1), y: (yb + (due && k ? h / 2 : 0)).toFixed(1), width: Math.max(1, Math.abs(X(x) - X(D.base))).toFixed(1), height: (h / (due ? 2 : 1)).toFixed(1), fill: c }, g)); });
      if (G && !(m && m.immagine)) { g.setAttribute("role", "img"); g.setAttribute("aria-label", v.nome);
        G.osserva(g, [{ x: X(D.base), titolo: v.nome, elementi: barre2, righe: [["var(--serie-3)", `${v.testoBasso}: ${f(v.basso, D.dec)} ${D.unita}`], ["var(--serie-1)", `${v.testoAlto}: ${f(v.alto, D.dec)} ${D.unita}`], [null, `scelte attuali: ${f(D.base, D.dec)} ${D.unita}`]] }], { area: [0, 0, W, r], guida: false }); }
    });
    el("line", { x1: X(D.base), x2: X(D.base), y1: su - 4, y2: giu, stroke: "var(--inchiostro)", "stroke-width": 1.5, "pointer-events": "none" }, svg);
    return [["valore più basso", "var(--serie-3)"], ["valore più alto", "var(--serie-1)"]];
  }

  const TIPI = { barre, linee, mappa, tornado };
  function legenda(voci) {
    const d = document.createElement("div"); d.className = "legenda";
    for (const [nome, colore, tratto] of voci) {
      const s = document.createElement("span");
      if (colore) { const i = document.createElement("i"); if (tratto) { i.className = `linea${tratto === "tratteggio" ? " tratto" : tratto === "punti" ? " punti" : ""}`; i.style.borderTopColor = colore; } else i.style.background = colore; s.appendChild(i); }
      s.append(nome); d.appendChild(s);
    }
    return d;
  }
  const memoria = new WeakMap();
  function mostra(box, titolo, D, { nomeFile = "grafico", nota = "" } = {}) {
    memoria.set(box, { titolo, D, nomeFile });
    G.registra(box, (dest, m) => { dest.appendChild(legenda(TIPI[D.tipo](dest, m, D, titolo))); }, { titolo, adatta: true });
    let p = box.nextElementSibling;
    if (!p || !p.classList.contains("fv-immagini")) {
      p = document.createElement("p"); p.className = "fv-immagini"; p.append("Immagine: ");
      for (const k of ["PNG", "SVG"]) { const b = document.createElement("button"); b.type = "button"; b.className = "bottone secondario piccolo"; b.textContent = k; b.setAttribute("aria-label", `Scarica l'immagine ${k} del grafico`);
        b.addEventListener("click", async () => { const x = memoria.get(box); salva(await immagine(x.D, x.titolo, k.toLowerCase()), `${x.nomeFile}.${k.toLowerCase()}`); }); p.appendChild(b); }
      box.after(p);
    }
    p.dataset.nota = nota;
  }
  function salva(blob, nome) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 20000); }

  // SVG autonomo coi colori di stampa (tema chiaro, vestito Corallo), messi e tolti nello stesso istante: a video non si vede nulla
  function svgStampa(D, titolo, { larghezza = 900, altezza = 420, fonte = true } = {}) {
    const r = document.documentElement, tema = r.dataset.theme, vestito = r.dataset.vestito, ferma = document.createElement("style"), box = document.createElement("div");
    ferma.textContent = "*{transition:none!important}"; box.style.cssText = "position:absolute;left:-99999px;top:0;width:900px"; document.head.appendChild(ferma); document.body.appendChild(box);
    r.dataset.theme = "light"; delete r.dataset.vestito;
    try {
      const voci = TIPI[D.tipo](box, { larghezza, altezza, riquadro: true, immagine: true }, D, titolo), svg = box.querySelector("svg"), colore = (v) => { const s = document.createElement("span"); s.style.color = v; box.appendChild(s); const c = getComputedStyle(s).color; s.remove(); return c; };
      svg.querySelectorAll("*").forEach((e) => { const s = getComputedStyle(e); for (const k of ["fill", "stroke"]) if (e.style.getPropertyValue(k)) { e.setAttribute(k, s.getPropertyValue(k)); e.style.removeProperty(k); } if (!e.getAttribute("style")) e.removeAttribute("style"); });
      const testa = 34, cont = [], esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); let x = 14, y = testa + altezza + 18;
      for (const [nome, c, tratto] of voci) { const l = nome.length * 6.6 + 40; if (x + l > larghezza && x > 14) { x = 14; y += 18; }
        const k = c ? colore(c) : null; if (k) cont.push(tratto ? `<line x1="${x}" x2="${x + 20}" y1="${y - 4}" y2="${y - 4}" stroke="${k}" stroke-width="2.5"${TRATTI[tratto] ? ` stroke-dasharray="${TRATTI[tratto]}"` : ""}/>` : `<rect x="${x + 3}" y="${y - 9}" width="14" height="10" fill="${k}"/>`);
        cont.push(`<text x="${x + (k ? 26 : 0)}" y="${y}" font-size="12" fill="#333333">${esc(nome)}</text>`); x += l; }
      const H = y + (fonte ? 26 : 10);
      return { testo: `<svg xmlns="${NS}" width="${larghezza}" height="${H}" viewBox="0 0 ${larghezza} ${H}" font-family="Hanken Grotesk, Arial, Helvetica, sans-serif"><rect width="100%" height="100%" fill="#ffffff"/><text x="14" y="22" font-size="16" font-weight="700" fill="#1a1a1a">${esc(titolo)}</text><g transform="translate(0 ${testa})">${new XMLSerializer().serializeToString(svg).replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "")}</g>${cont.join("")}${fonte ? `<text x="14" y="${H - 8}" font-size="11" fill="#555555">Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0)</text>` : ""}</svg>`, larghezza, altezza: H };
    } finally {
      if (tema === undefined) delete r.dataset.theme; else r.dataset.theme = tema;
      if (vestito !== undefined) r.dataset.vestito = vestito;
      box.remove(); void r.offsetWidth; ferma.remove();
    }
  }
  async function immagine(D, titolo, formato = "svg", opz = {}) {
    const s = svgStampa(D, titolo, opz), b = new Blob([s.testo], { type: "image/svg+xml;charset=utf-8" });
    if (formato === "svg") return b;
    const u = URL.createObjectURL(b);
    try {
      const im = new Image(); im.src = u; await im.decode();
      const c = document.createElement("canvas"), k = opz.scala || 2; c.width = s.larghezza * k; c.height = s.altezza * k;
      const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(im, 0, 0, c.width, c.height);
      const out = await new Promise((ok) => c.toBlob(ok, `image/${formato}`, 0.92)); out.larghezza = c.width; out.altezza = c.height;
      return out;
    } finally { URL.revokeObjectURL(u); }
  }
  window.EUGENIO_FV_GRAFICI = { mostra, immagine, salva, definizione: (box) => memoria.get(box) || null, _scala: scala };
})();
