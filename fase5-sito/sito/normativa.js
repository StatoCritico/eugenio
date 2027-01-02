"use strict";
// Statistiche › Archivio normativo (01/01/2027, richiesta di Paolo).
// Schede per argomento; mappa di Regioni e Province autonome colorata con la copertura; riquadretto al passaggio del
// mouse («Legge regionale: sì / no»); clic = pagine regionali, atti con il collegamento al testo, bollettino.
// Aggiornamenti trovati dal worker e pubblicati da soli (02/01/2027): dati/normativa_novita/indice.json, non nel repository.
// Dati: dati/normativa/archivio.json (fase21-archivio-normativo/costruisci.py). Collegamento: ?argomento=…&ente=…
(function () {
  const V = "20270102a";
  const E = window.EUGENIO;
  const $ = (id) => document.getElementById(id);
  const COPERTURE = [["T", "Copertura totale", "totale"], ["P", "Copertura parziale", "parziale"],
    ["N", "Nessuna norma trovata", "nessuna"], ["V", "Da verificare", "verificare"]];
  const NOME = Object.fromEntries(COPERTURE.map(([c, n]) => [c, n]));
  const BREVE = { T: "totale", P: "parziale", N: "nessuna", V: "da verificare" };
  const CLASSE = Object.fromEntries(COPERTURE.map(([c, , k]) => [c, k]));
  const TIPI = { legge_regionale: "Legge", legge_provinciale: "Legge", regolamento_regionale: "Regolamento",
    regolamento_provinciale: "Regolamento", dgr: "Delibera di Giunta", delibera_assemblea_legislativa: "Delibera dell'Assemblea",
    determinazione_regionale: "Atto dirigenziale", piano_regionale: "Piano", circolare: "Circolare", proposta_di_legge: "Proposta di legge" };
  const stato = { pronto: false, dati: null, argomento: null, ente: null, novita: null, quante: 10 };
  const percorsi = new Map();

  function h(tag, attr, ...figli) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attr || {})) if (v !== null && v !== undefined) e.setAttribute(k, v);
    e.append(...figli.filter((f) => f !== null && f !== undefined && f !== ""));
    return e;
  }
  const esterno = (url, testo) => h("a", { href: url, target: "_blank", rel: "noopener" }, testo);
  const arg = () => stato.dati.argomenti.find((a) => a.id === stato.argomento);
  const nomeLegge = (cod) => (cod === "TN" || cod === "BZ" ? "Legge provinciale" : "Legge regionale");
  const novitaDi = (cod, id) => (stato.novita ? stato.novita.voci.filter((v) => (!cod || v.ente === cod) && (!id || v.arg.includes(id))) : []);
  const giorno = (iso) => iso.split("-").reverse().join("/");
  const marca = (c) => h("i", { class: `segno-norma ${CLASSE[c]}`, "aria-hidden": "true" });

  function rigaLegge(cod, r) {
    if (r.c === "V") return `${nomeLegge(cod)}: da verificare`;
    if (!r.l.length) return `${nomeLegge(cod)}: no`;
    return `${nomeLegge(cod)}: sì (${stato.dati.atti[r.l[0]].e}${r.l.length > 2 ? ` e altre ${r.l.length - 1}` : r.l.length === 2 ? " e un'altra" : ""})`;
  }
  // nelle zone di accelerazione e nel piano energetico lo strumento è un piano: lo si dice accanto alla legge
  function rigaStrumento(a, r) {
    if (a.strumento !== "piano") return null;
    return `Piano: ${{ T: "approvato", P: a.id === "piano" ? "datato o in aggiornamento" : "in corso", N: "non trovato", V: "da verificare" }[r.c]}`;
  }

  // ------------------------------------------------------------------ mappa
  async function disegnaMappa() {
    const [it, taa] = await Promise.all([E.italia(), fetch("dati/mappa/04.json").then((r) => r.json())]);
    const box = $("mappa-norme");
    const svg = E.el("svg", { viewBox: it.viewBox.join(" "), role: "group", "aria-label": "Regioni e Province autonome" }, box);
    const def = E.el("defs", {}, svg);
    const righe = E.el("pattern", { id: "righe-parziale", width: 14, height: 14, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, def);
    E.el("rect", { width: 14, height: 14, class: "fondo-parziale" }, righe);
    E.el("rect", { width: 5, height: 14, class: "riga-parziale" }, righe);
    const g = E.el("g", { class: "regioni-norme" }, svg);
    const forme = it.regioni.filter((r) => r.cod !== "04").map((r) => [r.cod, r.d])
      .concat(taa.province.map((p) => [p.sigla, p.d]));
    for (const [cod, d] of forme) {
      const p = E.el("path", { d, tabindex: "0", role: "button" }, g);
      p.dataset.nome = stato.dati.enti[cod].nome;
      p.dataset.cod = cod;
      p.addEventListener("click", () => scegli(cod, true));
      p.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); scegli(cod, true); } });
      percorsi.set(cod, p);
    }
    E.zoomabile(svg, { limiti: () => it.viewBox, ritorno: () => it.viewBox });
    const s = E.suggerimenti(svg, { selettore: "[data-cod]", contenuto: (t) => {
      const cod = t.dataset.cod, a = arg(), r = a.regioni[cod];
      return { titolo: stato.dati.enti[cod].nome, righe: [[null, rigaLegge(cod, r)], [null, rigaStrumento(a, r)], [null, NOME[r.c]],
        [null, r.catasto ? `Catasto: ${r.catasto}` : null], [null, novitaDi(cod, a.id).length ? `Aggiornamenti da controllare: ${novitaDi(cod, a.id).length}` : null]].filter((x) => x[1]) };
    } });
    // da tastiera: lo stesso riquadretto al centro della regione che ha il fuoco
    percorsi.forEach((p) => {
      p.addEventListener("focus", () => { if (!p.matches(":focus-visible")) return; const b = p.getBoundingClientRect(); s.mostra(p, b.left + b.width / 2, b.top + b.height / 2); });
      p.addEventListener("blur", () => s.nascondi());
    });
  }
  function colora() {
    const a = arg();
    percorsi.forEach((p, cod) => {
      const r = a.regioni[cod];
      p.setAttribute("class", `${CLASSE[r.c]}${cod === stato.ente ? " scelta" : ""}`);
      p.setAttribute("aria-pressed", String(cod === stato.ente));
      p.setAttribute("aria-label", `${stato.dati.enti[cod].nome}. ${rigaLegge(cod, r)}. ${NOME[r.c]}`);
    });
    const s = percorsi.get(stato.ente);
    if (s && document.activeElement !== s) s.parentNode.appendChild(s);     // il bordo della scelta sopra i vicini
  }

  // ------------------------------------------------------------------ schede, legenda, tabella
  function disegnaSchede() {
    const box = $("schede-norme");
    stato.dati.argomenti.forEach((a) => {
      const b = h("button", { type: "button", role: "tab", id: `scheda-${a.id}`, "aria-controls": "mappa-norme", title: a.nome }, a.breve);
      b.addEventListener("click", () => cambia(a.id));
      box.append(b);
    });
    box.addEventListener("keydown", (e) => {
      const t = [...box.children], i = t.indexOf(document.activeElement);
      const n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: t.length - 1 }[e.key];
      if (i < 0 || n === undefined) return;
      e.preventDefault();
      const b = t[(n + t.length) % t.length];
      b.click(); b.focus();
    });
  }
  function disegnaLegenda(a) {
    const conta = {};
    Object.values(a.regioni).forEach((r) => { conta[r.c] = (conta[r.c] || 0) + 1; });
    const testo = { T: a.totale, P: a.parziale, N: a.senza, V: "la ricerca non basta per dire se una norma c'è" };
    $("legenda-norme").replaceChildren(...COPERTURE.filter(([c]) => conta[c]).map(([c, n]) =>
      h("div", {}, marca(c), h("span", {}, h("b", {}, `${n} (${conta[c]})`), `: ${testo[c]}`))));
  }
  function disegnaTabella(a) {
    const corpo = h("tbody");
    Object.entries(stato.dati.enti).sort((x, y) => x[1].nome.localeCompare(y[1].nome, "it")).forEach(([cod, e]) => {
      const r = a.regioni[cod];
      const b = h("button", { type: "button", class: "collegamento-norma" }, e.nome);
      b.addEventListener("click", () => scegli(cod, true));
      corpo.append(h("tr", cod === stato.ente ? { class: "scelta" } : {}, h("th", { scope: "row" }, b),
        h("td", {}, r.c === "V" ? "da verificare" : r.l.length ? "sì" : "no"), h("td", {}, marca(r.c), BREVE[r.c]), h("td", {}, String(r.a.length))));
    });
    $("tabella-norme").replaceChildren(...[...$("tabella-norme").querySelectorAll(".grafico-apri")], h("table", { class: "tabella-norme" },
      h("thead", {}, h("tr", {}, ...["Regione o Provincia", "Legge", "Copertura", "Atti"].map((t) => h("th", { scope: "col" }, t)))), corpo));
  }

  // ------------------------------------------------------------------ scheda della regione
  function voceAtto(k, ente) {
    const x = stato.dati.atti[k];
    const li = h("li", {}, h("span", { class: "atto-tipo" }, TIPI[x.t] || "Atto"));
    li.append(h("b", {}, x.u ? esterno(x.u, x.e) : x.e));
    if (x.s === "da_verificare") li.append(h("span", { class: "atto-avviso" }, "vigenza da verificare"));
    if (x.s === "proposta") li.append(h("span", { class: "atto-avviso" }, "non definitivo"));
    if (x.d) li.append(h("p", {}, x.d));
    const fonte = h("p", { class: "aiuto" });
    if (!x.u) fonte.append("Testo da cercare nel ", esterno(ente.bur, "bollettino ufficiale"), ".");
    else if (x.c === "BUR") fonte.append("Il collegamento apre il bollettino ufficiale.");
    else if (x.c === "testo") fonte.append("Il collegamento apre la pagina o il testo sul sito ufficiale.");
    else fonte.append(`Il collegamento apre la ${x.c}.`);
    if (x.n) fonte.append(" Il sito non ha risposto al nostro controllo: se non si apre, cerca nel ", esterno(ente.bur, "bollettino"), ".");
    li.append(fonte);
    return li;
  }
  function disegnaScheda(a) {
    const box = $("scheda-regione"), cod = stato.ente;
    if (!cod) return;
    const ente = stato.dati.enti[cod], r = a.regioni[cod];
    $("titolo-regione").textContent = ente.nome;
    const fatti = [rigaLegge(cod, r), rigaStrumento(a, r), r.catasto ? `Catasto regionale: ${r.catasto}` : null].filter(Boolean);
    const nodi = [h("p", { class: "esito-norma" }, marca(r.c), h("b", {}, NOME[r.c])), ...fatti.map((t) => h("p", { class: "fatto-norma" }, t))];
    if (r.nota) nodi.push(h("p", {}, r.nota));
    if (r.c === "N") nodi.push(h("p", {}, `${a.senza[0].toUpperCase()}${a.senza.slice(1)}.`));
    nodi.push(h("h3", {}, "Pagine della Regione"));
    const pagine = (r.p || []).map(([n, u]) => h("li", {}, esterno(u, n)));
    if (!pagine.length) nodi.push(h("p", { class: "aiuto" }, "Nessuna pagina dedicata trovata: si parte dal sito istituzionale."));
    pagine.push(h("li", {}, esterno(ente.sito, "Sito istituzionale")));
    nodi.push(h("ul", { class: "pagine-norme" }, ...pagine));
    const nuove = novitaDi(cod, a.id);
    if (nuove.length) nodi.push(h("h3", {}, "Aggiornamenti trovati"), h("ul", { class: "novita-norme" }, ...nuove.map((v) => voceNovita(v, false))));
    if (r.a.length) nodi.push(h("h3", {}, "Norme e atti"), h("ul", { class: "atti-norme" }, ...r.a.map((k) => voceAtto(k, ente))));
    const ufficiali = h("ul", { class: "pagine-norme" }, h("li", {}, esterno(ente.bur, cod === "TN" || cod === "BZ" ? "Bollettino ufficiale della Regione Trentino-Alto Adige" : "Bollettino ufficiale (BUR)")));
    if (ente.leggi) ufficiali.append(h("li", {}, esterno(ente.leggi, "Banca dati delle leggi")));
    if (ente.delibere) ufficiali.append(h("li", {}, esterno(ente.delibere, "Delibere")));
    nodi.push(h("h3", {}, "Dove controllare"), ufficiali, h("p", { class: "aiuto" }, `Ricerca aggiornata al ${stato.dati.verificato}.`));
    box.replaceChildren(...nodi);
  }

  // ------------------------------------------------------------------ aggiornamenti trovati dal worker
  function voceNovita(v, conScelta) {
    const campo = (n, val) => (val ? [h("dt", {}, n), h("dd", {}, val)] : []);
    const nomi = v.arg.map((id) => stato.dati.argomenti.find((a) => a.id === id)).filter(Boolean);
    let ente = stato.dati.enti[v.ente].nome;
    if (conScelta) {
      const b = h("button", { type: "button", class: "collegamento-norma" }, ente);
      b.addEventListener("click", () => { if (nomi.length && !v.arg.includes(stato.argomento)) stato.argomento = nomi[0].id; scegli(v.ente, false); $("passo-regione").scrollIntoView({ behavior: "smooth", block: "start" }); });
      ente = b;
    }
    return h("li", {}, h("b", {}, esterno(v.u, v.e)), h("span", { class: "atto-avviso" }, "non ancora controllato"), v.o ? h("p", {}, v.o) : null,
      h("dl", {}, ...(conScelta ? campo("Regione", ente) : []), ...campo("Argomento", nomi.map((a) => a.nome).join(", ")), ...campo("Tipo", TIPI[v.t] || "Atto"),
        ...campo("Data", v.data ? giorno(v.data) : String(v.anno)), ...campo("Trovato il", giorno(v.trovato)), ...campo("Fonte", v.fonte)));
  }
  function disegnaNovita() {
    const n = stato.novita;
    if (!n) { $("stato-novita-norme").textContent = "Il controllo automatico non ha ancora pubblicato risultati."; return; }
    const voci = novitaDi($("novita-ente").value, $("novita-argomento").value);
    $("stato-novita-norme").textContent = `Ultimo controllo: ${giorno(n.controllato)}, ${n.lette} fonti lette su ${n.fonti}. ` + (n.voci.length
      ? (voci.length ? "" : "Nessun aggiornamento con questa scelta.") : "Nessun atto nuovo rispetto all'archivio.");
    $("filtri-novita").hidden = !n.voci.length;
    $("novita-norme").replaceChildren(...voci.slice(0, stato.quante).map((v) => voceNovita(v, true)));
    $("novita-altre").hidden = voci.length <= stato.quante;
  }
  async function caricaNovita() {
    try {                         // sul server un file che manca dà la pagina iniziale: allora il JSON non si legge
      const r = await fetch("dati/normativa_novita/indice.json", { cache: "no-cache" });
      const d = r.ok ? await r.json() : null;
      if (d && Array.isArray(d.voci)) { d.voci = d.voci.filter((v) => stato.dati.enti[v.ente] && /^https?:\/\//.test(v.u)); stato.novita = d; }
    } catch (e) { stato.novita = null; }
    const scelte = (id, voci) => $(id).append(...voci.map(([v, t]) => h("option", { value: v }, t)));
    scelte("novita-argomento", stato.dati.argomenti.map((a) => [a.id, a.nome]));
    scelte("novita-ente", Object.entries(stato.dati.enti).map(([c, e]) => [c, e.nome]).sort((x, y) => x[1].localeCompare(y[1], "it")));
    ["novita-argomento", "novita-ente"].forEach((id) => $(id).addEventListener("change", () => { stato.quante = 10; disegnaNovita(); }));
    $("novita-altre").addEventListener("click", () => { stato.quante += 10; disegnaNovita(); });
    disegnaNovita();
  }

  // ------------------------------------------------------------------ scelte
  function disegna() {
    const a = arg();
    document.querySelectorAll("#schede-norme [role=tab]").forEach((b) => {
      const si = b.id === `scheda-${a.id}`;
      b.setAttribute("aria-selected", String(si));
      b.tabIndex = si ? 0 : -1;
    });
    $("mappa-norme").setAttribute("aria-labelledby", `scheda-${a.id}`);
    $("titolo-argomento").textContent = a.nome;
    $("domanda-argomento").textContent = a.domanda;
    $("stato-argomento").replaceChildren(a.stato.length ? "Norma statale: " : "Nessuna legge statale dedicata.",
      ...a.stato.flatMap(([n, u], i) => (i ? [", ", esterno(u, n)] : [esterno(u, n)])));
    colora(); disegnaLegenda(a); disegnaTabella(a); disegnaScheda(a);
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function cambia(id) { stato.argomento = id; disegna(); }
  function scegli(cod, scorri) {
    stato.ente = cod;
    disegna();
    // in una colonna sola (telefono) la scheda sta sotto la mappa: la si porta in vista
    if (scorri && matchMedia("(max-width: 860px)").matches) $("passo-regione").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function avvia() {
    const r = await fetch(`dati/normativa/archivio.json?v=${V}`);
    if (!r.ok) throw new Error(String(r.status));
    stato.dati = await r.json();
    const q = new URLSearchParams(location.search), primo = stato.dati.argomenti[0].id;
    stato.argomento = stato.dati.argomenti.some((a) => a.id === q.get("argomento")) ? q.get("argomento") : primo;
    stato.ente = Object.hasOwn(stato.dati.enti, q.get("ente") || "") ? q.get("ente") : null;
    disegnaSchede();
    await Promise.all([disegnaMappa(), caricaNovita()]);
    stato.pronto = true;
    disegna();
  }
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["argomento", "ente"], principali: ["argomento", "ente"],
    leggi: () => (stato.pronto ? { argomento: stato.argomento, ente: stato.ente } : null), applica: async () => {}, pronto: () => stato.pronto });
  window.EUGENIO_NORMATIVA = { stato, cambia, scegli };
  avvia().catch(() => { $("messaggio-norme").textContent = "L'archivio non si è caricato. Ricarica la pagina; se non basta, riprova più tardi."; });
})();
