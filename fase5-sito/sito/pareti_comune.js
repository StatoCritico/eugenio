"use strict";
// Pezzi comuni delle pagine «Condensa e muffa» e «Verifica di Glaser» (window.EUGENIO_PARETI): campi numerici con controllo,
// cifre, tabelle, CSV e grafico a colonne mese per mese. Niente calcoli: stanno in condensa.js e glaser.js.
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const MESI_INTERI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const fmt = (v, d = 0) => (Number.isFinite(v) ? EUGENIO_NUMERI.formato(Math.abs(v) < 0.5 * 10 ** -d ? 0 : v, d).replace(/^-/, "−") : "—");
  // colori di stampa (tema chiaro) per i disegni che vanno nel PDF
  const STAMPA = { "--serie-1": "#1F3A6E", "--serie-2": "#C4532F", "--serie-3": "#4F86C6", "--serie-4": "#B57D00", "--segno": "#7A2E6A", "--linea": "#D0CCC4", "--bordo": "#8A857C",
    "--inchiostro": "#000000", "--tenue": "#404040", "--rialzo": "#F1EEE8", "--foglio": "#FFFFFF", "--primario": "#C4532F", "--errore": "#B00020", "--attenzione": "#B57D00", "--successo": "#2E7D32" };
  const colore = (nome, stampa) => (stampa ? STAMPA[nome] || "#000000" : `var(${nome})`);

  function h(tag, cls, testo) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (testo !== undefined && testo !== null) e.textContent = testo;
    return e;
  }
  function el(tag, attrs, parent, testo) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    }
    if (testo !== undefined) e.textContent = testo;
    if (parent) parent.appendChild(e);
    return e;
  }
  const numero = (s) => { const t = String(s).trim().replace(/\s/g, "").replace(/\.(?=\d{3}(\D|$))/g, (m, _, i, tutto) => (tutto.includes(",") ? "" : m)).replace(",", "."); return t === "" ? NaN : Number(t); };

  // un campo: valore, null (vuoto ammesso) o NaN (fuori dai limiti scritti in data-min e data-max, segnato in rosso)
  function campo(id) {
    const e = typeof id === "string" ? document.getElementById(id) : id;
    if (e.value.trim() === "" && e.dataset.vuoto !== undefined) { e.setAttribute("aria-invalid", "false"); return null; }
    const v = numero(e.value), ok = Number.isFinite(v) && v >= Number(e.dataset.min) && v <= Number(e.dataset.max);
    e.setAttribute("aria-invalid", ok ? "false" : "true");
    e.title = ok ? "" : `Un numero tra ${fmt(Number(e.dataset.min), (String(e.dataset.min).split(".")[1] || "").length)} e ${fmt(Number(e.dataset.max))}`;
    return ok ? v : NaN;
  }

  function cifra(valore, unita, etichetta, nota) {
    const d = h("div", "cifra"), b = h("b", null, valore);
    if (unita) b.appendChild(h("small", null, ` ${unita}`));
    d.append(b, h("span", null, etichetta));
    if (nota) d.appendChild(h("small", null, nota));
    return d;
  }
  // righe: [celle] oppure { celle, classe }; la prima cella è l'intestazione di riga
  function tabella(intestazioni, righe, titolo, classi = []) {
    const box = h("div", "tabella-scorre"), t = h("table", "mensili pareti-tabella");
    if (titolo) box.dataset.titolo = titolo;
    const r1 = t.createTHead().insertRow();
    intestazioni.forEach((c) => { const th = h("th", null, c); th.scope = "col"; r1.appendChild(th); });
    const b = t.createTBody();
    for (const r of righe) {
      const tr = b.insertRow(), celle = r.celle || r;
      if (r.classe) tr.className = r.classe;
      celle.forEach((c, i) => { const td = h(i ? "td" : "th", i ? classi[i] || "num" : null, c); if (!i) td.scope = "row"; tr.appendChild(td); });
    }
    box.appendChild(t);
    return box;
  }

  function salva(blob, nome) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = nome;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  // numeri con la virgola e senza punto delle migliaia; testi tra virgolette se serve
  const cellaCsv = (v) => (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v)) ? "" : typeof v === "number" ? String(+v.toFixed(4)).replace(".", ",")
    : /[;"\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
  function csv(nome, sezioni) {
    const righe = [`Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0), dati estratti il ${new Date().toLocaleDateString("it-IT")}`];
    for (const s of sezioni) righe.push("", cellaCsv(s.titolo), ...s.righe.map((r) => r.map(cellaCsv).join(";")));
    salva(new Blob(["\ufeff" + righe.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }), nome);
  }
  const nomeFile = (s) => String(s || "comune").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

  function legenda(dest, voci) {
    const l = h("div", "pareti-legenda");
    for (const [c, testo, tipo] of voci) { const v = h("span"), i = h("i", tipo || null); i.style.setProperty("--c", c); v.append(i, testo); l.appendChild(v); }
    dest.appendChild(l);
  }
  // passo «tondo» dell'asse per circa `n` tacche
  function passo(max, n = 5) { const g = max / n, p = 10 ** Math.floor(Math.log10(g)); return [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= g - 1e-12); }

  // colonne (impilate), linee facoltative e soglie per i 12 mesi. o: { colonne: [{ nome, colore, valori }], linee: [idem], soglie: [{ v, nome, colore }], unita, dec, max, descrizione }
  function graficoMesi(dest, misure, o) {
    const m = misure || {}, W = Math.max(280, m.larghezza || 560), H = m.riquadro ? m.altezza : 230, st = !!o.stampa;
    const sx = 52, dx = 8, su = 26, gi = 26, C = (n) => colore(n, st), testo = { "font-size": 12, "font-family": "Helvetica, Arial, sans-serif" };
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": o.descrizione, ...(st ? { width: W, height: H, xmlns: NS } : {}) }, dest);
    const somme = MESI.map((_, i) => o.colonne.reduce((a, c) => a + (Number.isFinite(c.valori[i]) ? c.valori[i] : 0), 0));
    const linee = o.linee || [], max = Math.max(o.max || 0, ...somme, ...linee.flatMap((l) => l.valori.filter(Number.isFinite)), ...(o.soglie || []).filter((s) => s.sempre).map((s) => s.v * 1.05), 1e-9), pa = passo(max), alto = Math.ceil(max / pa - 1e-9) * pa;
    const Y = (v) => su + (H - su - gi) * (1 - v / alto), pas = (W - sx - dx) / 12;
    for (let v = 0; v <= alto + pa / 1e6; v += pa) {
      el("line", { x1: sx, x2: W - dx, y1: Y(v), y2: Y(v), stroke: C("--linea"), "stroke-width": 1 }, svg);
      el("text", { x: sx - 6, y: Y(v) + 4, "text-anchor": "end", fill: C("--tenue"), ...testo }, svg, fmt(v, pa < 1 ? 1 : 0));
    }
    el("text", { x: 2, y: 11, fill: C("--tenue"), ...testo }, svg, o.unita);
    const punti = MESI.map((nome, i) => {
      const x = sx + pas * (i + 0.5), elementi = [], righe = [];
      let base = 0;
      for (const c of o.colonne) {
        const v = c.valori[i];
        if (!Number.isFinite(v)) { righe.push([C(c.colore), `${c.nome}: —`]); continue; }
        if (v > 0) elementi.push(el("rect", { x: x - pas * 0.34, y: Y(base + v), width: pas * 0.68, height: Math.max(0.5, Y(base) - Y(base + v)), fill: c.coloreMese ? C(c.coloreMese(i)) : C(c.colore) }, svg));
        righe.push([c.coloreMese ? C(c.coloreMese(i)) : C(c.colore), `${c.nome}: ${fmt(v, o.dec || 0)} ${o.unita}`]);
        base += v;
      }
      for (const l of linee) righe.push([C(l.colore), `${l.nome}: ${fmt(l.valori[i], o.dec || 0)} ${o.unita}`]);
      if (W > 420 || i % 2 === 0) el("text", { x, y: H - 8, "text-anchor": "middle", fill: C("--tenue"), ...testo }, svg, nome);
      return { x, titolo: MESI_INTERI[i], righe, elementi };
    });
    for (const l of linee) {
      const q = l.valori.map((v, i) => [sx + pas * (i + 0.5), Y(v)]);
      el("path", { d: q.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(""), fill: "none", stroke: C(l.colore), "stroke-width": 2.5, "stroke-linejoin": "round" }, svg);
      q.forEach(([x, y]) => el("circle", { cx: x, cy: y, r: 4, fill: C(l.colore), stroke: C("--foglio"), "stroke-width": 1.5 }, svg));
    }
    for (const s of o.soglie || []) if (s.v <= alto) el("line", { x1: sx, x2: W - dx, y1: Y(s.v), y2: Y(s.v), stroke: C(s.colore), "stroke-width": 2, "stroke-dasharray": "7 4" }, svg);
    if (!st) {
      if (window.EUGENIO_GRAFICI) window.EUGENIO_GRAFICI.osserva(svg, punti, { area: [sx, su, W - dx, H - gi], guida: false });
      legenda(dest, [...(o.legenda || o.colonne.map((c) => [C(c.colore), c.nome])), ...linee.map((l) => [C(l.colore), l.nome, "linea"]), ...(o.soglie || []).filter((s) => s.v <= alto).map((s) => [C(s.colore), s.nome, "tratto"])]);
    }
    return svg;
  }

  window.EUGENIO_PARETI = { MESI, MESI_INTERI, fmt, h, el, numero, campo, cifra, tabella, salva, csv, nomeFile, legenda, passo, colore, graficoMesi, NS };
})();
