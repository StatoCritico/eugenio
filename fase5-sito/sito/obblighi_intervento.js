"use strict";
// Che intervento è, e che cosa comporta (02/01/2027): quota dell'involucro toccata dai lavori, livello, U massime di legge, H'T stimato,
// ampliamenti, cambio d'uso, margine dalle soglie, diagnosi, area solare estiva, lavori a tappe. Funzioni pure, senza DOM: le usano
// edificio_obblighi.js e le prove con node. Sono stime per orientarsi: l'inquadramento lo decide il progettista con il Comune.
//   superfici(g, vetro)            elementi dell'involucro riscaldato: { tetto, pavimento, pareti{}, finestre{}, totale }
//   quota(sup, lavori)             { m2, quota, voci }              livello(quota, impianto) → chiave di LIVELLI o null
//   limiteU · spessore             U massima di legge e centimetri   stimaHt · combinazioni · margine
//   ampliamento · parteNuova       soglie 15 % e 500 m³              cambioUso · diagnosi · areaSolare · tappe · unita
// Regole e valori: DM 26/6/2015 come modificato dal DM 28/10/2025 (GU n. 283 del 5/12/2025), Allegato 1, letto il 02/01/2027 su copie.
(function (radice) {
  const nodo = typeof module !== "undefined" && module.exports;
  const E = radice.EUGENIO_EDIFICI || (nodo ? require("./edifici_calcoli.js") : null), N = radice.EUGENIO_ENERGIA || (nodo ? require("./edificio_energia.js") : null);
  const SETTORI = E.SETTORI, fin = (v) => typeof v === "number" && Number.isFinite(v), somma = (o) => Object.values(o).reduce((a, b) => a + b, 0), fra = (v, a, b) => Math.max(a, Math.min(b, v));
  const FONTI = {
    dm: { nome: "DM 28/10/2025, Allegato 1", indirizzo: "https://ance.it/wp-content/uploads/allegati/DM_28_ottobre_2025_Requisiti_minimi.pdf" },
    guida: { nome: "ANCE, approfondimento sul DM 28/10/2025", indirizzo: "https://ance.it/wp-content/uploads/allegati/Approfondimento_DM_Requisiti_Minimi_2025.pdf" },
    mase: { nome: "MASE, indicazioni agli operatori del 12/6/2026 (copia)", indirizzo: "https://www.anit.it/wp-content/uploads/2025/12/Indicazioni_operatori_RM_20260612_signed_prot.pdf" },
    diagnosi: { nome: "condominioweb.com, diagnosi energetica in condominio (14/12/2026)", indirizzo: "https://www.condominioweb.com/diagnosi-energetica-condominio-cos-cosa-diversa-dall-ape-conviene-farla-votare-lavori.25997" },
    conto: { nome: "lavoripubblici.it, diagnosi e Conto Termico 3.0", indirizzo: "https://www.lavoripubblici.it/news/amp/diagnosi-energetica-conto-termico-3-0-37228" },
    cam: { nome: "ediltecnico.it, CAM Edilizia 2025", indirizzo: "https://ediltecnico.it/nuovi-cam-edilizia-2025/" } };
  const DAL = "2026-06-03";                                      // decorrenza del DM 28/10/2025
  const SOGLIE = { secondo: 25, primo: 50, volume: 15, metriCubi: 500 };      // % dell'involucro; % e m³ del volume riscaldato
  const LIVELLI = { primo: "ristrutturazione importante di primo livello", secondo: "ristrutturazione importante di secondo livello", impianto: "ristrutturazione dell'impianto termico",
    riqualificazione: "riqualificazione energetica", generatore: "sola sostituzione del generatore" };

  // ================================================================== 1. quota dell'involucro e livello
  // g: involucro riscaldato (EUGENIO_EDIFICI.involucroRiscaldato); vetro: quota di finestre di ogni parete { settore: 0–0,9 }
  function superfici(g, vetro = {}) {
    const pareti = {}, finestre = {};
    for (const s of SETTORI) { const a = g.pareti_per_orientamento[s] || 0, q = fra(vetro[s] || 0, 0, 0.9); finestre[s] = a * q; pareti[s] = a * (1 - q); }
    return { tetto: g.superficie_tetti, pavimento: g.superficie_pavimento_terra, pareti, finestre, totale: g.superficie_tetti + g.superficie_pavimento_terra + somma(pareti) + somma(finestre) };
  }
  // voci: t tetto, p pavimento, f finestre, wN … wNO pareti opache per orientamento. lavori: { voce: 0–1 }
  const VOCI = ["t", "p", "f", ...SETTORI.map((s) => `w${s}`)];
  const area = (sup, v) => (v === "t" ? sup.tetto : v === "p" ? sup.pavimento : v === "f" ? somma(sup.finestre) : sup.pareti[v.slice(1)] || 0);
  const parte = (lavori, v) => (fin(lavori && lavori[v]) ? fra(lavori[v], 0, 1) : 0);
  function quota(sup, lavori = {}) {
    const voci = Object.fromEntries(VOCI.map((v) => [v, area(sup, v) * parte(lavori, v)])), m2 = somma(voci);
    return { m2, quota: sup.totale > 0 ? 100 * m2 / sup.totale : 0, voci };
  }
  // impianto: "no" | "generatore" | "tutto" (di tutto l'edificio) | "unita" (di una sola unità)
  function livello(q, impianto = "no") {
    if (q > SOGLIE.primo + 1e-9 && impianto === "tutto") return "primo";
    if (q > SOGLIE.secondo + 1e-9) return "secondo";
    if (impianto === "tutto" || impianto === "unita") return "impianto";
    return q > 1e-9 ? "riqualificazione" : impianto === "generatore" ? "generatore" : null;
  }
  // pavimentoDubbio: il pavimento si rifà per l'impianto (il decreto non dice se conta): due quote, e si propone il livello più severo
  function classifica(sup, lavori, impianto = "no", { pavimentoDubbio = false } = {}) {
    const con = quota(sup, lavori), senza = pavimentoDubbio ? quota(sup, { ...lavori, p: 0 }) : con, a = livello(con.quota, impianto), b = pavimentoDubbio ? livello(senza.quota, impianto) : a;
    const manca = Object.fromEntries(["secondo", "primo"].map((k) => [k, sup.totale * SOGLIE[k] / 100 - con.m2]));      // m² che mancano alla soglia (negativi: superata)
    return { con, senza, livello: a, livelloSenza: b, cambia: a !== b, manca };
  }
  // lavori nell'indirizzo: «t100_p50_wS33.3»
  const scriviLavori = (l) => VOCI.filter((v) => parte(l, v) > 0).map((v) => `${v}${+(100 * l[v]).toFixed(1)}`).join("_");
  function leggiLavori(t) {
    const o = {};
    for (const x of String(t || "").slice(0, 300).split("_")) { const m = x.match(/^(t|p|f|w(?:NE|NO|SE|SO|N|E|S|O))(\d{1,3}(?:\.\d+)?)$/); if (m && +m[2] > 0) o[m[1]] = Math.min(1, Math.round(10 * m[2]) / 1000); }
    return o;
  }

  // ================================================================== 2. U massime di legge e centimetri di isolante
  // Appendice B, edifici esistenti; zone A e B uguali (W/m²K)
  const zone = ([ab, c, d, e, f]) => ({ A: ab, B: ab, C: c, D: d, E: e, F: f });
  const U_LEGGE = { parete: zone([0.40, 0.36, 0.32, 0.28, 0.26]), tetto: zone([0.32, 0.32, 0.26, 0.24, 0.22]), pavimento: zone([0.42, 0.38, 0.32, 0.29, 0.28]), finestra: zone([3.00, 2.00, 1.80, 1.40, 1.10]) };
  const DENTRO = ["interno", "intercapedine"];
  // isolamento da dentro o nell'intercapedine: limite più alto del 30 %, solo nelle riqualificazioni
  function limiteU(elemento, zona, { posa = "esterno", livello: l = "riqualificazione" } = {}) {
    const t = U_LEGGE[elemento], v = t && t[String(zona || "").toUpperCase()];
    if (!v) return null;
    const piu = elemento !== "finestra" && DENTRO.includes(posa) && !["primo", "secondo"].includes(l);
    return { valore: piu ? Math.round(v * 1300) / 1000 : v, base: v, aumentato: piu };
  }
  // centimetri interi per scendere a U ≤ limite. ponti: maggiorazione (0–1) da contare nel limite (secondo livello: la U media comprende i ponti termici)
  function spessore(U0, limite, { lambda = 0.035, posa = "esterno", ponti = 0 } = {}) {
    if (![U0, limite, lambda].every((x) => fin(x) && x > 0)) return null;
    const serve = limite / (1 + Math.max(0, ponti));
    if (U0 <= serve + 1e-9) return 0;
    const R0 = posa === "intercapedine" ? Math.max(N.RSI + N.RSE, 1 / U0 - N.R_ARIA) : 1 / U0;
    return Math.ceil(100 * lambda * (1 / serve - R0) - 1e-6);
  }

  // ================================================================== 3. H'T stimato
  // ed e inv come nel bilancio (edificio_energia.js); S: superficie disperdente lorda → { ht, W/K per elemento }
  function stimaHt(ed, inv, S) {
    const opaca = SETTORI.reduce((a, s) => a + ed.superfici[s].opaca, 0), vetro = SETTORI.reduce((a, s) => a + ed.superfici[s].vetrata, 0);
    const H = { pareti: opaca * inv.U.parete, tetto: N.versoSopra(ed, inv.U.tetto).H, pavimento: N.versoSotto(ed, inv.U.pavimento).H, finestre: vetro * inv.U.finestra, ponti: N.pontiWK(ed, inv) };
    return { H, totale: somma(H), ht: S > 0 ? somma(H) / S : null };
  }
  // x: lavori come in applica() → stima dopo i lavori
  const dopoHt = (ed, inv, x, S) => stimaHt(ed, N.applica(inv, {}, x, ed).inv, S);
  const ELEMENTI = { parete: "pareti", tetto: "tetto", pavimento: "pavimento", finestre: "finestre" };
  // tutte le combinazioni dei quattro elementi, ciascuno isolato per intero; prima le più corte, poi quelle con meno m²
  function combinazioni(ed, inv, x, massimo, sup) {
    const k = Object.keys(ELEMENTI).filter((e) => x[e]), m2 = { parete: somma(sup.pareti), tetto: sup.tetto, pavimento: sup.pavimento, finestre: somma(sup.finestre) }, out = [];
    for (let b = 1; b < 1 << k.length; b++) {
      const chi = k.filter((_, i) => b >> i & 1), r = dopoHt(ed, inv, Object.fromEntries(chi.map((e) => [e, { ...x[e], quota: 1 }])), sup.totale), a = chi.reduce((t, e) => t + m2[e], 0);
      out.push({ chi, nomi: chi.map((e) => ELEMENTI[e]), ht: r.ht, m2: a, quota: 100 * a / sup.totale, basta: fin(massimo) ? r.ht <= massimo + 1e-9 : null });
    }
    out.sort((p, q) => p.chi.length - q.chi.length || p.m2 - q.m2);
    return { tutte: out, prima: out.find((c) => c.basta) || null };
  }

  // ================================================================== 4. ampliamenti e recuperi di volume
  // nuovo e base in m³ riscaldati lordi; base: edificio intero con impianto centralizzato, singola unità con impianto autonomo
  function ampliamento({ nuovo, base = null, separata = false }) {
    if (!(nuovo > 0)) return null;
    const percento = base > 0 ? 100 * nuovo / base : null, oltre15 = percento === null ? null : percento > SOGLIE.volume + 1e-9, oltre500 = nuovo > SOGLIE.metriCubi + 1e-9;
    return { percento, oltre15, oltre500, separata, come: separata || oltre500 || oltre15 ? "nuovo" : oltre15 === null ? null : "esistente" };
  }
  // parte nuova fatta da corpi interi del 3D: volume e superfici disperdenti sue (le pareti e il solaio verso la parte esistente, riscaldata, non disperdono)
  function parteNuova(corpi, ids, vicini = []) {
    const nuovi = corpi.filter((c) => ids.includes(c.id)), vecchi = corpi.filter((c) => !ids.includes(c.id));
    if (!nuovi.length) return null;
    const g = E.indicatori(corpi, vicini, { dettaglio: true }), prima = vecchi.length ? E.indicatori(vecchi, vicini) : null, mie = g.voci.filter((v) => ids.includes(v.corpo));
    const di = (f) => mie.filter(f).reduce((a, v) => a + v.area, 0), sotto = vecchi.reduce((a, o) => a + E.areaCorpo(o) * (1 - E.sovrapposti(o, [o, ...nuovi]).libera), 0);
    // un corpo che sale sopra uno esistente ha le pareti da terra: la parte bassa, a filo con la parete che c'era, non è nuova
    const basse = nuovi.reduce((a, n) => a + vecchi.filter((o) => E.sovrapposti(o, [o, n]).sopra.length).reduce((b, o) => b + E.latiCorpo(n).reduce((t, [p, q]) => t + E.inComune(p, q, o) * Math.min(n.gronda, o.gronda), 0), 0), 0);
    const pareti = Math.max(0, di((v) => v.confine === "aria" && v.tipo !== "tetto") - basse), tetti = di((v) => v.tipo === "tetto"), pavimento = Math.max(0, di((v) => v.tipo === "pavimento") - sotto);
    const volume = Math.max(0, g.volume_lordo - (prima ? prima.volume_lordo : 0)), disperdente = pareti + tetti + pavimento;
    return { volume, disperdente, sv: volume > 0 ? disperdente / volume : null, pareti, tetti, pavimento, pianta: nuovi.reduce((a, c) => a + E.areaCorpo(c), 0), esistente: prima ? prima.volume_lordo : 0, tutto: !vecchi.length };
  }

  // ================================================================== 5. margine dalle soglie
  // gli stessi conti con le altezze più basse e più alte di m metri (1 m per i corpi corretti dall'utente); conto(corpi) → { S, V, sv, quota, livello, massimo }
  function margine(corpi, conto, m = 3) {
    const sposta = (segno) => corpi.map((c) => { const d = Math.max(2.5, c.gronda + segno * (c.modificato ? Math.min(1, m) : m)) - c.gronda; return { ...c, gronda: c.gronda + d, colmo: c.colmo > c.gronda ? c.colmo + d : c.colmo }; });
    const casi = [conto(sposta(-1)), conto(corpi), conto(sposta(1))], diverso = (k) => casi.some((x) => x[k] !== casi[1][k]);
    return { casi, livelloIncerto: diverso("livello"), massimoIncerto: casi.some((x) => fin(x.massimo) && fin(casi[1].massimo) && Math.abs(x.massimo - casi[1].massimo) > 0.004) };
  }

  // ================================================================== 6. cambio d'uso e locali mai riscaldati
  // prima, dopo: "escluso" | "incluso" (dal campo di applicazione del decreto); caldo: "si" | "no" | "non-so" (era riscaldato, e si può dimostrare);
  // unita: "unisce" (a un'unità esistente) | "sola" (unità a sé) | "intero" (tutto l'edificio); lavori: bool; livello: dalla quota
  function cambioUso({ prima = "incluso", dopo = "incluso", caldo = "si", unita = "sola", lavori = false, livello: l = null }) {
    const nuovo = "come un edificio nuovo", esistente = `come un edificio esistente${l ? `: con questi lavori, ${LIVELLI[l]}` : ": gli obblighi dipendono dai lavori"}`;
    const r = (esito, testo, letture = [], fonte = "mase") => ({ esito, testo, letture, fonte: FONTI[fonte], certo: esito !== "chiedere" });
    if (dopo === "escluso") return r("chiedere", "Il nuovo uso resta fuori dal decreto: di regola i requisiti minimi non si applicano, ma fatti confermare dal Comune che l'uso sia davvero escluso.", [], "dm");
    if (prima === "escluso") return r("nuovo", `Da un uso escluso a uno compreso: ${nuovo}.`);
    if (caldo === "no" && unita === "unisce") return r("ampliamento", "Il locale mai riscaldato si unisce a un'unità esistente: conta come ampliamento. Usa le soglie del 15 % e dei 500 m³ nella sezione «Ampliamento».", [], "dm");
    if (caldo === "no" && unita === "sola") return r("chiedere", "Il locale mai riscaldato resta un'unità a sé.", [`Se diventa una nuova unità accatastata a parte: ${nuovo}.`, `Se l'unità c'era già al catasto: ${esistente}.`]);
    if (caldo === "no") return r("chiedere", "L'intero edificio non è mai stato riscaldato: il caso è discusso.", [`Senza impianto era fuori dal decreto, e ora vi entra: ${nuovo}.`, `L'edificio esiste già: ${esistente}.`]);
    if (caldo === "non-so") return r("chiedere", "Non si può dimostrare che fosse riscaldato.", [`Se il Comune lo considera mai riscaldato: ampliamento, oppure ${nuovo}.`, `Se accetta che lo fosse: ${esistente}.`]);
    return lavori ? r("esistente", `Era già riscaldato e compreso nel decreto: ${esistente}.`, [], "dm") : r("nessuno", "Era già riscaldato e compreso nel decreto, e non fai lavori su involucro o impianto: di regola il solo cambio d'uso non porta requisiti nuovi.");
  }

  // ================================================================== 7. diagnosi energetica: solo i casi riscontrati
  // lavoro: "impianto" (rifaccio l'impianto o cambio il generatore) | "distacco" (un alloggio si stacca) | "conto" (chiedo il Conto Termico) | "no"; potenza in kW del generatore centralizzato esistente
  function diagnosi({ lavoro = "no", potenza = null, intero = false, appalto = false, livello: l = null, superficie = null, data = null }) {
    const out = [], v = (caso, esito, testo, fonte, chi = null) => out.push({ caso, esito, testo, chi, fonte: FONTI[fonte] });
    if (lavoro === "impianto" || lavoro === "distacco") {
      const caso = lavoro === "distacco" ? "Distacco di un alloggio" : "Impianto o generatore nuovo";
      if (data && data < DAL) v(caso, "da verificare", "Titolo chiesto prima del 3/6/2026: vale il testo di allora, che EuGEnio non comprende.", "dm");
      else if (!fin(potenza)) v(caso, "da verificare", "Scrivi la potenza del generatore centralizzato: la diagnosi serve da 100 kW in su.", "diagnosi");
      else if (potenza >= 100) v(caso, "obbligatoria", `Generatore da 100 kW in su (DM 28/10/2025, Allegato 1, par. 5.3)${lavoro === "distacco" ? ": vale anche se si stacca un solo condomino, e conta la potenza del generatore centralizzato" : ""}. Confronta: impianto centralizzato a condensazione o a pompa di calore con contabilizzazione, solare termico, cogenerazione, teleriscaldamento efficiente.`, "diagnosi");
      else v(caso, "non richiesta da questa regola", "Generatore sotto 100 kW. La Regione può chiedere di più.", "diagnosi");
    }
    if (lavoro === "conto") v("Conto Termico 3.0", "da verificare", `Art. 15 del DM 7/8/2025: per alcuni lavori serve sempre, per altri su interi edifici da 200 kW in su${intero && fin(potenza) ? potenza >= 200 ? "; il tuo caso supera i 200 kW" : "; il tuo è sotto i 200 kW" : ""}. Controlla il tuo lavoro nelle regole del GSE.`, "conto", "un esperto in gestione dell'energia (EGE) o una ESCo, certificati");
    if (appalto && ["primo", "secondo"].includes(l)) {
      if (data && data < "2026-02-02") v("Appalto pubblico con i CAM Edilizia", "da verificare", "I criteri del DM 24/11/2025 valgono dal 2/2/2026.", "cam");
      else if (!fin(superficie)) v("Appalto pubblico con i CAM Edilizia", "da verificare", "Serve la superficie: la regola vale oltre 1.000 m².", "cam");
      else v("Appalto pubblico con i CAM Edilizia", superficie > 1000 ? "da verificare" : "non richiesta da questa regola", superficie > 1000 ? "Ristrutturazione importante oltre 1.000 m²: i CAM Edilizia (DM 24/11/2025) risultano chiedere una diagnosi con simulazione dinamica ora per ora. Letto solo in una sintesi." : "Ristrutturazione importante fino a 1.000 m².", "cam");
    }
    return out;
  }

  // ================================================================== 8. area solare equivalente estiva (Appendice A, par. 2.2)
  // finestre: [{ settore, m2, luglio }] con luglio = W/m² medi del mese sulla facciata, ombre comprese; schermo: quota di sole che passa con la schermatura chiusa { settore } o unica;
  // roma: W/m² medi dell'anno a Roma sul piano orizzontale; utile: m² di superficie utile
  const LIMITE_SOLARE = { residenziale: 0.030, altri: 0.040 };
  function areaSolare({ finestre, g = 0.5, schermo = 1, telaio = 0.25, roma, utile, residenziale = true }) {
    if (!(roma > 0) || !(utile > 0)) return null;
    const passa = (s) => { const v = schermo && typeof schermo === "object" ? schermo[s] : schermo; return fin(v) ? fra(v, 0, 1) : 1; };
    const righe = finestre.filter((f) => f.m2 > 0).map((f) => ({ ...f, passa: passa(f.settore), area: f.m2 * (1 - telaio) * g * passa(f.settore) * f.luglio / roma })), a = righe.reduce((t, f) => t + f.area, 0), limite = residenziale ? LIMITE_SOLARE.residenziale : LIMITE_SOLARE.altri;
    righe.forEach((f) => { f.peso = a > 0 ? f.area / a : 0; });
    return { area: a, rapporto: a / utile, limite, sotto: a / utile <= limite + 1e-9, righe, serve: a > 0 ? limite * utile / a : null };
  }

  // ================================================================== 9. lavori a tappe, unità in condominio
  // tappe: [{ data, lavori, impianto }] → quota di ciascuna e di tutte insieme (una superficie rifatta due volte conta una volta)
  function tappe(sup, lista) {
    const insieme = {}, ordine = { no: 0, generatore: 1, unita: 2, tutto: 3 }; let imp = "no";
    return lista.map((t) => {
      const q = quota(sup, t.lavori), i = ordine[t.impianto] ? t.impianto : "no";
      for (const v of VOCI) insieme[v] = Math.min(1, (insieme[v] || 0) + parte(t.lavori, v));
      if (ordine[i] > ordine[imp]) imp = i;
      const c = quota(sup, insieme);
      return { ...t, quota: q.quota, m2: q.m2, livello: livello(q.quota, i), insieme: { quota: c.quota, m2: c.m2, livello: livello(c.quota, imp) } };
    });
  }
  const scriviTappe = (l) => l.map((t) => `${(t.data || "").replace(/[^\d-]/g, "")}~${scriviLavori(t.lavori)}~${t.impianto || "no"}`).join("!");
  const leggiTappe = (t) => String(t || "").split("!").slice(0, 8).map((x) => x.split("~")).filter((x) => x.length === 3).map(([d, l, i]) => ({ data: /^\d{4}-\d{2}$/.test(d) ? d : "", lavori: leggiLavori(l), impianto: ["no", "generatore", "unita", "tutto"].includes(i) ? i : "no" }));
  // potenza da rinnovabili per una sola unità: quota per millesimi, oppure pianta dell'unità per lo stesso k (kw / S)
  function unita({ kw, S, millesimi = null, pianta = null }) {
    if (!(kw > 0) || !(S > 0)) return null;
    const a = millesimi > 0 ? kw * millesimi / 1000 : null, b = pianta > 0 ? kw / S * pianta : null, l = [a, b].filter((x) => x !== null);
    return l.length ? { millesimi: a, pianta: b, da: Math.min(...l), a: Math.max(...l) } : null;
  }

  const X = { FONTI, DAL, SOGLIE, LIVELLI, VOCI, U_LEGGE, LIMITE_SOLARE, ELEMENTI, superfici, area, quota, livello, classifica, scriviLavori, leggiLavori, limiteU, spessore, stimaHt, dopoHt, combinazioni,
    ampliamento, parteNuova, margine, cambioUso, diagnosi, areaSolare, tappe, scriviTappe, leggiTappe, unita };
  radice.EUGENIO_INTERVENTO = X;
  if (nodo) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
