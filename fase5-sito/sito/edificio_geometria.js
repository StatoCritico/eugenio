"use strict";
// Geometria e luce naturale (02/01/2027): superficie utile piano per piano, scheda delle superfici (CSV, Excel, GeoJSON), luce in una
// stanza, rapporto aeroilluminante, prima e dopo il cappotto. I calcoli (EUGENIO_GEOMETRIA) sono senza DOM e si provano con node; la
// seconda parte è il modulo di edificio3d.js (EUGENIO_PAGINE_FV) per edificio-geometria.html.
//   pianiUtili(corpi, opz)   righe dei piani e totali             cieloFinestra(opz)   quota di cielo vista dal vetro (0–0,5)
//   luce(opz)                fattore medio di luce diurna         aria(opz)            foro, vetro e parte apribile ÷ pavimento
//   cappotto(corpi, vicini, opz)  geometria prima e dopo          scheda(dati) · csv(doc) · modello3d(corpi, …)
// Fattore medio: formula della Circolare del Ministero dei Lavori pubblici n. 3151 del 22/5/1967, in percento:
//   100 · A · t · ε · ψ / (S · (1 − r)); ε·ψ qui è un solo numero, calcolato dal cielo che il vetro vede davvero.
(function (radice) {
  const E = radice.EUGENIO_EDIFICI || require("./edifici_calcoli.js"), GRAD = Math.PI / 180;
  const fin = (v) => v !== null && v !== undefined && v !== "" && Number.isFinite(+v), somma = (l) => l.reduce((a, b) => a + b, 0);
  const NOMI = { N: "nord", NE: "nord-est", E: "est", SE: "sud-est", S: "sud", SO: "sud-ovest", O: "ovest", NO: "nord-ovest" };
  const LEGGE = { apribile: 1 / 8, fattore: 2, altezza: { abitabile: 2.7, montagna: 2.55, accessorio: 2.4 }, derogaIsolamento: 0.1 };   // DM 5/7/1975, artt. 1 e 5; DM 28/10/2025, all. 1, par. 2.3, comma 4

  // ================================================================== 1. superficie utile piano per piano
  // quota della pianta di un sottotetto alta almeno h sopra la gronda (solaio alla gronda): le falde salgono in modo lineare
  function quotaAlta(c, h) {
    const H = (c.colmo || 0) - c.gronda;
    if (!(H > 0) || c.tetto === "piano") return 0;
    const x = Math.min(1, h / H);
    if (c.tetto === "capanna" || c.tetto === "monofalda") return 1 - x;
    const [a, b] = E.rettangoloMinimo(c.ring).lati;
    return (1 - x) * (1 - x * Math.min(a, b) / Math.max(a, b));
  }
  // opz: { piani (scritti dall'utente), interrati, lorda (scritta), correzioni { id: { lorda, muri, quota, caldo } }, altezza (m, 1,50) }
  function pianiUtili(corpi, { piani = null, interrati = 0, lorda = null, correzioni = {}, altezza = 1.5, quota = 100 * E.NETTA_SU_LORDA } = {}) {
    const alto = Math.max(0, ...corpi.map((c) => c.gronda)), P = fin(piani) && piani >= 1 ? Math.min(60, Math.round(piani)) : null;
    const l = corpi.map((c) => ({ c, area: E.areaCorpo(c) * E.sovrapposti(c, corpi).libera, n: P ? Math.max(1, Math.min(P, Math.round(P * c.gronda / alto))) : c.piani || E.stimaPiani(c.gronda, c.uso || "altro") }));
    const N = Math.max(0, ...l.map((x) => x.n)), base = [], pianta = somma(l.map((x) => x.area));
    for (let k = 1; k <= Math.min(10, Math.max(0, Math.round(interrati || 0))); k++) base.unshift({ id: `i${k}`, nome: `interrato ${k}`, lorda: pianta, caldo: false });
    const su = Array.from({ length: N }, (_, k) => somma(l.filter((x) => x.n > k).map((x) => x.area))), f = fin(lorda) && lorda > 0 && somma(su) > 0 ? lorda / somma(su) : 1;
    su.forEach((a, k) => base.push({ id: `${k}`, nome: k ? `piano ${k}` : "piano terra", lorda: a * f, caldo: true }));
    const soffitta = somma(l.map((x) => x.area * quotaAlta(x.c, altezza)));
    if (corpi.some((c) => c.colmo > c.gronda && c.tetto !== "piano")) base.push({ id: "s", nome: "sottotetto", lorda: soffitta, caldo: false });
    const righe = base.map((r) => {
      const x = correzioni[r.id] || {}, L = fin(x.lorda) ? Math.max(0, +x.lorda) : r.lorda, q = fin(x.quota) ? Math.max(0, Math.min(100, +x.quota)) : quota;
      const netta = fin(x.muri) ? Math.max(0, L - x.muri) : L * q / 100;
      return { ...r, lordaStimata: r.lorda, lorda: L, netta, muri: L - netta, quota: L > 0 ? 100 * netta / L : q, caldo: x.caldo === undefined ? r.caldo : !!x.caldo, scritto: ["lorda", "muri", "quota", "caldo"].some((k) => x[k] !== undefined) };
    });
    const t = (campo, solo) => somma(righe.filter((r) => !solo || r.caldo).map((r) => r[campo]));
    return { righe, totale: { lorda: t("lorda"), muri: t("muri"), netta: t("netta"), lordaCalda: t("lorda", true), nettaCalda: t("netta", true) } };
  }
  // correzioni nell'indirizzo: «0_210__80_1~s_60___1» (piano, lorda, muri, quota, scaldato)
  const scriviCorrezioni = (o) => Object.entries(o).map(([k, x]) => [k, x.lorda ?? "", x.muri ?? "", x.quota ?? "", x.caldo === undefined ? "" : +x.caldo].join("_")).filter((t) => /_.*\d/.test(t)).join("~");
  function leggiCorrezioni(t) {
    const o = {};
    for (const v of String(t || "").split("~").slice(0, 80)) {
      const [k, ...x] = v.split("_"); if (!/^(i?\d{1,2}|s)$/.test(k || "")) continue;
      const r = {}; ["lorda", "muri", "quota"].forEach((n, i) => { if (x[i] !== "" && fin(x[i]) && +x[i] >= 0) r[n] = +x[i]; }); if (x[3] === "0" || x[3] === "1") r.caldo = x[3] === "1";
      if (Object.keys(r).length) o[k] = r;
    }
    return o;
  }

  // ================================================================== 2. luce naturale
  // Cielo (uniforme) che arriva sul vetro di una finestra in parete rispetto a quello di un piano orizzontale libero: 0,5 senza ostacoli,
  // (1 − sen α)/2 con un ostacolo lungo e parallelo visto sotto l'angolo α. Media su 9 punti del vetro, direzione per direzione.
  // opz: { larghezza, altezza, arretramento (m, vetro rispetto al filo del muro), sporto (m), sopra (m, dallo spigolo alto della finestra allo sporto),
  //        orizzonte (72 angoli da nord) e azimut, oppure ostruzione (gradi) }
  function cieloFinestra({ larghezza, altezza, arretramento = 0, sporto = 0, sopra = 0, orizzonte = null, azimut = 180, ostruzione = 0 }) {
    const NB = 72, NA = 90, p = Math.max(0, arretramento), s = Math.max(0, sporto), tan = Math.tan(Math.min(89.9, Math.max(0, ostruzione)) * GRAD);
    const punti = p > 0 || s > 0 ? [-1 / 3, 0, 1 / 3].flatMap((x) => [1 / 6, 0.5, 5 / 6].map((y) => [x * larghezza, y * altezza])) : [[0, altezza / 2]];
    let visto = 0, libero = 0;
    for (let i = 0; i < NB; i++) {
      const b = (-90 + (i + 0.5) * 180 / NB) * GRAD, cb = Math.cos(b), limite = orizzonte ? E.altezzaOrizzonte(orizzonte, azimut + b / GRAD) * GRAD : Math.atan(tan * cb);
      for (let k = 0; k < NA; k++) {
        const a = (k + 0.5) * 90 / NA * GRAD, peso = cb * Math.cos(a) ** 2;
        libero += peso;
        if (a < limite) continue;
        const sale = Math.tan(a) / cb, lato = Math.tan(b);                          // salita e spostamento di fianco per ogni metro in fuori
        let n = 0;
        for (const [x, y] of punti) {
          if (p > 0 && (Math.abs(x + lato * p) > larghezza / 2 || y + sale * p > altezza)) continue;
          if (s > 0 && y + sale * (p + s) > altezza + sopra) continue;
          n++;
        }
        visto += peso * n / punti.length;
      }
    }
    return 0.5 * visto / libero;
  }
  // stanza { larghezza, profondita, altezza }, finestra { numero, larghezza, altezza, telaio (0–1) }, vetro (trasmissione luminosa), cielo = cieloFinestra(),
  // riflessioni { pavimento, pareti, soffitto, vetro }, lucernario (m² di vetro orizzontale, cielo visto 0–1)
  const RIFLESSIONI = { pavimento: 0.3, pareti: 0.6, soffitto: 0.7, vetro: 0.1 };
  function luce({ stanza: q, finestra: f, vetro = 0.7, cielo = 0.5, riflessioni = RIFLESSIONI, lucernario = 0, cieloLucernario = 1 }) {
    const pav = q.larghezza * q.profondita, pareti = 2 * (q.larghezza + q.profondita) * q.altezza, S = 2 * pav + pareti, foro = f.numero * f.larghezza * f.altezza, A = foro * (1 - f.telaio), R = { ...RIFLESSIONI, ...riflessioni };
    const r = (pav * R.pavimento + (pav - lucernario) * R.soffitto + (pareti - foro) * R.pareti + (foro + lucernario) * R.vetro) / S;
    return { fattore: 100 * vetro * (A * cielo + lucernario * cieloLucernario) / (S * (1 - r)), vetroM2: A + lucernario, foro, pavimento: pav, superfici: S, riflessione: r };
  }
  // foro, vetro e parte apribile rispetto al pavimento, oggi e con il foro ristretto sui due fianchi e in alto (risvolto del cappotto o telaio nuovo sul vecchio)
  function aria({ pavimento, numero = 1, larghezza, altezza, telaio = 0.25, apribile = 1, risvolto = 0 }) {
    const conto = (r) => { const foro = numero * Math.max(0, larghezza - 2 * r) * Math.max(0, altezza - r), v = { foro, vetro: foro * (1 - telaio), apribile: foro * apribile }; return { ...v, rapporti: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, pavimento > 0 ? x / pavimento : null])) }; };
    const serve = pavimento * LEGGE.apribile, oggi = conto(0), dopo = conto(risvolto);
    // margine: r massimo con (larghezza − 2r)(altezza − r) · numero = pavimento ÷ 8, per il foro
    const b = larghezza + 2 * altezza, c = larghezza * altezza - serve / numero, margine = c >= 0 ? (b - Math.sqrt(b * b - 8 * c)) / 4 : 0;
    return { serve, oggi, dopo, margine, pavimentoMassimo: { oggi: oggi.foro / LEGGE.apribile, dopo: dopo.foro / LEGGE.apribile } };
  }

  // ================================================================== 3. prima e dopo il cappotto
  // angoli di un corpo dove due pareti esposte si incontrano: Σ tan(φ/2) · altezza esposta (1 per ogni spigolo retto che sporge, −1 per uno che rientra);
  // dove un altro corpo dello stesso edificio si innesta e forma un angolo rientrante si toglie 1 · altezza. { alt: Σ per altezza, terra: Σ alla base }
  function angoli(c, corpi, vicini) {
    const sopra = E.sovrapposti(c, corpi).sopra, altri = vicini.filter((v) => !corpi.some((x) => x.edificio === v.edificio)), ccw = E.areaConSegno(c.ring) > 0, out = { alt: 0, terra: 0, lati: [] };
    const salto = (o) => (fin(c.quota) && fin(o.quota) ? o.quota - c.quota : 0), coperto = (t) => (!t || !t.copre ? c.gronda : Math.min(c.gronda, Math.max(0, t.copre.stesso, t.copre.vicini)));
    for (const r of E.anelliOrientati(c)) {
      const L = E.lati(r).map(([a, b]) => { const az = E.orientamento(a, b, ccw), l = Math.hypot(b[0] - a[0], b[1] - a[1]); return { a, b, az, l, u: [(b[0] - a[0]) / l, (b[1] - a[1]) / l], n: [Math.sin(az * GRAD), Math.cos(az * GRAD)], t: E.tratti(c, a, b, az, sopra, corpi, altri) }; });
      L.forEach((x, i) => {
        const y = L[(i + 1) % L.length], cx = coperto(x.t[x.t.length - 1]), cy = coperto(y.t[0]);
        const giro = Math.atan2(x.u[0] * y.u[1] - x.u[1] * y.u[0], x.u[0] * y.u[0] + x.u[1] * y.u[1]) * (ccw ? 1 : -1), tan = Math.tan(Math.max(-60, Math.min(60, giro / GRAD / 2)) * GRAD);
        const h = c.gronda - Math.max(cx, cy);
        if (h > 0) { out.alt += tan * h; if (Math.max(cx, cy) <= 0) out.terra += tan; }
        if (Math.abs(giro) < 45 * GRAD) return;
        // innesto: una parete esposta finisce contro un corpo che prosegue oltre lo spigolo
        for (const [z, cov, altra, segno] of [[x, cx, cy, 1], [y, cy, cx, -1]]) {
          if (altra <= cov) continue;
          const q = [x.b[0] + segno * z.u[0] * 0.35 + z.n[0] * 0.35, x.b[1] + segno * z.u[1] * 0.35 + z.n[1] * 0.35], o = corpi.filter((k) => k !== c && E.dentroCorpo(q, k)).sort((u, v) => v.gronda + salto(v) - u.gronda - salto(u))[0];
          if (!o) continue;
          const hj = Math.min(c.gronda, o.gronda + salto(o)) - cov;
          if (hj > 0) { out.alt -= hj; if (cov <= 0) out.terra -= 1; }
        }
      });
      out.lati.push(...L);
    }
    // perimetro esposto alla gronda, meno quello appoggiato a un corpo più alto dello stesso edificio (se il tetto sale, copre la sua parete)
    out.cima = somma(out.lati.flatMap((x) => x.t.map((t) => (!t.copre ? 0 : Math.max(t.copre.stesso, t.copre.vicini) < c.gronda - 1e-6 ? t.fine - t.inizio : t.copre.stesso > c.gronda + 1e-6 ? t.inizio - t.fine : 0))));
    return out;
  }
  function distanza(r1, r2) {                                                        // distanza minima fra due sagome
    const pl = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy); };
    if (E.dentro(r1[0], r2) || E.dentro(r2[0], r1)) return 0;
    let m = Infinity; for (const [a, b] of E.lati(r1)) for (const [c, d] of E.lati(r2)) m = Math.min(m, pl(a, c, d), pl(b, c, d), pl(c, a, b), pl(d, a, b));
    return m;
  }
  // opz: { parete, tetto, pavimento (m di isolante), posaParete, posaTetto ("esterno" | "interno"), muro (m, spessore dei muri esterni), altezza (m, interna), piani: { id: n } }
  function cappotto(corpi, vicini = [], { parete = 0, posaParete = "esterno", tetto = 0, posaTetto = "esterno", pavimento = 0, muro = 0.4, altezza = 2.7, piani = {} } = {}) {
    const g = E.indicatori(corpi, vicini, { dettaglio: true }), s = posaParete === "esterno" ? parete : 0, st = posaTetto === "esterno" ? tetto : 0, A = corpi.map((c) => angoli(c, corpi, vicini)), K = somma(A.map((x) => x.alt)), KT = somma(A.map((x) => x.terra));
    const prima = { volume: g.volume_lordo, disperdente: g.superficie_disperdente, sv: g.s_su_v, pareti: g.pareti_esposte, tetti: g.superficie_tetti, pianta: g.superficie_pavimento_terra };
    const pianta = prima.pianta + g.perimetro_esposto * s + KT * s * s, tetti = prima.tetti * (prima.pianta > 0 ? pianta / prima.pianta : 1);
    // un tetto isolato sopra sale di spessore ÷ cos(pendenza): le pareti diventano più alte lungo tutta la gronda
    const sale = corpi.map((c) => st * E.superficieTetto(c) / Math.max(1e-9, E.areaCorpo(c))), fascia = somma(corpi.map((c, i) => sale[i] * A[i].cima)) + 2 * s * KT * (sale.length ? somma(sale) / sale.length : 0);
    const pareti = prima.pareti + 2 * s * K + fascia, volume = prima.volume + prima.pareti * s + K * s * s + tetti * st, disperdente = pareti + tetti + pianta;
    // dall'interno: superficie utile persa lungo le pareti esposte di ogni piano (perimetro interno = esterno meno due spessori per ogni spigolo)
    const si = posaParete === "interno" ? parete : 0;
    const netta = somma(corpi.map((c, i) => { const n = Math.max(1, piani[c.id] || 1), h = c.gronda / n, P = somma(g.voci.filter((v) => v.corpo === c.id && v.tipo === "parete" && v.confine === "aria").map((v) => v.area)) / h, k = A[i].alt / h; return Math.max(0, si * (P - 2 * muro * k) - si * si * k); }));
    const d = vicini.filter((v) => !corpi.some((c) => c.edificio === v.edificio)).map((v) => ({ v, d: Math.min(...corpi.map((c) => distanza(c.ring, v.ring))) })).sort((a, b) => a.d - b.d), libero = d.find((x) => x.d > E.TOLLERANZA_COMUNE);
    const ti = posaTetto === "interno" ? tetto : 0;
    return { prima, dopo: { volume, disperdente, sv: volume > 0 ? disperdente / volume : null, pareti, tetti, pianta }, nettaPersa: netta, altezza: { oggi: altezza, ultimo: altezza - ti, terra: altezza - pavimento, unico: altezza - ti - pavimento },
      aderenti: d.filter((x) => x.d <= E.TOLLERANZA_COMUNE).length, distanza: libero ? { oggi: libero.d, dopo: Math.max(0, libero.d - s), corpo: libero.v.id } : null, spigoli: K };
  }

  // ================================================================== 4. scheda delle superfici
  const CONFINI = { aria: "aria esterna", terreno: "terreno", "stesso edificio": "altro corpo dello stesso edificio", "edificio vicino": "edificio vicino" };
  // dati: { nome, comune, corpi, vicini, vetrate (vista3d.js), superfici (E.superfici), piani (pianiUtili), nomeCorpo, fonti, fontiCorpo, tettiPiani } → doc per EUGENIO_DOCUMENTI
  function scheda({ nome = "Edificio", comune = null, corpi, vicini = [], vetrate = null, uso = "altro", superfici = null, piani = null, nomeCorpo = (x) => x, altezzaDa = () => "", fonti = [] }) {
    const g = E.indicatori(corpi, vicini, { dettaglio: true }), q = E.quotaVetrataStimata(g, uso, vetrate), disp = g.superficie_disperdente, dis = q && q.fonte === "disegnate";
    const perLato = Object.fromEntries(E.SETTORI.map((s) => { const lorda = g.pareti_per_orientamento[s]; return [s, { lorda, vetro: Math.min(0.9 * lorda, dis ? vetrate.settori[s] || 0 : (q ? q.finestre_su_pareti : 0) * lorda) }]; }));
    const S = superfici || {}, val = (k) => (S[k] && S[k].valore !== null ? S[k].valore : null), v = (n, x, unita, decimali = 1) => ({ nome: n, valore: x, unita, decimali });
    const righe = E.SETTORI.filter((s) => perLato[s].lorda > 0.005).map((s) => { const x = perLato[s]; return [NOMI[s], x.lorda, x.vetro, x.lorda - x.vetro, 100 * x.vetro / x.lorda, 100 * x.lorda / disp]; }), vt = somma(Object.values(perLato).map((x) => x.vetro));
    righe.push(["totale", g.pareti_esposte, vt, g.pareti_esposte - vt, g.pareti_esposte ? 100 * vt / g.pareti_esposte : 0, 100 * g.pareti_esposte / disp]);
    const note = ["Misure della sagoma esterna (superfici lorde), calcolate dai corpi 3D. Non sono un rilievo: le altezze dei database topografici possono sbagliare di circa 3 m. Controllale prima di usarle in una relazione.",
      dis ? "Finestre: ipotizzate da EuGEnio come nel disegno 3D (circa 1/8 della pianta di ogni piano), non rilevate." : "Finestre: stimate con un rapporto tipico per uso scelto da EuGEnio, non rilevate.",
      "Le pareti in comune compaiono intere nella tabella dei corpi, viste da ciascun corpo; nel riepilogo ogni contatto conta una volta."];
    if (g.corpi_sovrapposti) note.push("Ci sono corpi uno sopra l'altro: dove occupano la stessa pianta conta solo il più alto.");
    if (corpi.every((c) => c.tetto === "piano" || !(c.colmo > c.gronda))) note.push("Tutti i tetti sono piani: se il tuo è a falde, sceglilo nella sezione «Coperture» e scarica di nuovo la scheda.");
    const sezioni = [
      { titolo: "Riepilogo", blocchi: [{ tipo: "chiave_valore", voci: [v("Volume lordo", g.volume_lordo, "m³"), v("di cui sottotetto (sopra la gronda)", g.volume_sottotetto, "m³"), v("Superficie disperdente", disp, "m²"), v("Rapporto S/V", g.s_su_v, "1/m", 3), v("Pareti esposte", g.pareti_esposte, "m²"), v("di cui timpani e pareti alte", g.pareti_sopra_gronda, "m²"),
        v("Tetti (superficie inclinata)", g.superficie_tetti, "m²"), v("Pavimento a terra", g.superficie_pavimento_terra, "m²"), v("Perimetro esposto alla base", g.perimetro_esposto, "m"), v("Pareti in comune fra corpi dello stesso edificio", g.pareti_in_comune_tra_corpi, "m²"), v("Pareti in comune con edifici vicini", g.pareti_in_comune_con_vicini, "m²"),
        ...(q ? [v("Finestre (stima)", vt, "m²"), v("Finestre sulla superficie disperdente (stima)", 100 * vt / disp, "%")] : []), ...[["Superficie lorda dei piani", "superficie_lorda"], ["Superficie netta", "superficie_netta"]].filter(([, k]) => val(k) !== null).map(([n, k]) => v(`${n} (${S[k].fonte === "stima" ? "stima" : "scritta o da visura"})`, val(k), "m²"))] },
      ...note.map((testo) => ({ tipo: "paragrafo", testo }))] },
      { titolo: "Pareti per orientamento", blocchi: [{ tipo: "tabella", intestazioni: ["Parete verso", "Lorda (m²)", "Finestre (m²)", "Opaca (m²)", "Finestre (%)", "Quota della superficie disperdente (%)"], righe, decimali: [null, 1, 1, 1, 1, 1] }] },
      { titolo: "Superfici per corpo", blocchi: [{ tipo: "tabella", intestazioni: ["Corpo", "Superficie", "Confine", "Verso", "Azimut (gradi da nord)", "Inclinazione (gradi)", "Superficie lorda (m²)"],
        righe: unisci(g.voci).map((x) => [nomeCorpo(x.corpo), x.tipo, CONFINI[x.confine], x.azimut === null ? "" : NOMI[x.settore], x.azimut === null ? "" : Math.round(x.azimut) % 360, Math.round(x.inclinazione), x.area]), decimali: [null, null, null, null, 0, 0, 1] }] },
      { titolo: "Corpi", blocchi: [{ tipo: "tabella", intestazioni: ["Corpo", "Pianta (m²)", "Gronda (m)", "Colmo (m)", "Tetto", "Quota del terreno (m)", "Fonte dell'altezza"], righe: corpi.map((c) => [nomeCorpo(c.id), E.areaCorpo(c), c.gronda, c.colmo > c.gronda ? c.colmo : "", c.tetto, fin(c.quota) && c.quotaNota !== false ? +c.quota : "", altezzaDa(c)]), decimali: [null, 1, 1, 1, null, 1, null] }] }];
    if (piani && piani.righe.length) sezioni.push({ titolo: "Piani", blocchi: [{ tipo: "tabella", intestazioni: ["Piano", "Lorda (m²)", "Muri (m²)", "Netta (m²)", "Scaldato"], righe: [...piani.righe.map((r) => [r.nome, r.lorda, r.muri, r.netta, r.caldo ? "sì" : "no"]), ["totale", piani.totale.lorda, piani.totale.muri, piani.totale.netta, ""], ["solo i piani scaldati", piani.totale.lordaCalda, piani.totale.lordaCalda - piani.totale.nettaCalda, piani.totale.nettaCalda, "sì"]], decimali: [null, 1, 1, 1, null] }] });
    return { titolo: "Scheda delle superfici", sottotitolo: [nome, comune].filter(Boolean).join(" – "), sezioni, fonti: fonti.map((testo) => ({ testo })) };
  }
  // pareti dello stesso corpo con lo stesso confine e quasi lo stesso azimut (entro 5°) in una riga sola
  function unisci(voci) {
    const out = [];
    for (const v of voci) {
      const x = out.find((o) => o.corpo === v.corpo && o.tipo === v.tipo && o.confine === v.confine && Math.abs(o.inclinazione - v.inclinazione) < 1 && o.settore === v.settore && (o.azimut === null || Math.abs(((o.azimut - v.azimut + 540) % 360) - 180) <= 5));
      if (x) x.area += v.area; else out.push({ ...v });
    }
    return out;
  }
  const cella = (v) => { const s = v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(3)).replace(".", ",") : String(v); return /[;"\n]/.test(s) || /^[=+@-]\D/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  function csv(doc, data = new Date().toLocaleDateString("it-IT")) {
    const r = [`Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0), calcolato il ${data}`, cella(doc.titolo), cella(doc.sottotitolo)], riga = (l) => l.map(cella).join(";");
    for (const s of doc.sezioni) {
      r.push("", cella(s.titolo));
      for (const b of s.blocchi) { if (b.tipo === "chiave_valore") r.push("Voce;Valore;Unità", ...b.voci.map((v) => riga([v.nome, v.valore, v.unita]))); else if (b.tipo === "tabella") r.push(riga(b.intestazioni), ...b.righe.map(riga)); else if (b.testo) r.push(cella(b.testo)); }
    }
    r.push("", "Fonti dei dati", ...doc.fonti.map((f) => cella(f.testo)));
    return r.join("\r\n");
  }
  // corpi scelti nel formato che la pagina rilegge da «Usa il tuo modello» (solo l'anello esterno): sagome in gradi, altezze in metri
  function modello3d(corpi, indietro, { nome = "", fonti = [] } = {}) {
    const ll = (r) => E.chiudi(r).map((p) => indietro(p).map((x) => +x.toFixed(8)));
    return { type: "FeatureCollection", formato: "eugenio-modello-1", nome, fonte: "EuGEnio – eugenio.statocritico.it (CC BY 4.0)", fonti_dei_dati: fonti, avviso: "Altezze in metri sopra il terreno, approssimate (circa 3 m): non sono un rilievo.",
      features: corpi.map((c) => ({ type: "Feature", geometry: { type: "Polygon", coordinates: [c.ring, ...(c.buchi || [])].map(ll) },
        properties: { id: c.id, edificio: c.edificio, gronda: c.gronda, colmo: c.colmo > c.gronda ? c.colmo : null, tetto: c.tetto, quota_terreno: c.quotaNota === false || !fin(c.quota) ? null : c.quota, falde: (c.falde || []).map((f) => ({ pendenza: f.pendenza, orientamento: f.orientamento, superficie: f.superficie })), fonte_sagoma: c.fonte_sagoma || "", fonte_altezza: c.fonte_altezza || "", licenza: c.licenza || "" } })) };
  }

  const api = { LEGGE, RIFLESSIONI, NOMI, quotaAlta, pianiUtili, scriviCorrezioni, leggiCorrezioni, cieloFinestra, luce, aria, angoli, distanza, cappotto, scheda, unisci, csv, modello3d };
  radice.EUGENIO_GEOMETRIA = api;
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }

  // ================================================================== nella pagina
  const main = typeof document !== "undefined" && document.querySelector('main[data-vista="geometria"]');
  if (!main || !document.getElementById("passo-piani")) return;
  const PAGINE = (radice.EUGENIO_PAGINE_FV = radice.EUGENIO_PAGINE_FV || []);
  let A, $, h, fmt, st, giro = 0;
  const M = { correzioni: {}, edificio: null, toccati: new Set(), sezioni: {}, piani: null };
  const num = (id) => E.numero($(id) ? $(id).value : null), val = (id, b) => { const v = num(id); return v === null ? b : v; }, m = (id, b) => val(id, b) / 100;
  const perc = (v, d = 1) => `${fmt(v, d)} %`, usoScelto = () => st.uso || (st.visura || {}).uso || (st.corpi[0] || {}).uso || "altro";
  const corpiUso = () => st.corpi.map((c) => ({ ...c, uso: st.uso || (st.visura || {}).uso || c.uso || "altro" }));
  function tabella(box, colonne, righe, titolo) {
    const sc = h("div", "tabella-scorre"), t = h("table", "mensili compatta"), r0 = t.createTHead().insertRow(), b = t.createTBody(); sc.dataset.titolo = titolo;
    colonne.forEach(([n, x]) => r0.appendChild(h("th", x ? "num" : null, n)));
    righe.forEach((r) => { const tr = b.insertRow(); if (r.classe) tr.className = r.classe; r.celle.forEach((x, k) => { const c = h(k ? "td" : "th", colonne[k][1] ? "num" : null); if (x instanceof Node) c.appendChild(x); else c.textContent = x; tr.appendChild(c); }); });
    sc.appendChild(t); box.appendChild(sc);
    return { titolo, intestazioni: colonne.map((c) => c[0]), righe: righe.map((r) => r.celle.map((x) => (x instanceof Node ? (x.type === "checkbox" ? (x.checked ? "sì" : "no") : x.value || x.placeholder || x.textContent) : x))), testi: [] };
  }
  const cifra = (v, u, t, nota) => { const c = h("div", "cifra"), b = h("b", null, v); b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (nota) c.appendChild(h("small", null, nota)); return c; };
  const avviso = (t, tipo = "attenzione") => h("p", `controllo${tipo === "va" ? " va" : tipo === "non-va" ? " non-va" : ""}`, t);

  // ------------------------------------------------------------------ piani
  function piani() {
    const s = st.superfici || {}, scritta = (k) => (s[k] && s[k].fonte !== "stima" ? s[k].valore : null), box = $("tabella-piani"), fuoco = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.campo : null;
    const P = M.piani = pianiUtili(corpiUso(), { piani: scritta("piani_fuori_terra"), interrati: scritta("piani_interrati") || 0, lorda: scritta("superficie_lorda"), correzioni: M.correzioni, altezza: val("sottotetto-altezza", 1.5) });
    const campo = (r, k, nome, d) => {
      const i = h("input", "campo-stretto"), x = (M.correzioni[r.id] || {})[k]; Object.assign(i, { type: "number", min: 0, step: "any", value: x ?? "", placeholder: EUGENIO_NUMERI.formato(r[k], d) }); i.dataset.campo = `${r.id}-${k}`;
      i.setAttribute("aria-label", `${nome}, ${r.nome}`);
      i.addEventListener("change", () => { const v = E.numero(i.value), c = (M.correzioni[r.id] = M.correzioni[r.id] || {}); if (v === null || v < 0) delete c[k]; else c[k] = v; if (k === "muri" && v !== null) delete c.quota; if (k === "quota" && v !== null) delete c.muri; cambiati(); });
      return i;
    };
    const righe = P.righe.map((r) => { const s = h("input"); s.type = "checkbox"; s.checked = r.caldo; s.dataset.campo = `${r.id}-caldo`; s.setAttribute("aria-label", `${r.nome}: scaldato`); s.addEventListener("change", () => { (M.correzioni[r.id] = M.correzioni[r.id] || {}).caldo = s.checked; cambiati(); });
      return { celle: [r.nome, campo(r, "lorda", "Superficie lorda in m²", 0), campo(r, "muri", "Muri in m²", 0), campo(r, "quota", "Quota netta in percento", 0), fmt(r.netta), s] }; });
    const t = P.totale; righe.push({ classe: "totale", celle: ["totale", fmt(t.lorda), fmt(t.muri), t.lorda ? fmt(100 * t.netta / t.lorda) : "—", fmt(t.netta), ""] }, { classe: "totale", celle: ["solo scaldati", fmt(t.lordaCalda), fmt(t.lordaCalda - t.nettaCalda), t.lordaCalda ? fmt(100 * t.nettaCalda / t.lordaCalda) : "—", fmt(t.nettaCalda), ""] });
    box.replaceChildren();
    M.sezioni.piani = tabella(box, [["Piano"], ["Lorda m²", 1], ["Muri m²", 1], ["Netta %", 1], ["Netta m²", 1], ["Scaldato"]], righe, "Superficie utile piano per piano");
    M.sezioni.piani.testi = [`Superficie utile dei piani scaldati: ${fmt(t.nettaCalda)} m². Valori di partenza: lorda dalla sagoma e dai piani, netta pari al ${fmt(100 * E.NETTA_SU_LORDA)} % della lorda (scelta di EuGEnio).`];
    if (fuoco) { const i = box.querySelector(`[data-campo="${fuoco}"]`); if (i) i.focus(); }
    $("usa-netta").disabled = !(t.nettaCalda > 0); $("usa-netta").textContent = `Usa ${fmt(t.nettaCalda)} m² come superficie netta`;
    $("azzera-piani").disabled = !Object.keys(M.correzioni).length;
  }
  function cambiati() { M.toccati.add("piani"); for (const [k, v] of Object.entries(M.correzioni)) if (!Object.keys(v).length) delete M.correzioni[k]; piani(); if (radice.EUGENIO_COLLEGAMENTO) radice.EUGENIO_COLLEGAMENTO.aggiorna(); }

  // ------------------------------------------------------------------ scheda
  function datiScheda() {
    const r = radice.EUGENIO_EDIFICIO3D.corpoReport() || {}, nome = (r.edificio || {}).nome || "Edificio";
    return { nome, comune: st.comune ? st.comune.nome : null, corpi: st.corpi, vicini: st.vicini, vetrate: A.vetriDisegnati(), uso: usoScelto(), superfici: st.superfici, piani: M.piani, nomeCorpo: (id) => A.nomeCorpo(id), altezzaDa: (c) => radice.EUGENIO_EDIFICIO3D.testoAltezza(c), fonti: [...new Set(r.fonti || [])] };
  }
  const salva = (dati, nome, tipo) => { const a = h("a"); a.href = URL.createObjectURL(new Blob([dati], { type: tipo })); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); };
  async function scarica(che) {
    const dire = (t, e) => A.messaggio("messaggio-scheda", t, e), file = `superfici_${String(st.edificio).replace(/[^\w-]+/g, "_").slice(0, 40)}`;
    try {
      const d = datiScheda(); let nome;
      if (che === "csv") salva(`\uFEFF${csv(scheda(d))}`, nome = `${file}.csv`, "text/csv;charset=utf-8");
      if (che === "xlsx") { dire("Preparo il file Excel…"); salva(radice.EUGENIO_DOCUMENTI.xlsx(await radice.EUGENIO_XLSX.fflate(), scheda(d)), nome = `${file}.xlsx`, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"); }
      if (che === "geojson") salva(JSON.stringify(modello3d(st.corpi, st.proj.indietro, { nome: d.nome, fonti: d.fonti }), null, 1), nome = `${file}.geojson`, "application/geo+json");
      dire(`Download avviato: ${nome}.`);
    } catch (e) { console.error(e); dire(`File non preparato: ${e.message}.`, true); }
  }
  function pareti() {
    const g = st.geometria, box = $("scheda-pareti"), d = scheda({ corpi: st.corpi, vicini: st.vicini, vetrate: A.vetriDisegnati(), uso: usoScelto() }), t = d.sezioni[1].blocchi[0], q = E.quotaVetrataStimata(g, usoScelto(), A.vetriDisegnati());
    box.replaceChildren();
    M.sezioni.pareti = tabella(box, [["Parete verso"], ["Lorda m²", 1], ["Finestre m²", 1], ["Opaca m²", 1]], t.righe.map((r, i) => ({ classe: i === t.righe.length - 1 ? "totale" : null, celle: [r[0], ...r.slice(1, 4).map((x) => fmt(x))] })), "Pareti per orientamento");
    const nota = !q ? "" : q.fonte === "disegnate" ? `Finestre: ${fmt(q.m2)} m², quelle che il disegno 3D di EuGEnio ipotizza sulle facciate (le stesse di «Facciate e tetti»). Non sono rilevate.` : `Finestre: ${fmt(q.m2)} m², stimate con il ${fmt(100 * q.finestre_su_pareti)} % delle pareti (uso ${q.uso}), perché il disegno 3D qui non ne prevede. Non sono rilevate.`;
    M.sezioni.pareti.testi = [nota]; box.appendChild(h("p", "aiuto", nota));
  }

  // ------------------------------------------------------------------ luce
  const LATI = new Map();                                                             // facciate fra cui scegliere: chiave → { c, tratto, az }
  function facciate() {
    const sel = $("luce-facciata"), prima = sel.value, l = []; LATI.clear();
    const altri = st.vicini.filter((v) => !st.corpi.some((c) => c.edificio === v.edificio));
    st.corpi.forEach((c, i) => {
      const sopra = E.sovrapposti(c, st.corpi).sopra, ccw = E.areaConSegno(c.ring) > 0;
      E.latiCorpo(c).forEach(([a, b], k) => {
        const az = E.orientamento(a, b, ccw), t = E.tratti(c, a, b, az, sopra, st.corpi, altri).filter((x) => x.copre && Math.max(x.copre.stesso, x.copre.vicini) < c.gronda - 2).sort((x, y) => y.fine - y.inizio - x.fine + x.inizio)[0];
        if (t && t.fine - t.inizio >= 1.5) l.push({ chiave: `${i + 1}-${k + 1}`, c, a, b, az, t, lung: t.fine - t.inizio });
      });
    });
    l.sort((x, y) => y.lung - x.lung).slice(0, 40).forEach((x) => LATI.set(x.chiave, x));
    sel.replaceChildren(...[...LATI.values()].map((x) => { const o = h("option", null, `${NOMI[E.settore(x.az)]}, ${fmt(x.lung)} m${st.corpi.length > 1 ? ` – ${A.nomeCorpo(x.c.id, true)}` : ""}`); o.value = x.chiave; return o; }));
    if (LATI.has(prima)) sel.value = prima; else { const s = [...LATI.values()].find((x) => E.settore(x.az) === "S"); if (s) sel.value = s.chiave; }
  }
  const quantiPiani = (c) => { const s = st.superfici || {}, x = (s.per_corpo || []).find((y) => y.corpo === c.id); return Math.max(1, (x && x.piani) || 1); };
  function stanza() {
    return { stanza: { larghezza: val("stanza-larghezza", 3.5), profondita: val("stanza-profondita", 4), altezza: val("stanza-altezza", 2.7) },
      finestra: { numero: Math.max(1, Math.round(val("luce-finestre", 1))), larghezza: val("luce-larghezza", 1.2), altezza: val("luce-altezza", 1.5), davanzale: val("luce-davanzale", 0.9), telaio: m("luce-telaio", 25) },
      vetro: m("luce-vetro", 70), arretramento: m("luce-arretramento", 20), sporto: m("luce-sporto", 0), sopra: m("luce-sporto-sopra", 30), riflessioni: { pavimento: m("rifl-pavimento", 30), pareti: m("rifl-pareti", 60), soffitto: m("rifl-soffitto", 70) } };
  }
  function errori(q) {
    const f = q.finestra, s = q.stanza;
    if (!(s.larghezza > 0 && s.profondita > 0 && s.altezza > 0 && f.larghezza > 0 && f.altezza > 0)) return "Misure della stanza e della finestra: servono numeri maggiori di zero.";
    if (f.davanzale + f.altezza > s.altezza + 1e-9) return `La finestra non sta nella stanza: davanzale e altezza insieme fanno ${fmt(f.davanzale + f.altezza, 2)} m, la stanza è alta ${fmt(s.altezza, 2)} m.`;
    if (f.numero * f.larghezza > s.larghezza + 1e-9) return `Le finestre sono più larghe della parete (${fmt(s.larghezza, 2)} m).`;
    return f.telaio >= 1 || q.vetro > 1 || Object.values(q.riflessioni).some((x) => x >= 1) ? "Telaio, vetro e riflessioni sono percentuali: devono stare sotto il 100 %." : null;
  }
  async function calcolaLuce() {
    const box = $("luce"), mio = ++giro, q = stanza(), no = errori(q);
    if (no) { box.replaceChildren(h("p", "messaggio errore", no)); delete M.sezioni.luce; return; }
    const F = LATI.get($("luce-facciata").value), mano = num("luce-ostruzione"), ost = mano === null && F ? A.ostacoliRelativi() : [], lont = mano === null && F ? await A.orizzonteLontano() : null;
    if (mio !== giro || !st.corpi.length) return;
    const f0 = q.finestra, pos = Math.max(2, Math.min(98, val("luce-posizione", 50))) / 100, memoria = new Map();
    const n = F ? quantiPiani(F.c) : 1, alto = F ? F.c.gronda / n : 3, piano = Math.max(0, Math.min(n - 1, Math.round(val("luce-piano", 0))));
    const coperto = (k) => !!F && Math.max(F.t.copre.stesso, F.t.copre.vicini) > k * alto + f0.davanzale + f0.altezza / 2;
    const orizzonte = (z) => {                                                        // profilo di case, alberi e terreno davanti alla finestra, alla sua altezza
      if (mano !== null || !F) return null;
      const k = z.toFixed(2); if (memoria.has(k)) return memoria.get(k);
      const L = Math.hypot(F.b[0] - F.a[0], F.b[1] - F.a[1]), t = (F.t.inizio + pos * (F.t.fine - F.t.inizio)) / L, p = [F.a[0] + (F.b[0] - F.a[0]) * t + Math.sin(F.az * GRAD) * 0.1, F.a[1] + (F.b[1] - F.a[1]) * t + Math.cos(F.az * GRAD) * 0.1, A.rel(F.c) + z];
      const o = E.uniscio(E.orizzonte(p, ost), lont); memoria.set(k, o); return o;
    };
    const conto = (k, cambia = {}) => {
      const x = { ...q, ...cambia, finestra: { ...f0, ...(cambia.finestra || {}) }, riflessioni: { ...q.riflessioni, ...(cambia.riflessioni || {}) } }, f = x.finestra;
      const cielo = cieloFinestra({ larghezza: f.larghezza, altezza: f.altezza, arretramento: x.arretramento, sporto: x.sporto, sopra: x.sopra, orizzonte: orizzonte(k * alto + f.davanzale + f.altezza / 2), azimut: F ? F.az : 180, ostruzione: mano || 0 });
      return { ...luce({ ...x, cielo }), cielo };
    };
    const r = conto(piano), soglia = num("luce-soglia") ?? (usoScelto() === "residenziale" ? LEGGE.fattore : null), dentro = h("div"), testi = [];
    const nota = (t) => { dentro.appendChild(h("p", "aiuto", t)); testi.push(t); };
    if (coperto(piano)) { dentro.appendChild(avviso("A questo piano la parete è coperta da un altro corpo: la finestra non può esserci. Scegli un altro piano o un'altra facciata.", "non-va")); box.replaceChildren(dentro); delete M.sezioni.luce; return; }
    const c = h("div", "cifre"); c.append(cifra(fmt(r.fattore, 1), "%", "fattore medio di luce diurna", F ? `${piano ? `piano ${piano}` : "piano terra"}, facciata a ${NOMI[E.settore(F.az)]}` : null), cifra(fmt(200 * r.cielo), "%", "cielo che il vetro vede", "100 % = davanti è tutto libero"), cifra(fmt(r.vetroM2, 2), "m²", "di solo vetro", `foro ${fmt(r.foro, 2)} m²`)); dentro.appendChild(c);
    if (soglia !== null) { const va = r.fattore >= soglia - 1e-9, t = `${va ? "Sopra" : "Sotto"} la soglia di ${fmt(soglia, soglia % 1 ? 1 : 0)} %${num("luce-soglia") === null ? " che il DM 5/7/1975 chiede per le stanze delle abitazioni" : " scritta da te"}: è una stima, non la verifica di progetto.`; dentro.appendChild(avviso(t, va ? "va" : "non-va")); testi.push(t); }
    else nota("Per questo uso scrivi tu la soglia da confrontare: scuole, ospedali e bandi pubblici hanno regole proprie.");
    const arch = f0.davanzale + f0.altezza; if (q.stanza.profondita > 2.5 * arch) { const t = `La stanza è profonda ${fmt(q.stanza.profondita, 1)} m, più di due volte e mezzo l'altezza dell'architrave: in fondo resterà buia anche se il valore medio è buono.`; dentro.appendChild(avviso(t)); testi.push(t); }
    // che cosa lo alza: una modifica per riga
    const spazio = q.stanza.altezza - arch, mosse = [[`vetro più chiaro (trasmissione ${fmt(100 * Math.min(0.8, q.vetro + 0.1))} %)`, q.vetro < 0.795 && { vetro: Math.min(0.8, q.vetro + 0.1) }], ["telaio più sottile (10 punti in meno)", f0.telaio > 0.1 && { finestra: { telaio: f0.telaio - 0.1 } }],
      ["finestra più larga del 20 %", f0.numero * f0.larghezza * 1.2 <= q.stanza.larghezza && { finestra: { larghezza: f0.larghezza * 1.2 } }], [`architrave più in alto di ${fmt(100 * Math.min(0.3, spazio))} cm`, spazio > 0.02 && { finestra: { altezza: f0.altezza + Math.min(0.3, spazio) } }],
      ["senza sporto sopra la finestra", q.sporto > 0 && { sporto: 0 }], ["vetro a filo della facciata", q.arretramento > 0.02 && { arretramento: 0 }], ["pareti e soffitto più chiari (10 punti in più)", Math.max(q.riflessioni.pareti, q.riflessioni.soffitto) <= 0.8 && { riflessioni: { pareti: q.riflessioni.pareti + 0.1, soffitto: q.riflessioni.soffitto + 0.1 } }]]
      .filter((x) => x[1]).map(([nome, x]) => ({ nome, v: conto(piano, x).fattore }));
    if (F && piano === n - 1) { const o = orizzonte(F.c.colmo > F.c.gronda ? F.c.colmo + 0.1 : F.c.gronda + 0.1); mosse.push({ nome: "un lucernario con 1 m² di vetro", v: luce({ ...q, cielo: r.cielo, lucernario: 1, cieloLucernario: o ? E.svf(o) : 1 }).fattore }); }
    mosse.sort((a, b) => b.v - a.v); dentro.appendChild(h("h3", null, "Che cosa lo alza"));
    M.sezioni.luce = tabella(dentro, [["Una modifica alla volta"], ["Fattore medio", 1], ["Differenza", 1]], mosse.map((x) => ({ celle: [x.nome, perc(x.v), `${x.v >= r.fattore ? "+" : "−"}${fmt(Math.abs(x.v - r.fattore), 1)}`] })), "Che cosa alza la luce naturale");
    if (F && n > 1) { dentro.appendChild(h("h3", null, "La stessa stanza agli altri piani")); const righe = []; for (let k = 0; k < Math.min(n, 20); k++) { if (coperto(k)) { righe.push({ celle: [k ? `piano ${k}` : "piano terra", "parete coperta", "—"] }); continue; } const x = conto(k); righe.push({ celle: [k ? `piano ${k}` : "piano terra", `${fmt(200 * x.cielo)} %`, perc(x.fattore)] }); } M.sezioni.lucePiani = tabella(dentro, [["Piano"], ["Cielo visto", 1], ["Fattore medio", 1]], righe, "Luce naturale piano per piano"); } else delete M.sezioni.lucePiani;
    testi.unshift(`Fattore medio di luce diurna ${perc(r.fattore)}: stanza di ${fmt(q.stanza.larghezza, 2)} × ${fmt(q.stanza.profondita, 2)} × ${fmt(q.stanza.altezza, 2)} m, ${f0.numero} ${f0.numero > 1 ? "finestre" : "finestra"} di ${fmt(f0.larghezza, 2)} × ${fmt(f0.altezza, 2)} m, vetro al ${fmt(100 * q.vetro)} %, cielo visto ${fmt(200 * r.cielo)} %${mano !== null ? ` (ostacolo scritto: ${fmt(mano)}°)` : " (ostacoli dal 3D)"}.`);
    nota(`Formula della Circolare del Ministero dei Lavori pubblici 3151/1967 con cielo coperto e uniforme. ${mano !== null ? "L'ostacolo davanti è quello scritto da te." : "Davanti alla finestra EuGEnio vede le case, gli alberi accesi e i rilievi del 3D."} La luce riflessa da facciate e strada non è contata. Il valore è una media: dice poco delle stanze profonde o a elle.`);
    M.sezioni.luce.testi = testi; box.replaceChildren(dentro);
  }
  function calcolaAria() {
    const box = $("aeroilluminante"), q = stanza(), f = q.finestra, no = errori(q); box.replaceChildren();
    if (no) { box.appendChild(h("p", "aiuto", "Correggi prima le misure della stanza.")); delete M.sezioni.aria; return; }
    const tipo = $("aria-apertura").value, pav = q.stanza.larghezza * q.stanza.profondita, ap = num("aria-apribile") !== null ? m("aria-apribile") : { battente: 1, scorrevole: 0.5, fissa: 0 }[tipo], r = m("aria-risvolto", 3);
    $("aria-apribile").placeholder = fmt(100 * { battente: 1, scorrevole: 0.5, fissa: 0 }[tipo]);
    const x = aria({ pavimento: pav, numero: f.numero, larghezza: f.larghezza, altezza: f.altezza, telaio: f.telaio, apribile: ap, risvolto: r }), frazione = (v) => (v > 0 ? `1/${fmt(1 / v, 1)}` : "0"), locale = $("aria-locale").value, min = LEGGE.altezza[locale];
    M.sezioni.aria = tabella(box, [["Che cosa si misura"], ["Oggi m²", 1], ["÷ pavimento", 1], ["Dopo m²", 1], ["÷ pavimento", 1]], [["foro", "foro nel muro"], ["vetro", "solo vetro"], ["apribile", "parte che si apre"]].map(([k, n]) => ({ celle: [n, fmt(x.oggi[k], 2), frazione(x.oggi.rapporti[k]), fmt(x.dopo[k], 2), frazione(x.dopo.rapporti[k])] })), "Rapporto fra finestra e pavimento");
    const testi = [`Pavimento ${fmt(pav, 1)} m²: un ottavo è ${fmt(x.serve, 2)} m².`];
    const dire = (t, v) => { box.appendChild(avviso(t, v)); testi.push(t); };
    if (locale !== "accessorio") {
      const va = (y) => y >= 1 / 8 - 1e-9;
      dire(`Con la parte che si apre, che è ciò che nomina il DM 5/7/1975: oggi ${va(x.oggi.rapporti.apribile) ? "almeno" : "meno di"} 1/8, dopo ${va(x.dopo.rapporti.apribile) ? "almeno" : "meno di"} 1/8.`, va(x.oggi.rapporti.apribile) && va(x.dopo.rapporti.apribile) ? "va" : "non-va");
      dire(x.margine > 0.0005 ? `Con il foro nel muro restano ${fmt(100 * x.margine, 1)} cm per lato (due fianchi e architrave) prima di scendere sotto 1/8; il foro di oggi basta per ${fmt(x.pavimentoMassimo.oggi, 1)} m² di pavimento, quello ristretto per ${fmt(x.pavimentoMassimo.dopo, 1)} m².` : `Il foro nel muro è già al limite o sotto 1/8: basta per ${fmt(x.pavimentoMassimo.oggi, 1)} m² di pavimento.`, x.margine >= r ? "va" : "non-va");
    } else { const t = "Bagni, corridoi, disimpegni, scale e ripostigli non hanno l'obbligo di luce naturale diretta del DM 5/7/1975."; box.appendChild(h("p", "aiuto", t)); testi.push(t); }
    dire(`Altezza ${fmt(q.stanza.altezza, 2)} m: ${q.stanza.altezza >= min - 1e-9 ? "almeno" : "sotto"} ${fmt(min, 2)} m, il minimo del DM 5/7/1975 per ${{ abitabile: "le stanze abitabili", montagna: "le stanze abitabili nei comuni oltre 1.000 m", accessorio: "bagni, corridoi e ripostigli" }[locale]}.`, q.stanza.altezza >= min - 1e-9 ? "va" : "non-va");
    M.sezioni.aria.testi = testi;
  }

  // ------------------------------------------------------------------ cappotto
  function calcolaCappotto() {
    const box = $("cappotto"), ip = m("cap-parete", 12), it = m("cap-tetto", 0), pp = m("cap-pavimento", 0), alt = val("cap-altezza", 2.7), posa = $("cap-posa").value, posaT = $("cap-posa-tetto").value, piani = Object.fromEntries(st.corpi.map((c) => [c.id, quantiPiani(c)]));
    box.replaceChildren();
    if ([ip, it, pp].some((v) => v < 0 || v > 1)) { box.appendChild(h("p", "messaggio errore", "Spessori dell'isolante: scrivi i centimetri, da 0 a 100.")); delete M.sezioni.cappotto; return; }
    const x = cappotto(st.corpi, st.vicini, { parete: ip, posaParete: posa, tetto: it, posaTetto: posaT, pavimento: pp, muro: m("cap-muro", 40), altezza: alt, piani }), a = x.prima, b = x.dopo, righe = [];
    const diff = (u, v, d) => `${v >= u ? "+" : "−"}${fmt(Math.abs(v - u), d)}`, riga = (n, k, unita, d = 0) => righe.push({ celle: [`${n} (${unita})`, fmt(a[k], d), fmt(b[k], d), diff(a[k], b[k], d), a[k] ? `${b[k] >= a[k] ? "+" : "−"}${fmt(Math.abs(100 * (b[k] / a[k] - 1)), 1)} %` : "—"] });
    riga("Volume lordo", "volume", "m³"); riga("Superficie disperdente", "disperdente", "m²"); riga("Rapporto S/V", "sv", "1/m", 3); riga("Pareti esposte", "pareti", "m²"); riga("Tetti", "tetti", "m²"); riga("Sagoma a terra", "pianta", "m²", 1);
    const netta = (st.superfici && st.superfici.superficie_netta || {}).valore;
    if (x.nettaPersa > 0 && netta) righe.push({ celle: ["Superficie utile (m²)", fmt(netta), fmt(netta - x.nettaPersa), `−${fmt(x.nettaPersa, 1)}`, `−${fmt(100 * x.nettaPersa / netta, 1)} %`] });
    if (x.distanza) righe.push({ celle: ["Distanza dall'edificio vicino (m)", fmt(x.distanza.oggi, 2), fmt(x.distanza.dopo, 2), diff(x.distanza.oggi, x.distanza.dopo, 2), ""] });
    M.sezioni.cappotto = tabella(box, [["Misura"], ["Prima", 1], ["Dopo", 1], ["Differenza", 1], ["", 1]], righe, "Prima e dopo il cappotto");
    const testi = [`Isolante: pareti ${fmt(100 * ip, 1)} cm dall'${posa}, tetto ${fmt(100 * it, 1)} cm dall'${posaT}, pavimento ${fmt(100 * pp, 1)} cm dall'interno.`], nota = (t) => { box.appendChild(h("p", "aiuto", t)); testi.push(t); };
    if (posa === "interno" && ip > 0) nota("Il cappotto interno non cambia volume e superfici esterne: toglie spazio lungo tutte le pareti esposte, a ogni piano.");
    if (x.altezza.unico < alt - 1e-9) {
      const un = Object.values(piani).every((n) => n === 1), basso = un ? x.altezza.unico : Math.min(x.altezza.ultimo, x.altezza.terra), persi = alt - basso;
      const t = `Altezza interna: da ${fmt(alt, 2)} a ${fmt(basso, 2)} m${un ? "" : " al piano che perde di più"}.` + (basso >= LEGGE.altezza.abitabile - 1e-9 ? "" : persi <= LEGGE.derogaIsolamento + 1e-9 && alt >= LEGGE.altezza.abitabile - 1e-9 ? " È sotto 2,70 m ma entro i 10 cm che il DM 28/10/2025 ammette negli edifici esistenti con ristrutturazione importante o riqualificazione energetica." : " È sotto i 2,70 m del DM 5/7/1975: controlla con il Comune prima di progettare.");
      box.appendChild(avviso(t, basso >= LEGGE.altezza.abitabile - 1e-9 ? "va" : "attenzione")); testi.push(t);
    }
    if (x.aderenti) nota(`${x.aderenti === 1 ? "Un corpo vicino è in aderenza" : `${fmt(x.aderenti)} corpi vicini sono in aderenza`}: la parete in comune non si isola.`);
    nota("La distanza è quella fra le sagome: il confine di proprietà non c'è. Per volumi, distanze e altezze esistono regole di favore per chi isola: chiedi al Comune. Qui ci sono solo le misure.");
    M.sezioni.cappotto.testi = testi;
  }

  let t = 0;
  // daFare: c'è un ricalcolo in attesa (lo guardano le prove)
  const ridisegna = () => { clearTimeout(t); M.daFare = true; t = setTimeout(async () => { if (st.corpi.length) { calcolaAria(); calcolaCappotto(); await calcolaLuce(); } M.daFare = false; }, 60); };
  PAGINE.push({
    collega(x) {
      A = x; ({ $, h, fmt } = A); st = A.stato;
      for (const id of ["passo-luce", "passo-aria", "passo-cappotto"]) $(id).addEventListener("change", () => { M.toccati.add(id.slice(6)); ridisegna(); });
      $("sottotetto-altezza").addEventListener("change", () => { if (st.corpi.length) cambiati(); });
      $("azzera-piani").addEventListener("click", () => { M.correzioni = {}; cambiati(); });
      $("usa-netta").addEventListener("click", () => { const i = $("csv-superficie_netta"); M.toccati.add("piani"); i.value = Math.round(M.piani.totale.nettaCalda); i.dispatchEvent(new Event("input", { bubbles: true })); i.dispatchEvent(new Event("change", { bubbles: true })); A.messaggio("messaggio-piani", `Superficie netta: ${fmt(+i.value)} m², riportata in «Piani e superfici».`); });
      for (const k of ["csv", "xlsx", "geojson"]) $(`scheda-${k}`).addEventListener("click", () => scarica(k));
      if (radice.EUGENIO_COLLEGAMENTO) radice.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["piani_utili"], pronto: () => st.pronto, leggi: () => (st.pronto ? { piani_utili: scriviCorrezioni(M.correzioni) || null } : null),
        applica(p) { const c = leggiCorrezioni(p.get("piani_utili")); if (Object.keys(c).length) { M.correzioni = c; M.toccati.add("piani"); if (st.corpi.length) piani(); } } });
    },
    aggiorna() {
      if (!st.corpi.length) return undefined;
      if (M.edificio !== null && M.edificio !== st.edificio) { M.correzioni = {}; M.toccati.clear(); A.messaggio("messaggio-piani", ""); A.messaggio("messaggio-scheda", ""); }
      M.edificio = st.edificio; piani(); pareti(); facciate(); ridisegna(); return undefined;
    },
    // nel report: le pareti sempre, il resto solo se l'utente ci ha lavorato (i valori di partenza di una stanza non sono suoi)
    report(r) {
      const l = [M.sezioni.pareti, M.toccati.has("piani") && M.sezioni.piani, ...(M.toccati.has("luce") ? [M.sezioni.luce, M.sezioni.lucePiani] : []), (M.toccati.has("aria") || M.toccati.has("luce")) && M.sezioni.aria, M.toccati.has("cappotto") && M.sezioni.cappotto].filter(Boolean);
      if (l.length) r.sezioni_edificio = [...(r.sezioni_edificio || []), ...l];
      if (M.toccati.has("luce") || M.toccati.has("aria")) r.fonti = [...(r.fonti || []), "DM 5/7/1975, artt. 1 e 5 (altezze, fattore medio di luce diurna, superficie apribile)", "Circolare del Ministero dei Lavori pubblici n. 3151 del 22/5/1967 (formula del fattore medio di luce diurna)"];
      return undefined;
    },
  });
  radice.EUGENIO_GEOMETRIA_PAGINA = { M, LATI, stanza, datiScheda };
})(typeof self !== "undefined" ? self : globalThis);
