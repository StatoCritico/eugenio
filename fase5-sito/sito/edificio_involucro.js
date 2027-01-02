"use strict";
// Edifici › Facciate e tetti. Calcolo e uscite della pagina; dati dell'edificio, sole e tabelle vengono da edificio_pagine.js
// (window.EUGENIO_EDIFICI_COMUNE), da caricare prima. Sopra i calcoli puri (provati con node). Formule in fase5-sito/FORMULE_EDIFICI.md.
(function (radice) {
  const fin = (v) => typeof v === "number" && Number.isFinite(v);
  // riflettanza solare minima delle coperture riflettenti da mettere a confronto nella relazione tecnica
  const RIFLETTANZA = { piano: 0.65, falda: 0.30, fonte: "DM 28/10/2025, Allegato 1, paragrafo 2.3, comma 3", url: "https://prod-energia.regione.fvg.it/export/sites/energia/documents/DM-28-ottobre-2025.pdf" };
  // tetti: [{ area, piana }] → m² piani e inclinati, minimo che li copre tutti, esito con la riflettanza del prodotto
  function verificaRiflettanza(tetti, rho) {
    const a = (p) => tetti.filter((t) => !!t.piana === p).reduce((s, t) => s + t.area, 0), piani = a(true), falde = a(false), va = (m2, min) => (m2 > 0 ? rho + 1e-9 >= min : null);
    return { piani, falde, suPiani: va(piani, RIFLETTANZA.piano), suFalde: va(falde, RIFLETTANZA.falda) };
  }
  // i sette giorni di fila con la media esterna più alta, da mezzanotte a mezzanotte → { da, a } (indici delle ore, a escluso)
  function settimanaCalda(te, ore) {
    let m = -Infinity, da = null;
    for (let i = 0; i + 168 <= te.length; i++) { if (ore[i] !== 0) continue; let s = 0; for (let k = i; k < i + 168; k++) s += te[k]; if (s > m + 1e-6) { m = s; da = i; } }
    return da === null ? null : { da, a: da + 168, media: m / 168 };
  }
  // ore d'uso fuori dalla stagione di riscaldamento: quante sopra ogni soglia, temperatura massima
  function caldo(r, us, N, soglie = [26, 28, 30]) {
    const o = soglie.map(() => 0); let max = -99; const inverno = us.periodo || [[10, 15], [4, 15]];
    for (let i = 0; i < r.ti.length; i++) {
      if (N.nelPeriodo(r.cal.gma[i], inverno) || !(r.cal.giorno[i] < us.giorni && r.cal.ora[i] >= us.orario[0] && r.cal.ora[i] < us.orario[1])) continue;
      max = Math.max(max, r.ti[i]); soglie.forEach((s, k) => { if (r.ti[i] > s + 0.05) o[k]++; });
    }
    return { ore: o, max };
  }
  // temperatura della superficie del tetto (25 W/m²K verso l'aria, 40 W/m² persi verso il cielo), come nel bilancio
  const superficie = (te, sole, alfa, evapora = 0) => te + 0.04 * (alfa * (1 - evapora) * sole - 40);
  // sottotetto in equilibrio fra stanze, falde al sole e aria: temperatura massima e calore che scende nelle stanze da giugno a settembre
  function sottotetto(ed, U, r, sole, alfa, N, evapora = 0) {
    const s = N.versoSopra(ed, U), H = s.Hi + s.Hf + s.Ha; let max = -99, scende = 0;
    for (let i = 0; i < r.ti.length; i++) {
      const m = r.cal.mese[i]; if (m < 5 || m > 8) continue;
      const t = (s.Hi * r.ti[i] + s.Hf * superficie(r.te[i], sole[i], alfa, evapora) + s.Ha * r.te[i]) / H;
      max = Math.max(max, t); scende += s.Hi * Math.max(0, t - r.ti[i]);
    }
    return { max, scende: scende / 1000 };
  }
  const P = { RIFLETTANZA, verificaRiflettanza, settimanaCalda, caldo, superficie, sottotetto };
  radice.EUGENIO_INVOLUCRO = P;
  if (typeof module !== "undefined" && module.exports) module.exports = P;

  const C = radice.EUGENIO_EDIFICI_COMUNE;
  if (!C) return;
  const { N, M, SETT, NOMI_SETT, CO2_EL, num, val, pct, cifra, cifre, sezione, testoSezione, grafico } = C;
  let A, $, h, fmt;                      // api di edificio3d.js e di sole_grafici.js, pronte in collega()
  const collega = (x) => { ({ A, $, h, fmt } = x); };
  const gradi = (v) => `${fmt(v, 1)} °C`, somma = (v) => v.reduce((a, b) => a + b, 0), meno = (v, d = 0) => fmt(v, d).replace(/^-/, "−"), virgola = (v, d = 1) => v.toFixed(d).replace(".", ",");

  // ================================================================== Facciate e tetti
  function calcolaInvolucro(x, box) {
    const clima = x.us.raffresca, eer = Math.max(1, val("eer-freddo", 3)), r = x.r, spento = { ...x.us, raffresca: false }, sole = x.b.sole;
    const bil = (inv, us = x.us, ed = x.ed, s = sole) => N.bilancio(ed, inv, us, x.b.clima, s);
    // a = con l'impianto che c'è, b = senza condizionatore: se non c'è sono la stessa cosa
    const coppia = (inv, us = x.us, ed = x.ed, s = sole) => { const a = bil(inv, us, ed, s); return { a, b: us.raffresca ? bil(inv, { ...us, raffresca: false }, ed, s) : a }; };
    const f = clima ? bil(x.inv, spento) : r, oggi = { nome: "Com'è oggi", a: r, b: f }, cal = (b) => caldo(b, x.us, N);
    const est = somma(SETT.map((k) => r.soleSettori[k].estate)), inverno = somma(SETT.map((k) => r.soleSettori[k].inverno)), c0 = cal(f);
    // ---- con o senza condizionatore: risposte diverse
    if (clima) {
      box.appendChild(cifre(cifra(fmt(r.anno.raffrescamento), "kWh", "di freddo in un anno", `al più ${fmt(r.picco.freddo, 1)} kW, senza l'umidità da togliere`), cifra(fmt(r.anno.raffrescamento / eer), "kWh", "di elettricità per il condizionatore", `con una resa media di ${fmt(eer, 1)}`), cifra(fmt(f.oltre), "ore", `oltre ${fmt(x.us.estate)} °C se lo spegni`, "nelle ore d'uso, fuori dalla stagione di riscaldamento")));
      box.appendChild(h("p", "aiuto", `Il condizionatore c'è: meno sole vuol dire meno elettricità. Il conto lo tiene acceso in tutto l'edificio riscaldato e in tutte le ore d'uso oltre ${fmt(x.us.estate)} °C: se raffreschi solo alcune stanze, il consumo e il risparmio veri sono più bassi.`));
    } else {
      box.appendChild(cifre(cifra(fmt(f.oltre), "ore", `oltre ${fmt(x.us.estate)} °C dentro`, "nelle ore d'uso, fuori dalla stagione di riscaldamento"), cifra(fmt(c0.max, 1), "°C", "la temperatura più alta dentro", "nelle ore d'uso"), cifra(fmt(c0.ore[1]), "ore", "oltre 28 °C", `oltre 30 °C: ${fmt(c0.ore[2])} ore`)));
      box.appendChild(h("p", "aiuto", "Il condizionatore non c'è: tende, vetri e tetti chiari non fanno risparmiare energia d'estate, ma rendono le stanze più fresche. Per questo qui contano le ore e i gradi. I kWh d'inverno possono anche salire, perché entra meno sole."));
    }
    testoSezione("Estate", [clima ? `Condizionatore presente, resa media ${fmt(eer, 1)}: ${fmt(r.anno.raffrescamento)} kWh di freddo, ${fmt(r.anno.raffrescamento / eer)} kWh elettrici, ${fmt(r.anno.raffrescamento / eer * CO2_EL / 1000, 1)} t di CO₂ all'anno.` : "Condizionatore assente: il confronto è sulle ore troppo calde.", `Senza condizionatore: ${fmt(f.oltre)} ore d'uso oltre ${fmt(x.us.estate)} °C, massimo ${gradi(c0.max)}.`]);

    const colonne = (prima) => [[prima], ["Caldo kWh", 1], ...(clima ? [["Freddo kWh", 1, 1], ["Elettricità kWh", 1]] : [["Massimo °C", 1]]), ["Ore troppo calde", 1]];
    const celle = ({ nome, a, b }) => [nome, fmt(a.anno.riscaldamento), ...(clima ? [fmt(a.anno.raffrescamento), fmt(a.anno.raffrescamento / eer)] : [fmt(cal(b).max, 1)]), fmt(b.oltre)];
    const prova = (nome, i) => { const y = N.applica(x.inv, x.us, i, x.ed); return { nome, ...coppia(y.inv, y.uso) }; };

    sezione(box, "Sole che entra dalle finestre", [["Facciate a"], ["Vetrata m²", 1], ["Estate kWh", 1], ["Inverno kWh", 1], ["Sole sulla facciata kWh/m²", 1]], [...SETT.filter((s) => x.ed.superfici[s].lorda > 0.5).map((s) => ({ celle: [NOMI_SETT[s], fmt(x.ed.superfici[s].vetrata), fmt(r.soleSettori[s].estate), fmt(r.soleSettori[s].inverno), fmt(somma([...(sole[s] || [])]) / 1000)] })),
      { classe: "totale", celle: ["totale", fmt(somma(SETT.map((s) => x.ed.superfici[s].vetrata))), fmt(est), fmt(inverno), ""] }], "Estate: da giugno a settembre, con le schermature di oggi. Inverno: da novembre a marzo. Ci sono le ombre dell'edificio, dei vicini, del terreno e quelle che hai scritto sopra le finestre. Di solito il sud dà più sole d'inverno, est e ovest più caldo d'estate: qui decidono le ombre vere.");

    // ---- ombre vicine: con e senza
    if (sole.vetri) {
      const nudo = { nome: "Senza sporti, spalle e tende", ...coppia(x.inv, x.us, x.ed, { ...sole, vetri: null }) }, S = Object.keys(sole.vetri).filter((s) => x.ed.superfici[s].vetrata > 0), mese = r.cal.mese;
      const q = (s, dentro) => { let u = 0, v = 0; for (let i = 0; i < mese.length; i++) if (dentro(mese[i])) { u += sole.vetri[s][i]; v += sole[s][i]; } return v > 0 ? `${fmt(100 * (1 - u / v))} %` : "—"; };
      sezione(box, "Quanto servono sporti, balconi e tende", [["Facciate a"], ["Estate, sole in meno sul vetro", 1], ["Inverno, sole in meno sul vetro", 1], ["Estate, kWh in meno dentro", 1], ["Inverno, kWh in meno dentro", 1]], S.map((s) => { const a = r.soleSettori[s], b = nudo.a.soleSettori[s]; return { celle: [NOMI_SETT[s], q(s, (m) => m >= 5 && m <= 8), q(s, (m) => m >= 10 || m <= 2), fmt(b.estate - a.estate), fmt(b.inverno - a.inverno)] }; }));
      sezione(box, null, colonne("Edificio"), [{ celle: celle({ ...oggi, nome: "Con sporti, spalle e tende" }) }, { celle: celle(nudo) }], "Le schermature di oggi ci sono in tutti e due i casi: quando sono chiuse lo sporto toglie pochi kWh, perché il sole è già fermato.");
    }

    // ---- schermature e vetri
    sezione(box, "Finestre: schermare o cambiare i vetri", colonne("Soluzione"), [oggi, prova("Schermature esterne (passa il 20 % del sole)", { schermo: 0.2 }), prova("Vetri selettivi (g 0,35, U 1,3)", { finestre: { U: 1.3, g: 0.35 } }), prova("Vetri selettivi e schermature esterne", { finestre: { U: 1.3, g: 0.35 }, schermo: 0.2 })].map((t) => ({ celle: celle(t) })),
      "Le schermature si chiudono solo quando il sole è forte e il calore non serve; i vetri selettivi riducono il sole tutto l'anno, anche d'inverno. Le finestre nuove fanno entrare anche meno aria: parte del risparmio d'inverno viene da lì.");
    const sc = (s) => (typeof x.inv.schermo === "object" ? x.inv.schermo[s] : x.inv.schermo), lati = SETT.filter((s) => x.ed.superfici[s].vetrata > 0.5 && sc(s) > 0.3);
    if (lati.length > 1) {
      const t = lati.map((s) => ({ s, ...prova(NOMI_SETT[s], { schermo: { ...Object.fromEntries(SETT.map((k) => [k, sc(k)])), [s]: 0.3 } }) }));
      const utile = (y) => (clima ? r.anno.raffrescamento - y.a.anno.raffrescamento : f.oltre - y.b.oltre); t.sort((u, v) => utile(v) - utile(u));
      sezione(box, "Da quale lato conviene cominciare", [["Tende esterne solo a"], ["Finestre m²", 1], ...(clima ? [["Freddo in meno kWh", 1], ["Elettricità in meno kWh", 1]] : [["Massimo °C", 1]]), ["Ore calde in meno", 1]], t.map((y) => ({ celle: [y.nome, fmt(x.ed.superfici[y.s].vetrata), ...(clima ? [fmt(utile(y)), fmt(utile(y) / eer)] : [fmt(cal(y.b).max, 1)]), fmt(f.oltre - y.b.oltre)] })),
        "Una facciata alla volta, con tende esterne che lasciano passare il 30 % del sole. In cima il lato che rende di più.");
    }

    // ---- settimana più calda
    settimana(x, box, f);
    // ---- tetto
    const T = Object.entries(N.COPERTURE).map(([k, c]) => ({ k, c, ...prova(c.nome + (k === x.inv.copertura ? " – oggi" : ""), { copertura: k }) }));
    sezione(box, "Tetto: scuro, freddo o verde", [...colonne("Copertura"), ["Riflettanza", 1], ["Superficie, massima °C", 1]], T.map((t) => ({ classe: t.k === x.inv.copertura ? "totale" : "", celle: [...celle(t), fmt(1 - t.c.alfa, 2), fmt(t.a.tettoMax)] })),
      `Su ${fmt(x.b.areaT)} m² di tetto. Il tetto freddo toglie calore d'estate ma anche un po' di sole utile d'inverno: più il tetto è isolato, meno conta. Il tetto verde perde quasi metà del calore per evaporazione e aggiunge 0,35 m²K/W. Gli edifici con più piani ne risentono meno.`);
    const tetto = relazioneTetto(x, box, { clima, eer, coppia, prova, oggi, f });
    sottotetti(x, box, { coppia, f, colonne, celle });
    grafico(box, clima ? "Sole dalle finestre e freddo da produrre" : "Sole dalle finestre, mese per mese", { unita: "kWh", serie: [{ nome: "sole dalle finestre", colore: "var(--serie-3)", valori: r.mensile.sole }, ...(clima ? [{ nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] : [])] });
    M.csv = [["orientamento", "lorda_m2", "vetrata_m2", "opaca_m2", "sole_estate_kWh", "sole_inverno_kWh", "schermo_passa"], ...SETT.map((s) => [NOMI_SETT[s], ...["lorda", "vetrata", "opaca"].map((k) => virgola(x.ed.superfici[s][k])), ...["estate", "inverno"].map((k) => r.soleSettori[s][k].toFixed(0)), virgola(sc(s), 2)]),
      [], ["copertura", "riflettanza", "riscaldamento_kWh", "raffrescamento_kWh", "ore_troppo_calde", "superficie_max_C"], ...[...T, tetto].map((t) => [t.c ? t.c.nome : t.nome, virgola(t.c ? 1 - t.c.alfa : t.rho, 2), t.a.anno.riscaldamento.toFixed(0), t.a.anno.raffrescamento.toFixed(0), t.b.oltre, virgola(t.a.tettoMax)]),
      ...(M.settimana ? [[], ["settimana_piu_calda", "ora_solare", "fuori_C", "dentro_C", "dentro_variante_C", "superficie_tetto_C"], ...M.settimana.righe] : [])];
  }

  // ------------------------------------------------------------------ settimana più calda e aperture
  const APERTE = { mai: "finestre chiuse", si: "finestre aperte col fresco", ventilatore: "con un ventilatore che ricambia l'aria" };
  function settimana(x, box, f) {
    const us = { ...x.us, raffresca: false }, ora = APERTE[us.aperture] ? us.aperture : "si", b = { [ora]: f };
    for (const k of Object.keys(APERTE)) if (!b[k]) b[k] = N.bilancio(x.ed, x.inv, { ...us, aperture: k }, x.b.clima, x.b.sole);
    const w = settimanaCalda(f.te, f.cal.ora); M.settimana = null;
    if (!w) return;
    const altra = ora === "ventilatore" ? "mai" : "ventilatore", c = N.COPERTURE[x.inv.copertura] || N.COPERTURE.media, g = (i) => f.cal.gma[i], data = (i) => `${g(i) % 100}/${Math.floor(g(i) / 100)}`;
    const ore = Array.from({ length: 168 }, (_, k) => w.da + k), serie = [["fuori", "var(--serie-2)", ore.map((i) => f.te[i])], ["dentro, oggi", "var(--serie-1)", ore.map((i) => f.ti[i])], [`dentro, ${APERTE[altra]}`, "var(--serie-4)", ore.map((i) => b[altra].ti[i])], ["superficie del tetto", "var(--serie-3)", ore.map((i) => superficie(f.te[i], x.b.sole.tetto ? x.b.sole.tetto[i] : 0, c.alfa, c.evapora))]];
    box.appendChild(h("h3", null, "La settimana più calda, senza condizionatore"));
    const d = h("div", "grafico"), titolo = `Settimana più calda, dal ${data(w.da)} al ${data(w.a - 1)}`; box.appendChild(d);
    A.G.registra(d, (dest, mis) => linee(dest, mis, serie, ore.map((i) => `${data(i)}, ore ${f.cal.ora[i]}`), ore.map((i) => (f.cal.ora[i] === 0 ? data(i) : null)), titolo), { titolo, adatta: true });
    const giorni = (v) => `${fmt(Math.max(...v), 1)} °C`, k0 = Object.keys(APERTE).map((k) => { const q = caldo(b[k], x.us, N); return { classe: k === ora ? "totale" : "", celle: [APERTE[k][0].toUpperCase() + APERTE[k].slice(1) + (k === ora ? " – oggi" : ""), fmt(q.ore[0]), fmt(q.ore[1]), fmt(q.ore[2]), giorni(ore.map((i) => b[k].ti[i]))] }; });
    sezione(box, "Aprire le finestre quando fuori è più fresco", [["Di notte e col fresco"], ["Ore oltre 26 °C", 1], ["Oltre 28 °C", 1], ["Oltre 30 °C", 1], ["Massimo nella settimana", 1]], k0,
      `Ore d'uso fuori dalla stagione di riscaldamento, senza condizionatore. Finestre aperte: ${N.APERTURE.si} ricambi d'aria all'ora in più; con il ventilatore ${N.APERTURE.ventilatore} (scelte di EuGEnio). L'isolante non trattiene il caldo se di notte l'aria porta via quello entrato dalle finestre: è questo che la tabella misura.`);
    testoSezione(titolo, [`Media esterna della settimana ${gradi(w.media)}. Massimi: ${serie.map(([n, , v]) => `${n} ${gradi(Math.max(...v))}`).join("; ")}.`]);
    M.settimana = { ...w, righe: ore.map((i, k) => [data(i), f.cal.ora[i], ...serie.map((s) => virgola(s[2][k]))]) };
  }
  // linee orarie con scala comune in °C
  function linee(dest, mis, serie, titoli, tacche, nome) {
    const W = mis && mis.riquadro ? mis.larghezza : Math.max(300, Math.min(760, (mis && mis.larghezza) || 560)), H = mis && mis.riquadro ? mis.altezza : 260, sv = A.svgEl, sx = 38, su = 20, gi = 26, n = titoli.length;
    const tutti = serie.flatMap((s) => s[2]), a = Math.floor(Math.min(...tutti) / 5) * 5, b = Math.ceil(Math.max(...tutti) / 5) * 5, X = (i) => sx + (W - sx - 8) * i / (n - 1), Y = (v) => su + (H - su - gi) * (1 - (v - a) / (b - a));
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest), scritta = (x, y, t, p) => { const e = sv("text", { x, y, "text-anchor": p, "font-size": 12, fill: "var(--tenue)" }, svg); e.textContent = t; };
    const passo = b - a > 40 ? 10 : 5; for (let v = Math.ceil(a / passo) * passo; v <= b; v += passo) { sv("line", { x1: sx, x2: W - 8, y1: Y(v), y2: Y(v), stroke: "var(--linea)" }, svg); scritta(sx - 5, Y(v) + 4, fmt(v), "end"); }
    scritta(4, 12, "°C", "start");
    tacche.forEach((t, i) => { if (!t) return; sv("line", { x1: X(i), x2: X(i), y1: su, y2: H - gi, stroke: "var(--linea)", "stroke-dasharray": "2 3" }, svg); scritta(X(i + 12), H - 8, t, "middle"); });
    serie.forEach(([, colore, v]) => sv("path", { d: v.map((y, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(y).toFixed(1)}`).join(""), fill: "none", stroke: colore, "stroke-width": 2, "stroke-linejoin": "round" }, svg));
    A.G.osserva(svg, titoli.map((t, i) => ({ x: X(i), titolo: t, righe: serie.map(([m, c, v]) => [c, `${m}: ${fmt(v[i], 1)} °C`]), segni: serie.map(([, c, v]) => [X(i), Y(v[i]), c]) })), { area: [sx, su, W - 8, H - gi] });
    const p = h("p", "legenda"); serie.forEach(([m, c]) => { const s = h("span"), i = h("i"); i.style.background = c; s.append(i, m); p.appendChild(s); }); dest.appendChild(p);
  }

  // ------------------------------------------------------------------ tetto freddo o verde per la relazione tecnica
  function relazioneTetto(x, box, { clima, eer, coppia, prova, oggi, f }) {
    const rho = Math.max(0.05, Math.min(0.95, val("tetto-riflettanza", 0.65))), anni = Math.max(1, Math.round(val("tetto-anni", 20))), tasso = pct("tetto-tasso", 3), pg = num("prezzo-gas"), pe = num("prezzo-el"), eta = pct("rendimento", 75);
    const c0 = N.COPERTURE[x.inv.copertura] || N.COPERTURE.media, due = (v) => EUGENIO_NUMERI.formato(v, 2), v = verificaRiflettanza(x.b.tetti.map((t) => ({ area: t.area, piana: t.piana })), rho);
    const T = [{ nome: `Riflettente, riflettanza ${due(rho)}`, rho, ...coppia({ ...x.inv, copertura: "media", alfaTetto: 1 - rho }), costo: num("tetto-costo") }, { verde: true, rho: 1 - N.COPERTURE.verde.alfa, ...prova("Tetto verde estensivo", { copertura: "verde" }), costo: num("tetto-costo-verde") }];
    for (const t of T) {
      t.caldo = t.a.anno.riscaldamento - oggi.a.anno.riscaldamento; t.freddo = clima ? oggi.a.anno.raffrescamento - t.a.anno.raffrescamento : 0;
      const gas = N.gasDaCalore(t.caldo, eta); t.euro = pg > 0 && (!clima || pe > 0) ? t.freddo / eer * (pe || 0) - gas * pg : null;
      t.spesa = t.costo === null ? null : t.costo * x.b.areaT; t.conto = t.euro === null || t.spesa === null ? null : N.ritorno(t.spesa, t.euro, { anni, tasso });
    }
    const si = (q) => (q === null ? "—" : q ? "rispettato" : "non rispettato");
    sezione(box, "Tetto freddo o verde: la verifica per la relazione tecnica", [["Parte del tetto"], ["m²", 1], ["Riflettanza minima", 1], ["Oggi, stima", 1], ["Prodotto", 1], ["Esito"]], [["Piana", v.piani, RIFLETTANZA.piano, v.suPiani], ["A falde", v.falde, RIFLETTANZA.falda, v.suFalde]].filter((q) => q[1] > 0.5).map(([n, a, min, q]) => ({ celle: [n, fmt(a), due(min), due(1 - c0.alfa), due(rho), si(q)] })),
      "I minimi sono quelli del DM 28/10/2025 (Allegato 1, 2.3, comma 3) per i materiali riflettenti. Il decreto chiede di confrontare costi e benefici, non di scegliere per forza il tetto riflettente.");
    const van = (t) => (t.conto ? meno(t.conto.van) : "—"), rit = (t) => (!t.conto ? "—" : t.conto.semplice === null ? `oltre ${anni} anni` : `${fmt(t.conto.semplice, 1)} anni`);
    sezione(box, null, [["Rispetto a oggi"], ["Caldo kWh", 1], ...(clima ? [["Elettricità kWh", 1]] : []), ["Ore troppo calde", 1], ["Risparmio €/anno", 1], ["Ritorno", 1], ["Valore attuale €", 1]], T.map((t) => ({ celle: [t.nome, segno(t.caldo), ...(clima ? [segno(-t.freddo / eer)] : []), segno(t.b.oltre - f.oltre), t.euro === null ? "—" : meno(t.euro), rit(t), van(t)] })),
      `${T.some((t) => t.euro === null || t.spesa === null) ? "Per i conti in euro scrivi il costo in più del tetto e i prezzi delle tue bollette. " : ""}Con il segno meno la voce scende. Prezzi costanti, ${fmt(anni)} anni, tasso reale ${C.perc(tasso, 1)}, nessuna manutenzione. Il tetto ventilato non è simulato.`);
    const testo = testoRelazione(x, { T, v, rho, c0, clima, eer, anni, tasso, f, oggi, due });
    box.appendChild(h("h3", null, "Testo per la relazione tecnica"));
    const a = h("textarea", "testo-relazione"); a.id = "testo-tetto"; a.value = testo; a.setAttribute("aria-label", "Testo per la relazione tecnica, da correggere"); a.addEventListener("input", (e) => e.stopPropagation());
    const b = h("button", "bottone secondario piccolo", "Copia il testo"); b.type = "button"; b.addEventListener("click", async () => { try { await navigator.clipboard.writeText(a.value); } catch { a.select(); document.execCommand("copy"); } b.textContent = "Copiato"; setTimeout(() => { b.textContent = "Copia il testo"; }, 2500); });
    box.append(a, b, h("p", "aiuto", "È una bozza con i numeri della stima: il tecnico la corregge, la completa e ne risponde."));
    testoSezione("Coperture: testo per la relazione tecnica", [...testo.split("\n").filter(Boolean), `${RIFLETTANZA.fonte}: ${RIFLETTANZA.url}`]);
    return T[0];
  }
  const segno = (v, d = 0) => (Math.abs(v) < 0.5 * 10 ** -d ? "0" : `${v > 0 ? "+" : "−"}${fmt(Math.abs(v), d)}`);
  function testoRelazione(x, { T, v, rho, c0, clima, eer, anni, tasso, f, due }) {
    const parti = [v.piani > 0.5 ? `${fmt(v.piani)} m² di copertura piana` : null, v.falde > 0.5 ? `${fmt(v.falde)} m² di copertura a falde` : null].filter(Boolean).join(" e "), esito = (q, n, min) => (q === null ? null : `${n} il minimo è ${due(min)} ed è ${q ? "rispettato" : "NON rispettato"}`);
    const effetto = (t, n) => `${n}: fabbisogno di riscaldamento ${segno(t.caldo)} kWh/anno; ${clima ? `energia elettrica per il raffrescamento ${segno(-t.freddo / eer)} kWh/anno (resa media ${fmt(eer, 1)}); ` : ""}ore d'uso oltre ${fmt(x.us.estate)} °C senza condizionatore da ${fmt(f.oltre)} a ${fmt(t.b.oltre)}.${clima ? "" : " L'edificio non è raffrescato: il beneficio estivo è di benessere, non di energia."}${t.conto ? ` Costo in più ${fmt(t.spesa)} €, ${t.euro >= 0 ? `risparmio ${fmt(t.euro)}` : `spesa in più per l'energia ${fmt(-t.euro)}`} €/anno, valore attuale netto in ${fmt(anni)} anni (tasso reale ${C.perc(tasso, 1)}) ${meno(t.conto.van)} €: dal solo punto di vista economico la soluzione ${t.conto.van > 0 ? "risulta conveniente" : "non risulta conveniente"}.` : " Costi e risparmio in euro: [da completare]."}`;
    const vincolo = $("tetto-vincolo") ? $("tetto-vincolo").value.trim() : "", meteo = x.b.clima.nome;
    return [`Verifica delle coperture (DM 28 ottobre 2025, Allegato 1, paragrafo 2.3, comma 3).`,
      `L'edificio ha ${parti}. Copertura attuale: ${c0.nome}, riflettanza solare stimata ${due(1 - c0.alfa)}; trasmittanza ${due(x.inv.U.tetto)} W/m²K.`,
      `Sono stati messi a confronto un materiale a elevata riflettanza solare e una copertura a verde, con un bilancio termico orario dell'edificio (meteo: ${meteo}${x.b.clima.comune ? `, ${x.b.clima.comune}` : ""}).`,
      `Il materiale scelto ha riflettanza ${due(rho)}: ${[esito(v.suPiani, "per le parti piane", RIFLETTANZA.piano), esito(v.suFalde, "per le falde", RIFLETTANZA.falda)].filter(Boolean).join("; ")}.`,
      effetto(T[0], "Copertura riflettente, rispetto a oggi"), effetto(T[1], "Copertura a verde estensivo, rispetto a oggi"),
      vincolo ? `Vincoli e motivi tecnici: ${vincolo}` : null,
      "Conclusione: [soluzione adottata e motivi].",
      "I valori vengono da una stima con EuGEnio (eugenio.statocritico.it), non da un calcolo secondo le norme UNI; il tecnico incaricato li verifica."].filter(Boolean).join("\n");
  }

  // ------------------------------------------------------------------ sottotetto freddo: chiuso, ventilato, con ventilatore, con isolante
  function sottotetti(x, box, { coppia, f, colonne, celle }) {
    const s = N.SOPRA[x.ed.sopra];
    if (!s || !s.n) return;
    if (!(x.ed.volumeSottotetto >= 1)) { box.appendChild(h("p", "aiuto", "Hai scelto un sottotetto freddo, ma sul 3D il tetto è piano e il sottotetto non ha volume: per confrontare aria e isolante correggi la forma del tetto.")); return; }
    const vol = x.ed.volumeSottotetto, portata = val("sottotetto-portata", 500), cm = val("sottotetto-cm", 16), c = N.COPERTURE[x.inv.copertura] || N.COPERTURE.media, alfa = fin(x.inv.alfaTetto) ? x.inv.alfaTetto : c.alfa;
    const casi = [["Chiuso", N.SOPRA.freddo.n, 0], ["Ventilato dalle aperture", N.SOPRA.ventilato.n, 0], ...(portata > 0 ? [[`Chiuso, con ventilatore da ${fmt(portata)} m³/h`, N.SOPRA.freddo.n + portata * x.ed.quota / vol, 0]] : []), ...(cm > 0 ? [[`Chiuso, con ${fmt(cm)} cm di isolante sul solaio`, N.SOPRA.freddo.n, cm], [`Ventilato, con ${fmt(cm)} cm di isolante`, N.SOPRA.ventilato.n, cm]] : [])];
    const T = casi.map(([nome, n, k]) => {
      const ed = { ...x.ed, ricambiSottotetto: n }, inv = k ? N.applica(x.inv, x.us, { tetto: { cm: k, lambda: 0.035 } }, ed).inv : x.inv, y = coppia(inv, x.us, ed);
      return { nome, ...y, s: sottotetto(ed, 1 / (1 / inv.U.tetto + c.dR), y.b, x.b.sole.tetto || [], alfa, N, c.evapora) };
    });
    sezione(box, "Sottotetto d'estate: aria o isolante", [...colonne("Sottotetto"), ["Soffitta, massima °C", 1], ["Calore che scende kWh", 1]], T.map((t) => ({ celle: [...celle(t), fmt(t.s.max), fmt(t.s.scende)] })),
      `Volume del sottotetto ${fmt(vol)} m³. L'aria abbassa la temperatura della soffitta; l'isolante sul solaio ferma il calore prima che scenda e serve anche d'inverno. «Calore che scende»: da giugno a settembre, senza condizionatore. Il ventilatore gira sempre, anche d'inverno, e il suo consumo non è contato.`);
  }

  C.registra("involucro", { collega, calcola: calcolaInvolucro });
})(typeof self !== "undefined" ? self : globalThis);
