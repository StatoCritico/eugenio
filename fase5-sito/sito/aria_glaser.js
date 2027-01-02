"use strict";
// Trattamento aria › Verifica di Glaser: la pagina. I calcoli sono in glaser.js (gemello Python aria/glaser.py).
(function () {
  const G = window.EUGENIO_GLASER, K = window.EUGENIO_CONDENSA, P = window.EUGENIO_PSICRO, Q = window.EUGENIO_PARETI, GO = window.EUGENIO_GRUPPI_ORE, GR = window.EUGENIO_GRAFICI;
  const { MESI, MESI_INTERI, fmt, h, el, cifra, tabella, colore } = Q, $ = (id) => document.getElementById(id);
  // «l'80 %», «all'8 %», «all'11 %», altrimenti «il 70 %», «al 70 %»
  const artPc = (a, v) => (/^(8|11(?!\d)|1(?!\d))/.test(v) ? { al: "all'", il: "l'", del: "dell'" }[a] : a + " ") + v;
  const MAX_STRATI = 15, st = { serie: null, clima: null, strati: [], esempio: "muratura", mese: null, asse: "cm", ris: null };
  const testoNum = (v, d = 6) => (v === null || v === undefined || !Number.isFinite(v) ? "" : String(+v.toFixed(d)).replace(".", ","));

  // ------------------------------------------------------------------------------------------------ strati
  // uno strato della pagina: { m: indice del materiale (−1 = altro), cm, lambda, mu, sd, rho } come numeri o null
  const daEsempio = (k) => G.ESEMPI[k].strati.map(([m, cm]) => strato(m, cm));
  function strato(m, cm) { const q = G.MATERIALI[m]; return { m, cm: cm || q.cm, lambda: q.lambda, mu: q.mu, sd: q.sd, rho: q.rho }; }
  const nome = (q) => (q.m >= 0 ? G.MATERIALI[q.m].nome : "Altro materiale");
  const fondo = (j) => `color-mix(in srgb, var(--serie-${(j % 6) + 1}) 45%, var(--foglio))`;
  const CAMPI = [["cm", "Spessore, cm", 0.001, 300], ["lambda", "λ, W/(m·K)", 0.001, 500], ["mu", "μ", 1, 1e7], ["sd", "Sd, m", 0.0001, 1e5], ["rho", "Densità, kg/m³", 1, 20000]];

  Object.entries(G.ESEMPI).forEach(([k, e]) => {
    const b = h("button", "bottone secondario piccolo", e.nome); b.type = "button"; b.dataset.esempio = k;
    b.addEventListener("click", () => { st.strati = daEsempio(k); st.mese = null; $("gla-tipo").value = e.tipo || "parete"; rsiDelTipo(); disegnaStrati(); calcola(); });
    $("gla-esempi").appendChild(b);
  });
  // la resistenza superficiale segue il tipo, ma un valore scritto dall'utente resta
  function rsiDelTipo() {
    const v = Q.numero($("gla-rsi").value), usuali = Object.values(G.TIPI).map((x) => x.rsi);
    if (usuali.includes(v)) $("gla-rsi").value = testoNum(G.TIPI[$("gla-tipo").value].rsi, 2).padEnd(4, "0");
  }
  const tipo = () => $("gla-tipo").value, COSA = { parete: "la parete", tetto: "il tetto", pavimento: "il pavimento" };
  function disegnaStrati(fuoco) {
    const box = $("gla-strati");
    box.textContent = "";
    st.strati.forEach((q, j) => {
      const li = h("li", "gla-strato"), testa = h("div", "gla-testa"), num = h("div", "gla-numeri"), sel = h("select");
      li.style.setProperty("--fondo-strato", fondo(j));
      sel.setAttribute("aria-label", `Materiale dello strato ${j + 1}`);
      [...G.MATERIALI.map((m, i) => [i, m.nome]), [-1, "Altro materiale"]].forEach(([i, t]) => { const o = h("option", null, t); o.value = String(i); sel.appendChild(o); });
      sel.value = String(q.m);
      sel.addEventListener("change", () => { const m = Number(sel.value); st.strati[j] = m >= 0 ? strato(m) : { ...q, m }; disegnaStrati(); calcola(); });
      testa.append(h("b", null, String(j + 1)), sel);
      for (const [segno, testo, fa, no] of [["↑", "Sposta verso l'interno", () => scambia(j, j - 1), j === 0], ["↓", "Sposta verso l'esterno", () => scambia(j, j + 1), j === st.strati.length - 1],
        ["×", "Togli lo strato", () => { st.strati.splice(j, 1); disegnaStrati(); calcola(); $("gla-aggiungi").focus(); }, st.strati.length === 1]]) {
        const b = h("button", "bottone secondario", segno); b.type = "button"; b.title = testo; b.setAttribute("aria-label", `${testo}: strato ${j + 1}, ${nome(q)}`); b.disabled = no; b.dataset.fa = segno;
        b.addEventListener("click", fa); testa.appendChild(b);
      }
      for (const [k, t, mn, mx] of CAMPI) {
        const l = h("label"), i = h("input"); i.type = "text"; i.inputMode = "decimal"; i.value = testoNum(q[k]); i.dataset.min = mn; i.dataset.max = mx; i.dataset.campo = k;
        if (k === "sd" || k === "rho" || k === "mu") i.dataset.vuoto = "";
        l.append(h("span", null, t), i); num.appendChild(l);
        i.addEventListener("input", () => { q[k] = Q.campo(i); aggiornaSd(num, q); programma(); });
      }
      aggiornaSd(num, q);
      li.append(testa, num); box.appendChild(li);
    });
    if (fuoco !== undefined && box.children[fuoco]) box.children[fuoco].querySelector("select").focus();
    $("gla-aggiungi").disabled = st.strati.length >= MAX_STRATI;
  }
  function aggiornaSd(num, q) {
    const sd = q.mu > 0 && q.cm > 0 ? q.mu * q.cm / 100 : NaN, c = (k) => num.querySelector(`[data-campo=${k}]`);
    c("sd").placeholder = q.sd === null && Number.isFinite(sd) ? testoNum(sd, 3) : ""; c("mu").disabled = q.sd !== null;
    if (q.sd === null && q.mu === null) c("mu").setAttribute("aria-invalid", "true");
  }
  function scambia(a, b) { [st.strati[a], st.strati[b]] = [st.strati[b], st.strati[a]]; disegnaStrati(b); calcola(); }
  $("gla-aggiungi").addEventListener("click", () => { st.strati.push(strato(1)); disegnaStrati(st.strati.length - 1); calcola(); });

  // ------------------------------------------------------------------------------------------------ calcolo
  const modo = () => document.querySelector("input[name=gla-modo]:checked").value;
  function leggi() {
    const v = {}, m = modo();
    document.querySelectorAll("[data-modo]").forEach((e) => { e.hidden = e.dataset.modo !== m; });
    for (const [k, id] of [["rsi", "rsi"], ["rse", "rse"], ["ti", "ti"], ["soglia", "soglia"], ["rsiSup", "rsi-sup"], ["sogliaMuffa", "soglia-muffa"], ["sogliaCondensa", "soglia-condensa"], ["ponte", "frsi-ponte"], ["lambdaIso", "lambda-iso"], ...(m === "fisse" ? [["ur", "ur"], ["urEstate", "ur-estate"]] : [["G", "g"], ["V", "v"], ["n", "n"]])]) v[k] = Q.campo(`gla-${id}`);
    $("gla-ti-estate").placeholder = st.estateFresca ? "20" : "26";
    const te = Q.campo("gla-ti-estate"); v.tiEstate = te === null ? (st.estateFresca ? 20 : 26) : te;
    v.motivo = Object.values(v).some(Number.isNaN) ? "Controlla i campi segnati in rosso." : v.sogliaCondensa < v.sogliaMuffa ? "La soglia della condensa non può essere più bassa di quella della muffa." : "";
    v.interni = { modo: m, inverno: { t: v.ti, ur: v.ur }, estate: { t: v.tiEstate, ur: v.urEstate }, mesiEstate: K.MESI_ESTATE, G: v.G, V: v.V, n: v.n };
    v.motivoStrati = st.strati.some((q) => !(q.cm > 0) || !(q.lambda > 0) || !(q.sd > 0 || (q.sd === null && q.mu > 0)) || Number.isNaN(q.rho)) ? "Completa gli strati: servono spessore, λ e μ oppure Sd." : "";
    return v;
  }
  function calcola() {
    const v = leggi();
    st.ris = null;
    let par = null;
    if (!v.motivoStrati && !Number.isNaN(v.rsi) && !Number.isNaN(v.rse)) {
      par = G.parete(st.strati.map((q) => ({ nome: nome(q), d: q.cm / 100, lambda: q.lambda, mu: q.mu, sd: q.sd, rho: q.rho })), { rsi: v.rsi, rse: v.rse });
      $("gla-riepilogo").textContent = `Spessore ${fmt(par.spessore * 100, 1)} cm, trasmittanza U = ${fmt(par.U, 2)} W/m²K, Sd totale ${fmt(par.sd, 2)} m.`;
    } else $("gla-riepilogo").textContent = `— ${v.motivoStrati || v.motivo}`;
    st.par = par; $("gla-porta").disabled = !par || par.U < 0.05 || par.U > 5;
    $("gla-porta").textContent = `Porta quest${{ parete: "a parete", tetto: "o tetto", pavimento: "o pavimento" }[tipo()]} nel calcolo dell'edificio`;
    if (par && !v.motivo && st.clima) {
      const mesi = G.condizioni(st.clima, v.interni), o = { soglia: v.sogliaMuffa, sogliaCondensa: v.sogliaCondensa, interni: v.interni };
      st.ris = { par, valori: v, anno: G.anno(par, mesi), ponte: v.ponte === null ? null : G.superficiale(mesi, { ...o, f: v.ponte }),
        sup: G.superficiale(mesi, { ...o, f: G.fRsi(par, v.rsiSup), R: par.Rtot - par.rsi, rsi: v.rsiSup, lambda: v.lambdaIso }) };
    }
    risultati(v);
    lato();
  }
  let attesa = 0;
  const programma = () => { clearTimeout(attesa); attesa = setTimeout(() => { calcola(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }, 200); };

  // ------------------------------------------------------------------------------------------------ diagramma della parete
  const etichettaPiano = (p) => { const S = st.strati; return p.interfaccia && p.strato + 1 < S.length ? `tra ${nome(S[p.strato])} e ${nome(S[p.strato + 1])}` : `dentro ${nome(S[p.strato])}`; };
  function profili(par, m, asse) {
    const pos = (n) => (asse === "sd" ? n.s : n.x * 100), N = par.nodi, out = [];
    for (let i = 1; i < N.length; i++) for (let k = i === 1 ? 0 : 1; k <= 6; k++) {
      const f = k / 6, mix = (a, b) => a + (b - a) * f, T = mix(m.T[i - 1], m.T[i]);
      out.push({ pos: mix(pos(N[i - 1]), pos(N[i])), x: mix(N[i - 1].x, N[i].x), T, ps: P.psat(T), p: mix(m.p[i - 1], m.p[i]), strato: N[i].strato });
    }
    return out;
  }
  function disegnaParete(dest, misure, o) {
    const { par, m, asse, stampa } = o, mis = misure || {}, W = Math.max(290, mis.larghezza || 620), H = mis.riquadro ? mis.altezza : W < 420 ? 300 : 380;
    const sx = 50, dx = 10, su = 40, gi = 44, C = (n) => colore(n, stampa), T12 = { "font-size": 12, "font-family": "Helvetica, Arial, sans-serif" };
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Pressione di vapore e saturazione nella parete, ${MESI_INTERI[m.mese - 1]}`, ...(stampa ? { width: W, height: H, xmlns: Q.NS } : {}) }, dest);
    const L = profili(par, m, asse), fine = L[L.length - 1].pos, X = (v) => sx + (W - sx - dx) * v / fine;
    const max = Math.max(m.pi, m.pe, ...L.map((q) => q.ps)), pa = Q.passo(max), alto = Math.ceil(max / pa) * pa, Y = (v) => su + (H - su - gi) * (1 - v / alto);
    const TINTE = ["#D8DEEA", "#F2DDD5", "#DCE7F3", "#F1E6CC", "#E6D8E3", "#E4E4E4"];
    let da = 0;
    par.strati.forEach((q, j) => {
      const a = da + (asse === "sd" ? q.sd : q.d * 100), r = el("rect", { x: X(da), y: su, width: Math.max(0.5, X(a) - X(da)), height: H - su - gi, ...(stampa ? { fill: TINTE[j % 6] } : {}) }, svg);
      if (!stampa) { r.style.fill = fondo(j); r.style.opacity = ".45"; }
      el("line", { x1: X(a), x2: X(a), y1: su, y2: H - gi, stroke: C("--bordo"), "stroke-width": 1 }, svg);
      if (X(a) - X(da) > 14) el("text", { x: (X(da) + X(a)) / 2, y: su - 6, "text-anchor": "middle", fill: C("--inchiostro"), ...T12 }, svg, String(j + 1));
      da = a;
    });
    for (let v = 0; v <= alto + 1; v += pa) {
      el("line", { x1: sx, x2: W - dx, y1: Y(v), y2: Y(v), stroke: C("--linea"), "stroke-width": 1, opacity: 0.7 }, svg);
      el("text", { x: sx - 6, y: Y(v) + 4, "text-anchor": "end", fill: C("--tenue"), ...T12 }, svg, fmt(v));
    }
    el("text", { x: 2, y: 12, fill: C("--tenue"), ...T12 }, svg, "Pa");
    el("text", { x: sx, y: su - 24, fill: C("--tenue"), ...T12 }, svg, `Interno ${fmt(m.ti, 1)} °C`);
    el("text", { x: W - dx, y: su - 24, "text-anchor": "end", fill: C("--tenue"), ...T12 }, svg, `Esterno ${fmt(m.te, 1)} °C`);
    const px = Q.passo(fine, W < 420 ? 4 : 7);
    for (let v = 0; v <= fine + 1e-9; v += px) el("text", { x: X(v), y: H - gi + 16, "text-anchor": "middle", fill: C("--tenue"), ...T12 }, svg, fmt(v, px < 0.1 ? 2 : px < 1 || px % 1 ? 1 : 0));
    el("text", { x: (sx + W - dx) / 2, y: H - 8, "text-anchor": "middle", fill: C("--tenue"), ...T12 }, svg, asse === "sd" ? "Sd dall'interno, m" : "profondità dall'interno, cm");
    const linea = (k, c, sp, tr) => el("path", { d: L.map((q, i) => `${i ? "L" : "M"}${X(q.pos).toFixed(1)} ${Y(q[k]).toFixed(1)}`).join(""), fill: "none", stroke: C(c), "stroke-width": sp, "stroke-linejoin": "round", ...(tr ? { "stroke-dasharray": tr } : {}) }, svg);
    linea("ps", "--serie-1", 2.5); linea("p", "--serie-2", 2.5, "7 4");
    par.nodi.forEach((n, i) => { if (i && i < par.nodi.length - 1 && (m.g[i] > 0 || m.acqua[i] > 0)) el("circle", { cx: X(asse === "sd" ? n.s : n.x * 100), cy: Y(m.p[i]), r: 6, fill: C("--errore"), stroke: C("--foglio"), "stroke-width": 2 }, svg); });
    if (!stampa) {
      GR.osserva(svg, L.map((q) => ({ x: X(q.pos), titolo: `${fmt(q.x * 100, 1)} cm: ${nome(st.strati[q.strato])}`, segni: [[X(q.pos), Y(q.ps), C("--serie-1")], [X(q.pos), Y(q.p), C("--serie-2")]],
        righe: [[C("--serie-1"), `saturazione: ${fmt(q.ps)} Pa`], [C("--serie-2"), `vapore: ${fmt(q.p)} Pa (UR ${fmt(Math.min(100, q.p / q.ps * 100))} %)`], [null, `temperatura: ${fmt(q.T, 1)} °C`]] })), { area: [sx, su, W - dx, H - gi], guida: true });
      Q.legenda(dest, [[C("--serie-1"), "pressione di saturazione", "linea"], [C("--serie-2"), "pressione di vapore", "tratto"], ...(m.g.some((g) => g > 0) || m.acqua.some((a) => a > 0) ? [[C("--errore"), "piano con acqua"]] : [])]);
    }
    return svg;
  }
  const gBox = h("div", "grafico"), comandi = h("div", "gla-comandi"), testoMese = h("p", "aiuto"), selMese = h("select"), selAsse = h("select");
  gBox.id = "grafico-glaser"; selMese.id = "gla-mese"; selAsse.id = "gla-asse"; testoMese.setAttribute("aria-live", "polite");
  MESI_INTERI.forEach((m, i) => { const o = h("option", null, m); o.value = String(i + 1); selMese.appendChild(o); });
  [["cm", "spessore vero, cm"], ["sd", "Sd, m (pressioni come rette)"]].forEach(([k, t]) => { const o = h("option", null, t); o.value = k; selAsse.appendChild(o); });
  for (const [s, t] of [[selMese, "Mese"], [selAsse, "Asse orizzontale"]]) { const l = h("label"); l.append(h("span", null, `${t} `), s); comandi.appendChild(l); }
  $("diagramma-aria").append(comandi, gBox, testoMese);
  selMese.addEventListener("change", () => { st.mese = Number(selMese.value); lato(); if (st.ris) segnaMese(); });
  selAsse.addEventListener("change", () => { st.asse = selAsse.value; lato(); });
  function lato() {
    const r = st.ris; comandi.hidden = !r;
    if (!r) { gBox.replaceChildren(); gBox.className = ""; testoMese.textContent = st.serie ? "— Completa i dati a destra per vedere il diagramma della parete." : "Scegli il comune: qui compare il diagramma della parete."; return; }
    const m = r.anno.mesi[st.mese - 1];
    selMese.value = String(st.mese); selAsse.value = st.asse;
    GR.registra(gBox, (dest, mis) => disegnaParete(dest, mis, { par: r.par, m, asse: st.asse }), { titolo: `Diagramma di Glaser – ${MESI_INTERI[m.mese - 1]}`, adatta: true });
    testoMese.textContent = `${MESI_INTERI[m.mese - 1][0].toUpperCase()}${MESI_INTERI[m.mese - 1].slice(1)}: `
      + (m.condensata > 0 ? `si formano ${fmt(m.condensata, m.condensata < 10 ? 1 : 0)} g/m² di condensa.` : m.evaporata > 0 ? `evaporano ${fmt(m.evaporata, m.evaporata < 10 ? 1 : 0)} g/m²; il diagramma è quello di inizio mese, con l'acqua ancora nella parete.` : "la linea del vapore resta sotto la saturazione: niente condensa.")
      + ` Strati: ${st.strati.map((q, j) => `${j + 1} ${nome(q)}`).join("; ")}.`;
  }
  const segnaMese = () => document.querySelectorAll("#gla-mesi tbody tr").forEach((tr, i) => tr.classList.toggle("gla-scelto", i === st.mese - 1));

  // ------------------------------------------------------------------------------------------------ risultati
  function sintesi() {
    const { anno: a, valori: v } = st.ris, oltre = a.massimo > v.soglia, dove = a.piani.map(etichettaPiano).filter((x, i, l) => l.indexOf(x) === i).join("; ");
    const g = (x) => `${fmt(x, x < 10 ? 1 : 0)} g/m²`;
    if (a.esito === "nessuna") return { cls: "nessuna", titolo: "Nessuna condensa", testo: "In nessun mese la pressione del vapore raggiunge la saturazione dentro la parete." };
    if (a.esito === "residua") return { cls: "residua", titolo: "Non si asciuga entro l'anno", testo: `Dopo dodici mesi restano ${g(a.residuo)} ${dove}: ogni anno l'acqua aumenta. La stratigrafia va cambiata, per esempio con un freno al vapore sul lato interno o spostando l'isolante all'esterno.` };
    return { cls: oltre ? "soglia" : "asciuga", titolo: "Si asciuga entro l'anno", testo: `La condensa si forma ${dove}, arriva al massimo a ${g(a.massimo)} in ${MESI_INTERI[a.meseMassimo - 1]} e poi evapora tutta.${oltre ? ` Supera però la soglia di ${fmt(v.soglia)} g/m²: anche se si asciuga, può bagnare troppo i materiali o colare.` : ""}` };
  }
  // ---------------------------------------------------------------- superficie interna
  const elenca = (l) => (l.length < 2 ? l.join("") : `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}`);
  const inMesi = (l) => (l.length === 12 ? "in tutti i mesi" : `in ${elenca(l.map((m) => MESI_INTERI[m - 1]))}`);
  const maiuscola = (t) => t[0].toUpperCase() + t.slice(1);
  const ESITI_SUP = { tranquillo: ["Superficie asciutta", "tranquillo"], muffa: ["Rischio di muffa", "rischio di muffa"], condensa: ["Condensa sulla superficie", "condensa"] };
  const suF = (x) => Math.ceil(x * 100 - 1e-9) / 100, giuF = (x) => Math.floor(x * 100 + 1e-9) / 100;      // arrotondati dalla parte prudente
  function fraseSup(r) {
    const c = r.mesi[r.critico - 1], s = artPc("il", fmt(r.soglia)), q = `${MESI_INTERI[r.critico - 1]} con ${artPc("il", fmt(Math.min(c.urSup, 999), c.urSup > r.soglia && c.urSup < r.soglia + 1 ? 1 : 0))} %`;
    if (r.esito === "tranquillo") return `In tutti i mesi l'umidità sulla superficie resta entro ${s} %. Il mese più delicato è ${q}.`;
    const parti = [];
    if (r.condensa.length) parti.push(`${maiuscola(inMesi(r.condensa))} l'aria che tocca la superficie arriva alla soglia della condensa.`);
    if (r.muffa.length) parti.push(`${maiuscola(inMesi(r.muffa))} l'umidità sulla superficie supera ${s} %: la muffa può crescere.`);
    return `${parti.join(" ")} Il mese critico è ${q}.`;
  }
  // rimedi: frasi complete, ciascuno basterebbe da solo
  function rimediSup(r, parete) {
    const { par, valori: v } = st.ris, q = r.rimedi, out = [], prod = v.interni.modo === "produzione", s = `${artPc("il", fmt(r.soglia))} %`;
    if (r.esito === "tranquillo") return out;
    if (parete && q.isolante) {
      const cm = Math.ceil(q.isolante.cm * 2 - 1e-9) / 2, R = par.Rtot - par.rsi + cm / 100 / v.lambdaIso;
      out.push(q.isolante.cm === null ? `Isolare: non basta. Almeno in un mese l'aria della stanza è già oltre ${s}, o fuori è più caldo che dentro: prima va tolto vapore.`
        : `Isolare: almeno ${fmt(cm, cm % 1 ? 1 : 0)} cm in più con λ ${fmt(v.lambdaIso, 3)} (fRsi da ${fmt(giuF(r.f), 2)} a ${fmt(giuF(R / (R + v.rsiSup)), 2)}, U da ${fmt(par.U, 2)} a ${fmt(1 / (1 / par.U + cm / 100 / v.lambdaIso), 2)} W/m²K).`);
    }
    if (prod) out.push(q.n.basta === null ? "Cambiare aria: non basta. Almeno in un mese l'aria esterna porta già troppo vapore." : `Cambiare aria: da ${fmt(v.n, 2)} ad almeno ${fmt(suF(q.n.basta), 2)} volumi/ora.`);
    else {
      const e = [[q.ur, v.ur, "nei mesi freddi"], [q.urEstate, v.urEstate, "da giugno a settembre"]].filter((x) => x[0] !== null).map(([a, da, quando]) => `da ${fmt(da, da % 1 ? 1 : 0)} a ${fmt(Math.floor(a + 1e-9))} % ${quando}`);
      out.push(`Togliere vapore: umidità in stanza ${elenca(e)}.`);
    }
    const t = [[q.ti, v.ti, "nei mesi freddi"], [q.tiEstate, v.tiEstate, "da giugno a settembre"]].filter((x) => x[0]);
    out.push(t.some((x) => x[0].basta === null) ? `Scaldare: non basta, servirebbero oltre ${G.SALTO_MAX} °C in più.`
      : `Scaldare: ${elenca(t.map(([a, da, quando]) => `da ${fmt(da, 1)} a ${fmt(Math.ceil(a.basta * 10 - 1e-9) / 10, 1)} °C ${quando}`))}, ${prod ? "con lo stesso vapore prodotto" : "senza aggiungere vapore"}.${t.some((x) => x[0].basta > 26 && x[2] === "nei mesi freddi") ? " È troppo per una stanza abitata: da sola questa strada non è pratica." : ""}`);
    return out;
  }
  const fServe = (m) => (m.fMuffa === null ? "—" : m.fMuffa >= 1 ? "oltre 1" : fmt(suF(m.fMuffa), 2));
  function tabellaSup(r, titolo) {
    return tabella(["Mese", "Fuori °C", "Superficie °C", "Superficie UR %", "Esito", "fRsi che serve", "UR massima in stanza %", "In stanza UR %", "In stanza Pa"],
      r.mesi.map((m) => ({ celle: [MESI[m.mese - 1], fmt(m.te, 1), fmt(m.tsup, 1), fmt(m.urSup, 1), ESITI_SUP[m.esito][1] + (m.mese === r.critico ? " – mese critico" : ""), fServe(m), fmt(Math.floor(m.urMax + 1e-9)), fmt(m.urInt), fmt(m.pi)],
        classe: m.mese === r.critico ? "gla-scelto" : "" })), titolo, { 4: "gla-testo" });
  }
  function graficoSup(stampa) {
    const { sup: r, ponte: b } = st.ris, tinta = { tranquillo: "--successo", muffa: "--attenzione", condensa: "--errore" };
    return { unita: "%", max: 100, stampa, descrizione: "Umidità relativa sulla superficie interna mese per mese, con le soglie di muffa e condensa",
      colonne: [{ nome: "umidità sulla superficie", colore: "--successo", coloreMese: (i) => tinta[r.mesi[i].esito], valori: r.mesi.map((m) => m.urSup) }],
      linee: b ? [{ nome: "angolo o ponte termico", colore: "--serie-1", valori: b.mesi.map((m) => m.urSup) }] : [],
      soglie: [{ v: r.soglia, nome: `soglia della muffa ${fmt(r.soglia)} %`, colore: "--segno", sempre: true }, { v: r.sogliaCondensa, nome: `soglia della condensa ${fmt(r.sogliaCondensa)} %`, colore: "--errore", sempre: true }],
      legenda: [["var(--successo)", "tranquillo"], ["var(--attenzione)", "rischio di muffa"], ["var(--errore)", "condensa"]] };
  }
  function riquadroSup(r, sopra) {
    const e = h("div", `gla-sup esito-${r.esito}`); e.append(h("small", null, sopra), h("b", null, ESITI_SUP[r.esito][0]), h("p", null, fraseSup(r))); return e;
  }
  const cifreSup = (r, nomeF, nota) => {
    const c = h("div", "cifre"), k = r.mesi[r.critico - 1];
    c.append(cifra(fmt(giuF(r.f), 2), "", nomeF, nota), cifra(r.fMin === null ? "—" : r.fMin >= 1 ? "oltre 1" : fmt(suF(r.fMin), 2), "", "fRsi minimo che serve", r.meseFMin ? (r.fMin >= 1 ? `in ${MESI_INTERI[r.meseFMin - 1]}: nessuna parete basta` : `in ${MESI_INTERI[r.meseFMin - 1]}, il mese più esigente`) : "fuori non è mai più freddo"),
      cifra(fmt(k.urSup), "%", "umidità più alta sulla superficie", `in ${MESI_INTERI[r.critico - 1]}, con ${fmt(k.tsup, 1)} °C`), cifra(fmt(Math.floor(Math.min(...r.mesi.map((m) => m.urMax)) + 1e-9)), "%", "umidità massima ammessa in stanza", "nel mese più stretto"));
    return c;
  };
  // Condensa e muffa con lo stesso comune, lo stesso fRsi e le stesse condizioni
  function versoCondensa(r) {
    const v = st.ris.valori, qui = new URLSearchParams(location.search), q = new URLSearchParams(), it = (x, d) => testoNum(x, d);
    for (const k of ["regione", "comune", "anni", "prova"]) if (qui.get(k)) q.set(k, qui.get(k));
    q.set("parete_da", "frsi"); q.set("frsi", it(r.f, 4)); q.set("ti", it(v.ti, 2)); q.set("ti_estate", it(v.tiEstate, 2)); q.set("soglia", it(r.soglia, 2));
    q.set("ur", it(v.interni.modo === "produzione" ? Math.min(95, Math.max(10, r.mesi[r.critico - 1].urInt)) : v.ur, 1));
    if (v.interni.modo !== "produzione") q.set("ur_estate", it(v.urEstate, 1)); else { q.set("umidita", "produzione"); q.set("volume", it(v.V, 1)); q.set("ricambio", it(v.n, 3)); }
    return `aria-condensa.html?${q}`;
  }
  function superficie(box) {
    const { sup: r, ponte: b, valori: v, par } = st.ris, g = h("div", "grafico");
    g.id = "grafico-superficie";
    box.append(h("h3", null, "Superficie interna, mese per mese"), cifreSup(r, `fRsi del${{ parete: "la parete", tetto: " tetto", pavimento: " pavimento" }[tipo()]}`, `con resistenza superficiale ${fmt(v.rsiSup, 2)} m²K/W`));
    if (v.rsiSup < par.rsi) box.appendChild(h("p", "messaggio attenzione", `La resistenza superficiale della verifica (${fmt(v.rsiSup, 2)}) è più bassa di quella del flusso (${fmt(par.rsi, 2)}): il controllo della muffa è meno prudente del solito.`));
    box.appendChild(g);
    requestAnimationFrame(() => GR.registra(g, (dest, m) => Q.graficoMesi(dest, m, graficoSup()), { titolo: "Umidità sulla superficie interna", adatta: true }));
    const t = tabellaSup(r, "Superficie interna, mese per mese"); t.id = "gla-superficie";
    box.append(t, h("p", "aiuto", "«fRsi che serve» è il fattore minimo per restare sotto la soglia della muffa; il trattino vuol dire che fuori non è più freddo che dentro. La riga evidenziata è il mese critico."));
    const rimedi = (x, parete, titolo) => { const l = rimediSup(x, parete); if (!l.length) return; const ul = h("ul", "cond-consigli"); l.forEach((y) => ul.appendChild(h("li", null, y)));
      box.append(h("h3", null, titolo), h("p", "aiuto", `Ciascuna di queste strade basterebbe da sola in tutti i mesi.${parete ? " Se aggiungi isolante, mettilo tra gli strati e guarda di nuovo la condensa dentro la parete: dal lato interno può peggiorarla." : " Per l'isolamento serve il calcolo del nodo: lo spessore non si ricava dal solo fRsi."}`), ul); };
    rimedi(r, true, "Che cosa basta per superare la verifica");
    if (b) {
      const tb = tabellaSup(b, "Angolo o ponte termico, mese per mese"); tb.id = "gla-ponte";
      box.append(h("h3", null, "Angolo o ponte termico, mese per mese"), cifreSup(b, "fRsi del punto", "scritto al passo 4"), tb);
      rimedi(b, false, "Che cosa basta per l'angolo o ponte termico");
    }
    const p = h("p", "aiuto"), a = h("a", null, "Condensa e muffa"); a.id = "gla-condensa"; a.href = versoCondensa(b || r);
    a.addEventListener("click", () => { a.href = versoCondensa(b || r); });
    p.append("Per le ore all'anno a rischio, il ricambio d'aria e il deumidificatore apri ", a, `: parte dallo stesso comune e dal fattore fRsi ${b ? "del ponte termico" : "di questa verifica"}.`); box.appendChild(p);
  }
  function avvisi() {
    const { par, anno: a, valori: v } = st.ris, out = [];
    if (a.massimo > v.soglia) out.push(`Acqua massima ${fmt(a.massimo)} g/m², oltre la soglia scelta di ${fmt(v.soglia)} g/m².`);
    const sup = a.mesi.filter((m) => m.superficie).map((m) => MESI_INTERI[m.mese - 1]);
    if (sup.length) out.push(`In ${elenca(sup)} l'aria condensa già sulla superficie interna: quell'acqua non è contata nel bilancio dentro la parete.`);
    const caldi = a.mesi.filter((m) => m.pe > m.pi && m.condensata > 0).map((m) => MESI_INTERI[m.mese - 1]);
    if (caldi.length) out.push(`In ${caldi.join(", ")} il vapore va da fuori verso dentro e condensa: succede con stanze raffrescate e strati chiusi sul lato interno.`);
    for (const p of a.piani) for (const q of G.percentoMassa(par, p)) if (q.percento !== null && q.percento > 5) out.push(`${nome(st.strati[q.strato])}: tutta l'acqua del piano varrebbe ${artPc('il', fmt(q.percento, q.percento < 10 ? 1 : 0))} % della sua massa. Per il legno e gli isolanti fibrosi è molto.`);
    return out;
  }
  function risultati(v) {
    const box = $("aria-risultati"), r = st.ris;
    $("passo-risultati").hidden = !st.serie;
    box.textContent = "";
    $("gla-report").hidden = !r;
    if (!st.serie) return;
    if (!r) { box.appendChild(h("p", "messaggio attenzione", `— ${v.motivoStrati || v.motivo || "La serie scelta non copre tutti i dodici mesi: scegli più anni."}`)); return; }
    const a = r.anno, s = sintesi(), conCond = a.mesi.filter((m) => m.condensata > 0);
    if (!st.mese) st.mese = conCond.length ? conCond.reduce((x, m) => (m.condensata > x.condensata ? m : x)).mese : a.mesi.reduce((x, m) => (m.te < x.te ? m : x)).mese;
    if (st.serie.sintetica) box.appendChild(h("p", "messaggio attenzione", "Dati sintetici di prova: i numeri servono solo a vedere come funziona la pagina."));
    const e = h("div", `gla-esito esito-${s.cls}`), due = h("div", "gla-esiti"); e.append(h("small", null, "Dentro"), h("b", null, s.titolo), h("p", null, s.testo));
    due.append(e, riquadroSup(r.sup, "Sulla superficie interna")); if (r.ponte) due.appendChild(riquadroSup(r.ponte, "Sull'angolo o ponte termico"));
    box.append(due, h("h3", null, "Acqua dentro la parete"));
    const c = h("div", "cifre");
    c.append(cifra(fmt(a.massimo, a.massimo && a.massimo < 10 ? 1 : 0), "g/m²", "acqua massima nella parete", a.meseMassimo ? `alla fine di ${MESI_INTERI[a.meseMassimo - 1]}` : "mai"),
      cifra(fmt(a.condensata), "g/m²", "condensata in un anno"), cifra(fmt(a.evaporata), "g/m²", "evaporata in un anno", a.residuo > 1e-3 ? `ne restano ${fmt(a.residuo)}` : "il bilancio torna a zero"),
      cifra(conCond.length ? conCond.map((m) => MESI[m.mese - 1]).join(", ") : "nessuno", "", "mesi con condensa"));
    box.appendChild(c);
    avvisi().forEach((t) => box.appendChild(h("p", "messaggio attenzione", t)));
    if (a.condensata > 0) {
      const g = h("div", "grafico"); g.id = "grafico-acqua";
      box.append(h("h3", null, "Acqua nella parete alla fine di ogni mese"), g);
      requestAnimationFrame(() => GR.registra(g, (dest, m) => Q.graficoMesi(dest, m, graficoAcqua()), { titolo: "Acqua nella parete", adatta: true }));
    }
    const t = tabella(["Mese", "Fuori °C", "Fuori Pa", "Dentro °C", "Dentro Pa", "Condensa g/m²", "Evapora g/m²", "Nella parete g/m²"],
      a.mesi.map((m) => [MESI[m.mese - 1], fmt(m.te, 1), fmt(m.pe), fmt(m.ti, 1), fmt(m.pi), fmt(m.condensata, 1), fmt(m.evaporata, 1), fmt(m.totale, 1)]), "Mese per mese");
    t.id = "gla-mesi";
    box.append(h("h3", null, "Mese per mese"), t, h("p", "aiuto", "«Pa» è la pressione del vapore d'acqua. Il mese evidenziato è quello del diagramma: si cambia sopra il diagramma."));
    if (a.piani.length) box.append(h("h3", null, "Dove si forma"), tabella(["Piano", "Profondità cm", "Acqua massima g/m²"], a.piani.map((p) => [etichettaPiano(p), fmt(p.x * 100, 1), fmt(p.massimo, 1)]), "Piani di condensa"));
    superficie(box);
    segnaMese();
  }
  const graficoAcqua = (stampa) => ({ unita: "g/m²", dec: 1, stampa, descrizione: "Acqua nella parete alla fine di ogni mese", colonne: [{ nome: "acqua nella parete", colore: "--serie-3", valori: st.ris.anno.mesi.map((m) => m.totale) }],
    soglie: [{ v: st.ris.valori.soglia, nome: `soglia ${fmt(st.ris.valori.soglia)} g/m²`, colore: "--segno" }] });

  // ------------------------------------------------------------------------------------------------ file
  function documento(formato) {
    const { par, anno: a, valori: v } = st.ris, s = st.serie, e = sintesi(), av = avvisi(), m = a.mesi[st.mese - 1];
    const svg = (disegna) => { const d = h("div"); disegna(d); const b = new TextEncoder().encode(new XMLSerializer().serializeToString(d.querySelector("svg"))); let t = ""; b.forEach((x) => { t += String.fromCharCode(x); }); return btoa(t); };
    const imm = (disegna, didascalia) => (formato === "pdf" ? [{ tipo: "immagine", formato: "svg", dati: svg(disegna), didascalia, larghezza_cm: 16 }] : []);
    const pr = v.interni.modo === "produzione";
    const { sup, ponte } = st.ris, nomeP = $("gla-nome").value.trim();
    const sezSup = (r, titolo, parete) => { const k = r.mesi[r.critico - 1], ri = rimediSup(r, parete); return { titolo, blocchi: [{ tipo: "paragrafo", testo: `${ESITI_SUP[r.esito][0]}. ${fraseSup(r)}` },
      { tipo: "chiave_valore", voci: [["fRsi " + (parete ? `del${{ parete: "la parete", tetto: " tetto", pavimento: " pavimento" }[tipo()]}` : "scritto dall'utente"), r.f, "", 3], ["fRsi minimo che serve", r.fMin, "", 3], ["Umidità più alta sulla superficie", k.urSup, "%", 1], ["Soglia della muffa", r.soglia, "%", 0], ["Soglia della condensa", r.sogliaCondensa, "%", 0],
        ...(parete ? [["Resistenza superficiale interna di questa verifica", v.rsiSup, "m²K/W", 2]] : []), ...(parete && r.rimedi.isolante && r.rimedi.isolante.cm !== null ? [[`Isolante che manca (λ ${fmt(v.lambdaIso, 3)})`, r.rimedi.isolante.cm, "cm", 1]] : [])].map(([chiave, valore, unita, decimali]) => ({ chiave, valore, unita, decimali })) },
      ...(parete ? imm((d) => Q.graficoMesi(d, { larghezza: 640 }, graficoSup(true)), `Umidità sulla superficie interna, %. Verde: tranquillo; giallo: rischio di muffa; rosso: condensa.${ponte ? " Linea blu: angolo o ponte termico." : ""} Linee tratteggiate: soglie di muffa e condensa.`) : []),
      { tipo: "tabella", intestazioni: ["Mese", "T esterna °C", "T interna °C", "UR interna %", "Vapore interno Pa", "T superficie °C", "UR superficie %", "fRsi che serve", "fRsi che c'è", "UR interna massima %", "Esito"], decimali: [null, 1, 1, 0, 0, 1, 1, 2, 2, 0, null],
        righe: r.mesi.map((m) => [MESI_INTERI[m.mese - 1], m.te, m.ti, m.urInt, m.pi, m.tsup, m.urSup, m.fMuffa === null ? null : suF(m.fMuffa), giuF(r.f), Math.floor(m.urMax + 1e-9), ESITI_SUP[m.esito][1] + (m.mese === r.critico ? " (critico)" : "")]), nota: "fRsi che serve vuoto: fuori non è più freddo che dentro. Oltre 1: nessuna parete basta." },
      ...(ri.length ? [{ tipo: "paragrafo", testo: "Che cosa basterebbe, una strada sola per volta:" }, { tipo: "elenco", voci: ri }] : [])] }; };
    return { titolo: "Verifica di Glaser", sottotitolo: `${nomeP ? `${nomeP} – ` : ""}${s.comune || ""}: condensa dentro ${COSA[tipo()]} e muffa sulla superficie interna, mese per mese`, nome_file: `glaser_${Q.nomeFile(s.comune)}`, sezioni: [
      { blocchi: [...(s.sintetica ? [{ tipo: "avvertenza", testo: "DATI SINTETICI DI PROVA, non reali." }] : []), { tipo: "avvertenza", livello: "info", testo: "Controllo di massima in regime stazionario: non è una verifica di legge e non sostituisce la relazione di un tecnico." }] },
      { titolo: "Esito", blocchi: [{ tipo: "paragrafo", testo: `Dentro ${COSA[tipo()]}: ${e.titolo[0].toLowerCase()}${e.titolo.slice(1)}. ${e.testo}` }, { tipo: "paragrafo", testo: `Sulla superficie interna: ${ESITI_SUP[sup.esito][0].toLowerCase()}. ${fraseSup(sup)}` },
        ...(ponte ? [{ tipo: "paragrafo", testo: `Sull'angolo o ponte termico: ${ESITI_SUP[ponte.esito][0].toLowerCase()}. ${fraseSup(ponte)}` }] : []), { tipo: "chiave_valore", voci: [["Acqua massima nella parete", a.massimo, "g/m²", 1], ["Condensata in un anno", a.condensata, "g/m²", 1], ["Evaporata in un anno", a.evaporata, "g/m²", 1],
        ["Rimasta dopo dodici mesi", a.residuo, "g/m²", 1], ["Soglia scelta", v.soglia, "g/m²", 0], ["Trasmittanza U", par.U, "W/m²K", 3]].map(([chiave, valore, unita, decimali]) => ({ chiave, valore, unita, decimali })) },
      ...(av.length ? [{ tipo: "elenco", voci: av }] : [])] },
      { titolo: "Strati dall'interno all'esterno", blocchi: [{ tipo: "tabella", intestazioni: ["N.", "Materiale", "Spessore cm", "λ W/(m·K)", "Sd m", "R m²K/W", "Densità kg/m³"], decimali: [0, null, 2, 3, 3, 3, 0],
        righe: st.strati.map((q, j) => [j + 1, nome(q), q.cm, q.lambda, par.strati[j].sd, par.strati[j].R, q.rho]), nota: `Resistenze superficiali: interna ${fmt(v.rsi, 2)}, esterna ${fmt(v.rse, 2)} m²K/W. Valori dei materiali tipici o scritti dall'utente.` }] },
      { titolo: `Diagramma di ${MESI_INTERI[m.mese - 1]}`, blocchi: formato === "pdf" ? [...imm((d) => disegnaParete(d, { larghezza: 640 }, { par, m, asse: st.asse, stampa: true }), "Linea continua blu: pressione di saturazione. Linea tratteggiata arancione: pressione di vapore. Cerchio rosso: piano con acqua."),
        ...(a.condensata > 0 ? imm((d) => Q.graficoMesi(d, { larghezza: 640 }, graficoAcqua(true)), "Acqua nella parete alla fine di ogni mese, g/m². Linea tratteggiata: soglia, se rientra nel grafico.") : [])]
        : [{ tipo: "tabella", intestazioni: ["Profondità cm", "Sd m", "T °C", "Saturazione Pa", "Vapore Pa", "Acqua a fine mese g/m²"], decimali: [2, 3, 2, 0, 0, 1], righe: par.nodi.map((n, i) => [n.x * 100, n.s, m.T[i], m.psat[i], m.p[i], m.acqua[i]]) }] },
      { titolo: "Mese per mese", blocchi: [{ tipo: "tabella", intestazioni: ["Mese", "T esterna °C", "Vapore esterno Pa", "T interna °C", "Vapore interno Pa", "Condensa g/m²", "Evapora g/m²", "Nella parete g/m²"], decimali: [null, 1, 0, 1, 0, 1, 1, 1],
        righe: a.mesi.map((q) => [MESI_INTERI[q.mese - 1], q.te, q.pe, q.ti, q.pi, q.condensata, q.evaporata, q.totale]) },
      ...(a.piani.length ? [{ tipo: "tabella", titolo: "Piani di condensa", intestazioni: ["Piano", "Profondità cm", "Acqua massima g/m²"], decimali: [null, 1, 1], righe: a.piani.map((p) => [etichettaPiano(p), p.x * 100, p.massimo]) }] : [])] },
      sezSup(sup, "Superficie interna, mese per mese", true),
      ...(ponte ? [sezSup(ponte, "Angolo o ponte termico, mese per mese", false)] : []),
      { titolo: "Dati e metodo", blocchi: [{ tipo: "elenco", voci: [`Clima: medie mensili di temperatura e pressione di vapore della serie oraria di ${s.comune || "comune"}, dal ${String(s.dal).slice(0, 10)} al ${String(s.al).slice(0, 10)}. ${s.fonte}.`,
        pr ? `Interno: ${fmt(v.ti, 1)} °C (giugno–settembre ${fmt(v.tiEstate, 1)} °C), umidità da ${fmt(v.G, 1)} kg di vapore al giorno in ${fmt(v.V)} m³ con ${fmt(v.n, 2)} ricambi l'ora.` : `Interno: ${fmt(v.ti, 1)} °C e ${fmt(v.ur)} %; giugno–settembre ${fmt(v.tiEstate, 1)} °C e ${fmt(v.urEstate)} %.`,
        "Diagramma di Glaser con la tangente alla saturazione, uno o più piani di condensa; permeabilità dell'aria 2·10⁻¹⁰ kg/(m·s·Pa).", "Non sono considerati acqua liquida nei materiali, pioggia, sole, accumulo di umidità nei materiali e aria che passa da fessure.",
        `Superficie interna: temperatura dall'equilibrio termico con il fattore fRsi, umidità dalla curva di saturazione, stesse condizioni mensili. La resistenza superficiale ${fmt(v.rsiSup, 2)} m²K/W ${v.rsiSup === G.RSI_SUP ? "è una scelta di EuGEnio, modificabile" : "è scritta dall'utente"}. È una stima.`,
        "Metodo trattato dalla norma UNI EN ISO 13788, citata solo per titolo."] }] }],
      fonti: [{ testo: `Serie meteo: ${s.fonte}${s.licenza && s.licenza !== "—" ? ` (${s.licenza})` : ""}`.slice(0, 1000), url: "https://open-meteo.com/" }] };
  }
  function messaggio(t, errore) { const m = $("gla-messaggio"); m.textContent = t || ""; m.classList.toggle("errore", !!errore); }
  function scaricaCsv() {
    const d = documento("csv");
    Q.csv(`eugenio-glaser-${Q.nomeFile(st.serie.comune)}.csv`, d.sezioni.flatMap((s) => s.blocchi.map((b, i) => ({ titolo: i ? b.titolo || "" : s.titolo || d.titolo,
      righe: b.tipo === "tabella" ? [b.intestazioni, ...b.righe, ...(b.nota ? [[b.nota]] : [])] : b.tipo === "chiave_valore" ? b.voci.map((x) => [x.chiave, x.valore, x.unita]) : b.tipo === "elenco" ? b.voci.map((x) => [x]) : [[b.testo]] }))).concat([{ titolo: "Fonti", righe: d.fonti.map((f) => [f.testo, f.url]) }]));
    messaggio("Download avviato.");
  }
  // il documento è quello generico del servizio dei report (POST /api/report, fase4-server/servizio/report.py)
  async function scaricaReport(formato, b) {
    b.disabled = true; messaggio("Preparo il file…");
    try {
      let r;
      try { r = await fetch(`/api/report?formato=${formato}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(documento(formato)) }); }
      catch { throw new Error("Server non raggiungibile: riprova più tardi. Il CSV si prepara anche senza server."); }
      if (!r.ok) { let t = ""; try { t = (await r.json()).detail; } catch { /* niente */ } throw new Error(r.status === 429 ? "Hai raggiunto il limite di report per ora: riprova tra qualche minuto." : `File non preparato (errore ${r.status}${typeof t === "string" && t ? `: ${t}` : ""}).`); }
      const n = window.EUGENIO_REPORT.nomeDaIntestazione(r.headers.get("Content-Disposition")) || `glaser.${formato}`;
      Q.salva(await r.blob(), n); messaggio(`Download avviato: ${n}.`);
    } catch (e) { messaggio(e.message, true); } finally { b.disabled = false; }
  }
  { const box = h("div", "scarica"); box.appendChild(h("span", "report-titolo", "Scarica:"));
    for (const [f, t] of [["csv", "CSV"], ["pdf", "PDF"], ["xlsx", "Excel (.xlsx)"], ["ods", "ODS"]]) { const b = h("button", "bottone secondario", t); b.type = "button"; b.dataset.formato = f; b.addEventListener("click", () => (f === "csv" ? scaricaCsv() : scaricaReport(f, b))); box.appendChild(b); }
    $("gla-report").appendChild(box); }

  // ------------------------------------------------------------------------------------------------ collegamento e avvio
  // ?strati=materiale_cm_λ_μ_Sd_densità*…  (vuoto = non scritto); mese e asse del diagramma
  const scrivi = () => st.strati.map((q) => [q.m, q.cm, q.lambda, q.mu, q.sd, q.rho].map((x) => (x === null || Number.isNaN(x) ? "" : x)).join("_")).join("*");
  function rileggi(t) {
    const out = String(t || "").split("*").slice(0, MAX_STRATI).map((x) => {
      const c = x.split("_"), [m, cm, lambda, mu, sd, rho] = c.map((y) => (y === "" ? null : Number(y)));
      return c.length === 6 && Number.isInteger(m) && m >= -1 && m < G.MATERIALI.length && cm > 0 && lambda > 0 && (mu > 0 || sd > 0) ? { m, cm, lambda, mu, sd, rho } : null;
    });
    return out.length && out.every(Boolean) ? out : null;
  }
  const q0 = new URLSearchParams(location.search);
  st.strati = rileggi(q0.get("strati")) || daEsempio("muratura");
  if (/^([1-9]|1[0-2])$/.test(q0.get("mese") || "")) st.mese = Number(q0.get("mese"));
  if (q0.get("asse") === "sd") st.asse = "sd";
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["strati", "mese", "asse"], principali: ["strati"], leggi: () => ({ strati: scrivi(), mese: st.mese, asse: st.asse === "sd" ? "sd" : null }) });
  $("gla-tipo").addEventListener("change", () => { rsiDelTipo(); programma(); });
  // la parete va nella pagina Fabbisogno: trasmittanza nell'indirizzo, strati nella memoria del browser
  $("gla-porta").addEventListener("click", () => {
    calcola();
    if (!st.par) return;
    const U = +st.par.U.toFixed(3), k = tipo(), dati = { nome: $("gla-nome").value.trim() || G.TIPI[k].nome, tipo: k, U, quando: new Date().toISOString(),
      strati: st.strati.map((q, j) => ({ nome: nome(q), cm: q.cm, lambda: q.lambda, mu: q.mu, sd: +st.par.strati[j].sd.toFixed(4), rho: q.rho, R: +st.par.strati[j].R.toFixed(4) })) };
    try { localStorage.setItem("eugenio-glaser-parete", JSON.stringify(dati)); } catch { /* memoria del browser chiusa: passa solo la trasmittanza */ }
    location.href = `edificio-fabbisogno.html?u_${k}=${U}`;
  });
  document.querySelectorAll("#passo-interno, #passo-superficie, #gla-rsi, #gla-rse").forEach((e) => { e.addEventListener("input", programma); e.addEventListener("change", programma); });

  disegnaStrati();
  const S = window.EUGENIO_SCELTA_ARIA.crea({ mappa: "#mappa", passo: "#scelta-aria" });
  S.su((d) => {
    const s = st.serie = d.serie;
    st.clima = s ? K.climaMensile(s.t, s.ur, GO.campiOrari(s).mese) : null;
    if (st.clima && st.clima.some((c) => !c.ore)) st.clima = null;
    const e = st.clima ? st.clima.filter((c) => K.MESI_ESTATE.includes(c.mese)) : [];
    st.estateFresca = e.length > 0 && e.reduce((a, c) => a + c.t, 0) / e.length < 18;
    calcola();
  });
  calcola();
  window.EUGENIO_ARIA_PAGINA = { scelta: S, risultati: () => st.ris, strati: () => st.strati, documento, calcola };
})();
