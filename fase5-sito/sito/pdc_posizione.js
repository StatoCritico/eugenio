"use strict";
// Pompe di calore › Posizione e rumore, calcoli 53–56 (regole in formule_pdc/CONTRATTO.md; formule in formule_pdc/posizione.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const B = nodo ? require("./pdc_base.js") : radice.EUGENIO_PDC_BASE, { N, S, C, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, somma = (v) => v.reduce((a, b) => a + b, 0), en = (l) => 10 ** (l / 10), db = (e) => 10 * Math.log10(e);

  // Limiti di legge sul rumore. Letti il 02/01/2027; il testo consolidato va sempre ricontrollato.
  const REGOLE = {
    letto: "02/01/2027",
    differenziale: { giorno: 5, notte: 3 }, aperte: { giorno: 50, notte: 40 }, chiuse: { giorno: 35, notte: 25 },
    //        emissione (tabella B)  immissione (tabella C): [giorno, notte], dB(A)
    classi: { I: ["aree particolarmente protette", [45, 35], [50, 40]], II: ["aree soprattutto residenziali", [50, 40], [55, 45]], III: ["aree di tipo misto", [55, 45], [60, 50]],
      IV: ["aree di intensa attività umana", [60, 50], [65, 55]], V: ["aree soprattutto industriali", [65, 55], [70, 60]], VI: ["aree solo industriali", [65, 65], [70, 70]] },
    fonti: [
      { norma: "DPCM 14/11/1997", art: "art. 4; tabelle B e C", che: "limiti differenziali, soglie, limiti per classe acustica", url: "https://www.isprambiente.gov.it/contentfiles/00005500/5534-dpcm-14-11-97.pdf", verificata: true },
      { norma: "Legge 447/1995", art: "art. 2 e 6", che: "gli impianti degli edifici sono sorgenti fisse; il Comune classifica il territorio e controlla", url: "https://sabap-pr.cultura.gov.it/wp-content/uploads/2019/01/Legge-447-1995.pdf", verificata: true },
    ],
  };
  const tabRegole = { titolo: "Regole di legge usate", testa: ["Norma", "Articoli", "Che cosa dice", "Letta su fonte pubblica il"], dec: [null, null, null, null],
    righe: REGOLE.fonti.map((f) => [f.norma, f.art, f.che, f.verificata ? REGOLE.letto : "non verificata"]), nota: "Da verificare sul testo consolidato e sul regolamento del tuo Comune." };

  // ================================================================== 53. rumore
  const SUONO = 343, MAX_BARRIERA = 20;                 // m/s; attenuazione massima accettata di uno schermo [dB], ipotesi di EuGEnio
  // schermo sottile (Maekawa, forma 10·log10(3 + 20·N), N = 2·δ·f/c): o = { d, hs, hr, hb, db, f }; fuori dall'ombra N è negativo
  function maekawa(o) {
    if (!(o.db > 0 && o.db < o.d)) return { dB: 0, delta: 0, N: 0, ombra: false };
    const r = Math.hypot(o.d, o.hr - o.hs), giro = Math.hypot(o.db, o.hb - o.hs) + Math.hypot(o.d - o.db, o.hb - o.hr), vista = o.hs + (o.hr - o.hs) * o.db / o.d, ombra = o.hb > vista;
    const delta = (giro - r) * (ombra ? 1 : -1), n = 2 * delta * o.f / SUONO;
    return { dB: Math.min(MAX_BARRIERA, db(Math.max(1, 3 + 20 * n))), delta, N: n, ombra };
  }
  // livello di n macchine uguali [dB(A)]
  const sorgente = (s) => B.rumore(s.lw, s.r, s.q) + db(s.n || 1) - (s.barriera || 0) + (s.aggiunta || 0);
  // rumore con la macchina, differenza, esito del criterio differenziale. quando = "giorno" | "notte"
  function differenziale(ls, fondo, quando) {
    const tot = B.sommaDb([ls, fondo]), diff = tot - fondo, lim = REGOLE.differenziale[quando], soglia = REGOLE.aperte[quando];
    const perDiff = fondo + db(en(lim) - 1), perSoglia = fondo < soglia ? db(en(soglia) - en(fondo)) : -Infinity;      // livello della sola macchina che rispetta l'una o l'altra condizione
    return { tot, diff, lim, soglia, perDiff, ammesso: Math.max(perDiff, perSoglia), esito: diff <= lim + 1e-9 ? "entro" : tot < soglia ? "soglia" : "oltre" };
  }
  // distanza [m] da cui le macchine, senza schermo, scendono al livello dato
  const distanzaPer = (sorg, livello) => Math.sqrt(somma(sorg.map((s) => (s.n || 1) * en(s.lw + (s.aggiunta || 0)) * s.q)) / (4 * Math.PI * en(livello)));
  // livello equivalente sul periodo (16 ore di giorno, 8 di notte)
  const leq = (l, ore, periodo) => l + db(Math.min(1, ore / periodo));

  const ESITI = { entro: "entro il limite differenziale", soglia: "oltre la differenza ammessa, ma sotto la soglia a finestre aperte", oltre: "oltre il limite" };
  const POSE = [["2", "a terra, lontana dai muri (2)"], ["4", "a terra contro un muro (4)"], ["8", "in un angolo (8)"], ["1", "sospesa, libera (1)"]];
  const rumore = {
    n: 53, id: "rumore", titolo: "Rumore alla finestra del vicino", clima: false,
    domanda: "Quanto rumore arriva alla finestra più vicina, di giorno e di notte, e se resta entro i limiti di legge.",
    gruppi: [
      { titolo: "Macchine all'esterno", nota: "Serve la potenza sonora LwA (sull'etichetta energetica o nella scheda), non la pressione sonora «a 1 metro», che è un numero più basso.",
        campi: [R("sorg", "Unità esterne", [{ k: "nome", et: "Nome", tipo: "testo" }, { k: "num", et: "Quante", tipo: "num", min: 1, max: 50, dec: 0 }, { k: "lw", et: "LwA di una [dB(A)]", tipo: "num", min: 30, max: 120, dec: 1 }, { k: "dist", et: "Distanza in pianta [m]", tipo: "num", min: 0.5, max: 500, dec: 1 },
          { k: "q", et: "Dove sta", tipo: "scelta", voci: POSE }, { k: "schermo", et: "Dietro lo schermo", tipo: "scelta", voci: [["si", "sì"], ["no", "no"]] }], [["Unità 1", 1, 60, 5, "4", "si"]], { max: 12 })] },
      { titolo: "Altezze e correzioni", campi: [N("hs", "Centro della macchina da terra [m]", 0.8, 0, 100, 1), N("hr", "Finestra da terra [m]", 1.5, 0, 100, 1), N("aggiunta", "Da aggiungere per echi o toni [dB]", 0, 0, 10, 1, { aiuto: "0 in campo aperto. Cortili e facciate vicine riflettono il suono; un tecnico può aggiungere una penalità per ronzii e fischi." })] },
      { titolo: "Schermo", campi: [S("schermo", "Schermo fra macchina e finestra", [["no", "nessuno"], ["maekawa", "calcolato dalle misure"], ["scritto", "attenuazione scritta da me"]], "no"),
        N("sh", "Altezza dello schermo [m]", 1.8, 0.2, 30, 1, { se: (v) => v.schermo === "maekawa" }), N("sd", "Distanza dalla macchina [m]", 1, 0.1, 100, 1, { se: (v) => v.schermo === "maekawa" }),
        S("freq", "Frequenza principale del rumore", [["125", "125 Hz"], ["250", "250 Hz"], ["500", "500 Hz"], ["1000", "1.000 Hz"]], "250", { se: (v) => v.schermo === "maekawa", aiuto: "Più è bassa, meno lo schermo ferma il rumore. 250 Hz è un'ipotesi di EuGEnio per ventilatori e compressori." }),
        N("att", "Attenuazione [dB]", 5, 0, 25, 1, { se: (v) => v.schermo === "scritto" })] },
      { titolo: "Funzionamento", campi: [N("notte_db", "Riduzione nel modo notturno [dB]", 0, 0, 20, 1, { aiuto: "Dal manuale. 0 = nessun modo notturno." }), N("ore_g", "Ore accesa di giorno (6–22)", 10, 0.5, 16, 1), N("ore_n", "Ore accesa di notte (22–6)", 6, 0.5, 8, 1)] },
      { titolo: "Rumore di fondo e zona", nota: "Il rumore di fondo è quello che si sente alla finestra a macchina spenta. I valori di partenza sono esempi: contano molto e andrebbero misurati nelle ore più silenziose.",
        campi: [N("fondo_g", "Fondo di giorno [dB(A)]", 45, 15, 90, 1), N("fondo_n", "Fondo di notte [dB(A)]", 32, 15, 90, 1), S("classe", "Classe acustica della zona", [["", "non la so"], ...Object.entries(REGOLE.classi).map(([k, x]) => [k, `${k}: ${x[0]}`])], "", { aiuto: "È nel piano di classificazione acustica del Comune." })] },
    ],
    calcola(v) {
      if (!v.sorg.length) return { errore: "Aggiungi almeno un'unità esterna." };
      const dh = v.hr - v.hs, avvisi = [], fuori = [];
      const S_ = v.sorg.map((s, i) => {
        const r = Math.hypot(s.dist, dh), usa = v.schermo !== "no" && s.schermo === "si"; let att = 0;
        if (usa && v.schermo === "scritto") att = v.att;
        if (usa && v.schermo === "maekawa") { if (v.sd >= s.dist) fuori.push(s.nome || `riga ${i + 1}`); else att = maekawa({ d: s.dist, hs: v.hs, hr: v.hr, hb: v.sh, db: v.sd, f: Number(v.freq) }).dB; }
        return { nome: s.nome || `Unità ${i + 1}`, n: Math.round(s.num), lw: s.lw, q: Number(s.q), r, barriera: att, aggiunta: v.aggiunta };
      });
      const perS = S_.map((s) => sorgente(s)), g = B.sommaDb(perS), n = g - v.notte_db, G = differenziale(g, v.fondo_g, "giorno"), K = differenziale(n, v.fondo_n, "notte");
      const notteSorg = S_.map((s) => ({ ...s, lw: s.lw - v.notte_db })), peggio = K.esito === "oltre" || G.esito === "oltre";
      const margine = Math.min(G.ammesso - g, K.ammesso - n), stretto = Math.min(G.perDiff - g, K.perDiff - n), dMin = Math.max(distanzaPer(S_, G.perDiff), distanzaPer(notteSorg, K.perDiff)), lwMax = S_.length === 1 && S_[0].n === 1 ? S_[0].lw + stretto : null;
      if (fuori.length) avvisi.push({ testo: `Lo schermo è più lontano della finestra per: ${fuori.join(", ")}. Lì non è stato contato.`, grave: true });
      if (peggio) avvisi.push({ testo: `La macchina supera i limiti ${K.esito === "oltre" && G.esito === "oltre" ? "di giorno e di notte" : K.esito === "oltre" ? "di notte" : "di giorno"}: servono almeno ${fmt(-margine, 1)} dB in meno${stretto < margine - 0.05 ? ` per stare sotto la soglia a finestre aperte, ${fmt(-stretto, 1)} per rispettare in ogni caso la differenza` : ""}. Spostarla, girarla, sceglierne una più silenziosa o schermarla costa meno prima dei lavori.`, grave: true });
      if (K.esito === "soglia" || G.esito === "soglia") avvisi.push({ testo: `Il rumore supera la differenza ammessa ma resta sotto la soglia a finestre aperte (${fmt(REGOLE.aperte.giorno)} dB(A) di giorno, ${fmt(REGOLE.aperte.notte)} di notte). Va controllato anche a finestre chiuse (${fmt(REGOLE.chiuse.giorno)} e ${fmt(REGOLE.chiuse.notte)} dB(A)).` });
      if (v.notte_db > 0) avvisi.push({ testo: "Durante lo sbrinamento molte macchine tornano alla velocità piena anche nel modo notturno: chiedi al costruttore e prova anche con riduzione 0." });
      avvisi.push({ testo: "È un primo filtro, non una perizia: la valutazione vera la fa un tecnico competente in acustica, con misure. Valgono anche il regolamento del Comune, quello di condominio e le regole fra vicini del codice civile." });
      const xMax = Math.max(20, 2 * Math.max(...v.sorg.map((s) => s.dist))), x = Array.from({ length: 40 }, (_, i) => Math.max(1, xMax * (i + 1) / 40)), curva = (sorg) => x.map((d) => B.sommaDb(sorg.map((s) => sorgente({ ...s, r: Math.hypot(d, dh), barriera: 0 }))));
      const tabelle = [
        { titolo: "Confronto con il limite differenziale", testa: ["Periodo", "Differenza [dB]", "Limite [dB]", "Esito", "Sola macchina [dB(A)]", "Fondo [dB(A)]", "Insieme [dB(A)]"], dec: [null, 1, 0, null, 1, 1, 1],
          righe: [["Giorno (6–22)", G.diff, G.lim, ESITI[G.esito], g, v.fondo_g, G.tot], ["Notte (22–6)", K.diff, K.lim, ESITI[K.esito], n, v.fondo_n, K.tot]], nota: "I limiti valgono dentro le stanze. Qui si confrontano i livelli alla finestra aperta: dentro sono un po' più bassi, quindi il conto è prudente." },
        { titolo: "Da dove viene il rumore", testa: ["Unità", "Distanza vera [m]", "Tolto dallo schermo [dB]", "Livello di giorno [dB(A)]", "Livello di notte [dB(A)]"], dec: [null, 1, 1, 1, 1], righe: S_.map((s, i) => [s.n > 1 ? `${s.nome} (${s.n})` : s.nome, s.r, s.barriera, perS[i], perS[i] - v.notte_db]) },
      ];
      if (v.classe) {
        const [nome, em, im] = REGOLE.classi[v.classe], lg = leq(g, v.ore_g, 16), ln = leq(n, v.ore_n, 8), tg = B.sommaDb([lg, v.fondo_g]), tn = B.sommaDb([ln, v.fondo_n]), es = (a, b) => (a <= b ? "entro" : "oltre");
        tabelle.push({ titolo: `Limiti assoluti della classe ${v.classe} (${nome})`, testa: ["Periodo", "Media della macchina [dB(A)]", "Limite di emissione", "Media con il fondo [dB(A)]", "Limite di immissione", "Esito"], dec: [null, 1, 0, 1, 0, null],
          righe: [["Giorno", lg, em[0], tg, im[0], `emissione ${es(lg, em[0])}, immissione ${es(tg, im[0])}`], ["Notte", ln, em[1], tn, im[1], `emissione ${es(ln, em[1])}, immissione ${es(tn, im[1])}`]], nota: "Medie su tutto il periodo, con le ore di accensione scritte." });
        if (v.classe === "VI") avvisi.push({ testo: "Nella classe VI il limite differenziale non si applica: conta la tabella dei limiti assoluti." });
      }
      tabelle.push(tabRegole);
      return {
        frase: `Alla finestra arrivano ${fmt(g, 0)} dB(A) di giorno e ${fmt(n, 0)} di notte. Di notte la macchina alza il rumore di ${fmt(K.diff, 1)} dB: ${ESITI[K.esito]}.`,
        cifre: [{ v: n, dec: 1, u: "dB(A)", et: "di notte, solo la macchina" }, { v: K.diff, dec: 1, u: "dB", et: "in più sul fondo di notte", nota: `limite ${fmt(K.lim)} dB` }, { v: G.diff, dec: 1, u: "dB", et: "in più sul fondo di giorno", nota: `limite ${fmt(G.lim)} dB` },
          { v: Math.abs(stretto), dec: 1, u: "dB", et: stretto >= 0 ? "di margine sulla differenza" : "da togliere per rispettare la differenza", nota: stretto < 0 && margine > stretto + 0.05 ? (margine >= 0 ? "già sotto la soglia a finestre aperte" : `${fmt(-margine, 1)} per la sola soglia a finestre aperte`) : undefined }, { v: dMin, dec: 1, u: "m", et: "distanza che basta in ogni caso", nota: "senza schermo" }, ...(fin(lwMax) ? [{ v: lwMax, dec: 0, u: "dB(A)", et: "LwA massima da chiedere a preventivo", nota: "rispetta la differenza, con posizione e schermo scritti" }] : [])],
        avvisi, tabelle,
        grafici: [{ titolo: "Rumore secondo la distanza, senza schermo", tipo: "linee", x, serie: [{ nome: "macchina di giorno", y: curva(S_), colore: 1 }, ...(v.notte_db > 0 ? [{ nome: "macchina di notte", y: curva(notteSorg), colore: 2 }] : []), { nome: "massimo per la differenza di notte", y: x.map(() => K.perDiff), colore: 5, tratto: "6 4" }, ...(K.ammesso > K.perDiff + 0.05 ? [{ nome: "massimo per la soglia a finestre aperte", y: x.map(() => K.ammesso), colore: 3, tratto: "2 4" }] : [])], assex: "distanza in pianta [m]", assey: "dB(A)", decx: 0, zero: false, nota: "Tutte le unità alla stessa distanza." }],
      };
    },
    metodo: ["Campo libero: Lp = LwA + 10 · log10(Q / (4 · π · r²)). Q dice quanto lo spazio attorno concentra il suono: 1 libera, 2 a terra, 4 contro un muro, 8 in un angolo. r è la distanza vera, con il dislivello. Ogni raddoppio di distanza toglie 6 dB.",
      "Più macchine si sommano in energia: 10 · log10 Σ 10^(Lp/10). Due macchine uguali fanno 3 dB in più.",
      "Schermo (formula di Maekawa, nella forma 10 · log10(3 + 20 · N)): N = 2 · δ · f / 343, dove δ è quanto si allunga il percorso passando sopra il bordo. Mai più di 20 dB. Se dalla finestra si vede la macchina, N è negativo e l'effetto va presto a zero.",
      "Differenza = livello con la macchina − livello di fondo. Il limite è 5 dB di giorno e 3 di notte dentro le abitazioni. Non si applica se a finestre aperte il rumore sta sotto 50 dB(A) di giorno e 40 di notte e a finestre chiuse sotto 35 e 25.",
      "Limiti assoluti: il livello si media sulle 16 ore del giorno o sulle 8 della notte e si confronta con quelli della classe acustica."],
    limiti: ["Cortili chiusi e facciate di fronte fanno rimbalzare il suono: il conto lo sottostima. Usa la casella degli echi.", "Lo schermo si considera lungo, pesante e senza fessure: uno corto fa passare il suono ai lati.", "Il limite differenziale non vale per gli impianti fissi a uso comune dell'edificio, per il disturbo dentro lo stesso edificio (art. 4 del decreto): lì contano altre regole.", "Non conta vibrazioni, ronzii a bassa frequenza e vento."],
    fonti: [...REGOLE.fonti.map((f) => [`${f.norma}, ${f.art}`, f.url]), ["Confronto fra formule per gli schermi, con quella di Maekawa (Computation, 2021)", "https://www.mdpi.com/2079-3197/9/12/129/html"], ["Propagazione del suono in campo libero: bilancio di energia su una sfera", null]],
  };

  // ================================================================== 54. percorso dei tubi, neve, condensa
  // ramo: { orizz, disl [m, + se l'interna è più in alto], curve }; o = { mCurva [m per curva o null], margine [quota] }
  function ramo(r, o = {}) {
    const vera = (r.orizz + Math.abs(r.disl)) * (1 + (o.margine || 0));
    return { vera, equivalente: fin(o.mCurva) ? vera + r.curve * o.mCurva : null };
  }
  const L_VAP = 2500;                                   // kJ per kg d'acqua che condensa
  const condensaEstate = (kw, shr) => kw * (1 - shr) * 3600 / L_VAP;                       // kg/h ≈ litri/h
  const condensaInverno = (kwResi, cop, te, ur) => kwResi * (1 - 1 / cop) * B.brina(te, ur).kgPerKwh;   // kg di ghiaccio per ora di lavoro
  const confronta = (v, max) => (!fin(max) ? null : v <= max + 1e-9);

  const tubi = {
    n: 54, id: "tubi", titolo: "Posizione, tubi, neve e condensa", clima: false,
    domanda: "Se l'unità esterna messa lì rispetta i limiti del manuale per i tubi, resta sopra la neve e scarica bene l'acqua.",
    gruppi: [
      { titolo: "Percorso dei tubi del gas", nota: "Misura il percorso seguendo i muri, ad angolo retto. Il dislivello è positivo se l'unità interna sta più in alto dell'esterna.",
        campi: [R("interne", "Unità interne", [{ k: "nome", et: "Dove", tipo: "testo" }, { k: "orizz", et: "Tratto in piano [m]", tipo: "num", min: 0, max: 300, dec: 1 }, { k: "disl", et: "Dislivello [m]", tipo: "num", min: -100, max: 100, dec: 1 }, { k: "curve", et: "Curve", tipo: "num", min: 0, max: 60, dec: 0 }], [["Soggiorno", 6, 2.5, 4], ["Camera", 11, 5.5, 6]], { max: 40 }),
          N("margine", "Da aggiungere per il percorso vero [%]", 15, 0, 60, 0, { aiuto: "Ipotesi di EuGEnio: sul posto i tubi fanno sempre più strada." })] },
      { titolo: "Limiti del manuale", nota: "Cambiano da modello a modello: prendili dal manuale di installazione. Se lasci vuoto, il confronto non si fa.",
        campi: [N("lmin", "Lunghezza minima [m]", null, 0, 30, 1, { facoltativo: true }), N("lmax", "Lunghezza massima per unità [m]", null, 1, 500, 0, { facoltativo: true }), N("mcurva", "Metri equivalenti per curva", null, 0, 5, 2, { facoltativo: true }), N("leqmax", "Lunghezza equivalente massima [m]", null, 1, 500, 0, { facoltativo: true }), N("ltot", "Totale di tutti i tubi, massimo [m]", null, 1, 2000, 0, { facoltativo: true }),
          N("hsu", "Dislivello massimo, esterna più in alto [m]", null, 0, 150, 0, { facoltativo: true }), N("hgiu", "Dislivello massimo, esterna più in basso [m]", null, 0, 150, 0, { facoltativo: true })] },
      { titolo: "Spazio per l'aria", campi: [R("spazi", "Distanze libere attorno all'unità esterna", [{ k: "lato", et: "Lato", tipo: "testo" }, { k: "c", et: "Sul posto [m]", tipo: "num", min: 0, max: 100, dec: 2 }, { k: "min", et: "Minimo del manuale [m]", tipo: "num", min: 0, max: 20, dec: 2, facoltativo: true }], [["Dietro", 0.3, null], ["Davanti", 2, null], ["Di fianco", 0.5, null]], { max: 8 })] },
      { titolo: "Neve e ghiaccio", campi: [N("alt", "Base dell'unità da terra [cm]", 30, 0, 1000, 0), N("neve", "Neve da aspettarsi [cm]", 30, 0, 500, 0, { aiuto: "Esempio: usa il massimo che ricordi sul posto, accumuli del vento compresi." }), N("franco", "Spazio in più per il ghiaccio [cm]", 10, 0, 100, 0, { aiuto: "Ipotesi di EuGEnio: l'acqua dello sbrinamento gela sotto la macchina." })] },
      { titolo: "Acqua di condensa", campi: [N("pf", "Potenza in freddo [kW]", 5.3, 0.5, 1000, 1), N("shr", "Parte che abbassa solo la temperatura [%]", 70, 30, 100, 0, { aiuto: "Rapporto sensibile/totale (SHR) della scheda. Il resto toglie umidità." }), N("ore", "Ore al giorno a piena potenza", 8, 0, 24, 1), N("scarico", "Lunghezza dello scarico [m]", 6, 0, 200, 1), N("pend", "Pendenza dello scarico [%]", 1, 0.2, 10, 1, { aiuto: "Esempio: usa quella chiesta dal manuale." }), N("salto", "Dislivello disponibile per lo scarico [cm]", 10, 0, 5000, 0, { aiuto: "Dall'uscita dell'unità interna al punto di scarico." }),
        N("pc", "Potenza in caldo [kW]", 6, 0.5, 1000, 1), N("cop", "COP con l'aria fredda e umida", 2.8, 1.1, 8, 1), N("te", "Aria esterna umida [°C]", 1, -15, 10, 0), N("ur", "Umidità di quell'aria [%]", 90, 30, 100, 0)] },
    ],
    calcola(v) {
      if (!v.interne.length) return { errore: "Aggiungi almeno un'unità interna." };
      const o = { mCurva: v.mcurva, margine: v.margine / 100 }, rami = v.interne.map((r, i) => ({ nome: r.nome || `Unità ${i + 1}`, disl: r.disl, ...ramo(r, o) })), tot = somma(rami.map((r) => r.vera));
      const lungo = rami.reduce((a, b) => (b.vera > a.vera ? b : a)), corto = rami.reduce((a, b) => (b.vera < a.vera ? b : a)), su = Math.max(0, ...rami.map((r) => r.disl)), giu = Math.max(0, ...rami.map((r) => -r.disl)), eq = Math.max(...rami.map((r) => (fin(r.equivalente) ? r.equivalente : 0)));
      const prove = [["Tubo più corto", corto.vera, v.lmin, fin(v.lmin) ? corto.vera >= v.lmin : null, "almeno"], ["Tubo più lungo", lungo.vera, v.lmax, confronta(lungo.vera, v.lmax), "al più"], ["Tubo più lungo, equivalente", fin(v.mcurva) ? eq : null, v.leqmax, fin(v.mcurva) ? confronta(eq, v.leqmax) : null, "al più"], ["Tutti i tubi insieme", tot, v.ltot, confronta(tot, v.ltot), "al più"], ["Dislivello, esterna più in alto", giu, v.hsu, confronta(giu, v.hsu), "al più"], ["Dislivello, esterna più in basso", su, v.hgiu, confronta(su, v.hgiu), "al più"]];
      const fuori = prove.filter((p) => p[3] === false), mancano = prove.filter((p) => p[3] === null).length, serveAlt = v.neve + v.franco, neveOk = v.alt >= serveAlt;
      const lh = condensaEstate(v.pf, v.shr / 100), lhi = condensaInverno(v.pc, v.cop, v.te, v.ur), serveSalto = v.scarico * v.pend, gravita = v.salto >= serveSalto, stretti = v.spazi.filter((s) => fin(s.min) && s.c < s.min), avvisi = [];
      if (fuori.length) avvisi.push({ testo: `Fuori dai limiti del manuale: ${fuori.map((p) => p[0].toLowerCase()).join("; ")}.`, grave: true });
      if (!neveOk) avvisi.push({ testo: `Con ${fmt(v.neve)} cm di neve la base va alzata da ${fmt(v.alt)} ad almeno ${fmt(serveAlt)} cm: sotto la neve la macchina si ferma o si rovina.`, grave: true });
      if (stretti.length) avvisi.push({ testo: `Spazio insufficiente: ${stretti.map((s) => s.lato || "un lato").join(", ")}. L'aria torna indietro e la resa cala.`, grave: true });
      if (!gravita) avvisi.push({ testo: `Lo scarico ha bisogno di ${fmt(serveSalto, 0)} cm di dislivello e ce ne sono ${fmt(v.salto)}: serve una pompa di condensa o un altro percorso.`, grave: true });
      if (lhi > 0) avvisi.push({ testo: `D'inverno sotto l'unità esterna può cadere circa ${fmt(lhi, 1)} l di acqua per ogni ora di lavoro: va raccolta o dispersa dove non gela su un passaggio.` });
      avvisi.push({ testo: "Lo scarico nel pluviale comune, in strada o verso il vicino può essere vietato: chiedi a condominio e Comune. La pendenza serve solo allo scarico dell'acqua; i tubi del gas possono anche salire, entro i limiti del manuale." });
      return {
        frase: `${fuori.length ? "Questa posizione non rispetta i limiti del manuale che hai scritto" : mancano === prove.length ? "Scrivi i limiti del manuale per sapere se i tubi vanno bene" : mancano ? "I limiti che hai scritto sono rispettati, ne mancano altri" : "I tubi rispettano tutti i limiti scritti"}: il più lungo è di ${fmt(lungo.vera, 1)} m, il dislivello massimo di ${fmt(Math.max(su, giu), 1)} m.`,
        cifre: [{ v: lungo.vera, dec: 1, u: "m", et: "tubo più lungo", nota: lungo.nome }, { v: tot, dec: 1, u: "m", et: "di tubi in tutto", nota: "solo andata, unità per unità" }, { v: Math.max(su, giu), dec: 1, u: "m", et: "di dislivello massimo" }, { v: serveAlt, u: "cm", et: "altezza minima della base", nota: neveOk ? "rispettata" : `ora ${fmt(v.alt)} cm` }, { v: lh, dec: 1, u: "l/h", et: "di condensa d'estate, al massimo" }, { v: lh * v.ore, dec: 0, u: "l/giorno", et: "da scaricare in un giorno pieno" }],
        avvisi, grafici: [],
        tabelle: [{ titolo: "Confronto con il manuale", testa: ["Che cosa", "Esito", "Qui [m]", "Limite [m]", "Regola"], dec: [null, null, 1, 1, null], righe: prove.map((p) => [p[0], p[3] === null ? "manca il dato del manuale" : p[3] ? "va bene" : "fuori", p[1], p[2], p[4]]) },
          { titolo: "Tubi per unità interna", testa: ["Unità", "Lunghezza stimata [m]", "Lunghezza equivalente [m]", "Dislivello [m]"], dec: [null, 1, 1, 1], righe: rami.map((r) => [r.nome, r.vera, r.equivalente, r.disl]), nota: "Nei sistemi con tubo principale e derivazioni il totale vero è più basso: il tratto comune qui è contato per ogni unità." },
          { titolo: "Altri controlli", testa: ["Che cosa", "Esito", "Qui", "Serve"], dec: [null, null, null, null], righe: [["Altezza della base", neveOk ? "va bene" : "troppo bassa", `${fmt(v.alt)} cm`, `${fmt(serveAlt)} cm`], ["Dislivello dello scarico", gravita ? "scende da sola" : "serve una pompa", `${fmt(v.salto)} cm`, `${fmt(serveSalto, 0)} cm`], ...v.spazi.map((s) => [`Spazio libero: ${s.lato || "lato"}`, fin(s.min) ? (s.c >= s.min ? "va bene" : "troppo stretto") : "manca il dato del manuale", `${fmt(s.c, 2)} m`, fin(s.min) ? `${fmt(s.min, 2)} m` : "dal manuale"]), ["Accesso per pulizia e riparazioni", "da controllare", "da guardare sul posto", "sicuro, senza ponteggi"]] }],
      };
    },
    metodo: ["Lunghezza = (tratto in piano + dislivello) · (1 + percentuale in più). Lunghezza equivalente = lunghezza + numero di curve · metri per curva del manuale: le curve frenano il gas come un tubo più lungo.",
      "Condensa d'estate [kg/h] = potenza · (1 − SHR) · 3.600 / 2.500: la parte di potenza che non abbassa la temperatura fa condensare l'acqua dell'aria, e ogni chilo richiede circa 2.500 kJ.",
      "Acqua d'inverno = calore preso dall'aria · ghiaccio per kWh. Il ghiaccio si forma se la batteria, 8 °C più fredda dell'aria, è sotto zero e l'aria è umida.",
      "Neve: base da terra almeno pari alla neve attesa più lo spazio per il ghiaccio. Scarico: dislivello necessario = lunghezza · pendenza."],
    limiti: ["Senza i limiti del manuale la pagina dà solo le misure. Una lunghezza sopra il limite fa perdere potenza o fa decadere la garanzia.", "Il percorso vero si decide sul posto: prendi le lunghezze con un margine di circa un terzo.", "Il gas da aggiungere per i metri di tubo in più è nella pagina «Gas refrigeranti», la potenza persa nei tubi in «VRF e split»."],
    fonti: [["Bilancio di energia e di massa", null], ["Equazioni dell'aria umida: ASHRAE Handbook Fundamentals 2017, cap. 1", null]],
  };

  // ================================================================== 55. zona di rispetto del propano
  // m = { base [m da terra], alt [m], oriz, sopra, sotto [m, null = fino a terra e sotto] }; a = { dist, basso, alto, propria }
  function nellaZona(a, m) {
    const oriz = fin(a.propria) ? a.propria : m.oriz; if (!fin(oriz)) return { esito: null, manca: null, oriz: null };
    const su = m.base + m.alt + (fin(m.sopra) ? m.sopra : 0), giu = fin(m.sotto) ? m.base - m.sotto : -Infinity, alto = Math.max(a.basso, fin(a.alto) ? a.alto : a.basso);
    const quota = a.basso <= su && alto >= giu, dentro = quota && a.dist < oriz;
    return { esito: dentro, manca: dentro ? oriz - a.dist : 0, oriz, su, giu };
  }
  const COSE = [["finestra", "finestra o porta"], ["presa", "presa d'aria"], ["bocca", "bocca di lupo, cantina"], ["pozzetto", "pozzetto, tombino, scarico"], ["fuoco", "fiamma, presa o apparecchio elettrico"], ["confine", "confine o passaggio"]];
  const propano = {
    n: 55, id: "propano", titolo: "Zona di rispetto del propano (R290)", clima: false,
    domanda: "Quali finestre, scarichi e punti di accensione cadono dentro la zona di rispetto scritta nel manuale della macchina.",
    gruppi: [
      { titolo: "Zona di rispetto dal manuale", nota: "EuGEnio non propone distanze: cambiano con modello e quantità di gas, e sono solo nel manuale di installazione. Finché non le scrivi, la pagina dice quanto spazio hai.",
        campi: [N("zoriz", "Distanza in orizzontale [m]", null, 0.1, 50, 2, { facoltativo: true }), N("zsopra", "Sopra la macchina [m]", null, 0, 20, 2, { facoltativo: true }), C("terra", "La zona arriva fino a terra e sotto", true), N("zsotto", "Sotto la base della macchina [m]", null, 0, 20, 2, { facoltativo: true, se: (v) => !v.terra })] },
      { titolo: "Macchina", campi: [N("base", "Base da terra [m]", 0.3, 0, 100, 2), N("altm", "Altezza della macchina [m]", 1, 0.3, 5, 2), N("kg", "Gas nella macchina [kg]", null, 0.05, 100, 2, { facoltativo: true, aiuto: "Sulla targa." })] },
      { titolo: "Che cosa c'è attorno", nota: "Distanza in pianta dal bordo della macchina. Altezze da terra: negative se sotto il livello del terreno. Se il manuale dà una distanza diversa per una cosa (per esempio le fiamme), scrivila nell'ultima colonna.",
        campi: [R("cose", "Aperture, scarichi, punti di accensione", [{ k: "nome", et: "Nome", tipo: "testo" }, { k: "tipo", et: "Che cos'è", tipo: "scelta", voci: COSE }, { k: "dist", et: "Distanza [m]", tipo: "num", min: 0, max: 200, dec: 2 }, { k: "basso", et: "Bordo basso [m]", tipo: "num", min: -20, max: 100, dec: 2 }, { k: "alto", et: "Bordo alto [m]", tipo: "num", min: -20, max: 100, dec: 2, facoltativo: true }, { k: "propria", et: "Distanza sua nel manuale [m]", tipo: "num", min: 0, max: 50, dec: 2, facoltativo: true }],
          [["Finestra cucina", "finestra", 1.2, 1, 2.3, null], ["Bocca di lupo", "bocca", 2.5, -1, 0, null], ["Pozzetto in cortile", "pozzetto", 3, 0, null, null], ["Presa esterna", "fuoco", 1.8, 0.4, null, null]], { max: 40 })] },
    ],
    calcola(v) {
      if (!v.cose.length) return { errore: "Aggiungi almeno un'apertura, uno scarico o un punto di accensione." };
      const storte = v.cose.filter((a) => fin(a.alto) && a.alto < a.basso); if (storte.length) return { errore: `Il bordo alto sta sotto il bordo basso: ${storte.map((a) => a.nome || "una riga").join(", ")}.` };
      const m = { base: v.base, alt: v.altm, oriz: v.zoriz, sopra: v.zsopra, sotto: v.terra ? null : fin(v.zsotto) ? v.zsotto : 0 }, nomi = new Map(COSE), cima = v.base + v.altm;
      const r = v.cose.map((a, i) => ({ ...a, nome: a.nome || `Riga ${i + 1}`, ...nellaZona(a, m), bassa: a.basso < v.base })).sort((a, b) => a.dist - b.dist), dentro = r.filter((a) => a.esito), senza = r.filter((a) => a.esito === null), basse = r.filter((a) => a.bassa && ["bocca", "pozzetto", "presa", "finestra"].includes(a.tipo));
      const utili = r.filter((a) => a.basso <= cima + (fin(v.zsopra) ? v.zsopra : 0)), vicina = utili[0] || r[0], avvisi = [];
      if (dentro.length) avvisi.push({ testo: `Dentro la zona di rispetto: ${dentro.map((a) => a.nome).join(", ")}. Sposta la macchina o chiedi al costruttore una soluzione scritta.`, grave: true });
      if (senza.length) avvisi.push({ testo: "Manca la distanza del manuale: nessun giudizio è possibile. Apri il manuale di installazione del modello alla voce sulla zona di sicurezza o di protezione.", grave: true });
      if (fin(v.zoriz) && !fin(v.zsopra)) avvisi.push({ testo: "Sopra la macchina non hai scritto nessuna distanza: la zona si ferma al bordo alto. Controlla il manuale." });
      if (basse.length) avvisi.push({ testo: `Più in basso della macchina: ${basse.map((a) => a.nome).join(", ")}. Il propano pesa circa una volta e mezza l'aria e scende: questi punti meritano più attenzione anche fuori dalla zona.` });
      avvisi.push({ testo: "Cortili chiusi, nicchie e avvallamenti trattengono il gas: la zona libera da sola non basta. Installa solo chi è abilitato, seguendo il manuale." });
      const lim = fin(v.zoriz) ? v.zoriz : null, zs = cima + (fin(v.zsopra) ? v.zsopra : 0), zg = v.terra ? Math.min(0, ...r.map((a) => a.basso)) : v.base - m.sotto;
      const punti = r.map((a) => [a.dist, a.basso, a.esito]), x = [...punti.map((p) => p[0]), ...(lim ? [0, lim, lim, 0] : [0, 0])], bordo = lim ? [zs, zs, zg, zg] : [], vuoto = punti.map(() => null), coda = (lim ? [0, 0, 0, 0] : [0, 0]).map(() => null);
      // contorno: in alto, sul lato e in basso (due tratti, perché i punti si uniscono in ordine di distanza)
      const serie = [{ nome: "fuori", y: [...punti.map((p) => (p[2] === true ? null : p[1])), ...coda], colore: 2 }, { nome: "dentro la zona", y: [...punti.map((p) => (p[2] === true ? p[1] : null)), ...coda], colore: 1 }, { nome: "macchina", y: [...vuoto, ...(lim ? [cima, null, null, v.base] : [cima, v.base])], colore: 4, punti: false }];
      if (lim) serie.push({ nome: "zona del manuale", y: [...vuoto, bordo[0], bordo[1], bordo[2], null], colore: 3, punti: false, tratto: "6 4" });
      return {
        frase: senza.length === r.length ? `Scrivi le distanze del manuale. Intanto: la cosa più vicina, all'altezza della macchina o più in basso, è «${vicina.nome}» a ${fmt(vicina.dist, 2)} m.` : dentro.length ? `${dentro.length === 1 ? "Una cosa cade" : `${fmt(dentro.length)} cose cadono`} dentro la zona di rispetto: la posizione non va bene così.` : senza.length ? "Le cose con una distanza scritta sono fuori dalla zona; per le altre manca il dato." : "Nessuna delle cose elencate cade dentro la zona di rispetto del manuale.",
        cifre: [{ v: fin(v.zoriz) || dentro.length ? dentro.length : "—", et: "dentro la zona" }, { v: vicina.dist, dec: 2, u: "m", et: "la più vicina", nota: vicina.nome }, ...(dentro.length ? [{ v: Math.max(...dentro.map((a) => a.manca)), dec: 2, u: "m", et: "mancano, nel caso peggiore" }] : []), { v: basse.length, et: "aperture o scarichi più in basso della macchina" }, ...(fin(v.kg) ? [{ v: v.kg * 1000 / 44.1 * 8.314 * 288.15 / 101325, dec: 2, u: "m³", et: "di gas puro se esce tutto", nota: "a 15 °C; mescolato all'aria occupa molto di più" }] : [])],
        avvisi,
        grafici: [{ titolo: "Vista di lato", tipo: "punti", x, serie, legenda: true, assex: "distanza dal bordo della macchina [m]", assey: "altezza da terra [m]", decx: 1, nota: "Ogni punto è il bordo basso di una cosa elencata." }],
        tabelle: [{ titolo: "Una per una", testa: ["Nome", "Esito", "Distanza [m]", "Distanza chiesta [m]", "Mancano [m]", "Bordo basso [m]", "Che cos'è"], dec: [null, null, 2, 2, 2, 2, null], righe: r.map((a) => [a.nome, a.esito === null ? "manca la distanza del manuale" : a.esito ? "dentro la zona" : "fuori", a.dist, a.oriz, a.esito ? a.manca : null, a.basso, nomi.get(a.tipo) || "—"]) }],
      };
    },
    metodo: ["La zona è un blocco attorno alla macchina: largo quanto la distanza orizzontale del manuale, alto fino alla distanza sopra la macchina e, se non dici altro, esteso fino a terra e sotto.",
      "Un'apertura è dentro se la sua distanza in pianta è minore di quella chiesta e se una sua parte sta fra il bordo basso e il bordo alto della zona. Un bordo alto vuoto vale come quello basso.",
      "Il propano ha massa molare 44,1 g/mol contro 29 dell'aria: a pari temperatura pesa 1,52 volte tanto e si raccoglie in basso."],
    limiti: ["Nessuna distanza predefinita, di proposito: una distanza sbagliata è un rischio per le persone.", "Alcuni manuali disegnano zone diverse davanti, di lato e dietro: usa la più grande, o fai un calcolo per lato.", "Non valuta il vento, le regole antincendio per attività particolari e le macchine dentro un locale."],
    fonti: [["Massa molare e legge dei gas perfetti", null], ["Il manuale di installazione della tua macchina", null]],
  };

  // ================================================================== 56. locale tecnico, griglie, aria che torna indietro
  const RHO = 1.2, CP = 1.006;
  const velocita = (m3h, area, libera) => m3h / (3600 * area * libera);
  const areaPer = (m3h, vel, libera) => m3h / (3600 * vel * libera);
  const perdita = (zeta, v) => zeta * RHO * v * v / 2;                                     // Pa
  // canale rettangolare a × b [m]: attrito con coefficiente 0,02 più curve; → Pa
  function canale(m3h, o) { if (!(o.lung > 0)) return { v: 0, pa: 0 }; const v = m3h / (3600 * o.a * o.b), dh = 2 * o.a * o.b / (o.a + o.b); return { v, pa: (0.02 * o.lung / dh + o.curve * o.zc) * RHO * v * v / 2 }; }
  const saltoAria = (kw, m3h) => kw * 3600 / (RHO * CP * m3h);                              // K presi o ceduti dall'aria
  const ritorno = (dT, r) => r * dT / (1 - r);                                             // K in più all'ingresso se una quota r dell'aria uscita rientra
  // o = { m3h, kw (calore scambiato con l'aria), r, resta (portata vera / portata di targa) } → K di peggioramento visti dalla batteria
  function peggio(o) { const base = saltoAria(o.kw, o.m3h), dT = base / o.resta, rit = ritorno(dT, o.r); return { base, dT, ritorno: rit, totale: rit + dT - base }; }

  const locale = {
    n: 56, id: "locale", titolo: "Macchina in un locale o con canali", clima: false,
    domanda: "Quanto devono essere grandi le griglie e quanto costa l'aria che torna indietro, se la macchina sta in un locale o soffia in un canale.",
    gruppi: [
      { titolo: "Macchina", campi: [N("m3h", "Aria della macchina [m³/h]", 10200, 200, 500000, 0), N("prev", "Prevalenza utile del ventilatore [Pa]", null, 0, 1000, 0, { facoltativo: true, aiuto: "Dal manuale. Le macchine da esterno hanno quasi sempre pochi Pa; quelle canalizzabili di più." }), N("pf", "Potenza in freddo [kW]", 30, 1, 5000, 1), N("eer", "EER di targa a 35 °C, acqua 7 °C", 3, 1.5, 7, 2), N("pc", "Potenza in caldo [kW]", 32, 1, 5000, 1), N("cop", "COP di targa a 7 °C, acqua 35 °C", 4, 1.5, 7, 2)] },
      { titolo: "Griglie", nota: "La parte libera è quanta area resta fra le lamelle. Parte libera e resistenza sono esempi: prendili dalla scheda della griglia.",
        campi: [N("ap", "Presa d'aria, area lorda [m²]", 2, 0.02, 200, 2), N("fp", "Presa, parte libera [%]", 60, 10, 100, 0), N("ae", "Uscita, area lorda [m²]", 1.5, 0.02, 200, 2), N("fe", "Uscita, parte libera [%]", 60, 10, 100, 0), N("zeta", "Resistenza di ogni griglia (ζ)", 1.5, 0.2, 10, 1, { aiuto: "Riferita alla velocità nella parte libera." }), N("vmax", "Velocità da non superare [m/s]", 2, 0.5, 8, 1, { aiuto: "Ipotesi di EuGEnio: oltre 2–2,5 m/s crescono rumore, polvere e pioggia aspirata." })] },
      { titolo: "Canale (0 = nessuno)", campi: [N("lung", "Lunghezza [m]", 0, 0, 200, 1), N("ca", "Lato 1 [m]", 1, 0.1, 10, 2, { se: (v) => v.lung > 0 }), N("cb", "Lato 2 [m]", 0.8, 0.1, 10, 2, { se: (v) => v.lung > 0 }), N("curve", "Curve", 1, 0, 20, 0, { se: (v) => v.lung > 0 }), N("zc", "Resistenza di una curva (ζ)", 0.5, 0.1, 3, 1, { se: (v) => v.lung > 0, aiuto: "Esempio: con alette interne è più bassa, ad angolo vivo più alta." })] },
      { titolo: "Aria che torna indietro", campi: [N("ric", "Aria uscita che rientra [%]", 10, 0, 60, 0, { aiuto: "Esempio. Si stima misurando: (T ingresso − T fuori) / (T uscita − T fuori)." }), N("te_e", "Aria esterna d'estate [°C]", 33, 20, 48, 0), N("te_i", "Aria esterna d'inverno [°C]", 3, -20, 15, 0), N("tw_i", "Acqua calda [°C]", 45, 25, 75, 0), N("ore_e", "Ore equivalenti in freddo [h/anno]", 800, 0, 8760, 0), N("ore_i", "Ore equivalenti in caldo [h/anno]", 1400, 0, 8760, 0), N("rend", "Rendimento del ventilatore [%]", 35, 5, 80, 0), N("prezzo", "Prezzo dell'elettricità [€/kWh]", null, 0, 2, 3, { facoltativo: true })] },
    ],
    calcola(v) {
      const fp = v.fp / 100, fe = v.fe / 100, vp = velocita(v.m3h, v.ap, fp), ve = velocita(v.m3h, v.ae, fe), pp = perdita(v.zeta, vp), pe = perdita(v.zeta, ve), cn = canale(v.m3h, { lung: v.lung, a: v.ca, b: v.cb, curve: v.curve, zc: v.zc }), pa = pp + pe + cn.pa;
      const resta = fin(v.prev) && pa > v.prev ? Math.max(0.1, Math.sqrt(v.prev / pa)) : 1, r = v.ric / 100, F = B.frigo({ eer: v.eer, tw: 7, ts: 35, fonte: "aria" }), P = B.pompa({ cop: v.cop, ts: 7, tw: 35 });
      const e0 = F.eer(v.te_e, 7), c0 = P.cop(v.te_i, v.tw_i), conti = (ri, re) => {
        const e = peggio({ m3h: v.m3h, kw: v.pf * (1 + 1 / e0), r: ri, resta: re }), i = peggio({ m3h: v.m3h, kw: v.pc * (1 - 1 / c0), r: ri, resta: re });
        return { e, i, eer: F.eer(v.te_e + e.totale, 7), cop: P.cop(v.te_i - i.totale, v.tw_i) };
      }, K = conti(r, resta);
      const dE = v.pf * v.ore_e * (1 / K.eer - 1 / e0), dI = v.pc * v.ore_i * (1 / K.cop - 1 / c0), vent = v.m3h * resta / 3600 * pa * resta ** 2 / (v.rend / 100) / 1000, dV = vent * (v.ore_e + v.ore_i), kwh = dE + dI + dV, ap = areaPer(v.m3h, v.vmax, fp), ae = areaPer(v.m3h, v.vmax, fe), vPeggio = Math.max(vp, ve, cn.v), avvisi = [];
      if (vp > v.vmax || ve > v.vmax) avvisi.push({ testo: `Griglie piccole: a ${fmt(v.vmax, 1)} m/s servono ${fmt(ap, 2)} m² lordi in presa e ${fmt(ae, 2)} in uscita.`, grave: true });
      if (resta < 1) avvisi.push({ testo: `Il ventilatore dà ${fmt(v.prev)} Pa e ne servono ${fmt(pa)}: l'aria scende a circa il ${fmt(100 * resta)} % e la macchina perde potenza o va in blocco.`, grave: true });
      if (!fin(v.prev)) avvisi.push({ testo: `Griglie e canali chiedono ${fmt(pa)} Pa: controlla sul manuale che la prevalenza utile sia più alta. Molte macchine da esterno non sono fatte per questo.` });
      if (r >= 0.15) avvisi.push({ testo: "Con tanta aria che torna indietro conviene separare presa e uscita: su facciate diverse, o con un canale che porti fuori l'aria usata.", grave: true });
      if (pp > 10) avvisi.push({ testo: `La presa mette il locale in depressione di ${fmt(pp)} Pa: su una porta di 2 m² è una spinta di ${fmt(pp * 2 / 9.81, 1)} kg. L'aria può arrivare da scale e locali vicini.` });
      avvisi.push({ testo: "In un locale chiuso conta anche il gas della macchina: vedi «Gas e volume del locale» nella pagina «Gas refrigeranti». L'acqua dello sbrinamento va raccolta, perché d'inverno il locale può andare sotto zero." });
      const rx = [0, 5, 10, 15, 20, 30, 40, 50], curva = rx.map((x) => conti(x / 100, resta));
      return {
        frase: `L'aria passa a ${fmt(vp, 1)} m/s nella presa e a ${fmt(ve, 1)} nell'uscita. ${kwh > 1 ? `Fra aria che torna indietro e ventilatori il costo è di circa ${fmt(kwh)} kWh l'anno.` : "Il costo in più è trascurabile."}`,
        cifre: [{ v: ap, dec: 2, u: "m²", et: "lordi minimi per la presa", nota: `ora ${fmt(v.ap, 2)} m²` }, { v: ae, dec: 2, u: "m²", et: "lordi minimi per l'uscita", nota: `ora ${fmt(v.ae, 2)} m²` }, { v: pa, dec: 0, u: "Pa", et: "persi in griglie e canale", nota: fin(v.prev) ? `disponibili ${fmt(v.prev)}` : "da confrontare con il manuale" }, { v: kwh, u: "kWh/anno", et: "di elettricità in più" }, { v: v.te_e + K.e.totale, dec: 1, u: "°C", et: "aria che la macchina «sente» d'estate", nota: `fuori ${fmt(v.te_e)} °C; confronta con il limite di lavoro` }, ...(fin(v.prezzo) ? [{ v: kwh * v.prezzo, u: "€/anno", et: "di spesa in più" }] : [])],
        avvisi,
        grafici: [{ titolo: "Quanto cala la resa se l'aria torna indietro", tipo: "linee", x: rx, serie: [{ nome: "freddo", y: curva.map((k) => 100 * k.eer / e0), colore: 2 }, { nome: "caldo", y: curva.map((k) => 100 * k.cop / c0), colore: 1 }], assex: "aria che rientra [%]", assey: "% della resa", decx: 0, zero: false }],
        tabelle: [{ titolo: "Aria, tratto per tratto", testa: ["Tratto", "Velocità [m/s]", "Pressione persa [Pa]"], dec: [null, 1, 1], righe: [["Griglia di presa", vp, pp], ...(v.lung > 0 ? [["Canale", cn.v, cn.pa]] : []), ["Griglia di uscita", ve, pe]] },
          { titolo: "Effetto sulla macchina", testa: ["Modo", "Salto di temperatura dell'aria [°C]", "Peggioramento [°C]", "Resa senza problemi", "Resa qui", "Elettricità in più [kWh/anno]"], dec: [null, 1, 1, 2, 2, 0], righe: [["Freddo", K.e.dT, K.e.totale, e0, K.eer, dE], ["Caldo", K.i.dT, K.i.totale, c0, K.cop, dI], ["Ventilatori", null, null, null, null, dV]] }],
      };
    },
    metodo: ["Velocità = portata / (3.600 · area · parte libera). Area minima = portata / (3.600 · velocità voluta · parte libera).",
      "Pressione persa in una griglia = ζ · 1,2 · v² / 2. Nel canale si somma l'attrito (coefficiente 0,02) e una perdita per ogni curva.",
      "Se serve più pressione di quella disponibile, l'aria scende: portata = targa · √(disponibile / necessaria). È prudente, perché con meno aria il ventilatore spinge un po' di più.",
      "Salto dell'aria = calore scambiato · 3.600 / (1,2 · 1,006 · portata). Se una quota r dell'aria uscita rientra, all'ingresso l'aria è spostata di r · salto / (1 − r): il ritorno scalda l'aria che poi esce ancora più calda.",
      "Con meno aria il salto cresce e la batteria lavora a una temperatura peggiore degli stessi gradi. La resa segue il ciclo di Carnot tarato sulla targa."],
    limiti: ["La quota che torna indietro dipende da muri, vento e distanza fra le bocche: qui la scrivi tu. Si conosce solo misurando.", "Per macchine aria-aria le rese sono approssimate: il conto usa acqua a 7 °C e quella calda scritta.", "L'attrito con superfici ruvide, sporche o flessibili è più alto.", "Non conta il rumore nelle griglie."],
    fonti: [["Bilancio di energia e di massa, perdite di carico dei fluidi", null]],
  };

  const API = { strumenti: [rumore, tubi, propano, locale], REGOLE, maekawa, sorgente, differenziale, distanzaPer, leq, ramo, condensaEstate, condensaInverno, nellaZona, velocita, areaPer, perdita, canale, saltoAria, ritorno, peggio };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
