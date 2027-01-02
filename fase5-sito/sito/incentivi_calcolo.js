"use strict";
// Ecobonus e Conto Termico: regole e conti (31/12/2026, ampliato il 02/01/2027). Solo calcoli, senza DOM; pagina in edificio_incentivi.js, prove con node.
// Le regole stanno tutte in REGOLE, con la fonte e la data di lettura: quando cambia una norma si cambia lì.
//  Ecobonus       art. 360-ter del testo unico delle imposte sui redditi (D.Lgs. 117/2026), inserito dall'art. 1, comma 19, della
//                 L. 30/12/2026 n. 242 (GU n. 302 del 30/12/2026, S.O. n. 48): spese del 2027. Requisiti: DM 6/8/2020, All. E e F;
//                 per i lavori iniziati dal 4/2/2026 anche le prestazioni stagionali del D.Lgs. 5/2026, All. IV.
//  Conto Termico  DM 7/8/2025 (GU n. 224 del 26/9/2025). Il decreto correttivo firmato il 26/11/2026 NON è in queste regole.
(function (radice) {
  const fin = (x) => typeof x === "number" && Number.isFinite(x), ZONE = ["A", "B", "C", "D", "E", "F"];
  const perZona = (v) => Object.fromEntries(ZONE.map((z, i) => [z, v[i]]));
  // Una tabella sola per le due pagine. cop: DM 6/8/2020, All. F (numero, o [fino a 35 kW, oltre]); scop ed eta (ηs %): D.Lgs. 5/2026, All. IV,
  // uguali al DM 7/8/2025; corr: punti da togliere passando da SCOP a ηs = 40·SCOP − corr (al minimo di legge i due valori devono
  // coincidere: 3 per aria e salamoia, 8 per l'acqua di falda); ci: Conto Termico, [fino a 35 kW, oltre], null = scritto dall'utente;
  // da/a: kW per cui vale la riga; costo: €/kW dei soli beni, DM 14/2/2022, All. A.
  const PDC = {
    "aria/aria split (fino a 12 kW)": { cop: 3.9, scop: 3.8, eta: 149, corr: 3, ci: [0.070, null], a: 12, costo: 720 },
    "aria/aria VRF": { cop: 3.9, scop: 3.5, eta: 137, corr: 3, ci: [0.150, 0.055], da: 12, costo: 720 },
    "aria/aria rooftop": { cop: 3.9, scop: 3.2, eta: 125, corr: 3, ci: null, costo: 720 },
    "aria/acqua, media temperatura": { cop: [4.1, 3.8], scop: 2.825, eta: 110, corr: 3, ci: [0.150, 0.060], costo: 1560 },
    "aria/acqua, bassa temperatura": { cop: [4.1, 3.8], scop: 3.2, eta: 125, corr: 3, ci: [0.150, 0.060], costo: 1560 },
    "acqua/acqua, media temperatura": { cop: 5.1, scop: 2.95, eta: 110, corr: 8, ci: [0.160, 0.060], costo: 1560 },
    "acqua/acqua, bassa temperatura": { cop: 5.1, scop: 3.325, eta: 125, corr: 8, ci: [0.160, 0.060], costo: 1560 },
    "acqua/aria": { cop: 4.7, scop: 3.625, eta: 137, corr: 8, ci: null, costo: 1560 },
    "geotermica (salamoia/acqua), media temperatura": { cop: 4.3, scop: 2.825, eta: 110, corr: 3, ci: [0.160, 0.060], costo: 2280 },
    "geotermica (salamoia/acqua), bassa temperatura": { cop: 4.3, scop: 3.2, eta: 125, corr: 3, ci: [0.160, 0.060], costo: 2280 },
    "geotermica (salamoia/aria), fino a 12 kW": { cop: 4.3, scop: 3.8, eta: 149, corr: 3, ci: null, a: 12, costo: 2280 },
    "geotermica (salamoia/aria), oltre 12 kW": { cop: 4.3, scop: 3.625, eta: 137, corr: 8, ci: null, da: 12, costo: 2280 } };
  // nomi usati prima negli indirizzi salvati
  const ALIAS = { "aria/aria": "aria/aria split (fino a 12 kW)", "aria/acqua": "aria/acqua, media temperatura", "salamoia/aria": "geotermica (salamoia/aria), fino a 12 kW", "geotermica (salamoia/aria)": "geotermica (salamoia/aria), fino a 12 kW", "salamoia/acqua": "geotermica (salamoia/acqua), media temperatura", "acqua/acqua": "acqua/acqua, media temperatura" };
  const tipoPdc = (t) => PDC[t] || PDC[ALIAS[t]] || null;
  const REGOLE = {
    letto: "31/12/2026",
    // DM 6/8/2020, Allegato E, Tabella 1 (W/m²K); uguali nell'Allegato 1 del DM 7/8/2025
    U: { tetto: perZona([0.27, 0.27, 0.27, 0.22, 0.20, 0.19]), pavimento: perZona([0.40, 0.40, 0.30, 0.28, 0.25, 0.23]),
      parete: perZona([0.38, 0.38, 0.30, 0.26, 0.23, 0.22]), finestre: perZona([2.60, 2.60, 1.75, 1.67, 1.30, 1.00]) },
    pdc: PDC,
    ecobonus: { anno: 2027, abitazione: 0.5, altri: 0.36, unita: 96000, parti: 40000, rate: 10, quotaInvolucro: 0.25, inverter: 0.95, sogliaCop: 35,      // con inverter il COP minimo scende del 5 %
      scaldacqua: 2.6, gtot: 0.35, lati: [90, 270], alLimite: 22.5, potenza: 1.10, giorniEnea: 90,
      // DM 14/2/2022, All. A: costi massimi dei soli beni, senza IVA, posa e progettisti. Pareti e finestre: [zone A–C, zone D–F]
      costi: { tetto: { esterno: 276, interno: 120, ventilato: 300 }, pavimento: { esterno: 144, interno: 180 }, parete: { esterno: [180, 195], interno: [96, 104], ventilato: [240, 260] },
        finestre: [660, 780], oscuranti: [780, 900], schermature: 276, regolazione: 60, scaldacqua: [1200, 1500], litri: 150, ibrida: 1860 },
      fonti: [["L. 30/12/2026 n. 242, art. 1, comma 19 (art. 360-ter del testo unico delle imposte sui redditi)", "https://www.gazzettaufficiale.it/eli/gu/2026/12/30/302/so/48/sg/pdf"],
        ["DM 6/8/2020, requisiti tecnici", "https://www.gazzettaufficiale.it/eli/id/2020/10/05/20A05394/sg"], ["ENEA – Detrazioni fiscali", "https://www.efficienzaenergetica.enea.it/detrazioni-fiscali.html"],
        ["Vademecum ENEA sull'Ecobonus, ottobre 2026 (raccolta ANCE)", "https://ance.it/wp-content/uploads/allegati/Vademecum_Ecobonus_ott_26.pdf"],
        ["D.Lgs. 5/2026, Allegato IV, prestazioni stagionali (riproduzione non ufficiale)", "https://www.studiotecnicopagliai.it/wp-content/uploads/2026/09/DLgs_5_2026_parti_grafiche_art30.pdf"],
        ["DM 14/2/2022, Allegato A, costi massimi dei beni (tabella riprodotta da BibLus)", "https://biblus.acca.it/massimali-superbonus-ecco-la-lista-dei-costi-massimi-ammissibili-in-pdf/"]] },
    casa: { unita: 96000 },                                  // Bonus casa 2027 (art. 360-quater): stesse percentuali
    conto: { massimo: 0.65, quota: 0.40, quotaFredda: 0.50, quotaInsieme: 0.55, ue: 0.10,
      sogliaUnica: 15000, sogliaCorrettivo: 50000,           // rata unica ai privati: DM 7/8/2025; schema del correttivo
      imprese: { involucro: 0.25, rinnovabili: 0.45 }, risparmioImprese: [0.10, 0.20],
      // stufe e termocamini: 3,35·ln(Pn)·ore·Ci·Ce; stelle minime e accumulo delle caldaie
      biomassa: { fattore: 3.35, ci: 0.055, ceMassimo: 1.5, litriKw: 20 },
      costi: { tetto: { esterno: 300, interno: 150, ventilato: 350 }, pavimento: { esterno: 170, interno: 150 }, parete: { esterno: 200, interno: 100, ventilato: 250 },
        finestre: perZona([700, 700, 700, 800, 800, 800]), schermature: 250 }, tettoInvolucro: 1000000, tettoFinestre: 500000, tettoSchermature: 90000,
      Quf: perZona([600, 850, 1100, 1400, 1700, 1800]),
      solare: { soglie: [12, 50, 200, 500], acs: [0.35, 0.32, 0.13, 0.12, 0.11], riscaldamento: [0.36, 0.33, 0.13, 0.12, 0.11] },
      fonti: [["DM 7/8/2025, Conto Termico 3.0 (GU n. 224 del 26/9/2025)", "https://www.gazzettaufficiale.it/eli/gu/2025/09/26/224/sg/pdf"],
        ["Nota ANCE sul Conto Termico 3.0 (rata unica fino a 15.000 €)", "https://ance.it/wp-content/uploads/allegati/Approfondimento_Conto_Termico_3_0.pdf"],
        ["GSE – avviso del 18/12/2026 sul decreto correttivo", "https://www.gse.it/servizi-per-te_site/news_site/Pagine/conto-termico-3-adeguamento-del-portaltermico-al-decreto-correttivo.aspx"]] } };

  const NOMI = { parete: "Isolamento delle pareti", tetto: "Isolamento del tetto", pavimento: "Isolamento del pavimento", finestre: "Finestre con infissi", schermature: "Schermature solari",
    pdc: "Pompa di calore al posto dell'impianto", solare: "Solare termico per l'acqua calda", scaldacqua: "Scaldacqua a pompa di calore", regolazione: "Controllo da remoto degli impianti", biomassa: "Stufa o caldaia a biomassa", altro: "Altre spese ammesse (asseverazione, APE)" };
  const esito = (ok, testo) => ({ esito: ok === null ? "da verificare" : ok ? "rispettato" : "non rispettato", testo });
  const it = (v, d = 2) => v.toFixed(d).replace(".", ",");
  const migliaia = (v) => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  function copMinimo(tipo, kw, inverter) {
    const t = tipoPdc(tipo); if (!t) return null;
    return (Array.isArray(t.cop) ? t.cop[kw > REGOLE.ecobonus.sogliaCop ? 1 : 0] : t.cop) * (inverter ? REGOLE.ecobonus.inverter : 1);
  }
  // prestazione stagionale: SCOP o ηs (%) dal catalogo; se manca uno si ricava dall'altro. Senza nessuno dei due: da verificare, mai «rispettato»
  function stagionale(x) {
    const t = tipoPdc(x.tipo), s = x.scop > 1 ? x.scop : null, e = x.eta > 20 ? x.eta : null, c = [];
    if (!t || (s === null && e === null)) return { scop: null, eta: null, controlli: [esito(null, "serve lo SCOP di catalogo, oppure l'efficienza stagionale ηs")] };
    if (t.scop === null) c.push(esito(null, "per questo tipo di macchina il minimo di SCOP non è in EuGEnio: controllalo sul D.Lgs. 5/2026, Allegato IV"));
    else {
      if (s !== null) c.push(esito(s >= t.scop - 1e-9, `SCOP ${it(s)} contro ${it(t.scop, 3).replace(/0$/, "")}`));
      if (e !== null) c.push(esito(e >= t.eta - 1e-9, `efficienza stagionale ηs ${it(e, 0)} % contro ${t.eta} %`));
    }
    return { scop: s ?? (e + t.corr) / 40, eta: e ?? 40 * s - t.corr, controlli: c };
  }
  // congruità: costo massimo dei soli beni (senza posa, professionisti e IVA). { unitario massimo, quantità, unità di misura }
  function costoMassimo(k, x, zona) {
    const C = REGOLE.ecobonus.costi, f = ZONE.indexOf(zona) >= 3 ? 1 : 0, m2 = { q: x.m2, u: "m²" };
    if (k === "tetto" || k === "pavimento") return { max: C[k][x.posa] ?? C[k].esterno, ...m2 };
    if (k === "parete") return zona ? { max: (C.parete[x.posa] || C.parete.esterno)[f], ...m2 } : null;
    if (k === "finestre") return zona ? { max: (x.oscurante ? C.oscuranti : C.finestre)[f], ...m2 } : null;
    if (k === "schermature" || k === "regolazione") return { max: C[k], ...m2 };
    if (k === "scaldacqua") return x.litri > 0 ? { max: C.scaldacqua[x.litri > C.litri ? 1 : 0], q: 1, u: "pezzo" } : null;
    if (k === "pdc") { const t = tipoPdc(x.tipo); return t ? { max: x.ibrida ? C.ibrida : t.costo, q: x.kw, u: "kW" } : null; }
    return null;
  }
  // beni scritti: si toglie la parte oltre il massimo, con la sua IVA se l'aliquota è scritta. Solo il totale: nessun taglio, un avviso
  function congruita(k, x, zona, iva) {
    const m = costoMassimo(k, x, zona), b = x.beni > 0 ? Math.min(x.beni, x.spesa) : null;
    if (!m || !(m.q > 0)) return { ammessa: x.spesa, fuori: 0, controllo: esito(null, "costo massimo dei beni non calcolabile qui: il tecnico lo controlla sul DM 14/2/2022 o sui prezzari") };
    const limite = m.max * m.q, per = `${migliaia((b ?? x.spesa) / m.q)} € per ${m.u}`;
    if (b === null) return { ammessa: x.spesa, fuori: 0, massimo: m.max, unita: m.u, limite, controllo: esito(x.spesa <= limite + 0.01 ? true : null, x.spesa <= limite + 0.01 ? `costo congruo: anche con posa e IVA sono ${per}, il massimo dei soli beni è ${migliaia(m.max)}` : `in tutto sono ${per}; il massimo è ${migliaia(m.max)} per i soli beni. Scrivi quanto costano i beni senza posa e IVA`) };
    const oltre = Math.max(0, b - limite), fuori = Math.min(x.spesa, oltre * (1 + (iva > 0 ? iva : 0)));
    return { ammessa: x.spesa - fuori, fuori, massimo: m.max, unita: m.u, limite, controllo: fuori > 0 ? { esito: "spesa ridotta", testo: `beni a ${per}, il massimo è ${migliaia(m.max)}: ${migliaia(fuori)} € restano fuori dalla detrazione` } : esito(true, `costo congruo: beni a ${per}, il massimo è ${migliaia(m.max)}`) };
  }

  // v: { chi: "unita"|"parti", unita (n), abitazione (bool: proprietario o titolare di diritto reale, abitazione principale), quotaPrincipali (0–1,
  //      parti comuni), zona, disperdente (m² dell'edificio o dell'unità; null = da scrivere), suUnita (bool), dal2026 (bool: lavori iniziati
  //      dal 4/2/2026, di partenza sì), iva (0–1, sulla parte di beni non congrua), giaDetratte, imposta (€ all'anno, facoltativa),
  //      lavori: { parete: {spesa, beni, m2, U, U0, daEpoca, posa}, …, finestre: {… oscurante}, schermature: {spesa, m2, m2Ammessi, gtot, mobili},
  //      pdc: {spesa, tipo, kw, kwVecchio, cop, scop, eta, inverter, ibrida}, solare: {keymark, garanzia}, scaldacqua: {cop, classeA, litri}, regolazione: {classeB, m2} } }
  // I requisiti sì/no valgono true, false o null (non si sa).
  const siNo = (v, si, no, boh) => esito(v === true ? true : v === false ? false : null, v === true ? si : v === false ? no : boh);
  function ecobonus(v) {
    const R = REGOLE.ecobonus, L = v.lavori || {}, righe = [], opache = ["parete", "tetto", "pavimento"].filter((k) => L[k] && L[k].spesa > 0), nuovo = v.dal2026 !== false;
    const m2 = opache.reduce((s, k) => s + (L[k].m2 || 0), 0), quota = v.disperdente > 0 ? m2 / v.disperdente : null, dove = v.suUnita ? "dell'unità" : "dell'edificio";
    const mancano = quota === null || quota > R.quotaInvolucro ? 0 : Math.max(0, R.quotaInvolucro * v.disperdente - m2);
    for (const k of Object.keys(NOMI)) {
      const x = L[k];
      if (!x || !(x.spesa > 0) || k === "biomassa") continue;
      const c = [], lim = REGOLE.U[k] && v.zona ? REGOLE.U[k][v.zona] : null;
      if (REGOLE.U[k]) {
        if (lim && fin(x.U0)) c.push(esito(x.U0 > lim + 1e-9, `U prima dei lavori ${it(x.U0, 2)} W/m²K, deve superare ${it(lim)}${x.daEpoca ? " (stimata dall'epoca di costruzione: falla misurare o calcolare)" : ""}`));
        else c.push(esito(null, "serve la U prima dei lavori: deve superare il limite"));
        c.push(lim && fin(x.U) ? esito(x.U <= lim + 1e-9, `U dopo i lavori ${it(x.U, 3)} contro ${it(lim)} W/m²K (zona ${v.zona})`) : esito(null, "servono la zona climatica e la U dopo i lavori"));
      }
      if (opache.includes(k)) c.push(quota > 1.0001 ? esito(null, `le superfici isolate sono più grandi dell'involucro ${dove}: scrivi i metri quadri giusti`) : quota === null ? esito(null, `serve la superficie disperdente ${dove}`) : esito(quota > R.quotaInvolucro, `superfici opache isolate: ${it(100 * quota, 1)} % dell'involucro disperdente ${dove}, serve più del 25 %${mancano > 0 ? `: mancano ${migliaia(Math.ceil(mancano))} m²` : ""}`));
      if (k === "pdc") {
        const m = copMinimo(x.tipo, x.kw, x.inverter), t = tipoPdc(x.tipo);
        c.push(m && fin(x.cop) ? esito(x.cop >= m - 1e-9, `COP ${it(x.cop)} contro ${it(m)} (${x.tipo}${x.inverter ? ", con inverter" : ""})`) : esito(null, "servono tipo e COP dal catalogo"));
        if (nuovo) c.push(...stagionale(x).controlli);
        if (nuovo && t && ((t.a && x.kw > t.a) || (t.da && x.kw <= t.da))) c.push(esito(null, t.a ? "i minimi di SCOP di questo tipo valgono fino a 12 kW: sopra scegli VRF o il tipo oltre 12 kW" : "i minimi di SCOP di questo tipo valgono oltre 12 kW: fino a 12 kW scegli split o il tipo fino a 12 kW"));
        if (x.kwVecchio > 0 && x.kw > 0) c.push(esito(x.kw <= x.kwVecchio * R.potenza + 1e-9 ? true : null, `potenza ${it(x.kw, 1)} kW contro ${it(x.kwVecchio, 1)} del generatore di oggi${x.kw <= x.kwVecchio * R.potenza + 1e-9 ? "" : ": oltre il 10 % in più serve il calcolo dei carichi firmato da un tecnico"}`));
        else c.push(esito(null, "scrivi la potenza del generatore di oggi: oltre il 10 % in più serve una giustificazione tecnica"));
        if (x.ibrida) c.push(esito(null, "sistema ibrido: anche la caldaia ha i suoi requisiti, da controllare sulla scheda del prodotto"));
      }
      if (k === "schermature") {
        if (fin(x.m2Ammessi)) c.push(!(x.m2Ammessi > 0) ? esito(false, "nessuna finestra da est a ovest passando per sud") : esito(x.m2 <= x.m2Ammessi + 0.5 ? true : null, x.m2 <= x.m2Ammessi + 0.5 ? "finestre da est a ovest passando per sud" : `le finestre da est a ovest passando per sud sono ${migliaia(x.m2Ammessi)} m²: il resto non è ammesso`));
        c.push(fin(x.gtot) ? esito(x.gtot <= R.gtot + 1e-9, `vetro e schermatura insieme lasciano passare ${it(x.gtot)} del sole (gtot), al più ${it(R.gtot)}`) : esito(null, "serve il gtot di vetro e schermatura insieme, al più 0,35"));
        c.push(siNo(x.mobili, "schermatura mobile", "la schermatura deve essere mobile", "la schermatura deve essere mobile"));
      }
      if (k === "solare") c.push(siNo(x.keymark, "certificazione Solar Keymark", "manca la certificazione Solar Keymark", "serve la certificazione Solar Keymark"), siNo(x.garanzia, "garanzia di almeno 5 anni su collettori e bollitori", "la garanzia su collettori e bollitori deve essere di almeno 5 anni", "serve una garanzia di almeno 5 anni su collettori e bollitori"));
      if (k === "scaldacqua") { c.push(fin(x.cop) ? esito(x.cop > R.scaldacqua, `COP ${it(x.cop)}, deve superare ${it(R.scaldacqua)}`) : esito(null, "serve il COP, maggiore di 2,6")); if (nuovo) c.push(siNo(x.classeA, "classe energetica A o superiore", "serve la classe energetica A o superiore", "serve la classe energetica A o superiore")); }
      if (k === "regolazione") c.push(siNo(x.classeB, "automazione di classe B o superiore", "serve un'automazione di classe B o superiore", "serve un'automazione di classe B o superiore"));
      const g = k === "altro" ? null : congruita(k, x, v.zona, v.iva); if (g) c.push(g.controllo);
      const ok = !c.some((y) => y.esito === "non rispettato");
      righe.push({ id: k, nome: x.nome || NOMI[k], spesa: x.spesa, controlli: c, ammessa: ok, congrua: g, spesaAmmessa: ok ? (g ? g.ammessa : x.spesa) : 0 });
    }
    const n = Math.max(1, Math.round(v.unita || 1)), parti = v.chi === "parti", pieno = parti ? R.parti * n : R.unita, gia = Math.max(0, v.giaDetratte || 0), tetto = Math.max(0, pieno - gia);
    const ammesse = righe.reduce((s, r) => s + r.spesaAmmessa, 0), spesa = Math.min(ammesse, tetto), q = parti && fin(v.quotaPrincipali) ? Math.max(0, Math.min(1, v.quotaPrincipali)) : v.abitazione ? 1 : 0;
    const aliquota = q * R.abitazione + (1 - q) * R.altri, detrazione = spesa * aliquota, rata = detrazione / R.rate, utile = fin(v.imposta) ? Math.min(rata, Math.max(0, v.imposta)) : rata;
    return { righe, quota, mancano, pieno, gia, tetto, ammesse, spesa, oltre: Math.max(0, ammesse - tetto), escluse: righe.filter((r) => !r.ammessa).reduce((s, r) => s + r.spesa, 0), nonCongrue: righe.filter((r) => r.ammessa).reduce((s, r) => s + r.spesa - r.spesaAmmessa, 0),
      quotaPrincipali: q, aliquota, detrazione, rata, utile, persa: (rata - utile) * R.rate, flussi: new Array(R.rate).fill(utile), totale: righe.reduce((s, r) => s + r.spesa, 0) };
  }
  // Bonus casa con gli stessi lavori: niente limiti di U, COP e 25 %; tetto suo; solo abitazioni
  function bonusCasa(r, { unita = 1, parti = false, residenziale = true } = {}) {
    const tetto = REGOLE.casa.unita * (parti ? Math.max(1, unita) : 1), spesa = residenziale ? Math.min(r.totale, tetto) : 0, detrazione = spesa * r.aliquota;
    return { tetto, spesa, detrazione, rata: detrazione / REGOLE.ecobonus.rate, residenziale };
  }
  // condòmini: righe «nome; millesimi; sì/no (abitazione principale)». Separatori ; o tabulazione; intestazione facoltativa
  function leggiMillesimi(testo) {
    const righe = [], scartate = [];
    for (const t of String(testo || "").split(/\r?\n/)) {
      if (!t.trim()) continue;
      const p = t.split(/[;\t]/).map((x) => x.trim()), k = p.length > 1 ? 1 : 0, n = Number((p[k] || "").replace(/\s/g, "").replace(",", "."));
      if (!(n > 0)) { if (righe.length || scartate.length || !/millesim/i.test(t)) scartate.push(t.trim()); continue; }
      righe.push({ nome: k ? p[0] || `Unità ${righe.length + 1}` : `Unità ${righe.length + 1}`, millesimi: n, principale: /^(s[iì]|s|x|1|vero|true|p)$/i.test(p[k + 1] || "") });
    }
    return { righe, scartate, somma: righe.reduce((s, r) => s + r.millesimi, 0) };
  }
  // nell'indirizzo vanno solo i numeri: 83.5p_120 (p = abitazione principale)
  const scriviMillesimi = (l) => l.map((r) => `${+r.millesimi.toFixed(3)}${r.principale ? "p" : ""}`).join("_");
  const daIndirizzo = (t) => String(t || "").split("_").map((x) => x.match(/^(\d{1,5}(?:\.\d{1,3})?)(p?)$/)).filter(Boolean).map((m, i) => `Unità ${i + 1}; ${m[1].replace(".", ",")}; ${m[2] ? "sì" : "no"}`).join("\n");
  function riparto(r, l) {
    const R = REGOLE.ecobonus, tot = l.reduce((s, x) => s + x.millesimi, 0);
    return l.map((x) => { const k = x.millesimi / tot, a = x.principale ? R.abitazione : R.altri; return { ...x, quota: k, spesaTotale: r.totale * k, spesa: r.spesa * k, aliquota: a, detrazione: r.spesa * k * a, rata: r.spesa * k * a / R.rate }; });
  }
  // scadenza ENEA: 90 giorni dalla fine dei lavori. fine: "aaaa-mm-gg"
  function scadenzaEnea(fine) {
    const m = String(fine || "").match(/^(\d{4})-(\d{2})-(\d{2})$/); if (!m) return null;
    const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])); if (d.getUTCMonth() !== +m[2] - 1) return null;
    d.setUTCDate(d.getUTCDate() + REGOLE.ecobonus.giorniEnea); return d.toISOString().slice(0, 10);
  }
  function calendario(fine, adesso = new Date()) {
    const s = scadenzaEnea(fine); if (!s) return null;
    const g = s.replace(/-/g, ""), dopo = new Date(Date.parse(`${s}T00:00:00Z`) + 864e5).toISOString().slice(0, 10).replace(/-/g, "");
    return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//EuGEnio//Ecobonus//IT", "CALSCALE:GREGORIAN", "BEGIN:VEVENT", `UID:enea-${g}@eugenio.statocritico.it`, `DTSTAMP:${adesso.toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`,
      `DTSTART;VALUE=DATE:${g}`, `DTEND;VALUE=DATE:${dopo}`, "SUMMARY:Ultimo giorno per inviare la scheda a ENEA", "DESCRIPTION:90 giorni dalla fine dei lavori. Controlla la data con il tuo tecnico.",
      "BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:Scheda ENEA: mancano 15 giorni", "TRIGGER:-P15D", "END:VALARM", "END:VEVENT", "END:VCALENDAR", ""].join("\r\n");
  }
  // documenti dell'Ecobonus dai lavori accesi: [titolo, spiegazione]
  function documenti(v, r) {
    const ids = r.righe.map((x) => x.id), soloLeggeri = v.chi !== "parti" && ids.every((k) => ["pdc", "solare", "finestre", "altro"].includes(k)), d = [];
    d.push(["Scheda per ENEA", `Si invia dal sito ENEA entro ${REGOLE.ecobonus.giorniEnea} giorni dalla fine dei lavori. Conserva la ricevuta con il codice.`]);
    d.push(["Asseverazione del tecnico", "Dice che i requisiti sono rispettati e i costi congrui. In alcuni casi il DM 6/8/2020 ammette la dichiarazione del fornitore: per le spese del 2027 è da verificare, perché la legge nuova non scrive le eccezioni."]);
    d.push(["Attestato di prestazione energetica (APE)", soloLeggeri ? "Per questi lavori non risulta richiesto: chiedi conferma al tecnico." : "Dopo i lavori. Non serve per pompe di calore, solare termico e finestre di una sola unità."]);
    d.push(["Fatture", "Con i beni separati dalla posa: serve per i costi massimi."], ["Bonifico parlante", "Con la causale della detrazione, il codice fiscale di chi detrae e la partita IVA di chi riceve."]);
    d.push(["Schede dei prodotti", [ids.some((k) => ["parete", "tetto", "pavimento"].includes(k)) && "λ e spessore degli isolanti", ids.includes("finestre") && "U delle finestre nuove", ids.includes("schermature") && "gtot", ids.includes("pdc") && (v.dal2026 === false ? "COP" : "COP e SCOP"), ids.includes("solare") && "Solar Keymark", ids.includes("scaldacqua") && "COP e classe energetica", ids.includes("regolazione") && "classe di automazione"].filter(Boolean).join(", ") || "Quelle dei beni comprati."]);
    d.push(["Com'era prima", ids.includes("pdc") || ids.includes("scaldacqua") ? "Foto e targa del vecchio generatore, libretto dell'impianto, prova dello smaltimento." : "Foto e misure di ciò che si cambia, con la U di prima."]);
    if (v.chi === "parti") d.push(["Delibera e tabella dei millesimi", "La spesa di ognuno segue la delibera dell'assemblea."]);
    return d;
  }

  // v: { soggetto: "pa"|"terziario"|"residenziale"|"impresa", residenziale (bool, imprese: edificio residenziale), pieno (bool: 100 % delle spese,
  //      art. 11 c. 2), zona, ue (bool), unaCaldaia (bool: una sola caldaia per riscaldamento e acqua calda), slitta (bool: primo incasso
  //      l'anno dopo), sogliaUnica (€), lavori: come sopra con posa per le opache (esterno/interno/ventilato), pdc: {spesa, tipo, kw (nominali),
  //      scop, eta, ci, ibrida}, solare: {spesa, m2, qu (kWh/m² anno dalla certificazione), uso}, scaldacqua: {spesa, incentivo (€ dal decreto)},
  //      biomassa: {spesa, tipo: "stufa"|"caldaia", kw, ore, ci, ce, stelle5, sostituisce, accumulo} } }
  function contoTermico(v) {
    const R = REGOLE.conto, L = v.lavori || {}, righe = [], impresa = v.soggetto === "impresa", dueTitoli = !!(L.pdc && L.pdc.spesa > 0), opache = ["parete", "tetto", "pavimento"].filter((k) => L[k] && L[k].spesa > 0);
    const massimo = v.pieno && v.soggetto === "pa" ? 1 : R.massimo, fredda = v.zona === "E" || v.zona === "F", INVOLUCRO = ["parete", "tetto", "pavimento", "finestre", "schermature"];
    let involucro = 0;
    const agg = (k, formula, anni, controlli, extra = {}) => {
      const spesa = L[k].spesa, quota = impresa ? R.imprese[INVOLUCRO.includes(k) ? "involucro" : "rinnovabili"] : massimo, limite = quota * spesa;
      if (impresa) controlli.push(esito(null, `imprese: al più ${it(100 * quota, 0)} % della spesa, da confermare con il GSE (dipende anche dalla dimensione)`));
      const ok = !controlli.some((y) => y.esito === "non rispettato"), val = ok ? Math.max(0, Math.min(formula, limite)) : 0;
      // quale limite comanda e oltre quale spesa l'incentivo non cresce più
      righe.push({ id: k, nome: L[k].nome || NOMI[k], spesa, incentivo: val, formula, limite, comanda: formula <= limite ? "formula" : "spesa", spesaUtile: quota > 0 ? formula / quota : null, anni, controlli, ammessa: ok, ...extra }); return val;
    };
    const efficienza = v.soggetto === "residenziale" || (impresa && v.residenziale) ? [esito(false, "i lavori sull'edificio sono ammessi solo per le amministrazioni pubbliche e, per i privati, negli edifici del terziario")] : [];
    for (const k of [...opache, ...(L.finestre && L.finestre.spesa > 0 ? ["finestre"] : [])]) {
      const x = L[k], lim = v.zona ? REGOLE.U[k][v.zona] : null, c = [...efficienza], cu = k === "finestre" ? (v.zona ? R.costi.finestre[v.zona] : null) : (R.costi[k][x.posa] ?? R.costi[k].esterno);
      c.push(lim && fin(x.U) ? esito(x.U <= lim + 1e-9, `U dopo i lavori ${it(x.U, 3)} contro ${it(lim)} W/m²K (zona ${v.zona})`) : esito(null, "servono la zona climatica e la U dopo i lavori"));
      if (lim && fin(x.U0) && x.U0 <= lim) c.push(esito(null, `la U prima dei lavori (${it(x.U0)}) è già sotto il limite: chiedi al GSE se il lavoro è ammesso`));
      if (!(cu > 0) || !(x.m2 > 0)) { c.push(esito(null, "servono i metri quadri e la zona climatica")); agg(k, 0, 5, c); continue; }
      const insieme = dueTitoli && opache.length > 0, q = Math.min(1, insieme ? R.quotaInsieme : fredda && k !== "finestre" ? R.quotaFredda : R.quota), ammissibile = Math.min(x.spesa, cu * x.m2);
      let inc = ammissibile * (massimo === 1 ? 1 : q * (1 + (v.ue ? R.ue : 0)));
      if (k === "finestre") inc = Math.min(inc, R.tettoFinestre); else { inc = Math.min(inc, R.tettoInvolucro - involucro); }
      const preso = agg(k, inc, 5, c, { ammissibile, quota: massimo === 1 ? 1 : q });
      if (k !== "finestre") involucro += preso;
    }
    if (L.schermature && L.schermature.spesa > 0) { const x = L.schermature, amm = x.m2 > 0 ? Math.min(x.spesa, R.costi.schermature * x.m2) : 0; agg("schermature", Math.min(R.tettoSchermature, amm * (massimo === 1 ? 1 : R.quota * (1 + (v.ue ? R.ue : 0)))), 5, [...efficienza, x.m2 > 0 ? esito(null, "vanno abbinate alle finestre: condizioni da controllare sul decreto") : esito(null, "servono i metri quadri")], { ammissibile: amm }); }
    if (dueTitoli) {
      const x = L.pdc, t = tipoPdc(x.tipo), S = stagionale(x), c = [...S.controlli];
      if (x.ibrida) c.push(impresa ? esito(false, "per le imprese i sistemi ibridi con caldaia a gas sono esclusi") : esito(null, "sistema ibrido: il decreto ha un coefficiente suo, qui non c'è; la stima è quella della sola pompa di calore"));
      if (!t || !v.zona || !(x.kw > 0) || S.scop === null || !t.eta) { c.push(esito(null, "servono tipo, potenza nominale, SCOP e zona climatica")); agg("pdc", 0, 2, c); }
      else {
        const grande = x.kw > 35, tab = t.ci ? t.ci[grande ? 1 : 0] : null, ci = tab ?? (x.ci > 0 ? x.ci : null), anni = grande ? 5 : 2;
        if (t.a && x.kw > t.a) c.push(esito(false, "questo tipo è ammesso fino a 12 kW"));
        if (t.da && x.kw <= t.da) c.push(esito(false, "questo tipo è ammesso oltre 12 kW: per macchine più piccole scegli quello fino a 12 kW"));
        if (ci === null && !(t.a && x.kw > t.a)) c.push(esito(null, "scrivi il coefficiente Ci di questa macchina, dalla tabella 9 dell'Allegato 2 del decreto"));
        const kp = S.eta / t.eta, qu = x.kw * R.Quf[v.zona], ei = qu * (1 - 1 / S.scop) * kp, annuo = (ci || 0) * ei;
        agg("pdc", annuo * anni, anni, c, { annuo, kp, energia: ei, ci });
      }
    }
    if (L.solare && L.solare.spesa > 0) {
      const x = L.solare;
      if (!(x.m2 > 0) || !(x.qu > 0)) agg("solare", 0, 2, [esito(null, "servono i metri quadri lordi e l'energia per m² della certificazione Solar Keymark (Würzburg)")]);
      else { const k = R.solare.soglie.findIndex((q, i) => (i === 0 ? x.m2 < q : x.m2 <= q)), ci = (R.solare[x.uso] || R.solare.acs)[k < 0 ? 4 : k], anni = x.m2 <= 50 ? 2 : 5, annuo = ci * x.qu * x.m2; agg("solare", annuo * anni, anni, [siNo(x.keymark, "certificazione Solar Keymark", "manca la certificazione Solar Keymark", "certificazione Solar Keymark da avere")], { annuo }); }
    }
    if (L.scaldacqua && L.scaldacqua.spesa > 0) {
      const x = L.scaldacqua, c = [dueTitoli && v.unaCaldaia ? esito(false, "una sola caldaia faceva riscaldamento e acqua calda: la sostituisce già la pompa di calore, lo scaldacqua non si somma") : esito(null, "deve sostituire uno scaldacqua esistente: requisiti da controllare sul decreto")];
      if (!(x.incentivo > 0)) c.push(esito(null, "scrivi l'incentivo della tabella del decreto o del catalogo del GSE: EuGEnio non lo ha"));
      agg("scaldacqua", x.incentivo > 0 ? x.incentivo : 0, 2, c);
    }
    if (L.biomassa && L.biomassa.spesa > 0) {
      const x = L.biomassa, B = R.biomassa, c = [siNo(x.sostituisce, "sostituisce un generatore esistente", "è ammessa solo al posto di un generatore esistente", "deve sostituire un generatore esistente"), siNo(x.stelle5, "certificazione 5 stelle", "serve la certificazione 5 stelle", "serve la certificazione 5 stelle")];
      if (x.tipo === "caldaia") {
        c.push(x.accumulo > 0 && x.kw > 0 ? esito(x.accumulo >= B.litriKw * x.kw - 1e-9, `accumulo ${migliaia(x.accumulo)} litri, servono almeno ${migliaia(B.litriKw * x.kw)} (${B.litriKw} per kW)`) : esito(null, `servono almeno ${B.litriKw} litri di accumulo per kW`), esito(null, "incentivo delle caldaie non calcolato: usa la formula del decreto"));
        agg("biomassa", 0, 2, c);
      } else {
        const ore = x.ore > 0 ? x.ore : v.zona ? R.Quf[v.zona] : null, ci = x.ci > 0 ? x.ci : B.ci, ce = Math.min(B.ceMassimo, x.ce > 0 ? x.ce : 1);
        if (!(x.kw > 1) || !ore) { c.push(esito(null, "servono la potenza e la zona climatica")); agg("biomassa", 0, 2, c); }
        else { if (!(x.ce > 0)) c.push(esito(null, "premio per le basse emissioni Ce non scritto: conto 1, il minimo")); if (x.kw > 35) c.push(esito(null, "oltre 35 kW formula e anni vanno controllati sul decreto")); const annuo = B.fattore * Math.log(x.kw) * ore * ci * ce; agg("biomassa", annuo * 2, 2, c, { annuo }); }
      }
    }
    const totale = righe.reduce((s, r) => s + r.incentivo, 0), flussi = new Array(5).fill(0), soglia = fin(v.sogliaUnica) ? v.sogliaUnica : R.sogliaUnica;
    const unica = v.soggetto === "pa" || totale <= soglia;
    if (unica) flussi[0] = totale; else righe.forEach((r) => { for (let a = 0; a < r.anni; a++) flussi[a] += r.incentivo / r.anni; });
    if (v.slitta) flussi.unshift(0);
    return { righe, totale, spesa: righe.reduce((s, r) => s + r.spesa, 0), flussi, unica, soglia, massimo, correttivo: false };
  }
  // ammissibilità: domande da farsi prima dei conti. cattiva = risposta che pesa, peso = "no" (probabilmente no) | "gse" (chiedere al GSE)
  const DOMANDE = [
    { id: "generatore", testo: "C'è già un generatore di calore, installato prima del decreto?", cattiva: "no", peso: "no", perche: "l'incentivo è per chi sostituisce un generatore esistente" },
    { id: "smaltito", testo: "Il vecchio generatore viene tolto e smaltito?", cattiva: "no", peso: "gse", perche: "di solito va smontato e smaltito, con le prove" },
    { id: "locali", testo: "La macchina nuova serve gli stessi locali della vecchia?", cattiva: "no", peso: "gse", perche: "locali diversi o in più possono non contare come sostituzione" },
    { id: "distacco", testo: "L'unità si stacca dal riscaldamento centralizzato?", cattiva: "si", peso: "no", perche: "il distacco dall'impianto comune non è una sostituzione" },
    { id: "riserva", testo: "Installi anche una caldaia nuova di riserva?", cattiva: "si", peso: "no", perche: "una caldaia nuova accanto alla pompa di calore non è ammessa; una già presente va chiarita con il GSE" },
    { id: "altrui", testo: "Il generatore di oggi è di altri, per esempio di chi fornisce il calore?", cattiva: "si", peso: "gse", perche: "se la caldaia è di altri, o c'è il teleriscaldamento, serve una risposta del GSE" },
    { id: "soloacqua", testo: "Il generatore di oggi fa solo acqua calda?", cattiva: "si", peso: "gse", perche: "se non riscalda i locali la pompa di calore per il riscaldamento può non essere ammessa" },
    { id: "recente", testo: "Hai già avuto il Conto Termico per lo stesso tipo di lavoro da meno di un anno?", cattiva: "si", peso: "no", perche: "fra due domande uguali deve passare almeno un anno" }];
  function ammissibilita(risposte = {}) {
    const voci = DOMANDE.map((d) => { const x = risposte[d.id]; return { ...d, risposta: x || "", esito: !x ? "manca" : x === d.cattiva ? d.peso : "ok" }; }), c = (e) => voci.filter((x) => x.esito === e).length;
    return { voci, esito: c("no") ? "probabilmente no" : c("gse") ? "chiedere al GSE" : c("manca") ? "da completare" : "ammissibile" };
  }
  // combinazioni fra i lavori accesi: [lavori, ammessa (true/false/null), spiegazione]
  function combinazioni(v) {
    const L = v.lavori || {}, on = (k) => !!(L[k] && L[k].spesa > 0), l = [];
    if (on("pdc") && on("scaldacqua")) l.push(["Pompa di calore e scaldacqua", v.unaCaldaia ? false : null, v.unaCaldaia ? "Con una sola caldaia per riscaldamento e acqua calda si sostituisce un solo generatore." : "Servono due generatori distinti da sostituire, uno per il riscaldamento e uno per l'acqua calda."]);
    if (on("pdc") && on("solare")) l.push(["Pompa di calore e solare termico", true, "Ogni impianto va dimensionato senza contare due volte lo stesso calore."]);
    if (on("scaldacqua") && on("solare")) l.push(["Scaldacqua e solare termico", true, "Sono due lavori distinti."]);
    if (on("biomassa") && on("pdc")) l.push(["Biomassa e pompa di calore", null, "Due generatori nuovi al posto di uno: chiedi prima al GSE."]);
    if (v.fotovoltaico) { const casa = v.soggetto === "residenziale" || (v.soggetto === "impresa" && v.residenziale); l.push(["Fotovoltaico con pompa di calore", !casa && on("pdc") && !L.pdc.ibrida, casa ? "Ammesso solo per amministrazioni pubbliche ed edifici del terziario." : !on("pdc") ? "Ammesso solo insieme a una pompa di calore che sostituisce l'impianto." : L.pdc.ibrida ? "Non ammesso con i sistemi ibridi: la pompa di calore deve sostituire l'impianto." : "La produzione non deve superare di oltre il 5 % i consumi, compresa la nuova pompa. L'incentivo del fotovoltaico non è in questo conto."]); }
    return l;
  }
  // imprese: il calore in meno è solo un indizio, il GSE usa l'energia primaria degli APE. calore: quota di calore risparmiata (0–1)
  function imprese(v, calore) {
    const ids = ["parete", "tetto", "pavimento", "finestre", "schermature"].filter((k) => v.lavori[k] && v.lavori[k].spesa > 0), serve = REGOLE.conto.risparmioImprese[ids.length > 1 ? 1 : 0];
    return ids.length ? { serve, calore, basta: calore >= serve } : null;
  }

  const X = { REGOLE, PDC, ALIAS, ZONE, NOMI, DOMANDE, tipoPdc, copMinimo, stagionale, costoMassimo, congruita, ecobonus, bonusCasa, leggiMillesimi, scriviMillesimi, daIndirizzo, riparto, scadenzaEnea, calendario, documenti, contoTermico, ammissibilita, combinazioni, imprese };
  radice.EUGENIO_INCENTIVI = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
