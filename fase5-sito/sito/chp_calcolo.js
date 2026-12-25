"use strict";
// Cogenerazione › motore orario del cogeneratore in autoconsumo (25/12/2026). È il porto di simula.py, il programma che
// riproduce il foglio piano_CHP_v5: stessi nomi degli ingressi (i nomi definiti del foglio) e, con le opzioni spente,
// stessi numeri. Modulo senza DOM, per le pagine del gruppo Cogenerazione, per un worker e per le prove con Node.
// Tutto nel browser: i consumi non vanno al server. **Nessun prezzo predefinito**: elettricità, gas, energia immessa e
// certificati bianchi li scrive l'utente (manca l'acquisto → errore; mancano immessa o certificati → 0 € e avviso).
//
//  prepara(ingressi, norme)   ingressi del foglio + tabelle di norma (EUGENIO_CAR.tabelle) → parametri completi
//  esegui(p, { dettaglio, dimensionamento })  tutto: energie, CAR, economia in 3 scenari, emissioni, 10 taglie, opzioni
//  calendario · carichi · macchina · simulaOre · economia · emissioni   i singoli passi
//  dimensiona(p) · dimensionaModelli(p) · sensibilita(ris)
//  OPZIONI                    le proposte aggiuntive, TUTTE SPENTE: codice → ingressi richiesti e valori proposti
//
//  Un'opzione si accende con p.opz = { R4: { attiva: true, OrigineCarico: "bollette", … } } oppure, con nomi piatti
//  (tabella dei valori), p.R4 = "Sì" e p.R4_OrigineCarico = "bollette"; dove il foglio ha già un nome (campi.json) vale
//  anche quello, per esempio LimImmissione per C1. Gli ingressi senza predefinito sono obbligatori:
//  se mancano il calcolo si ferma e dice quale. I «proposti» si mostrano all'utente, non entrano da soli nel calcolo.
//
// Ordine di ogni ora, senza circolarità: modalità → carico x → potenze → calore alle utenze, assorbitore, accumulo,
// dissipazione, caldaie → rete. L'unico stato è il calore nell'accumulo (con acceso/spento dell'ora prima).
// Energie orarie in kWh (kW medi dell'ora), gas in Sm³, costi in €. 8.784 ore; negli anni non bisestili le ultime 24
// non valgono. L'ora k è il giorno dell'anno × 24 + ora civile d'inizio.
(function (radice) {
  const CAR = radice.EUGENIO_CAR || (typeof require === "function" ? require("./car_calcolo.js") : null);
  const N_ORE = 8784, EPS = 1e-9, ANNI = 30;
  const MODI = ["Scambio zero", "Inseguimento elettrico", "Inseguimento termico", "Piena potenza", "Fermo", "Economico"];
  const CAUSE = ["fermo da regime", "manutenzione", "spento: margine negativo", "spento: elettrico o immissione sotto il minimo",
    "spento: calore sotto il minimo", "acceso al minimo tecnico", "limitato dall'elettrico o dall'immissione", "limitato dal calore", "piena potenza"];
  const num = (x, pre = 0) => (typeof x === "number" && Number.isFinite(x) ? x : pre);
  const eNum = (x) => typeof x === "number" && Number.isFinite(x);
  const somma = (v) => { let s = 0; for (let i = 0; i < v.length; i++) s += v[i]; return s; };
  const zeri = (n = 36) => new Float64Array(n);

  // ================================================================== opzioni
  // pred = predefinito applicato (soglie e scenari delle proposte); prop = valore proposto, solo da mostrare
  const o = (nome, unita, x = {}) => ({ nome, unita, ...x });
  const OPZIONI = {
    // --- controlli: non cambiano i numeri, aggiungono avvisi e tabelle
    D1: { titolo: "Ore equivalenti e gas per kWe", ingressi: [o("OreRosso", "h", { pred: 3000 }), o("OreVerde", "h", { pred: 5000 }), o("GasMinKWe", "Sm³/kWe", { pred: 1000 })] },
    D2: { titolo: "Mesi coperti e uso estivo del calore", ingressi: [o("QuotaOreMese", "frazione", { pred: 0.5 }), o("MesiMin", "mesi", { pred: 9 }), o("QuotaEstiva", "frazione", { pred: 0.1 })] },
    D3: { titolo: "Zoccolo termico", ingressi: [o("ZoccoloMin", "kWt", { pred: 100 }), o("RapportoMax", "-", { pred: 2 })] },
    D4: { titolo: "Taglia contro carico elettrico di base", ingressi: [o("QuotaOre", "frazione", { pred: 0.7 }), o("ImmissioneMax", "frazione", { pred: 0.3 })] },
    D6: { titolo: "Che cosa limita il cogeneratore, ora per ora", ingressi: [] },
    D8: { titolo: "Calore utile per kWe", ingressi: [o("Min", "MWh/kWe", { pred: 4 }), o("Max", "MWh/kWe", { pred: 20 })] },
    D11: { titolo: "Quota di calore dissipato", ingressi: [o("QuotaMax", "frazione", { pred: 0.15 })] },
    D12: { titolo: "Energia primaria risparmiata per mese (non è il PES)", ingressi: [o("EtaSistema", "frazione", { prop: [0.413, 0.46] })] },
    C3: { titolo: "Costo marginale di calore ed elettricità per mese e fascia", ingressi: [] },
    L6: { titolo: "Teleriscaldamento: quota cogenerata e fattori di energia primaria", ingressi: [o("EtaSistema", "frazione", { prop: [0.413, 0.46] }), o("QuotaCogMin", "frazione", { pred: 0.75 }), o("QuotaRinnovabileGas", "frazione", { pred: 0 })] },
    L7: { titolo: "Tep prima e dopo sui soli flussi entranti", ingressi: [o("TepGasMWh", "tep/MWh", { pred: 0.086 }), o("SogliaDiagnosiTJ", "TJ", { pred: 10 }), o("SogliaGestioneTJ", "TJ", { pred: 85 })] },
    // --- calcolo: cambiano i numeri
    C1: { titolo: "Limite alla potenza immessa", ingressi: [o("PotImmMax", "kW"), o("CostoConnessione", "€", { pred: 0 })] },
    C8: { titolo: "Costo della CO₂ sul gas", ingressi: [o("PrezzoCO2", "€/t"), o("AnnoInizio", "anno", { pred: 2028 }), o("GiaNelGas", "Sì/No"), o("Base", "chp/differenza", { prop: ["chp", "differenza"] })] },
    C10: { titolo: "Vendita di calore a terzi", ingressi: [o("QuotaVenduta", "frazione"), o("EtaRiferimento", "frazione", { pred: 0.9 }), o("QuotaAmmortamento", "€/MWht"), o("MinimoContratto", "MWht/anno", { pred: 0 })] },
    C13: { titolo: "Finanziamento agevolato", ingressi: [o("Quota", "frazione"), o("Tasso", "frazione"), o("Anni", "anni")] },
    D14: { titolo: "Più unità uguali in cascata", ingressi: [o("Unita", "n."), o("SpazioM2", "m²"), o("CostoSpazio", "€/m²", { pred: 1000 }), o("CostoUnitaGrande", "€", { facoltativo: true })] },
    E1: { titolo: "Costi di officina elettrica e adempimenti", ingressi: ["Officina", "Dogane", "Verifiche", "PraticaCAR"].map((n) => o(n, "€/anno", { facoltativo: true })).concat([o("Misuratori", "€", { facoltativo: true }), o("CompresiNelContratto", "Sì/No", { pred: "No" })]) },
    R1: { titolo: "Recupero di calore a stadi di temperatura", ingressi: [o("QuotaAlta", "frazione", { prop: 0.5 }), o("QuotaFumi", "frazione", { prop: 0.45 }), o("QuotaBassa", "frazione", { prop: 0.05 }), o("TAlta", "°C", { prop: [85, 90] }), o("TFumi", "°C", { prop: [110, 120] }), o("TBassa", "°C", { prop: [40, 60] }), o("Mandata", "°C"), o("Ritorno", "°C"), o("BassaInclusa", "Sì/No")] },
    R2: { titolo: "Intercooler a uno o due stadi", ingressi: [o("Splittato", "sì/no/non noto"), o("QuotaIntercooler", "frazione", { prop: 0.08 }), o("TMaxSenzaSplit", "°C", { prop: [58, 60] }), o("Mandata", "°C"), o("Ritorno", "°C"), o("SogliaMandata", "°C", { pred: 70 })] },
    R3: { titolo: "Recupero secondo la temperatura di ritorno", ingressi: [o("Ritorno", "°C"), o("TLimite", "°C", { pred: 70 }), o("PerditaPerK", "frazione/K", { prop: 0.01 }), o("Condensazione", "Sì/No"), o("Bonus30", "frazione", { prop: 0.1, seSi: "Condensazione" }), o("Primario", "°C", { facoltativo: true }), o("ConACS", "Sì/No", { pred: "No" })] },
    R4: { titolo: "Perdite termiche di rete", ingressi: [o("OrigineCarico", "bollette/fabbisogno"), o("QuotaPerdite", "frazione", { prop: [0.02, 0.05, 0.1, 0.2] }), o("PerditaFissa", "W/K", { pred: 0 }), o("DeltaT", "K", { pred: 0 }), o("MisuraCalore", "centrale/utenze"), o("FabbisognoTh", "kWh/h (serie)", { facoltativo: true })] },
    R5: { titolo: "Accumulo: potenza, strategia, volumi a confronto", ingressi: [o("PotAccumulo", "kW", { facoltativo: true }), o("CostoKWh", "€/kWh"), o("CaricaF1", "Sì/No", { pred: "No" }), o("SegueAccumulo", "Sì/No", { pred: "No" }), o("Isteresi", "frazione", { pred: 0, prop: 0.2 }), o("Caldaia", "parallelo/alternativa", { pred: "parallelo" }), o("Volumi", "fattori", { pred: [0, 0.5, 1, 2, 4] })] },
    R6: { titolo: "Ventilazione e pompe del cogeneratore", ingressi: [o("PortataAria", "m³/h per kWt", { prop: 22 }), o("PotenzaSpecifica", "W/(m³/h)"), o("Pompe", "kW")] },
    X4: { titolo: "Rendimento delle caldaie con il cogeneratore acceso", ingressi: [o("EtaCaldaieOn", "frazione")] },
    X5: { titolo: "Rendimenti reali rispetto alla targa", ingressi: [o("FattoreEl", "frazione", { prop: 0.95 }), o("FattoreTh", "frazione", { prop: 0.95 })] },
    X3: { titolo: "Manutenzione fissa sempre compilata", ingressi: [o("MinimoMicro", "€/anno", { pred: 1000 }), o("Curva", "[[kWe, €/MWh]…]", { facoltativo: true })] },
    T1: { titolo: "Torre di raffreddamento dell'assorbitore", ingressi: [o("TorreEl", "kWe/kW smaltito", { prop: 0.025 }), o("Acqua", "l/kWh smaltito", { prop: 1.7 }), o("Spurgo", "frazione", { prop: 0.3 }), o("PrezzoAcqua", "€/m³"), o("Manutenzione", "€/kWf anno"), o("FrigoAdAcqua", "Sì/No")] },
    T2: { titolo: "COP dell'assorbitore secondo la temperatura", ingressi: [o("TRecupero", "°C"), o("TMinima", "°C", { pred: 80 }), o("TPiena", "°C", { pred: 88 }), o("COPminimo", "-", { prop: 0.45 }), o("DoppioEffetto", "Sì/No", { pred: "No" }), o("COPdoppio", "-", { prop: [1.2, 1.35], seSi: "DoppioEffetto" }), o("QuotaFumi", "frazione", { prop: 0.45, seSi: "DoppioEffetto" })] },
    T3: { titolo: "Priorità e carico minimo dell'assorbitore", ingressi: [o("Priorita", "utenze/assorbitore", { pred: "utenze" }), o("NelCarico", "Sì/No", { pred: "No" }), o("CaricoMinimo", "frazione", { prop: [0.25, 0.3] }), o("FattoreSottoMinimo", "frazione", { prop: 0.9 }), o("QuotaProposta", "frazione", { pred: 0.5 })] },
    X2: { titolo: "EER del frigorifero sostituito", ingressi: [o("Tipo", "aria/vite ad acqua/centrifugo/libero"), o("EER", "-", { facoltativo: true, prop: 6.5 }), o("SogliaAvviso", "-", { pred: 6 })] },
    FV: { titolo: "Fotovoltaico (serie oraria)", ingressi: [o("Serie", "kWh/h (serie)")] },
    MARGINE: { titolo: "Spegni quando il margine dell'ora è negativo", ingressi: [] },
    // --- analisi: rifanno il calcolo più volte
    C2: { titolo: "Forbice tra elettricità e gas", ingressi: [o("VarEl", "frazione", { pred: -0.2 }), o("VarGas", "frazione", { pred: 0.2 })] },
    E3: { titolo: "Scenario di fermi e guasto", ingressi: [o("DispBase", "frazione", { pred: 0.95 }), o("DispBassa", "frazione", { pred: 0.85 }), o("AnnoFermo", "anno", { pred: 6 })] },
    E4: { titolo: "Impianto esistente: continuare, revisionare, dismettere", ingressi: [o("OreFatte", "h"), o("OreLimite", "h"), o("CostoRevisione", "€"), o("OreDopoRevisione", "h"), o("AnniTEEresidui", "anni"), o("CostoDismissione", "€", { pred: 0 })] },
    T4: { titolo: "Taglie del cogeneratore × assorbitori", ingressi: [o("CostoAssorbitore", "€/kWf"), o("Quote", "frazioni", { pred: [0, 0.25, 0.5, 1] })] },
  };
  // stessi dati, nomi del foglio (fase13-cogenerazione/foglio/campi.json): si leggono se manca CODICE_nome
  const NOMI_FOGLIO = {
    C1: { PotImmMax: "LimImmissione", CostoConnessione: "InvConnessione" },
    C2: { VarEl: "SensEl", VarGas: "SensGas" },
    C8: { PrezzoCO2: "PrezzoCO2", AnnoInizio: "AnnoCO2" },
    C13: { Quota: "FinQuota", Tasso: "FinTasso", Anni: "FinAnni" },
    D1: { OreRosso: "CoefOreRosso", OreVerde: "CoefOreVerde", GasMinKWe: "SogliaSm3KWe" },
    D2: { MesiMin: "MesiMinimi", QuotaEstiva: "QuotaEstivaMin" },
    D3: { ZoccoloMin: "ZoccoloMinKW" },
    D4: { ImmissioneMax: "QuotaImmMax" },
    D8: { Min: "IndiceTermMin", Max: "IndiceTermMax" },
    D11: { QuotaMax: "QuotaDissMax" },
    D12: { EtaSistema: "EtaElSistema" },
    L6: { EtaSistema: "EtaElSistema" },
    D14: { Unita: "NumUnita", SpazioM2: "SpazioTecnico", CostoSpazio: "CostoSpazio" },
    E3: { DispBassa: "DispCHP", AnnoFermo: "AnnoStop" },
    E4: { OreFatte: "OreFatte", AnniTEEresidui: "AnniTEEres" },
    R1: { QuotaAlta: "QuotaHT", QuotaFumi: "QuotaFumi", QuotaBassa: "QuotaLT", Mandata: "TempMandata", Ritorno: "TempRitorno" },
    R2: { Splittato: "InterSplit", Mandata: "TempMandata", Ritorno: "TempRitorno" },
    R3: { Ritorno: "TempRitorno", TLimite: "RitornoLimite" },
    R4: { QuotaPerdite: "PerdReteTerm" },
    T1: { TorreEl: "TorreEl", Acqua: "TorreAcqua", PrezzoAcqua: "PrezzoAcqua", Manutenzione: "ManutAss" },
    T2: { TMinima: "TempMinAss", QuotaFumi: "QuotaFumi" },
    T3: { Priorita: "PrioritaAss", CaricoMinimo: "CaricoMinAss" },
    X4: { EtaCaldaieOn: "EtaCaldaieCHP" },
    X5: { FattoreEl: "FattRealeEl", FattoreTh: "FattRealeTh" },
    E1: { Officina: "CostoOfficina", Misuratori: "InvMisuratori" },
  };
  // valori dell'opzione se accesa, altrimenti null; errore se manca un ingresso obbligatorio
  function opzione(p, codice) {
    const def = OPZIONI[codice], q = p.opz && p.opz[codice];
    const piatta = p[codice] === "Sì" || p[codice] === true;
    if (!(q && (q.attiva === true || q.attiva === "Sì")) && !piatta) return null;
    const v = {}, manca = [], altri = NOMI_FOGLIO[codice] || {};
    for (const i of def.ingressi) {
      let x = q && q[i.nome] !== undefined ? q[i.nome] : p[`${codice}_${i.nome}`];
      if (x === undefined && altri[i.nome]) x = p[altri[i.nome]];
      if (x === undefined && codice === "R5" && i.nome === "CaricaF1" && p.StrategiaAcc) x = p.StrategiaAcc === "carica in F1" ? "Sì" : "No";
      if (x === "" || x === null || (typeof x === "number" && !Number.isFinite(x))) x = undefined;
      if (x === undefined && i.pred !== undefined) x = i.pred;
      v[i.nome] = x;
    }
    for (const i of def.ingressi) if (v[i.nome] === undefined && !i.facoltativo && (!i.seSi || v[i.seSi] === "Sì")) manca.push(`${codice}_${i.nome} (${i.unita})`);
    if (manca.length) { const e = new Error(`${codice} – ${def.titolo}: manca ${manca.join(", ")}`); e.mancanti = manca; throw e; }
    return v;
  }
  const attive = (p) => Object.fromEntries(Object.keys(OPZIONI).map((k) => [k, opzione(p, k)]).filter((x) => x[1]));

  // ================================================================== ingressi
  // Accetta le tabelle come le legge simula.py (RefEl, RefTh, K…) o con i nomi definiti del foglio (RefElAnni, RefElVal…);
  // ciò che manca delle norme si prende da `norme`. Restituisce un oggetto nuovo, senza toccare gli ingressi.
  function prepara(ing, norme = null) {
    const p = { ...(norme || {}), ...Object.fromEntries(Object.entries(ing).filter(([, v]) => v !== undefined && v !== null && v !== "")) };
    const colonna = (v) => v.map((x) => (Array.isArray(x) ? x[0] : x));
    const riga = (v) => (Array.isArray(v[0]) ? v[0] : v);
    if (ing.RefElAnni) p.RefEl = colonna(p.RefElAnni).map((a, i) => [a, colonna(p.RefElVal)[i]]);
    if (ing.RefThAnni) p.RefTh = [colonna(p.RefThAnni), p.RefThVal];
    if (ing.ZoneClima) p.CorrClima = Object.fromEntries(colonna(p.ZoneClima).map((z, i) => [z, colonna(ing.CorrClima)[i]]));
    if (ing.ElencoTensioni) {
      const t = colonna(p.ElencoTensioni);
      p.PerdUE = Object.fromEntries(t.map((n, i) => [n, [colonna(p.PerdUEimm)[i], colonna(p.PerdUEaut)[i]]]));
      p.MappaDM = Object.fromEntries(t.map((n, i) => [n, colonna(ing.MappaDM)[i]]));
      p.PerdDM = colonna(p.PerdDMimm).map((x, i) => [x, colonna(p.PerdDMaut)[i]]);
    }
    if (ing.K_da) p.K = colonna(p.K_da).map((a, i) => [a, colonna(p.K_a)[i], colonna(p.K_val)[i]]);
    if (ing.DomDa) p.Dom = colonna(p.DomDa).map((a, i) => [a, colonna(p.DomA)[i], colonna(p.DomAliq)[i]]);
    if (ing.ElencoCO2) p.FattoriCO2 = Object.fromEntries(colonna(p.ElencoCO2).map((n, i) => [n, colonna(ing.FattoriCO2)[i]]));
    if (ing.ElencoCategorie) p.Categorie = colonna(p.ElencoCategorie);
    if (ing.GradiGiorno && !ing.GG) p.GG = colonna(ing.GradiGiorno);
    if (ing.PrezzoAcqMese && !ing.PrezzoAcqMF) p.PrezzoAcqMF = ing.PrezzoAcqMese;
    if (ing.PrezzoCesMese && !ing.PrezzoCesMF) p.PrezzoCesMF = ing.PrezzoCesMese;
    if (!ing.Codici) {
      if (ing.RegimeCodici) p.Codici = ing.RegimeCodici;
      else if (p.UsaPers === "Sì" && ing.MatricePers) p.Codici = ing.MatricePers;
      else if (p.UsaPers !== "Sì" && ing.RegimiTab && ing.ElencoRegimi) {
        const n = colonna(p.ElencoRegimi).indexOf(p.RegimeScelto);
        if (n >= 0) p.Codici = Array.from({ length: 12 }, (_, m) => p.RegimiTab[n].slice(m * 3, m * 3 + 3));
      }
    }
    // le modalità si possono dare anche per nome
    if (p.Codici) p.Codici = p.Codici.map((r) => r.map((c) => (typeof c === "string" ? MODI.indexOf(c) + 1 : c)));
    if (ing.DB_kWe && ing.ElencoModelli) {
      const c = (k) => colonna(p[k]).map((x) => num(x)), d = {};
      const w = { kWe: c("DB_kWe"), e50: c("DB_el50"), e75: c("DB_el75"), e100: c("DB_el100"), t50: c("DB_th50"), t75: c("DB_th75"), t100: c("DB_th100"),
        min: c("DB_min"), eur: c("DB_eurkwe"), man: c("DB_manut"), rev: c("DB_orerev") };
      colonna(p.ElencoModelli).forEach((n, i) => { if (n) d[n] = { kWe: w.kWe[i], el: [w.e50[i], w.e75[i], w.e100[i]], th: [w.t50[i], w.t75[i], w.t100[i]],
        xmin: w.min[i], eurkwe: w.eur[i], manut: w.man[i], orerev: w.rev[i] }; });
      p.DB = d;
    }
    if (!p.Mod && p.DB && p.ModelloScelto) p.Mod = p.DB[p.ModelloScelto];
    for (const f of ["Acq", "Ces"]) {
      const F = p[`Prezzo${f}F`] ? riga(p[`Prezzo${f}F`]) : [null, null, null], M = p[`Prezzo${f}MF`];
      p[`Prezzo${f}MF`] = Array.from({ length: 12 }, (_, m) => [0, 1, 2].map((j) => (M && M[m] && eNum(M[m][j]) ? M[m][j] : eNum(F[j]) ? F[j] : null)));
    }
    for (const k of ["FermoOre", "FermoGiorno", "GasFattM", "FrigoMese"]) if (p[k]) p[k] = colonna(p[k]).map((x) => num(x, k === "FermoGiorno" ? 1 : 0));
    if (p.ElFattMF) p.ElFattMF = p.ElFattMF.map((r) => r.map((x) => num(x)));
    if (p.FattoriCO2 && p.SelCO2) p.CO2rete = p.FattoriCO2[p.SelCO2];

    // --- ciò che non può mancare
    const manca = [];
    const serve = (n, ok = eNum(p[n])) => { if (!ok) manca.push(n); };
    for (const n of ["Anno", "EtaCaldaie", "PCI", "PGcald", "PGchp", "AccGasTh", "AccGasEl", "QuotaAutoprod", "SC", "AccEl1", "AccEl2", "AccElFisso", "IVAord",
      "IVArid", "AnnoCostruzione", "AnnoEsercizio", "Tasso", "Durata", "VitaOre", "CO2gas", "TepEl", "EtaERif", "TepCB"]) serve(n);
    for (const n of ["Tensione", "ZonaClima", "TipoRecupero", "CatTermico", "CatElettrico", "IVAdet"]) serve(n, typeof p[n] === "string" && p[n] !== "");
    if (p.IVAdet !== "Sì") serve("IVAgasCHP", typeof p.IVAgasCHP === "string");
    serve("Mod", !!(p.Mod && p.Mod.kWe > 0 && p.Mod.el && p.Mod.el.every((x) => x > 0) && p.Mod.th && p.Mod.th.every((x) => x > 0)));
    serve("Codici", !!(p.Codici && p.Codici.length === 12 && p.Codici.every((r) => r.length === 3 && r.every((c) => c >= 1 && c <= 6))));
    serve("Categorie", Array.isArray(p.Categorie)); serve("Prof_termico", !!p.Prof_termico); serve("Prof_elettrico", !!p.Prof_elettrico);
    serve("PrezzoAcqMF", p.PrezzoAcqMF.every((r) => r.every(eNum)));
    serve("GasFattM", !!(p.GasFattM && p.GasFattM.length === 12) || !!opzione(p, "R4")?.FabbisognoTh || !!p.GasGiorno);
    serve("ElFattMF", !!(p.ElFattMF && p.ElFattMF.length === 12) || !!p.ElMis);
    serve("CO2rete");
    if (manca.length) { const e = new Error(`Mancano questi dati: ${manca.join(", ")}`); e.mancanti = manca; throw e; }
    const avvisi = [];
    if (p.PrezzoCesMF.some((r) => r.some((x) => x === null))) avvisi.push({ codice: "X1", livello: "giallo", testo: "Prezzo dell'energia immessa non compilato: l'immissione vale 0 € nelle fasce vuote." });
    p.PrezzoCesMF = p.PrezzoCesMF.map((r) => r.map((x) => num(x)));
    if (!eNum(p.PrezzoTEE)) avvisi.push({ codice: "C5", livello: "info", testo: "Valore dei certificati bianchi non compilato: i certificati si contano ma valgono 0 €." });
    // valori neutri: nessuno è un prezzo
    const pre = { MoltTh: 1, MoltEl: 1, QuotaBaseGas: 0, CapAcc: 0, PerdAcc: 0, PotAss: 0, COPass: 0, EERfrigo: 1, AddizReg: 0, PrezzoTEE: 0, AnniTEE: 10,
      Tasso2: p.Tasso, Tasso3: p.Tasso, CrescEl: 0, CrescGas: 0, CrescOM: 0, ManutFissa: 0, CostoAvv: 0, OlioKg: 0, OlioPrezzo: 0, RappDissip: 0,
      RevPerc: 0, Scala: 1, EspScala: 1, SottoMinimo: "Minimo tecnico (immette)", ZeriMancanti: "No", TaraGas: "Sì", TabPerditeCB: "DM 4/8/2011 all. VII",
      MetodoK: "per quote", MetodoC: "effettivo (macchina)", MetodoInvest: "da €/kWe del modello", CreditoImm: "Sì", CatFrigo: p.CatElettrico,
      FermoOre: Array(12).fill(0), FermoGiorno: Array(12).fill(1), GasFattM: Array(12).fill(0), ElFattMF: Array.from({ length: 12 }, () => [0, 0, 0]),
      FrigoMese: Array(12).fill(0), ScaleDim: [0.2, 0.4, 0.6, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6], ModelliDim: [], FattoriCO2: { [p.SelCO2 || "rete"]: p.CO2rete }, Dom: [] };
    for (const k in pre) if (p[k] === undefined) p[k] = pre[k];
    for (const s of ["El", "Gas"]) for (const j of [2, 3]) if (!eNum(p[`Cresc${s}${j}`])) p[`Cresc${s}${j}`] = p[`Cresc${s}`];
    if (p.PotAss > 0 && !(p.COPass > 0 && ing.EERfrigo > 0) && !opzione(p, "X2")) throw new Error("Con l'assorbitore servono COPass ed EERfrigo");
    if (p.Anno >= 2026 && !p.FestaExtra) avvisi.push({ codice: "CAL", livello: "info", testo: "Dal 2026 il 4 ottobre è festa nazionale: per metterlo in fascia F3 scrivilo in FestaExtra." });
    p._avvisi = avvisi; p._pronto = true;
    return p;
  }

  // ================================================================== 1. calendario
  function pasqua(anno) {                   // algoritmo gregoriano di Meeus/Jones/Butcher → [mese, giorno]
    const f = Math.floor, a = anno % 19, b = f(anno / 100), c = anno % 100, d = f(b / 4), e = b % 4, g = f((b - f((b + 8) / 25) + 1) / 3);
    const h = (19 * a + b - d - g + 15) % 30, i = f(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = f((a + 11 * h + 22 * l) / 451);
    return [f((h + l - 7 * m + 114) / 31), (h + l - 7 * m + 114) % 31 + 1];
  }
  const cacheCal = new Map();
  // mese 0-11, fascia 0-2 (F1 F2 F3), tipo 0-2 (feriale, sabato, festivo); festaExtra: "AAAA-MM-GG" (o elenco)
  function calendario(anno, festaExtra = null) {
    const chiave = `${anno}|${festaExtra || ""}`;
    if (cacheCal.has(chiave)) return cacheCal.get(chiave);
    const G = 864e5, d0 = Date.UTC(anno, 0, 1), iso = (t) => new Date(t).toISOString().slice(0, 10), z = (n) => String(n).padStart(2, "0");
    const feste = new Set(["01-01", "01-06", "04-25", "05-01", "06-02", "08-15", "11-01", "12-08", "12-25", "12-26"].map((x) => `${anno}-${x}`));
    const [pm, pg] = pasqua(anno);
    feste.add(iso(Date.UTC(anno, pm - 1, pg) + G));
    for (const x of [].concat(festaExtra || [])) feste.add(String(x).slice(0, 10));
    const c = { anno, mese: new Uint8Array(N_ORE), fascia: new Uint8Array(N_ORE), tipo: new Uint8Array(N_ORE), valido: new Uint8Array(N_ORE), giornoMese: new Uint8Array(N_ORE),
      meseG: new Uint8Array(366), validoG: new Uint8Array(366), giorniMese: Array.from({ length: 12 }, (_, m) => new Date(Date.UTC(anno, m + 1, 0)).getUTCDate()), oreMF: zeri() };
    for (let g = 0; g < 366; g++) {
      const d = new Date(d0 + g * G), ds = d.getUTCDay(), t = ds === 0 || feste.has(`${d.getUTCFullYear()}-${z(d.getUTCMonth() + 1)}-${z(d.getUTCDate())}`) ? 2 : ds === 6 ? 1 : 0;
      const ok = d.getUTCFullYear() === anno ? 1 : 0;
      c.meseG[g] = d.getUTCMonth(); c.validoG[g] = ok;
      for (let h = 0; h < 24; h++) {
        const k = g * 24 + h, fa = t === 2 || h < 7 || h >= 23 ? 2 : t === 1 ? 1 : h >= 8 && h < 19 ? 0 : 1;
        c.mese[k] = d.getUTCMonth(); c.tipo[k] = t; c.valido[k] = ok; c.giornoMese[k] = d.getUTCDate(); c.fascia[k] = fa;
        if (ok) c.oreMF[d.getUTCMonth() * 3 + fa]++;
      }
    }
    if (cacheCal.size > 20) cacheCal.clear();
    cacheCal.set(chiave, c);
    return c;
  }

  // ================================================================== 2. carichi
  function profilo(p, chiave, categoria, normalizza) {      // 24 × 3 della categoria; il termico somma 1 al giorno
    const ci = p.Categorie.indexOf(categoria), P = p[`Prof_${chiave}`];
    if (ci < 0 || !P) throw new Error(`profilo ${chiave} non trovato per la categoria «${categoria}»`);
    const b = Array.from({ length: 24 }, (_, h) => [0, 1, 2].map((t) => num(P[h][ci * 3 + t])));
    if (!normalizza) return b;
    const s = [0, 1, 2].map((t) => b.reduce((a, r) => a + r[t], 0));
    return b.map((r) => r.map((x, t) => (s[t] > 0 ? x / s[t] : 1 / 24)));
  }
  function carichi(p, cal, opz = attive(p)) {
    const { mese, fascia, tipo, valido } = cal;
    // elettrico: curva misurata, oppure ricostruita e tarata (in ogni mese e fascia la somma è il fatturato)
    const pe = profilo(p, "elettrico", p.CatElettrico, false), W = zeri();
    for (let k = 0; k < N_ORE; k++) if (valido[k]) W[mese[k] * 3 + fascia[k]] += pe[k % 24][tipo[k]];
    const el = zeri(N_ORE), th = zeri(N_ORE), fr = zeri(N_ORE), mis = p.ElMis || [];
    let misurate = 0, stimate = 0;
    for (let k = 0; k < N_ORE; k++) {
      if (!valido[k]) continue;
      const i = mese[k] * 3 + fascia[k], E = p.ElFattMF[mese[k]][fascia[k]], x = mis[k];
      if (eNum(x) && !(p.ZeriMancanti === "Sì" && x === 0)) { el[k] = x * p.MoltEl; misurate++; }
      else { el[k] = (W[i] > 0 ? E * pe[k % 24][tipo[k]] / W[i] : E / cal.oreMF[i]) * p.MoltEl; stimate++; }
    }
    // gas al giorno: misurato (tarato sulle fatture se TaraGas) o fatturato ripartito con quota base e gradi giorno
    const gg = zeri(366), GGs = zeri(12), misM = zeri(12), gasG = zeri(366);
    const gm = p.GasGiorno || [];
    for (let d = 0; d < 366; d++) {
      gg[d] = num((p.GG || [])[d]); GGs[cal.meseG[d]] += gg[d];
      if (cal.validoG[d] && eNum(gm[d])) misM[cal.meseG[d]] += gm[d];
    }
    for (let d = 0; d < 366; d++) {
      if (!cal.validoG[d]) continue;
      const m = cal.meseG[d];
      if (eNum(gm[d])) gasG[d] = gm[d] * (p.TaraGas === "Sì" && misM[m] > 0 ? p.GasFattM[m] / misM[m] : 1);
      else gasG[d] = p.GasFattM[m] * (GGs[m] > 0 ? p.QuotaBaseGas / cal.giorniMese[m] + (1 - p.QuotaBaseGas) * gg[d] / GGs[m] : 1 / cal.giorniMese[m]);
    }
    const r4 = opz.R4;
    if (r4 && !["bollette", "fabbisogno"].includes(r4.OrigineCarico)) throw new Error("R4: OrigineCarico può essere «bollette» o «fabbisogno»");
    if (r4 && r4.OrigineCarico === "fabbisogno") {
      // il fabbisogno è alle utenze: si aggiungono le perdite. Con le bollette no: il gas le contiene già
      if (!r4.FabbisognoTh) throw new Error("R4: con OrigineCarico «fabbisogno» serve la serie FabbisognoTh; un carico ricavato dal gas contiene già le perdite di rete");
      const fissa = r4.PerditaFissa * r4.DeltaT / 1000;
      for (let k = 0; k < N_ORE; k++) if (valido[k]) th[k] = num(r4.FabbisognoTh[k]) / (1 - r4.QuotaPerdite) + fissa;
    } else {
      const pt = profilo(p, "termico", p.CatTermico, true);
      for (let k = 0; k < N_ORE; k++) if (valido[k]) th[k] = gasG[Math.floor(k / 24)] * pt[k % 24][tipo[k]] * p.EtaCaldaie * p.PCI * p.MoltTh;
    }
    if (p.FrigoMese.some((x) => x > 0)) {
      const pf = profilo(p, "frigo", p.CatFrigo, false), Wf = zeri(12);
      for (let k = 0; k < N_ORE; k++) if (valido[k]) Wf[mese[k]] += pf[k % 24][tipo[k]];
      for (let k = 0; k < N_ORE; k++) if (valido[k] && Wf[mese[k]] > 0) fr[k] = p.FrigoMese[mese[k]] * pf[k % 24][tipo[k]] / Wf[mese[k]];
    }
    return { el, th, fr, gasG, gasMisM: misM, oreMisurate: misurate, oreStimate: misurate ? stimate : null };
  }

  // ================================================================== 3. macchina
  // Rendimenti lineari a tratti tra 50, 75 e 100 % del carico elettrico x. fEl e fTh: fattori sui rendimenti (X5, R3).
  // fUt: quota del calore recuperabile alla temperatura delle utenze (R1-R3); il resto si dissipa sempre.
  function macchina(mod, scala, { fEl = 1, fTh = 1, fUt = 1, unita = 1 } = {}) {
    const [e50, e75, e100] = mod.el.map((x) => x * fEl), [t50, t75, t100] = mod.th.map((x) => x * fTh);
    const c = { P1: mod.kWe * scala, unita, fUt, xmin: mod.xmin, e100 };
    c.dE1 = (e75 - e50) / 0.25; c.cE1 = e50 - c.dE1 * 0.5; c.dE2 = (e100 - e75) / 0.25; c.cE2 = e75 - c.dE2 * 0.75;
    c.bT1 = (t75 - t50) / 0.25; c.aT1 = t50 - c.bT1 * 0.5; c.bT2 = (t100 - t75) / 0.25; c.aT2 = t75 - c.bT2 * 0.75;
    c.Q75 = 0.75 * t75 / e75; c.Q100 = t100 / e100;
    c.Pn = c.P1 * unita; c.Pth = c.Pn * t100 / e100; c.F100 = c.Pn / e100;
    return c;
  }
  const etaEl = (c, x) => (x === 0 ? 0 : x < 0.75 ? c.cE1 + c.dE1 * x : c.cE2 + c.dE2 * x);
  const etaTh = (c, x) => (x === 0 ? 0 : x < 0.75 ? c.aT1 + c.bT1 * x : c.aT2 + c.bT2 * x);
  // carico x di UNA unità che dà il calore utile Q: x·ηth(x)/ηel(x) = q, 2° grado sul tratto giusto (forma stabile)
  function xTermico(c, Q) {
    if (c.fUt <= 0) return 0;
    const q = Q / c.fUt / c.P1;
    if (!(q > 0)) return 0;
    if (q >= c.Q100) return 1;
    const alto = q >= c.Q75, a = alto ? c.aT2 : c.aT1, b = alto ? c.bT2 : c.bT1, k = alto ? c.cE2 : c.cE1, d = alto ? c.dE2 : c.dE1;
    const B = a - q * d;
    return 2 * q * k / (B + Math.sqrt(Math.max(0, B * B + 4 * b * q * k)));
  }
  // quota del calore che la temperatura delle utenze permette di usare (R1, R2, R3) e bonus di condensazione
  function recupero(opz) {
    const { R1: r1, R2: r2, R3: r3 } = opz, lim = (x) => Math.min(1, Math.max(0, x)), avvisi = [];
    const usabile = (T, man, rit) => (T - 5 >= man ? 1 : lim((T - 5 - rit) / (man - rit)));
    const fRit = r3 ? lim(1 - r3.PerditaPerK * Math.max(0, r3.Ritorno - r3.TLimite)) : 1;
    let qIC = 0;
    if (r2) {
      const sp = String(r2.Splittato).toLowerCase();
      if (sp === "no") qIC = r2.QuotaIntercooler;
      else if (sp !== "sì") avvisi.push({ codice: "R2", livello: "giallo", testo: "Non si sa se l'intercooler è a due stadi: nessuna riduzione del recupero." });
    }
    let fUt;
    if (r1) {
      if (Math.abs(r1.QuotaAlta + r1.QuotaFumi + r1.QuotaBassa - 1) > 1e-6) throw new Error("R1: le quote di calore alta, fumi e bassa temperatura devono fare 1");
      if (!(r1.Mandata > r1.Ritorno)) throw new Error("R1: la mandata deve essere più calda del ritorno");
      if (qIC > r1.QuotaAlta) throw new Error("R2: la quota dell'intercooler supera quella ad alta temperatura");
      const bassa = r1.BassaInclusa === "Sì" ? lim((r1.TBassa - 5 - r1.Ritorno) / 10) : 0;
      // l'intercooler non splittato sta nella quota alta: R2 ne fissa la temperatura, R1 decide quanto se ne usa
      fUt = (r1.QuotaAlta - qIC) * usabile(r1.TAlta, r1.Mandata, r1.Ritorno) * fRit + (qIC ? qIC * usabile(r2.TMaxSenzaSplit, r1.Mandata, r1.Ritorno) : 0)
        + r1.QuotaFumi * usabile(r1.TFumi, r1.Mandata, r1.Ritorno) + r1.QuotaBassa * bassa;
    } else {
      const ic = qIC && r2.Mandata >= r2.SogliaMandata ? 0 : 1;
      fUt = (1 - qIC) * fRit + qIC * ic * fRit;
    }
    let fTh = 1;
    if (r3) {
      if (r3.Condensazione === "Sì") fTh = 1 + r3.Bonus30 * lim((45 - r3.Ritorno) / 15);
      if (r3.Ritorno < 55) avvisi.push({ codice: "R3", livello: "giallo", testo: "Ritorno sotto 55 °C: rischio di condensa nei fumi se la macchina non è a condensazione." });
      if (r3.ConACS === "Sì" && eNum(r3.Primario) && r3.Primario < 60) avvisi.push({ codice: "R3", livello: "rosso", testo: "Primario sotto 60 °C con acqua calda sanitaria." });
    }
    return { fUt, fTh, avvisi };
  }
  function macchinaCon(p, mod, scala, opz) {
    const r = recupero(opz), x5 = opz.X5;
    if (opz.D14 && !(Number.isInteger(opz.D14.Unita) && opz.D14.Unita >= 1)) throw new Error("D14: il numero di unità deve essere intero e almeno 1");
    return macchina(mod, scala, { fEl: x5 ? x5.FattoreEl : 1, fTh: (x5 ? x5.FattoreTh : 1) * r.fTh, fUt: r.fUt, unita: opz.D14 ? opz.D14.Unita : 1 });
  }
  // COP dell'assorbitore (T2) ed EER del frigo sostituito (X2)
  function freddo(p, opz) {
    let COP = p.COPass, EER = p.EERfrigo, quotaFumi = 1;
    const avvisi = [], t2 = opz.T2, x2 = opz.X2;
    if (t2) {
      if (t2.DoppioEffetto === "Sì") { COP = t2.COPdoppio; quotaFumi = t2.QuotaFumi; }
      else if (t2.TRecupero < t2.TMinima) { COP = 0; avvisi.push({ codice: "T2", livello: "rosso", testo: `Recupero a ${t2.TRecupero} °C: sotto ${t2.TMinima} °C l'assorbitore a semplice effetto non lavora.` }); }
      else COP = t2.COPminimo + (p.COPass - t2.COPminimo) * Math.min(1, (t2.TRecupero - t2.TMinima) / (t2.TPiena - t2.TMinima));
    }
    if (x2) {
      EER = { aria: 3.5, "vite ad acqua": 5 }[x2.Tipo] || x2.EER;
      if (!(EER > 0)) throw new Error("X2: per questo tipo di frigorifero serve X2_EER");
      if (x2.Tipo === "aria" && p.PotAss > 100) avvisi.push({ codice: "X2", livello: "giallo", testo: "EER 3,5 vale per frigoriferi ad aria fino a 100 kWf." });
      if (EER >= x2.SogliaAvviso) avvisi.push({ codice: "X2", livello: "giallo", testo: "EER alto: il freddo dell'assorbitore vale poco." });
      if (x2.Tipo !== "aria" && x2.Tipo !== "libero" && !opz.T1) avvisi.push({ codice: "X2", livello: "giallo", testo: "Frigorifero ad acqua senza il conto della torre (T1): l'EER non comprende la sua torre." });
    }
    return { COP, EER, quotaFumi, avvisi };
  }

  // ================================================================== costanti economiche
  function costanti(p, man) {
    const det = p.IVAdet === "Sì", kEl = det ? 1 : 1 + p.IVAord, kR = det ? 1 : 1 + (p.IVAgasCHP === "22 % (ordinaria)" ? p.IVAord : p.IVArid);
    const c = { kEl, kR, AccGasElEff: p.AccGasEl * p.QuotaAutoprod, AccGasThTot: p.AccGasTh + p.AddizReg };
    c.CCal = (p.PGcald + c.AccGasThTot) * kEl / (p.EtaCaldaie * p.PCI);          // €/kWh di calore utile dalle caldaie
    c.COM = (man / 1000 + p.OlioKg * p.OlioPrezzo / 1000) * kEl;                 // €/kWh elettrico
    return c;
  }
  // gas del cogeneratore: quota convenzionale SC·kWh con accisa e IVA ridotte, il resto come uso termico
  function costoGas(p, c, F, Pel) {
    const G = F / p.PCI, Ge = Math.min(G, p.SC * Pel);
    return Ge * (p.PGchp + c.AccGasElEff) * c.kR + Math.max(0, G - Ge) * (p.PGchp + c.AccGasThTot) * c.kEl;
  }

  // ================================================================== 4. simulazione oraria
  const CAMPI = ["el", "th", "fr", "Pel", "F", "Pt", "util", "utile", "diss", "carica", "scarica", "caldaie", "gasCald", "freddo", "q_ass", "el_risp", "torre", "aux",
    "auto", "imm", "prel", "on", "onU", "avv", "elPre", "immPre", "immFV", "autoFV", "fvPerso", "quotaTh", "thFissa", "onUtile"];
  const ORARI = ["x", "Pel", "F", "Pt", "utile", "diss", "caldaie", "auto", "imm", "prel", "soc", "carica", "scarica", "freddo"];
  function simulaOre(p, cal, L, mac, c, { accumulo = true, assorbitore = true, dettaglio = false, opz = attive(p) } = {}) {
    const { mese, fascia, valido, giornoMese } = cal;
    const A = Object.fromEntries(CAMPI.map((k) => [k, zeri()]));
    const O = dettaglio ? Object.fromEntries(ORARI.map((k) => [k, zeri(N_ORE)])) : null;
    if (O) { O.causa = new Uint8Array(N_ORE); O.unita = new Uint8Array(N_ORE); }
    const cause = Array.from({ length: 9 }, () => zeri());
    const { Pn, P1, xmin, unita: N, fUt } = mac, { kEl, CCal, COM } = c;
    const { C1: c1, R4: r4, R5: r5, R6: r6, X4: x4, T1: t1, T3: t3, FV: fvO, MARGINE: marg } = opz;
    if (fvO && !(fvO.Serie.length >= (valido[8760] ? 8784 : 8760))) throw new Error("FV: la serie oraria deve coprire tutto l'anno (8.760 o 8.784 valori)");
    const fv = fvO ? fvO.Serie : null, Lim = c1 ? c1.PotImmMax : Infinity;
    const cap = accumulo ? p.CapAcc : 0, pAcc = r5 && eNum(r5.PotAccumulo) ? r5.PotAccumulo : Infinity;
    const segue = cap > 0 && r5 && r5.SegueAccumulo === "Sì", alternativa = r5 && r5.Caldaia === "alternativa", soloF23 = r5 && r5.CaricaF1 === "Sì";
    const fd = freddo(p, opz), Pass = assorbitore && fd.COP > 0 ? p.PotAss : 0, COP0 = fd.COP, EER = fd.EER;
    const assPrima = t3 && t3.Priorita === "assorbitore", nelCarico = t3 && t3.NelCarico === "Sì";
    const auxPieno = r6 ? r6.PortataAria * mac.Pth * r6.PotenzaSpecifica / 1000 + r6.Pompe : 0;
    const smalt = (fa, cop) => (t1 ? t1.TorreEl * fa * (1 + 1 / cop) - (t1.FrigoAdAcqua === "Sì" ? t1.TorreEl * fa * (1 + 1 / EER) : 0) : 0);
    const etaOff = p.EtaCaldaie, etaOn = x4 ? x4.EtaCaldaieOn : etaOff, cGas = (p.PGcald + c.AccGasThTot) * kEl / p.PCI;
    const fissaRete = r4 ? r4.PerditaFissa * r4.DeltaT / 1000 : 0;
    const ventA = p.RappDissip > 0 ? 1 / p.RappDissip : 0;
    // valore del calore del cogeneratore: gas di caldaia evitato (con X4 il resto delle caldaie rende diversamente)
    const valCalore = x4 ? (u, S) => (S / etaOff - (S - u) / etaOn) * cGas : (u) => u * CCal;
    // margine dell'ora con n unità al carico x (€), rispetto a tutto spento
    // S = calore per utenze e accumulo; Qa e risp = calore e kWh evitati dell'assorbitore, se la regolazione lo segue
    function margine(n, x, Pr, S, W, X, aux, Qa, risp) {
      const Pel = n * x * P1, F = Pel / etaEl(mac, x), Q = F * etaTh(mac, x) * fUt, u = Math.min(Q, S);
      const freddoEv = Qa > 0 ? Math.min(Q - u, Qa) / Qa * risp * W * kEl : 0;
      return Math.min(Pel, Pr) * W * kEl + Math.max(Pel - Pr, 0) * X + valCalore(u, S) - (costoGas(p, c, F, Pel) + Pel * COM) - aux * W * kEl + freddoEv;
    }
    let soc = 0, onPrima = 0, maxCaldaie = 0;
    for (let k = 0; k < N_ORE; k++) {
      const disp = k === 0 ? 0 : soc * (1 - p.PerdAcc);
      if (!valido[k]) { soc = cap > 0 ? disp : 0; onPrima = 0; if (O) O.soc[k] = soc; continue; }
      const m = mese[k], f = fascia[k], i = m * 3 + f, P = L.el[k], S = L.th[k], U = L.fr[k], W = p.PrezzoAcqMF[m][f], X = p.PrezzoCesMF[m][f];
      const fvk = fv ? num(fv[k]) : 0;
      const idx = (giornoMese[k] - 1) * 24 + k % 24, g0 = (p.FermoGiorno[m] - 1) * 24, fermo = idx >= g0 && idx < g0 + p.FermoOre[m];
      const V = fermo ? 5 : p.Codici[m][f];
      const Qa = Pass > 0 ? Math.min(Pass, U) / COP0 : 0;
      const spazio = cap > 0 ? Math.min(pAcc, Math.max(0, cap - disp)) : 0;
      const Srg = S + (nelCarico ? Qa : 0) + (segue ? spazio : 0);      // calore da inseguire
      // risparmio massimo dell'assorbitore nell'ora: tenerne conto serve solo a non superare il limite d'immissione
      const risp = Qa > 0 ? Math.max(0, Math.min(P, Qa * COP0 / EER) - smalt(Qa * COP0, COP0)) : 0;
      let n = 0, x = 0, causa = 0;
      const Smar = S + (segue ? spazio : 0), Qmar = nelCarico ? Qa : 0;
      const auxDi = (nu) => auxPieno * nu / N, Pr = (nu) => Math.max(0, P + auxDi(nu) - fvk);
      const tetto = (nu) => (Lim === Infinity ? 1 : Math.min(1, Math.max(0, P + auxDi(nu) - risp - fvk + Lim) / (nu * P1)));
      if (V === 5) causa = fermo ? 1 : 0;
      else {
        // per ogni numero di unità accese il carico voluto; vince la potenza più alta, a parità meno unità
        let elettrico = false, termico = false;
        const prova = (voluto) => {
          let pMax = 0;
          for (let nu = 1; nu <= N; nu++) {
            const xv = Math.min(voluto(nu), tetto(nu));
            if (xv >= xmin && xv > 0 && nu * xv > pMax * (1 + 1e-12)) { pMax = nu * xv; n = nu; x = xv; }
          }
          return n > 0;
        };
        const xe = (nu) => Pr(nu) / (nu * P1), xt = (nu) => xTermico(mac, Srg / nu);
        if (segue && r5.Isteresi > 0 && !onPrima && (V === 1 || V === 3) && disp > r5.Isteresi * cap && disp >= Math.min(S, pAcc)) causa = 4;
        else if (V === 4) { prova(() => 1); causa = n ? (n === N && x >= 1 ? 8 : 6) : 3; }
        else if (V === 1) {
          prova((nu) => Math.min(xe(nu), xt(nu), 1));
          const nr = n || 1; termico = xt(nr) < Math.min(xe(nr), tetto(nr)); elettrico = !termico;
        } else if (V === 2) {
          prova((nu) => Math.min(xe(nu), 1));
          if (!n && p.SottoMinimo === "Minimo tecnico (immette)" && Pr(1) > 0 && tetto(1) >= xmin) { n = 1; x = xmin; }
          elettrico = true;
        } else if (V === 3) { prova(xt); const nr = n || 1; termico = xt(nr) <= tetto(nr); elettrico = !termico; }
        else {                                       // economico: piena potenza se conviene, altrimenti segue il calore
          if (prova(() => 1) && margine(n, x, Pr(n), Smar, W, X, auxDi(n), Qmar, risp) > 0) { termico = false; elettrico = x < 1; }
          else {
            n = 0; x = 0;
            if (prova(xt) && margine(n, x, Pr(n), Smar, W, X, auxDi(n), Qmar, risp) > 0) termico = true;
            else { n = 0; x = 0; causa = 2; }
          }
        }
        if (n && marg && V <= 4 && margine(n, x, Pr(n), Smar, W, X, auxDi(n), Qmar, risp) < 0) { n = 0; x = 0; causa = 2; }
        if (causa !== 2 && !(causa === 4 && !n) && V !== 4) {
          if (!n) causa = termico ? 4 : 3;
          else causa = n === N && x >= 1 ? 8 : n === 1 && x <= xmin * (1 + 1e-12) ? 5 : elettrico ? 6 : 7;
        }
      }
      let Pel, F, Pt, util, ecc, defi, fa, qa, er, tor, car, sca, aux, copE;
      const bilancia = () => {
        const ee = etaEl(mac, x);
        Pel = n * x * P1; F = n ? Pel / ee : 0; Pt = F * etaTh(mac, x); aux = n ? auxDi(n) : 0;
        const Ut = Pt * fUt;
        fa = qa = er = tor = car = sca = 0; copE = COP0;
        const pro = Pass > 0 ? Math.min(Pass, U) : 0;
        const assorbi = (calore) => {
          fa = Math.min(pro, Math.min(calore, Ut * fd.quotaFumi) * copE);
          if (t3 && fa > 0 && fa < t3.CaricoMinimo * Pass) { copE = COP0 * t3.FattoreSottoMinimo; fa = Math.min(fa, Math.min(calore, Ut * fd.quotaFumi) * copE); }
          qa = fa === 0 ? 0 : fa / copE;
        };
        if (assPrima && pro > 0) { assorbi(Ut); util = Math.min(Ut - qa, S); ecc = Ut - util; }
        else { util = Math.min(Ut, S); ecc = Ut - util; if (pro > 0) assorbi(ecc); }
        defi = S - util;
        if (fa > 0) { er = Math.min(P, fa / EER); tor = smalt(fa, copE); }
        if (cap > 0) {
          car = Math.max(0, Math.min(ecc - qa, spazio));
          sca = soloF23 && f === 0 ? 0 : Math.min(defi, disp, pAcc);
        }
      };
      bilancia();
      if (alternativa && n && defi - sca > EPS) { n = 0; x = 0; causa = 0; bilancia(); }      // caldaia al posto del motore
      if (cap > 0) soc = disp + car - sca;
      const diss = ecc - qa - car + (Pt - Pt * fUt), utile = util + qa + sca, cald = defi - sca;
      const Lnet = P - er + tor + aux, autoFV = Math.min(fvk, Lnet), resto = Lnet - autoFV;
      const auto = Math.min(Pel, resto), imm = Pel - auto, prel = resto - auto;
      let immFV = fvk - autoFV, perso = 0;
      if (Lim !== Infinity && immFV + imm > Lim) { perso = Math.min(immFV, immFV + imm - Lim); immFV -= perso; }
      const on = n > 0 ? 1 : 0;
      if (cald > maxCaldaie) maxCaldaie = cald;
      A.el[i] += P; A.th[i] += S; A.fr[i] += U; A.Pel[i] += Pel; A.F[i] += F; A.Pt[i] += Pt; A.util[i] += util; A.utile[i] += utile; A.diss[i] += diss;
      A.carica[i] += car; A.scarica[i] += sca; A.caldaie[i] += cald; A.gasCald[i] += cald / ((on ? etaOn : etaOff) * p.PCI);
      A.freddo[i] += fa; A.q_ass[i] += qa; A.el_risp[i] += er; A.torre[i] += tor; A.aux[i] += aux;
      A.auto[i] += auto; A.imm[i] += imm; A.prel[i] += prel; A.on[i] += on; if (on && utile > 0) A.onUtile[i]++; A.onU[i] += n / N; A.avv[i] += Math.max(0, n - onPrima);
      A.elPre[i] += Math.max(0, P - fvk); A.immPre[i] += Math.min(Lim, Math.max(0, fvk - P)); A.immFV[i] += immFV; A.autoFV[i] += autoFV; A.fvPerso[i] += perso;
      if (r4 && S > 0) { const fx = Math.min(S, fissaRete); A.quotaTh[i] += (util + sca) / S * fx; A.thFissa[i] += fx; }
      cause[causa][i]++;
      onPrima = n;
      if (O) {
        O.x[k] = n * x / N; O.Pel[k] = Pel; O.F[k] = F; O.Pt[k] = Pt; O.utile[k] = utile; O.diss[k] = diss; O.caldaie[k] = cald; O.auto[k] = auto; O.imm[k] = imm;
        O.prel[k] = prel; O.soc[k] = soc; O.carica[k] = car; O.scarica[k] = sca; O.freddo[k] = fa; O.causa[k] = causa; O.unita[k] = n;
      }
    }
    const T = Object.fromEntries(CAMPI.map((n) => [n, somma(A[n])]));
    // calore utile che conta per il PES: al netto delle perdite di rete se si misura alle utenze (R4)
    let Hcar = T.utile;
    if (r4 && r4.MisuraCalore === "utenze") Hcar = T.q_ass + (T.utile - T.q_ass - T.quotaTh) * (1 - r4.QuotaPerdite);
    return { A, T, O, cause, ventA, Hcar, potAss: assorbitore ? p.PotAss : 0, copMedio: T.q_ass > 0 ? T.freddo / T.q_ass : null, socFinale: soc, maxCaldaie };
  }
  // disponibilità k: valore atteso tra acceso e tutto spento, su tutti i flussi (E3)
  function conDisponibilita(p, R, k) {
    const A = {}, spento = { ...Object.fromEntries(CAMPI.map((n) => [n, zeri()])) };
    for (const n of ["el", "th", "fr", "elPre", "immPre"]) spento[n] = R.A[n];
    spento.prel = R.A.elPre; spento.immFV = R.A.immPre; spento.caldaie = R.A.th;
    spento.autoFV = R.A.el.map((x, i) => x - R.A.elPre[i]); spento.gasCald = R.A.th.map((x) => x / (p.EtaCaldaie * p.PCI));
    for (const n of CAMPI) A[n] = R.A[n].map((x, i) => k * x + (1 - k) * spento[n][i]);
    return { ...R, A, T: Object.fromEntries(CAMPI.map((n) => [n, somma(A[n])])), Hcar: R.Hcar * k };
  }

  // ================================================================== 5. economia
  function economia(p, R, mac, c, man, invest, cb, orerev, { opz = attive(p), scenari = 4, tir = true, extraInv = 0 } = {}) {
    const { A, T, ventA } = R, { kEl, kR } = c, e = {};
    const valore = (v, prezzi) => { let s = 0; for (let i = 0; i < 36; i++) s += v[i] * prezzi[Math.floor(i / 3)][i % 3]; return s; };
    const mensile = (v) => Array.from({ length: 12 }, (_, m) => v[m * 3] + v[m * 3 + 1] + v[m * 3 + 2]);
    const accisa = (kwh) => CAR.accisaElettricaMese(p, kwh) * kEl;
    const GasPre = T.th / (p.EtaCaldaie * p.PCI), GasPost = opz.X4 ? T.gasCald : T.caldaie / (p.EtaCaldaie * p.PCI), GasCHP = T.F / p.PCI;
    const GasCHPel = Math.min(GasCHP, p.SC * T.Pel), Eel = T.Pel;
    // consumo per l'accisa: con l'assorbitore, la torre e i ventilatori; esclusi gli ausiliari del cogeneratore (esenti)
    const consPost = mensile(A.el.map((x, i) => x - A.el_risp[i] + A.torre[i] + A.diss[i] * ventA));
    e.C_ElPre = valore(A.elPre, p.PrezzoAcqMF) * kEl - valore(A.immPre, p.PrezzoCesMF);
    e.C_AccPre = mensile(A.el).reduce((s, x) => s + accisa(x), 0);
    e.C_GasPre = GasPre * (p.PGcald + c.AccGasThTot) * kEl;
    e.C_Pre = e.C_ElPre + e.C_AccPre + e.C_GasPre;
    e.C_ElPost = valore(A.prel, p.PrezzoAcqMF) * kEl;
    e.C_AccPost = consPost.reduce((s, x) => s + accisa(x), 0);
    e.C_GasPost = GasPost * (p.PGcald + c.AccGasThTot) * kEl;
    e.C_GasCHPm = GasCHPel * p.PGchp * kR + (GasCHP - GasCHPel) * p.PGchp * kEl;
    e.C_GasCHPa = GasCHPel * c.AccGasElEff * kR + (GasCHP - GasCHPel) * c.AccGasThTot * kEl;
    const x3 = opz.X3, nU = mac.unita;
    let fissa = p.ManutFissa;
    if (x3) {
      if (!(fissa > 0) && mac.P1 >= p.SogliaMicroKW) throw Object.assign(new Error("X3 – la manutenzione fissa (ManutFissa) non può restare vuota"), { mancanti: ["ManutFissa"] });
      if (mac.P1 < (p.SogliaMicroKW || 50)) fissa = Math.max(fissa, x3.MinimoMicro);
    }
    e.C_Man = (Eel / 1000 * man + fissa * nU) * kEl;
    e.C_Olio = Eel / 1000 * p.OlioKg * p.OlioPrezzo * kEl;
    e.C_Avv = T.avv * p.CostoAvv * kEl;
    e.C_Vent = valore(A.diss, p.PrezzoAcqMF) * ventA * kEl;
    e.R_Imm = -(valore(A.imm, p.PrezzoCesMF) + valore(A.immFV, p.PrezzoCesMF));
    e.R_TEE = -cb * p.PrezzoTEE;
    // --- voci delle opzioni (0 se spente)
    const { T1: t1, E1: e1, C10: c10, C8: c8 } = opz;
    e.C_Acqua = 0; e.C_ManAss = 0; e.C_Adempimenti = 0; e.R_Calore = 0; e.C_CO2 = 0;
    if (t1) {
      const smaltito = T.freddo + T.q_ass - (t1.FrigoAdAcqua === "Sì" ? T.freddo * (1 + 1 / freddo(p, opz).EER) : 0);
      e.C_Acqua = smaltito * t1.Acqua * (1 + t1.Spurgo) / 1000 * t1.PrezzoAcqua * kEl;
      e.C_ManAss = R.potAss * t1.Manutenzione * kEl;
    }
    let invExtra = extraInv;
    if (e1 && e1.CompresiNelContratto !== "Sì") {
      e.C_Adempimenti = (num(e1.Officina) + num(e1.Dogane) + num(e1.Verifiche) + num(e1.PraticaCAR)) * kEl;
      invExtra += num(e1.Misuratori);
    }
    if (opz.C1) invExtra += opz.C1.CostoConnessione;
    if (opz.D14) invExtra += opz.D14.SpazioM2 * opz.D14.CostoSpazio;
    let calGas = 0, calFisso = 0;
    if (c10) {
      // sulla parte venduta il titolare non risparmia il gas di caldaia (era del cliente): incassa il prezzo del calore
      const venduto = c10.QuotaVenduta * T.utile, fatturato = Math.max(venduto, c10.MinimoContratto * 1000);
      const pGas = 1 / (c10.EtaRiferimento * p.PCI), evitato = venduto / (p.EtaCaldaie * p.PCI) * kEl;
      calGas = fatturato * p.PGcald * pGas - evitato * p.PGcald;
      calFisso = fatturato * (c.AccGasThTot * pGas + c10.QuotaAmmortamento / 1000) - evitato * c.AccGasThTot;
      e.CaloreVenduto = venduto; e.CaloreFatturato = fatturato; e.RicavoCalore = fatturato * ((p.PGcald + c.AccGasThTot) * pGas + c10.QuotaAmmortamento / 1000);
      e.R_Calore = -(calGas + calFisso);
    }
    if (c8 && c8.GiaNelGas !== "Sì") {
      if (!["chp", "differenza"].includes(c8.Base)) throw new Error("C8: Base può essere «chp» o «differenza»");
      e.CostoCO2annuo = (GasCHP + (c8.Base === "differenza" ? GasPost - GasPre : 0)) * p.CO2gas / 1000 * c8.PrezzoCO2 * kEl;
      if (p.AnnoEsercizio >= c8.AnnoInizio) e.C_CO2 = e.CostoCO2annuo;
    }
    const extraOM = e.C_Acqua + e.C_ManAss + e.C_Adempimenti;
    e.C_Post = e.C_ElPost + e.C_AccPost + e.C_GasPost + e.C_GasCHPm + e.C_GasCHPa + e.C_Man + e.C_Olio + e.C_Avv + e.C_Vent + e.R_Imm + e.R_TEE + extraOM + e.R_Calore + e.C_CO2;
    e.Risparmio = e.C_Pre - e.C_Post;
    // componenti: elettricità, gas (solo materia), accise ed esercizio, certificati; ognuna cresce con il suo indice
    const caldMat = (GasPre - GasPost) * p.PGcald * kEl, caldAcc = (GasPre - GasPost) * c.AccGasThTot * kEl;
    e.S_el = e.C_ElPre - e.C_ElPost - e.C_Vent - e.R_Imm;
    e.S_gas = caldMat - e.C_GasCHPm + calGas;
    e.S_om = e.C_AccPre - e.C_AccPost + caldAcc - e.C_GasCHPa - e.C_Man - e.C_Olio - e.C_Avv - extraOM + calFisso;
    e.S_tee = -e.R_TEE;
    e.InvTot = (invest + invExtra) * kEl;
    e.CostoRev = p.RevPerc * invest * kEl;
    const ore = T.onU;
    Object.assign(e, { GasPre, GasPost, GasCHP, GasCHPel, OreUnita: ore, AnniVita: ore === 0 ? 999 : p.VitaOre / ore });
    // tre scenari come il foglio v5; il quarto (a scelta) solo se è compilato
    const sc = [1, 2, 3, 4].map((j) => (j === 1 ? ["Tasso", "CrescEl", "CrescGas"] : [`Tasso${j}`, `CrescEl${j}`, `CrescGas${j}`]).map((n) => p[n])).filter((v) => v.every(eNum)).slice(0, scenari);
    e.scenari = sc.map((s) => flussi(p, e, s, { anniVita: e.AnniVita, ore, orerev, opz, tir }));
    Object.assign(e, { quota: e.scenari[0].quota, nrev: e.scenari[0].nrev, VAN: e.scenari[0].VAN, TIR: e.scenari[0].TIR, PBatt: e.scenari[0].PBatt, PBsempl: rientro(e.scenari[0].cumulato) });
    if (e.scenari[0].finanziamento) e.Finanziamento = e.scenari[0].finanziamento;
    e.InvSuRisp = e.Risparmio <= 0 ? "non rientra" : e.InvTot / e.Risparmio;
    // costo dell'elettricità prodotta sulla vita dell'impianto
    const [r, ie, ig] = sc[0];
    let en = 0, costi = 0;
    for (let y = 1; y <= ANNI; y++) {
      const q = e.quota[y - 1], d = (1 + r) ** y, om = (1 + p.CrescOM) ** (y - 1);
      en += q * Eel / 1000 / d;
      costi += (q * ((e.C_GasCHPm - caldMat - calGas) * (1 + ig) ** (y - 1) + (e.C_GasCHPa + e.C_Man + e.C_Olio + e.C_Avv - caldAcc + extraOM - calFisso) * om + e.C_Vent * (1 + ie) ** (y - 1)
        + costoCO2(p, e, opz, y)) + e.nrev[y - 1] * e.CostoRev * om) / d;
    }
    e.LCOE = en > 0 ? (e.InvTot + costi) / en : null;
    e.ValoreElMedio = Eel > 0 ? (e.C_ElPre - e.C_ElPost - e.R_Imm) / Eel * 1000 : null;
    e.SparkSpread = Eel > 0 ? e.ValoreElMedio - (e.C_GasCHPm + e.C_GasCHPa) / Eel * 1000 : null;
    // «se il gas fosse a uso domestico» e «con l'altra aliquota IVA sul gas del cogeneratore»
    const Vpost = GasPost + GasCHP - GasCHPel;
    e.RispDomestico = e.Risparmio + (CAR.accisaGasDomestica(p.Dom, GasPre) - CAR.accisaGasDomestica(p.Dom, Vpost)) * kEl - (GasPre - Vpost) * p.AccGasTh * kEl;
    const diff = p.IVAdet === "Sì" ? 0 : GasCHPel * (p.PGchp + c.AccGasElEff) * (p.IVAord - p.IVArid);
    e.RispAltraIVA = p.IVAgasCHP === "22 % (ordinaria)" ? e.Risparmio + diff : e.Risparmio - diff;
    return e;
  }
  const costoCO2 = (p, e, opz, y) => (opz.C8 && e.CostoCO2annuo && p.AnnoEsercizio + y - 1 >= opz.C8.AnnoInizio ? e.CostoCO2annuo : 0);
  // flussi di cassa di uno scenario [tasso, crescita elettricità, crescita gas]
  function flussi(p, e, [r, ie, ig], { anniVita, ore, orerev, opz = {}, inv = e.InvTot, anniTEE = p.AnniTEE, ultimoAnno = Infinity, tir = true }) {
    const F = [-inv], quota = [], nrev = [], fatte = (y) => Math.max(0, Math.floor((Math.min(y, anniVita) * ore - 0.001) / orerev));
    for (let y = 1; y <= ANNI; y++) {
      const att = y <= p.Durata && y <= ultimoAnno ? 1 : 0, q = att * Math.min(1, Math.max(0, anniVita - (y - 1)));
      const nr = !att || !(orerev > 0) ? 0 : fatte(y) - fatte(y - 1), om = (1 + p.CrescOM) ** (y - 1);
      quota.push(q); nrev.push(nr);
      F.push(q * (e.S_el * (1 + ie) ** (y - 1) + e.S_gas * (1 + ig) ** (y - 1) + e.S_om * om + (y <= anniTEE ? e.S_tee : 0) - costoCO2(p, e, opz, y)) - nr * e.CostoRev * om);
    }
    let finanziamento = null;
    if (opz.C13 && inv > 0) {                       // rata costante; il prestito riduce l'esborso iniziale
      const { Quota: q, Tasso: i, Anni: n } = opz.C13;
      if (!(q >= 0 && q <= 1) || !(Number.isInteger(n) && n >= 1 && n <= ANNI) || !(i >= 0)) throw new Error("C13: quota tra 0 e 1, tasso non negativo, anni interi da 1 a 30");
      const importo = q * inv, rata = i === 0 ? importo / n : importo * i / (1 - (1 + i) ** -n);
      F[0] += importo;
      for (let y = 1; y <= n; y++) F[y] -= rata;
      finanziamento = { importo, rata, interessi: rata * n - importo };
    }
    const cum = [], cumAtt = [];
    let a = 0, b = 0;
    F.forEach((x, t) => { a += x; b += x / (1 + r) ** t; cum.push(a); cumAtt.push(b); });
    return { VAN: b, TIR: tir ? irr(F) : null, PBatt: rientro(cumAtt), flussi: F, cumulato: cum, cumulatoAttualizzato: cumAtt, quota, nrev, finanziamento };
  }
  // primo anno dopo il quale il cumulato resta >= 0 (ultimo rientro, interpolato); «non rientra» se finisce negativo
  function rientro(cum) {
    if (cum[cum.length - 1] < 0) return "non rientra";
    let pb = 0;
    for (let y = 0; y < cum.length - 1; y++) if (cum[y] < 0 && cum[y + 1] >= 0) pb = y - cum[y] / (cum[y + 1] - cum[y]);
    return pb;
  }
  // tasso interno per bisezione, partendo dal cambio di segno più vicino al 10 %; null se non esiste
  function irr(F) {
    const npv = (r) => { const v = 1 / (1 + r); let s = 0; for (let i = F.length - 1; i >= 0; i--) s = s * v + F[i]; return s; };
    if (!F.some((x) => x < 0) || !F.some((x) => x > 0)) return null;
    let lo = null, prec = npv(-0.9);
    for (let i = 1; i <= 1090; i++) {
      const a = -0.9 + (i - 1) * 0.01, v = npv(a + 0.01);
      if (prec * v <= 0 && (lo === null || Math.abs(a - 0.1) < Math.abs(lo - 0.1))) lo = a;
      prec = v;
    }
    if (lo === null) return null;
    let hi = lo + 0.01;
    for (let i = 0; i < 100; i++) { const m = (lo + hi) / 2; if (npv(lo) * npv(m) <= 0) hi = m; else lo = m; }
    return (lo + hi) / 2;
  }

  // ================================================================== 6. emissioni
  function emissioni(p, R, e) {
    const { T, ventA } = R, vent = T.diss * ventA, cr = p.CreditoImm === "Sì" ? 1 : 0, tepGas = p.PCI * 1000 / 11630;
    const netto = T.prel + vent - cr * T.imm, dGas = e.GasPost + e.GasCHP - e.GasPre;
    const f = (gas, kwh, fr) => gas * p.CO2gas / 1000 + kwh * fr / 1000;
    const r = { tep_pre: e.GasPre * tepGas / 1000 + T.elPre / 1000 * p.TepEl, tep_post: (e.GasPost + e.GasCHP) * tepGas / 1000 + netto / 1000 * p.TepEl,
      co2_pre: f(e.GasPre, T.elPre, p.CO2rete), co2_post: f(e.GasPost + e.GasCHP, netto, p.CO2rete) };
    // variazione = A + B·fattore di rete: per ogni fattore e il valore che la annulla
    const a = dGas * p.CO2gas / 1000, b = (netto - T.elPre) / 1000;
    return { ...r, TepRisparmiati: r.tep_post - r.tep_pre, CO2Risparmiata: r.co2_post - r.co2_pre,
      CO2perFattore: Object.fromEntries(Object.entries(p.FattoriCO2).map(([k, x]) => [k, a + b * x])), CO2pareggio: b !== 0 ? -a / b : null };
  }

  // ================================================================== 7. tutto insieme
  function manutenzione(p, mod, kWe, opz) {
    if (eNum(p.ManutOverride)) return p.ManutOverride;
    const v = opz.X3 && opz.X3.Curva;
    if (!v) return mod.manut;
    const c = [...v].sort((a, b) => a[0] - b[0]);                 // €/MWhe per taglia, lineare nel logaritmo della potenza
    if (kWe <= c[0][0]) return c[0][1];
    for (let i = 1; i < c.length; i++) if (kWe <= c[i][0]) return c[i - 1][1] + (c[i][1] - c[i - 1][1]) * Math.log(kWe / c[i - 1][0]) / Math.log(c[i][0] / c[i - 1][0]);
    return c[c.length - 1][1];
  }
  // importo a mano = fattore di scala 1 (e una unità), scalato con l'esponente; altrimenti €/kWe × potenza
  function investimento(p, mod, scala, unita) {
    const uno = p.MetodoInvest === "importo a mano" && eNum(p.InvestOverride) ? p.InvestOverride * scala ** p.EspScala : num(mod.eurkwe) * mod.kWe * scala;
    return uno * unita;
  }
  // un caso completo: macchina, ore, CAR, economia
  function caso(p, { cal, L, opz, mod = p.Mod, scala = p.Scala, invest = null, man = null, accumulo = true, assorbitore = true, dettaglio = false, scenari = 4, tir = true, extraInv = 0 }) {
    const mac = macchinaCon(p, mod, scala, opz), mn = man === null ? manutenzione(p, mod, mac.P1, opz) : man, c = costanti(p, mn);
    const inv = invest === null ? investimento(p, mod, scala, mac.unita) : invest;
    const R = simulaOre(p, cal, L, mac, c, { accumulo, assorbitore, dettaglio, opz });
    if (accumulo && opz.R5) extraInv += p.CapAcc * opz.R5.CostoKWh;
    return chiudiCaso(p, { mac, c, R, mn, inv, orerev: num(mod.orerev), opz, scenari, tir, extraInv });
  }
  function chiudiCaso(p, d) {
    const { T } = d.R, car = CAR.carPes(p, d.mac, T.Pel / 1000, d.R.Hcar / 1000, T.F / 1000, T.imm / 1000);
    const eco = economia(p, d.R, d.mac, d.c, d.mn, d.inv, car.CB, d.orerev, { opz: d.opz, scenari: d.scenari, tir: d.tir, extraInv: d.extraInv });
    return { ...d, car, eco };
  }
  const rigaTaglia = (k, ritorno) => ({ kWe: k.mac.Pn, ore: Math.round(k.R.T.on), ore_eq: k.R.T.Pel / k.mac.Pn, E: k.R.T.Pel / 1000, H: k.R.T.utile / 1000, diss: k.R.T.diss / 1000,
    PES: k.car.PES, CAR: k.car.CAR, CB: k.car.CB, risparmio: k.eco.Risparmio, invest: k.eco.InvTot, VAN: k.eco.VAN, PB: ritorno(k.eco) });
  const contesto = (p) => { const opz = attive(p), cal = calendario(p.Anno, p.FestaExtra); return { opz, cal, L: carichi(p, cal, opz) }; };
  // 10 taglie: fattori sul modello scelto, stessa logica oraria, senza accumulo né assorbitore
  function dimensiona(p, x = contesto(p)) {
    return p.ScaleDim.filter((s) => s > 0).map((s) => {
      const uni = x.opz.D14 ? x.opz.D14.Unita : 1, inv = investimento(p, p.Mod, p.Scala, uni) * (s / p.Scala) ** p.EspScala;
      const man = eNum(p.ManutOverride) || (x.opz.X3 && x.opz.X3.Curva) ? null : p.Mod.manut;
      return { scala: s, ...rigaTaglia(caso(p, { ...x, scala: s, invest: inv, man, accumulo: false, assorbitore: false, scenari: 1, tir: false }), (e) => e.PBsempl) };
    });
  }
  // modelli del database: manutenzione, revisioni ed €/kWe di ciascuno
  function dimensionaModelli(p, x = contesto(p), nomi = p.ModelliDim) {
    return nomi.filter((n) => n).map((n) => {
      const mod = p.DB && p.DB[n];
      if (!mod) throw new Error(`modello non trovato: «${n}»`);
      return { modello: n, ...rigaTaglia(caso(p, { ...x, mod, scala: 1, invest: mod.eurkwe * mod.kWe * (x.opz.D14 ? x.opz.D14.Unita : 1), man: mod.manut, accumulo: false, assorbitore: false, scenari: 1, tir: false }), (e) => e.InvSuRisp) };
    });
  }
  // ±30 % sulla materia di elettricità e gas, a funzionamento fisso (come il foglio)
  function sensibilita(p, e, passi = [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3]) {
    let vEl = 0, vGas = 0;
    e.quota.forEach((q, i) => { const d = (1 + p.Tasso) ** (i + 1); vEl += q * e.S_el * (1 + p.CrescEl) ** i / d; vGas += q * e.S_gas * (1 + p.CrescGas) ** i / d; });
    const perSm3 = e.C_GasCHPm / p.PGchp;                          // Sm³ del cogeneratore con la loro IVA
    return { passi, risparmio: passi.map((a) => passi.map((b) => e.Risparmio + e.S_el * a + e.S_gas * b)), VAN: passi.map((a) => passi.map((b) => e.VAN + vEl * a + vGas * b)),
      gasCHPpareggio: perSm3 > 0 ? p.PGchp + e.Risparmio / perSm3 : null, variazioneGasPareggio: e.S_gas < 0 ? -e.Risparmio / e.S_gas : null,
      variazioneElPareggio: e.S_el > 0 ? -e.Risparmio / e.S_el : null };
  }
  function esegui(ing, { norme = null, dettaglio = false, dimensionamento = true } = {}) {
    const p = ing._pronto ? ing : prepara(ing, norme), x = contesto(p), { opz, cal, L } = x;
    const k = caso(p, { ...x, dettaglio }), { mac, R, car, eco } = k, { T } = R, em = emissioni(p, R, eco);
    const out = { TotCaricoEl: T.el, TotCaricoTh: T.th, TotEel: T.Pel, TotAuto: T.auto, TotImm: T.imm, TotPrel: T.prel, TotPth: T.Pt, TotUtile: T.utile, TotDissip: T.diss, TotCaldaie: T.caldaie,
      TotFreddo: T.freddo, TotComb: T.F, TotOre: T.on, TotAvvii: T.avv, TotGasCHP: T.F / p.PCI, OreEq: T.Pel / mac.Pn, Pel_n: mac.Pn, Pth_n: mac.Pth, xmin: mac.xmin,
      ...car, ValoreTEE: car.CB * p.PrezzoTEE, ...eco, ...em, PBatt_scenari: eco.scenari.map((s) => s.PBatt), TIR_scenari: eco.scenari.map((s) => s.TIR), VAN_scenari: eco.scenari.map((s) => s.VAN) };
    out.CO2spec = CAR.co2Specifica(car.E_CHP, R.Hcar / 1000, car.F_CHP, p.CO2gas / p.PCI * 1000);
    out.matrice = R.A;                              // 36 valori per grandezza: mese × 3 + fascia
    out.sensibilita = sensibilita(p, eco);
    if (dimensionamento) { out.dimensionamento = dimensiona(p, x); out.dimensionamento_modelli = p.DB ? dimensionaModelli(p, x) : []; }
    if (dettaglio) { out.ore = R.O; out.carichi = L; out.calendario = cal; }
    out.opzioniAttive = Object.keys(opz);
    out.avvisi = [...p._avvisi, ...recupero(opz).avvisi, ...freddo(p, opz).avvisi];
    out.MaxCaldaie = R.maxCaldaie;
    if (eNum(p.PotCaldaie) && R.maxCaldaie > p.PotCaldaie) out.avvisi.push({ codice: "CALDAIE", livello: "rosso", valore: R.maxCaldaie, testo: "Le caldaie non coprono l'integrazione massima (kW)" });
    controlli(p, x, k, out);
    analisi(p, x, k, out);
    return out;
  }

  // ================================================================== 8. controlli e tabelle delle opzioni
  function percentile(v, q) {                        // interpolazione lineare, come numpy
    const s = Float64Array.from(v).sort(), h = (s.length - 1) * q, i = Math.floor(h);
    return s.length ? s[i] + (h - i) * (s[Math.min(i + 1, s.length - 1)] - s[i]) : NaN;
  }
  const valideDi = (cal, v, mesi = null) => v.filter((_, k) => cal.valido[k] && (!mesi || mesi.includes(cal.mese[k])));
  // curva di durata a n punti: [ora, kW] dal carico più alto
  function durata(cal, v, n = 200) {
    const s = valideDi(cal, v).sort().reverse();
    return Array.from({ length: n + 1 }, (_, i) => { const k = Math.min(s.length - 1, Math.round(i / n * (s.length - 1))); return [k + 1, s[k]]; });
  }
  const ESTATE = [5, 6, 7, 8];                       // giugno-settembre
  function controlli(p, { opz, cal, L }, { mac, c, R, eco }, out) {
    const { A, T } = R, mesi = (v) => Array.from({ length: 12 }, (_, m) => v[m * 3] + v[m * 3 + 1] + v[m * 3 + 2]), oreM = mesi(cal.oreMF);
    const di = (codice, livello, valore, testo, altro = {}) => out.avvisi.push({ codice, livello, valore, testo, ...altro });
    const { D1, D2, D3, D4, D6, D8, D11, D12, C3, L6, L7, E1, D14, T3 } = opz;
    if (D1) {
      const h = out.OreEq, g = out.TotGasCHP / mac.Pn;
      di("D1", h < D1.OreRosso ? "rosso" : h <= D1.OreVerde ? "giallo" : "verde", h, "Ore equivalenti a piena potenza", { gasPerKWe: g, gasBasso: g < D1.GasMinKWe });
    }
    if (D2) {
      const on = mesi(A.on), coperti = on.filter((h, m) => h > D2.QuotaOreMese * oreM[m]).length;
      di("D2", coperti >= D2.MesiMin ? "verde" : "giallo", coperti, "Mesi con il cogeneratore acceso per la quota di ore richiesta");
      const e = ESTATE.reduce((s, m) => s + mesi(A.onUtile)[m], 0) / ESTATE.reduce((s, m) => s + oreM[m], 0);
      di("D2e", e >= D2.QuotaEstiva ? "verde" : "giallo", e, "Quota di ore da giugno a settembre con calore utile");
    }
    if (D3) {
      out.ZoccoloAnnuo = percentile(valideDi(cal, L.th), 0.1); out.ZoccoloEstivo = percentile(valideDi(cal, L.th, ESTATE), 0.1);
      const z = out.ZoccoloEstivo;
      di("D3", z < D3.ZoccoloMin || mac.Pth > D3.RapportoMax * z ? "giallo" : "verde", z, "Zoccolo termico estivo (10° percentile, kWt)", { rapporto: z > 0 ? mac.Pth / z : null });
    }
    if (D4) {
      out.CaricoBaseEl = percentile(valideDi(cal, L.el), 1 - D4.QuotaOre);
      const ins = p.Codici.some((r) => r.includes(2)), qi = T.Pel > 0 ? T.imm / T.Pel : 0;
      di("D4", (ins && mac.Pn > out.CaricoBaseEl) || qi > D4.ImmissioneMax ? "giallo" : "verde", mac.Pn, "Potenza contro carico elettrico di base e quota immessa", { caricoBase: out.CaricoBaseEl, quotaImmessa: qi });
    }
    if (D6) out.cause = CAUSE.map((nome, i) => ({ codice: i, nome, ore: somma(R.cause[i]), mf: Array.from(R.cause[i]) }));
    if (D8) { const x = T.utile / 1000 / mac.Pn; di("D8", x < D8.Min || x > D8.Max ? "giallo" : "verde", x, "Calore utile per kWe (MWh/kWe)"); }
    if (D11) {
      const q = T.Pt > 0 ? T.diss / T.Pt : 0, pt = mesi(A.Pt), ds = mesi(A.diss);
      out.dissipatoMensile = ds.map((x, m) => (pt[m] > 0 ? x / pt[m] : 0));
      di("D11", q > D11.QuotaMax ? "giallo" : "verde", q, "Calore dissipato su calore prodotto");
    }
    if (D12) {
      const E = mesi(A.Pel), H = mesi(A.utile), F = mesi(A.F);
      out.primariaMensile = E.map((x, m) => (x / D12.EtaSistema + H[m] / p.EtaCaldaie - F[m]) / 1000);        // MWh
      out.primariaAnnua = somma(out.primariaMensile);
    }
    if (C3) {
      const mf = (f) => Array.from({ length: 12 }, (_, m) => [0, 1, 2].map((j) => f(m * 3 + j, m, j)));
      const quota = (v, i) => (A.Pel[i] > 0 ? v / A.Pel[i] : null);
      out.costoMarginale = {
        // kWh in più consumato: dalla rete, o dall'immissione persa (media pesata sull'energia); calore: gas di caldaia
        elettricita: mf((i, m, j) => (A.prel[i] + A.imm[i] > 0 ? (A.prel[i] * p.PrezzoAcqMF[m][j] * c.kEl + A.imm[i] * p.PrezzoCesMF[m][j]) / (A.prel[i] + A.imm[i]) : null)),
        calore: mf((i) => (A.caldaie[i] + A.diss[i] > 0 ? (opz.X4 ? A.gasCald[i] * (p.PGcald + c.AccGasThTot) * c.kEl : A.caldaie[i] * c.CCal) / (A.caldaie[i] + A.diss[i]) : null)),
        kWhProdotto: mf((i) => quota(costoGas(p, c, A.F[i], A.Pel[i]) + A.Pel[i] * c.COM + A.avv[i] * p.CostoAvv * c.kEl - A.utile[i] * c.CCal, i)),
        prezzoEvitato: mf((i, m, j) => quota(A.auto[i] * p.PrezzoAcqMF[m][j] * c.kEl + A.imm[i] * p.PrezzoCesMF[m][j], i)),
      };
    }
    if (L6) {
      const Q = T.utile - T.q_ass + T.caldaie, r4 = opz.R4, cons = r4 ? (Q - T.thFissa) * (1 - r4.QuotaPerdite) : Q;
      const gas = T.F + (eco.GasPost * p.PCI), fp = cons > 0 ? Math.max(0, (gas - T.Pel / L6.EtaSistema) / cons) : null;
      out.rete = { quotaCogenerata: Q > 0 ? (T.utile - T.q_ass) / Q : 0, fPnren: fp === null ? null : fp * (1 - L6.QuotaRinnovabileGas), fPren: fp === null ? null : fp * L6.QuotaRinnovabileGas,
        metodo: "elettricità al rendimento di sistema, resto del gas al calore consegnato, valori negativi a zero" };
      di("L6", out.rete.quotaCogenerata >= L6.QuotaCogMin ? "verde" : "giallo", out.rete.quotaCogenerata, "Quota di calore cogenerato in rete");
    }
    if (L7) {
      const vent = T.diss * R.ventA, tep = (gas, kwh) => gas * p.PCI / 1000 * L7.TepGasMWh + kwh / 1000 * p.TepEl, TJ = (gas, kwh) => (gas * p.PCI + kwh) * 3.6e-6;
      out.tepEntranti = { prima: tep(eco.GasPre, T.elPre), dopo: tep(eco.GasPost + eco.GasCHP, T.prel + vent), TJprima: TJ(eco.GasPre, T.elPre), TJdopo: TJ(eco.GasPost + eco.GasCHP, T.prel + vent) };
      const x = out.tepEntranti.TJdopo;
      di("L7", x > L7.SogliaDiagnosiTJ ? "giallo" : "info", x, x > L7.SogliaGestioneTJ ? "Consumo oltre la soglia del sistema di gestione dell'energia (TJ)" : x > L7.SogliaDiagnosiTJ ? "Consumo oltre la soglia della diagnosi (TJ)" : "Consumo sotto le soglie europee (TJ)");
    }
    if (E1 && E1.CompresiNelContratto !== "Sì") {
      const v = ["Officina", "Dogane", "Verifiche", "PraticaCAR", "Misuratori"].filter((n) => !eNum(E1[n]));
      if (v.length) di("E1", "giallo", v.length, `Costi da compilare (ora 0 €): ${v.join(", ")}`);
    }
    if (D14 && eNum(D14.CostoUnitaGrande) && eco.InvTot / c.kEl > D14.CostoUnitaGrande) di("D14", "giallo", eco.InvTot / c.kEl, "Le unità in cascata costano più di una sola unità grande", { grande: D14.CostoUnitaGrande });
    if (T3) out.PotAssProposta = T3.QuotaProposta * mac.Pth * mac.fUt * freddo(p, opz).COP;
  }

  // ================================================================== 9. analisi che rifanno il calcolo
  const scalaPrezzi = (p, a, g) => { const s = (M) => M.map((r) => r.map((x) => x * a)); return { ...p, PrezzoAcqMF: s(p.PrezzoAcqMF), PrezzoCesMF: s(p.PrezzoCesMF), PGcald: p.PGcald * g, PGchp: p.PGchp * g }; };
  // regolazione che guarda i prezzi: solo il modo economico o «spegni se il margine è negativo»
  const guardaPrezzi = (p, opz) => !!opz.MARGINE || p.Codici.some((r) => r.includes(6));
  function forbice(p, x, base, { VarEl, VarGas }) {
    const p2 = scalaPrezzi(p, 1 + VarEl, 1 + VarGas), fisso = chiudiCaso(p2, { ...base, c: costanti(p2, base.mn), scenari: 1, tir: false });
    const rifatto = caso(p2, { ...x, invest: base.inv, man: base.mn, scenari: 1, tir: false });
    const v = (k) => ({ costo: k.eco.C_Post, risparmio: k.eco.Risparmio, VAN: k.eco.VAN, ore: k.R.T.on });
    const e = base.eco, cambia = guardaPrezzi(p, x.opz);
    // prezzo dell'elettricità (in rapporto a oggi) che azzera il risparmio annuo, a gas fermo
    const pareggioFisso = e.S_el > 0 ? 1 - e.Risparmio / e.S_el : null;
    let pareggioRifatto = pareggioFisso;
    if (cambia) {
      const ris = (a) => caso(scalaPrezzi(p, a, 1), { ...x, invest: base.inv, man: base.mn, scenari: 1, tir: false }).eco.Risparmio;
      let lo = 0, hi = 5;
      if (ris(lo) >= 0 || ris(hi) < 0) pareggioRifatto = null;          // senza costi fissi il margine non scende mai sotto zero
      else { for (let i = 0; i < 30; i++) { const m = (lo + hi) / 2; if (ris(m) >= 0) hi = m; else lo = m; } pareggioRifatto = hi; }
    }
    const rap = (M) => { let s = 0, k = 0; for (let i = 0; i < 36; i++) { s += M[Math.floor(i / 3)][i % 3] * base.R.A.el[i]; k += base.R.A.el[i]; } return k > 0 ? s / k / p.PGchp : null; };
    return { VarEl, VarGas, funzionamentoFisso: v(fisso), regolazioneRifatta: v(rifatto), spento: { costo: fisso.eco.C_Pre }, regolazioneCambia: cambia,
      rapportoOggi: rap(p.PrezzoAcqMF), pareggioFisso, pareggioRifatto };
  }
  function analisi(p, x, base, out) {
    const { C2, E3, E4, R5, T2, T4 } = x.opz;
    if (C2) out.forbice = forbice(p, x, base, C2);
    if (E3) {
      const una = (k, ultimo) => {
        const q = chiudiCaso(p, { ...base, R: conDisponibilita(p, base.R, k), scenari: 1, tir: false });
        const f = flussi(p, q.eco, [p.Tasso, p.CrescEl, p.CrescGas], { anniVita: q.eco.AnniVita, ore: q.eco.OreUnita, orerev: base.orerev, opz: x.opz, ultimoAnno: ultimo });
        return { disponibilita: k, annoFermo: ultimo === Infinity ? null : ultimo, risparmio: q.eco.Risparmio, VAN: f.VAN, PBatt: f.PBatt, CB: q.car.CB };
      };
      out.scenariFermo = [una(E3.DispBase, Infinity), una(E3.DispBassa, Infinity), una(E3.DispBase, E3.AnnoFermo), una(E3.DispBassa, E3.AnnoFermo)];
    }
    if (E4) {
      const e = base.eco, ore = e.OreUnita, sc = [p.Tasso, p.CrescEl, p.CrescGas], vita = (h) => (ore > 0 ? h / ore : 999), kEl = base.c.kEl;
      const f = (inv, h) => flussi(p, e, sc, { anniVita: vita(h), ore, orerev: 0, opz: { ...x.opz, C13: null }, inv, anniTEE: E4.AnniTEEresidui, tir: false });
      const residue = Math.max(0, E4.OreLimite - E4.OreFatte);
      const v = [["continuare", f(0, residue).VAN, vita(residue)], ["revisionare", f(E4.CostoRevisione * kEl, residue + E4.OreDopoRevisione).VAN, vita(residue + E4.OreDopoRevisione)], ["dismettere", -E4.CostoDismissione * kEl, 0]];
      out.esistente = v.map(([scelta, VAN, anni]) => ({ scelta, VAN, anni: Math.min(anni, p.Durata) }));
      out.esistenteMigliore = [...out.esistente].sort((a, b) => b.VAN - a.VAN)[0].scelta;
    }
    if (R5) {
      if (!(p.CapAcc > 0)) throw Object.assign(new Error("R5: serve la capacità dell'accumulo (CapAcc)"), { mancanti: ["CapAcc"] });
      out.volumi = R5.Volumi.map((f) => {
        const k = f === 1 ? base : caso({ ...p, CapAcc: p.CapAcc * f }, { ...x, invest: base.inv, man: base.mn, scenari: 1, tir: false });
        return { fattore: f, kWh: p.CapAcc * f, ore: k.R.T.on, avviamenti: k.R.T.avv, dissipato: k.R.T.diss / 1000, risparmio: k.eco.Risparmio, VAN: k.eco.VAN };
      });
    }
    if (T2 && p.PotAss > 0) {
      out.copDegradato = [0.95, 0.9].map((f) => {
        const T2b = { ...T2, COPminimo: T2.COPminimo * f, COPdoppio: T2.COPdoppio * f }, k = caso({ ...p, COPass: p.COPass * f }, { ...x, opz: { ...x.opz, T2: T2b }, invest: base.inv, man: base.mn, scenari: 1, tir: false });
        return { fattore: f, freddo: k.R.T.freddo / 1000, risparmio: k.eco.Risparmio, VAN: k.eco.VAN };
      });
    }
    if (T4) {
      const cop = freddo(p, x.opz).COP;
      out.trigenerazione = [];
      for (const s of p.ScaleDim.filter((y) => y > 0)) for (const q of T4.Quote) {
        const mac = macchinaCon(p, p.Mod, s, x.opz), PotAss = q * mac.Pth * mac.fUt * cop, p2 = { ...p, PotAss };
        const inv = investimento(p, p.Mod, p.Scala, mac.unita) * (s / p.Scala) ** p.EspScala;
        const k = caso(p2, { ...x, scala: s, invest: inv, man: base.mn, accumulo: true, scenari: 1, tir: false, extraInv: PotAss * T4.CostoAssorbitore });
        const est = (n) => ESTATE.reduce((t, m) => t + k.R.A[n][m * 3] + k.R.A[n][m * 3 + 1] + k.R.A[n][m * 3 + 2], 0) / 1000;
        out.trigenerazione.push({ scala: s, kWe: mac.Pn, quota: q, kWf: PotAss, freddo: k.R.T.freddo / 1000, risparmio: k.eco.Risparmio, VAN: k.eco.VAN, PES: k.car.PES, CAR: k.car.CAR,
          estate: { prodotto: est("Pt"), utenze: est("util"), assorbitore: est("q_ass"), accumulo: est("carica"), dissipato: est("diss") } });
      }
    }
  }

  const API = { N_ORE, MODI, CAUSE, OPZIONI, opzione, attive, prepara, pasqua, calendario, carichi, macchina, macchinaCon, etaEl, etaTh, xTermico, recupero, freddo, costanti, costoGas,
    simulaOre, conDisponibilita, economia, flussi, rientro, irr, emissioni, caso, contesto, dimensiona, dimensionaModelli, sensibilita, forbice, percentile, durata, esegui };
  radice.EUGENIO_CHP = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
