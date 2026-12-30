"use strict";
// «Calcolo FV in autoconsumo» (fase 20, 26/12/2026): consumi, bilancio ora per ora, batteria, economia, confronti, avvisi.
// Senza DOM e senza rete: la curva di carico resta nel browser. Formule: fase20-fv-autoconsumo/FORMULE.md, parti B–F (la parte A è
// in fv_motore.js, da caricare prima); gemello Python in fase20-fv-autoconsumo/fv/. Ingressi e risultati: CONTRATTO.md.
//
//  prepara(campi)            una volta sola, con l'elenco di dati/fv/campi.json: ne prende i predefiniti
//  calcola({ valori, serie })   → risultati (ore, mesi, fasce, anno, giorno_tipo, economia, terzo, ambiente, obbligo, avvisi)
//  confronti({ valori, serie }) → { taglie, capacita, dc_ac, sensibilita, scenari, batteria, tutto_sud }
(function (radice) {
  const ORE = 8760, FV = () => radice.EUGENIO_FV || (typeof require === "function" ? require("./fv_motore.js") : null);
  const pos = (x) => (x > 0 ? x : 0), vuoto = (x) => x === null || x === undefined || x === "" || (typeof x === "number" && !Number.isFinite(x));
  const V = () => new Float64Array(ORE), som = (v) => { let s = 0; for (let i = 0; i < v.length; i++) s += v[i]; return s; };
  const massimo = (v) => { let m = 0; for (let i = 0; i < v.length; i++) if (v[i] > m) m = v[i]; return m; };
  const nullo = (n) => new Array(n).fill(null), matr = (r, c, x = 0) => Array.from({ length: r }, () => new Array(c).fill(x));
  const PROFILI = ["costante", "abitazione", "albergo", "commercio", "cinema", "industria", "ospedale", "scuola", "ufficio", "universita", "personale"];
  // quota dei consumi di un giorno feriale il sabato e nei festivi: valori indicativi (FORMULE.md, B1)
  const SABATO = [1, 1, 1, 1, 1, 0.4, 0.9, 0.3, 0.3, 0.5, 1], FESTA = [1, 1, 1, 0.4, 1, 0.3, 0.85, 0.3, 0.3, 0.3, 1];
  const ABITAZIONI = new Set(["abitazione_principale", "altra_abitazione", "condominio"]);

  // ------------------------------------------------------------------ predefiniti
  let predefiniti = null;
  function prepara(campi) {
    predefiniti = {};
    for (const c of campi.campi || campi) if (c.tipo !== "oraria") predefiniti[c.id] = c.predefinito;
    return predefiniti;
  }
  function base() {
    if (!predefiniti) {
      if (typeof require === "function") prepara(require("./dati/fv/campi.json"));
      else throw new Error("prima si chiama EUGENIO_AUTOCONSUMO.prepara(campi) con l'elenco degli ingressi");
    }
    return predefiniti;
  }
  // valori scritti + predefiniti + automatismi dal soggetto (FORMULE.md, D1). Una serie può arrivare come vettore o come matrice
  function valoriPieni(valori) {
    const v = { ...base() };
    for (const [k, x] of Object.entries(valori || {})) v[k] = vuoto(x) ? base()[k] ?? null : x;      // un campo svuotato torna al predefinito
    for (const [k, r, c] of [["prezzi_zonali_mf", 3, 12], ["pun_mf", 3, 12], ["ppa_prezzi_ipotesi", 3, 2]]) if (!Array.isArray(v[k]) || !Array.isArray(v[k][0])) v[k] = matr(r, c, null);
    for (const k of ["albedo", "temperatura_mensile", "escursione_mensile", "consumi_f1", "consumi_f2", "consumi_f3", "produzione_misurata", "prelievo_misurato", "immissione_misurata",
      "mesi_chiusi", "festivi", "taglie", "capacita_confronto", "dc_ac_confronto", "iper_aliquote", "scenari_tasso_sconto", "scenari_crescita_prezzo"]) {
      const x = v[k];
      v[k] = Array.isArray(x) ? (Array.isArray(x[0]) ? x[0] : x).map((y) => (vuoto(y) ? null : y)) : nullo(12);
    }
    const s = v.tipo_soggetto, impresa = s === "impresa", si = (x, pred) => (vuoto(x) ? pred : x === true || x === "si");
    const kwp = [1, 2, 3].reduce((t, k) => t + pos(+v[k === 1 ? "potenza_kwp" : `potenza_kwp_${k}`] || 0), 0);
    v._kwp = kwp;
    v._ivaDetraibile = si(v.iva_detraibile, impresa);
    v._imposte = si(v.imposte, impresa); v._tipTassata = si(v.tip_tassata, impresa);
    v._pubblico = si(v.edificio_pubblico, s === "ente_pubblico");
    if (vuoto(v.iva_bolletta)) v.iva_bolletta = ABITAZIONI.has(s) ? 10 : 22;
    if (vuoto(v.detrazione_aliquota)) { const dopo = v.anno_spesa >= 2027; v.detrazione_aliquota = s === "abitazione_principale" ? (dopo ? 36 : 50) : s === "altra_abitazione" || s === "condominio" ? (dopo ? 30 : 36) : 0; }
    if (vuoto(v.costo_batteria)) v._costoBatteriaAuto = true;
    if (vuoto(v.prezzo_f2)) v.prezzo_f2 = v.prezzo_f1;
    if (vuoto(v.prezzo_f3)) v.prezzo_f3 = v.prezzo_f1;
    if (vuoto(v.prezzo_mercato_f2)) v.prezzo_mercato_f2 = v.prezzo_mercato_f1;
    if (vuoto(v.prezzo_mercato_f3)) v.prezzo_mercato_f3 = v.prezzo_mercato_f1;
    v._pzMancante = false;
    v._zona = v.zona_incentivi || "sud";
    v._si = si;
    return v;
  }
  // prima colonna di una tabella con limite ≥ x (riga 0 = limiti); null oltre l'ultima
  function gradino(tab, x, riga = 1) {
    for (let i = 0; i < tab[0].length; i++) if (!vuoto(tab[0][i]) && x <= tab[0][i] + 1e-9) return tab[riga][i];
    return null;
  }
  const colonna = (tab, nome, riga) => { const i = tab[0].indexOf(nome); return i < 0 ? null : tab[riga][i]; };
  const giorni = (a, b) => Math.floor((Date.parse(b) - Date.parse(a)) / 86400000);      // da a a b, date AAAA-MM-GG
  const anniTra = (a, b) => (vuoto(a) || vuoto(b) ? 0 : Math.floor(giorni(a, b) / 365.25));

  // ------------------------------------------------------------------ B. consumi
  function pesi(v, cal, conChiusure) {
    const c = Math.max(0, PROFILI.indexOf(v.profilo_f)), p = V(), kf = [1, SABATO[c], FESTA[c]];
    for (let h = 0; h < ORE; h++) p[h] = cal.fisiche[h] * (+v.profili_orari[cal.ora[h]][c] || 0) * kf[cal.tipo[h]] * (conChiusure && v.mesi_chiusi[cal.mese[h]] ? v.consumo_base_chiusura / 100 : 1);
    return p;
  }
  // automatico: la curva se c'è, altrimenti le bollette (con il profilo del tipo di edificio), altrimenti il consumo annuo
  function modoConsumi(v, serie) {
    if (v.modo_consumi !== "automatico") return v.modo_consumi;
    const x = serie && serie.curva_consumi;
    if (x && x.length === ORE) for (let h = 0; h < ORE; h++) if (!vuoto(x[h])) return "curva";
    return [v.consumi_f1, v.consumi_f2, v.consumi_f3].some((b) => (b || []).some((y) => !vuoto(y))) ? "mensili_fasce" : "annuo";
  }
  // → { c, origine, errore, mancanti, stimate } ; c null se manca un dato obbligatorio
  function consumoBase(v, serie, cal) {
    const c = V(), origine = new Uint8Array(ORE).fill(3), B = [v.consumi_f1, v.consumi_f2, v.consumi_f3], modo = v.modo_consumi, nota = [];
    if (modo === "annuo") {
      if (vuoto(v.consumo_annuo)) return { c: null, errore: "consumo_annuo" };
      const w = pesi(v, cal, true), t = som(w);
      if (!(t > 0)) return { c: null, errore: "profilo_f" };
      for (let h = 0; h < ORE; h++) c[h] = v.consumo_annuo * w[h] / t;
      return { c, origine, nota };
    }
    const w = pesi(v, cal, false), mf = (h) => cal.mese[h] * 3 + cal.fascia[h];
    if (modo === "mensili_fasce") {
      const wS = new Float64Array(36), oS = new Float64Array(36), b = new Float64Array(36);
      for (let h = 0; h < ORE; h++) { wS[mf(h)] += w[h]; oS[mf(h)] += cal.fisiche[h]; }
      for (let f = 0; f < 3; f++) {
        let e = 0, o = 0;
        for (let m = 0; m < 12; m++) if (!vuoto(B[f][m])) { e += B[f][m]; o += oS[m * 3 + f]; }
        if (!(o > 0)) return { c: null, errore: `consumi_f${f + 1}` };
        for (let m = 0; m < 12; m++) { if (vuoto(B[f][m])) { b[m * 3 + f] = e / o * oS[m * 3 + f]; nota.push([m, f]); } else b[m * 3 + f] = B[f][m]; }
      }
      for (let h = 0; h < ORE; h++) { const k = mf(h); c[h] = wS[k] > 0 ? b[k] * w[h] / wS[k] : 0; origine[h] = 1; }
      return { c, origine, nota };
    }
    const x = serie.curva_consumi;
    if (!x || x.length !== ORE) return { c: null, errore: "curva_consumi" };
    const mis = new Float64Array(36), wM = new Float64Array(36), manca = new Uint8Array(ORE);
    const S = [new Float64Array(864), new Float64Array(288), new Float64Array(24), new Float64Array(1)], N = S.map((a) => new Float64Array(a.length));
    const chiavi = (h) => [(cal.mese[h] * 3 + cal.fascia[h]) * 24 + cal.ora[h], cal.mese[h] * 24 + cal.ora[h], cal.ora[h], 0];
    let mancanti = 0;
    for (let h = 0; h < ORE; h++) {
      if (cal.fisiche[h] === 0 && vuoto(x[h])) continue;
      if (vuoto(x[h])) { manca[h] = 1; mancanti++; wM[mf(h)] += w[h]; continue; }
      mis[mf(h)] += x[h]; c[h] = x[h]; origine[h] = 0;
      if (cal.fisiche[h] > 0) chiavi(h).forEach((k, i) => { S[i][k] += x[h]; N[i][k]++; });
    }
    if (!(N[3][0] > 0)) return { c: null, errore: "curva_consumi" };
    let daFatture = 0;
    for (let h = 0; h < ORE; h++) {
      if (cal.fisiche[h] === 0) { origine[h] = 0; continue; }
      if (!manca[h]) continue;
      const k = mf(h), b = B[cal.fascia[h]][cal.mese[h]];
      if (v.metodo_ore_mancanti !== "media_misurata" && !vuoto(b) && b >= mis[k] && wM[k] > 0) { c[h] = (b - mis[k]) * w[h] / wM[k]; origine[h] = 1; daFatture++; continue; }
      const q = chiavi(h); let i = 0;
      while (!(N[i][q[i]] > 0)) i++;
      c[h] = S[i][q[i]] / N[i][q[i]]; origine[h] = 2;
    }
    return { c, origine, nota, mancanti, daFatture, misurato: mis };
  }
  // quota di ogni quarto d'ora nel consumo dell'ora, dalla curva quartoraria; null = un quarto ciascuno
  function quoteQuarti(v, s) {
    const Q = [1, 2, 3, 4].map((j) => s[`curva_quarto_${j}`]);
    if (v.modo_consumi !== "curva" || Q.some((x) => !x || x.length !== ORE)) return null;
    const z = new Float64Array(4 * ORE).fill(0.25);
    for (let h = 0; h < ORE; h++) { const y = Q.map((x) => +x[h] || 0), t = y[0] + y[1] + y[2] + y[3]; if (t > 0) for (let q = 0; q < 4; q++) z[4 * h + q] = y[q] / t; }
    return z;
  }
  function pompaCalore(v, cal, ta, c) {
    if (!(v.pdc_fabbisogno > 0)) return 0;
    const u = V(); let t = 0;
    for (let h = 0; h < ORE; h++) {
      const m = cal.mese[h];
      if (m > 3 && m < 9) continue;
      const gg = pos(v.pdc_t_base - ta[h]);
      if (gg > 0) { u[h] = cal.fisiche[h] * gg / Math.max(0.3, 1 + v.pdc_cop_pendenza / 100 * (ta[h] - 7)); t += u[h]; }
    }
    if (!(t > 0)) return 0;
    const e = v.pdc_fabbisogno / v.pdc_scop;
    for (let h = 0; h < ORE; h++) c[h] += e * u[h] / t;
    return e;
  }
  function spostaCarichi(v, P, c) {
    const s = v.quota_spostabile / 100, lim = vuoto(v.potenza_spostabile) ? Infinity : v.potenza_spostabile;
    if (!(s > 0)) return 0;
    let tot = 0;
    for (let g = 0; g < ORE; g += 24) {
      let U = 0, S = 0;
      for (let h = g; h < g + 24; h++) { if (P[h] === 0) U += s * c[h]; else S += Math.min(pos(P[h] - c[h]), lim); }
      if (!(U > 0) || !(S > 0)) continue;
      const X = Math.min(U, S); tot += X;
      for (let h = g; h < g + 24; h++) c[h] = P[h] === 0 ? c[h] * (1 - s * X / U) : c[h] + Math.min(pos(P[h] - c[h]), lim) * X / S;
    }
    return tot;
  }

  // ------------------------------------------------------------------ C. bilancio: quarti d'ora per l'uso diretto, ore per scaldacqua e batteria
  // p: { Q (kWh dei quarti), Tinv, Pinv, pac, z (quote dei quarti nel consumo) } ; C consumo ; opz: { capacita, potenza, scaldacqua } ; ore = true → tutte le serie
  function bilancio(p, C, v, cal, { capacita = 0, potenza = null, scaldacqua = true, ore = false, membri = null } = {}) {
    const lim = vuoto(v.limite_immissione) ? Infinity : v.limite_immissione, dcAcc = v.accoppiamento === "dc" && capacita > 0;
    const B = capacita, eta = Math.sqrt(v.rendimento_batteria / 100), Pb = vuoto(potenza) ? 0.5 * B : potenza, Emin = B * Math.max(v.soc_minimo, v.riserva_emergenza) / 100;
    const pi = v.potenza_impegnata, picchi = v._si(v.taglio_picchi, false) && !vuoto(pi) && B > 0, Eo = picchi ? Emin + (B - Emin) / 2 : Emin;
    const div = scaldacqua && v.diverter !== "no" && v.acs_giorno > 0, cop = v.diverter === "resistenza" ? 1 : v.diverter_cop;
    const Ad = new Float64Array(36), As = new Float64Array(36), I = new Float64Array(36), Ic = new Float64Array(36), R = new Float64Array(36);
    const t = { P: 0, C: 0, D: 0, q: 0, sca: 0, car: 0, carT: 0, imm: 0, pre: 0, Tinv: 0, Tlim: 0, maxR: 0, maxI: 0, maxC: 0, oreOltre: 0 };
    const O = ore ? { autoconsumo: V(), da_batteria: V(), in_batteria: V(), immissione: V(), prelievo: V(), soc: V(), tagliata: V(), consumo: V(), scaldacqua: V(), diretto: V(), recuperata: V(), limite: V(), condivisa: V() } : null;
    let E = Math.max(Emin, B * v.soc_iniziale / 100), calore = 0;
    for (let h = 0; h < ORE; h++) {
      if (cal.ora[h] === 0) calore = 0;
      const c = C[h], Ti = p.Tinv[h], z = p.z, i = 4 * h;
      let P = 0, E1 = 0, Elim = 0, Npk = 0, Epk = 0, zm = 0.25;
      for (let j = 0; j < 4; j++) {
        const y = p.Q[i + j], w = z ? z[i + j] : 0.25, d = y - c * w; P += y; if (w > zm) zm = w;
        if (d > 0) { E1 += d; if (d > lim / 4) Elim += d - lim / 4; if (4 * d > Epk) Epk = 4 * d; } else if (-4 * d > Npk) Npk = -4 * d;
      }
      const D = P - E1, N = pos(c - D);
      let q = 0, car = 0, sca = 0, carT = 0;
      if (div && E1 > 0) { q = Math.min(E1, v.diverter_kw, pos(v.acs_giorno - calore) / cop); calore += q * cop; }
      const S1 = E1 - q;
      if (B > 0) {
        const Td = dcAcc ? Ti : 0, l = dcAcc ? (Td > 0 ? 0 : pos(p.pac - p.Pinv[h])) : Infinity;
        car = Math.min(S1 + Td, Pb, pos(B - E) / eta); carT = Math.min(Td, car);
        sca = Math.min(N, Pb, l, pos(E - Eo) * eta);
        if (picchi && Npk > pi) sca = Math.max(sca, Math.min(Npk - pi, N, Pb, l, pos(E - Emin) * eta));
        E += car * eta - sca / eta;
      }
      const ecc = S1 - (car - carT), tl = Math.min(ecc, pos(Elim - q - (car - carT))), im = ecc - tl, r = N - sca, rpk = pos(Npk - sca), ipk = Math.min(lim, pos(Epk - q - (car - carT))), cpk = 4 * c * zm + q, k = cal.mese[h] * 3 + cal.fascia[h];
      const ic = membri ? Math.min(im, vuoto(membri[h]) ? 0 : membri[h]) : im * v.quota_condivisa / 100;
      Ad[k] += D + q; As[k] += sca; I[k] += im; Ic[k] += ic; R[k] += r;
      t.P += P; t.C += c + q; t.D += D; t.q += q; t.sca += sca; t.car += car; t.carT += carT; t.imm += im; t.pre += r; t.Tinv += Ti - carT; t.Tlim += tl;
      if (rpk > t.maxR) t.maxR = rpk; if (ipk > t.maxI) t.maxI = ipk; if (cpk > t.maxC) t.maxC = cpk;
      if (!vuoto(pi) && rpk > pi) t.oreOltre++;
      if (O) { O.autoconsumo[h] = D + q + sca; O.da_batteria[h] = sca; O.in_batteria[h] = car; O.immissione[h] = im; O.prelievo[h] = r; O.soc[h] = E; O.tagliata[h] = Ti - carT + tl;
        O.consumo[h] = c + q; O.scaldacqua[h] = q; O.diretto[h] = D; O.recuperata[h] = carT; O.limite[h] = tl; O.condivisa[h] = ic; }
    }
    return { Ad, As, Im: I, Ic, Rm: R, ...t, A: t.D + t.q + t.sca, cicli: B > Emin ? t.sca / eta / (B - Emin) : 0, soc: E, capacita: B, ore: O };
  }

  // ------------------------------------------------------------------ F. potenza minima di legge
  function potenzaMinima(v) {
    if (!vuoto(v.potenza_minima)) return +v.potenza_minima;
    if (!v._si(v.obbligo_attivo, false) || vuoto(v.superficie_pianta)) return null;
    const d = String(v.data_titolo || "9999"), nuova = v.tipo_intervento === "nuova_costruzione", demo = v.tipo_intervento === "demolizione_ricostruzione";
    let k;
    if (d >= "2026-08-03") k = nuova || demo ? 0.05 : 0.025;
    else if (d >= "2022-06-13") k = nuova ? 0.05 : demo ? 0.025 : 0;
    else k = !(nuova || demo) ? 0 : d >= "2017-01-01" ? 1 / 50 : d >= "2014-01-01" ? 1 / 65 : d >= "2012-05-31" ? 1 / 80 : 0;
    return Math.max(k, +v.k_locale || 0) * v.superficie_pianta * (v._pubblico ? 1.1 : 1);
  }

  // ------------------------------------------------------------------ D ed E. economia
  const perFascia = (a) => { const f = [0, 0, 0]; for (let k = 0; k < 36; k++) f[k % 3] += a[k]; return f; };
  function valorAttuale(fl, r) { let s = 0; for (let n = 0; n < fl.length; n++) s += fl[n] / (1 + r) ** n; return s; }
  function tir(fl) {
    if (fl[0] >= 0 || som(fl) <= 0) return null;       // non si ripaga nemmeno senza sconto
    let a = 0, b = 0.05;
    while (valorAttuale(fl, b) > 0) { b *= 2; if (b > 1000) return null; }
    let fa = valorAttuale(fl, a);
    for (let i = 0; i < 200 && Math.abs(b - a) > 1e-14; i++) { const m = (a + b) / 2, fm = valorAttuale(fl, m); if (fa * fm <= 0) b = m; else { a = m; fa = fm; } }
    return (a + b) / 2;
  }
  // TIR modificato (MIRR): entrate reinvestite e uscite finanziate al tasso di sconto
  function tirModificato(fl, r) {
    const N = fl.length - 1; let su = 0, giu = 0;
    fl.forEach((x, n) => { if (x > 0) su += x * (1 + r) ** (N - n); else giu -= x / (1 + r) ** n; });
    return su > 0 && giu > 0 ? 100 * ((su / giu) ** (1 / N) - 1) : null;
  }
  function rientro(cum, fl) {          // da quando il cumulato resta positivo
    if (cum[cum.length - 1] < 0) return null;
    for (let n = cum.length - 1; n > 0; n--) if (cum[n - 1] < 0) return n - 1 + -cum[n - 1] / fl[n];
    return 0;
  }
  function indicatori(fl, rn) {
    const cumulato = [], cumAtt = [], att = fl.map((x, n) => x / (1 + rn) ** n);
    fl.reduce((s, x) => (cumulato.push(s + x), s + x), 0); att.reduce((s, x) => (cumAtt.push(s + x), s + x), 0);
    const t = tir(fl);
    return { van: cumAtt[cumAtt.length - 1], tir: t === null ? null : 100 * t, pbt: rientro(cumulato, fl), pbt_attualizzato: rientro(cumAtt, att), cumulato, cumulato_attualizzato: cumAtt };
  }
  const ridCorr = (v, kw) => (!vuoto(v.rid_corrispettivo) ? +v.rid_corrispettivo : kw <= 3 ? 0 : Math.min(10000, 0.7 * Math.min(kw, 20) + 0.65 * Math.min(pos(kw - 20), 180) + 0.6 * pos(kw - 200)));
  const corrCer = (kw) => (kw <= 3 ? 0 : kw <= 20 ? 15 : 15 + (kw - 20)), corrSsp = (kw) => (kw <= 3 ? 0 : kw <= 20 ? 30 : 30 + (kw - 20));
  function cusfDi(v, kw) {
    if (!vuoto(v.cusf)) return +v.cusf;
    const reti = colonna(v.tab_cusf, v.ssp_utenza, 1) || 0, oneri = colonna(v.tab_cusf, v.ssp_utenza, 2) || 0;
    return kw <= 20 ? reti + oneri : kw <= 200 ? reti + (v._si(v.ssp_incentivi, false) ? 0 : Math.min(oneri, pos(v.ssp_limite - reti))) : reti;
  }
  function costi(v, kwp, capacita, extra = 0) {
    const n = Math.max(1, v.n_impianti), tab = v.posa === "terra" ? v.tab_costo_terra : v.tab_costo_copertura;
    const ckw = vuoto(v.costo_kwp) ? gradino(tab, kwp / n) ?? tab[1].filter((x) => !vuoto(x)).slice(-1)[0] : +v.costo_kwp;
    const cb = vuoto(v.costo_batteria) ? (capacita <= 20 ? 650 : 350) : +v.costo_batteria;
    const area = kwp * 1000 / v.potenza_modulo * v.lato_lungo * v.lato_corto / 1e6;
    const fv = kwp * ckw + n * v.costo_fisso + v.costo_connessione + v.costo_quadri + v.costo_sicurezza_tetto + v.costo_strutture + v.costo_amianto + v.costo_copertura_m2 * area
      + (v.diverter !== "no" ? v.costo_diverter : 0) - v.costo_evitato_tetto + extra;
    return { fv, batteria: capacita * cb, costo_kwp: ckw, costo_batteria: cb, area };
  }
  // e: energie dell'anno 1 { P, C, I, car, cicli, maxC, maxR, Ad, As, Im (36), Ic (36), Rm (36) } ; a: { kwp, pac, capacita, extra, k: moltiplicatori, tasso, crescita }
  function economia(v, e, a) {
    const k = { prezzo: 1, energia: 1, costo: 1, annui: 1, immessa: 1, ...(a.k || {}) }, kw = a.kwp, vita = Math.round(v.vita), infl = v.inflazione / 100;
    const tasso = (a.tasso ?? v.tasso_sconto) / 100, gp = (a.crescita ?? v.crescita_prezzo) / 100, gi = v.crescita_prezzo_immessa / 100, rn = (1 + tasso) * (1 + infl) - 1;
    const det = v._ivaDetraibile || a.terzo, iva = (x) => (det ? 1 : 1 + x / 100), ivaB = v._ivaDetraibile ? 1 : 1 + v.iva_bolletta / 100;
    const pf = [v.prezzo_f1, v.prezzo_f2, v.prezzo_f3].map((x) => x * ivaB * k.prezzo), onere = (v.oneri_autoconsumo * v.quota_oneri_autoconsumo / 100 + v.accisa_autoconsumo) * ivaB;
    const Adf = perFascia(e.Ad), Asf = perFascia(e.As), Ifa = perFascia(e.Im), en = k.energia;
    const rdd = en * Adf.reduce((s, x, f) => s + x * (pf[f] - onere), 0), rds = en * Asf.reduce((s, x, f) => s + x * (pf[f] - onere), 0);
    const rpot = v._si(v.taglio_picchi, false) ? pos(e.maxC - e.maxR) * v.quota_potenza * ivaB : 0;
    // prezzi zonali e PUN per mese e fascia
    const pz = (i) => { const x = v.prezzi_zonali_mf[i % 3][Math.floor(i / 3)]; return vuoto(x) ? (vuoto(v.prezzo_zonale) ? null : +v.prezzo_zonale) : x; };
    const pun = (i) => { const x = v.pun_mf[i % 3][Math.floor(i / 3)]; return vuoto(x) ? (vuoto(v.pun) ? null : +v.pun) : x; };
    let v1 = 0, oe1 = 0, mancaPZ = false, mancaPun = false;
    for (let i = 0; i < 36; i++) {
      const x = pz(i), y = pun(i);
      if (e.Im[i] > 1e-6) { if (x === null) mancaPZ = true; else v1 += e.Im[i] * x / 1000; }
      if (e.Rm[i] > 0) { if (y === null) mancaPun = true; else oe1 += e.Rm[i] * y / 1000; }
    }
    // niente immessa nel primo anno (batteria grande): negli anni dopo vale la media semplice dei prezzi per mese e fascia
    let pzTutti = 0;
    for (let i = 0; i < 36 && pzTutti !== null; i++) { const x = pz(i); pzTutti = x === null ? null : pzTutti + x / 36; }
    const pz1 = mancaPZ ? 0 : e.I >= 1e-3 ? v1 / (e.I / 1000) : pzTutti || 0;
    // incentivi
    const P0 = potenzaMinima(v) || 0, nuova = v.tipo_intervento === "nuova_costruzione" || v.tipo_intervento === "demolizione_ricostruzione", fn = P0 > 0 && nuova ? pos(kw - P0) / kw : 1;
    const qc = Math.min(v.contributo, 40) / 40, scen = v.scenario, cer = scen === "cer", problemi = [];
    let inc1 = 0, val1 = 0, cond = 0, incMedio = null;
    if (cer) {
      const tb = vuoto(v.tip_base) ? gradino(v.tab_tip, kw, 1) : +v.tip_base, tt = vuoto(v.tip_tetto) ? gradino(v.tab_tip, kw, 2) : +v.tip_tetto, ok = kw <= 1000 && tb !== null && tt !== null;
      const zona = vuoto(v.tip_zona) ? { sud: 0, centro: 4, nord: 10 }[v._zona] || 0 : +v.tip_zona, fc = 0.5 * qc * (1 - v.quota_enti_esenti / 100), qp = v.quota_produttore / 100;
      const pe = vuoto(v.perdite_evitate) ? (kw <= 100 ? 2.6 : 1.2) : +v.perdite_evitate;
      for (let i = 0; i < 36; i++) {
        const x = pz(i), t = ok ? (Math.min(tt, tb + (x === null ? 0 : pos(v.tip_soglia - x))) + zona) * (1 - fc) * fn : 0;
        inc1 += e.Ic[i] * t / 1000 * qp; cond += e.Ic[i];
        val1 += e.Ic[i] * (v.valorizzazione + (v.configurazione === "gruppo" ? v.valorizzazione_gruppo + (x === null ? 0 : x * pe / 100) : 0)) / 1000 * qp;
      }
      incMedio = cond > 0 && qp > 0 ? inc1 / qp / cond * 1000 : null;
      if (!ok) problemi.push("tip_oltre");
    }
    const Ntip = pos(v.durata_tip - anniTra(v.data_esercizio, v.data_adesione)), sogliaPmg = cer ? Math.min(v.pmg_soglia, 100) : v.pmg_soglia;
    const Nssp = scen === "ssp" && !vuoto(v.ssp_prima_firma) ? pos(15 - anniTra(v.ssp_prima_firma, v.data_esercizio)) : 0, cusf = scen === "ssp" ? cusfDi(v, kw) : 0;
    const tx = (vuoto(v.ferx_prezzo) ? colonna(v.tab_ferx, v._zona, 1) || 0 : +v.ferx_prezzo) + (v._si(v.ferx_amianto, false) ? 27 : 0), fx = 0.35 * qc;
    const pm = [v.prezzo_mercato_f1, v.prezzo_mercato_f2, v.prezzo_mercato_f3];
    if (scen === "mercato" && vuoto(pm[0])) return { errore: "prezzo_mercato_f1" };
    if (scen === "ssp" && Nssp > 0 && (mancaPZ || mancaPun)) return { errore: mancaPZ ? "prezzo_zonale" : "pun" };
    const rid = (En, n) => {
      if (!(En > 1e-6)) return 0;                      // meno di 0,001 kWh l'anno: residui di arrotondamento
      const pmg = kw <= sogliaPmg ? v.pmg * (1 + infl) ** (n - 1) : 0, x = pz1 * ((1 + infl) * (1 + gi)) ** (n - 1);
      return (mancaPZ ? pmg * Math.min(En, 1500) : Math.max(En * x, pmg > 0 ? pmg * Math.min(En, 1500) + x * pos(En - 1500) : 0)) - ridCorr(v, kw);
    };
    // investimento
    const K = costi(v, kw, a.capacita, a.extra), Cfv = K.fv * k.costo, Cbat = K.batteria * k.costo, contr = v.contributo / 100;
    const lordo = Cfv * iva(v.iva_impianto) + Cbat * iva(v.iva_batteria), I0 = lordo * (1 - contr);
    const cfissi = vuoto(v.costi_fissi) ? (kw <= 20 ? 20 : 1000) : +v.costi_fissi, ivaS = iva(v.iva_servizi);
    const annui = (v.om_kwp * kw + v.assicurazione / 100 * (Cfv + Cbat) + cfissi + v.pulizia + v.accantonamento_guasti * kw + (cer ? v.costi_cer : 0)) * ivaS * k.annui;
    const aniB = Math.max(1, Math.floor(e.cicli > 0 ? Math.min(v.anni_batteria, v.cicli_garantiti / e.cicli) : v.anni_batteria));
    const Kb = Math.floor((vita - aniB / 4) / aniB), Ki = v.anno_inverter > 0 ? Math.floor((vita - v.anno_inverter / 4) / v.anno_inverter) : 0;
    // detrazione, imposte, iperammortamento, debito
    const rate = Math.round(v.detrazione_rate), detr = a.terzo || !(v.detrazione_aliquota > 0) ? 0
      : Math.min(v.detrazione_aliquota / 100 * Math.min(I0, v.detrazione_tetto * v.unita_immobiliari) / rate, vuoto(v.irpef_capiente) ? Infinity : +v.irpef_capiente);
    const tasse = v._imposte || a.terzo, am = v.ammortamento / 100;
    let iper = 0;
    if (tasse && !a.terzo && v._si(v.iper, false)) {
      const bfv = Math.min(Cfv, kw * (gradino(v.iper_modulo === "c" ? v.tab_iper_c : v.tab_iper_b, kw) || 0)), bb = Math.min(Cbat, bfv * (gradino(v.tab_iper_alfa, kw) || 0)), X = (bfv + bb) * (1 - contr), q = v.iper_aliquote;
      iper = q[0] / 100 * Math.min(X, 2.5e6) + q[1] / 100 * Math.min(pos(X - 2.5e6), 7.5e6) + q[2] / 100 * Math.min(pos(X - 1e7), 1e7);
    }
    const De = a.terzo ? 0 : I0 * v.quota_debito / 100, ti = (v.tasso_debito || 0) / 100, Nd = Math.round(v.durata_debito), rata = De > 0 ? (ti > 0 ? De * ti / (1 - (1 + ti) ** -Nd) : De / Nd) : 0;
    // anni
    const P1 = e.P * en, A1d = (Adf[0] + Adf[1] + Adf[2]) * en, A1s = (Asf[0] + Asf[1] + Asf[2]) * en, I1 = e.I * en, car1 = e.car * en;
    const flussi = [-I0 + De], voci = [], dscr = [];
    const primaDebito = [-I0];
    let costiAtt = I0, beneficiAtt = 0, foDebito = 0, energiaAtt = 0, co2 = 0;
    for (let n = 1; n <= vita; n++) {
      const fp = n === 1 ? 1 : (1 - v.degrado_1 / 100) * (1 - v.degrado / 100) ** (n - 2), fb = (1 - v.degrado_batteria / 100) ** (n - 1 - aniB * Math.min(Math.floor((n - 1) / aniB), Kb));
      const Pn = P1 * fp, An = A1d * fp + A1s * fb, In = pos(I1 * fp + car1 * (fp - fb)), Rn = pos(e.C - An), En = In / 1000, qi = I1 > 0 ? In / I1 : 0;
      const ii = (1 + infl) ** (n - 1), ip = ((1 + infl) * (1 + gp)) ** (n - 1), ie = ((1 + infl) * (1 + gi)) ** (n - 1);
      let risp = (rdd * fp + rds * fb + rpot) * ip, vend, inc = 0, val = 0, cgse = 0;
      if (scen === "mercato") vend = en * (Ifa[0] * pm[0] + Ifa[1] * pm[1] + Ifa[2] * pm[2]) * qi * ie;
      else if (scen === "ferx" && kw <= 1000 && n <= 20) vend = En * fn * tx * (1 - fx) + En * (1 - fn) * pz1 * ie;
      else if (scen === "ssp" && n <= Nssp) {
        const oe = oe1 * (e.R > 0 ? Rn / e.R : 0) * ip, cei = En * pz1 * ie;
        vend = Math.min(oe, cei) + cusf * Math.min(In, Rn) / 1000 + (v._si(v.ssp_liquida, true) ? pos(cei - oe) : 0) - corrSsp(kw);
      } else vend = rid(En, n);
      if (cer) { inc = n <= Ntip ? inc1 * en * qi : 0; val = val1 * en * qi * ii; cgse = corrCer(kw); }
      vend *= k.immessa;
      if (a.terzo) risp = a.terzo.ricavo * ip * (e.A > 0 ? An / e.A : 0);
      const cost = annui * ii + cgse * k.annui;
      const sost = (v.anno_inverter > 0 && n % v.anno_inverter === 0 && n / v.anno_inverter <= Ki ? (v.costo_inverter * a.pac + v.quota_revisione / 100 * Cfv) * ivaS * ii : 0)
        + (a.capacita > 0 && n % aniB === 0 && n / aniB <= Kb ? Cbat * v.costo_sostituzione_batteria / 100 * iva(v.iva_batteria) * ii : 0);
      const fine = n === vita ? v.valore_residuo / 100 * Cfv - v.costo_smaltimento * kw * ii : 0;
      const det1 = n <= rate ? detr : 0, altro = !a.terzo && n <= v.altro_beneficio_anni ? v.altro_beneficio : 0, affitto = a.terzo ? v.affitto_tetto * ii : 0;
      const qa = pos(Math.min(am, 1 - am * (n - 1)));
      const res = De > 0 && n <= Nd ? (ti > 0 ? De * (1 + ti) ** (n - 1) - rata * ((1 + ti) ** (n - 1) - 1) / ti : 0) : 0, inter = res * ti, rt = n <= Nd ? rata : 0;
      const bs = risp + vend + val + altro + (v._tipTassata || a.terzo ? inc : 0) - cost - sost + fine - affitto - I0 * qa;
      const irap = tasse ? v.irap / 100 * bs : 0, ires = tasse ? v.ires / 100 * (bs - inter - iper * qa) : 0;
      const fo = risp + vend + inc + val + det1 + altro - cost - sost + fine - affitto - irap - ires;
      flussi.push(fo - rt); primaDebito.push(fo);
      if (rt > 0) dscr.push(fo / rt);
      const d = (1 + rn) ** n;
      if (De > 0 && n <= Nd) foDebito += fo / (1 + ti) ** n;
      beneficiAtt += (risp + vend + inc + val + det1 + altro) / d; costiAtt += (cost + sost - fine) / d; energiaAtt += Pn / d; co2 += (An * v.co2_rete + In * v.co2_immessa) / 1e6;
      voci.push({ anno: n, produzione: Pn, autoconsumo: An, immissione: In, risparmio: risp, vendita: vend, incentivo: inc, valorizzazione: val, detrazione: det1, altri_benefici: altro,
        costi: -cost - affitto, sostituzioni: -sost, fine_vita: fine, imposte: -(irap + ires), rata: -rt, flusso: fo - rt });
    }
    const ind = indicatori(flussi, rn), u = voci[0], tp = tir(primaDebito);
    const altri = { tir_progetto: tp === null ? null : 100 * tp, tirm: tirModificato(flussi, rn), indice_profitto: I0 > 0 ? ind.van / I0 : null, benefici_costi: costiAtt > 0 ? beneficiAtt / costiAtt : null,
      rendita_annua: tasso > 0 ? ind.van * tasso / (1 - (1 + tasso) ** -vita) : ind.van / vita, roi: I0 > 0 ? 100 * som(flussi) / I0 : null, llcr: De > 0 ? foDebito / De : null };
    return { investimento: I0, investimento_fv: Cfv, investimento_batteria: Cbat, iva_a_carico: lordo - Cfv - Cbat, contributo: lordo - I0, costo_kwp: K.costo_kwp, risparmio_1: u.risparmio, ricavi_1: u.vendita + u.incentivo + u.valorizzazione, vendita_1: u.vendita, incentivi_1: u.incentivo, valorizzazione_1: u.valorizzazione,
      costi_1: -u.costi, detrazione_annua: detr, flussi, ...ind, ...altri, tir_reale: ind.tir === null ? null : 100 * ((1 + ind.tir / 100) / (1 + infl) - 1), lcoe: energiaAtt > 0 ? costiAtt / energiaAtt : null, tasso_nominale: 100 * rn, debito: De, rata,
      dscr_minimo: dscr.length ? Math.min(...dscr) : null, dscr_medio: dscr.length ? dscr.reduce((s, x) => s + x, 0) / dscr.length : null, durata_batteria: a.capacita > 0 ? aniB : null, anni_tariffa: cer ? Ntip : scen === "ferx" ? 20 : scen === "ssp" ? Nssp : null,
      tariffa_media: incMedio, quota_oltre_obbligo: fn, condivisa: cond, prezzo_immessa_medio: e.I > 0 ? (u.vendita + u.incentivo + u.valorizzazione) / (I1 / 1000) : null, spesa_senza_impianto: null, voci, co2_vita: co2, mancaPZ, problemi };
  }

  // ------------------------------------------------------------------ preparazione oraria comune a calcola e confronti
  const copie = [];                 // le ultime due produzioni: inverter di riferimento e inverter scelto
  function prepara_ore(ing) {
    const M = FV(), v = valoriPieni(ing.valori), s = ing.serie || {};
    if (!s.irradianza || s.irradianza.length !== ORE) return { v, s, errore: "irradianza" };
    if (!(v._kwp > 0)) return { v, s, errore: "potenza_kwp" };
    const campi = [1, 2, 3].map((k) => { const x = k === 1 ? "" : `_${k}`; return { kwp: pos(+v[`potenza_kwp${x}`] || 0), inclinazione: +v[`inclinazione${x}`], azimut: +v[`azimut${x}`], ombre: +v[`ombre${x}`] || 0 }; });
    const impianto = { gamma: v.gamma, noct: v.noct, perdite: v.perdite, dc_ac: v.dc_ac, potenza_ac: v.potenza_ac, rendimento_inverter: v.rendimento_inverter, soglia_avvio: v.soglia_avvio, curva_inverter: v.curva_inverter,
      albedo: v.albedo.map((x) => (vuoto(x) ? 0.2 : x)), bifaccialita: v.bifaccialita, trasposizione: v.trasposizione, fornitura: v.fornitura, cavo_lunghezza: v.cavo_lunghezza, cavo_sezione: v.cavo_sezione, perdita_distacchi: v.perdita_distacchi,
      riferimento: v.riferimento_orario_meteo, ora_legale: v._si(v.ora_legale, true), festivo_4_ottobre: vuoto(v.festivo_4_ottobre) ? null : v._si(v.festivo_4_ottobre, true), festivi: v.festivi.filter(Boolean),
      temperatura_mensile: v.temperatura_mensile, escursione_mensile: v.escursione_mensile };
    v.modo_consumi = modoConsumi(v, s);
    const produci = (imp) => {
      const chiave = JSON.stringify([v.lat, v.lon, v.anno, campi, imp]);
      let k = copie.find((c) => c.chiave === chiave && c.ghi === s.irradianza && c.dhi === s.irradianza_diffusa && c.t === s.temperatura);
      if (!k) {
        k = { chiave, ghi: s.irradianza, dhi: s.irradianza_diffusa, t: s.temperatura, dati: M.produzione({ lat: v.lat, lon: v.lon, anno: v.anno, meteo: { ghi: s.irradianza, dhi: s.irradianza_diffusa, t: s.temperatura }, campi, impianto: imp }) };
        copie.push(k); if (copie.length > 2) copie.shift();
      }
      return k.dati;
    };
    const rif = produci(impianto), cal = rif.calendario, cb = consumoBase(v, s, cal), membri = s.curva_membri && s.curva_membri.length === ORE ? s.curva_membri : null;
    let Cq = null, spostati = 0, pdc = 0;
    if (cb.c) { Cq = cb.c; for (let h = 0; h < ORE; h++) Cq[h] *= v.fattore_consumi; pdc = pompaCalore(v, cal, rif.temperatura, Cq); }
    const x = { v, s, rif, cal, Cq, cb, pdc, campi, impianto, membri, z: quoteQuarti(v, s) };
    // inverter: quello scritto, oppure il rapporto DC/AC con il VAN più alto
    let p = rif, scelto = null;
    if (v.scelta_inverter === "ottimizzata") {
      x.dcac = confrontoInverter(x);
      for (const y of x.dcac) if (y.van !== null && (scelto === null || y.van > scelto.van)) scelto = y;
      if (scelto) p = produci({ ...impianto, potenza_ac: scelto.potenza_ac });
    }
    let C = Cq;
    if (Cq && v.quota_spostabile > 0) { C = Float64Array.from(Cq); spostati = spostaCarichi(v, p.ac, C); }
    return Object.assign(x, { p, C, spostati, scelto, extra: v.costo_inverter * (p.pac - rif.pac), q: { P: p.ac, Q: p.quarti, z: x.z, Tinv: p.tagliata, Pinv: p.inverter, pac: p.pac } });
  }
  const economiaSeCePrezzo = (v, C) => { const ok = C !== null && !vuoto(v.prezzo_f1); return (e, a) => { if (!ok) return null; const r = economia(v, e, a); return r.errore ? null : r; }; };
  const lista = (l) => l.filter((y) => !vuoto(y));
  const rigaConfronto = (b, r) => ({ produzione: b.P, autoconsumo: b.A, autoconsumo_pct: b.P > 0 ? 100 * b.A / b.P : null, autosufficienza_pct: b.C > 0 ? 100 * b.A / b.C : null, immissione: b.imm, prelievo: b.pre, tagliata: b.Tinv + b.Tlim,
    investimento: r && r.investimento, risparmio_1: r && r.risparmio_1, ricavi_1: r && r.ricavi_1, van: r && r.van, tir: r && r.tir, pbt: r && r.pbt });
  // rapporti DC/AC, solo fotovoltaico, consumi prima degli spostamenti: parte sempre dall'inverter di riferimento (quello scritto)
  function confrontoInverter(x) {
    const { v, rif, cal, Cq, membri } = x, kwp = rif.kwp, eco = economiaSeCePrezzo(v, Cq), C = Cq || V(), k0 = rif.caduta / 100 / rif.pac, out = [];
    for (const r0 of lista(v.dc_ac_confronto)) {
      const pac = kwp / r0, y = FV().versoRete(rif.utile, rif.fattori, pac, k0, v.perdita_distacchi);
      const b = bilancio({ Q: y.quarti, z: x.z, Tinv: y.tagliata, Pinv: y.inverter, pac }, C, v, cal, { scaldacqua: false, membri }), r = eco(energieDi(b), { kwp, pac, capacita: 0, extra: v.costo_inverter * (pac - rif.pac) });
      out.push({ dc_ac: r0, potenza_ac: pac, ...rigaConfronto(b, r), tagliata: b.Tinv });
    }
    return out;
  }
  const energieDi = (b) => ({ P: b.P, C: b.C, I: b.imm < 1e-3 ? 0 : b.imm, R: b.pre, A: b.A, car: b.car, cicli: b.cicli, maxC: b.maxC, maxR: b.maxR, Ad: b.Ad, As: b.As, Im: b.Im, Ic: b.Ic, Rm: b.Rm });

  // ------------------------------------------------------------------ calcolo principale
  function calcola(ing) {
    const x = prepara_ore(ing), { v, p, q, cal, C, cb } = x, avv = [];
    if (x.errore) {
      const testo = x.errore === "irradianza" ? "Mancano i dati del sole: scegli il comune o carica il tuo file." : "Scrivi la potenza dell'impianto.";
      return { ore: null, mesi: null, fasce: null, anno: null, giorno_tipo: null, taglie: [], capacita: [], dc_ac: [], sensibilita: [], economia: null, terzo: null, ambiente: null, obbligo: { potenza_minima: potenzaMinima(v), rispettato: null },
        avvisi: [{ codice: "dato_mancante", livello: "errore", campo: x.errore, testo }] };
    }
    const vuota = C === null, c = C || V(), b = bilancio(q, c, v, cal, { capacita: vuota ? 0 : +v.capacita || 0, potenza: v.potenza_batteria, ore: true, membri: x.membri, scaldacqua: !vuota });
    const O = b.ore, ore = { produzione: p.ac, consumo: O.consumo, autoconsumo: O.autoconsumo, da_batteria: O.da_batteria, in_batteria: O.in_batteria, immissione: O.immissione, prelievo: O.prelievo, soc: O.soc, tagliata: O.tagliata,
      origine_consumo: cb.origine || new Uint8Array(ORE), diretto: O.diretto, scaldacqua: O.scaldacqua, recuperata: O.recuperata, tagliata_limite: O.limite, condivisa: O.condivisa, piano: p.piano, temperatura: p.temperatura, fascia: cal.fascia };
    const NOMI = ["produzione", "consumo", "autoconsumo", "da_batteria", "in_batteria", "immissione", "prelievo", "tagliata", "condivisa", "scaldacqua"];
    const mesi = Array.from({ length: 12 }, (_, m) => ({ mese: m + 1, ...Object.fromEntries(NOMI.map((n) => [n, 0])), irradiazione_piano: 0 }));
    const fasce = { produzione: [0, 0, 0], consumo: [0, 0, 0], autoconsumo: [0, 0, 0], immissione: [0, 0, 0], prelievo: [0, 0, 0] }, gt = { produzione: matr(12, 24), consumo: matr(12, 24), autoconsumo: matr(12, 24) }, GM = FV().GIORNI_MESE;
    for (let h = 0; h < ORE; h++) {
      const m = cal.mese[h], f = cal.fascia[h], M = mesi[m];
      for (const n of NOMI) M[n] += ore[n][h];
      M.irradiazione_piano += p.piano[h] / 1000;
      for (const n in fasce) fasce[n][f] += ore[n][h];
      for (const n in gt) gt[n][m][cal.ora[h]] += ore[n][h] / GM[m];
    }
    const kwp = p.kwp, H = p.irradiazione, mensile = mesi.reduce((s, m) => s + Math.min(m.produzione, m.consumo), 0);
    const pesata = p.perCampo.reduce((s, k) => s + k.kwp * k.piano, 0);
    const anno = { produzione: b.P, resa: b.P / kwp, pr: pesata > 0 ? b.P / pesata : null, irradiazione_piano: H, consumo: vuota ? null : b.C, autoconsumo: vuota ? null : b.A, diretto: vuota ? null : b.D, scaldacqua: b.q, da_batteria: b.sca, in_batteria: b.car,
      autoconsumo_pct: vuota || !(b.P > 0) ? null : 100 * b.A / b.P, autosufficienza_pct: vuota || !(b.C > 0) ? null : 100 * b.A / b.C, immissione: vuota ? null : b.imm, prelievo: vuota ? null : b.pre, tagliata: b.Tinv + b.Tlim, tagliata_inverter: b.Tinv, tagliata_limite: b.Tlim,
      recuperata: b.carT, picco_prelievo: vuota ? null : b.maxR, picco_immissione: vuota ? null : b.maxI, picco_consumo: vuota ? null : b.maxC, picco_produzione: 4 * massimo(p.quarti), cicli: b.cicli, ore_oltre_impegnata: vuoto(v.potenza_impegnata) || vuota ? null : b.oreOltre,
      condivisa: v.scenario === "cer" && !vuota ? som(b.Ic) : null, autoconsumo_mensile: vuota ? null : mensile, autoconsumo_mensile_pct: vuota || !(b.P > 0) ? null : 100 * mensile / b.P, carichi_spostati: x.spostati, pompa_calore: x.pdc,
      potenza_kwp: kwp, potenza_ac: p.pac, dc_ac: kwp / p.pac, inverter_ottimizzato: x.scelto !== null, consumi_da: v.modo_consumi, caduta_tensione_pct: p.caduta, superficie_moduli: kwp * 1000 / v.potenza_modulo * v.lato_lungo * v.lato_corto / 1e6,
      ore_misurate: cb.origine && v.modo_consumi === "curva" ? cb.origine.reduce((s, o) => s + (o === 0 ? 1 : 0), 0) : null, ore_ricostruite: cb.mancanti ?? null };
    const campi = p.perCampo.map((k, i) => ({ campo: i + 1, kwp: k.kwp, inclinazione: k.inclinazione, azimut: k.azimut, produzione: k.kwh, resa: k.kwh / k.kwp, irradiazione_piano: k.piano, pr: k.piano > 0 ? k.kwh / k.kwp / k.piano : null }));
    // economia
    let eco = null, terzo = null;
    if (!vuota && !vuoto(v.prezzo_f1)) {
      const e = energieDi(b), a = { kwp, pac: p.pac, capacita: +v.capacita || 0, extra: x.extra };
      eco = economia(v, e, a);
      if (eco.errore) { avv.push(manca(eco.errore)); eco = null; }
      else {
        const iv = v._ivaDetraibile ? 1 : 1 + v.iva_bolletta / 100, fc = fasce.consumo;
        eco.spesa_senza_impianto = (fc[0] * v.prezzo_f1 + fc[1] * v.prezzo_f2 + fc[2] * v.prezzo_f3) * iv;
        eco.spesa_fissa = (v.quota_fissa + v.quota_potenza * (vuoto(v.potenza_impegnata) ? 0 : v.potenza_impegnata)) * iv;
        eco.per_consumatore = v.scenario === "cer" && v.n_consumatori > 0 && v.quota_produttore > 0 ? (eco.incentivi_1 + eco.valorizzazione_1) * (100 / v.quota_produttore - 1) / v.n_consumatori : null;
        if (v._si(v.terzo, false)) terzo = terzoInvestitore(v, e, a);
      }
    } else { if (vuota) avv.push(manca(cb.errore)); if (vuoto(v.prezzo_f1)) avv.push(manca("prezzo_f1")); }
    const A = vuota ? 0 : b.A, I = vuota ? 0 : b.imm, R = vuota ? 0 : b.pre;
    const ambiente = { co2_evitata: vuota ? b.P * v.co2_immessa / 1e6 : (A * v.co2_rete + I * v.co2_immessa) / 1e6, tep: b.P * v.tep / 1000, ep_nren: b.P * v.fp_nren / 1000, ep_tot: b.P * v.fp_tot / 1000, co2_netta: vuota ? null : (R * v.co2_rete - I * v.co2_immessa) / 1e6,
      co2_alternativa: vuoto(v.co2_alternativo) ? null : b.P * v.co2_alternativo / 1e6, ritorno_energetico: vuoto(v.energia_incorporata) ? null : v.energia_incorporata / (anno.resa * v.fp_nren),
      co2_vita: eco ? eco.co2_vita - (vuoto(v.co2_incorporata) ? 0 : v.co2_incorporata * kwp / 1000) : null };
    const P0 = potenzaMinima(v), obbligo = { potenza_minima: P0, rispettato: P0 === null ? null : kwp >= P0 - 1e-9 };
    const consuntivo = [["produzione", v.produzione_misurata], ["prelievo", v.prelievo_misurato], ["immissione", v.immissione_misurata]].flatMap(([n, m]) =>
      m.map((mis, i) => ({ voce: n, mese: i + 1, misurata: mis, simulata: vuota && n !== "produzione" ? null : mesi[i][n] })).filter((r) => !vuoto(r.misurata) && r.simulata > 0).map((r) => ({ ...r, scarto_pct: 100 * (r.misurata / r.simulata - 1) })));
    const ris = { ore, mesi, fasce, anno, campi, giorno_tipo: gt, taglie: [], capacita: [], dc_ac: [], sensibilita: [], economia: eco, terzo, ambiente, obbligo, consuntivo, avvisi: avv };
    avvisi(ris, x);
    return ris;
  }
  const TESTI_MANCA = { consumo_annuo: "Scrivi il consumo di un anno (kWh, dalla bolletta) per vedere autoconsumo e convenienza.", prezzo_f1: "Scrivi quanto paghi ogni kWh (solo la parte che dipende dai consumi) per vedere la convenienza.",
    curva_consumi: "Carica la curva di carico, oppure scegli un altro modo per i consumi.", profilo_f: "Il profilo dei consumi scelto è vuoto.", prezzo_mercato_f1: "Scrivi il prezzo di vendita in F1 per lo scenario «mercato».",
    prezzo_zonale: "Per lo scambio sul posto serve il prezzo zonale medio.", pun: "Per lo scambio sul posto serve il PUN medio." };
  function manca(campo) { return { codice: "dato_mancante", livello: "errore", campo, testo: TESTI_MANCA[campo] || (/^consumi_f/.test(campo) ? `Mancano tutti i consumi in fascia F${campo.slice(-1)}: scrivi 0 se non ce ne sono.` : `Manca un dato: ${campo}.`) }; }

  // ------------------------------------------------------------------ E7. terzo investitore
  function terzoInvestitore(v, e, a) {
    const f = perFascia(e.Ad).map((x, i) => x + perFascia(e.As)[i]), p = [v.prezzo_f1, v.prezzo_f2, v.prezzo_f3], iv = v._ivaDetraibile ? 1 : 1 + v.iva_bolletta / 100;
    const q = e.A > 0 ? Math.min(1, v.ppa_quota_max / 100 * e.C / e.A) : 0;
    const ipotesi = [0, 1, 2].map((j) => {
      const sc = [v.ppa_sconto, v.ppa_sconto_2, v.ppa_sconto_3][j];
      const pp = p.map((x, i) => (j === 0 ? (v.ppa_modo === "prezzo" ? (vuoto(v.ppa_prezzo) ? null : v.ppa_prezzo) : x * (1 - sc / 100)) : vuoto(v.ppa_prezzi_ipotesi[i][j - 1]) ? x * (1 - sc / 100) : v.ppa_prezzi_ipotesi[i][j - 1]));
      if (pp.some((x) => x === null)) return { ipotesi: j + 1, errore: "ppa_prezzo" };
      const ricavo = q * f.reduce((s, x, i) => s + x * pp[i], 0), cliente = q * f.reduce((s, x, i) => s + x * (p[i] - pp[i]), 0) * iv, r = economia(v, e, { ...a, terzo: { ricavo } });
      return { ipotesi: j + 1, prezzi: pp, sconto: vuoto(sc) ? null : sc, risparmio_cliente_1: cliente, ricavo_1: ricavo, investimento: r.investimento, van: r.van, tir: r.tir, pbt: r.pbt, flussi: r.flussi, cumulato: r.cumulato };
    });
    return { quota_venduta: 100 * q, ...ipotesi[0], ipotesi };
  }

  // ------------------------------------------------------------------ F. confronti
  const mediana = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
  function confronti(ing) {
    const x = prepara_ore(ing), { v, p, q, cal, C } = x, out = { taglie: [], capacita: [], dc_ac: [], sensibilita: [], scenari: [], batteria: null, tutto_sud: null };
    if (x.errore) return out;
    const M = FV(), kwp = p.kwp, X0 = x.extra, conPrezzo = C !== null && !vuoto(v.prezzo_f1);
    const eco = economiaSeCePrezzo(v, C), riga = rigaConfronto;
    // tutto a sud
    if (p.perCampo.length > 1 || Math.abs(p.perCampo[0].azimut) > 1) {
      const s = M.produzione({ lat: v.lat, lon: v.lon, anno: v.anno, meteo: { ghi: x.s.irradianza, dhi: x.s.irradianza_diffusa, t: x.s.temperatura }, campi: [{ kwp, inclinazione: x.campi[0].inclinazione || p.perCampo[0].inclinazione, azimut: 0, ombre: 0 }], impianto: x.impianto });
      out.tutto_sud = { produzione: s.totale, differenza_pct: s.totale > 0 ? 100 * (p.totale / s.totale - 1) : null };
    }
    if (C === null) return out;
    const solo = { scaldacqua: false, membri: x.membri }, scala = (k) => ({ Q: q.Q.map((y) => y * k), z: q.z, Tinv: q.Tinv.map((y) => y * k), Pinv: q.Pinv, pac: q.pac * k });
    for (const t of lista(v.taglie)) {
      const k = t / 100, b = bilancio(scala(k), C, v, cal, solo), r = eco(energieDi(b), { kwp: kwp * k, pac: p.pac * k, capacita: 0, extra: X0 * k });
      out.taglie.push({ taglia_pct: t, potenza: kwp * k, ...riga(b, r) });
    }
    out.dc_ac = x.dcac || confrontoInverter(x);
    let prec = null;
    for (const c of lista(v.capacita_confronto)) {
      const B = c * kwp, b = bilancio(q, C, v, cal, { capacita: B, membri: x.membri }), r = eco(energieDi(b), { kwp, pac: p.pac, capacita: B, extra: X0 });
      const y = { kwh_per_kwp: c, capacita: B, ...riga(b, r), da_batteria: b.sca, cicli: b.cicli, kwh_per_kwh: B > 0 ? b.sca / B : null, recuperata: b.carT, valore_marginale: prec && r && prec.r && B > prec.B ? (r.risparmio_1 + r.ricavi_1 - prec.r.risparmio_1 - prec.r.ricavi_1) / (B - prec.B) : null };
      out.capacita.push(y); prec = { B, r };
    }
    // capacità suggerita: eccedenza del giorno contro prelievo senza sole
    const cap = +v.capacita || 0, b0 = bilancio(q, C, v, cal, { ore: true, membri: x.membri }), su = [], no = [];
    for (let g = 0; g < ORE; g += 24) { let a = 0, n = 0; for (let h = g; h < g + 24; h++) { a += b0.ore.immissione[h] + b0.ore.limite[h]; if (q.P[h] === 0) n += b0.ore.prelievo[h]; } su.push(a); no.push(n); }
    out.batteria = { capacita_suggerita: Math.min(mediana(su), mediana(no)) / Math.sqrt(v.rendimento_batteria / 100), eccedenza_mediana: mediana(su), prelievo_notturno_mediano: mediana(no) };
    if (!conPrezzo) return out;
    const b1 = cap > 0 ? bilancio(q, C, v, cal, { capacita: cap, potenza: v.potenza_batteria, membri: x.membri }) : b0, e = energieDi(b1), a = { kwp, pac: p.pac, capacita: cap, extra: X0 }, r = eco(e, a);
    if (!r) return out;
    if (cap > 0) {
      const r0 = eco(energieDi(b0), { kwp, pac: p.pac, capacita: 0, extra: X0 }), fl = r.flussi.map((y, i) => y - r0.flussi[i]), ind = indicatori(fl, r.tasso_nominale / 100);
      Object.assign(out.batteria, { investimento: r.investimento - r0.investimento, van: ind.van, tir: ind.tir, pbt: ind.pbt, flussi: fl, cumulato: ind.cumulato, durata: r.durata_batteria, van_senza: r0.van });
      // la stessa spesa in moduli
      const ck = r.costo_kwp, kk = ck > 0 ? 1 + r.investimento_batteria / ck / kwp : 1, bm = bilancio(scala(kk), C, v, cal, { membri: x.membri }), rm = eco(energieDi(bm), { kwp: kwp * kk, pac: p.pac * kk, capacita: 0, extra: X0 * kk });
      out.batteria.stessa_spesa_moduli = rm && { potenza_in_piu: kwp * (kk - 1), van: rm.van - r0.van };
    }
    const S = (nome, bassoT, altoT, lo, hi) => out.sensibilita.push({ nome, testo_basso: bassoT, testo_alto: altoT, van_basso: eco(e, { ...a, ...lo }).van, van_alto: eco(e, { ...a, ...hi }).van, van: r.van });
    S("Prezzo dell'energia che non compri", "−20 %", "+20 %", { k: { prezzo: 0.8 } }, { k: { prezzo: 1.2 } });
    S("Energia prodotta", "−10 %", "+10 %", { k: { energia: 0.9 } }, { k: { energia: 1.1 } });
    S("Costo dell'impianto", "−20 %", "+20 %", { k: { costo: 0.8 } }, { k: { costo: 1.2 } });
    S("Costi di ogni anno", "−20 %", "+20 %", { k: { annui: 0.8 } }, { k: { annui: 1.2 } });
    S("Valore dell'energia immessa", "−20 %", "+20 %", { k: { immessa: 0.8 } }, { k: { immessa: 1.2 } });
    S("Tasso di sconto", "−1 punto", "+1 punto", { tasso: v.tasso_sconto - 1 }, { tasso: v.tasso_sconto + 1 });
    for (let j = 0; j < 4; j++) {
      const t = j ? v.scenari_tasso_sconto[j - 1] : v.tasso_sconto, g = j ? v.scenari_crescita_prezzo[j - 1] : v.crescita_prezzo;
      if (vuoto(t) || vuoto(g)) continue;
      const y = eco(e, { ...a, tasso: t, crescita: g });
      out.scenari.push({ scenario: j, tasso_sconto: t, crescita_prezzo: g, van: y.van, tir: y.tir, pbt: y.pbt, pbt_attualizzato: y.pbt_attualizzato });
    }
    return out;
  }

  // ------------------------------------------------------------------ avvisi
  // numeri all'italiana: numeri.js, che le pagine caricano nella testa
  const NUM = () => radice.EUGENIO_NUMERI || (typeof require === "function" ? require("./numeri.js") : null);
  const nI = (x, d = 0) => NUM().formato(x, d);
  function avvisi(ris, x) {
    const { v, p, cb, cal, s } = x, a = ris.avvisi, y = ris.anno, e = ris.economia, kwp = y.potenza_kwp, si = v._si, sc = v.scenario, C = y.consumo !== null;
    const metti = (codice, livello, campo, testo) => a.push({ codice, livello, campo, testo });
    // ore e meteo
    if (p.oreMeteoMancanti > 0) metti("meteo_mancante", "avviso", "irradianza", `Mancano ${nI(p.oreMeteoMancanti)} ore di dati del sole: in quelle ore la produzione vale zero.`);
    if (p.oreSenzaDiffusa > 0) metti("diffusa_stimata", "nota", "irradianza_diffusa", "La radiazione diffusa manca in alcune ore: è stimata da quella globale.");
    if (cal.bisestile) metti("bisestile", "nota", "anno", `Il ${v.anno} è bisestile: il 29 febbraio non è nel calcolo.`);
    // impianto
    if (y.pr > 0.85) metti("pr_alto", "avviso", "perdite", `Indice di prestazione ${nI(100 * y.pr)} %: di solito resta sotto l'85 %. Controlla le perdite e i dati del modulo.`);
    const veri = x.campi.filter((c) => c.kwp > 0);
    for (const k of ris.campi) {                // rispetto al sole che arriva su quel piano: est, ovest e facciate non danno falsi avvisi
      const om = veri[k.campo - 1].ombre;
      if (om > 50) metti("ombre_forti", "avviso", "ombre", `Campo ${k.campo}: con le ombre l'impianto rende meno della metà. Valuta un altro posto.`);
      else if (k.pr < 0.65 * (1 - om / 100)) metti("resa_bassa", "avviso", "perdite", `Campo ${k.campo}: resa di ${nI(k.resa)} kWh/kWp, bassa per quel tetto. Controlla perdite, inverter e modulo.`);
    }
    const sud = 1400 - (v.lat - 38) * 25;       // ordine di grandezza a sud: circa 1.400 kWh/kWp in Sicilia, 1.200-1.250 al nord
    if (p.oreMeteoMancanti === 0 && !(v.bifaccialita > 0) && ris.campi.some((k) => k.resa > sud * 1.25)) metti("resa_alta", "avviso", "irradianza", "La resa è più alta del solito per questa latitudine: controlla i dati del sole.");
    const rap = kwp / y.potenza_ac;
    if (rap > 1.3) metti("dc_ac_alto", "avviso", "dc_ac", `Moduli e inverter sono in rapporto ${nI(rap, 2)}: si perdono almeno ${nI(y.tagliata_inverter)} kWh all'anno (gli sbalzi più brevi di un quarto d'ora non si vedono).`);
    if (rap <= 1 && v.scelta_inverter !== "ottimizzata") metti("dc_ac_basso", "nota", "dc_ac", "L'inverter è grande quanto i moduli o di più: di solito ne basta uno più piccolo.");
    if (v.scelta_inverter === "ottimizzata") {
      const l = lista(v.dc_ac_confronto), r = x.scelto && x.scelto.dc_ac;
      if (!x.scelto) metti("inverter_ottimo", "avviso", "scelta_inverter", "Per scegliere l'inverter più conveniente servono i consumi e il prezzo dell'energia: per ora è usato quello scritto.");
      else metti("inverter_ottimo", "nota", "scelta_inverter", `Inverter scelto dal calcolo: ${nI(y.potenza_ac, 1)} kW, rapporto ${nI(r, 2)}.${r === Math.max(...l) || r === Math.min(...l) ? " È l'ultimo valore della lista: aggiungine altri nel gruppo 10 per cercare oltre." : ""} Il calcolo è a quarti d'ora: gli sbalzi più brevi fanno tagliare ancora qualcosa, quindi controlla la taglia con il fornitore.`);
    }
    if (y.tagliata_limite > 0.1 * y.produzione) metti("limite_immissione", "avviso", "limite_immissione", `Il limite di immissione fa perdere il ${nI(100 * y.tagliata_limite / y.produzione)} % della produzione.`);
    if (v.capacita > 0 && y.tagliata_limite > 0) metti("limite_batteria", "nota", "limite_immissione", "La batteria si riempie dalle prime ore di sole: chi la programma per le ore oltre il limite recupera di più.");
    if (!vuoto(v.area_copertura)) {
      const max = (v.area_copertura + (v.area_facciata || 0)) / v.m2_per_kwp;
      y.potenza_installabile = max; if (C && y.consumo > 0) y.quota_massima_pct = Math.min(100, 100 * max * y.resa / y.consumo);
      if (kwp > max + 1e-9) metti("superficie", "avviso", "area_copertura", `Sulla superficie indicata ci stanno circa ${nI(max, 1)} kWp, meno dei ${nI(kwp, 1)} chiesti.`);
    }
    if (y.caduta_tensione_pct > 2) metti("cavo", "avviso", "cavo_sezione", `Caduta di tensione del ${nI(y.caduta_tensione_pct, 1)} % a piena potenza: valuta un cavo più grosso o più corto.`);
    if (v.cavo_lunghezza > 0 && !(v.cavo_sezione > 0)) metti("cavo_sezione", "avviso", "cavo_sezione", "Scrivi la sezione del cavo: senza, la lunghezza non conta.");
    if (v.fornitura === "monofase" && y.potenza_ac > 6) metti("monofase", "avviso", "fornitura", "Oltre 6 kW serve di norma una fornitura trifase: chiedi al distributore.");
    if (v.fornitura === "trifase" && v.inverter_fase === "monofase" && y.potenza_ac > 6) metti("squilibrio", "avviso", "inverter_fase", "Un inverter monofase oltre 6 kW su una fornitura trifase crea squilibrio tra le fasi: chiedi al distributore.");
    if (v.capacita > 0 && v.fasi_batteria === "monofase" && v.fornitura === "trifase") metti("batteria_fase", "avviso", "fasi_batteria", "Batteria monofase su fornitura trifase: controlla che lo squilibrio tra le fasi sia ammesso.");
    if (si(v.controllo_stringhe, false)) stringhe(v, p, metti);
    const calo = 100 * (1 - v.degrado_1 / 100) * (1 - v.degrado / 100) ** (v.garanzia_anni - 2);
    if (!vuoto(v.garanzia_residua) && calo < v.garanzia_residua - 1e-9) metti("garanzia", "avviso", "degrado", `Con il calo scritto, all'anno ${v.garanzia_anni} resta il ${nI(calo, 1)} %: meno del ${nI(v.garanzia_residua, 1)} % garantito.`);
    // consumi e autoconsumo
    if (C) {
      if (cb.mancanti > 0) metti("ore_mancanti", cb.mancanti > 876 ? "avviso" : "nota", "curva_consumi", `Nella curva mancano ${nI(cb.mancanti)} ore: sono ricostruite ${cb.daFatture ? "dalle bollette" : "con la media di mese, fascia e ora"}.`);
      if (cb.nota && cb.nota.length) metti("bollette_mancanti", "avviso", `consumi_f${cb.nota[0][1] + 1}`, `Mancano ${cb.nota.length} valori mensili dei consumi: sono stimati dagli altri mesi.`);
      if (v.modo_consumi === "curva") {
        // solo mesi e fasce con la bolletta e senza ore mancanti
        const letto = new Float64Array(36), buco = new Uint8Array(36); let fatt = 0, mis = 0;
        for (let h = 0; h < ORE; h++) { const k = cal.mese[h] * 3 + cal.fascia[h], z = s.curva_consumi[h]; if (vuoto(z)) { if (cal.fisiche[h] > 0) buco[k] = 1; } else letto[k] += z; }
        [v.consumi_f1, v.consumi_f2, v.consumi_f3].forEach((l, f) => l.forEach((z, m) => { if (z > 0 && !buco[m * 3 + f]) { fatt += z; mis += letto[m * 3 + f]; } }));
        if (fatt > 0 && Math.abs(mis / fatt - 1) > 0.05) metti("curva_bollette", "avviso", "curva_consumi", `La curva e le bollette differiscono del ${nI(100 * (mis / fatt - 1))} % negli stessi mesi.`);
      } else metti("profilo_stimato", "nota", "profilo_f", "Le ore dei consumi vengono da un profilo tipico: con la curva di carico del distributore il risultato è molto più sicuro.");
      const semplice = !(v.capacita > 0) && !(v.quota_spostabile > 0) && !(y.scaldacqua > 0) && !(v.pdc_fabbisogno > 0), casa = v.tipo_soggetto === "abitazione_principale" || v.tipo_soggetto === "altra_abitazione";
      if (semplice && casa && y.autoconsumo_pct > 50 && y.produzione > 0.5 * y.consumo) metti("autoconsumo_alto", "avviso", "profilo_f", `Autoconsumo del ${nI(y.autoconsumo_pct)} % senza batteria: in una casa è raro. Controlla i consumi.`);
      if (semplice && !casa && v.posa === "copertura" && kwp <= 1000) {
        const mg = kwp <= 200 ? 40 : 22;
        if (y.autoconsumo_pct > 1.8 * mg) metti("autoconsumo_medio", "nota", "consumo_annuo", `Autoconsumo del ${nI(y.autoconsumo_pct)} %: in Italia gli impianti di questa taglia stanno in media intorno al ${mg} %. È possibile se i consumi di giorno sono alti.`);
      }
      const cop = Math.min(...ris.mesi.filter((m) => [12, 1, 2].includes(m.mese)).map((m) => (m.consumo > 0 ? m.produzione / m.consumo : 1)));
      if (y.produzione >= y.consumo) {
        metti("produzione_maggiore", "avviso", "potenza_kwp", "L'impianto produce più di quanto consumi: parti dai consumi veri della bolletta, non dai fabbisogni di APE o Legge 10.");
        if (cop < 0.4) metti("inverno", "avviso", "potenza_kwp", `Sull'anno la produzione copre i consumi, ma in un mese d'inverno arriva solo al ${nI(100 * cop)} %.`);
      }
      const senza = y.diretto + y.scaldacqua;
      if (y.autoconsumo_mensile > 1.15 * senza) metti("mensile_orario", "nota", "", `Un bilancio mese per mese darebbe ${nI(y.autoconsumo_mensile)} kWh usati da te; a quarti d'ora, senza batteria, sono ${nI(senza)}.`);
      if (y.ore_oltre_impegnata > 0) metti("potenza_impegnata", "avviso", "potenza_impegnata", `Il prelievo supera la potenza impegnata in ${nI(y.ore_oltre_impegnata)} ore, contando la media di ogni quarto d'ora.`);
      if (si(v.taglio_picchi, false) && vuoto(v.potenza_impegnata)) metti("taglio_picchi", "avviso", "potenza_impegnata", "Per tagliare i picchi serve la potenza impegnata.");
      if (y.scaldacqua > 0) metti("scaldacqua", "nota", "diverter", "L'energia per l'acqua calda vale quanto quella che lo stesso apparecchio prenderebbe dalla rete: se oggi usi il gas il risparmio è diverso.");
      if (v.capacita > 0 && y.cicli > 400) metti("cicli", "avviso", "capacita", `La batteria fa ${nI(y.cicli)} cicli all'anno, più di uno al giorno: controlla i dati.`);
      if (v.capacita > 0 && y.cicli < 100) metti("batteria_grande", "avviso", "capacita", `La batteria fa solo ${nI(y.cicli)} cicli all'anno: è grande per questo impianto.`);
    }
    const lontano = ris.consuntivo.find((r) => Math.abs(r.scarto_pct) > 10);
    if (lontano) metti("consuntivo", "avviso", { produzione: "produzione_misurata", prelievo: "prelievo_misurato", immissione: "immissione_misurata" }[lontano.voce], "In alcuni mesi i valori misurati si scostano oltre il 10 % dal calcolo. Per un confronto giusto usa il meteo dello stesso anno.");
    // obbligo
    const P0 = ris.obbligo.potenza_minima;
    if (P0 !== null) {
      if (kwp < P0 - 1e-9) metti("obbligo", "avviso", "potenza_kwp", `La potenza è sotto il minimo di legge di ${nI(P0, 1)} kW.`);
      else if (y.potenza_ac < P0) metti("obbligo_inverter", "nota", "potenza_ac", "L'inverter è sotto il minimo di legge, ma conta la somma dei moduli: scrivila nel progetto.");
    } else if (si(v.obbligo_attivo, false)) metti("obbligo_superficie", "avviso", "superficie_pianta", "Scrivi la superficie in pianta per calcolare la potenza minima di legge.");
    if (v.posa === "terra") metti("terra", "avviso", "posa", "In area agricola gli impianti a terra hanno limiti di legge, e un impianto a terra non vale per l'obbligo sugli edifici.");
    // vendita, costi, incentivi
    if (e) {
      const soglia = sc === "cer" ? Math.min(100, v.pmg_soglia) : v.pmg_soglia;
      if (e.mancaPZ && sc !== "mercato" && !(sc === "ferx" && kwp <= 1000 && e.quota_oltre_obbligo === 1 && v.vita <= 20)) {
        metti("prezzo_zonale", "avviso", "prezzo_zonale", `Senza prezzo zonale l'energia ${sc === "ferx" ? "fuori tariffa" : "immessa"} vale ${kwp <= soglia && sc !== "ferx" ? "solo il prezzo minimo garantito" : "zero o il solo minimo garantito"}: scrivi il tuo prezzo medio nelle ore di sole.`);
      }
      if (sc === "cer" && kwp > 100 && kwp <= 1000) metti("pmg_cer", "nota", "pmg_soglia", "Con la tariffa premio, oltre 100 kW, il prezzo minimo garantito non è contato: la delibera ARERA 280/07 lo dà agli impianti senza incentivi, e per le comunità non abbiamo trovato un chiarimento.");
      const rif = gradino(v.posa === "terra" ? v.tab_costo_terra : v.tab_costo_copertura, kwp / Math.max(1, v.n_impianti));
      if (!vuoto(v.costo_kwp) && rif && (v.costo_kwp < 0.7 * rif || v.costo_kwp > 1.5 * rif)) metti("preventivo", "avviso", "costo_kwp", `Il costo scritto è lontano dal riferimento di ${nI(rif)} €/kWp per questa taglia: controlla che cosa comprende il preventivo.`);
      if (!vuoto(v.spesa_annua) && e.spesa_senza_impianto > v.spesa_annua * 1.02) metti("prezzo_variabile", "avviso", "prezzo_f1", "Con i prezzi scritti la spesa supera quella della bolletta: usa solo la parte che dipende dai kWh, senza quote fisse.");
      const fissi = (vuoto(v.costi_fissi) ? (kwp <= 20 ? 20 : 1000) : +v.costi_fissi) + v.pulizia + (sc === "cer" ? v.costi_cer : 0);
      if (fissi > 0.2 * (e.risparmio_1 + e.ricavi_1)) metti("costi_fissi", "avviso", "costi_fissi", "I costi fissi superano un quinto dei benefici: su un impianto così pesano molto.");
      if (v.capacita > 0 && e.durata_batteria < v.vita) metti("sostituzione_batteria", "nota", "anni_batteria", `La batteria si cambia ogni ${e.durata_batteria} anni: il costo è nel calcolo.`);
      if (v.detrazione_aliquota > 0) {
        if (kwp > 20) metti("detrazione_20", "avviso", "detrazione_aliquota", "Oltre 20 kW la detrazione per la casa di norma non spetta: chiedi al commercialista.");
        if (v.anno_spesa >= 2027) metti("detrazione_2027", "avviso", "anno_spesa", "Per il 2027 valgono qui le aliquote già in legge (36 e 30 %): la legge di bilancio può cambiarle.");
        if (e.detrazione_annua > 0 && vuoto(v.irpef_capiente)) metti("irpef", "nota", "irpef_capiente", `La detrazione vale ${nI(e.detrazione_annua)} € all'anno solo se paghi almeno altrettanta IRPEF.`);
      }
      if (v.contributo > 40 && (sc === "cer" || sc === "ferx")) metti("contributo_40", "avviso", "contributo", "Con questa tariffa il contributo a fondo perduto non può superare il 40 %.");
      if (si(v.iper, false)) {
        if (!v._imposte) metti("iper_soggetto", "avviso", "iper", "L'iperammortamento vale solo per chi paga l'IRES: qui non è contato.");
        else if (y.produzione > 1.05 * y.consumo) metti("iper_105", "avviso", "iper", "Per l'iperammortamento la producibilità non può superare il 105 % del fabbisogno: qui lo supera.");
      }
      if (v.quota_debito > 0) {
        if (vuoto(v.tasso_debito)) metti("tasso_debito", "errore", "tasso_debito", "Scrivi il tasso del finanziamento: per ora è contato a zero.");
        else if (e.dscr_minimo < 1) metti("dscr", "avviso", "quota_debito", "In qualche anno i benefici non bastano a pagare la rata.");
      }
      if (sc === "mercato" && y.immissione < 300000) metti("mercato_piccolo", "avviso", "scenario", "Con meno di circa 300 MWh immessi all'anno è difficile trovare un compratore: confronta con il ritiro dedicato.");
    }
    if ((sc === "cer" || sc === "ferx") && vuoto(v.zona_incentivi)) metti("zona", "avviso", "zona_incentivi", "Zona non indicata: è usata la tariffa del sud, la più bassa.");
    if (sc === "cer") {
      if (kwp > 1000) metti("cer_1mw", "errore", "potenza_kwp", "Oltre 1 MW per impianto la tariffa premio non c'è: è contata solo la vendita.");
      if (!x.membri) metti("quota_condivisa", "avviso", "quota_condivisa", `L'energia condivisa è stimata al ${nI(v.quota_condivisa)} % di quella immessa: con la curva dei membri si calcola ora per ora.`);
      if (String(v.data_esercizio || "") > "2027-12-31") metti("cer_scadenza", "avviso", "data_esercizio", "La tariffa premio è aperta fino al 31/12/2027: controlla se è stata prorogata.");
      if (!vuoto(v.data_cer) && v.data_esercizio < v.data_cer) metti("cer_date", "avviso", "data_cer", "L'impianto entra in esercizio prima della comunità: servono documenti con data certa.");
      if (anniTra(v.data_esercizio, v.data_adesione) > 0) metti("cer_adesione", "avviso", "data_adesione", "Gli anni passati tra l'entrata in esercizio e l'adesione si perdono.");
    }
    if (sc === "ferx" && kwp > 1000) metti("ferx_1mw", "errore", "potenza_kwp", "Oltre 1 MW questa tariffa non si prende in modo diretto: è contato il ritiro dedicato.");
    if (sc === "ssp") {
      if (vuoto(v.ssp_prima_firma)) metti("ssp_firma", "errore", "ssp_prima_firma", "Scrivi la data della prima convenzione di scambio sul posto: senza, è contato il ritiro dedicato.");
      metti("ssp_chiuso", "avviso", "scenario", "Lo scambio sul posto è chiuso ai nuovi impianti: vale solo per convenzioni già attive, al massimo per 15 anni.");
      if (kwp > 500) metti("ssp_500", "avviso", "potenza_kwp", "Lo scambio sul posto arriva a 500 kW.");
    }
    if (ris.terzo && ris.terzo.errore) metti("ppa_prezzo", "errore", "ppa_prezzo", "Scrivi il prezzo per kWh chiesto dal terzo.");
    const ordine = { errore: 0, avviso: 1, nota: 2 };
    a.sort((m, n) => ordine[m.livello] - ordine[n.livello]);
  }
  // tensioni di stringa: a vuoto con il freddo, di lavoro con le celle calde
  function stringhe(v, p, metti) {
    const n = v.moduli_in_serie;
    if ([n, v.voc, v.vmp, v.beta_voc].some(vuoto)) { metti("stringhe_dati", "avviso", "voc", "Per il controllo delle stringhe servono tensioni, coefficiente e numero di moduli in serie."); return; }
    let tmin = Infinity, caldo = -Infinity;
    for (let h = 0; h < ORE; h++) { if (p.temperatura[h] < tmin) tmin = p.temperatura[h]; if (p.piano[h] > 0) caldo = Math.max(caldo, p.temperatura[h] + p.piano[h] * (v.noct - 20) / 800); }
    const f = vuoto(v.temperatura_minima) ? tmin - 5 : +v.temperatura_minima, vf = n * v.voc * (1 + v.beta_voc * (f - 25) / 100), vc = n * v.vmp * (1 + v.gamma * (caldo - 25) / 100), vm = n * v.vmp * (1 + v.beta_voc * (f - 25) / 100);
    if (!vuoto(v.vdc_max) && vf > v.vdc_max) metti("stringhe_max", "errore", "moduli_in_serie", `Con ${nI(f)} °C la stringa arriva a ${nI(vf)} V, oltre i ${nI(v.vdc_max)} V dell'inverter: togli moduli.`);
    if (!vuoto(v.mppt_min) && vc < v.mppt_min) metti("stringhe_min", "avviso", "moduli_in_serie", `Con i moduli caldi la stringa scende a ${nI(vc)} V, sotto la zona di lavoro dell'inverter.`);
    if (!vuoto(v.mppt_max) && vm > v.mppt_max) metti("stringhe_mppt", "avviso", "moduli_in_serie", `Con il freddo la stringa lavora a ${nI(vm)} V, sopra la zona di lavoro dell'inverter.`);
  }

  const API = { modoConsumi, ORE, PROFILI, SABATO, FESTA, prepara, valoriPieni, calcola, confronti, potenzaMinima, tir, indicatori, ridCorr, corrCer, corrSsp };
  radice.EUGENIO_AUTOCONSUMO = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
