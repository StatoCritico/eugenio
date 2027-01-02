"use strict";
// Finestre delle pagine di Edifici (02/01/2027): ombra di sporti, balconi, logge, spalle e tende sulle sole finestre, schermature lato per
// lato ed elenco delle finestre una per una. Sopra i calcoli puri, provati con node; sotto i campi del passo «Facciate e finestre».
// Ganci usati da edificio_pagine.js: vetri, suInvolucro, misure, quote, aggiorna, lasciaElenco, testi, collega. Formule in FORMULE_EDIFICI.md.
(function (radice) {
  const GRAD = Math.PI / 180, SETT = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"], fin = (x) => typeof x === "number" && Number.isFinite(x);

  // ================================================================== ombra geometrica
  // Finestra larga w e alta h sul piano del vetro: x da sinistra a destra (guardando da fuori verso il vetro il sole a destra ha γ > 0 visto da
  // dentro), z dal davanzale, y verso fuori. Il raggio dal punto (x, 0, z) al sole passa per (x + y·tan γ, y, z + y·tan Ω),
  // tan Ω = tan(altezza)/cos γ, con γ azimut del sole rispetto alla normale della facciata.
  // o: { sporto, sopra, oltre (null = continuo), spalle, dist, rientro, tenda, incl (gradi) }, misure in metri.
  // → { dura: quota in ombra piena, telo: quota in ombra della sola tenda }. Esatta in verticale, 24 colonne in orizzontale.
  const COLONNE = 24;
  function unione(l) {
    let tot = 0, fine = -Infinity;
    l.sort((a, b) => a[0] - b[0]);
    for (const [a, b] of l) { if (b <= fine) continue; tot += b - Math.max(a, fine); fine = b; }
    return tot;
  }
  function ombra({ w, h }, o, gamma, altezza) {
    const c = Math.cos(gamma * GRAD);
    if (!(altezza > 0) || c <= 1e-6) return { dura: 0, telo: 0 };
    const t = Math.tan(gamma * GRAD), tp = Math.tan(Math.min(89.9, altezza) * GRAD) / c, R = o.rientro || 0, zt = h + (o.sopra || 0), lato = fin(o.oltre) ? o.oltre : 1e6;
    let dura = 0, tutta = 0;
    for (let j = 0; j < COLONNE; j++) {
      const x = w * (j + 0.5) / COLONNE, l = [], tenda = [];
      // piano orizzontale o inclinato verso il basso, da y0 a y1, largo da xa a xb
      const piano = (dove, z0, y0, y1, xa, xb, pend) => {
        const limite = t > 1e-9 ? (xb - x) / t : t < -1e-9 ? (xa - x) / t : Infinity, ye = Math.min(y1, limite);
        if (!(ye > y0)) return;
        const su = Math.min(h, z0 - y0 * tp), giu = Math.max(0, z0 - (ye - y0) * pend - ye * tp);
        if (su > giu) dove.push([giu, su]);
      };
      // spalla verticale a distanza d dal vetro, da y0 a y1, alta fino a z1
      const spalla = (d, y0, y1, z1) => {
        if (Math.abs(t) < 1e-9) return;
        const y = (t > 0 ? w - x + d : x + d) / Math.abs(t);
        if (y >= y0 && y <= y1) { const su = Math.min(h, z1 - y * tp); if (su > 0) l.push([0, su]); }
      };
      if (R > 0) { piano(l, h, 0, R, 0, w, 0); spalla(0, 0, R, h); }
      if (o.sporto > 0) piano(l, zt, R, R + o.sporto, -lato, w + lato, 0);
      if (o.spalle > 0) spalla(fin(o.dist) ? o.dist : 0, R, R + o.spalle, zt);
      if (o.tenda > 0) piano(tenda, zt, R, R + o.tenda, -lato, w + lato, Math.tan((o.incl || 0) * GRAD));
      const d = unione(l); dura += d; tutta += tenda.length ? unione([...l, ...tenda]) : d;
    }
    return { dura: dura / COLONNE / h, telo: (tutta - dura) / COLONNE / h };
  }
  const altezzaOrizzonte = (p, az) => { const n = p.length, f = ((az % 360) + 360) % 360 / 360 * n, i = Math.floor(f) % n, t = f - Math.floor(f); return p[i] * (1 - t) + p[(i + 1) % n] * t; };
  // cielo che la finestra vede con gli aggetti, rispetto a quello che vedrebbe senza (1 = nessuna riduzione): cielo uniforme, a celle di 5°,
  // solo la parte sopra gli ostacoli lontani (orizzonti). passa: quota che attraversa la tenda
  function cielo(f, o, azimut = 0, orizzonti = [], passa = 0) {
    const P = 5; let tot = 0, v = 0;
    for (let g = -90 + P / 2; g < 90; g += P) {
      const oz = orizzonti.map((p) => altezzaOrizzonte(p, azimut + g));
      for (let a = P / 2; a < 90; a += P) {
        const libero = oz.length ? oz.reduce((s, x) => s + (a > x ? 1 : 0), 0) / oz.length : 1, peso = Math.cos(g * GRAD) * Math.cos(a * GRAD) ** 2 * libero;
        if (!peso) continue;
        const q = ombra(f, o, g, a); tot += peso; v += peso * (1 - q.dura - q.telo * (1 - passa));
      }
    }
    return tot > 0 ? v / tot : 1;
  }
  const BASI = { sporto: 0, sopra: 0.3, oltre: null, spalle: 0, dist: 0.2, rientro: 0, tenda: 0, incl: 20, passa: 0.15, quando: "estate", quota: 1 };
  const attiva = (o) => o.rientro > 0 || (o.quota > 0 && (o.sporto > 0 || o.spalle > 0 || o.tenda > 0));
  const ESTATE = [4, 8];                                     // tenda aperta «solo d'estate»: da maggio a settembre
  // sole sul vetro di un lato, ora per ora. s: { totale, diretta, riflessa } (W/m²), sole: { azimut[], altezza[] }, mesi: mese di ogni ora,
  // finestre: [{ w, h, peso }]. La quota in ombra toglie la diretta (con l'alone del sole), il cielo coperto riduce la diffusa; il riflesso del suolo resta.
  function soleVetri(s, sole, mesi, azimut, orizzonti, finestre, o) {
    const n = s.totale.length, out = new Float32Array(n), pesi = finestre.reduce((a, f) => a + f.peso, 0) || 1, base = { ...BASI, sporto: 0, spalle: 0, tenda: 0, rientro: o.rientro }, q = Math.max(0, Math.min(1, o.quota));
    const conTenda = (m) => o.tenda > 0 && (o.quando === "sempre" || (m >= ESTATE[0] && m <= ESTATE[1])), senza = { ...o, tenda: 0 };
    const gruppi = finestre.map((f) => ({ f, p: f.peso / pesi, F0: cielo(f, base, azimut, orizzonti), F1: cielo(f, senza, azimut, orizzonti), F2: o.tenda > 0 ? cielo(f, o, azimut, orizzonti, o.passa) : 1 }));
    for (let i = 0; i < n; i++) {
      if (!(s.totale[i] > 0)) continue;
      const d = s.diretta[i], r = s.riflessa[i], dif = Math.max(0, s.totale[i] - d - r), t = conTenda(mesi[i]), g = ((sole.azimut[i] - azimut + 540) % 360) - 180;
      let v = r;
      for (const y of gruppi) {
        let b0 = 1, b1 = 1;
        if (d > 0) { const a = ombra(y.f, t ? o : senza, g, sole.altezza[i]); b1 = 1 - a.dura - a.telo * (1 - o.passa); b0 = o.rientro > 0 ? 1 - ombra(y.f, base, g, sole.altezza[i]).dura : 1; }
        v += y.p * (d * (q * b1 + (1 - q) * b0) + dif * (q * (t ? y.F2 : y.F1) + (1 - q) * y.F0));
      }
      out[i] = v;
    }
    return out;
  }

  // ================================================================== schermature
  // quota del sole che passa quando sono chiuse, rispetto al solo vetro: valori di partenza scelti da EuGEnio, non di un prodotto
  const SCHERMI = {
    no: { nome: "nessuna", passa: 1 }, ti: { nome: "tenda interna", passa: 0.75 }, vi: { nome: "veneziana interna chiara", passa: 0.6 }, vc: { nome: "veneziana dentro il vetro", passa: 0.45 },
    te: { nome: "tenda esterna a caduta", passa: 0.3 }, fr: { nome: "frangisole o veneziana esterna", passa: 0.25 }, pe: { nome: "persiane", passa: 0.25 }, ta: { nome: "tapparelle", passa: 0.2 }, al: { nome: "altro", passa: null } };
  const LIMITE = { gtot: 0.35, da: 90, a: 270, fonte: "DM 28/10/2025, Allegato 1, paragrafo 5.2, comma 1, lettera d, e Appendice B, tabella 8",
    url: "https://prod-energia.regione.fvg.it/export/sites/energia/documents/DM-28-ottobre-2025.pdf" };
  const richiesto = (azimut, uso) => uso !== "capannone" && azimut >= LIMITE.da - 0.5 && azimut <= LIMITE.a + 0.5;

  // ================================================================== elenco delle finestre
  // riga: { piano, lato, l, h, n, U, g, schermo (chiave di SCHERMI o "") }; U e g null = quelli dell'edificio
  const area = (r) => (r.l > 0 && r.h > 0 && r.n > 0 && SETT.includes(r.lato) ? r.l * r.h * r.n : 0);
  function somme(righe) {
    const o = {};
    for (const r of righe) { const a = area(r); if (!a) continue; const x = (o[r.lato] = o[r.lato] || { area: 0, n: 0, l: 0, h: 0, misure: [] }); x.area += a; x.n += r.n; x.l += r.l * r.n; x.h += r.h * r.n;
      const m = x.misure.find((y) => y.w === r.l && y.h === r.h); if (m) m.peso += a; else x.misure.push({ w: r.l, h: r.h, peso: a }); }
    for (const x of Object.values(o)) { x.l /= x.n; x.h /= x.n; }
    return o;
  }
  // U e g medi pesati sull'area (i lati senza righe tengono i valori dell'edificio) e schermature medie per lato, pesate su area per g
  function medie(righe, inv, areeAltre = {}) {
    let A = 0, UA = 0, gA = 0; const per = {}, di = (s) => { const v = inv.schermo && typeof inv.schermo === "object" ? inv.schermo[s] : inv.schermo; return fin(v) ? v : 0.5; };
    for (const r of righe) {
      const a = area(r); if (!a) continue;
      const U = r.U > 0 ? r.U : inv.U.finestra, g = r.g > 0 ? r.g : inv.g, t = SCHERMI[r.schermo], k = t && fin(t.passa) ? t.passa : di(r.lato), p = (per[r.lato] = per[r.lato] || [0, 0]);
      A += a; UA += a * U; gA += a * g; p[0] += a * g; p[1] += a * g * k;
    }
    for (const [s, a] of Object.entries(areeAltre)) if (!per[s] && a > 0) { A += a; UA += a * inv.U.finestra; gA += a * inv.g; }
    return { U: A ? UA / A : inv.U.finestra, g: A ? gA / A : inv.g, schermo: Object.fromEntries(SETT.map((s) => [s, per[s] && per[s][0] > 0 ? per[s][1] / per[s][0] : di(s)])) };
  }
  // CSV: piano;lato;larghezza_m;altezza_m;numero;U;g;schermo, con la virgola o il punto nei decimali
  const COLONNE_CSV = ["piano", "lato", "larghezza_m", "altezza_m", "numero", "U_W_m2K", "g", "schermo"];
  const NOMI = { N: "nord", NE: "nord-est", E: "est", SE: "sud-est", S: "sud", SO: "sud-ovest", O: "ovest", NO: "nord-ovest" };
  function leggiLato(t) {
    const x = String(t || "").trim().toLowerCase().replace(/[\s_]+/g, "-"), k = x.toUpperCase().replace(/W/g, "O");
    return SETT.includes(k) ? k : SETT.find((s) => NOMI[s] === x || NOMI[s].replace("-", "") === x) || null;
  }
  const leggiNumero = (t) => { const x = String(t ?? "").trim(); if (!x) return null; const v = +x.replace(",", "."); return Number.isFinite(v) ? v : null; };
  function leggiCsv(testo) {
    const righe = String(testo).replace(/^\uFEFF/, "").split(/\r?\n/).filter((r) => r.trim()), errori = [], out = [];
    if (!righe.length) return { righe: out, errori: ["il file è vuoto"] };
    const sep = [";", "\t", ","].find((s) => righe[0].split(s).length >= 4) || ";", celle = (r) => r.split(sep).map((c) => c.trim().replace(/^"(.*)"$/, "$1"));
    const testa = celle(righe[0]).map((c) => c.toLowerCase()), trova = (...i) => testa.findIndex((c) => i.some((y) => c.startsWith(y)));
    const K = { piano: trova("piano"), lato: trova("lato", "facciata", "orientamento"), l: trova("largh"), h: trova("altez"), n: trova("numer", "quant"), U: trova("u_", "u (", "trasmitt"), g: trova("g", "fattore"), s: trova("scherm") };
    if (K.U < 0) K.U = testa.indexOf("u");
    if (K.lato < 0 || K.l < 0 || K.h < 0) return { righe: out, errori: ["servono almeno le colonne lato, larghezza_m e altezza_m"] };
    righe.slice(1, 501).forEach((r, i) => {
      if (/^"?fonte:/i.test(r.trim())) return;
      const c = celle(r), v = (k) => (K[k] < 0 ? null : leggiNumero(c[K[k]])), lato = leggiLato(c[K.lato]), t = K.s < 0 ? "" : (c[K.s] || "").toLowerCase();
      const x = pulisci({ piano: v("piano") ?? 0, lato, l: v("l"), h: v("h"), n: v("n") ?? 1, U: v("U"), g: v("g"), schermo: SCHERMI[t] ? t : Object.keys(SCHERMI).find((k) => SCHERMI[k].nome === t) || "" });
      if (x) out.push(x); else errori.push(`riga ${i + 2}: lato o misure non validi`);
    });
    if (righe.length > 501) errori.push("lette le prime 500 righe");
    return { righe: out, errori };
  }
  function pulisci(r) {
    const ok = (v, a, b) => fin(v) && v >= a && v <= b;
    if (!SETT.includes(r.lato) || !ok(r.l, 0.1, 50) || !ok(r.h, 0.1, 20) || !ok(r.n, 1, 9999)) return null;
    return { piano: fin(r.piano) ? Math.round(r.piano) : 0, lato: r.lato, l: r.l, h: r.h, n: Math.round(r.n), U: ok(r.U, 0.3, 8) ? r.U : null, g: ok(r.g, 0.02, 0.95) ? r.g : null, schermo: SCHERMI[r.schermo] && r.schermo !== "al" ? r.schermo : "" };
  }
  const scriviCsv = (righe) => { const d = (v) => (v === null || v === undefined ? "" : String(v).replace(".", ",")); return [COLONNE_CSV.join(";"), ...righe.map((r) => [r.piano, r.lato, d(r.l), d(r.h), r.n, d(r.U), d(r.g), SCHERMI[r.schermo] ? SCHERMI[r.schermo].nome : ""].join(";")), "Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0). Elenco scritto da chi usa la pagina."].join("\r\n"); };
  // indirizzo: 1.S.120.150.4.130.60.te_…  (misure in cm, U e g in centesimi)
  const cent = (v) => (fin(v) ? Math.round(100 * v) : ""), daCent = (t) => (/^\d+$/.test(t || "") ? +t / 100 : null);
  const codifica = (righe) => righe.map((r) => [r.piano, r.lato, cent(r.l), cent(r.h), r.n, cent(r.U), cent(r.g), r.schermo].join(".")).join("_");
  const decodifica = (t) => String(t || "").split("_").slice(0, 500).map((x) => { const c = x.split("."); return c.length === 8 ? pulisci({ piano: +c[0], lato: c[1], l: daCent(c[2]), h: daCent(c[3]), n: +c[4], U: daCent(c[5]), g: daCent(c[6]), schermo: c[7] }) : null; }).filter(Boolean);
  // ombre nell'indirizzo: tutte.p120.s30_S.t200 …
  const CODICI = { sporto: "p", sopra: "s", oltre: "o", spalle: "l", dist: "d", rientro: "r", tenda: "t", incl: "i", passa: "a", quando: "q", quota: "f" };
  const MASSIMI = { sporto: 20, sopra: 10, oltre: 50, spalle: 20, dist: 20, rientro: 3, tenda: 10, incl: 80, passa: 1, quota: 1 };
  const codificaOmbre = (M) => Object.entries(M).filter(([, o]) => Object.keys(o).length).map(([s, o]) => [s, ...Object.entries(o).map(([k, v]) => CODICI[k] + (k === "quando" ? (v === "sempre" ? 1 : 0) : k === "incl" ? Math.round(v) : Math.round(100 * v)))].join(".")).join("_");
  function decodificaOmbre(t) {
    const out = {};
    String(t || "").split("_").forEach((x) => { const [s, ...c] = x.split("."); if (s !== "tutte" && !SETT.includes(s)) return; const o = {};
      c.forEach((y) => { const k = Object.keys(CODICI).find((z) => CODICI[z] === y[0]), v = +y.slice(1); if (!k || !/^.\d+$/.test(y)) return; o[k] = k === "quando" ? (v ? "sempre" : "estate") : Math.min(MASSIMI[k], k === "incl" ? v : v / 100); });
      if (Object.keys(o).length) out[s] = o; });
    return out;
  }

  const X = { ombra, cielo, soleVetri, attiva, BASI, SCHERMI, LIMITE, richiesto, somme, medie, leggiCsv, scriviCsv, codifica, decodifica, codificaOmbre, decodificaOmbre, leggiLato, vetri: () => null };
  radice.EUGENIO_OMBRE = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
  if (typeof document === "undefined") return;

  // ================================================================== campi della pagina
  let C = null, M, A, E, $, h, fmt, st, SP;
  const D = { ombre: {}, lato: "tutte", tipi: {}, righe: [], usa: true, mano: {}, tenuto: null };
  const elenco = () => (D.usa && D.righe.length ? somme(D.righe) : {});
  const diLato = (s) => ({ ...BASI, ...(D.ombre.tutte || {}), ...(D.ombre[s] || {}) });
  const finestreDi = (s, e = elenco()) => (e[s] ? e[s].misure : [{ w: Math.max(0.1, C.val("fin-larghezza", 1.2)), h: Math.max(0.1, C.val("fin-altezza", 1.5)), peso: 1 }]);
  // sole sulle sole finestre: { settore: Float32Array }, null se nessun lato ha ombre vicine
  X.vetri = (b) => {
    if (!C || !b.parti || !b.facciate) return null;
    const e = elenco(), lati = b.facciate.map((f) => ({ f, o: diLato(f.id), m: finestreDi(f.id, e) })).filter((x) => attiva(x.o));
    if (!lati.length) return null;
    const chiave = JSON.stringify(lati.map((x) => [x.f.id, x.o, x.m]));
    if (D.tenuto && D.tenuto.parti === b.parti && D.tenuto.chiave === chiave) return D.tenuto.v;
    const mesi = C.N.calendario(b.clima.inizio, b.clima.t.length).mese, v = {};
    for (const { f, o, m } of lati) v[f.id] = soleVetri({ totale: b.sole[f.id], diretta: b.parti.diretta[f.id], riflessa: b.parti.riflessa[f.id] }, b.parti, mesi, f.azimut, f.orizzonti || [], m, o);
    D.tenuto = { parti: b.parti, chiave, v };
    return v;
  };
  // U, g e schermature medie dell'elenco
  X.suInvolucro = (inv) => {
    if (!C || !(D.usa && D.righe.length)) return inv;
    const F = M.facciate ? M.facciate.settori : {}, e = elenco(), m = medie(D.righe, inv, Object.fromEntries(Object.entries(F).filter(([s]) => !e[s]).map(([s, x]) => [s, x.vetrata])));
    return { ...inv, U: { ...inv.U, finestra: m.U }, g: m.g, schermo: m.schermo };
  };
  X.misure = (s) => { const e = C ? elenco()[s] : null; return e ? { larghezza: e.l, altezza: e.h } : {}; };
  // quota di vetro dei lati dell'elenco = somma delle finestre / facciata; gli altri lati restano come sono
  X.quote = () => {
    if (!C) return;
    const e = elenco(), prima = M.daElenco || new Set(), ora = new Set(Object.keys(e)), lorde = {}; let cambiato = false;
    if (!prima.size && !ora.size) return;
    const corpi = st.corpi.map((c) => ({ ...c, quota: A.rel(c) })), vicini = st.vicini.map((c) => ({ ...c, quota: A.rel(c) }));
    E.partiFacciate(corpi, vicini).forEach((p) => { lorde[p.settore] = (lorde[p.settore] || 0) + p.area; });
    for (const s of prima) if (!ora.has(s)) { if (D.mano[s] === undefined) delete M.quote[s]; else M.quote[s] = D.mano[s]; delete D.mano[s]; cambiato = true; }
    for (const s of ora) { if (!prima.has(s) && M.quote[s] !== undefined) D.mano[s] = M.quote[s]; const q = lorde[s] > 0.5 ? Math.min(0.9, e[s].area / lorde[s]) : 0; if (M.quote[s] !== q) { M.quote[s] = q; cambiato = true; } }
    M.daElenco = ora; D.lorde = lorde;
    if (cambiato && A.V3) setTimeout(() => A.V3.aggiorna(), 0);
  };
  X.lasciaElenco = () => { D.usa = false; D.mano = {}; if ($("elenco-usa")) $("elenco-usa").checked = false; };
  X.aggiorna = (F) => { if (!C) return; tabellaSchermi(F); tabellaElenco(); riepilogo(); };
  const nomeLato = (s) => (s === "tutte" ? "tutte le facciate" : C.NOMI_SETT[s]);
  function testoOmbra(o) {
    const m = (v) => `${fmt(v, 2).replace(/0$/, "")} m`, l = [];
    if (o.rientro > 0) l.push(`vetro rientrato di ${m(o.rientro)}`);
    if (o.sporto > 0) l.push(`sporto di ${m(o.sporto)}, ${m(o.sopra)} sopra la finestra, ${fin(o.oltre) ? `${m(o.oltre)} oltre ogni fianco` : "continuo"}`);
    if (o.spalle > 0) l.push(`spalle di ${m(o.spalle)} a ${m(o.dist)} dal vetro`);
    if (o.tenda > 0) l.push(`tenda di ${m(o.tenda)}, inclinata di ${fmt(o.incl)}°, ${o.quando === "sempre" ? "sempre aperta" : "aperta da maggio a settembre"}, passa ${C.perc(o.passa)}`);
    return l.join("; ") + (l.length && o.quota < 1 ? ` (su ${C.perc(o.quota)} delle finestre)` : "");
  }
  // frasi per il report
  X.testi = (x) => {
    const l = [], F = M.facciate ? M.facciate.settori : {};
    const ombre = SETT.filter((s) => F[s] && F[s].vetrata > 0 && attiva(diLato(s))).map((s) => `${NOMI[s]}: ${testoOmbra(diLato(s))}`);
    if (ombre.length) l.push(`Ombre vicine alle finestre. ${ombre.join(". ")}.`);
    const sc = x.inv.schermo; if (sc && typeof sc === "object") l.push(`Sole che passa con le schermature chiuse: ${SETT.filter((s) => F[s] && F[s].vetrata > 0).map((s) => `${NOMI[s]} ${C.perc(sc[s])}`).join(", ")}.`);
    if (D.usa && D.righe.length) { const n = D.righe.reduce((a, r) => a + r.n, 0); l.push(`Elenco delle finestre: ${fmt(n)} finestre, ${fmt(D.righe.reduce((a, r) => a + area(r), 0), 1)} m²; U media ${fmt(x.inv.U.finestra, 2)} W/m²K, g medio ${fmt(x.inv.g, 2)}.`); }
    return l;
  };

  // ------------------------------------------------------------------ campi delle ombre: una sola serie di campi, per tutte o per un lato
  const CAMPI = [["sporto", 1], ["sopra", 1], ["oltre", 1], ["spalle", 1], ["dist", 1], ["rientro", 1], ["tenda", 1], ["incl", 1], ["passa", 100], ["quota", 100]];
  const MODELLI = { nessuna: {}, gronda: { sporto: 0.6, sopra: 0.5 }, balcone: { sporto: 1.2, sopra: 0.4 }, loggia: { sporto: 1.5, sopra: 0.4, spalle: 1.5, dist: 0.5 }, spalle: { spalle: 0.5, dist: 0.1 }, tenda: { tenda: 1.5, sopra: 0.2, oltre: 0.2 } };
  function mostraOmbre() {
    if (!$("om-lato")) return;
    const o = D.ombre[D.lato] || {}, eredita = D.lato === "tutte" ? BASI : { ...BASI, ...(D.ombre.tutte || {}) };
    for (const [k, f] of CAMPI) { const e = $(`om-${k}`), v = eredita[k]; if (document.activeElement !== e) e.value = fin(o[k]) ? +(o[k] * f).toFixed(2) : ""; e.placeholder = fin(v) ? EUGENIO_NUMERI.formato(v * f, f === 1 && v % 1 ? 1 : 0) : "continuo"; }
    $("om-quando").value = o.quando || eredita.quando;
    riepilogo();
  }
  function riepilogo() {
    const e = $("om-riepilogo"); if (!e) return;
    const l = Object.keys(D.ombre).filter((s) => Object.keys(D.ombre[s]).length).sort((a) => (a === "tutte" ? -1 : 0)).map((s) => `${nomeLato(s)[0].toUpperCase()}${nomeLato(s).slice(1)}: ${testoOmbra(s === "tutte" ? { ...BASI, ...D.ombre.tutte } : diLato(s)) || "niente"}`);
    e.textContent = l.length ? `${l.join(". ")}.` : "Nessuna ombra vicina: le finestre stanno a filo del muro.";
    $("det-ombre").classList.toggle("con-dati", l.length > 0);
  }
  const cambiato = () => { C.vecchio(); if (radice.EUGENIO_COLLEGAMENTO) radice.EUGENIO_COLLEGAMENTO.aggiorna(); };
  function scriviOmbra(k, v) { const o = (D.ombre[D.lato] = { ...(D.ombre[D.lato] || {}) }); if (v === null) delete o[k]; else o[k] = v; if (!Object.keys(o).length) delete D.ombre[D.lato]; riepilogo(); cambiato(); }
  function collegaOmbre() {
    if (!$("om-lato")) return;
    SETT.forEach((s) => { const o = h("option", null, `solo ${C.NOMI_SETT[s]}`); o.value = s; $("om-lato").appendChild(o); });
    ["om-lato", "om-modello"].forEach((id) => $(id).addEventListener("input", (e) => e.stopPropagation()));      // scegliere il lato non cambia i dati
    $("om-lato").addEventListener("change", () => { D.lato = $("om-lato").value; $("om-modello").value = ""; mostraOmbre(); });
    $("om-modello").addEventListener("change", () => { const m = MODELLI[$("om-modello").value]; if (!m) return; const o = { ...m }; if (D.lato !== "tutte") for (const k of ["sporto", "spalle", "tenda", "rientro"]) if (o[k] === undefined && D.ombre.tutte && D.ombre.tutte[k]) o[k] = 0; if (Object.keys(o).length) D.ombre[D.lato] = o; else delete D.ombre[D.lato]; mostraOmbre(); cambiato(); });
    for (const [k, f] of CAMPI) $(`om-${k}`).addEventListener("input", () => { const v = E.numero($(`om-${k}`).value); scriviOmbra(k, v === null ? null : Math.max(0, Math.min(MASSIMI[k], v / f))); });
    $("om-quando").addEventListener("change", () => scriviOmbra("quando", $("om-quando").value));
    $("om-togli").addEventListener("click", () => { D.ombre = {}; $("om-modello").value = ""; mostraOmbre(); cambiato(); });
    mostraOmbre();
  }

  // ------------------------------------------------------------------ schermature lato per lato
  const azimutMedio = (F, s) => { let x = 0, y = 0; F.parti.filter((p) => p.settore === s).forEach((p) => { x += Math.sin(p.azimut * GRAD) * p.area; y += Math.cos(p.azimut * GRAD) * p.area; }); return (Math.atan2(x, y) / GRAD + 360) % 360; };
  function campo(v, segno, etichetta, cambia, opz = {}) {
    const i = h("input", "campo-stretto"); Object.assign(i, { type: "number", min: 0, step: "any", value: v ?? "", ...opz }); i.dataset.segno = segno; i.setAttribute("aria-label", etichetta);
    i.addEventListener("change", () => cambia(E.numero(i.value))); return i;
  }
  function scelta(voci, v, segno, etichetta, cambia) {
    const s = h("select", "campo-tabella"); voci.forEach(([k, n]) => { const o = h("option", null, n); o.value = k; s.appendChild(o); }); s.value = v; s.dataset.segno = segno; s.setAttribute("aria-label", etichetta);
    s.addEventListener("change", () => cambia(s.value)); return s;
  }
  const tieniFuoco = (box, fa) => { const a = document.activeElement, k = a && box.contains(a) && a.dataset ? a.dataset.segno : null; fa(); if (k) { const e = box.querySelector(`[data-segno="${k}"]`); if (e) e.focus(); } };
  function tabellaSchermi(F) {
    const box = $("tabella-schermi"); if (!box || !F) return;
    const inv = C.involucro(), gen = C.pct("schermo", 60), e = elenco(), g = inv ? inv.g : null, due = (v) => EUGENIO_NUMERI.formato(v, 2);
    const righe = SETT.filter((s) => F.settori[s].lorda > 0.5 && F.settori[s].vetrata > 0).map((s) => {
      const k = inv && typeof inv.schermo === "object" ? inv.schermo[s] : M.schermi[s] ?? gen, daElenco = !!e[s] && D.righe.some((r) => r.lato === s && r.schermo), tot = g === null ? null : g * k, serve = richiesto(azimutMedio(F, s), C.usoScelto()), n = C.NOMI_SETT[s];
      const metti = (v) => { if (v === null) { delete M.schermi[s]; delete D.tipi[s]; } else { M.schermi[s] = Math.max(0, Math.min(1, v)); if (!D.tipi[s]) D.tipi[s] = "al"; } tabellaSchermi(F); cambiato(); };
      const tipo = scelta([["", "valore unico"], ...Object.entries(SCHERMI).map(([q, x]) => [q, x.nome])], D.tipi[s] || (M.schermi[s] !== undefined ? "al" : ""), `t${s}`, `Schermatura delle finestre a ${n}`, (v) => { if (!v) { delete D.tipi[s]; delete M.schermi[s]; } else { D.tipi[s] = v; M.schermi[s] = SCHERMI[v].passa ?? M.schermi[s] ?? gen; } tabellaSchermi(F); cambiato(); });
      const passa = campo(M.schermi[s] === undefined || daElenco ? "" : Math.round(100 * M.schermi[s]), `p${s}`, `Sole che passa a ${n} con la schermatura chiusa, in percento`, (v) => metti(v === null ? null : v / 100), { max: 100, placeholder: fmt(100 * k) });
      const gt = campo("", `g${s}`, `Fattore solare di vetro e schermatura insieme a ${n}`, (v) => { if (v !== null && g > 0) metti(v / g); }, { max: 1, placeholder: tot === null ? "—" : due(tot), disabled: tot === null });
      if (daElenco) [tipo, passa, gt].forEach((x) => { x.disabled = true; x.title = "Dall'elenco delle finestre"; });
      return { celle: [n, tipo, passa, gt, tot === null ? "scegli l'epoca" : !serve ? "non richiesto" : tot <= LIMITE.gtot + 1e-9 ? "rispettato" : "superato"] };
    });
    tieniFuoco(box, () => { if (righe.length) SP.tabella(box, [["Finestre a"], ["Schermatura"], ["Passa %", 1], ["Vetro + schermo", 1], ["Limite 0,35"]], righe, { titolo: "Schermature lato per lato" }); else box.replaceChildren(h("p", "aiuto", "Non ci sono finestre da schermare.")); });
  }

  // ------------------------------------------------------------------ elenco delle finestre
  const nuova = () => ({ piano: 0, lato: "S", l: C.val("fin-larghezza", 1.2), h: C.val("fin-altezza", 1.5), n: 1, U: null, g: null, schermo: "" });
  const rifai = () => { D.tenuto = null; C.cambiaFacciate(); cambiato(); };
  function tabellaElenco() {
    const box = $("tabella-elenco"); if (!box) return;
    $("det-elenco").classList.toggle("con-dati", D.usa && D.righe.length > 0);
    $("elenco-csv").disabled = $("elenco-svuota").disabled = !D.righe.length;
    if (!D.righe.length) { box.replaceChildren(); $("nota-elenco").textContent = ""; return; }
    const inv = C.involucro(), righe = D.righe.map((r, i) => {
      const num = (k, et, min, max, vuoto) => campo(r[k] === null ? "" : r[k], `${k}${i}`, `${et}, riga ${i + 1}`, (v) => { if (v === null) r[k] = vuoto; else r[k] = Math.max(min, Math.min(max, k === "n" || k === "piano" ? Math.round(v) : v)); tabellaElenco(); rifai(); }, { min, max, placeholder: "—" });
      const via = h("button", "bottone secondario piccolo", "Togli"); via.type = "button"; via.setAttribute("aria-label", `Togli la riga ${i + 1}`); via.addEventListener("click", () => { D.righe.splice(i, 1); tabellaElenco(); rifai(); });
      return { celle: [num("piano", "Piano", -5, 200, 0), scelta(SETT.map((s) => [s, NOMI[s]]), r.lato, `lato${i}`, `Lato, riga ${i + 1}`, (v) => { r.lato = v; rifai(); }), num("l", "Larghezza in metri", 0.1, 50, 1.2), num("h", "Altezza in metri", 0.1, 20, 1.5), num("n", "Numero", 1, 9999, 1), num("U", "U", 0.3, 8, null), num("g", "Fattore solare", 0.02, 0.95, null),
        scelta([["", "come il lato"], ...Object.entries(SCHERMI).filter(([k]) => k !== "al").map(([k, x]) => [k, x.nome])], r.schermo, `sch${i}`, `Schermatura, riga ${i + 1}`, (v) => { r.schermo = v; rifai(); }), fmt(area(r), 1), via] };
    });
    tieniFuoco(box, () => SP.tabella(box, [["Piano"], ["Lato"], ["Largh. m"], ["Alt. m"], ["Numero"], ["U"], ["g"], ["Schermatura"], ["m²", 1], [""]], righe, { titolo: "Elenco delle finestre" }));
    const e = somme(D.righe), lorde = D.lorde || {}, troppi = Object.keys(e).filter((s) => st.corpi.length && e[s].area > 0.9 * (lorde[s] || 0)), n = D.righe.reduce((a, r) => a + r.n, 0);
    $("nota-elenco").textContent = `${fmt(n)} finestre: ${Object.entries(e).map(([s, x]) => `${NOMI[s]} ${fmt(x.area, 1)} m²`).join(", ")}.${inv && D.usa ? ` Medie usate nel calcolo: U ${fmt(inv.U.finestra, 2)}, g ${fmt(inv.g, 2)}.` : ""}${D.usa ? "" : " L'elenco è spento: il calcolo non lo usa."}${D.usa && troppi.length ? ` Attenzione: a ${troppi.map((s) => NOMI[s]).join(", ")} le finestre superano la facciata esposta; conto al più il 90 %.` : ""}`;
  }
  // punto di partenza dalle finestre del 3D: una riga per lato e per piano, numero arrotondato
  function riempi() {
    const F = M.facciate, p = Math.max(1, Math.round(((st.superfici || {}).piani_fuori_terra || {}).valore || 1)), l = C.val("fin-larghezza", 1.2), a = C.val("fin-altezza", 1.5);
    if (!F) return;
    if (D.righe.length && !radice.confirm("L'elenco di adesso viene sostituito. Continuo?")) return;
    D.righe = SETT.filter((s) => F.settori[s].vetrata > 0.3).flatMap((s) => { const tot = Math.max(1, Math.round(F.settori[s].vetrata / (l * a))); return Array.from({ length: p }, (_, k) => ({ ...nuova(), piano: k, lato: s, l, h: a, n: Math.floor(tot / p) + (k < tot % p ? 1 : 0) })).filter((r) => r.n > 0); });
    D.usa = true; $("elenco-usa").checked = true; tabellaElenco(); rifai();
  }
  function collegaElenco() {
    if (!$("tabella-elenco")) return;
    $("elenco-aggiungi").addEventListener("click", () => { D.righe.push(D.righe.length ? { ...D.righe[D.righe.length - 1] } : nuova()); tabellaElenco(); rifai(); });
    $("elenco-riempi").addEventListener("click", riempi);
    $("elenco-svuota").addEventListener("click", () => { D.righe = []; tabellaElenco(); rifai(); });
    $("elenco-csv").addEventListener("click", () => SP.scaricaTesto(scriviCsv(D.righe), "eugenio-finestre.csv"));
    $("elenco-usa").addEventListener("change", () => { D.usa = $("elenco-usa").checked; tabellaElenco(); rifai(); });
    $("elenco-file").addEventListener("change", async (ev) => {
      const f = ev.target.files[0]; if (!f) return;
      const r = leggiCsv(await f.text()); ev.target.value = "";
      if (r.righe.length) { D.righe = r.righe; D.usa = true; $("elenco-usa").checked = true; tabellaElenco(); rifai(); }
      A.messaggio("messaggio-elenco", `${r.righe.length ? `Lette ${fmt(r.righe.length)} righe.` : "Nessuna riga letta."}${r.errori.length ? ` ${r.errori.slice(0, 4).join("; ")}.` : ""}`, !r.righe.length);
    });
  }

  X.collega = (api, comune) => {
    C = comune; M = C.M; ({ A, E, $, h, fmt, st, SP } = api);
    collegaOmbre(); collegaElenco();
    for (const id of ["schermo", "g-vetro", "epoca", "epoca-finestre", "uso", "u-finestra"]) if ($(id)) $(id).addEventListener("change", () => { if (M.facciate) { tabellaSchermi(M.facciate); tabellaElenco(); } });
    C.avvisa((x) => {
      const l = [], F = x.ed.F.settori, e = elenco(), senza = Object.keys(e).filter((s) => !(F[s] && F[s].lorda > 0.5));
      if (senza.length) l.push({ tipo: "insolito", testo: `Nell'elenco ci sono finestre a ${senza.map((s) => NOMI[s]).join(", ")}, ma l'edificio non ha facciate esposte da quel lato: non le conto.` });
      const doppi = SETT.filter((s) => F[s] && F[s].vetrata > 0 && diLato(s).tenda > 0 && ["te", "fr"].includes(D.tipi[s]));
      if (doppi.length) l.push({ tipo: "insolito", testo: `A ${doppi.map((s) => NOMI[s]).join(", ")} ci sono sia una tenda a sbalzo sia una schermatura esterna: se è la stessa tenda, tienine una sola.` });
      return l;
    });
    if (radice.EUGENIO_COLLEGAMENTO) radice.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["ombre", "schermi_tipo", "elenco", "elenco_spento"], principali: ["ombre", "schermi_tipo"], pronto: () => st.pronto,
      leggi: () => ({ ombre: codificaOmbre(D.ombre) || null, schermi_tipo: Object.entries(D.tipi).map(([s, t]) => `${s}.${t}`).join("_") || null, elenco: codifica(D.righe) || null, elenco_spento: D.righe.length && !D.usa ? "1" : null }),
      applica: async (p) => {
        D.ombre = decodificaOmbre(p.get("ombre"));
        (p.get("schermi_tipo") || "").split("_").forEach((t) => { const [s, k] = t.split("."); if (SETT.includes(s) && SCHERMI[k]) D.tipi[s] = k; });
        D.righe = decodifica(p.get("elenco")); D.usa = p.get("elenco_spento") !== "1"; if ($("elenco-usa")) $("elenco-usa").checked = D.usa;
        mostraOmbre(); tabellaElenco(); if (st.corpi.length) C.cambiaFacciate();
      } });
    X.stato = D;
  };
})(typeof self !== "undefined" ? self : globalThis);
