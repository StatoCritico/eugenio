"use strict";
// Pompe di calore › Pratiche e incentivi, calcoli 64–65 (regole in formule_pdc/CONTRATTO.md; albero delle domande in formule_pdc/pratiche.md).
(function (radice) {
  const nodo = typeof require === "function" && typeof document === "undefined";
  const { N, S, C, R, fmt } = nodo ? require("./pdc_pagina.js") : radice.EUGENIO_PDC_PAGINA;
  const fin = Number.isFinite, LETTO = "02/01/2027";

  // Regole. verificata: true = testo riletto a LETTO su fonte pubblica o su copia dell'atto pubblicata da un ente; false = non riletto o letto solo su copie private.
  const REGOLE = {
    fer: { norma: "D.Lgs. 190/2024", art: "art. 7; allegato A, sez. I lett. n) e sez. II lett. g); allegato B", url: "https://www.normattiva.it/eli/id/2024/12/12/24G00205", verificata: false, nota: "allegati letti su copie private del testo consolidato" },
    glossario: { norma: "DPR 380/2001, art. 6, e DM 2/3/2018", art: "glossario dell'edilizia libera, voci 22 e 26", url: "https://www.regione.calabria.it/website/portalmedia/2020-01/Glossario-Edilizia-Libera.pdf", verificata: true, nota: "riletto il glossario, non l'art. 6; per le pompe di calore oggi vale prima il D.Lgs. 190/2024" },
    paesaggio: { norma: "DPR 31/2017", art: "allegato A, voce A.5; allegato B, voce B.7", url: "https://opencms10.cittametropolitana.mi.it/export/sites/default/ambiente/doc/autorizzazioni_paesaggistiche/normativa/Allegato_A_DPR_31_2017.pdf", verificata: true, nota: "" },
    relazione: { norma: "D.Lgs. 192/2005, con le indicazioni del Ministero del 12/06/2026", art: "indicazioni, sez. 4 punto 1; legge, art. 8 comma 1", url: "https://www.anit.it/wp-content/uploads/2025/12/Indicazioni_operatori_RM_20260612_signed_prot.pdf", verificata: true, nota: "lette le indicazioni del Ministero; il testo consolidato della legge non si è aperto" },
    minimi: { norma: "DM 26/06/2015 aggiornato dal DM 28/10/2025", art: "allegato 1, par. 1.4.1, 2.2 e 5.3.1", url: "https://prod-energia.regione.fvg.it/export/sites/energia/documents/DM-28-ottobre-2025.pdf", verificata: true, nota: "riletto il DM del 2025, in vigore dal 03/06/2026; non il testo base del 2015" },
    impianti: { norma: "DM 37/2008", art: "art. 5, 7, 8, 10 e 11", url: "https://energia.regione.emilia-romagna.it/leggi-atti-bandi-1/norme-e-atti-amministrativi/impianti-termici/nazionale/DMn.37_2008.pdf/@@download/file/DM%20n.%2037_2008.pdf", verificata: true, nota: "testo del 2008: le modifiche successive non sono state rilette" },
    controlli: { norma: "DPR 74/2013", art: "art. 7 e 8; allegato A", url: "https://energia.regione.emilia-romagna.it/leggi-atti-bandi-1/norme-e-atti-amministrativi/impianti-termici/nazionale/DPRn.74_2013.pdf/@@download/file/DPR%20n.%2074_2013.pdf", verificata: true, nota: "un nuovo regolamento è in preparazione; le Regioni possono avere regole proprie" },
    fgas: { norma: "DPR 146/2018", art: "art. 7, 8 e 16", url: "https://www.fi.camcom.gov.it/sites/default/files/uploads/Registri_Albi_Certificazioni/Ambiente/pdf/DPR%20n.146%20del%202018.pdf", verificata: true, nota: "attua il vecchio regolamento europeo; oggi c'è il Reg. (UE) 2024/573, non riletto qui" },
    ped: { norma: "DM 329/2004", art: "art. 2, 4, 5, 6 e 11", url: "https://sanita.regione.abruzzo.it/sites/default/files/SPSAL/norme/DM%20329_04.pdf", verificata: true, nota: "testo originale; l'applicazione alla singola macchina dipende dalla sua dichiarazione di conformità" },
    rumore: { norma: "Legge 447/1995 e DPCM 14/11/1997", art: "art. 2, 6 e 8 della legge; art. 4 del decreto", url: "https://sabap-pr.cultura.gov.it/wp-content/uploads/2019/01/Legge-447-1995.pdf", verificata: true, nota: "" },
    rinnovabili: { norma: "D.Lgs. 199/2021", art: "art. 26 e allegato III", url: null, verificata: false, nota: "vedi la pagina «Obbligo di rinnovabili»" },
    enea: { norma: "ENEA, detrazioni fiscali", art: "invio dei dati entro 90 giorni dalla fine dei lavori", url: "https://ance.it/wp-content/uploads/allegati/Vademecum_Ecobonus_ott_26.pdf", verificata: false, nota: "termine letto in una guida ENEA per altri lavori; quella sulle pompe di calore non si è aperta" },
    termico: { norma: "DM 7/8/2025 (Conto Termico 3.0)", art: "art. 8, 10, 14, 16 e 18", url: "https://www.cesvot.it/storage/20314/DM-07.08.25.pdf", verificata: false, nota: "letto su una copia non ufficiale. Un decreto correttivo è stato firmato il 26/11/2026: alla data della lettura non risultava in Gazzetta Ufficiale" },
    gse: { norma: "GSE, Regole applicative del Conto Termico 3.0", art: "par. 9.9.4 e 12.7", url: "https://www.fiscoetasse.com/files/21061/regole-applicative-conto-termico-3-0.pdf", verificata: false, nota: "versione di dicembre 2025, letta su una copia non ufficiale; può cambiare con il correttivo" },
  };
  const fonti = (...k) => k.map((x) => REGOLE[x]).filter((r) => r.url).map((r) => [`${r.norma}, ${r.art}`, r.url]);
  const tabRegole = (k) => ({ titolo: "Regole usate", testa: ["Norma", "Dove", `Riletta il ${LETTO}`, "Note"], dec: [null, null, null, null], righe: [...new Set(k)].map((x) => REGOLE[x]).map((r) => [r.norma, r.art, r.verificata ? "sì" : "non su fonte ufficiale", r.nota || "—"]), nota: "Da verificare sul testo consolidato: le regole cambiano spesso. I collegamenti sono in fondo, in «Come è fatto il calcolo, limiti e fonti»." });

  const SERVE = "Serve", CHIEDI = "Da chiedere", NO = "Non serve";
  const FRIGORIE = 40000 * 1.163 / 1000;                // 40.000 frigorie/ora in kW

  // relazione tecnica «Legge 10»: v = { lavoro: "sostituisce"|"nuova"|"edificio", terminali, kw, processo }
  function relazioneTecnica(v) {
    if (v.processo) return [CHIEDI, "La macchina serve un processo produttivo, non un edificio: il tecnico dice se la legge si applica."];
    if (v.lavoro === "edificio") return [SERVE, "Edificio nuovo o ristrutturazione importante: la relazione riguarda tutto l'edificio, di qualunque potenza sia la macchina."];
    if (v.kw <= 15) return v.terminali ? [CHIEDI, "Per la sola pompa di calore fino a 15 kW non va presentata. Se però cambi anche tubi o terminali può diventare una ristrutturazione dell'impianto."] : [NO, "Pompa di calore fino a 15 kW termici: la relazione non va presentata. I requisiti minimi valgono lo stesso."];
    if (v.terminali || v.lavoro === "nuova") return [SERVE, v.terminali ? "Oltre 15 kW, con cambio anche di tubi o terminali: è una ristrutturazione dell'impianto." : "Impianto nuovo con una pompa di calore oltre 15 kW."];
    return v.kw < 50 ? [CHIEDI, "Oltre 15 kW. L'esclusione per la sola sostituzione del generatore sotto i 50 kW c'è, ma non è chiaro se vale quando si cambia tipo di macchina. Chiedi al Comune per iscritto."] : [SERVE, "Oltre 15 kW e oltre la soglia per la sola sostituzione del generatore."];
  }
  // titolo edilizio: v = { processo, kw, bene, natura }
  function titolo(v) {
    if (v.bene || v.natura) return [SERVE, `L'attività libera non vale ${v.bene ? "per i beni culturali" : "nelle aree protette e Natura 2000"}: serve almeno la procedura abilitativa semplificata (PAS), insieme ai pareri.`];
    if (v.processo) return v.kw <= 50000 ? [SERVE, "Macchina al servizio di un processo produttivo: procedura abilitativa semplificata (PAS) fino a 50 MW."] : [SERVE, "Oltre 50 MW al servizio di un processo produttivo: autorizzazione unica."];
    return [NO, "Pompa di calore per riscaldare, raffrescare e fare acqua calda in un edificio: attività libera, senza limite di potenza scritto. Le vecchie soglie di 12 e 40 kW sono superate. Restano piani e regolamenti del Comune."];
  }
  // controllo di efficienza energetica: potenza utile di tutte le macchine dello stesso impianto → anni fra un controllo e l'altro, null se non previsto
  const anniControllo = (kw) => (kw >= 100 ? 2 : kw > 12 ? 4 : null);

  // elenco degli adempimenti: [{ k, nome, esito, chi, perche }]
  function adempimenti(v) {
    const processo = v.uso === "processo", casa = v.uso === "casa", fgas = v.gas === "fluorurato", bene = v.vincolo === "bene", split = v.tipo !== "mono", lavoro = v.lavoro === "caldaia" || v.lavoro === "pdc" ? "sostituisce" : v.lavoro, a = [];
    const su = (k, nome, [esito, perche], chi) => a.push({ k, nome, esito, chi, perche });
    su("fer", "Titolo edilizio", titolo({ processo, kw: v.kw, bene, natura: v.natura }), "proprietario o tecnico, prima dei lavori");
    if (!processo && !bene && !v.natura) su("fer", "Modello unico dopo l'avvio", [CHIEDI, "La legge collega all'attività libera un modello semplificato da mandare dopo la messa in esercizio. Chiedi al Comune o allo sportello se è attivo per le pompe di calore."], "proprietario o installatore");
    if (bene) su("paesaggio", "Autorizzazione della Soprintendenza", [SERVE, "L'edificio è un bene culturale: prima di ogni lavoro all'esterno serve l'autorizzazione."], "tecnico, prima dei lavori");
    else if (v.vincolo === "paesaggio") su("paesaggio", "Autorizzazione paesaggistica", v.visibile ? [SERVE, "Unità esterna visibile da strade o spazi pubblici in zona vincolata: di regola serve, con procedura semplificata (voce B.7)."] : [CHIEDI, "Sui prospetti secondari, nei cortili interni o dove non si vede dallo spazio pubblico può non servire (voce A.5). Non vale per gli edifici di interesse storico."], "tecnico, prima dei lavori");
    else if (v.vincolo === "nonso") su("paesaggio", "Vincoli sull'edificio o sulla zona", [CHIEDI, "Guarda il piano del Comune o chiedi allo sportello edilizia: con un vincolo cambia tutto il resto."], "proprietario, prima di tutto");
    su("relazione", "Relazione tecnica (ex Legge 10)", relazioneTecnica({ lavoro, terminali: v.terminali, kw: v.kw, processo }), "progettista, con l'inizio dei lavori");
    if (fin(v.kw_vecchia) && lavoro === "sostituisce" && v.kw > 1.1 * v.kw_vecchia) su("minimi", "Calcolo che giustifica la potenza", [SERVE, `La potenza cresce da ${fmt(v.kw_vecchia, 1)} a ${fmt(v.kw, 1)} kW, oltre il 10 %: va motivata con il calcolo del carico termico.`], "progettista");
    if (lavoro === "edificio" && !processo) su("rinnovabili", "Quota obbligatoria di rinnovabili", [CHIEDI, "Negli edifici nuovi e nelle ristrutturazioni importanti una parte dei consumi va coperta con rinnovabili. Il conto è nella pagina «Obbligo di rinnovabili»."], "progettista");
    su("impianti", "Dichiarazione di conformità", [SERVE, "La rilascia l'impresa abilitata a fine lavori, per la parte termica e per quella elettrica, con relazione sui materiali e progetto."], "installatore, a fine lavori");
    su("impianti", "Progetto di un professionista iscritto all'albo", v.kwf >= FRIGORIE ? [SERVE, `Climatizzazione da ${fmt(FRIGORIE, 1)} kW frigoriferi (40.000 frigorie/ora) in su.`] : v.contatore > 6 ? [CHIEDI, "Per la parte termica basta quello del responsabile tecnico dell'impresa. Per la parte elettrica, oltre 6 kW impegnati può servire il professionista."] : [NO, "Sotto le soglie basta il progetto firmato dal responsabile tecnico dell'impresa."], "professionista, prima dei lavori");
    if (lavoro !== "edificio") su("impianti", "Deposito allo sportello unico per l'edilizia", [SERVE, "Dichiarazione di conformità e progetto si depositano entro 30 giorni dalla fine dei lavori, se l'edificio ha già l'agibilità."], "installatore, entro 30 giorni");
    if (!processo) {
      const anni = anniControllo(v.kw);
      su("controlli", "Libretto di impianto e catasto regionale", [SERVE, `Libretto nuovo o aggiornato, da registrare nel catasto della Regione dove c'è.${v.lavoro === "caldaia" ? " Chiedi anche di registrare la caldaia tolta." : ""}`], "installatore, alla prima accensione");
      su("controlli", "Controllo di efficienza energetica", anni ? [SERVE, `Alla prima accensione e poi ogni ${anni} anni: oltre 12 kW l'obbligo c'è. Conta la somma delle macchine dello stesso impianto.`] : v.kw > 10 ? [CHIEDI, "Fra 10 e 12 kW la norma ha soglie diverse per il caldo e per il freddo. Chiedi al manutentore."] : [NO, "Fino a 10 kW non è obbligatorio a livello nazionale. La manutenzione scritta dall'installatore si fa comunque."], "manutentore");
    }
    if (v.gas === "nonso") su("fgas", "Regole sui gas fluorurati", [CHIEDI, "Dipende dal gas scritto sulla targa: R32, R410A, R454B e simili sono fluorurati; R290 (propano) e CO₂ no."], "installatore");
    else if (fgas) {
      su("fgas", "Persona e impresa certificate F-gas", [split ? SERVE : CHIEDI, split ? "Il circuito del gas si collega sul posto: installazione, riparazione e smontaggio solo a certificati." : "Nella monoblocco il circuito arriva chiuso. La certificazione serve di sicuro per chi apre, ripara o smonta il circuito: chiedi per l'installazione."], "installatore");
      su("fgas", "Interventi nella Banca dati F-gas", [split ? SERVE : CHIEDI, "Chi fa il lavoro lo comunica entro 30 giorni. Puoi chiedere l'attestato con i dati della tua macchina. Con 5 tonnellate di CO₂ equivalente o più servono anche controlli delle fughe: vedi la pagina «Gas refrigeranti»."], "impresa certificata, entro 30 giorni");
      if (split) su("fgas", "Dichiarazione per comprare la macchina", [SERVE, "Chi vende una macchina non sigillata all'utente finale comunica la vendita, con la dichiarazione che la monterà un'impresa certificata."], "venditore e acquirente");
    } else su("fgas", "Regole sui gas fluorurati", [NO, "Il gas naturale (propano, CO₂) è fuori da queste regole. Il propano è infiammabile: valgono le distanze del manuale, vedi «Posizione e rumore»."], "—");
    if (v.lavoro === "pdc") su("fgas", "Recupero del gas dalla macchina vecchia", [SERVE, "Se contiene gas fluorurato lo recupera un'impresa certificata, prima dello smontaggio. Tieni la ricevuta."], "impresa certificata");
    su("ped", "Attrezzature a pressione (INAIL)", casa && v.kw <= 35 ? [NO, "Ipotesi di EuGEnio: nelle macchine piccole per la casa i recipienti in pressione sono di solito sotto i 25 litri, esclusi. Controlla la dichiarazione di conformità della macchina."] : [CHIEDI, "Dipende da volume, pressione e gas dei recipienti (esclusi sotto 25 litri). Chiedi al costruttore categoria PED e se va fatta la dichiarazione di messa in servizio."], "datore di lavoro o proprietario, prima dell'avvio");
    su("rumore", "Rumore verso i vicini", v.uso === "processo" ? [SERVE, "Per nuovi impianti produttivi la domanda comprende la previsione di impatto acustico."] : [CHIEDI, "Non c'è un permesso nazionale, ma i limiti valgono sempre e il Comune può chiedere una verifica. Fai il conto in «Posizione e rumore»."], "proprietario o tecnico acustico");
    if (v.uso === "condominio" || (casa && v.cond)) su("glossario", "Condominio", [CHIEDI, v.uso === "condominio" ? "Impianto comune: serve la delibera dell'assemblea." : "Unità su facciata, tetto o cortile comune: avvisa l'amministratore e leggi il regolamento."], "proprietario, prima dei lavori");
    if (v.incentivo === "detrazione") su("enea", "Detrazione fiscale: invio dei dati all'ENEA", [lavoro === "sostituisce" ? SERVE : CHIEDI, `${lavoro === "sostituisce" ? "Entro 90 giorni dalla fine dei lavori." : "L'Ecobonus chiede di sostituire un impianto esistente: per un impianto nuovo controlla se resta il bonus casa."} Aliquote, limiti e requisiti sono nella pagina «Ecobonus».`], "beneficiario o tecnico, entro 90 giorni");
    if (v.incentivo === "termico") su("termico", "Conto Termico: domanda al GSE", [lavoro === "sostituisce" ? SERVE : CHIEDI, `${lavoro === "sostituisce" ? "Con l'accesso diretto, entro 90 giorni dalla fine dei lavori." : "Il Conto Termico chiede di sostituire un impianto di riscaldamento esistente: un impianto nuovo di regola non entra."} Attenzione: c'è un decreto correttivo firmato e in attesa di pubblicazione. Prima di firmare contratti controlla il sito del GSE.`], "soggetto responsabile, entro 90 giorni");
    return a;
  }

  const conta = (a, e) => a.filter((x) => x.esito === e).length;
  const pratiche = {
    n: 64, id: "pratiche", titolo: "Che pratica serve", clima: false,
    domanda: "Quali permessi, documenti e comunicazioni servono per questa pompa di calore, chi li fa e dove sta scritto.",
    gruppi: [
      { titolo: "Il lavoro", campi: [S("lavoro", "Che cosa si fa", [["caldaia", "la pompa di calore sostituisce una caldaia"], ["pdc", "sostituisce un'altra pompa di calore o un climatizzatore"], ["nuova", "impianto nuovo in un edificio esistente"], ["edificio", "edificio nuovo o ristrutturazione importante"]], "caldaia"), C("terminali", "Si cambiano anche tubi o terminali (radiatori, ventilconvettori, pavimento)", false),
        S("uso", "Dove", [["casa", "casa o appartamento"], ["condominio", "impianto comune di condominio"], ["terziario", "ufficio, negozio, ente pubblico"], ["processo", "processo produttivo"]], "casa"), C("cond", "L'unità esterna sta su parti comuni di un condominio", false, { se: (v) => v.uso === "casa" })] },
      { titolo: "La macchina", campi: [S("tipo", "Tipo", [["mono", "monoblocco: fuori esce solo acqua"], ["split_acqua", "split aria-acqua"], ["split_aria", "split o VRF aria-aria"], ["geo", "acqua o terra, con gas da collegare sul posto"]], "split_acqua"), S("gas", "Gas", [["fluorurato", "fluorurato (R32, R410A, R454B…)"], ["naturale", "naturale (R290, CO₂…)"], ["nonso", "non lo so"]], "fluorurato"), N("kw", "Potenza termica utile [kW]", 10, 1, 100000, 1, { aiuto: "Somma delle macchine dello stesso impianto." }), N("kwf", "Potenza in freddo [kW]", 8, 0, 100000, 1), N("kw_vecchia", "Potenza del generatore vecchio [kW]", null, 1, 100000, 1, { facoltativo: true, se: (v) => v.lavoro === "caldaia" || v.lavoro === "pdc" }), N("contatore", "Potenza elettrica impegnata dopo i lavori [kW]", 6, 1, 100000, 1)] },
      { titolo: "Il luogo", campi: [S("vincolo", "Vincoli", [["nonso", "non lo so"], ["no", "nessuno"], ["paesaggio", "zona con vincolo paesaggistico"], ["bene", "edificio bene culturale"]], "nonso"), C("visibile", "L'unità esterna si vede dalla strada o da spazi pubblici", true, { se: (v) => v.vincolo === "paesaggio" }), C("natura", "Area naturale protetta o sito Natura 2000", false)] },
      { titolo: "Incentivo", campi: [S("incentivo", "Vuoi chiedere", [["no", "nessuno, o non so ancora"], ["detrazione", "Ecobonus o bonus casa"], ["termico", "Conto Termico"]], "detrazione")] },
    ],
    calcola(v) {
      const ordine = [SERVE, CHIEDI, NO], a = adempimenti(v).map((x, i) => ({ ...x, i })).sort((p, q) => ordine.indexOf(p.esito) - ordine.indexOf(q.esito) || p.i - q.i), s = conta(a, SERVE), c = conta(a, CHIEDI), n = conta(a, NO), prima = a.filter((x) => x.esito !== NO && /prima (dei|di|dell)/.test(x.chi)), avvisi = [];
      if (v.vincolo === "nonso") avvisi.push({ testo: "Parti dai vincoli: se l'edificio o la zona sono vincolati, l'elenco cambia.", grave: true });
      if (v.incentivo === "termico") avvisi.push({ testo: "Conto Termico: il 26/11/2026 il Ministero ha firmato un decreto correttivo. Alla data della lettura non risultava in Gazzetta Ufficiale: le regole possono cambiare.", grave: true });
      if (v.incentivo !== "no") avvisi.push({ testo: "Prima di smontare il vecchio impianto raccogli foto, targhe e documenti: l'elenco è nell'altro calcolo di questa pagina." });
      avvisi.push({ testo: "È un elenco da verificare, non un parere. Regioni e Comuni possono chiedere altro: la conferma si chiede allo sportello unico per l'edilizia, meglio se scritta." });
      const tab = (e, titolo) => { const r = a.filter((x) => x.esito === e); return r.length ? [{ titolo, testa: ["Che cosa", "Perché", "Chi e quando", "Norma"], dec: [null, null, null, null], righe: r.map((x) => [x.nome, x.perche, x.chi, x.nome === "Condominio" ? "codice civile e regolamento" : REGOLE[x.k].norma]) }] : []; };
      return {
        frase: `Per questo lavoro ${s === 1 ? "serve una cosa" : `servono ${fmt(s)} cose`} e ${c === 1 ? "una va chiesta" : `${fmt(c)} vanno chieste`}.${prima.length ? ` Prima di cominciare: ${prima.slice(0, 3).map((x) => x.nome.replace(/^[A-Z](?=[a-z])/, (l) => l.toLowerCase())).join("; ")}.` : ""}`,
        cifre: [{ v: s, et: "cose che servono" }, { v: c, et: "cose da chiedere" }, { v: n, et: "cose che non servono" }, { v: (v.uso !== "processo" && anniControllo(v.kw)) || "—", u: v.uso !== "processo" && anniControllo(v.kw) ? "anni" : "", et: "fra un controllo di efficienza e l'altro", nota: anniControllo(v.kw) || v.uso === "processo" ? "regola nazionale" : "sotto la soglia nazionale" }],
        avvisi, grafici: [], tabelle: [...tab(SERVE, "Serve"), ...tab(CHIEDI, "Da chiedere"), ...tab(NO, "Non serve"), tabRegole(a.filter((x) => x.nome !== "Condominio").map((x) => x.k))],
      };
    },
    metodo: ["Le risposte passano per un elenco di regole scritte: ognuna ha la sua norma, la data in cui è stata riletta e l'esito «serve», «da chiedere» o «non serve». Nei casi dubbi la pagina sceglie «da chiedere».",
      "Permesso: le pompe di calore al servizio di edifici sono attività libera (D.Lgs. 190/2024, allegato A), salvo beni culturali e aree protette. Quelle per processi produttivi seguono la procedura semplificata fino a 50 MW.",
      "Relazione tecnica: non va presentata per una pompa di calore fino a 15 kW termici; c'è un'altra esclusione per la sola sostituzione del generatore sotto i 50 kW. Edifici nuovi e ristrutturazioni importanti la chiedono sempre.",
      "Controllo di efficienza: pompe di calore elettriche oltre 12 kW ogni 4 anni, da 100 kW ogni 2. Progetto del professionista: da 40.000 frigorie/ora, cioè 46,5 kW."],
    limiti: ["Le Regioni hanno regole proprie su relazione tecnica, catasto degli impianti e controlli.", "Non tratta pozzi e sonde geotermiche (vedi «Falda e geotermia»), prevenzione incendi, contratti pubblici e aumento della potenza elettrica.", "Dove la regola non è stata riletta su una fonte ufficiale è scritto nella tabella."],
    fonti: fonti("fer", "glossario", "paesaggio", "relazione", "minimi", "impianti", "controlli", "fgas", "ped", "rumore", "enea", "termico"),
  };

  // ================================================================== 65. foto, targhe, documenti
  const VECCHIO = { caldaia: "caldaia a gas, gasolio o GPL", biomassa: "stufa o caldaia a biomassa", split: "split o multisplit", vrf: "VRF", pdc: "pompa di calore ad acqua", boiler: "scaldacqua elettrico" };
  const GAS = new Set(["split", "vrf", "pdc"]);
  const Q = "[  ]";
  // v = { vecchio, unita: [{ dove, parte, marca, matricola }], incentivo, ente, centrale, valvole, nuova } → { foto, documenti }
  function lista(v) {
    const gas = GAS.has(v.vecchio), foto = [], doc = [], term = v.incentivo === "termico", detr = v.incentivo === "detrazione", F = (quando, che, perche) => foto.push({ quando, che, perche }), D = (quando, che, perche) => doc.push({ quando, che, perche });
    F("prima", v.centrale ? "Centrale termica intera, da due lati" : "Stanza o parete con la macchina al suo posto", "mostra che l'impianto c'era");
    F("prima", "Collegamenti: tubi, cavi e quadro elettrico", "mostra che era collegato e funzionante");
    if (v.vecchio === "caldaia" || v.vecchio === "biomassa") { F("prima", "Scarico dei fumi fino al muro o al tetto", "lega la macchina all'edificio"); F("prima", "Radiatori o altri terminali, stanza per stanza", "mostra che c'era un impianto di riscaldamento"); }
    if (gas) F("prima", "Telecomando o pannello acceso in modo caldo, con la temperatura", "prova che la macchina vecchia scaldava");
    if (v.valvole) F("prima", "Valvole termostatiche o regolazione già presenti", "possono essere chieste con l'incentivo");
    F("durante", "Macchina vecchia smontata, con la targa in vista", "mostra che è stata tolta davvero"); F("durante", "Stesso punto senza la macchina", "stessa inquadratura della foto di prima");
    F("dopo", "Macchina nuova: insieme e targa di ogni unità, interne comprese", "chiesta per gli incentivi"); F("dopo", v.centrale ? "Centrale termica finita, dagli stessi due lati" : "Stesso punto con la macchina nuova", "confronto prima e dopo");
    if (v.valvole || term) F("dopo", "Valvole termostatiche o regolazione della portata", "fra le foto previste per il Conto Termico");
    D("prima", "Libretto di impianto e ultimi rapporti di controllo", "prova che l'impianto esisteva ed era in regola");
    D("prima", "Codice del catasto regionale degli impianti", "se la Regione ce l'ha");
    D("prima", "Scheda tecnica o manuale della macchina vecchia", gas ? "dimostra potenza in caldo e gas: la targa può riportare solo il freddo" : "dimostra la potenza se la targa non si legge");
    D("prima", "Dichiarazione di conformità del vecchio impianto, se c'è", "dice chi e quando lo ha montato");
    D("prima", "Bollette di un anno", "servono per misurare il risparmio");
    if (gas) D("durante", "Ricevuta del recupero del gas, con i chili", "lo fa un'impresa certificata");
    D("durante", "Documento di smaltimento con tipo, marca e matricola", "deve legarsi proprio alla macchina delle foto");
    D("dopo", "Dichiarazione di conformità dell'impianto nuovo", "la rilascia l'installatore"); D("dopo", "Libretto nuovo o aggiornato e registrazione regionale", "alla prima accensione"); D("dopo", "Scheda tecnica e certificato del costruttore della macchina nuova", "per i requisiti degli incentivi");
    if (term || detr) D("dopo", "Fatture e bonifici con la causale giusta", "chiedi la causale prima di pagare");
    if (term) { D("prima", "Conferma scritta che la macchina vecchia è ammessa", "le regole possono cambiare con il decreto correttivo"); D("dopo", "Asseverazione del tecnico", "oltre 35 kW; sotto può bastare il certificato del costruttore"); D("dopo", "Domanda al GSE", "entro 90 giorni dalla fine dei lavori, con l'accesso diretto"); }
    if (detr) { D("dopo", "Asseverazione o certificato del costruttore", "secondo potenza e tipo"); D("dopo", "Ricevuta ENEA con il codice", "entro 90 giorni dalla fine dei lavori"); }
    if (v.ente === "pubblico") { D("prima", "Elenco delle macchine per sede, firmato", "con molte sedi evita scambi di foto"); D("prima", "Atto del responsabile del procedimento che descrive lo stato di fatto", "fissa la situazione prima della gara"); }
    if (v.ente === "condominio") D("prima", "Delibera dell'assemblea e tabella dei millesimi", "serve per lavori e incentivi");
    return { foto, doc };
  }
  const QUANDO = { prima: "PRIMA di smontare", durante: "durante i lavori", dopo: "alla fine" };
  const raccolta = {
    n: 65, id: "foto", titolo: "Foto e documenti prima di smontare", clima: false,
    domanda: "Che cosa fotografare e mettere da parte prima che il vecchio impianto sparisca: dopo non si può più rimediare.",
    gruppi: [
      { titolo: "Impianto da togliere", campi: [S("vecchio", "Che cos'è", Object.entries(VECCHIO), "split"), C("centrale", "Sta in una centrale termica", false), C("valvole", "Ci sono valvole termostatiche o regolatori", false)] },
      { titolo: "Unità, una per una", nota: "Scrivi ogni unità, anche le interne: sono quelle che si dimenticano. Marca e matricola sono facoltative. Quello che scrivi qui non entra nel collegamento; nel PDF va solo se spunti la casella dei nomi.",
        campi: [R("unita", "Macchine da smontare", [{ k: "parte", et: "Parte", tipo: "scelta", voci: [["esterna", "esterna"], ["interna", "interna"], ["unica", "unica"]] }, { k: "dove", et: "Dove sta", tipo: "testo", pubblica: true }, { k: "marca", et: "Marca e modello", tipo: "testo" }, { k: "matricola", et: "Matricola", tipo: "testo" }], [["esterna", "Balcone", "", ""], ["interna", "Soggiorno", "", ""], ["interna", "Camera", "", ""]], { max: 60, personale: true })] },
      { titolo: "Incentivo", campi: [S("incentivo", "Vuoi chiedere", [["termico", "Conto Termico"], ["detrazione", "Ecobonus o bonus casa"], ["no", "nessuno, o non so ancora"]], "termico"), S("ente", "Chi fa i lavori", [["privato", "privato o impresa"], ["condominio", "condominio"], ["pubblico", "ente pubblico"]], "privato")] },
    ],
    calcola(v) {
      if (!v.unita.length) return { errore: "Aggiungi almeno un'unità da smontare." };
      const l = lista(v), u = v.unita.map((x, i) => ({ ...x, dove: x.dove || `Unità ${i + 1}` })), perUnita = 3, prima = l.foto.filter((x) => x.quando === "prima").length + u.length * perUnita, docPrima = l.doc.filter((x) => x.quando === "prima").length, interne = u.filter((x) => x.parte === "interna").length, avvisi = [];
      if ((v.vecchio === "split" || v.vecchio === "vrf") && !interne) avvisi.push({ testo: "Non hai scritto nessuna unità interna: split e VRF ne hanno almeno una. Vanno fotografate tutte, con la targa.", grave: true });
      avvisi.push({ testo: "Fai le foto di prima adesso, con la data, e mandane subito una copia a te stesso. Controlla che ogni targa si legga: marca, modello, matricola, potenza.", grave: true });
      if (v.vecchio === "boiler" && v.incentivo !== "no") avvisi.push({ testo: "Uno scaldacqua non è un impianto di riscaldamento: l'incentivo può essere un altro, quello per gli scaldacqua a pompa di calore." });
      if (v.incentivo === "termico") avvisi.push({ testo: "Conto Termico: serve un impianto di riscaldamento esistente da sostituire. Il decreto correttivo firmato il 26/11/2026 può cambiare elenco e requisiti: ricontrolla le regole del GSE prima dei lavori." }, { testo: "Tieni foto, fatture e documenti per tutta la durata dell'incentivo e per altri cinque anni." });
      if (v.incentivo === "detrazione") avvisi.push({ testo: "L'Ecobonus riguarda la sostituzione di un impianto esistente. Aliquote, limiti e requisiti sono nella pagina «Ecobonus»." });
      return {
        frase: `Prima di smontare servono ${fmt(prima)} foto e ${fmt(docPrima)} documenti.`,
        cifre: [{ v: prima, et: "foto da fare prima di smontare", nota: `${fmt(perUnita)} per ognuna delle ${fmt(u.length)} unità, più l'ambiente` }, { v: l.foto.length - l.foto.filter((x) => x.quando === "prima").length, et: "foto durante e dopo" }, { v: docPrima, et: "documenti da cercare prima" }, { v: l.doc.length - docPrima, et: "documenti durante e dopo" }],
        avvisi, grafici: [],
        tabelle: [{ titolo: "Foto di ogni unità, prima di smontare", testa: ["Dove", "Parte", "Marca e modello", "Matricola", "Insieme", "Targa leggibile", "Attacchi"], dec: [null, null, null, null, null, null, null], righe: u.map((x) => [x.dove, x.parte, x.marca || "__________", x.matricola || "__________", Q, Q, Q]), nota: "Una casella per ogni foto: stampa il PDF e spuntale sul posto. Per avere stanze e matricole nel PDF spunta «Metti anche i nomi»." },
          { titolo: "Altre foto", testa: ["Che cosa", "Quando", "Fatta", "A che serve"], dec: [null, null, null, null], righe: l.foto.map((x) => [x.che, QUANDO[x.quando], Q, x.perche]) },
          { titolo: "Documenti", testa: ["Che cosa", "Quando", "C'è", "A che serve"], dec: [null, null, null, null], righe: ["prima", "durante", "dopo"].flatMap((q) => l.doc.filter((x) => x.quando === q)).map((x) => [x.che, QUANDO[x.quando], Q, x.perche]) },
          ...(v.incentivo === "no" ? [] : [tabRegole(v.incentivo === "termico" ? ["termico", "gse", "impianti", ...(GAS.has(v.vecchio) ? ["fgas"] : [])] : ["enea", "impianti", ...(GAS.has(v.vecchio) ? ["fgas"] : [])])])],
      };
    },
    metodo: ["L'elenco unisce ciò che le regole chiedono (targhe delle macchine tolte e di quelle nuove, macchine, locale prima e dopo, regolazione, smaltimento) e foto in più consigliate da EuGEnio: interne, attacchi, macchina smontata.",
      "Se la macchina vecchia era già una pompa di calore serve la prova della potenza in caldo: la targa che la riporta oppure la scheda tecnica."],
    limiti: ["Per il Conto Termico fanno fede le Regole applicative del GSE in vigore quando presenti la domanda.", "Avere tutte le foto non garantisce l'incentivo: contano anche i requisiti della macchina nuova."],
    fonti: fonti("termico", "gse", "enea", "impianti", "fgas"),
  };

  const API = { strumenti: [pratiche, raccolta], REGOLE, relazioneTecnica, titolo, anniControllo, adempimenti, lista, FRIGORIE };
  (radice.EUGENIO_PDC_STRUMENTI = radice.EUGENIO_PDC_STRUMENTI || []).push(...API.strumenti);
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
