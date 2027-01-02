"use strict";
// Edifici › Fabbisogno. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Conti degli strumenti in edificio_analisi.js, ponti termici in edificio_ponti.js.
// Formule in fase5-sito/FORMULE_EDIFICI.md.
(function () {
  const C = window.EUGENIO_EDIFICI_COMUNE, X = window.EUGENIO_ANALISI_EDIFICIO;
  if (!C || !X) return;
  const { N, M, num, val, pct, perc, kwh, reale, testoReale, cifra, cifre, sezione, testoSezione, grafico, scritto, sceltoIn } = C;
  const SETT = N.SETTORI, NOTTE = { tende: 0.05, scuri: 0.15, tapparelle: 0.2 }, NOMI_NOTTE = { tende: "tende pesanti", scuri: "scuri o persiane", tapparelle: "tapparelle" };
  let $, h, fmt, A, SP, st;                // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const aiuto = (t) => h("p", "aiuto", t), respira = () => new Promise((ok) => setTimeout(ok, 0));
  const somma = (o, k) => SETT.reduce((a, s) => a + o[s][k], 0);

  // ================================================================== interventi
  // ponti termici a metri: dopo i lavori si rifanno con i ψ del nuovo isolante (solo se l'utente li ha messi nel calcolo)
  function conPonti(x, i) {
    if (!window.EUGENIO_PONTI || !window.EUGENIO_PONTI.dopo || !(i.parete || i.tetto)) return i;
    const w = window.EUGENIO_PONTI.dopo(N.applica(x.inv, x.us, i, x.ed).inv, i.parete && i.parete.cm > 0 ? i.parete.posa || "esterno" : null, x.ed.quota || 1);
    return w === null ? i : { ...i, pontiWK: w };
  }
  function prova(x, i, us = x.us) { const y = N.applica(x.inv, us, conPonti(x, i), x.ed); return N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole); }
  const lambda = () => val("iso-lambda", 0.035), posa = () => sceltoIn("sc-posa") || "esterno";
  const cmPareti = (p = posa()) => (p === "intercapedine" ? Math.min(val("sc-cappotto", 12), val("sc-cavita", 8)) : val("sc-cappotto", 12));
  function lavori(x) {
    const l = lambda(), V = { U: val("sc-u-finestre", 1.3), g: val("sc-g-finestre", 0.5) }, p = posa(), cm = cmPareti(p), t = val("sc-tetto", 16), g = val("sc-pavimento", 8), n = sceltoIn("sc-notte") || "tapparelle";
    const s = [];
    if (cm > 0) s.push({ id: "parete", nome: { esterno: "Cappotto alle pareti", interno: "Isolamento delle pareti da dentro", intercapedine: "Isolante nell'intercapedine" }[p], nota: `${fmt(cm)} cm`, x: { parete: { cm, lambda: l, posa: p } } });
    if (t > 0) s.push({ id: "tetto", nome: x.ed.sopra !== "riscaldato" ? "Isolamento dell'ultimo solaio" : "Isolamento del tetto", nota: `${fmt(t)} cm`, x: { tetto: { cm: t, lambda: l } } });
    if (g > 0) s.push({ id: "pavimento", nome: "Isolamento del pavimento", nota: `${fmt(g)} cm`, x: { pavimento: { cm: g, lambda: l } } });
    s.push({ id: "finestre", nome: "Finestre nuove", nota: `U ${fmt(V.U, 1)}`, x: { finestre: V } });
    if ((x.us.recupero || 0) < 0.75) s.push({ id: "recupero", nome: "Ventilazione con recupero", nota: "75 %", x: { recupero: 0.75 } });
    if (NOTTE[n] > (x.inv.notteR || 0)) s.push({ id: "notte", nome: "Chiusure abbassate di notte", nota: NOMI_NOTTE[n], x: { notteR: NOTTE[n] } });
    if (x.inv.cassonettiWK > 0) s.push({ id: "cassonetti", nome: "Cassonetti isolati", nota: fmt(val("cassonetti", 0)), x: { cassonetti: true } });
    return s;
  }
  // calore stimato → consumo vero: le stime si moltiplicano per il rapporto con la bolletta, e si dice
  const fattore = (R) => (R && R.rapporto ? R.rapporto : 1);
  const testoFattore = (k) => (Math.abs(k - 1) < 0.005 ? "" : `Calore, gas e risparmi di questa tabella sono ${k > 1 ? "aumentati" : "ridotti"} in proporzione al consumo vero (${perc(k)} della stima). `);

  // ================================================================== Fabbisogno
  function calcolaFabbisogno(x, box) {
    const r = x.r, eta = pct("rendimento", 75), gas = N.gasDaCalore(r.anno.riscaldamento, eta), R = reale(r, x.b.clima), k = fattore(R);
    pulisciUscite();
    box.appendChild(cifre(cifra(fmt(r.perM2.riscaldamento), "kWh/m²", "calore per il riscaldamento, all'anno", `${kwh(r.anno.riscaldamento)} in tutto`), cifra(fmt(r.perM2.raffrescamento), "kWh/m²", x.us.raffresca ? "freddo per l'estate, all'anno" : "freddo: non c'è il condizionatore", kwh(r.anno.raffrescamento)),
      cifra(fmt(r.regime, r.regime < 20 ? 1 : 0), "kW", "potenza a regime nel freddo di progetto", `fuori ${fmt(r.tProgetto, 1)} °C, senza ripresa del mattino`), cifra(fmt(gas), "Smc", "gas equivalente all'anno", `rendimento dell'impianto ${perc(eta)}`)));
    if (Math.abs(k - 1) >= 0.005) box.appendChild(aiuto(`Questi numeri sono la stima. Secondo il consumo che hai scritto il riscaldamento prende ${fmt(r.perM2.riscaldamento * k)} kWh/m² all'anno.`));
    grafico(box, "Calore e freddo, mese per mese", { unita: "kWh", serie: [{ nome: "riscaldamento", colore: "var(--serie-1)", valori: r.mensile.riscaldamento }, { nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] });
    const H = r.H, tot = Object.values(H).reduce((a, b) => a + b, 0), nomi = { pareti: "Pareti", tetto: x.ed.sopra !== "riscaldato" ? "Ultimo solaio e sottotetto" : "Tetto", pavimento: "Pavimento", finestre: "Finestre", infiltrazione: "Spifferi", rinnovo: "Aria di rinnovo (nelle ore d'uso)", ponti: "Ponti termici", interne: "Pareti verso locali freddi", processo: "Aria da cappe e lavorazioni" };
    sezione(box, "Da dove esce il calore", [["Parte"], ["Dispersione W/K", 1], ["Quota", 1]], Object.entries(H).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([q, v]) => ({ celle: [nomi[q] || q, fmt(v), perc(v / tot)] })));
    if (R) sezione(box, "Confronto con il consumo vero", [["Voce"], ["kWh all'anno", 1]], [{ celle: ["Calore utile dal consumo scritto", fmt(R.calore)] }, ...(R.acs ? [{ celle: ["di cui acqua calda (stima)", fmt(R.acs)] }] : []), { celle: ["Riscaldamento vero", fmt(R.riscaldamento)] }, { celle: ["Riscaldamento stimato", fmt(r.anno.riscaldamento)] }], testoReale(R));
    const prezzo = num("prezzo-gas"), q0 = r.anno.riscaldamento, riga = (nome, nota, y, classe = "", extra = []) => { const d = (q0 - y.anno.riscaldamento) * k, g = N.gasDaCalore(d, eta); return { classe, celle: [nota ? `${nome} (${nota})` : nome, fmt(y.perM2.riscaldamento * k), perc(q0 ? 1 - y.anno.riscaldamento / q0 : 0), fmt(g), ...(prezzo ? [fmt(g * prezzo)] : []), ...extra] }; };
    const testata = (ultima) => [["Intervento"], ["kWh/m² anno", 1], ["Risparmio", 1], ["Gas Smc/anno", 1, prezzo ? 1 : 0], ...(prezzo ? [["€/anno", 1]] : []), ultima], L = lavori(x);
    const righe = L.map((s) => { const y = prova(x, s.x); return riga(s.nome, s.nota, y, "", [fmt(y.perM2.raffrescamento)]); }), y1 = prova(x, X.unisciLavori(L));
    righe.push(riga("Tutto insieme", "", y1, "totale", [fmt(y1.perM2.raffrescamento)]));
    sezione(box, "Che cosa cambia con i lavori", testata(["Freddo kWh/m²", 1, 1]), righe, `${testoFattore(k)}Oggi sono ${fmt(r.perM2.riscaldamento * k)} kWh/m². Ogni riga è l'intervento da solo; insieme il risparmio non è la somma. Isolare può far salire un po' il freddo estivo.${posa() === "intercapedine" && val("sc-cappotto", 12) > val("sc-cavita", 8) ? " Nell'intercapedine non entrano più centimetri di quelli liberi." : ""}`);
    const min = (y, us) => { const t = X.minimaInCasa(y, us); return t === null ? "—" : fmt(t, 1); };
    sezione(box, "Che cosa cambia senza lavori", testata(["Minima in casa °C", 1]), [{ celle: ["Oggi", fmt(r.perM2.riscaldamento * k), "—", "—", ...(prezzo ? ["—"] : []), min(r, x.us)] }, ...X.gestione(x.us, { gradi: val("sc-gradi", 1), ore: val("sc-ore", 1) }).map((s) => { const y = N.bilancio(x.ed, x.inv, s.uso, x.b.clima, x.b.sole); return riga(s.nome, s.nota, y, "", [min(y, s.uso)]); })],
      `${testoFattore(k)}«Minima in casa»: da dicembre a febbraio, nel 5 % più freddo delle ore d'uso. Case più fredde o meno arieggiate fanno salire il rischio di muffa.`);
    M.csv = [["mese", "riscaldamento_kWh", "raffrescamento_kWh", "sole_finestre_kWh", "apporti_interni_kWh", "trasmissione_kWh", "ventilazione_kWh"], ...r.mensile.riscaldamento.map((_, m) => [m + 1, ...["riscaldamento", "raffrescamento", "sole", "interni", "trasmissione", "ventilazione"].map((q) => r.mensile[q][m].toFixed(1).replace(".", ","))])];
    mostraAnnulla();
  }

  // ================================================================== strumenti: un pulsante ciascuno
  const STRUMENTI = {};
  const uscita = (nome) => document.querySelector(`.strumento-edificio[data-nome="${nome}"] .uscita`);
  function pulisciUscite() { document.querySelectorAll(".strumento-edificio .uscita").forEach((e) => e.replaceChildren()); if ($("csv-raccolta")) $("csv-raccolta").disabled = true; M.raccolta = null; }
  async function avvia(nome, b) {
    b.disabled = true;
    try {
      if (!M.fresco || !M.ris) await C.ricalcola();
      const box = uscita(nome);
      if (!M.fresco || !M.ris) { box.replaceChildren(h("div", "messaggio attenzione", `Prima servono i dati dell'edificio: ${$("messaggio-energia").textContent || "premi «Calcola»."}`)); return; }
      box.replaceChildren(h("div", "messaggio", "Calcolo…")); await respira();
      M.sezioni = M.sezioni.filter((s) => s.strumento !== nome);
      const d = h("div"), prima = M.sezioni.length, ris = M.ris;
      await STRUMENTI[nome](ris, d);
      if (M.ris !== ris || !M.fresco) { box.replaceChildren(h("div", "messaggio attenzione", "Hai cambiato i dati mentre calcolavo: premi di nuovo.")); M.sezioni = M.sezioni.filter((_, i) => i < prima); return; }
      M.sezioni.slice(prima).forEach((s) => { s.strumento = nome; }); box.replaceChildren(d);
    } catch (e) { console.warn(e); uscita(nome).replaceChildren(h("div", "messaggio errore", "Il calcolo non è riuscito: controlla i dati scritti.")); } finally { b.disabled = false; }
  }
  const avviso = (d, t) => d.appendChild(h("div", "messaggio attenzione", t));

  // ---- taratura
  const CAMPI_NOTI = ["t-inverno", "infiltrazione", "rinnovo", "u-parete", "u-tetto", "u-pavimento", "u-finestra"];
  STRUMENTI.taratura = async (x, d) => {
    const R = reale(x.r, x.b.clima), eta = pct("rendimento", 75), combustibile = sceltoIn("consumo-vettore") !== "calore";
    if (!R || !(R.riscaldamento > 0)) return avviso(d, R ? "Il consumo scritto basta appena per l'acqua calda: controlla il numero o togli la spunta «comprende l'acqua calda»." : "Manca il consumo vero: scrivilo in «Impianto, acqua calda e consumo vero».");
    if (Math.abs(R.rapporto - 1) < 0.05) { d.appendChild(aiuto(`Il consumo vero è ${perc(R.rapporto)} di quello stimato: non c'è niente da correggere. Non vuol dire che ogni dato è giusto.`)); return; }
    const noti = [...CAMPI_NOTI.filter((id) => scritto(id)), ...(C.orarioDa(sceltoIn("orario")) ? ["orario"] : []), ...($("rendimento").value !== $("rendimento").defaultValue ? ["rendimento"] : [])].filter((id) => !M.taratura[id]);
    const vero = (e) => (combustibile ? Math.max(0, (R.calore / eta) * e - R.acs) : R.riscaldamento), scarto = (s) => N.bilancio(x.ed, s.inv, s.us, x.b.clima, x.b.sole).anno.riscaldamento - vero(s.eta);
    const T = await X.taratura(x, eta, scarto, { noti, combustibile }, respira), scrivi = (q, v) => (q.perc ? (q.id === "rendimento" ? perc(v) : `${v >= 1 ? "+" : "−"}${fmt(Math.abs(100 * v - 100))} %`) : `${fmt(v, q.dec)} ${q.u}`);
    const oggi = (q) => (q.perc && q.id !== "rendimento" ? "com'è" : scrivi(q, q.base)), usa = (testo, campi) => { const b = h("button", "bottone secondario piccolo", testo); b.type = "button"; b.addEventListener("click", async () => { C.tara(campi); await C.ricalcola(); await avvia("taratura", document.querySelector("[data-strumento=taratura]")); }); return b; };
    d.appendChild(aiuto(`La stima è ${T.scarto > 0 ? "più alta" : "più bassa"} del consumo vero di ${fmt(Math.abs(T.scarto))} kWh di calore all'anno (${perc(Math.abs(T.scarto) / R.riscaldamento)}).`));
    sezione(d, "Che cosa può spiegare la differenza", [["Dato"], ["Oggi", 1], ["Servirebbe", 1], ["Spiega", 1], [""]], T.righe.sort((a, b) => b.copre - a.copre).map((q) => ({ celle: [q.noto ? `${q.nome} (scritto da te)` : q.nome, oggi(q), q.copre > 0.01 ? scrivi(q, q.valore) : "—", q.copre > 0.01 ? perc(Math.min(1, q.copre)) : "—", q.copre > 0.01 ? usa("Usa", q.campi(q.valore)) : ""] })),
      "Ogni riga cambia un dato solo, entro limiti plausibili scelti da EuGEnio: 2 gradi, 4 ore, metà dell'aria in più o in meno, 20 % sulle trasmittanze, 10 punti sul rendimento. Più spiegazioni danno lo stesso totale: il conto non sa quale sia quella vera. Controlla prima quello che puoi misurare. Contano anche superficie riscaldata, alloggi vuoti e inverno diverso dalla media.");
    if (T.insieme && T.insieme.copre > 0.01) {
      const campi = Object.assign({}, ...incertiFinali(x, eta, { noti, combustibile }, T.insieme.valori)), p = h("div", "riga-campi"); p.appendChild(usa("Usa la combinazione", campi));
      const t = `Un po' per ciascuno: ${T.insieme.righe.map((q) => `${q.nome.toLowerCase()} ${scrivi(q, q.valore)}`).join("; ")}. Insieme spiegano ${perc(Math.min(1, T.insieme.copre))} della differenza. Cambiano solo i dati che non hai scritto tu.`;
      d.append(aiuto(t), p); M.sezioni[M.sezioni.length - 1].testi.push(t);
    }
    if (!T.righe.some((q) => q.basta) && !(T.insieme && T.insieme.copre > 0.9)) avviso(d, "Con correzioni plausibili la differenza non si chiude: controlla unità di misura, superficie, piani riscaldati ed epoca.");
    mostraAnnulla(d);
  };
  // campi da scrivere per la combinazione: ogni variabile parte dallo stato già cambiato dalle precedenti
  const incertiFinali = (x, eta, opz, valori) => Object.entries(valori).map(([id, v]) => X.incerti(x, eta, opz).find((q) => q.id === id).campi(v));
  function mostraAnnulla(d = uscita("taratura")) {
    const t = C.testoTaratura(); if (!t || !d) return;
    const b = h("button", "bottone secondario", "Annulla la taratura"); b.type = "button"; b.addEventListener("click", async () => { C.annullaTaratura(); await C.ricalcola(); });
    d.append(aiuto(t), b);
  }

  // ---- ordine
  STRUMENTI.ordine = async (x, d) => {
    const L = lavori(x).map((s) => ({ ...s, costo: num(`costo-${s.id}`) })), k = fattore(reale(x.r, x.b.clima)), eta = pct("rendimento", 75), prezzo = num("prezzo-gas"), calore = (i) => prova(x, i).anno.riscaldamento, max = num("costo-massimo");
    const O = await X.ordine(L, calore, respira), con = L.some((s) => s.costo > 0);
    sezione(d, "In che ordine", [["Passo"], ["Calore in meno kWh/anno", 1], ["In tutto", 1, 1], ...(con ? [["Spesa €", 1], ["kWh per 1.000 €", 1]] : []), ...(con && prezzo ? [["Anni per rientrare", 1]] : [])],
      O.passi.map((p, i) => { const e = N.gasDaCalore(p.risparmio * k, eta) * (prezzo || 0); return { celle: [`${i + 1}. ${p.nome}`, fmt(p.risparmio * k), perc(O.q0 ? p.cumulato / O.q0 : 0), ...(con ? [p.costo > 0 ? fmt(p.costo) : "—", p.costo > 0 ? fmt(1000 * p.risparmio * k / p.costo) : "—"] : []), ...(con && prezzo ? [p.costo > 0 && e > 0 ? fmt(p.costo / e) : "—"] : [])] }; }),
      `${O.euro ? "Prima quello che fa risparmiare più calore per ogni euro." : `Prima quello che fa risparmiare più calore${con ? ": per ordinarli per euro serve la spesa di tutti gli interventi" : ""}.`} Ogni riga conta il risparmio in più rispetto ai passi già fatti. ${testoFattore(k)}${con && prezzo ? "Gli anni per rientrare sono a prezzo fermo, senza incentivi e manutenzione." : ""}`);
    if (!con) d.appendChild(aiuto("Scrivi la spesa di ogni intervento per vedere la resa per euro."));
    if (max > 0 && con) {
      const c = await X.combinazione(L, calore, max, respira), t = c ? `Con ${fmt(max)} € la combinazione che fa risparmiare di più è: ${c.nomi.join(", ").toLowerCase()}. Spesa ${fmt(c.costo)} €, ${fmt((O.q0 - c.calore) * k)} kWh in meno all'anno (${perc(1 - c.calore / O.q0)}).` : `Con ${fmt(max)} € non si paga nessuno degli interventi con una spesa scritta.`;
      d.appendChild(h("div", "messaggio", t)); M.sezioni[M.sezioni.length - 1].testi.push(t);
    }
  };

  // ---- spessori
  function linee(dest, mis, { serie, nome, x, y }) {
    const W = mis && mis.riquadro ? mis.larghezza : Math.max(300, Math.min(760, (mis && mis.larghezza) || 560)), H = mis && mis.riquadro ? mis.altezza : 250, sv = A.svgEl, sx = 46, dx = 84, su = 24, gi = 34;
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest), xm = Math.max(...serie.flatMap((s) => s.punti.map((p) => p[0]))), vm = Math.max(1, ...serie.flatMap((s) => s.punti.map((p) => p[1]))), passo = [1, 2, 5, 10, 20].find((k) => vm / k <= 5) || 25, cima = Math.ceil(vm / passo) * passo;
    const X1 = (v) => sx + (W - sx - dx) * v / xm, Y1 = (v) => su + (H - su - gi) * (1 - v / cima), scritta = (a, b, t, anc = "middle", fill = "var(--tenue)") => { const e = sv("text", { x: a, y: b, "text-anchor": anc, "font-size": 12, fill }, svg); e.textContent = t; };
    for (let v = 0; v <= cima; v += passo) { sv("line", { x1: sx, x2: W - dx, y1: Y1(v), y2: Y1(v), stroke: v ? "var(--linea)" : "var(--bordo)" }, svg); scritta(sx - 6, Y1(v) + 4, fmt(v), "end"); }
    for (let v = 0; v <= xm; v += 5) scritta(X1(v), H - gi + 18, fmt(v));
    scritta(4, 12, y, "start"); scritta(X1(xm / 2), H - 2, x);
    const fine = serie.map((s) => ({ s, y: Y1(s.punti[s.punti.length - 1][1]) })).sort((a, b) => a.y - b.y); fine.forEach((f, i) => { if (i && f.y < fine[i - 1].y + 15) f.y = fine[i - 1].y + 15; });
    for (const { s, y: yy } of fine) {
      sv("polyline", { points: s.punti.map((p) => `${X1(p[0]).toFixed(1)},${Y1(p[1]).toFixed(1)}`).join(" "), fill: "none", stroke: s.colore, "stroke-width": 2.4, ...(s.tratto ? { "stroke-dasharray": s.tratto } : {}) }, svg);
      if (s.segno) { const c = sv("circle", { cx: X1(s.segno[0]), cy: Y1(s.segno[1]), r: 5, fill: s.colore, stroke: "var(--foglio)", "stroke-width": 2 }, svg); sv("title", {}, c).textContent = `${s.nome}: ${fmt(s.segno[0])} cm`; }
      scritta(X1(xm) + 6, yy + 4, s.nome, "start", "currentColor");
    }
  }
  STRUMENTI.spessori = async (x, d) => {
    const l = lambda(), p = posa(), parti = [["parete", "Pareti", "var(--serie-1)", null, cmPareti()], ["tetto", x.ed.sopra !== "riscaldato" ? "Solaio" : "Tetto", "var(--serie-2)", "8 4", val("sc-tetto", 16)], ["pavimento", "Pavimento", "var(--serie-3)", "3 3", val("sc-pavimento", 8)]], q0 = x.r.anno.riscaldamento, curve = [];
    for (const [id, nome, colore, tratto, cm] of parti) { await respira(); const max = id === "parete" && p === "intercapedine" ? Math.max(2, 2 * Math.floor(val("sc-cavita", 8) / 2)) : 30, lav = (c) => ({ [id]: { cm: c, lambda: l, ...(id === "parete" ? { posa: p } : {}) } }), c = X.curva((v) => (v ? prova(x, lav(v)).anno.riscaldamento : q0), max), b = X.basta(c); curve.push({ id, nome, colore, tratto, c, b, cm, max }); }
    const g = h("div", "grafico"); d.appendChild(g); const perq = (v) => 100 * (1 - v / q0);
    A.G.registra(g, (dest, mis) => linee(dest, mis, { nome: "Risparmio di calore secondo lo spessore dell'isolante", x: "centimetri di isolante", y: "risparmio %", serie: curve.map((s) => ({ nome: s.nome, colore: s.colore, tratto: s.tratto, punti: s.c.map((y) => [y.cm, perq(y.kwh)]), segno: [s.b, perq(s.c.find((y) => y.cm === s.b).kwh)] })) }), { titolo: "Risparmio secondo lo spessore", adatta: true });
    const a = (s, cm) => { const y = s.c.find((q) => q.cm === cm); return y ? perc(1 - y.kwh / q0, 1) : "—"; };
    sezione(d, "Risparmio secondo lo spessore", [["Dove"], ["4 cm", 1], ["8 cm", 1], ["12 cm", 1], ["20 cm", 1], ["30 cm", 1, 1], ["Oltre, poco", 1]], curve.map((s) => ({ celle: [s.nome, ...[4, 8, 12, 20, 30].map((v) => a(s, v)), 1 - s.c[s.c.length - 1].kwh / q0 < 0.03 ? "rende poco" : s.b >= s.max ? "—" : `${fmt(s.b)} cm`] })),
      `Isolante con λ ${fmt(l, 3)} W/mK. Il pallino e l'ultima colonna segnano lo spessore oltre il quale un centimetro in più toglie meno dello 0,25 % del calore di oggi: è una scelta di EuGEnio. Leggi e incentivi possono chiedere di più.`);
    const G = window.EUGENIO_GLASER, s = curve[0], U0 = x.inv.U.parete, ob = N.U_dopo(U0, { cm: Math.max(1, s.cm), lambda: l, posa: p }), Ub = p === "intercapedine" ? 1 / Math.max(N.RSI + N.RSE, 1 / U0 - N.R_ARIA) : U0, mat = G.MATERIALI.slice(8, 14);
    sezione(d, `Quale isolante per le pareti: spessori che danno la stessa U (${fmt(ob, 2)} W/m²K)`, [["Isolante"], ["λ W/mK", 1], ["Spessore cm", 1], ["Con " + fmt(s.cm) + " cm, U", 1]], [...mat].sort((m, n) => m.lambda - n.lambda).map((m) => ({ celle: [m.nome, fmt(m.lambda, 3), fmt(X.cmPer(Ub, ob, m.lambda), 1), fmt(N.U_dopo(U0, { cm: s.cm, lambda: m.lambda, posa: p }), 2)] })),
      "λ tipici scelti da EuGEnio, gli stessi della verifica di Glaser: nella scheda del prodotto cerca il λ dichiarato. Contano anche fuoco, umidità, estate e prezzo.");
    if (l < 0.018) avviso(d, `λ ${fmt(l, 3)} W/mK è più basso di quello degli isolanti comuni: chiedi la prova di laboratorio del pannello intero.`);
  };

  // ---- posa
  STRUMENTI.posa = async (x, d) => {
    const q0 = x.r.anno.riscaldamento, k = fattore(reale(x.r, x.b.clima)), cm = val("sc-cappotto", 12), l = lambda(), cav = val("sc-cavita", 8), Ap = somma(x.ed.superfici, "opaca"), persa = X.superficiePersa(Ap, C.interpiano(), cm), righe = [];
    for (const [p, nome] of [["esterno", "Da fuori (cappotto)"], ["interno", "Da dentro"], ["intercapedine", "Nell'intercapedine"]]) {
      await respira(); const c = p === "intercapedine" ? Math.min(cm, cav) : cm;
      if (!(c > 0)) { righe.push({ celle: [nome, "—", "—", "—", "—", "—"] }); continue; }
      const i = conPonti(x, { parete: { cm: c, lambda: l, posa: p } }), y = N.applica(x.inv, x.us, i, x.ed), b = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole);
      righe.push({ celle: [`${nome}, ${fmt(c)} cm`, fmt(y.inv.U.parete, 2), fmt(N.pontiWK(x.ed, y.inv)), fmt(b.perM2.riscaldamento * k), perc(1 - b.anno.riscaldamento / q0), p === "interno" ? `${fmt(persa, 1)} m² (${perc(persa / x.ed.netta, 1)})` : "—"] });
    }
    sezione(d, "Tre modi di isolare le pareti", [["Dove"], ["U pareti", 1, 1], ["Ponti termici W/K", 1, 1], ["kWh/m² anno", 1], ["Risparmio", 1], ["Superficie persa", 1]], righe,
      `${testoFattore(k)}Ponti termici: ${window.EUGENIO_PONTI && window.EUGENIO_PONTI.inUso() ? "rifatti a metri per ogni posizione" : "il cappotto ne toglie metà, l'intercapedine un quinto, l'isolante interno niente"}. Da dentro la casa si scalda e si raffredda prima, perché il muro resta fuori. Superficie persa con una lastra di ${fmt(X.LASTRA_CM, 1)} cm.`);
    avviso(d, "Da dentro e nell'intercapedine il muro resta più freddo: prima dei lavori fai la verifica di Glaser."); const a = h("p", "aiuto"), c = h("a", null, "Apri la verifica di Glaser"); c.href = "aria-glaser.html"; a.appendChild(c); d.appendChild(a);
  };

  // ---- muffa
  STRUMENTI.muffa = async (x, d) => {
    const K = window.EUGENIO_CONDENSA, P = window.EUGENIO_PSICRO, B = window.EUGENIO_PONTI, cl = x.b.clima, ti = x.us.inverno, ur = val("muffa-ur", 50), t = x.r.te, mesi = Array.from({ length: 12 }, () => [0, 0, 0, 0]);
    for (let i = 0; i < t.length; i++) { const m = mesi[x.r.cal.mese[i]]; m[0] += t[i]; m[1]++; if (cl.ur && Number.isFinite(cl.ur[i])) { m[2] += cl.ur[i]; m[3]++; } }
    const medie = mesi.map((m) => m[0] / Math.max(1, m[1])), freddo = medie.indexOf(Math.min(...medie)), te = medie[freddo], urEst = mesi[freddo][3] ? mesi[freddo][2] / mesi[freddo][3] : null, NOMI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
    const L = lavori(x), tutto = N.applica(x.inv, x.us, X.unisciLavori(L.filter((s) => ["parete", "tetto"].includes(s.id))), x.ed).inv, zona = C.zonaClimatica(), iso = sceltoIn("ponti-isolamento") || B.automatico(x.inv.U.parete), cm = cmPareti();
    const s0 = { isolamento: iso, U: x.inv.U.parete, Utetto: x.inv.U.tetto, zona, risvolto: C.acceso("ponti-risvolto"), sotto: x.ed.sotto }, s1 = cm > 0 ? { ...s0, isolamento: posa(), U: tutto.U.parete, Utetto: tutto.U.tetto, risvolto: true } : { ...s0, Utetto: tutto.U.tetto };
    const f = (k, s) => (k === "parete" ? K.fRsiDaU(s.U, 0.13) : B.nodo(k, s).f), sup = (v, u = ur) => K.superficie({ ti, ur: u, te, f: v }), giudizio = { tranquillo: "", muffa: ": rischio muffa", condensa: ": condensa" }, scrivi = (y) => `${fmt(y.tsup, 1)} °C, ${fmt(Math.min(100, y.urSup))} %${giudizio[y.esito]}`;
    const righe = [["parete", "Parete libera"], ["angolo", "Angolo sporgente"], ["solaio", "Bordo dei solai"], ["tetto", "Angolo con il tetto"], ["spalla", "Bordo delle finestre"]].map(([k, nome]) => { const a = sup(f(k, s0)), b = sup(f(k, s1)); return { a, b, celle: [nome, scrivi(a), scrivi(b)] }; });
    const male = righe.filter((y) => y.a.esito !== "tranquillo").length, resta = righe.filter((y) => y.b.esito !== "tranquillo").length;
    d.appendChild(h("div", `messaggio ${resta ? "attenzione" : male ? "" : "successo"}`, resta ? `Con ${fmt(ur)} % di umidità in casa resta un rischio in ${resta} ${resta === 1 ? "punto" : "punti"} su ${righe.length} anche dopo i lavori su pareti e tetto.` : male ? `Oggi c'è un rischio in ${male} ${male === 1 ? "punto" : "punti"} su ${righe.length}; dopo i lavori no.` : `Con ${fmt(ur)} % di umidità in casa le superfici restano tranquille.`));
    sezione(d, "Muffa: superficie interna nel mese più freddo", [["Dove"], ["Oggi", 1], ["Dopo i lavori", 1]], righe.map(({ celle }) => ({ celle })),
      `Temperatura e umidità sulla superficie. Media di ${NOMI[freddo]}: ${fmt(te, 1)} °C fuori, ${fmt(ti, 1)} °C e ${fmt(ur)} % dentro. La muffa può crescere quando l'umidità sulla superficie resta sopra l'80 %. Angoli e bordi vengono da nodi tipici calcolati da EuGEnio: il tuo può essere diverso.${cm > 0 ? ` Dopo: pareti con ${fmt(cm)} cm (${B.ISOLAMENTO[posa()]}) e isolante fino al telaio delle finestre.` : ""}`);
    const p = x.us.parti ? x.us.parti[0].uso : x.us, media = (inf) => inf + p.rinnovo * (p.orario[1] - p.orario[0]) / 24 * p.giorni / 7, n0 = media(x.inv.infiltrazione), n1 = media(Math.min(x.inv.infiltrazione, 0.1));
    if (urEst && n1 < n0 - 0.02) { const u = X.umiditaDopo({ ti, ur, te, urEst, nPrima: n0, nDopo: n1 }, P), y = sup(f("angolo", s0), u), tx = `Se cambi solo le finestre entra meno aria: da ${fmt(n0, 2)} a ${fmt(n1, 2)} volumi all'ora. A parità di vapore prodotto l'umidità in casa salirebbe da ${fmt(ur)} a ${fmt(u)} %, e nell'angolo ${y.esito === "tranquillo" ? "resterebbe tranquillo" : "ci sarebbe rischio"}. Arieggia di più o prevedi una ventilazione.`; d.appendChild(aiuto(tx)); M.sezioni[M.sezioni.length - 1].testi.push(tx); }
    const a = h("p", "aiuto"), c1 = h("a", null, "Condensa e muffa"), c2 = h("a", null, "verifica di Glaser"); c1.href = `aria-condensa.html?ti=${ti}&ur=${ur}&u=${x.inv.U.parete.toFixed(2)}&te=${te.toFixed(1)}`; c2.href = "aria-glaser.html"; a.append("Per andare a fondo: ", c1, " con questi dati, e la ", c2, " per la condensa dentro il muro."); d.appendChild(a);
  };

  // ---- piani e distacco
  const NOMI_PIANO = { terra: "Piano più basso", intermedio: "Piano in mezzo", ultimo: "Ultimo piano", unico: "Piano unico" };
  STRUMENTI.piani = async (x, d) => {
    const tot = Math.round(((st.superfici || {}).piani_fuori_terra || {}).valore || 1), n = Math.max(1, tot - Math.round(x.ed.pianiFreddi || 0)), k = fattore(reale(x.r, x.b.clima)), cal = {}, righe = [], netta = x.ed.netta / n, us = X.usoQuota(x.us, 1 / n);
    for (const [t, quanti] of X.gruppi(n)) { await respira(); const y = X.piano(x.ed, x.inv, n, t), r = N.bilancio(y.ed, y.inv, us, x.b.clima, x.b.sole); cal[t] = r.anno.riscaldamento; righe.push({ t, quanti, r }); }
    const rif = cal.intermedio || Math.min(...Object.values(cal)), sommaPiani = righe.reduce((a, y) => a + y.quanti * y.r.anno.riscaldamento, 0);
    sezione(d, "Calore per piano", [["Piano"], ["Quanti", 1], ["kWh/m² anno", 1], ["Rispetto al minimo", 1], ["Potenza kW", 1]], righe.map((y) => ({ celle: [NOMI_PIANO[y.t], fmt(y.quanti), fmt(y.r.anno.riscaldamento * k / netta), `× ${fmt(y.r.anno.riscaldamento / Math.max(1e-9, rif), 1)}`, fmt(y.r.regime, 1)] })),
      `${testoFattore(k)}Piani uguali di ${fmt(netta)} m², tutti alla stessa temperatura: fra un piano e l'altro non passa calore. Insieme fanno ${fmt(sommaPiani * k)} kWh. Un alloggio d'angolo o esposto a nord consuma di più della media del suo piano.`);
    const dove = sceltoIn("dist-piano"); if (!dove) return;
    if (n < 2) return avviso(d, "Con un solo piano riscaldato il distacco per piano non si può stimare.");
    const t = cal[dove] === undefined ? "ultimo" : dove, q = Math.min(1, pct("dist-quota", 50)), T = val("dist-t", 18), eta = pct("rendimento", 75), etaDopo = scritto("dist-eta") ? pct("dist-eta", 75) : eta, solai = t === "intermedio" ? 2 : 1, pianta = x.ed.pavimento, H = val("dist-u", 1.5) * pianta * solai;
    const y = X.piano(x.ed, x.inv, n, t), dist = (T1, spento) => N.bilancio({ ...y.ed, vicini: { H, T: x.us.inverno } }, y.inv, { ...X.mutaUso(us, (u) => ({ inverno: T1, attenuata: Math.min(u.attenuata, T1) })), riscalda: !spento }, x.b.clima, x.b.sole);
    const a = dist(T, false), z = dist(T, true), vicini = Math.max(0, a.anno.vicini), D = X.distacco({ calori: cal, n, tipo: t, quota: q, daiVicini: vicini * q, fissa: pct("dist-fissa", 30), etaPrima: eta, etaDopo }), prezzo = num("prezzo-gas");
    const freddi = X.minimaInCasa(z, x.us), v = (c) => { const s = c * k / N.GAS_PCI; return prezzo ? `${fmt(s * prezzo)} €` : `${fmt(s)} Smc`; };
    sezione(d, "Se un alloggio si stacca", [["Voce"], ["Oggi", 1], ["Dopo", 1]], [
      { celle: ["Gas dell'impianto comune", v(D.prima), v(D.dopo)] }, { celle: ["Pagano gli altri", v(D.restoPrima), v(D.restoDopo)] }, { celle: ["Paga all'impianto chi si stacca", v(D.suoPrima), v(D.suoDopo)] },
      { celle: ["Calore che serve all'alloggio (kWh)", fmt(D.suo * k), fmt(a.anno.riscaldamento * q * k)] }, { celle: ["Calore che gli arriva dai vicini (kWh)", "—", fmt(vicini * q * k)] }],
      `Alloggio di ${fmt(netta * q)} m², ${NOMI_PIANO[t].toLowerCase()}, tenuto a ${fmt(T, 1)} °C con un suo impianto. Gli altri pagano di più se il rendimento dell'impianto comune scende sotto ${perc(D.pareggio)}. ${freddi === null ? "" : `Se l'alloggio spegnesse tutto, nelle ore più fredde i vicini lo terrebbero intorno a ${fmt(freddi, 0)} °C. `}Quota fissa divisa per superficie. Restano fuori manutenzione, contatori e il nuovo impianto di chi si stacca. Serve la relazione di un tecnico.`);
  };

  // ---- sole e ombra
  STRUMENTI.lati = async (x, d) => {
    const k = fattore(reale(x.r, x.b.clima)), f = (sole) => { const y = X.meta(x.ed, x.inv, sole), us = X.usoQuota(x.us, 0.5), r = N.bilancio(y.ed, y.inv, us, x.b.clima, x.b.sole), libero = N.bilancio(y.ed, y.inv, { ...us, raffresca: false }, x.b.clima, x.b.sole); return { r, libero }; }, s = f(true); await respira(); const o = f(false);
    const R = s.r.cal, caldo = (() => { let c = 0, m = 0; for (let i = 0; i < R.mese.length; i++) if ((R.mese[i] < 3 || R.mese[i] > 9) && R.ora[i] >= 12 && R.ora[i] < 17) { const q = s.r.ti[i] - o.r.ti[i]; if (q > 1) c++; m = Math.max(m, q); } return { c, m }; })();
    const riga = (nome, y) => ({ celle: [nome, fmt(y.r.perM2.riscaldamento * k), fmt(y.r.regime, 1), fmt(y.libero.oltre)] });
    sezione(d, "Lato al sole e lato all'ombra", [["Metà"], ["kWh/m² anno", 1], ["Potenza kW", 1], ["Ore troppo calde d'estate", 1]], [riga("Al sole (sud-est, sud, sud-ovest)", s), riga("All'ombra (nord-est, nord, nord-ovest)", o)],
      `${testoFattore(k)}Est e ovest sono divisi fra le due metà; ogni metà ha mezza superficie e mezzo tetto. Da ottobre a marzo, nel pomeriggio, il lato al sole è più caldo di almeno un grado per ${fmt(caldo.c)} ore (al massimo ${fmt(caldo.m, 1)} °C). ${caldo.c > 150 ? "Un solo termostato serve male tutti e due: valvole o zone separate aiutano." : "Le due metà si somigliano."} Senza condizionatore, le ore troppo calde sono quelle sopra la temperatura estiva scritta.`);
  };

  // ---- lavorazioni
  STRUMENTI.lavorazioni = async (x, d) => {
    if (!x.us.processo) return avviso(d, "Scrivi la portata in «Temperature, orari e aria», al campo «Aria estratta da cappe e lavorazioni».");
    const k = fattore(reale(x.r, x.b.clima)), eta = pct("rendimento", 75), prezzo = num("prezzo-gas"), rec = pct("pro-recupero", 60), p = x.us.processo, b = (processo) => N.bilancio(x.ed, x.inv, { ...x.us, processo }, x.b.clima, x.b.sole), senza = b(null), con = b({ ...p, recupero: rec }), q0 = senza.anno.riscaldamento;
    const riga = (nome, v) => { const g = N.gasDaCalore(v * k, eta); return { celle: [nome, fmt(v * k), fmt(g), ...(prezzo ? [fmt(g * prezzo)] : [])] }; };
    sezione(d, "Quanto costa l'aria delle lavorazioni", [["Voce"], ["Calore kWh/anno", 1], ["Gas Smc/anno", 1], ...(prezzo ? [["€/anno", 1]] : [])], [riga("Calore in più per quest'aria", x.r.anno.riscaldamento - q0), riga(`Con un recupero del ${fmt(100 * rec)} %`, con.anno.riscaldamento - q0), riga("Risparmio del recupero", x.r.anno.riscaldamento - con.anno.riscaldamento)],
      `${testoFattore(k)}${fmt(p.portata)} m³/h dalle ${p.orario.join(" alle ")}, ${p.giorni} giorni alla settimana. Nel freddo di progetto quest'aria chiede ${fmt(N.RHO_C * p.portata * Math.max(0, x.us.inverno - x.r.tProgetto) / 1000, 1)} kW. Con aria sporca, unta o corrosiva il recupero va scelto apposta; l'elettricità dei ventilatori non è contata.`);
    const a = h("p", "aiuto"), c = h("a", null, "Recuperatori di calore"); c.href = "aria-recuperatori.html"; a.append("Per scegliere la macchina: ", c, "."); d.appendChild(a);
  };

  // ---- nicchie
  STRUMENTI.nicchie = async (x, d) => {
    const n = val("nic-n", 0), area = n * val("nic-area", 1), U = x.inv.U.parete, Un = scritto("nic-u") ? num("nic-u") : X.uNicchia(U), cm = val("nic-cm", 3), Ui = N.conIsolante(Un, cm, lambda()), k = fattore(reale(x.r, x.b.clima)), eta = pct("rendimento", 75), prezzo = num("prezzo-gas");
    if (!(area > 0)) return avviso(d, "Scrivi quante nicchie ci sono.");
    // la differenza di U sulle nicchie si aggiunge come una dispersione in W/K, senza sole
    const base = N.pontiWK(x.ed, x.inv), f = (u) => N.bilancio(x.ed, { ...x.inv, pontiWK: Math.max(0, base + area * (u - U)) }, x.us, x.b.clima, x.b.sole).anno.riscaldamento, a = f(Un), b = f(Ui), g = N.gasDaCalore((a - b) * k, eta);
    sezione(d, "Nicchie sotto le finestre", [["Voce"], ["U W/m²K", 1], ["Calore kWh/anno", 1]], [{ celle: ["Muro normale", fmt(U, 2), "—"] }, { celle: ["In più per le nicchie di oggi", fmt(Un, 2), fmt((a - x.r.anno.riscaldamento) * k)] }, { celle: [`Risparmio con ${fmt(cm)} cm di isolante`, fmt(Ui, 2), fmt((a - b) * k)] }],
      `${testoFattore(k)}${fmt(area, 1)} m² in tutto. Il risparmio vale ${fmt(g)} Smc di gas all'anno${prezzo ? ` (${fmt(g * prezzo)} €)` : ""}. ${scritto("nic-u") ? "" : "U stimata con metà della resistenza del muro. "}Il radiatore scalda il muro dietro di sé: la perdita vera è un po' più alta. Le nicchie non sono comprese nei risultati in alto.`);
  };

  // ---- quote
  STRUMENTI.quote = async (x, d) => {
    const spesa = num("quo-spesa"); if (!(spesa > 0)) return avviso(d, "Scrivi la spesa di una stagione.");
    const fissa = Math.min(1, pct("quo-fissa", 30)), Q = X.quotaFissa({ spesa, fissa, calo: Math.min(0.95, pct("quo-calo", 30)), appartamenti: Math.max(1, Math.round(val("quo-n", 10))) }), nome = { 0.3: "Chi usa poco (30 % della media)", 1: "Nella media", 2: "Chi usa il doppio" };
    sezione(d, "Quota fissa e quota a consumo", [["Appartamento"], ["Prima €", 1], ["Dopo, fissa in % €", 1], ["Dopo, fissa in euro €", 1]], Q.righe.map((r) => ({ celle: [nome[r.k], fmt(r.prima), fmt(r.percento), fmt(r.importo)] })),
      `La spesa scende da ${fmt(spesa)} a ${fmt(Q.dopo)} €. Le perdite restano quelle di prima: erano ${perc(fissa)} del totale, diventano ${perc(Q.fissaVera)}. Con la percentuale ferma una parte delle perdite la paga chi usa di più; con l'importo fermo pesa di più su chi usa poco. Ipotesi: le perdite all'inizio sono uguali alla quota fissa.`);
  };

  // ---- raccolta dati
  STRUMENTI.raccolta = async (x, d) => {
    const s = st.superfici || {}, e = C.epoche(), v = (id) => (scritto(id) ? M.taratura[id] ? "da taratura" : "scritto da te" : "stimato"), sup = (k) => (!s[k] ? "manca" : s[k].fonte === "stima" ? "stimato" : "scritto da te"), R = reale(x.r, x.b.clima), L = [], g = st.geometria;
    const p = (voce, valore, stato, chi) => L.push({ voce, valore, stato, chi }), testo = (id) => ($(id) && $(id).selectedIndex > 0 ? $(id).selectedOptions[0].textContent : null);
    p("Uso", C.usoScelto(), sceltoIn("uso") ? "scritto da te" : "stimato", "proprietario"); p("Epoca di costruzione", C.epocaScelta().nome, M.scritta ? "scritto da te" : "stimato", "atti, catasto"); p("Superficie netta riscaldata (m²)", fmt(x.ed.netta), sup("superficie_netta"), "planimetrie, APE"); p("Piani fuori terra", s.piani_fuori_terra ? fmt(s.piani_fuori_terra.valore) : "", sup("piani_fuori_terra"), "sopralluogo");
    p("Volume lordo (m³)", fmt(g.volume_lordo), "misurato sulla sagoma", "rilievo"); p("Volume d'aria (m³)", fmt(x.ed.volume), v("volume-aria"), "planimetrie, altezze interne"); p("Superficie disperdente (m²)", fmt(g.superficie_disperdente), "misurato sulla sagoma", "rilievo"); p("Finestre (m²)", fmt(somma(x.ed.superfici, "vetrata")), Object.keys(M.quote).length ? "scritto da te" : "stimato", "rilievo, abaco dei serramenti");
    for (const [id, nome, k, ep] of [["u-parete", "U pareti (W/m²K)", "parete", "muri"], ["u-tetto", "U tetto o ultimo solaio (W/m²K)", "tetto", "tetto"], ["u-pavimento", "U pavimento (W/m²K)", "pavimento", "muri"], ["u-finestra", "U finestre (W/m²K)", "finestra", "finestre"]]) p(nome, `${fmt(x.inv.U[k], 2)}${scritto(id) ? "" : `, tipica ${e[ep].nome}`}`, v(id), k === "finestra" ? "schede dei serramenti" : "stratigrafie, termoflussimetro");
    p("Ponti termici (W/K)", fmt(x.r.H.ponti), window.EUGENIO_PONTI && window.EUGENIO_PONTI.inUso() ? "misurato sulla sagoma" : scritto("ponti-wk") ? v("ponti-wk") : "stimato", "disegni dei nodi, termografia"); p("Sopra l'ultimo piano", testo("sopra") || "contato come riscaldato", testo("sopra") ? "scritto da te" : "stimato", "sopralluogo"); p("Sotto il piano più basso", testo("sotto") || "terreno", testo("sotto") ? "scritto da te" : "stimato", "sopralluogo");
    p("Spifferi (volumi/ora)", fmt(x.inv.infiltrazione, 2), v("infiltrazione"), "prova di tenuta all'aria"); p("Aria di rinnovo (volumi/ora)", fmt(x.us.rinnovo, 2), v("rinnovo"), "progetto della ventilazione"); p("Temperatura d'inverno (°C)", fmt(x.us.inverno, 1), v("t-inverno"), "termometri in casa"); p("Ore e giorni d'uso", `${x.us.orario.join("–")}, ${x.us.giorni} giorni`, M.taratura.orario ? "da taratura" : C.orarioDa(sceltoIn("orario")) ? "scritto da te" : "stimato", "gestore, centralina"); p("Persone, luci e apparecchi (W/m²)", fmt(x.us.apporti, 1), v("apporti"), "inventario");
    p("Rendimento dell'impianto (%)", fmt(val("rendimento", 75)), M.taratura.rendimento ? "da taratura" : $("rendimento").value !== $("rendimento").defaultValue ? "scritto da te" : "stimato", "libretto d'impianto, prova fumi"); p("Consumo di un anno", R ? `${fmt(num("consumo-reale"))} ${$("consumo-vettore").selectedOptions[0].textContent}` : "", R ? "scritto da te" : "manca", "bollette, letture con le date"); p("Consumi mese per mese", "", "manca", "fornitore, distributore"); p("Prezzo del gas (€/Smc)", num("prezzo-gas") ? fmt(num("prezzo-gas"), 3) : "", num("prezzo-gas") ? "scritto da te" : "manca", "bollette"); p("Prezzo dell'elettricità (€/kWh)", num("prezzo-el") ? fmt(num("prezzo-el"), 3) : "", num("prezzo-el") ? "scritto da te" : "manca", "bollette");
    p("Generatore: tipo, anno, potenza", "", "manca", "libretto d'impianto"); p("Terminali, regolazione e contabilizzazione", "", "manca", "sopralluogo"); p("Consumi elettrici per uso", "", "manca", "contatore, inventario degli apparecchi"); p("Meteo usato", x.b.clima.nome, x.b.clima.sintetico ? "manca" : "dato pubblico", "stazione o archivio");
    const quanti = (t) => L.filter((y) => t.includes(y.stato)).length, buoni = quanti(["scritto da te", "misurato sulla sagoma", "dato pubblico"]), H = x.r.H, tot = Object.values(H).reduce((a, b) => a + b, 0), stima = (["pareti", "tetto", "pavimento", "finestre"].reduce((a, k, i) => a + (scritto(["u-parete", "u-tetto", "u-pavimento", "u-finestra"][i]) ? 0 : H[k]), 0) + (scritto("ponti-wk") ? 0 : H.ponti) + (scritto("infiltrazione") ? 0 : H.infiltrazione) + (scritto("rinnovo") ? 0 : H.rinnovo)) / tot;
    sezione(d, "Raccolta dati per la diagnosi", [["Dato"], ["Valore"], ["Stato"], ["Chi può darlo"]], L.map((y) => ({ celle: [y.voce, y.valore || "—", y.stato, y.chi] })),
      `${fmt(buoni)} dati raccolti, ${fmt(quanti(["stimato", "da taratura"]))} stimati o corretti con la taratura, ${fmt(quanti(["manca"]))} mancanti. Il ${perc(stima)} della dispersione si regge su valori stimati. Non è una diagnosi energetica.`);
    M.raccolta = [["dato", "valore", "stato", "chi_puo_darlo"], ...L.map((y) => [y.voce, y.valore, y.stato, y.chi])]; $("csv-raccolta").disabled = false;
  };
  // celle fra virgolette; un testo che comincia con = + - @ diventerebbe una formula nel foglio di calcolo
  const cella = (t) => `"${String(t).replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`;

  function collega(x) {
    ({ $, fmt, h, A, SP, st } = x);
    document.querySelectorAll("[data-strumento]").forEach((b) => b.addEventListener("click", () => avvia(b.dataset.strumento, b)));
    if ($("csv-raccolta")) $("csv-raccolta").addEventListener("click", () => { if (M.raccolta) SP.scaricaTesto([...M.raccolta.map((r) => r.map(cella).join(";")), "", cella("Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0). Elenco per preparare una diagnosi: non è una diagnosi.")].join("\r\n"), "eugenio-raccolta-dati.csv"); });
    // dati cambiati: le uscite degli strumenti sono vecchie
    document.querySelector("main").addEventListener("input", (e) => { if (e.target.closest("[data-energia]")) pulisciUscite(); });
    C.avvisa((y) => (posa() === "interno" && val("sc-cappotto", 12) > 0 && y.ed ? [{ tipo: "scelta", testo: "Isolare da dentro raffredda il muro: prima dei lavori fai la verifica di Glaser (Trattamento aria)." }] : []));
  }
  C.registra("fabbisogno", { collega, calcola: calcolaFabbisogno });
})();
