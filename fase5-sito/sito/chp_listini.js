"use strict";
// Cogenerazione › Calcolo CHP: «Riempi dai listini» (30/12/2026). Propone i prezzi dell'elettricità acquistata (F1, F2, F3)
// e del gas leggendo solo dati/prezzi/indici.json, lo stesso file della pagina Indici dei prezzi. Nessuna borsa: gli indici
// ammessi sono quattro (AMMESSI), tutto il resto si ignora anche se comparisse nel file.
//
//  proposte({ regione, provincia, consumi, tipoSoggetto, url }) → Promise di un elenco di
//     { campo, valore, unita, fonte, data, licenza, nota, offerta, titolo, predefinita, mesi }
//  calcola(dati, { regione, provincia, consumi, tipoSoggetto }) → lo stesso elenco, dal file già letto (senza rete)
//     regione    nome («Emilia-Romagna») o codice ISTAT («08»); provincia: nome o sigla, serve solo in Lombardia e Lazio
//     tipoSoggetto  come in campi.json; vuoto = ente pubblico
//     consumi    { mesiFasce: 12 × [F1, F2, F3] kWh, gas: 12 Sm³ } (come li dà chp_consumi.js): pesano i mesi. Senza,
//                media semplice dei mesi
//  Le voci con la stessa `offerta` vanno insieme; `predefinita` segna quella da mettere nei campi, le altre si offrono
//  in alternativa. `valore` null = il listino non dà un prezzo finito: la nota dice che va scritto a mano.
//
// Unità: i listini elettrici sono in €/MWh e diventano €/kWh; il gas di Intercent-ER è già in €/Sm³; PSV e PFOR sono in
// €/MWh sul potere calorifico superiore e diventano €/Sm³ con 0,03852 GJ/Sm³ ÷ 3,6 = 0,0107 MWh/Sm³, il valore con cui
// ARERA pubblica lo stesso indice nelle due unità.
(function (radice) {
  const URL_INDICI = "dati/prezzi/indici.json";
  const PCS_GJ_SMC = 0.03852, MWH_SMC = PCS_GJ_SMC / 3.6;
  const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const AMMESSI = [
    { id: /^intercenter-ee/, tipo: "ele", regione: "emilia romagna", unita: ["€/MWh"] },
    { id: /^consip-ee/, tipo: "ele", unita: ["€/MWh"] },
    { id: /^intercenter-gn/, tipo: "gas", regione: "emilia romagna", unita: ["€/Smc", "€/Sm³"] },
    { id: /^psv-da-arera$/, tipo: "indice", unita: ["€/MWh"] },
    { id: /^pfor$/, tipo: "indice", unita: ["€/MWh"] },
  ];
  const REGIONI = { "01": "piemonte", "02": "valle d aosta", "03": "lombardia", "04": "trentino alto adige", "05": "veneto", "06": "friuli venezia giulia",
    "07": "liguria", "08": "emilia romagna", "09": "toscana", 10: "umbria", 11: "marche", 12: "lazio", 13: "abruzzo", 14: "molise", 15: "campania",
    16: "puglia", 17: "basilicata", 18: "calabria", 19: "sicilia", 20: "sardegna" };
  const ELE_ESCLUSI = "È il prezzo della sola energia: mancano perdite di rete, dispacciamento, trasporto, oneri di sistema, accise e IVA. "
    + "Il campo chiede il costo pieno senza accise e IVA: aggiungi le quote per kWh della bolletta, altrimenti il risparmio risulta più basso del vero.";
  const GAS_ESCLUSI = "È il prezzo della sola materia prima: mancano trasporto, distribuzione, oneri, accise e IVA. Aggiungi le quote per Sm³ della bolletta (senza accise e IVA).";
  const norma = (t) => String(t === null || t === undefined ? "" : t).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  const eNum = (x) => typeof x === "number" && Number.isFinite(x);
  const tondo = (x, d) => Math.round(x * 10 ** d) / 10 ** d;

  function nomeRegione(r) {
    const t = norma(r);
    if (/^\d{1,2}$/.test(t)) return REGIONI[t.padStart(2, "0")] || "";
    if (t.startsWith("valle d aosta")) return "valle d aosta";
    if (t.startsWith("trentino")) return "trentino alto adige";
    if (t.startsWith("friuli")) return "friuli venezia giulia";
    return t;
  }

  // ------------------------------------------------------------------ mesi
  // ultimi 12 mesi con il prezzo di tutte le serie, fino al mese del file: [[anno, mese 0-11], …] dal più vecchio
  function mesiUtili(serie, aggiornato) {
    const [ag, mg] = String(aggiornato || "").split("-").map(Number), fine = ag && mg ? ag * 12 + mg - 1 : Infinity, pieni = [];
    for (const a of Object.keys(serie[0] || {})) for (let m = 0; m < 12; m++) {
      const k = +a * 12 + m;
      if (k <= fine && serie.every((s) => eNum((s[a] || [])[m]) && s[a][m] > 0)) pieni.push(k);
    }
    pieni.sort((x, y) => x - y);
    const ultimo = pieni[pieni.length - 1];
    return pieni.filter((k) => k > ultimo - 12).map((k) => [Math.floor(k / 12), k % 12]);
  }
  // media dei mesi, pesata sui consumi dello stesso mese dell'anno se ci sono
  function media(serie, mesi, pesi) {
    const p = mesi.map(([, m]) => (pesi && eNum(pesi[m]) && pesi[m] > 0 ? pesi[m] : 0)), s = p.reduce((a, b) => a + b, 0);
    const v = mesi.map(([a, m]) => serie[a][m]);
    return s > 0 ? v.reduce((t, x, i) => t + x * p[i], 0) / s : v.reduce((t, x) => t + x, 0) / v.length;
  }
  const nomeMese = ([a, m]) => `${MESI[m]} ${a}`;
  const chiave = ([a, m]) => `${a}-${String(m + 1).padStart(2, "0")}`;
  const dataIt = (d) => (/^\d{4}-\d{2}-\d{2}$/.test(d || "") ? d.split("-").reverse().join("/") : "");

  function voce(ind, dati, resto, mesi, note) {
    const pochi = mesi.length && mesi.length < 12 ? `Ci sono solo ${mesi.length} mesi su 12.` : "";
    const quando = mesi.length ? (mesi.length > 1 ? `media da ${nomeMese(mesi[0])} a ${nomeMese(mesi[mesi.length - 1])}` : nomeMese(mesi[0])) : "";
    return { fonte: ind.fonte, licenza: ind.licenza || null, data: [quando, dataIt(dati.aggiornato) && `file del ${dataIt(dati.aggiornato)}`].filter(Boolean).join(", "),
      mesi: mesi.map(chiave), predefinita: false, ...resto, nota: [...note, pochi].filter(Boolean).join(" ") };
  }

  // ------------------------------------------------------------------ lotti
  // lotti Consip della regione: «Lotto 6: Emilia Romagna»; Milano, Lodi e Roma hanno un lotto loro
  function lottiRegione(ind, regione, provincia) {
    const r = nomeRegione(regione), pr = norma(provincia);
    if (!r) return [];
    const speciale = { lombardia: ["milano", "lodi", "mi", "lo"], lazio: ["roma", "rm"] }[r];
    const citta = { lombardia: /\b(milano|lodi)\b/, lazio: /\broma\b/ }[r];
    return Object.keys(ind.lotti).filter((k) => {
      const n = norma(ind.lotti[k].nome).replace(/^lotto \d+ /, ""), conRegione = (` ${n} `).includes(` ${r} `);
      if (!speciale) return conRegione;
      const dellaCitta = citta.test(n) && !conRegione;
      if (!pr) return conRegione || dellaCitta;
      return speciale.includes(pr) ? dellaCitta : conRegione;
    });
  }

  function elettricita(ind, k, dati, consumi, piuLotti) {
    const lotto = ind.lotti[k], v = lotto.varianti || {}, f = ["F1", "F2", "F3"].map((x) => v[x]);
    const mono = f.some((s) => !s) && v.F0, serie = mono ? [v.F0, v.F0, v.F0] : f;
    if (serie.some((s) => !s)) return [];
    const mesi = mesiUtili(serie, dati.aggiornato);
    if (!mesi.length) return [];
    const mf = consumi && consumi.mesiFasce, offerta = `${ind.id}*${k}`, titolo = `${ind.titolo}, ${lotto.nome}`;
    return serie.map((s, j) => voce(ind, dati, { campo: "PrezzoAcqF", indice: j, fascia: `F${j + 1}`, valore: tondo(media(s, mesi, mf && mf.map((r) => (r || [])[j])) / 1000, 5), unita: "€/kWh", offerta, titolo },
      mesi, [mono ? "Il listino ha un prezzo unico, uguale nelle tre fasce." : "", piuLotti ? "Ci sono più lotti: scegli quello della tua utenza." : "", ELE_ESCLUSI]));
  }

  function gas(ind, serie, campo, dati, consumi, { fattore = 1, offerta, titolo, note = [] }) {
    const mesi = serie ? mesiUtili([serie], dati.aggiornato) : [];
    if (!mesi.length) return [];
    return [voce(ind, dati, { campo, valore: tondo(media(serie, mesi, consumi && consumi.gas) * fattore, 4), unita: "€/Sm³", offerta, titolo }, mesi, [...note, GAS_ESCLUSI])];
  }

  // listino che dà solo lo spread o che non ha valori: nessun numero inventato
  function soloSpread(ind, tipo, dati) {
    const campi = tipo === "ele" ? [["PrezzoAcqF", 0], ["PrezzoAcqF", 1], ["PrezzoAcqF", 2]] : [["PGcald"], ["PGchp"]];
    const nota = `Questo listino dà solo lo spread sull'indice di mercato (${tipo === "ele" ? "PUN" : "PSV"}), non un prezzo finito: scrivi a mano il prezzo dell'ultima bolletta.`;
    return campi.map(([campo, j]) => voce(ind, dati, { campo, ...(j === undefined ? {} : { indice: j, fascia: `F${j + 1}` }), valore: null, unita: tipo === "ele" ? "€/kWh" : "€/Sm³", offerta: ind.id, titolo: ind.titolo }, [], [nota]));
  }

  // ------------------------------------------------------------------ proposte
  function calcola(dati, { regione = "", provincia = "", consumi = null, tipoSoggetto = "" } = {}) {
    const out = [], r = nomeRegione(regione);
    for (const sez of (dati && dati.sezioni) || []) for (const ind of sez.indici || []) {
      const reg = AMMESSI.find((x) => x.id.test(ind.id || ""));
      if (!reg || (reg.regione && reg.regione !== r)) continue;
      if (/spread/i.test(ind.unita || "") || ind.tipo === "spread") { out.push(...soloSpread(ind, reg.tipo === "ele" ? "ele" : "gas", dati)); continue; }
      if (!reg.unita.includes(ind.unita)) continue;                       // unità diversa da quella attesa: meglio niente che un numero sbagliato
      if (reg.tipo === "ele") {
        const lotti = reg.regione ? Object.keys(ind.lotti) : lottiRegione(ind, regione, provincia);
        for (const k of lotti) out.push(...elettricita(ind, k, dati, consumi, lotti.length > 1));
      } else if (reg.tipo === "gas") {
        const L = Object.values(ind.lotti).map((x) => x.varianti || {}), cog = L.map((v) => v.Cogenerazione).find(Boolean);
        const term = L.map((v) => v["Usi termici"]).find(Boolean) || L.map((v) => v["Usi non termici"]).find(Boolean), o = { offerta: ind.id, titolo: ind.titolo };
        out.push(...gas(ind, term, "PGcald", dati, consumi, o));
        out.push(...gas(ind, cog || term, "PGchp", dati, consumi, { ...o, note: [cog ? "Prezzo del lotto per i cogeneratori, riservato alle aziende sanitarie." : "Manca il prezzo per i cogeneratori: è quello degli usi termici."] }));
      } else {
        const lotto = Object.values(ind.lotti)[0], s = lotto && Object.values(lotto.varianti)[0], provv = Object.entries(ind.dettagli || {}).filter(([, d]) => d && d.provvisorio).map(([m]) => m);
        for (const campo of ["PGcald", "PGchp"]) {
          const v = gas(ind, s, campo, dati, consumi, { fattore: MWH_SMC, offerta: ind.id, titolo: ind.titolo,
            note: ["È un indice, senza il margine del fornitore. Convertito da €/MWh a €/Sm³ con 0,03852 GJ/Sm³ di potere calorifico superiore."] });
          if (v.length && v[0].mesi.some((m) => provv.includes(m))) v[0].nota = `Gli ultimi mesi sono provvisori. ${v[0].nota}`;
          out.push(...v);
        }
      }
    }
    // una sola offerta predefinita per l'elettricità e una per il gas: convenzione regionale, poi Consip o PSV, poi PFOR.
    // Chi non è una pubblica amministrazione non può aderire alle convenzioni: per il gas parte dal PSV.
    const pubblico = !norma(tipoSoggetto) || norma(tipoSoggetto) === "ente pubblico";
    const ordine = (o) => (pubblico ? ["intercenter", "consip", "psv", "pfor"] : ["psv", "pfor", "consip", "intercenter"]).findIndex((x) => o.startsWith(x));
    for (const ele of [true, false]) {
      const buone = out.filter((x) => (x.campo === "PrezzoAcqF") === ele && x.valore !== null).sort((a, b) => ordine(a.offerta) - ordine(b.offerta));
      if (buone.length) for (const x of buone) x.predefinita = x.offerta === buone[0].offerta;
    }
    if (!pubblico) for (const x of out) {
      if (/^(intercenter|consip)/.test(x.offerta)) x.nota = `Convenzione per le pubbliche amministrazioni: per te è solo un confronto. ${x.nota}`;
    }
    return out;
  }

  async function proposte(opz = {}) {
    let dati;
    try {
      const r = await fetch(opz.url || URL_INDICI, { cache: "no-cache" });
      if (!r.ok) throw new Error(String(r.status));
      dati = await r.json();
    } catch { throw new Error("I listini non sono disponibili in questo momento: scrivi i prezzi a mano o riprova più tardi."); }
    const v = calcola(dati, opz);
    if (!v.length) throw new Error("Nei listini pubblicati non ci sono prezzi utili: scrivili a mano.");
    return v;
  }

  const API = { proposte, calcola, MWH_SMC };
  radice.EUGENIO_CHP_LISTINI = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
