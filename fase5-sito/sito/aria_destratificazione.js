"use strict";
// Trattamento aria › Destratificazione: campi, disegni, risultati, CSV e PDF. Il calcolo è in destratificazione.js.
(function () {
  const D = window.EUGENIO_DESTRATIFICAZIONE, G = window.EUGENIO_GRAFICI, ORE = window.EUGENIO_GRUPPI_ORE;
  const $ = (id) => document.getElementById(id), NS = "http://www.w3.org/2000/svg";
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const fin = (v) => typeof v === "number" && Number.isFinite(v);
  const fmt = (v, d = 0) => (fin(v) ? EUGENIO_NUMERI.formato(v, d).replace(/^-/, "−") : "—");
  const tondo = (v) => (fin(v) ? fmt(Math.abs(v) >= 1000 ? Math.round(v / 10) * 10 : v) : "—");
  const h = (tag, cls, testo) => { const e = document.createElement(tag); if (cls) e.className = cls; if (testo !== undefined && testo !== null) e.textContent = testo; return e; };
  const TIPI = ["piccoli", "hvls"];

  // ------------------------------------------------------------------ fonti (anche nel PDF)
  const FONTI = [
    ["Saïd, MacDonald, Durrant, «Measurement of thermal stratification in large single-cell buildings», Energy and Buildings 24 (1996): otto hangar misurati d'inverno", "https://www.aivc.org/node/23453"],
    ["Ahmed e altri, «Radiant panel and air heating performance in large industrial buildings», Building Simulation (2018): due capannoni alti circa 10 m", "https://research.aalto.fi/en/publications/radiant-panel-and-air-heating-performance-in-large-industrial-bui/"],
    ["Armstrong, Chihata, MacDonald, «Cold weather destratification energy savings of a warehousing facility», ASHRAE Transactions (2009): magazzino vicino a Toronto con cinque ventilatori grandi", "https://iifiir.org/en/fridoc/cold-weather-destratification-energy-savings-of-a-warehousing-facility-26667"],
    ["Polander, Harder, Junker, Fronk, conferenza High Performance Buildings, Purdue (2018): magazzino quasi senza stratificazione d'inverno", "https://core.ac.uk/download/220146906.pdf"],
    ["Ministero francese dell'ecologia, scheda IND-BA-110 «Système de déstratification d'air» (2025): condizioni e risparmi convenzionali", "https://www.ecologie.gouv.fr/sites/default/files/documents/IND-BA-110%20vA71-4%20%C3%A0%20compter%20du%2001-08-2025.pdf"],
    ["EDF, guida ai destratificatori per le imprese: ricircolo e gradiente (fonte di un venditore di energia)", "https://www.edf.fr/entreprises/le-mag/le-mag-entreprises/conseils-energie-competitivite/pourquoi-s-equiper-d-un-destratificateur-d-air"],
    ["Center for the Built Environment, Università di Berkeley, guida ai ventilatori: velocità sotto le pale", "https://cbe-berkeley.gitbook.io/fans-guidebook/practitioner-summary/fan-options-and-key-characteristics"],
    ["Dipartimento dell'energia USA, scheda sui ventilatori di grande diametro: potenza con il cubo della velocità", "https://www.energy.gov/sites/default/files/2018/07/f54/ONE%20PAGER%20Large%20Diameter%20Fan%20Performance%20v2.pdf"],
  ];
  const ISPRA = "ISPRA, Rapporto 430/2026, Tabelle 1.4 e 1.7";

  // ------------------------------------------------------------------ campi
  const campi = {}, st = { ris: null, toccati: new Set(), attesa: 0, prossimi: null };
  function leggiNum(testo) {
    let t = String(testo).trim().replace(/\s/g, "").replace(/^[−–]/, "-");
    if (t === "") return null;
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", "."); else if (/^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return Number(t);
  }
  const scritto = (v, dec) => (v === null ? "" : EUGENIO_NUMERI.formato(v, dec, 0).replace(/\./g, ""));
  // numero: [chiave, etichetta, valore, minimo, massimo, decimali, aiuto, facoltativo]
  function numero(k, et, val, min, max, dec = 0, aiuto = "", facoltativo = false) {
    const l = h("label", "aria-campo de-campo"), i = document.createElement("input");
    Object.assign(i, { type: "text", inputMode: "decimal", id: `de-${k}`, autocomplete: "off", value: scritto(val, dec) });
    i.dataset.collegamento = k; if (aiuto) i.title = aiuto;
    const c = campi[k] = { et, inp: i, dec, casa: l, valido: true,
      valore() { const v = leggiNum(i.value); return v === null ? null : v >= min && v <= max ? v : NaN; },
      imposta(v) { i.value = scritto(v, dec); c.controlla(); },
      controlla() { const v = c.valore(); c.valido = v === null ? facoltativo : Number.isFinite(v); i.setAttribute("aria-invalid", String(!c.valido)); },
      errore: `${et}: scrivi un numero fra ${fmt(min, dec)} e ${fmt(max, dec)}.` };
    i.addEventListener("input", () => { st.toccati.add(k); c.controlla(); automatici(); programma(); });
    l.append(h("span", null, et), i);
    return l;
  }
  function testo(k, et, val, controlla, errore) {
    const l = h("label", "aria-campo de-campo"), i = document.createElement("input");
    Object.assign(i, { type: "text", id: `de-${k}`, autocomplete: "off", value: val }); i.dataset.collegamento = k;
    const c = campi[k] = { et, inp: i, casa: l, valido: true, valore: () => i.value, imposta(v) { i.value = v; c.controlla(); }, controlla() { c.valido = !!controlla(i.value); i.setAttribute("aria-invalid", String(!c.valido)); }, errore };
    i.addEventListener("input", () => { st.toccati.add(k); c.controlla(); programma(); });
    l.append(h("span", null, et), i);
    return l;
  }
  function scelta(k, et, voci, val, dopo) {
    const l = h("label", "aria-campo de-campo"), s = h("select"); s.id = `de-${k}`; s.dataset.collegamento = k;
    voci.forEach(([v, t]) => { const o = h("option", null, t); o.value = v; s.appendChild(o); }); s.value = val;
    campi[k] = { et, inp: s, casa: l, valido: true, valore: () => s.value, imposta(v) { s.value = v; }, controlla() {} };
    s.addEventListener("change", () => { st.toccati.add(k); if (dopo) dopo(s.value); automatici(); programma(); });
    l.append(h("span", null, et), s);
    return l;
  }
  function blocco(titolo, figli, nota, id) {
    const f = h("fieldset", "de-blocco"), r = h("div", "aria-campi"); if (id) f.id = id;
    r.append(...figli); f.append(h("legend", null, titolo), r);
    if (nota) f.appendChild(Object.assign(h("p", "aiuto de-nota"), { innerHTML: nota }));
    return f;
  }
  const V = (k) => campi[k].valore();

  $("de-capannone").append(
    blocco("Misure", [numero("lunghezza", "Lunghezza [m]", 50, 5, 1000, 1), numero("larghezza", "Larghezza [m]", 30, 5, 500, 1),
      numero("trave", "Altezza sotto trave [m]", 8, 2.5, 40, 1), numero("colmo", "Altezza al colmo [m]", 9.5, 2.5, 50, 1)],
    "Tetto piano: scrivi la stessa altezza due volte. Con l'altezza al colmo maggiore il tetto è a due falde."),
    blocco("Dispersioni", [numero("u_tetto", "Copertura U [W/m²K]", 1, 0.05, 8, 2), numero("lucernari", "Lucernari [% del tetto]", 10, 0, 100, 0), numero("u_lucernari", "Lucernari U [W/m²K]", 3, 0.3, 8, 2),
      numero("u_alte", "Pareti alte U [W/m²K]", 0.8, 0.05, 8, 2, "Dalla quota in basso fino al tetto"), numero("u_basse", "Pareti basse e portoni U [W/m²K]", 0.8, 0.05, 8, 2), numero("u_pavimento", "Pavimento U [W/m²K]", 0.25, 0, 3, 2, "Verso il terreno, riferita alla temperatura esterna")],
    "Valori di partenza per un capannone esistente poco isolato, da sostituire con i tuoi. Pareti basse e pavimento servono solo per la percentuale di risparmio."),
    blocco("Ricambio d'aria", [numero("ricambi", "Ricambio [volumi/ora]", 0.5, 0, 20, 2), numero("uscita", "Altezza a cui esce [m]", 6, 0, 50, 1, "Aperture, torrini, fessure: altezza media")],
      "Aria esterna che entra e, scaldata, esce: infiltrazioni, portoni, aspirazioni. Se esce in alto porta via l'aria più calda."),
    blocco("Temperatura e orari", [numero("tb", "T voluta in basso [°C]", 18, 5, 30, 1), numero("apporti", "Calore gratuito [W/m²]", 5, 0, 200, 1, "Macchine, luci, persone, sole"),
      testo("dal", "Dal [gg/mm]", "15/10", ORE.leggiData, "Dal: scrivi una data come 15/10."), testo("al", "Al [gg/mm]", "15/04", ORE.leggiData, "Al: scrivi una data come 15/04."),
      numero("ora_da", "Dalle ore", 6, 0, 24), numero("ora_a", "Alle ore", 18, 0, 24), scelta("giorni", "Giorni", [["feriali", "lunedì–venerdì"], ["tutti", "tutti"]], "feriali")],
    "Il periodo parte da quello di accensione della zona climatica del comune. Metti anche le ore di preriscaldamento. Con 0 e 24 il riscaldamento è continuo."),
  );
  const voci = (o) => Object.entries(o).map(([k, v]) => [k, v.nome]);
  $("de-strati").append(
    blocco("Riscaldamento", [scelta("sistema", "Sistema", voci(D.SISTEMI), "aerotermi", (v) => ["g_basso", "g_tipico", "g_alto"].forEach((k, i) => { campi[k].imposta(D.SISTEMI[v].g[i]); st.toccati.delete(k); }))]),
    blocco("Aria calda in alto", [scelta("modo", "Come la conosci", [["stimata", "stima dal sistema"], ["misurata", "l'ho misurata (consigliato)"]], "stimata"),
      numero("quota_basso", "Quota in basso [m]", 1.5, 0.5, 3, 1, "Quota del termostato e delle persone"), numero("quota_alto", "Quota in alto [m]", 8, 2, 50, 1, "Sonda sotto il tetto: misura e termostato dei ventilatori")],
    "<b>Come misurarla:</b> due termometri uguali, tenuti prima vicini per vedere se segnano lo stesso; uno alla quota in basso, uno sotto il tetto nella parte alta, lontani da lucernari al sole, lamiera, generatori e getti d'aria. Registra ogni 10–15 minuti per almeno una settimana fredda, con impianto a regime e portoni come al solito, e usa la media delle ore di lavoro. In un capannone grande ripeti in due o tre punti."),
    blocco("Gradiente stimato con freddo vero [°C per metro]", [numero("g_basso", "Basso", 0.2, 0, 5, 2), numero("g_tipico", "Centrale", 0.5, 0, 5, 2), numero("g_alto", "Alto", 1, 0, 5, 2)],
      "Le fonti non concordano: con riscaldamento ad aria si va da 0,2 °C/m misurati in capannoni isolati e ventilati a circa 1 °C/m dei manuali. Per il pavimento radiante non abbiamo trovato misure: è un'ipotesi. Il valore vale con 20 °C fra dentro e fuori.", "de-stima"),
    blocco("Le tue misure", [numero("m_basso", "T in basso [°C]", 18, -10, 40, 1), numero("m_alto", "T sotto il tetto [°C]", 23, -10, 70, 1), numero("m_esterna", "T esterna nelle stesse ore [°C]", 5, -40, 30, 1)],
      "La forbice dei risultati è ±25 % sul gradiente misurato (ipotesi nostra: una settimana non è tutto l'inverno).", "de-misura"),
    blocco("Come cambia con il freddo", [scelta("modello", "Gradiente", [["proporzionale", "cresce con il freddo, con un tetto (prudente)"], ["costante", "sempre uguale"]], "proporzionale")],
      "«Cresce con il freddo»: è proporzionale alla differenza fra dentro e fuori e non supera mai il valore scritto. In due capannoni ben isolati il gradiente è rimasto invece quasi uguale con ogni temperatura esterna."),
  );
  const mac = (t, titolo, nota) => { const m = D.MACCHINE[t], s = `_${t}`; return blocco(titolo, [
    numero(`diametro${s}`, "Diametro [m]", m.D, 0.2, 10, 2), numero(`portata${s}`, "Portata massima [m³/h]", m.Q, 200, 1000000), numero(`potenza${s}`, "Potenza alla portata massima [W]", m.P, 5, 10000),
    numero(`velocita${s}`, "Velocità d'inverno [%]", m.s, 10, 100), numero(`montaggio${s}`, "Altezza di montaggio [m]", m.h, 2, 50, 1), numero(`passo${s}`, "Distanza massima fra le macchine [m]", m.passo, 2, 100, 1),
    numero(`residuo${s}`, "Gradiente che resta [°C/m]", m.gRes, 0.02, 2, 2), scelta(`verso${s}`, "Soffia", [["giu", "verso il basso"], ["su", "verso l'alto"]], m.verso),
    scelta(`getto${s}`, "Getto", [["aperto", "aperto, con alette"], ["concentrato", "concentrato"]], m.getto)], nota); };
  $("de-ventilatori").append(
    blocco("Regole comuni", [numero("ricircolo", "Ricircolo [volumi/ora]", 3, 0.5, 20, 1, "Portata totale dei ventilatori divisa per il volume"), numero("soglia", "Si accendono con alto − basso di almeno [°C]", 1.5, 0.2, 15, 1),
      scelta("macchina", "Tipo nei disegni e nelle cifre", TIPI.map((t) => [t, D.MACCHINE[t].nome]), "hvls")],
    "Il ricircolo di 3 volumi l'ora è un'indicazione di una sola fonte. Il termostato confronta la quota in alto con quella in basso: senza, i ventilatori girerebbero anche quando non serve."),
    mac("piccoli", "Piccoli a soffitto", "Distanza massima: ipotesi nostra, circa due volte l'altezza di montaggio. Se la scheda tecnica dà l'area servita, usa la sua radice quadrata."),
    mac("hvls", "Grandi a bassa velocità (HVLS)", "Distanza massima: circa quattro diametri, dal magazzino di Toronto dove è stato misurato il risparmio. D'inverno girano piano: la potenza scende circa con il cubo della velocità, più un 10 % fisso per l'azionamento (ipotesi)."),
  );
  $("de-costi").append(
    blocco("Calore", [scelta("combustibile", "Combustibile", voci(D.COMBUSTIBILI), "gas", (v) => { campi.pci.imposta(D.COMBUSTIBILI[v].pci); campi.rendimento.imposta(v === "elettrico" ? 3 : v === "rete" ? 0.95 : 0.85); etichettaPrezzo(); campi.co2.imposta(null); }),
      numero("rendimento", "Rendimento dell'impianto (o COP)", 0.85, 0.2, 8, 2), numero("pci", "Energia per unità [kWh]", D.COMBUSTIBILI.gas.pci, 0.1, 50, 2, "Potere calorifico inferiore"), numero("prezzo", "Prezzo", null, 0, 100, 3, "", true)]),
    blocco("Elettricità e gestione", [numero("prezzo_el", "Elettricità [€/kWh]", null, 0, 5, 3, "", true), numero("tasso", "Tasso reale [%]", 6, 0, 30, 1), numero("durata", "Durata [anni]", 15, 1, 40)],
      "Moneta costante: i prezzi non crescono. Quindici anni è la durata convenzionale della scheda francese sui destratificatori."),
    blocco("Investimento e manutenzione, tutto compreso", TIPI.flatMap((t) => [numero(`spesa_${t}`, `${t === "hvls" ? "HVLS" : "Piccoli"}: spesa [€]`, null, 0, 1e8, 0, "Macchine, montaggio, linea elettrica, regolazione", true), numero(`manutenzione_${t}`, `${t === "hvls" ? "HVLS" : "Piccoli"}: manutenzione [€/anno]`, null, 0, 1e7, 0, "", true)])),
    blocco("CO₂ (facoltativa)", [numero("co2", "Combustibile [kg/kWh]", null, 0, 2, 3, "", true), numero("co2_el", "Elettricità [kg/kWh]", null, 0, 2, 3, "", true), (() => { const b = h("button", "bottone secondario piccolo", "Usa i fattori ISPRA"); b.type = "button"; b.id = "de-ispra"; b.addEventListener("click", ispra); return b; })()],
      "Il pulsante mette il fattore dei consumi elettrici italiani e, con il gas naturale, quello del gas."),
    h("p", "aiuto", ""),
  );
  $("de-costi").lastChild.id = "de-ispra-nota";
  const cas = h("fieldset", "de-blocco"), casDentro = h("div", "de-caselle");
  cas.append(h("legend", null, "Nel capannone ci sono"), casDentro);
  const OSTACOLI = { scaffali: "scaffali alti", carroponte: "carroponte", sprinkler: "sprinkler", rilevatori: "rilevatori di fumo", polveri: "polveri o fumi di lavorazione" };
  for (const [k, t] of Object.entries(OSTACOLI)) { const l = h("label"), i = document.createElement("input"); i.type = "checkbox"; i.id = `de-${k}`; i.dataset.collegamento = k; i.addEventListener("change", programma); l.append(i, t); casDentro.appendChild(l); }
  $("de-capannone").appendChild(cas);

  function etichettaPrezzo() { const u = D.COMBUSTIBILI[V("combustibile")].unita; campi.prezzo.casa.firstChild.textContent = `Prezzo [€/${u}]`; campi.prezzo.et = "Prezzo del combustibile"; }
  async function ispra() {
    const nota = $("de-ispra-nota");
    try {
      const r = await fetch("dati/ispra_fattori_emissione.json"); if (!r.ok) throw new Error();
      const d = await r.json(), e = d.elettrico_g_kwh, g = d.gas_naturale.anni, ultimo = (o) => Object.keys(o).sort().pop();
      const ae = ultimo(e.anni), ag = ultimo(g), gas = V("combustibile") === "gas";
      campi.co2_el.imposta(e.anni[ae][e.campi.indexOf("consumi_elettrici")] / 1000);
      if (gas) campi.co2.imposta(g[ag].t_co2_tj * 3.6 / 1000); else if (V("combustibile") === "elettrico") campi.co2.imposta(campi.co2_el.valore());
      nota.textContent = `Fattori ${ISPRA}: consumi elettrici ${ae}${e.preliminari.includes(ae) ? " (preliminare)" : ""}${gas ? `, gas naturale ${ag}` : V("combustibile") === "elettrico" ? "" : ". Per questo combustibile scrivi tu il fattore"}.`;
      campi.co2.inp.dispatchEvent(new Event("input", { bubbles: true }));
    } catch { nota.textContent = "I fattori non si sono caricati: scrivili a mano."; }
  }
  // quote che seguono l'altezza finché non le scrivi tu
  function automatici() {
    const t = V("trave"), m = V("modo") === "misurata";
    if (Number.isFinite(t)) for (const [k, v] of [["quota_alto", t], ["uscita", 0.75 * t], ["montaggio_piccoli", t - 0.5], ["montaggio_hvls", t - 1]]) if (!st.toccati.has(k)) campi[k].imposta(Math.max(2, Math.round(v * 10) / 10));
    $("de-stima").hidden = m; $("de-misura").hidden = !m;
  }

  // ------------------------------------------------------------------ serie e calcolo
  const S = window.EUGENIO_SCELTA_ARIA.crea({ mappa: "#mappa", passo: "#scelta-aria", annoTipo: true });
  let comune = null;
  const usato = (k) => (V("modo") === "misurata" ? !/^g_/.test(k) : !/^m_/.test(k));
  function errori() {
    const e = Object.entries(campi).filter(([k, c]) => usato(k) && !c.valido).map(([, c]) => c.errore);
    if (e.length) return e;
    if (V("colmo") < V("trave")) e.push("L'altezza al colmo non può essere minore di quella sotto trave.");
    if (V("quota_basso") > V("trave") - 1) e.push("La quota in basso deve stare almeno un metro sotto la trave.");
    if (V("quota_alto") < V("quota_basso") + 1 || V("quota_alto") > V("colmo")) e.push("La quota in alto deve stare fra un metro sopra quella in basso e il colmo.");
    if (V("uscita") > V("colmo")) e.push("L'aria non può uscire più in alto del colmo.");
    for (const t of TIPI) { if (V(`montaggio_${t}`) > V("colmo")) e.push(`${D.MACCHINE[t].nome}: montaggio più alto del colmo.`); if (V(`montaggio_${t}`) < V("quota_basso") + 0.5) e.push(`${D.MACCHINE[t].nome}: montaggio troppo vicino alla quota in basso.`); }
    if (V("modo") === "misurata") {
      if (V("m_alto") <= V("m_basso")) e.push("La temperatura sotto il tetto non è più alta di quella in basso: non c'è stratificazione da togliere.");
      if (V("m_basso") - V("m_esterna") < 3) e.push("Misura con almeno 3 °C fra dentro e fuori: con meno il gradiente dice poco.");
    } else if (!(V("g_basso") <= V("g_tipico") && V("g_tipico") <= V("g_alto"))) e.push("I tre gradienti vanno dal più basso al più alto.");
    return e;
  }
  const macchina = (t) => ({ D: V(`diametro_${t}`), Q: V(`portata_${t}`), P: V(`potenza_${t}`), h: V(`montaggio_${t}`), passo: V(`passo_${t}`), s: V(`velocita_${t}`), gRes: V(`residuo_${t}`), verso: V(`verso_${t}`), getto: V(`getto_${t}`) });
  function calcola() {
    clearTimeout(st.attesa); st.ris = null;
    const s = S.serie();
    if (!s) return mostra("Scegli un comune al passo 1: i risultati compaiono qui.");
    const e = errori(); if (e.length) return mostra(e);
    const idx = ORE.filtra(s, { da: V("dal"), a: V("al"), oraDa: V("ora_da"), oraA: V("ora_a"), giorni: V("giorni"), anni: 0 }), C = ORE.campiOrari(s);
    if (!idx.length) return mostra("Nessuna ora con questi giorni e orari.");
    const te = new Float64Array(idx.length), mese = new Uint8Array(idx.length); idx.forEach((i, k) => { te[k] = s.t[i]; mese[k] = C.mese[i]; });
    const c = { L: V("lunghezza"), W: V("larghezza"), hTrave: V("trave"), hColmo: V("colmo"), zr: V("quota_basso"), zAlto: V("quota_alto"), uCopertura: V("u_tetto"), uLucernari: V("u_lucernari"), lucernari: V("lucernari"),
      uPareteAlta: V("u_alte"), uPareteBassa: V("u_basse"), uPavimento: V("u_pavimento"), ricambi: V("ricambi"), zUscita: V("uscita"), tb: V("tb"), apporti: V("apporti") };
    const mis = V("modo") === "misurata";
    const strat = Object.assign(mis ? D.daMisura({ tAlto: V("m_alto"), tBasso: V("m_basso"), zAlto: c.zAlto, zBasso: c.zr, tEsterna: V("m_esterna") }) : { basso: V("g_basso"), tipico: V("g_tipico"), alto: V("g_alto"), dtRif: D.DT_RIF }, { modello: V("modello"), misurata: mis });
    const anni = Math.max(ORE.anniSerie(s), 0.1), r = { serie: s, c, strat, anni, oreGruppo: idx.length / anni, tipi: {} };
    for (const t of TIPI) r.tipi[t] = D.analisi(te, mese, anni, c, s.p, strat, macchina(t), { ricambi: V("ricircolo"), soglia: V("soglia") },
      { rendimento: V("rendimento"), pci: V("pci"), prezzo: V("prezzo"), prezzoEl: V("prezzo_el"), investimento: V(`spesa_${t}`), manutenzione: V(`manutenzione_${t}`), tasso: V("tasso"), anni: V("durata"), co2: V("co2"), co2El: V("co2_el") });
    if (!r.tipi.hvls.casi.tipico.energia.ore) return mostra("In queste ore non serve riscaldamento: il calore gratuito basta, o fuori non fa mai abbastanza freddo.");
    st.ris = r; mostra();
  }
  function programma() { clearTimeout(st.attesa); st.attesa = setTimeout(calcola, 180); }

  // ------------------------------------------------------------------ avvisi
  function avvisi(r) {
    const a = [], c = r.c, sis = V("sistema"), t = V("macchina"), A = r.tipi[t], v = A.ventilatori, tip = A.casi.tipico, on = (k) => $(`de-${k}`).checked;
    const no = (testo_, grave = true) => a.push({ testo: testo_, grave });
    if (c.hTrave < 5) no(`Il capannone è alto ${fmt(c.hTrave, 1)} m: sotto i 4–5 m i destratificatori di solito non servono. La scheda francese parte da 5 m.`);
    if (!r.strat.misurata && !D.SISTEMI[sis].convettivo) no("Con il riscaldamento radiante l'aria in alto è poco più calda di quella in basso: il vantaggio è piccolo. Misura prima di spendere.");
    if (r.strat.tipico > 1.5) no("Un gradiente sopra 1,5 °C/m è raro: controlla le misure, il sole sul tetto e i generatori vicini alla sonda.");
    if (!tip.energia.oreVentilatori) no(`Con il gradiente centrale i ventilatori non si accendono mai: fra alto e basso ci sono al più ${fmt(tip.energia.dtMax, 1)} °C, meno della soglia di ${fmt(V("soglia"), 1)} °C o del gradiente che resterebbe.`);
    if (fin(tip.conto.netto) && tip.conto.netto <= 0) no("Con il gradiente centrale il risparmio non paga elettricità e manutenzione dei ventilatori.");
    const M = { corrente: `Corrente fastidiosa d'inverno: ${v.vSotto >= 0 ? `sotto la macchina si stimano ${fmt(v.vSotto, 1)} m/s` : ""}, contro i 0,2 m/s a 1 m da terra della scheda francese. Tieni le macchine sopra corridoi e zone senza posti fissi, riduci la velocità, apri il getto o fallo soffiare verso l'alto.`,
      "non-arriva": "L'aria calda soffiata verso il basso non arriva alle persone: risale prima. Serve un getto più veloce o un montaggio più basso.", "macchina-impossibile": "Potenza troppo bassa per questa portata e questo diametro: controlla la scheda tecnica.",
      "macchina-dubbia": "Potenza molto bassa per questa portata e questo diametro: controlla la scheda tecnica.", "troppo-vicini": "Macchine troppo vicine fra loro o ai muri per il loro diametro: prova un tipo più piccolo.",
      "troppo-alto": "Il montaggio è quasi al colmo: le pale hanno bisogno di spazio sopra. Segui le istruzioni del costruttore.", "ripresa-bassa": "La macchina pesca sotto la zona più calda: la scheda francese chiede di prendere l'aria nel quinto più alto del locale.",
      "troppo-basso": "Montaggio sotto i 3 m: pale e griglie sono troppo vicine alle persone." };
    v.avvisi.forEach((k) => no(M[k]));
    if (on("scaffali")) no("Scaffali alti: fermano il getto e dividono il volume. Metti le macchine sopra i corridoi e verifica corsia per corsia.");
    if (on("carroponte")) no("Carroponte: controlla ingombri e corsa, anche del carico, e la distanza delle pale.");
    if (on("sprinkler") || on("rilevatori")) no(`${[on("sprinkler") && "Sprinkler", on("rilevatori") && "Rilevatori di fumo"].filter(Boolean).join(" e ")}: il movimento dell'aria e le pale possono interferire. Fai verificare posizione, distanze e comandi al progettista antincendio prima di scegliere.`);
    if (on("polveri")) no("Polveri o fumi di lavorazione: i ventilatori possono spargerli e disturbare le aspirazioni. Senti il parere di chi segue sicurezza e ventilazione prima di procedere; con polveri combustibili serve una valutazione apposita.");
    if (!on("sprinkler") && !on("rilevatori")) no("Se ci sono sprinkler o rilevatori di fumo, fai verificare l'interferenza al progettista antincendio.", false);
    no("D'estate gli stessi ventilatori danno sollievo perché muovono l'aria, ma non la raffreddano.", false);
    return a;
  }

  // ------------------------------------------------------------------ disegni (pal: colori fissi per il PDF)
  const PAGINA = { ink: "var(--inchiostro)", tenue: "var(--tenue)", linea: "var(--linea)", fondo: "var(--foglio)", strat: "var(--serie-1)", dopo: "var(--serie-2)", uni: "var(--tenue)", mac: "var(--inchiostro)" };
  const CARTA = { ink: "#1a1a1a", tenue: "#5a5a5a", linea: "#c8c8c8", fondo: "#ffffff", strat: "#C0392B", dopo: "#1F5FA8", uni: "#7F7F7F", mac: "#1a1a1a" };
  function el(tag, a, padre, testo_) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(a)) if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    if (testo_ !== undefined) e.textContent = testo_;
    padre.appendChild(e); return e;
  }
  const scrivi = (svg, P, x, y, t, o = {}) => el("text", { x, y, "font-size": 12, fill: P.ink, ...o }, svg, t);
  const quadro = (dest, W, H, et) => el("svg", { xmlns: NS, viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": et }, dest);
  function legenda(dest, righe) { const d = h("div", "de-legenda"); righe.forEach(([col, t, pieno, stile]) => { const s = h("span"), i = h("i", pieno ? "pieno" : null); i.style[pieno ? "background" : "borderColor"] = col; if (stile) i.style.borderTopStyle = stile; s.append(i, t); d.appendChild(s); }); dest.appendChild(d); }
  const scelto = () => st.ris.tipi[V("macchina")];

  function disegnaSezione(dest, mis, P = PAGINA) {
    const r = st.ris, c = r.c, A = scelto(), W = mis.larghezza || 640, H = mis.riquadro ? mis.altezza : 300, su = 22, gi = 40, stretto = W < 480;
    const svg = quadro(dest, W, H, "Sezione del capannone con la temperatura dell'aria alle varie altezze"), xs = 34, larg = (stretto ? 0.42 : 0.5) * W - xs, xp = xs + larg + 46, wp = W - xp - 14;
    const Y = (z) => H - gi - (H - su - gi) * z / c.hColmo, T = (g, z) => c.tb + g * Math.max(0, z - c.zr);
    const gRes = Math.min(A.ventilatori.gRes, r.strat.tipico), tMax = Math.max(c.tb + 1, T(r.strat.alto, c.hColmo));
    // capannone a fasce: più intenso dove l'aria è più calda
    const N = 14, bordo = (z) => (z <= c.hTrave ? 0 : larg / 2 * (z - c.hTrave) / Math.max(1e-6, c.hColmo - c.hTrave));
    for (let k = 0; k < N; k++) {
      const a = c.hColmo * k / N, b = c.hColmo * (k + 1) / N, op = 0.08 + 0.5 * (T(r.strat.tipico, (a + b) / 2) - c.tb) / (tMax - c.tb), pt = [[a, bordo(a)], [b, bordo(b)]];
      if (a < c.hTrave && b > c.hTrave) pt.splice(1, 0, [c.hTrave, 0]);
      el("path", { d: `M${pt.map(([z, d]) => `${(xs + d).toFixed(1)} ${Y(z).toFixed(1)}`).join("L")}L${pt.reverse().map(([z, d]) => `${(xs + larg - d).toFixed(1)} ${Y(z).toFixed(1)}`).join("L")}Z`, fill: P.strat, "fill-opacity": op.toFixed(3), stroke: "none" }, svg);
    }
    el("path", { d: `M${xs} ${Y(0)}L${xs} ${Y(c.hTrave)}L${xs + larg / 2} ${Y(c.hColmo)}L${xs + larg} ${Y(c.hTrave)}L${xs + larg} ${Y(0)}Z`, fill: "none", stroke: P.ink, "stroke-width": 2 }, svg);
    // ventilatori della sezione, in scala
    const v = A.ventilatori, sc = larg / c.W, hm = V(`montaggio_${V("macchina")}`), D0 = Math.max(6, V(`diametro_${V("macchina")}`) * sc);
    for (let j = 0; j < v.ny; j++) { const x = xs + (j + 0.5) * v.passoW * sc; el("line", { x1: x, x2: x, y1: Y(hm), y2: Math.min(Y(hm), Y(c.hTrave + (c.hColmo - c.hTrave) * (1 - Math.abs(x - xs - larg / 2) / (larg / 2)))), stroke: P.ink, "stroke-width": 1 }, svg); el("line", { x1: x - D0 / 2, x2: x + D0 / 2, y1: Y(hm), y2: Y(hm), stroke: P.mac, "stroke-width": 4 }, svg); }
    const xm = xs + 6; el("line", { x1: xs, x2: xs + larg, y1: Y(c.zr), y2: Y(c.zr), stroke: P.ink, "stroke-width": 1, "stroke-dasharray": "3 3" }, svg);
    scrivi(svg, P, xm, Y(c.zr) + 15, `${fmt(c.tb, 1)} °C`); scrivi(svg, P, xs + larg / 2, H - gi + 17, `${fmt(c.W, 1)} m`, { "text-anchor": "middle", fill: P.tenue });
    // profilo: temperatura in orizzontale, altezza in verticale
    const X = (t) => xp + wp * (t - c.tb) / (tMax - c.tb), passo = c.hColmo > 12 ? 4 : 2, dt = [0.5, 1, 2, 5, 10].find((d) => (tMax - c.tb) / d <= (stretto ? 3 : 6)) || 20;
    for (let z = 0; z <= c.hColmo; z += passo) { el("line", { x1: xp, x2: xp + wp, y1: Y(z), y2: Y(z), stroke: P.linea, "stroke-width": 1 }, svg); scrivi(svg, P, xp - 6, Y(z) + 4, `${fmt(z)} m`, { "text-anchor": "end", fill: P.tenue }); }
    for (let t = c.tb; t <= tMax + 1e-9; t += dt) { el("line", { x1: X(t), x2: X(t), y1: Y(0), y2: Y(0) + 4, stroke: P.ink, "stroke-width": 1 }, svg); scrivi(svg, P, X(t), H - gi + 17, fmt(t, dt < 1 ? 1 : c.tb % 1 ? 1 : 0), { "text-anchor": "middle" }); }
    scrivi(svg, P, xp + wp / 2, H - 6, "temperatura dell'aria [°C]", { "text-anchor": "middle", fill: P.tenue });
    const zz = [0, c.zr, c.hColmo], linea = (g) => zz.map((z) => `${X(T(g, z)).toFixed(1)} ${Y(z).toFixed(1)}`);
    el("path", { d: `M${linea(r.strat.basso).join("L")}L${linea(r.strat.alto).reverse().join("L")}Z`, fill: P.strat, "fill-opacity": 0.18, stroke: "none" }, svg);
    for (const [g, col, tr] of [[0, P.uni, "2 3"], [gRes, P.dopo, "7 4"], [r.strat.tipico, P.strat, null]]) el("path", { d: `M${linea(g).join("L")}`, fill: "none", stroke: col, "stroke-width": 2.5, ...(tr ? { "stroke-dasharray": tr } : {}) }, svg);
    if (P === PAGINA) legenda(dest, [[P.strat, "senza ventilatori (fascia: dal gradiente basso all'alto)"], [P.dopo, "con i ventilatori accesi", false, "dashed"], [P.uni, "tutta alla stessa temperatura", false, "dotted"]]);
  }
  function disegnaPianta(dest, mis, P = PAGINA) {
    const r = st.ris, c = r.c, v = scelto().ventilatori, W = mis.larghezza || 640, H0 = mis.riquadro ? mis.altezza : 340, mx = 44, my = 34;
    const s = Math.min((W - 2 * mx) / c.L, (H0 - 2 * my) / c.W), H = mis.riquadro ? H0 : Math.round(c.W * s + 2 * my), x0 = (W - c.L * s) / 2, y0 = my;
    const getto = v.vSotto > D.V_CORRENTE && v.macchia > 1.1 * V(`diametro_${V("macchina")}`), svg = quadro(dest, W, H, `Pianta con ${v.n} ventilatori`), rag = V(`diametro_${V("macchina")}`) * s / 2;
    for (let i = 1; i < v.nx; i++) el("line", { x1: x0 + i * v.passoL * s, x2: x0 + i * v.passoL * s, y1: y0, y2: y0 + c.W * s, stroke: P.linea, "stroke-width": 1, "stroke-dasharray": "4 4" }, svg);
    for (let j = 1; j < v.ny; j++) el("line", { x1: x0, x2: x0 + c.L * s, y1: y0 + j * v.passoW * s, y2: y0 + j * v.passoW * s, stroke: P.linea, "stroke-width": 1, "stroke-dasharray": "4 4" }, svg);
    el("rect", { x: x0, y: y0, width: c.L * s, height: c.W * s, fill: "none", stroke: P.ink, "stroke-width": 2 }, svg);
    if (v.n <= 2500) for (const [x, y] of v.punti) { if (getto) el("circle", { cx: x0 + x * s, cy: y0 + y * s, r: Math.max(rag, v.macchia * s / 2), fill: P.strat, "fill-opacity": 0.18, stroke: "none" }, svg); el("circle", { cx: x0 + x * s, cy: y0 + y * s, r: Math.max(3, rag), fill: P.mac, "fill-opacity": 0.55, stroke: P.mac, "stroke-width": 1.5 }, svg); }
    scrivi(svg, P, W / 2, y0 - 10, `${fmt(c.L, 1)} m · ${v.nx} file da ${fmt(v.passoL, 1)} m`, { "text-anchor": "middle" });
    const yv = y0 + c.W * s / 2; scrivi(svg, P, x0 - 10, yv, `${fmt(c.W, 1)} m · ${v.ny} da ${fmt(v.passoW, 1)} m`, { "text-anchor": "middle", transform: `rotate(-90 ${x0 - 10} ${yv})` });
    if (P === PAGINA) legenda(dest, [[P.mac, "ventilatore, in scala", true], ...(getto ? [[P.strat, "zona del getto, dove si può sentire corrente", true]] : [])]);
  }
  function disegnaMesi(dest, mis, P = PAGINA) {
    const m = scelto().casi.tipico.energia.mensile, ord = [6, 7, 8, 9, 10, 11, 0, 1, 2, 3, 4, 5].filter((k) => m.stratificato[k] > 0), W = mis.larghezza || 640, H = mis.riquadro ? mis.altezza : 260, sx = 58, su = 22, gi = 26;
    const svg = quadro(dest, W, H, "Calore da fornire mese per mese"), max = Math.max(...m.stratificato), pot = 10 ** Math.floor(Math.log10(max)), dy = [0.2, 0.25, 0.5, 1, 2, 2.5, 5].map((x) => x * pot).find((x) => max / x <= 5) || 5 * pot, top = Math.ceil(max / dy) * dy;
    const Y = (v) => su + (H - su - gi) * (1 - v / top), pw = (W - sx - 8) / ord.length;
    for (let v = 0; v <= top + 1e-9; v += dy) { el("line", { x1: sx, x2: W - 8, y1: Y(v), y2: Y(v), stroke: P.linea, "stroke-width": 1 }, svg); scrivi(svg, P, sx - 6, Y(v) + 4, fmt(v), { "text-anchor": "end", fill: P.tenue }); }
    scrivi(svg, P, 4, 12, "kWh", { fill: P.tenue });
    const serie = [["stratificato", P.strat, "senza ventilatori"], ["dopo", P.dopo, "con i ventilatori"], ["uniforme", P.uni, "aria tutta uguale"]], b = Math.min(26, pw * 0.27);
    const punti = ord.map((k, i) => {
      const x = sx + pw * (i + 0.5); scrivi(svg, P, x, H - 8, MESI[k], { "text-anchor": "middle" });
      return { x, titolo: MESI[k], elementi: serie.map(([n, col], j) => el("rect", { x: x + (j - 1.5) * b, y: Y(m[n][k]), width: b - 2, height: Math.max(0, Y(0) - Y(m[n][k])), fill: col }, svg)),
        righe: [...serie.map(([n, col, t]) => [col, `${t}: ${fmt(m[n][k])} kWh`]), [null, `elettricità dei ventilatori: ${fmt(m.elettrici[k])} kWh`]] };
    });
    if (P === PAGINA) { G.osserva(svg, punti, { area: [sx, su, W - 8, H - gi], guida: false }); legenda(dest, serie.map(([, col, t]) => [col, t, true])); }
  }

  // ------------------------------------------------------------------ risultati
  const forbice = (A, f, d = 0) => { const v = ["basso", "tipico", "alto"].map((k) => f(A.casi[k])).filter(fin); if (v.length < 3) return "—"; const t = d ? (x) => fmt(x, d) : tondo, a = t(Math.min(...v)), b = t(Math.max(...v)); return a === b ? a : `da ${a} a ${b}`; };
  const anniR = (v) => (v === null ? "—" : v === Infinity ? "non rientra" : v > 50 ? "oltre 50" : fmt(v, 1));
  const UN = () => D.COMBUSTIBILI[V("combustibile")].unita;
  function manca(t) { return [["prezzo", "il prezzo del combustibile"], ["prezzo_el", "il prezzo dell'elettricità"], [`spesa_${t}`, "la spesa"], [`manutenzione_${t}`, "la manutenzione (anche 0)"]].filter(([k]) => V(k) === null).map((x) => x[1]); }
  const CASI = [["basso", "Gradiente basso"], ["tipico", "Gradiente centrale"], ["alto", "Gradiente alto"]];
  const RIGHE_CASI = [["Gradiente con freddo vero", "°C/m", (x) => x.g, 2], ["Calore da fornire oggi", "kWh/anno", (x) => x.energia.stratificato, 0], ["di cui per l'aria calda in alto", "kWh/anno", (x) => x.energia.eccesso, 0],
    ["Calore da fornire con i ventilatori", "kWh/anno", (x) => x.energia.dopo, 0], ["Calore risparmiato", "kWh/anno", (x) => x.energia.risparmio, 0], ["Risparmio sul calore", "%", (x) => (x.energia.quota === null ? null : 100 * x.energia.quota), 1],
    ["Combustibile risparmiato", () => `${UN()}/anno`, (x) => x.conto.combustibile, 0], ["Ore con i ventilatori accesi", "ore/anno", (x) => x.energia.oreVentilatori, 0], ["Elettricità dei ventilatori", "kWh/anno", (x) => x.energia.elettrici, 0],
    ["CO₂ evitata", "kg/anno", (x) => x.conto.co2, 0], ["Risparmio netto", "€/anno", (x) => x.conto.netto, 0], ["Rientro", "anni", (x) => x.conto.rientro, "r"], ["VAN", "€", (x) => x.conto.van, 0]];
  const RIGHE_VENT = [["Macchine", "", (v) => v.n, 0], ["Disposizione", "file", (v) => `${v.nx} × ${v.ny}`], ["Distanza fra le macchine", "m", (v) => `${fmt(v.passoL, 1)} × ${fmt(v.passoW, 1)}`], ["Distanza dai muri", "m", (v) => `${fmt(v.passoL / 2, 1)} e ${fmt(v.passoW / 2, 1)}`],
    ["Diametro", "m", (v, t) => V(`diametro_${t}`), 2], ["Altezza di montaggio", "m", (v, t) => V(`montaggio_${t}`), 1], ["Portata necessaria", "m³/h", (v) => v.portataServe, 0], ["Portata installata d'inverno", "m³/h", (v) => v.portata, 0], ["Ricircolo", "volumi/ora", (v) => v.ricambi, 1],
    ["Potenza elettrica d'inverno", "kW", (v) => v.kW, 2], ["Aria sotto la macchina, alla quota in basso", "m/s", (v) => (v.vSotto === null ? "nessun getto diretto" : v.vSotto), 1], ["Diametro della zona del getto", "m", (v) => (v.macchia === null ? "—" : v.macchia), 1], ["Gradiente che resta", "°C/m", (v) => v.gRes, 2]];
  const RIGHE_CONFRONTO = [["Calore risparmiato", "kWh/anno", (x) => x.energia.risparmio], ["Elettricità dei ventilatori", "kWh/anno", (x) => x.energia.elettrici], ["Risparmio netto", "€/anno", (x) => x.conto.netto], ["VAN", "€", (x) => x.conto.van]];
  const cella = (v, d) => (typeof v === "string" ? v : d === "r" ? anniR(v) : d ? fmt(v, d) : tondo(v));
  const unita = (u) => (typeof u === "function" ? u() : u);
  function tabella(titolo, id, testa, righe) {
    const sc = h("div", "tabella-scorre"), t = h("table", "mensili de-tabella"), th = h("tr"), tb = h("tbody"); sc.dataset.titolo = titolo; t.id = id;
    testa.forEach((x, i) => th.appendChild(h("th", i ? "num" : null, x)));
    righe.forEach(([n, u, ...v]) => { const r = h("tr"), c = h("th", null, n); if (u) c.appendChild(h("small", null, u)); r.appendChild(c); v.forEach((x) => r.appendChild(h("td", "num", x))); tb.appendChild(r); });
    const te = h("thead"); te.appendChild(th); t.append(te, tb); sc.appendChild(t);
    return [h("h3", null, titolo), sc];
  }
  function dati(r) {
    const t = V("macchina"), A = r.tipi[t];
    return { t, A,
      casi: RIGHE_CASI.map(([n, u, f, d]) => [n, unita(u), ...CASI.map(([k]) => cella(f(A.casi[k]), d))]),
      vent: RIGHE_VENT.map(([n, u, f, d]) => [n, u, ...TIPI.map((x) => cella(f(r.tipi[x].ventilatori, x), d === 0 && n === "Macchine" ? 0 : d))]),
      confronto: [...RIGHE_CONFRONTO.map(([n, u, f]) => [n, u, ...TIPI.map((x) => forbice(r.tipi[x], f))]), ["Rientro con il gradiente centrale", "anni", ...TIPI.map((x) => anniR(r.tipi[x].casi.tipico.conto.rientro))],
        ["Gradiente da cui conviene (VAN positivo)", "°C/m", ...TIPI.map((x) => { const p = r.tipi[x].pareggio; return p === null ? "—" : p === Infinity ? "oltre 3" : fmt(p, 2); })]] };
  }
  function cifra(v, u, et, nota) { const d = h("div", "cifra"), b = h("b", null, v); if (u && v !== "—") b.appendChild(h("small", null, ` ${u}`)); d.append(b, h("span", null, et)); if (nota) d.appendChild(h("small", null, nota)); return d; }
  function mostra(problemi) {
    const m = $("de-messaggio"), box = $("aria-risultati"), r = st.ris; m.textContent = ""; box.textContent = "";
    for (const x of ["sezione", "pianta", "mesi"]) $(`de-fig-${x}`).hidden = !r;
    $("de-attesa").hidden = !!r;
    if (!r) { const e = Array.isArray(problemi); (e ? problemi : [problemi]).forEach((x) => m.appendChild(h("p", e ? "messaggio errore" : "aiuto", x))); return; }
    const { t, A, casi, vent, confronto } = dati(r), T = A.casi.tipico, v = A.ventilatori, mancano = manca(t), motivo = mancano.length ? `Manca ${mancano.join(", ")}.` : null;
    box.appendChild(h("p", "aiuto", `${comune || r.serie.comune}, ${r.serie.annoTipo ? "anno tipo" : `anno medio su ${fmt(r.anni, r.anni < 2 ? 1 : 0)} anni di temperature`}: ${fmt(T.energia.ore)} ore l'anno con riscaldamento, ${fmt(T.energia.teMedia, 1)} °C fuori in media. ${D.MACCHINE[t].nome}. Le cifre vanno dal gradiente basso all'alto.`));
    if (r.serie.sintetica) box.appendChild(h("p", "messaggio attenzione", "Dati sintetici di prova, non reali."));
    const cc = h("div", "cifre"); cc.append(
      cifra(forbice(A, (x) => x.energia.risparmio), "kWh/anno", "di calore risparmiato", `centrale ${tondo(T.energia.risparmio)}; ${forbice(A, (x) => 100 * x.energia.quota, 1)} % del calore`),
      cifra(forbice(A, (x) => x.conto.combustibile), `${UN()}/anno`, "di combustibile in meno", `rendimento ${fmt(V("rendimento"), 2)}`),
      cifra(forbice(A, (x) => x.energia.elettrici), "kWh/anno", "di elettricità dei ventilatori", `${fmt(v.kW, 2)} kW, ${forbice(A, (x) => x.energia.oreVentilatori)} ore/anno`),
      cifra(forbice(A, (x) => x.conto.netto), "€/anno", "di risparmio netto", motivo || `centrale ${tondo(T.conto.netto)}, tolte elettricità e manutenzione`),
      cifra(anniR(T.conto.rientro), T.conto.rientro === Infinity ? "" : "anni", "di rientro, gradiente centrale", motivo || `basso: ${anniR(A.casi.basso.conto.rientro)}; alto: ${anniR(A.casi.alto.conto.rientro)}`),
      cifra(forbice(A, (x) => x.conto.van), "€", "di VAN", motivo || `tasso ${fmt(V("tasso"), 1)} %, ${fmt(V("durata"))} anni; conviene da ${confronto[confronto.length - 1][2 + TIPI.indexOf(t)]} °C/m in su`));
    box.appendChild(cc);
    avvisi(r).forEach((a) => box.appendChild(h("p", a.grave ? "messaggio attenzione" : "messaggio", a.testo)));
    const p = T.energia.parti;
    box.append(...tabella("Quanto conta il gradiente", "de-tab-casi", ["", ...CASI.map((x) => x[1])], casi),
      h("p", "aiuto", `L'aria calda in alto esce soprattutto da: copertura ${tondo(p.copertura)}, lucernari ${tondo(p.lucernari)}, pareti alte ${tondo(p.pareti)}, ricambio d'aria ${tondo(p.aria)} kWh/anno (gradiente centrale).`),
      ...tabella("Piccoli e HVLS a confronto: macchine", "de-tab-vent", ["", ...TIPI.map((x) => (x === "hvls" ? "HVLS" : "Piccoli"))], vent),
      ...tabella("Piccoli e HVLS a confronto: convenienza", "de-tab-confronto", ["", ...TIPI.map((x) => (x === "hvls" ? "HVLS" : "Piccoli"))], confronto));
    const sca = h("div", "scarica"), esito = h("p", "aiuto"); esito.id = "de-esito"; esito.setAttribute("role", "status");
    [["csv", "Risultati (CSV)", csv], ["pdf", "Relazione (PDF)", pdf]].forEach(([id, n, f]) => { const b = h("button", "bottone secondario", n); b.type = "button"; b.id = `de-${id}`; b.addEventListener("click", f); sca.appendChild(b); });
    box.append(sca, esito, metodo(), h("p", "fonti", `Serie: ${r.serie.fonte}${r.serie.licenza && r.serie.licenza !== "—" ? ` (${r.serie.licenza})` : ""}.`));
    const tit = `${D.MACCHINE[t].nome}: ${fmt(v.n)} da ${fmt(V(`diametro_${t}`), 1)} m`;
    G.registra($("de-sezione"), disegnaSezione, { titolo: "Temperatura dell'aria in sezione", adatta: true });
    G.registra($("de-pianta"), disegnaPianta, { titolo: "Ventilatori in pianta", adatta: true });
    G.registra($("de-mesi"), disegnaMesi, { titolo: "Calore mese per mese, gradiente centrale", adatta: true });
    $("de-sezione-nota").textContent = notaSezione(r);
    $("de-pianta-nota").textContent = `${tit}. Disposizione regolare di massima: va adattata a travi, luci, scaffali e impianti.`;
  }
  const notaSezione = (r) => `Con ${fmt(r.strat.dtRif, 1)} °C fra dentro e fuori${r.strat.modello === "proporzionale" ? "; con meno freddo il salto si riduce in proporzione" : " e con ogni altra temperatura"}. Sotto il colmo: ${fmt(r.c.tb + r.strat.tipico * (r.c.hColmo - r.c.zr), 1)} °C (da ${fmt(r.c.tb + r.strat.basso * (r.c.hColmo - r.c.zr), 1)} a ${fmt(r.c.tb + r.strat.alto * (r.c.hColmo - r.c.zr), 1)}).`;

  const METODO = [
    "Temperatura dell'aria: uguale a quella voluta fino alla quota in basso, poi cresce in linea retta fino al tetto. Negli hangar misurati cresceva di più nei primi due metri e meno sopra: la retta è una semplificazione.",
    "Calore di un'ora: (dispersioni di tetto, lucernari, pareti, pavimento e ricambio d'aria) × (T in basso − T esterna), più la parte dovuta all'aria più calda in alto, meno il calore gratuito. Ogni superficie conta per la temperatura alla sua altezza media.",
    "Tre conti nelle stesse ore: aria tutta uguale, aria stratificata, aria con i ventilatori. Con i ventilatori resta sempre un gradiente, mai zero; si accendono solo quando la differenza fra alto e basso supera la soglia.",
    "Numero delle macchine: il maggiore fra quello che dà la portata (ricircolo × volume) e quello che copre la pianta con la distanza massima, su una griglia regolare.",
    "Velocità sotto la macchina: getto tondo libero, frenato dalla spinta dell'aria calda. È un ordine di grandezza: lontano dalla macchina, e con ostacoli, va misurata.",
    "Conto economico in moneta costante: VAN = risparmio netto attualizzato − spesa. Il gradiente da cui conviene è quello con VAN uguale a zero.",
    "Non sono contati: il calore dell'elettricità dei ventilatori (a loro favore), il sole sul tetto, l'accumulo delle strutture, le ore a impianto spento, eventuali incentivi. È una stima, non un progetto.",
  ];
  const CONFRONTO_FONTI = [
    ["Gradiente con aria calda", "0,5 °C/m sopra i 2 m, 0,8–2,6 °C/m sotto; 4–11 °C fra pavimento e tetto", "Saïd 1996, 8 hangar", 0],
    ["Gradiente con aria calda o radiante", "circa 0,2 °C/m, con ogni temperatura esterna; i manuali indicano circa 5 volte tanto per l'aria calda", "Ahmed 2018, 2 capannoni isolati e ventilati", 1],
    ["Gradiente oltre i 4 m", "1,5 °C/m", "EDF, senza misure pubblicate nella pagina", 5],
    ["Magazzino con poca stratificazione", "0,2–0,5 °C in tutto nei mesi freddi", "Polander 2018", 3],
    ["Risparmio misurato", "19,3 % del gas, con meno di metà della superficie coperta; restano meno di 0,5 °C", "Armstrong 2009, 5 ventilatori da circa 6 m", 2],
    ["Calore in più per 8 °C fra pavimento e tetto", "fino al 38 % (calcolato)", "Saïd 1996", 0],
    ["Radiante rispetto all'aria calda", "risparmio convenzionale circa un terzo", "scheda francese IND-BA-110", 4],
    ["Aria a 1 m da terra", "al più 0,2 m/s", "scheda francese IND-BA-110", 4],
  ];
  function metodo() {
    const d = h("details", "de-metodo"); d.id = "de-metodo"; d.appendChild(h("summary", null, "Come è fatto il calcolo, fonti e limiti"));
    METODO.forEach((x) => d.appendChild(h("p", null, x)));
    const sc = h("div", "tabella-scorre"), t = h("table", "mensili"), r0 = h("tr"), th = h("thead"), b = h("tbody"); sc.dataset.titolo = "Che cosa dicono le fonti";
    ["Dato", "Valore", "Fonte"].forEach((x) => r0.appendChild(h("th", null, x))); th.appendChild(r0);
    CONFRONTO_FONTI.forEach(([a, v, f, i]) => { const r = h("tr"), c = h("td"), l = h("a", null, f); l.href = FONTI[i][1]; c.appendChild(l); r.append(h("th", null, a), h("td", null, v), c); b.appendChild(r); });
    t.append(th, b); sc.appendChild(t); d.append(h("p", null, "Che cosa dicono le fonti, che non concordano:"), sc);
    const ul = h("ul"); FONTI.forEach(([x, u]) => { const li = h("li"), a = h("a", null, x); a.href = u; li.appendChild(a); ul.appendChild(li); }); d.appendChild(ul);
    return d;
  }

  // ------------------------------------------------------------------ CSV e PDF
  const nomeFile = () => `eugenio_destratificazione_${st.ris.serie.istat || "comune"}`;
  function salva(blob, nome) { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }
  const attivi = () => Object.entries(campi).filter(([k]) => usato(k));
  const valoreCampo = (c) => (c.inp.tagName === "SELECT" ? c.inp.selectedOptions[0].textContent : c.inp.value.trim() || null);
  const nomeCampo = (k, c) => `${c.casa.firstChild.textContent}${/_piccoli$/.test(k) && !/^(spesa|manut)/.test(k) ? " (piccoli)" : /_hvls$/.test(k) && !/^(spesa|manut)/.test(k) ? " (HVLS)" : /^g_/.test(k) ? " (gradiente, °C/m)" : ""}`;
  const mensili = (A) => { const m = A.casi.tipico.energia.mensile; return MESI.map((n, k) => [n, m.stratificato[k], m.dopo[k], m.uniforme[k], m.elettrici[k]]); };
  const TESTA_MESI = ["Mese", "Senza ventilatori kWh", "Con i ventilatori kWh", "Aria tutta uguale kWh", "Elettricità kWh"];
  function csv() {
    const r = st.ris, { t, A } = dati(r), n = (v, d = 3) => (fin(v) ? String(+v.toFixed(d)).replace(".", ",") : v === Infinity ? "non rientra" : typeof v === "string" ? v : ""), q = (s) => (/[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
    const riga = (...x) => x.map((v) => q(typeof v === "number" ? n(v) : v === null || v === undefined ? "" : String(v))).join(";");
    const out = ["Fonte: EuGEnio – eugenio.statocritico.it", ...(r.serie.sintetica ? ["ATTENZIONE: DATI SINTETICI DI PROVA, non reali"] : []), "", riga("Comune", comune || r.serie.comune, r.serie.istat), riga("Tipo di ventilatore", D.MACCHINE[t].nome), "",
      riga("Risultato", "Unità", ...CASI.map((x) => x[1])), ...RIGHE_CASI.map(([k, u, f]) => riga(k, unita(u), ...CASI.map(([c]) => n(f(A.casi[c]))))), "",
      riga("Macchine", "Unità", "Piccoli", "HVLS"), ...RIGHE_VENT.map(([k, u, f]) => riga(k, u, ...TIPI.map((x) => n(f(r.tipi[x].ventilatori, x))))), "",
      riga(...TESTA_MESI), ...mensili(A).map((x) => riga(x[0], ...x.slice(1).map((v) => n(v, 1)))), "", "Dati inseriti", ...attivi().map(([k, c]) => riga(nomeCampo(k, c), valoreCampo(c))), "",
      riga("Avvertenza", "Stima di massima, non un progetto. Pagina sperimentale."), riga("Serie meteo", `${r.serie.fonte} (${r.serie.licenza || "—"})`), "Licenza;CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.it)", `Dati estratti il;${new Date().toLocaleDateString("it-IT")}`];
    salva(new Blob(["\ufeff" + out.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }), `${nomeFile()}.csv`);
  }
  function immagine(disegna, didascalia, altezza) {
    const d = h("div"); disegna(d, { larghezza: 640, altezza, riquadro: false }, CARTA);
    const svg = d.querySelector("svg"); svg.removeAttribute("aria-label"); svg.removeAttribute("role");
    svg.querySelectorAll("text").forEach((x) => x.setAttribute("font-family", "sans-serif"));
    const b = new TextEncoder().encode(new XMLSerializer().serializeToString(svg)); let s = ""; b.forEach((x) => { s += String.fromCharCode(x); });
    return { tipo: "immagine", formato: "svg", dati: btoa(s), didascalia, larghezza_cm: 16 };
  }
  // documento per POST /api/report (modello in fase4-server/servizio/report.py)
  function documento() {
    const r = st.ris, { t, casi, vent, confronto, A } = dati(r), a = avvisi(r), tab = (titolo, testa, righe) => ({ tipo: "tabella", titolo, intestazioni: testa, righe });
    return { titolo: "Destratificazione", sottotitolo: `${comune || r.serie.comune} – capannone di ${fmt(r.c.L, 1)} × ${fmt(r.c.W, 1)} m, ${D.MACCHINE[t].nome}`, nome_file: nomeFile(), sezioni: [
      { titolo: "Risultati", blocchi: [...(r.serie.sintetica ? [{ tipo: "avvertenza", testo: "DATI SINTETICI DI PROVA, non reali." }] : []), { tipo: "avvertenza", testo: "Pagina sperimentale: stima di massima, non un progetto. I risultati sono una forbice perché il gradiente di temperatura è incerto." },
        tab("Quanto conta il gradiente", ["", "Unità", ...CASI.map((x) => x[1])], casi), tab("Convenienza", ["", "Unità", "Piccoli", "HVLS"], confronto),
        ...(manca(t).length ? [{ tipo: "paragrafo", testo: `Conto economico non calcolato: manca ${manca(t).join(", ")}.` }] : [])] },
      { titolo: "Ventilatori", blocchi: [tab(null, ["", "Unità", "Piccoli", "HVLS"], vent), immagine(disegnaPianta, "Disposizione regolare di massima dei ventilatori in pianta")] },
      { titolo: "Stratificazione ed energia", blocchi: [immagine(disegnaSezione, `Rosso: senza ventilatori; blu a tratti: con i ventilatori; grigio: aria tutta uguale. ${notaSezione(r)}`), immagine(disegnaMesi, "Calore da fornire, gradiente centrale. Rosso: senza ventilatori; blu: con i ventilatori; grigio: aria tutta uguale"),
        { ...tab("Mese per mese, gradiente centrale", TESTA_MESI, mensili(A).map((x) => [x[0], ...x.slice(1).map((v) => Math.round(v))])), decimali: [null, 0, 0, 0, 0] }] },
      { titolo: "Avvisi", blocchi: [{ tipo: "elenco", voci: a.map((x) => x.testo) }] },
      { titolo: "Dati inseriti", blocchi: [{ tipo: "chiave_valore", voci: attivi().map(([k, c]) => ({ chiave: nomeCampo(k, c), valore: valoreCampo(c) || "—" })) }] },
      { titolo: "Metodo e limiti", blocchi: [{ tipo: "elenco", voci: METODO }, tab("Che cosa dicono le fonti", ["Dato", "Valore", "Fonte"], CONFRONTO_FONTI.map((x) => x.slice(0, 3)))] }],
    fonti: [{ testo: `Serie meteo: ${r.serie.fonte}${r.serie.licenza ? ` (${r.serie.licenza})` : ""}` }, ...FONTI.map(([testo_, url]) => ({ testo: testo_, url })), ...(V("co2") !== null || V("co2_el") !== null ? [{ testo: `Fattori di emissione inseriti nella pagina; il pulsante dedicato usa ${ISPRA}` }] : [])] };
  }
  async function pdf() {
    const e = $("de-esito"), b = $("de-pdf"); b.disabled = true; e.textContent = "Preparo il PDF…";
    try {
      const nome = `${nomeFile()}.pdf`, doc = documento(); let r;
      try { r = await fetch("/api/report?formato=pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(doc) }); } catch { throw new Error("Server non raggiungibile: riprova più tardi. Il CSV si prepara anche senza server."); }
      if (r.status === 429) throw new Error("Hai raggiunto il limite dei file per ora: riprova tra qualche minuto.");
      if (!r.ok || !/pdf/i.test(r.headers.get("Content-Type") || "")) throw new Error(`PDF non preparato (errore ${r.status}). Il CSV si prepara anche senza server.`);
      const n = window.EUGENIO_REPORT.nomeDaIntestazione(r.headers.get("Content-Disposition")) || nome; salva(await r.blob(), n); e.textContent = `Download avviato: ${n}.`;
    } catch (x) { e.textContent = x.message; } finally { b.disabled = false; }
  }

  // ------------------------------------------------------------------ avvio
  etichettaPrezzo(); automatici();
  S.su((d) => {
    comune = d.comune || null;
    const z = ORE.ZONE[d.zona] || (d.zona === "F" ? ["01/10", "30/04"] : null);
    if (z) ["dal", "al"].forEach((k, i) => { if (!st.toccati.has(k)) campi[k].imposta(z[i]); });
    calcola();
  });
  calcola();
  window.EUGENIO_ARIA_PAGINA = { scelta: S, calcola, documento, campi, risultati: () => st.ris };
})();
