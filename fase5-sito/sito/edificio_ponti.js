"use strict";
// Ponti termici a metri: lunghezze dalla sagoma, coefficienti dell'utente o di legge, risultato nel campo «Ponti termici (W/K)» (02/01/2027).
// Calcoli puri (window.EUGENIO_PONTI, anche require in node) più il riquadro nel passo «Com'è fatto l'edificio» delle pagine di energia.
//
// Superfici ESTERNE, come quelle di EuGEnio: per questo l'angolo sporgente ha un ψ negativo (le due pareti lo contano già due volte).
// ψ in W/mK e fattore di temperatura in superficie f (0 = come fuori, 1 = come dentro; resistenza interna 0,25 m²K/W), da:
//  - DM: DM 28/10/2025, All. 1, App. B, tabella 6 (isolante interno, valori «est») e righe leggibili della tabella 5 (isolante esterno);
//  - calcolo di EuGEnio alle differenze finite su nodi tipici (maglia di 2 cm), rifatto in tests/test_ponti_termici.py: muro di 30 cm,
//    solaio di 24 cm (λ 1,0) con cordolo di calcestruzzo (λ 2,0), 12 cm di isolante fuori, 8 dentro o nell'intercapedine.
// Sono valori di orientamento: quelli del progetto o di un programma agli elementi finiti valgono di più.
(function (radice) {
  const fin = (x) => typeof x === "number" && Number.isFinite(x);
  const FAMIGLIE = {
    angolo: "Angoli sporgenti", rientrante: "Angoli rientranti", solaio: "Bordo dei solai intermedi", balcone: "Balconi attaccati al solaio", tetto: "Bordo del tetto o dell'ultimo solaio", terra: "Bordo del pavimento",
    davanzale: "Davanzali", spalla: "Spalle delle finestre", architrave: "Architravi delle finestre" };
  const ISOLAMENTO = { nessuno: "nessuno", esterno: "cappotto esterno", interno: "isolante interno", intercapedine: "isolante nell'intercapedine" };
  const FONTE_DM = "DM 28/10/2025, App. B", FONTE_EU = "calcolo di EuGEnio";
  // muro senza isolante: dipende dalla trasmittanza della parete
  const U0 = [0.49, 0.73, 1.09, 1.49, 1.99];
  const SENZA = {
    angolo: [[-0.22, -0.33, -0.50, -0.70, -0.95], [0.79, 0.72, 0.63, 0.55, 0.47]], rientrante: [[0.08, 0.13, 0.20, 0.28, 0.39], [0.88, 0.83, 0.76, 0.68, 0.60]],
    solaio: [[0.65, 0.60, 0.51, 0.41, 0.27], [0.62, 0.62, 0.62, 0.60, 0.56]], balcone: [[0.63, 0.58, 0.49, 0.38, 0.25], [0.62, 0.63, 0.63, 0.61, 0.56]],
    tetto: [[-0.29, -0.33, -0.40, -0.48, -0.60], [0.38, 0.39, 0.40, 0.40, 0.37]], tettoIso: [[0.23, 0.15, 0.03, -0.12, -0.31], [0.51, 0.51, 0.52, 0.50, 0.47]],
    davanzale: [[0.17, 0.20, 0.23, 0.25, 0.27], [0.45, 0.47, 0.46, 0.43, 0.41]], spalla: [[0.04, 0.06, 0.09, 0.12, 0.16], [0.60, 0.60, 0.60, 0.57, 0.51]], architrave: [[0.93, 0.87, 0.79, 0.68, 0.56], [0.40, 0.40, 0.40, 0.40, 0.40]] };
  // con isolante: [ψ, f]; «Risvolto»: 4 cm di isolante fino al telaio della finestra
  const CON = {
    esterno: { angolo: [-0.08, 0.88], rientrante: [0.02, 0.94], solaio: [0.01, 0.94], balcone: [0.72, 0.75], tetto: [-0.22, 0.45], tettoIso: [-0.06, 0.85], davanzale: [0.46, 0.49], spalla: [0.28, 0.60], architrave: [0.78, 0.54], davanzaleRisvolto: [0.15, 0.62], spallaRisvolto: [0.12, 0.61], architraveRisvolto: [0.21, 0.63] },
    interno: { angolo: [-0.22, 0.87], rientrante: [0.14, 0.92], solaio: [0.62, 0.59], balcone: [0.61, 0.59], tetto: [-0.47, 0.34], tettoIso: [0.20, 0.49], davanzale: [0.32, 0.38], spalla: [0.22, 0.52], architrave: [0.55, 0.27], davanzaleRisvolto: [0.13, 0.41], spallaRisvolto: [0.09, 0.49], architraveRisvolto: [0.16, 0.40] },
    intercapedine: { angolo: [-0.15, 0.85], rientrante: [0.09, 0.91], solaio: [0.83, 0.66], balcone: [0.81, 0.67], tetto: [-0.12, 0.43], tettoIso: [0.38, 0.56], davanzale: [0.31, 0.48], spalla: [0.01, 0.60], architrave: [1.03, 0.42] } };
  // DM 28/10/2025: zone A-B, C, D, E, F. Le altre righe della tabella 5 e tutta la 7 non sono leggibili nel testo consultato: lì vale il calcolo
  const DM = {
    interno: { angolo: [-0.28, -0.27, -0.25, -0.24, -0.23], rientrante: [0.28, 0.25, 0.23, 0.22, 0.20], solaio: [0.46, 0.48, 0.49, 0.49, 0.49], balcone: [0.47, 0.49, 0.51, 0.52, 0.53], tettoIso: [-0.29, -0.28, -0.25, -0.24, -0.23],
      davanzale: [0.32, 0.32, 0.32, 0.32, 0.32], spalla: [0.09, 0.09, 0.09, 0.09, 0.09], architrave: [0.15, 0.13, 0.15, 0.16, 0.14] },
    esterno: { rientrante: [0.06, 0.05, 0.05, 0.04, 0.04], davanzale: [0.39, 0.40, 0.42, 0.42, 0.43], spalla: [0.22, 0.23, 0.24, 0.25, 0.26], architrave: [0.35, 0.36, 0.38, 0.39, 0.39] } };
  const ZONE = { A: 0, B: 0, C: 1, D: 2, E: 3, F: 4 };
  const interpola = (v, U) => { if (U <= U0[0]) return v[0]; for (let k = 1; k < U0.length; k++) if (U <= U0[k]) return v[k - 1] + (v[k] - v[k - 1]) * (U - U0[k - 1]) / (U0[k] - U0[k - 1]); return v[v.length - 1]; };
  const automatico = (U) => (U <= 0.45 ? "esterno" : "nessuno");         // una parete già buona si suppone con il cappotto: scelta di EuGEnio

  // s: { isolamento, U (parete), Utetto, zona, risvolto, sotto } → { psi, f, fonte }
  function nodo(fam, s) {
    const iso = CON[s.isolamento] ? s.isolamento : "nessuno";
    if (fam === "terra") {                                                  // verso il terreno il bordo è già nella resistenza del terreno
      const t = nodo("tetto", { ...s, Utetto: 9 }), k = s.sotto === "portico" ? 1 : s.sotto && s.sotto !== "terreno" ? 0.5 : 0;
      return { psi: k ? k * t.psi : 0, f: k ? 1 - (1 - t.f) * k : null, fonte: k ? FONTE_EU : "già nel calcolo del terreno" };
    }
    const chiave = fam === "tetto" && fin(s.Utetto) && s.Utetto < 0.6 ? "tettoIso" : fam;
    if (iso === "nessuno") return { psi: interpola(SENZA[chiave][0], s.U), f: interpola(SENZA[chiave][1], s.U), fonte: FONTE_EU };
    const r = s.risvolto && CON[iso][`${chiave}Risvolto`], [psi, f] = r || CON[iso][chiave], dm = !r && DM[iso] && DM[iso][chiave];
    return dm ? { psi: dm[ZONE[s.zona] ?? 3], f, fonte: FONTE_DM } : { psi, f, fonte: FONTE_EU };
  }

  // ---- lunghezze
  // spigoli verticali: due lati consecutivi della stessa sagoma, tutti e due liberi, che girano di più di 30°. parti: EUGENIO_EDIFICI.partiFacciate
  function spigoli(corpi, parti) {
    const out = { sporgenti: 0, rientranti: 0 };
    for (const c of corpi) {
      const lati = new Map();
      for (const p of parti) if (p.corpo === c.id) { if (!lati.has(p.lato)) lati.set(p.lato, { azimut: p.azimut, pezzi: new Map() }); const l = lati.get(p.lato); l.pezzi.set(p.segmento, [...(l.pezzi.get(p.segmento) || []), p]); }
      const alto = (pz) => (pz || []).reduce((a, p) => a + p.z[1] - p.z[0], 0), vicino = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.35;
      const L = [...lati.values()].map((l) => { const k = [...l.pezzi.keys()].sort((a, b) => a - b); return { azimut: l.azimut, da: l.pezzi.get(k[0]), a: l.pezzi.get(k[k.length - 1]) }; });
      const antiorario = c.ring.reduce((a, p, i) => { const q = c.ring[(i + 1) % c.ring.length]; return a + p[0] * q[1] - q[0] * p[1]; }, 0) > 0;
      L.forEach((l) => {
        const m = L.find((x) => x !== l && vicino(l.a[0].estremi[1], x.da[0].estremi[0]));      // il lato che comincia dove questo finisce
        if (!m) return;
        let d = ((m.azimut - l.azimut + 540) % 360) - 180; if (antiorario) d = -d;      // in senso antiorario l'azimut della parete cala girando un angolo sporgente
        const h = Math.min(alto(l.a), alto(m.da));
        if (d > 30) out.sporgenti += h; else if (d < -30) out.rientranti += h;
      });
    }
    return out;
  }
  // o: { facciate (m² sotto la gronda), interpiano, perimetro, spigoli, vetrata (m²), finLarghezza, finAltezza, balconi (m) }
  function lunghezze(o) {
    const n = o.vetrata > 0 ? o.vetrata / (o.finLarghezza * o.finAltezza) : 0, bal = Math.max(0, o.balconi || 0), solai = Math.max(0, o.facciate / o.interpiano - o.perimetro);
    return { angolo: o.spigoli.sporgenti, rientrante: o.spigoli.rientranti, solaio: Math.max(0, solai - bal), balcone: bal, tetto: o.perimetro, terra: o.perimetro, davanzale: n * o.finLarghezza, spalla: 2 * n * o.finAltezza, architrave: n * o.finLarghezza };
  }
  // scritti: { famiglia: { L, psi } } dell'utente, al posto di quelli proposti
  function conto(L, stato, scritti = {}) {
    const righe = Object.keys(FAMIGLIE).map((k) => { const y = scritti[k] || {}, n = nodo(k, stato), l = fin(y.L) ? y.L : L[k] || 0, psi = fin(y.psi) ? y.psi : n.psi; return { id: k, nome: FAMIGLIE[k], L: l, psi, wk: l * psi, f: n.f, fonte: fin(y.psi) ? "scritto da te" : n.fonte, lunghezza: fin(y.L) ? "scritta da te" : "dalla sagoma" }; });
    return { righe, totale: righe.reduce((a, r) => a + r.wk, 0) };
  }

  // ------------------------------------------------------------------ riquadro nella pagina
  let api = null, C = null;
  const S = { scritti: {}, ultimo: null };
  const statoOggi = (inv, ed) => ({ isolamento: C.sceltoIn("ponti-isolamento") || automatico(inv.U.parete), U: inv.U.parete, Utetto: inv.U.tetto, zona: C.zonaClimatica(), risvolto: C.acceso("ponti-risvolto"), sotto: ed.sotto });
  function misure() {
    const { st, E } = api, g = st.geometria;
    if (!g || !st.corpi.length) return null;
    const ed = C.edificio(C.M.base || { areaT: g.superficie_tetti }), q = ed.quota || 1, freddo = ed.sopra !== "riscaldato", F = ed.F;      // tutto l'edificio: la quota riscaldata si applica dopo
    const sett = Object.values(ed.superfici), timpani = freddo ? 0 : g.pareti_sopra_gronda || 0, facciate = sett.reduce((a, s) => a + s.lorda, 0) / q - timpani, vetrata = sett.reduce((a, s) => a + s.vetrata, 0) / q;
    const sp = spigoli(st.corpi, F.parti), k = Math.min(1, facciate / Math.max(1e-9, F.parti.reduce((a, p) => a + p.area, 0)));             // piani bassi non riscaldati
    const v = (id, b) => { const x = C.num(id); return x > 0 ? x : b; };
    return { ed, L: lunghezze({ facciate, interpiano: C.interpiano(), perimetro: g.perimetro_esposto || 0, spigoli: { sporgenti: sp.sporgenti * k, rientranti: sp.rientranti * k }, vetrata, finLarghezza: v("fin-larghezza", 1.2), finAltezza: v("fin-altezza", 1.5), balconi: C.val("ponti-balconi", 0) }) };
  }
  function oggi() {
    const inv = C.involucro(), m = misure();
    return inv && m ? { ...conto(m.L, statoOggi(inv, m.ed), S.scritti), L: m.L, ed: m.ed, inv } : null;
  }
  const tondo = (v) => Math.round(Math.max(0, v) * 10) / 10;
  // i ponti a metri sono in uso se il campo W/K contiene proprio il totale calcolato adesso
  function inUso() { const w = C && C.num("ponti-wk"); if (w === null || w === undefined) return null; const r = oggi(); return r && Math.abs(tondo(r.totale) - w) < 0.051 ? r : null; }
  // W/K dopo i lavori, con i ψ dell'isolante nuovo; i ψ scritti a mano valgono solo per oggi
  function dopo(inv2, posa, quota = 1, risvolto = true) {
    const r = inUso();
    if (!r) return null;
    const s = { ...statoOggi(r.inv, r.ed), U: inv2.U.parete, Utetto: inv2.U.tetto }, scritti = Object.fromEntries(Object.entries(S.scritti).map(([k, y]) => [k, posa ? { L: y.L } : y]));
    return Math.max(0, conto(r.L, posa ? { ...s, isolamento: posa, risvolto } : { ...s, U: r.inv.U.parete }, scritti).totale) * quota;
  }
  function disegna() {
    const { $, h, fmt, SP } = api, box = $("tabella-ponti"), r = oggi();
    if (!box) return;
    if (!r) { box.replaceChildren(h("p", "aiuto", "Prima scegli un edificio, premi «Genera il 3D» e scegli l'epoca.")); S.ultimo = null; return; }
    S.ultimo = r;
    const campo = (x, k, base, dec, nome) => {
      const i = h("input"), y = S.scritti[x.id] || {}; Object.assign(i, { type: "number", step: "any", value: fin(y[k]) ? y[k] : "", placeholder: fmt(base, dec) }); i.className = "campo-stretto"; if (k === "L") i.min = 0; i.setAttribute("aria-label", `${x.nome}: ${nome}`);
      i.addEventListener("change", () => { const v = api.E.numero(i.value); S.scritti[x.id] = { ...S.scritti[x.id] }; if (v === null) delete S.scritti[x.id][k]; else S.scritti[x.id][k] = v; if (!Object.keys(S.scritti[x.id]).length) delete S.scritti[x.id]; disegna(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); });
      return i;
    };
    const fuoco = document.activeElement && box.contains(document.activeElement) ? document.activeElement.getAttribute("aria-label") : null;
    SP.tabella(box, [["Dove"], ["Metri", 1], ["ψ W/mK", 1], ["W/K", 1], ["Da dove viene ψ", 0, 1]], [...r.righe.map((x) => ({ celle: [x.nome, campo(x, "L", x.L, 0, "lunghezza in metri"), campo(x, "psi", x.psi, 2, "coefficiente ψ in W/mK"), fmt(x.wk, 1), x.fonte] })), { classe: "totale", celle: ["totale", "", "", fmt(r.totale, 1), ""] }], { titolo: "Ponti termici a metri" });
    if (fuoco) { const i = [...box.querySelectorAll("input")].find((e) => e.getAttribute("aria-label") === fuoco); if (i) i.focus(); }
    const b = h("button", "bottone secondario", `Usa ${fmt(tondo(r.totale), 1)} W/K nel calcolo`); b.type = "button";
    b.addEventListener("click", () => { C.scrivi("ponti-wk", tondo(r.totale)); nota(); });
    const Ap = Object.values(r.ed.superfici).reduce((a, s) => a + s.opaca, 0) / (r.ed.quota || 1), quota = r.totale / Math.max(1, Ap * r.inv.U.parete);
    box.append(h("p", "aiuto", `Isolamento delle pareti considerato oggi: ${ISOLAMENTO[statoOggi(r.inv, r.ed).isolamento]}. Il totale vale ${fmt(100 * quota, 0)} % della dispersione delle pareti.${r.totale < 0 ? " È negativo perché le superfici esterne contano due volte gli angoli: nel calcolo vale zero." : ""}`), b, h("p", "aiuto"));
    box.lastChild.id = "nota-ponti"; nota();
  }
  function nota() { const n = api.$("nota-ponti"); if (n) n.textContent = inUso() ? "Questo totale è in uso. Se cambi sagoma, finestre o isolamento, premi di nuovo." : C.scritto("ponti-wk") ? "Nel campo «Ponti termici (W/K)» ora c'è un altro numero." : "Ora il calcolo usa la percentuale."; }
  function testo() {                                                       // riga per il report
    const r = inUso(), f = (v, d) => api.fmt(v, d);
    return r ? `Ponti termici a metri: ${r.righe.filter((x) => x.L > 0 && x.psi).map((x) => `${x.nome.toLowerCase()} ${f(x.L, 0)} m × ${f(x.psi, 2)} (${x.fonte})`).join("; ")}.` : null;
  }
  function collega(x, comune) {
    api = x; C = comune; const { $ } = api;
    if (!$("calcola-ponti")) return;
    $("calcola-ponti").addEventListener("click", disegna);
    for (const id of ["ponti-isolamento", "ponti-risvolto", "ponti-balconi"]) $(id).addEventListener("change", () => { if (S.ultimo) disegna(); });
    C.avvisa(() => (S.ultimo && C.scritto("ponti-wk") && !inUso() && S.usati ? [{ tipo: "scelta", testo: "I ponti termici a metri non corrispondono più all'edificio: rifai il conto in «Ponti termici a metri»." }] : (S.usati = !!inUso(), [])));
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["ponti_metri"],
      leggi: () => ({ ponti_metri: Object.entries(S.scritti).map(([k, y]) => `${k}*${fin(y.L) ? y.L : ""}*${fin(y.psi) ? y.psi : ""}`).join("_") || null }),
      applica: async (p) => { (p.get("ponti_metri") || "").split("_").forEach((t) => { const [k, L, psi] = t.split("*"), n = (v) => (v !== undefined && v !== "" && Number.isFinite(+v) ? +v : null); if (!FAMIGLIE[k]) return; const y = {}; if (n(L) !== null && +L >= 0) y.L = +L; if (n(psi) !== null && Math.abs(+psi) <= 5) y.psi = +psi; if (Object.keys(y).length) S.scritti[k] = y; }); } });
  }

  const X = { FAMIGLIE, ISOLAMENTO, U0, SENZA, CON, DM, nodo, spigoli, lunghezze, conto, automatico, collega, oggi, inUso, dopo, testo };
  radice.EUGENIO_PONTI = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
