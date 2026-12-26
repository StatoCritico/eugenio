"use strict";
// Pagina «Dati per le certificazioni ambientali» (26/12/2026): scheda di dati con fonte e stato; calcoli in certificazioni_calcolo.js.
// Arrivi: ?da=producibilita|autoconsumo con produzione, autoconsumo, elettricita (stessi nomi dei campi) oppure, nella stessa scheda,
// sessionStorage["eugenio-fv-risultati"] = { versione: 1, produzione, autoconsumo, consumo } da «Calcolo FV in autoconsumo».
(function () {
  const C = window.EUGENIO_CERTIFICAZIONI, fmt = window.EUGENIO_NUMERI.formato, $ = (id) => document.getElementById(id);
  const ORIENTAMENTI = [["n", "nord"], ["e", "est"], ["s", "sud"], ["o", "ovest"]], NOMI_DA = { producibilita: "Producibilità con le ombre", autoconsumo: "Calcolo FV in autoconsumo" };
  const SAGOME = { "": ["progetto o rilievo", "dato dell'utente"], dbtr: ["DB topografico regionale", "CC BY 4.0"], dbsn: ["DBSN – Istituto Geografico Militare", "ODbL 1.0"], osm: ["OpenStreetMap", "ODbL 1.0"] };
  const F = { portati: new Map(), materiali: [], pronto: false, r: null };        // portati: id → { valore, da }
  const h = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x !== undefined && x !== null) e.textContent = x; return e; };
  const n = (id) => { const v = $(id).value.trim(); return v === "" || !Number.isFinite(+v) ? null : +v; };
  const messaggio = (id, t, errore = false) => { $(id).textContent = t; $(id).classList.toggle("errore", errore); };
  const conf = (c) => (c ? `${c} il valore che hai scritto` : null);

  // ------------------------------------------------------------------ materiali
  function righeMateriali() {
    const b = $("tabella-materiali").tBodies[0];
    b.replaceChildren(...F.materiali.map((m, i) => {
      const r = h("tr");
      [["nome", "text", "nome"], ["m2", "number", "superficie in m²"], ["riflettanza", "number", "riflettanza solare"]].forEach(([k, tipo, nome]) => {
        const td = h("td"), x = h("input"); x.type = tipo; x.value = m[k]; x.setAttribute("aria-label", `Materiale ${i + 1}: ${nome}`);
        if (tipo === "number") { x.min = 0; x.step = "any"; if (k === "riflettanza") x.max = 1; } else { x.maxLength = 60; x.placeholder = i ? "" : "per esempio guaina chiara"; }
        x.addEventListener("input", () => { m[k] = x.value; calcola(); }); td.appendChild(x); r.appendChild(td);
      });
      const td = h("td"), b1 = h("button", "filtro", "Togli"); b1.type = "button"; b1.setAttribute("aria-label", `Togli il materiale ${i + 1}`);
      b1.addEventListener("click", () => { F.materiali.splice(i, 1); if (!F.materiali.length) F.materiali.push({ nome: "", m2: "", riflettanza: "" }); righeMateriali(); calcola(); });
      td.appendChild(b1); r.appendChild(td);
      return r;
    }));
  }

  // ------------------------------------------------------------------ calcolo
  function dati() {
    return { ...Object.fromEntries(["produzione", "autoconsumo", "elettricita", "gas", "altro", "fattore", "fattore2", "pavimento", "tetti", "moduli"].map((k) => [k, n(k)])),
      obiettivo_rinnovabile: n("obiettivo-rinnovabile"), rapporto_rinnovabile: $("rapporto-rinnovabile").value, obiettivo_luce: n("obiettivo-luce"),
      orientamenti: ORIENTAMENTI.map(([k, nome]) => ({ nome, cielo: n(`cielo-${k}`), ore: n(`ore-${k}`), finestre: n(`finestre-${k}`) })), materiali: F.materiali, riflettanza_minima: n("riflettanza-minima"),
      gg_oggi: n("gg-oggi"), gg_futuri: n("gg-futuri"), t_oggi: n("t-oggi"), t_futura: n("t-futura") };
  }
  const segno = (v, d) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmt(Math.abs(v), d)}`;
  function risultati(d, r) {
    const R = r.rinnovabile, out = [], p = (tema, voce, valore, unita, decimali, extra = {}) => { if (valore !== null) out.push({ tema, voce, valore, unita, decimali, ...extra }); };
    Object.entries(C.RAPPORTI).forEach(([k, nome]) => p("rinnovabile", nome, R[k], "%", 1, k === R.scelto ? { obiettivo: R.obiettivo, confronto: conf(R.confronto) } : {}));
    p("rinnovabile", "autoconsumata / prodotta", R.autoconsumo, "%", 1);
    p("rinnovabile", "consumo di tutti i vettori", R.consumo_totale, "kWh/anno", 0);
    p("emissioni", `CO₂ evitata all'anno con ${fmt(d.fattore, 1, 0)} g/kWh`, r.emissioni.evitata, "t", 2);
    p("emissioni", `CO₂ evitata all'anno con ${fmt(d.fattore2, 1, 0)} g/kWh`, r.emissioni.evitata2, "t", 2);
    p("luce", "finestre / pavimento", r.luce.rapporto, "%", 1, { obiettivo: r.luce.obiettivo, confronto: conf(r.luce.confronto) });
    p("luce", "cielo visibile medio, pesato sulle finestre", r.luce.cielo, "%", 0);
    p("superfici", "tetti coperti dai moduli", r.superfici.coperta, "%", 1);
    p("superfici", `superfici con riflettanza di almeno ${fmt(r.superfici.minima, 2)}`, r.superfici.sopra, "%", 1);
    if (r.superfici.senza_valore > 0) p("superfici", "superfici senza riflettanza, contate sotto il minimo", r.superfici.senza_valore, "m²", 0);
    p("clima", "gradi giorno nello scenario rispetto a oggi", r.clima.gg, "%", 1, { segno: true });
    p("clima", "temperatura media nello scenario rispetto a oggi", r.clima.t, "°C", 1, { segno: true });
    return out;
  }
  const TEMI = { rinnovabile: "Energia rinnovabile sul posto", emissioni: "CO₂ evitata", luce: "Luce naturale", superfici: "Tetti e superfici al sole", clima: "Clima di domani" };
  // ogni dato con stato, fonte e licenza
  function stato(d) {
    const oggi = new Date().toLocaleDateString("it-IT"), out = [];
    const riga = (tema, id, voce, valore, unita, decimali, fonte = "", licenza = "dato dell'utente") => {
      const x = F.portati.get(id), portato = !!x && x.valore === valore;
      out.push({ tema, voce, valore, unita, decimali, stato: valore === null ? "mancante" : portato ? `portato da ${x.da}` : "scritto a mano", data: valore === null ? "" : oggi,
        fonte: valore === null ? "" : portato ? `EuGEnio, ${x.da}` : fonte, licenza: valore === null ? "" : portato && id !== "elettricita" ? "CC BY 4.0" : licenza });
    };
    const fr = $("fonte-rinnovabile").value.trim(), fl = $("fonte-luce").value.trim(), [fs, ls] = SAGOME[$("sagome").value];
    riga("rinnovabile", "produzione", "energia prodotta", d.produzione, "kWh/anno", 0); riga("rinnovabile", "autoconsumo", "energia autoconsumata", d.autoconsumo, "kWh/anno", 0);
    riga("rinnovabile", "elettricita", "consumo elettrico", d.elettricita, "kWh/anno", 0, fr);
    if (d.gas !== null) riga("rinnovabile", "gas", "consumo di gas", d.gas, "Smc/anno", 0, fr);
    if (d.altro !== null) riga("rinnovabile", "altro", "altri consumi", d.altro, "kWh/anno", 0, fr);
    if (d.fattore === 192.6) riga("emissioni", "fattore", "fattore della rete, 2024", d.fattore, "g CO₂/kWh", 1, "ISPRA, Rapporto 430/2026, tabella 1.7", "CC BY 4.0"), (out[out.length - 1].stato = "valore di partenza", out[out.length - 1].data = "letto il 05/11/2026");
    else riga("emissioni", "fattore", "fattore della rete", d.fattore, "g CO₂/kWh", 1);
    if (d.fattore2 !== null) riga("emissioni", "fattore2", "secondo fattore", d.fattore2, "g CO₂/kWh", 1);
    d.orientamenti.forEach((o) => { if (o.cielo !== null) riga("luce", "", `cielo visibile verso ${o.nome}`, o.cielo, "%", 0, fl); if (o.ore !== null) riga("luce", "", `ore di sole verso ${o.nome}`, o.ore, "ore/anno", 0, fl); if (o.finestre !== null) riga("luce", "", `finestre verso ${o.nome}`, o.finestre, "m²", 1, fl); });
    if (d.orientamenti.every((o) => o.finestre === null)) riga("luce", "", "finestre", null, "m²", 1);
    riga("luce", "pavimento", "superficie di pavimento", d.pavimento, "m²", 0, fl);
    riga("superfici", "tetti", "superficie dei tetti", d.tetti, "m²", 0, fs, ls); riga("superfici", "moduli", "tetti coperti dai moduli", d.moduli, "m²", 0);
    const mat = d.materiali.filter((m) => +m.m2 > 0);
    if (!mat.length) riga("superfici", "", "materiali e riflettanza", null, "", 0);
    mat.forEach((m) => { riga("superfici", "", `${m.nome || "materiale"}: superficie`, +m.m2, "m²", 0); riga("superfici", "", `${m.nome || "materiale"}: riflettanza`, m.riflettanza === "" ? null : +m.riflettanza, "", 2); });
    const sc = $("scenario").value, an = $("orizzonte").value.trim(), fut = [sc, an].filter(Boolean).join(", ");
    riga("clima", "gg-oggi", "gradi giorno di oggi", d.gg_oggi, "GG", 0); riga("clima", "gg-futuri", `gradi giorno nello scenario${fut ? ` ${fut}` : ""}`, d.gg_futuri, "GG", 0);
    if (d.t_oggi !== null || d.t_futura !== null) { riga("clima", "t-oggi", "temperatura media di oggi", d.t_oggi, "°C", 1); riga("clima", "t-futura", `temperatura media nello scenario${fut ? ` ${fut}` : ""}`, d.t_futura, "°C", 1); }
    return out;
  }
  function calcola() {
    const d = dati(), r = C.calcola(d), ris = risultati(d, r), sta = stato(d);
    F.r = { d, r, risultati: ris, stato: sta };
    messaggio("errori-cert", r.errori.length ? `Controlla i dati: ${r.errori.join("; ")}.` : "", true);
    const vuoti = { rinnovabile: "Scrivi produzione e consumi per avere i rapporti.", emissioni: "Serve l'energia prodotta.", luce: "Scrivi finestre e pavimento per avere il rapporto.", superfici: "Scrivi tetti, moduli o materiali per avere le quote.", clima: "Scrivi i valori di oggi e quelli dello scenario per avere la differenza." };
    for (const t of Object.keys(TEMI)) {
      const box = $(`cifre-${t}`), v = ris.filter((x) => x.tema === t);
      box.replaceChildren(...v.map((x) => { const c = h("div", "cifra"), b = h("b", null, x.segno ? segno(x.valore, x.decimali) : fmt(x.valore, x.decimali)); b.appendChild(h("small", null, ` ${x.unita}`)); c.append(b, h("span", null, x.voce)); if (x.confronto) c.appendChild(h("small", null, `${x.confronto}: ${fmt(x.obiettivo, 2, 0)} %`)); return c; }));
      if (!v.length) box.appendChild(h("p", "aiuto", vuoti[t]));
    }
    const t = h("table", "obbligo-fer"), r1 = t.createTHead().insertRow(), b = t.createTBody(), sc = h("div", "tabella-scorre");
    ["Dato", "Valore", "Stato", "Fonte", "Licenza"].forEach((x) => r1.appendChild(h("th", null, x)));
    let tema = "";
    sta.forEach((x) => {
      if (x.tema !== tema) { tema = x.tema; const tr = b.insertRow(), th = h("td", null, TEMI[tema]); th.colSpan = 5; tr.className = "riga-tema"; tr.appendChild(th); }
      const tr = b.insertRow(); tr.appendChild(h("th", null, x.voce)); tr.appendChild(h("td", null, x.valore === null ? "–" : `${fmt(x.valore, x.decimali)} ${x.unita}`)); [x.stato, x.fonte || "–", x.licenza || "–"].forEach((y) => tr.appendChild(h("td", null, y)));
    });
    sc.dataset.titolo = "Stato dei dati"; sc.appendChild(t); $("tabella-stato").replaceChildren(sc);
  }
  function corpo() {
    const { r, risultati: ris, stato: sta } = F.r;
    if (r.errori.length) throw new Error("dati da controllare");
    return { titolo: document.querySelector("main h1").textContent, progetto: $("progetto-cert").value.trim(), odbl: ["dbsn", "osm"].includes($("sagome").value), sagome: SAGOME[$("sagome").value][0],
      temi: Object.entries(TEMI).map(([k, titolo]) => ({ titolo, risultati: ris.filter((x) => x.tema === k).map(({ voce, valore, unita, decimali, obiettivo = null, confronto = null }) => ({ voce, valore, unita, decimali, obiettivo, confronto })),
        dati: sta.filter((x) => x.tema === k).map(({ voce, valore, unita, decimali, stato: s, fonte, data, licenza }) => ({ voce, valore, unita, decimali, stato: s, fonte, data, licenza })) })) };
  }

  // ------------------------------------------------------------------ dati dalle altre pagine
  function porta(id, valore, da) { const x = $(id); if (x.value !== "" && x.value !== String(valore)) return false; x.value = String(valore); F.portati.set(id, { valore, da }); return true; }
  function arrivi(p) {
    const da = NOMI_DA[p.get("da")], presi = [];
    if (da) for (const k of p.get("da") === "autoconsumo" ? ["produzione", "autoconsumo", "elettricita"] : ["produzione"]) if (n(k) !== null) { F.portati.set(k, { valore: n(k), da }); presi.push(k); }
    try {
      const s = JSON.parse(sessionStorage.getItem("eugenio-fv-risultati") || "null");
      if (s && s.versione === 1) for (const [id, k] of [["produzione", "produzione"], ["autoconsumo", "autoconsumo"], ["elettricita", "consumo"]])
        if (Number.isFinite(s[k]) && porta(id, Math.round(s[k]), NOMI_DA.autoconsumo)) presi.push(id);
    } catch { /* niente dati nella scheda */ }
    const m = $("arrivo-cert"); m.hidden = !presi.length;
    if (presi.length) m.textContent = `Dati arrivati da ${[...new Set([...F.portati.values()].map((x) => x.da))].join(" e da ")}. Controllali qui sotto.`;
  }

  // ------------------------------------------------------------------ avvio
  F.materiali.push({ nome: "", m2: "", riflettanza: "" }); righeMateriali();
  $("aggiungi-materiale").addEventListener("click", () => { if (F.materiali.length < 20) { F.materiali.push({ nome: "", m2: "", riflettanza: "" }); righeMateriali(); const x = $("tabella-materiali").querySelectorAll("tbody tr:last-child input")[0]; if (x) x.focus(); } });
  document.querySelector("main").addEventListener("input", (e) => { if (!e.target.closest("#tabella-materiali")) calcola(); });
  document.querySelector("main").addEventListener("change", (e) => { if (!e.target.closest("#tabella-materiali")) calcola(); });
  window.EUGENIO_REPORT.pulsanti($("report-cert"), { tipo: "dati_ambientali", corpo, nome: (ext) => `dati_ambientali.${ext}`, messaggio: (t, e) => messaggio("messaggio-cert", t, !!e), area: "messaggio-cert" });
  const separa = (t) => String(t).replace(/[~*]/g, " ").trim();
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["materiali", "da"], pronto: () => true,
    leggi: () => { const m = F.materiali.filter((x) => x.nome || x.m2 !== "" || x.riflettanza !== ""); return { materiali: m.length ? m.map((x) => [separa(x.nome), x.m2, x.riflettanza].join("~")).join("*") : null, da: F.da || null }; },
    applica: async (p) => {
      const l = (p.get("materiali") || "").split("*").slice(0, 20).map((x) => x.split("~")).filter((x) => x.length === 3 && x.slice(1).every((v) => v === "" || (Number.isFinite(+v) && +v >= 0)));
      if (l.length) { F.materiali = l.map(([nome, m2, riflettanza]) => ({ nome: nome.slice(0, 60), m2, riflettanza })); righeMateriali(); }
      F.da = NOMI_DA[p.get("da")] ? p.get("da") : null;
      arrivi(p); calcola();
    } });
  calcola();
  window.EUGENIO_SCHEDA_CERT = { F, calcola, corpo };
})();
