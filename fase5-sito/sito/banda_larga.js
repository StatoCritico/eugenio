"use strict";
// «Famiglie raggiunte da FTTH (stima)» per comune dalla AGCOM Broadband Map (18/12/2026, decisione di Paolo, opzione A).
// Riquadro comune a tre pagine: scheda del comune della «Valutazione vincoli per fotovoltaico a terra» (fv_vincoli.js),
// «CER – Sviluppo impianti FV» (fv_cer.js, comuni delle cabine) e «Patrimonio» (patrimonio.js, comuni degli edifici).
// Dati: GET /api/banda-larga/{istat,istat,…} (servizio/banda_larga.py), un numero per comune, nessun legame con edifici o
// particelle. Licenza AGCOM «da confermare» → SOLO A VIDEO: il riquadro ha la classe «solo-a-video» e nessun pulsante di
// esportazione; NON va messo in CSV, Excel, PDF, Word, relazioni o newsletter finché AGCOM non chiarisce.
//
//  EUGENIO_BANDA_LARGA.riquadro(contenitore, codici, { prova })   aggiunge il riquadro (codici ISTAT a 6 cifre, al più 50)
//  EUGENIO_BANDA_LARGA.istatDaNomi(nomi)                           nomi dei comuni → codici ISTAT (da /api/comuni)
// Con prova = true niente server: valori SINTETICI dichiarati.
(function () {
  const NOTA = "copertura tecnica, non abbonamenti attivi";
  const PAGINA = "https://www.agcom.it/broadband-map";
  const MAX = 50;
  let elenco = null;

  function h(tag, cls, testo) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (testo !== undefined && testo !== null) e.textContent = testo;
    return e;
  }
  const num = (x, d = 0) => (x === null || x === undefined ? "–" : EUGENIO_NUMERI.formato(x, 3, d));   // numeri.js è nella testa
  const data = (iso) => { const [a, m, g] = String(iso || "").split("-"); return g ? `${g}/${m}/${a}` : iso || "–"; };

  async function comuni() {
    if (!elenco) elenco = fetch("/api/comuni").then((r) => (r.ok ? r.json() : [])).catch(() => []);
    return elenco;
  }
  async function istatDaNomi(nomi) {
    const voluti = new Set((nomi || []).map((n) => String(n || "").trim().toLowerCase()).filter(Boolean));
    if (!voluti.size) return [];
    const tutti = await comuni(), per = new Map();
    for (const c of tutti) { const k = String(c.nome || "").toLowerCase(); if (voluti.has(k)) per.set(k, [...(per.get(k) || []), c.istat]); }
    return [...per.values()].filter((v) => v.length === 1).map((v) => v[0]);   // nomi uguali in più province: saltati
  }

  function sintetico(codici) {
    return { disponibile: true, trimestre: "4Q25", rilevazione: "2026-01-08", nota: NOTA, licenza: "da confermare",
      attribuzione: "Fonte: AGCOM, Broadband Map, 4Q25 – licenza da confermare", prova: true,
      comuni: codici.map((c, i) => ({ istat: c, famiglie: 1000 + 137 * i, famiglie_ftth: 600 + 91 * i, quota_pct: Math.round(1000 * (600 + 91 * i) / (1000 + 137 * i)) / 10 })) };
  }

  async function riquadro(contenitore, codici, opzioni = {}) {
    const lista = [...new Set((codici || []).map(String).filter((c) => /^\d{6}$/.test(c)))].slice(0, MAX);
    if (!contenitore || !lista.length) return null;
    const box = h("section", "banda-larga solo-a-video");
    box.setAttribute("aria-label", "Famiglie raggiunte da FTTH (stima)");
    box.dataset.nonEsportare = "1";
    box.appendChild(h("h4", null, "Famiglie raggiunte da FTTH (stima)"));
    const attesa = h("p", "aiuto", "Lettura dei dati AGCOM…"); box.appendChild(attesa);
    contenitore.appendChild(box);
    let d;
    try {
      d = opzioni.prova ? sintetico(lista) : await fetch(`/api/banda-larga/${lista.join(",")}`).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); });
    } catch (e) { attesa.textContent = `Dati AGCOM non letti (${e.message}).`; return box; }
    if (!d.disponibile) { attesa.textContent = d.nota || "Dati AGCOM non ancora disponibili su questo server."; return box; }
    attesa.remove();
    const nomi = new Map(((await (opzioni.prova ? [] : comuni())) || []).map((c) => [c.istat, c.nome]));
    const t = h("table", "tabella banda-larga-tabella"), th = h("tr");
    ["Comune", "Famiglie raggiunte da FTTH", "Famiglie", "Quota"].forEach((x) => th.appendChild(h("th", null, x)));
    const testa = h("thead"); testa.appendChild(th); t.appendChild(testa);
    const corpo = h("tbody");
    for (const c of d.comuni || []) {
      const tr = h("tr");
      tr.append(h("td", null, nomi.get(c.istat) ? `${nomi.get(c.istat)} (${c.istat})` : c.istat));
      if (c.presente === false) { const td = h("td", null, "non presente nei dati AGCOM"); td.colSpan = 3; tr.appendChild(td); }
      else tr.append(h("td", "num", num(c.famiglie_ftth)), h("td", "num", num(c.famiglie)), h("td", "num", c.quota_pct === null || c.quota_pct === undefined ? "–" : `${num(c.quota_pct, 1)} %`));
      corpo.appendChild(tr);
    }
    t.appendChild(corpo); box.appendChild(t);
    const p = h("p", "aiuto");
    if (d.prova) p.append(h("strong", null, "DATI SINTETICI DI PROVA, non reali. "));
    p.append(`Stima, ${d.nota || NOTA}; rilevazione del ${data(d.rilevazione)}. `);
    const a = h("a", null, d.attribuzione); a.href = d.pagina_fonte || PAGINA; a.rel = "noopener"; p.appendChild(a);
    p.append(". Solo a video: questi valori non entrano nei file scaricati, nelle relazioni né nella newsletter finché AGCOM non conferma la licenza.");
    box.appendChild(p);
    return box;
  }

  window.EUGENIO_BANDA_LARGA = { riquadro, istatDaNomi };
})();
