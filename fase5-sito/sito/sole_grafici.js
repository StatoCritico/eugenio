"use strict";
// Pagine «Ombre e percorso del sole» e «Sole e irradiazione su tetti e facciate» (26/12/2026) e scelta del meteo comune alle
// pagine 3D del fotovoltaico. Modulo di edificio3d.js (window.EUGENIO_PAGINE_FV): i calcoli sono in sole_calcoli.js, la mappa, i
// tetti e l'orologio in edificio3d.js. Ogni parte si accende solo se la pagina ha i suoi elementi.
//
//  Meteo          #meteo: anno tipo degli ultimi 10 anni (/api/anno-tipo/{istat}/ore) o anno reale (/api/edifici/clima-orario);
//                 se l'anno tipo non risponde si usa l'ultimo anno reale, e la pagina lo dice
//  Ombre          punto scelto (centro di una falda, clic sul 3D), diagramma azimut-altezza con il profilo degli ostacoli e
//                 del terreno, ore di sole, orizzonte correggibile ed esportabile, due estremi per l'elettronica, tabella degli
//                 ostacoli «per la relazione»
//  Irradiazione   tetti e facciate a pezzi, scala fissa dei colori, tabelle, grafico mensile, superficie utile e kWp
(function () {
  const PAGINE = (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []);
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const NOMI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const GRAD = Math.PI / 180;
  let A = null, E, S, $, h, fmt, st;                 // api di edificio3d.js e scorciatoie
  const due = (n) => String(n).padStart(2, "0");
  const settore = (az) => E.SETTORI[Math.floor(((az + 22.5) % 360) / 45)];
  const meno = (v, d = 1) => (Math.abs(v) < 0.5 * 10 ** -d ? `${fmt(0, d)} %` : `${v < 0 ? "+" : "−"}${fmt(Math.abs(v), d)} %`);     // perdita: 3,2 → «−3,2 %»

  // ------------------------------------------------------------------ meteo
  const tenuti = new Map();
  async function chiedi(url) {
    try {
      const r = await fetch(url);
      if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) return null;
      const d = await r.json();
      return Array.isArray(d.ghi) && d.ghi.length >= 8760 - 24 && d.ghi.some((x) => x > 0) ? d : null;
    } catch { return null; }
  }
  const iso = (t) => (/(Z|[+-]\d{2}:?\d{2})$/.test(t) ? t : `${t}Z`);
  // tutte le serie con la stessa convenzione delle altre pagine: ogni valore è la media dell'ora che FINISCE all'istante scritto
  function normalizza(d, tipo) {
    const t0 = Date.parse(iso(d.inizio)) + (d.riferimento === "inizio" ? 3600000 : 0);
    const mancanti = d.ghi.reduce((s, x) => s + (x === null || x === undefined ? 1 : 0), 0);
    return { ...E.completaClima({ ...d, inizio: new Date(t0).toISOString() }), inizio: new Date(t0).toISOString(), riferimento: "fine", tipo, sintetico: false, ore_mancanti: Math.max(mancanti, d.ore_mancanti || 0),
      nome: tipo === "tipo" ? `anno tipo${d.periodo ? ` ${String(d.periodo).replace("-", "–")}` : " degli ultimi 10 anni"}` : `anno reale ${d.anno}` };
  }
  async function meteo() {
    const istat = st.comune && st.comune.istat, scelta = $("meteo") ? $("meteo").value : "tipo", k = `${istat}|${scelta}`;
    if (istat && tenuti.has(k)) return tenuti.get(k);
    let cl = null;
    if (istat && /^\d{6}$/.test(istat)) {
      if (scelta === "tipo") { const d = await chiedi(`/api/anno-tipo/${istat}/ore`); if (d) cl = normalizza(d, "tipo"); }
      if (!cl) {
        const d = await chiedi(`/api/edifici/clima-orario/${istat}${scelta === "tipo" ? "" : `?anno=${encodeURIComponent(scelta)}`}`);
        if (d) {
          cl = normalizza(d, "reale");
          if (scelta === "tipo") cl.avviso = `L'anno tipo di questo comune ora non risponde: uso l'anno reale ${d.anno}.`;
          else if (String(d.anno) !== scelta) cl.avviso = `Il ${scelta} non è completo in archivio: uso il ${d.anno}.`;
        }
      }
    }
    if (cl && cl.ore_mancanti > 0) cl.avviso = `${cl.avviso ? `${cl.avviso} ` : ""}Mancano ${fmt(cl.ore_mancanti)} ore di radiazione: valgono la media della stessa ora negli altri giorni del mese.`;
    if (!cl) {
      const [lon, lat] = st.proj.indietro([0, 0]);
      return { ...E.climaSintetico(new Date().getUTCFullYear() - 1, lat, lon), nome: "cielo sereno ridotto (sintetico)", comune: "",
        avviso: "Attenzione: il meteo del comune non risponde. Il calcolo usa un anno inventato di cielo sereno ridotto: è solo una prova." };
    }
    tenuti.set(k, cl);
    return cl;
  }
  const testoMeteo = (cl) => (cl.sintetico ? cl.avviso : `Meteo: ${cl.nome} di ${cl.comune}.${cl.avviso ? ` ${cl.avviso}` : ""}`);
  function preparaMeteo() {
    const s = $("meteo");
    if (!s || s.options.length > 1) return;
    for (let a = new Date().getUTCFullYear() - 1; a >= 2023; a--) { const o = h("option", null, `Anno reale ${a}`); o.value = String(a); s.appendChild(o); }
    s.addEventListener("change", () => { A.svuotaRisultati(); A.tabellaFv(); const m = $("messaggio-fv"); if (m && st.aree.length) A.messaggio("messaggio-fv", "Meteo cambiato: ripeti il calcolo."); });
  }

  // ------------------------------------------------------------------ grafici a barre mensili (stile comune del sito)
  // serie: [{ nome, colore, valori[12], contorno }]; `contorno`: solo il bordo (il valore senza ombre dietro quello con le ombre)
  function barreMesi(dest, mis, { serie, unita, dec = 0, nome, righe = null }) {
    const W = larghezza(mis), H = mis && mis.riquadro ? mis.altezza : 230, sv = A.svgEl;
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest);
    const sx = 56, su = 22, gi = 26, passo = (W - sx - 8) / 12, max = Math.max(1e-9, ...serie.flatMap((s) => s.valori)), g = 10 ** Math.floor(Math.log10(max / 3)), tac = [1, 2, 5, 10].map((k) => k * g).find((k) => max / k <= 5) || max;
    const cima = Math.ceil(max / tac - 1e-9) * tac, Y = (v) => su + (H - su - gi) * (1 - v / cima);
    const scritta = (x, y, t, a) => { const e = sv("text", { x, y, "text-anchor": a, "font-size": 12, fill: "var(--tenue)" }, svg); e.textContent = t; };
    for (let v = 0; v <= cima + tac / 9; v += tac) { sv("line", { x1: sx, x2: W - 8, y1: Y(v), y2: Y(v), stroke: v ? "var(--linea)" : "var(--bordo)" }, svg); scritta(sx - 6, Y(v) + 4, fmt(v, tac < 1 ? 1 : 0), "end"); }
    scritta(4, 12, unita, "start");
    const piene = serie.filter((s) => !s.contorno), L = passo * 0.6 / Math.max(1, piene.length);
    const punti = MESI.map((m, i) => {
      const x = sx + passo * (i + 0.5), el = [];
      serie.forEach((s) => {
        const k = piene.indexOf(s), v = s.valori[i], x0 = s.contorno ? x - passo * 0.38 : x - passo * 0.3 + k * L, w = s.contorno ? passo * 0.76 : piene.length > 1 ? L * 0.92 : L;
        el.push(sv("rect", { x: x0, y: Y(v), width: w, height: Math.max(0, Y(0) - Y(v)), fill: s.contorno ? "none" : s.colore, ...(s.contorno ? { stroke: s.colore, "stroke-width": 1.5, "stroke-dasharray": "4 3" } : {}) }, svg));
      });
      scritta(x, H - 8, m, "middle");
      return { x, titolo: NOMI[i], elementi: el, righe: [...serie.map((s) => [s.colore, `${s.nome}: ${fmt(s.valori[i], dec)} ${unita}`]), ...(righe ? righe(i) : [])] };
    });
    A.G.osserva(svg, punti, { area: [sx, su, W - 8, H - gi], guida: false });
    if (serie.length > 1) {
      const p = h("p", "legenda");
      serie.forEach((s) => { const sp = h("span"), i = h("i"); if (s.contorno) { i.className = "linea tratto"; i.style.color = s.colore; } else i.style.background = s.colore; sp.append(i, s.nome); p.appendChild(sp); });
      dest.appendChild(p);
    }
    return svg;
  }
  const larghezza = (mis) => (mis && mis.riquadro ? mis.larghezza : Math.max(300, Math.min(760, (mis && mis.larghezza) || 560)));   // scritte da 12 px anche sul telefono
  // un campo cambia mentre si preme un pulsante più sotto: si ridisegna dopo il rilascio, altrimenti la pagina si sposta e il
  // clic cade nel vuoto
  let premuto = false;
  document.addEventListener("pointerdown", () => { premuto = true; }, true);
  ["pointerup", "pointercancel"].forEach((t) => document.addEventListener(t, () => { premuto = false; }, true));
  const dopoIlClic = (f) => (premuto ? document.addEventListener("pointerup", () => setTimeout(f, 0), { once: true }) : f());
  // tabella con le classi del sito: colonne [[titolo, numerica, solo sugli schermi larghi]], righe di celle (testo, numero già scritto o elemento)
  function tabella(box, colonne, righe, { titolo = "", classe = "mensili compatta" } = {}) {
    box.replaceChildren();
    const sc = h("div", "tabella-scorre"), t = h("table", classe);
    if (titolo) sc.dataset.titolo = titolo;
    const r0 = t.createTHead().insertRow();
    const classi = ([, num, largo]) => [num && "num", largo && "solo-largo"].filter(Boolean).join(" ") || null;      // solo-largo: non sul telefono
    colonne.forEach((c) => r0.appendChild(h("th", classi(c), c[0])));
    const b = t.createTBody();
    righe.forEach((r) => {
      const tr = b.insertRow();
      if (r.classe) tr.className = r.classe;
      r.celle.forEach((x, k) => { const c = h(k ? "td" : "th", classi(colonne[k])); if (x instanceof Node) c.appendChild(x); else c.textContent = x === null || x === undefined ? "—" : x; tr.appendChild(c); });
    });
    sc.appendChild(t); box.appendChild(sc);
    return t;
  }
  function conNota(testo, nota) { const e = h("span", null, testo); if (nota) e.appendChild(h("small", null, nota)); return e; }
  function scaricaTesto(testo, nome, tipo = "text/csv;charset=utf-8") {
    const a = h("a"); a.href = URL.createObjectURL(new Blob([`\uFEFF${testo}`], { type: tipo })); a.download = nome;
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  const cifra = (v, d = 1) => (v === null || v === undefined || !Number.isFinite(v) ? "" : v.toFixed(d).replace(".", ","));

  // ------------------------------------------------------------------ tetti dell'edificio scelto
  // piani dei tetti [{ corpo, nome, id, ring, piano (sul piede), dz, inclinazione, orientamento, area, piana, pezzi }]
  function tetti(passo) {
    return st.corpi.flatMap((c) => S.volumi(c).filter((v) => !v.tecnico).flatMap((v) => S.pezziTetto(v, passo).filter((f) => f.area > 0.5).map((f) => ({ ...f, dz: A.rel(c), c,
      buchi: f.piana && !v.falde.length ? v.buchi : [], volume: v, nome: `${A.nomeCorpo(c.id)} · ${f.piana ? (v.pezzo ? `pezzo ${v.pezzo}, piano` : "tetto piano") : `falda ${f.id}`}` }))));
  }
  // cima dei volumi tecnici esclusa dalla superficie utile dei tetti piani
  const tecniciSu = (t) => S.volumi(t.c).filter((v) => v.tecnico && E.dentro(E.centroide(v.ring), t.ring)).map((v) => v.ring);
  const testoPiano = (t) => (t.piana ? "piano" : `${fmt(t.inclinazione)}° verso ${settore(t.orientamento)} (${fmt(Math.round(t.orientamento) % 360)}°)`);

  // ================================================================== OMBRE
  const P = { punto: null, scelto: "", profilo: null, mano: null, scala: null, perdite: null, versione: 0, attesa: 0 };
  const paginaOmbre = () => !!(A && $("grafico-percorso"));
  function elencoPunti() {
    const s = $("punto-scelto"), prima = P.punto && P.punto.dove === "clic" ? "clic" : P.scelto;
    if (!s) return;
    s.replaceChildren();
    P.tetti = tetti(3);
    P.tetti.forEach((t, k) => { const o = h("option", null, `Centro di ${t.nome} (${testoPiano(t)})`); o.value = String(k); s.appendChild(o); });
    if (P.punto && P.punto.dove === "clic") { const o = h("option", null, "Punto scelto sul 3D"); o.value = "clic"; s.appendChild(o); }
    // di partenza il tetto più grande
    let i = P.tetti.reduce((b, t, k) => (t.area > (P.tetti[b] || { area: 0 }).area ? k : b), 0);
    if (prima !== "" && [...s.options].some((o) => o.value === prima)) i = prima;
    s.value = String(i); P.scelto = s.value;
  }
  function puntoDaElenco() {
    const t = P.tetti && P.tetti[+P.scelto];
    if (P.scelto === "clic" || !t) return;
    // il punto più vicino al baricentro che sta davvero sulla falda
    const m = E.centroide(t.ring), q = t.pezzi.slice().sort((a, b) => Math.hypot(a.centro[0] - m[0], a.centro[1] - m[1]) - Math.hypot(b.centro[0] - m[0], b.centro[1] - m[1]))[0];
    if (!q) return;
    P.punto = { x: q.centro[0], y: q.centro[1], z: q.centro[2] + t.dz + 0.1, dove: "tetto", inclinazione: t.piana ? 0 : t.inclinazione, orientamento: t.orientamento,
      testo: `Centro di ${t.nome}, ${testoPiano(t)}, a ${fmt(q.centro[2], 1)} m dal piede dell'edificio.` };
  }
  function puntoDaClic(v) {
    const inc = v.dove === "facciata" ? 90 : v.falda ? S.pendenza(v.falda.piano) : 0, or = v.dove === "facciata" ? v.azimut : v.falda && inc >= 2 ? S.orientamento(v.falda.piano) : 180;
    const chi = v.corpo ? `${v.dove === "facciata" ? "facciata" : "tetto"} del ${A.nomeCorpo(v.corpo.id, true)}` : "terreno";
    P.punto = { x: v.x, y: v.y, z: v.z + (v.dove === "terra" ? 1.5 : v.dove === "tetto" ? 0.1 : 0), dove: "clic", inclinazione: inc, orientamento: or,
      testo: `Punto scelto sul 3D: ${chi}${v.dove === "facciata" ? ` verso ${settore(or)} (${fmt(or)}°), a ${fmt(v.z - (v.corpo ? A.rel(v.corpo) : 0), 1)} m dal piede` : v.dove === "terra" ? ", a 1,5 m da terra" : inc >= 2 ? `, falda a ${fmt(inc)}° verso ${settore(or)}` : ""}.` };
    elencoPunti();
  }
  // che cosa è un ostacolo, in parole
  function chiE(o) {
    if (!o) return null;
    if (o.albero) return { tipo: "albero", nome: "alberi" };
    const proprio = st.corpi.some((c) => c.id === o.corpo);
    return { tipo: proprio ? "proprio" : "altro", nome: `${o.tecnico ? `volume tecnico (${A.nomeCorpo(o.corpo, true)})` : A.nomeCorpo(o.corpo, true)}${proprio ? "" : o.edificio && o.edificio !== o.corpo && String(o.edificio).length <= 12 ? ` (edificio ${o.edificio})` : ""}` };
  }
  const TIPI = { proprio: ["lo stesso edificio", "var(--serie-1)"], altro: ["edifici vicini", "var(--serie-6)"], albero: ["alberi", "var(--serie-2)"], terreno: ["terreno lontano", "var(--serie-3)"], mano: ["orizzonte scritto a mano", "var(--serie-5)"] };
  const N = 180;                                       // direzioni del profilo del punto: una ogni 2°
  async function profilo() {
    const v = ++P.versione, p = P.punto;
    if (!p || !st.proj) return;
    const ostacoli = A.ostacoliRelativi(), chi = { di: [], a: [] };
    const vicino = S.orizzonte([p.x, p.y, p.z], ostacoli, N, 250, chi);
    const lont = await A.orizzonteLontano();
    if (v !== P.versione) return;
    const terreno = Array.from({ length: N }, (_, k) => (lont ? Math.max(0, E.altezzaOrizzonte(lont, k * 2)) : 0));
    const mano = P.mano ? S.daPunti(P.mano, N) : null;
    P.profilo = { vicino: Array.from(vicino), chi, ostacoli, terreno, lontano: !!lont, mano, h: mano || Array.from(vicino, (x, k) => Math.max(x, terreno[k])) };
    disegnaPercorso(); tabellaOre();
    if (A.V3) A.V3.aggiorna();                         // il segno del punto sul 3D
  }
  function dove() { const [lon, lat] = st.proj.indietro([P.punto.x, P.punto.y]); return { lat, lon }; }
  const annoScelto = () => +($("giorno").value || "").slice(0, 4) || new Date().getFullYear();
  function curvaGiorno(lat, lon) {
    const [a, m, g] = ($("giorno").value || "2026-06-21").split("-").map(Number);
    return S.percorso(lat, lon, a, { mesi: [m - 1], giorno: g })[0].punti;
  }
  function disegnaPercorso() {
    const F = P.profilo;
    if (!F) return;
    A.G.registra($("grafico-percorso"), (dest, mis) => {
      const { lat, lon } = dove(), an = annoScelto(), sv = A.svgEl;
      const W = larghezza(mis), H = mis && mis.riquadro ? mis.altezza : Math.round(Math.min(340, W * 0.72)), sx = 34, dx = W - 8, su = 22, gi = H - 34;
      const curve = S.percorso(lat, lon, an), az0 = 40, az1 = 320, max = Math.min(90, Math.max(75, 5 + Math.ceil(Math.max(...F.h) / 5) * 5));
      const X = (a) => sx + (dx - sx) * (a - az0) / (az1 - az0), Y = (v) => gi - (gi - su) * Math.max(0, v) / max;
      const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Percorso del sole e profilo degli ostacoli nel punto scelto" }, dest);
      const scritta = (x, y, t, a = "middle", extra = {}) => { const e = sv("text", { x, y, "text-anchor": a, "font-size": 12, fill: "var(--tenue)", ...extra }, svg); e.textContent = t; return e; };
      const linea = (p, extra) => sv("path", { d: p.map((q, i) => `${i ? "L" : "M"}${X(q.az).toFixed(1)},${Y(q.alt).toFixed(1)}`).join(""), fill: "none", ...extra }, svg);
      for (let v = 0; v <= max; v += 15) { sv("line", { x1: sx, x2: dx, y1: Y(v), y2: Y(v), stroke: v ? "var(--linea)" : "var(--bordo)" }, svg); scritta(sx - 5, Y(v) + 4, `${v}°`, "end"); }
      [[45, "NE"], [90, "E"], [135, "SE"], [180, "S"], [225, "SO"], [270, "O"], [315, "NO"]].forEach(([a, n]) => { sv("line", { x1: X(a), x2: X(a), y1: su, y2: gi, stroke: "var(--linea)", "stroke-dasharray": "2 4" }, svg); scritta(X(a), gi + 15, n); scritta(X(a), gi + 28, `${a}°`, "middle", { "font-size": 11 }); });
      scritta(4, 12, "altezza del sole", "start");
      // profili pieni: terreno, poi gli ostacoli vicini per tipo
      const colonne = (vv, colore, opaco) => { let d = ""; vv.forEach((v, k) => { const a = k * 2; if (v > 0 && a >= az0 - 1 && a <= az1 + 1) d += `M${X(Math.max(az0, a - 1)).toFixed(1)},${Y(0).toFixed(1)}V${Y(v).toFixed(1)}H${X(Math.min(az1, a + 1)).toFixed(1)}V${Y(0).toFixed(1)}Z`; }); if (d) sv("path", { d, fill: colore, "fill-opacity": opaco, stroke: "none" }, svg); return !!d; };
      const usati = [];
      if (F.mano) { colonne(F.mano, TIPI.mano[1], 0.55); usati.push("mano"); }
      else {
        for (const tipo of ["altro", "albero", "proprio"]) {
          const vv = F.vicino.map((v, k) => { const o = chiE(F.ostacoli[F.chi.di[k]]); return o && o.tipo === tipo ? v : 0; });
          if (colonne(vv, TIPI[tipo][1], 0.55)) usati.push(tipo);
        }
        if (F.lontano && colonne(F.terreno, TIPI.terreno[1], 0.75)) usati.push("terreno");
      }
      S.lineeOre(lat, lon, an).forEach((o) => { linea(o.punti, { stroke: "var(--tenue)", "stroke-width": 0.8, "stroke-dasharray": "2 3" }); const c = o.punti[o.punti.length - 1]; if (c.az > az0 && c.az < az1) scritta(X(c.az), Y(c.alt) - 4, String(o.ora), "middle", { "font-size": 11 }); });
      const nomi = { 11: "21 dic", 0: "21 gen e nov", 1: "21 feb e ott", 2: "21 mar e set", 3: "21 apr e ago", 4: "21 mag e lug", 5: "21 giu" };
      curve.forEach((c) => { const est = c.mese === 11 || c.mese === 5 || c.mese === 2; linea(c.punti.filter((q) => q.alt >= 0), { stroke: "var(--profondo)", "stroke-width": est ? 2 : 1.1 }); });
      // etichette dei solstizi e degli equinozi a mezzogiorno, sotto la curva
      [11, 2, 5].forEach((m) => { const c = curve.find((q) => q.mese === m), q = c.punti.reduce((a, b) => (b.alt > a.alt ? b : a)); scritta(X(q.az), Y(q.alt) + 14, nomi[m], "middle", { "font-size": 11, fill: "var(--inchiostro)" }); });
      const g = linea(curvaGiorno(lat, lon).filter((q) => q.alt >= 0), { stroke: "var(--segno)", "stroke-width": 2.5, class: "giorno-scelto" });
      const sole = sv("circle", { r: 6, cx: -20, cy: -20, fill: "var(--segno)", stroke: "var(--foglio)", "stroke-width": 1.5, class: "sole-ora" }, svg);
      const agg = () => { const s = E.sole(A.dataScelta(), lat, lon), si = s.altezza > 0 && s.azimut >= az0 && s.azimut <= az1; sole.setAttribute("cx", si ? X(s.azimut) : -20); sole.setAttribute("cy", si ? Y(s.altezza) : -20);
        g.setAttribute("d", curvaGiorno(lat, lon).filter((q) => q.alt >= 0).map((q, i) => `${i ? "L" : "M"}${X(q.az).toFixed(1)},${Y(q.alt).toFixed(1)}`).join("")); };
      agg();
      if (!(mis && mis.riquadro)) P.scala = agg;
      const punti = [];
      for (let k = az0 / 2; k <= az1 / 2; k += 2) {
        const o = chiE(F.ostacoli[F.chi.di[k]]), righe = [];
        if (F.mano) righe.push([TIPI.mano[1], `orizzonte scritto a mano: ${fmt(F.mano[k], 1)}°`]);
        if (o && F.vicino[k] > 0) righe.push([TIPI[o.tipo][1], `${o.nome}: ${fmt(F.vicino[k], 1)}°, a ${fmt(F.chi.a[k])} m`]);
        if (F.lontano) righe.push([TIPI.terreno[1], `terreno lontano: ${fmt(F.terreno[k], 1)}°`]);
        if (!righe.length) righe.push([null, "nessun ostacolo"]);
        punti.push({ x: X(k * 2), titolo: `azimut ${k * 2}° (${settore(k * 2)})`, righe, segni: [[X(k * 2), Y(F.h[k]), "var(--inchiostro)"]] });
      }
      A.G.osserva(svg, punti, { area: [sx, su, dx, gi] });
      const l = h("p", "legenda"), voce = (cls, stile, t) => { const sp = h("span"), i = h("i", cls); Object.assign(i.style, stile); sp.append(i, t); l.appendChild(sp); };
      voce("linea", { color: "var(--profondo)" }, "percorso del sole il 21 di ogni mese"); voce("linea", { color: "var(--segno)" }, "giorno e ora scelti");
      voce("linea tratto", { color: "var(--tenue)" }, "ore solari");
      usati.forEach((t) => voce("", { background: TIPI[t][1], opacity: ".7" }, TIPI[t][0]));
      dest.appendChild(l);
    }, { titolo: "Percorso del sole nel punto scelto", adatta: true });
  }
  const oraTesto = (d) => { const t = new Intl.DateTimeFormat("it-IT", { timeZone: "Europe/Rome", hour: "2-digit", minute: "2-digit" }).format(d); return t; };
  function tabellaOre() {
    const F = P.profilo, box = $("tabella-ore");
    if (!F || !box) return;
    const { lat, lon } = dove(), an = annoScelto(), piano = P.punto.inclinazione >= 2 ? P.punto : null;
    const [, m, g] = ($("giorno").value || "").split("-").map(Number);
    const riga = (nome, me, gi) => { const r = S.oreGiorno(lat, lon, an, me, gi, F.h, piano); return { celle: [nome, fmt(r.sole, 1), fmt(r.possibili, 1), `${fmt(r.possibili ? 100 * r.sole / r.possibili : 0)} %`, r.tratti.filter(([a, b]) => b - a > 300000).map(([a, b]) => `${oraTesto(a)}–${oraTesto(b)}`).join(", ") || "mai"] }; };
    const anno = S.oreAnno(lat, lon, an, F.h, piano);
    P.ore = anno;
    tabella(box, [["Giorno"], ["Ore di sole", 1], ["Ore possibili", 1], ["Quota", 1], ["Sole diretto (ora italiana)"]],
      [riga(`${g} ${NOMI[m - 1]} (scelto)`, m - 1, g), riga("21 dicembre", 11, 21), riga("21 marzo", 2, 21), riga("21 giugno", 5, 21),
        { celle: ["Tutto l'anno", fmt(anno.sole), fmt(anno.totale), `${fmt(100 * anno.sole / anno.totale)} %`, ""] }], { titolo: "Ore di sole del punto scelto" });
    A.G.registra($("grafico-ore"), (dest, mis) => barreMesi(dest, mis, { nome: "Ore di sole del punto, mese per mese", unita: "ore", serie: [
      { nome: "sole possibile", colore: "var(--tenue)", valori: anno.possibili, contorno: true }, { nome: "sole sul punto", colore: "var(--serie-3)", valori: anno.mensile }] }), { titolo: "Ore di sole del punto, mese per mese", adatta: true });
  }
  function aggiornaPunto(da = false) {
    if (!paginaOmbre() || !st.corpi.length) return;
    if (!da) { if (!P.punto || P.punto.dove !== "clic") { elencoPunti(); puntoDaElenco(); } else elencoPunti(); }
    $("testo-punto").textContent = P.punto ? P.punto.testo : "";
    profilo();
  }
  function orizzonteMano() {
    const t = $("orizzonte-mano").value.trim();
    try {
      P.mano = t ? S.leggiOrizzonte(t) : null;
      A.messaggio("messaggio-orizzonte", P.mano ? `Vale il tuo orizzonte (${P.mano.length} punti): diagramma e ore di sole sono rifatti.` : "");
      profilo();
    } catch (e) { A.messaggio("messaggio-orizzonte", `Orizzonte non letto: ${e.message}.`, true); }
  }
  function collegaOmbre() {
    if (!paginaOmbre()) return;
    $("punto-scelto").addEventListener("change", () => { P.scelto = $("punto-scelto").value; if (P.scelto !== "clic") { puntoDaElenco(); aggiornaPunto(true); } });
    $("scegli-punto").addEventListener("click", () => {
      const si = st.modo !== "punto";
      A.finisciModo(); if (si) st.modo = "punto";
      $("scegli-punto").setAttribute("aria-pressed", String(si));
      $("testo-punto").textContent = si ? "Fai clic sul 3D: su un tetto, su una facciata (per esempio una finestra) o a terra. Esc per annullare." : P.punto ? P.punto.testo : "";
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") { $("scegli-punto").setAttribute("aria-pressed", "false"); if (P.punto) $("testo-punto").textContent = P.punto.testo; } });
    $("orizzonte-mano").addEventListener("change", orizzonteMano);
    $("orizzonte-copia").addEventListener("click", () => { if (!P.profilo) return; const F = P.profilo, v = Array.from({ length: 72 }, (_, k) => E.altezzaOrizzonte(F.vicino.map((x, i) => Math.max(x, F.terreno[i])), k * 5));
      $("orizzonte-mano").value = S.scriviOrizzonte(v); $("orizzonte-mano").dispatchEvent(new Event("input", { bubbles: true })); orizzonteMano(); });
    $("orizzonte-togli").addEventListener("click", () => { $("orizzonte-mano").value = ""; $("orizzonte-mano").dispatchEvent(new Event("input", { bubbles: true })); orizzonteMano(); });
    $("orizzonte-csv").addEventListener("click", () => {
      if (!P.profilo) return;
      const F = P.profilo, { lat, lon } = dove();
      const righe = [`# Profilo d'orizzonte – ${P.punto.testo}`, `# lat ${lat.toFixed(6)}, lon ${lon.toFixed(6)}; azimut da nord in senso orario; EuGEnio, eugenio.statocritico.it, ${new Date().toISOString().slice(0, 10)}`,
        "azimut_gradi;altezza_gradi;ostacoli_vicini_gradi;terreno_gradi;ostacolo;distanza_m"];
      for (let k = 0; k < N; k++) { const o = chiE(F.ostacoli[F.chi.di[k]]); righe.push([k * 2, cifra(F.h[k]), cifra(F.vicino[k]), F.lontano ? cifra(F.terreno[k]) : "", o ? o.nome : "", o ? cifra(F.chi.a[k]) : ""].join(";")); }
      scaricaTesto(righe.join("\r\n"), `orizzonte_${st.edificio}.csv`.replace(/[^\w.-]+/g, "_"));
    });
    $("calcola-ombre").addEventListener("click", calcolaPerdite);
  }
  // perdite per ombre di ogni tetto e ostacoli per la relazione
  async function calcolaPerdite() {
    const b = $("calcola-ombre"); b.disabled = true;
    try {
      A.messaggio("messaggio-perdite", "Calcolo le ombre sui tetti, ora per ora…");
      const cl = await A.clima(), lont = await A.orizzonteLontano(), ost = A.ostacoliRelativi(), [lon, lat] = st.proj.indietro([0, 0]), an = annoScelto(), righe = [], ostacoli = [];
      for (const t of tetti(3)) {
        await new Promise((ok) => setTimeout(ok, 0));
        const passo = Math.max(1, Math.ceil(t.pezzi.length / 40)), pt = t.pezzi.filter((_, k) => k % passo === 0), inc = t.piana ? 0 : t.inclinazione;
        const oz = (await A.orizzonti(pt.map((p) => [p.centro[0], p.centro[1], p.centro[2] + t.dz + 0.1]), ost, lont)).map((x) => S.liberaPiano(x, inc, t.orientamento));
        const r = S.dueEstremi(cl, lat, lon, { inclinazione: inc, orientamento: t.orientamento }, oz);
        const ore = oz.map((x) => S.oreAnno(lat, lon, an, x, { inclinazione: inc, orientamento: t.orientamento }).sole).reduce((a, x) => a + x, 0) / oz.length;
        righe.push({ t, ...r, ore, punti: pt.length });
        // ostacoli visti dal centro della falda
        const m = E.centroide(t.ring), c = pt.slice().sort((a, x) => Math.hypot(a.centro[0] - m[0], a.centro[1] - m[1]) - Math.hypot(x.centro[0] - m[0], x.centro[1] - m[1]))[0].centro, chi = { di: [], a: [] };
        const z = c[2] + t.dz + 0.1, hh = S.orizzonte([c[0], c[1], z], ost, N, 250, chi), cop = S.oreCoperte(lat, lon, an, hh, chi, lont, { inclinazione: inc, orientamento: t.orientamento });
        [...cop.entries()].filter(([, o]) => o >= 1).sort((x, y) => y[1] - x[1]).slice(0, 6).forEach(([k, o]) => {
          if (k === "terreno") { ostacoli.push({ t, tipo: "terreno", nome: "rilievi lontani", ore: o, angolo: Math.max(...lont), distanza: null, altezza: null, azimut: lont.indexOf(Math.max(...lont)) * 360 / lont.length }); return; }
          let q = -1; hh.forEach((x, i) => { if (chi.di[i] === k && (q < 0 || x > hh[q])) q = i; });
          const x = chiE(ost[k]);
          ostacoli.push({ t, tipo: x.tipo, nome: x.nome, ore: o, angolo: hh[q], distanza: chi.a[q], altezza: Math.tan(hh[q] * GRAD) * chi.a[q], azimut: q * 2 });
        });
      }
      P.perdite = { righe, ostacoli, clima: cl, lontano: !!lont };
      mostraPerdite();
    } catch (e) { console.warn(e); A.messaggio("messaggio-perdite", `Calcolo non riuscito: ${e.message || e}`, true); } finally { b.disabled = false; }
  }
  const perdita = (a, l) => (l > 0 ? 100 * (1 - a / l) : 0);
  function mostraPerdite() {
    const R = P.perdite;
    if (!R) { ["tabella-perdite", "tabella-relazione", "consiglio-perdite"].forEach((id) => { if ($(id)) $(id).replaceChildren(); }); A.messaggio("messaggio-perdite", ""); A.messaggio("messaggio-relazione", "Si riempie con «Calcola le ombre sui tetti»."); return; }
    A.messaggio("messaggio-perdite", `${testoMeteo(R.clima)}${R.lontano ? " Orizzonte: edifici entro 250 m e terreno fino a 25 km." : " Orizzonte: solo gli edifici entro 250 m (il terreno lontano ora non risponde)."}`, !!R.clima.sintetico);
    tabella($("tabella-perdite"), [["Tetto"], ["m²", 1], ["kWh/m² senza ombre", 1], ["Ogni modulo da solo", 1], ["Stringa unica", 1], ["Ore di sole", 1]],
      R.righe.map((r) => ({ celle: [conNota(r.t.nome, r.t.piana ? "" : testoPiano(r.t)), fmt(r.t.area), fmt(r.libero), meno(perdita(r.media, r.libero)), meno(perdita(r.peggiore, r.libero)), fmt(r.ore)] })), { titolo: "Perdita per ombre dei tetti, due estremi" });
    const forte = R.righe.filter((r) => perdita(r.peggiore, r.libero) - perdita(r.media, r.libero) >= 3), or = new Set(R.righe.filter((r) => !r.t.piana).map((r) => settore(r.t.orientamento)));
    $("consiglio-perdite").textContent = forte.length ? `Su ${forte.map((r) => r.t.nome).join(", ")} l'ombra copre solo una parte del tetto: ottimizzatori o microinverter possono recuperare al massimo la differenza fra le due colonne.`
      : or.size > 1 ? "Le ombre contano poco. Con falde di orientamento diverso servono ingressi separati (o ottimizzatori): non mettere falde diverse nella stessa stringa."
        : "Le ombre contano poco e l'esposizione è una sola: gli ottimizzatori qui non servono.";
    const tipo = { proprio: "stesso edificio", altro: "altro edificio", albero: "albero", terreno: "terreno" };
    if (R.ostacoli.length) tabella($("tabella-relazione"), [["Tetto"], ["Ostacolo"], ["Direzione"], ["Distanza (m)", 1], ["Più alto di (m)", 1], ["Angolo", 1], ["Ore di sole tolte", 1]],
      R.ostacoli.map((o) => ({ celle: [o.t.nome, conNota(o.nome, tipo[o.tipo]), `${settore(o.azimut)} (${fmt(o.azimut)}°)`, o.distanza === null ? "oltre 250" : fmt(o.distanza, 1), o.altezza === null ? "—" : fmt(o.altezza, 1), `${fmt(o.angolo, 1)}°`, fmt(o.ore)] })), { titolo: "Ostacoli visti dal centro di ogni tetto" });
    else $("tabella-relazione").replaceChildren(h("p", "aiuto", "Dal centro dei tetti nessun ostacolo toglie più di un'ora di sole all'anno."));
    A.messaggio("messaggio-relazione", "");
  }

  // ================================================================== IRRADIAZIONE
  const SCALA = [0, 1800];                             // kWh/m² all'anno, uguale per tutti gli edifici
  const TACCHE = [0, 300, 600, 900, 1200, 1500, 1800], RAMPA = [[0, [255, 255, 204]], [0.5, [65, 182, 196]], [1, [37, 52, 148]]];    // stessa rampa del livello «facciate»
  function coloreScala(v) {
    const t = Math.max(0, Math.min(1, (v - SCALA[0]) / (SCALA[1] - SCALA[0]))), k = t < 0.5 ? 0 : 1, [t0, a] = RAMPA[k], [t1, b] = RAMPA[k + 1], q = (t - t0) / (t1 - t0);
    return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * q)).join(",")})`;
  }
  const I = { r: null };
  const paginaSole = () => !!(A && $("calcola-sole"));
  const numero = (id, base, lo = -Infinity, hi = Infinity) => { const v = $(id) ? E.numero($(id).value) : null; return v === null ? base : Math.min(hi, Math.max(lo, v)); };
  async function calcolaSole() {
    const b = $("calcola-sole"); b.disabled = true;
    try {
      const lista = tetti(2.5), corpi = st.corpi.map((c) => ({ ...c, quota: A.rel(c) })), vicini = st.vicini.map((c) => ({ ...c, quota: A.rel(c) }));
      const parti = E.partiFacciate(corpi, vicini), pz = lista.flatMap((t) => t.pezzi.map((p) => ({ t, p })));
      A.messaggio("messaggio-sole", `Calcolo l'orizzonte di ${fmt(pz.length + parti.length)} pezzi di tetto e di facciata…`);
      const ost = A.ostacoliRelativi(), lont = await A.orizzonteLontano();
      const oz = await A.orizzonti([...pz.map(({ t, p }) => [p.centro[0], p.centro[1], p.centro[2] + t.dz + 0.1]), ...parti.map((p) => p.centro)], ost, lont);
      const cl = await A.clima(), [lon, lat] = st.proj.indietro([0, 0]), alb = numero("albedo", 0.2, 0, 1);
      A.messaggio("messaggio-sole", "Calcolo il sole ora per ora…");
      await new Promise((ok) => setTimeout(ok, 20));
      const pianoDi = (t) => ({ inclinazione: t.piana ? 0 : t.inclinazione, orientamento: t.piana ? 180 : t.orientamento }), prove = [20, 25, 30, 35, 40, 45].map((g) => ({ inclinazione: g, orientamento: 180 }));
      const piani = [...pz.map(({ t }) => pianoDi(t)), ...parti.map((p) => ({ inclinazione: 90, orientamento: p.azimut })), ...prove];
      const ozP = [...pz.map(({ t }, k) => { const q = pianoDi(t); return S.liberaPiano(oz[k], q.inclinazione, q.orientamento); }), ...parti.map((_, k) => oz[pz.length + k]), ...prove.map(() => null)];
      const irr = S.irradiazione(cl, lat, lon, piani, ozP, { albedo: alb });
      const sud = irr.slice(-prove.length).reduce((a, x, k) => (x.annuo > a.annuo ? { annuo: x.annuo, inclinazione: prove[k].inclinazione } : a), { annuo: 0 });
      const media = (ks, peso) => { const o = { annuo: 0, libero: 0, mensile: new Array(12).fill(0), liberoMensile: new Array(12).fill(0), area: 0, cielo: 0 };
        ks.forEach((k) => { const w = peso(k), x = irr[k]; o.area += w; o.annuo += x.annuo * w; o.libero += x.libero * w; o.cielo += x.cielo * w; for (let m = 0; m < 12; m++) { o.mensile[m] += x.mensile[m] * w; o.liberoMensile[m] += x.liberoMensile[m] * w; } });
        if (o.area) { o.annuo /= o.area; o.libero /= o.area; o.cielo /= o.area; o.mensile = o.mensile.map((v) => v / o.area); o.liberoMensile = o.liberoMensile.map((v) => v / o.area); } return o; };
      const T = lista.map((t) => ({ t, ...media(pz.map((x, k) => (x.t === t ? k : -1)).filter((k) => k >= 0), (k) => pz[k].p.area) }));
      const F = E.SETTORI.map((s) => ({ s, ...media(parti.map((p, k) => (p.settore === s ? pz.length + k : -1)).filter((k) => k >= 0), (k) => parti[k - pz.length].area) })).filter((x) => x.area);
      // stessi campi che usa edificio3d.js per colorare le facciate e per il report
      const irF = irr.slice(pz.length, pz.length + parti.length).map((x) => ({ annuo: x.annuo, libero: x.libero, mensile: x.mensile, svf: x.cielo }));
      st.facciate = parti.length ? { parti, irr: irF, riepilogo: E.riepilogoFacciate(parti, irF), clima: cl, lontano: !!lont, scala: SCALA } : null;
      I.r = { tetti: T, facciate: F, pezzi: pz.map((x, k) => ({ t: x.t, p: x.p, v: irr[k].annuo })), sud, clima: cl, lontano: !!lont, albedo: alb };
      mostraSole(); A.mostraFacciate(); if (A.V3) A.V3.aggiorna();
    } catch (e) { console.warn(e); A.messaggio("messaggio-sole", `Calcolo non riuscito: ${e.message || e}`, true); } finally { b.disabled = false; }
  }
  // moduli che stanno su un tetto o su una facciata: superficie utile e potenza
  function potenza(t) {
    const [w, l] = A.latiModulo(), W = numero("modulo-w", 450, 1), fascia = numero("fascia", 0.5, 0);
    const utile = S.areaUtile(t.ring, fascia, [...t.buchi, ...tecniciSu(t)]) / Math.cos((t.piana ? 0 : t.inclinazione) * GRAD);
    // tetto piano: file di telai a 10° distanziate come nella pagina della producibilità
    const occ = t.piana ? Math.cos(10 * GRAD) + Math.sin(10 * GRAD) / Math.tan(22.5 * GRAD) : 1;
    return { utile, kwp: Math.floor(utile / (w * l * occ)) * W / 1000 };
  }
  const nomeSerie = (x) => (x.t ? x.t.nome : `Facciate a ${x.s}`);
  function mostraSole() {
    const R = I.r;
    $("risultati-sole").hidden = !R;
    if (!R) { A.messaggio("messaggio-sole", ""); return; }
    A.messaggio("messaggio-sole", `${testoMeteo(R.clima)} Sull'inclinazione migliore verso sud (${R.sud.inclinazione}°), senza ombre, arrivano ${fmt(R.sud.annuo)} kWh/m² all'anno.`
      + (R.lontano ? "" : " Orizzonte del terreno lontano non disponibile: solo gli edifici vicini."), !!R.clima.sintetico);
    const conf = (x) => `${fmt(100 * x.annuo / R.sud.annuo)} %`, facc = numero("quota-facciata", 0, 0, 100) / 100, [w, l] = A.latiModulo(), W = numero("modulo-w", 450, 1);
    const pot = R.tetti.map((x) => potenza(x.t)), somma = (v) => v.reduce((a, b) => a + b, 0), At = somma(R.tetti.map((x) => x.area));
    tabella($("tabella-tetti"), [["Tetto"], ["m²", 1, 1], ["kWh/m² anno", 1], ["Ombre", 1], ["Rispetto al sud", 1], ["m² utili", 1], ["kWp", 1]],
      [...R.tetti.map((x, k) => ({ celle: [conNota(x.t.nome, x.t.piana ? "" : testoPiano(x.t)), fmt(x.area), fmt(x.annuo), meno(perdita(x.annuo, x.libero)), conf(x), fmt(pot[k].utile), fmt(pot[k].kwp, 1)] })),
        ...(R.tetti.length > 1 ? [{ classe: "evidenziata", celle: ["Tutti i tetti", fmt(At), fmt(somma(R.tetti.map((x) => x.annuo * x.area)) / At), meno(perdita(somma(R.tetti.map((x) => x.annuo * x.area)), somma(R.tetti.map((x) => x.libero * x.area)))), conf({ annuo: somma(R.tetti.map((x) => x.annuo * x.area)) / At }), fmt(somma(pot.map((x) => x.utile))), fmt(somma(pot.map((x) => x.kwp)), 1)] }] : [])], { titolo: "Sole sui tetti" });
    const kf = R.facciate.map((x) => Math.floor(x.area * facc / (w * l)) * W / 1000);
    if (R.facciate.length) tabella($("tabella-facciate"), [["Facciate"], ["m² esposti", 1, 1], ["kWh/m² anno", 1], ["Ombre", 1], ["Rispetto al sud", 1], ["Cielo visibile", 1], ["m² utili", 1, 1], ["kWp", 1]],
      [...R.facciate.map((x, k) => ({ celle: [x.s, fmt(x.area), fmt(x.annuo), meno(perdita(x.annuo, x.libero)), conf(x), `${fmt(100 * x.cielo)} %`, fmt(x.area * facc), fmt(kf[k], 1)] }))], { titolo: "Sole sulle facciate" });
    $("nota-facciate").textContent = R.facciate.length && !facc ? "La quota utile delle facciate è 0 %: niente moduli sulle facciate. Per metterli cambiala nel passo 3, «Modulo e superfici»." : "";
    if (!R.facciate.length) $("tabella-facciate").replaceChildren(h("p", "aiuto", "Nessuna facciata esposta: le pareti sono tutte in comune."));
    I.potenza = { tetti: pot, facciate: kf };
    // oltre 45° dal sud: avviso, non divieto; le falde verso nord si dicono a parte
    const scarto = (x) => Math.abs(((x.t.orientamento - 180 + 540) % 360) - 180), dette = (l) => l.map((x) => `${x.t.nome} (${conf(x)} del massimo)`).join(", ");
    const lato = R.tetti.filter((x) => !x.t.piana && scarto(x) > 45 && scarto(x) <= 100), nord = R.tetti.filter((x) => !x.t.piana && scarto(x) > 100);
    $("consiglio-sole").textContent = [lato.length ? `Verso est o ovest: ${dette(lato)}. Rendono meno del sud ma producono di più al mattino e alla sera, e spesso coprono meglio i consumi.` : "",
      nord.length ? `Verso nord: ${dette(nord)}. Conviene riempirle per ultime.` : ""].filter(Boolean).join(" ");
    const s = $("superficie-grafico"), prima = s.value, voci = [...R.tetti, ...R.facciate];
    s.replaceChildren(); voci.forEach((x, k) => { const o = h("option", null, nomeSerie(x)); o.value = String(k); s.appendChild(o); });
    if ([...s.options].some((o) => o.value === prima)) s.value = prima; else s.value = String(R.tetti.reduce((b, x, k) => (x.annuo * x.area > voci[b].annuo * voci[b].area ? k : b), 0));
    graficoSole();
  }
  function graficoSole() {
    const R = I.r; if (!R) return;
    const x = [...R.tetti, ...R.facciate][+$("superficie-grafico").value] || R.tetti[0];
    A.G.registra($("grafico-sole"), (dest, mis) => barreMesi(dest, mis, { nome: `Sole mensile: ${nomeSerie(x)}`, unita: "kWh/m²", serie: [
      { nome: "senza ombre", colore: "var(--tenue)", valori: x.liberoMensile, contorno: true }, { nome: nomeSerie(x), colore: "var(--serie-4)", valori: x.mensile }] }), { titolo: `Sole mensile: ${nomeSerie(x)}`, adatta: true });
  }
  function csvSole() {
    const R = I.r; if (!R) return;
    const r = [`# Irradiazione su tetti e facciate – edificio ${st.edificio}, ${testoMeteo(R.clima)} EuGEnio, eugenio.statocritico.it, ${new Date().toISOString().slice(0, 10)}`,
      ["tipo", "superficie", "corpo", "m2", "pendenza_gradi", "orientamento_gradi_da_nord", "kwh_m2_anno", "kwh_m2_anno_senza_ombre", "cielo_visibile_pct", ...MESI.map((m) => `kwh_m2_${m}`)].join(";")];
    R.tetti.forEach((x) => r.push(["tetto", x.t.nome, x.t.c.id, cifra(x.area), cifra(x.t.piana ? 0 : x.t.inclinazione), x.t.piana ? "" : cifra(x.t.orientamento, 0), cifra(x.annuo), cifra(x.libero), cifra(100 * x.cielo), ...x.mensile.map((v) => cifra(v))].join(";")));
    st.facciate && st.facciate.parti.forEach((p, k) => { const x = st.facciate.irr[k]; r.push(["facciata", `lato ${p.lato + 1}, pezzo ${p.segmento + 1}, da ${cifra(p.z[0])} a ${cifra(p.z[1])} m`, p.corpo, cifra(p.area), 90, cifra(p.azimut, 0), cifra(x.annuo), cifra(x.libero), cifra(100 * x.svf), ...x.mensile.map((v) => cifra(v))].join(";")); });
    scaricaTesto(r.join("\r\n"), `irradiazione_${st.edificio}.csv`.replace(/[^\w.-]+/g, "_"));
  }
  function collegaSole() {
    if (!paginaSole()) return;
    $("calcola-sole").addEventListener("click", calcolaSole);
    $("superficie-grafico").addEventListener("change", graficoSole);
    $("csv-sole").addEventListener("click", csvSole);
    ["quota-facciata", "fascia", "modulo-w", "modulo-lati"].forEach((id) => { if ($(id)) $(id).addEventListener("change", () => dopoIlClic(() => { if (I.r) mostraSole(); })); });
    ["meteo", "albedo"].forEach((id) => $(id).addEventListener("change", () => { if (I.r) calcolaSole(); }));
    // legenda con la scala fissa
    const L = $("scala-sole"); L.replaceChildren();
    const b = h("div", "scala-colori"); b.style.background = `linear-gradient(90deg, ${RAMPA.map(([t, c]) => `rgb(${c.join(",")}) ${t * 100}%`).join(", ")})`;
    const n = h("div", "scala-numeri"); TACCHE.forEach((v) => n.appendChild(h("span", null, fmt(v))));
    L.append(b, n);
  }
  // coperture colorate nella vista three.js
  function sovrapposti() {
    // punto scelto: un quadrato di 1,2 m sul tetto, sulla facciata o a terra
    if (paginaOmbre() && P.punto && st.corpi.length) {
      const p = P.punto, c = st.corpi[0], z = p.z - A.rel(c), a = p.orientamento * GRAD, u = [Math.cos(a), -Math.sin(a)], n = [Math.sin(a), Math.cos(a)], t = Math.tan(Math.min(80, p.inclinazione) * GRAD);
      const pts = p.inclinazione > 85 ? [[-0.6, -0.6], [0.6, -0.6], [0.6, 0.6], [-0.6, 0.6]].map(([s, q]) => [p.x + u[0] * s + n[0] * 0.1, p.y + u[1] * s + n[1] * 0.1, z + q])
        : [[-0.6, -0.6], [0.6, -0.6], [0.6, 0.6], [-0.6, 0.6]].map(([s, q]) => [p.x + u[0] * s + n[0] * q, p.y + u[1] * s + n[1] * q, z + 0.1 - q * t]);
      return [{ corpo: c.id, colore: A.colore("--segno"), verticale: p.inclinazione > 85, pts }];
    }
    if (!I.r || !paginaSole()) return [];
    const F = st.facciate, muri = !F ? [] : F.parti.map((p, k) => {
      const dz = A.rel(st.corpi.find((c) => c.id === p.corpo)), n = [Math.sin(p.azimut * GRAD) * 0.08, Math.cos(p.azimut * GRAD) * 0.08], q = (e, z) => [e[0] + n[0], e[1] + n[1], z - dz];
      return { corpo: p.corpo, verticale: true, colore: coloreScala(F.irr[k].annuo), pts: [q(p.estremi[0], p.z[0]), q(p.estremi[1], p.z[0]), q(p.estremi[1], p.z[1]), q(p.estremi[0], p.z[1])] };
    });
    return [...muri, ...I.r.pezzi.map(({ t, p, v }) => ({ corpo: t.c.id, colore: coloreScala(v), pts: p.ring.map((q) => [q[0], q[1], S.quota(t.piano, q) + 0.06]) }))];
  }

  // grafici della pagina per il PDF, nei colori di stampa (tema chiaro, vestito Corallo) messi e tolti nello stesso istante:
  // chi guarda non vede cambiare niente. Il confronto con i kWh misurati resta fuori: quei valori non lasciano il browser
  const NEL_REPORT = [["grafico-percorso", "Percorso del sole nel punto scelto: curve del 21 di ogni mese, in blu il giorno scelto; zone piene = ostacoli e terreno"],
    ["grafico-ore", "Ore di sole del punto, mese per mese (tratteggio: ore possibili)"], ["grafico-sole", "Sole mensile (kWh/m²; tratteggio: senza ombre)"],
    ["grafico-fv", "Producibilità mensile (kWh; tratteggio: senza ombre)"], ["grafico-taglio", "Energia tagliata dall'inverter secondo il rapporto DC/AC"], ["grafico-pvgis", "Producibilità mensile: a sinistra EuGEnio, a destra PVGIS"]];
  function graficiReport() {
    const M = window.EUGENIO_MAPPA3D, r = document.documentElement, tema = r.dataset.theme, vestito = r.dataset.vestito;
    if (!M || !M.appiattisci) return [];
    r.classList.add("senza-transizioni"); r.dataset.theme = "light"; delete r.dataset.vestito;
    try {
      return NEL_REPORT.flatMap(([id, titolo]) => {
        const svg = $(id) && $(id).querySelector("svg[role=img]"), v = svg && svg.viewBox.baseVal;
        if (!v || !(v.width > 200)) return [];
        const p = M.appiattisci(svg), f = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        p.setAttribute("xmlns", "http://www.w3.org/2000/svg"); p.setAttribute("width", v.width); p.setAttribute("height", v.height);
        [["x", 0], ["y", 0], ["width", v.width], ["height", v.height], ["fill", "#ffffff"]].forEach(([k, x]) => f.setAttribute(k, x));
        p.insertBefore(f, p.firstChild);
        const b = new TextEncoder().encode(new XMLSerializer().serializeToString(p));
        let s = ""; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
        return [{ titolo, svg: btoa(s) }];
      });
    } finally {
      if (tema === undefined) delete r.dataset.theme; else r.dataset.theme = tema;
      if (vestito !== undefined) r.dataset.vestito = vestito;
      void getComputedStyle(document.body).color; r.classList.remove("senza-transizioni");
    }
  }

  // ------------------------------------------------------------------ modulo di edificio3d.js
  let attesa = 0;
  PAGINE.push({
    collega(api) {
      A = api; ({ E, $, h, fmt } = A); S = A.SOLE; st = A.stato;
      preparaMeteo(); collegaOmbre(); collegaSole();
      window.EUGENIO_SOLE_PAGINA = { P, I, tetti, meteo, coloreScala, profilo, barreMesi, tabella, scaricaTesto, testoMeteo, normalizza };
      if (paginaOmbre() && window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
        chiavi: ["punto"], pronto: () => st.pronto,
        leggi: () => { if (!st.pronto) return null; if (!P.punto || P.punto.dove !== "clic" || !st.in3d) return { punto: null }; const d = dove(), p = P.punto; return { punto: [d.lat.toFixed(6), d.lon.toFixed(6), p.z.toFixed(1), Math.round(p.inclinazione), Math.round(p.orientamento)].join("_") }; },
        applica: async (q) => { const v = (q.get("punto") || "").split("_").map(Number); if (v.length !== 5 || !v.every(Number.isFinite) || !st.proj) return; const [x, y] = st.proj.avanti([v[1], v[0]]);
          P.punto = { x, y, z: v[2], dove: "clic", inclinazione: v[3], orientamento: v[4], testo: `Punto dal collegamento: ${v[3] >= 90 ? `facciata verso ${settore(v[4])}` : v[3] >= 2 ? `falda a ${v[3]}° verso ${settore(v[4])}` : "superficie orizzontale"}, a ${fmt(v[2], 1)} m sul piede dell'edificio.` }; aggiornaPunto(); },
      });
    },
    clima: () => ($("meteo") ? meteo() : undefined),
    clic(e) {
      if (st.modo !== "punto") return undefined;
      const v = A.puntoVisto(e);
      A.finisciModo(); $("scegli-punto").setAttribute("aria-pressed", "false");
      if (v) puntoDaClic(v);
      aggiornaPunto(true);
      return true;
    },
    scelto() { P.punto = null; P.scelto = ""; P.perdite = null; I.r = null; if (paginaOmbre()) mostraPerdite(); if (paginaSole()) mostraSole(); },
    // tetti, corpi o vicini cambiati
    aggiorna() {
      clearTimeout(attesa); attesa = setTimeout(() => aggiornaPunto(), 60);
      if (P.perdite) { P.perdite = null; mostraPerdite(); }
      if (I.r) { I.r = null; st.facciate = null; mostraSole(); A.mostraFacciate(); }
    },
    ricalcolaSole: () => (paginaSole() ? (calcolaSole(), true) : undefined),
    ombre() {
      if (!paginaOmbre() || !P.scala || P.attesa) return;
      P.attesa = requestAnimationFrame(() => { P.attesa = 0; P.scala(); clearTimeout(P.tab); P.tab = setTimeout(() => { if (P.profilo) tabellaOre(); }, 250); });
    },
    sovrapposti,
    report(r) {
      r.immagini = graficiReport();
      if (P.profilo && P.ore) r.percorso_sole = { punto: P.punto.testo, orizzonte_a_mano: !!P.mano, ore_anno: P.ore.sole, ore_possibili: P.ore.totale, ore_mensili: P.ore.mensile, ore_possibili_mensili: P.ore.possibili,
        orizzonte: Array.from({ length: 36 }, (_, k) => [k * 10, Math.round(P.profilo.h[k * 5] * 10) / 10]) };
      if (P.perdite) r.ombre_tetti = { meteo: P.perdite.clima.nome, sintetico: !!P.perdite.clima.sintetico,
        tetti: P.perdite.righe.map((x) => ({ nome: x.t.nome, area: x.t.area, pendenza: x.t.piana ? 0 : x.t.inclinazione, orientamento: x.t.piana ? null : x.t.orientamento, libero: x.libero, modulo: perdita(x.media, x.libero), stringa: perdita(x.peggiore, x.libero), ore: x.ore })),
        ostacoli: P.perdite.ostacoli.map((o) => ({ tetto: o.t.nome, nome: o.nome, tipo: o.tipo, azimut: o.azimut, distanza: o.distanza, altezza: o.altezza, angolo: o.angolo, ore: o.ore })) };
      if (I.r) { r.sole_tetti = { meteo: I.r.clima.nome, sintetico: !!I.r.clima.sintetico, albedo: I.r.albedo, sud: I.r.sud, tetti: I.r.tetti.map((x, k) => ({ nome: x.t.nome, area: x.area, pendenza: x.t.piana ? 0 : x.t.inclinazione, orientamento: x.t.piana ? null : x.t.orientamento,
        kwh_m2: x.annuo, perdita: perdita(x.annuo, x.libero), mensile: x.mensile, utile: I.potenza.tetti[k].utile, kwp: I.potenza.tetti[k].kwp })) };
        if (r.facciate && !I.r.clima.sintetico) r.facciate.anno_clima = I.r.clima.nome; }
      return undefined;
    },
  });
})();
