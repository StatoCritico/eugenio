"use strict";
// Trattamento aria › Progetto UTA: la pagina. Il calcolo è tutto in progetto_uta.js (gemello Python aria/progetto.py); i campi
// vengono da progetto_campi.js (fase14-trattamento-aria/progetto_campi.csv). Qui: campi, schema della macchina, diagramma,
// tabelle, giornata tipo e relazione PDF (POST /api/report). Niente dati dell'utente al server, tranne la relazione chiesta.
(function () {
  const U = window.EUGENIO_PROGETTO_UTA, P = window.EUGENIO_PSICRO, G = window.EUGENIO_GRAFICI, CAMPI = U.CAMPI, n = U.formato;
  const fin = Number.isFinite, CHIAVE = "eugenio-aria-progetto-v1", NOMI = { estate: "Estate", inverno: "Inverno" };
  const $ = (id) => document.getElementById(id);
  const h = (tag, cls, testo) => { const e = document.createElement(tag); if (cls) e.className = cls; if (testo !== undefined && testo !== null) e.textContent = testo; return e; };
  const CAMPO = Object.fromEntries(CAMPI.map((c) => [c.nome, c]));
  const STATISTICHE = [["temperatura", "Temperatura, con il bulbo umido di quelle ore"], ["entalpia", "Entalpia, con la temperatura di quelle ore"], ["umidita", "Umidità specifica, con la temperatura di quelle ore"]];
  const DAL_CLIMA = ["quota", "est_t", "est_ur", "inv_t", "inv_ur"];

  // «Perché?»: una frase e la F.A.Q. che la spiega
  const PERCHE = {
    "aria-primaria": ["aria-primaria", "L'aria trasporta poco calore: con la sola aria servono portate grandi. L'aria primaria tratta il solo rinnovo e lascia il resto ai terminali, che usano l'acqua."],
    "aria-esterna": ["aria-primaria", "Tutt'aria esterna vuol dire nessun ricircolo: è la scelta più igienica e la più costosa, perché tutta l'aria va trattata da zero."],
    "retta-ambiente": ["retta-ambiente", "Il latente inclina la retta ambiente, che dice dove deve stare l'aria immessa. La retta non è un trattamento: la macchina ci arriva per un'altra strada."],
    bypass: ["bypass", "Una parte dell'aria passa tra le alette senza toccarle: per questo dalla batteria l'aria non esce mai alla temperatura della superficie."],
    "temperatura-immissione": ["temperatura-immissione", "Più l'aria è fredda, meno ne serve; troppo fredda dà correnti fastidiose e condensa sulle bocchette."],
    "ur-obiettivo": ["ur-obiettivo", "Per abbassare l'umidità la batteria deve raffreddare l'aria sotto la rugiada, poi bisogna riscaldarla: ogni punto in meno costa due volte."],
  };

  // ------------------------------------------------------------------ stato: solo i valori diversi dalla partenza
  const leggiNumero = (t) => { let s = String(t).trim().replace(/\s/g, "").replace("−", "-"); if (/^[-+]?\d{1,3}(\.\d{3})+(,\d*)?$/.test(s)) s = s.replace(/\./g, ""); s = s.replace(",", "."); return /^[-+]?(\d+\.?\d*|\.\d+)$/.test(s) ? Number(s) : NaN; };
  function valido(c, v) {
    if (c.tipo === "numero") return fin(v) && v >= c.min && v <= c.max;
    if (c.tipo === "scelta") return c.scelte.some((s) => s[0] === v);
    return typeof v === "string" && v.length <= 120;
  }
  function pulisci(o) { const out = {}; for (const [k, v] of Object.entries(o || {})) if (CAMPO[k] && valido(CAMPO[k], v) && v !== CAMPO[k].partenza) out[k] = v; return out; }
  function iniziale() {
    const q = new URLSearchParams(location.search);
    if (q.has("dati")) {
      const o = {};
      q.get("dati").split(",").forEach((z) => { const [k, v] = z.split("*"); if (CAMPO[k] && v !== undefined) o[k] = CAMPO[k].tipo === "numero" ? Number(v) : v; });
      return { campi: pulisci(o), statistica: q.get("statistica") || "temperatura", vista: q.get("stagione") === "inverno" ? "inverno" : "estate", istat: q.get("comune") };
    }
    let j = null; try { j = JSON.parse(localStorage.getItem(CHIAVE) || "null"); } catch (e) { /* memoria vietata */ }
    return { campi: pulisci(j && j.campi), statistica: (j && j.statistica) || "temperatura", vista: "estate", istat: (j && j.istat) || null };
  }
  const stato = iniziale();
  if (!STATISTICHE.some((s) => s[0] === stato.statistica)) stato.statistica = "temperatura";
  const salva = () => { try { localStorage.setItem(CHIAVE, JSON.stringify({ campi: stato.campi, statistica: stato.statistica, istat: stato.istat })); } catch (e) { /* idem */ } };
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["dati", "statistica", "stagione"],
    leggi: () => ({ dati: Object.entries(stato.campi).filter(([k]) => CAMPO[k].tipo !== "testo").map(([k, v]) => `${k}*${v}`).join(",") || "partenza",
      statistica: stato.statistica === "temperatura" ? null : stato.statistica, stagione: stato.vista === "inverno" ? "inverno" : null }) });

  // ------------------------------------------------------------------ moduli comuni e clima
  let S = null, L = null, clima = null, chiaveClima = "", giornate = {}, R = null, attesa = 0;
  const D = window.EUGENIO_DIAGRAMMA_ARIA.crea($("diagramma-aria"), { titolo: "Progetto UTA", nomeFile: () => "eugenio-progetto-uta",
    avviso: () => (sintetica() ? "Dati sintetici di prova, non reali." : ""), fonti: () => fonteClima().concat("I numeri sono i punti dello schema della macchina: blu estate, rosso inverno. A = ambiente.") });
  S = window.EUGENIO_SCELTA_ARIA.crea({ mappa: "#mappa", passo: "#scelta-aria" });
  L = window.EUGENIO_SCELTA_ARIA.livelloProgetto("#aria-livello", { subito: false });
  const serie = () => (S.serieReale ? S.serieReale() : S.serie());
  const sintetica = () => !!(S && serie() && serie().sintetica);
  const fonteClima = () => { const s = S && serie(); return s ? [`Serie oraria: ${s.comune || S.stato().comune || ""}, ${s.fonte}${s.licenza && s.licenza !== "—" ? ` (${s.licenza})` : ""}. Le condizioni di progetto sono statistiche della serie, non valori di norma.`] : ["Condizioni esterne di partenza: nessun comune scelto."]; };
  function pressione() {
    const s = serie();
    if (fin(stato.campi.quota)) return P.pressione(stato.campi.quota);
    return s && fin(s.p) ? s.p : P.pressione(U.RISERVA.quota);
  }
  function aggiornaClima(p) {
    const s = serie(), lv = L.valori(), k = s ? `${s.istat}|${s.n}|${s.inizio}|${lv.inverno}|${lv.estate}|${Math.round(p)}` : "";
    if (k === chiaveClima) return;
    chiaveClima = k; clima = null; giornate = {};
    if (!s) return;
    try { const c = P.condizioniProgetto(s.t, s.ur, p, lv); clima = c.inverno ? c : null; } catch (e) { console.error(e); }
    const CA = window.EUGENIO_CLIMA_ARIA;
    if (CA && CA.giornataTipo) for (const st of ["estate", "inverno"]) try { giornate[st] = CA.giornataTipo(s, st, lv[st]); } catch (e) { console.error(e); }
  }
  // valore automatico di un campo lasciato vuoto (clima del comune, altrimenti quello di riserva)
  const arr = (v) => Math.round(v * 10) / 10;
  const condEstiva = (st) => clima && (st === "entalpia" ? clima.entalpia : st === "umidita" ? clima.umidita : clima.estate).stato;
  function automatico(k) {
    if (k === "quota") { const s = serie(); return s && fin(s.quota_m) ? s.quota_m : U.RISERVA.quota; }
    if (clima && k.startsWith("inv_")) return k === "inv_t" ? arr(clima.inverno.t) : arr(Math.min(100, clima.inverno.ur));
    const e = condEstiva(stato.statistica);
    if (e && fin(e.t) && k.startsWith("est_")) return k === "est_t" ? arr(e.t) : arr(Math.min(100, e.ur));
    return U.RISERVA[k];
  }
  const ingressi = () => { const o = { ...stato.campi }; for (const k of DAL_CLIMA) if (!fin(o[k])) o[k] = automatico(k); return o; };

  // ------------------------------------------------------------------ campi
  const uiCampi = [];
  const correnti = () => { const o = U.predefiniti(); return { ...o, ...stato.campi }; };
  const testoCampo = (v) => (fin(v) ? String(Math.round(v * 1e6) / 1e6).replace(".", ",") : "");
  function creaCampo(box, c) {
    const riga = h("div", "progetto-campo"), l = h("label", "aria-campo"), id = `progetto-${c.nome}`; l.htmlFor = id;
    l.appendChild(h("span", null, c.unita ? `${c.etichetta} [${c.unita}]` : c.etichetta));
    let inp;
    if (c.tipo === "scelta") { inp = h("select"); c.scelte.forEach(([v, t]) => { const o = h("option", null, t); o.value = v; inp.appendChild(o); }); } else { inp = h("input"); inp.type = "text"; inp.autocomplete = "off"; if (c.tipo === "numero") inp.inputMode = "decimal"; else inp.className = "progetto-testo"; }
    inp.id = id; inp.dataset.campo = c.nome; inp.title = c.spiegazione;
    l.appendChild(inp); riga.appendChild(l);
    if (c.perche) {
      const [ancora, frase] = PERCHE[c.perche], d = h("details", "progetto-perche"), p = h("p", null, `${frase} `), a = h("a", null, "Leggi la spiegazione");
      a.href = `faq.html#${ancora}`; p.appendChild(a); d.append(h("summary", null, "Perché?"), p); riga.appendChild(d);
    }
    box.appendChild(riga);
    const auto = DAL_CLIMA.includes(c.nome);
    const mostra = () => {
      if (document.activeElement === inp && c.tipo !== "scelta") return;
      const v = stato.campi[c.nome] !== undefined ? stato.campi[c.nome] : c.partenza;
      if (c.tipo === "numero") { inp.value = fin(v) ? testoCampo(v) : auto ? testoCampo(automatico(c.nome)) : ""; inp.classList.toggle("progetto-auto", auto && !fin(v)); if (!auto && c.partenza === null) inp.placeholder = c.nome === "sup_frontale" ? "" : "auto"; } else inp.value = v || "";
      inp.setAttribute("aria-invalid", "false");
    };
    const leggi = () => {
      const t = inp.value.trim();
      if (c.tipo === "numero" && !t && c.partenza === null) { delete stato.campi[c.nome]; inp.setAttribute("aria-invalid", "false"); return cambiato(); }
      const v = c.tipo === "numero" ? leggiNumero(t) : inp.value, ok = valido(c, v);
      inp.setAttribute("aria-invalid", ok ? "false" : "true");
      errore.textContent = ok ? "" : `${c.min !== null ? `Scrivi un valore tra ${n(c.min, c.min % 1 ? 2 : 0)} e ${n(c.max, c.max % 1 ? 2 : 0)}` : "Valore non valido"}: il calcolo usa ancora quello di prima.`;
      if (!ok) return;
      if (v === c.partenza) delete stato.campi[c.nome]; else stato.campi[c.nome] = v;
      inp.classList.remove("progetto-auto"); cambiato();
    };
    const errore = h("p", "progetto-errore"); errore.setAttribute("role", "alert"); riga.appendChild(errore);
    inp.addEventListener(c.tipo === "scelta" ? "change" : "input", leggi);
    inp.addEventListener("blur", () => { errore.textContent = ""; mostra(); });
    uiCampi.push({ c, riga, mostra });
  }
  document.querySelectorAll("[data-campi]").forEach((box) => {
    const [gruppo, prefisso] = box.dataset.campi.split(":"), scelti = CAMPI.filter((c) => c.gruppo === gruppo && (!prefisso || (prefisso === "-" ? !/^(est|inv)_/.test(c.nome) : c.nome.startsWith(prefisso))));
    box.classList.add("aria-campi"); scelti.forEach((c) => creaCampo(box, c));
  });
  document.querySelectorAll("[data-spiega]").forEach((d) => {          // le spiegazioni dei campi, leggibili anche senza mouse
    d.appendChild(h("summary", null, "Che cosa vogliono dire questi dati"));
    const dl = h("dl"); CAMPI.filter((c) => d.dataset.spiega.split(" ").includes(c.gruppo)).forEach((c) => dl.append(h("dt", null, c.etichetta), h("dd", null, c.spiegazione))); d.appendChild(dl);
  });
  const selSt = $("progetto-statistica"); STATISTICHE.forEach(([v, t]) => { const o = h("option", null, t); o.value = v; selSt.appendChild(o); }); selSt.value = stato.statistica;
  selSt.addEventListener("change", () => { stato.statistica = selSt.value; delete stato.campi.est_t; delete stato.campi.est_ur; cambiato(); });
  $("progetto-ripristina").addEventListener("click", () => { DAL_CLIMA.forEach((k) => delete stato.campi[k]); cambiato(); });
  $("progetto-partenza").addEventListener("click", () => { stato.campi = {}; cambiato(); });
  function cambiato() { salva(); clearTimeout(attesa); attesa = setTimeout(calcola, 120); }

  // condizione scritta a mano che nelle ore vere del comune non c'è
  function irreale(k) {
    const a = k === "estate" ? "est" : "inv", CA = window.EUGENIO_CLIMA_ARIA, I = ingressi();
    if (!CA || !CA.avvisoPlausibile || !serie() || (stato.campi[`${a}_t`] === undefined && stato.campi[`${a}_ur`] === undefined)) return "";
    return CA.avvisoPlausibile(serie(), I[`${a}_t`], I[`${a}_ur`]);
  }

  // ------------------------------------------------------------------ calcolo
  function calcola() {
    const p = pressione(); aggiornaClima(p);
    const I = correnti();
    uiCampi.forEach((u) => { u.mostra(); u.riga.hidden = !U.serve(u.c, I); });
    $("progetto-ripristina").hidden = !DAL_CLIMA.some((k) => stato.campi[k] !== undefined);
    $("progetto-clima-nota").textContent = clima ? `Valori in corsivo: dalla serie di ${S.stato().comune || "questo comune"}. Puoi scriverne altri.` : "Senza un comune valgono dei valori di partenza generici. Scegli il comune per avere quelli del posto.";
    $("progetto-irreale").replaceChildren(...["estate", "inverno"].map((k) => [k, irreale(k)]).filter((x) => x[1]).map(([k, t]) => messaggio(["attenzione", t], NOMI[k])));
    try { R = U.calcola(ingressi(), { p, giornate }); } catch (e) { console.error(e); R = null; }
    mostra();
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }

  // ------------------------------------------------------------------ risultati
  const messaggio = ([livello, testo], prima) => { const d = h("div", `messaggio${livello === "info" ? "" : ` ${livello}`}`), t = h("div"); if (prima) t.append(h("b", null, prima)); t.append(testo); d.appendChild(t); return d; };
  function tabella(intest, righe, titolo) {                 // righe: [testo, …] o { celle, forte }
    const sc = h("div", "tabella-scorre"), t = h("table", "mensili progetto-tabella"); sc.dataset.titolo = titolo; t.appendChild(h("caption", "solo-lettori", titolo));
    const tr = t.createTHead().insertRow(); intest.forEach((x, i) => { const e = h("th", i ? "num" : null, x); e.scope = "col"; tr.appendChild(e); });
    const b = t.createTBody();
    righe.forEach((r) => { const c = r.celle || r, u = b.insertRow(); if (r.forte) u.className = "evidenziata"; c.forEach((x, i) => { const e = h(i ? "td" : "th", i ? "num" : null, x); if (!i) e.scope = "row"; u.appendChild(e); }); });
    sc.appendChild(t); return sc;
  }
  const cifra = (v, u, testo, sotto, chiave) => { const c = h("div", "cifra"), b = h("b", null, v); if (chiave) c.dataset.cifra = chiave; if (u) b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, testo)); if (sotto) c.appendChild(h("small", null, sotto)); return c; };
  // una potenza: mai «0 kW» senza dire perché, mai un numero se il calcolo non è riuscito
  const potenza = (s, v, zero) => (!s.possibile ? ["—", ""] : v > 0.005 ? [n(v, v < 10 ? 2 : 1), "kW"] : [zero, ""]);
  const NOMI_B = { fredda_C: "Batteria fredda", fredda_C2: "Batteria sulla miscela", post: "Post-riscaldamento", pre: "Batteria calda" };
  const nomeB = (b, s) => (b.id === "fredda_C" && s.sequenza === "B" ? "Batteria sull'aria esterna" : b.id === "pre" && s.modo === "adiabatica" ? "Preriscaldamento" : NOMI_B[b.id]);
  const fluidi = () => (R.ingressi.glicole === "nessuno" ? "acqua" : `glicole ${R.ingressi.glicole} al ${n(R.ingressi.glicole_percento, 0)} %`);

  // tutte le tabelle, usate dalla pagina, dal CSV e dalla relazione
  const T = {
    portata() {
      const Po = R.portata, r = [];
      if (Po.carico.estate > 0) r.push(["Carico sensibile estivo", Po.carico.estate, "carico_estate"]);
      if (Po.carico.inverno > 0) r.push(["Dispersioni invernali", Po.carico.inverno, "carico_inverno"]);
      if (Po.rinnovo !== null) Po.criteri.forEach((c) => { if (c.V > 0) r.push([{ persone: "Rinnovo per le persone", ricambi: "Rinnovo per i ricambi orari", co2: "Rinnovo per la CO₂" }[c.nome], c.V, `rinnovo_${c.nome}`]); });
      if (Po.comanda === "imposta") r.push(["Scritta a mano", Po.V, "imposta"]);
      return [["Portata necessaria", "m³/h", ""], r.map(([a, v, k]) => ({ celle: [a, n(v, 0), k === Po.comanda ? "comanda" : ""], forte: k === Po.comanda })), "Portata necessaria"];
    },
    origine(k) {
      const s = R[k], o = s.origine, z = (v) => (s.possibile ? n(v, 2) : "—"), tot = [0, 1, 2].map((i) => o.ambiente[i] + o.esterna[i] + o.recupero[i] + o.ventilatore[i]);
      const righe = [["Carico dell'ambiente", ...o.ambiente], ["Carico dell'aria esterna", ...o.esterna], ["Recuperatore", ...o.recupero], ["Ventilatore", ...o.ventilatore]].map(([a, ...v]) => [a, ...v.map(z)]);
      if (k === "estate" && s.possibile && s.post > 0.005) { righe.push(["Post-riscaldamento", n(s.post, 2), n(0, 2), n(s.post, 2)]); tot[0] += s.post; tot[2] += s.post; }
      righe.push({ celle: [k === "estate" ? "Potenza della batteria fredda" : "Calore da fornire (batterie e vapore)", ...(k === "estate" && s.possibile && s.frigo <= 0.005 ? ["", "", "non serve"] : tot.map(z))], forte: true });
      return [[NOMI[k], "Sensibile [kW]", "Latente [kW]", "Totale [kW]"], righe, `Da dove viene la potenza – ${NOMI[k].toLowerCase()}`];
    },
    confronto() {
      const { A, B } = R.confronto, v = (s, x) => (s.possibile ? n(x, 2) : "—");
      const riga = (t, f) => [t, v(A, f(A)), v(B, f(B)), A.possibile && B.possibile ? n(f(B) - f(A), 2) : "—"];
      return [["Estate", "Miscela, poi batteria", "Batteria su aria esterna, poi miscela", "Differenza"], [riga("Potenza frigorifera [kW]", (s) => s.frigo), riga("di cui latente [kW]", (s) => s.frigoLatente), riga("Riscaldamento dopo il freddo [kW]", (s) => s.postTotale), riga("Condensa [kg/h]", (s) => s.condensa)], "Confronto tra le due sequenze estive"];
    },
    punti(k) {
      const s = R[k], r = numeri(s).map((q) => [`${q.n} ${q.nome}`, n(q.stato.t, 1), n(q.stato.ur, 0), n(q.stato.xg, 1), n(q.stato.h, 1), n(q.stato.tdew, 1), n(q.m * q.stato.v * 3600, 0)]);
      return [[`Punto (${NOMI[k].toLowerCase()})`, "T [°C]", "UR [%]", "x [g/kg]", "h [kJ/kg]", "Rugiada [°C]", "Aria [m³/h]"], r, `Punti della macchina – ${NOMI[k].toLowerCase()}`];
    },
    batterie() {
      const r = [], I = R.ingressi, sup = fin(I.sup_frontale);
      for (const k of ["estate", "inverno"]) if (R[k].possibile) R[k].batterie.forEach((b, i) => {
        const a = R.acqua[k] && R.acqua[k][i], q = (v, d) => (a && !a.errore && fin(v) ? n(v, d) : "—"), f = b.tipo === "fredda";
        // la quota coperta dal recupero (condensazione) non passa dall'acqua calda
        const quota = f || !(b.Qt > 0) ? 1 : b.Qacqua / b.Qt;
        r.push([`${nomeB(b, R[k])}, ${NOMI[k].toLowerCase()}`, n(b.Qt, 2), `${n(b.ingresso.t, 1)} → ${n(b.uscita.t, 1)}`, f ? `${n(I.fredda_in, 1)} → ${n(I.fredda_out, 1)}` : `${n(I.calda_in, 1)} → ${n(I.calda_out, 1)}`,
          q(a && a.portataAcqua * quota, 0), q(a && a.lmtd, 1), q(a && a.UA, 2), f ? q(a && a.tAdp, 1) : "", ...(sup ? [q(a && a.velocita, 1)] : [])]);
      });
      return [["Batteria", "Potenza [kW]", "Aria [°C]", "Acqua [°C]", "Portata acqua [l/h]", "ΔT medio log. [K]", "UA [kW/K]", "ADP [°C]", ...(sup ? ["Velocità aria [m/s]"] : [])], r, "Batterie lato acqua"];
    },
    giornata() {
      const e = R.giornate.estate, i = R.giornate.inverno, v = (g, k, o, d) => (g && fin(g.ore[o][k]) ? n(g.ore[o][k], d) : "—");
      return [["Ora", "T estiva [°C]", "Freddo [kW]", "Post-risc. [kW]", "T invernale [°C]", "Caldo [kW]"], Array.from({ length: 24 }, (_, o) => [`${o}:00`, v(e, "t", o, 1), v(e, "frigo", o, 2), v(e, "caldo", o, 2), v(i, "t", o, 1), v(i, "caldo", o, 2)]), "Potenze nella giornata tipo di progetto"];
    },
  };
  // punti numerati: mandata nell'ordine dell'aria, poi ambiente ed espulsione
  function numeri(s) {
    const q = s.punti.map((x, i) => ({ ...x, n: i + 1 }));
    q.push({ id: "A", nome: "ambiente (ripresa)", stato: s.ambiente, m: R.portata.m, n: q.length + 1 });
    q.push({ id: "X", nome: "aria espulsa", stato: s.espulsa, m: R.portata.mOA, n: q.length + 1 });
    return q;
  }
  function avvisi(k) {
    const s = R[k], m = s.motivi.map((c) => U.testo(c, R, s));
    if (k === "estate" && s.possibile && clima && !fin(stato.campi.est_t) && !fin(stato.campi.est_ur) && stato.statistica !== "entalpia" && condEstiva("entalpia")) {
      const e = condEstiva("entalpia"), alt = U.estate(R.ingressi, R.portata, R.p, e, s.sequenza);
      if (alt.possibile && alt.frigo > s.frigo * 1.05 + 0.05) m.push(["attenzione", `Con l'aria più umida la batteria fredda lavora di più: nella condizione di entalpia di progetto (${n(e.t, 1)} °C, ${n(e.ur, 0)} %) servono ${n(alt.frigo, 1)} kW invece di ${n(s.frigo, 1)}. Per scegliere la batteria prova «Entalpia» al passo 1.`]);
    }
    return m;
  }

  function mostra() {
    const box = $("progetto-risultati"), top = $("progetto-esito"), ep = $("progetto-portata");
    [box, top, ep].forEach((b) => b.replaceChildren());
    const errore = !R ? "Il calcolo non è riuscito: controlla i dati." : R.errore ? U.ERRORI[R.errore] : "";
    $("progetto-schema-area").hidden = $("progetto-scarica").hidden = !!errore;
    if (errore) { top.appendChild(messaggio(["errore", errore])); ep.appendChild(messaggio(["errore", errore])); ["trasf", "retta", "A"].forEach((a) => ["estate", "inverno"].forEach((k) => D.togli(`${a}-${k}`))); return; }
    const Po = R.portata, e = R.estate, i = R.inverno, I = R.ingressi, primaria = I.modo === "primaria";
    ep.append(tabella(...T.portata()), h("p", "aiuto", `Portata di mandata ${n(Po.V, 0)} m³/h: ${U.COMANDA[Po.comanda]}. Aria esterna ${n(Po.VOA, 0)} m³/h (${n(Po.quota * 100, 0)} %). Portate a 20 °C e alla pressione del luogo.`), ...Po.avvisi.map((c) => messaggio(U.testo(c, R))));
    // cifre principali
    const cif = h("div", "cifre"), pf = potenza(e, e.frigo, "non serve"), pp = potenza(e, e.postNetto, "nessuno"), pc = potenza(i, i.caldo, "non serve");
    cif.append(cifra(n(Po.V, 0), "m³/h", "portata di mandata", U.COMANDA[Po.comanda], "V"), cifra(n(Po.VOA, 0), "m³/h", "aria esterna", `${n(Po.ricambiEsterna, 1)} ricambi/h; in tutto ${n(Po.ricambi, 1)}`, "VOA"),
      cifra(...pf, "batteria fredda", !e.possibile ? "vedi l'avviso" : e.frigo > 0.005 ? `${n(e.frigoSensibile, 1)} sensibile + ${n(e.frigoLatente, 1)} latente` : "l'aria esterna basta", "frigo"),
      cifra(...pp, "post-riscaldamento estivo", !e.possibile ? "vedi l'avviso" : e.postNetto < e.postTotale - 0.005 ? `${n(e.postTotale - e.postNetto, 2)} kW coperti dal recupero` : null, "post"),
      cifra(...pc, "batteria calda d'inverno", !i.possibile ? "vedi l'avviso" : i.recupero > 0.005 ? `${n(i.recupero, 1)} kW già dal recuperatore` : null, "caldo"),
      i.possibile && i.acqua > 0.005 ? cifra(n(i.acqua, 1), "kg/h", i.vapore > 0 ? "vapore per umidificare" : "acqua per umidificare", i.vapore > 0 ? `${n(i.vapore, 1)} kW al generatore di vapore` : "evaporata nell'aria", "acqua") : cifra(i.possibile ? "nessuna" : "—", "", "acqua per umidificare", null, "acqua"));
    top.appendChild(cif);
    for (const k of ["estate", "inverno"]) avvisi(k).forEach((m) => top.appendChild(messaggio(m, NOMI[k])));
    // dettagli
    const sez = (t, ...x) => box.append(h("h3", null, t), ...x), aiuto = (t) => h("p", "aiuto", t);
    sez("Immissione", tabella(["", "Estate", "Inverno"], [["Temperatura di immissione [°C]", n(e.immissione.t, 1), n(i.immissione.t, 1)], ["Differenza con l'ambiente [K]", n(-e.dt, 1), n(i.dt, 1)], ["Umidità specifica [g/kg]", n(e.immissione.xg, 1), n(i.immissione.xg, 1)], ["UR che si ottiene in ambiente [%]", n(e.urAmbiente, 0), n(i.urAmbiente, 0)]].map((r) => [r[0], e.possibile ? r[1] : "—", i.possibile ? r[2] : "—"]), "Immissione"));
    sez("Da dove viene la potenza", tabella(...T.origine("estate")), tabella(...T.origine("inverno")), aiuto("Il carico dell'aria esterna è quello per portarla alle condizioni dell'ambiente; il recuperatore ne toglie una parte (valori negativi)."), ...(e.possibile && Math.abs(e.immissione.x - e.xImm) > 1e-5 ? [aiuto(`D'estate l'aria immessa è più secca di quella richiesta. I due latenti qui sopra sono riferiti all'UR obiettivo e in parte si compensano: in realtà l'ambiente si assesta verso il ${n(e.urAmbiente, 0)} % di umidità.`)] : []));
    if (primaria) {
      const te = e.terminali, ti = i.terminali;
      sez(`Quanto resta ai terminali (${I.terminale === "radiante" ? "pannelli radianti" : "fancoil"})`, tabella(["", "Dall'aria [kW]", "Ai terminali [kW]"], [["Estate, sensibile", e.possibile ? n(te.copertoSensibile, 2) : "—", e.possibile ? n(te.sensibile, 2) : "—"], ["Estate, latente", e.possibile ? n(te.copertoLatente, 2) : "—", e.possibile ? n(te.latente, 2) : "—"], ["Inverno, dispersioni", i.possibile ? n(ti.copertoSensibile, 2) : "—", i.possibile ? n(ti.sensibile, 2) : "—"]], "Carico lasciato ai terminali"),
        aiuto(I.terminale === "radiante" ? `La superficie dei pannelli deve restare sopra la rugiada dell'ambiente (${n(e.ambiente.tdew, 1)} °C), altrimenti si bagna.` : "Un valore negativo vuol dire che l'aria dà più del necessario."));
    }
    if (R.confronto.coincidono) sez("Confronto tra due sequenze", aiuto(primaria ? "L'aria primaria qui è tutta esterna: non c'è ricircolo e le due sequenze sono la stessa." : Po.quota >= 1 - 1e-9 ? "Con tutta aria esterna non c'è ricircolo: le due sequenze sono la stessa. Riduci l'aria esterna per confrontarle." : "In queste condizioni non serve freddo: le due sequenze danno lo stesso risultato."));
    else {
      const c = R.confronto; sez("Confronto tra due sequenze", tabella(...T.confronto()));
      box.append(aiuto(c.postEvitato === null ? "Una delle due sequenze non arriva alle condizioni richieste: vedi sotto." : c.postEvitato > 0.005 && c.frigoRisparmiato < 0.005 ? `Con la seconda sequenza non serve riscaldare dopo il freddo. Qui però la batteria doppia recupera già quei ${n(c.postEvitato, 2)} kW: la potenza frigorifera è la stessa.` : c.postEvitato > 0.005 ? `Trattando solo l'aria esterna si evitano ${n(c.postEvitato, 2)} kW di post-riscaldamento e altrettanto freddo: la parte di ricircolo non viene raffreddata e poi riscaldata.` : "In questo caso le due sequenze consumano lo stesso: non c'è post-riscaldamento da evitare."));
      if (!c.B.possibile && I.sequenza !== "B") c.B.motivi.filter((m) => m.startsWith("b_i") || m.startsWith("b_senza_e") || m === "x_impossibile").forEach((m) => box.append(messaggio(U.testo(m, R, c.B))));
    }
    if (I.post_recupero !== "nessuno" && e.possibile) sez("Recupero per il post-riscaldamento", aiuto(!(e.postTotale > 0.005) ? "Nelle condizioni di progetto non serve post-riscaldamento: il recupero non lavora."
      : I.post_recupero === "doppia" ? (e.postDoppia > 0.005 ? `La batteria doppia sposta ${n(e.postDoppia, 2)} kW dall'aria che entra a quella che esce dalla batteria fredda. Restano ${n(e.postNetto, 2)} kW di post-riscaldamento.` : "La batteria doppia qui non lavora.")
        : `Il gruppo frigo cede ${n(e.frigo * (1 + 1 / I.cond_eer), 1)} kW di calore: ${n(e.postCondensazione, 2)} kW coprono il post-riscaldamento, ne restano da fornire ${n(e.postNetto, 2)}. La potenza frigorifera non cambia.`));
    const tb = T.batterie();
    if (tb[1].length) {
      sez("Batterie lato acqua", tabella(...tb), aiuto(R.acqua.estate ? `Fluido: ${fluidi()}. ADP: temperatura media della superficie della batteria fredda. UA: capacità di scambio, da confrontare con quella del costruttore.` : "Il calcolo lato acqua non è disponibile: sono mostrate solo le potenze lato aria."));
      const visti = new Set();
      for (const k of ["estate", "inverno"]) if (R[k].possibile) (R.acqua[k] || []).forEach((a, j) => (a.avvisi || (a.errore ? ["Calcolo lato acqua non riuscito."] : [])).forEach((t) => { const nome = `${nomeB(R[k].batterie[j], R[k])}, ${NOMI[k].toLowerCase()}`; if (!visti.has(nome + t)) { visti.add(nome + t); box.append(messaggio(["attenzione", t], nome)); } }));
    }
    sez("Punti della macchina", tabella(...T.punti("estate")), tabella(...T.punti("inverno")));
    if (e.espulsaCondensa || i.espulsaCondensa) box.append(aiuto("Nell'aria espulsa si forma condensa nel recuperatore: prevedi lo scarico."));
    box.append(h("h3", null, "Potenza ora per ora nella giornata tipo"));
    const ge = R.giornate.estate, gi = R.giornate.inverno;
    if (ge || gi) {
      const g = h("div", "progetto-giornata"); box.append(g);
      G.registra(g, graficoGiornata, { titolo: "Potenza nella giornata tipo di progetto", adatta: true });
      const frase = (x, st, cosa) => (!x ? "" : x.oraPicco === null ? `${st}: ${cosa} non serve in nessuna ora. ` : `${st}: il massimo di ${cosa} è ${n(x.picco, 1)} kW alle ${x.oraPicco}:00, in tutto ${n(x.energia, 0)} kWh nel giorno. `);
      const pg = aiuto(frase(ge, "Estate", "freddo") + frase(gi, "Inverno", "caldo") + (ge && ge.oraPicco !== null && ge.ore[ge.oraPicco].t < Math.max(...ge.ore.map((o) => o.t)) - 1 ? "D'estate il massimo non cade nell'ora più calda, perché conta anche l'umidità dell'aria. " : "") + "Carichi dell'ambiente costanti e macchina accesa 24 ore: cambia solo l'aria esterna."); pg.id = "progetto-picco"; box.append(pg);
    } else box.append(aiuto(serie() ? "La giornata tipo non è disponibile per questa serie." : "Scegli un comune al passo 1 per vedere le 24 ore."));
    disegnaSchema(); disegnaDiagramma();
  }

  // ------------------------------------------------------------------ disegni
  const NS = "http://www.w3.org/2000/svg";
  const el = (tag, at, dove, testo) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(at)) { if (/^(fill|stroke)$/.test(k) && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v); } if (testo !== undefined) e.textContent = testo; if (dove) dove.appendChild(e); return e; };
  const PAGINA = { ink: "var(--inchiostro)", tenue: "var(--tenue)", fondo: "var(--foglio)", canale: "var(--rialzo)", linea: "var(--bordo, var(--linea))", freddo: "var(--progetto-freddo)", caldo: "var(--progetto-caldo)", acqua: "var(--progetto-acqua)" };
  const STAMPA = { ink: "#000000", tenue: "#444444", fondo: "#ffffff", canale: "#f1f1f1", linea: "#777777", freddo: "#0070c0", caldo: "#c00000", acqua: "#2e7d6b" };
  const DISEGNO = { R: ["recuperatore"], M: ["miscela"], C: ["batteria", "fredda"], C2: ["batteria", "miscela"], D: ["batteria", "doppia"], H: ["post-", "riscaldam."], U: ["umidifi-", "catore"], I: ["ventila-", "tore"] };
  // schema: mandata sotto (da sinistra a destra), ripresa ed espulsione sopra (da destra a sinistra)
  function schema(dest, W, k, C) {
    const s = R[k], q = numeri(s), man = q.slice(0, -2), A = q[q.length - 2], X = q[q.length - 1], largo = W >= 88 * man.length + 90, f = 11, Po = R.portata;
    const stanza = largo ? 92 : 50, x0 = largo ? 40 : 14, x1 = W - stanza - (largo ? 34 : 14), passo = (x1 - x0) / (man.length - 1), ys = [70, 108], ym = [178, 216], H = largo ? 290 : 236, col = k === "estate" ? C.freddo : C.caldo;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "font-family": "inherit", "aria-label": `Schema della macchina, ${NOMI[k].toLowerCase()}: ${q.map((z) => `${z.n} ${z.nome} ${n(z.stato.t, 1)} °C`).join("; ")}` }, dest);
    const t = (x, y, testo, o = {}) => el("text", { x, y, "text-anchor": o.a || "middle", "font-size": o.f || f, fill: o.c || C.ink, ...(o.g ? { "font-weight": "bold" } : {}) }, svg, testo);
    const freccia = (x, y, v, c = C.tenue) => el("path", { d: v === "d" ? `M${x - 5} ${y - 5}L${x + 4} ${y}L${x - 5} ${y + 5}` : v === "s" ? `M${x + 5} ${y - 5}L${x - 4} ${y}L${x + 5} ${y + 5}` : `M${x - 5} ${y - 4}L${x} ${y + 5}L${x + 5} ${y - 4}`, fill: "none", stroke: c, "stroke-width": 1.8 }, svg);
    const mista = Po.quota < 1 - 1e-9, tuttoRic = Po.quota <= 1e-9;
    el("rect", { x: 2, y: ys[0], width: W - stanza - 2, height: ys[1] - ys[0], fill: C.canale, stroke: C.linea }, svg);
    el("rect", { x: 2, y: ym[0], width: W - stanza - 2, height: ym[1] - ym[0], fill: C.canale, stroke: C.linea }, svg);
    el("rect", { x: W - stanza, y: ys[0] - 12, width: stanza - 2, height: ym[1] - ys[0] + 24, fill: C.fondo, stroke: C.linea, "stroke-width": 1.6 }, svg);
    const meta = (ym[0] + ym[1]) / 2, metaS = (ys[0] + ys[1]) / 2;
    if (!largo) { t(4, ys[0] - 8, `${NOMI[k]}: i valori sono nella tabella`, { a: "start", c: C.tenue }); } else {
      t(4, 14, tuttoRic ? "nessuna espulsione" : `espulsione, ${n(Po.VOA, 0)} m³/h`, { a: "start", c: C.tenue });
      t(W - stanza - 6, ys[0] - 8, `ripresa, ${n(Po.V, 0)} m³/h`, { a: "end", c: C.tenue });
      t(4, H - 6, `aria esterna, ${n(Po.VOA, 0)} m³/h`, { a: "start", c: C.tenue }); t(W - stanza - 6, H - 6, `mandata, ${n(Po.V, 0)} m³/h`, { a: "end", c: C.tenue });
      t(4, ys[0] - 40, `${n(X.stato.t, 1)} °C, ${n(X.stato.ur, 0)} %`, { a: "start" }); t(4, ys[0] - 27, `${n(X.stato.xg, 1)} g/kg`, { a: "start" });
    }
    freccia(W - stanza - 10, metaS, "s"); freccia(W - stanza - 8, meta, "d", col);
    // componenti, uno tra due punti
    man.slice(1).forEach((z, i) => {
      const x = x0 + passo * (i + 0.5), sx = Math.min(13, passo * 0.2), b = s.batterie.find((y) => y.uscita === z.stato);
      const rett = (c, segno) => { el("rect", { x: x - sx, y: ym[0] - 5, width: 2 * sx, height: ym[1] - ym[0] + 10, fill: C.fondo, stroke: c, "stroke-width": 2 }, svg); el("path", { d: `M${x - sx} ${ym[1] + 5}L${x + sx} ${ym[0] - 5}`, stroke: c, "stroke-width": 1.4 }, svg); if (segno) t(x, ym[0] + 11, segno, { f: 14, g: true, c }); };
      let nomi = DISEGNO[z.id], valore = b ? `${n(b.Qt, 1)} kW` : "", c = C.ink;
      if (z.id === "R") {
        el("rect", { x: x - sx * 1.3, y: ys[0] - 5, width: sx * 2.6, height: ym[1] - ys[0] + 10, fill: C.fondo, stroke: C.acqua, "stroke-width": 2 }, svg);
        el("path", { d: `M${x - sx * 1.3} ${ys[0] - 5}L${x + sx * 1.3} ${ym[1] + 5}M${x + sx * 1.3} ${ys[0] - 5}L${x - sx * 1.3} ${ym[1] + 5}`, stroke: C.acqua, "stroke-width": 1.4 }, svg);
        if (largo) { t(x + sx * 1.3 + 4, 136, "recupe-", { a: "start" }); t(x + sx * 1.3 + 4, 149, "ratore", { a: "start" }); t(x + sx * 1.3 + 4, 164, `${n(s.recupero, 1)} kW`, { a: "start", g: true, c: C.acqua }); }
        return;
      }
      if (z.id === "M") {
        el("rect", { x: x - sx, y: ys[1], width: 2 * sx, height: ym[0] - ys[1], fill: C.canale, stroke: C.linea }, svg); freccia(x, 143, "giu");
        if (largo) { t(x + sx + 4, 136, "ricircolo", { a: "start" }); t(x + sx + 4, 149, `${n(Po.V - Po.VOA, 0)}`, { a: "start" }); t(x + sx + 4, 162, "m³/h", { a: "start" }); }
        return;
      }
      if (z.id === "P") { nomi = k === "estate" ? ["batteria", "doppia"] : s.modo === "adiabatica" ? ["preriscal-", "damento"] : ["batteria", "calda"]; }
      if (z.id === "I") { el("circle", { cx: x, cy: meta, r: Math.min(15, passo * 0.3), fill: C.fondo, stroke: C.ink, "stroke-width": 1.8 }, svg); el("path", { d: `M${x - 6} ${meta - 8}L${x + 10} ${meta}L${x - 6} ${meta + 8}Z`, fill: C.ink }, svg); valore = `${n(s.ventilatore, 1)} kW`; }
      else if (z.id === "U") { rett(C.acqua, ""); for (const y of [9, 19, 29]) el("circle", { cx: x, cy: ym[0] + y, r: 2, fill: C.acqua }, svg); valore = `${n(s.acqua, 1)} kg/h`; c = C.acqua; }
      else if (k === "estate" && (z.id === "P" || z.id === "D")) { rett(C.acqua, ""); valore = `${n(s.postDoppia, 1)} kW`; c = C.acqua; }
      else { const fr = b && b.tipo === "fredda"; c = fr ? C.freddo : C.caldo; rett(c, fr ? "−" : "+"); }
      if (largo) { t(x, 136, nomi[0]); t(x, 149, nomi[1] || ""); t(x, 164, valore, { g: true, c }); }
    });
    // numeri sui punti e valori
    const tondo = (x, y, v) => { el("circle", { cx: x, cy: y, r: 9.5, fill: col, stroke: C.fondo, "stroke-width": 1 }, svg); t(x, y + 4, String(v), { c: C.fondo, g: true }); };
    man.forEach((z, i) => { const x = x0 + passo * i; tondo(x, meta, z.n); if (largo) { t(x, 234, `${n(z.stato.t, 1)} °C`, { g: true }); t(x, 247, `${n(z.stato.ur, 0)} %`); t(x, 260, `${n(z.stato.xg, 1)} g/kg`); } });
    const xs = W - stanza / 2 - 1; tondo(xs, metaS + 6, A.n); tondo(12, metaS, X.n); freccia(28, metaS, "s");
    if (largo) { t(xs, 122, "ambiente"); t(xs, 144, `${n(A.stato.t, 1)} °C`, { g: true }); t(xs, 158, `${n(A.stato.ur, 0)} %`); t(xs, 172, `${n(A.stato.xg, 1)} g/kg`); }
    return svg;
  }
  function disegnaSchema() {
    document.querySelectorAll("[data-stagione-schema]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.stagioneSchema === stato.vista)));
    const s = R[stato.vista], box = $("progetto-schema"), no = $("progetto-schema-no");
    no.hidden = s.possibile; box.hidden = !s.possibile; no.textContent = s.possibile ? "" : `${NOMI[stato.vista]}: la macchina non arriva alle condizioni richieste, quindi lo schema non è disegnato. Il motivo è nei risultati.`;
    if (s.possibile) G.registra(box, (dest, m) => schema(dest, m && m.riquadro ? Math.max(320, Math.min(1100, m.larghezza)) : Math.max(300, (m && m.larghezza) || box.clientWidth || 600), stato.vista, PAGINA), { titolo: `Schema della macchina, ${NOMI[stato.vista].toLowerCase()}`, adatta: true });
  }
  document.querySelectorAll("[data-stagione-schema]").forEach((b) => b.addEventListener("click", () => { stato.vista = b.dataset.stagioneSchema; if (R && !R.errore) disegnaSchema(); }));

  function disegnaDiagramma() {
    const c = S.stato().comune; D.pressione(R.p); D.titolo(c ? `Progetto UTA – ${c}` : "Progetto UTA");
    for (const k of ["estate", "inverno"]) {
      const s = R[k];
      if (!s.possibile) { ["trasf", "retta", "A"].forEach((a) => D.togli(`${a}-${k}`)); continue; }
      const base = D.modo() === "mollier" ? "l" : k === "estate" ? "t" : "b", opposta = { t: "b", b: "t", l: "r", r: "l" };
      let prima = null;
      const pts = numeri(s).slice(0, -2).map((q) => { let pos = base; const a = D.pixel(q.stato.t, q.stato.x), b = prima && D.pixel(prima.t, prima.x); if (a && b && Math.hypot(a[0] - b[0], a[1] - b[1]) < 24) pos = opposta[prima.posizione]; prima = { t: q.stato.t, x: q.stato.x, etichetta: String(q.n), posizione: pos }; return prima; });
      D.spezzata(`trasf-${k}`, pts, { colore: k, spessore: 3.5, etichetta: `${NOMI[k]}: percorso dell'aria nella macchina` });
      const I_ = s.immissione, A = s.ambiente;
      if (Math.hypot((I_.t - A.t) / 60, (I_.x - A.x) / 0.03) > 1e-3) D.retta(`retta-${k}`, A, { verso: I_ }, { colore: k, tratteggio: [6, 4], estensione: 2, etichetta: `${NOMI[k]}: retta ambiente`, nota: "(non è un trattamento)" }); else D.togli(`retta-${k}`);
      D.punto(`A-${k}`, A, { colore: k, simbolo: "quadrato", etichetta: "A", posizione: "r", legenda: false });
    }
  }
  function graficoGiornata(dest, m) {
    const r = m && m.riquadro, W = r ? m.larghezza : Math.max(280, (m && m.larghezza) || 480), H = r ? m.altezza : 220, sx = 40, dx = W - 8, su = 20, giu = H - 26, ge = R.giornate.estate, gi = R.giornate.inverno;
    const linee = [ge && ["var(--progetto-freddo)", "Freddo, giornata estiva", ge.ore.map((o) => o.frigo), ""], gi && ["var(--progetto-caldo)", "Caldo, giornata invernale", gi.ore.map((o) => o.caldo), "7 4"]].filter(Boolean);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Potenza ora per ora nella giornata tipo estiva e invernale, in kW" }, dest), max = Math.max(0.1, ...linee.flatMap((l) => l[2].filter(fin)));
    const e10 = Math.pow(10, Math.floor(Math.log10(max / 4))), pas = [1, 2, 2.5, 5, 10].map((v) => v * e10).find((v) => max / v <= 5) || max, cima = Math.ceil(max / pas - 1e-9) * pas;
    const Xo = (o) => sx + (dx - sx) * (o + 0.5) / 24, Y = (v) => giu - (giu - su) * v / cima, t = (x, y, s, a) => el("text", { x, y, "font-size": 12, "text-anchor": a, fill: "var(--tenue)" }, svg, s);
    for (let v = 0; v <= cima + 1e-9; v += pas) { el("path", { d: `M${sx} ${Y(v)}H${dx}`, stroke: "var(--linea)" }, svg); t(sx - 5, Y(v) + 4, n(v, pas < 1 ? 1 : pas % 1 ? 1 : 0), "end"); }
    t(sx - 5, 12, "kW", "end"); for (let o = 0; o < 24; o += W < 420 ? 6 : 3) t(Xo(o), H - 8, `${o}:00`, "middle");
    linee.forEach(([c, , v, d]) => { let p = "", su_ = false; v.forEach((y, o) => { if (fin(y)) { p += `${su_ ? "L" : "M"}${Xo(o).toFixed(1)} ${Y(y).toFixed(1)}`; su_ = true; } else su_ = false; }); el("path", { d: p, fill: "none", stroke: c, "stroke-width": 2.5, ...(d ? { "stroke-dasharray": d } : {}) }, svg); });
    G.osserva(svg, Array.from({ length: 24 }, (_, o) => ({ x: Xo(o), titolo: `Ore ${o}:00`, segni: linee.filter((l) => fin(l[2][o])).map((l) => [Xo(o), Y(l[2][o]), l[0]]),
      righe: [ge && fin(ge.ore[o].frigo) && ["var(--progetto-freddo)", `freddo ${n(ge.ore[o].frigo, 1)} kW con ${n(ge.ore[o].t, 1)} °C fuori`], ge && ge.ore[o].caldo > 0.005 && [null, `post-riscaldamento ${n(ge.ore[o].caldo, 1)} kW`], gi && fin(gi.ore[o].caldo) && ["var(--progetto-caldo)", `caldo ${n(gi.ore[o].caldo, 1)} kW con ${n(gi.ore[o].t, 1)} °C fuori`]].filter(Boolean) })), { area: [sx, su, dx, giu] });
    const lg = h("div", "legenda progetto-legenda"); linee.forEach(([c, nome, , d]) => { const s = h("span"), i = h("i"); i.style.borderTop = `3px ${d ? "dashed" : "solid"} ${c}`; s.append(i, nome); lg.appendChild(s); }); dest.appendChild(lg);
  }

  // ------------------------------------------------------------------ relazione PDF e CSV
  const IPOTESI = ["Le condizioni esterne sono statistiche della serie oraria del comune o valori scritti dall'utente: non sono i valori delle norme UNI 10349 e UNI EN 12831.",
    "I carichi dell'ambiente li scrive l'utente e non comprendono l'aria di rinnovo, calcolata a parte. Nella giornata tipo restano costanti.",
    "Portate riferite ad aria a 20 °C e alla pressione del luogo; aria di ripresa alle condizioni dell'ambiente; portate di aria esterna ed espulsa uguali.",
    "Batteria fredda descritta con fattore di bypass e temperatura media della superficie (ADP). La prestazione vera va chiesta al costruttore.",
    "Non sono compresi: trafilamenti, dispersioni dei canali, calore del ventilatore di ripresa, sbrinamento del recuperatore, velocità dell'aria sulle persone, rumore e perdite di carico.",
    "Limiti di temperatura e di ΔT sono valori tipici, modificabili: dipendono dai diffusori scelti.",
    "È un dimensionamento di massima per confrontare le soluzioni: non sostituisce il progetto firmato da un tecnico."];
  const base64 = (byte) => { let s = ""; for (let i = 0; i < byte.length; i += 32768) s += String.fromCharCode(...byte.subarray(i, i + 32768)); return btoa(s); };
  function svgStampa(k) { const d = h("div"), svg = schema(d, 900, k, STAMPA); svg.setAttribute("xmlns", NS); svg.setAttribute("font-family", "sans-serif"); return new TextEncoder().encode(svg.outerHTML); }
  function valoreTesto(c) { const v = R.ingressi[c.nome]; return v === null || v === undefined || v === "" ? (c.nome === "v_imposta" ? "calcolata" : c.nome === "prim_t_inv" ? "neutra" : "–") : c.tipo === "scelta" ? c.scelte.find((s) => s[0] === v)[1] : c.tipo === "numero" ? n(v, Math.max(c.decimali || 0, v % 1 ? 1 : 0)) : v; }
  function documento(diagramma) {
    const Po = R.portata, e = R.estate, i = R.inverno, c = S.stato().comune, tab = ([intestazioni, righe, titolo]) => ({ tipo: "tabella", titolo, intestazioni: intestazioni.map((x) => x || " "), righe: righe.map((r) => r.celle || r) });
    const NG = { luogo: "Luogo e clima", ambiente: "Ambiente e carichi", impianto: "Impianto", esterna: "Aria esterna", portata: "Portata", trattamento: "Trattamento", acqua: "Acqua delle batterie" };
    const kw = (s, v, zero) => (!s.possibile ? "non calcolabile" : v > 0.005 ? `${n(v, 2)} kW` : zero), avv = ["estate", "inverno"].flatMap((k) => avvisi(k).map((m) => `${NOMI[k]}: ${m[1]}`)).concat(Po.avvisi.map((x) => U.testo(x, R)[1]), ["estate", "inverno"].filter(irreale).map((k) => `${NOMI[k]}: ${irreale(k)}`));
    const img = (k) => (R[k].possibile ? [{ tipo: "immagine", formato: "svg", dati: base64(svgStampa(k)), didascalia: `Schema della macchina, ${NOMI[k].toLowerCase()}: mandata sotto, ripresa sopra`, larghezza_cm: 17 }] : [{ tipo: "paragrafo", testo: `${NOMI[k]}: la macchina non arriva alle condizioni richieste.` }]);
    const usati = Object.keys(NG).map((g) => ({ tipo: "chiave_valore", titolo: NG[g], voci: CAMPI.filter((x) => x.gruppo === g && U.serve(x, R.ingressi) && !(x.tipo === "testo" && !R.ingressi[x.nome])).map((x) => ({ chiave: x.etichetta, valore: valoreTesto(x), unita: x.tipo === "numero" && !fin(R.ingressi[x.nome]) ? null : x.unita || null })) }));
    const lv = L.valori(), s = serie();
    return { titolo: "Progetto UTA: dai carichi alle batterie", sottotitolo: [c, R.ingressi.destinazione].filter(Boolean).join(" – ") || null, nome_file: "eugenio-progetto-uta",
      sezioni: [
        { titolo: "Risultati principali", blocchi: [...(sintetica() ? [{ tipo: "avvertenza", testo: "Dati climatici sintetici di prova, non reali." }] : []), { tipo: "chiave_valore", voci: [
          { chiave: "Portata di mandata", valore: `${n(Po.V, 0)} m³/h (${U.COMANDA[Po.comanda]})` }, { chiave: "Aria esterna", valore: `${n(Po.VOA, 0)} m³/h (${n(Po.quota * 100, 0)} %)` }, { chiave: "Ricambi orari", valore: `${n(Po.ricambi, 1)}, di cui ${n(Po.ricambiEsterna, 1)} di aria esterna` },
          { chiave: "Batteria fredda", valore: kw(e, e.frigo, "non serve") }, { chiave: "Post-riscaldamento estivo da fornire", valore: kw(e, e.postNetto, "nessuno") }, { chiave: "Batteria calda invernale", valore: kw(i, i.caldo, "non serve") },
          { chiave: "Acqua di umidificazione", valore: !i.possibile ? "non calcolabile" : i.acqua > 0.005 ? `${n(i.acqua, 1)} kg/h${i.vapore > 0 ? `, ${n(i.vapore, 1)} kW al generatore di vapore` : ""}` : "nessuna" }] }, ...(avv.length ? [{ tipo: "elenco", voci: avv }] : [])] },
        { titolo: "Schema della macchina", blocchi: [...img("estate"), tab(T.punti("estate")), ...img("inverno"), tab(T.punti("inverno"))] },
        ...(diagramma ? [{ titolo: "Diagramma dell'aria", nuova_pagina: true, blocchi: [{ tipo: "immagine", formato: "png", dati: diagramma, didascalia: "Percorso dell'aria nella macchina: blu estate, rosso inverno. I numeri sono quelli dello schema.", larghezza_cm: 17 }] }] : []),
        { titolo: "Portata e potenze", blocchi: [tab(T.portata()), tab(T.origine("estate")), tab(T.origine("inverno")), ...(R.confronto.coincidono ? [] : [tab(T.confronto())]),
          ...(e.terminali ? [{ tipo: "paragrafo", testo: `Ai terminali restano: d'estate ${kw(e, e.terminali.sensibile, "0 kW")} sensibili e ${kw(e, e.terminali.latente, "0 kW")} latenti; d'inverno ${kw(i, i.terminali.sensibile, "0 kW")}.` }] : [])] },
        ...(T.batterie()[1].length ? [{ titolo: "Batterie lato acqua", blocchi: [tab(T.batterie()), { tipo: "paragrafo", testo: `Fluido: ${fluidi()}.` }] }] : []),
        ...(R.giornate.estate || R.giornate.inverno ? [{ titolo: "Giornata tipo di progetto", blocchi: [{ tipo: "paragrafo", testo: $("progetto-picco") ? $("progetto-picco").textContent : "" }, tab(T.giornata())] }] : []),
        { titolo: "Dati usati", blocchi: [...(s ? [{ tipo: "paragrafo", testo: `Livello delle condizioni di progetto: inverno ${n(lv.inverno, lv.inverno % 1 ? 1 : 0)} %, estate ${n(lv.estate, lv.estate % 1 ? 1 : 0)} %. Serie dal ${s.dal ? s.dal.slice(0, 10).split("-").reverse().join("/") : "–"} al ${s.al ? s.al.slice(0, 10).split("-").reverse().join("/") : "–"}.` }] : []), ...usati] },
        { titolo: "Ipotesi e limiti", blocchi: [{ tipo: "elenco", voci: IPOTESI }] }],
      fonti: [...fonteClima().map((x) => ({ testo: x })), { testo: "Proprietà dell'aria umida: ASHRAE Handbook – Fundamentals 2017, cap. 1 (formule di Hyland–Wexler)." }, { testo: "Metodo e codice: EuGEnio, pagina Progetto UTA.", url: "https://eugenio.statocritico.it/aria-progetto.html" }] };
  }
  const msg = $("progetto-messaggio"), scrivi = (t, errore) => { msg.textContent = t; msg.classList.toggle("errore", !!errore); };
  async function salvaFile(blob, nome) { if (window.EUGENIO_ESPORTA && window.EUGENIO_ESPORTA.salva) return window.EUGENIO_ESPORTA.salva(blob, nome, null); const a = h("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); return null; }
  $("progetto-pdf").addEventListener("click", async (ev) => {
    const b = ev.currentTarget; b.disabled = true; scrivi("Preparo la relazione…");
    try {
      const png = await D.png(1.5).then((x) => x.arrayBuffer()).then((x) => base64(new Uint8Array(x))).catch(() => null);
      let r;
      try { r = await fetch("/api/report?formato=pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(documento(png)) }); } catch (e) { throw new Error("Server non raggiungibile: controlla la connessione e riprova."); }
      if (r.status === 429) throw new Error("Hai raggiunto il limite di relazioni per ora: riprova tra qualche minuto.");
      if (!r.ok || /text\/html/i.test(r.headers.get("Content-Type") || "")) throw new Error(`Relazione non preparata (errore ${r.status}). Riprova tra poco.`);
      const nome = (window.EUGENIO_REPORT && window.EUGENIO_REPORT.nomeDaIntestazione(r.headers.get("Content-Disposition"))) || "eugenio-progetto-uta.pdf";
      await salvaFile(await r.blob(), nome); scrivi(`Download avviato: ${nome}.`);
    } catch (e) { scrivi(e.message, true); } finally { b.disabled = false; }
  });
  $("progetto-csv").addEventListener("click", () => {
    const q = (v) => { const s = String(v === null || v === undefined ? "" : v).replace(/−/g, "-").replace(/^(-?\d{1,3})((?:\.\d{3})+)(,\d+)?$/, (x, a, m, d) => a + m.replace(/\./g, "") + (d || "")); return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const righe = ["Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0), Progetto UTA"]; if (sintetica()) righe.push("ATTENZIONE: DATI SINTETICI DI PROVA");
    for (const s of documento(null).sezioni) { righe.push("", q(s.titolo.toUpperCase())); for (const b of s.blocchi) { if (b.testo) righe.push(q(b.testo)); if (b.titolo) righe.push(q(b.titolo)); if (b.tipo === "tabella") righe.push(b.intestazioni.map(q).join(";"), ...b.righe.map((r) => r.map(q).join(";"))); else if (b.voci) righe.push(...b.voci.map((v) => (typeof v === "string" ? q(v) : [v.chiave, v.valore, v.unita].map(q).join(";")))); } }
    salvaFile(new Blob(["﻿" + righe.join("\r\n")], { type: "text/csv;charset=utf-8" }), "eugenio-progetto-uta.csv"); scrivi("Download avviato: eugenio-progetto-uta.csv.");
  });

  // colonna «Valore» del foglio Dati di progetto_UTA.xlsx: stesse righe, a partire da D7; una riga vuota al posto del titolo di ogni gruppo
  function colonnaExcel() {
    const I = R ? R.ingressi : ingressi(), pulito = (t) => String(t).replace(/[\t\r\n]+/g, " ").replace(/"/g, "”").replace(/^[\s=+\-@]+/, "");
    return CAMPI.map((c, i) => { const v = I[c.nome], prima = i && c.gruppo !== CAMPI[i - 1].gruppo ? "\r\n" : "";
      return prima + (v === null || v === undefined || v === "" ? "" : c.tipo === "numero" ? String(v).replace(".", ",") : c.tipo === "scelta" ? c.scelte.find((s) => s[0] === v)[1] : pulito(v)); }).join("\r\n");
  }
  $("progetto-excel-copia").addEventListener("click", async () => {
    const t = colonnaExcel(); let ok = false;
    try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(t); ok = true; } } catch (e) { ok = false; }
    if (!ok) { const a = h("textarea"); a.value = t; a.style.cssText = "position:fixed;top:0;left:0;opacity:0"; document.body.appendChild(a); a.select(); try { ok = document.execCommand("copy"); } catch (e) { ok = false; } a.remove(); $("progetto-excel-copia").focus(); }
    scrivi(ok ? "Ingressi copiati: apri il foglio Excel, in «Dati» scegli la cella D7 e incolla." : "Copia non riuscita: il browser non lo permette. Scrivi gli ingressi a mano nel foglio «Dati».", !ok);
  });

  // ------------------------------------------------------------------ avvio
  IPOTESI.forEach((x) => $("progetto-ipotesi").appendChild(h("li", null, x)));
  S.su((d) => {
    if (d.istat && stato.istat && d.istat !== stato.istat) DAL_CLIMA.forEach((k) => delete stato.campi[k]);     // cambio di comune: tornano i valori del clima
    if (d.istat) stato.istat = d.istat;
    salva(); calcola();
  });
  L.su(() => calcola());
  D.su("modo", () => { if (R && !R.errore) setTimeout(disegnaDiagramma, 0); });
  calcola();
  window.EUGENIO_ARIA_PAGINA = { diagramma: D, scelta: S, livello: L, risultati: () => R, stato: () => JSON.parse(JSON.stringify(stato)), calcola, documento, colonnaExcel, schema: (k) => new TextDecoder().decode(svgStampa(k)) };
})();
