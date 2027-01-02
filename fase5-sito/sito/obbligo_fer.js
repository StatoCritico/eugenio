"use strict";
// Obbligo di fonti rinnovabili negli edifici (26/12/2026): potenza elettrica minima e quote dei consumi, dallo Stato e
// dalla Regione. Funzione pura, senza DOM, usata da edificio3d.js (Edifici › Obblighi di legge, Fotovoltaico › D.Lgs.
// 199/2021) e dalle prove con Node: una sola funzione, così le pagine non si contraddicono.
//
//  EUGENIO_OBBLIGO.calcola({
//    superficie,            m² in pianta dell'edificio (proiezione al suolo della sagoma, senza pertinenze)
//    superficieRegionale,   m² con la definizione della Regione, se diversa (Lombardia: copertura vista dall'alto, sporti compresi)
//    intervento,            chiave di INTERVENTI; una chiave sconosciuta è un errore
//    pubblico: false,
//    data: "AAAA-MM-GG",    richiesta del titolo edilizio; predefinita oggi
//    regione: "08",         codice ISTAT della regione (regioneDaIstat(istat del comune)) o null
//    usoLombardo: null,     chiave di USI_LOMBARDI (dal 1/1/2027, nuove costruzioni e ampliamenti)
//    superficieAmpliata,    m² in pianta della parte ampliata (solo intervento "ampliamento")
//    alloggi, superficieClimatizzata, residenziale: true,   Emilia-Romagna, titoli fino al 2/8/2026
//    centroStorico: false,  riduzioni regionali e della zona A: si calcolano ma vale comunque il minimo nazionale
//    millesimi: null,       da 1 a 1000
//  }) → {
//    data, intervento, nomeIntervento, superficie, pubblico, regione: { codice, nome } | null,
//    esito: "obbligo" | "nessuno" | "verificare",      il più severo tra Stato e Regione
//    k, kw, kwMinimo, quote: { acs, totale },          valori da rispettare (voce per voce il più alto); kwMinimo per eccesso a 0,1
//    norma,                                            da dove viene la potenza (o l'esito)
//    nazionale: regime, regionale: regime | null,      regime = { esito, k, kw, kwMinimo, quote, norma, note }
//    millesimi: { valore, kw, nota } | null, note: [testi], avvisi: [testi] }
//  norma = { nome, punto, indirizzo, dal, al }          quote in per cento o null
//
// Testi letti il 26/12/2026 sulle fonti ufficiali (Normattiva, Regione Emilia-Romagna e suo Bollettino, Regione
// Lombardia). Valori di atti normativi: non coperti da diritto d'autore.
(function (radice) {
  const LETTO = "26/12/2026";
  const INTERVENTI = {
    nuovo: "nuova costruzione",
    demolizione: "demolizione e ricostruzione",
    rilevante: "ristrutturazione rilevante (oltre 1.000 m² utili, rifacimento integrale dell'involucro)",
    primo: "ristrutturazione importante di primo livello",
    secondo: "ristrutturazione importante di secondo livello",
    impianto: "ristrutturazione dell'impianto termico",
    riqualificazione: "riqualificazione energetica dell'involucro (fino al 25 %)",
    ampliamento: "ampliamento o recupero di volumi",
    generatore: "sola sostituzione del generatore o manutenzione",
  };
  const USI_LOMBARDI = {
    vendita: { nome: "grande struttura di vendita", k: 0.06 },
    logistica: { nome: "logistica o deposito fino a 3 ettari", k: 0.06 },
    logistica_grande: { nome: "logistica o deposito oltre 3 ettari", k: 0.08 },
    centro_dati: { nome: "centro dati", k: 0.08 },
  };
  // province (prime tre cifre del codice ISTAT del comune) → regione
  const REGIONI = {
    "01": ["Piemonte", "001-006 096 103"], "02": ["Valle d'Aosta", "007"], "03": ["Lombardia", "012-020 097 098 108"],
    "04": ["Trentino-Alto Adige", "021 022"], "05": ["Veneto", "023-029"], "06": ["Friuli-Venezia Giulia", "030-032 093"],
    "07": ["Liguria", "008-011"], "08": ["Emilia-Romagna", "033-040 099"], "09": ["Toscana", "045-053 100"], "10": ["Umbria", "054 055"],
    "11": ["Marche", "041-044 109"], "12": ["Lazio", "056-060"], "13": ["Abruzzo", "066-069"], "14": ["Molise", "070 094"],
    "15": ["Campania", "061-065"], "16": ["Puglia", "071-075 110"], "17": ["Basilicata", "076 077"], "18": ["Calabria", "078-080 101 102"],
    "19": ["Sicilia", "081-089"], "20": ["Sardegna", "090-092 095 111-119"],
  };
  function regioneDaIstat(istat) {
    const p = parseInt(String(istat || "").slice(0, 3), 10);
    if (!/^\d{6}$/.test(String(istat || ""))) return null;
    for (const [cod, [, province]] of Object.entries(REGIONI))
      if (province.split(" ").some((x) => { const [a, b = a] = x.split("-").map(Number); return p >= a && p <= b; })) return cod;
    return null;
  }

  const N28 = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2011-03-03;28!vig=2022-06-12";
  const N199_V1 = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-11-08;199!vig=2026-02-03";
  const N199 = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2021-11-08;199!vig=";
  const ER1261 = "https://bur.regione.emilia-romagna.it/area-bollettini/bollettini-in-lavorazione/n-231-del-28-07-2022-parte-seconda.2022-07-28.1876915776/bollettino_view/++widget++form.widgets.pdf_firmato/@@download";
  const ER792 = "https://energia.regione.emilia-romagna.it/riqualificazione-edifici-e-certificazione-energetica/normativa/normativa-regionale/certificazione-energetica/dgr_792_2026_versione-con-modifiche.pdf/@@download/file";
  const LO6437 = "https://www.regione.lombardia.it/ambiente-e-territorio/energia/impianti-termici-edilizia-sostenibile-e-certificazione-energeti/disposizioni-per-efficienza-energetica-degli-edifici";

  const q = (acs, totale = acs) => ({ acs, totale });
  const NO = "nessuno";
  // Regole nazionali: dal primo giorno a quello compreso. valori: intervento → [k, quote] o NO
  // Il D.Lgs. 28/2011 scrive P = S / K (K = 80, 65, 50): qui k = 1/K
  const r28 = (dal, al, K, tot, note = []) => ({ dal, al, nome: "D.Lgs. 28/2011", punto: "art. 11 e Allegato 3", indirizzo: N28,
    pubblico: { potenza: 1.1, quote: "per", valore: 1.1 }, zonaA: true, note,
    valori: { nuovo: [1 / K, q(50, tot)], demolizione: [1 / K, q(50, tot)], rilevante: [1 / K, q(50, tot)], primo: NO, secondo: NO, impianto: NO, ampliamento: NO, generatore: NO } });
  const NAZIONALI = [
    r28("2012-05-31", "2013-12-31", 80, 20), r28("2014-01-01", "2016-12-31", 65, 35),
    r28("2017-01-01", "2017-12-31", 50, 35, ["Per i titoli chiesti nel 2017 ma rilasciati dal 1/1/2018 la quota complessiva è il 50 %: la lettera c) del punto 1 parla di titolo «rilasciato»."]),
    r28("2018-01-01", "2022-06-12", 50, 50),
    { dal: "2022-06-13", al: "2026-08-02", nome: "D.Lgs. 199/2021", punto: "art. 26 e Allegato III, testo fino al 3/2/2026", indirizzo: N199_V1,
      pubblico: { potenza: 1.1, quote: "piu", valore: 5 }, note: [],
      valori: { nuovo: [0.05, q(60)], demolizione: [0.025, q(60)], rilevante: [0.025, q(60)], primo: NO, secondo: NO, impianto: NO, ampliamento: NO, generatore: NO } },
    { dal: "2026-08-03", al: null, nome: "D.Lgs. 199/2021 come modificato dal D.Lgs. 5/2026", punto: "art. 26 e Allegato III, sez. B", indirizzo: N199,
      pubblico: { potenza: 1.1, quote: "piu", valore: 5 }, note: [],
      valori: { nuovo: [0.05, q(60)], demolizione: [0.05, q(60)], rilevante: [0.025, q(40)], primo: [0.025, q(40)], secondo: [0.025, q(null, 15)],
        impianto: [0.025, q(null, 15)], ampliamento: NO, generatore: NO } },
  ];
  // Emilia-Romagna: DGR 967/2015 come modificata dalla DGR 1261/2022 (nuovi e rilevanti) e dalla DGR 792/2026
  const erVecchia = (dal, al, tot) => ({ dal, al, nome: "DGR Emilia-Romagna 1261/2022", punto: "Allegato 2, punti B.7.1, B.7.2 e D.3", indirizzo: ER1261,
    pubblico: { potenza: 1.1, quote: "per", valore: 1.1 }, storico: true, minimoAlloggi: true, note: [],
    valori: { nuovo: [0.05, q(tot)], demolizione: [0.05, q(tot)], rilevante: [0.05, q(tot)], primo: NO, secondo: NO, impianto: [null, q(50, null)], ampliamento: NO, generatore: NO } });
  const REGIONALI = {
    "08": [
      erVecchia("2022-07-29", "2023-12-31", 60), erVecchia("2024-01-01", "2025-12-31", 70), erVecchia("2026-01-01", "2026-08-02", 80),
      { dal: "2026-08-03", al: null, nome: "DGR Emilia-Romagna 792/2026", punto: "Allegato 2, punti B.7, C.3 e D.3", indirizzo: ER792,
        pubblico: { potenza: 1.1, quote: "er", valore: null }, storico: true, note: [],
        valori: { nuovo: [0.05, q(80)], demolizione: [0.05, q(80)], rilevante: [0.025, q(80)], primo: [0.025, q(40)], secondo: [0.025, q(null, 15)],
          impianto: [0.025, q(50, 15)], ampliamento: [0.05, q(80)], generatore: NO } },
    ],
    "03": ((base) => [{ ...base, dal: "2026-06-03", al: "2026-12-31" },
      { ...base, dal: "2027-01-01", al: null, usi: true, valori: { ...base.valori, nuovo: [0.05, q(65)], demolizione: [0.05, q(65)], ampliamento: [0.05, q(65)] } }])({
      nome: "Decreto Lombardia 6437/2026 (DGR XII/6153/2026)", punto: "punti 6.14, 6.16, 6.27, 7.2 e 9.3", indirizzo: LO6437,
      pubblico: { potenza: 1.1, quote: "piu", valore: 5 }, note: [],
      valori: { nuovo: [0.05, q(60)], demolizione: [0.05, q(60)], rilevante: [0.025, q(50)], primo: [0.025, q(50)], secondo: [0.025, q(null, 15)],
        impianto: [0.025, q(null, 15)], ampliamento: [0.05, q(60)], generatore: NO } }),
  };

  const tondo = (x) => Math.round(x * 1e6) / 1e6;
  const perEccesso = (kw) => (kw === null ? null : Math.ceil(Math.round(kw * 1e6) / 1e5) / 10);
  function quotePubblico(quote, p, intervento) {
    if (p.quote === "per") return q(quote.acs === null ? null : tondo(quote.acs * p.valore), quote.totale === null ? null : tondo(quote.totale * p.valore));
    if (p.quote === "piu") return q(quote.acs === null ? null : quote.acs + p.valore, quote.totale === null ? null : quote.totale + p.valore);
    // Emilia-Romagna dal 3/8/2026: nuovi e rilevanti +10 % (80 → 88), gli altri +5 punti; l'ACS al 50 % degli impianti non cambia
    if (["nuovo", "demolizione", "rilevante", "ampliamento"].includes(intervento)) return q(tondo(quote.acs * 1.1), tondo(quote.totale * 1.1));
    return q(intervento === "primo" ? quote.acs + 5 : quote.acs, quote.totale + 5);
  }
  function regime(lista, o) {
    const r = lista.find((x) => o.data >= x.dal && (!x.al || o.data <= x.al));
    if (!r) return null;
    const v = r.valori[o.intervento] ?? NO, note = [...r.note];
    const norma = { nome: r.nome, punto: r.punto, indirizzo: r.indirizzo, dal: r.dal, al: r.al };
    if (v === NO) return { esito: NO, k: null, kw: null, kwMinimo: null, quote: q(null, null), norma, note };
    let [k, quote] = v, esito = "obbligo", S = o.superficie;
    if (r.usi && o.usoLombardo && ["nuovo", "demolizione", "ampliamento"].includes(o.intervento)) {
      k = USI_LOMBARDI[o.usoLombardo].k;
      note.push(`Uso particolare lombardo (${USI_LOMBARDI[o.usoLombardo].nome}): k sale a ${String(k).replace(".", ",")} dal 1/1/2027 (punto 6.27).`);
    }
    if (o.intervento === "ampliamento") {                 // solo regionali: si calcola sulla sola parte ampliata
      S = o.superficieAmpliata > 0 ? o.superficieAmpliata : null;
      if (!(r.usi && o.usoLombardo)) esito = "verificare";
    }
    let kw = k === null || S === null ? null : k * S;
    if (r.minimoAlloggi && kw !== null) {
      const altro = o.residenziale ? (o.alloggi > 0 ? o.alloggi : null) : o.superficieClimatizzata > 0 ? 0.5 * o.superficieClimatizzata / 100 : null;
      if (altro !== null) kw = Math.max(kw, altro);
      note.push(`Emilia-Romagna, titoli fino al 2/8/2026: la potenza non può scendere nemmeno sotto 1 kW per alloggio (0,5 kW ogni 100 m² climatizzati negli edifici non residenziali)${altro === null ? "; qui il numero di alloggi o la superficie climatizzata non sono indicati, quindi questo limite non è verificato" : ""}.`);
    }
    if (o.pubblico) { if (kw !== null) kw *= r.pubblico.potenza; quote = quotePubblico(quote, r.pubblico, o.intervento); }
    if (o.centroStorico && (r.storico || r.zonaA)) {
      // Emilia-Romagna: potenza e quote dimezzate (non l'ACS al 50 % degli impianti); D.Lgs. 28/2011, zona A: solo le quote
      if (r.storico && kw !== null) kw /= 2;
      const meta = (x) => (x === null ? null : tondo(x / 2));
      quote = q(o.intervento === "impianto" ? quote.acs : meta(quote.acs), meta(quote.totale));
    }
    if (kw !== null) kw = tondo(kw);
    return { esito, k, kw, kwMinimo: perEccesso(kw), quote, norma, note };
  }

  const isoOggi = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const maggiore = (a, b) => (a === null ? b : b === null ? a : Math.max(a, b));
  const itData = (d) => d.split("-").map(Number).reverse().join("/");

  function calcola(opz = {}) {
    const o = { pubblico: false, usoLombardo: null, centroStorico: false, residenziale: true, millesimi: null, regione: null, ...opz };
    o.data = o.data || isoOggi();
    o.superficie = Number(o.superficie);
    if (!(o.superficie > 0)) throw new Error("superficie in pianta mancante");
    if (!Object.prototype.hasOwnProperty.call(INTERVENTI, o.intervento)) throw new Error(`tipo di intervento sconosciuto: ${o.intervento}`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(o.data) || Number.isNaN(Date.parse(o.data))) throw new Error(`data del titolo non valida: ${o.data}`);
    if (o.usoLombardo && !USI_LOMBARDI[o.usoLombardo]) throw new Error(`uso lombardo sconosciuto: ${o.usoLombardo}`);
    if (o.millesimi !== null && !(o.millesimi > 0 && o.millesimi <= 1000)) throw new Error("i millesimi vanno da 1 a 1000");
    const nomeRegione = o.regione && REGIONI[o.regione] ? REGIONI[o.regione][0] : null;
    const note = [], avvisi = [];
    const naz = regime(NAZIONALI, o);
    const reg = REGIONALI[o.regione] ? regime(REGIONALI[o.regione], o.superficieRegionale > 0 ? { ...o, superficie: Number(o.superficieRegionale) } : o) : null;

    if (!naz) avvisi.push("Per i titoli chiesti prima del 31/5/2012 valevano regole che EuGEnio non calcola.");
    if (!nomeRegione) avvisi.push("Regione non riconosciuta: è mostrato solo il minimo nazionale. Le Regioni possono alzarlo.");
    else if (!REGIONALI[o.regione]) avvisi.push(`${nomeRegione}: è mostrato solo il minimo nazionale. La Regione o la Provincia autonoma può averlo alzato (art. 26, comma 7): controlla le sue norme. EuGEnio ha verificato solo Emilia-Romagna e Lombardia.`);
    else if (!reg) avvisi.push(`${nomeRegione}: le regole regionali valide il ${itData(o.data)} non sono comprese (ci sono dal ${itData(REGIONALI[o.regione][0].dal)}); è mostrato solo il minimo nazionale.`);
    avvisi.push("I regolamenti comunali possono chiedere di più: non sono compresi.");

    // voce per voce vale il più alto fra Stato e Regione
    const n = naz || { esito: "verificare", k: null, kw: null, quote: q(null, null), norma: null, note: [] }, r = reg || { esito: NO, k: null, kw: null, quote: q(null, null), norma: null, note: [] };
    const daRegione = !!reg && (r.kw !== null ? n.kw === null || r.kw >= n.kw : n.kw === null && r.esito !== NO);
    const kw = maggiore(n.kw, r.kw);
    const esito = [n.esito, r.esito].includes("obbligo") ? "obbligo" : [n.esito, r.esito].includes("verificare") ? "verificare" : NO;
    note.push(...n.note, ...r.note);
    if (reg && naz && ((r.kw !== null && n.kw !== null && r.kw < n.kw) || (r.quote.totale !== null && n.quote.totale !== null && r.quote.totale < n.quote.totale)))
      note.push("La Regione è meno severa dello Stato su almeno una voce: la legge nazionale le permette solo aumenti (art. 26, comma 7), quindi vale il minimo nazionale.");

    // spiegazioni per intervento e data
    const nuova = o.data >= "2026-08-03";
    if (naz && o.data < "2022-06-13") note.push(o.centroStorico ? "Zona A (centri storici): quote dimezzate dal D.Lgs. 28/2011, art. 11; la potenza no." : "Nelle zone A (centri storici) il D.Lgs. 28/2011, art. 11, dimezza le quote, non la potenza: qui non è applicato.");
    if (o.intervento === "demolizione") note.push(nuova
      ? "Demolizione e ricostruzione contata come nuova costruzione (k = 0,05): lo scrivono il DM 26/6/2015 aggiornato, l'Emilia-Romagna e la Lombardia; l'Allegato III non la nomina. Il DM e la DGR lombarda 6153/2026 sono stati letti su copie, non sulla Gazzetta e sul BURL."
      : o.data >= "2022-06-13" ? "Demolizione e ricostruzione: fino al 2/8/2026 la definizione nazionale la mette tra le ristrutturazioni rilevanti di edifici esistenti, quindi k = 0,025. È una nostra lettura." : "Demolizione e ricostruzione: ristrutturazione rilevante (D.Lgs. 28/2011, art. 2).");
    if (o.intervento === "primo" && naz && !nuova) note.push("Fino al 2/8/2026 lo Stato chiedeva le rinnovabili solo per nuove costruzioni e ristrutturazioni rilevanti: se l'edificio supera 1.000 m² utili e si rifà tutto l'involucro scegli «ristrutturazione rilevante».");
    if (o.intervento === "rilevante" && nuova) note.push("Dal 3/8/2026 l'Allegato III parla di ristrutturazioni importanti: per lo Stato quella rilevante è contata come primo livello.");
    if (o.intervento === "impianto" && nuova) note.push("Per l'impianto termico l'obbligo vale ove tecnicamente, economicamente e funzionalmente fattibile (art. 26, comma 1).");
    if (o.intervento === "riqualificazione") note.push("Lavori su non più del 25 % dell'involucro, senza rifare l'impianto: le regole lette non chiedono rinnovabili. Se rifai anche l'impianto termico scegli «ristrutturazione dell'impianto termico».");
    if (o.intervento === "generatore") note.push("Sostituire il solo generatore con uno dello stesso tipo non è ristrutturazione dell'impianto termico, che richiede di modificare in modo sostanziale tutti i sistemi presenti (indicazioni del MASE del 12/6/2026, lette su una copia: l'originale sul sito del Ministero non è stato aperto).");
    if (o.intervento === "ampliamento") {
      note.push("Per lo Stato ampliamenti e recuperi di volumi non hanno obblighi di rinnovabili; una nuova unità accatastata a parte è invece un nuovo edificio (indicazioni del MASE del 12/6/2026, lette su una copia: l'originale sul sito del Ministero non è stato aperto).");
      if (o.regione === "08" && reg && reg.esito !== NO) note.push("Emilia-Romagna: un ampliamento oltre il 15 % del volume o oltre 500 m³ segue i requisiti dei nuovi edifici, sulla sola parte ampliata (Atto, art. 3, comma 3); sotto questi limiti valgono quelli delle ristrutturazioni. Che valga anche per le rinnovabili è una nostra lettura: chiedi conferma.");
      if (o.regione === "03" && reg) note.push("Lombardia: l'obbligo c'è per gli ampliamenti oltre il 15 % del volume o oltre 500 m³ con un impianto nuovo dedicato, sulla sola parte ampliata (punto 9.3); dal 2027 per vendita, logistica e centri dati vale per ogni ampliamento (punto 6.27).");
      if (reg && reg.esito !== NO && !(o.superficieAmpliata > 0)) note.push("Scrivi la superficie in pianta della parte ampliata per avere la potenza.");
    }
    if (o.regione === "08" && reg) {
      if (o.intervento === "impianto" || o.intervento === "secondo") {
        if (o.intervento === "impianto") note.push("Emilia-Romagna: il 50 % dell'acqua calda non si applica sotto 40 litri al giorno, o se non è praticabile o conveniente (con la motivazione nella relazione).");
        else if (nuova) note.push("Emilia-Romagna: se si installa o si ristruttura anche l'impianto termico si aggiunge il 50 % dell'acqua calda sanitaria (punto C.3.1; escluso sotto 40 litri al giorno o se non conveniente).");
      }
      if (o.pubblico && ["nuovo", "demolizione", "rilevante"].includes(o.intervento)) note.push("Emilia-Romagna, edifici pubblici: le quote sono «incrementate del 10 %», cioè moltiplicate per 1,1.");
      if (!o.centroStorico) note.push("Emilia-Romagna: nei centri storici la delibera dimezza potenza e quote; la riduzione non è applicata, perché la legge nazionale permette alle Regioni solo aumenti.");
    }
    if (o.regione === "03" && reg) note.push("Lombardia: la superficie è la proiezione al suolo della copertura vista dall'alto, sporti compresi, senza i balconi scoperti e le pertinenze: può essere più grande di quella della sagoma.");
    if (naz && esito !== NO) {
      note.push(`Riscaldatori elettrici diretti (effetto Joule) alimentati da rinnovabili non valgono per le quote${o.regione === "03" && reg ? "" : nuova ? `, salvo unità in classe ${o.regione === "08" && o.data >= "2026-11-21" ? "A" : "B o superiore"}` : ""}.`);
      note.push("Con una rete di teleriscaldamento efficiente che copre tutto il fabbisogno restano fuori le quote, non la potenza.");
    }

    const codice = nomeRegione ? { codice: o.regione, nome: nomeRegione } : null;
    const millesimi = o.millesimi === null || kw === null ? null : { valore: o.millesimi, kw: tondo(kw * o.millesimi / 1000),
      nota: o.regione === "03" && reg ? "Lombardia: potenza sull'intero edificio, ripartita per millesimi di proprietà (punti 6.14 e 7.2)."
        : "La potenza si calcola sull'intero edificio. La ripartizione per millesimi è scritta solo nelle regole lombarde: qui è una lettura per analogia." };
    if (millesimi) note.push(millesimi.nota);
    return { data: o.data, intervento: o.intervento, nomeIntervento: INTERVENTI[o.intervento], superficie: o.superficie, pubblico: !!o.pubblico, regione: codice,
      esito, k: kw === null ? null : daRegione ? r.k : n.k, kw, kwMinimo: perEccesso(kw),
      quote: q(maggiore(n.quote.acs, r.quote.acs), maggiore(n.quote.totale, r.quote.totale)), norma: daRegione ? r.norma : n.norma,
      nazionale: naz, regionale: reg, millesimi, note, avvisi, letto: LETTO };
  }

  // H'T massimo (02/01/2027): quando la legge lo chiede e con quale tabella del DM 26/6/2015 aggiornato dal DM 28/10/2025 (Allegato 1,
  // Appendice A, par. 2.1), secondo l'intervento e la data del titolo. ampliamento: "nuovo" (oltre il 15 % o 500 m³, o unità nuova) | "esistente" | null
  // → { tabella: 10 | 11 | null, parte: "edificio" | "nuova", testo }
  const DAL_DM_2025 = "2026-06-03";
  function requisitoHt({ intervento, data = null, ampliamento = null }) {
    const si = (tabella, parte = "edificio", testo = "") => ({ tabella, parte, testo }), no = (testo) => ({ tabella: null, parte: "edificio", testo });
    if ((data || isoOggi()) < DAL_DM_2025) return no(`titolo chiesto prima del 3/6/2026: valgono le tabelle del DM 26/6/2015, non comprese${intervento === "secondo" ? " (allora la verifica c'era anche per il secondo livello)" : ""}`);
    if (intervento === "nuovo" || intervento === "demolizione") return si(10);
    if (intervento === "primo") return si(11);
    if (intervento === "rilevante") return si(11, "edificio", "se si rifà anche l'impianto dell'intero edificio (primo livello)");
    if (intervento === "ampliamento") return ampliamento === "nuovo" ? si(10, "nuova") : ampliamento === "esistente" ? no("non richiesto: ampliamento sotto il 15 % e i 500 m³, con le regole degli edifici esistenti")
      : si(10, "nuova", "solo oltre il 15 % del volume o 500 m³, sulla sola parte nuova");
    return no(`non richiesto per ${intervento === "secondo" ? "il secondo livello (titoli dal 3/6/2026)" : intervento === "impianto" ? "il solo impianto" : intervento === "generatore" ? "il solo generatore" : "la riqualificazione energetica"}`);
  }

  const API = { calcola, requisitoHt, DAL_DM_2025, regioneDaIstat, nomeRegione: (c) => (REGIONI[c] ? REGIONI[c][0] : null), INTERVENTI, USI_LOMBARDI, LETTO };
  radice.EUGENIO_OBBLIGO = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
