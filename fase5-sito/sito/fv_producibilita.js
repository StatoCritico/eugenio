"use strict";
// Pagina «Producibilità con le ombre» (26/12/2026): modulo di edificio3d.js (window.EUGENIO_PAGINE_FV). La mappa, i tetti e le
// aree sono in edificio3d.js, il meteo e i grafici in sole_grafici.js, il calcolo dell'energia in fv_motore.js (EUGENIO_FV).
//  Aree           tabella delle aree, un'area su ogni tetto, aree nel collegamento (?aree=)
//  Producibilità  perdite a voci, inverter, albedo mensile; resa, PR, confronto con il tutto a sud, avvisi, taglio DC/AC
//  Stringhe       tensioni con il freddo e con il caldo; caduta di tensione ed energia persa nel cavo
//  Misure         kWh misurati contro calcolo con il meteo degli stessi mesi (i dati restano nel browser)
//  Passaggio      sessionStorage["eugenio-fv-aree"] per «Calcolo FV in autoconsumo» (fase 20, CONTRATTO.md; azimut 0 = sud)
(function () {
  const PAGINE = (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []);
  const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const VOCI = ["cavi", "sporco", "moduli", "inverter", "fermi", "distacchi"], GRAD = Math.PI / 180;
  const MAX_AREE = 12;                                 // come il confronto con PVGIS
  let A = null, E, S, $, h, fmt, st, U;                // api di edificio3d.js; U = strumenti di sole_grafici.js
  const F = { r: null, orizzonti: new Map() };
  const attiva = () => !!(A && $("tabella-resa"));
  const n = (id) => ($(id) ? E.numero($(id).value) : null);
  const num = (id, base, lo, hi) => { const v = n(id); return v === null ? base : Math.min(hi, Math.max(lo, v)); };
  const somma = (v) => v.reduce((a, b) => a + b, 0);
  const pct = (v, d = 1) => `${fmt(v, d)} %`;

  // ------------------------------------------------------------------ opzioni
  const perdite = () => 1 - VOCI.reduce((p, k) => p * (1 - num(`perdita-${k}`, 0, 0, 95) / 100), 1);
  function albedo() {
    const v = String($("albedo-fv").value).trim().split(/[\s;]+/).map(E.numero).filter((x) => x !== null && x >= 0 && x <= 0.95);
    return v.length === 12 ? v : v.length === 1 ? v[0] : null;
  }
  const opzioni = () => ({ perdite: perdite(), gamma: num("gamma", -0.29, -1, 0) / 100, noct: num("noct", 43, 30, 70), albedo: albedo() ?? 0.2, ore: true });
  function mostraPerdite() { $("perdite-totali").textContent = pct(100 * perdite()); }

  // ------------------------------------------------------------------ aree
  function tabellaAree(t) {
    t.replaceChildren();
    $("calcola-fv").disabled = !st.aree.length;
    if (!st.aree.length) { A.messaggio("messaggio-aree", "Nessuna area: aggiungine una con un clic su un tetto, o mettine una su ogni tetto."); return; }
    const r = t.createTHead().insertRow();
    ["Area", "Inclinazione (°)", "Orientamento (°)", "Montaggio", "Moduli", "kWp", ""].forEach((x, k) => r.appendChild(h("th", k === 5 ? "num" : null, x)));
    const b = t.createTBody();
    const cambia = () => { A.svuotaRisultati(); A.tabellaFv(); A.ridisegna(); };
    let kwp = 0, moduli = 0;
    st.aree.forEach((a, i) => {
      const c = A.conteggio(a), tr = b.insertRow(), th = h("th", null, a.id);
      kwp += c.kwp; moduli += c.moduli;
      th.appendChild(h("small", null, `${A.nomeCorpo(a.corpo)}${a.falda ? `, falda ${a.falda}` : ""} · ${fmt(c.area)} m²`)); tr.appendChild(th);
      for (const [k, max] of [["inclinazione", 90], ["orientamento", 359]]) {
        const td = h("td"), x = h("input"); x.type = "number"; x.min = 0; x.max = max; x.value = a[k]; x.setAttribute("aria-label", `${k} dell'area ${a.id}`);
        x.addEventListener("change", () => { a[k] = Math.min(max, Math.max(0, E.numero(x.value) || 0)); a.manuale = true; cambia(); });
        td.appendChild(x); tr.appendChild(td);
      }
      const tm = h("td"), s = h("select"); s.setAttribute("aria-label", `montaggio dell'area ${a.id}`);
      [["telai", "su telai"], ["aderente", "aderente"]].forEach(([v, x]) => { const o = h("option", null, x); o.value = v; o.selected = a.montaggio === v; s.appendChild(o); });
      s.addEventListener("change", () => { a.montaggio = s.value; a.manuale = true; cambia(); });
      tm.appendChild(s); tr.appendChild(tm);
      const tn = h("td"), q = h("input"); q.type = "number"; q.min = 0; q.max = c.posto; q.value = c.moduli; q.title = `Ce ne stanno al massimo ${fmt(c.posto)}`; q.setAttribute("aria-label", `moduli dell'area ${a.id}`);
      q.addEventListener("change", () => { const v = E.numero(q.value); a.moduli = v === null || v >= c.posto ? null : Math.max(0, Math.floor(v)); cambia(); });
      tn.appendChild(q); tr.appendChild(tn);
      tr.appendChild(h("td", "num", fmt(c.kwp, 2)));
      const tx = h("td"), x = h("button", "filtro", "Togli"); x.type = "button"; x.setAttribute("aria-label", `Togli l'area ${a.id}`);
      x.addEventListener("click", () => { st.aree.splice(i, 1); cambia(); }); tx.appendChild(x); tr.appendChild(tx);
    });
    A.messaggio("messaggio-aree", `${fmt(st.aree.length)} ${st.aree.length === 1 ? "area" : "aree"}, ${fmt(moduli)} moduli, ${fmt(kwp, 2)} kWp.`);
  }
  function areeTutte() {
    const prima = st.aree.length, tetti = U.tetti(3).filter((t) => t.piana || Math.abs(((t.orientamento - 180 + 540) % 360) - 180) <= 100);
    for (const t of tetti) {
      if (st.aree.length >= MAX_AREE) break;
      const m = E.centroide(t.ring), q = t.pezzi.slice().sort((a, b) => Math.hypot(a.centro[0] - m[0], a.centro[1] - m[1]) - Math.hypot(b.centro[0] - m[0], b.centro[1] - m[1]))[0];
      if (!q || st.aree.some((a) => a.corpo === t.c.id && E.dentro(E.centroide(a.ring), t.ring))) continue;
      A.aggiungiArea([q.centro[0], q.centro[1]]);
    }
    A.messaggio("messaggio-fv", "");
    const nuove = st.aree.length - prima;
    if (!nuove) A.messaggio("messaggio-aree", "Nessuna area nuova: i tetti hanno già la loro, guardano a nord o sono troppo piccoli.");
  }

  // ------------------------------------------------------------------ calcolo
  const motore = () => { const M = window.EUGENIO_FV; if (!M || typeof M.producibilita !== "function") throw new Error("il motore di calcolo non è caricato"); return M; };
  async function calcola() {
    const b = $("calcola-fv"); b.disabled = true;
    try {
      if (albedo() === null) throw new Error("albedo: scrivi un valore fra 0 e 0,95, oppure 12 separati da spazi");
      A.messaggio("messaggio-fv", "Calcolo le ombre sulle aree…");
      const ost = A.ostacoliRelativi(), lont = await A.orizzonteLontano(), cl = await A.clima(), [lon, lat] = st.proj.indietro([0, 0]), aree = [];
      F.orizzonti.clear();
      for (const a of st.aree) {
        const oz = await A.orizzontiArea(a, ost, lont);
        F.orizzonti.set(a.id, oz);
        st.fvOrizzonti[a.id] = oz[0].map((_, k) => somma(oz.map((x) => x[k])) / oz.length);                  // media dei punti, per PVGIS
        aree.push({ id: a.id, inclinazione: a.inclinazione, orientamento: a.orientamento, montaggio: a.montaggio, kwp: A.conteggio(a).kwp, orizzonti: oz });
      }
      A.messaggio("messaggio-fv", "Calcolo l'energia ora per ora…");
      await new Promise((ok) => setTimeout(ok, 20));
      const sud = { id: "sud", inclinazione: 32, orientamento: 180, montaggio: "telai", kwp: 1, orizzonti: [] };
      const ris = motore().producibilita(cl, lat, lon, [...aree, sud], opzioni());
      F.r = { aree, ris: ris.slice(0, -1), sud: ris[ris.length - 1], clima: cl, lontano: !!lont, lat, lon };
      st.fv = F.r.ris; st.fvClima = cl;
      mostra();
      $("calcola-pvgis").disabled = false;
    } catch (e) { console.warn(e); A.messaggio("messaggio-fv", `Calcolo non riuscito: ${e.message || e}`, true); } finally { b.disabled = !st.aree.length; }
  }
  // ore dell'impianto intero (kWh) e taglio dell'inverter: un inverter solo per tutte le aree
  const oreTotali = (R) => { const t = new Float64Array(R.clima.ghi.length); R.ris.forEach((x) => { for (let i = 0; i < t.length; i++) t[i] += x.ore[i] || 0; }); return t; };
  const tagliata = (ore, pn) => { let s = 0; for (let i = 0; i < ore.length; i++) if (ore[i] > pn) s += ore[i] - pn; return s; };
  function conTaglio(R) {
    const pn = n("inverter-kw"), ore = oreTotali(R), kwp = somma(R.aree.map((a) => a.kwp)), lordo = somma(R.ris.map((x) => x.kwh)), t = pn > 0 ? tagliata(ore, pn) : 0;
    const mesi = new Array(12).fill(0), t0 = Date.parse(R.clima.inizio);
    if (pn > 0) for (let i = 0; i < ore.length; i++) if (ore[i] > pn) mesi[new Date(t0 + (i - 0.5) * 3600000 + 3600000).getUTCMonth()] += ore[i] - pn;
    return { pn: pn > 0 ? pn : null, ore, kwp, lordo, tagliata: t, netto: lordo - t, mensile: Array.from({ length: 12 }, (_, m) => somma(R.ris.map((x) => x.mensile[m])) - mesi[m]) };
  }
  // sole sul piano senza ombre: il PR comprende così anche la perdita per ombre
  const pr = (x, kwp) => (x.poa_libera > 0 && kwp > 0 ? x.kwh / kwp / x.poa_libera : null);
  function mostra() {
    const R = F.r;
    ["porta-autoconsumo", "csv-ore"].forEach((id) => { $(id).disabled = !R; });
    if ($("verso-certificazioni")) $("verso-certificazioni").href = "fv-certificazioni.html";
    if (!R) { ["tabella-resa", "avvisi-fv", "grafico-taglio"].forEach((id) => $(id).replaceChildren()); $("taglio").hidden = true; return; }
    const T = (R.impianto = conTaglio(R)), sud = R.sud.kwh;
    if ($("verso-certificazioni") && !R.clima.sintetico) $("verso-certificazioni").href = `fv-certificazioni.html?da=producibilita&produzione=${Math.round(T.netto)}`;
    const senza = somma(R.ris.map((x) => x.kwhSenzaOmbre)), poa = T.kwp ? somma(R.ris.map((x, k) => x.poa_libera * R.aree[k].kwp)) / T.kwp : 0;
    const righe = R.ris.map((x, k) => { const a = R.aree[k]; return { celle: [a.id, fmt(a.kwp, 2), fmt(x.kwh), fmt(a.kwp ? x.kwh / a.kwp : null), pct(100 * pr(x, a.kwp)), `−${pct(x.perdita)}`, pct(100 * x.kwh / a.kwp / sud, 0)] }; });
    righe.push({ classe: "evidenziata", celle: ["Impianto", fmt(T.kwp, 2), fmt(T.netto), fmt(T.netto / T.kwp), pct(100 * T.netto / T.kwp / poa), `−${pct(senza ? 100 * (1 - T.lordo / senza) : 0)}`, pct(100 * T.netto / T.kwp / sud, 0)] });
    U.tabella($("tabella-resa"), [["Area"], ["kWp", 1, 1], ["kWh/anno", 1], ["kWh/kWp", 1], ["PR", 1], ["Ombre", 1], ["Rispetto al sud", 1, 1]], righe, { titolo: "Producibilità delle aree" });
    A.messaggio("messaggio-fv", `${fmt(T.netto)} kWh all'anno. ${U.testoMeteo(R.clima)}${T.pn ? ` L'inverter da ${fmt(T.pn, 1)} kW (DC/AC ${fmt(T.kwp / T.pn, 2)}) taglia ${fmt(T.tagliata)} kWh, il ${pct(100 * T.tagliata / T.lordo, 2)}.` : ""}`
      + (R.lontano ? "" : " Orizzonte: solo gli edifici entro 250 m, il terreno lontano ora non risponde.") + (st.formaTetti === "utente" ? "" : ` ${A.testoSceltaTetti()}`), !!R.clima.sintetico);
    // avvisi tarati sul piano di ogni area: conta quanto del sole di quel piano diventa energia, non un valore uguale per tutti
    const av = [];
    R.ris.forEach((x, k) => {
      const a = R.aree[k], p = pr(x, a.kwp), resa = x.kwh / a.kwp;
      if (!(a.kwp > 0)) { av.push(`${a.id}: nessun modulo ci sta.`); return; }
      if (p > 0.85) av.push(`${a.id}: PR ${pct(100 * p)}, troppo alto per un impianto vero. Controlla le perdite.`);
      else if (p / (1 - x.perdita / 100) < 0.65) av.push(`${a.id}: PR ${pct(100 * p)} anche senza contare le ombre, basso. Controlla perdite e temperatura.`);
      if (x.perdita > 50) av.push(`${a.id}: le ombre tolgono più di metà dell'energia. Meglio spostare o togliere quest'area.`);
      else if (x.perdita > 15) av.push(`${a.id}: le ombre tolgono il ${pct(x.perdita, 0)}. Conviene provare un'area più piccola o altrove sul tetto.`);
      const s = Math.abs(((a.orientamento - 180 + 540) % 360) - 180);
      if (s > 45 && a.inclinazione >= 5) av.push(`${a.id}: a ${fmt(s)}° dal sud. ${fmt(resa)} kWh/kWp ${p > 0.65 ? "sono normali per questo orientamento" : "sono pochi anche per questo orientamento"}; verso sud, senza ombre, sarebbero ${fmt(sud)}.`);
    });
    if (T.pn && T.kwp / T.pn > 1.3) av.push(`DC/AC ${fmt(T.kwp / T.pn, 2)}: controlla che la scheda dell'inverter lo ammetta.`);
    $("avvisi-fv").replaceChildren(...av.map((x) => h("li", null, x)));
    A.G.registra($("grafico-fv"), (dest, mis) => U.barreMesi(dest, mis, { nome: "Producibilità mensile", unita: "kWh", serie: [
      { nome: "senza ombre", colore: "var(--tenue)", contorno: true, valori: Array.from({ length: 12 }, (_, m) => somma(R.ris.map((x) => (x.mensileSenzaOmbre || x.mensile)[m]))) },
      { nome: "con le ombre", colore: "var(--serie-3)", valori: T.mensile }] }), { titolo: "Producibilità mensile", adatta: true });
    const casi = [1, 1.1, 1.2, 1.3, 1.4, 1.5].map((k) => ({ k, v: 100 * tagliata(T.ore, T.kwp / k) / T.lordo }));
    R.taglio = casi; $("taglio").hidden = false;
    A.G.registra($("grafico-taglio"), (dest, mis) => graficoTaglio(dest, mis, casi), { titolo: "Energia tagliata dall'inverter", adatta: true });
    stringhe(); cavo();
  }
  function graficoTaglio(dest, mis, casi) {
    const W = mis && mis.riquadro ? mis.larghezza : Math.max(300, Math.min(760, (mis && mis.larghezza) || 560)), H = mis && mis.riquadro ? mis.altezza : 190, sv = A.svgEl;
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Energia tagliata dall'inverter secondo il rapporto DC/AC" }, dest);
    const sx = 46, su = 24, gi = 40, max = Math.max(1, ...casi.map((c) => c.v)) * 1.15, passo = (W - sx - 8) / casi.length, Y = (v) => su + (H - su - gi) * (1 - v / max);
    const scritta = (x, y, t, a) => { const e = sv("text", { x, y, "text-anchor": a, "font-size": 12, fill: "var(--tenue)" }, svg); e.textContent = t; };
    sv("line", { x1: sx, x2: W - 8, y1: Y(0), y2: Y(0), stroke: "var(--bordo)" }, svg);
    scritta(4, 12, "% dell'energia tagliata", "start"); scritta(sx + (W - sx) / 2, H - 6, "rapporto DC/AC", "middle");
    const punti = casi.map((c, i) => {
      const x = sx + passo * (i + 0.5), r = sv("rect", { x: x - passo * 0.28, y: Y(c.v), width: passo * 0.56, height: Math.max(0, Y(0) - Y(c.v)), fill: "var(--serie-1)" }, svg);
      scritta(x, H - 23, fmt(c.k, 1), "middle"); scritta(x, Y(c.v) - 5, fmt(c.v, c.v && c.v < 0.1 ? 2 : 1), "middle");
      return { x, titolo: `DC/AC ${fmt(c.k, 1)}`, elementi: [r], righe: [["var(--serie-1)", `tagliata: ${fmt(c.v, 2)} %`]] };
    });
    A.G.osserva(svg, punti, { area: [sx, su, W - 8, H - gi], guida: false });
  }
  function csvOre() {
    const R = F.r; if (!R) return;
    const t0 = Date.parse(R.clima.inizio) - 3600000, T = R.impianto, c = (v) => v.toFixed(4).replace(".", ",");
    const righe = [`# Producibilità oraria, edificio ${st.edificio}. ${U.testoMeteo(R.clima)} Ora d'inizio in UTC. EuGEnio, eugenio.statocritico.it`, ["ora_utc", "impianto_kwh", ...R.aree.map((a) => `${a.id}_kwh`)].join(";")];
    for (let i = 0; i < T.ore.length; i++) righe.push([new Date(t0 + i * 3600000).toISOString().slice(0, 16), c(T.pn ? Math.min(T.pn, T.ore[i]) : T.ore[i]), ...R.ris.map((x) => c(x.ore[i] || 0))].join(";"));
    U.scaricaTesto(righe.join("\r\n"), `producibilita_oraria_${st.edificio}.csv`.replace(/[^\w.-]+/g, "_"));
  }

  // ------------------------------------------------------------------ stringhe e cavo
  // tensione a vuoto con il freddo (coefficiente di Voc); tensione di lavoro con il coefficiente della potenza, che le è vicino
  function calcolaStringa({ voc, vmp, beta, gamma, serie, vdc, min, max, tmin, tcalda }) {
    const vuoto = voc * (1 + beta / 100 * (tmin - 25)), fredda = vmp * (1 + gamma / 100 * (tmin - 25)), calda = vmp * (1 + gamma / 100 * (tcalda - 25));
    return { vuoto: vuoto * serie, fredda: fredda * serie, calda: calda * serie, piu: Math.floor(vdc / vuoto), meno: Math.ceil(min / calda),
      ok: [vuoto * serie <= vdc, fredda * serie <= max, calda * serie >= min] };
  }
  function temperature() {
    const t = F.r && !F.r.clima.sintetico ? F.r.clima.t.filter((x) => x !== null) : [];
    const caldo = t.length ? t.reduce((a, b) => Math.max(a, b)) : null, freddo = t.length ? t.reduce((a, b) => Math.min(a, b)) - 5 : null;
    return { tmin: n("t-minima") ?? freddo, tcalda: caldo === null ? null : caldo + 1000 * (num("noct", 43, 30, 70) - 20) / 800 };
  }
  function stringhe() {
    const v = { voc: n("voc"), vmp: n("vmp"), beta: n("beta-voc"), gamma: num("gamma", -0.29, -1, 0), serie: n("serie"), vdc: n("vdc-max"), min: n("mppt-min"), max: n("mppt-max"), ...temperature() }, box = $("tabella-stringhe");
    F.stringa = null; box.replaceChildren();
    const nomi = { voc: "Voc", vmp: "Vmp", beta: "coefficiente di Voc", serie: "moduli in serie", vdc: "tensione massima", min: "tensione di lavoro minima", max: "tensione di lavoro massima" };
    const mancano = Object.keys(nomi).filter((k) => v[k] === null);
    if (mancano.length === 7) { A.messaggio("messaggio-stringhe", ""); return; }
    if (mancano.length) { A.messaggio("messaggio-stringhe", `Mancano: ${mancano.map((k) => nomi[k]).join(", ")}.`); return; }
    if (v.tmin === null || v.tcalda === null) { A.messaggio("messaggio-stringhe", "Le temperature vengono dal meteo: prima calcola la producibilità."); return; }
    const r = (F.stringa = { ...calcolaStringa(v), ...v }), si = (k) => (r.ok[k] ? "va bene" : "non va bene");
    U.tabella(box, [["Controllo"], ["Stringa (V)", 1], ["Limite (V)", 1], ["Esito"]], [
      { celle: [`A vuoto, celle a ${fmt(v.tmin)} °C`, fmt(r.vuoto), `max ${fmt(v.vdc)}`, si(0)] },
      { celle: [`Al lavoro, celle a ${fmt(v.tmin)} °C`, fmt(r.fredda), `max ${fmt(v.max)}`, si(1)] },
      { celle: [`Al lavoro, celle a ${fmt(v.tcalda)} °C`, fmt(r.calda), `min ${fmt(v.min)}`, si(2)] }], { titolo: "Controllo della stringa" });
    A.messaggio("messaggio-stringhe", r.meno <= r.piu ? `Con questi dati stanno in serie da ${fmt(r.meno)} a ${fmt(r.piu)} moduli.` : "Con questi dati nessun numero di moduli in serie va bene: inverter e modulo non sono adatti fra loro.", !r.ok.every(Boolean));
  }
  // resistività a 70 °C (rame 0,01724 e alluminio 0,0282 Ω·mm²/m a 20 °C, +0,39 % e +0,40 % per grado); reattanza 0,08 mΩ/m
  const RHO = { cu: 0.01724 * (1 + 0.00393 * 50), al: 0.0282 * (1 + 0.00403 * 50) };
  function calcolaCavo({ kw, m, mm2, tipo, fasi, cosfi, ore = null }) {
    const V = fasi === 3 ? 400 : 230, k = fasi === 3 ? Math.sqrt(3) : 2, I = kw * 1000 / ((fasi === 3 ? Math.sqrt(3) : 1) * V * cosfi), R = RHO[tipo] * m / mm2, X = 0.00008 * m;
    const caduta = 100 * k * I * (R * cosfi + X * Math.sqrt(1 - cosfi ** 2)) / V, persa = (p) => (fasi === 3 ? 3 : 2) * R * (p * 1000 / ((fasi === 3 ? Math.sqrt(3) : 1) * V * cosfi)) ** 2 / 1000;
    let e = 0, tot = 0;
    if (ore) for (const p of ore) { const q = Math.min(p, kw); tot += q; e += persa(q); }
    return { I, caduta, piena: 100 * persa(kw) / kw, anno: tot ? 100 * e / tot : null };
  }
  function cavo() {
    const m = n("cavo-m"), mm2 = n("cavo-mm2"), T = F.r && F.r.impianto, box = $("esito-cavo");
    F.cavo = null;
    if (!(m > 0) || !(mm2 > 0)) { box.textContent = "Scrivi lunghezza e sezione."; return; }
    const kw = n("inverter-kw") > 0 ? n("inverter-kw") : T ? T.kwp : null;
    if (!kw) { box.textContent = "Serve la potenza: scrivi quella dell'inverter o calcola la producibilità."; return; }
    const r = (F.cavo = calcolaCavo({ kw, m, mm2, tipo: $("cavo-tipo").value, fasi: +$("cavo-fasi").value, cosfi: num("cavo-cosfi", 1, 0.5, 1), ore: T ? T.ore : null }));
    box.textContent = `Con ${fmt(kw, 1)} kW passano ${fmt(r.I)} A e la tensione al generatore sale del ${pct(r.caduta, 2)}.${r.anno !== null ? ` In un anno il cavo consuma il ${pct(r.anno, 2)} dell'energia: è già nella voce «Cavi», alzala se è di più.` : ""}`
      + " Non è la verifica della portata del cavo.";
  }

  // ------------------------------------------------------------------ misurato e calcolato
  // «2025-03;1240», «03/2025 1.240,5», anche con intestazione; numeri all'italiana → { "2025-03": 1240 }
  function leggiMisure(testo) {
    const out = {}, scartate = [];
    String(testo).split(/\r?\n/).map((r) => r.trim()).filter(Boolean).forEach((r, i) => {
      const m = r.match(/^"?(?:(\d{4})[-/.](\d{1,2})|(\d{1,2})[-/.](\d{4}))(?:[-/.]\d{1,2})?"?[\s;,\t]+"?(-?[\d.,]+)"?/), mese = m && +(m[2] || m[3]), v = m && E.numero(/^\d{1,3}(\.\d{3})+$/.test(m[5]) ? m[5].replace(/\./g, "") : m[5]);
      if (!m || mese < 1 || mese > 12 || v === null || v < 0) { if (i || /\d/.test(r)) scartate.push(r); return; }
      const k = `${m[1] || m[4]}-${String(mese).padStart(2, "0")}`; out[k] = (out[k] || 0) + v;
    });
    return { mesi: out, scartate };
  }
  async function confronta() {
    const b = $("confronta-misure"); b.disabled = true;
    try {
      const { mesi, scartate } = leggiMisure($("misure").value), chiavi = Object.keys(mesi).sort();
      $("tabella-misure").replaceChildren(); $("grafico-misure").replaceChildren();
      if (!chiavi.length) throw new Error("nessun mese letto: una riga per mese, per esempio 2025-03;1240");
      if (!F.r) throw new Error("prima calcola la producibilità delle aree");
      if (!st.comune) throw new Error("il comune dell'edificio non è noto");
      const anni = [...new Set(chiavi.map((k) => +k.slice(0, 4)))], attesi = {}, senza = [];
      for (const an of anni) {
        const r = await fetch(`/api/edifici/clima-orario/${st.comune.istat}?anno=${an}`).catch(() => null), d = r && r.ok ? await r.json().catch(() => null) : null;
        if (!d || +d.anno !== an) { senza.push(an); continue; }
        const cl = U.normalizza(d, "reale"), ris = motore().producibilita(cl, F.r.lat, F.r.lon, F.r.aree, opzioni()), T = conTaglio({ ...F.r, clima: cl, ris });
        T.mensile.forEach((v, m) => { attesi[`${an}-${String(m + 1).padStart(2, "0")}`] = v; });
      }
      const buoni = chiavi.filter((k) => attesi[k] > 0);
      if (!buoni.length) throw new Error(`per ${senza.join(", ")} non c'è un anno completo di meteo`);
      const M = somma(buoni.map((k) => mesi[k])), C = somma(buoni.map((k) => attesi[k])), d = (a, c) => 100 * (a - c) / c, seg = (v) => `${v >= 0 ? "+" : "−"}${pct(Math.abs(v), 0)}`;
      U.tabella($("tabella-misure"), [["Mese"], ["Misurati (kWh)", 1], ["Calcolati (kWh)", 1], ["Differenza", 1]], [...buoni.map((k) => ({ celle: [`${MESI[+k.slice(5) - 1]} ${k.slice(0, 4)}`, fmt(mesi[k]), fmt(attesi[k]), seg(d(mesi[k], attesi[k]))] })),
        { classe: "evidenziata", celle: ["Totale", fmt(M), fmt(C), seg(d(M, C))] }], { titolo: "Misurato e calcolato" });
      const per = (o) => Array.from({ length: 12 }, (_, m) => somma(buoni.filter((k) => +k.slice(5) === m + 1).map((k) => o[k])));
      A.G.registra($("grafico-misure"), (dest, mis) => U.barreMesi(dest, mis, { nome: "Misurato e calcolato", unita: "kWh", serie: [{ nome: "misurati", colore: "var(--serie-1)", valori: per(mesi) }, { nome: "calcolati", colore: "var(--serie-3)", valori: per(attesi) }] }), { titolo: "Misurato e calcolato", adatta: true });
      const x = d(M, C), brutti = buoni.filter((k) => Math.abs(d(mesi[k], attesi[k])) > 25).length;
      A.messaggio("messaggio-misure", (Math.abs(x) <= 10 ? `L'impianto produce come il calcolo (${seg(x)}): entro il 10 % la differenza è normale.` : x < 0 ? `L'impianto produce meno del calcolo (${seg(x)}): controlla sporco, guasti, distacchi e ombre che qui mancano, per esempio gli alberi.`
        : `L'impianto produce più del calcolo (${seg(x)}): controlla potenza, aree e perdite scritte sopra.`) + (brutti ? ` In ${fmt(brutti)} ${brutti === 1 ? "mese" : "mesi"} la differenza supera il 25 %.` : "")
        + (senza.length ? ` Senza meteo completo: ${senza.join(", ")}.` : "") + (scartate.length ? ` Righe non lette: ${fmt(scartate.length)}.` : ""));
    } catch (e) { A.messaggio("messaggio-misure", `Confronto non riuscito: ${e.message || e}.`, true); } finally { b.disabled = false; }
  }

  // ------------------------------------------------------------------ passaggio al calcolo in autoconsumo
  function perAutoconsumo() {
    const R = F.r, r1 = (v, d = 1) => Math.round(v * 10 ** d) / 10 ** d;
    return { versione: 1, origine: "fv-producibilita.html", comune: st.comune ? { istat: st.comune.istat, nome: st.comune.nome } : null, lat: r1(R.lat, 6), lon: r1(R.lon, 6),
      modulo: moduloMedio(), perdite: r1(100 * perdite(), 1), meteo: $("meteo").value,
      aree: R.aree.map((a, k) => ({ id: a.id, kwp: r1(a.kwp, 3), inclinazione: a.inclinazione, azimut: ((a.orientamento - 180 + 540) % 360) - 180, ombre: r1(R.ris[k].perdita, 2),
        ombre_mensili: Array.from({ length: 12 }, (_, m) => { const s = (R.ris[k].mensileSenzaOmbre || [])[m]; return s > 0 ? r1(Math.max(0, 100 * (1 - R.ris[k].mensile[m] / s)), 2) : 0; }),
        orizzonti: F.orizzonti.get(a.id).map((x) => x.map((v) => Math.round(v))) })) };
  }
  // gamma (%/°C) e NOCT (°C) usati. Il motore scalda di 10 °C i moduli aderenti, l'altra pagina ha un NOCT solo: passa la
  // media sulla potenza, così il totale è lo stesso
  function moduloMedio() {
    const a = F.r.aree, k = somma(a.map((x) => x.kwp)), ad = somma(a.filter((x) => x.montaggio === "aderente").map((x) => x.kwp));
    return { gamma: num("gamma", -0.29, -1, 0), noct: Math.round(100 * (num("noct", 43, 30, 70) + (k ? motore().NOCT_ADERENTE * ad / k : 0))) / 100 };
  }
  // stesso passaggio nell'indirizzo, che vale anche riaperto più tardi; potenza e posizione solo se l'area è una
  function indirizzoAutoconsumo(p) {
    const q = new URLSearchParams({ da: "aree" }), una = p.aree.length === 1 ? p.aree[0] : null;
    if (p.comune) q.set("istat", p.comune.istat);
    if (una) { q.set("kwp", una.kwp); q.set("incl", una.inclinazione); q.set("az", una.azimut); }
    for (const [k, v] of [["lat", p.lat], ["lon", p.lon], ["perdite", p.perdite], ["gamma", p.modulo.gamma], ["noct", p.modulo.noct]]) q.set(k, v);
    return `fv-autoconsumo.html?${q}`;
  }
  function porta() {
    if (!F.r) return;
    const p = perAutoconsumo();
    try { sessionStorage.setItem("eugenio-fv-aree", JSON.stringify(p)); } catch { A.messaggio("messaggio-fv", "Il browser non permette di passare i dati fra le pagine.", true); return; }
    location.href = indirizzoAutoconsumo(p);
  }

  // ------------------------------------------------------------------ aree nel collegamento
  // un'area = centro (lat, lon), lati (m), direzione del primo lato (°), inclinazione, orientamento, t|a, moduli o «x»; aree separate da «*»
  function scriviAree() {
    return st.aree.map((a) => {
      const r = E.chiudi(a.ring).slice(0, 4), c = [somma(r.map((q) => q[0])) / 4, somma(r.map((q) => q[1])) / 4], [lon, lat] = st.proj.indietro(c), u = [r[1][0] - r[0][0], r[1][1] - r[0][1]];
      const v = [r[3][0] - r[0][0], r[3][1] - r[0][1]], verso = u[0] * v[1] - u[1] * v[0] < 0 ? -1 : 1;
      return [lat.toFixed(6), lon.toFixed(6), Math.hypot(...u).toFixed(1), (verso * Math.hypot(...v)).toFixed(1), (Math.atan2(u[1], u[0]) / GRAD).toFixed(1), Math.round(a.inclinazione), Math.round(a.orientamento), a.montaggio === "telai" ? "t" : "a", Number.isFinite(a.moduli) && a.moduli !== null ? a.moduli : "x"].join("_");
    }).join("*");
  }
  function leggiAree(testo) {
    const out = [];
    for (const x of String(testo).split("*").slice(0, 40)) {
      const p = x.split("_"), v = p.slice(0, 7).map(Number);
      if (p.length !== 9 || !v.every(Number.isFinite) || !/^[ta]$/.test(p[7]) || !(v[2] > 0 && v[2] < 500) || !(Math.abs(v[3]) > 0 && Math.abs(v[3]) < 500)) continue;
      const c = st.proj.avanti([v[1], v[0]]), g = v[4] * GRAD, u = [Math.cos(g) * v[2] / 2, Math.sin(g) * v[2] / 2], w = [-Math.sin(g) * v[3] / 2, Math.cos(g) * v[3] / 2];
      const corpo = st.corpi.find((q) => E.dentroCorpo(c, q));
      if (!corpo) continue;
      const a = { id: A.nomeArea(), corpo: corpo.id, ring: E.chiudi([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([i, j]) => [c[0] + i * u[0] + j * w[0], c[1] + i * u[1] + j * w[1]])), manuale: true, fuori: false,
        inclinazione: Math.min(90, Math.max(0, v[5])), orientamento: ((v[6] % 360) + 360) % 360, montaggio: p[7] === "t" ? "telai" : "aderente", moduli: /^\d+$/.test(p[8]) ? +p[8] : null };
      A.riadattaArea(a); st.aree.push(a); out.push(a);
    }
    return out;
  }

  // ------------------------------------------------------------------ modulo di edificio3d.js
  PAGINE.push({
    collega(api) {
      A = api; ({ E, $, h, fmt } = A); S = A.SOLE; st = A.stato; U = window.EUGENIO_SOLE_PAGINA;
      if (!attiva()) return;
      mostraPerdite(); tabellaAree($("tabella-fv"));
      $("aree-tutte").addEventListener("click", areeTutte);
      $("porta-autoconsumo").addEventListener("click", porta); $("csv-ore").addEventListener("click", csvOre); $("confronta-misure").addEventListener("click", confronta);
      $("file-misure").addEventListener("change", async (e) => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; if (f.size > 1e6) { A.messaggio("messaggio-misure", "File troppo grande: serve una riga per mese.", true); return; } $("misure").value = await f.text(); confronta(); });
      // un'opzione cambiata: i risultati di prima si tolgono, e se c'erano si rifanno
      const rifai = () => { const c = !!F.r; mostraPerdite(); A.svuotaRisultati(); A.tabellaFv(); if (c && st.aree.length) calcola(); };
      [...VOCI.map((k) => `perdita-${k}`), "gamma", "noct", "albedo-fv", "meteo"].forEach((id) => $(id).addEventListener("change", rifai));
      $("inverter-kw").addEventListener("change", () => { if (F.r) mostra(); else cavo(); });
      ["voc", "vmp", "beta-voc", "serie", "vdc-max", "mppt-min", "mppt-max", "t-minima"].forEach((id) => $(id).addEventListener("change", stringhe));
      ["cavo-m", "cavo-mm2", "cavo-tipo", "cavo-fasi", "cavo-cosfi"].forEach((id) => $(id).addEventListener("change", cavo));
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["aree"], pronto: () => st.pronto,
        leggi: () => (st.pronto ? { aree: st.in3d && st.aree.length ? scriviAree() : null } : null),
        applica: async (p) => { if (!p.get("aree") || !st.proj || !st.corpi.length) return; const l = leggiAree(p.get("aree")); if (!l.length) return;
          A.svuotaRisultati(); A.tabellaFv(); A.ridisegna();
          if (l.some((a) => a.montaggio === "aderente" && !a.falda && a.inclinazione >= 5)) A.messaggio("messaggio-aree", "In questo browser il tetto risulta piano sotto un'area inclinata: chi ha fatto il collegamento l'aveva corretto. Correggilo anche qui, o le ombre saranno diverse.", true); } });
      window.EUGENIO_FV_PAGINA = { F, calcola, calcolaStringa, calcolaCavo, leggiMisure, perAutoconsumo, indirizzoAutoconsumo, scriviAree, leggiAree, perdite, areeTutte };
    },
    tabellaFv(t) { if (!attiva()) return undefined; tabellaAree(t); if (window.EUGENIO_COLLEGAMENTO && st.pronto) window.EUGENIO_COLLEGAMENTO.aggiorna(); return true; },
    calcolaFv() { if (!attiva()) return undefined; calcola(); return true; },
    perditePvgis: () => (attiva() ? Math.round(1000 * perdite()) / 10 : undefined),
    // PVGIS ha coefficienti diversi per i moduli recenti (γ ≥ −0,32 %/°C), come il motore di EuGEnio
    tecnologiaPvgis: () => (attiva() && num("gamma", -0.29, -1, 0) >= -0.32 ? "crystSi2025" : undefined),
    svuota() { if (!attiva()) return; F.r = null; mostra(); A.messaggio("messaggio-fv", ""); $("tabella-misure").replaceChildren(); $("grafico-misure").replaceChildren(); A.messaggio("messaggio-misure", ""); stringhe(); cavo(); },
    scelto() {
      if (!attiva()) return;
      A.tabellaFv();
      if (location.hash === "#passo-pvgis") A.messaggio("messaggio-pvgis", "Prima metti le aree sui tetti e calcola la producibilità: il confronto è l'ultimo passo.");
    },
    report(r) {
      if (!attiva() || !F.r || !r.fv) return;
      const R = F.r, T = R.impianto;
      r.fv.anno_clima = R.clima.sintetico ? null : R.clima.nome;
      r.fv.totale_kwh = T.netto;
      r.fv_impianto = { kwp: T.kwp, netto: T.netto, resa: T.netto / T.kwp, inverter: T.pn, tagliata: T.tagliata, mensile: T.mensile, sud: R.sud.kwh, taglio: R.taglio.map((x) => [x.k, x.v]),
        perdite: Object.fromEntries(VOCI.map((k) => [k, num(`perdita-${k}`, 0, 0, 95)])), perdite_totali: 100 * perdite(), aree: R.aree.map((a, k) => ({ id: a.id, kwp: a.kwp, resa: R.ris[k].kwh / a.kwp, pr: 100 * pr(R.ris[k], a.kwp), montaggio: a.montaggio, mensile: R.ris[k].mensile })),
        stringa: F.stringa ? { serie: F.stringa.serie, vuoto: F.stringa.vuoto, fredda: F.stringa.fredda, calda: F.stringa.calda, vdc: F.stringa.vdc, min: F.stringa.min, max: F.stringa.max, tmin: F.stringa.tmin, tcalda: F.stringa.tcalda, ok: F.stringa.ok } : null,
        cavo: F.cavo ? { caduta: F.cavo.caduta, anno: F.cavo.anno, corrente: F.cavo.I } : null };
    },
  });
})();
