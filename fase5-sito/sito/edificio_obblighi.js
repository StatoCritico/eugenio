"use strict";
// Pagina Edifici › Obblighi di legge (02/01/2027): modulo di edificio3d.js (EUGENIO_PAGINE_FV) sopra i calcoli di obblighi_intervento.js.
// edificio3d.js chiama perObblighi() prima del suo conto (involucro riscaldato, ampliamento, livello dai lavori) e obblighiFatti(x) dopo:
// qui si disegnano risposta breve, tabella dei livelli, U e centimetri, H'T stimato, margine e casi particolari.
(function () {
  const main = document.querySelector('main[data-vista="obblighi"]');
  if (!main || !document.getElementById("passo-intervento")) return;
  const PAGINE = (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []), X = window.EUGENIO_INTERVENTO, N = window.EUGENIO_ENERGIA, E = window.EUGENIO_EDIFICI, SETT = E.SETTORI;
  const NOMI = { N: "nord", NE: "nord-est", E: "est", SE: "sud-est", S: "sud", SO: "sud-ovest", O: "ovest", NO: "nord-ovest" }, ROMA = "058091";
  const M = { lavori: {}, tappe: [], deroghe: new Set(), schermi: {}, corpiNuovi: new Set(), manuale: false, mio: false, K: null, x: null, sezioni: {}, solare: null, edificio: null, giro: 0 };
  let A, $, h, fmt, st;
  const num = (id) => E.numero($(id) ? $(id).value : null), val = (id, b) => { const v = num(id); return v === null ? b : v; }, sel = (id) => ($(id) ? $(id).value : ""), acceso = (id) => $(id).checked;
  const perc = (v, d = 1) => `${fmt(v, d)} %`, grande = (t) => t.charAt(0).toUpperCase() + t.slice(1), somma = (o) => Object.values(o).reduce((a, b) => a + b, 0);
  const salvaIndirizzo = () => { if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); };
  const nomeIntervento = (i) => window.EUGENIO_OBBLIGO.INTERVENTI[i].replace(/ \(.*$/, "");
  const avviso = (t, tipo = "") => h("p", `controllo${tipo ? ` ${tipo}` : ""}`, t), aiuto = (t) => h("p", "aiuto", t);
  const cifra = (v, unita, t, nota) => { const c = h("div", "cifra"), b = h("b", null, v); if (unita) b.appendChild(h("small", null, ` ${unita}`)); c.append(b, h("span", null, t)); if (nota) c.appendChild(h("small", null, nota)); return c; };
  function tabella(box, colonne, righe, titolo) {
    const sc = h("div", "tabella-scorre"), t = h("table", "mensili compatta"), r0 = t.createTHead().insertRow(), b = t.createTBody(); sc.dataset.titolo = titolo;
    colonne.forEach(([n, x]) => r0.appendChild(h("th", x ? "num" : null, n)));
    righe.forEach((r) => { const tr = b.insertRow(); if (r.classe) tr.className = r.classe; r.celle.forEach((x, k) => { const c = h(k ? "td" : "th", colonne[k][1] ? "num" : null); if (x instanceof Node) c.appendChild(x); else c.textContent = x; tr.appendChild(c); }); });
    sc.appendChild(t); box.appendChild(sc);
    return { titolo, intestazioni: colonne.map((c) => c[0] || " "), righe: righe.map((r) => r.celle.map((x) => (x instanceof Node ? x.dataset.testo || x.value || x.placeholder || x.textContent : x))), testi: [] };
  }
  const doppia = (a, b) => { const s = h("span", null, a); if (b) s.appendChild(h("small", null, b)); s.dataset.testo = b ? `${a} (${b})` : a; return s; };

  // ================================================================== il conto di base
  const usoScelto = () => st.uso || (st.visura || {}).uso || (st.corpi[0] || {}).uso || "altro";
  const interpiano = () => { const s = (st.superfici || {}).piani_fuori_terra, alta = st.corpi.reduce((m, c) => Math.max(m, c.gronda || 0), 0); return s && s.valore > 0 && alta > 0 ? Math.max(2.5, Math.min(8, alta / s.valore)) : 3.5; };
  const netta = () => ((st.superfici || {}).superficie_netta || {}).valore || null;
  const riscaldato = (g, sopra = sel("sopra") || "riscaldato") => E.involucroRiscaldato(g, { sopra, pianiFreddi: val("piani-freddi", 0), interpiano: interpiano() });
  const epoca = () => N.epoca(sel("epoca")) || N.epocaDaAnno(E.numero((st.csv || {}).anno_costruzione)) || null;
  // quota di finestre per orientamento: quelle disegnate, altrimenti il rapporto per uso; se la quota è scritta si riporta a quella
  function finestre(g0, g) {
    const V = A.vetriDisegnati(), q = E.quotaVetrataStimata(g0, usoScelto(), V), per = {}, scritta = num("quota-vetrata");
    for (const s of SETT) { const a = g0.pareti_per_orientamento[s]; per[s] = a > 0 && q ? (q.fonte === "disegnate" ? Math.min(0.9, (V.settori[s] || 0) / a) : q.finestre_su_pareti) : 0; }
    let m2 = SETT.reduce((t, s) => t + per[s] * g.pareti_per_orientamento[s], 0);
    if (scritta !== null && scritta >= 0 && m2 > 0) { const k = scritta / 100 * g.superficie_disperdente / m2; for (const s of SETT) per[s] = Math.min(0.9, per[s] * k); m2 *= k; }
    return { per, vetro: q ? { ...q, m2, quota: 100 * m2 / g.superficie_disperdente, finestre_su_pareti: g.pareti_esposte > 0 ? m2 / g.pareti_esposte : 0 } : null };
  }
  function ampliamento(g0, g) {
    const tipo = sel("amp-parte"); if (!tipo) return null;
    let p = null, base = g.volume_lordo, totale = g.superficie_disperdente;
    if (tipo === "corpi") { const ids = st.corpi.map((c) => c.id).filter((id) => M.corpiNuovi.has(String(id))); p = X.parteNuova(st.corpi, ids, st.vicini); if (p && !p.tutto) base = riscaldato(E.indicatori(st.corpi.filter((c) => !ids.includes(c.id)), st.vicini)).volume_lordo; }
    else if (tipo === "sottotetto") {
      if (!(g0.volume_sottotetto > 0)) return { tipo, errore: "Nel 3D il tetto è piano: scegli un tetto a falde in «Coperture», oppure scrivi tu le misure." };
      const S = g0.superficie_tetti + g0.pareti_sopra_gronda, freddo = riscaldato(g0, "freddo"); base = freddo.volume_lordo; totale = riscaldato(g0, "riscaldato").superficie_disperdente;
      p = { volume: g0.volume_sottotetto, disperdente: S, sv: S / g0.volume_sottotetto, pianta: null };
    } else { const V = num("amp-volume"), S = num("amp-superficie"); if (V > 0) { p = { volume: V, disperdente: S, sv: S > 0 ? S / V : null, pianta: null }; totale += S || 0; } }
    if (!p) return { tipo, errore: tipo === "corpi" ? "Segna i corpi nuovi o recuperati." : "Scrivi il volume nuovo." };
    if (p.tutto) return { tipo, errore: "Hai segnato tutti i corpi: allora è un edificio nuovo. Lascia fuori la parte esistente." };
    if (sel("amp-impianto") === "autonomo") base = num("amp-base");
    return { tipo, parte: p, base, totale, ...X.ampliamento({ nuovo: p.volume, base, separata: acceso("amp-separata") }) };
  }
  function conto() {
    const g0 = st.geometria, g = riscaldato(g0), f = finestre(g0, g), sup = X.superfici(g, f.per), impianto = sel("impianto"), cl = X.classifica(sup, M.lavori, impianto, { pavimentoDubbio: acceso("pavimento-impianto") && M.lavori.p > 0 }), amp = ampliamento(g0, g);
    let proposta = cl.livello;
    if (amp && amp.parte) {
      amp.quota = amp.parte.disperdente > 0 ? Math.min(100, 100 * (cl.con.m2 + amp.parte.disperdente) / amp.totale) : null;      // sotto soglia: quota sull'involucro che comprende la parte nuova
      amp.livello = amp.quota === null ? null : X.livello(amp.quota, impianto);
      proposta = amp.separata ? "nuovo" : amp.come === "esistente" ? amp.livello || proposta : "ampliamento";
    }
    return { g0, g, ...f, sup, cl, impianto, amp, proposta };
  }

  // ================================================================== 1. che intervento è
  function barra(quota, tacche, testo) {
    const b = h("div", "barra-soglie"), i = h("i"); b.setAttribute("role", "img"); b.setAttribute("aria-label", testo); i.style.width = `${Math.min(100, quota)}%`; b.appendChild(i);
    tacche.forEach((t) => { const s = h("b", null, `${t} %`); s.style.left = `${t}%`; b.appendChild(s); });
    return b;
  }
  function risposta() {
    const box = $("risposta-intervento"), { cl, sup, impianto, proposta, amp } = M.K, scelto = sel("intervento-199"), testi = []; box.replaceChildren();
    const metti = (t, tipo) => { box.appendChild(tipo === undefined ? aiuto(t) : avviso(t, tipo)); testi.push(t); };
    delete M.sezioni.intervento;
    if (!proposta) { box.appendChild(aiuto("Segna qui sotto le parti su cui lavori, o scegli che cosa fai all'impianto.")); return; }
    box.appendChild(h("p", "esito-intervento", grande(nomeIntervento(proposta)))); testi.push(`Intervento che risulta dai lavori: ${nomeIntervento(proposta)}.`);
    box.appendChild(barra(cl.con.quota, [25, 50], `Involucro toccato: ${perc(cl.con.quota)}; soglie al 25 e al 50 percento`));
    metti(`Tocchi ${fmt(cl.con.m2)} m² su ${fmt(sup.totale)} m² di involucro riscaldato: ${perc(cl.con.quota)}.` + (cl.manca.secondo >= 0 ? ` Alla soglia del 25 % mancano ${fmt(cl.manca.secondo)} m².` : cl.manca.primo >= 0 ? ` Sei sopra il 25 %; alla soglia del 50 % mancano ${fmt(cl.manca.primo)} m².` : " Sei sopra il 50 %."));
    if (cl.con.quota > 50 && impianto !== "tutto" && !amp) metti("Oltre il 50 % si resta nel secondo livello se l'impianto dell'intero edificio non si rifà; se lo rifai si passa al primo.", "");
    if (acceso("pavimento-impianto") && M.lavori.p > 0) metti(`Pavimento rifatto per l'impianto: il decreto toglie il limite di U, ma non dice se la superficie conta. Con il pavimento ${perc(cl.con.quota)}, senza ${perc(cl.senza.quota)}. ` + (cl.cambia ? `L'esito cambia: ${nomeIntervento(cl.livello)} oppure ${cl.livelloSenza ? nomeIntervento(cl.livelloSenza) : "nessun intervento sull'involucro"}. EuGEnio propone il più severo; chiedi al Comune.` : "L'esito non cambia."), cl.cambia ? "" : "va");
    if (impianto === "unita") metti("Si rifà l'impianto di una sola unità: vedi «Una sola unità in condominio» nel passo sotto.", "");
    if (amp && amp.parte) metti(amp.come === "esistente" ? `La parte nuova è sotto le soglie: con essa l'involucro toccato è il ${perc(amp.quota)}.` : amp.come === "nuovo" ? "La parte nuova segue le regole degli edifici nuovi, la parte esistente quelle dei lavori che vi fai." : "Scrivi il volume dell'unità per sapere se superi il 15 %.", "");
    if (M.margine && M.margine.livelloIncerto) metti("Con altezze un po' diverse il livello cambia: apri «E se le altezze sono sbagliate?».", "");
    if (scelto !== proposta) {
      metti(`Nell'elenco hai scelto «${nomeIntervento(scelto)}»: i valori sotto seguono la tua scelta.`, "");
      const b = h("button", "bottone secondario piccolo", "Usa il livello che risulta dai lavori"); b.type = "button"; b.id = "usa-livello"; b.addEventListener("click", () => { M.manuale = false; rifai(); }); box.appendChild(b);
    }
    const righe = X.VOCI.filter((v) => M.lavori[v] > 0).map((v) => [nomeVoce(v), fmt(X.area(sup, v)), perc(100 * M.lavori[v], 0), fmt(cl.con.voci[v])]);
    M.sezioni.intervento = { titolo: "Che intervento è", intestazioni: ["Parte", "Superficie m²", "Toccata %", "Toccata m²"], righe: [...righe, ["totale", fmt(sup.totale), perc(cl.con.quota), fmt(cl.con.m2)]],
      testi: [...testi, `Impianto termico: ${{ no: "non si rifà", generatore: "solo il generatore", tutto: "si rifà tutto, per l'intero edificio", unita: "si rifà in una sola unità" }[impianto]}.`, "Soglie: DM 28/10/2025, Allegato 1, paragrafi 1.4.1 e 1.4.2, sulla superficie disperdente lorda dell'intero edificio."] };
  }
  const nomeVoce = (v) => ({ t: sel("sopra") ? "Ultimo solaio, verso il sottotetto" : "Tetto", p: "Pavimento più basso", f: "Finestre" })[v] || `Pareti a ${NOMI[v.slice(1)]}`;
  function tabellaLavori() {
    const box = $("tabella-lavori"), { sup } = M.K, attivo = document.activeElement, fuoco = attivo && box.contains(attivo) ? attivo.dataset.campo : null, pareti = SETT.map((s) => `w${s}`).filter((v) => X.area(sup, v) > 0.5);
    const imposta = (v, q) => { for (const k of [].concat(v)) { if (q > 0) M.lavori[k] = Math.min(1, q); else delete M.lavori[k]; } rifai(); };
    const casella = (v, nome) => { const l = h("label", "casella"), i = h("input"), lista = [].concat(v), quante = lista.filter((k) => M.lavori[k] > 0).length; i.type = "checkbox"; i.checked = quante > 0; i.indeterminate = quante > 0 && quante < lista.length; i.dataset.campo = `${lista.length > 1 ? "w" : v}-si`; i.addEventListener("change", () => imposta(v, i.checked ? 1 : 0)); l.append(i, ` ${nome}`); l.dataset.testo = nome; return l; };
    const campo = (v, nome, tot, perCento) => {
      const i = h("input", "campo-stretto"), q = [].concat(v).reduce((a, k) => a + X.area(sup, k) * (M.lavori[k] || 0), 0) / (tot || 1); Object.assign(i, { type: "number", min: 0, step: "any", value: q > 0 ? +(perCento ? 100 * q : q * tot).toFixed(1) : "", placeholder: "0" }); if (perCento) i.max = 100;
      i.dataset.campo = `${Array.isArray(v) ? "w" : v}-${perCento ? "pc" : "m2"}`; i.setAttribute("aria-label", `${nome}: ${perCento ? "percento toccato" : "m² toccati"}`); i.addEventListener("change", () => { const x = E.numero(i.value) || 0; imposta(v, perCento ? x / 100 : x / tot); }); return i;
    };
    const riga = (v, nome, classe) => { const tot = [].concat(v).reduce((a, k) => a + X.area(sup, k), 0); return { classe, celle: [casella(v, nome), fmt(tot), campo(v, nome, tot, true), campo(v, nome, tot, false)] }; };
    box.replaceChildren();
    tabella(box, [["Su che cosa lavori"], ["m²", 1], ["tocco %", 1], ["tocco m²", 1]], [riga("t", nomeVoce("t")), riga("p", nomeVoce("p")), riga("f", "Finestre"), riga(pareti, "Pareti (senza finestre)"), ...pareti.map((v) => riga(v, `a ${NOMI[v.slice(1)]}`, "sotto-voce"))], "Lavori sull'involucro");
    if (fuoco) { const i = box.querySelector(`[data-campo="${fuoco}"]`); if (i) i.focus(); }
  }
  function margini() {
    const box = $("margine"), K = M.K, m = Math.max(0.5, Math.min(6, val("margine-altezza", 3))), x = M.x, sopra = sel("sopra") || "riscaldato", o = { sopra, pianiFreddi: val("piani-freddi", 0), interpiano: interpiano() };
    const r = X.margine(st.corpi, (corpi) => { const g = E.involucroRiscaldato(E.indicatori(corpi, st.vicini), o), sup = X.superfici(g, K.per), q = X.quota(sup, M.lavori).quota, v = 100 * somma(sup.finestre) / sup.totale;
      const t = x.rq.tabella === 10 && x.rq.parte !== "nuova" ? E.htMassimo(x.zona, g.s_su_v) : x.rq.tabella === 11 ? E.htMassimoPrimoLivello(x.zona, v) : null;
      return { S: g.superficie_disperdente, V: g.volume_lordo, sv: g.s_su_v, quota: q, livello: X.livello(q, K.impianto), massimo: t ? t.valore : null }; }, m);
    M.margine = r; box.replaceChildren();
    const riga = (n, f) => ({ celle: [n, ...r.casi.map(f)] }), nome = (l) => (l ? X.LIVELLI[l].replace("ristrutturazione importante di ", "") : "—");
    const sez = tabella(box, [["Con l'edificio"], [`più basso di ${fmt(m, m % 1 ? 1 : 0)} m`, 1], ["com'è nel 3D", 1], [`più alto di ${fmt(m, m % 1 ? 1 : 0)} m`, 1]], [riga("Superficie disperdente (m²)", (c) => fmt(c.S)), riga("Volume riscaldato (m³)", (c) => fmt(c.V)), riga("S/V (1/m)", (c) => fmt(c.sv, 2)),
      riga("Involucro toccato (%)", (c) => fmt(c.quota, 1)), riga("Livello", (c) => nome(c.livello)), ...(x.rq.tabella ? [riga("H'T massimo (W/m²K)", (c) => (c.massimo === null ? "—" : fmt(c.massimo, 2)))] : [])], "Margine dalle soglie");
    const t = r.livelloIncerto || r.massimoIncerto ? `Sei a cavallo di due fasce: ${[r.livelloIncerto && "il livello", r.massimoIncerto && "l'H'T massimo"].filter(Boolean).join(" e ")} cambia con l'altezza. Misura le altezze prima di decidere.` : "Il risultato non cambia: il margine basta.";
    box.appendChild(avviso(t, r.livelloIncerto || r.massimoIncerto ? "" : "va")); sez.testi = [t]; if (K.proposta) M.sezioni.margine = sez; else delete M.sezioni.margine;
  }

  // ================================================================== 2. risposta breve sugli obblighi
  function breve() {
    const box = $("obblighi-breve"), { o, rq, massimo, testoQuote } = M.x, c = h("div", "cifre"), i = sel("intervento-199"); box.replaceChildren();
    c.append(cifra(o.esito === "nessuno" ? "no" : o.kw === null ? "da vedere" : fmt(o.kwMinimo, 1), o.esito !== "nessuno" && o.kw !== null ? "kW" : "", "di rinnovabili elettriche", o.esito === "nessuno" ? "nessuna potenza minima" : o.esito === "verificare" ? "se l'obbligo si applica: vedi le note" : "potenza minima"));
    const q = o.quote.totale;
    c.append(cifra(q === null ? "no" : fmt(q, Number.isInteger(q) ? 0 : 1), q === null ? "" : "%", "dei consumi da rinnovabili", q === null ? "nessuna quota" : testoQuote(o).replace(/^.* di /, "di ")));
    c.append(cifra(massimo !== null ? fmt(massimo, 2) : rq.tabella ? "?" : "no", massimo !== null ? "W/m²K" : "", "H'T massimo", massimo !== null ? (rq.parte === "nuova" ? "della sola parte nuova" : "media dell'involucro") : rq.tabella ? "servono altri dati" : o.data < X.DAL ? "regole di prima del 3/6/2026, non comprese" : "non richiesto"));
    box.append(h("p", "aiuto", `Per: ${nomeIntervento(i)}${M.K.proposta ? "" : " (scelto nell'elenco)"}.`), c);
    if (o.data < X.DAL) box.appendChild(avviso("Titolo chiesto prima del 3/6/2026: per isolamento e H'T valgono le tabelle del DM 26/6/2015, che EuGEnio non comprende. Le rinnovabili sono invece quelle della tua data."));
    if (M.K.impianto === "generatore" && i !== "impianto") box.appendChild(avviso("Se con il generatore rifai anche tubi e terminali è una ristrutturazione dell'impianto: dal 3/8/2026 porta l'obbligo di rinnovabili."));
    // collegamento alla pagina delle rinnovabili con lo stesso edificio e le stesse scelte
    const p = new URLSearchParams(), q0 = new URLSearchParams(location.search), id = !st.modello && !st.locale && !st.sede && typeof st.edificio === "string" && !st.edificio.includes(" + ") ? st.edificio : null, punto = id && st.puntiScelti.get(id);
    if (q0.get("archivio")) p.set("archivio", q0.get("archivio"));
    if (id) { p.set("edificio", id); if (punto) { p.set("lat", punto[1].toFixed(6)); p.set("lon", punto[0].toFixed(6)); } }
    for (const [k, v] of Object.entries({ intervento: i, titolo: sel("data-titolo"), pubblico: acceso("pubblico-199") ? "1" : "", millesimi: sel("millesimi"), uso_lombardo: sel("uso-lombardo"), ampliata: sel("superficie-ampliata") || (M.K.amp && M.K.amp.parte && M.K.amp.parte.pianta ? String(Math.round(M.K.amp.parte.pianta)) : ""), alloggi: sel("alloggi"), climatizzata: sel("superficie-climatizzata") })) if (v) p.set(k, v);
    $("verso-fer").href = `fv-dlgs199.html?${p}`;
  }
  function unita() {
    const box = $("unita"), { o, S } = M.x, r = X.unita({ kw: o.kw, S, millesimi: num("millesimi"), pianta: num("unita-pianta") }); box.replaceChildren(); delete M.sezioni.unita;
    if (!(o.kw > 0)) { box.appendChild(aiuto("Con questo intervento non c'è una potenza minima da dividere.")); return; }
    if (!r) { box.appendChild(aiuto("Scrivi i millesimi qui sopra e la pianta dell'unità.")); return; }
    const s = tabella(box, [["Lettura"], ["kW", 1]], [...(r.millesimi !== null ? [{ celle: ["quota in millesimi della potenza dell'edificio", fmt(r.millesimi, 2)] }] : []), ...(r.pianta !== null ? [{ celle: ["pianta dell'unità per lo stesso k", fmt(r.pianta, 2)] }] : [])], "Rinnovabili per una sola unità");
    s.testi = [r.millesimi !== null && r.pianta !== null ? `Fra ${fmt(r.da, 2)} e ${fmt(r.a, 2)} kW. I millesimi sono scritti solo nelle regole lombarde; altrove non abbiamo trovato un chiarimento ufficiale: chiedi al Comune.` : "I millesimi sono scritti solo nelle regole lombarde; altrove è una lettura per analogia."];
    box.appendChild(aiuto(s.testi[0])); M.sezioni.unita = s;
  }

  // ================================================================== 3. che cosa scatta a ogni livello
  function livelli() {
    const box = $("tabella-livelli"), { per, zona, testoPotenza, testoQuote, o } = M.x, scelto = sel("intervento-199"), vecchio = o.data < X.DAL, nuovo = E.htMassimo(zona, M.K.g.s_su_v), primo = M.x.quotaVetro !== null ? E.htMassimoPrimoLivello(zona, M.x.quotaVetro) : null;
    const ht = (t) => (vecchio ? "tabelle di prima, non comprese" : t ? `${fmt(t.valore, 2)} W/m²K` : "—");
    const L = [["riqualificazione", "Riqualificazione energetica", "fino al 25 % dell'involucro", "non richiesto", "sì, senza ponti termici", "no"], ["impianto", "Ristrutturazione dell'impianto", "tutto l'impianto, involucro fino al 25 %", "non richiesto", "solo sulle parti che isoli", "no"],
      ["secondo", "Secondo livello", "oltre il 25 %", vecchio ? "richiesto allora: tabelle non comprese" : "non richiesto", "sì, con i ponti termici", "no"], ["primo", "Primo livello", "oltre il 50 % e tutto l'impianto", ht(primo), "non singole: conta l'insieme", "sì"], ["nuovo", "Edificio nuovo", "o demolito e ricostruito", ht(nuovo), "non singole: conta l'insieme", "sì, a energia quasi zero"]];
    const mio = { demolizione: "nuovo", rilevante: "primo" }[scelto] || scelto; box.replaceChildren();
    const righe = L.map(([k, nome, quando, t, u, rif]) => { let r; try { r = per(k); } catch { r = null; } return { classe: k === mio ? "caso-corrente" : null, celle: [doppia(`${nome}${k === mio ? " – il tuo caso" : ""}`, quando), r ? doppia(testoPotenza(r).replace(/ \(k = .*?\)/, ""), r.esito === "nessuno" ? "" : testoQuote(r)) : "—", t, vecchio ? "tabelle di prima, non comprese" : u, rif] }; });
    const s = tabella(box, [["Livello"], ["Rinnovabili"], ["H'T massimo"], ["U massime"], ["Confronto con l'edificio di riferimento"]], righe, "Che cosa scatta a ogni livello");
    const nota = scelto === "ampliamento" ? "Ampliamento: oltre il 15 % del volume o 500 m³ la parte nuova segue la riga «Edificio nuovo», ma per lo Stato senza obbligo di rinnovabili; sotto, la riga che corrisponde alla quota di involucro." : scelto === "generatore" ? "Solo generatore: nessuna di queste righe. Il generatore nuovo ha i suoi requisiti di rendimento, che qui non ci sono." : null;
    s.testi = ["Rinnovabili già calcolate per questo edificio, con la data e la Regione scelte. «Edificio di riferimento»: il progetto si confronta con lo stesso edificio fatto secondo il decreto.", nota].filter(Boolean); s.testi.forEach((t) => box.appendChild(aiuto(t))); M.sezioni.livelli = s;
  }
  // U di partenza dall'epoca, o scritte
  const uOggi = () => { const e = epoca(), u = (id, b) => val(id, e ? b(e) : null); return { parete: u("u-parete", (e) => e.parete), tetto: u("u-tetto", (e) => e.tetto), pavimento: u("u-pavimento", (e) => e.pavimento), finestra: u("u-finestra", (e) => e.finestra) }; };
  const PARTI = [["parete", "Pareti"], ["tetto", "Tetto o ultimo solaio"], ["pavimento", "Pavimento"], ["finestra", "Finestre"]];
  // livello che conta per i limiti di U: quello scelto; nuovo e ampliamento non hanno U singole
  function datiU() {
    const scelto = sel("intervento-199"), l = ["secondo", "primo", "nuovo", "demolizione", "rilevante"].includes(scelto) ? "secondo" : "riqualificazione", lambda = Math.max(0.005, val("ob-lambda", 0.035)), posa = sel("ob-posa"), ponti = Math.max(0, val("ponti", 10)) / 100, U = uOggi(), zona = M.x.zona, I = window.EUGENIO_INCENTIVI;
    return { scelto, l, lambda, posa, ponti, U, righe: PARTI.map(([k, nome]) => { const p = k === "parete" ? posa : "esterno", lim = X.limiteU(k, zona, { posa: p, livello: l }), inc = I && zona ? I.REGOLE.U[k === "finestra" ? "finestre" : k][zona] : null, c = (v, pt) => (k === "finestra" || !v || U[k] === null ? null : X.spessore(U[k], v, { lambda, posa: p, ponti: pt }));
      return { k, nome, oggi: U[k], lim, inc, cm: lim ? c(lim.valore, l === "secondo" ? ponti : 0) : null, cmInc: c(inc, 0) }; }) };
  }
  function tabellaU() {
    const box = $("tabella-u"), D = datiU(), e = epoca(), { zona, o } = M.x; box.replaceChildren(); delete M.sezioni.u; M.U = D;
    [["u-parete", "parete"], ["u-tetto", "tetto"], ["u-pavimento", "pavimento"], ["u-finestra", "finestra"]].forEach(([id, k]) => { $(id).placeholder = e ? fmt(e[k], 2) : ""; });
    if (!zona) { box.appendChild(aiuto("Zona climatica del comune non trovata: senza non ci sono limiti da mostrare.")); return; }
    if (o.data < X.DAL) { box.appendChild(avviso("Titolo chiesto prima del 3/6/2026: questi limiti non valgono, c'erano quelli del DM 26/6/2015, non compresi.")); return; }
    const cm = (v) => (v === null ? "—" : v === 0 ? "bastano già" : `${fmt(v)} cm`), s = tabella(box, [["Parte"], ["U oggi", 1], [`U massima, zona ${zona}`, 1], ["isolante", 1], ["U per l'Ecobonus", 1], ["isolante", 1]], D.righe.map((r) => ({ celle: [r.nome, r.oggi === null ? "—" : fmt(r.oggi, 2), fmt(r.lim.valore, r.lim.aumentato ? 3 : 2), cm(r.cm), r.inc ? fmt(r.inc, 2) : "—", cm(r.cmInc)] })), "Trasmittanze massime e centimetri di isolante");
    const t = [["primo", "nuovo", "demolizione", "rilevante", "ampliamento"].includes(D.scelto) ? "Nel primo livello e negli edifici nuovi non c'è un limite per ogni parte: conta l'insieme. I valori sono quelli degli edifici esistenti, come riferimento."
      : D.l === "secondo" ? `Secondo livello: il limite vale per la parte intera, ponti termici compresi. I centimetri li contano con una maggiorazione del ${perc(100 * D.ponti, 0)}.` : "Riqualificazione: il limite vale per la sezione normale del muro, senza ponti termici.",
    D.righe[0].lim.aumentato ? "Isolamento da dentro o nell'intercapedine: limite delle pareti più alto del 30 %, solo nelle riqualificazioni. Prima controlla la condensa con la verifica di Glaser." : D.posa !== "esterno" ? "Il 30 % in più per chi isola da dentro vale solo nelle riqualificazioni, non in questo livello." : null,
    "I limiti dell'Ecobonus sono altri, e non contano i ponti termici. Il pavimento è trattato come una parete verso l'esterno: terreno e locali freddi aiutano, quindi i centimetri veri possono essere meno.", e || D.U.parete !== null ? null : "Scegli l'epoca, o scrivi le U, per avere i centimetri."].filter(Boolean);
    t.forEach((x) => box.appendChild(aiuto(x))); s.testi = [...t, `λ dell'isolante ${fmt(D.lambda, 3)} W/mK${e ? `; U di partenza dell'epoca «${e.nome}», valori tipici di EuGEnio, dove non sono scritte` : ""}. Limiti: DM 28/10/2025, Allegato 1, Appendice B, edifici esistenti.`]; if (e || D.U.parete !== null) M.sezioni.u = s;
  }
  function statoHt() {
    const box = $("ht"), D = M.U, { rq, massimo } = M.x, { g, g0, sup, cl } = M.K, scelto = sel("intervento-199"); box.replaceChildren(); delete M.sezioni.ht;
    const lim = Object.fromEntries(D.righe.map((r) => [r.k, r])); for (const k of ["parete", "tetto", "pavimento"]) $(`cm-${k}`).placeholder = lim[k].cm === null ? "" : fmt(lim[k].cm); $("u-nuove").placeholder = lim.finestra.lim ? fmt(lim.finestra.lim.valore, 2) : "";
    if (["nuovo", "demolizione", "ampliamento"].includes(scelto)) { box.appendChild(aiuto("Qui si stima l'edificio che c'è. Per quello nuovo, o per la parte nuova, servono le stratigrafie del progetto: conta il massimo indicato sopra.")); return; }
    if (Object.values(D.U).some((v) => v === null)) { box.appendChild(aiuto("Scegli l'epoca dell'edificio, o scrivi le U, qui sopra in «Trasmittanze massime e centimetri di isolante».")); return; }
    const sopra = sel("sopra") || "riscaldato", ed = { superfici: Object.fromEntries(SETT.map((s) => [s, { lorda: g.pareti_per_orientamento[s], vetrata: sup.finestre[s], opaca: sup.pareti[s] }])), tetto: sup.tetto, pavimento: sup.pavimento, perimetro: g0.perimetro_esposto, sopra, falde: g0.superficie_tetti, volumeSottotetto: g0.volume_sottotetto, sotto: val("piani-freddi", 0) > 0 ? "garage" : sel("sotto") || "terreno" };
    const inv = { U: D.U, ponti: D.ponti, copertura: "media", infiltrazione: 0 }, sp = (k) => val(`cm-${k}`, lim[k].cm || 0), x = { parete: { cm: sp("parete"), lambda: D.lambda, posa: D.posa }, tetto: { cm: sp("tetto"), lambda: D.lambda }, pavimento: { cm: sp("pavimento"), lambda: D.lambda }, finestre: { U: val("u-nuove", lim.finestra.lim ? lim.finestra.lim.valore : D.U.finestra) } };
    const pareti = somma(sup.pareti), q = { parete: pareti > 0 ? SETT.reduce((a, s) => a + (cl.con.voci[`w${s}`] || 0), 0) / pareti : 0, tetto: M.lavori.t || 0, pavimento: M.lavori.p || 0, finestre: M.lavori.f || 0 }, ci = Object.values(q).some((v) => v > 0);
    const oggi = X.stimaHt(ed, inv, sup.totale), dopo = ci ? X.dopoHt(ed, inv, Object.fromEntries(Object.entries(q).filter(([, v]) => v > 0).map(([k, v]) => [k, { ...x[k], quota: v }])), sup.totale) : null, testi = [], metti = (t, tipo) => { box.appendChild(tipo === undefined ? aiuto(t) : avviso(t, tipo)); testi.push(t); };
    const mas = rq.tabella ? massimo : null, senza = M.x.o.data < X.DAL ? "regole di prima del 3/6/2026, non comprese" : rq.tabella ? "servono altri dati" : "non richiesto in questo caso", c = h("div", "cifre"); c.append(cifra(fmt(oggi.ht, 2), "W/m²K", "H'T stimato oggi")); if (dopo) c.append(cifra(fmt(dopo.ht, 2), "W/m²K", "dopo i lavori segnati")); c.append(cifra(mas !== null ? fmt(mas, 2) : rq.tabella || M.x.o.data < X.DAL ? "?" : "no", mas !== null ? "W/m²K" : "", "massimo di legge", mas === null ? senza : null)); box.appendChild(c);
    if (mas !== null && dopo) metti(dopo.ht <= mas + 1e-9 ? "Con i lavori segnati la stima sta sotto il massimo." : `Con i lavori segnati la stima supera il massimo di ${fmt(dopo.ht - mas, 2)} W/m²K.`, dopo.ht <= mas + 1e-9 ? "va" : "non-va");
    if (mas !== null) { const k = X.combinazioni(ed, inv, x, mas, sup), p = k.prima; metti(oggi.ht <= mas + 1e-9 ? "La stima di oggi è già sotto il massimo." : p ? `La combinazione più corta che basta: ${p.nomi.join(" + ")} (${perc(p.quota, 0)} dell'involucro), H'T ${fmt(p.ht, 2)} W/m²K.` : "Con questi spessori nemmeno isolando tutto si scende sotto il massimo: servono più centimetri, finestre migliori o meno ponti termici."); M.combinazioni = k; }
    const nomi = { pareti: "pareti", tetto: "tetto o ultimo solaio", pavimento: "pavimento", finestre: "finestre", ponti: "ponti termici" }, pt = (r, k) => fmt(r.H[k] / sup.totale, 3);
    const s = tabella(box, [["Quanto pesa"], ["oggi W/m²K", 1], ["oggi %", 1], ...(dopo ? [["dopo W/m²K", 1]] : [])], [...Object.keys(nomi).map((k) => ({ celle: [nomi[k], pt(oggi, k), fmt(100 * oggi.H[k] / oggi.totale), ...(dopo ? [pt(dopo, k)] : [])] })), { classe: "totale", celle: ["totale", fmt(oggi.ht, 3), "100", ...(dopo ? [fmt(dopo.ht, 3)] : [])] }], "H'T stimato");
    metti("Stima, non verifica: ponti termici in percento; terreno, cantina e sottotetto come nel Fabbisogno. Con molto isolante i ponti termici pesano di più, e spesso è lì che il limite non si raggiunge."); s.testi = [`H'T stimato oggi ${fmt(oggi.ht, 2)} W/m²K${dopo ? `, dopo i lavori ${fmt(dopo.ht, 2)}` : ""}; massimo: ${mas !== null ? `${fmt(mas, 2)} W/m²K` : senza}.`, ...testi, `Isolante dopo i lavori: pareti ${fmt(x.parete.cm, 1)} cm, tetto ${fmt(x.tetto.cm, 1)} cm, pavimento ${fmt(x.pavimento.cm, 1)} cm; finestre U ${fmt(x.finestre.U, 2)} W/m²K.`]; M.sezioni.ht = s; M.ht = { oggi: oggi.ht, dopo: dopo && dopo.ht, massimo: mas };
  }

  // ================================================================== 4. casi particolari
  function mostraAmpliamento() {
    const box = $("ampliamento"), a = M.K.amp, tipo = sel("amp-parte"), { zona, o } = M.x; box.replaceChildren(); delete M.sezioni.ampliamento;
    $("campo-amp-volume").hidden = $("campo-amp-superficie").hidden = tipo !== "misure"; $("campo-amp-base").hidden = sel("amp-impianto") !== "autonomo";
    const lista = $("amp-corpi"); lista.replaceChildren();
    if (tipo === "corpi") st.corpi.forEach((c) => { const l = h("label", "casella"), i = h("input"); i.type = "checkbox"; i.checked = M.corpiNuovi.has(String(c.id)); i.addEventListener("change", () => { if (i.checked) M.corpiNuovi.add(String(c.id)); else M.corpiNuovi.delete(String(c.id)); rifai(); }); l.append(i, ` ${A.nomeCorpo(c.id)}: ${fmt(E.areaCorpo(c))} m², gronda ${fmt(c.gronda, 1)} m`); lista.appendChild(l); });
    if (!a) return;
    if (a.errore) { box.appendChild(aiuto(a.errore)); return; }
    const p = a.parte, t = E.htMassimo(zona, p.sv), righe = [["Volume nuovo", `${fmt(p.volume)} m³`, a.oltre500 ? "oltre 500 m³" : "fino a 500 m³"], ["Rispetto all'esistente", a.percento === null ? "—" : perc(a.percento), a.percento === null ? "scrivi il volume dell'unità" : a.oltre15 ? "oltre il 15 %" : "fino al 15 %"], ["Volume riscaldato di confronto", a.base > 0 ? `${fmt(a.base)} m³` : "—", sel("amp-impianto") === "autonomo" ? "singola unità (impianto autonomo)" : "intero edificio (impianto centralizzato)"],
      ["Superficie disperdente della parte nuova", p.disperdente > 0 ? `${fmt(p.disperdente)} m²` : "—", "senza le parti verso l'esistente riscaldato"], ["S/V della parte nuova", p.sv ? `${fmt(p.sv, 2)} 1/m` : "—", ""]];
    if (a.come === "nuovo") righe.push(["H'T massimo della parte nuova", o.data < X.DAL ? "regole di prima, non comprese" : t ? `${fmt(t.valore, 2)} W/m²K` : "—", t ? `zona ${zona}, ${t.fascia}, Tabella 10` : ""]);
    if (a.come === "esistente") righe.push(["Involucro toccato, parte nuova compresa", a.quota === null ? "scrivi la superficie" : perc(a.quota), a.livello ? X.LIVELLI[a.livello] : ""]);
    const esito = a.separata ? "Nuova unità accatastata a parte: è un edificio nuovo, non un ampliamento." : a.come === "nuovo" ? "La parte nuova va trattata come un edificio nuovo. Le verifiche riguardano solo lei." : a.come === "esistente" ? "Sotto entrambe le soglie: valgono le regole degli edifici esistenti, con la quota che comprende la parte nuova." : "Manca un dato per decidere.";
    box.appendChild(h("p", "esito-intervento", esito)); const s = tabella(box, [["Dato"], ["Valore"], ["Che cosa vuol dire"]], righe.map((celle) => ({ celle })), "Ampliamento o recupero di volumi");
    s.testi = [esito, "Regole: DM 28/10/2025, Allegato 1, paragrafo 1.3, e indicazioni del Ministero del 12/6/2026 (copia). Nella quota la parte nuova è contata come tutta toccata: è una lettura di EuGEnio."]; box.appendChild(aiuto(s.testi[1])); M.sezioni.ampliamento = s;
  }
  function cambioUso() {
    const box = $("cambio-uso"); box.replaceChildren(); delete M.sezioni.uso; if (!sel("cu-caldo")) return;
    const r = X.cambioUso({ caldo: sel("cu-caldo"), prima: sel("cu-prima"), dopo: sel("cu-dopo"), unita: sel("cu-unita"), lavori: !!M.K.cl.livello, livello: M.K.cl.livello });
    const titolo = { nuovo: "Probabilmente: edificio nuovo", ampliamento: "Probabilmente: ampliamento", esistente: "Probabilmente: edificio esistente", nessuno: "Probabilmente: nessun requisito nuovo", chiedere: "Da chiedere al Comune" }[r.esito];
    box.append(h("p", "esito-intervento", titolo), aiuto(r.testo)); if (r.letture.length) { const ul = h("ul", "aiuto elenco"); r.letture.forEach((t, i) => ul.appendChild(h("li", null, `${i ? "Seconda" : "Prima"} lettura. ${t}`))); box.appendChild(ul); }
    const f = h("p", "aiuto", "Fonte: "), a = h("a", null, r.fonte.nome); a.href = r.fonte.indirizzo; f.appendChild(a); box.appendChild(f);
    M.sezioni.uso = { titolo: "Cambio d'uso", intestazioni: [], righe: [], testi: [`${titolo}. ${r.testo}`, ...r.letture, `Fonte: ${r.fonte.nome}.`] };
  }
  function diagnosi() {
    const box = $("diagnosi"), l = X.diagnosi({ lavoro: sel("dia-lavoro"), potenza: num("dia-potenza"), intero: acceso("dia-intero"), appalto: acceso("dia-appalto"), livello: { primo: "primo", secondo: "secondo" }[sel("intervento-199")], superficie: netta(), data: M.x.o.data }); box.replaceChildren(); delete M.sezioni.diagnosi;
    if (!l.length) { if (sel("dia-lavoro") !== "no" || acceso("dia-appalto")) box.appendChild(aiuto("Nessuno dei casi che EuGEnio conosce. Controlla le regole della tua Regione.")); return; }
    l.forEach((x) => { box.appendChild(avviso(`${x.caso}: ${x.esito}.`, x.esito === "obbligatoria" ? "non-va" : x.esito === "da verificare" ? "" : "va")); const p = h("p", "aiuto", `${x.testo}${x.chi ? ` La redige ${x.chi}.` : ""} Fonte: `), a = h("a", null, x.fonte.nome); a.href = x.fonte.indirizzo; p.appendChild(a); box.appendChild(p); });
    const t = "Casi letti in articoli e sintesi, non sui testi in Gazzetta: ricontrollali prima di decidere. Le Regioni possono avere regole proprie."; box.appendChild(aiuto(t));
    M.sezioni.diagnosi = { titolo: "Serve una diagnosi energetica?", intestazioni: ["Caso", "Esito", "Perché", "Fonte"], righe: l.map((x) => [x.caso, x.esito, `${x.testo}${x.chi ? ` La redige ${x.chi}.` : ""}`, x.fonte.nome]), testi: [t] };
  }
  const DEROGHE = [["vincolo", "L'edificio è vincolato, o il piano comunale lo protegge", "Alcuni requisiti si possono ridurre, ma lo decide l'ente, non EuGEnio.", "parere scritto dell'ente di tutela"], ["altezza", "Con l'isolante o il pavimento radiante le stanze diventano più basse", "Ammessi fino a 10 cm in meno di altezza interna (DM 28/10/2025, Allegato 1, par. 2.3, c. 4).", "altezze misurate prima e dopo"],
    ["strato", "Lo strato si rifà solo per l'impianto (per esempio un pavimento radiante)", "Nessun limite di U per quello strato (par. 1.4.3, c. 3).", "descrizione nella relazione tecnica"], ["finitura", "Rifai solo finiture, o l'intonaco su meno del 10 %", "Di regola resta fuori dai requisiti minimi.", "computo con i m² toccati"],
    ["sottotetto", "Rifai il tetto sopra un sottotetto freddo", "Fuori dai requisiti minimi; è consigliato isolare l'ultimo solaio. Segnalo in «Parti non riscaldate».", "sezione con il sottotetto"], ["rinnovabili", "Le rinnovabili non ci stanno, o non convengono", "Va motivato nella relazione: i motivi e i conti sono nella pagina «Obbligo di rinnovabili».", "relazione tecnica"],
    ["cam", "È un appalto pubblico", "Da verificare: i criteri ambientali del 2022 risultano chiedere, nel primo livello, un edificio a energia quasi zero. Dal 2/2/2026 ci sono quelli del DM 24/11/2025: controlla se la richiesta c'è ancora. Guarda anche «Serve una diagnosi energetica?».", "capitolato e criteri ambientali minimi in vigore"]];
  function deroghe() {
    const box = $("deroghe"); box.replaceChildren();
    for (const [id, nome, effetto, serve] of DEROGHE) { const l = h("label", "casella"), i = h("input"); i.type = "checkbox"; i.checked = M.deroghe.has(id); i.dataset.deroga = id; i.addEventListener("change", () => { if (i.checked) M.deroghe.add(id); else M.deroghe.delete(id); salvaIndirizzo(); deroghe(); box.querySelector(`[data-deroga="${id}"]`).focus(); }); l.append(i, ` ${nome}`); box.appendChild(l); if (i.checked) box.appendChild(aiuto(`${effetto} Da procurarsi: ${serve}.`)); }
  }
  const IMPIANTI = { no: "no", generatore: "solo generatore", unita: "una sola unità", tutto: "tutto" };
  function tappe() {
    const box = $("tappe"), { sup } = M.K, fuoco = document.activeElement && box.contains(document.activeElement) ? document.activeElement.dataset.campo : null; box.replaceChildren(); delete M.sezioni.tappe; $("aggiungi-tappa").disabled = M.tappe.length >= 8;
    if (!M.tappe.length) return;
    const P = SETT.map((s) => `w${s}`), r = X.tappe(sup, M.tappe), nome = (l) => (l ? grande(X.LIVELLI[l]) : "—");
    M.tappe.forEach((t, n) => {
      const f = h("fieldset", "tappa"), c = h("div", "riga-campi"); f.appendChild(h("legend", null, `Tappa ${n + 1}`));
      const campo = (testo, e, chiave) => { const l = h("label", null, `${testo} `); e.dataset.campo = `${n}-${chiave}`; l.appendChild(e); c.appendChild(l); };
      const d = Object.assign(h("input"), { type: "month", value: t.data }); d.addEventListener("change", () => { t.data = /^\d{4}-\d{2}$/.test(d.value) ? d.value : ""; rifai(); }); campo("Quando", d, "data");
      for (const [testo, v] of [["Tetto (%)", ["t"]], ["Pavimento (%)", ["p"]], ["Finestre (%)", ["f"]], ["Pareti (%)", P]]) { const i = Object.assign(h("input", "campo-stretto"), { type: "number", min: 0, max: 100, step: "any", value: t.lavori[v[0]] ? +(100 * t.lavori[v[0]]).toFixed(1) : "", placeholder: "0" }); i.addEventListener("change", () => { const x = Math.min(1, Math.max(0, (E.numero(i.value) || 0) / 100)); for (const k of v) if (x > 0) t.lavori[k] = x; else delete t.lavori[k]; rifai(); }); campo(testo, i, v[0]); }
      const s = h("select"); Object.entries(IMPIANTI).forEach(([k, v]) => { const o = h("option", null, v); o.value = k; s.appendChild(o); }); s.value = t.impianto; s.addEventListener("change", () => { t.impianto = s.value; rifai(); }); campo("Impianto rifatto", s, "imp");
      const b = h("button", "bottone secondario piccolo", "Togli"); b.type = "button"; b.setAttribute("aria-label", `Togli la tappa ${n + 1}`); b.addEventListener("click", () => { M.tappe.splice(n, 1); rifai(); }); c.appendChild(b); f.appendChild(c); box.appendChild(f);
    });
    M.sezioni.tappe = tabella(box, [["Tappa"], ["da sola %", 1], ["livello da sola"], ["fino a qui %", 1], ["livello di tutte insieme"]], r.map((t, n) => ({ celle: [`${n + 1}${t.data ? ` – ${t.data.slice(5)}/${t.data.slice(0, 4)}` : ""}`, fmt(t.quota, 1), nome(t.livello), fmt(t.insieme.quota, 1), nome(t.insieme.livello)] })), "Lavori a tappe");
    M.sezioni.tappe.testi = ["Una superficie rifatta due volte conta una volta. Le fonti lette non dicono come sommare lavori fatti in anni diversi: EuGEnio mostra le due quote, non sceglie fra loro."]; box.appendChild(aiuto(M.sezioni.tappe.testi[0]));
    if (fuoco) { const i = box.querySelector(`[data-campo="${fuoco}"]`); if (i) i.focus(); }
  }

  // ------------------------------------------------------------------ area solare equivalente estiva
  async function annoTipo(istat) {        // ogni valore è la media dell'ora che finisce all'istante scritto, come nelle altre pagine
    try {
      const r = await fetch(`/api/anno-tipo/${istat}/ore`); if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) return null;
      const d = await r.json(); if (!Array.isArray(d.ghi) || d.ghi.length < 8736) return null;
      const t0 = Date.parse(/(Z|[+-]\d{2}:?\d{2})$/.test(d.inizio) ? d.inizio : `${d.inizio}Z`) + (d.riferimento === "inizio" ? 3600000 : 0); return E.completaClima({ ...d, inizio: new Date(t0).toISOString(), tipo: true });
    } catch { return null; }
  }
  const medio = (v) => { const l = v.filter((x) => x !== null && x !== undefined); return l.reduce((a, b) => a + b, 0) / Math.max(1, l.length); };
  async function calcolaSolare() {
    const b = $("calcola-solare"), dire = (t, e) => A.messaggio("messaggio-solare", t, e), giro = ++M.giro; b.disabled = true;
    try {
      dire("Calcolo le ombre e il sole di luglio…");
      const corpi = st.corpi.map((c) => ({ ...c, quota: A.rel(c) })), vicini = st.vicini.map((c) => ({ ...c, quota: A.rel(c) })), tutte = E.partiFacciate(corpi, vicini), parti = SETT.flatMap((s) => { const l = tutte.filter((p) => p.settore === s); return l.length <= 8 ? l : Array.from({ length: 8 }, (_, k) => l[Math.floor((k + 0.5) * l.length / 8)]); });
      if (!parti.length) throw new Error("nessuna parete esposta");
      const oz = await A.orizzonti(parti.map((p) => p.centro), A.ostacoliRelativi(), await A.orizzonteLontano()), [lon, lat] = st.proj.indietro([0, 0]), cl = (st.comune && await annoTipo(st.comune.istat)) || E.completaClima(await A.clima()), R = await annoTipo(ROMA);
      if (giro !== M.giro) return;
      const t0 = Date.parse(cl.inizio), i0 = cl.ghi.findIndex((_, i) => new Date(t0 + (i - 0.5) * 3600000).getUTCMonth() === 6), luglio = { ...cl, inizio: new Date(t0 + i0 * 3600000).toISOString(), ghi: cl.ghi.slice(i0, i0 + 744), dhi: cl.dhi ? cl.dhi.slice(i0, i0 + 744) : null, t: null };
      if (!luglio.dhi) luglio.dhi = luglio.ghi.map(() => null);
      const irr = E.irraggiamentoFacciate(luglio, lat, lon, parti, oz), per = {};
      for (const s of SETT) { const l = parti.map((p, k) => [p, irr[k].mensile[6]]).filter(([p]) => p.settore === s), a = l.reduce((t, [p]) => t + p.area, 0); if (a > 0) per[s] = l.reduce((t, [p, v]) => t + p.area * v, 0) / a * 1000 / 744; }
      M.solare = { edificio: st.edificio, luglio: per, roma: R ? medio(R.ghi) : null, clima: cl.tipo ? "anno tipo del comune" : cl.sintetico ? "anno sintetico di prova: il clima del comune non è disponibile" : `anno ${cl.anno}`, provvisorio: !!cl.sintetico };
      dire(""); solare();
    } catch (e) { console.warn(e); dire(`Calcolo non riuscito: ${e.message || e}`, true); } finally { b.disabled = false; }
  }
  function solare() {
    const box = $("solare"), e = epoca(), q = M.solare; $("g-vetro").placeholder = e ? fmt(e.g, 2) : "0,75"; $("as-roma").placeholder = q && q.roma ? fmt(q.roma) : "dall'anno tipo"; box.replaceChildren(); delete M.sezioni.solare;
    if (!q || q.edificio !== st.edificio) return;
    const roma = num("as-roma") || q.roma, utile = netta(), g = val("g-vetro", e ? e.g : 0.75), comune = Math.max(0, Math.min(100, val("schermo", 60))) / 100, casa = usoScelto() === "residenziale", telaio = val("as-telaio", 25) / 100;
    if (!roma) { box.appendChild(aiuto("Il clima di Roma non risponde: scrivi tu il sole medio annuo sul piano orizzontale, in W/m².")); return; }
    const passa = Object.fromEntries(SETT.map((s) => [s, M.schermi[s] ?? comune])), r = X.areaSolare({ finestre: SETT.filter((s) => q.luglio[s] !== undefined).map((s) => ({ settore: s, m2: M.K.sup.finestre[s], luglio: q.luglio[s] })), g, schermo: passa, telaio, roma, utile, residenziale: casa });
    if (!r) { box.appendChild(aiuto("Serve la superficie netta: scrivila in «Piani e superfici».")); return; }
    const c = h("div", "cifre"); c.append(cifra(fmt(r.rapporto, 3), "", "area solare ÷ superficie utile", `${fmt(r.area, 1)} m² su ${fmt(utile)} m²`), cifra(fmt(r.limite, 3), "", "limite del decreto", casa ? "abitazioni" : "altri usi")); box.appendChild(c);
    const t = r.sotto ? "La stima sta sotto il limite." : `La stima supera il limite: il sole che entra va ridotto al ${fmt(100 * r.serve)} % di questo, per esempio con schermature esterne.`; box.appendChild(avviso(t, r.sotto ? "va" : "non-va"));
    const campo = (f) => { const i = Object.assign(h("input", "campo-stretto"), { type: "number", min: 0, max: 100, step: "any", value: M.schermi[f.settore] === undefined ? "" : Math.round(100 * M.schermi[f.settore]), placeholder: fmt(100 * comune) }); i.setAttribute("aria-label", `Sole che passa con le schermature chiuse, lato ${NOMI[f.settore]}, in percento`); i.addEventListener("change", () => { const v = E.numero(i.value); if (v === null) delete M.schermi[f.settore]; else M.schermi[f.settore] = Math.max(0, Math.min(100, v)) / 100; salvaIndirizzo(); solare(); }); return i; };
    const s = tabella(box, [["Finestre a"], ["m²", 1], ["sole di luglio W/m²", 1], ["passa %", 1], ["peso %", 1]], r.righe.map((f) => ({ celle: [NOMI[f.settore], fmt(f.m2, 1), fmt(f.luglio), campo(f), fmt(100 * f.peso)] })), "Area solare equivalente estiva");
    s.testi = [`Area solare ÷ superficie utile: ${fmt(r.rapporto, 3)}; limite ${fmt(r.limite, 3)}. ${t}`, `Vetro g ${fmt(g, 2)}, telaio ${fmt(100 * telaio)} %, sole medio annuo a Roma ${fmt(roma)} W/m² sul piano orizzontale${num("as-roma") ? " (scritto da te)" : " (anno tipo di EuGEnio)"}; sole di luglio: ${q.clima}. È una stima: la verifica di legge usa i dati climatici e le ombre previsti dal decreto, e riguarda edifici nuovi e primo livello.`]; box.appendChild(aiuto(s.testi[1])); M.sezioni.solare = s;
  }

  // ================================================================== modulo di edificio3d.js
  const rifai = () => { salvaIndirizzo(); if (st.corpi.length && st.geometria) A.obblighi(); };
  PAGINE.push({
    collega(x) {
      A = x; ({ $, h, fmt } = A); st = A.stato;
      N.EPOCHE.forEach((e) => { const o = h("option", null, e.nome); o.value = e.id; $("epoca").appendChild(o); });
      deroghe();
      for (const id of ["passo-intervento", "passo-livelli", "passo-casi", "riquadro-unita"]) $(id).addEventListener("change", (e) => { if (e.target.id && !["deroghe-note"].includes(e.target.id)) rifai(); });
      $("passo-obblighi").addEventListener("change", (e) => { if (e.target.id === "intervento-199") M.manuale = true; }, true);      // in cattura: prima del conto di edificio3d.js
      $("calcola-solare").addEventListener("click", calcolaSolare);
      $("aggiungi-tappa").addEventListener("click", () => { M.tappe.push({ data: "", lavori: {}, impianto: "no" }); rifai(); });
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["lavori", "livello_mio", "deroghe", "tappe", "schermi", "amp_corpi"], pronto: () => st.pronto,
        leggi: () => (st.pronto ? { lavori: X.scriviLavori(M.lavori) || null, livello_mio: M.manuale ? "1" : null, deroghe: [...M.deroghe].join("_") || null, tappe: X.scriviTappe(M.tappe) || null, schermi: Object.entries(M.schermi).map(([k, v]) => `${k}${Math.round(100 * v)}`).join("_") || null, amp_corpi: [...M.corpiNuovi].join("~") || null } : null),
        applica(p) {
          M.lavori = X.leggiLavori(p.get("lavori")); M.tappe = X.leggiTappe(p.get("tappe")); M.manuale = p.get("livello_mio") === "1" || (!p.get("lavori") && M.manuale);
          M.deroghe = new Set((p.get("deroghe") || "").split("_").filter((d) => DEROGHE.some((x) => x[0] === d))); M.corpiNuovi = new Set((p.get("amp_corpi") || "").split("~").filter(Boolean).slice(0, 50));
          for (const v of (p.get("schermi") || "").split("_")) { const m = v.match(/^(NE|NO|SE|SO|N|E|S|O)(\d{1,3})$/); if (m) M.schermi[m[1]] = Math.min(100, +m[2]) / 100; }
          deroghe(); rifai();
        } });
    },
    // prima del conto di edificio3d.js: l'elenco degli interventi segue i lavori, salvo scelta dell'utente
    perObblighi() {
      if (!st.corpi.length || !st.geometria) return undefined;
      if (M.edificio !== null && M.edificio !== st.edificio) { M.corpiNuovi.clear(); M.solare = null; }
      M.edificio = st.edificio; const K = (M.K = conto()), s = $("intervento-199");
      if (K.proposta && !M.manuale && s.value !== K.proposta) { s.value = K.proposta; M.mio = true; salvaIndirizzo(); }
      if (!K.proposta && M.mio && !M.manuale) { s.value = "primo"; M.mio = false; salvaIndirizzo(); }      // lavori tolti: si torna alla partenza
      if (s.value === K.proposta) M.manuale = false;
      return { geometria: K.g, vetro: K.vetro, ridotto: K.g.tolto.volume > 0, ampliamento: K.amp && K.amp.come, svNuova: K.amp && K.amp.parte ? K.amp.parte.sv : null, piantaNuova: K.amp && K.amp.parte ? K.amp.parte.pianta : null };
    },
    obblighiFatti(x) { M.x = x; margini(); risposta(); tabellaLavori(); breve(); unita(); livelli(); tabellaU(); statoHt(); mostraAmpliamento(); cambioUso(); diagnosi(); tappe(); solare(); M.fatti = (M.fatti || 0) + 1; return undefined; },
    report(r) {
      const d = DEROGHE.filter((x) => M.deroghe.has(x[0])), note = $("deroghe-note").value.trim(), S = M.sezioni;
      const der = d.length || note ? { titolo: "Deroghe e vincoli: lista di controllo", intestazioni: d.length ? ["Caso", "Effetto", "Da procurarsi"] : [], righe: d.map((x) => x.slice(1)), testi: note ? [`Appunti: ${note}`] : [] } : null;
      const l = [S.intervento, S.margine, S.livelli, S.unita, S.u, S.ht, S.ampliamento, S.uso, S.diagnosi, S.solare, der, S.tappe].filter(Boolean);
      r.sezioni_edificio = [...(r.sezioni_edificio || []), ...l];
      r.fonti = [...(r.fonti || []), ...["dm", "guida", "mase"].map((k) => `${X.FONTI[k].nome} – ${X.FONTI[k].indirizzo}`)];
      r.note = [...(r.note || []), "Il tipo di intervento è una stima dai lavori segnati e dalla sagoma 3D: lo decidono il progettista e il Comune."];
      return undefined;
    },
  });
  window.EUGENIO_OBBLIGHI_PAGINA = { M };
})();
