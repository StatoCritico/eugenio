"use strict";
// Progetto UTA: dai carichi alle batterie, estate e inverno insieme. Solo calcolo, niente DOM: window.EUGENIO_PROGETTO_UTA
// nel browser, require in node. Gemello Python: fase14-trattamento-aria/aria/progetto.py (prove di parità); formule scritte
// una volta sola in fase14-trattamento-aria/FORMULE_PROGETTO.md; ingressi in progetto_campi.csv (→ progetto_campi.js).
// Unità: °C, kg/kg, kW, kg/s di aria secca, Pa, UR %; portate in m³/h d'aria a 20 °C alla pressione del luogo.
(function (radice) {
  const nodo = typeof module !== "undefined" && module.exports;
  const P = radice.EUGENIO_PSICRO || require("./psicro.js");
  const CAMPI = radice.EUGENIO_PROGETTO_CAMPI || require("./progetto_campi.js");
  const NUM = () => radice.EUGENIO_NUMERI || require("./numeri.js");
  const fin = Number.isFinite, pos = (v) => Math.max(0, v);
  const R0 = P.R0, HV = P.H_VAPORE, EPS_X = 1e-7, T_IMM = [0, 60];   // immissioni realizzabili
  const RISERVA = { quota: 120, est_t: 32, est_ur: 50, inv_t: -5, inv_ur: 80 };   // senza comune e senza valori a mano

  const predefiniti = () => Object.fromEntries(CAMPI.map((c) => [c.nome, c.partenza]));
  // un campo serve solo se vale la sua condizione «quando» (| = oppure, & = e)
  function serve(campo, I) {
    return !campo.quando || campo.quando.split("|").some((g) => g.split("&").every((c) => { const [k, v] = c.split("="); return String(I[k]) === v; }));
  }
  const mescola = (a, b, f, p) => {                       // f = frazione in massa di a
    const x = f * a.x + (1 - f) * b.x, h = f * a.h + (1 - f) * b.h;
    return P.statoTX(P.tDaHX(h, x), x, p);
  };

  // ------------------------------------------------------------------ portata di mandata e aria esterna
  function portata(I, p) {
    const vref = P.RA * 293.15 / (p / 1000), kV = 3600 * vref;                 // m³/h per ogni kg/s
    const cpE = P.cpUmido(P.xDaUR(I.est_ta, I.est_ura, p)), cpI = P.cpUmido(P.xDaUR(I.inv_ta, I.inv_ura, p));
    const volume = I.superficie * I.altezza, avvisi = [];
    const criteri = [["persone", I.persone * I.oa_persona], ["ricambi", I.oa_ricambi * volume]].map(([nome, V]) => ({ nome, V }));
    let co2 = 0;
    if (I.co2_max > 0) { if (I.co2_max > I.co2_esterna) co2 = I.persone * I.co2_persona * 1000 / (I.co2_max - I.co2_esterna); else avvisi.push("co2_non_valida"); }
    criteri.push({ nome: "co2", V: co2 });
    const rin = criteri.reduce((a, c) => (c.V > a.V ? c : a), { nome: null, V: 0 });
    const primaria = I.modo === "primaria", calcolo = primaria || I.oa_modo === "calcolo";
    const carico = { estate: primaria ? 0 : I.est_qs / (cpE * I.est_dt) * kV, inverno: primaria ? 0 : I.inv_qs / (cpI * I.inv_dt) * kV };
    let V, comanda;
    if (fin(I.v_imposta)) { V = I.v_imposta; comanda = "imposta"; } else {
      V = Math.max(carico.estate, carico.inverno); comanda = carico.estate >= carico.inverno ? "carico_estate" : "carico_inverno";
      if (calcolo && rin.V > V) { V = rin.V; comanda = `rinnovo_${rin.nome}`; }
    }
    const base = { vref, volume, criteri, rinnovo: calcolo ? rin.V : null, comandaRinnovo: calcolo ? rin.nome : null, carico, avvisi };
    if (!(V > 0)) return { ...base, V: null, errore: primaria ? "rinnovo_nullo" : "carichi_nulli" };
    const VOA = primaria ? V : calcolo ? Math.min(V, rin.V) : V * I.oa_percento / 100;
    if (calcolo && V < rin.V - 1e-6) avvisi.push("portata_sotto_rinnovo");
    return { ...base, V, VOA, comanda, m: V / kV, mOA: VOA / kV, quota: VOA / V, ricambi: V / volume, ricambiEsterna: VOA / volume, errore: null };
  }

  // ------------------------------------------------------------------ batteria fredda che sceglie da sola come lavorare
  // modo: nessuno | sensibile (asciutta) | umidita (comanda la x di immissione) | temperatura (comanda la T, x più bassa del
  // necessario) | impossibile. doppia = efficienza (0–1) della batteria doppia attorno a questa: pre-raffredda e riscalda.
  function raffredda(ing, tObj, xObj, bf, m, p, doppia = 0) {
    const r = { modo: "nessuno", pre: ing, uscita: ing, dopo: ing, tADP: null, xADP: null, Qdoppia: 0, Qt: 0, Qs: 0, Ql: 0, condensa: 0, m };
    const chiudi = (modo, pre, t, x, tADP, xADP, q = 0) => {
      const uscita = P.statoTX(t, x, p), Qt = m * (pre.h - uscita.h), Ql = m * (pre.x - x) * R0;
      return { modo, pre, uscita, dopo: q > 0 ? P.statoTX(t + q, x, p) : uscita, tADP, xADP, Qdoppia: q > 0 ? m * (ing.h - pre.h) : 0,
        Qt, Ql, Qs: Qt - Ql, condensa: m * (pre.x - x) * 3600, m };
    };
    if (ing.x > xObj + EPS_X) {
      const xADP = (xObj - bf * ing.x) / (1 - bf);
      if (!(xADP > 1e-5)) return { ...r, modo: "impossibile", xADP };
      // retta ingresso–ADP; se finirebbe oltre la saturazione (aria in ingresso quasi satura) l'aria esce satura alla stessa x
      const tADP = P.tRugiada(xADP, p), ts = P.tRugiada(xObj, p), linea = tADP + bf * (ing.t - tADP), t1 = Math.max(linea, ts), manca = tObj - t1;
      if (manca >= -1e-9) {
        if (!(doppia > 0) || !(manca > 1e-6)) return chiudi("umidita", ing, t1, xObj, tADP, xADP);
        // calore spostato: fino al post che manca, al limite dell'efficienza e senza condensare nel pre-raffreddamento
        const k = P.cpUmido(xObj) / P.cpUmido(ing.x);
        const sposta = (bk) => Math.min(manca / (1 - bk), doppia * (ing.t - t1) / (1 - doppia * bk), pos(ing.t - ing.tdew) / k);
        let q = sposta(linea >= ts ? bf * k : 0);
        if (linea >= ts && linea - bf * k * q < ts) q = Math.min(tObj - ts, doppia * (ing.t - ts), pos(ing.t - ing.tdew) / k);
        return chiudi("umidita", P.statoTX(ing.t - k * q, ing.x, p), Math.max(linea - bf * k * q, ts), xObj, tADP, xADP, q);
      }
    }
    if (ing.t > tObj + 1e-9) {
      const tADP = (tObj - bf * ing.t) / (1 - bf), xADP = P.xSat(tADP, p);
      if (xADP >= ing.x) return chiudi("sensibile", ing, tObj, ing.x, null, null);
      return chiudi("temperatura", ing, tObj, Math.min(xADP + bf * (ing.x - xADP), P.xSat(tObj, p)), tADP, xADP);
    }
    return r;
  }

  // aria espulsa dopo il recuperatore: cede (o prende) quello che ha preso l'aria esterna; se satura, condensa a entalpia costante
  function espulsa(A, E, R, p) {
    const x = A.x - (R.x - E.x), h = A.h - (R.h - E.h), t = P.tDaHX(h, x);
    if (x <= P.xSat(t, p)) return { stato: P.statoTX(t, x, p), condensa: false };
    const ts = P.tSatDaH(h, p);
    return { stato: P.statoTX(ts, P.xSat(ts, p), p), condensa: true };
  }

  // umidità che si stabilisce davvero in ambiente se la macchina non porta la x richiesta
  function urAmbiente(I_, xImm, xE, A, d, quota, epsL, trattata, p) {
    if (Math.abs(I_.x - xImm) < 1e-6) return A.ur;
    const f = quota * (1 - epsL), x = !trattata && f > 1e-6 ? xE + d / f : I_.x + d;
    return P.statoTX(A.t, x, p).ur;
  }

  // ------------------------------------------------------------------ estate
  function estate(I, Po, p, E, sequenza) {
    const { m, mOA, quota: f } = Po, A = P.stato(I.est_ta, { ur: I.est_ura }, p), cpA = P.cpUmido(A.x), dtv = I.dt_ventilatore;
    const primaria = I.modo === "primaria", dLat = I.est_ql / (m * R0);
    const tImm = primaria ? (I.prim_immissione === "fredda" ? I.prim_t_est : A.t) : A.t - I.est_qs / (m * cpA);
    const xImm = A.x - dLat * (primaria ? I.prim_latente / 100 : 1), tObj = tImm - dtv;
    const motivi = [], eps = I.rec_eps_s / 100, epsL = I.rec_eps_l / 100;
    const recAttivo = (eps > 0 || epsL > 0) && mOA > 0 && (epsL > 0 ? E.h > A.h : E.t > A.t);
    const Rr = recAttivo ? P.statoTX(E.t + eps * (A.t - E.t), E.x + epsL * (A.x - E.x), p) : E;
    const punti = [["E", "aria esterna", E, mOA]], batterie = [];
    if (recAttivo) punti.push(["R", "dopo il recuperatore", Rr, mOA]);
    let modo, cur, Qdoppia = 0, post = 0, possibile = xImm > 0 && tImm > T_IMM[0];
    if (!(tImm > T_IMM[0])) motivi.push("portata_insufficiente"); else if (!possibile) motivi.push("x_impossibile");
    const fredda = (r, id, nome, prima) => {
      Qdoppia += r.Qdoppia;
      if (r.Qdoppia > 0) punti.push([prima, "dopo il pre-raffreddamento", r.pre, r.m]);
      if (r.Qt > 1e-9) { punti.push([id, nome, r.uscita, r.m]); batterie.push({ id: `fredda_${id}`, tipo: "fredda", ingresso: r.pre, uscita: r.uscita, m: r.m, Qt: r.Qt, Qs: r.Qs, Ql: r.Ql, condensa: r.condensa, tADP: r.tADP }); }
      if (r.Qdoppia > 0) punti.push(["D", "dopo la batteria doppia", r.dopo, r.m]);
    };
    if (sequenza === "B") {
      if (!(f > 0)) { possibile = false; motivi.push("b_senza_esterna"); }
      if (I.post_recupero === "doppia") motivi.push("b_senza_doppia");
      const xOA = f > 0 ? (xImm - (1 - f) * A.x) / f : NaN;
      const c1 = possibile ? raffredda(Rr, Infinity, xOA, I.bf, mOA, p) : { modo: "impossibile", uscita: Rr, m: mOA, Qt: 0, Qdoppia: 0 };
      if (c1.modo === "impossibile") { possibile = false; if (f > 0 && xImm > 0 && tImm > T_IMM[0]) motivi.push("b_impossibile"); }
      fredda(c1, "C", "dopo la batteria sull'aria esterna", "P");
      const M = f < 1 ? mescola(c1.uscita, A, f, p) : c1.uscita;
      if (f < 1) punti.push(["M", "miscela con il ricircolo", M, m]);
      const c2 = raffredda(M, tObj, xImm, I.bf, m, p);
      if (c2.modo === "impossibile") possibile = false;
      fredda(c2, "C2", "dopo la batteria sulla miscela", "P");
      modo = c1.modo === "nessuno" ? c2.modo : c1.modo; cur = c2.uscita;
    } else {
      const M = f < 1 ? mescola(Rr, A, f, p) : Rr;
      if (f < 1) punti.push(["M", "miscela con il ricircolo", M, m]);
      const c = raffredda(M, tObj, xImm, I.bf, m, p, I.post_recupero === "doppia" ? I.doppia_eps / 100 : 0);
      if (c.modo === "impossibile") { possibile = false; if (!motivi.length) motivi.push("x_impossibile"); }
      fredda(c, "C", "dopo la batteria fredda", "P");
      modo = c.modo; cur = c.dopo;
    }
    // post-riscaldamento; se il freddo non serve si scalda solo fino alla temperatura minima di immissione
    const tPost = modo === "nessuno" ? Math.min(tObj, I.t_imm_min - dtv) : tObj;
    if (possibile && cur.t < tPost - 1e-6) {
      const H = P.statoTX(tPost, cur.x, p); post = m * (H.h - cur.h);
      punti.push(["H", "dopo il post-riscaldamento", H, m]);
      batterie.push({ id: "post", tipo: "calda", ingresso: cur, uscita: H, m, Qt: post });
      cur = H;
    }
    const V = P.statoTX(cur.t + dtv, cur.x, p);
    punti.push(["I", "immissione", V, m]);
    const sommaF = (k) => batterie.reduce((s, b) => s + (b.tipo === "fredda" ? b[k] : 0), 0);
    const frigo = sommaF("Qt"), ventilatore = m * (V.h - cur.h);
    const condDisp = I.post_recupero === "condensazione" ? frigo * (1 + 1 / I.cond_eer) * I.cond_quota / 100 : 0, postCond = Math.min(post, condDisp);
    const calda = batterie.find((b) => b.id === "post");
    if (calda) calda.Qacqua = post - postCond;
    const X = recAttivo ? espulsa(A, E, Rr, p) : { stato: A, condensa: false };
    if (modo === "nessuno") motivi.push("freddo_non_serve"); else if (modo === "sensibile") motivi.push("freddo_sensibile"); else if (modo === "temperatura") motivi.push("comanda_temperatura");
    const tMinC = batterie.filter((b) => b.tipo === "fredda").reduce((a, b) => Math.min(a, fin(b.tADP) ? b.tADP : b.uscita.t), Infinity);
    if (possibile && tMinC <= I.fredda_in) motivi.push("acqua_non_basta");
    if (possibile && tMinC < 1) motivi.push("brina_batteria");
    if (A.t - V.t > I.est_dt_max + 0.005) motivi.push("est_dt_max");
    if (V.t < I.t_imm_min - 0.005) motivi.push("t_imm_min");
    const dA = m * (A.h - V.h), dAl = m * (A.x - V.x) * R0;
    const eT = mOA * (E.h - A.h), eL = mOA * (E.x - A.x) * R0, rT = mOA * (E.h - Rr.h), rL = mOA * (E.x - Rr.x) * R0;
    const Qs = m * cpA * (A.t - V.t), Ql = dAl;
    const terminali = primaria ? { sensibile: I.est_qs - Qs, latente: I.est_ql - Ql, copertoSensibile: Qs, copertoLatente: Ql } : null;
    if (terminali && I.terminale === "radiante" && terminali.latente > 0.01) motivi.push("radiante_deumidifica");
    return { stagione: "estate", sequenza, possibile, motivi, modo, esterno: E, ambiente: A, tImm, xImm, R: Rr, immissione: V, espulsa: X.stato, espulsaCondensa: X.condensa,
      recAttivo, recupero: Math.abs(rT), punti: punti.map(([id, nome, s, mm]) => ({ id, nome, stato: s, m: mm })), batterie,
      frigo, frigoSensibile: sommaF("Qs"), frigoLatente: sommaF("Ql"), condensa: batterie.reduce((s, b) => s + (b.condensa || 0), 0),
      post, postDoppia: Qdoppia, postCondensazione: postCond, postNetto: post - postCond, postTotale: post + Qdoppia, ventilatore,
      dt: A.t - V.t, urAmbiente: urAmbiente(V, xImm, E.x, A, dLat, f, recAttivo ? epsL : 0, modo !== "nessuno" && modo !== "sensibile", p),
      origine: { ambiente: [dA - dAl, dAl, dA], esterna: [eT - eL, eL, eT], recupero: [-(rT - rL), -rL, -rT], ventilatore: [ventilatore, 0, ventilatore] }, terminali };
  }

  // ------------------------------------------------------------------ inverno
  function inverno(I, Po, p, E) {
    const { m, mOA, quota: f } = Po, A = P.stato(I.inv_ta, { ur: I.inv_ura }, p), cpA = P.cpUmido(A.x), dtv = I.dt_ventilatore;
    const primaria = I.modo === "primaria", dLat = I.inv_ql / (m * R0), motivi = [];
    const tImm = primaria ? (fin(I.prim_t_inv) ? I.prim_t_inv : A.t) : A.t + I.inv_qs / (m * cpA);
    const xImm = A.x - dLat, tObj = tImm - dtv, tipo = xImm > 0 ? I.umidificazione : "nessuna";
    const eps = I.rec_eps_s / 100, epsL = I.rec_eps_l / 100, puo = E.t < A.t && mOA > 0 && (eps > 0 || epsL > 0);
    const phi = I.umid_ur / 100, tb = tipo === "adiabatica" ? P.tRugiadaPw(P.pwDaX(xImm, p) / phi) : NaN, h9 = P.entalpia(tb, xImm);
    const dopoRec = (g) => { const R = g > 0 ? P.statoTX(E.t + g * eps * (A.t - E.t), E.x + g * epsL * (A.x - E.x), p) : E; return [R, f < 1 ? mescola(R, A, f, p) : R]; };
    // temperatura da raggiungere prima dell'umidificatore, data la x in ingresso
    const tPrima = (x) => {
      const dx = tipo === "nessuna" ? 0 : pos(xImm - x);
      if (!(dx > EPS_X)) return tObj;
      return tipo === "vapore" ? P.tDaHX(P.entalpia(tObj, x + dx) - dx * HV, x) : Math.max(P.tDaHX(h9, x), 0);
    };
    let g = puo ? 1 : 0, [R, M] = dopoRec(g);
    if (puo && eps > 0) {                                   // recuperatore parzializzato se scalderebbe più del necessario
      const tLim = Math.max(tObj, tPrima(M.x)), g1 = ((tLim - (1 - f) * A.t) / f - E.t) / (eps * (A.t - E.t));
      if (g1 < 1) { g = pos(g1); [R, M] = dopoRec(g); }
    }
    const punti = [["E", "aria esterna", E, mOA]], batterie = [];
    if (g > 0) punti.push(["R", "dopo il recuperatore", R, mOA]);
    if (f < 1) punti.push(["M", "miscela con il ricircolo", M, m]);
    let cur = M;
    const scalda = (t, id, punto, nome) => {
      if (!(t > cur.t + 1e-6)) return 0;
      const H = P.statoTX(t, cur.x, p), Q = m * (H.h - cur.h);
      punti.push([punto, nome, H, m]); batterie.push({ id, tipo: "calda", ingresso: cur, uscita: H, m, Qt: Q, Qacqua: Q });
      cur = H; return Q;
    };
    const dx = tipo === "nessuna" ? 0 : pos(xImm - M.x), umida = dx > EPS_X;
    const pre = scalda(tPrima(M.x), "pre", "P", umida && tipo === "adiabatica" ? "dopo il preriscaldamento" : "dopo la batteria calda");
    let vapore = 0, post = 0;
    if (umida) {
      const h = cur.h + (tipo === "vapore" ? dx * HV : 0), x = cur.x + dx;
      if (tipo === "vapore") vapore = m * dx * HV;
      cur = P.statoTX(P.tDaHX(h, x), x, p); punti.push(["U", tipo === "vapore" ? "dopo il vapore" : "dopo l'umidificatore", cur, m]);
      if (tipo === "adiabatica") post = scalda(tObj, "post", "H", "dopo il post-riscaldamento");
    }
    const V = P.statoTX(cur.t + dtv, cur.x, p), ventilatore = m * (V.h - cur.h);
    punti.push(["I", "immissione", V, m]);
    if (tImm > T_IMM[1]) motivi.push("portata_insufficiente");
    if (cur.t > tObj + 0.1) motivi.push("inv_troppo_caldo");
    if (!umida && M.x > xImm + 1e-5) motivi.push("inv_umido");
    if (tipo === "nessuna" && M.x < xImm - 1e-5) motivi.push("inv_secco");
    if (g > 0 && g < 1) motivi.push("rec_parzializzato");
    if (V.t - A.t > I.inv_dt_max + 0.005) motivi.push("inv_dt_max");
    const X = g > 0 ? espulsa(A, E, R, p) : { stato: A, condensa: false };
    if (g > 0 && X.stato.t < 0) motivi.push("rec_brina");
    const caldo = pre + post, dA = m * (V.h - A.h), dAl = m * (V.x - A.x) * R0;
    const eT = mOA * (A.h - E.h), eL = mOA * (A.x - E.x) * R0, rT = mOA * (R.h - E.h), rL = mOA * (R.x - E.x) * R0;
    const Qs = m * cpA * (V.t - A.t);
    return { stagione: "inverno", possibile: tImm <= T_IMM[1], motivi, modo: umida ? tipo : "nessuna", esterno: E, ambiente: A, tImm, xImm, R, immissione: V, espulsa: X.stato, espulsaCondensa: X.condensa,
      recAttivo: g > 0, recParte: g, recupero: rT, punti: punti.map(([id, nome, s, mm]) => ({ id, nome, stato: s, m: mm })), batterie,
      caldo, pre, post, vapore, acqua: m * dx * 3600 * (umida ? 1 : 0), ventilatore, dt: V.t - A.t,
      urAmbiente: urAmbiente(V, xImm, E.x, A, dLat, f, g * epsL, umida, p),
      origine: { ambiente: [dA - dAl, dAl, dA], esterna: [eT - eL, eL, eT], recupero: [-(rT - rL), -rL, -rT], ventilatore: [-ventilatore, 0, -ventilatore] },
      terminali: primaria ? { sensibile: I.inv_qs - Qs, copertoSensibile: Qs } : null };
  }

  // ------------------------------------------------------------------ batterie lato acqua (modulo batterie_aria.js)
  function latoAcqua(I, s, p, B) {
    if (!B) return null;
    const fluido = { glicole: I.glicole, percento: I.glicole === "nessuno" ? 0 : I.glicole_percento }, sf = fin(I.sup_frontale) ? { superficieFrontale: I.sup_frontale } : {};
    return s.batterie.map((b) => {
      const st = (q) => ({ t: q.t, x: q.x });
      try {
        const r = b.tipo === "fredda" ? B.fredda({ ingresso: st(b.ingresso), uscita: st(b.uscita), m: b.m, p, wIn: I.fredda_in, wOut: I.fredda_out, fluido, ...sf })
          : B.calda({ ingresso: st(b.ingresso), tOut: b.uscita.t, m: b.m, p, wIn: I.calda_in, wOut: I.calda_out, fluido, ...sf });
        return { id: b.id, tipo: b.tipo, stagione: s.stagione, ...r };
      } catch (e) { return { id: b.id, tipo: b.tipo, stagione: s.stagione, errore: String(e.message || e) }; }
    });
  }

  // con tutta aria esterna non c'è miscela: le due sequenze sono la stessa
  const scelta = (I, Po) => (I.sequenza === "B" && Po.quota < 1 - 1e-9 ? "B" : "A");

  // ------------------------------------------------------------------ giornata tipo: stessa macchina, carichi costanti
  function giornata(I, Po, p, g, k) {
    if (!g || !g.t || !g.x || g.t.length !== 24 || !g.t.every(fin) || !g.x.every(fin)) return null;
    const ore = g.t.map((t, i) => { const E = P.statoTX(t, g.x[i], p), s = k === "estate" ? estate(I, Po, p, E, scelta(I, Po)) : inverno(I, Po, p, E);
      return { t, ur: E.ur, possibile: s.possibile, frigo: s.possibile ? s.frigo || 0 : null, caldo: s.possibile ? (k === "estate" ? s.postNetto : s.caldo) : null, vapore: s.vapore || 0 }; });
    const q = (o) => (k === "estate" ? o.frigo : o.caldo), buone = ore.filter((o) => o.possibile);
    if (!buone.length) return null;
    const picco = Math.max(...buone.map(q));
    return { ore, picco, oraPicco: picco > 1e-6 ? ore.findIndex((o) => q(o) === picco) : null, energia: buone.reduce((s, o) => s + q(o), 0), giorni: g.giorniUsati };
  }

  // ------------------------------------------------------------------ tutto insieme
  // ingressi = valori dei campi (i mancanti prendono la partenza); opz = { p, batterie, giornate: { estate, inverno } }
  function calcola(ingressi, opz = {}) {
    const I = predefiniti();
    for (const c of CAMPI) { const v = ingressi && ingressi[c.nome]; if (v !== undefined && v !== null && v !== "") I[c.nome] = v; }
    for (const [k, v] of Object.entries(RISERVA)) if (!fin(I[k])) I[k] = v;
    const p = fin(opz.p) ? opz.p : P.pressione(I.quota), Po = portata(I, p);
    if (Po.errore) return { ingressi: I, p, portata: Po, errore: Po.errore };
    const Ee = P.stato(I.est_t, { ur: I.est_ur }, p), Ei = P.stato(I.inv_t, { ur: I.inv_ur }, p);
    const A = estate(I, Po, p, Ee, "A"), B = estate(I, Po, p, Ee, "B"), est = scelta(I, Po) === "B" ? B : A, inv = inverno(I, Po, p, Ei);
    for (const s of [A, B, inv]) if (s.possibile && s.urAmbiente > 100) s.motivi.push("ur_oltre_100");
    const BA = opz.batterie === undefined ? radice.EUGENIO_BATTERIE : opz.batterie, gg = opz.giornate || {};
    return { ingressi: I, p, portata: Po, errore: null, estate: est, inverno: inv,
      confronto: { A, B, coincidono: Po.quota >= 1 - 1e-9 || (A.modo === "nessuno" && B.modo === "nessuno"), frigoRisparmiato: A.possibile && B.possibile ? A.frigo - B.frigo : null, postEvitato: A.possibile && B.possibile ? A.postTotale - B.postTotale : null },
      acqua: { estate: latoAcqua(I, est, p, BA), inverno: latoAcqua(I, inv, p, BA) },
      giornate: { estate: giornata(I, Po, p, gg.estate, "estate"), inverno: giornata(I, Po, p, gg.inverno, "inverno") } };
  }

  // ------------------------------------------------------------------ testi
  const n = (v, d = 1) => (fin(v) ? NUM().formato(Math.abs(v) < 0.5 * Math.pow(10, -d) ? 0 : v, d).replace(/^-/, "−") : "—");
  const COMANDA = { imposta: "scritta a mano", carico_estate: "comanda il carico sensibile estivo", carico_inverno: "comandano le dispersioni invernali",
    rinnovo_persone: "comanda il rinnovo per le persone", rinnovo_ricambi: "comanda il rinnovo per i ricambi orari", rinnovo_co2: "comanda il rinnovo per la CO₂" };
  const ERRORI = { carichi_nulli: "Con i carichi sensibili a zero la portata non si può ricavare: scrivi un carico, calcola l'aria esterna oppure scrivi la portata a mano.",
    rinnovo_nullo: "Per l'aria primaria serve almeno un criterio di rinnovo (persone, ricambi o CO₂) o la portata scritta a mano." };
  // [livello, testo] di un motivo o avviso; s = risultato della stagione, r = risultato completo
  function testo(codice, r, s) {
    const I = r.ingressi, i = s && s.immissione, tn = (v) => `${n(v, 1)} °C`;
    switch (codice) {
      case "co2_non_valida": return ["attenzione", "La CO₂ massima deve essere più alta di quella esterna: il criterio della CO₂ non è usato."];
      case "portata_sotto_rinnovo": return ["attenzione", `La portata scritta a mano (${n(r.portata.V, 0)} m³/h) non basta per il rinnovo richiesto (${n(r.portata.rinnovo, 0)} m³/h).`];
      case "x_impossibile": return ["errore", "Il carico latente è troppo alto per questa portata: servirebbe aria quasi senza vapore. Aumenta la portata, riduci il latente da coprire o il fattore di bypass."];
      case "portata_insufficiente": return ["errore", `Con questa portata l'aria andrebbe immessa a ${tn(s.tImm)}: non è realizzabile. Aumenta la portata o affida una parte del carico ai terminali.`];
      case "b_senza_esterna": return ["attenzione", "Senza aria esterna la batteria sulla sola aria esterna non può lavorare."];
      case "b_senza_doppia": return ["info", "La batteria doppia è calcolata solo con la miscela prima della batteria: qui non è considerata."];
      case "b_impossibile": return ["attenzione", "Con così poca aria esterna la batteria dovrebbe seccarla troppo: questa sequenza non arriva all'umidità richiesta."];
      case "freddo_non_serve": return ["info", `Non serve freddo: nelle condizioni di progetto l'aria che arriva alla batteria (${tn(i.t - I.dt_ventilatore)}) è già abbastanza fresca e asciutta. ${s.terminali ? "" : `L'immissione è a ${tn(i.t)}, contro i ${tn(s.tImm)} richiesti dal carico.`}`.trim()];
      case "freddo_sensibile": return ["info", "Basta il raffreddamento sensibile: l'aria che arriva alla batteria è già più secca di quella di immissione, quindi la batteria lavora asciutta e non serve post-riscaldamento."];
      case "comanda_temperatura": return ["info", `Comanda la temperatura: per arrivare a ${tn(s.tImm)} la batteria toglie più umidità del necessario e il post-riscaldamento non serve.`];
      case "acqua_non_basta": return ["attenzione", `L'acqua a ${tn(I.fredda_in)} non è abbastanza fredda: la superficie della batteria dovrebbe stare a ${tn(Math.min(...s.batterie.filter((b) => b.tipo === "fredda").map((b) => (fin(b.tADP) ? b.tADP : b.uscita.t))))}. Aumenta la portata, abbassa l'acqua o accetta più umidità.`];
      case "brina_batteria": return ["attenzione", "La batteria fredda lavorerebbe vicino a 0 °C: rischio di brina."];
      case "est_dt_max": return ["attenzione", `Immissione più fredda dell'ambiente di ${n(s.dt, 1)} K, oltre il limite di ${n(I.est_dt_max, 1)} K: rischio di correnti fredde. ${s.modo === "nessuno" ? "Scalda l'aria con il recuperatore o riduci l'aria esterna." : "Aumenta la portata."}`];
      case "t_imm_min": return ["attenzione", `Immissione a ${tn(i.t)}, sotto il minimo di ${tn(I.t_imm_min)}: ${s.modo === "nessuno" ? "scalda l'aria con il recuperatore o riduci l'aria esterna" : "aumenta la portata o usa diffusori adatti"}.`];
      case "inv_dt_max": return ["attenzione", `Immissione più calda dell'ambiente di ${n(s.dt, 1)} K, oltre il limite di ${n(I.inv_dt_max, 1)} K: l'aria calda tende a restare in alto.`];
      case "radiante_deumidifica": return ["attenzione", `Restano ${n(s.terminali.latente, 2)} kW di latente ai pannelli radianti, che non possono togliere umidità: aumenta la portata o la quota coperta dall'aria. La superficie dei pannelli deve restare sopra la rugiada dell'ambiente, ${tn(s.ambiente.tdew)}.`];
      case "inv_troppo_caldo": return ["attenzione", `L'aria arriva all'immissione a ${tn(i.t)}, più calda dei ${tn(s.tImm)} richiesti, anche senza scaldarla: serve più aria esterna o un raffreddamento.`];
      case "ur_oltre_100": return ["attenzione", "Il vapore prodotto nel locale non viene portato via: l'UR calcolata supera il 100 %, cioè l'umidità condensa sulle superfici. Serve più aria esterna."];
      case "inv_umido": return ["info", `Non serve umidificare: l'aria contiene già abbastanza vapore. In ambiente l'umidità può arrivare al ${n(s.urAmbiente, 0)} %.`];
      case "inv_secco": return ["attenzione", `Senza umidificazione l'ambiente scende al ${n(s.urAmbiente, 0)} % di umidità, contro il ${n(I.inv_ura, 0)} % richiesto.`];
      case "rec_parzializzato": return ["info", `Il recuperatore lavora al ${n(s.recParte * 100, 0)} % con il bypass: a pieno scalderebbe più del necessario.`];
      case "rec_brina": return ["attenzione", `L'aria espulsa esce dal recuperatore a ${tn(s.espulsa.t)}: rischio di brina, prevedi lo sbrinamento o un preriscaldamento dell'aria esterna (non compreso nelle potenze).`];
      default: return ["info", codice];
    }
  }

  const API = { CAMPI, RISERVA, COMANDA, ERRORI, predefiniti, serve, portata, raffredda, estate, inverno, giornata, calcola, testo, formato: n };
  radice.EUGENIO_PROGETTO_UTA = API;
  if (nodo) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
