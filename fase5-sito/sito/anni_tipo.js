"use strict";
// Clima e meteo › «Download anni tipo» (24/12/2026): scelte → GET /api/anno-tipo/{istat} (riepilogo) e …/file?formato=
// (file da scaricare). I controlli con data-scelta="nome" diventano i parametri della richiesta con lo stesso nome.
(function () {
  const $ = (id) => document.getElementById(id);
  const N = () => window.EUGENIO_NUMERI;
  const fmt = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(+v) ? "—" : N().formato(v, d));
  const h = (tag, cls, t) => { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined) e.textContent = t; return e; };
  const MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"];
  const GIORNI = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const FORMATI = [["csv", "CSV orario (Excel)"], ["epw", "EPW"], ["tmy3", "TMY3"], ["pvsyst", "PVsyst"], ["csv-en", "CSV inglese"],
    ["giorno", "CSV giornaliero"], ["mese", "CSV mensile"]];
  // parametri lasciati fuori quando valgono così (indirizzi corti)
  const BASE = { situazione: "aperto", periodo: "10", serie: "tipico", estremi_rad: "media", estremi_t: "media", diffusa: "brl", inclinato: "perez",
    cielo: "esra", tempo: "legale", seme: "1" };
  const LISTE = new Set(["torbidita", "gh", "t", "orizzonte"]);
  const E = window.EUGENIO;
  const st = { percorsi: new Map(), istat: null, nomi: new Map(), caricando: false, giro: 0, mappa: 0 };

  function messaggio(t, err = false) { const m = $("at-messaggio"); m.textContent = t; m.classList.toggle("errore", err); }

  // ---------------------------------------------------------------- mappa della regione (come in Legge 10)
  async function caricaMappa() {
    const mia = ++st.mappa;
    const r = await fetch(`dati/mappa/${E.regione}.json`);
    if (!r.ok) throw new Error(`mappa non disponibile (${r.status})`);
    const m = await r.json(), svg = E.el("svg", { viewBox: m.viewBox.join(" "), role: "img", "aria-label": "Mappa dei comuni" });
    if (mia !== st.mappa) return;                              // nel frattempo si è chiesta un'altra regione
    $("mappa").querySelectorAll("svg").forEach((s) => s.remove());
    st.percorsi.clear();
    $("mappa").prepend(svg);
    const g = E.el("g", {}, svg);
    for (const c of m.comuni) {
      const p = E.el("path", { d: c.d, fill: E.fondoComuni(E.regione) }, g);
      p.dataset.nome = c.nome; p.dataset.prov = c.prov;          // riquadretto comune a tutte le mappe (minimappa.js)
      p.addEventListener("click", () => E.alterna(c.istat, st.istat, scegli, togli));
      st.percorsi.set(c.istat, p); st.nomi.set(c.istat, `${c.nome} (${c.prov})`);
    }
    if (m.province) {
      const gp = E.el("g", { class: "province" }, svg);
      for (const pr of m.province) E.el("title", {}, E.el("path", { d: pr.d }, gp)).textContent = pr.nome;
    }
    E.sfondoItalia(svg).catch(() => {});
    E.mappaGrande(svg, m.viewBox);
  }
  // comune scritto nel campo o in un collegamento: può essere di un'altra regione, e allora si cambia prima la mappa. Le altre
  // scelte della pagina restano
  async function scegliOvunque(c) {
    vecchio();
    const prima = E.regione, giro = st.giro;
    $("at-calcola").disabled = true;                            // mai il comune di prima mentre si apre quello nuovo
    if (c.regione === prima) await mappa.catch(() => {});
    if (giro === st.giro && !(c.regione === prima && st.percorsi.has(c.istat))) {
      messaggio(`Apro la mappa: ${c.nomeRegione}…`);
      E.seleziona(c.regione);
      mappa = caricaMappa();
      try { await mappa; } catch (e) {
        if (giro !== st.giro) return false;
        E.seleziona(prima); campo.mostra(st.istat); vecchio();
        messaggio(`La mappa non si carica: ${e.message}`, true);
        return false;
      }
    }
    if (giro !== st.giro) return false;                         // intanto si è scelto altro
    scegli(c.istat);
    return st.istat === c.istat;
  }
  function scegli(istat) {
    if (!st.percorsi.has(istat)) return;
    vecchio();
    st.istat = istat;
    E.togliScelto(st.percorsi);
    const p = st.percorsi.get(istat);
    p.classList.add("scelto"); p.parentNode.appendChild(p);
    campo.mostra(istat);
    indirizzo();
    messaggio(`${st.nomi.get(istat)}: premi «Calcola».`);
    aggiorna();
  }
  function togli() {
    vecchio();
    st.istat = null;
    E.togliScelto(st.percorsi);
    campo.mostra(null);
    indirizzo();
    messaggio("");
    aggiorna();
  }
  // comune o scelte cambiati: via i file di prima e la risposta ancora in arrivo
  function vecchio() {
    st.giro++; st.caricando = false;
    $("at-calcola").disabled = false; $("at-esito").hidden = true;
  }
  // regione e comune li scrive la pagina nell'indirizzo, come Legge 10: se li gestisse collegamento.js, uscendo per cambiare
  // regione rimetterebbe quelli di prima
  function indirizzo() {
    const u = new URL(location.href);
    u.searchParams.set("regione", E.regione);
    if (st.istat) u.searchParams.set("comune", st.istat); else u.searchParams.delete("comune");
    history.replaceState(null, "", u);
  }
  const aggiorna = () => window.EUGENIO_COLLEGAMENTO && window.EUGENIO_COLLEGAMENTO.aggiorna();

  function parametri() {
    const q = new URLSearchParams();
    document.querySelectorAll("[data-scelta]").forEach((e) => {
      const nome = e.dataset.scelta;
      let v = e.type === "checkbox" ? (e.checked ? "1" : "") : e.value.trim();
      if (e.tagName === "INPUT" && e.type === "text") v = LISTE.has(nome) ? v.replace(/\s+/g, "") : v.replace(",", ".");
      if (!v || v === BASE[nome]) return;
      q.set(nome, v);
    });
    if (!q.get("scenario")) q.delete("decennio");
    return q;
  }

  async function calcola() {
    const istat = st.istat;
    if (!istat) return messaggio("Scegli prima un comune, sulla mappa o scrivendo il nome.", true);
    const giro = ++st.giro;
    st.caricando = true;
    $("at-calcola").disabled = true;
    $("at-esito").hidden = true;                              // mai file vecchi accanto a scelte nuove
    messaggio("Calcolo l'anno tipo…");
    try {
      const q = parametri(), r = await fetch(`/api/anno-tipo/${istat}?${q}`);
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : `il server non risponde (${r.status}): riprova tra poco`);
      if (giro !== st.giro) return;
      mostra(d, q);
      messaggio(`${d.comune}: anno generato dalle statistiche ${d.anni[0]}–${d.anni[1]}.`);
    } catch (e) {
      if (giro === st.giro) messaggio(e.message || String(e), true);
    } finally {
      if (giro === st.giro) { st.caricando = false; $("at-calcola").disabled = false; }
      aggiorna();
    }
  }

  function mostra(d, q) {
    const f = $("at-file");
    f.replaceChildren(...FORMATI.map(([k, nome], i) => {
      const a = h("a", i ? "bottone secondario" : "bottone", nome), p = new URLSearchParams(q);
      p.set("formato", k);
      a.href = `/api/anno-tipo/${st.istat}/file?${p}`; a.setAttribute("download", ""); a.dataset.formato = k;
      return a;
    }));
    const NOMI = ["Nord", "Nord-Est", "Est", "Sud-Est", "Sud", "Sud-Ovest", "Ovest", "Nord-Ovest"];
    const vento = [NOMI[d.vento_da.indexOf(Math.max(...d.vento_da))]];
    const inclinato = d.scelte.inclinazione > 0, A = d.anno;
    const cifre = [[fmt(A.ghi), "kWh/m²", "radiazione globale orizzontale", `diffusa ${fmt(A.dhi)}`],
      ...(inclinato || d.orizzonte.length ? [[fmt(A.gti), "kWh/m²", "radiazione sul piano dei moduli",
        `inclinazione ${fmt(d.scelte.inclinazione)}°, azimut ${fmt(d.scelte.azimut)}°`]] : []),
      [fmt(A.t, 1), "°C", "temperatura media", `da ${fmt(A.t_min, 1)} a ${fmt(A.t_max, 1)} °C`],
      [fmt(A.pioggia), "mm", "pioggia dell'anno", `${fmt(A.giorni_pioggia)} giorni con almeno 1 mm`],
      [vento[0], "", "da dove soffia più spesso il vento", `${fmt(Math.max(...d.vento_da))} % delle ore da ${vento[0]}`],
      [fmt(A.gg20), "", "gradi giorno sull'anno", "base 20 °C, non il valore di legge"]];
    $("at-cifre").replaceChildren(...cifre.map(([v, u, t, s]) => {
      const c = h("div", "cifra"), b = h("b", null, v);
      if (u) b.appendChild(h("small", null, ` ${u}`));
      c.append(b, h("span", null, t), h("small", null, s));
      return c;
    }));
    tabella(d, inclinato || d.orizzonte.length > 0);
    $("at-note").replaceChildren(...[...d.note, d.avviso].map((t) => h("li", null, t)));
    $("at-esito").hidden = false;
    const G = window.EUGENIO_GRAFICI;
    G.registra($("at-grafico-sole"), (x, m) => grafico(x, m, d.giorni, "sole"), { titolo: `Radiazione di ogni giorno, ${d.comune}`, adatta: true });
    G.registra($("at-grafico-t"), (x, m) => grafico(x, m, d.giorni, "t"), { titolo: `Temperatura di ogni giorno, ${d.comune}`, adatta: true });
  }

  function tabella(d, piano) {
    const m = d.mensile, somma = (v) => v.reduce((a, b) => a + b, 0);
    const col = [["Globale (kWh/m²)", m.ghi, 0, somma], ["Diffusa (kWh/m²)", m.dhi, 0, somma], ...(piano ? [["Piano moduli (kWh/m²)", m.gti, 0, somma]] : []),
      ["Media (°C)", m.t, 1, () => d.anno.t], ["Media minime (°C)", m.t_min, 1], ["Media massime (°C)", m.t_max, 1], ["Umidità (%)", m.ur, 0],
      ["Vento (m/s)", m.vento, 1], ["Pioggia (mm)", m.pioggia, 0, somma], ["Gradi giorno", m.gg20, 0, somma]];
    const t = h("table", "mensili"), r = t.createTHead().insertRow(), b = t.createTBody();
    ["Mese", ...col.map((c) => c[0])].forEach((c) => { const x = h("th", null, c); x.scope = "col"; r.appendChild(x); });
    const riga = (nome, val) => { const x = b.insertRow(), n = h("th", null, nome); n.scope = "row"; x.appendChild(n); val.forEach((v) => x.appendChild(h("td", "num", v))); };
    MESI.forEach((n, i) => riga(n, col.map((c) => fmt(c[1][i], c[2]))));
    riga("anno", col.map((c) => (c[3] ? fmt(c[3](c[1]), c[2]) : "—")));
    $("at-tabella").replaceChildren(t);
  }

  function grafico(dest, mis, g, tipo) {
    const NS = "http://www.w3.org/2000/svg", W = mis && mis.riquadro ? mis.larghezza : Math.max(320, Math.min(900, dest.clientWidth || 620)),
      H = mis && mis.riquadro ? mis.altezza : 220;
    const el = (tag, a, p) => { const e = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(a)) { if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v); }
      p.appendChild(e); return e; };
    const sole = tipo === "sole", nome = sole ? "Radiazione globale di ogni giorno, kWh/m²" : "Temperatura di ogni giorno, °C";
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": nome }, dest);
    const passo = sole ? 2 : 10, alto = Math.ceil(Math.max(...(sole ? g.ghi : g.t_max)) / passo) * passo, basso = sole ? 0 : Math.floor(Math.min(...g.t_min) / passo) * passo;
    const sx = 34, sy = 18, dx = W - 8, gi = H - 24, X = (i) => sx + (dx - sx) * (i + 0.5) / 365, Y = (v) => gi - (gi - sy) * (v - basso) / (alto - basso);
    const scritta = (x, y, t, a = "end") => { el("text", { x, y, "text-anchor": a, "font-size": 11, fill: "var(--tenue)" }, svg).textContent = t; };
    for (let v = basso; v <= alto; v += passo) { el("line", { x1: sx, x2: dx, y1: Y(v), y2: Y(v), stroke: "var(--linea)" }, svg); scritta(sx - 5, Y(v) + 4, fmt(v)); }
    scritta(sx, 11, sole ? "kWh/m² al giorno" : "°C", "start");
    let k = 0;
    GIORNI.forEach((n, i) => { scritta(X(k + n / 2), H - 7, W < 420 ? MESI[i][0].toUpperCase() : MESI[i], "middle"); k += n; });
    const linea = (v) => v.map((y, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(y).toFixed(1)}`).join("");
    if (sole) {
      const l = Math.max(0.6, (dx - sx) / 365 - 0.3);
      g.ghi.forEach((v, i) => el("rect", { x: (X(i) - l / 2).toFixed(2), y: Y(v).toFixed(1), width: l.toFixed(2), height: Math.max(0, gi - Y(v)).toFixed(1), fill: "var(--serie-2)" }, svg));
    } else {
      const giu = g.t_min.map((y, i) => `L${X(i).toFixed(1)} ${Y(y).toFixed(1)}`).reverse().join("");
      el("path", { d: `${linea(g.t_max)}${giu}Z`, fill: "var(--serie-1)", "fill-opacity": 0.28 }, svg);
      el("path", { d: linea(g.t), fill: "none", stroke: "var(--serie-1)", "stroke-width": 1.4 }, svg);
    }
    const punti = [];
    let gg = 0;
    GIORNI.forEach((n, m) => { for (let i = 1; i <= n; i++, gg++) punti.push({ x: X(gg), titolo: `${i} ${MESI[m]}`, righe: sole
      ? [["var(--serie-2)", `${fmt(g.ghi[gg], 2)} kWh/m²`]]
      : [["var(--serie-1)", `media ${fmt(g.t[gg], 1)} °C`], ["var(--serie-1)", `da ${fmt(g.t_min[gg], 1)} a ${fmt(g.t_max[gg], 1)} °C`]] }); });
    window.EUGENIO_GRAFICI.osserva(svg, punti, { area: [sx, sy, dx, gi] });
  }

  function dipendenze() {
    const storico = $("at-periodo").value === "storico", futuro = $("at-scenario").value !== "";
    $("at-scenario").disabled = storico;
    if (storico) $("at-scenario").value = "";
    $("at-decennio").disabled = storico || !futuro;
  }
  document.querySelectorAll("[data-scelta]").forEach((e) => e.addEventListener("change", () => {
    dipendenze();
    const c = !$("at-esito").hidden || st.caricando;
    if (c) { vecchio(); messaggio("Scelte cambiate: premi «Calcola» per l'anno nuovo."); }
  }));
  $("at-calcola").addEventListener("click", calcola);
  const campo = window.EUGENIO_SCELTA_COMUNE.attacca($("at-comune"), { suScelta: scegliOvunque });
  dipendenze();
  const senzaMappa = (e) => messaggio(`La mappa non si carica: ${e.message}`, true);
  let mappa = caricaMappa();
  mappa.catch(senzaMappa);
  // regione cambiata dalla piccola mappa o con un clic su quella vicina: senza ricaricare la pagina
  E.suRegione = () => { togli(); mappa = caricaMappa(); mappa.catch(senzaMappa); };
  // riaprendo un collegamento: prima i controlli (collegamento.js), poi il comune e il calcolo
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: [], leggi: () => ({}),
    applica: async (p) => { dipendenze(); const i = p.get("comune"), c = i && await window.EUGENIO_SCELTA_COMUNE.trova(i).catch(() => null);
      if (c && await scegliOvunque(c)) await calcola(); } });
})();
