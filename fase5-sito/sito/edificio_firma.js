"use strict";
// Pagina «Consumi, firma energetica e priorità», passo «Firma con la temperatura»: curva di carico letta SOLO nel browser
// (curve_locali.js) o consumi delle bollette, meteo orario del comune (GET /api/psicro/serie/{istat}?anni=N), controllo dei dati,
// firma a ora, giorno, settimana o mese, curve di durata, consumo normalizzato sul clima, CSV e report.
// Il calcolo sta in firma_energetica.js (senza DOM). La firma mensile contro i gradi giorno resta in edificio3d.js e non cambia.
// Al server va solo il corpo del report, quando l'utente lo chiede: risultati, e i valori dei periodi solo con la casella accesa.
(function () {
  const F = window.EUGENIO_FIRMA, C = window.EUGENIO_CURVE, G = window.EUGENIO_GRAFICI, E = window.EUGENIO_EDIFICI, R = window.EUGENIO_REPORT, COL = window.EUGENIO_COLLEGAMENTO;
  const $ = (id) => document.getElementById(id);
  if (!F || !C || !$("passo-firma-t")) return;
  const VERSIONE = (document.currentScript && document.currentScript.src.match(/\?v=\w+/) || [""])[0];
  const fmt = (v, d = 0, m = d) => (v === null || v === undefined || !Number.isFinite(+v) ? "—" : EUGENIO_NUMERI.formato(v, d, m));
  const h = (tag, cls, testo) => { const e = document.createElement(tag); if (cls) e.className = cls; if (testo !== undefined && testo !== null) e.textContent = testo; return e; };
  const el = (tag, a, p) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(a)) { if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v); } if (p) p.appendChild(e); return e; };
  const ORA = F.ORA, GIORNO = 24 * ORA, ESEMPIO = "esempi/curva_firma_esempio_sintetico.csv";
  // per: quante unità mostrate vale una unità scritta (MWh e GJ del teleriscaldamento diventano kWh); comb: voce di consumi_calcoli.js
  const VETTORI = { elettricita: { nome: "elettricità", u: "kWh", p: "kW", comb: "elettricita" }, gas: { nome: "gas", u: "Smc", p: "Smc/h", comb: "gas" }, calore: { nome: "calore", u: "kWh", p: "kW", comb: "calore" },
    calore_mwh: { nome: "calore", u: "kWh", p: "kW", comb: "calore", scritta: "MWh", per: 1000 }, calore_gj: { nome: "calore", u: "kWh", p: "kW", comb: "calore", scritta: "GJ", per: 1000 / 3.6 },
    gpl_l: { nome: "GPL", u: "litri", p: "litri/h", comb: "gpl" }, gpl_kg: { nome: "GPL", u: "kg", p: "kg/h", comb: "gpl" }, gpl_mc: { nome: "GPL", u: "mc", p: "mc/h", comb: "gpl" }, gasolio_l: { nome: "gasolio", u: "litri", p: "litri/h", comb: "gasolio" }, gasolio_kg: { nome: "gasolio", u: "kg", p: "kg/h", comb: "gasolio" },
    olio: { nome: "olio combustibile", u: "kg", p: "kg/h", comb: "olio" }, pellet: { nome: "pellet", u: "kg", p: "kg/h", comb: "pellet" }, legna: { nome: "legna", u: "kg", p: "kg/h", comb: "legna" } };
  const PERIODI = { ora: ["Ora", "ora", "ore"], giorno: ["Giorno", "giorno", "giorni"], settimana: ["Settimana", "settimana", "settimane"], mese: ["Mese", "mese", "mesi"] };
  const ORE = { ora: 1, giorno: 24, settimana: 168, mese: 730.5 };
  const NOMI = { costante: "costante (la temperatura non conta)", retta: "un tratto (retta)", risc: "due tratti: base e riscaldamento", raffr: "due tratti: base e raffrescamento", entrambi: "tre tratti: riscaldamento, base e raffrescamento" };
  const COLORI = ["var(--primario)", "var(--serie-2)"];
  const CO = window.EUGENIO_CONSUMI, SEGUITO = [];            // funzioni chiamate dopo ogni calcolo (edificio_consumi.js)
  const st = { file: null, nomeFile: "", letto: null, colonna: undefined, esempio: false, S: null, comune: null, sceltoQui: false, meteo: null, giroMeteo: 0, copie: new Map(), T: null, controlli: [], escludi: new Map([["negativi", true]]),
    fuori: new Set(), ris: null, timer: 0, date: null, clima: new Map() };

  // ------------------------------------------------------------------ date
  const locale = (ms) => new Date(ms + F.scarto(ms) * ORA);
  const due = (n) => String(n).padStart(2, "0");
  const dataIt = (ms) => { const d = locale(ms); return `${due(d.getUTCDate())}/${due(d.getUTCMonth() + 1)}/${d.getUTCFullYear()}`; };
  const oraIt = (ms) => `${dataIt(ms)} ore ${locale(ms).getUTCHours()}`;
  const iso = (ms) => { const d = locale(ms); return `${d.getUTCFullYear()}-${due(d.getUTCMonth() + 1)}-${due(d.getUTCDate())}`; };
  const daIso = (s, piu = 0) => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(s || ""); return m ? F.daCivile(+m[1], +m[2], +m[3] + piu, 0) : null; };
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  function nomePeriodo(p, periodo) {
    if (p.a !== undefined) return `${dataIt(p.da)} – ${dataIt(p.a - ORA)}`;      // periodo fra due letture
    if (periodo === "ora") return oraIt(p.da);
    if (periodo === "mese") return `${MESI[p.k % 12]} ${Math.floor(p.k / 12)}`;
    return periodo === "settimana" ? `settimana dal ${dataIt((p.k * 7 - 3) * GIORNO)}` : dataIt(p.da);
  }

  // ------------------------------------------------------------------ scelte della pagina
  const fonte = () => (document.querySelector("input[name=fe-fonte]:checked") || {}).value || "curva";
  const periodoScelto = () => (document.querySelector("input[name=fe-periodo]:checked") || {}).value || "settimana";
  const vettore = () => VETTORI[$("fe-vettore").value];
  const numero = (id) => { const x = $(id).value.trim(); return x === "" ? null : E ? E.numero(x) : Number(x.replace(",", ".")); };
  const messaggio = (id, t, tipo) => { const m = $(id); m.textContent = t || ""; m.classList.toggle("errore", tipo === "errore"); m.classList.toggle("attenzione", tipo === "attenzione"); };
  const bollette = () => $("fe-bollette").value.split(/\r?\n/).map((r) => r.trim().split(/[;\t]/)).map(([m, v]) => {
    const x = /^(\d{4})-(\d{1,2})/.exec(m || "") || (() => { const y = /^(\d{1,2})\/(\d{4})$/.exec(m || ""); return y && [0, y[2], y[1]]; })();
    return x && +x[2] >= 1 && +x[2] <= 12 && v !== undefined ? { mese: `${x[1]}-${due(+x[2])}`, consumo: CO.numeroIt(v, !vettore().per) } : null; }).filter((x) => x && x.consumo !== null).map((x) => ({ ...x, consumo: x.consumo * (vettore().per || 1) }));
  const letture = () => { const L = CO.leggiLetture($("fe-letture").value, !vettore().per), k = vettore().per || 1; return { ...L, periodi: L.periodi.map((p) => ({ ...p, consumo: p.consumo * k })) }; };
  const conCurva = () => fonte() === "curva";

  // ------------------------------------------------------------------ file
  let zip = null;
  function fflate() {
    if (window.fflate) return Promise.resolve(window.fflate);
    if (!zip) zip = new Promise((ok, ko) => { const s = document.createElement("script"); s.src = `lib/fflate/fflate.js${VERSIONE}`; s.onload = () => ok(window.fflate); s.onerror = () => { zip = null; ko(new Error("lettore dei fogli di calcolo non disponibile: salva la curva in CSV")); }; document.head.appendChild(s); });
    return zip;
  }
  async function leggi(file, { colonna, esempio = false } = {}) {
    messaggio("fe-msg", "Leggo la curva…");
    try {
      const ff = /\.(xlsx|ods)$/i.test(file.name || "") ? await fflate() : null;
      const x = await C.leggiRighe(file, { fflate: ff, fuso: $("fe-fuso").value, colonna });
      const S = F.serieOraria(x.righe, x.passo);
      if (!S) throw new Error("nessuna ora leggibile nel file");
      const { righe, ...letto } = x;                                   // eslint-disable-line no-unused-vars
      Object.assign(st, { file, nomeFile: file.name || "", letto, colonna: x.colonna, S, esempio, date: null });
      st.fuori.clear(); st.escludi = new Map([["negativi", true]]);
      st.per = 1; scala();
      messaggio("fe-msg", "");
      document.querySelector("input[name=fe-fonte][value=curva]").checked = true; preferisci("settimana");
    } catch (e) {
      Object.assign(st, { file: null, letto: null, S: null, esempio: false });
      messaggio("fe-msg", `Curva non letta: ${String(e.message || e).replace(/\.$/, "")}.`, "errore");
    }
    await caricaMeteo(); calcola();
  }
  // curva in MWh o GJ: nella pagina tutto è in kWh
  function scala() { const k = vettore().per || 1; if (st.S && k !== st.per) { const q = k / st.per; for (let i = 0; i < st.S.v.length; i++) st.S.v[i] *= q; } st.per = k; }
  function togli() { Object.assign(st, { file: null, letto: null, S: null, T: null, esempio: false, date: null }); st.fuori.clear(); $("fe-msg").textContent = ""; caricaMeteo().then(calcola); }
  const preferisci = (p) => { document.querySelector(`input[name=fe-periodo][value=${p}]`).checked = true; };

  // ------------------------------------------------------------------ meteo
  function inizioDati() {
    if (fonte() === "curva") return st.S ? st.S.inizio : null;
    if (fonte() === "letture") { const e = estremiLetture(); return e && e[0]; }
    const b = bollette().map((x) => x.mese).sort(); return b.length ? F.daCivile(+b[0].slice(0, 4), +b[0].slice(5, 7), 1, 0) : null;
  }
  const mezzanotte = (d) => { const x = new Date(d * GIORNO); return F.daCivile(x.getUTCFullYear(), x.getUTCMonth() + 1, x.getUTCDate(), 0); };
  function estremiLetture() { const l = letture().periodi; return l.length ? [mezzanotte(l[0].d0), mezzanotte(l[l.length - 1].d1)] : null; }
  async function caricaMeteo() {
    const giro = ++st.giroMeteo, da = inizioDati(), riga = $("fe-meteo");
    if (fonte() === "curva" && st.esempio) {
      const a = F.daCivile(2016, 1, 1, 0), M = F.meteoEsempio(a, (F.daCivile(2026, 1, 1, 0) - a) / ORA);
      st.meteo = { ...M, chiave: "esempio", nome: "meteo inventato dell'esempio", fonte: "Meteo sintetico dell'esempio (inventato)" }; riga.textContent = "Meteo: inventato, come la curva d'esempio."; return;
    }
    if (!st.comune) { st.meteo = null; riga.textContent = da === null ? "" : "Scrivi il comune per avere la temperatura esterna."; return; }
    if (da === null) { st.meteo = null; riga.textContent = ""; return; }
    const anni = (Date.now() - da) / (365.25 * GIORNO) < 9.9 ? 10 : (Date.now() - da) / (365.25 * GIORNO) < 19.9 ? 20 : 0, k = `${st.comune.istat}|${anni}`;
    if (!st.copie.has(k)) {
      riga.textContent = `Carico la temperatura oraria di ${st.comune.nome}…`;
      st.copie.set(k, (async () => {
        const r = await fetch(`/api/psicro/serie/${st.comune.istat}?anni=${anni}`);
        if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) throw new Error(r.status === 429 ? "troppe richieste, riprova fra qualche minuto" : `il server non ha la serie di questo comune (${r.status})`);
        const j = await r.json(); if (!Array.isArray(j.t) || !j.t.length) throw new Error("la serie è vuota");
        return { inizio: Date.parse(String(j.inizio).endsWith("Z") ? j.inizio : `${j.inizio}Z`), t: Float64Array.from(j.t, (x) => (x === null ? NaN : x / 10)), chiave: k, nome: j.comune || st.comune.nome, fonte: `Temperatura oraria di ${j.comune || st.comune.nome}: ${j.fonte || "archivio meteo di EuGEnio"} – ${j.licenza || ""}` };
      })());
    }
    try {
      const m = await st.copie.get(k); if (giro !== st.giroMeteo) return;
      st.meteo = m; riga.textContent = `Temperatura oraria di ${m.nome}, dal ${dataIt(m.inizio)} al ${dataIt(m.inizio + (m.t.length - 1) * ORA)}.`;
    } catch (e) {
      st.copie.delete(k); if (giro !== st.giroMeteo) return;
      st.meteo = null; riga.textContent = `Temperatura non disponibile: ${e.message || "server non raggiungibile"}. Senza temperatura la firma non si calcola.`;
    }
  }

  // ------------------------------------------------------------------ controllo dei dati: testi
  const piu = (n, uno, tanti) => `${fmt(n)} ${n === 1 ? uno : tanti}`;
  const tratti = (el_) => el_.slice(0, 3).map(([a, b]) => (a === b ? oraIt(st.S.inizio + a * ORA) : `${oraIt(st.S.inizio + a * ORA)} – ${oraIt(st.S.inizio + (b + 1) * ORA)}`)).join("; ") + (el_.length > 3 ? "; …" : "");
  const FATTORI = { 4: "4 volte più alta: kW presi per kWh di un quarto d'ora?", 0.25: "4 volte più bassa: kWh di un quarto d'ora presi per kW?", 1000: "1.000 volte più alta: Wh al posto di kWh?", 0.001: "1.000 volte più bassa: MWh al posto di kWh?" };
  const TESTI = {
    mancanti: (d) => ["Ore mancanti", d.ore ? `Mancano ${piu(d.ore, "ora", "ore")} in ${piu(d.tratti, "tratto", "tratti")} (il più lungo ${fmt(d.massimo)} h)${d.parziali ? `, di cui ${fmt(d.parziali)} con qualche quarto d'ora assente` : ""}: ${tratti(d.elenco)}.` : `Nessuna: ${fmt(d.valide)} ore di fila.`,
      "Non valgono zero: i periodi con troppi buchi si scartano."],
    doppioni: (d) => ["Doppioni e cambio d'ora", [d.doppi ? `${piu(d.doppi, "orario ripetuto", "orari ripetuti")}, ${fmt(d.diversi)} con valori diversi.` : "", d.inesistenti ? `${piu(d.inesistenti, "valore", "valori")} nell'ora che a fine marzo non esiste, non contati.` : "", d.sdoppiate ? `Ora doppia di ottobre scritta una volta sola: divisa in due (${fmt(d.sdoppiate)}).` : ""].filter(Boolean).join(" ") || "Nessun orario ripetuto; cambi d'ora a posto.",
      d.diversi ? "Vale l'ultimo valore letto; se non ti fidi escludi quelle ore." : d.doppi ? "Valori uguali: se ne conta uno." : d.inesistenti ? "Forse il file è in ora solare: prova a cambiare «Orari del file»." : ""],
    negativi: (d) => ["Valori negativi", d.ore ? `${piu(d.ore, "ora", "ore")} sotto zero.` : "Nessuno.", d.ore ? "Un prelievo non è mai negativo: di solito è energia immessa o un errore." : ""],
    zeri: (d) => ["Zeri lunghi", d.ore ? `${piu(d.tratti, "tratto", "tratti")} di almeno ${fmt(d.minimo)} ore a zero, ${fmt(d.ore)} ore in tutto: ${tratti(d.elenco)}.` : `Nessun tratto di almeno ${fmt(d.minimo)} ore.`,
      d.ore ? "Possono essere veri (cogeneratore acceso, chiusura, gas spento d'estate): decidi tu, qui restano contati." : ""],
    fermi: (d) => ["Valori fermi", d.ore ? `${piu(d.tratti, "tratto", "tratti")} con lo stesso valore per almeno ${fmt(d.minimo)} ore: ${tratti(d.elenco)}.` : "Nessuno.", d.ore ? "Di solito è un contatore bloccato o una stima del distributore." : ""],
    unita: (d) => ["Salti di unità", d.salti.length ? `Dal ${d.salti.slice(0, 3).map((x) => `${dataIt(st.S.inizio + x.i * ORA)} la curva è ${FATTORI[x.fattore]}`).join(" Dal ")}` : "Nessun salto di 4 o 1.000 volte.", d.salti.length ? "Correggi l'unità nel file; oppure escludi il tratto più corto." : ""],
    anomali: (d) => ["Valori anomali", d.limite === null ? "Troppo poche ore per dirlo." : d.ore ? `${piu(d.ore, "ora", "ore")} oltre ${fmt(d.limite, 1)} ${vettore().p} (massimo ${fmt(d.massimo, 1)}).` : `Nessuna ora oltre ${fmt(d.limite, 1)} ${vettore().p}.`, d.ore ? "Controlla se sono avviamenti veri o errori di lettura." : ""],
    ora: (d) => ["Sfasamento di un'ora", !d.cambi.length ? "Serve un cambio d'ora con quattro settimane di dati prima e dopo." : d.ore ? `Ai cambi d'ora il profilo dei giorni feriali si sposta di ${fmt(Math.abs(d.ore))} h.` : `Il profilo dei giorni feriali non si sposta ai cambi d'ora (${fmt(d.cambi.length)} controllati).`,
      d.ore ? (st.S && st.S.conOra ? "Il file sembra già in ora civile: prova a cambiare «Orari del file»." : "Il file sembra in ora solare o in UTC tutto l'anno: cambia «Orari del file».") : "Uno sfasamento fisso, uguale tutto l'anno, da qui non si vede."],
    bollette: (d) => ["Totale contro le bollette", d.rapporto === null ? (bollette().length ? "Nessun mese della curva è completo e ha la sua bolletta." : "Scrivi qui sopra i consumi delle bollette per confrontarli.") : `${piu(d.mesi.length, "mese", "mesi")} a confronto: curva ${fmt(d.curva)} ${vettore().u}, bollette ${fmt(d.totale)} ${vettore().u} (${d.rapporto >= 1 ? "+" : "−"}${fmt(Math.abs(100 * (d.rapporto - 1)), 1)} %).`,
      d.rapporto === null ? "" : d.fattore ? `La curva è circa ${FATTORI[d.fattore]}` : "Scarti fino al 3 % sul totale e al 5 % sul mese passano; oltre, controlla POD, periodo di lettura e perdite di rete."],
    meteo: (d) => ["Meteo del periodo", d.ore === null ? "Manca la temperatura: scrivi il comune." : d.ore ? `${piu(d.ore, "ora della curva è", "ore della curva sono")} senza temperatura.` : "Temperatura presente in tutte le ore.", d.ore ? "Quelle ore restano fuori dalla firma." : ""],
    stagioni: (d) => ["Stagioni coperte", d.mesi === 12 ? "Ci sono tutti i dodici mesi." : `Ci sono ${fmt(d.mesi)} mesi su 12.`, d.mesi === 12 ? "" : "La firma vale solo per le temperature viste: non usarla per le stagioni che mancano."],
  };
  const ESITI = { ok: ["a posto", "ok"], attenzione: ["da guardare", "att"], non_verificabile: ["non si può dire", "nv"] };
  function mostraControlli() {
    const box = $("fe-controlli"); box.replaceChildren();
    if (!st.controlli.length) { box.appendChild(h("p", "aiuto", fonte() === "curva" ? "Il controllo compare dopo aver caricato la curva." : "Senza la curva di carico non c'è niente da controllare ora per ora.")); return; }
    const n = st.controlli.filter((c) => c.esito === "attenzione").length, t = h("table", "fe-tab fe-controlli"), testa = t.createTHead().insertRow(), b = t.createTBody();
    ["Controllo", "Esito", "Che cosa farne"].forEach((x) => { const y = h("th", null, x); y.scope = "col"; testa.appendChild(y); });
    for (const c of st.controlli) {
      const [nome, testo, cosa] = TESTI[c.id](c.dati), [e, cls] = ESITI[c.esito], r = b.insertRow(), a = h("th", null, nome), f = h("td"), g = h("td"); a.scope = "row"; r.dataset.controllo = c.id; r.dataset.esito = c.esito;
      f.append(h("span", `fe-esito fe-${cls}`, e), ` ${testo}`); if (cosa) g.append(cosa);
      if (c.escludibile) { const l = h("label", "fe-spunta"), i = h("input"); i.type = "checkbox"; i.checked = !!st.escludi.get(c.id); i.addEventListener("change", () => { st.escludi.set(c.id, i.checked); st.fuori.clear(); calcola(); }); l.append(i, ` escludi ${piu(c.ore.length, "ora", "ore")}`); g.appendChild(l); }
      r.append(a, f, g);
    }
    const s = h("div", "tabella-scorre"); s.dataset.titolo = "Controllo dei dati"; s.appendChild(t);
    box.append(h("p", "fe-sintesi", n ? `${piu(n, "voce da guardare", "voci da guardare")} su ${fmt(st.controlli.length)}. Niente viene corretto o tolto di nascosto.` : "Nessun problema trovato."), s);
  }

  // ------------------------------------------------------------------ punti e firma
  const opzioni = () => ({ periodo: periodoScelto(), giorni: fonte() === "curva" ? $("fe-giorni").value : "insieme", sabato: $("fe-sabato").value, copertura: Math.min(1, Math.max(0.1, (numero("fe-copertura") || 90) / 100)) });
  function punti(da, a) {
    const o = opzioni(); if (!st.meteo) return { punti: [], scartati: 0 };
    if (!conCurva()) { const P = fonte() === "letture" ? CO.puntiPeriodi(letture().periodi, st.meteo, o) : F.puntiBollette(bollette(), st.meteo, o); return { ...P, punti: P.punti.filter((p) => (da === undefined || p.da >= da) && (a === undefined || p.da < a)) }; }
    return st.S ? F.periodi(st.S, st.T, { ...o, escluse: st.escluse, da, a }) : { punti: [], scartati: 0 };
  }
  const modello = () => ({ modello: $("fe-modello").value, th: numero("fe-th"), tc: numero("fe-tc") });
  const nomeGruppo = (g) => { const x = opzioni().giorni; return x === "insieme" ? "tutti i giorni" : g ? "festivi" : "feriali"; };
  function accendiPeriodi() {
    // le voci non possibili sono spente con il motivo
    const con = !conCurva(); let primo = null;
    for (const [k, [, uno, tanti]] of Object.entries(PERIODI)) {
      const i = document.querySelector(`input[name=fe-periodo][value=${k}]`), nota = i.parentElement.querySelector("small"); let perche = "";
      if (con && k !== "mese") perche = fonte() === "letture" ? "vale la durata di ogni lettura" : "le bollette hanno un valore al mese";
      else if (!con && st.S) { const n = Math.floor(st.S.n / (k === "mese" ? 672 : ORE[k])); if (n < 3) perche = n ? `la curva ha solo ${piu(n, uno, tanti)}` : `la curva dura meno di ${uno === "ora" ? "un'ora" : `una ${uno}`}`.replace("una giorno", "un giorno").replace("una mese", "un mese"); }
      i.disabled = !!perche; nota.textContent = perche; if (!perche && !primo) primo = k;
    }
    const x = document.querySelector("input[name=fe-periodo]:checked");
    if (x && x.disabled) preferisci(con ? "mese" : ["settimana", "giorno", "ora", "mese"].find((k) => !document.querySelector(`input[name=fe-periodo][value=${k}]`).disabled) || "ora");
    $("fe-giorni").disabled = con; $("fe-sabato").disabled = con || $("fe-giorni").value === "insieme"; $("fe-giorni-perche").textContent = con ? "Con bollette e letture i giorni non si separano." : "";
  }
  function firma(P) {
    const out = [];
    for (const g of [0, 1]) {
      const tutti = P.punti.filter((p) => p.g === g); if (!tutti.length) continue;
      const F0 = F.adatta(tutti, modello()), L = new Set(F0 ? F.lontani(tutti, F0).map((i) => `${tutti[i].k}|${g}`) : []), usati = tutti.filter((p) => !(L.has(`${p.k}|${g}`) && st.fuori.has(`${p.k}|${g}`)));
      out.push({ g, nome: nomeGruppo(g), tutti, usati, L, F: usati.length < tutti.length ? F.adatta(usati, modello()) : F0 });
    }
    return out;
  }
  function calcola() {
    clearTimeout(st.timer);
    accendiPeriodi();
    const curva = fonte() === "curva";
    $("fe-riga-curva").hidden = !curva; $("fe-riga-letture").hidden = fonte() !== "letture"; $("fe-riga-bollette").hidden = fonte() === "letture"; document.querySelector("#passo-firma-t .fe-periodi").hidden = fonte() === "letture"; mostraLetture(); $("fe-togli").hidden = !st.S;
    st.ris = null; st.controlli = []; st.escluse = null; st.T = null;
    if (curva && st.S) {
      st.T = st.meteo ? F.allineaMeteo(st.S, st.meteo) : null;
      st.controlli = F.coerenza(st.S, st.T, { bollette: bollette() });
      st.escluse = new Uint8Array(st.S.n); for (const c of st.controlli) if (st.escludi.get(c.id)) for (const i of c.ore) st.escluse[i] = 1;
    }
    mostraFile(); mostraControlli();
    const P = punti(), gruppi = firma(P);
    st.ris = { P, gruppi, o: opzioni(), v: vettore(), buono: gruppi.some((g) => g.F) };
    mostraFirma(); mostraDurata(); proponiDate(); mostraConfronto(); SEGUITO.forEach((f) => f());
    $("fe-scarica").hidden = !st.ris.buono;
    if (COL && st.pronto) COL.aggiorna();
  }
  const programma = () => { clearTimeout(st.timer); st.timer = setTimeout(calcola, 250); };

  function mostraLetture() {
    const b = $("fe-letture-esito"); b.replaceChildren(); if (fonte() !== "letture" || !$("fe-letture").value.trim()) return; const L = letture(), n = L.periodi.length, giorni = L.periodi.reduce((s, p) => s + p.d1 - p.d0, 0);
    if (n) b.appendChild(h("p", "aiuto", `${piu(n, "periodo letto", "periodi letti")}${L.contatore ? " dalle differenze fra le letture" : ""}: ${fmt(giorni)} giorni, ${fmt(L.periodi.reduce((s, p) => s + p.consumo, 0))} ${vettore().u}.${giorni / n > 45 && n >= 3 ? " I periodi sono lunghi: la media smussa il freddo e la firma è meno precisa." : ""}`));
    if (L.errori.length) { const m = h("div", "messaggio attenzione"), d = h("div"); L.errori.slice(0, 5).forEach((e) => d.appendChild(h("p", null, `${e[0].toUpperCase()}${e.slice(1)}.`))); m.appendChild(d); b.appendChild(m); }
  }
  function mostraFile() {
    const b = $("fe-file"); b.replaceChildren(); if (!st.S || fonte() !== "curva") return;
    const S = st.S, L = st.letto, tot = S.v.reduce((s, x) => s + (Number.isFinite(x) ? x : 0), 0);
    if (st.esempio) { const m = h("div", "messaggio attenzione"), d = h("div"); d.append(h("b", null, "Dati sintetici di esempio"), "Curva e temperatura sono inventate, con difetti messi apposta per far vedere il controllo: non rappresentano un edificio reale."); m.appendChild(d); b.appendChild(m); }
    b.appendChild(h("p", "aiuto", `${st.nomeFile ? `«${st.nomeFile}»: ` : ""}dal ${dataIt(S.inizio)} al ${dataIt(S.inizio + (S.n - 1) * ORA)}, un valore ogni ${fmt(L.passo)} minuti, ${fmt(tot)} ${vettore().u} letti.${L.avvisi.length ? ` ${L.avvisi.join(" ")}` : ""}`));
    if (L.colonne.length > 1) { const l = h("label", null, "Utenza "), s = h("select"); s.id = "fe-colonna"; L.colonne.forEach((c) => s.append(new Option(c || "senza nome", c))); s.value = st.colonna; s.addEventListener("change", () => leggi(st.file, { colonna: s.value })); l.appendChild(s); b.appendChild(l); }
  }

  // ------------------------------------------------------------------ risultato
  const fattore = () => ($("fe-grandezza").value === "consumo" ? ORE[st.ris.o.periodo] : 1);
  const unita = () => ($("fe-grandezza").value === "consumo" ? `${vettore().u}/${PERIODI[st.ris.o.periodo][1]}` : vettore().p);
  const cifre = (x) => { const a = Math.abs(x); return a >= 1000 ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : 3; };
  const conIc = (v, ic, u, d) => (v === null || v === undefined ? "—" : `${fmt(v, d === undefined ? cifre(v) : d)}${ic === null || ic === undefined ? "" : ` ± ${fmt(ic, d === undefined ? cifre(v) : d)}`} ${u}`);
  function perche() {
    if (fonte() === "curva" && !st.S) return "Carica una curva di carico (o prova quella d'esempio).";
    if (fonte() === "bollette" && !bollette().length) return "Scrivi i consumi mensili delle bollette.";
    if (fonte() === "letture" && !letture().periodi.length) return "Scrivi le letture con le loro date.";
    if (!st.meteo) return st.comune ? "La temperatura del comune non è arrivata." : "Scrivi il comune: serve la temperatura esterna.";
    const n = st.ris.P.punti.length;
    return n < 3 ? `Servono almeno 3 periodi completi con la temperatura, qui ce ne sono ${fmt(n)}${st.ris.P.scartati ? ` (${fmt(st.ris.P.scartati)} scartati perché con troppe ore mancanti)` : ""}.`
      : "Con questi punti il modello scelto non torna: pochi punti per tratto, o la pendenza va al contrario. Prova la scelta automatica.";
  }
  // consumo del periodo diviso fra base, riscaldamento e raffrescamento secondo la firma
  function quote(gg) {
    let b = 0, r = 0, f = 0; for (const g of gg) if (g.F) for (const p of g.usati) { b += g.F.base * p.ore; if (g.F.sh !== null) r += g.F.sh * Math.max(0, g.F.th - p.t) * p.ore; if (g.F.sc !== null) f += g.F.sc * Math.max(0, p.t - g.F.tc) * p.ore; }
    const t = b + r + f; return t > 0 && gg.every((g) => !g.F || g.F.modello !== "retta") ? { base: 100 * b / t, risc: 100 * r / t, raffr: 100 * f / t } : null;
  }
  function righeFirma() {
    const k = fattore(), u = unita(), righe = [["Modello", (g) => NOMI[g.F.modello]], ["Base", (g) => conIc(g.F.base * k, g.F.ic.base === null ? null : g.F.ic.base * k, u)]], c = (f) => st.ris.gruppi.some((g) => g.F && f(g.F));
    const p = (nome, key) => { if (c((x) => x[key] !== null)) righe.push([nome, (g) => conIc(g.F[key] === null ? null : g.F[key] * k, g.F.ic[key] === null || g.F.ic[key] === undefined ? null : g.F.ic[key] * k, `${u} per °C`)]); };
    const t = (nome, key) => { if (c((x) => x[key] !== null)) righe.push([nome, (g) => (g.F[key] === null ? "—" : g.F.ic[key] === undefined ? `${fmt(g.F[key], 1)} °C (fissata da te)` : conIc(g.F[key], g.F.ic[key], "°C", 1))]); };
    p("Pendenza della retta", "s"); t("Riscaldamento: parte sotto", "th"); p("Riscaldamento: per ogni grado in meno", "sh"); t("Raffrescamento: parte sopra", "tc"); p("Raffrescamento: per ogni grado in più", "sc");
    righe.push(["R²", (g) => fmt(g.F.r2, 2)], ["Errore, CV(RMSE)", (g) => (g.F.cv === null ? "—" : `${fmt(100 * g.F.cv, 1)} %`)], ["Punti usati", (g) => `${fmt(g.F.n)}${g.tutti.length > g.F.n ? ` (${fmt(g.tutti.length - g.F.n)} esclusi da te)` : ""}`], ["Punti lontani", (g) => fmt(g.L.size)]);
    return righe;
  }
  function mostraFirma() {
    const box = $("fe-risultato"), gg = st.ris.gruppi.filter((g) => g.F); box.replaceChildren(); $("fe-grafico").replaceChildren(); $("fe-lontani").replaceChildren();
    const cifra = (v, nome) => { const d = h("div", "fe-cifra"); d.append(h("b", null, v), h("span", null, nome)); return d; }, C1 = h("div", "fe-cifre");
    if (!gg.length) { C1.append(cifra("—", "firma energetica")); box.append(C1, h("p", "aiuto", perche())); return; }
    const k = fattore(), u = unita(), q = quote(gg), A = gg[0].F;
    C1.append(cifra(`${fmt(A.base * k, cifre(A.base * k))} ${u}`, `${A.modello === "retta" ? "a 0 °C" : "base"}${gg.length > 1 ? `, ${gg[0].nome}` : A.modello === "retta" ? "" : ", senza clima"}`));
    if (A.sh !== null) C1.append(cifra(`${fmt(A.th, 1)} °C`, "sotto parte il riscaldamento")); if (A.sc !== null) C1.append(cifra(`${fmt(A.tc, 1)} °C`, "sopra parte il raffrescamento"));
    C1.append(cifra(fmt(A.r2, 2), "R²")); box.appendChild(C1);
    const t = h("table", "fe-tab fe-firma"), r0 = t.createTHead().insertRow(), b = t.createTBody(); r0.appendChild(h("th", null, "Firma")); gg.forEach((g) => { const x = h("th", null, g.nome); x.scope = "col"; r0.appendChild(x); });
    for (const [nome, f] of righeFirma()) { const r = b.insertRow(), x = h("th", null, nome); x.scope = "row"; r.appendChild(x); gg.forEach((g) => r.appendChild(h("td", null, f(g)))); }
    const s = h("div", "tabella-scorre"); s.dataset.titolo = "Firma energetica con la temperatura"; s.appendChild(t); box.appendChild(s);
    const note = avvisiFirma(gg, q); note.forEach((x) => box.appendChild(h("p", "aiuto", x)));
    const d = h("details", "fe-prove"), T = h("table", "fe-tab"), th = T.createTHead().insertRow(), tb = T.createTBody(); d.appendChild(h("summary", null, "Modelli messi a confronto")); ["Modello", "R²", "CV(RMSE)", "BIC"].forEach((x) => th.appendChild(h("th", null, x)));
    gg.forEach((g) => g.F.prove.forEach((x) => { const r = tb.insertRow(); r.append(h("th", null, `${gg.length > 1 ? `${g.nome}: ` : ""}${NOMI[x.modello]}${x.modello === g.F.modello ? " ✓" : ""}`), h("td", null, fmt(x.r2, 3)), h("td", null, x.cv === null ? "—" : `${fmt(100 * x.cv, 1)} %`), h("td", null, fmt(x.bic, 1))); }));
    const s2 = h("div", "tabella-scorre"); s2.appendChild(T); d.append(h("p", "aiuto", "In automatico vince il BIC più basso: un tratto in più entra solo se riduce l'errore più di quanto farebbe il caso, tenendo conto che periodi vicini si somigliano."), s2); box.appendChild(d);
    if (G) G.registra($("fe-grafico"), disegnaFirma, { titolo: "Consumo e temperatura esterna", adatta: true }); else disegnaFirma($("fe-grafico"), { larghezza: 520 });
    mostraLontani(gg);
  }
  function avvisiFirma(gg, q) {
    const out = [], o = st.ris.o, nomi = PERIODI[o.periodo];
    out.push(`Modello ${gg[0].F.scelta === "automatica" ? "scelto in automatico" : "scelto da te"}. Intervalli al 95 %.${st.ris.P.scartati ? ` ${piu(st.ris.P.scartati, `${nomi[1]} scartat${"ora settimana".includes(nomi[1]) ? "a" : "o"}`, `${nomi[2]} scartat${"ora settimana".includes(nomi[1]) ? "e" : "i"}`)} con meno del ${fmt(100 * o.copertura)} % delle ore.` : ""}`);
    if (q) out.push(`Secondo la firma il consumo del periodo è per il ${fmt(q.base)} % base, ${fmt(q.risc)} % riscaldamento e ${fmt(q.raffr)} % raffrescamento.`);
    if (gg.some((g) => g.F.modello === "retta")) out.push("La firma è una retta: nei dati non si vede una temperatura sopra o sotto la quale il consumo smette di cambiare. Qui la base è il valore della retta a 0 °C, non il consumo senza clima.");
    const b = gg.filter((g) => g.F.r2 < 0.5); if (b.length) out.push(`${gg.length > 1 ? `${b.map((g) => g.nome).join(" e ")}: l` : "L"}a temperatura spiega meno di metà delle differenze fra ${o.periodo === "ora" ? "un'ora e l'altra" : `${nomi[1] === "settimana" ? "una" : "un"} ${nomi[1]} e l'altr${nomi[1] === "settimana" ? "a" : "o"}`}: contano di più orari, occupazione o processi.${o.periodo === "ora" ? " Prova con il giorno o la settimana." : ""}`);
    if (gg.some((g) => g.F.rho > 0.5 && o.periodo !== "ora")) out.push("Gli scarti restano dello stesso segno per molti periodi di fila: qualcosa può essere cambiato nel tempo (orari, impianti). Confronta due anni qui sotto.");
    if (o.periodo === "ora") out.push("Ora per ora l'edificio risponde in ritardo alla temperatura: la firma oraria mostra gli orari, per le pendenze è meglio il giorno o la settimana.");
    return out;
  }
  function mostraLontani(gg) {
    const box = $("fe-lontani"), l = gg.flatMap((g) => g.tutti.filter((p) => g.L.has(`${p.k}|${g.g}`)).map((p) => ({ g, p, s: Math.abs(p.y - F.valore(g.F, p.t)) }))).sort((a, b) => b.s - a.s); if (!l.length) return;
    const d = h("details"), n = l.filter((x) => st.fuori.has(`${x.p.k}|${x.g.g}`)).length, k = fattore(); d.open = !!st.lontaniAperti; d.addEventListener("toggle", () => { st.lontaniAperti = d.open; });
    d.appendChild(h("summary", null, `${piu(l.length, "punto lontano", "punti lontani")} dalla firma${n ? `, ${fmt(n)} esclus${n === 1 ? "o" : "i"}` : l.length === 1 ? ", contato lo stesso" : ", contati lo stesso"}`));
    const tutti = h("button", "bottone secondario piccolo", n === l.length ? "Rimettili tutti" : "Escludili tutti"); tutti.type = "button"; tutti.addEventListener("click", () => { l.forEach((x) => { const c = `${x.p.k}|${x.g.g}`; if (n === l.length) st.fuori.delete(c); else st.fuori.add(c); }); calcola(); });
    const t = h("table", "fe-tab"), th = t.createTHead().insertRow(), b = t.createTBody(); ["Periodo", "T (°C)", `Misurato (${unita()})`, "Dalla firma", "Escludi"].forEach((x) => th.appendChild(h("th", null, x)));
    l.slice(0, 40).forEach(({ g, p }) => { const r = b.insertRow(), c = `${p.k}|${g.g}`, i = h("input"), td = h("td"); i.type = "checkbox"; i.checked = st.fuori.has(c); i.setAttribute("aria-label", `Escludi ${nomePeriodo(p, st.ris.o.periodo)}`); i.addEventListener("change", () => { if (i.checked) st.fuori.add(c); else st.fuori.delete(c); calcola(); }); td.appendChild(i);
      r.append(h("th", null, nomePeriodo(p, st.ris.o.periodo) + (gg.length > 1 ? ` (${g.nome})` : "")), h("td", null, fmt(p.t, 1)), h("td", null, fmt(p.y * k, cifre(p.y * k))), h("td", null, fmt(F.valore(g.F, p.t) * k, cifre(p.y * k))), td); });
    const s = h("div", "tabella-scorre"); s.appendChild(t); d.append(h("p", "aiuto", `Scarto oltre 3,5 volte quello tipico${l.length > 40 ? "; qui i 40 più grandi" : ""}. Prima di escluderli cerca il motivo: chiusure, guasti, feste.`), tutti, s); box.appendChild(d);
  }

  // ------------------------------------------------------------------ grafici
  function tacche(a, b, n) { const p = 10 ** Math.floor(Math.log10((b - a) / n || 1)), q = (b - a) / n / p, s = p * (q > 5 ? 10 : q > 2 ? 5 : q > 1 ? 2 : 1), out = []; for (let i = Math.ceil(a / s - 1e-9); i * s <= b + 1e-9 * s; i++) out.push(i * s || 0); return { v: out, d: Math.max(0, -Math.floor(Math.log10(s) + 1e-9)) }; }
  function telaio(dest, mis, H0, aria, x0, x1, y0, y1, ex, ey) {
    const W = Math.max(280, (mis && mis.larghezza) || 520), H = mis && mis.riquadro ? mis.altezza : H0, svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": aria }, dest), ty = tacche(y0, y1, 5), sx = 16 + 7 * Math.max(...ty.v.map((v) => fmt(v, ty.d).length)), dx = 12, su = 24, gi = 40;
    const X = (v) => sx + (W - sx - dx) * (v - x0) / (x1 - x0 || 1), Y = (v) => su + (H - su - gi) * (1 - (v - y0) / (y1 - y0 || 1)), tx = tacche(x0, x1, W < 420 ? 5 : 8);
    for (const v of ty.v) { el("line", { x1: sx, x2: W - dx, y1: Y(v), y2: Y(v), stroke: "var(--linea)" }, svg); el("text", { x: sx - 6, y: Y(v) + 4, "text-anchor": "end", "font-size": 12, fill: "var(--tenue)" }, svg).textContent = fmt(v, ty.d); }
    for (const v of tx.v) el("text", { x: X(v), y: H - gi + 17, "text-anchor": "middle", "font-size": 12, fill: "var(--tenue)" }, svg).textContent = fmt(v, tx.d);
    el("text", { x: W - dx, y: H - 6, "text-anchor": "end", "font-size": 12, fill: "var(--tenue)" }, svg).textContent = ex; el("text", { x: 4, y: 13, "font-size": 12, fill: "var(--tenue)" }, svg).textContent = ey;
    return { svg, X, Y, W, H, area: [sx, su, W - dx, H - gi] };
  }
  function legenda(dest, voci) { const l = h("div", "fe-legenda"); for (const [c, t, forma] of voci) { const s = h("span"), i = h("i", `fe-${forma || "punto"}`); i.style.setProperty("--c", c); s.append(i, t); l.appendChild(s); } dest.appendChild(l); }
  function disegnaFirma(dest, mis) {
    const gg = st.ris.gruppi.filter((g) => g.F), k = fattore(), u = unita(), per = st.ris.o.periodo, tutti = gg.flatMap((g) => g.tutti), Tm = Math.min(...tutti.map((p) => p.t)), TM = Math.max(...tutti.map((p) => p.t));
    let ym = Math.max(...tutti.map((p) => p.y)) * k, y0 = Math.min(0, ...tutti.map((p) => p.y * k)); const tagliati = [];
    // un picco solo non deve schiacciare il grafico: oltre 1,6 volte il 99,5° percentile il punto si disegna sul bordo
    const o = Float64Array.from(tutti, (p) => p.y * k).sort(), lim = 1.6 * F.quantile(o, 0.995); if (tutti.length > 20 && ym > lim) ym = lim;
    const A = telaio(dest, mis, 300, `Firma energetica: potenza media e temperatura esterna, ${fmt(tutti.length)} punti`, Tm - 0.5, TM + 0.5, y0, ym * 1.04 || 1, "temperatura esterna media (°C)", u), { svg, X, Y } = A;
    const raggio = tutti.length > 3000 ? 1.4 : tutti.length > 500 ? 2 : 3.4, punti = [], P = (p) => { const y = p.y * k; if (y > ym * 1.04) { tagliati.push(p); return Y(ym * 1.04) + 5; } return Y(y); };
    gg.forEach((g) => {
      let d = "", via = "", lon = ""; const cerchio = (x, y, r) => `M${(x - r).toFixed(1)} ${y.toFixed(1)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
      for (const p of g.tutti) { const c = `${p.k}|${g.g}`, x = X(p.t), y = P(p); if (g.L.has(c)) { if (st.fuori.has(c)) via += `M${x - 4} ${y - 4}l8 8m0 -8l-8 8`; else { d += cerchio(x, y, raggio); lon += cerchio(x, y, raggio + 3); } } else d += cerchio(x, y, raggio); }
      el("path", { d, fill: COLORI[g.g], "fill-opacity": tutti.length > 3000 ? 0.28 : 0.55, class: "fe-punti" }, svg); if (lon) el("path", { d: lon, fill: "none", stroke: "var(--attenzione)", "stroke-width": 1.6, class: "fe-lontano" }, svg); if (via) el("path", { d: via, fill: "none", stroke: "var(--tenue)", "stroke-width": 1.6, class: "fe-escluso" }, svg);
    });
    gg.forEach((g) => {
      const f = g.F, ts = [Tm, TM, f.th, f.tc].filter((x) => x !== null && x >= Tm && x <= TM).sort((a, b) => a - b), passi = Array.from({ length: 41 }, (_, i) => Tm + (TM - Tm) * i / 40);
      if (f.cov) { const e = (T) => { const d = F.derivate(f, T); let s = 0; d.forEach((a, i) => d.forEach((b, j) => { s += a * b * f.cov[i][j]; })); return f.t95 * Math.sqrt(Math.max(0, s)); }, q = (s) => passi.map((T) => `${X(T).toFixed(1)},${Math.min(A.area[3], Math.max(A.area[1] - 8, Y((F.valore(f, T) + s * e(T)) * k))).toFixed(1)}`); el("polygon", { points: [...q(1), ...q(-1).reverse()].join(" "), fill: COLORI[g.g], "fill-opacity": 0.16 }, svg); }
      el("polyline", { points: ts.map((T) => `${X(T).toFixed(1)},${Y(F.valore(f, T) * k).toFixed(1)}`).join(" "), fill: "none", stroke: "var(--foglio)", "stroke-width": 5 }, svg);
      el("polyline", { points: ts.map((T) => `${X(T).toFixed(1)},${Y(F.valore(f, T) * k).toFixed(1)}`).join(" "), fill: "none", stroke: COLORI[g.g], "stroke-width": 2.6, "stroke-dasharray": g.g ? "8 4" : "none", class: "fe-linea" }, svg);
    });
    if (tutti.length <= 400) gg.forEach((g) => g.tutti.forEach((p) => { const y = Math.min(p.y * k, ym * 1.04); punti.push({ x: X(p.t), titolo: nomePeriodo(p, per) + (gg.length > 1 ? `, ${g.nome}` : ""), segni: [[X(p.t), Y(y), COLORI[g.g]]],
      righe: [[null, `temperatura: ${fmt(p.t, 1)} °C`], [COLORI[g.g], `misurato: ${fmt(p.y * k, cifre(p.y * k))} ${u}`], [null, `dalla firma: ${fmt(F.valore(g.F, p.t) * k, cifre(p.y * k))} ${u}`]] }); }));
    else for (let T = Math.ceil(Tm); T <= TM; T++) { const r = []; gg.forEach((g) => { const v = g.tutti.filter((p) => Math.abs(p.t - T) <= 0.5); if (v.length) r.push([COLORI[g.g], `${gg.length > 1 ? `${g.nome}: ` : ""}media ${fmt(k * v.reduce((s, p) => s + p.y, 0) / v.length, 1)} ${u} (${fmt(v.length)} punti)`]); r.push([null, `dalla firma: ${fmt(k * F.valore(g.F, T), 1)} ${u}`]); }); punti.push({ x: X(T), titolo: `intorno a ${fmt(T)} °C`, segni: gg.map((g) => [X(T), Y(k * F.valore(g.F, T)), COLORI[g.g]]), righe: r }); }
    if (G && !(mis && mis.immagine)) G.osserva(svg, punti.sort((a, b) => a.x - b.x), { area: A.area });
    const voci = gg.flatMap((g) => [[COLORI[g.g], gg.length > 1 ? g.nome : fonte() === "letture" ? "periodi fra due letture" : PERIODI[per][2]], [COLORI[g.g], `firma${gg.length > 1 ? ` ${g.nome}` : ""}, con l'intervallo`, g.g ? "tratteggio" : "linea"]]);
    if (gg.some((g) => g.L.size)) voci.push(["var(--attenzione)", "punti lontani", "anello"]); if (tagliati.length) voci.push(["var(--tenue)", `${piu(tagliati.length, "punto fuori scala, sul bordo", "punti fuori scala, sul bordo")} in alto`, "nota"]);
    if (!(mis && mis.immagine)) legenda(dest, voci); return voci;
  }
  function disegnaDurata(dest, mis, D, soglia, u, colore, nome) {
    const o = D.ordinati, n = o.length, basso = Math.min(0, o[n - 1]), W0 = Math.max(280, (mis && mis.larghezza) || 520);
    // poche ore di picco oltre 1,6 volte il 99,5° percentile restano fuori scala: la curva si deve leggere
    const lim = 1.6 * o[Math.floor(0.005 * n)], tagliata = o[0] > lim && lim > 0, alto = (tagliata ? lim : o[0]) * 1.02 || 1, A = telaio(dest, mis, 210, `Curva di durata: ${nome}`, 0, n, basso, alto, "ore, dal valore più alto", u), { svg, X } = A, Y = (v) => A.Y(Math.min(v, alto)), passo = Math.max(1, Math.floor(n / Math.min(1200, 2 * W0))), pt = [];
    for (let i = 0; i < n; i += passo) pt.push(`${X(i).toFixed(1)},${Y(o[i]).toFixed(1)}`); pt.push(`${X(n).toFixed(1)},${Y(o[n - 1]).toFixed(1)}`);
    if (D.sopra) { const s = [`${X(0)},${Y(Math.max(basso, soglia))}`]; for (let i = 0; i < D.sopra; i += passo) s.push(`${X(i).toFixed(1)},${Y(o[i]).toFixed(1)}`); s.push(`${X(D.sopra).toFixed(1)},${Y(Math.max(basso, soglia))}`); el("polygon", { points: s.join(" "), fill: colore, "fill-opacity": 0.2 }, svg); }
    el("polyline", { points: pt.join(" "), fill: "none", stroke: colore, "stroke-width": 2.2, class: "fe-durata" }, svg);
    if (soglia >= basso && soglia <= alto) el("line", { x1: A.area[0], x2: A.area[2], y1: Y(soglia), y2: Y(soglia), stroke: "var(--segno)", "stroke-dasharray": "6 4", "stroke-width": 1.6 }, svg);
    if (G && !(mis && mis.immagine)) G.osserva(svg, Array.from({ length: 101 }, (_, i) => Math.min(n - 1, Math.round(i * n / 100))).map((i) => ({ x: X(i), titolo: `${fmt(i)} ore (${fmt(100 * i / n)} % del tempo)`, segni: [[X(i), Y(o[i]), colore]], righe: [[colore, `almeno ${fmt(o[i], 1)} ${u}`]] })), { area: A.area });
    const voci = [[colore, nome, "linea"], ["var(--segno)", "soglia", "tratteggio"], ...(tagliata ? [["var(--tenue)", `massimo fuori scala: ${fmt(o[0], 1)} ${u}`, "nota"]] : [])];
    if (!(mis && mis.immagine)) legenda(dest, voci); return voci;
  }
  function mostraDurata() {
    const box = $("fe-durata"), no = $("fe-durata-perche"), si = fonte() === "curva" && !!st.S; box.hidden = !si; no.hidden = si; st.durata = null;
    if (!si) { no.textContent = !conCurva() ? "Con bollette e letture non si può: serve una curva oraria o quartoraria." : "Compare dopo aver caricato la curva."; return; }
    const v = Float64Array.from(st.S.v, (x, i) => (st.escluse && st.escluse[i] ? NaN : x)), prova = F.durata(v, 0), u = vettore().p; if (!prova) return;
    if (st.sogliaPer !== st.S) { const s = $("fe-soglia"); if (!s.value || st.sogliaPer) { const x = prova.media, d = 10 ** Math.floor(Math.log10(x || 1)); s.value = String(Math.round(x / d * 2) / 2 * d || 1).replace(/(\.\d{3})\d+$/, "$1").replace(".", ","); } st.sogliaPer = st.S; }
    const so = numero("fe-soglia") ?? 0, sT = numero("fe-soglia-t") ?? 15, D = F.durata(v, so), T = st.T ? F.durata(Array.from(st.T).filter((x, i) => Number.isFinite(v[i])), sT) : null;
    st.durata = { D, T, soglia: so, sogliaT: sT }; $("fe-soglia-u").textContent = u;
    $("fe-durata-esito").textContent = `Sopra ${fmt(so, 2, 0)} ${u}: ${fmt(D.sopra)} ore su ${fmt(D.n)} (${fmt(D.percento, 1)} %), con ${fmt(D.energia_sopra)} ${vettore().u}. Massimo ${fmt(D.massimo, 1)}, media ${fmt(D.media, 1)}, minimo ${fmt(D.minimo, 1)} ${u}.`;
    $("fe-durata-t-esito").textContent = T ? `Sopra ${fmt(sT, 1, 0)} °C: ${fmt(T.sopra)} ore (${fmt(T.percento, 1)} %); a ${fmt(sT, 1, 0)} °C o meno: ${fmt(T.n - T.sopra)} ore.` : "— Manca la temperatura del comune.";
    const reg = (id, X, s, uu, c, nome) => { const b = $(id); if (!X) { b.replaceChildren(); return; } if (G) G.registra(b, (d, m) => { disegnaDurata(d, m, X, s, uu, c, nome); }, { titolo: `Curva di durata: ${nome}`, adatta: true }); else disegnaDurata(b, { larghezza: 520 }, X, s, uu, c, nome); };
    reg("fe-grafico-durata", D, so, u, "var(--primario)", "carico"); reg("fe-grafico-durata-t", T, sT, "°C", "var(--serie-3)", "temperatura esterna");
  }

  // ------------------------------------------------------------------ consumo normalizzato sul clima
  function estremi() {
    if (fonte() === "curva") return st.S ? [st.S.inizio, st.S.inizio + st.S.n * ORA] : null;
    if (fonte() === "letture") return estremiLetture();
    const b = bollette().map((x) => x.mese).sort(); if (!b.length) return null; const f = b[b.length - 1]; return [F.daCivile(+b[0].slice(0, 4), +b[0].slice(5, 7), 1, 0), F.daCivile(+f.slice(0, 4) + (f.slice(5, 7) === "12" ? 1 : 0), +f.slice(5, 7) % 12 + 1, 1, 0)];
  }
  function proponiDate() {
    const e = estremi(), k = e && `${fonte()}|${e}`; if (!e || st.date === k) return; st.date = k;
    // gli ultimi dodici mesi contro i dodici prima
    const f = locale(e[1]), piu12 = (n) => F.daCivile(f.getUTCFullYear() - n, f.getUTCMonth() + 1, f.getUTCDate(), 0), m1 = piu12(1), m2 = piu12(2), due_ = e[0] <= m2 + 60 * GIORNO;
    $("fe-es-da").value = iso(Math.max(e[0], m1)); $("fe-es-a").value = iso(e[1] - ORA); $("fe-rif-da").value = due_ ? iso(Math.max(e[0], m2)) : ""; $("fe-rif-a").value = due_ ? iso(m1 - ORA) : "";
  }
  function climaNormale() {
    // periodi dello stesso tipo sugli ultimi dieci anni di temperatura
    const o = opzioni(), M = st.meteo, k = `${M.chiave}|${o.periodo}|${o.giorni}|${o.sabato}`;
    if (!st.clima.has(k)) { const n = Math.min(M.t.length, 87660), i = M.t.length - n; st.clima.set(k, { ...F.periodi({ inizio: M.inizio + i * ORA, n, v: new Float64Array(n) }, M.t.subarray ? M.t.subarray(i) : M.t.slice(i), { ...o, copertura: 0.9 }), anni: n / 8766 }); }
    return st.clima.get(k);
  }
  function mostraConfronto() {
    const box = $("fe-confronto"); box.replaceChildren(); st.confronto = null; if (!st.ris.buono) { box.appendChild(h("p", "aiuto", `— ${perche()}`)); return; }
    const d = { rd: daIso($("fe-rif-da").value), ra: daIso($("fe-rif-a").value, 1), ed: daIso($("fe-es-da").value), ea: daIso($("fe-es-a").value, 1) }, u = vettore().u, buoni = (P) => P.punti.filter((p) => !st.fuori.has(`${p.k}|${p.g}`));
    const fa = (a, b) => (a !== null && b !== null && a < b ? buoni(punti(a, b)) : null), RI = fa(d.rd, d.ra), ES = fa(d.ed, d.ea), per = (P, g) => (P || []).filter((p) => p.g === g), firme = (P) => [0, 1].map((g) => ({ g, F: per(P, g).length ? F.adatta(per(P, g), modello()) : null })).filter((x) => x.F);
    const fr = RI ? firme(RI) : [], fe = ES ? firme(ES) : [], N = climaNormale(), norma = (f) => (f.length && [0, 1].every((g) => !per(N.punti, g).length || f.some((x) => x.g === g)) ? F.consumoNormale(f.map((x) => ({ F: x.F, punti: per(N.punti, x.g) }))) : null);
    const nr = norma(fr), ne = norma(fe), sovrapposti = RI && ES && d.rd < d.ea && d.ed < d.ra, K = fr.length && ES && ES.length && !sovrapposti && ES.every((p) => fr.some((x) => x.g === p.g)) ? F.confronta(fr.map((x) => ({ F: x.F, punti: per(ES, x.g) }))) : null, avvisi = [];
    const C1 = h("div", "fe-cifre"), cifra = (v, n) => { const x = h("div", "fe-cifra"); x.append(h("b", null, v), h("span", null, n)); C1.appendChild(x); }, segno = (x, dd) => `${x < 0 ? "−" : "+"}${fmt(Math.abs(x), dd)}`;
    if (K) { cifra(`${segno(K.percento, 1)} % ± ${fmt(K.incertezza_percento, 1)}`, "a parità di clima"); cifra(`${segno(K.differenza, 0)} ${u}`, "rispetto al riferimento"); }
    else cifra("—", "differenza a parità di clima");
    box.appendChild(C1);
    if (sovrapposti) avvisi.push("I due periodi si sovrappongono: spostane uno."); else if (!K) avvisi.push(RI && RI.length ? (ES && ES.length ? "Nel riferimento ci sono troppo pochi periodi per una firma." : "Scegli un periodo in esame con dei dati.") : "Scegli un periodo di riferimento con i dati: per il confronto servono di solito due anni.");
    if (K) {
      avvisi.push(K.significativa ? `La differenza supera l'incertezza: con lo stesso clima il periodo in esame ha consumato ${K.differenza < 0 ? "meno" : "più"} del riferimento.` : "La differenza sta dentro l'incertezza: da questi dati non si può dire che il consumo sia cambiato.");
      const T = (P) => P.map((p) => p.t), a = T(RI), b = T(ES), fuori = b.filter((x) => x < Math.min(...a) - 1 || x > Math.max(...a) + 1).length; if (fuori) avvisi.push(`${piu(fuori, "periodo in esame ha", "periodi in esame hanno")} temperature mai viste nel riferimento: lì la firma è prolungata oltre i dati.`);
      const ore = RI.reduce((s, p) => s + p.ore, 0) / 24; if (ore < 300) avvisi.push(`Il riferimento ha solo ${fmt(ore)} giorni di dati: meglio un anno intero.`);
    }
    const righe = [["Consumo del periodo in esame", K ? `${fmt(K.reale)} ${u}` : "—"], ["Consumo atteso dal riferimento, stesso clima", K ? `${fmt(K.atteso)} ± ${fmt(K.incertezza)} ${u}` : "—"], [`Riferimento in un anno con il clima medio (${fmt(N.anni)} anni)`, nr ? `${fmt(nr.valore)} ± ${fmt(nr.incertezza)} ${u}` : "—"], [`In esame in un anno con il clima medio (${fmt(N.anni)} anni)`, ne ? `${fmt(ne.valore)} ± ${fmt(ne.incertezza)} ${u}` : "—"]];
    const t = h("table", "fe-tab"), b = t.createTBody(); righe.forEach(([a, v]) => { const r = b.insertRow(), x = h("th", null, a); x.scope = "row"; r.append(x, h("td", null, v)); }); const s = h("div", "tabella-scorre"); s.dataset.titolo = "Consumo normalizzato sul clima"; s.appendChild(t); box.appendChild(s); avvisi.forEach((x) => box.appendChild(h("p", "aiuto", x)));
    st.confronto = { K, nr, ne, righe, avvisi, date: ["fe-rif-da", "fe-rif-a", "fe-es-da", "fe-es-a"].map((i) => $(i).value) };
  }

  // ------------------------------------------------------------------ CSV e report
  const it = (x, d = 4) => (x === null || x === undefined || !Number.isFinite(x) ? "" : String(+x.toFixed(d)).replace(".", ","));
  const itData = (s) => (s ? s.split("-").reverse().join("/") : "—");
  function salva(testo, nome) { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff", testo], { type: "text/csv;charset=utf-8" })); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); }
  const provenienza = () => [st.esempio && fonte() === "curva" ? "DATI SINTETICI DI ESEMPIO: curva e temperatura inventate" : `Consumi: ${{ curva: "curva di carico", bollette: "bollette", letture: "letture con le date" }[fonte()]} dell'utente (${vettore().nome})`, st.meteo.fonte];
  const testoScelte = () => { const o = st.ris.o; return `Periodo: ${fonte() === "letture" ? "fra una lettura e l'altra" : PERIODI[o.periodo][1]}; giorni: ${o.giorni}${o.giorni === "insieme" ? "" : ` (sabato ${o.sabato})`}; ore minime per periodo: ${fmt(100 * o.copertura)} %`; };
  const escluse = () => st.controlli.filter((c) => c.escludibile && st.escludi.get(c.id)).map((c) => `${TESTI[c.id](c.dati)[0].toLowerCase()} (${fmt(c.ore.length)} ore)`);
  function csvFirma() {
    const gg = st.ris.gruppi, out = ["# Firma energetica con la temperatura - EuGEnio, https://eugenio.statocritico.it", ...provenienza().map((x) => `# ${x}`), `# ${testoScelte()}`, `# Ore escluse dall'utente: ${escluse().join(", ") || "nessuna"}`];
    gg.filter((g) => g.F).forEach((g) => righeFirma().forEach(([n, f]) => out.push(`# ${g.nome} - ${n}: ${f(g)}`)));
    st.controlli.forEach((c) => { const [n, t] = TESTI[c.id](c.dati); out.push(`# Controllo - ${n}: ${ESITI[c.esito][0]}. ${t}`); });
    if (st.confronto) out.push(`# Riferimento ${itData(st.confronto.date[0])} - ${itData(st.confronto.date[1])}, in esame ${itData(st.confronto.date[2])} - ${itData(st.confronto.date[3])}`, ...st.confronto.righe.map(([a, b]) => `# ${a}: ${b}`));
    out.push(`periodo;inizio;giorni;ore_valide;ore_periodo;temperatura_C;consumo_${vettore().u};potenza_media_${vettore().p.replace("/", "_")};dalla_firma;scarto;punto`);
    gg.forEach((g) => g.tutti.forEach((p) => { const y = g.F ? F.valore(g.F, p.t) : null, c = `${p.k}|${g.g}`; out.push([nomePeriodo(p, st.ris.o.periodo), dataIt(p.da), g.nome, p.ore, p.attese, it(p.t, 2), it(p.e), it(p.y), it(y), it(y === null ? null : p.y - y), g.L.has(c) ? (st.fuori.has(c) ? "lontano, escluso" : "lontano, usato") : "usato"].join(";")); }));
    return out.join("\r\n") + "\r\n";
  }
  function csvDurata() {
    const { D, T } = st.durata; return [`# Curve di durata - EuGEnio, https://eugenio.statocritico.it`, ...provenienza().map((x) => `# ${x}`), `ore;carico_${vettore().p.replace("/", "_")};temperatura_C`, ...Array.from(D.ordinati, (x, i) => `${i + 1};${it(x)};${T && i < T.n ? it(T.ordinati[i], 1) : ""}`)].join("\r\n") + "\r\n";
  }
  // SVG autonomo con i colori di stampa (tema chiaro), messi e tolti nello stesso istante
  function svgStampa(disegna, titolo, altezza) {
    const r = document.documentElement, tema = r.dataset.theme, vestito = r.dataset.vestito, ferma = h("style"), box = h("div"); ferma.textContent = "*{transition:none!important}"; box.style.cssText = "position:absolute;left:-99999px;top:0;width:900px"; document.head.appendChild(ferma); document.body.appendChild(box); r.dataset.theme = "light"; delete r.dataset.vestito;
    try {
      const voci = disegna(box, { larghezza: 900, altezza, riquadro: true, immagine: true }) || [], svg = box.querySelector("svg"), colore = (v) => { const s = h("span"); s.style.color = v; box.appendChild(s); const c = getComputedStyle(s).color; s.remove(); return c; }, esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
      svg.querySelectorAll("*").forEach((e) => { const s = getComputedStyle(e); for (const k of ["fill", "stroke"]) if (e.style.getPropertyValue(k)) { e.setAttribute(k, s.getPropertyValue(k)); e.style.removeProperty(k); } e.removeAttribute("style"); e.removeAttribute("class"); });
      let x = 14; const cont = voci.map(([c, n, forma]) => { const k = colore(c), s = (forma === "linea" || forma === "tratteggio" ? `<line x1="${x}" x2="${x + 20}" y1="${altezza + 48}" y2="${altezza + 48}" stroke="${k}" stroke-width="2.6"${forma === "tratteggio" ? ' stroke-dasharray="6 4"' : ""}/>` : forma === "nota" ? "" : `<circle cx="${x + 10}" cy="${altezza + 48}" r="5" ${forma === "anello" ? `fill="none" stroke="${k}" stroke-width="1.6"` : `fill="${k}"`}/>`) + `<text x="${x + 26}" y="${altezza + 52}" font-size="12" fill="#333333">${esc(n)}</text>`; x += n.length * 6.6 + 46; return s; });
      return `<svg xmlns="http://www.w3.org/2000/svg" width="900" height="${altezza + 64}" viewBox="0 0 900 ${altezza + 64}" font-family="Hanken Grotesk, Arial, Helvetica, sans-serif"><rect width="900" height="${altezza + 64}" fill="#ffffff"/><text x="14" y="22" font-size="16" font-weight="700" fill="#1a1a1a">${esc(titolo)}</text><g transform="translate(0 32)">${new XMLSerializer().serializeToString(svg).replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "")}</g>${cont.join("")}</svg>`;
    } finally { if (tema === undefined) delete r.dataset.theme; else r.dataset.theme = tema; if (vestito !== undefined) r.dataset.vestito = vestito; box.remove(); void r.offsetWidth; ferma.remove(); }
  }
  const base64 = (t) => { const b = new TextEncoder().encode(t); let s = ""; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s); };
  function perReport() {
    if (!st.ris || !st.ris.buono) return null;
    const gg = st.ris.gruppi.filter((g) => g.F), con = $("fe-con-valori").checked, K = st.confronto, q = quote(gg), x = { sintetico: st.esempio && fonte() === "curva", scelte: testoScelte(), provenienza: provenienza(), escluse: escluse(), gruppi: gg.map((g) => g.nome), righe: righeFirma().map(([n, f]) => [n, ...gg.map(f)]), avvisi: avvisiFirma(gg, q),
      controlli: st.controlli.map((c) => { const [n, t, f] = TESTI[c.id](c.dati); return [n, ESITI[c.esito][0], t, st.escludi.get(c.id) && c.escludibile ? `Escluse ${fmt(c.ore.length)} ore.` : f]; }),
      confronto: K ? { riferimento: K.date.slice(0, 2).map(itData).join(" – "), esame: K.date.slice(2).map(itData).join(" – "), righe: [...K.righe, ["Differenza a parità di clima", K.K ? `${fmt(K.K.percento, 1)} % ± ${fmt(K.K.incertezza_percento, 1)}` : "—"]], avvisi: K.avvisi } : null, durata: st.durata ? [$("fe-durata-esito").textContent, $("fe-durata-t-esito").textContent] : [] };
    if (con && st.ris.P.punti.length <= 1500) { const per = st.ris.o.periodo; x.punti = { intestazioni: ["Periodo", "Giorni", "Temperatura (°C)", `Potenza media (${vettore().p})`, "Dalla firma", "Punto"], righe: gg.flatMap((g) => g.tutti.map((p) => [nomePeriodo(p, per), g.nome, p.t, p.y, F.valore(g.F, p.t), g.L.has(`${p.k}|${g.g}`) ? (st.fuori.has(`${p.k}|${g.g}`) ? "lontano, escluso" : "lontano") : ""])) }; }
    if (con) x.figure = [["Consumo e temperatura esterna", (d, m) => disegnaFirma(d, m), 420], ...(st.durata ? [["Curva di durata del carico", (d, m) => disegnaDurata(d, m, st.durata.D, st.durata.soglia, vettore().p, "var(--primario)", "carico"), 320]] : [])].map(([t, f, a]) => ({ titolo: t, svg: base64(svgStampa(f, t, a)) }));
    return x;
  }
  function completaReport(r) {                       // aggiunge la firma al corpo del report della pagina
    if (window.EUGENIO_CONSUMI_PAGINA) window.EUGENIO_CONSUMI_PAGINA.report(r);
    const x = perReport(); if (!x) return r; const { figure, ...f } = x; r.firma_temperatura = f; if (figure) r.immagini = [...(r.immagini || []), ...figure];
    r.fonti = [...(r.fonti || []), ...(x.sintetico ? [] : [st.meteo.fonte])]; return r;
  }

  // ------------------------------------------------------------------ collegamenti con la pagina
  let S3 = null, campo = null;
  function scegliComune(c, qui) { if (st.sceltoQui && !qui) return; st.comune = c; if (qui) st.sceltoQui = !!c; if (campo) campo.mostra(c ? c.istat : null); caricaMeteo().then(calcola); }
  (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []).push({
    collega(api) { S3 = api.stato; },
    scelto() { if (S3 && S3.comune && (!st.comune || st.comune.istat !== S3.comune.istat)) scegliComune({ istat: S3.comune.istat, nome: S3.comune.nome }, false); $("fe-copia").hidden = false; },
    report(r) { completaReport(r); },
  });
  if (window.EUGENIO_SCELTA_COMUNE) campo = window.EUGENIO_SCELTA_COMUNE.attacca($("fe-comune"), { suScelta: (c) => scegliComune(c, true) });
  $("fe-carica").addEventListener("change", (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) leggi(f); });
  $("fe-esempio").addEventListener("click", async () => {
    try { const r = await fetch(`${ESEMPIO}${VERSIONE}`); if (!r.ok) throw new Error(r.status); $("fe-vettore").value = "elettricita"; $("fe-fuso").value = "civile"; $("fe-giorni").value = "separati"; $("fe-sabato").value = "festivo"; await leggi({ name: "curva_firma_esempio_sintetico.csv", byte: new Uint8Array(await r.arrayBuffer()) }, { esempio: true }); etichette(); }
    catch { messaggio("fe-msg", "Curva d'esempio non disponibile.", "errore"); }
  });
  $("fe-togli").addEventListener("click", togli);
  $("fe-fuso").addEventListener("change", () => { if (st.file) leggi(st.file, { colonna: st.colonna, esempio: st.esempio }); });
  document.querySelectorAll("input[name=fe-fonte]").forEach((i) => i.addEventListener("change", () => { st.fuori.clear(); preferisci(conCurva() ? "settimana" : "mese"); caricaMeteo().then(calcola); }));
  document.querySelectorAll("input[name=fe-periodo]").forEach((i) => i.addEventListener("change", () => { st.fuori.clear(); calcola(); }));
  ["fe-giorni", "fe-sabato", "fe-modello"].forEach((i) => $(i).addEventListener("change", () => { st.fuori.clear(); calcola(); }));
  const etichette = () => { document.querySelectorAll("#fe-bollette-u, #fe-letture-u").forEach((e) => { e.textContent = vettore().scritta || vettore().u; }); $("fe-soglia-u").textContent = vettore().p; };
  $("fe-vettore").addEventListener("change", () => { etichette(); scala(); calcola(); });
  $("fe-letture").addEventListener("change", () => caricaMeteo().then(calcola));
  $("fe-grandezza").addEventListener("change", calcola);
  ["fe-th", "fe-tc", "fe-copertura", "fe-soglia", "fe-soglia-t", "fe-rif-da", "fe-rif-a", "fe-es-da", "fe-es-a"].forEach((i) => $(i).addEventListener("input", programma));
  $("fe-bollette").addEventListener("change", () => caricaMeteo().then(calcola)); $("fe-bollette").addEventListener("input", () => { if (fonte() === "curva") programma(); });
  $("fe-copia").addEventListener("click", () => {
    const da = $("vettore").value, comb = da === "termica" ? "calore" : da, u = $("unita-consumi").value.trim(), v = { gas: "gas", calore: "calore", elettricita: "elettricita", gpl: "gpl_kg", gasolio: "gasolio_l", olio: "olio", pellet: "pellet", legna: "legna" }[comb];
    if (!$("consumi").value.trim()) { messaggio("fe-msg", "Nel passo «Consumi e firma energetica» non ci sono consumi da copiare.", "attenzione"); return; }
    const A = CO.inKwh(1, u || VETTORI[v].u, comb), k = A.kwh === null ? null : A.kwh / CO.inKwh(1, VETTORI[v].u, comb).kwh;
    if (k === null) { messaggio("fe-msg", `Consumi non copiati: ${A.errore}.`, "attenzione"); return; }
    if (!st.S) $("fe-vettore").value = v; else if (v !== $("fe-vettore").value) { messaggio("fe-msg", `Di là i consumi sono di ${VETTORI[v].nome}, la curva è di ${vettore().nome}.`, "attenzione"); return; }
    $("fe-bollette").value = Math.abs(k - 1) < 1e-9 ? $("consumi").value : $("consumi").value.split(/\r?\n/).map((r) => { const [m, x] = r.split(/[;,\t]/), n = E.numero(x); return n === null ? r : `${m};${String(+(n * k).toFixed(3)).replace(".", ",")}`; }).join("\n"); $("fe-bollette").closest("details").open = true; messaggio("fe-msg", ""); etichette(); caricaMeteo().then(calcola);
  });
  $("fe-csv").addEventListener("click", () => salva(csvFirma(), "firma_energetica.csv"));
  $("fe-csv-durata").addEventListener("click", () => { if (st.durata) salva(csvDurata(), "curva_di_durata.csv"); });
  if (R) R.pulsanti($("fe-report"), { tipo: "edificio", area: "fe-msg-report", messaggio: (t, e) => messaggio("fe-msg-report", t, e ? "errore" : ""), nome: (x) => `firma_energetica.${x}`,
    corpo: () => { if (!st.ris || !st.ris.buono) return null; const r = window.EUGENIO_EDIFICIO3D && window.EUGENIO_EDIFICIO3D.corpoReport(); return r || completaReport({ titolo: "Firma energetica", note: [], fonti: [] }); } });
  if (COL) COL.registra({ chiavi: ["firma_comune"], leggi: () => ({ firma_comune: st.sceltoQui && st.comune ? st.comune.istat : null }),
    applica: async (p) => { const i = p.get("firma_comune"); if (/^\d{6}$/.test(i || "") && window.EUGENIO_SCELTA_COMUNE) { const c = await window.EUGENIO_SCELTA_COMUNE.trova(i); if (c) scegliComune(c, true); } } });
  st.pronto = true; etichette(); calcola();
  window.EUGENIO_FIRMA_PAGINA = { stato: st, fonte, vettore, letture, bollette, punti, opzioni, mezzanotte, caricaMeteo, seguito: (f) => { SEGUITO.push(f); f(); }, leggi, calcola, corpo: () => completaReport({ titolo: "Firma energetica", note: [], fonti: [] }), csvFirma, csvDurata };
})();
