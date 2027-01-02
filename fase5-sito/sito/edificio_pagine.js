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
  const M = { base: null, chiave: "", ris: null, epoca: null, proposta: null, dpr: null, giro: 0, quote: {}, schermi: {}, sezioni: [], taratura: {} };
  const num = (id) => { const e = $(id); return e ? E.numero(e.value) : null; };
  const val = (id, base) => { const v = num(id); return v === null ? base : v; };
  const pct = (id, base) => val(id, base) / 100;
  const acceso = (id) => !!($(id) && $(id).checked);
  const perc = (v, d = 0) => `${fmt(100 * v, d)} %`;
  const kwh = (v) => `${fmt(v)} kWh`;
  const msg = (t, errore = false) => A.messaggio("messaggio-energia", t, errore);

  // scrive in un campo come farebbe l'utente (indirizzo, avvisi e risultati vecchi si aggiornano da soli)
  function scrivi(id, v) { const e = $(id); if (!e) return; e.value = v === null || v === undefined ? "" : String(v); for (const t of ["input", "change"]) e.dispatchEvent(new Event(t, { bubbles: true })); }
  const scritto = (id) => num(id) !== null;
  const sceltoIn = (id) => ($(id) ? $(id).value : "");
  // ogni pagina registra qui il suo calcolo (edificio_fabbisogno.js, edificio_involucro.js, edificio_impianti.js, edificio_incentivi.js)
  const PAGINE_ENERGIA = {}, AVVISI = [];
  const registra = (nome, modulo) => { PAGINE_ENERGIA[nome] = modulo; };

  // ================================================================== dati dell'edificio
  const zonaClimatica = () => sceltoIn("zona-climatica") || (M.dpr && M.dpr.zona) || "E";
  function usoScelto() { const u = $("uso").value || (st.visura || {}).uso || (st.corpi[0] || {}).uso || "altro"; return N.USI[u] ? u : "altro"; }
  const epocaScelta = () => N.epoca($("epoca").value);
  // muri, tetto e finestre possono avere epoche diverse: l'epoca dell'edificio vale per tutto ciò che non ha la sua
  function epoche() {
    const e = epocaScelta();
    return e ? { muri: e, tetto: N.epoca(sceltoIn("epoca-tetto")) || e, finestre: N.epoca(sceltoIn("epoca-finestre")) || e } : null;
  }
  const NOTTE = { "": 0, tende: 0.05, scuri: 0.15, tapparelle: 0.2 };      // m²K/W in più con le chiusure abbassate (scelta di EuGEnio)
  const CASSONETTO_WK = 1.5;                                                // W/K per un cassonetto non isolato (circa 0,4 m²; scelta di EuGEnio)
  // edificio_ombre.js: elenco delle finestre, schermature e ombre vicine (ganci facoltativi)
  const gancio = (nome, base, ...a) => { const O = window.EUGENIO_OMBRE; return O && O[nome] ? O[nome](...a) : base; };
  function involucro() {
    const q = epoche(), u = (id, b) => val(id, b);
    if (!q) return null;
    const schermo = pct("schermo", 60), lati = Object.keys(M.schermi).length ? Object.fromEntries(SETT.map((s) => [s, M.schermi[s] ?? schermo])) : schermo;
    const inv = { U: { parete: u("u-parete", q.muri.parete), tetto: u("u-tetto", q.tetto.tetto), pavimento: u("u-pavimento", q.muri.pavimento), finestra: u("u-finestra", q.finestre.finestra) }, g: u("g-vetro", q.finestre.g),
      infiltrazione: u("infiltrazione", q.finestre.n), ponti: pct("ponti", 10), ...(scritto("ponti-wk") ? { pontiWK: num("ponti-wk") } : {}), schermo: lati, copertura: $("copertura").value || "media", massa: $("massa").value || "media", telaio: 0.75,
      notteR: NOTTE[sceltoIn("notte")] || 0, cassonettiWK: val("cassonetti", 0) * CASSONETTO_WK };
    return gancio("suInvolucro", inv, inv);
  }
  const orarioDa = (testo) => { const o = (testo || "").match(/^\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*$/); return o && +o[1] < +o[2] && +o[2] <= 24 ? [+o[1], +o[2]] : null; };
  // usi diversi nello stesso edificio: quello principale tiene i valori scritti, gli altri quelli di partenza
  function altriUsi() {
    const l = [2, 3].map((k) => ({ id: sceltoIn(`uso-${k}`), quota: pct(`uso-${k}-quota`, 0) })).filter((x) => N.USI[x.id] && x.quota > 0), tot = l.reduce((a, x) => a + x.quota, 0);
    return { lista: tot < 1 ? l : [], troppi: tot >= 1 };
  }
  function uso() {
    const u = usoScelto(), b = N.USI[u], z = zonaClimatica(), altri = altriUsi().lista, portata = val("processo-portata", 0);
    const mio = { ...b, inverno: val("t-inverno", b.inverno), attenuata: val("t-attenuata", b.attenuata), estate: val("t-estate", b.estate), rinnovo: val("rinnovo", b.rinnovo), apporti: val("apporti", b.apporti), orario: orarioDa($("orario").value) || b.orario, giorni: val("giorni-uso", b.giorni) };
    const comuni = { recupero: pct("recupero", 0), periodo: N.PERIODI[z], raffresca: sceltoIn("condizionatore") !== "no", aperture: sceltoIn("aperture") || "si",
      processo: portata > 0 ? { portata, orario: orarioDa(sceltoIn("processo-ore")) || mio.orario, giorni: mio.giorni } : null };
    const parti = altri.length ? [{ nome: u, quota: 1 - altri.reduce((a, x) => a + x.quota, 0), uso: mio }, ...altri.map((x) => ({ nome: x.id, quota: x.quota, uso: N.USI[x.id] }))] : null;
    return { ...mio, ...comuni, ...(parti ? { parti } : {}) };
  }
  // campi vuoti = valore di partenza, scritto in grigio nel campo
  function suggerimenti() {
    const Q = epoche(), e = Q && { ...Q.muri, tetto: Q.tetto.tetto, finestra: Q.finestre.finestra, g: Q.finestre.g, n: Q.finestre.n }, b = N.USI[usoScelto()], p = (id, v, d) => { const x = $(id); if (x) x.placeholder = v === null || v === undefined ? "" : EUGENIO_NUMERI.formato(v, d); };
    p("u-parete", e && e.parete, 2); p("u-tetto", e && e.tetto, 2); p("u-pavimento", e && e.pavimento, 2); p("u-finestra", e && e.finestra, 1); p("g-vetro", e && e.g, 2); p("infiltrazione", e && e.n, 2);
    p("t-inverno", b.inverno, 0); p("t-attenuata", b.attenuata, 0); p("t-estate", b.estate, 0); p("rinnovo", b.rinnovo, 1); p("apporti", b.apporti, 0);
    p("giorni-uso", b.giorni, 0);
    if ($("orario")) $("orario").placeholder = `${b.orario[0]}–${b.orario[1]}`;
    const s = st.superfici || {}, g = riscaldata();
    p("csv-superficie_netta", s.superficie_netta && s.superficie_netta.valore, 0); p("csv-piani_fuori_terra", s.piani_fuori_terra && s.piani_fuori_terra.valore, 0);
    p("volume-aria", g ? g.volume_lordo * 0.72 : null, 0); p("acs-litri", s.superficie_netta && s.superficie_netta.valore ? litriAcs() : null, 0);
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
    return { larghezza: largo("fin-larghezza", 1.2), altezza: largo("fin-altezza", 1.5), davanzale: val("fin-davanzale", 0.9), porte: Math.min(1, pct("fin-porte", 40)), passo: num("fin-passo"), quota: q ?? null, ...gancio("misure", null, s) };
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
    gancio("quote", null);                                                // i lati dell'elenco danno la loro quota di vetro
    const F = superfici(), tot = { lorda: 0, vetrata: 0, opaca: 0 }, fuoco = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.settore : null;
    const righe = SETT.filter((s) => F.settori[s].lorda > 0.5).map((s) => {
      const x = F.settori[s], i = h("input"); for (const k of Object.keys(tot)) tot[k] += x[k];
      Object.assign(i, { type: "number", min: 0, max: 90, step: 1, value: x.scritta ? Math.round(100 * M.quote[s]) : "", placeholder: fmt(100 * x.vetrata / x.lorda, 0) }); i.dataset.settore = s; i.className = "campo-stretto";
      if (M.daElenco && M.daElenco.has(s)) { i.disabled = true; i.title = "Dall'elenco delle finestre"; }
      i.setAttribute("aria-label", `Quota di vetro della facciata a ${NOMI_SETT[s]}, in percento`);
      i.addEventListener("change", () => { const v = E.numero(i.value); if (v === null) delete M.quote[s]; else M.quote[s] = Math.max(0, Math.min(90, v)) / 100; cambiaFacciate(); });
      return { celle: [NOMI_SETT[s], fmt(x.lorda), fmt(x.vetrata), fmt(x.opaca), i] };
    });
    righe.push({ classe: "totale", celle: ["totale", fmt(tot.lorda), fmt(tot.vetrata), fmt(tot.opaca), tot.lorda ? perc(tot.vetrata / tot.lorda) : "—"] });
    SP.tabella(box, [["Facciate a"], ["Lorda m²", 1], ["Vetrata m²", 1], ["Opaca m²", 1], ["Vetro %", 1]], righe, { titolo: "Superfici delle facciate" });
    if (fuoco) { const i = box.querySelector(`[data-settore="${fuoco}"]`); if (i) i.focus(); }
    $("nota-finestre").textContent = `${fmt(F.finestre)} finestre disegnate${F.finestre ? "" : ": scrivi le quote nella tabella"}. Le finestre sono ipotizzate, non rilevate: contale su una foto e correggi.` + (F.senza.length ? ` Senza finestre: ${F.senza.map((x) => `${A.nomeCorpo(x.corpo, true)} (${x.motivo})`).join(", ")}.` : "");
    M.facciate = F; gancio("aggiorna", null, F);
  }
  let tf = 0;
  function cambiaFacciate() { clearTimeout(tf); tf = setTimeout(() => { tabellaFinestre(); if (A.V3) A.V3.aggiorna(); vecchio(); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }, 80); }

  // ================================================================== calcolo di base: sole e bilancio
  // profili d'orizzonte: al più 6 punti per orientamento e 12 per i tetti (i più grandi e distribuiti)
  const scelta = (l, n) => (l.length <= n ? l : Array.from({ length: n }, (_, k) => l[Math.floor((k + 0.5) * l.length / n)]));
  async function soleBase() {
    const chiave = JSON.stringify([st.corpi.map((c) => [c.id, c.gronda, c.colmo, c.tetto, (c.falde || []).map((f) => [f.pendenza, f.orientamento]), c.ring.length, Math.round(10 * E.area(c.ring)), A.rel(c)]), st.vicini.map((c) => [c.gronda, A.rel(c)]), $("meteo").value, st.comune && st.comune.istat, st.alberiVisibili]);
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
    const parti = {}, sole = N.soleOrario(clima, lat, lon, piani, { parti }), areaT = tetti.reduce((s, t) => s + t.area, 0), n = clima.t.length, tetto = new Float32Array(n);
    tetti.forEach((t, k) => { const v = sole[`t${k}`]; for (let i = 0; i < n; i++) tetto[i] += v[i] * t.area / areaT; });
    sole.tetto = tetto;
    M.base = { sole, parti, facciate: piani.filter((p) => p.inclinazione === 90 && SETT.includes(p.id)), clima, tetti, areaT: areaT || (st.geometria || {}).superficie_tetti || 0, lat, lon, lontano: !!lont }; M.chiave = chiave;
    return M.base;
  }
  // geometria della sola parte riscaldata: senza il sottotetto freddo e i piani bassi non riscaldati
  const interpiano = () => { const s = (st.superfici || {}).piani_fuori_terra, alta = st.corpi.reduce((m, c) => Math.max(m, c.gronda || 0), 0); return s && s.valore > 0 && alta > 0 ? Math.max(2.5, Math.min(8, alta / s.valore)) : 3.5; };
  function riscaldata() {
    const g = st.geometria;
    return g ? E.involucroRiscaldato(g, { sopra: sceltoIn("sopra") || "riscaldato", pianiFreddi: val("piani-freddi", 0), interpiano: interpiano() }) : null;
  }
  // superficie netta riscaldata: quella scritta vale com'è; quella stimata perde i piani non riscaldati
  function nettaRiscaldata() {
    const s = st.superfici, n = s && s.superficie_netta ? s.superficie_netta.valore : null, piani = s && s.piani_fuori_terra ? s.piani_fuori_terra.valore : null, f = val("piani-freddi", 0);
    return n && s.superficie_netta.fonte === "stima" && piani > 0 && f > 0 ? n * Math.max(0.05, 1 - f / piani) : n;
  }
  function edificio(b) {
    const F = superfici(), g = st.geometria, R = riscaldata(), quota = pct("quota-climatizzata", 100), sopra = sceltoIn("sopra") || "riscaldato", freddo = sopra !== "riscaldato", f = val("piani-freddi", 0), piani = Math.max(1, (st.superfici.piani_fuori_terra || {}).valore || 1);
    // facciate: i piani bassi freddi tolgono la loro quota; i timpani (pareti sopra la gronda) contano solo se il sottotetto è riscaldato
    const alte = g.sopra_gronda_per_orientamento || {}, dritte = Math.max(1e-9, g.pareti_esposte - (g.pareti_sopra_gronda || 0)), k = f > 0 ? Math.max(0, 1 - f * interpiano() * (g.perimetro_esposto || 0) / dritte) : 1, sup = {};
    for (const s of SETT) { const x = F.settori[s], t = freddo ? 0 : alte[s] || 0; sup[s] = { lorda: x.lorda * k + t, vetrata: x.vetrata * k, opaca: x.opaca * k + t, scritta: x.scritta }; }
    const ed = { netta: nettaRiscaldata(), volume: val("volume-aria", R.volume_lordo * 0.72), superfici: sup, tetto: freddo ? g.superficie_pavimento_terra : b.areaT, pavimento: g.superficie_pavimento_terra, perimetro: g.perimetro_esposto,
      sopra, falde: b.areaT, volumeSottotetto: g.volume_sottotetto > 0 ? g.volume_sottotetto : g.superficie_pavimento_terra,      // tetto piano sul 3D: soffitta alta un metro
      sotto: f > 0 ? "garage" : sceltoIn("sotto") || "terreno", lambdaTerreno: +sceltoIn("terreno") || 2, interne: val("interne-m2", 0) };
    return { ...N.scala(ed, quota), F, pianiFreddi: f, quota };        // quota riscaldata: riduce insieme superficie, volume e pareti
  }
  // sporti, balconi, logge e tende: cambiano il sole sulle sole finestre (edificio_ombre.js)
  function conOmbre(b) {
    const O = window.EUGENIO_OMBRE, v = O && O.vetri ? O.vetri(b, C) : null;
    return v ? { ...b.sole, vetri: v } : b.sole;
  }
  async function base() {
    if (!st.corpi.length || !st.edificio) throw new Error("prima scegli un edificio sulla mappa e premi «Genera il 3D»");
    if (!epocaScelta()) { $("epoca").focus(); throw new Error("scegli l'epoca di costruzione: serve per le dispersioni di partenza"); }
    await zona();
    const b0 = await soleBase(), b = { ...b0, sole: conOmbre(b0) }, ed = edificio(b), inv = involucro(), us = uso();
    if (ed.quota < 1) { if (inv.pontiWK) inv.pontiWK *= ed.quota; inv.cassonettiWK *= ed.quota; }        // W/K scritti per tutto l'edificio
    if (!(ed.netta > 0)) throw new Error("manca la superficie netta");
    return { b, ed, inv, us, r: N.bilancio(ed, inv, us, b.clima, b.sole) };
  }
  // litri al giorno di partenza: superficie netta per i litri al m² di ogni uso
  function litriAcs() { const s = nettaRiscaldata() * pct("quota-climatizzata", 100), a = altriUsi().lista, q = 1 - a.reduce((k, x) => k + x.quota, 0); return s * (q * N.USI[usoScelto()].acs + a.reduce((k, x) => k + x.quota * N.USI[x.id].acs, 0)); }
  const acs = (clima) => N.acquaCalda({ litri: val("acs-litri", litriAcs()), tErogata: val("acs-temperatura", 45) }, clima);
  // consumo vero → calore utile per il riscaldamento e fattore di taratura
  function reale(r, clima) {
    const c = num("consumo-reale");
    if (!(c > 0)) return null;
    const eta = pct("rendimento", 75), termico = $("consumo-vettore").value === "gas" ? c * N.GAS_PCI : c, tot = $("consumo-vettore").value === "calore" ? c : termico * eta, a = acceso("consumo-acs") ? acs(clima).annuo : 0;
    const risc = Math.max(0, tot - a);
    return { calore: tot, acs: a, riscaldamento: risc, rapporto: r.anno.riscaldamento > 0 ? risc / r.anno.riscaldamento : null };
  }
  const testoReale = (x) => (!x || x.rapporto === null ? "" : (x.rapporto > 1.3 || x.rapporto < 0.7
    ? `Il consumo vero è ${perc(x.rapporto)} di quello stimato: la differenza è grande. Controlla epoca, trasmittanze, orari, superficie riscaldata e rendimento prima di usare i risparmi.`
    : `Il consumo vero è ${perc(x.rapporto)} di quello stimato: la differenza è sotto il 30 %. Non vuol dire che ogni dato è giusto: due errori possono compensarsi.`)
    + (sceltoIn("meteo") === "tipo" ? " Il consumo è di un anno vero, la stima è sull'anno tipo: un inverno freddo o mite sposta il confronto anche del 10–20 %; se sai l'anno, sceglilo in «Meteo»." : ""));

  // ------------------------------------------------------------------ taratura: dati cambiati per avvicinarsi al consumo vero
  // M.taratura = { id del campo: { prima, dopo } } (testi dei campi). La correzione resta scritta in tutte le pagine, nell'indirizzo e nel report.
  const TARABILI = { "t-inverno": "temperatura d'inverno", "t-attenuata": "temperatura fuori orario", orario: "ore d'uso", infiltrazione: "spifferi", rinnovo: "aria di rinnovo", "u-parete": "U pareti", "u-tetto": "U tetto", "u-pavimento": "U pavimento", "u-finestra": "U finestre", ponti: "ponti termici (%)", "ponti-wk": "ponti termici (W/K)", rendimento: "rendimento" };
  function pulisciTaratura() { for (const [id, t] of Object.entries(M.taratura)) if (!$(id) || $(id).value !== t.dopo) delete M.taratura[id]; return Object.entries(M.taratura); }   // campo ritoccato a mano: non è più taratura
  function tara(valori) {                                                 // { id: testo }
    for (const [id, v] of Object.entries(valori)) { const e = $(id); if (!e || !TARABILI[id]) continue; const gia = M.taratura[id], prima = gia && e.value === gia.dopo ? gia.prima : e.value; scrivi(id, v); M.taratura[id] = { prima, dopo: e.value }; }
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna();
  }
  function annullaTaratura() { const l = pulisciTaratura(); M.taratura = {}; l.forEach(([id, t]) => scrivi(id, t.prima)); if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }
  function testoTaratura() {
    const l = pulisciTaratura(), n = (v) => (/^[\d.]+$/.test(v) ? v.replace(".", ",") : v);
    return l.length ? `Dati corretti con la taratura sul consumo vero, non misurati: ${l.map(([id, t]) => `${TARABILI[id]} ${n(t.dopo)} (prima ${t.prima ? n(t.prima) : "il valore di partenza"})`).join("; ")}.` : null;
  }

  // ------------------------------------------------------------------ U dagli strati: la parete salvata da Trattamento aria › Verifica di Glaser
  const DOVE_U = { parete: "pareti", tetto: "tetto", pavimento: "pavimento" };
  function pareteGlaser() {
    try { const d = JSON.parse(localStorage.getItem("eugenio-glaser-parete") || "null"), U = d && Number(d.U); return U > 0.02 && U < 8 ? { nome: String(d.nome || "parete senza nome").slice(0, 80), U, tipo: DOVE_U[d.tipo] ? d.tipo : "parete", strati: (Array.isArray(d.strati) ? d.strati : []).slice(0, 20), quando: d.quando } : null; } catch { return null; }
  }
  const stratiTesto = (p) => p.strati.map((q) => { const cm = Number(q.cm) || 100 * Number(q.d); return q && q.nome ? `${String(q.nome).slice(0, 60)}${cm > 0 ? ` ${fmt(cm, cm < 1 ? 2 : 1)} cm` : ""}` : null; }).filter(Boolean).join(", ");
  function riquadroGlaser() {
    const box = $("riga-glaser"); if (!box) return;
    const p = pareteGlaser(); box.hidden = !p; if (!p) { $("nota-glaser").textContent = ""; return; }
    $("nota-glaser").textContent = `Salvata: ${p.nome}, U ${fmt(p.U, 2)} W/m²K${stratiTesto(p) ? ` (${stratiTesto(p)})` : ""}.`;
  }
  // la parete è in uso se il campo U contiene ancora il suo numero
  function pareteInUso() { const p = pareteGlaser(); return p ? Object.keys(DOVE_U).filter((k) => num(`u-${k}`) !== null && Math.abs(num(`u-${k}`) - p.U) < 0.0051 && (M.glaser === k || p.tipo === k)).map((k) => `${DOVE_U[k][0].toUpperCase()}${DOVE_U[k].slice(1)}: U dagli strati della verifica di Glaser, ${p.nome}${stratiTesto(p) ? ` (${stratiTesto(p)})` : ""}.`) : []; }

  // ------------------------------------------------------------------ avvisi: valori insoliti e dati stimati
  const LIMITI = [["u-parete", 0.1, 2.5, "trasmittanza delle pareti"], ["u-tetto", 0.1, 2.8, "trasmittanza del tetto"], ["u-pavimento", 0.1, 2.5, "trasmittanza del pavimento"], ["u-finestra", 0.7, 6, "trasmittanza delle finestre"], ["g-vetro", 0.2, 0.9, "fattore solare del vetro"],
    ["infiltrazione", 0.02, 1, "spifferi"], ["ponti", 0, 40, "ponti termici"], ["t-inverno", 16, 24, "temperatura d'inverno"], ["t-estate", 22, 29, "temperatura d'estate"], ["apporti", 1, 40, "apporti di persone, luci e apparecchi"], ["rinnovo", 0.1, 8, "aria di rinnovo"], ["rendimento", 45, 100, "rendimento dell'impianto"]];
  function avvisi(x) {
    const l = [], tetto = st.corpi.some((c) => c.colmo > c.gronda + 0.5 && c.tetto !== "piano"), f = (v, d = 1) => fmt(v, d), sup = st.superfici || {};
    for (const [id, a, b, n] of LIMITI) { const v = num(id); if (v !== null && (v < a || v > b)) l.push({ tipo: "insolito", testo: `${n[0].toUpperCase()}${n.slice(1)} ${f(v, 2)}: di solito sta fra ${f(a, a < 1 ? 2 : 0)} e ${f(b, b < 3 ? 1 : 0)}. Ricontrolla.` }); }
    const lorda = sup.superficie_lorda && sup.superficie_lorda.valore, netta = sup.superficie_netta && sup.superficie_netta.valore, k = lorda ? netta / lorda : null;
    if (k !== null && sup.superficie_netta.fonte !== "stima" && (k < 0.5 || k > 0.97)) l.push({ tipo: "insolito", testo: `La superficie netta è ${perc(k)} di quella lorda stimata dalla sagoma (${f(lorda, 0)} m²): controlla i piani, la parte scelta sulla mappa o il numero scritto.` });
    const alt = interpiano(); if (sup.piani_fuori_terra && (alt <= 2.5 || alt > 5) && !["capannone", "altro"].includes(usoScelto())) l.push({ tipo: "insolito", testo: `Con ${f(sup.piani_fuori_terra.valore, 0)} piani ogni piano sarebbe alto circa ${f(alt)} m: controlla il numero di piani.` });
    const vet = SETT.reduce((a, s) => a + x.ed.superfici[s].vetrata, 0), lor = SETT.reduce((a, s) => a + x.ed.superfici[s].lorda, 0);
    if (lor > 0 && (vet / lor > 0.6 || vet === 0)) l.push({ tipo: "insolito", testo: vet ? `Le finestre sono ${perc(vet / lor)} delle facciate: è molto.` : "Non ci sono finestre: scrivi le quote nella tabella delle facciate." });
    if (altriUsi().troppi) l.push({ tipo: "insolito", testo: "Gli altri usi coprono tutto l'edificio: non li conto. Le quote insieme devono stare sotto il 100 %." });
    if (x.ed.pianiFreddi > 0 && sup.piani_fuori_terra && x.ed.pianiFreddi >= sup.piani_fuori_terra.valore) l.push({ tipo: "insolito", testo: "I piani non riscaldati sono tutti quelli dell'edificio." });
    if (tetto && !sceltoIn("sopra")) l.push({ tipo: "scelta", testo: "Il tetto è a falde e il calcolo scalda anche il sottotetto: se sopra l'ultimo piano c'è una soffitta fredda, dillo in «Parti non riscaldate»." });
    if (x.ed.sopra !== "riscaldato" && !(st.geometria.volume_sottotetto > 0)) l.push({ tipo: "scelta", testo: "Hai scelto un sottotetto non riscaldato, ma sul 3D il tetto è piano: lo conto alto un metro. Se conosci la forma del tetto, correggila nel passo del 3D." });
    const stimati = [];
    if (M.proposta && !M.scritta) stimati.push("epoca (proposta ISTAT)"); if (sup.superficie_netta && sup.superficie_netta.fonte === "stima") stimati.push("superficie netta"); if (sup.piani_fuori_terra && sup.piani_fuori_terra.fonte === "stima") stimati.push("piani");
    const u = [["u-parete", "pareti"], ["u-tetto", "tetto"], ["u-pavimento", "pavimento"], ["u-finestra", "finestre"]].filter(([id]) => !scritto(id)).map((y) => y[1]); if (u.length) stimati.push(`trasmittanze di ${u.join(", ")}`);
    if (!SETT.some((s) => x.ed.superfici[s].scritta)) stimati.push("superficie delle finestre"); if (!scritto("volume-aria")) stimati.push("volume d'aria");
    if (stimati.length) l.push({ tipo: "stimato", testo: `Dati stimati da EuGEnio: ${stimati.join("; ")}. Quelli veri rendono il risultato più affidabile.` });
    const tar = testoTaratura(); if (tar) l.push({ tipo: "taratura", testo: tar });
    AVVISI.forEach((fn) => l.push(...(fn(x) || [])));
    return l;
  }
  function mostraAvvisi(x, box) {
    const l = avvisi(x), strani = l.filter((a) => a.tipo !== "stimato"); M.avvisi = l;
    if (strani.length) { const d = h("div", "messaggio attenzione avvisi-energia"); strani.forEach((a) => d.appendChild(h("p", null, a.testo))); box.prepend(d); }
    l.filter((a) => a.tipo === "stimato").forEach((a) => box.appendChild(h("p", "aiuto", a.testo)));
    if (l.length) testoSezione("Avvisi sui dati", l.map((a) => a.testo));
  }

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
      `Uso ${x.us.parti ? x.us.parti.map((p) => `${p.nome} ${perc(p.quota)}`).join(", ") : usoScelto()}; superficie netta ${fmt(x.ed.netta)} m²; volume d'aria ${fmt(x.ed.volume)} m³; epoca ${e.nome}${M.proposta && !M.scritta ? " (proposta dal Censimento ISTAT 2011 della sezione, non confermata)" : ""}.`,
      `Trasmittanze (W/m²K): pareti ${f(x.inv.U.parete)} (${v("u-parete")}), tetto ${f(x.inv.U.tetto)} (${v("u-tetto")}), pavimento ${f(x.inv.U.pavimento)} (${v("u-pavimento")}), finestre ${f(x.inv.U.finestra)} (${v("u-finestra")}).${epoche().tetto !== e || epoche().finestre !== e ? ` Tetto di epoca ${epoche().tetto.nome}, finestre di epoca ${epoche().finestre.nome}.` : ""} Ponti termici ${f(x.r.H.ponti, 0)} W/K (${scritto("ponti-wk") ? "scritti in W/K" : `${f(num("ponti") ?? 10, 0)} % di pareti e tetto`}).`,
      ...pareteInUso(), window.EUGENIO_PONTI && window.EUGENIO_PONTI.testo ? window.EUGENIO_PONTI.testo() : null, testoTaratura(),
      `Sopra: ${(N.SOPRA[x.ed.sopra] || N.SOPRA.riscaldato).nome}. Sotto: ${x.ed.pianiFreddi > 0 ? `${f(x.ed.pianiFreddi, 0)} piani bassi non riscaldati` : N.SOTTO[x.ed.sotto].nome}.${x.ed.interne > 0 ? ` Pareti verso vani scala e locali freddi: ${f(x.ed.interne, 0)} m².` : ""}${x.ed.quota < 1 ? ` Parte riscaldata: ${perc(x.ed.quota)}.` : ""}`,
      `Temperature: inverno ${f(x.us.inverno, 1)} °C, fuori orario ${f(x.us.attenuata, 1)} °C, estate ${f(x.us.estate, 1)} °C; orario ${x.us.orario.join("–")}, ${x.us.giorni} giorni alla settimana. Meteo: ${x.b.clima.nome}${x.b.clima.comune ? ` di ${x.b.clima.comune}` : ""}.`,
      "Bilancio termico orario di EuGEnio: è una stima e non sostituisce il calcolo con le norme UNI/TS 11300 e UNI EN ISO 52016, né una diagnosi o un attestato di prestazione energetica."]);
  }
  function fine(x, box) { const o = gancio("testi", [], x); if (o.length) testoSezione("Finestre, ombre e schermature usate nel calcolo", o); mostraAvvisi(x, box); ipotesi(x); msg(`${SP.testoMeteo(x.b.clima)}${M.proposta && !M.scritta ? " L'epoca è quella proposta dall'ISTAT: confermala o cambiala." : ""}`, !!x.b.clima.sintetico); $("risultati-energia").hidden = false; M.fresco = true; }
  function vecchio() { if (M.fresco) { M.fresco = false; msg("Hai cambiato i dati: premi di nuovo «Calcola»."); } }

  // ================================================================== avvio
  async function calcola() {
    const b = $("calcola-energia"), box = $("risultati-energia"); b.disabled = true;
    try {
      const x = await base(), nuovo = h("div"); M.sezioni = []; M.csv = null;
      box.hidden = false; box.replaceChildren(nuovo);
      await PAGINE_ENERGIA[PAGINA].calcola(x, nuovo); fine(x, nuovo); M.ris = x;
    } catch (e) { if (!/^(prima|scegli|manca|accendi)/.test(e.message)) console.warn(e); M.ris = null; M.sezioni = []; box.hidden = true; box.replaceChildren(); M.fresco = false; msg(`${e.message[0].toUpperCase()}${e.message.slice(1)}.`, true); }
    finally { b.disabled = false; if ($("csv-energia")) $("csv-energia").disabled = !M.csv; }
  }
  // collegamenti alle altre pagine di Edifici con lo stesso edificio e gli stessi dati
  function rimandi() { document.querySelectorAll("a[data-stesso-edificio]").forEach((a) => { a.href = a.getAttribute("href").split("?")[0] + location.search; }); }
  const C = window.EUGENIO_EDIFICI_COMUNE = { PAGINA, N, I, M, SETT, NOMI_SETT, CO2_GAS, CO2_EL, num, val, pct, acceso, scritto, sceltoIn, perc, kwh, msg, usoScelto, epocaScelta, epoche, involucro, uso, altriUsi, orarioDa, superfici, scelta, soleBase, edificio, scrivi, zonaClimatica, tara, annullaTaratura, testoTaratura, pulisciTaratura, pareteGlaser, ricalcola: calcola, riscaldata, nettaRiscaldata, interpiano,
    base, acs, reale, testoReale, cifra, cifre, sezione, testoSezione, grafico, avvisi, avvisa: (fn) => AVVISI.push(fn), registra, vecchio, suggerimenti, cambiaFacciate };
  PAGINE.push({
    collega(api) {
      A = api; ({ E, $, h, fmt } = A); st = A.stato; SP = window.EUGENIO_SOLE_PAGINA;
      const sel = $("epoca"); [sel, $("epoca-tetto"), $("epoca-finestre")].filter(Boolean).forEach((s) => N.EPOCHE.forEach((e) => { const o = h("option", null, e.nome); o.value = e.id; s.appendChild(o); }));
      const scelte = (id, l, senza) => { if ($(id)) Object.entries(l).forEach(([k, c]) => { if (k === senza) return; const o = h("option", null, c.nome); o.value = k; $(id).appendChild(o); }); };
      scelte("sopra", N.SOPRA); scelte("sotto", N.SOTTO, "terreno");
      for (const k of [2, 3]) if ($(`uso-${k}`)) Object.keys(N.USI).forEach((u) => { const o = h("option", null, u === "capannone" ? "capannone o palestra" : u); o.value = u; $(`uso-${k}`).appendChild(o); });
      Object.entries(N.COPERTURE).forEach(([k, c]) => { const o = h("option", null, c.nome); o.value = k; $("copertura").appendChild(o); }); $("copertura").value = "media";
      if ($("pdc-tipo")) {                                                  // una tabella sola per Ecobonus e Conto Termico; i nomi vecchi degli indirizzi salvati diventano quelli nuovi
        Object.keys(I.PDC).forEach((t) => { const o = h("option", null, t); o.value = t; $("pdc-tipo").appendChild(o); });
        Object.keys(I.ALIAS).forEach((t) => { const o = h("option", null, t); o.value = t; o.hidden = o.disabled = true; $("pdc-tipo").appendChild(o); });
        $("pdc-tipo").value = "aria/acqua, media temperatura"; $("pdc-tipo").addEventListener("change", (e) => { if (I.ALIAS[e.target.value]) e.target.value = I.ALIAS[e.target.value]; });
      }
      sel.addEventListener("change", () => { M.scritta = !!sel.value; $("nota-epoca").textContent = sel.value ? "Epoca scelta da te." : "Scegli l'epoca di costruzione."; suggerimenti(); vecchio(); });
      $("csv-anno_costruzione").addEventListener("change", () => { M.scritta = false; if (st.corpi.length) proponiEpoca(); });
      for (const id of ["uso", "epoca-tetto", "epoca-finestre", "sopra", "piani-freddi"]) if ($(id)) $(id).addEventListener("change", suggerimenti);
      document.querySelectorAll("[id^=fin-]").forEach((e) => e.addEventListener("input", cambiaFacciate));
      if ($("usa-glaser")) { riquadroGlaser(); const p = pareteGlaser(); if (p) $("glaser-dove").value = p.tipo;
        $("usa-glaser").addEventListener("click", () => { const q = pareteGlaser(), k = $("glaser-dove").value; if (!q) return riquadroGlaser(); M.glaser = k; scrivi(`u-${k}`, Math.round(1000 * q.U) / 1000); $("nota-glaser").textContent = `${q.nome}: U ${fmt(q.U, 2)} W/m²K messa nel campo «${$("glaser-dove").selectedOptions[0].textContent}».`; });
        window.addEventListener("focus", riquadroGlaser); }
      main.addEventListener("input", (e) => { if (e.target.closest("[data-energia]")) vecchio(); });
      if ($("azzera-facciate")) $("azzera-facciate").addEventListener("click", () => { M.quote = {}; gancio("lasciaElenco", null); document.querySelectorAll("[id^=fin-]").forEach((e) => { e.value = e.defaultValue; }); cambiaFacciate(); });
      $("calcola-energia").addEventListener("click", calcola);
      if ($("csv-energia")) $("csv-energia").addEventListener("click", () => { if (M.csv) SP.scaricaTesto([...M.csv.map((r) => r.join(";")), "", "Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0). Stima, non un calcolo secondo norma."].join("\r\n"), `eugenio-${PAGINA}.csv`); });
      document.addEventListener("click", (e) => { if (e.target.closest("a[data-stesso-edificio]")) rimandi(); }, true);
      if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: ["vetro", "epoca", "schermi", "taratura"], pronto: () => st.pronto,
        leggi: () => ({ taratura: pulisciTaratura().map(([id, t]) => `${id}~${t.prima}~${t.dopo}`).join("_") || null, schermi: Object.entries(M.schermi).map(([k, v]) => `${k}${Math.round(100 * v)}`).join("_") || null, vetro: Object.entries(M.quote).filter(([k]) => !(M.daElenco && M.daElenco.has(k))).map(([k, v]) => `${k}${Math.round(100 * v)}`).join("_") || null, epoca: M.scritta && $("epoca").value ? $("epoca").value : null }),
        applica: async (p) => { (p.get("taratura") || "").split("_").forEach((t) => { const m = t.match(/^([a-z-]+)~([\d.,–-]{0,12})~([\d.,–-]{1,12})$/); if (m && TARABILI[m[1]] && $(m[1]) && $(m[1]).value === m[3]) M.taratura[m[1]] = { prima: m[2], dopo: m[3] }; });
          (p.get("schermi") || "").split("_").forEach((t) => { const m = t.match(/^([NSEO]{1,2})(\d{1,3})$/); if (m && SETT.includes(m[1])) M.schermi[m[1]] = Math.min(100, +m[2]) / 100; });
          (p.get("vetro") || "").split("_").forEach((t) => { const m = t.match(/^([NSEO]{1,2})(\d{1,2})$/); if (m && SETT.includes(m[1])) M.quote[m[1]] = +m[2] / 100; });
          if (N.epoca(p.get("epoca"))) { $("epoca").value = p.get("epoca"); M.scritta = true; $("nota-epoca").textContent = "Epoca scelta da te."; } suggerimenti(); if (st.corpi.length) cambiaFacciate(); } });
      const api2 = { A, E, $, h, fmt, st, SP };
      Object.values(PAGINE_ENERGIA).forEach((m) => { if (m.collega) m.collega(api2); });
      for (const m of [window.EUGENIO_OMBRE, window.EUGENIO_PONTI]) if (m && m.collega) m.collega(api2, C);
      suggerimenti();
      window.EUGENIO_EDIFICI_PAGINA = { M, calcola, superfici, involucro, uso };
    },
    facciata,
    scelto() { M.base = null; M.ris = null; M.sezioni = []; M.csv = null; M.fresco = false; $("risultati-energia").hidden = true; msg(""); proponiEpoca(); zona(); },
    aggiorna() { suggerimenti(); tabellaFinestre(); vecchio(); },
    report(r) { if (M.sezioni.length && M.fresco) r.sezioni_edificio = M.sezioni; if (M.proposta && M.fresco) r.fonti = [...(r.fonti || []), "Epoca di costruzione: ISTAT, Censimento 2011, dati per sezione di censimento (CC BY 4.0)"]; return undefined; },
  });
})();
