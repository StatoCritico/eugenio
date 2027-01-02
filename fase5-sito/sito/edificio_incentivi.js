"use strict";
// Edifici › Ecobonus e Conto Termico. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { PAGINA, N, I, M, SETT, CO2_GAS, CO2_EL, num, val, pct, acceso, perc, scelta, acs, reale, testoReale, cifra, cifre, sezione, testoSezione } = C;
  let A, E, $, h, fmt, st, SP;                     // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const ECO = PAGINA === "ecobonus", OPACHE = ["parete", "tetto", "pavimento"], sn = (id) => ({ si: true, no: false }[C.sceltoIn(id)] ?? null), POSA_MOTORE = { interno: "interno" };
  const zonaScelta = () => C.sceltoIn("zona-climatica") || (M.dpr && M.dpr.zona) || null, parti = () => C.sceltoIn("eco-chi") === "parti";
  const unita = () => Math.max(1, Math.round(val("eco-unita", 1))), dentroPalazzo = () => !parti() && (unita() > 1 || pct("quota-climatizzata", 100) < 1);

  // ================================================================== Ecobonus e Conto Termico
  // quantità dall'edificio, U dopo i lavori dallo spessore; l'utente scrive le spese
  const LAVORI = [...OPACHE, "finestre", "schermature", "pdc", "solare", "scaldacqua", ...(ECO ? ["regolazione", "altro"] : ["biomassa"])];
  // lati ammessi per le schermature: azimut medio della facciata fra est (90°) e ovest (270°) passando per sud, con mezzo grado di tolleranza
  function latiSchermature(x) {
    const [da, a] = I.REGOLE.ecobonus.lati, g = I.REGOLE.ecobonus.alLimite, az = Object.fromEntries((x.b.facciate || []).map((f) => [f.id, f.azimut])), l = SETT.filter((s) => x.ed.superfici[s].vetrata > 0.01 && Number.isFinite(az[s])), si = l.filter((s) => az[s] >= da - 0.5 && az[s] <= a + 0.5);
    return { ammessi: si, limite: l.filter((s) => !si.includes(s) && az[s] >= da - g && az[s] <= a + g), m2: si.reduce((t, s) => t + x.ed.superfici[s].vetrata, 0) };
  }
  // quota di sole che passa dopo i lavori, lato per lato: cambiano solo i lati ammessi e solo per i m² lavorati; il resto resta com'è
  function schermiDopo(inv, lati, m2Ammessi, m2, passa) {
    const oggi = (s) => (typeof inv.schermo === "object" ? inv.schermo[s] ?? 1 : inv.schermo), k = m2Ammessi > 0 ? Math.min(1, Math.max(0, m2) / m2Ammessi) : 0;
    return Object.fromEntries(SETT.map((s) => [s, lati.includes(s) ? oggi(s) * (1 - k) + Math.min(oggi(s), passa) * k : oggi(s)]));
  }
  function lavori(x) {
    const l = val("iso-lambda", 0.035), vet = SETT.reduce((s, k) => s + x.ed.superfici[k].vetrata, 0), op = SETT.reduce((s, k) => s + x.ed.superfici[k].opaca, 0), out = {}, i = {}, S = latiSchermature(x), freddo = x.ed.sopra !== "riscaldato", z = zonaScelta();
    const m2 = { parete: op, tetto: x.ed.tetto, pavimento: x.ed.pavimento, finestre: vet, schermature: S.m2, regolazione: x.ed.netta };
    for (const k of LAVORI) {
      const campo = $(`cm-${k}`); if (campo) campo.placeholder = "";
      if (!acceso(`lav-${k}`)) continue;
      const o = { spesa: val(`spesa-${k}`, 0), beni: num(`beni-${k}`), m2: val(`m2-${k}`, m2[k] ?? null) };
      if (OPACHE.includes(k)) {
        const lim = z ? I.REGOLE.U[k][z] : null, U0 = x.inv.U[k], gia = lim !== null && U0 <= lim;       // già sotto il limite: nessuno spessore da proporre
        const minimo = gia ? null : lim ? Math.max(1, Math.ceil(100 * l * (1 / lim - 1 / U0) - 1e-6)) : { parete: 12, tetto: 16, pavimento: 8 }[k], cm = val(`cm-${k}`, minimo ?? 0);
        campo.placeholder = minimo === null ? "" : fmt(minimo); o.posa = C.sceltoIn(`posa-${k}`) || "esterno"; o.cm = cm; o.U0 = U0; o.daEpoca = !C.scritto(`u-${k}`); o.U = cm > 0 ? N.conIsolante(U0, cm, l) : U0;
        if (k === "tetto" && freddo) o.nome = "Isolamento dell'ultimo solaio, sotto il sottotetto freddo";
        if (cm > 0) i[k] = { cm, lambda: l, quota: m2[k] > 0 ? Math.min(1, o.m2 / m2[k]) : 0, posa: POSA_MOTORE[o.posa] || "esterno" };
      }
      if (k === "finestre") { Object.assign(o, { U: val("u-finestre-nuove", 1.3), U0: x.inv.U.finestra, daEpoca: !C.scritto("u-finestra"), oscurante: acceso("oscurante-finestre") }); i.finestre = { U: o.U, g: val("g-finestre-nuove", 0.5), quota: vet > 0 ? Math.min(1, o.m2 / vet) : 0 }; }
      if (k === "schermature") { o.gtot = num("schermo-gtot") ?? undefined; Object.assign(o, { mobili: sn("schermo-mobili"), m2Ammessi: S.m2, lati: S }); }
      if (k === "pdc") Object.assign(o, { tipo: $("pdc-tipo").value, kw: num("pdc-potenza"), kwVecchio: num("kw-vecchio"), cop: num("pdc-cop"), scop: num("pdc-scop"), eta: num("pdc-eta"), ci: num("pdc-ci"), inverter: !ECO || acceso("pdc-inverter"), ibrida: C.sceltoIn("pdc-modo") === "ibrida", nome: C.sceltoIn("pdc-modo") === "ibrida" ? "Pompa di calore ibrida, con caldaia a gas" : I.NOMI.pdc });
      if (k === "solare") Object.assign(o, { m2: val("m2-solare", null), qu: num("solare-qu"), uso: "acs", keymark: sn("solare-keymark"), garanzia: sn("solare-garanzia") });
      if (k === "scaldacqua") Object.assign(o, { cop: num("scaldacqua-cop"), classeA: sn("scaldacqua-classe"), litri: num("scaldacqua-litri"), incentivo: num("scaldacqua-incentivo") });
      if (k === "regolazione") o.classeB = sn("regolazione-classe");
      if (k === "biomassa") Object.assign(o, { tipo: C.sceltoIn("bio-tipo"), kw: num("bio-kw"), ore: num("bio-ore"), ci: num("bio-ci"), ce: num("bio-ce"), stelle5: sn("bio-stelle"), sostituisce: sn("bio-sostituisce"), accumulo: num("bio-accumulo") });
      out[k] = o;
    }
    if (out.schermature) { const gv = i.finestre ? i.finestre.g : x.inv.g, t = out.schermature.gtot; i.schermo = schermiDopo(x.inv, S.ammessi, S.m2, out.schermature.m2, Number.isFinite(t) && gv > 0 ? Math.min(1, t / gv) : 0.2); }
    const y = N.applica(x.inv, x.us, i, x.ed);            // le quote di superficie le pesa applica()
    const dopo = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole);
    if (out.pdc) {
      const man = val("pdc-mandata", 55);
      if (!(out.pdc.kw > 0)) { out.pdc.kw = Math.max(1, Math.round(N.tagliaPdc(dopo.regime, x.r.tProgetto, man) * 10) / 10); out.pdc.proposta = true; }      // macchina scelta sull'edificio già isolato, a 7/35 °C
      out.pdc.alFreddo = N.potenzaPdc(x.r.tProgetto, man, { potenza: out.pdc.kw, brina: 0.1 }) / 1000; out.pdc.regime = dopo.regime;
    }
    return { lavori: out, dopo };
  }
  // sole sui collettori: falda migliore che li contiene; su tetto piano telai inclinati verso sud, con le ombre del punto
  async function soleCollettori(x, area) {
    const somma = (v) => v.reduce((s, y) => s + y, 0), m = x.b.tetti.map((t, i) => ({ t, i, s: somma(x.b.sole[`t${i}`]) })).filter((c) => c.t.area >= area * 0.8).sort((u, w) => w.s - u.s)[0];
    if (!m) return null;
    if (!m.t.piana) return { G: x.b.sole[`t${m.i}`], dove: `sul tetto, ${m.t.nome}` };
    const inc = val("solare-inclinazione", 40), oz = await A.orizzonti(scelta(m.t.pezzi, 4).map((q) => [q.centro[0], q.centro[1], q.centro[2] + m.t.dz + 0.5]), A.ostacoliRelativi(), null);
    return { G: N.soleOrario(x.b.clima, x.b.lat, x.b.lon, [{ id: "g", inclinazione: inc, azimut: 180, orizzonti: oz }]).g, dove: `su telai a ${fmt(inc)}° verso sud, ${m.t.nome}` };
  }
  // gas ed elettricità prima e dopo. Pompa «al posto dell'impianto»: l'integrazione è elettrica; ibrida: la fa la caldaia
  async function risparmio(x, L) {
    const R = reale(x.r, x.b.clima), k = R && R.rapporto ? R.rapporto : 1, eta = pct("rendimento", 75), cl = x.b.clima, prima = x.r.anno.riscaldamento * k, dopo = L.dopo.anno.riscaldamento * k, a = acs(cl), W = L.lavori, note = [];
    let sol = 0, el = 0, calGas = dopo;
    if (W.solare && W.solare.m2 > 0) {
      const g = await soleCollettori(x, W.solare.m2);
      if (g) { sol = N.solareTermico(g.G, a, cl, { area: W.solare.m2, eta0: 0.75, a1: 3.8, a2: 0.015, accumulo: W.solare.m2 * 60 }).utile; note.push(`Solare termico ${g.dove}: ${fmt(sol)} kWh all'anno di acqua calda.`); }
      else note.push("Nessun tetto contiene i collettori: il solare termico non è nel risparmio.");
    }
    let acqua = a.annuo - sol, P = null;
    if (W.scaldacqua) { el += acqua / (W.scaldacqua.cop || I.REGOLE.ecobonus.scaldacqua); acqua = 0; }
    if (W.pdc) {
      const fa = !W.scaldacqua && C.sceltoIn("pdc-acqua") !== "resta";
      P = N.pompaCalore(L.dopo.caldo.map((v) => v * k), fa ? a : null, cl, { potenza: W.pdc.kw, cop: W.pdc.cop || 4, mandata: val("pdc-mandata", 55), tProgetto: x.r.tProgetto, brina: 0.1, acsT: val("acs-temperatura", 45) + 7, acs: fa });
      el += P.elettrica; if (fa) { el -= Math.min(sol, P.acs) / (P.scopAcs || 1); acqua = 0; }
      if (W.pdc.ibrida) calGas = P.integrazione; else { el += P.integrazione; calGas = 0; }
      note.push(W.pdc.ibrida ? "Sistema ibrido: quando la pompa di calore non basta lavora la caldaia a gas." : "Quando la pompa di calore non basta lavora una resistenza elettrica.", fa ? "L'acqua calda la fa la pompa di calore." : W.scaldacqua ? null : "L'acqua calda resta a gas.");
    }
    if (W.biomassa) note.push("Il risparmio della biomassa non è calcolato: dipende da quanto la usi e dal prezzo della legna o del pellet.");
    const gas0 = N.gasDaCalore(prima + a.annuo, eta), gas = N.gasDaCalore(calGas + acqua, eta), pg = num("prezzo-gas"), pe = num("prezzo-el"), euro = pg && (!el || pe) ? (gas0 - gas) * pg - el * (pe || 0) : null;
    return { gas0, gas, el, euro, k, calore: 1 - (x.r.anno.riscaldamento ? L.dopo.anno.riscaldamento / x.r.anno.riscaldamento : 0), co2: ((gas0 - gas) * CO2_GAS - el * CO2_EL) / 1000, nota: [testoReale(R), ...note].filter(Boolean).join(" ") };
  }

  // ------------------------------------------------------------------ uscite
  // sezione richiudibile: il titolo sta nel sommario, la tabella va anche nel report
  function gruppo(box, titolo, aperto, riempi) {
    const d = h("details", "sezione-incentivi"); d.open = aperto; d.appendChild(h("summary", null, titolo)); box.appendChild(d); riempi(d);
    d.querySelectorAll("h3").forEach((t) => { if (t.textContent === titolo) t.remove(); }); return d;
  }
  const iniziale = (t) => t[0].toUpperCase() + t.slice(1), CLASSE = { rispettato: "va", "non rispettato": "non-va" };
  function tabellaControlli(box, righe, colonne) {
    gruppo(box, "Lavori e requisiti", true, (d) => sezione(d, "Lavori e requisiti", [["Lavoro"], ["Spesa €", 1], ...colonne.map((c) => [c[0], 1]), ["Controlli"]], righe.map((r) => { const q = h("div"); r.controlli.forEach((c) => q.appendChild(h("p", `controllo ${CLASSE[c.esito] || "da-vedere"}`, `${iniziale(c.esito)}: ${c.testo}. `))); return { celle: [r.nome, fmt(r.spesa), ...colonne.map((c) => c[1](r)), q] }; })));
    M.csv = [["lavoro", "spesa_euro", ...colonne.map((c) => c[2]), "esito", "controllo"], ...righe.flatMap((r) => r.controlli.map((c) => [r.nome, fmt(r.spesa), ...colonne.map((y) => y[1](r)), c.esito, c.testo].map((t) => String(t).replace(/;/g, ","))))];
  }
  function riassunto(box, righe) {
    const t = righe.flatMap((r) => r.controlli), n = (e) => t.filter((c) => c.esito === e).length, no = n("non rispettato"), dv = n("da verificare");
    box.appendChild(h("p", no ? "messaggio attenzione" : "messaggio", `Requisiti: ${fmt(n("rispettato"))} rispettati, ${fmt(no)} non rispettati, ${fmt(dv)} da verificare.${dv ? " Finché resta qualcosa da verificare il risultato è provvisorio." : ""}`));
  }
  function economia(box, spesa, contributi, risp) {
    sezione(box, "Energia", [["Voce"], ["Oggi", 1], ["Dopo", 1]], [{ celle: ["Gas, Smc all'anno (con l'acqua calda)", fmt(risp.gas0), fmt(risp.gas)] }, ...(risp.el ? [{ celle: ["Elettricità di pompa di calore e scaldacqua, kWh", "0", fmt(risp.el)] }] : []), { celle: ["Calore per il riscaldamento", "100 %", perc(1 - risp.calore)] }, { celle: ["CO₂ evitata, t all'anno", "", fmt(risp.co2, 1)] }], risp.nota || "Scrivi il consumo vero nel passo «Com'è fatto»: i risparmi diventano più affidabili.");
    if (risp.euro === null) { box.appendChild(h("p", "aiuto", "Per il tempo di ritorno scrivi i prezzi delle tue bollette.")); return; }
    const c = N.ritorno(spesa, risp.euro, { contributi, tasso: pct("tasso", 6) }), s = N.ritorno(spesa, risp.euro, { tasso: pct("tasso", 6) }), a = (v) => (v === null ? "oltre 20 anni" : `${fmt(v, 1)} anni`);
    sezione(box, "Conti in 20 anni", [["Voce"], ["Con l'incentivo", 1], ["Senza", 1]], [{ celle: ["Risparmio in bolletta, €/anno", fmt(risp.euro), fmt(risp.euro)] }, { celle: ["Tempo di ritorno", a(c.semplice), a(s.semplice)] }, { celle: ["Valore attuale netto, €", fmt(c.van), fmt(s.van)] }], `Prezzi costanti, tasso reale ${perc(pct("tasso", 6), 1)}, nessun costo di manutenzione. ${ECO ? "" : "«Senza» vale anche se i fondi dell'anno finiscono prima della tua domanda. "}È una stima per orientarsi, non una consulenza fiscale o finanziaria.`);
  }
  function testoPompa(box, x, L) {
    const p = L.lavori.pdc; if (!p) return;
    const t = `Pompa di calore: ${fmt(p.kw, 1)} kW nominali (aria 7 °C, acqua 35 °C)${p.proposta ? ", proposti da EuGEnio" : ""}. Con ${fmt(x.r.tProgetto, 1)} °C fuori e acqua a ${fmt(val("pdc-mandata", 55))} °C ne dà circa ${fmt(p.alFreddo, 1)}; dopo i lavori l'edificio ne chiede ${fmt(p.regime, 1)}. È una stima: non sostituisce il calcolo dei carichi.`;
    box.appendChild(h("p", "aiuto", t)); testoSezione("Potenza della pompa di calore", [t]);
    if (!acceso("pdc-tutto")) return;
    const m = h("div", "messaggio attenzione"), y = h("p", null, "Rifai anche tubi e terminali: è una ristrutturazione dell'impianto termico e può scattare l'obbligo di fonti rinnovabili. "), a = h("a", null, "Controlla in Obblighi di legge"); a.href = "edificio-obblighi.html?intervento=impianto";
    a.addEventListener("click", () => { const q = new URLSearchParams(location.search); q.set("intervento", "impianto"); a.href = `edificio-obblighi.html?${q}`; }); y.appendChild(a); m.appendChild(y); box.appendChild(m); testoSezione("Obblighi", [m.textContent]);
  }
  const fonti = (l) => l.map(([t, u]) => `${t}: ${u}`);
  const attuale = (flussi) => flussi.reduce((s, v, i) => s + v / (1 + pct("tasso", 6)) ** (i + 1), 0);

  // ------------------------------------------------------------------ dati per le regole
  const geometria = () => C.riscaldata() || st.geometria || {};
  // superficie disperdente di una sola unità: facciate in proporzione, tetto e pavimento secondo il piano
  function propostaUnita() {
    const g = geometria(), pos = C.sceltoIn("eco-posizione"), q = pct("quota-climatizzata", 100), k = q < 1 ? q : 1 / unita(), piani = Math.max(1, ((st.superfici || {}).piani_fuori_terra || {}).valore || 1), pianta = Math.min(1, k * piani);
    if (!pos || !(g.pareti_esposte > 0)) return null;
    return g.pareti_esposte * k + (pos === "ultimo" || pos === "tutti" ? g.superficie_tetti * pianta : 0) + (pos === "terra" || pos === "tutti" ? g.superficie_pavimento_terra * pianta : 0);
  }
  const millesimi = () => I.leggiMillesimi($("eco-millesimi") ? $("eco-millesimi").value : "");
  function datiEcobonus(L) {
    const palazzo = ECO && dentroPalazzo(), m = parti() ? millesimi().righe : [], tot = m.reduce((s, r) => s + r.millesimi, 0);
    return { chi: parti() ? "parti" : "unita", unita: unita(), abitazione: acceso("eco-abitazione"), zona: zonaScelta(), suUnita: palazzo, disperdente: palazzo ? num("eco-disperdente") : geometria().superficie_disperdente, dal2026: C.sceltoIn("eco-inizio") !== "prima", iva: pct("eco-iva", 0), giaDetratte: val("eco-gia", 0),
      quotaPrincipali: parti() ? (tot > 0 ? m.filter((r) => r.principale).reduce((s, r) => s + r.millesimi, 0) / tot : Math.min(1, val("eco-principali", 0) / unita())) : undefined, imposta: parti() ? undefined : num("eco-imposta") ?? undefined, lavori: L.lavori };
  }
  function datiConto(L) {
    const s = C.sceltoIn("ct-soggetto") || (C.usoScelto() === "residenziale" ? "residenziale" : "terziario"), fine = C.sceltoIn("ct-fine"), incasso = fine ? new Date(Date.parse(`${fine}T00:00:00Z`) + 90 * 864e5) : null;
    return { soggetto: s, residenziale: acceso("ct-impresa-casa"), pieno: acceso("ct-pieno"), ue: acceso("ct-ue"), unaCaldaia: acceso("ct-una-caldaia"), fotovoltaico: acceso("ct-fotovoltaico"), slitta: !!incasso && incasso.getUTCFullYear() > +fine.slice(0, 4), zona: zonaScelta(), lavori: L.lavori };
  }
  // Ecobonus e Conto Termico sugli stessi lavori: solo numeri, nessun consiglio
  function confrontoDueVie(box, e, c, v) {
    const no = (r) => r.righe.flatMap((y) => y.controlli).filter((y) => y.esito === "non rispettato").length, dv = (r) => r.righe.flatMap((y) => y.controlli).filter((y) => y.esito === "da verificare").length, anni = c.flussi.filter((y) => y > 0).length, pa = v.soggetto === "pa";
    gruppo(box, "Ecobonus e Conto Termico a confronto", false, (d) => {
      sezione(d, "Ecobonus e Conto Termico a confronto", [["Voce"], ["Ecobonus", 1], ["Conto Termico", 1]], [["In tutto, €", pa ? "—" : fmt(e.utile * 10), fmt(c.totale)], ["Arriva in", pa ? "—" : "10 anni", anni ? `${anni} ${anni === 1 ? "rata" : "rate annuali"}` : "—"],
        [`Valore di oggi, €, tasso ${perc(pct("tasso", 6), 1)}`, pa ? "—" : fmt(attuale(e.flussi)), fmt(attuale(c.flussi))], ["Perso per imposta bassa, €", pa ? "—" : fmt(e.persa), "0"], ["Requisiti non rispettati", fmt(no(e)), fmt(no(c))], ["Requisiti da verificare", fmt(dv(e)), fmt(dv(c))]].map((r) => ({ celle: r })),
      `L'Ecobonus arriva come minore imposta, il Conto Termico in denaro. La stessa spesa non può avere i due aiuti. Il Conto Termico è in revisione: la stima usa il DM 7/8/2025 e va rifatta con il decreto correttivo.${ECO ? " Considera un edificio privato; controllo da remoto e altre spese non entrano nella sua stima." : " L'Ecobonus è per chi paga le imposte: qui conta una sola unità e tutta la spesa, senza i costi massimi dei beni."} EuGEnio mostra i numeri e non consiglia una delle due strade.`);
    });
  }

  // ================================================================== Ecobonus
  function residuo(r) {
    if (!(r.gia > 0)) return null;
    return r.tetto > 0 ? `${fmt(r.pieno)} − ${fmt(r.gia)} già detratti = ${fmt(r.tetto)} € di spesa ancora ammessa nel 2027. Per i privati conta la data del pagamento: le spese del 2026 seguono le regole del 2026.`
      : `Le spese già detratte (${fmt(r.gia)} €) coprono tutto il tetto di ${fmt(r.pieno)} €: nel 2027 non resta spesa da detrarre per questi lavori.`;
  }
  function tabellaCasa(box, v, r) {
    const casa = C.usoScelto() === "residenziale", b = I.bonusCasa(r, { unita: v.unita, parti: v.chi === "parti", residenziale: casa }), z = v.zona, l = v.lavori, lim = [...OPACHE, "finestre"].filter((k) => l[k]).map((k) => (z ? `${{ parete: "pareti", tetto: "tetto", pavimento: "pavimento", finestre: "finestre" }[k]} ${fmt(I.REGOLE.U[k][z], 2)}` : null)).filter(Boolean).join(", ");
    gruppo(box, "Ecobonus o Bonus casa: due strade", false, (d) => sezione(d, "Ecobonus o Bonus casa: due strade", [["Voce"], ["Ecobonus"], ["Bonus casa"]], [
      ["Chi può usarlo", "abitazioni e altri edifici esistenti con riscaldamento", casa ? "solo abitazioni" : "solo abitazioni: questo edificio non lo è"],
      ["U da rispettare", lim ? `${lim} W/m²K` : "limiti del DM 6/8/2020", "nessun limite proprio; restano quelli di legge sui lavori"],
      ["COP e SCOP", "minimi da rispettare", "da verificare per i lavori iniziati dal 4/2/2026"], ["Costo massimo dei beni", "sì, DM 14/2/2022", "da verificare"], ["Più del 25 % dell'involucro", "sì, per pareti, tetto e pavimento", "no"],
      ["Comunicazione a ENEA", "sì, entro 90 giorni", "sì, se il lavoro fa risparmiare energia"], ["Spesa massima", `${fmt(r.pieno)} €`, `${fmt(b.tetto)} €`], ["Detrazione", perc(r.aliquota, r.aliquota * 100 % 1 ? 1 : 0), "la stessa"], ["Euro in dieci anni", fmt(r.detrazione), casa ? fmt(b.detrazione) : "—"]].map((c) => ({ celle: c })),
    "Il Bonus casa conta la spesa intera dei lavori accesi, se sono opere ammesse e se non hai già usato il suo tetto. Secondo la relazione al disegno di legge i due tetti sono separati: da verificare sul testo finale (art. 360-quater). La stessa spesa va in una sola delle due. EuGEnio non consiglia quale scegliere."));
  }
  function tabellaRiparto(box, v, r) {
    const m = millesimi(); if (v.chi !== "parti" || !m.righe.length) return;
    const l = I.riparto(r, m.righe), t = (k) => l.reduce((s, y) => s + y[k], 0);
    gruppo(box, "Divisione fra i condòmini", false, (d) => {
      sezione(d, "Divisione fra i condòmini", [["Unità"], ["Millesimi", 1], ["Spesa €", 1], ["Spesa ammessa €", 1], ["Aliquota", 1], ["Detrazione €", 1], ["Rata all'anno €", 1]], [...l.map((y) => ({ celle: [y.nome, fmt(y.millesimi, y.millesimi % 1 ? 2 : 0), fmt(y.spesaTotale), fmt(y.spesa), perc(y.aliquota), fmt(y.detrazione), fmt(y.rata)] })), { classe: "totale", celle: ["Totale", fmt(m.somma, m.somma % 1 ? 2 : 0), fmt(t("spesaTotale")), fmt(t("spesa")), "", fmt(t("detrazione")), fmt(t("rata"))] }],
        `Divisa in proporzione ai millesimi scritti${Math.abs(m.somma - 1000) > 0.5 ? `, che in tutto fanno ${fmt(m.somma, 1)} e non 1.000` : ""}. La divisione vera segue la delibera dell'assemblea.`);
      const b = h("button", "bottone secondario piccolo", "Scarica la divisione (CSV)"), n = (y) => y.toFixed(2).replace(".", ","); b.type = "button";
      b.addEventListener("click", () => SP.scaricaTesto(["unita;millesimi;abitazione_principale;spesa_euro;spesa_ammessa_euro;aliquota;detrazione_euro;rata_euro", ...l.map((y) => [/^[=+\-@]/.test(y.nome) ? `'${y.nome}` : y.nome, n(y.millesimi), y.principale ? "sì" : "no", n(y.spesaTotale), n(y.spesa), n(y.aliquota), n(y.detrazione), n(y.rata)].join(";")), "", "Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0). Stima: la divisione vera segue la delibera."].join("\r\n"), "eugenio-condomini.csv")); d.appendChild(b);
    });
  }
  function tabellaDocumenti(box, v, r) {
    const fine = C.sceltoIn("eco-fine"), s = I.scadenzaEnea(fine), data = (t) => t.split("-").reverse().join("/");
    gruppo(box, "Documenti e scadenze", false, (d) => {
      sezione(d, "Documenti e scadenze", [["Documento"], ["Che cosa sapere"]], I.documenti(v, r).map((c) => ({ celle: c })), s ? `Fine dei lavori ${data(fine)}: la scheda va inviata a ENEA entro il ${data(s)}.` : "Scrivi la fine dei lavori per avere la data entro cui inviare la scheda a ENEA.");
      if (s) { const b = h("button", "bottone secondario piccolo", "Metti la scadenza nel calendario (.ics)"); b.type = "button"; b.addEventListener("click", () => scaricaIcs(I.calendario(fine), `scadenza-enea-${s}.ics`)); d.appendChild(b); }
    });
  }
  function scaricaIcs(testo, nome) { const u = URL.createObjectURL(new Blob([testo], { type: "text/calendar;charset=utf-8" })), a = h("a"); a.href = u; a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000); }
  async function calcolaEcobonus(x, box) {
    const L = lavori(x), v = datiEcobonus(L), r = I.ecobonus(v);
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    box.appendChild(cifre(cifra(fmt(r.detrazione), "€", "detrazione in dieci anni", `${perc(r.aliquota, r.aliquota * 100 % 1 ? 1 : 0)} di ${fmt(r.spesa)} €`), cifra(fmt(r.rata), "€", "all'anno, per dieci anni", r.persa > 0 ? `con la tua imposta ne usi ${fmt(r.utile)}: perdi ${fmt(r.persa)} €` : null), cifra(fmt(r.tetto), "€", r.gia > 0 ? "spesa ancora ammessa" : "spesa massima ammessa", r.oltre > 0 ? `${fmt(r.oltre)} € restano fuori` : "non superata")));
    riassunto(box, r.righe);
    const avvisi = [r.escluse > 0 && `${fmt(r.escluse)} € non sono contati: il lavoro non rispetta un requisito, vedi la tabella.`, r.nonCongrue > 0 && `${fmt(r.nonCongrue)} € superano il costo massimo dei beni e non si detraggono.${C.scritto("eco-iva") ? " C'è anche la loro IVA, in proporzione." : " La loro IVA non è tolta: scrivi l'aliquota per contarla."}`, residuo(r),
      v.chi === "parti" && `${perc(r.quotaPrincipali)} della spesa è di abitazioni principali (50 %), il resto prende il 36 %.${!millesimi().righe.length && !C.scritto("eco-principali") ? " Scrivi quante unità sono abitazione principale: per ora nessuna." : ""}`];
    const lim = L.lavori.schermature && L.lavori.schermature.lati.limite; if (lim && lim.length) avvisi.push(`Finestre verso ${lim.map((s) => C.NOMI_SETT[s]).join(" e ")}: di poco fuori dall'arco est–sud–ovest, non contate. Chiedi a ENEA.`);
    if (v.suUnita && !(v.disperdente > 0)) { const p = propostaUnita(); avvisi.push(`Una sola unità in un edificio più grande: il 25 % si misura sulla superficie disperdente dell'unità. ${p ? `Scrivila: la proposta è ${fmt(p)} m².` : "Scrivila, o indica dove sta l'unità per avere una proposta."}`); }
    avvisi.filter(Boolean).forEach((t) => box.appendChild(h("p", "messaggio attenzione", t))); testoSezione("Da sapere", avvisi);
    testoPompa(box, x, L);
    tabellaControlli(box, r.righe, [["Ammessa €", (y) => fmt(y.spesaAmmessa), "ammessa_euro"]]);
    tabellaRiparto(box, v, r); tabellaDocumenti(box, v, r); tabellaCasa(box, v, r);
    const ct = datiConto(L); confrontoDueVie(box, r, I.contoTermico(ct), ct);
    economia(box, r.totale, r.flussi, await risparmio(x, L));
    testoSezione("Regole usate", [`Spese del 2027. Regole lette il ${I.REGOLE.letto} sulle fonti indicate; i costi massimi e i minimi di SCOP vengono da riproduzioni del testo ufficiale.`, ...fonti(I.REGOLE.ecobonus.fonti)]);
  }

  // ================================================================== Conto Termico
  function tabellaAmmissibilita(box) {
    const r = I.ammissibilita(Object.fromEntries(I.DOMANDE.map((d) => [d.id, C.sceltoIn(`ct-d-${d.id}`)]))), t = { "ammissibile": "Dalle risposte il caso sembra ammissibile.", "probabilmente no": "Probabilmente non è ammissibile.", "chiedere al GSE": "Chiedi prima al GSE.", "da completare": "Rispondi alle domande in alto per sapere se il caso è ammissibile." }[r.esito], male = r.voci.filter((y) => y.esito === "no" || y.esito === "gse");
    box.appendChild(h("p", `messaggio${r.esito === "ammissibile" ? "" : " attenzione"}`, `${t}${male.length ? ` ${iniziale(male.map((y) => y.perche).join("; "))}.` : ""}`));
    gruppo(box, "Il caso è ammissibile?", false, (d) => sezione(d, "Il caso è ammissibile?", [["Domanda"], ["Risposta"], ["Esito"]], r.voci.map((y) => ({ celle: [y.testo, { si: "sì", no: "no" }[y.risposta] || "—", { ok: "va bene", no: `probabilmente no: ${y.perche}`, gse: `chiedere al GSE: ${y.perche}`, manca: "manca la risposta" }[y.esito]] })), "Indicazioni pratiche degli anni 2024–2026, a volte cambiate nel tempo e non lette su un testo ufficiale: valgono come traccia delle domande da fare al GSE."));
  }
  async function calcolaConto(x, box) {
    const L = lavori(x), v = datiConto(L), r = I.contoTermico(v), risp = await risparmio(x, L);
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    const anni = Math.max(0, ...r.righe.map((y) => (y.incentivo > 0 ? y.anni : 0))), una = r.unica || anni === 1;
    box.appendChild(cifre(cifra(fmt(r.totale), "€", "incentivo in tutto", r.spesa ? `${perc(r.totale / r.spesa)} della spesa` : null), cifra(una ? "1" : fmt(anni), una ? "rata" : "rate", una ? "unica" : "annuali", null), cifra(fmt(Math.max(0, r.spesa - r.totale)), "€", "restano a tuo carico", null)));
    const regole = "Stima con il DM 7/8/2025: va rivista con il decreto correttivo firmato il 26/11/2026."; box.appendChild(h("p", "messaggio attenzione", regole));
    riassunto(box, r.righe); tabellaAmmissibilita(box); testoPompa(box, x, L);
    tabellaControlli(box, r.righe, [["Incentivo €", (y) => fmt(y.incentivo), "incentivo_euro"], ["Anni", (y) => String(y.anni), "anni"]]);
    const con = r.righe.filter((y) => y.formula > 0 && ["pdc", "solare", "biomassa"].includes(y.id));      // gli altri lavori dipendono già dalla spesa
    if (con.length) gruppo(box, "Quanto conta la spesa", false, (d) => sezione(d, "Quanto conta la spesa", [["Lavoro"], ["Dalla formula €", 1], ["Limite sulla spesa €", 1], ["Vale"], ["Oltre questa spesa non cresce €", 1]], con.map((y) => ({ celle: [y.nome, fmt(y.formula), fmt(y.limite), !y.ammessa ? "non ammesso" : y.comanda === "formula" ? "la formula: spendere di più non lo alza" : "il limite sulla spesa", fmt(y.spesaUtile)] })), "Per pompe di calore e solare la formula guarda macchina e zona climatica, non la spesa: aggiungere ventilconvettori, tubi o ventilazione non alza l'incentivo."));
    const comb = I.combinazioni(v);
    if (comb.length) gruppo(box, "Lavori insieme", comb.some((c) => c[1] === false), (d) => sezione(d, "Lavori insieme", [["Lavori"], ["Ammessi insieme"], ["Perché"]], comb.map((c) => ({ celle: [c[0], c[1] === true ? "sì" : c[1] === false ? "no" : "da verificare", c[2]] })), "Indicazioni pratiche del 2026, da confermare con il GSE: su alcuni casi la risposta è cambiata nel tempo."));
    if (v.soggetto === "impresa") {
      const m = I.imprese(v, risp.calore), t = ["Le imprese devono mandare la richiesta preliminare al GSE prima di iniziare i lavori.", m && `Per i lavori sull'edificio serve un risparmio di almeno il ${perc(m.serve)} di energia primaria negli APE prima e dopo. Qui il calore per il riscaldamento scende del ${perc(Math.max(0, m.calore))}: è solo un indizio${m.basta ? "" : ", e sembra poco"}.`, "«Terziario» vuol dire categoria catastale non residenziale: non conta l'attività svolta."].filter(Boolean);
      t.forEach((y) => box.appendChild(h("p", "messaggio attenzione", y))); testoSezione("Imprese", t);
    }
    const tempi = [r.unica && v.soggetto !== "pa" ? `Fino a ${fmt(r.soglia)} € i privati ricevono tutto in una rata. Lo schema del decreto correttivo indica ${fmt(I.REGOLE.conto.sogliaCorrettivo)} €.` : v.soggetto === "pa" ? null : `Oltre ${fmt(r.soglia)} € l'incentivo arriva in rate annuali. Lo schema del decreto correttivo alza la soglia a ${fmt(I.REGOLE.conto.sogliaCorrettivo)} €.`, "Di solito passano 60–90 giorni dall'accettazione al bonifico. Il bonifico di chi paga i lavori è ordinario, con la causale richiesta dal GSE.",
      v.slitta ? "Con questa fine lavori il primo incasso cade l'anno dopo: i conti ne tengono conto." : null, "I fondi dell'anno possono finire: nel marzo 2026 il portale è stato sospeso. Guarda anche la colonna «Senza» dei conti in 20 anni."].filter(Boolean);
    gruppo(box, "Quando arrivano i soldi", false, (d) => tempi.forEach((t) => d.appendChild(h("p", "aiuto", t)))); testoSezione("Quando arrivano i soldi", tempi);
    const e = datiEcobonus(L); confrontoDueVie(box, I.ecobonus(e), r, v);
    economia(box, r.spesa, r.flussi, risp);
    testoSezione("Regole usate", [regole, ...fonti(I.REGOLE.conto.fonti)]);
  }

  // ------------------------------------------------------------------ campi della pagina
  function campi() {
    const p = parti(), mostra = (id, si) => { if ($(id)) $(id).hidden = !si; };
    mostra("eco-solo-unita", !p); mostra("eco-solo-parti", p); mostra("eco-in-condominio", dentroPalazzo());
    const i = $("eco-imposta"); if (i && ECO) i.closest("label").hidden = p;
    const q = st.geometria ? propostaUnita() : null; if ($("eco-disperdente")) { $("eco-disperdente").placeholder = q ? fmt(q) : ""; $("eco-proponi").disabled = !q;
      $("eco-proposta").textContent = q ? `Proposta: ${fmt(q)} m², cioè le facciate in proporzione alla superficie${C.sceltoIn("eco-posizione") === "mezzo" ? "" : ", più tetto o pavimento secondo il piano"}. Non contano le pareti verso altre unità.` : "Indica dove sta l'unità per avere una proposta."; }
  }
  function notaMillesimi() {
    const m = millesimi(), n = $("eco-nota-millesimi"); if (!n) return;
    n.textContent = (m.righe.length ? `${fmt(m.righe.length)} unità, ${fmt(m.somma, 1)} millesimi, ${fmt(m.righe.filter((r) => r.principale).length)} abitazioni principali. ` : "") + (m.scartate.length ? `${fmt(m.scartate.length)} righe senza millesimi, non lette. ` : "") + "I nomi restano nel browser: nell'indirizzo vanno solo i millesimi. La divisione vera segue la delibera.";
  }
  const collega = (x) => {
    ({ A, E, $, h, fmt, st, SP } = x);
    const p = $("passo-energia"); if (!p || !$("lav-parete")) return;
    ["input", "change"].forEach((t) => p.addEventListener(t, campi)); const q = $("quota-climatizzata"); if (q) q.addEventListener("input", campi);
    if ($("eco-proponi")) $("eco-proponi").addEventListener("click", () => { const v = propostaUnita(); if (v) C.scrivi("eco-disperdente", Math.round(v)); });
    const t = $("eco-millesimi");
    if (t) {
      t.addEventListener("input", () => { notaMillesimi(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); });
      $("eco-millesimi-file").addEventListener("change", async (e) => { const f = e.target.files[0]; if (!f) return; if (f.size > 1e6) { $("eco-nota-millesimi").textContent = "File troppo grande: al più 1 MB."; return; } C.scrivi("eco-millesimi", await f.text()); });
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["millesimi"], leggi: () => ({ millesimi: I.scriviMillesimi(millesimi().righe) || null }), applica: async (u) => { const v = I.daIndirizzo(u.get("millesimi")); if (v) { C.scrivi("eco-millesimi", v); $("eco-riparto").open = true; } } });
    }
    campi();
  };
  window.EUGENIO_INCENTIVI_PAGINA = { schermiDopo, latiSchermature, lavori, risparmio, datiEcobonus, datiConto };

  C.registra("ecobonus", { collega, calcola: calcolaEcobonus });
  C.registra("conto", { collega, calcola: calcolaConto });
})();
