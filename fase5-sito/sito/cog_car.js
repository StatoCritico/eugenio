"use strict";
// Cogenerazione › Budget di dissipazione CAR (30/12/2026): quanto calore si può ancora buttare entro il 31 dicembre restando nei requisiti della
// cogenerazione ad alto rendimento. Norme in car_calcolo.js, previsione e scenari in cog_calcoli.js (budgetCar).
// **L'inverno che mette a rischio è quello mite**: con meno calore richiesto dall'edificio resta meno margine da dissipare.
(function () {
  const P = window.EUGENIO_COG_PAGINA, K = window.EUGENIO_COG, CHP = window.EUGENIO_CHP, { CAMPI, fmt, MESI, BREVI, h } = P, S = (n) => `var(--serie-${n})`, pc = (x, d = 1) => fmt(100 * x, d), fin = (x) => typeof x === "number" && Number.isFinite(x);
  const COL = [["E", "Elettricità prodotta (MWh)", true], ["H", "Calore utile (MWh)", true], ["gas", "Gas (Sm³)", false], ["D", "Calore dissipato (MWh)", false], ["Imm", "Elettricità immessa (MWh)", false]];
  const FREDDI = [0, 1, 2, 3, 9, 10, 11];
  let celle = null, tabellaMesi = null;
  const mesi = (pag) => pag.v.Mesi || (pag.v.Mesi = MESI.map(() => ({})));
  function mostra(pag) {
    if (!celle) return; const n = +pag.val("MesiFatti"), M = mesi(pag);
    celle.forEach((r, m) => { tabellaMesi.tBodies[0].rows[m].classList.toggle("cog-previsto", m >= n); tabellaMesi.tBodies[0].rows[m].cells[1].textContent = m < n ? "misurato" : "previsto";
      r.forEach((e, c) => { e.disabled = m >= n && !COL[c][2]; const x = M[m][COL[c][0]]; if (document.activeElement !== e) e.value = e.disabled || !fin(x) ? "" : fmt(x, c === 2 ? 0 : 1).replace(/,0$/, ""); }); });
  }
  function blocco(pag) {
    const d = h("div"), t = h("table", "cog-tabella"), r = t.createTHead().insertRow(), b = t.createTBody(), s = h("div", "tabella-scorre"), bar = h("div", "cog-barra"), es = h("button", "bottone secondario", "Prova con dati inventati"), msg = h("div", "messaggio"); tabellaMesi = t; es.type = "button"; es.id = "cog-car-esempio"; s.dataset.titolo = "Mesi dell'anno"; msg.setAttribute("role", "status");
    r.append(h("th", null, "Mese"), h("th", null, "Dato"), ...COL.map((c) => h("th", null, c[1])));
    celle = MESI.map((nome, m) => { const tr = b.insertRow(), th = h("th", null, nome); th.scope = "row"; tr.append(th, h("td")); return COL.map(([k, titolo], c) => { const e = h("input"); e.type = "text"; e.inputMode = "decimal"; e.autocomplete = "off"; e.setAttribute("aria-label", `${titolo}, ${nome}`); tr.insertCell().appendChild(e);
      e.addEventListener("input", () => { const x = e.value.trim() ? P.numero(e.value) : null, no = x !== null && !(x >= 0); e.setAttribute("aria-invalid", String(no)); mesi(pag)[m][k] = no ? null : x; pag.ricalcola(); });
      e.addEventListener("paste", (ev) => { const R = (ev.clipboardData ? ev.clipboardData.getData("text") : "").trim().split(/\r?\n/).map((x) => x.split("\t")); if (R.length < 2 && R[0].length < 2) return; ev.preventDefault(); R.forEach((x, i) => x.forEach((y, j) => { const z = COL[c + j], w = P.numero(y); if (z && m + i < 12 && fin(w)) mesi(pag)[m + i][z[0]] = w; })); mostra(pag); pag.ricalcola(); });
      return e; }); });
    es.addEventListener("click", () => {
      Object.assign(pag.v, { kWe: 600, etaE: 0.41, etaT: 0.43, MesiFatti: 9 }); delete pag.v.Modello; const E = [330, 300, 320, 290, 270, 250, 260, 240, 270, 310, 320, 330], u = [1, 1, 0.97, 0.9, 0.72, 0.62, 0.6, 0.58, 0.74, 0.95, 1, 1];
      pag.v.Mesi = E.map((x, i) => { const Q = x * 0.43 / 0.41, H = Math.round(10 * Q * u[i]) / 10; return { E: x, H, D: Math.max(0, Math.round(10 * (Q - H)) / 10), gas: Math.round(x / 0.405 / 9.525 * 1000), Imm: Math.round(x * 0.04) }; });
      pag.note.consumi = "DATI INVENTATI: impianto di fantasia."; msg.textContent = pag.note.consumi; pag.mostra(); pag.ricalcola();
    });
    bar.append(es); s.appendChild(t); d.append(h("p", "aiuto", "Per i mesi passati scrivi i contatori. Per quelli da fare scrivi l'elettricità che prevedi di produrre e il calore che l'edificio userebbe in un inverno normale. Puoi incollare la tabella da un foglio di calcolo."), bar, msg, s);
    return d;
  }
  // gradi giorno di ogni mese dal 2015: quanto pesa un inverno mite o rigido rispetto alla mediana, sui mesi che restano. Al server va solo il codice del comune
  async function inverni(pag, c) {
    pag.serie.gg = null; const n = document.getElementById("cog-meteo"), dire = (t) => { if (n) n.textContent = t; }; if (!c) return; dire("Leggo i gradi giorno del comune…");
    try { const d = await P.meteo(`/api/edifici/gradi-giorno/${c.istat}`), l = Array.isArray(d) ? d : d.mesi || d.valori || []; pag.serie.gg = l.filter((x) => x.mese && fin(x.gg20)); if (!pag.serie.gg.length) throw new Error("nessun mese"); dire(`Inverni misurati a ${c.nome}, dal ${pag.serie.gg[0].mese.slice(0, 4)}. Weather data by Open-Meteo.com, elaborati da EuGEnio.`); } catch (e) { pag.serie.gg = null; dire(`Gradi giorno non disponibili: ${e.message}. Vale la variazione scritta.`); }
    pag.ricalcola();
  }
  function scenari(pag, v, fatti) {
    let mite = 1 - v.VarInverno, rigido = 1 + v.VarInverno, freddi = FREDDI, da = `variazione scritta, ${pc(v.VarInverno, 0)} %`;
    if (pag.serie.gg) {
      const per = new Map(); for (const x of pag.serie.gg) { const [a, m] = x.mese.split("-").map(Number); if (m > fatti && !(x.giorni < 27)) { if (!per.has(a)) per.set(a, []); per.get(a).push([m - 1, x.gg20]); } }
      const anni = [...per].filter(([, l]) => l.length === 12 - fatti).map(([a, l]) => ({ a, s: l.reduce((t, x) => t + x[1], 0) })).sort((x, y) => x.s - y.s), q = (f) => { const i = (anni.length - 1) * f, k = Math.floor(i); return anni[k].s + (i - k) * ((anni[k + 1] || anni[k]).s - anni[k].s); };
      if (anni.length >= 5 && q(0.5) > 0) { const lim = anni.length >= 10 ? [0.1, 0.9] : [0, 1]; mite = q(lim[0]) / q(0.5); rigido = q(lim[1]) / q(0.5); da = `${anni.length} anni misurati`; const med = Array.from({ length: 12 }, (_, m) => { const g = pag.serie.gg.filter((x) => +x.mese.slice(5) === m + 1).map((x) => x.gg20).sort((x, y) => x - y); return g[g.length >> 1] || 0; }); freddi = med.map((x, i) => [x, i]).filter(([x]) => x > 30).map(([, i]) => i); }
    }
    const f = (k) => Array.from({ length: 12 }, (_, m) => (freddi.includes(m) ? k : 1));
    return { da, mite, rigido, elenco: [{ id: "mite", nome: "Inverno mite (prudente)", fattori: f(mite) }, { id: "medio", nome: "Inverno medio", fattori: f(1) }, { id: "rigido", nome: "Inverno rigido (favorevole)", fattori: f(rigido) }] };
  }
  const oggi = new Date();
  const pagina = P.crea({
    nome: "cog-car", titolo: "Budget di dissipazione CAR", file: "budget-dissipazione",
    gruppi: [
      { titolo: "Il cogeneratore", campi: [...CAMPI.macchina, { id: "AnnoCostruzione", nome: "Anno di entrata in esercizio", min: 1990, max: 2100, pre: null }, { id: "Tensione", nome: "Tensione di allacciamento", tipo: "scelta", voci: (st) => (st.cat ? P.nomi(st.cat, "perd_ue") : []) }, { id: "ZonaClima", nome: "Zona per il rendimento di riferimento", tipo: "scelta", voci: ["Zona A", "Zona B"], aiuto: "B: Lazio, Campania, Sud e isole. A: le altre regioni." }, { id: "TipoRecupero", nome: "Calore recuperato come", tipo: "scelta", voci: ["Acqua calda", "Vapore", "Uso diretto gas di scarico"] }] },
      { titolo: "L'anno in corso", campi: [{ id: "AnnoEsercizio", nome: "Anno", min: 2010, max: 2100, pre: oggi.getFullYear() }, { id: "MesiFatti", nome: "Ultimo mese misurato", tipo: "scelta", numero: true, voci: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], nomi: { 0: "nessuno", ...Object.fromEntries(MESI.slice(0, 11).map((m, i) => [i + 1, m])) }, pre: Math.min(11, oggi.getMonth()), su: (pag) => mostra(pag) }, { blocco }] },
      { titolo: "L'inverno che resta", aiuto: "La previsione tiene ferma l'elettricità da produrre: se fa meno freddo l'edificio chiede meno calore e quello che avanza si dissipa. Per questo il caso critico è l'inverno mite, non quello rigido.", campi: [
        { id: "Comune", nome: "Comune (facoltativo)", tipo: "comune", su: (pag, c) => inverni(pag, c), aiuto: "Per usare gli inverni misurati: al server va solo il nome del comune." }, { id: "VarInverno", nome: "Quanto cambia tra un inverno e l'altro", unita: "%", tipo: "perc", pre: 0.15, min: 0, max: 0.6, aiuto: "Scelta di EuGEnio: vale se non indichi il comune." }, { id: "QuotaBaseGas", nome: "Calore che non dipende dal freddo", unita: "%", tipo: "perc", min: 0, max: 1, aiuto: "Acqua calda, processo." }, { blocco: P.rigaMeteo }] },
      { titolo: "Le ore in più (facoltativo)", campi: [{ id: "r", nome: "Calore recuperato nelle ore in più", unita: "%", tipo: "perc", pre: 0, min: 0, max: 0.95, aiuto: "0 = tutto il calore di quelle ore va al dissipatore." }, { id: "DissKW", nome: "Potenza del dissipatore", unita: "kWt", min: 0, max: 1e5 }, { id: "OreRimaste", nome: "Ore in cui si può ancora accendere", unita: "h", min: 0, max: 8784, aiuto: "Vuoto: tutte quelle dei mesi che restano, tolte le ore già previste." }] },
      { titolo: "Quando conviene (facoltativo)", aiuto: "Con il prezzo del gas e la manutenzione la pagina dice sopra quale prezzo dell'elettricità conviene produrre buttando il calore.", gme: { gas: true, testo: "Con i prezzi orari di un anno passato la pagina conta le ore più care dei mesi che restano." }, campi: [CAMPI.soggetto, ...CAMPI.gas, CAMPI.manutenzione, { id: "FissaEl", nome: "Quota fissa sul prezzo comprato", unita: "€/MWh", pre: 0, min: 0, max: 500, aiuto: "Si somma al prezzo di borsa di ogni ora: perdite, dispacciamento, trasporto, oneri." }, { id: "PrezzoTEE", nome: "Valore di un certificato bianco", unita: "€", min: 0, max: 1000 }, "gme"] }],
    serve: (v, pag) => {
      const n = +v.MesiFatti, M = mesi(pag), out = P.serve(v, [["kWe", "potenza elettrica"], ["etaE", "rendimento elettrico"], ["etaT", "rendimento termico"], ["AnnoCostruzione", "anno di entrata in esercizio"]]);
      if (M.slice(0, n).some((m) => ["E", "H", "gas"].some((k) => !fin(m[k])))) out.push(["elettricità, calore utile e gas dei mesi misurati", "cog-car-esempio"]);
      if (M.slice(n).some((m) => !fin(m.E) || !fin(m.H))) out.push(["elettricità e calore previsti nei mesi che restano (0 se resta fermo)", "cog-car-esempio"]);
      if (v.AnnoCostruzione !== null && v.AnnoEsercizio < v.AnnoCostruzione) out.push(["anno: viene prima dell'entrata in esercizio", "AnnoEsercizio"]);
      if (v.etaE + v.etaT > 1.05) out.push(["rendimenti: insieme superano il 105 %", "etaT"]);
      return out;
    },
    calcola: (pag, v) => {
      mostra(pag);
      const n = +v.MesiFatti, M = mesi(pag), cal = CHP.calendario(v.AnnoEsercizio), sc = scenari(pag, v, n), PCI = pag.cat.campi.find((c) => c.id === "PCI").predefinito, avvisi = [], blocchi = [];
      const b = K.budgetCar({ ...v, PCI, mesiFatti: n, mesi: M, quotaBase: v.QuotaBaseGas, scenari: sc.elenco, dissipatoreKW: v.DissKW, oreRimaste: v.OreRimaste, oreMese: cal.giorniMese.map((g) => 24 * g) }, pag.norme), [mite, medio, rigido] = b.scenari, bud = (s) => s.budget.oreInPiu, cons = b.consuntivo;
      const g = b.sogliaGlob, limite = { "rendimento globale": `rendimento globale del ${pc(g, 0)} %`, PES: "risparmio di energia primaria (PES)", "ore rimaste": "ore che restano", dissipatore: "potenza del dissipatore" };
      blocchi.push({ id: "budget", titolo: "Calore che si può ancora dissipare", testo: `Oltre a quello già dissipato e a quello che avanza nella previsione. Inverni: ${sc.da}.`, grafico: { tipo: "barre", etichette: ["mite", "medio", "rigido"], titoli: b.scenari.map((s) => s.nome), unita: "MWh", dec: 0, pile: [{ serie: [0] }], serie: [{ nome: "calore ancora dissipabile", colore: S(1), valori: b.scenari.map((s) => bud(s).dissipati) }] } });
      blocchi.push({ id: "progressivo", titolo: "Rendimento globale da gennaio", testo: `Elettricità e calore utile divisi per il gas, sommati da inizio anno. A fine dicembre deve restare sopra il ${pc(g, 0)} %.`, grafico: { tipo: "linee", unita: "%", dec: 1, zero: false, x: MESI.map((_, i) => i), tacche: BREVI.map((m, i) => [i, m]), titoloX: (i) => `da gennaio a ${MESI[i]}${i < n ? ", misurato" : ", previsto"}`, serie: b.scenari.map((s, i) => ({ nome: s.nome.toLowerCase(), colore: S([5, 1, 3][i]), tratto: ["tratteggio", "linea", "punti"][i], valori: s.progressivo.map((x) => (x === null ? null : 100 * x)) })), orizzontali: [{ v: 100 * g, nome: "soglia di legge" }], verticali: n > 0 ? [{ x: n - 1, nome: "ultimo mese misurato" }] : [] } });
      blocchi.push({ id: "mesi", titolo: "Calore utile e dissipato, inverno medio", grafico: { tipo: "barre", etichette: BREVI, titoli: MESI.map((m, i) => `${m}${i < n ? ", misurato" : ", previsto"}`), unita: "MWh", dec: 0, pile: [{ serie: [0, 1] }], serie: [{ nome: "utile", colore: S(1), valori: medio.mesi.map((m) => m.H) }, { nome: "dissipato", colore: S(5), valori: medio.mesi.map((m) => m.D) }] } });
      const riga = (voce, f, dec = 0) => ({ voce, a: f(mite), b: f(medio), c: f(rigido), decimali: dec });
      blocchi.push({ id: "scenari", titolo: "I tre inverni a confronto, a fine anno", tabella: { colonne: [["voce", "Voce"], ["a", "Mite", 0], ["b", "Medio", 0], ["c", "Rigido", 0]], righe: [riga("Elettricità (MWh)", (s) => s.E), riga("Calore utile (MWh)", (s) => s.H), riga("Calore dissipato (MWh)", (s) => s.D), riga("Gas (MWh sul PCI)", (s) => s.F), riga("Rendimento globale (%)", (s) => 100 * s.car.EtaGlob, 1), riga("Risparmio di energia primaria, PES (%)", (s) => 100 * s.car.PES, 1), riga("Elettricità qualificata (MWh)", (s) => s.car.E_CHP), riga("Certificati bianchi (numero)", (s) => s.car.CB),
        riga("Margine sul rendimento globale (MWh)", (s) => s.budget.margineGlob), riga("Calore ancora dissipabile (MWh)", (s) => bud(s).dissipati), riga("Elettricità in più in quelle ore (MWh)", (s) => bud(s).MWhe), riga("Ore in più a piena potenza", (s) => bud(s).ore)] }, testo: `Che cosa limita: inverno mite, ${limite[bud(mite).limite]}; medio, ${limite[bud(medio).limite]}; rigido, ${limite[bud(rigido).limite]}.` });
      const x = b.curva.map((c) => c.dissipati);
      blocchi.push({ id: "oltre", titolo: "Che cosa succede se si va oltre", testo: "Inverno medio. Sotto la soglia di rendimento globale l'impianto non perde tutto: l'unità si divide in due parti e solo una quota dell'elettricità resta qualificata. Di quanto scende dipende dal rapporto tra elettricità e calore della macchina.", grafico: { tipo: "linee", unita: "MWh", dec: 0, x, tacche: [0, 0.25, 0.5, 0.75, 1].map((f) => [x[60] * f, fmt(x[60] * f)]), titoloX: (i) => `${fmt(x[i])} MWh dissipati in più`, serie: [{ nome: "elettricità prodotta", colore: S(6), tratto: "tratteggio", valori: b.curva.map((c) => c.E) }, { nome: "elettricità qualificata", colore: S(1), valori: b.curva.map((c) => c.E_CHP) }], righe: (i) => [[null, `rendimento globale: ${pc(b.curva[i].EtaGlob)} %`], [null, `certificati bianchi: ${fmt(b.curva[i].CB)}`]] } });
      const p = b.p;
      blocchi.push({ id: "parametri", titolo: "Valori di legge usati", tabella: { colonne: [["voce", "Voce"], ["valore", "Valore"], ["fonte", "Atto"]], righe: [["Soglia di rendimento globale per motori e turbine a gas", `${pc(g, 0)} %`, "DM 4/8/2011, allegato II"], ["Soglia del PES", b.sogliaPES > 0 ? `almeno ${pc(b.sogliaPES, 0)} %` : "maggiore di zero (sotto 1 MW)", "DM 4/8/2011, allegato III"], ["Rendimento elettrico di riferimento, con clima e perdite di rete", `${pc(medio.car.RefE, 2)} %`, "Reg. UE 2015/2402"], ["Rendimento termico di riferimento", `${pc(b.RefH, 0)} %`, "Reg. UE 2015/2402"], ["Rapporto tra elettricità e calore della macchina", fmt(medio.car.C, 3), "dai rendimenti scritti"], ["Coefficiente K dei certificati", fmt(medio.car.Kcoef, 3), "DM 5/9/2011, art. 4"], ["Potere calorifico del gas", `${fmt(PCI, 3)} kWh/Sm³`, "ISPRA, Rapporto 430/2026"]].map(([voce, valore, fonte]) => ({ voce, valore, fonte })) } });
      // quando conviene
      const cifre = [[fmt(bud(mite).dissipati), "MWh", "di calore ancora dissipabile se l'inverno è mite", "il caso prudente"], [fmt(bud(medio).dissipati), "MWh", "se l'inverno è medio"], [fmt(bud(rigido).dissipati), "MWh", "se l'inverno è rigido"], [fmt(bud(mite).ore), "ore", "in più a piena potenza, inverno mite"], [pc(mite.car.EtaGlob), "%", "rendimento globale previsto a fine anno", `inverno mite; soglia ${pc(g, 0)} %`], [pc(mite.car.PES), "%", "risparmio di energia primaria previsto (PES)", "inverno mite"]];
      if (v.PGcald !== null && v.ManutOverride !== null) {
        const c = { ...pag.norme, PCI, AddizReg: 0, EtaCaldaie: 0.9, IVAgasCHP: pag.cat.campi.find((y) => y.id === "IVAgasCHP").predefinito, IVAdet: CHP.ivaDetraibile(v.TipoSoggetto), PGchp: v.PGcald, PGcald: v.PGcald, ManutOverride: v.ManutOverride, etaE: v.etaE, etaT: v.etaT, r: 0, RappDissip: pag.cat.campi.find((y) => y.id === "RappDissip").predefinito }, soglia = K.prezzoSoglia(c);
        cifre.push([fmt(soglia / 1000, 3), "€/kWh", "prezzo dell'elettricità sopra il quale conviene", "con tutto il calore buttato; accisa elettrica esclusa, si paga comunque"]);
        if (pag.gme.el) {
          const o = K.oreMigliori(pag.gme.el.cal, pag.gme.el.serie, { daMese: n, soglia, quotaFissa: v.FissaEl, kWe: v.kWe, MWhe: bud(mite).MWhe });
          blocchi.push({ id: "ore", titolo: "Le ore più care dei mesi che restano", testo: `Con i prezzi del ${pag.gme.el.anno} che hai caricato, più la quota fissa. Sono di un anno passato: danno un'idea, non una previsione. Alcune di queste ore possono essere già nel tuo piano.`, tabella: { colonne: [["voce", "Voce"], ["valore", "Valore", 0]], righe: [["Ore con il prezzo nei mesi che restano", o.presenti], ["Ore sopra il prezzo di convenienza", o.oltre], ["Ore che stanno nel budget dell'inverno mite", o.usate], ["Prezzo medio di quelle ore (€/MWh)", o.prezzoMedio], ["Margine in quelle ore (€, senza IVA)", o.margine]].map(([voce, valore]) => ({ voce, valore })) } });
        }
      }
      if (v.PrezzoTEE > 0) cifre.push([fmt(mite.car.CB * v.PrezzoTEE), "€", "valore dei certificati bianchi dell'anno", `${fmt(mite.car.CB)} certificati, inverno mite`]);
      if (mite.budget.superatoDi > 0) avvisi.push({ livello: "rosso", titolo: "Inverno mite", testo: `Il margine è già finito: mancano ${fmt(mite.budget.superatoDi)} MWh di calore utile. Riduci le ore in cui il calore si butta.` }); else if (bud(mite).dissipati < 1) avvisi.push({ livello: "rosso", titolo: "Inverno mite", testo: "Con un inverno mite non resta margine." });
      if (mite.budget.superatoDi === 0 && mite.usato > 0.8) avvisi.push({ livello: "giallo", titolo: "Margine quasi finito", testo: `Calore dissipabile già impegnato con un inverno mite: ${pc(mite.usato, 0)} % di quello di un anno.` });
      const q = medio.D / (medio.D + medio.H); if (q > 0.15) avvisi.push({ livello: "giallo", titolo: "Molto calore buttato", testo: `Calore dissipato nell'anno: ${pc(q, 0)} % di quello prodotto. Sopra il 15 % conviene rivedere la taglia o la regolazione.` });
      if (cons.F > 0 && Math.abs(cons.E / cons.F / v.etaE - 1) > 0.1) avvisi.push({ livello: "giallo", titolo: "Misure lontane dai dati di targa", testo: `Rendimento elettrico misurato: ${pc(cons.E / cons.F)} %; scritto: ${pc(v.etaE)} %. La previsione usa quello scritto: controllalo.` });
      if (cons.F > 0 && (cons.E + cons.H) / cons.F > 0.95) avvisi.push({ livello: "giallo", titolo: "Rendimento troppo alto", testo: "Elettricità e calore misurati superano il 95 % del gas: controlla unità e contatori." });
      if (Math.abs(mite.budget.oreInPiu.dissipati - rigido.budget.oreInPiu.dissipati) < 1 && bud(mite).dissipati > 0) avvisi.push({ livello: "info", titolo: "Tre inverni uguali", testo: "Il risultato non cambia con il freddo: il cogeneratore resta sempre sotto il calore richiesto, oppure il limite sono le ore che restano." });
      if (b.co2 > b.limiteCO2) avvisi.push({ livello: "info", titolo: "Criterio europeo sulla CO₂", testo: `L'impianto emette ${fmt(b.co2)} g per kWh utile, più dei ${fmt(b.limiteCO2)} g della direttiva 2023/1791. L'applicazione in Italia è da verificare.` });
      return { frase: mite.budget.superatoDi > 0 ? "Se l'inverno è mite il margine è già finito: ogni altro MWh di calore buttato porta sotto la soglia." : `Da qui a fine anno puoi buttare ancora ${fmt(bud(mite).dissipati)} MWh di calore anche se l'inverno è mite, cioè circa ${fmt(bud(mite).ore)} ore in più a piena potenza senza recupero.`, cifre, avvisi, blocchi, sintesi: { budgetMite: bud(mite).dissipati } };
    },
    dati: (pag) => [{ titolo: "Mesi dell'anno", blocchi: [{ tipo: "tabella", intestazioni: ["Mese", "Dato", ...COL.map((c) => c[1])], decimali: [null, null, 1, 1, 0, 1, 1], righe: MESI.map((m, i) => [m, i < +pag.val("MesiFatti") ? "misurato" : "previsto", ...COL.map(([k, , sempre]) => ((i < +pag.val("MesiFatti") || sempre) && fin(mesi(pag)[i][k]) ? mesi(pag)[i][k] : null))]) }] }],
    avvio: (pag) => mostra(pag),
    fonti: [P.FONTI.norme, P.FONTI.ue, P.FONTI.accise, P.FONTI.meteo],
  });
  pagina.mostra = ((f) => () => { f(); mostra(pagina); })(pagina.mostra);
  mostra(pagina);
})();
