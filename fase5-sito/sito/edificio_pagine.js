"use strict";
// Pagine di Edifici: Fabbisogno, Facciate e tetti, Pompe di calore e solare termico, Ecobonus, Conto Termico (31/12/2026).
// Modulo di edificio3d.js (window.EUGENIO_PAGINE_FV): mappa, corpi, tetti e ombre sono quelli della pagina 3D, i calcoli stanno in
// edificio_energia.js e incentivi_calcolo.js. Le cinque pagine hanno gli stessi dati dell'edificio (passo «Com'è fatto»), con gli
// stessi nomi nell'indirizzo: passando dall'una all'altra i valori scritti restano. main[data-edifici] dice quale pagina è.
(function () {
  const main = document.querySelector("main[data-edifici]");
  if (!main) return;
  const PAGINA = main.dataset.edifici, N = window.EUGENIO_ENERGIA, I = window.EUGENIO_INCENTIVI, SETT = N.SETTORI;
  const PAGINE = (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []);
  const NOMI_SETT = { N: "nord", NE: "nord-est", E: "est", SE: "sud-est", S: "sud", SO: "sud-ovest", O: "ovest", NO: "nord-ovest" };
  const CO2_GAS = 2.026, CO2_EL = 0.1926;                // kg/Smc e kg/kWh consumato: ISPRA, Rapporto 430/2026, anno 2024
  let A, E, $, h, fmt, st, SP;                            // api di edificio3d.js e di sole_grafici.js
  const M = { base: null, chiave: "", ris: null, epoca: null, proposta: null, dpr: null, giro: 0, quote: {}, sezioni: [] };
  const num = (id) => { const e = $(id); return e ? E.numero(e.value) : null; };
  const val = (id, base) => { const v = num(id); return v === null ? base : v; };
  const pct = (id, base) => val(id, base) / 100;
  const acceso = (id) => !!($(id) && $(id).checked);
  const perc = (v, d = 0) => `${fmt(100 * v, d)} %`;
  const kwh = (v) => `${fmt(v)} kWh`;
  const msg = (t, errore = false) => A.messaggio("messaggio-energia", t, errore);

  // ================================================================== dati dell'edificio
  function usoScelto() { const u = $("uso").value || (st.visura || {}).uso || (st.corpi[0] || {}).uso || "altro"; return N.USI[u] ? u : "altro"; }
  const epocaScelta = () => N.epoca($("epoca").value);
  function involucro() {
    const e = epocaScelta(), u = (id, b) => val(id, b);
    if (!e) return null;
    return { U: { parete: u("u-parete", e.parete), tetto: u("u-tetto", e.tetto), pavimento: u("u-pavimento", e.pavimento), finestra: u("u-finestra", e.finestra) }, g: u("g-vetro", e.g),
      infiltrazione: u("infiltrazione", e.n), ponti: pct("ponti", 10), schermo: pct("schermo", 60), copertura: $("copertura").value || "media", massa: $("massa").value || "media", telaio: 0.75 };
  }
  function uso() {
    const b = N.USI[usoScelto()], z = $("zona-climatica").value || (M.dpr && M.dpr.zona) || "E", or = ($("orario").value || "").match(/^\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*$/);
    const orario = or && +or[1] < +or[2] && +or[2] <= 24 ? [+or[1], +or[2]] : b.orario;
    return { ...b, inverno: val("t-inverno", b.inverno), attenuata: val("t-attenuata", b.attenuata), estate: val("t-estate", b.estate), rinnovo: val("rinnovo", b.rinnovo), recupero: pct("recupero", 0),
      apporti: val("apporti", b.apporti), orario, giorni: b.giorni, periodo: N.PERIODI[z], raffresca: true };
  }
  // campi vuoti = valore di partenza, scritto in grigio nel campo
  function suggerimenti() {
    const e = epocaScelta(), b = N.USI[usoScelto()], p = (id, v, d) => { const x = $(id); if (x) x.placeholder = v === null || v === undefined ? "" : EUGENIO_NUMERI.formato(v, d); };
    p("u-parete", e && e.parete, 2); p("u-tetto", e && e.tetto, 2); p("u-pavimento", e && e.pavimento, 2); p("u-finestra", e && e.finestra, 1); p("g-vetro", e && e.g, 2); p("infiltrazione", e && e.n, 2);
    p("t-inverno", b.inverno, 0); p("t-attenuata", b.attenuata, 0); p("t-estate", b.estate, 0); p("rinnovo", b.rinnovo, 1); p("apporti", b.apporti, 0);
    if ($("orario")) $("orario").placeholder = `${b.orario[0]}–${b.orario[1]}`;
    const s = st.superfici || {}, g = st.geometria;
    p("csv-superficie_netta", s.superficie_netta && s.superficie_netta.valore, 0); p("csv-piani_fuori_terra", s.piani_fuori_terra && s.piani_fuori_terra.valore, 0);
    p("volume-aria", g ? g.volume_lordo * 0.72 : null, 0); p("acs-litri", s.superficie_netta && s.superficie_netta.valore ? s.superficie_netta.valore * b.acs : null, 0);
    $("epoca").toggleAttribute("aria-invalid", !e);
  }
  // epoca: anno scritto o della visura → classe; altrimenti la proposta ISTAT della sezione, da confermare
  async function proponiEpoca() {
    const giro = ++M.giro, box = $("nota-epoca"), sel = $("epoca"), anno = E.numero(st.csv.anno_costruzione);
    if (M.scritta) { box.textContent = "Epoca scelta da te."; return; }
    const da = N.epocaDaAnno(anno);
    M.proposta = null;
    if (da) { sel.value = da.id; box.textContent = `Dall'anno di costruzione ${anno}.`; suggerimenti(); return; }
    sel.value = ""; box.textContent = "Cerco l'epoca più probabile nella zona (ISTAT)…"; suggerimenti();
    try {
      const [lon, lat] = st.proj.indietro([0, 0]), r = await fetch(`/api/edifici/epoca?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}`), json = /json/.test(r.headers.get("Content-Type") || "");
      if (giro !== M.giro) return;
      const d = json ? await r.json() : {};
      if (giro !== M.giro) return;
      if (!r.ok || !d.probabile) { box.textContent = "Non c'è una proposta ISTAT per questo punto: scegli tu l'epoca di costruzione."; return; }
      sel.value = d.probabile; M.proposta = d;
      const due = d.classi.filter((c) => c.edifici).sort((a, b) => b.edifici - a.edifici).slice(0, 3).map((c) => `${c.nome} ${perc(c.quota)}`).join(", ");
      box.replaceChildren(h("b", null, "Proposta da confermare: "), `nella sezione di censimento (${fmt(d.edifici)} edifici residenziali nel 2011) ${due}. `);
      const ok = h("button", "bottone secondario piccolo", "Confermo"); ok.type = "button";
      ok.addEventListener("click", () => { M.scritta = true; box.textContent = "Epoca confermata da te."; }); box.appendChild(ok);
    } catch { if (giro === M.giro) box.textContent = "La proposta ISTAT ora non risponde: scegli tu l'epoca di costruzione."; }
    suggerimenti(); vecchio();
  }
  async function zona() {
    if (!st.comune) return;
    try {
      M.tabDpr = M.tabDpr || fetch("dati/dpr412.json").then((r) => r.json());
      const c = (await M.tabDpr).comuni[st.comune.istat]; M.dpr = c ? { gg: c[0], zona: c[1] } : null;
      $("nota-zona").textContent = c ? `${st.comune.nome}: zona ${c[1]}, ${fmt(c[0])} gradi giorno (DPR 412/93).` : "Zona climatica del comune non trovata: sceglila tu.";
    } catch { M.dpr = null; }
  }

  // ------------------------------------------------------------------ facciate parametriche
  const largo = (id, b) => { const v = num(id); return v !== null && v > 0 ? v : b; };
  function facciata(_c, azimut) {
    const s = SETT[Math.floor(((azimut + 22.5) % 360) / 45)], q = M.quote[s];
    return { larghezza: largo("fin-larghezza", 1.2), altezza: largo("fin-altezza", 1.5), davanzale: val("fin-davanzale", 0.9), porte: Math.min(1, pct("fin-porte", 40)), passo: num("fin-passo"), quota: q ?? null };
  }
  function superfici() {
    const corpi = st.corpi.map((c) => ({ ...c, quota: A.rel(c) })), vicini = st.vicini.map((c) => ({ ...c, quota: A.rel(c) })), parti = E.partiFacciate(corpi, vicini);
    const v = window.EUGENIO_VISTA3D.vetrate(st), out = {};
    for (const s of SETT) {
      const lorda = parti.filter((p) => p.settore === s).reduce((a, p) => a + p.area, 0), q = M.quote[s];
      const vetrata = Math.min(0.9 * lorda, q === undefined || q === null ? v.settori[s] : q * lorda);
      out[s] = { lorda, vetrata, opaca: lorda - vetrata, scritta: !(q === undefined || q === null) };
    }
    return { settori: out, parti, finestre: v.finestre, senza: v.senza };
  }
  function tabellaFinestre() {
    const box = $("tabella-finestre");
    if (!box || !st.corpi.length) return;
    const F = superfici(), tot = { lorda: 0, vetrata: 0, opaca: 0 }, fuoco = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.settore : null;
    const righe = SETT.filter((s) => F.settori[s].lorda > 0.5).map((s) => {
      const x = F.settori[s], i = h("input"); for (const k of Object.keys(tot)) tot[k] += x[k];
      Object.assign(i, { type: "number", min: 0, max: 90, step: 1, value: x.scritta ? Math.round(100 * M.quote[s]) : "", placeholder: fmt(100 * x.vetrata / x.lorda, 0) }); i.dataset.settore = s; i.className = "campo-stretto";
      i.setAttribute("aria-label", `Quota di vetro della facciata a ${NOMI_SETT[s]}, in percento`);
      i.addEventListener("change", () => { const v = E.numero(i.value); if (v === null) delete M.quote[s]; else M.quote[s] = Math.max(0, Math.min(90, v)) / 100; cambiaFacciate(); });
      return { celle: [NOMI_SETT[s], fmt(x.lorda), fmt(x.vetrata), fmt(x.opaca), i] };
    });
    righe.push({ classe: "totale", celle: ["totale", fmt(tot.lorda), fmt(tot.vetrata), fmt(tot.opaca), tot.lorda ? perc(tot.vetrata / tot.lorda) : "—"] });
    SP.tabella(box, [["Facciate a"], ["Lorda m²", 1], ["Vetrata m²", 1], ["Opaca m²", 1], ["Vetro %", 1]], righe, { titolo: "Superfici delle facciate" });
    if (fuoco) { const i = box.querySelector(`[data-settore="${fuoco}"]`); if (i) i.focus(); }
    $("nota-finestre").textContent = `${fmt(F.finestre)} finestre disegnate${F.finestre ? "" : ": scrivi le quote nella tabella"}. Le finestre sono ipotizzate, non rilevate: contale su una foto e correggi.` + (F.senza.length ? ` Senza finestre: ${F.senza.map((x) => `${A.nomeCorpo(x.corpo, true)} (${x.motivo})`).join(", ")}.` : "");
    M.facciate = F;
  }
  let tf = 0;
  function cambiaFacciate() { clearTimeout(tf); tf = setTimeout(() => { tabellaFinestre(); if (A.V3) A.V3.aggiorna(); vecchio(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }, 80); }

  // ================================================================== calcolo di base: sole e bilancio
  // profili d'orizzonte: al più 6 punti per orientamento e 12 per i tetti (i più grandi e distribuiti)
  const scelta = (l, n) => (l.length <= n ? l : Array.from({ length: n }, (_, k) => l[Math.floor((k + 0.5) * l.length / n)]));
  async function soleBase() {
    const chiave = JSON.stringify([st.corpi.map((c) => [c.id, c.gronda, c.colmo, c.tetto, (c.falde || []).map((f) => [f.pendenza, f.orientamento])]), st.vicini.length, $("meteo").value, st.comune && st.comune.istat, st.alberiVisibili]);
    if (M.base && M.chiave === chiave) return M.base;
    msg("Calcolo le ombre su facciate e tetti…");
    const F = superfici(), tetti = SP.tetti(3), ost = A.ostacoliRelativi(), lont = await A.orizzonteLontano(), punti = [], chi = [];
    for (const s of SETT) scelta(F.parti.filter((p) => p.settore === s), 6).forEach((p) => { punti.push(p.centro); chi.push(s); });
    tetti.forEach((t, k) => scelta(t.pezzi, Math.max(1, Math.round(12 / tetti.length))).forEach((p) => { punti.push([p.centro[0], p.centro[1], p.centro[2] + t.dz + 0.1]); chi.push(`t${k}`); }));
    const oz = punti.length ? await A.orizzonti(punti, ost, lont) : [], di = (k) => oz.filter((_, i) => chi[i] === k);
    const clima = await A.clima(), [lon, lat] = st.proj.indietro([0, 0]);
    msg("Calcolo il sole ora per ora…"); await new Promise((ok) => setTimeout(ok, 15));
    const media = (s) => { const p = F.parti.filter((x) => x.settore === s); let x = 0, y = 0; p.forEach((q) => { x += Math.sin(q.azimut * Math.PI / 180) * q.area; y += Math.cos(q.azimut * Math.PI / 180) * q.area; }); return (Math.atan2(x, y) * 180 / Math.PI + 360) % 360; };
    const piani = [...SETT.filter((s) => F.settori[s].lorda > 0.5).map((s) => ({ id: s, inclinazione: 90, azimut: media(s), orizzonti: di(s) })),
      ...tetti.map((t, k) => { const inc = t.piana ? 0 : t.inclinazione; return { id: `t${k}`, inclinazione: inc, azimut: t.piana ? 180 : t.orientamento, orizzonti: di(`t${k}`).map((x) => A.SOLE.liberaPiano(x, inc, t.orientamento)) }; })];
    const sole = N.soleOrario(clima, lat, lon, piani), areaT = tetti.reduce((s, t) => s + t.area, 0), n = clima.t.length, tetto = new Float32Array(n);
    tetti.forEach((t, k) => { const v = sole[`t${k}`]; for (let i = 0; i < n; i++) tetto[i] += v[i] * t.area / areaT; });
    sole.tetto = tetto;
    M.base = { sole, clima, tetti, areaT: areaT || (st.geometria || {}).superficie_tetti || 0, lat, lon, lontano: !!lont }; M.chiave = chiave;
    return M.base;
  }
  function edificio(b) {
    const F = superfici(), s = st.superfici, g = st.geometria, quota = pct("quota-climatizzata", 100);
    return { netta: s.superficie_netta.valore * quota, volume: val("volume-aria", g.volume_lordo * 0.72) * quota, superfici: F.settori, tetto: b.areaT, pavimento: g.superficie_pavimento_terra, F };
  }
  async function base() {
    if (!st.corpi.length || !st.edificio) throw new Error("prima scegli un edificio sulla mappa e premi «Genera il 3D»");
    if (!epocaScelta()) { $("epoca").focus(); throw new Error("scegli l'epoca di costruzione: serve per le dispersioni di partenza"); }
    await zona();
    const b = await soleBase(), ed = edificio(b), inv = involucro(), us = uso();
    if (!(ed.netta > 0)) throw new Error("manca la superficie netta");
    return { b, ed, inv, us, r: N.bilancio(ed, inv, us, b.clima, b.sole) };
  }
  const acs = (clima) => N.acquaCalda({ litri: val("acs-litri", st.superfici.superficie_netta.valore * N.USI[usoScelto()].acs), tErogata: val("acs-temperatura", 45) }, clima);
  // consumo vero → calore utile per il riscaldamento e fattore di taratura
  function reale(r, clima) {
    const c = num("consumo-reale");
    if (!(c > 0)) return null;
    const eta = pct("rendimento", 75), termico = $("consumo-vettore").value === "gas" ? c * N.GAS_PCI : c, tot = $("consumo-vettore").value === "calore" ? c : termico * eta, a = acceso("consumo-acs") ? acs(clima).annuo : 0;
    const risc = Math.max(0, tot - a);
    return { calore: tot, acs: a, riscaldamento: risc, rapporto: r.anno.riscaldamento > 0 ? risc / r.anno.riscaldamento : null };
  }
  const testoReale = (x) => (!x || x.rapporto === null ? "" : x.rapporto > 1.3 || x.rapporto < 0.7
    ? `Il consumo vero è ${perc(x.rapporto)} di quello stimato: la differenza è grande. Controlla epoca, trasmittanze, orari, superficie riscaldata e rendimento prima di usare i risparmi.`
    : `Il consumo vero è ${perc(x.rapporto)} di quello stimato: la stima è credibile.`);

  // ================================================================== uscite comuni
  const cifra = (v, u, t, nota) => { const c = h("div", "cifra"), b = h("b", null, v); b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (nota) c.appendChild(h("small", null, nota)); return c; };
  const cifre = (...l) => { const d = h("div", "cifre"); d.append(...l.filter(Boolean)); return d; };
  function sezione(box, titolo, intestazioni, righe, nota) {           // tabella nella pagina e la stessa nel report
    if (titolo) box.appendChild(h("h3", null, titolo));
    const d = h("div"); box.appendChild(d);
    SP.tabella(d, intestazioni, righe, { titolo });
    if (nota) box.appendChild(h("p", "aiuto", nota));
    M.sezioni.push({ titolo, intestazioni: intestazioni.map((x) => x[0]), righe: righe.map((r) => r.celle.map((c) => (c instanceof Node ? (c.matches && c.matches("input") ? c.value || c.placeholder : c.textContent) : c === null || c === undefined ? "" : String(c)))), testi: nota ? [nota] : [] });
  }
  function testoSezione(titolo, testi) { M.sezioni.push({ titolo, testi: testi.filter(Boolean) }); }
  function grafico(box, titolo, opz) { const g = h("div", "grafico"); box.appendChild(g); A.G.registra(g, (dest, mis) => SP.barreMesi(dest, mis, { nome: titolo, ...opz }), { titolo, adatta: true }); }
  function ipotesi(x) {
    const e = epocaScelta(), v = (id) => (num(id) === null ? "di partenza" : "scritto da te"), f = (y, d = 2) => fmt(y, d);
    testoSezione("Dati dell'edificio usati nel calcolo", [
      `Uso ${usoScelto()}; superficie netta ${fmt(x.ed.netta)} m²; volume d'aria ${fmt(x.ed.volume)} m³; epoca ${e.nome}${M.proposta && !M.scritta ? " (proposta dal Censimento ISTAT 2011 della sezione, non confermata)" : ""}.`,
      `Trasmittanze (W/m²K): pareti ${f(x.inv.U.parete)} (${v("u-parete")}), tetto ${f(x.inv.U.tetto)} (${v("u-tetto")}), pavimento ${f(x.inv.U.pavimento)} (${v("u-pavimento")}), finestre ${f(x.inv.U.finestra)} (${v("u-finestra")}).`,
      `Temperature: inverno ${f(x.us.inverno, 1)} °C, fuori orario ${f(x.us.attenuata, 1)} °C, estate ${f(x.us.estate, 1)} °C; orario ${x.us.orario.join("–")}, ${x.us.giorni} giorni alla settimana. Meteo: ${x.b.clima.nome}${x.b.clima.comune ? ` di ${x.b.clima.comune}` : ""}.`,
      "Bilancio termico orario di EuGEnio: è una stima e non sostituisce il calcolo con le norme UNI/TS 11300 e UNI EN ISO 52016, né una diagnosi o un attestato di prestazione energetica."]);
  }
  function fine(x) { ipotesi(x); msg(`${SP.testoMeteo(x.b.clima)}${M.proposta && !M.scritta ? " L'epoca è quella proposta dall'ISTAT: confermala o cambiala." : ""}`, !!x.b.clima.sintetico); $("risultati-energia").hidden = false; M.fresco = true; }
  function vecchio() { if (M.fresco) { M.fresco = false; msg("Hai cambiato i dati: premi di nuovo «Calcola»."); } }

  // ================================================================== Fabbisogno
  function scenari(x) {
    const l = val("iso-lambda", 0.035), cm = (id, b) => val(id, b), V = { U: val("sc-u-finestre", 1.3), g: val("sc-g-finestre", 0.5) };
    const s = [["Cappotto alle pareti", { parete: { cm: cm("sc-cappotto", 12), lambda: l } }, `${fmt(cm("sc-cappotto", 12))} cm`], ["Isolamento del tetto", { tetto: { cm: cm("sc-tetto", 16), lambda: l } }, `${fmt(cm("sc-tetto", 16))} cm`],
      ["Isolamento del pavimento", { pavimento: { cm: cm("sc-pavimento", 8), lambda: l } }, `${fmt(cm("sc-pavimento", 8))} cm`], ["Finestre nuove", { finestre: V }, `U ${fmt(V.U, 1)}`], ["Ventilazione con recupero", { recupero: 0.75 }, "75 %"]];
    s.push(["Tutto insieme", Object.assign({}, ...s.map((y) => y[1])), ""]);
    return s.map(([nome, i, nota]) => { const y = N.applica(x.inv, x.us, i); return { nome, nota, r: N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole) }; });
  }
  function calcolaFabbisogno(x, box) {
    const r = x.r, eta = pct("rendimento", 75), gas = N.gasDaCalore(r.anno.riscaldamento, eta), R = reale(r, x.b.clima);
    box.appendChild(cifre(cifra(fmt(r.perM2.riscaldamento), "kWh/m²", "calore per il riscaldamento, all'anno", `${kwh(r.anno.riscaldamento)} in tutto`), cifra(fmt(r.perM2.raffrescamento), "kWh/m²", "freddo per l'estate, all'anno", kwh(r.anno.raffrescamento)),
      cifra(fmt(r.regime, r.regime < 20 ? 1 : 0), "kW", "potenza a regime nel freddo di progetto", `fuori ${fmt(r.tProgetto, 1)} °C, senza ripresa del mattino`), cifra(fmt(gas), "Smc", "gas equivalente all'anno", `rendimento dell'impianto ${perc(eta)}`)));
    grafico(box, "Calore e freddo, mese per mese", { unita: "kWh", serie: [{ nome: "riscaldamento", colore: "var(--serie-1)", valori: r.mensile.riscaldamento }, { nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] });
    const H = r.H, tot = Object.values(H).reduce((a, b) => a + b, 0), nomi = { pareti: "Pareti", tetto: "Tetto", pavimento: "Pavimento", finestre: "Finestre", infiltrazione: "Spifferi", rinnovo: "Aria di rinnovo (nelle ore d'uso)" };
    sezione(box, "Da dove esce il calore", [["Parte"], ["Dispersione W/K", 1], ["Quota", 1]], Object.entries(H).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ celle: [nomi[k], fmt(v), perc(v / tot)] })));
    if (R) sezione(box, "Confronto con il consumo vero", [["Voce"], ["kWh all'anno", 1]], [{ celle: ["Calore utile dal consumo scritto", fmt(R.calore)] }, ...(R.acs ? [{ celle: ["di cui acqua calda (stima)", fmt(R.acs)] }] : []), { celle: ["Riscaldamento vero", fmt(R.riscaldamento)] }, { celle: ["Riscaldamento stimato", fmt(r.anno.riscaldamento)] }], testoReale(R));
    const k = R && R.rapporto ? R.rapporto : 1, S = scenari(x), prezzo = num("prezzo-gas");
    sezione(box, "Che cosa cambia con gli interventi", [["Intervento"], ["kWh/m² anno", 1], ["Risparmio", 1], ["Gas Smc/anno", 1], ...(prezzo ? [["€/anno", 1]] : []), ["Freddo kWh/m²", 1, 1]],
      S.map((s) => { const d = (r.anno.riscaldamento - s.r.anno.riscaldamento) * k; return { classe: s.nome === "Tutto insieme" ? "totale" : "", celle: [s.nota ? `${s.nome} (${s.nota})` : s.nome, fmt(s.r.perM2.riscaldamento), perc(r.anno.riscaldamento ? 1 - s.r.anno.riscaldamento / r.anno.riscaldamento : 0), fmt(N.gasDaCalore(d, eta)), ...(prezzo ? [fmt(N.gasDaCalore(d, eta) * prezzo)] : []), fmt(s.r.perM2.raffrescamento)] }; }),
      (k !== 1 ? `Risparmi in gas ridotti in proporzione al consumo vero (${perc(k)} della stima). ` : "") + "Ogni riga è l'intervento da solo; insieme il risparmio non è la somma. Isolare può far salire un po' il freddo estivo.");
    M.csv = [["mese", "riscaldamento_kWh", "raffrescamento_kWh", "sole_finestre_kWh", "apporti_interni_kWh", "trasmissione_kWh", "ventilazione_kWh"], ...r.mensile.riscaldamento.map((_, m) => [m + 1, ...["riscaldamento", "raffrescamento", "sole", "interni", "trasmissione", "ventilazione"].map((q) => r.mensile[q][m].toFixed(1).replace(".", ","))])];
  }

  // ================================================================== Facciate e tetti
  function calcolaInvolucro(x, box) {
    const senza = { ...x.us, raffresca: false }, r = x.r, f = N.bilancio(x.ed, x.inv, senza, x.b.clima, x.b.sole);
    const est = SETT.reduce((s, k) => s + r.soleSettori[k].estate, 0), inv = SETT.reduce((s, k) => s + r.soleSettori[k].inverno, 0);
    box.appendChild(cifre(cifra(fmt(inv), "kWh", "sole utile dalle finestre d'inverno", "da novembre a marzo"), cifra(fmt(est), "kWh", "sole dalle finestre d'estate", "da giugno a settembre, con le schermature di oggi"),
      cifra(fmt(f.oltre), "ore", `oltre ${fmt(x.us.estate)} °C dentro, senza condizionatore`, "nelle ore d'uso, fuori dalla stagione di riscaldamento")));
    sezione(box, "Sole che entra dalle finestre", [["Facciate a"], ["Vetrata m²", 1], ["Estate kWh", 1], ["Inverno kWh", 1], ["Sole sulla facciata kWh/m²", 1]], SETT.filter((s) => x.ed.superfici[s].lorda > 0.5).map((s) => ({ celle: [NOMI_SETT[s], fmt(x.ed.superfici[s].vetrata), fmt(r.soleSettori[s].estate), fmt(r.soleSettori[s].inverno), fmt((x.b.sole[s] || []).reduce((a, b) => a + b, 0) / 1000)] })),
      "Con le ombre dell'edificio, dei vicini e del terreno. Di solito il sud dà più sole d'inverno, est e ovest più caldo d'estate: qui decidono le ombre vere.");
    const prova = (nome, i) => { const y = N.applica(x.inv, x.us, i), a = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole), b = N.bilancio(x.ed, y.inv, { ...y.uso, raffresca: false }, x.b.clima, x.b.sole); return { nome, a, b }; };
    const riga = ({ nome, a, b }, extra = []) => ({ celle: [nome, fmt(a.anno.riscaldamento), fmt(a.anno.raffrescamento), fmt(b.oltre), ...extra] });
    sezione(box, "Finestre: schermare o cambiare i vetri", [["Soluzione"], ["Caldo kWh", 1], ["Freddo kWh", 1], ["Ore troppo calde", 1]], [riga({ nome: "Com'è oggi", a: r, b: f }), riga(prova("Schermature esterne (passa il 20 % del sole)", { schermo: 0.2 })), riga(prova("Vetri selettivi (g 0,35, U 1,3)", { finestre: { U: 1.3, g: 0.35 } })), riga(prova("Vetri selettivi e schermature esterne", { finestre: { U: 1.3, g: 0.35 }, schermo: 0.2 }))],
      "Le schermature si chiudono solo quando il sole è forte e il calore non serve; i vetri selettivi riducono il sole tutto l'anno, anche d'inverno.");
    const T = Object.entries(N.COPERTURE).map(([k, c]) => ({ k, c, ...prova(c.nome, { copertura: k }) }));
    sezione(box, "Tetto: scuro, freddo o verde", [["Copertura"], ["Caldo kWh", 1], ["Freddo kWh", 1], ["Ore troppo calde", 1], ["Superficie, massima °C", 1]], T.map((t) => ({ classe: t.k === x.inv.copertura ? "totale" : "", celle: [t.c.nome + (t.k === x.inv.copertura ? " – oggi" : ""), fmt(t.a.anno.riscaldamento), fmt(t.a.anno.raffrescamento), fmt(t.b.oltre), fmt(t.a.tettoMax)] })),
      `Su ${fmt(x.b.areaT)} m² di tetto. Il tetto freddo toglie calore d'estate ma anche un po' di sole utile d'inverno: più il tetto è isolato, meno conta. Assorbimento del sole di partenza: scura 85 %, media 65 %, fredda 25 %; tetto verde 75 % con quasi metà del calore tolto dall'evaporazione e 0,35 m²K/W in più. Gli edifici con più piani ne risentono meno.`);
    grafico(box, "Sole dalle finestre e freddo da produrre", { unita: "kWh", serie: [{ nome: "sole dalle finestre", colore: "var(--serie-3)", valori: r.mensile.sole }, { nome: "raffrescamento", colore: "var(--serie-2)", valori: r.mensile.raffrescamento }] });
    M.csv = [["orientamento", "lorda_m2", "vetrata_m2", "opaca_m2", "sole_estate_kWh", "sole_inverno_kWh"], ...SETT.map((s) => [NOMI_SETT[s], ...["lorda", "vetrata", "opaca"].map((k) => x.ed.superfici[s][k].toFixed(1).replace(".", ",")), ...["estate", "inverno"].map((k) => r.soleSettori[s][k].toFixed(0))])];
  }

  // ================================================================== Pompe di calore e solare termico
  function calcolaImpianti(x, box) {
    const r = x.r, cl = x.b.clima, R = reale(r, cl), k = R && R.rapporto && acceso("usa-reale") ? R.rapporto : 1, caldo = k === 1 ? r.caldo : r.caldo.map((v) => v * k), a = acs(cl), conAcs = acceso("pdc-acs");
    const eta = pct("rendimento", 75), man = val("pdc-mandata", 55), pot = val("pdc-potenza", N.taglia(r.regime * k, r.tProgetto, man));   // vuoto: la dispersione a regime, riportata a 7/35 °C
    const p = { potenza: pot, cop: val("pdc-cop", 4), mandata: man, tProgetto: r.tProgetto, brina: pct("pdc-brina", 10), limite: num("pdc-limite"), acsT: val("acs-temperatura", 45) + 7, acs: conAcs }, P = N.pompaCalore(caldo, a, cl, p);
    const calore = r.anno.riscaldamento * k + (conAcs ? a.annuo : 0), gasOggi = N.gasDaCalore(calore, eta), gasInt = N.gasDaCalore(P.integrazione, eta), pg = num("prezzo-gas"), pe = num("prezzo-el");
    box.append(h("h3", null, "Pompa di calore al posto della caldaia"), cifre(cifra(fmt(P.scop, 2), "", "SCOP del riscaldamento", `acqua a ${fmt(man)} °C nel freddo di progetto`), cifra(perc(P.copertura), "", "del calore dalla pompa", P.oreIntegrazione ? `integrazione in ${fmt(P.oreIntegrazione)} ore, anche per la ripresa del mattino` : "senza integrazione"),
      cifra(P.bivalenza === null ? "nessuna" : fmt(P.bivalenza, 1), P.bivalenza === null ? "" : "°C", "temperatura di bivalenza", P.bivalenza === null ? "la macchina basta sempre, in media sul giorno" : "sotto serve l'integrazione"), cifra(fmt(P.elettrica), "kWh", "elettricità all'anno", `${fmt(pot, 1)} kW di targa a 7/35, ${fmt(P.oreBrina)} ore con brina${P.oreSenzaUr ? " (stimate senza l'umidità)" : ""}`)));
    const riga = (n, g, e) => ({ celle: [n, fmt(g), fmt(e), fmt((g * CO2_GAS + e * CO2_EL) / 1000, 1), ...(pg && pe ? [fmt(g * pg + e * pe)] : [])] });
    sezione(box, "Oggi e con la pompa di calore", [["Impianto"], ["Gas Smc", 1], ["Elettricità kWh", 1], ["CO₂ t", 1], ...(pg && pe ? [["Costo €/anno", 1]] : [])], [riga("Caldaia di oggi", gasOggi, 0), riga("Pompa di calore, integrazione a gas", gasInt, P.elettrica), ...(P.integrazione > 1 ? [riga("Pompa di calore, integrazione elettrica", 0, P.elettrica + P.integrazione)] : [])],
      `${conAcs ? "Con l'acqua calda. " : "Solo riscaldamento. "}CO₂ con i fattori ISPRA del 2024: 2,026 kg/Smc e 192,6 g per kWh consumato.${pg && pe ? "" : " Per i costi scrivi i prezzi delle tue bollette."}`);
    const T = [["Pannelli radianti", 35], ["Ventilconvettori", 45], ["Radiatori", 55], ["Radiatori ad alta temperatura", 65]].map(([n, t]) => ({ n, t, q: N.pompaCalore(caldo, a, cl, { ...p, mandata: t }) }));
    sezione(box, "Quanto conta la temperatura dell'acqua", [["Terminali"], ["Acqua °C", 1], ["SCOP", 1], ["Calore dalla pompa", 1], ["Elettricità kWh", 1]], T.map(({ n, t, q }) => ({ classe: t === man ? "totale" : "", celle: [n, fmt(t), fmt(q.scop, 2), perc(q.copertura), fmt(q.elettrica)] })), "Dopo un cappotto gli stessi radiatori scaldano con acqua meno calda: la pompa rende di più e può essere più piccola.");
    grafico(box, "Calore della pompa e integrazione", { unita: "kWh", serie: [{ nome: "pompa di calore", colore: "var(--serie-1)", valori: P.mensile.calore.map((v, i) => v + P.mensile.acs[i]) }, { nome: "integrazione", colore: "var(--serie-6)", valori: P.mensile.integrazione }] });
    // solare termico: sul tetto migliore, con le sue ombre; sui tetti piani telai a 40° verso sud
    const area = val("st-area", Math.max(2, Math.round(a.annuo / 550))), acc = val("st-accumulo", Math.round(area * 60 / 50) * 50);
    const somma = (v) => v.reduce((s, y) => s + y, 0), cand = x.b.tetti.map((t, i) => ({ t, i, s: somma(x.b.sole[`t${i}`]) })).filter((c) => c.t.area >= area * 0.8), m = cand.sort((u, w) => w.s - u.s)[0];
    let G = null, dove = "";
    if (m) {
      if (m.t.piana) { const oz = scelta(m.t.pezzi, 4).map((q) => [q.centro[0], q.centro[1], q.centro[2] + m.t.dz + 0.5]); dove = `su telai a ${fmt(val("st-inclinazione", 40))}° verso sud, ${m.t.nome}`; G = A.orizzonti(oz, A.ostacoliRelativi(), null).then((o) => N.soleOrario(cl, x.b.lat, x.b.lon, [{ id: "g", inclinazione: val("st-inclinazione", 40), azimut: 180, orizzonti: o }]).g); }
      else { dove = `${m.t.nome}, ${fmt(m.t.inclinazione)}° verso ${NOMI_SETT[SETT[Math.floor(((m.t.orientamento + 22.5) % 360) / 45)]]}`; G = Promise.resolve(x.b.sole[`t${m.i}`]); }
    }
    const posto = h("div"); box.appendChild(posto);
    return Promise.resolve(G).then((g) => {
      posto.append(h("h3", null, "Solare termico per l'acqua calda"));
      if (!g) { posto.appendChild(h("p", "aiuto", `Nessun tetto ha ${fmt(area)} m² liberi: riduci la superficie dei collettori.`)); return; }
      const col = { area, eta0: pct("st-eta0", 75), a1: val("st-a1", 3.8), a2: val("st-a2", 0.015), accumulo: acc }, S = N.solareTermico(g, a, cl, col);
      posto.appendChild(cifre(cifra(perc(S.copertura), "", "dell'acqua calda dal sole", `${kwh(S.utile)} su ${kwh(S.domanda)}`), cifra(fmt(area, 1), "m²", "di collettori", `accumulo ${fmt(acc)} litri; ${dove}`), cifra(fmt(S.resa), "kWh/m²", "resa all'anno", `${fmt(N.gasDaCalore(S.utile, eta))} Smc di gas in meno`)));
      grafico(posto, "Acqua calda: domanda e sole", { unita: "kWh", serie: [{ nome: "domanda", colore: "var(--tenue)", valori: S.mensile.domanda, contorno: true }, { nome: "dal sole", colore: "var(--serie-3)", valori: S.mensile.utile }] });
      sezione(posto, "Quanti collettori", [["m²", 1], ["Accumulo litri", 1], ["Copertura", 1], ["kWh/m² anno", 1]], [0.5, 0.75, 1, 1.5, 2].map((f) => { const y = N.solareTermico(g, a, cl, { ...col, area: area * f, accumulo: acc * f }); return { classe: f === 1 ? "totale" : "", celle: [fmt(area * f, 1), fmt(acc * f), perc(y.copertura), fmt(y.resa)] }; }), "Oltre una certa superficie il sole in più va sprecato d'estate: la resa di ogni metro quadro scende.");
      M.csv = [["mese", "calore_pompa_kWh", "integrazione_kWh", "elettricita_kWh", "acqua_calda_kWh", "solare_kWh"], ...P.mensile.calore.map((v, i) => [i + 1, v + P.mensile.acs[i], P.mensile.integrazione[i], P.mensile.elettrica[i], S.mensile.domanda[i], S.mensile.utile[i]].map((y, j) => (j ? y.toFixed(1).replace(".", ",") : y)))];
    });
  }

  // ================================================================== Ecobonus e Conto Termico
  // quantità dall'edificio, U dopo i lavori dallo spessore; l'utente scrive le spese
  const LAVORI = ["parete", "tetto", "pavimento", "finestre", "schermature", "pdc", "solare", ...(PAGINA === "ecobonus" ? ["scaldacqua", "regolazione", "altro"] : [])];
  function lavori(x) {
    const l = val("iso-lambda", 0.035), vet = SETT.reduce((s, k) => s + x.ed.superfici[k].vetrata, 0), op = SETT.reduce((s, k) => s + x.ed.superfici[k].opaca, 0), out = {}, i = {};
    const m2 = { parete: op, tetto: x.b.areaT, pavimento: x.ed.pavimento, finestre: vet, schermature: ["E", "SE", "S", "SO", "O"].reduce((s, k) => s + x.ed.superfici[k].vetrata, 0) };
    for (const k of LAVORI) {
      if (!acceso(`lav-${k}`)) continue;
      const o = { spesa: val(`spesa-${k}`, 0), m2: val(`m2-${k}`, m2[k] ?? null) };
      if (["parete", "tetto", "pavimento"].includes(k)) { const lim = zonaScelta() ? I.REGOLE.U[k][zonaScelta()] : null, minimo = lim ? Math.max(1, Math.ceil(100 * l * (1 / lim - 1 / x.inv.U[k]) - 1e-6)) : { parete: 12, tetto: 16, pavimento: 8 }[k], cm = val(`cm-${k}`, minimo); $(`cm-${k}`).placeholder = fmt(minimo); o.U = N.conIsolante(x.inv.U[k], cm, l); o.cm = cm; o.posa = $(`posa-${k}`) ? $(`posa-${k}`).value : "esterno"; const quota = m2[k] > 0 ? Math.min(1, o.m2 / m2[k]) : 0; i[k] = { cm, lambda: l, quota }; }
      if (k === "finestre") { o.U = val("u-finestre-nuove", 1.3); i.finestre = { U: o.U, g: val("g-finestre-nuove", 0.5), quota: vet > 0 ? Math.min(1, o.m2 / vet) : 0 }; }
      if (k === "schermature") i.schermo = 0.2;
      if (k === "pdc") Object.assign(o, { tipo: $("pdc-tipo").value, kw: num("pdc-potenza"), cop: num("pdc-cop"), scop: num("pdc-scop"), inverter: acceso("pdc-inverter") });
      if (k === "solare") Object.assign(o, { m2: val("m2-solare", null), qu: num("solare-qu"), uso: "acs" });
      out[k] = o;
    }
    // parti isolate solo in parte: U media pesata sulla superficie
    const y = N.applica(x.inv, x.us, i);
    for (const k of ["parete", "tetto", "pavimento"]) if (i[k] && i[k].quota < 1) { y.inv.U[k] = y.inv.U[k] * i[k].quota + x.inv.U[k] * (1 - i[k].quota); if (k === "parete") y.inv.ponti = x.inv.ponti * (1 - i[k].quota / 2); }
    if (i.finestre && i.finestre.quota < 1) { const q = i.finestre.quota; y.inv.U.finestra = y.inv.U.finestra * q + x.inv.U.finestra * (1 - q); y.inv.g = y.inv.g * q + x.inv.g * (1 - q); y.inv.infiltrazione = y.inv.infiltrazione * q + x.inv.infiltrazione * (1 - q); }
    const dopo = N.bilancio(x.ed, y.inv, y.uso, x.b.clima, x.b.sole);
    // vuoto: macchina scelta sull'edificio già isolato. targa (7/35) per i consumi; il Conto Termico conta invece la potenza nel freddo di progetto
    if (out.pdc && !(out.pdc.kw > 0)) { const dec = (v) => Math.max(1, Math.round(v * 10) / 10); out.pdc.targa = dec(N.taglia(dopo.regime, x.r.tProgetto, val("pdc-mandata", 55))); out.pdc.kw = PAGINA === "conto" ? dec(dopo.regime) : out.pdc.targa; }
    return { lavori: out, dopo };
  }
  function risparmio(x, L) {
    const R = reale(x.r, x.b.clima), k = R && R.rapporto ? R.rapporto : 1, eta = pct("rendimento", 75), cl = x.b.clima, prima = x.r.anno.riscaldamento * k, dopo = L.dopo.anno.riscaldamento * k, a = acs(cl);
    const gas0 = N.gasDaCalore(prima + a.annuo, eta); let gas = N.gasDaCalore(dopo + a.annuo, eta), el = 0, P = null, sol = 0;
    if (L.lavori.solare && L.lavori.solare.m2 > 0) { const t = x.b.tetti.map((_, i) => x.b.sole[`t${i}`]).sort((u, w) => w.reduce((s, v) => s + v, 0) - u.reduce((s, v) => s + v, 0))[0]; if (t) { sol = N.solareTermico(t, a, cl, { area: L.lavori.solare.m2, eta0: 0.75, a1: 3.8, a2: 0.015, accumulo: L.lavori.solare.m2 * 60 }).utile; gas = N.gasDaCalore(dopo + a.annuo - sol, eta); } }
    if (L.lavori.pdc) { P = N.pompaCalore(L.dopo.caldo.map((v) => v * k), null, cl, { potenza: L.lavori.pdc.targa || L.lavori.pdc.kw, cop: L.lavori.pdc.cop || 4, mandata: val("pdc-mandata", 55), tProgetto: x.r.tProgetto, brina: 0.1, acsT: 52, acs: false }); el = P.elettrica; gas = N.gasDaCalore(P.integrazione + a.annuo - sol, eta); }
    const pg = num("prezzo-gas"), pe = num("prezzo-el"), euro = pg && (!el || pe) ? (gas0 - gas) * pg - el * (pe || 0) : null;
    return { gas0, gas, el, euro, k, calore: 1 - (x.r.anno.riscaldamento ? L.dopo.anno.riscaldamento / x.r.anno.riscaldamento : 0), co2: ((gas0 - gas) * CO2_GAS - el * CO2_EL) / 1000, nota: testoReale(R) };
  }
  function tabellaControlli(box, righe, colonne) {
    sezione(box, "Lavori e requisiti", [["Lavoro"], ["Spesa €", 1], ...colonne.map((c) => [c[0], 1]), ["Controlli"]], righe.map((r) => { const d = h("div"); r.controlli.forEach((c) => d.appendChild(h("p", `controllo ${c.esito === "rispettato" ? "va" : c.esito === "non rispettato" ? "non-va" : "da-vedere"}`, `${c.esito[0].toUpperCase()}${c.esito.slice(1)}: ${c.testo}. `))); return { celle: [r.nome, fmt(r.spesa), ...colonne.map((c) => c[1](r)), d] }; }));
  }
  function economia(box, spesa, contributi, risp) {
    sezione(box, "Energia", [["Voce"], ["Oggi", 1], ["Dopo", 1]], [{ celle: ["Gas, Smc all'anno (con l'acqua calda)", fmt(risp.gas0), fmt(risp.gas)] }, ...(risp.el ? [{ celle: ["Elettricità della pompa di calore, kWh", "0", fmt(risp.el)] }] : []), { celle: ["Calore per il riscaldamento", "100 %", perc(1 - risp.calore)] }, { celle: ["CO₂ evitata, t all'anno", "", fmt(risp.co2, 1)] }], risp.nota || "Scrivi il consumo vero nel passo «Com'è fatto»: i risparmi diventano più affidabili.");
    if (risp.euro === null) { box.appendChild(h("p", "aiuto", "Per il tempo di ritorno scrivi i prezzi delle tue bollette.")); return; }
    const c = N.ritorno(spesa, risp.euro, { contributi, tasso: pct("tasso", 6) }), s = N.ritorno(spesa, risp.euro, { tasso: pct("tasso", 6) }), a = (v) => (v === null ? "oltre 20 anni" : `${fmt(v, 1)} anni`);
    sezione(box, "Conti in 20 anni", [["Voce"], ["Con l'incentivo", 1], ["Senza", 1]], [{ celle: ["Risparmio in bolletta, €/anno", fmt(risp.euro), fmt(risp.euro)] }, { celle: ["Tempo di ritorno", a(c.semplice), a(s.semplice)] }, { celle: ["Valore attuale netto, €", fmt(c.van), fmt(s.van)] }], `Prezzi costanti, tasso reale ${perc(pct("tasso", 6), 1)}, nessun costo di manutenzione. È una stima per orientarsi, non una consulenza fiscale o finanziaria.`);
  }
  const zonaScelta = () => $("zona-climatica").value || (M.dpr && M.dpr.zona) || null;
  const fonti = (l) => l.map(([t, u]) => `${t}: ${u}`);
  function calcolaEcobonus(x, box) {
    const L = lavori(x), r = I.ecobonus({ chi: $("eco-chi").value, unita: val("eco-unita", 1), abitazione: acceso("eco-abitazione"), zona: zonaScelta(), disperdente: st.geometria.superficie_disperdente, giaDetratte: val("eco-gia", 0), imposta: num("eco-imposta") ?? undefined, lavori: L.lavori });
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    box.appendChild(cifre(cifra(fmt(r.detrazione), "€", "detrazione in dieci anni", `${perc(r.aliquota)} di ${fmt(r.spesa)} €`), cifra(fmt(r.rata), "€", "all'anno, per dieci anni", r.persa > 0 ? `con la tua imposta ne usi ${fmt(r.utile)}: perdi ${fmt(r.persa)} €` : null), cifra(fmt(r.tetto), "€", "spesa massima ammessa", r.oltre > 0 ? `${fmt(r.oltre)} € restano fuori` : "non superata")));
    if (r.escluse > 0) box.appendChild(h("p", "messaggio attenzione", `${fmt(r.escluse)} € non sono contati: il lavoro non rispetta un requisito, vedi la tabella.`));
    tabellaControlli(box, r.righe, []);
    economia(box, r.totale, r.flussi, risparmio(x, L));
    testoSezione("Regole usate", [`Spese del 2027. Regole lette il ${I.REGOLE.letto} sulle fonti ufficiali.`, ...fonti(I.REGOLE.ecobonus.fonti)]);
  }
  function calcolaConto(x, box) {
    const L = lavori(x), r = I.contoTermico({ soggetto: $("ct-soggetto").value, pieno: acceso("ct-pieno"), ue: acceso("ct-ue"), zona: zonaScelta(), lavori: L.lavori });
    if (!r.righe.length) throw new Error("accendi almeno un lavoro e scrivi la spesa del preventivo");
    box.appendChild(cifre(cifra(fmt(r.totale), "€", "incentivo in tutto", r.spesa ? `${perc(r.totale / r.spesa)} della spesa` : null), cifra(r.unica ? "1" : fmt(Math.max(...r.righe.map((y) => (y.incentivo > 0 ? y.anni : 0)))), r.unica ? "rata" : "rate", "annuali", null), cifra(fmt(Math.max(0, r.spesa - r.totale)), "€", "restano a tuo carico", null)));
    tabellaControlli(box, r.righe, [["Incentivo €", (y) => fmt(y.incentivo)], ["Anni", (y) => String(y.anni)]]);
    economia(box, r.spesa, r.flussi, risparmio(x, L));
    testoSezione("Regole usate", ["DM 7/8/2025, senza il decreto correttivo firmato il 26/11/2026: con le regole nuove il risultato può cambiare.", ...fonti(I.REGOLE.conto.fonti)]);
  }

  // ================================================================== avvio
  const CALCOLI = { fabbisogno: calcolaFabbisogno, involucro: calcolaInvolucro, impianti: calcolaImpianti, ecobonus: calcolaEcobonus, conto: calcolaConto };
  async function calcola() {
    const b = $("calcola-energia"), box = $("risultati-energia"); b.disabled = true;
    try {
      const x = await base(), nuovo = h("div"); M.sezioni = []; M.csv = null;
      box.hidden = false; box.replaceChildren(nuovo);
      await CALCOLI[PAGINA](x, nuovo); fine(x); M.ris = x;
    } catch (e) { if (!/^(prima|scegli|manca|accendi)/.test(e.message)) console.warn(e); M.ris = null; M.sezioni = []; box.hidden = true; box.replaceChildren(); M.fresco = false; msg(`${e.message[0].toUpperCase()}${e.message.slice(1)}.`, true); }
    finally { b.disabled = false; if ($("csv-energia")) $("csv-energia").disabled = !M.csv; }
  }
  // collegamenti alle altre pagine di Edifici con lo stesso edificio e gli stessi dati
  function rimandi() { document.querySelectorAll("a[data-stesso-edificio]").forEach((a) => { a.href = a.getAttribute("href").split("?")[0] + location.search; }); }
  PAGINE.push({
    collega(api) {
      A = api; ({ E, $, h, fmt } = A); st = A.stato; SP = window.EUGENIO_SOLE_PAGINA;
      const sel = $("epoca"); N.EPOCHE.forEach((e) => { const o = h("option", null, e.nome); o.value = e.id; sel.appendChild(o); });
      Object.entries(N.COPERTURE).forEach(([k, c]) => { const o = h("option", null, c.nome); o.value = k; $("copertura").appendChild(o); }); $("copertura").value = "media";
      if ($("pdc-tipo")) Object.keys(PAGINA === "conto" ? I.REGOLE.conto.pdc : I.REGOLE.ecobonus.cop).forEach((t) => { const o = h("option", null, t); o.value = t; $("pdc-tipo").appendChild(o); });
      if ($("pdc-tipo")) $("pdc-tipo").value = PAGINA === "conto" ? "aria/acqua, media temperatura" : "aria/acqua";
      sel.addEventListener("change", () => { M.scritta = !!sel.value; $("nota-epoca").textContent = sel.value ? "Epoca scelta da te." : "Scegli l'epoca di costruzione."; suggerimenti(); vecchio(); });
      $("csv-anno_costruzione").addEventListener("change", () => { M.scritta = false; if (st.corpi.length) proponiEpoca(); });
      $("uso").addEventListener("change", suggerimenti);
      document.querySelectorAll("[id^=fin-]").forEach((e) => e.addEventListener("input", cambiaFacciate));
      main.addEventListener("input", (e) => { if (e.target.closest("[data-energia]")) vecchio(); });
      if ($("azzera-facciate")) $("azzera-facciate").addEventListener("click", () => { M.quote = {}; document.querySelectorAll("[id^=fin-]").forEach((e) => { e.value = e.defaultValue; }); cambiaFacciate(); });
      $("calcola-energia").addEventListener("click", calcola);
      if ($("csv-energia")) $("csv-energia").addEventListener("click", () => { if (M.csv) SP.scaricaTesto([...M.csv.map((r) => r.join(";")), "", "Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0). Stima, non un calcolo secondo norma."].join("\r\n"), `eugenio-${PAGINA}.csv`); });
      document.addEventListener("click", (e) => { if (e.target.closest("a[data-stesso-edificio]")) rimandi(); }, true);
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["vetro", "epoca"], pronto: () => st.pronto,
        leggi: () => ({ vetro: Object.entries(M.quote).map(([k, v]) => `${k}${Math.round(100 * v)}`).join("_") || null, epoca: M.scritta && $("epoca").value ? $("epoca").value : null }),
        applica: async (p) => { (p.get("vetro") || "").split("_").forEach((t) => { const m = t.match(/^([NSEO]{1,2})(\d{1,2})$/); if (m && SETT.includes(m[1])) M.quote[m[1]] = +m[2] / 100; });
          if (N.epoca(p.get("epoca"))) { $("epoca").value = p.get("epoca"); M.scritta = true; $("nota-epoca").textContent = "Epoca scelta da te."; } suggerimenti(); if (st.corpi.length) cambiaFacciate(); } });
      suggerimenti();
      window.EUGENIO_EDIFICI_PAGINA = { M, calcola, superfici, involucro, uso };
    },
    facciata,
    scelto() { M.base = null; M.ris = null; M.sezioni = []; M.csv = null; M.fresco = false; $("risultati-energia").hidden = true; msg(""); proponiEpoca(); zona(); },
    aggiorna() { suggerimenti(); tabellaFinestre(); vecchio(); },
    report(r) { if (M.sezioni.length && M.fresco) r.sezioni_edificio = M.sezioni; if (M.proposta && M.fresco) r.fonti = [...(r.fonti || []), "Epoca di costruzione: ISTAT, Censimento 2011, dati per sezione di censimento (CC BY 4.0)"]; return undefined; },
  });
})();
