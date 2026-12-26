"use strict";
// Pagina «Obbligo di rinnovabili (D.Lgs. 199/2021)» (26/12/2026): modulo di edificio3d.js (window.EUGENIO_PAGINE_FV). Mappa, tetti e
// aree sono in edificio3d.js; le regole in obbligo_fer.js, le verifiche e il testo in obbligo_verifica.js, S in impronta.js.
// La pagina funziona anche senza edificio: bastano comune e superficie scritti a mano.
// Conti economici: li scrive l'utente oppure arrivano da «Calcolo FV in autoconsumo» con sessionStorage["eugenio-fv-risultati"] =
//   { versione: 1, kwp, van, tir, pbt, lcoe }   (tir in %, pbt in anni, lcoe in €/kWh; null = non calcolabile)
(function () {
  const PAGINE = (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []);
  const O = window.EUGENIO_OBBLIGO, V = window.EUGENIO_VERIFICA_FER, I = window.EUGENIO_IMPRONTA;
  const SERVIZI = ["acs", "risc", "raff"], ECONOMIA = ["kwp", "van", "tir", "pbt", "lcoe"], CHIAVE = "eugenio-fv-risultati";
  const fmt = window.EUGENIO_NUMERI.formato;
  let A = null, E, $, h, st, attesa = 0, campo = null, giro = 0;
  const F = { luogo: null, dallEdificio: "", r: null };          // luogo = { istat, nome, mano }; r = ultimo risultato
  const attiva = () => !!(A && $("passo-titolo"));
  const n = (id) => { const e = $(id); return e && e.value !== "" ? E.numero(e.value) : null; };
  const pos = (id) => { const v = n(id); return v !== null && v > 0 ? v : null; };
  const it = (d) => d.split("-").map(Number).reverse().join("/");
  const pct = (v) => (v === null ? "–" : `${fmt(v, Number.isInteger(v) ? 0 : 1)} %`);
  const k3 = (k) => fmt(k, [2, 3].find((d) => Math.abs(k - +k.toFixed(d)) < 1e-9) || 4);

  // ------------------------------------------------------------------ ingressi
  async function comuneDellEdificio() {
    const id = st.edificio ? `${st.edificio}|${st.corpi.length}` : "";
    if (id === F.dallEdificio) return;
    F.dallEdificio = id;
    if (!id || !st.proj) return;
    const mio = ++giro;
    let c = st.comune;
    if (!c && window.EUGENIO_CONFINI) { try { c = await window.EUGENIO_CONFINI.comuneNelPunto(...st.proj.indietro([0, 0])); } catch { /* si scrive a mano */ } }
    if (mio !== giro || !c) return;
    F.luogo = { istat: c.istat, nome: c.nome, mano: false };
    campo.mostra(c.istat);
    calcola();
  }
  function superfici(regione) {
    const mano = pos("superficie-fer"), aggetto = pos("sporto-fer") || 0;
    let sagoma = null, conAggetto = null;
    if (st.corpi.length) { sagoma = I.superficie(st.corpi); conAggetto = aggetto ? I.superficie(st.corpi, { aggetto }) : null; }
    return { mappa: sagoma, conAggetto, aggetto, S: V.superfici({ sagoma, conAggetto, aggetto, regione, mano }) };
  }
  function mostraCampi(regione, intervento, data) {
    $("campo-uso-fer").hidden = !(regione === "03" && data >= "2027-01-01" && ["nuovo", "demolizione", "ampliamento"].includes(intervento));
    $("campo-ampliata").hidden = intervento !== "ampliamento";
    const er = regione === "08" && data >= "2022-07-29" && data < "2026-08-03" && ["nuovo", "demolizione", "rilevante"].includes(intervento);
    $("campo-alloggi-fer").hidden = $("campo-climatizzata").hidden = !er;
    $("campo-sporto").hidden = !st.corpi.length || !!pos("superficie-fer");
  }

  // ------------------------------------------------------------------ calcolo
  function calcola() {
    if (!attiva()) return;
    const data = $("titolo-199").value || new Date().toLocaleDateString("sv-SE"), intervento = $("intervento-fer").value;
    const regione = F.luogo ? O.regioneDaIstat(F.luogo.istat) : null, sup = superfici(regione);
    mostraCampi(regione, intervento, data);
    F.r = null;
    mostraSuperficie(sup);
    const svuota = (t, errore = false) => {
      ["cifre-fer", "tabella-fer", "note-fer", "grafico-verifica", "avvisi-posa", "tabella-quote"].forEach((id) => $(id).replaceChildren());
      A.messaggio("messaggio-verifica", ""); A.messaggio("messaggio-quote", ""); $("testo-relazione").value = "";
      $("tabella-fer").appendChild(h("p", errore ? "messaggio errore" : "aiuto", t));
    };
    if (!sup.S) return svuota("Scegli un edificio sulla mappa o scrivi la superficie S.");
    const uso = $("campo-uso-fer").hidden ? null : $("uso-fer").value || null, clima = $("campo-climatizzata").hidden ? null : pos("climatizzata-fer");
    let o;
    try {
      o = O.calcola({ superficie: sup.S.nazionale, superficieRegionale: sup.S.regionale, intervento, pubblico: $("pubblico-fer").checked, data, regione, usoLombardo: uso,
        superficieAmpliata: pos("ampliata-fer"), alloggi: pos("alloggi-fer"), superficieClimatizzata: clima, residenziale: !clima,
        centroStorico: $("centro-storico").checked, millesimi: n("millesimi-fer") });
    } catch (e) { return svuota(`Controlla i dati: ${e.message}.`, true); }
    const aree = st.aree.map((a) => ({ a, c: A.conteggio(a) })), disegnata = aree.reduce((s, x) => s + x.c.kwp, 0);
    const scritta = n("previsto-fer"), prevista = scritta !== null && scritta >= 0 ? scritta : disegnata;
    const [lw, ll] = A.latiModulo();
    const potenza = V.potenza(o, { prevista, altra: pos("altra-fer") || 0, modulo_w: pos("modulo-w") || 430, area_modulo: lw * ll });
    const consumi = Object.fromEntries(SERVIZI.map((k) => [k, { tot: pos(`${k}-tot`), rin: pos(`${k}-rin`) }]));
    const quote = V.quote(o, consumi, $("teleriscaldamento").checked);
    const deroga = { motivi: [...document.querySelectorAll("#motivi-fer input:checked")].map((x) => x.value), note: $("note-deroga").value.trim() };
    const economia = Object.fromEntries(ECONOMIA.map((k) => [k, n(`eco-${k}`)]));
    F.r = { o, sup, potenza, quote, deroga, economia, consumi, disegnata, aree, daTetti: scritta === null && aree.length > 0 };
    mostraEsito(); mostraVerifica(); mostraQuote(); mostraDeroga();
    $("testo-relazione").value = V.testo(o, { comune: F.luogo ? F.luogo.nome : null, S: sup.S, potenza, quote, deroga, economia });
  }

  // ------------------------------------------------------------------ risultati
  function mostraSuperficie({ mappa, conAggetto, aggetto, S }) {
    const somma = st.corpi.reduce((s, c) => s + E.areaCorpo(c), 0), t = [];
    if (mappa) {
      t.push(`Dalla mappa: ${fmt(mappa)} m².`);
      if (somma - mappa > 0.5) t.push(`Le parti sovrapposte (${fmt(somma - mappa)} m²) sono contate una volta sola.`);
      if (S && S.fonte === "scritta da te") t.push(`Vale quella scritta da te, ${fmt(S.nazionale, 1, 0)} m².`);
      else if (conAggetto) t.push(`Con lo sporto di ${fmt(aggetto, 2)} m: ${fmt(conAggetto)} m². ${S.regionale ? "Lo conta la Lombardia, non lo Stato." : S.nazionale === conAggetto ? "Vale questa." : "Non si conta: è entro 1,50 m."}`);
      if (st.corpi.some((c) => /osm|openstreetmap|dbsn/i.test(`${c.licenza} ${c.fonte_sagoma}`))) t.push("Controlla la sagoma: nei centri storici un «edificio» può essere un isolato intero.");
    } else t.push(S ? `Vale quella scritta da te, ${fmt(S.nazionale, 1, 0)} m².` : "Nessun edificio scelto: scrivi la superficie, oppure scegli l'edificio sulla mappa.");
    A.messaggio("messaggio-superficie", t.join(" "));
  }
  function cifra(valore, unita, testo, piccolo) {
    const d = h("div", "cifra"), b = h("b", null, valore);
    if (unita) b.appendChild(h("small", null, ` ${unita}`));
    d.append(b, h("span", null, testo)); if (piccolo) d.appendChild(h("small", null, piccolo));
    return d;
  }
  function tabella(box, titolo, teste, righe, classe) {
    const t = h("table", classe), r1 = t.createTHead().insertRow(), b = t.createTBody(), sc = h("div", "tabella-scorre");
    teste.forEach((x) => r1.appendChild(h("th", null, x)));
    righe.forEach((r) => { const tr = b.insertRow(); r.forEach((x, k) => { const c = h(k ? "td" : "th"); if (x instanceof Node) c.appendChild(x); else c.textContent = x; tr.appendChild(c); }); });
    sc.dataset.titolo = titolo; sc.appendChild(t); box.replaceChildren(sc);
  }
  const collegamento = (norma) => { const a = h("a", null, `${norma.nome}, ${norma.punto}`); a.href = norma.indirizzo; a.target = "_blank"; a.rel = "noopener"; return a; };
  const nomeTotale = (o) => (["secondo", "impianto"].includes(o.intervento) ? "riscaldamento + raffrescamento" : "acqua calda + riscaldamento + raffrescamento");
  const esiti = { obbligo: "sì", nessuno: "no", verificare: "da verificare" };
  const kwTesto = (r) => (!r ? "–" : r.esito === "nessuno" ? "nessuna" : r.kw === null ? (r.esito === "verificare" ? "da verificare" : "nessuna") : `${fmt(r.kwMinimo, 1)} kW`);
  const unitaKw = (kw) => Math.ceil(Math.round(kw * 1e8) / 1e6) / 100;
  function mostraEsito() {
    const { o, sup } = F.r, c = $("cifre-fer");
    c.replaceChildren();
    if (o.esito === "nessuno") c.appendChild(cifra("Nessun obbligo", "", `${o.nomeIntervento}, titolo chiesto il ${it(o.data)}`));
    else {
      c.appendChild(o.kw === null ? cifra(o.esito === "verificare" ? "Da verificare" : "Nessuna", "", "potenza minima da rinnovabili")
        : cifra(fmt(o.kwMinimo, 1), "kW", "potenza minima da rinnovabili", o.esito === "verificare" ? "se l'obbligo si applica" : o.millesimi ? "intero edificio" : null));
      if (o.millesimi) c.appendChild(cifra(fmt(unitaKw(o.millesimi.kw), 2), "kW", `parte dell'unità, ${fmt(o.millesimi.valore, 2, 0)} millesimi`));
      if (o.quote.acs !== null) c.appendChild(cifra(fmt(o.quote.acs, Number.isInteger(o.quote.acs) ? 0 : 1), "%", "dell'acqua calda da rinnovabili"));
      if (o.quote.totale !== null) c.appendChild(cifra(fmt(o.quote.totale, Number.isInteger(o.quote.totale) ? 0 : 1), "%", `di ${nomeTotale(o)} da rinnovabili`));
    }
    const N = o.nazionale, R = o.regionale, S = sup.S, m2 = (v) => `${fmt(v, 1, 0)} m²`, ampl = o.intervento === "ampliamento";
    const colonne = [["Stato", N, S.nazionale], ...(R ? [[o.regione.nome, R, S.regionale || S.nazionale]] : [])];
    const riga = (nome, f) => [nome, ...colonne.map(([, r, s]) => (r ? f(r, s) : "–"))];
    const righe = [riga("Obbligo", (r) => esiti[r.esito])];
    if (o.esito !== "nessuno" && !ampl) righe.push(riga("Superficie S", (r, s) => m2(s)));
    if (o.esito !== "nessuno") righe.push(riga("Coefficiente k", (r) => (r.k ? k3(r.k) : "–")), riga("Potenza minima", kwTesto), riga("Acqua calda", (r) => pct(r.quote.acs)),
      riga(nomeTotale(o)[0].toUpperCase() + nomeTotale(o).slice(1), (r) => pct(r.quote.totale)));
    righe.push(riga("Titoli chiesti", (r) => (r.norma.al ? `dal ${it(r.norma.dal)} al ${it(r.norma.al)}` : `dal ${it(r.norma.dal)}`)), riga("Norma", (r) => collegamento(r.norma)));
    tabella($("tabella-fer"), "Obbligo: Stato e Regione", ["", ...colonne.map((x) => x[0])], righe, "obbligo-fer");
    const box = $("note-fer"), da = [...o.avvisi, ...S.note, ...V.daVerificare(o)], altre = o.note.filter((x) => !da.includes(x));
    box.replaceChildren();
    if (R) box.appendChild(h("p", "aiuto", "Vale il valore più alto fra Stato e Regione, voce per voce."));
    const elenco = (testi) => { const ul = h("ul", "aiuto"); testi.forEach((t) => ul.appendChild(h("li", null, t))); return ul; };
    if (da.length) box.append(h("h3", null, "Da controllare"), elenco(da));
    if (altre.length) { const d = h("details"); d.append(h("summary", null, "Note sul calcolo"), elenco(altre)); box.appendChild(d); }
    box.appendChild(h("p", "aiuto", `Norme lette il ${o.letto} sulle fonti ufficiali.`));
  }
  function posa() {
    const av = [];
    F.r.aree.forEach(({ a }) => {
      const p = a.piano && A.SOLE ? A.SOLE.pendenza(a.piano) : 0;
      if (p >= 5 && (a.montaggio === "telai" || Math.abs(a.inclinazione - p) > 3)) av.push(`${a.id}: su un tetto a falde i moduli devono essere aderenti, con la stessa inclinazione e lo stesso orientamento della falda (Allegato III, sez. C, punto 3).`);
      else if (p < 5 && a.montaggio === "telai") av.push(`${a.id}: sul tetto piano l'asse dei moduli non può superare la balaustra o, se non c'è, i 30 cm dal piano (Allegato III, sez. C, punto 3).`);
    });
    return av;
  }
  function mostraVerifica() {
    const { o, potenza: p, disegnata, daTetti } = F.r, m = $("grafico-verifica");
    $("previsto-fer").placeholder = F.r.aree.length ? `${fmt(disegnata, 1)} dai tetti` : "dai tetti";
    F.r.posa = posa(); $("avvisi-posa").replaceChildren(...F.r.posa.map((x) => h("li", null, x)));
    m.replaceChildren();
    if (p.dovuta === null) { A.messaggio("messaggio-verifica", o.esito === "nessuno" ? "Nessuna potenza minima da coprire." : "Manca la potenza minima: guarda le note qui sopra."); return; }
    const t = !p.totale ? "Scrivi la potenza prevista o disegna le aree sui tetti." : p.copre ? `Sì: ${fmt(p.totale, 1)} kW previsti contro ${fmt(o.kwMinimo, 1)} kW dovuti.`
      : `No: ${fmt(p.totale, 1)} kW previsti contro ${fmt(o.kwMinimo, 1)} kW dovuti. Mancano ${fmt(Math.ceil(p.manca * 10 - 1e-6) / 10, 1)} kW, circa ${fmt(p.moduli)} moduli (${fmt(p.area)} m² di moduli).`;
    A.messaggio("messaggio-verifica", t + (p.totale && p.quota && !p.copre ? ` Per la sola unità servono ${fmt(unitaKw(p.quota.dovuta), 2)} kW: ${p.quota.copre ? "bastano" : "non bastano"}.` : "") + (p.totale && daTetti ? " Potenza presa dalle aree sui tetti." : ""));
    $("messaggio-verifica").classList.toggle("errore", !!p.totale && !p.copre);
    const barre = [["Minimo dello Stato", o.nazionale && o.nazionale.kw, "var(--serie-6)"], [o.regionale ? `Minimo ${o.regione.nome}` : "", o.regionale && o.regionale.kw, "var(--serie-1)"],
      ["Previsto", p.totale, "var(--serie-3)", p.altra]].filter((x) => x[1] !== null && x[1] !== undefined && x[0]);
    A.G.registra(m, (dest, mis) => grafico(dest, mis, barre), { titolo: "Potenza minima e prevista", adatta: true });
  }
  function grafico(dest, mis, barre) {
    const W = mis && mis.riquadro ? mis.larghezza : Math.max(280, Math.min(760, (mis && mis.larghezza) || 560)), H = mis && mis.riquadro ? mis.altezza : 34 * barre.length + 14, sv = A.svgEl;
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Potenza minima e prevista in kW" }, dest), sx = 158, passo = (H - 14) / barre.length;
    const max = Math.max(0.1, ...barre.map((b) => b[1])), L = (v) => (W - sx - 74) * v / max, testo = (x, y, t, a) => { const e = sv("text", { x, y, "text-anchor": a, "font-size": 12, fill: "var(--inchiostro)" }, svg); e.textContent = t; };
    const punti = barre.map(([nome, v, colore, altra], i) => {
      const y = 6 + passo * i, alto = Math.min(26, passo - 8), r = [sv("rect", { x: sx, y, width: Math.max(0, L(v)), height: alto, fill: colore }, svg)];
      if (altra > 0) r.push(sv("rect", { x: sx + L(v - altra), y, width: L(altra), height: alto, fill: "var(--serie-4)" }, svg));
      testo(sx - 8, y + alto / 2 + 4, nome, "end"); testo(sx + L(v) + 6, y + alto / 2 + 4, `${fmt(v, 1)} kW`, "start");
      return { x: sx + L(v) / 2, titolo: nome, elementi: r, righe: [[colore, `${fmt(v, 1)} kW`], ...(altra > 0 ? [["var(--serie-4)", `di cui già presenti o altre fonti: ${fmt(altra, 1)} kW`]] : [])] };
    });
    A.G.osserva(svg, punti, { area: [sx, 0, W, H], guida: false });
  }
  function mostraQuote() {
    const { quote: q, o } = F.r, box = $("tabella-quote");
    box.replaceChildren();
    if (!q.righe.length) return A.messaggio("messaggio-quote", o.esito === "nessuno" ? "Nessuna quota da coprire." : "Nessuna quota prevista per questo intervento.");
    if (q.errori.length) return A.messaggio("messaggio-quote", `Controlla i consumi: ${q.errori.join("; ")}.`, true);
    A.messaggio("messaggio-quote", q.teleriscaldamento ? "Con il teleriscaldamento efficiente per tutto il fabbisogno le quote non si applicano. La potenza minima sì." : "");
    tabella(box, "Quote di copertura", ["Quota", "Dovuta", "Nel progetto", "Esito"], q.righe.map((r) => [`${r.voce[0].toUpperCase()}${r.voce.slice(1)} (${r.chi})`, pct(r.dovuta), r.raggiunta === null ? "–" : `${fmt(r.raggiunta, 1)} %`,
      r.ok === null ? (q.teleriscaldamento ? "non si applica" : "mancano i consumi") : r.ok ? "raggiunta" : "non raggiunta"]), "obbligo-fer quote-fer");
  }
  function mostraDeroga() {
    const { o, economia: e } = F.r, q = new URLSearchParams();
    if (o.kwMinimo) q.set("kwp", o.kwMinimo);
    if (F.luogo) q.set("istat", F.luogo.istat);
    if (st.proj && st.corpi.length) { const [lon, lat] = st.proj.indietro([0, 0]); q.set("lat", lat.toFixed(5)); q.set("lon", lon.toFixed(5)); }
    $("verso-autoconsumo-fer").href = `fv-autoconsumo.html${[...q].length ? `?${q}` : ""}`;
    A.messaggio("messaggio-economia", e.kwp && o.kw !== null && Math.abs(e.kwp - o.kwMinimo) > 0.15 ? `Questi numeri sono per ${fmt(e.kwp, 1)} kWp, la potenza minima è ${fmt(o.kwMinimo, 1)} kW.` : "");
  }

  // conti arrivati da «Calcolo FV in autoconsumo» nella stessa scheda: riempiono i campi vuoti o quelli riempiti così la volta prima
  function leggiEconomia() {
    let d = null;
    try { d = JSON.parse(sessionStorage.getItem(CHIAVE) || "null"); } catch { d = null; }
    if (!d || d.versione !== 1) return;
    ECONOMIA.forEach((k) => {
      const x = $(`eco-${k}`), v = d[k];
      if (x.value !== "" && x.dataset.arrivato !== x.value) return;
      x.value = Number.isFinite(v) ? String(+v.toFixed(k === "van" ? 0 : k === "lcoe" ? 3 : 1)) : ""; x.dataset.arrivato = x.value;
    });
  }

  // ------------------------------------------------------------------ report
  function corpo() {
    const r = F.r;
    if (!r) return null;
    const { o, sup, potenza: p, quote: q } = r, d = st.edificio && window.EUGENIO_EDIFICIO3D ? window.EUGENIO_EDIFICIO3D.corpoReport() : null;
    const regime = (chi, x, s) => x && { chi, esito: esiti[x.esito], superficie: o.intervento === "ampliamento" ? null : s, k: x.k, kw: x.kw, kw_minimo: x.kwMinimo, acs: x.quote.acs, totale: x.quote.totale,
      norma: `${x.norma.nome}, ${x.norma.punto}`, indirizzo: x.norma.indirizzo, dal: it(x.norma.dal), al: x.norma.al ? it(x.norma.al) : null };
    const da = [...o.avvisi, ...sup.S.note, ...V.daVerificare(o)];
    return { titolo: document.querySelector("main h1").textContent, sintetico: !!st.sintetico, comune: F.luogo ? F.luogo.nome : null, regione: o.regione ? o.regione.nome : null,
      edificio: d ? d.edificio.nome : null, intervento: o.nomeIntervento, data: it(o.data), pubblico: o.pubblico, centro_storico: $("centro-storico").checked, teleriscaldamento: q.teleriscaldamento,
      superficie: { mappa: sup.mappa, con_sporto: sup.conAggetto, sporto: sup.aggetto || null, usata: sup.S.nazionale, regionale: sup.S.regionale, fonte: sup.S.fonte },
      regimi: [regime("Stato", o.nazionale, sup.S.nazionale), regime(o.regione ? o.regione.nome : "Regione", o.regionale, sup.S.regionale || sup.S.nazionale)].filter(Boolean),
      totale_nome: nomeTotale(o), kw_minimo: o.kwMinimo, esito: esiti[o.esito], millesimi: o.millesimi ? { valore: o.millesimi.valore, kw: unitaKw(o.millesimi.kw) } : null,
      potenza: p.dovuta === null ? null : { prevista: p.prevista, altra: p.altra, totale: p.totale, manca: p.manca, copre: p.copre, moduli: p.moduli }, posa: r.posa || [],
      aree: r.aree.map(({ a, c }) => ({ id: a.id, area: c.area, inclinazione: a.inclinazione, orientamento: a.orientamento, montaggio: a.montaggio, moduli: c.moduli, kwp: c.kwp })),
      quote: q.errori.length ? [] : q.righe.map((x) => ({ chi: x.chi, voce: x.voce, dovuta: x.dovuta, raggiunta: x.raggiunta, totale: x.totale, rinnovabile: x.rinnovabile, ok: x.ok })),
      motivi: r.deroga.motivi, motivi_note: r.deroga.note, economia: r.economia, testo: $("testo-relazione").value,
      da_verificare: da, note: o.note.filter((x) => !da.includes(x)), letto: o.letto, immagini_png: d ? d.immagini_png : [], fonti: d ? d.fonti : [] };
  }

  // ------------------------------------------------------------------ modulo di edificio3d.js
  const presto = () => { clearTimeout(attesa); attesa = setTimeout(() => { comuneDellEdificio(); calcola(); }, 60); };
  PAGINE.push({
    collega(api) {
      A = api; ({ E, $, h } = A); st = A.stato;
      if (!attiva()) return;
      if (!$("titolo-199").value) $("titolo-199").value = new Date().toLocaleDateString("sv-SE");
      campo = window.EUGENIO_SCELTA_COMUNE.attacca($("comune-199"), { suScelta: (c) => { giro++; F.luogo = { istat: c.istat, nome: c.nome, mano: true }; calcola(); } });
      document.querySelectorAll("#passo-titolo, #passo-superficie, #passo-verifica, #passo-quote, #passo-deroga").forEach((p) =>
        ["input", "change"].forEach((ev) => p.addEventListener(ev, (e) => { if (e.target.id !== "comune-199") calcola(); })));
      ["modulo-w", "modulo-lati"].forEach((id) => $(id).addEventListener("change", presto));
      $("copia-relazione").addEventListener("click", async () => {
        const t = $("testo-relazione"), b = $("copia-relazione");
        try { await navigator.clipboard.writeText(t.value); } catch { t.select(); document.execCommand("copy"); }
        b.textContent = "Copiato"; setTimeout(() => { b.textContent = "Copia il testo"; }, 2000);
      });
      A.R.pulsanti($("report-fer"), { tipo: "obbligo_fer", corpo, nome: (ext) => `obbligo_rinnovabili.${ext}`, messaggio: (t, e) => A.messaggio("messaggio-report-fer", t, !!e), area: "messaggio-report-fer" });
      window.addEventListener("pageshow", () => { leggiEconomia(); calcola(); });
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["comune"], principali: ["comune"], pronto: () => st.pronto,
        leggi: () => (st.pronto ? { comune: F.luogo && F.luogo.mano ? F.luogo.istat : null } : null),
        applica: async (p) => { const c = p.get("comune") && await window.EUGENIO_SCELTA_COMUNE.trova(p.get("comune")).catch(() => null);
          if (c) { giro++; F.luogo = { istat: c.istat, nome: c.nome, mano: true }; await campo.mostra(c.istat); calcola(); } } });
      window.EUGENIO_DLGS199 = { F, calcola, corpo };
      leggiEconomia(); calcola();
    },
    tabellaFv() { presto(); },
    aggiorna() { presto(); },
    scelto() { presto(); },
    svuota() { presto(); },
  });
})();
