"use strict";
// Recuperatori e free cooling (30/12/2026): schede «Confronto» e «Convenienza». Il calcolo sta in recuperatori.js; la terza
// scheda, il passo 1 e il diagramma sono di aria_freecooling.js, caricato prima: da lì arrivano serie, ambiente ed
// economizzatore (un solo valore per tutte le schede). «Riempi dai listini» compare solo se il sito ha chp_listini.js.
(function () {
  const R = window.EUGENIO_RECUPERATORI, P = window.EUGENIO_PSICRO, G = window.EUGENIO_GRAFICI, A = window.EUGENIO_ARIA_PAGINA, D0 = R.PREDEFINITI;
  const $ = (id) => document.getElementById(id);
  const fmt = (n, d = 0) => (Number.isFinite(n) ? EUGENIO_NUMERI.formato(n, d).replace(/^-/, "−") : "—");
  const kwh = (n) => (Number.isFinite(n) ? fmt(Math.abs(n) >= 1000 ? Math.round(n / 10) * 10 : n) : "—");
  const kw = (n) => fmt(n, Math.abs(n) >= 100 ? 0 : 1);
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const COLORI = ["var(--serie-1)", "var(--serie-2)", "var(--serie-3)", "var(--serie-4)", "var(--serie-5)"], COLORI_PDF = ["#c43c12", "#1f6fb4", "#a87800", "#b3418a", "#4f7f22"];
  const TRATTI = ["", "7 4", "2 3", "10 3 2 3", "12 5"];
  const PASSIVI = R.TIPI.filter((k) => k !== "termo");
  function leggiNum(testo) {
    let t = String(testo).trim().replace(/\s/g, "").replace(/^[−–]/, "-");
    if (t === "") return NaN;
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    return Number(t);
  }
  function h(tag, cls, ...figli) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    e.append(...figli.filter((x) => x !== null && x !== undefined));
    return e;
  }
  const html = (tag, cls, testo) => Object.assign(h(tag, cls), { innerHTML: testo });
  const st = { ris: null, euro: null, reg: null, attesa: 0, daRifare: true, evapOk: false, mese: "piastre", listini: null };

  // ------------------------------------------------------------------ campi (id rc-…, parametro r_… solo se cambiati)
  const campi = {};
  let suCampo = () => programma();
  function registraCampo(k, inp, predefinito, leggi) {
    inp.id = `rc-${k}`;
    campi[k] = { inp, predefinito, valore: leggi, testo: () => (inp.type === "checkbox" ? (inp.checked ? "1" : "0") : inp.value),
      imposta: (v) => { if (inp.type === "checkbox") inp.checked = v === "1"; else inp.value = v; inp.dispatchEvent(new Event("input", { bubbles: true })); inp.dispatchEvent(new Event("change", { bubbles: true })); } };
    return inp;
  }
  const scritto = (v, dec) => (v === null || v === undefined ? "" : EUGENIO_NUMERI.formato(v, dec, 0).replace(/\./g, ""));
  // numero: scala 100 = l'utente scrive %, il calcolo usa la frazione. vuoto: valore se il campo è vuoto (null = manca)
  function numero(k, v, { min = 0, max = 1e6, dec = 2, scala = 1, nome = "" } = {}) {
    const inp = document.createElement("input"), testo = scritto(v === null ? null : v * scala, dec);
    inp.type = "text"; inp.inputMode = "decimal"; inp.autocomplete = "off"; inp.value = testo;
    if (nome) inp.setAttribute("aria-label", nome);
    const leggi = () => { const n = leggiNum(inp.value); return Number.isFinite(n) && n >= min && n <= max ? n / scala : null; };
    inp.addEventListener("input", () => { const vuoto = inp.value.trim() === ""; inp.setAttribute("aria-invalid", (vuoto ? v !== null : leggi() === null) ? "true" : "false"); suCampo(k); });
    return registraCampo(k, inp, testo, leggi);
  }
  function scelta(k, voci, v) {
    const s = document.createElement("select");
    voci.forEach(([a, b]) => { const o = document.createElement("option"); o.value = a; o.textContent = b; s.appendChild(o); });
    s.value = v;
    s.addEventListener("change", () => suCampo(k));
    return registraCampo(k, s, v, () => s.value);
  }
  function casella(k, testo, v = false) {
    const i = document.createElement("input"); i.type = "checkbox"; i.checked = v;
    i.addEventListener("change", () => suCampo(k));
    registraCampo(k, i, v ? "1" : "0", () => i.checked);
    return h("label", "aria-rc-casella", i, h("span", null, testo));
  }
  const etichetta = (testo, campo) => h("label", "aria-campo", h("span", null, testo), campo);
  const riga = (...c) => h("div", "aria-campi", ...c);
  function dettagli(titolo, aperto, ...figli) { const d = h("details", "aria-rc-dettagli", h("summary", null, titolo), ...figli); d.open = aperto; return d; }
  const val = (k) => campi[k].valore();

  // ambiente ed economizzatore sono gli stessi campi della scheda Free cooling: qui se ne mostra una copia legata
  function specchio(k, testo) {
    const o = $(`fc-${k}`), c = o.cloneNode(true);
    c.id = `rc-${k}`; delete c.dataset.collegamento; c.value = o.value;
    const ev = o.tagName === "SELECT" ? "change" : "input";
    c.addEventListener(ev, () => { o.value = c.value; o.dispatchEvent(new Event(ev, { bubbles: true })); c.setAttribute("aria-invalid", o.getAttribute("aria-invalid") || "false"); });
    specchi.push(() => { if (document.activeElement !== c) { c.value = o.value; c.setAttribute("aria-invalid", o.getAttribute("aria-invalid") || "false"); } });
    return etichetta(testo, c);
  }
  const specchi = [];

  // ------------------------------------------------------------------ passo 2 del confronto
  const box = $("rc-dati"), t0 = D0.tipi;
  function tabellaTipi() {
    const t = h("table", "aria-rc-tipi"), testa = h("tr");
    ["Recuperatore", "Efficienza sensibile [%]", "Efficienza latente [%]", "Perdita di carico per lato [Pa]", "Motori ausiliari [kW]"].forEach((x) => testa.appendChild(h("th", null, x)));
    t.append(h("thead", null, testa));
    const b = h("tbody");
    R.TIPI.forEach((k, i) => {
      const seg = h("span", "aria-rc-segno"); seg.style.background = COLORI[i];
      const n = R.NOMI[k], d = t0[k];
      b.appendChild(h("tr", null, h("th", null, seg, n),
        h("td", null, k === "termo" ? "—" : numero(`${k}_es`, d.epsS, { max: 100, dec: 1, scala: 100, nome: `${n}: efficienza sensibile, %` })),
        h("td", null, k === "entalpico" ? numero(`${k}_el`, d.epsL, { max: 100, dec: 1, scala: 100, nome: `${n}: efficienza latente, %` }) : "—"),
        h("td", null, numero(`${k}_dp`, d.dP, { max: 5000, dec: 0, nome: `${n}: perdita di carico per lato, Pa` })),
        h("td", null, k === "sensibile" || k === "entalpico" ? numero(`${k}_aus`, d.ausiliari, { max: 100, dec: 2, nome: `${n}: motore del rotore, kW` }) : k === "batteria" ? h("span", null, "pompa") : k === "termo" ? "compressore" : "—")));
    });
    t.appendChild(b);
    return h("div", "tabella-scorre", t);
  }
  const curvaTesto = (c) => c.map(([t, v]) => `${scritto(t, 1)}: ${scritto(v, 2)}`).join("\n");
  function campoCurva(k, etich, c) {
    const a = document.createElement("textarea"); a.value = curvaTesto(c); a.spellcheck = false; a.rows = 3;
    const leggi = () => { const r = a.value.split(/[\n;]+/).filter((x) => x.trim()).map((x) => { const m = /^\s*([-−–+]?[\d.,]+)\s*[:=\s]\s*([\d.,]+)\s*$/.exec(x); return m ? [leggiNum(m[1]), leggiNum(m[2])] : null; });
      return r.length && r.every((q) => q && Number.isFinite(q[0]) && q[1] >= 1) ? r : null; };
    a.addEventListener("input", () => { a.setAttribute("aria-invalid", leggi() ? "false" : "true"); suCampo(k); });
    registraCampo(k, a, a.value, leggi);
    return etichetta(etich, a);
  }
  function campiProfilo() {
    const t = h("table", "aria-rc-ore"), r = h("tr", null, h("th", null, ""));
    for (let i = 0; i < 24; i++) r.appendChild(h("th", null, String(i)));
    t.appendChild(h("thead", null, r));
    const b = h("tbody");
    st.ore = {};
    for (const [k, nome] of [["feriali", "lun–ven"], ["festivi", "sab–dom"]]) {
      const q = h("tr", null, h("th", null, nome));
      st.ore[k] = Array.from({ length: 24 }, (_, i) => {
        const c = document.createElement("input"); c.type = "text"; c.inputMode = "numeric"; c.value = "100"; c.setAttribute("aria-label", `${nome}, ora ${i}: portata in %`);
        c.addEventListener("input", () => { const v = leggiNum(c.value); c.setAttribute("aria-invalid", v >= 0 && v <= 100 ? "false" : "true"); suCampo("profilo"); });
        q.appendChild(h("td", null, c));
        return c;
      });
      b.appendChild(q);
    }
    t.appendChild(b);
    const preset = h("div", "aria-rc-preset");
    for (const [nome, f] of [["Sempre accesa", () => 100], ["Ridotta di notte (22–6 al 50 %)", (i) => (i < 6 || i >= 22 ? 50 : 100)], ["Uffici (8–18, lun–ven)", (i, k) => (k === "feriali" && i >= 8 && i < 18 ? 100 : 0)]]) {
      const c = h("button", "bottone secondario piccolo", nome); c.type = "button";
      c.addEventListener("click", () => { impostaProfilo((k, i) => f(i, k)); programma(); });
      preset.appendChild(c);
    }
    return h("div", null, preset, h("div", "tabella-scorre", t));
  }
  function impostaProfilo(f) { for (const k of ["feriali", "festivi"]) st.ore[k].forEach((c, i) => { c.value = String(f(k, i)); c.setAttribute("aria-invalid", "false"); }); }
  const profilo = (k) => st.ore[k].map((c) => { const v = leggiNum(c.value); return v >= 0 && v <= 100 ? v / 100 : NaN; });

  const LEGIONELLA = "https://www.unipr.it/sites/default/files/2024-07/Accordo%20Stato%20Regioni%2007%20maggio%202015.pdf";
  const avvisoEvap = h("div"); avvisoEvap.id = "rc-legionella"; avvisoEvap.hidden = true;
  function mostraEvap() {
    const chiesto = val("ev");
    if (!chiesto) st.evapOk = false;
    avvisoEvap.hidden = !chiesto; $("rc-ev-campi").hidden = !(chiesto && st.evapOk);
    if (!chiesto || avvisoEvap.dataset.stato === String(st.evapOk)) { if (!chiesto) { avvisoEvap.innerHTML = ""; delete avvisoEvap.dataset.stato; } return; }
    avvisoEvap.dataset.stato = String(st.evapOk); avvisoEvap.innerHTML = "";
    if (st.evapOk) { avvisoEvap.appendChild(html("p", "aiuto", `Rischio legionella: avviso letto. Regole per progetto e gestione nelle <a href="${LEGIONELLA}">Linee guida nazionali del 2015</a>.`)); return; }
    const testo = html("div", null, "<b>Attenzione: rischio legionella</b>Spruzzare acqua nell'aria può far crescere e diffondere la legionella, anche se l'acqua resta sul lato dell'espulsione: "
      + "gli scambiatori possono perdere e l'aria espulsa può rientrare dalle prese d'aria. Le <a href=\"" + LEGIONELLA + "\">Linee guida per la prevenzione ed il controllo della legionellosi</a> "
      + "(Accordo Stato-Regioni del 7 maggio 2015, rep. atti 79/CSR; cap. 5.3 e 5.6) vietano l'umidificazione con ristagni d'acqua, sconsigliano gli umidificatori che fanno ricircolare l'acqua dentro l'UTA "
      + "e chiedono controlli dell'acqua, pulizia e disinfezione secondo la valutazione del rischio. Il testo è <a href=\"https://www.epicentro.iss.it/ben/2026/3/legionellosi-italia-2025\">in revisione</a>: "
      + "controlla se è uscita la versione nuova. Negli ospedali coinvolgi sempre chi segue il rischio infettivo.");
    const si = h("button", "bottone", "Ho letto, attiva il calcolo"), no = h("button", "bottone secondario", "Annulla");
    si.type = no.type = "button"; si.id = "rc-ev-conferma"; no.id = "rc-ev-annulla";
    si.addEventListener("click", () => { st.evapOk = true; mostraEvap(); programma(); $("rc-ev_eta").focus(); });
    no.addEventListener("click", () => { campi.ev.inp.checked = false; mostraEvap(); programma(); campi.ev.inp.focus(); });
    testo.appendChild(h("div", "aria-rc-preset", si, no));
    const m = h("div", "messaggio attenzione", testo); m.setAttribute("role", "alert");
    avvisoEvap.appendChild(m);
  }

  const T = t0.termo, E = D0.evaporativo;
  const evCampi = h("div", null, riga(etichetta("Efficacia dell'umidificazione [%]", numero("ev_eta", E.eta, { max: 100, dec: 0, scala: 100 })), etichetta("Acqua di spurgo [% dell'evaporata]", numero("ev_spurgo", E.spurgo, { max: 500, dec: 0, scala: 100 })),
    etichetta("Perdita di carico in più [Pa]", numero("ev_dp", E.dP, { max: 2000, dec: 0 }))));
  evCampi.id = "rc-ev-campi"; evCampi.hidden = true;
  const carnot = h("div", null, riga(etichetta("Rendimento rispetto a Carnot [%]", numero("tm_rend", T.rendimento, { min: 5, max: 100, dec: 0, scala: 100 })), etichetta("COP massimo", numero("tm_copmax", T.copMax, { min: 1, max: 20, dec: 1 })),
    etichetta("ΔT al condensatore [K]", numero("tm_dtc", T.dtCond, { max: 40, dec: 1 })), etichetta("ΔT all'evaporatore [K]", numero("tm_dte", T.dtEvap, { max: 40, dec: 1 }))));
  const curve = h("div", "aria-rc-curva", riga(campoCurva("tm_curvai", "Inverno, T esterna: COP", T.curvaInverno), campoCurva("tm_curvae", "Estate, T esterna: EER", T.curvaEstate)),
    h("p", "aiuto", "Una riga per punto, per esempio «−7: 3,0». I punti già scritti sono solo un esempio: metti quelli del catalogo. Fra i punti si va in linea retta, oltre gli estremi il valore resta fermo."));
  box.append(
    riga(etichetta("Aria esterna nel recuperatore [m³/h]", numero("V", D0.V, { min: 50, max: 1e6, dec: 0 })), etichetta("Rendimento dei ventilatori [%]", numero("etav", D0.etaV, { min: 5, max: 100, dec: 0, scala: 100 }))),
    h("p", "aiuto", "Portata uguale nei due versi. Si parte dall'aria esterna minima della scheda Free cooling; per un'UTA a tutt'aria esterna scrivi la portata intera."),
    tabellaTipi(),
    html("p", "aiuto", "Valori tipici di partenza, da cambiare con quelli della scheda tecnica. Per piastre e doppia batteria sono i minimi europei per le unità nuove (73 % e 68 %); gli altri sono ipotesi di EuGEnio. "
      + "L'efficienza vera cambia durante l'anno: <a href=\"faq.html#efficienza-recuperatore\">Perché?</a>"),
    dettagli("Ambiente ed economizzatore (gli stessi della scheda Free cooling)", false,
      riga(specchio("estateT", "Estate T [°C]"), specchio("estateUR", "UR [%]"), specchio("invernoT", "Inverno T [°C]"), specchio("invernoUR", "UR [%]"), specchio("tBilancio", "T di bilancio [°C]"),
        specchio("economizzatore", "Economizzatore"), specchio("tMandata", "T di mandata [°C]"), specchio("xMax", "x massima [g/kg]")),
      h("p", "aiuto", "Sopra la T di bilancio l'edificio chiede freddo, sotto chiede caldo. D'estate il recuperatore va in by-pass quando conviene l'aria esterna così com'è.")),
    dettagli("Antigelo", false,
      riga(etichetta("Nelle ore a rischio brina", scelta("antigelo", [["bypass", "by-pass parziale"], ["preriscaldo", "preriscaldo dell'aria esterna"], ["nessuno", "nessuna azione"]], D0.antigelo)), etichetta("Preriscaldo fino a [°C]", numero("tpre", D0.tPre, { min: -30, max: 15, dec: 1 })),
        etichetta("Quando c'è rischio", scelta("brina", [["rugiada", "espulsione sotto 0 °C e sotto la rugiada"], ["soglia", "T esterna sotto una soglia"]], D0.regolaBrina)), etichetta("Soglia [°C]", numero("tsoglia", D0.tSoglia, { min: -40, max: 20, dec: 1 }))),
      h("p", "aiuto", "I tre modi si confrontano sempre nella tabella dei risultati; quello scelto entra nel resto del calcolo. Il preriscaldo parte ogni volta che fuori è più freddo della temperatura scritta; se non basta, il by-pass fa il resto.")),
    dettagli("Doppia batteria: pompa", false,
      riga(etichetta("Prevalenza [kPa]", numero("pompa_h", t0.batteria.prevalenza, { max: 2000, dec: 0 })), etichetta("Rendimento della pompa [%]", numero("pompa_eta", t0.batteria.etaPompa, { min: 5, max: 100, dec: 0, scala: 100 }))),
      Object.assign(h("p", "aiuto"), { id: "rc-pompa" })),
    dettagli("Termodinamico: pompa di calore sull'aria espulsa", false,
      riga(etichetta("COP", scelta("tm_modo", [["carnot", "calcolato da Carnot"], ["curva", "curva del catalogo"]], T.modo)), etichetta("Mandata d'inverno [°C]", numero("tm_ti", T.tInverno, { min: 5, max: 45, dec: 1 })), etichetta("Mandata d'estate [°C]", numero("tm_te", T.tEstate, { min: 5, max: 35, dec: 1 })),
        etichetta("Potenza massima resa [kW]", numero("tm_kw", null, { min: 0.1, max: 1e5, dec: 1 }))),
      carnot, curve,
      riga(etichetta("Aria espulsa minima [°C]", numero("tm_xmin", T.espMin, { min: -20, max: 20, dec: 1 })), etichetta("Aria espulsa massima [°C]", numero("tm_xmax", T.espMax, { min: 25, max: 70, dec: 1 })),
        etichetta("Funziona con T esterna da [°C]", numero("tm_emin", T.estMin, { min: -40, max: 20, dec: 1 })), etichetta("a [°C]", numero("tm_emax", T.estMax, { min: 20, max: 60, dec: 1 }))),
      h("p", "aiuto", "D'inverno prende calore dall'aria espulsa, compresa la condensa del vapore; d'estate lo cede all'aria espulsa. Senza una potenza massima si suppone una macchina sempre abbastanza grande.")),
    dettagli("Evaporativo indiretto d'estate", false, casella("ev", "Spruzza acqua sull'aria espulsa prima del recuperatore"), avvisoEvap, evCampi,
      h("p", "aiuto", "Raffredda l'aria di mandata senza umidificarla. Vale per piastre, rotativo sensibile e doppia batteria; non per il rotativo entalpico, che riporterebbe dentro l'umidità.")),
    dettagli("Portata variabile", false, h("p", "aiuto", "Portata in % di quella piena, ora per ora (ora locale: 8 = dalle 8:00 alle 8:59). Zero = UTA spenta."), campiProfilo(),
      riga(etichetta("Esponente potenza/portata", numero("n", D0.esponente, { min: 1, max: 3, dec: 2 })), etichetta("Pressione totale per flusso [Pa]", numero("dptot", D0.dPtot, { max: 5000, dec: 0 }))),
      h("p", "aiuto", "Potenza dei ventilatori = potenza piena × quota di portata elevata all'esponente. Il cubo vale solo se tutte le perdite scendono col quadrato e nessuna pressione è tenuta fissa: negli impianti veri l'esponente è di solito fra 1,5 e 2,5. "
        + "La pressione totale serve solo per il consumo di tutta l'UTA. L'efficienza del recuperatore resta quella scritta: a portata ridotta di solito sale un po'.")),
  );
  const vaiPredefiniti = h("button", "bottone secondario piccolo", "Valori predefiniti"); vaiPredefiniti.type = "button";
  vaiPredefiniti.addEventListener("click", () => { for (const [k, c] of Object.entries(campi)) if (!k.startsWith("reg_") && !k.startsWith("eu_")) { if (c.testo() !== c.predefinito) c.imposta(c.predefinito); } impostaProfilo(() => 100); st.vToccata = false; programma(); });
  box.appendChild(h("div", "aria-campi", vaiPredefiniti));

  function opzioni() {
    const f = A.opzioni(), tipi = {};
    for (const k of R.TIPI) tipi[k] = { dP: val(`${k}_dp`), ausiliari: campi[`${k}_aus`] ? val(`${k}_aus`) : null, epsS: campi[`${k}_es`] ? val(`${k}_es`) : null, epsL: campi[`${k}_el`] ? val(`${k}_el`) : null };
    Object.assign(tipi.batteria, { prevalenza: val("pompa_h"), etaPompa: val("pompa_eta") });
    Object.assign(tipi.termo, { modo: val("tm_modo"), rendimento: val("tm_rend"), copMax: val("tm_copmax"), dtCond: val("tm_dtc"), dtEvap: val("tm_dte"), tInverno: val("tm_ti"), tEstate: val("tm_te"), kWmax: val("tm_kw"),
      curvaInverno: val("tm_curvai"), curvaEstate: val("tm_curvae"), espMin: val("tm_xmin"), espMax: val("tm_xmax"), estMin: val("tm_emin"), estMax: val("tm_emax") });
    return { V: val("V"), riferimento: f.riferimento, estate: f.estate, inverno: f.inverno, tMandata: f.tMandata, tBilancio: f.tBilancio, economizzatore: f.economizzatore, xMax: f.xMax,
      regolaBrina: val("brina"), tSoglia: val("tsoglia"), antigelo: val("antigelo"), tPre: val("tpre"), etaV: val("etav"), profilo: { feriali: profilo("feriali"), festivi: profilo("festivi") },
      esponente: val("n"), dPtot: val("dptot"), evaporativo: { attivo: val("ev") && st.evapOk, eta: val("ev_eta"), spurgo: val("ev_spurgo"), dP: val("ev_dp") }, tipi };
  }
  // campi sbagliati: niente risultati al posto di numeri calcolati con un valore diverso da quello scritto
  function sbagliati(prefisso) {
    const out = Object.entries(campi).filter(([k, c]) => c.inp.getAttribute("aria-invalid") === "true" && prefisso(k)).map(([, c]) => c.inp);
    if (prefisso("profilo")) for (const k of ["feriali", "festivi"]) out.push(...st.ore[k].filter((c) => c.getAttribute("aria-invalid") === "true"));
    return out;
  }
  const delConfronto = (k) => !k.startsWith("eu_") && !k.startsWith("reg_");

  // ------------------------------------------------------------------ calcolo
  function programma() { clearTimeout(st.attesa); st.attesa = setTimeout(aggiorna, 180); }
  function aggiorna() {
    clearTimeout(st.attesa);
    if (!st.vToccata) { const f = A.opzioni(), t = scritto(f.V * f.quotaMinima / 100, 0); if (campi.V.inp.value !== t) { campi.V.inp.value = t; campi.V.inp.setAttribute("aria-invalid", leggiNum(t) >= 50 ? "false" : "true"); } }
    specchi.forEach((f) => f());
    mostraEvap();
    campi.tsoglia.inp.closest("label").hidden = val("brina") !== "soglia";
    carnot.hidden = val("tm_modo") === "curva"; curve.hidden = !carnot.hidden;
    regolamento();
    if (schede.scelta === "freecooling") { st.daRifare = true; return; }
    calcola();
    mostra();
  }
  function calcola() {
    const s = A.scelta.serie(); st.ris = null; st.errore = null; st.daRifare = false;
    document.querySelectorAll(".rc-vuoto").forEach((e) => { e.hidden = !!s; });
    if (!s) return;
    const no = sbagliati(delConfronto);
    if (no.length) { st.errore = "Un valore scritto non va bene (campo in rosso): correggilo per vedere i risultati."; for (const e of no) { const d = e.closest("details"); if (d) d.open = true; } return; }
    const dati = (q) => { const C = window.EUGENIO_GRUPPI_ORE.campiOrari(q), V = P.vettori(q.t, q.ur, q.p); return { t: q.t, x: V.x, h: V.h, p: q.p, mese: C.mese, ora: C.ora, dow: C.dow, anni: window.EUGENIO_GRUPPI_ORE.anniSerie(q) }; };
    const o = opzioni(), r = R.confronta(dati(s), o);
    // l'anno tipo attenua gli estremi: le potenze di picco vengono sempre dagli anni reali
    if (s.annoTipo) { const v = A.scelta.serieReale(), w = v && R.confronta(dati(v), o); for (const k of R.TIPI) for (const c of ["piccoInverno", "piccoEstate"]) r.tipi[k][c] = w ? w.tipi[k][c] : NaN; }
    $("rc-pompa").textContent = `Portata d'acqua calcolata: ${fmt(r.pompa.portata, 2)} m³/h (stessa capacità termica dell'aria, circa 30 % di glicole). Potenza della pompa: ${fmt(r.pompa.kW * 1000)} W, a portata fissa nelle ore di recupero.`;
    if (!r.comune.oreValide) { st.errore = "La serie di questo comune non ha ore con temperatura e umidità."; return; }
    if (!r.comune.ore) { st.errore = "Con questo profilo l'UTA è sempre spenta: scrivi almeno un'ora con portata sopra zero."; return; }
    st.ris = r;
  }

  // ------------------------------------------------------------------ tabelle
  function tabella(id, testa, righe, titolo) {
    const t = h("table", "mensili aria-rc-tabella"); if (id) t.id = id;
    const tr = h("tr"); testa.forEach((x, i) => { const c = h("th", i ? "num" : null); if (x instanceof Node) c.appendChild(x); else c.textContent = x; tr.appendChild(c); });
    const tb = h("tbody");
    righe.forEach((q) => {
      if (q.length === 1) { const c = h("th", null, q[0]); c.colSpan = testa.length; tb.appendChild(h("tr", "aria-rc-sezione", c)); return; }
      const [nome, ...c] = q, th = h("th"); if (Array.isArray(nome)) th.append(nome[0], h("small", null, nome[1])); else th.append(nome);
      tb.appendChild(h("tr", null, th, ...c.map((v) => (v instanceof Node ? h("td", "num", v) : h("td", "num", v)))));
    });
    t.append(h("thead", null, tr), tb);
    const s = h("div", "tabella-scorre", t); if (titolo) s.dataset.titolo = titolo;
    return s;
  }
  const testaTipi = (primo, tipi = R.TIPI) => [primo, ...tipi.map((k) => { const s = h("span", "aria-rc-segno"); s.style.background = COLORI[R.TIPI.indexOf(k)]; return h("span", null, s, R.NOMI[k].replace("Termodinamico", "Termo\u00addinamico")); })];
  // righe del riepilogo: nome, unità, valore, decimali, tipi per cui ha senso (gli altri «—»)
  const SOLO = { ruota: ["entalpico"], passivi: PASSIVI, pdc: ["termo"], bagnati: ["piastre", "sensibile", "batteria"] };
  function righeAnno() {
    const ev = st.ris.opzioni.evaporativo.attivo, pre = st.ris.opzioni.antigelo === "preriscaldo";
    return [
      ["Inverno"],
      ["Calore recuperato", "kWh/anno", (q) => q.kwhInverno], ["Potenza massima recuperata", "kW", (q) => q.piccoInverno, 1],
      ["Efficienza stagionale calcolata", "% del calore sensibile", (q) => q.efficienza * 100, 1, SOLO.passivi], ["Ore a rischio brina", "ore/anno", (q) => q.oreBrina, 0, SOLO.passivi],
      ["Recupero perso contro la brina", "kWh/anno", (q) => q.kwhPerso, 0, SOLO.passivi], ...(pre ? [["Energia del preriscaldo", "kWh/anno", (q) => q.kwhPre, 0, SOLO.passivi]] : []),
      ["COP medio del compressore", "kWh resi per kWh elettrico", (q) => q.copInverno, 1, SOLO.pdc],
      ["Estate"],
      ["Freddo recuperato", "kWh/anno", (q) => q.kwhEstate], ["Potenza massima recuperata", "kW", (q) => q.piccoEstate, 1], ["Ore di by-pass", "ore/anno, nelle ore che chiedono freddo", (q) => q.oreBypass],
      ["Ore con umidità riportata dentro", "ore/anno, ruota in funzione", (q) => q.oreUmida, 0, SOLO.ruota], ["Le stesse, se la ruota non si fermasse mai", "ore/anno, senza by-pass", (q) => q.oreUmidaSempre, 0, SOLO.ruota],
      ["Vapore riportato dentro", "kg/anno, ruota in funzione", (q) => q.kgUmida, 0, SOLO.ruota],
      ...(ev ? [["Freddo in più dall'evaporativo", "kWh/anno, già compreso sopra", (q) => q.kwhEvap, 0, SOLO.bagnati], ["Acqua consumata", "m³/anno, con lo spurgo", (q) => q.acqua, 1, SOLO.bagnati]] : []),
      ["EER medio del compressore", "kWh resi per kWh elettrico", (q) => q.eerEstate, 1, SOLO.pdc],
      ["Elettricità in più"],
      ["Ventilatori", "kWh/anno", (q) => q.kwhVent], ["Rotore, pompa o compressore", "kWh/anno", (q) => q.kwhAus + q.kwhComp], ["Totale", "kWh/anno", (q) => q.kwhEl],
      ["Recuperato per kWh elettrico", "kWh per kWh", (q) => q.rapporto, 1],
      ["Limiti del termodinamico"],
      ["Ore fuori dai limiti della macchina", "ore/anno, spenta", (q) => q.oreFuori, 0, SOLO.pdc], ["Ore a potenza ridotta", "ore/anno, limite di potenza o dell'aria espulsa", (q) => q.oreLimitate, 0, SOLO.pdc],
    ];
  }
  const cella = (f, dec, solo, k, q, unita) => { const v = !solo || solo.includes(k) ? f(q) : NaN; return dec ? fmt(v, dec) : /^kWh\//.test(unita) ? kwh(v) : fmt(v); };
  const bolla = (n, testo, sotto) => { const b = h("b", null, n[0]); if (n[1]) b.appendChild(h("small", null, ` ${n[1]}`)); return h("div", "cifra", b, h("span", null, testo), h("small", null, sotto)); };

  function mostra() {
    const c = $("rc-risultati"), r = st.ris;
    c.innerHTML = "";
    $("rc-lato-vuoto").hidden = !!r; $("rc-lato-confronto").hidden = !r || schede.scelta !== "confronto"; $("rc-lato-convenienza").hidden = !r || schede.scelta !== "convenienza";
    if (st.errore) c.appendChild(h("p", "messaggio errore", st.errore));
    if (!r) { euro(); return; }
    if (schede.scelta === "confronto") confronto(c, r);
    euro();
  }
  function confronto(c, r) {
    const o = r.opzioni, q = r.tipi, s = A.scelta.serie();
    const migliore = PASSIVI.reduce((a, k) => (q[k].kwhTot > q[a].kwhTot ? k : a), PASSIVI[0]);
    c.appendChild(h("p", "aiuto", `${s.comune}, ${s.annoTipo ? "anno tipo (potenze massime dagli anni reali)" : `anno medio su ${fmt(r.anni, r.anni < 2 ? 1 : 0)} anni di serie`}: ${fmt(r.comune.ore)} ore di funzionamento, ${fmt(o.V)} m³/h d'aria esterna, portata media ${fmt(r.comune.portataMedia * 100)} %.`));
    const cifre = h("div", "cifre");
    cifre.append(bolla([kwh(q[migliore].kwhTot), "kWh"], "recuperati l'anno con il migliore senza compressore", `${R.NOMI[migliore].toLowerCase()}, inverno ed estate`),
      bolla([fmt(q.piastre.oreBrina), "ore"], "a rischio brina con le piastre", `sotto circa ${fmt(R.tBrina(o, "piastre"), 1)} °C esterni`),
      bolla([fmt(q.entalpico.oreUmidaSempre), "ore"], "in cui una ruota entalpica sempre in moto riporterebbe umidità", `con il by-pass ne restano ${fmt(q.entalpico.oreUmida)}`));
    c.appendChild(cifre);
    c.appendChild(h("h3", null, "Riepilogo dell'anno"));
    c.appendChild(tabella("rc-tabella-anno", testaTipi("Voce"), righeAnno().map((x) => (x.length === 1 ? x : [[x[0], x[1]], ...R.TIPI.map((k) => cella(x[2], x[3], x[4], k, q[k], x[1]))])), "Recuperatori a confronto, anno medio"));
    c.appendChild(h("p", "aiuto", "Il calore del termodinamico comprende quello del compressore: confrontalo guardando anche l'elettricità, o in euro nella scheda Convenienza. La doppia batteria e le piastre senza perdite tengono separati i due flussi d'aria; nei rotativi una piccola parte dell'aria espulsa può tornare in mandata, da valutare con attenzione negli ospedali."));
    // antigelo
    c.appendChild(h("h3", null, "Antigelo: i tre modi a confronto"));
    c.appendChild(tabella("rc-tabella-antigelo", testaTipi("Voce", PASSIVI), [
      [["Rischio di brina sotto", "°C esterni, circa"], ...PASSIVI.map((k) => fmt(R.tBrina(o, k), 1))],
      ...[["nessuno", "Calore recuperato senza fare nulla"], ["bypass", "Calore recuperato con il by-pass"], ["preriscaldo", `Calore recuperato con il preriscaldo a ${fmt(o.tPre, 1)} °C`], ["energiaPre", "Energia da dare al preriscaldo"]].map(([k, t]) => [[t, "kWh/anno"], ...PASSIVI.map((y) => kwh(q[y].antigelo[k]))]),
      [["Ore di preriscaldo", "ore/anno"], ...PASSIVI.map((y) => fmt(q[y].antigelo.orePre))],
      [["Il by-pass perde", "kWh/anno rispetto al recupero pieno"], ...PASSIVI.map((y) => kwh(q[y].antigelo.nessuno - q[y].antigelo.bypass))],
      [["Il preriscaldo perde", "kWh/anno rispetto al recupero pieno"], ...PASSIVI.map((y) => kwh(q[y].antigelo.nessuno - q[y].antigelo.preriscaldo))],
    ], "Antigelo"));
    c.appendChild(h("p", "aiuto", "«Senza fare nulla» è solo un termine di paragone: il ghiaccio chiuderebbe lo scambiatore. Il calore del preriscaldo scalda comunque l'aria, quindi non è sprecato, ma costa di più se viene da resistenze elettriche. Per il rotativo entalpico la temperatura della brina è indicativa: dipende anche dall'umidità."));
    if (PASSIVI.some((k) => q[k].oreBrinaResidua > 0 && o.antigelo === "preriscaldo")) c.appendChild(h("p", "messaggio attenzione", `Il preriscaldo a ${fmt(o.tPre, 1)} °C non basta sempre: in alcune ore serve ancora il by-pass (già contato). Alza la temperatura per evitarlo.`));
    if (o.antigelo === "nessuno" && PASSIVI.some((k) => q[k].oreBrina > 0)) c.appendChild(h("p", "messaggio attenzione", "Hai scelto «nessuna azione»: i numeri comprendono ore in cui lo scambiatore gelerebbe, quindi sono troppo ottimisti."));
    // ventilatori
    c.appendChild(h("h3", null, "Portata variabile: ventilatori di tutta l'UTA"));
    c.appendChild(tabella("rc-tabella-portata", ["Voce", "Sempre a portata piena", "Con il profilo scritto", "Differenza"], [[["Elettricità dei ventilatori", "kWh/anno"], kwh(r.comune.ventPieno), kwh(r.comune.ventProfilo), kwh(r.comune.ventProfilo - r.comune.ventPieno)]]));
    c.appendChild(h("p", "aiuto", `Pressione totale ${fmt(o.dPtot)} Pa per flusso, rendimento ${fmt(o.etaV * 100)} %, esponente ${fmt(o.esponente, 2)}. «Sempre a portata piena» vuol dire accesa ${fmt(r.comune.oreValide)} ore l'anno.`));
    // mesi
    c.appendChild(h("h3", null, "Mese per mese"));
    const sel = document.createElement("select"); R.TIPI.forEach((k) => { const x = document.createElement("option"); x.value = k; x.textContent = R.NOMI[k]; sel.appendChild(x); });
    sel.value = st.mese; sel.id = "rc-mese-tipo"; const dest = h("div");
    const dis = () => { dest.innerHTML = ""; dest.appendChild(tabella("rc-tabella-mesi", ["Mese", ...colonneMese(st.mese).map(([, n, u]) => { const f = h("span", null, n); f.appendChild(h("small", null, u)); return f; })], righeMese(st.mese).map(([m, ...v]) => [m, ...v.map((x, i) => (colonneMese(st.mese)[i][3] ? fmt(x, 1) : fmt(x)))]), `Mese per mese: ${R.NOMI[st.mese]}`)); };
    sel.addEventListener("change", () => { st.mese = sel.value; dis(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); });
    dis();
    c.append(riga(etichetta("Recuperatore", sel)), dest);
    scarica(c, "rc-report-confronto");
    c.appendChild(metodo());
    c.appendChild(h("p", "fonti", `Serie: ${s.comune}, ${s.fonte}${s.licenza && s.licenza !== "—" ? ` (${s.licenza})` : ""}. Formule dell'aria umida: ASHRAE 2017, come nelle altre pagine di Trattamento aria.`));
    graficoAnno(); graficoMesi();
  }
  const COL_MESE = [["kwhInverno", "Calore recuperato", "kWh"], ["kwhEstate", "Freddo recuperato", "kWh"], ["kwhEl", "Elettricità in più", "kWh"], ["oreBypass", "Ore di by-pass", "ore"], ["oreBrina", "Ore a rischio brina", "ore", 0, PASSIVI],
    ["kwhPre", "Energia del preriscaldo", "kWh", 0, PASSIVI, (o) => o.antigelo === "preriscaldo"], ["oreUmida", "Ore con umidità riportata", "ore", 0, SOLO.ruota], ["acqua", "Acqua", "m³", 1, SOLO.bagnati, (o) => o.evaporativo.attivo]];
  const colonneMese = (k) => COL_MESE.filter((c) => (!c[4] || c[4].includes(k)) && (!c[5] || c[5](st.ris.opzioni)));
  function righeMese(k) {
    const m = st.ris.tipi[k].mensile, c = colonneMese(k), r = MESI.map((n, i) => [n, ...c.map(([x]) => m[x][i])]);
    r.push(["anno", ...c.map(([x]) => m[x].reduce((a, b) => a + b, 0))]);
    return r;
  }
  const METODO = [
    "Per ogni ora con temperatura e umidità: sopra la T di bilancio l'edificio chiede freddo, sotto chiede caldo. D'estate il recuperatore va in by-pass se conviene l'aria esterna così com'è (T esterna fino a quella di mandata, o economizzatore attivo) o se scalderebbe l'aria.",
    "Recuperatori senza compressore: T = T esterna + εs·(T ambiente − T esterna); x = x esterna + εl·(x ambiente − x esterna), con εl solo per il rotativo entalpico. Portate uguali nei due versi, efficienza costante. L'efficienza stagionale è il calore sensibile recuperato diviso quello che servirebbe per portare l'aria alla T ambiente.",
    "Brina: rischio se l'aria espulsa in uscita scende sotto 0 °C e sotto la sua rugiada (o sotto la soglia scritta). Il by-pass riduce lo scambio quanto basta per stare al limite; il preriscaldo porta l'aria esterna alla temperatura scritta prima del recuperatore.",
    "Doppia batteria: solo calore sensibile, nessun contatto fra i flussi. Pompa: P = Q·H/η, con portata d'acqua di pari capacità termica.",
    "Termodinamico: COP = η·Tc/(Tc − Te) in kelvin, limitato al massimo scritto. D'inverno Tc = mandata + ΔT e Te = aria espulsa in uscita − ΔT; d'estate il contrario. L'uscita dell'aria espulsa si calcola dal bilancio, con la condensa del vapore. Non sono compresi sbrinamenti e funzionamento a intermittenza.",
    "Evaporativo indiretto: l'aria espulsa si avvicina al bulbo umido con l'efficacia scritta; l'acqua è quella evaporata più lo spurgo. È acceso solo nelle ore in cui riduce il carico.",
    "Elettricità: perdita di carico del recuperatore sui due flussi, 2·V·ΔP/η, solo nelle ore di recupero (nelle altre si suppone una serranda di by-pass), più rotore, pompa o compressore. Con portata ridotta si moltiplica per la quota di portata elevata all'esponente.",
    "Non ci sono apporti solari, inerzia, trafilamenti fra i flussi né regolazioni reali: è il potenziale del clima del comune con queste scelte.",
  ];
  function metodo() { const d = h("details", "aria-fc-metodo", h("summary", null, "Come è fatto il calcolo")); METODO.forEach((t) => d.appendChild(h("p", null, t))); return d; }

  // ------------------------------------------------------------------ grafici (gli stessi, con i colori di stampa, nel PDF)
  const NS = "http://www.w3.org/2000/svg";
  function el(tag, attr, padre) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attr)) if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v);
    if (padre) padre.appendChild(e);
    return e;
  }
  const PAGINA = { colori: COLORI, linea: "var(--linea)", testo: "var(--tenue)", estate: "var(--serie-2)", inverno: "var(--serie-1)", elettrico: "var(--serie-3)" };
  const STAMPA = { colori: COLORI_PDF, linea: "#dddae0", testo: "#444444", estate: "#1f6fb4", inverno: "#c43c12", elettrico: "#a87800" };
  const scritta = (svg, x, y, t, c, ancora = "middle") => { const e = el("text", { x, y, fill: c.testo, "font-size": 12, "font-family": "inherit", "text-anchor": ancora }, svg); e.textContent = t; if (c === STAMPA) e.setAttribute("font-family", "DejaVu Sans"); return e; };
  function asse(svg, c, [sx, su, dx, gi], min, max, unita) {
    const giro = (v) => { const p = 10 ** Math.floor(Math.log10(v)); return [1, 2, 2.5, 5, 10].map((q) => q * p).find((q) => q >= v); };
    const passo = giro(Math.max(1e-6, (max - min) / 5)), lo = Math.floor(min / passo) * passo, hi = Math.max(lo + passo, Math.ceil(max / passo) * passo);
    const Y = (v) => su + (gi - su) * (1 - (v - lo) / (hi - lo));
    for (let v = lo; v <= hi + passo / 1e3; v += passo) { el("line", { x1: sx, x2: dx, y1: Y(v), y2: Y(v), stroke: c.linea, "stroke-width": Math.abs(v) < passo / 1e3 && lo < 0 ? 2 : 1 }, svg); scritta(svg, sx - 6, Y(v) + 4, fmt(v, passo < 1 ? 1 : 0), c, "end"); }
    scritta(svg, 2, 11, unita, c, "start");
    return Y;
  }
  const misura = (m, dest, H) => [Math.max(300, (m && m.larghezza) || dest.clientWidth || 600), m && m.riquadro ? m.altezza : H];
  function svgAnno(dest, m, c = PAGINA) {
    const [W, H] = misura(m, dest, 250), q = st.ris.tipi, svg = el("svg", { xmlns: NS, viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": "Calore e freddo recuperati ed elettricità in più per tipo di recuperatore" }, dest);
    if (c === PAGINA) { svg.removeAttribute("width"); svg.removeAttribute("height"); }
    const area = [58, 20, W - 6, H - 40], serie = [["kwhInverno", "calore recuperato", c.inverno], ["kwhEstate", "freddo recuperato", c.estate], ["kwhEl", "elettricità in più", c.elettrico]];
    const Y = asse(svg, c, area, 0, Math.max(1, ...R.TIPI.flatMap((k) => serie.map(([s]) => q[k][s]))), "kWh/anno"), L = (area[2] - area[0]) / 5, w = L * .24;
    const punti = R.TIPI.map((k, i) => {
      const x = area[0] + L * (i + .5), el3 = serie.map(([s, , col], j) => el("rect", { x: x + (j - 1.5) * w, y: Y(q[k][s]), width: w - 2, height: Math.max(0, Y(0) - Y(q[k][s])), rx: 2, fill: col }, svg));
      const [a, b] = R.NOMI[k].split(" "); scritta(svg, x, H - 22, W < 420 ? `${a.slice(0, 7)}${a.length > 7 ? "." : ""}` : a, c); if (b) scritta(svg, x, H - 8, W < 420 ? `${b.slice(0, 6)}.` : b, c);
      return { x, titolo: R.NOMI[k], elementi: el3, righe: serie.map(([s, n, col]) => [col, `${n}: ${kwh(q[k][s])} kWh`]) };
    });
    return { svg, punti, area, voci: serie.map(([, n, col]) => [col, n, ""]) };
  }
  function svgMesi(dest, m, c = PAGINA, chiave = $("rc-grandezza").value) {
    const [W, H] = misura(m, dest, 250), q = st.ris.tipi, ore = chiave.startsWith("ore"), tipi = chiave === "oreBrina" ? PASSIVI : R.TIPI, unita = ore ? "ore" : "kWh";
    const nome = $("rc-grandezza").querySelector(`[value="${chiave}"]`).textContent;
    const svg = el("svg", { xmlns: NS, viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "aria-label": `${nome}, mese per mese` }, dest);
    if (c === PAGINA) { svg.removeAttribute("width"); svg.removeAttribute("height"); }
    const area = [58, 20, W - 6, H - 24], Y = asse(svg, c, area, 0, Math.max(1, ...tipi.flatMap((k) => q[k].mensile[chiave])), `${unita} al mese`), L = (area[2] - area[0]) / 12, X = (i) => area[0] + L * (i + .5);
    tipi.forEach((k) => { const j = R.TIPI.indexOf(k); el("path", { d: q[k].mensile[chiave].map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(""), fill: "none", stroke: c.colori[j], "stroke-width": 2.2, "stroke-linejoin": "round", ...(TRATTI[j] ? { "stroke-dasharray": TRATTI[j] } : {}) }, svg); });
    MESI.forEach((n, i) => scritta(svg, X(i), H - 7, W < 420 ? n[0] : n, c));
    const punti = MESI.map((n, i) => ({ x: X(i), titolo: n, segni: tipi.map((k) => [X(i), Y(q[k].mensile[chiave][i]), c.colori[R.TIPI.indexOf(k)]]), righe: tipi.map((k) => [c.colori[R.TIPI.indexOf(k)], `${R.NOMI[k]}: ${fmt(q[k].mensile[chiave][i])} ${unita}`]) }));
    return { svg, punti, area, voci: tipi.map((k) => [c.colori[R.TIPI.indexOf(k)], R.NOMI[k], TRATTI[R.TIPI.indexOf(k)]]) };
  }
  function legenda(dest, voci) {
    dest.appendChild(h("div", "aria-rc-legenda", ...voci.map(([c, n, t]) => { const s = el("svg", { viewBox: "0 0 22 10", style: "display:inline-block;width:22px;height:10px;vertical-align:middle", "aria-hidden": "true" }); el("line", { x1: 0, x2: 22, y1: 5, y2: 5, stroke: c, "stroke-width": t === "" ? 6 : 2.5, ...(t ? { "stroke-dasharray": t } : {}) }, s); return h("span", null, s, ` ${n}`); })));
  }
  function grafico(box, titolo, f, guida) { G.registra($(box), (dest, m) => { const r = f(dest, m); G.osserva(r.svg, r.punti, { area: r.area, guida }); if (r.voci.length) legenda(dest, r.voci); }, { titolo, adatta: true }); }
  const graficoAnno = () => grafico("rc-grafico-anno", "Energia recuperata ed elettricità, anno medio", svgAnno, false);
  const graficoMesi = () => grafico("rc-grafico-mesi", "Recuperatori, mese per mese", svgMesi, true);
  $("rc-grandezza").addEventListener("change", () => { if (st.ris) graficoMesi(); });

  // ------------------------------------------------------------------ Regolamento (UE) 1253/2014
  suCampo = (k) => { if (k === "ev") mostraEvap(); if (k === "V") st.vToccata = campi.V.inp.value.trim() !== ""; programma(); };
  const siNo = [["", "non so"], ["si", "sì"], ["no", "no"]], triplo = (k) => ({ si: true, no: false }[val(k)] ?? null);
  (function costruisci() {
    const b = $("rc-regolamento"), eta = etichetta("Efficienza termica certificata [%]", numero("reg_eta", null, { max: 100, dec: 1, scala: 100 }));
    eta.firstChild.append(" ", html("span", null, '<a href="faq.html#efficienza-recuperatore">Perché?</a>'));
    b.append(h("p", "aiuto", "Controlla un'unità alla volta con i dati dichiarati dal costruttore. L'efficienza certificata si misura in laboratorio (aria asciutta, portate uguali, 20 K di differenza fra dentro e fuori): non è quella scritta al passo 2 né quella stagionale calcolata al passo 3."),
      riga(etichetta("Recuperatore", scelta("reg_tipo", R.TIPI.map((k) => [k, R.NOMI[k]]), "piastre")), etichetta("Immessa sul mercato", scelta("reg_anno", [["2018", "dal 2018"], ["2016", "nel 2016 o nel 2017"], ["2015", "prima del 2016"]], "2018")),
        etichetta("Unità", scelta("reg_dir", [["bi", "bidirezionale (mandata e ripresa)"], ["uni", "unidirezionale (un solo flusso)"]], "bi")), etichetta("Portata dichiarata [m³/h]", numero("reg_V", null, { min: 1, max: 1e6, dec: 0 })),
        etichetta("Dichiarata solo per abitazioni", scelta("reg_res", [["no", "no"], ["si", "sì"]], "no"))),
      riga(eta, etichetta("By-pass termico", scelta("reg_by", siNo, "")), etichetta("Variatore, o almeno 3 velocità", scelta("reg_vel", siNo, "")), etichetta("SEC, clima medio [kWh/(m²·anno)]", numero("reg_sec", null, { min: -100, max: 100, dec: 1 }))),
      riga(etichetta("Perdita interna, mandata [Pa]", numero("reg_dpi", null, { max: 5000, dec: 0 })), etichetta("Rendimento ventilatore, mandata [%]", numero("reg_ei", null, { min: 1, max: 100, dec: 1, scala: 100 })),
        etichetta("Perdita interna, ripresa [Pa]", numero("reg_dpe", null, { max: 5000, dec: 0 })), etichetta("Rendimento ventilatore, ripresa [%]", numero("reg_ee", null, { min: 1, max: 100, dec: 1, scala: 100 })),
        etichetta("Filtri di riferimento", scelta("reg_filtri", [["completi", "ci sono tutti e due"], ["medio", "manca il medio (ripresa)"], ["fine", "manca il fine (mandata)"], ["entrambi", "mancano tutti e due"]], "completi"))),
      Object.assign(h("div"), { id: "rc-reg-esito" }),
      html("p", "aiuto", "Perdita interna = solo involucro, recuperatore e filtri di riferimento; rendimento statico con motore e azionamento. Campo di applicazione: unità <b>residenziali</b> fino a 250 m³/h, o fino a 1.000 m³/h se dichiarate solo per abitazioni (allegato II); "
        + "<b>non residenziali</b> le altre (allegato III). Efficienza minima, by-pass e SFPint delle bidirezionali; per le unidirezionali solo velocità e SFPint con filtro. Esclusi, fra gli altri, le unità con pompa di calore per il recupero e quelle sotto 30 W per flusso. "
        + "Non si controllano l'avviso di filtro sporco, il rumore delle unità residenziali e il rendimento dei ventilatori delle unidirezionali. Vale quando l'unità è messa in vendita: non obbliga a cambiare quelle già installate."),
      html("p", "fonti", 'Fonte: <a href="https://eur-lex.europa.eu/eli/reg/2014/1253/oj/ita">Regolamento (UE) n. 1253/2014</a>, testo consolidato al 30 luglio 2020, letto il 30/12/2026: a quella data era in vigore. La revisione è in preparazione (<a href="https://energy-efficient-products.ec.europa.eu/ecodesignenergy-labelling-review-ventilation-units_en">studio della Commissione</a>): i limiti possono cambiare.'));
  })();
  const ESITI = { ok: "rispettato", no: "non rispettato", dati: "dato mancante" };
  function regolamento() {
    const c = $("rc-reg-esito"), V = val("reg_V"), resid = V !== null && (V <= 250 || (V <= 1000 && val("reg_res") === "si")), uni = val("reg_dir") === "uni";
    const mostraCampo = (k, si) => { campi[k].inp.closest("label").hidden = !si; };
    mostraCampo("reg_sec", resid); mostraCampo("reg_eta", !resid && !uni); mostraCampo("reg_by", !uni); mostraCampo("reg_res", V !== null && V > 250 && V <= 1000);
    ["reg_dpi", "reg_ei"].forEach((k) => mostraCampo(k, !resid)); ["reg_dpe", "reg_ee", "reg_filtri"].forEach((k) => mostraCampo(k, !resid && !uni));
    st.reg = R.regolamento({ anno: Number(val("reg_anno")), portata: V, soloResidenziale: val("reg_res") === "si", direzione: val("reg_dir"), tipo: val("reg_tipo"), eta: val("reg_eta"), bypass: triplo("reg_by"), velocita: triplo("reg_vel"),
      dpImm: val("reg_dpi"), dpEst: val("reg_dpe"), etaImm: val("reg_ei"), etaEst: val("reg_ee"), filtri: val("reg_filtri"), sec: val("reg_sec") });
    c.innerHTML = "";
    const r = st.reg, toccato = Object.entries(campi).some(([k, x]) => k.startsWith("reg_") && x.testo() !== x.predefinito);
    if (!r.righe.length) { c.appendChild(h("p", r.esito === "fuori" ? "messaggio" : "aiuto", r.esito === "fuori" ? `Non si applica. ${r.motivo}` : r.motivo)); return; }
    if (toccato) c.appendChild(h("p", `messaggio ${r.esito === "ok" ? "successo" : r.esito === "no" ? "errore" : ""}`, `Unità ${r.campo}: ${r.esito === "ok" ? "i requisiti controllati sono rispettati." : r.esito === "no" ? "almeno un requisito non è rispettato." : "mancano dei dati per dare un esito completo."}`));
    c.appendChild(tabella("rc-tabella-reg", ["Requisito", "Valore", "Limite", "Esito"], r.righe.map((x) => [[x.voce, x.norma], typeof x.valore === "number" ? fmt(x.valore, x.decimali) : x.valore || "—", typeof x.limite === "number" ? `${x.verso === "min" ? "almeno" : "al più"} ${fmt(x.limite, x.decimali)}` : x.limite || "—", h("span", `aria-rc-esito ${x.esito}`, ESITI[x.esito])])));
  }

  // ------------------------------------------------------------------ Convenienza
  (function costruisci() {
    const b = $("rc-prezzi"), t = h("table", "aria-rc-tipi"), tb = h("tbody"), listini = h("div"); listini.id = "rc-listini"; listini.hidden = true;
    t.appendChild(h("thead", null, h("tr", null, ...["Recuperatore", "Investimento [€]", "Manutenzione [€/anno]"].map((x) => h("th", null, x)))));
    R.TIPI.forEach((k, i) => { const s = h("span", "aria-rc-segno"); s.style.background = COLORI[i]; tb.appendChild(h("tr", "largo", h("th", null, s, R.NOMI[k]), h("td", null, numero(`eu_i_${k}`, null, { max: 1e8, dec: 0, nome: `${R.NOMI[k]}: investimento, €` })), h("td", null, numero(`eu_m_${k}`, null, { max: 1e7, dec: 0, nome: `${R.NOMI[k]}: manutenzione, €/anno` })))); });
    t.appendChild(tb);
    b.append(h("p", "aiuto", "I prezzi li scrivi tu. Usa il costo pieno di un kWh in più in bolletta, con trasporto e oneri."), listini,
      riga(etichetta("Elettricità [€/kWh]", numero("eu_ele", null, { max: 5, dec: 4 })), etichetta("Il caldo viene da", scelta("eu_gen", [["gas", "caldaia a gas"], ["pdc", "pompa di calore"], ["altro", "teleriscaldamento o altro"]], "gas")),
        etichetta("Gas [€/Sm³]", numero("eu_gas", null, { max: 20, dec: 4 })), etichetta("Rendimento medio della caldaia [%]", numero("eu_rend", 0.9, { min: 10, max: 115, dec: 1, scala: 100 })), etichetta("COP medio", numero("eu_cop", 3, { min: 1, max: 10, dec: 2 })),
        etichetta("Calore [€/kWh]", numero("eu_calore", null, { max: 5, dec: 4 })), etichetta("EER medio del gruppo frigo", numero("eu_eer", 3, { min: 1, max: 15, dec: 2 })),
        etichetta("Preriscaldo con", scelta("eu_pre", [["stesso", "lo stesso generatore"], ["resistenza", "resistenze elettriche"]], "stesso")), etichetta("Acqua [€/m³]", numero("eu_acqua", null, { max: 100, dec: 2 }))),
      h("div", "tabella-scorre", t),
      riga(etichetta("Tasso reale [%]", numero("eu_tasso", 0.06, { max: 30, dec: 2, scala: 100 })), etichetta("Durata [anni]", numero("eu_anni", 15, { min: 1, max: 40, dec: 0 }))),
      h("p", "aiuto", "Rendimento 90 %, COP 3, EER 3, tasso 6 % e 15 anni sono valori di partenza: cambiali con i tuoi. Investimento = spesa in più rispetto a non mettere il recuperatore, con canali, regolazione e montaggio; nel rifacimento di un'UTA togli il risparmio su caldaia e gruppo frigo più piccoli. Il tasso è reale, cioè senza inflazione: i prezzi restano quelli di oggi. Il rendimento della caldaia è sul potere calorifico inferiore (9,525 kWh/Sm³, il valore di ISPRA)."));
  })();
  const PCI = 9.525;
  const TITOLI = { eu_ele: "il prezzo dell'elettricità", eu_gas: "il prezzo del gas", eu_calore: "il prezzo del calore", eu_acqua: "il prezzo dell'acqua" };
  function euro() {
    const gen = val("eu_gen"), o = st.ris && st.ris.opzioni, c = $("rc-euro");
    const vis = (k, si) => { campi[k].inp.closest("label").hidden = !si; };
    vis("eu_gas", gen === "gas"); vis("eu_rend", gen === "gas"); vis("eu_cop", gen === "pdc"); vis("eu_calore", gen === "altro"); vis("eu_acqua", !!(o && o.evaporativo.attivo)); vis("eu_pre", !!(o && o.antigelo === "preriscaldo"));
    c.innerHTML = ""; st.euro = null; $("rc-grafico-euro").innerHTML = "";
    if (st.errore) { c.appendChild(h("p", "messaggio errore", `Scheda Confronto. ${st.errore}`)); return; }
    if (!st.ris) return;
    if (sbagliati((k) => k.startsWith("eu_")).length) { c.appendChild(h("p", "messaggio errore", "Un valore scritto non va bene (campo in rosso): correggilo per vedere i risultati.")); return; }
    const ele = val("eu_ele"), diviso = (a, b) => (a === null || !b ? null : a / b), q = st.ris.tipi;
    const caldo = gen === "gas" ? diviso(val("eu_gas"), PCI * val("eu_rend")) : gen === "pdc" ? diviso(ele, val("eu_cop")) : val("eu_calore");
    const freddo = diviso(ele, val("eu_eer"));
    const e = {};
    for (const k of R.TIPI) e[k] = R.economia(q[k], { caldo, freddo, elettricita: ele, acqua: val("eu_acqua"), preriscaldo: o.antigelo === "preriscaldo" && val("eu_pre") === "resistenza" ? ele : null, manutenzione: val(`eu_m_${k}`), investimento: val(`eu_i_${k}`), tasso: val("eu_tasso"), anni: val("eu_anni") });
    const manca = [ele === null && "eu_ele", gen === "gas" && val("eu_gas") === null && "eu_gas", gen === "altro" && val("eu_calore") === null && "eu_calore", o.evaporativo.attivo && val("eu_acqua") === null && "eu_acqua"].filter(Boolean);
    if (manca.length) c.appendChild(h("p", "messaggio attenzione", `Per vedere gli euro scrivi ${manca.map((k) => TITOLI[k]).join(" e ")}.`));
    st.euro = { e, caldo, freddo, ele, gen };
    if (schede.scelta !== "convenienza") return;                  // i conti servono anche ai file del Confronto
    const eur = (v) => (v === null ? "—" : fmt(v)), I = (k) => val(`eu_i_${k}`);
    if (caldo !== null && freddo !== null) c.appendChild(h("p", "aiuto", `Un kWh di caldo utile costa ${fmt(caldo, 3)} €, uno di freddo ${fmt(freddo, 3)} €.`));
    c.appendChild(tabella("rc-tabella-euro", testaTipi("Voce"), [
      [["Risparmio di calore", "€/anno"], ...R.TIPI.map((k) => eur(e[k].caldo))], [["Risparmio di freddo", "€/anno"], ...R.TIPI.map((k) => eur(e[k].freddo))], [["Elettricità in più", "€/anno"], ...R.TIPI.map((k) => eur(e[k].elettricita === null ? null : -e[k].elettricita))],
      ...(o.evaporativo.attivo ? [[["Acqua", "€/anno"], ...R.TIPI.map((k) => eur(e[k].acqua === null ? null : -e[k].acqua))]] : []), ...(o.antigelo === "preriscaldo" ? [[["Costo in più del preriscaldo", "€/anno"], ...R.TIPI.map((k) => eur(e[k].preriscaldo === null ? null : -e[k].preriscaldo))]] : []),
      [["Manutenzione", "€/anno"], ...R.TIPI.map((k) => (val(`eu_m_${k}`) === null ? "—" : eur(-e[k].manutenzione)))], [["Risparmio netto", "€/anno"], ...R.TIPI.map((k) => h("b", null, eur(e[k].netto)))],
      [["Rientro semplice", "anni"], ...R.TIPI.map((k) => (e[k].rientro !== null ? fmt(e[k].rientro, 1) : I(k) !== null && e[k].netto !== null && e[k].netto <= 0 ? "non rientra" : "—"))],
      [["VAN", `€, ${fmt(val("eu_anni"))} anni al ${fmt(val("eu_tasso") * 100, 2)} %`], ...R.TIPI.map((k) => eur(e[k].van))]], "Convenienza dei recuperatori"));
    if (!manca.length && R.TIPI.some((k) => I(k) === null)) c.appendChild(h("p", "aiuto", "Rientro e VAN compaiono dove hai scritto l'investimento."));
    if (R.TIPI.some((k) => val(`eu_m_${k}`) === null)) c.appendChild(h("p", "aiuto", "La manutenzione non scritta conta zero."));
    c.appendChild(h("p", "aiuto", "Il confronto è con un'UTA uguale ma senza recuperatore. Non ci sono incentivi, tasse né variazioni dei prezzi negli anni. È una stima per confrontare le soluzioni, non un preventivo."));
    if (!manca.length) grafico("rc-grafico-euro", "Risparmio netto all'anno", (dest, m) => {
      const [W, H] = misura(m, dest, 240), v = R.TIPI.map((k) => e[k].netto), area = [58, 20, W - 6, H - 40], svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Risparmio netto all'anno per tipo di recuperatore" }, dest);
      const Y = asse(svg, PAGINA, area, Math.min(0, ...v), Math.max(1, ...v), "€/anno"), L = (area[2] - area[0]) / 5;
      return { svg, area, voci: [], punti: R.TIPI.map((k, i) => { const x = area[0] + L * (i + .5), a = Y(Math.max(0, v[i])), z = Y(Math.min(0, v[i])), b = el("rect", { x: x - L * .3, y: a, width: L * .6, height: Math.max(1, z - a), rx: 2, fill: COLORI[i] }, svg);
        const [n1, n2] = R.NOMI[k].split(" "); scritta(svg, x, H - 22, W < 420 ? `${n1.slice(0, 7)}${n1.length > 7 ? "." : ""}` : n1, PAGINA); if (n2) scritta(svg, x, H - 8, W < 420 ? `${n2.slice(0, 6)}.` : n2, PAGINA);
        return { x, titolo: R.NOMI[k], elementi: [b], righe: [[COLORI[i], `${fmt(v[i])} € all'anno`]] }; }) };
    }, false);
    scarica(c, "rc-report-euro");
  }

  // «Riempi dai listini»: il modulo è della Cogenerazione; se il sito non lo ha, il pulsante non compare
  function caricaListini() {
    if (st.listini) return;
    st.listini = "attesa";
    const io = document.querySelector('script[src^="aria_recuperatori.js"]'), s = document.createElement("script");
    s.src = `chp_listini.js${io ? io.getAttribute("src").replace(/^[^?]*/, "") : ""}`;
    s.onload = () => { if (window.EUGENIO_CHP_LISTINI) { st.listini = "si"; mostraListini(); } };
    document.head.appendChild(s);
  }
  function mostraListini() {
    const c = $("rc-listini"), b = h("button", "bottone secondario", "Riempi dai listini"), ente = document.createElement("select"), sel = h("div"), msg = h("p", "aiuto");
    b.type = "button"; b.id = "rc-riempi"; msg.setAttribute("role", "status");
    [["ente pubblico", "ente pubblico"], ["altro", "altro soggetto"]].forEach(([v, t]) => { const o = document.createElement("option"); o.value = v; o.textContent = t; ente.appendChild(o); });
    ente.id = "rc-ente";
    b.addEventListener("click", async () => {
      msg.className = "aiuto"; msg.textContent = "Leggo i listini…"; sel.innerHTML = ""; b.disabled = true;
      try { proponi(await window.EUGENIO_CHP_LISTINI.proposte({ regione: String(A.scelta.stato().regione || ""), provincia: A.scelta.stato().prov || "", tipoSoggetto: ente.value }), sel, msg); }
      catch (e) { msg.className = "messaggio attenzione"; msg.textContent = e.message; } finally { b.disabled = false; }
    });
    c.append(riga(etichetta("Chi paga", ente), b), sel, msg); c.hidden = false;
  }
  function proponi(voci, sel, msg) {
    const F = st.ris ? st.ris.comune.fasce : [55 / 168, 41 / 168, 72 / 168], gruppi = {};
    for (const [campo, nome, tipo] of [["PrezzoAcqF", "eu_ele", "Elettricità"], ["PGcald", "eu_gas", "Gas"]]) {
      const m = new Map();
      voci.filter((v) => v.campo === campo).forEach((v) => { if (!m.has(v.offerta)) m.set(v.offerta, []); m.get(v.offerta).push(v); });
      const off = [...m.values()].filter((g) => g.every((v) => v.valore !== null) && (campo !== "PrezzoAcqF" || g.length === 3));
      if (off.length) gruppi[nome] = { tipo, off };
    }
    // elettricità: media delle tre fasce pesata sulle ore in cui l'UTA è accesa
    const prezzo = (k, g) => (k === "eu_ele" ? g.reduce((a, v) => a + v.valore * F[v.indice], 0) : g[0].valore);
    const note = {}, scrivi = () => { msg.className = "aiuto"; msg.textContent = Object.values(note).join(" ") || "Nei listini non c'è un prezzo finito per la tua zona: scrivilo a mano."; };
    for (const [k, { tipo, off }] of Object.entries(gruppi)) {
      const s = document.createElement("select"), usa = (g) => { campi[k].imposta(scritto(prezzo(k, g), 4)); note[k] = `${tipo}: ${g[0].fonte}, ${g[0].data}. ${g[0].nota}`; scrivi(); };
      off.forEach((g, i) => { const o = document.createElement("option"); o.value = i; o.textContent = `${g[0].titolo} (${fmt(prezzo(k, g), 4)} ${g[0].unita})`; s.appendChild(o); });
      s.value = String(Math.max(0, off.findIndex((g) => g[0].predefinita))); s.addEventListener("change", () => usa(off[+s.value]));
      sel.appendChild(etichetta(`${tipo}: listino`, s)); usa(off[+s.value]);
    }
    scrivi();
  }

  // ------------------------------------------------------------------ Excel, ODS, PDF e CSV
  function scarica(c, id) {
    c.appendChild(h("h3", null, "Scarica"));
    const d = h("div"); d.id = id; c.appendChild(d);
    A.report(d, documento);
    const b = h("button", "bottone secondario", "Mese per mese (CSV)"); b.type = "button"; b.id = `${id}-csv`; b.addEventListener("click", csv);
    d.querySelector(".scarica").appendChild(b);
    c.appendChild(h("p", "aiuto", "Excel e ODS hanno il riepilogo dell'anno e un foglio di mesi per ogni recuperatore; il PDF aggiunge i grafici."));
  }
  function csv() {
    const n = (v) => (Number.isFinite(v) ? String(Math.round(v * 100) / 100).replace(".", ",") : ""), righe = [["recuperatore", "mese", ...COL_MESE.map(([, t, u]) => `${t} (${u})`)].join(";")], s = A.scelta.serie(), o = st.ris.opzioni;
    for (const k of R.TIPI) { const m = st.ris.tipi[k].mensile; for (let i = 0; i <= 12; i++) righe.push([R.NOMI[k], MESI[i] || "anno", ...COL_MESE.map(([x]) => n(i < 12 ? m[x][i] : m[x].reduce((a, b) => a + b, 0)))].join(";")); }
    righe.push("", ...(s.sintetica ? ["Dati sintetici di prova, non reali"] : []), `Comune;${s.comune} (${s.istat})`, ...ipotesi(o).map((v) => `${v.chiave};${typeof v.valore === "number" ? n(v.valore) : v.valore};${v.unita || ""}`), `Serie;${s.fonte}`, "Avvertenza;Stima con un modello semplice, non simulazione dell'edificio",
      "Licenza;CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/deed.it)", "Fonte;EuGEnio – eugenio.statocritico.it");
    A.scaricaTesto(`eugenio_recuperatori_mesi_${s.istat}.csv`, righe);
  }
  function profiloTesto(v) {
    const out = []; let i = 0;
    while (i < 24) { let j = i; while (j < 24 && v[j] === v[i]) j++; out.push(`${i}–${j}: ${fmt(v[i] * 100)} %`); i = j; }
    return out.join("; ");
  }
  function ipotesi(o) {
    const v = (chiave, valore, unita, decimali) => ({ chiave, valore, ...(unita ? { unita } : {}), ...(decimali === undefined ? {} : { decimali }) }), T = o.tipi, t = T.termo;
    return [v("Aria esterna nel recuperatore", o.V, "m³/h", 0), v("Ambiente d'estate", `${fmt(o.estate.t, 1)} °C, ${fmt(o.estate.ur)} %`), v("Ambiente d'inverno", `${fmt(o.inverno.t, 1)} °C, ${fmt(o.inverno.ur)} %`), v("T di bilancio", o.tBilancio, "°C", 1),
      v("Economizzatore", `${o.economizzatore}, mandata ${fmt(o.tMandata, 1)} °C`), ...PASSIVI.map((k) => v(R.NOMI[k], `efficienza ${fmt(T[k].epsS * 100, 1)} %${k === "entalpico" ? `, latente ${fmt(T[k].epsL * 100, 1)} %` : ""}, ${fmt(T[k].dP)} Pa per lato${T[k].ausiliari ? `, rotore ${fmt(T[k].ausiliari, 2)} kW` : ""}`)),
      v("Pompa della doppia batteria", st.ris.pompa.kW * 1000, "W", 0), v(R.NOMI.termo, `${t.modo === "curva" ? "COP dalla curva scritta" : `COP da Carnot, rendimento ${fmt(t.rendimento * 100)} %, massimo ${fmt(t.copMax, 1)}`}; mandata ${fmt(t.tInverno, 1)} °C d'inverno e ${fmt(t.tEstate, 1)} °C d'estate; T esterna da ${fmt(t.estMin, 1)} a ${fmt(t.estMax, 1)} °C${t.kWmax ? `; al più ${fmt(t.kWmax, 1)} kW` : ""}`),
      v("Antigelo", { bypass: "by-pass parziale", preriscaldo: `preriscaldo a ${fmt(o.tPre, 1)} °C`, nessuno: "nessuna azione" }[o.antigelo]), v("Regola della brina", o.regolaBrina === "soglia" ? `T esterna sotto ${fmt(o.tSoglia, 1)} °C` : "espulsione sotto 0 °C e sotto la rugiada"),
      v("Evaporativo indiretto", o.evaporativo.attivo ? `efficacia ${fmt(o.evaporativo.eta * 100)} %, spurgo ${fmt(o.evaporativo.spurgo * 100)} %` : "no"), v("Rendimento dei ventilatori", o.etaV * 100, "%", 0), v("Portata lun–ven", profiloTesto(o.profilo.feriali)), v("Portata sab–dom", profiloTesto(o.profilo.festivi)), v("Esponente potenza/portata", o.esponente, "", 2)];
  }
  function figura(f, didascalia, ...resto) {
    const d = document.createElement("div"), r = f(d, { larghezza: 760, altezza: 290, riquadro: true }, STAMPA, ...resto);
    // legenda dentro l'immagine
    let x = 58; r.svg.setAttribute("viewBox", "0 0 760 316"); r.svg.setAttribute("height", 316);
    el("rect", { x: 0, y: 0, width: 760, height: 316, fill: "#ffffff" }); r.svg.insertBefore(el("rect", { x: 0, y: 0, width: 760, height: 316, fill: "#ffffff" }), r.svg.firstChild);
    for (const [c, n, t] of r.voci) { el("line", { x1: x, x2: x + 22, y1: 304, y2: 304, stroke: c, "stroke-width": t === "" ? 5 : 2.5, ...(t ? { "stroke-dasharray": t } : {}) }, r.svg); scritta(r.svg, x + 27, 308, n, STAMPA, "start"); x += 42 + n.length * 6.7; }
    const b = new TextEncoder().encode(new XMLSerializer().serializeToString(r.svg)); let s = ""; b.forEach((q) => { s += String.fromCharCode(q); });
    return { tipo: "immagine", formato: "svg", dati: btoa(s), didascalia, larghezza_cm: 17 };
  }
  function documento(formato) {
    const r = st.ris; if (!r) return null;
    const s = A.scelta.serie(), o = r.opzioni, q = r.tipi, pdf = formato === "pdf", z = (v) => (Number.isFinite(v) ? v : null), nomi = R.TIPI.map((k) => R.NOMI[k]);
    // nel PDF numeri già scritti con i loro decimali: le righe hanno unità diverse
    const n = (v, d) => (pdf ? fmt(v, d) : z(v)), tab = (titolo, intestazioni, righe, decimali, larghezze) => ({ tipo: "tabella", titolo, intestazioni, righe, decimali, ...(larghezze ? { larghezze } : {}) });
    const cinque = [null, null, 1, 1, 1, 1, 1], larghe = [30, 17, 11, 11, 11, 11, 13]; let sezione = "";
    const anno = righeAnno().flatMap((x) => { if (x.length === 1) { sezione = x[0]; return []; } return [[`${sezione}: ${/^[A-Z]{2}/.test(x[0]) ? x[0] : x[0][0].toLowerCase() + x[0].slice(1)}`, x[1], ...R.TIPI.map((k) => n(!x[4] || x[4].includes(k) ? x[2](q[k]) : NaN, x[3] || 0))]]; });
    const sez = [
      { titolo: "Dati e ipotesi", blocchi: [...A.avvisoProva(), { tipo: "chiave_valore", voci: [...A.datiSerie(), { chiave: "Ore di funzionamento all'anno", valore: r.comune.ore, unita: "ore", decimali: 0 }, ...ipotesi(o)] }] },
      { titolo: "Riepilogo dell'anno medio", blocchi: [tab("Riepilogo dell'anno", ["Voce", "Unità", ...nomi], anno, cinque, larghe), ...(pdf ? [figura(svgAnno, "Energia recuperata ed elettricità in più, anno medio"), figura(svgMesi, "Calore recuperato, mese per mese", "kwhInverno"), figura(svgMesi, "Freddo recuperato, mese per mese", "kwhEstate")] : [])] },
      { titolo: "Antigelo", blocchi: [tab("Antigelo", ["Voce", "Unità", ...PASSIVI.map((k) => R.NOMI[k])], [["Recupero senza fare nulla", "nessuno"], ["Recupero con il by-pass", "bypass"], [`Recupero con il preriscaldo a ${fmt(o.tPre, 1)} °C`, "preriscaldo"], ["Energia del preriscaldo", "energiaPre"], ["Ore di preriscaldo", "orePre"]]
        .map(([t, k]) => [t, k === "orePre" ? "ore/anno" : "kWh/anno", ...PASSIVI.map((y) => n(q[y].antigelo[k], 0))]), [null, null, 0, 0, 0, 0])] },
      { titolo: "Ventilatori di tutta l'UTA", blocchi: [{ tipo: "chiave_valore", voci: [{ chiave: "Sempre a portata piena", valore: r.comune.ventPieno, unita: "kWh/anno", decimali: 0 }, { chiave: "Con il profilo scritto", valore: r.comune.ventProfilo, unita: "kWh/anno", decimali: 0 }] }] },
      { titolo: "Mese per mese", blocchi: R.TIPI.map((k) => tab(`Mesi ${R.NOMI[k]}`, ["Mese", ...colonneMese(k).map(([, t, u]) => `${t} (${u})`)], righeMese(k).map((x) => x.map((v) => (typeof v === "number" ? z(v) : v))), [null, ...colonneMese(k).map((c) => c[3] || 0)])) },
    ];
    if (st.euro && st.euro.e.piastre.netto !== null) {
      const e = st.euro.e, cv = (chiave, valore, unita, decimali) => ({ chiave, valore, unita, decimali });
      sez.push({ titolo: "Convenienza", blocchi: [{ tipo: "chiave_valore", voci: [cv("Elettricità", st.euro.ele, "€/kWh", 4), cv("Caldo utile", st.euro.caldo, "€/kWh", 4), cv("Freddo utile", st.euro.freddo, "€/kWh", 4), cv("Tasso reale", val("eu_tasso") * 100, "%", 2), cv("Durata", val("eu_anni"), "anni", 0)] },
        tab("Convenienza", ["Voce", "Unità", ...nomi], [["Investimento", "€", (k) => val(`eu_i_${k}`)], ["Risparmio di calore", "€/anno", (k) => e[k].caldo], ["Risparmio di freddo", "€/anno", (k) => e[k].freddo], ["Elettricità in più", "€/anno", (k) => -e[k].elettricita],
          ["Acqua e preriscaldo", "€/anno", (k) => -e[k].acqua - e[k].preriscaldo], ["Manutenzione", "€/anno", (k) => -e[k].manutenzione], ["Risparmio netto", "€/anno", (k) => e[k].netto], ["Rientro semplice", "anni", (k) => e[k].rientro, 1], ["VAN", "€", (k) => e[k].van]]
          .map(([t, u, f, d]) => [t, u, ...R.TIPI.map((k) => { const v = f(k); return v === null ? n(NaN) : n(v === 0 ? 0 : v, d || 0); })]), cinque, larghe), { tipo: "paragrafo", testo: "Confronto con un'UTA uguale senza recuperatore, a prezzi costanti e senza incentivi né tasse." }] });
    }
    if (st.reg && st.reg.righe.length) sez.push({ titolo: "Regolamento (UE) 1253/2014", blocchi: [{ tipo: "paragrafo", testo: `Unità ${st.reg.campo}, ${R.NOMI[val("reg_tipo")].toLowerCase()}, ${fmt(val("reg_V"))} m³/h, con i dati dichiarati scritti dall'utente.` },
      tab("Regolamento 1253-2014", ["Requisito", "Valore", "Limite", "Esito"], st.reg.righe.map((x) => [x.voce, typeof x.valore === "number" ? fmt(x.valore, x.decimali) : x.valore || "manca", typeof x.limite === "number" ? `${x.verso === "min" ? "almeno" : "al più"} ${fmt(x.limite, x.decimali)}` : x.limite || "–", ESITI[x.esito]]), [null, null, null, null], [40, 18, 22, 20])] });
    sez.push({ titolo: "Metodo e limiti", blocchi: [{ tipo: "elenco", voci: METODO }, ...(o.evaporativo.attivo ? [{ tipo: "avvertenza", testo: "Evaporativo indiretto: rischio legionella. Vedi le Linee guida per la prevenzione ed il controllo della legionellosi (Accordo Stato-Regioni 7 maggio 2015, rep. atti 79/CSR)." }] : [])] });
    return { titolo: "Recuperatori di calore a confronto", sottotitolo: `${s.comune}, ${fmt(o.V)} m³/h d'aria esterna`, nome_file: `eugenio_recuperatori_${s.istat}`, sezioni: sez,
      fonti: [...A.fontiSerie(), { testo: "Regolamento (UE) n. 1253/2014, testo consolidato al 30/07/2020", url: "https://eur-lex.europa.eu/eli/reg/2014/1253/oj/ita" }] };
  }

  // ------------------------------------------------------------------ schede e collegamento
  const schede = { scelta: "confronto" };
  const vere = window.EUGENIO_SCHEDE.crea($("schede"), { suCambio: (n) => {
    schede.scelta = n;
    $("lato-recuperatori").hidden = n === "freecooling"; $("diagramma-aria").hidden = n !== "freecooling";
    if (n === "convenienza") caricaListini();
    if (n === "freecooling") document.dispatchEvent(new Event("eugenio:ridimensiona"));
    else { if (st.daRifare) calcola(); mostra(); }
  } });
  document.addEventListener("eugenio:freecooling", aggiorna);
  const codifica = (t) => t.replace(/\n+/g, ";").replace(/\s+/g, ""), profiloCod = (k) => st.ore[k].map((c) => c.value.trim()).join(".");
  const chiavi = [...Object.keys(campi).map((k) => `r_${k}`), "r_feriali", "r_festivi", "r_mese", "r_grandezza"], PIENO = new Array(24).fill("100").join(".");
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi, principali: ["r_V"],
    leggi: () => {
      const out = {};
      for (const [k, c] of Object.entries(campi)) out[`r_${k}`] = c.testo() !== c.predefinito && (k !== "V" || st.vToccata) ? (c.testo() === "" ? null : codifica(c.testo())) : null;
      for (const k of ["feriali", "festivi"]) { const v = profiloCod(k); out[`r_${k}`] = v === PIENO ? null : v; }
      out.r_mese = st.mese === "piastre" ? null : st.mese;
      out.r_grandezza = $("rc-grandezza").value === "kwhInverno" ? null : $("rc-grandezza").value;
      return out;
    },
    applica: async (p) => {
      for (const [k, c] of Object.entries(campi)) if (p.has(`r_${k}`)) c.imposta(p.get(`r_${k}`).replace(/;/g, "\n"));
      for (const k of ["feriali", "festivi"]) { const v = (p.get(`r_${k}`) || "").split("."); if (v.length === 24) st.ore[k].forEach((c, i) => { c.value = v[i]; c.dispatchEvent(new Event("input", { bubbles: true })); }); }
      if (R.TIPI.includes(p.get("r_mese"))) st.mese = p.get("r_mese");
      if ([...$("rc-grandezza").options].some((x) => x.value === p.get("r_grandezza"))) $("rc-grandezza").value = p.get("r_grandezza");
      aggiorna();
    },
  });
  aggiorna();
  window.EUGENIO_RECUPERATORI_PAGINA = { schede: vere, risultati: () => st.ris, euro: () => st.euro, regolamento: () => st.reg, opzioni, documento, aggiorna: () => { aggiorna(); return st.ris; } };
})();
