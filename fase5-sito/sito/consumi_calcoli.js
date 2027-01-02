"use strict";
// Consumi veri dell'edificio (02/01/2027): combustibili e unità, letture con le date, stagioni, anno intero da mesi sparsi, potenza del
// generatore dalla firma, fiducia nella firma, confronto con i riferimenti, usi elettrici, classifica delle sedi. Solo calcoli, senza DOM:
// li usano edificio_consumi.js, edificio_firma.js, edificio3d.js e le prove con node. Usa firma_energetica.js ed edificio_energia.js.
(function (radice) {
  const modulo = (nome, file) => radice[nome] || (typeof require === "function" ? require(file) : null);
  const F = () => modulo("EUGENIO_FIRMA", "./firma_energetica.js"), N = () => modulo("EUGENIO_ENERGIA", "./edificio_energia.js");
  const ORA = 3600000, GIORNO = 24 * ORA, fin = (x) => typeof x === "number" && Number.isFinite(x);
  const somma = (l, f) => l.reduce((s, x) => s + f(x), 0);

  // ------------------------------------------------------------------ combustibili e unità
  const FONTI = {
    gas: { breve: "ISPRA 2026", nome: "ISPRA, Rapporto 430/2026, Tabella 1.4 (gas naturale: 8.190 kcal/m³)", url: "https://www.isprambiente.gov.it/it/pubblicazioni/rapporti/settore-elettrico-emissioni-di-co2-e-altri-impatti-edizione-2026" },
    ispra: { breve: "ISPRA 2023", nome: "Tabella dei parametri standard nazionali, inventario UNFCCC (ISPRA 2023, medie 2020–2022)", url: "https://dufercoenergia.com/wp-content/uploads/2025/06/Tabella_coefficienti_standard_nazionali_2020-2022_v1-8.pdf" },
    dlgs: { breve: "D.Lgs. 115/2008", nome: "D.Lgs. 115/2008, Allegato I, sostituito dall'art. 20 del D.Lgs. 73/2020", url: "https://www.gazzettaufficiale.it/eli/gu/2020/07/14/175/sg/pdf" },
    densita: { breve: "Demanio–FIRE", nome: "Agenzia del Demanio, scheda di conversione con i coefficienti FIRE (densità)", url: "https://www.agenziademanio.it/export/sites/demanio/download/documentigare_2022_4bis/221230_SP_Scheda-Conversione.pdf" } };
  // pci: kWh per unità di riferimento (Smc per il gas, kg per gli altri), potere calorifico inferiore; kgL e kgM3: densità di liquido e vapore;
  // co2: kg per unità di riferimento (biomasse: zero per convenzione dell'inventario)
  const COMBUSTIBILI = {
    gas: { nome: "gas naturale", rif: "Smc", pci: 9.525, co2: 2.026, fonte: "gas" },
    gpl: { nome: "GPL", rif: "kg", pci: 45.858 / 3.6, kgL: 0.56, kgM3: 2.3, co2: 3.026, fonte: "ispra", densita: true },
    gasolio: { nome: "gasolio", rif: "kg", pci: 42.873 / 3.6, kgL: 0.84, co2: 3.169, fonte: "ispra", densita: true },
    olio: { nome: "olio combustibile", rif: "kg", pci: 41.069 / 3.6, co2: 3.143, fonte: "ispra" },
    pellet: { nome: "pellet", rif: "kg", pci: 4.667, co2: 0, fonte: "dlgs" },
    legna: { nome: "legna (umidità 25 %)", rif: "kg", pci: 3.833, co2: 0, fonte: "dlgs" },
    calore: { nome: "calore o teleriscaldamento", rif: "kWh", pci: 1 },
    elettricita: { nome: "elettricità", rif: "kWh", pci: 1, co2: 0.1926 } };
  const NMC = 1.055;                                      // 1 Nmc = 1,055 Smc (stessa scheda del Demanio)
  const UNITA = [                                         // tipo: energia (kWh), m3, nm3, l, kg; k: quante unità base
    [/^kwh(t|e|el|th)?$/, "energia", 1, "kWh"], [/^mwh(t|e|el|th)?$/, "energia", 1000, "MWh"], [/^gwh$/, "energia", 1e6, "GWh"], [/^wh$/, "energia", 0.001, "Wh"],
    [/^gj$/, "energia", 1000 / 3.6, "GJ"], [/^mj$/, "energia", 1 / 3.6, "MJ"], [/^tj$/, "energia", 1e6 / 3.6, "TJ"], [/^gcal$/, "energia", 1163, "Gcal"], [/^mcal$/, "energia", 1.163, "Mcal"], [/^kcal$/, "energia", 0.001163, "kcal"], [/^tep$/, "energia", 11628, "tep"],
    [/^(smc|sm3|stm3|stdm3|standardm3)$/, "m3", 1, "Smc"], [/^(mc|m3|metricubi|metrocubo)$/, "m3", 1, "mc"], [/^(ksmc|1000smc)$/, "m3", 1000, "1.000 Smc"], [/^(nmc|nm3)$/, "nm3", 1, "Nmc"],
    [/^(l|lt|litri|litro)$/, "l", 1, "litri"], [/^(hl|ettolitri)$/, "l", 100, "hl"], [/^(kg|chili|chilogrammi)$/, "kg", 1, "kg"], [/^(q|ql|qli|quintali|quintale)$/, "kg", 100, "quintali"], [/^(t|ton|tonn|tonnellate|tonnellata)$/, "kg", 1000, "t"]];
  function unita(testo) {
    const t = String(testo ?? "").trim().toLowerCase().replace(/³/g, "3").replace(/[\s._^-]/g, "").replace(/\/(anno|mese|a)$/, ""), u = UNITA.find((x) => x[0].test(t));
    return u ? { tipo: u[1], k: u[2], nome: u[3] } : null;
  }
  // kWh (sul potere calorifico inferiore) di v unità di un combustibile. Senza combustibile i metri cubi sono gas; litri e chili non bastano.
  // pci: { gpl: 12,7, … } scritti dall'utente. → { kwh, errore }
  function inKwh(v, testo, combustibile, pci = {}) {
    const u = unita(testo), no = (errore) => ({ kwh: null, errore });
    if (!fin(v)) return no("manca il consumo");
    if (!String(testo ?? "").trim()) return no("manca l'unità di misura");
    if (!u) return no(`unità «${String(testo).slice(0, 20)}» non riconosciuta`);
    if (u.tipo === "energia") return { kwh: v * u.k, errore: null };
    const id = combustibile || (u.tipo === "m3" || u.tipo === "nm3" ? "gas" : null), c = COMBUSTIBILI[id];
    if (!c) return no(`per i ${u.nome} serve il combustibile`);
    if (c.rif === "kWh") return no(`«${u.nome}» non è un'unità di ${c.nome}`);
    const p = fin(pci[id]) && pci[id] > 0 ? pci[id] : c.pci, q = v * u.k;
    if (c.rif === "Smc") return u.tipo === "m3" ? { kwh: q * p, errore: null } : u.tipo === "nm3" ? { kwh: q * NMC * p, errore: null } : no(`il gas naturale si misura in Smc, non in ${u.nome}`);
    const kg = u.tipo === "kg" ? q : u.tipo === "l" && c.kgL ? q * c.kgL : u.tipo === "m3" && c.kgM3 ? q * c.kgM3 : null;
    return kg === null ? no(`${c.nome}: i ${u.nome} non si possono convertire, usa i kg`) : { kwh: kg * p, errore: null };
  }
  function qualeCombustibile(testo) {
    const t = String(testo || "").toLowerCase();
    return /gpl|propano|butano/.test(t) ? "gpl" : /gasolio|diesel/.test(t) ? "gasolio" : /olio/.test(t) ? "olio" : /pellet/.test(t) ? "pellet" : /legn|cippat/.test(t) ? "legna" : /telerisc|calore|termic|tlr/.test(t) ? "calore" : /elettr|pompa|pdc/.test(t) ? "elettricita" : /gas|metano/.test(t) ? "gas" : null;
  }

  // ------------------------------------------------------------------ letture con le date
  // «4.170» in una bolletta è quattromila: con tre cifre dopo il punto sono migliaia, tranne che in MWh e GJ (migliaia = false)
  const numeroIt = (s, migliaia = true) => {
    let t = String(s ?? "").replace(/\s/g, ""); if (t.includes(",")) t = t.replace(/\./g, "").replace(",", "."); else if (migliaia && /^[1-9]\d{0,2}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    return /^\d+(\.\d+)?$/.test(t) ? +t : null; };
  function data(s) {                                       // → giorno civile (numero di giorni dal 1970) o null
    const t = String(s || "").trim(), a = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t), b = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})$/.exec(t), x = a ? [+a[1], +a[2], +a[3]] : b ? [+b[3] + (b[3].length === 2 ? 2000 : 0), +b[2], +b[1]] : null;
    if (!x) return null; const ms = Date.UTC(x[0], x[1] - 1, x[2]), d = new Date(ms); return d.getUTCMonth() === x[1] - 1 && d.getUTCDate() === x[2] ? ms / GIORNO : null;
  }
  // «dal;al;consumo», oppure «data;lettura» del contatore (progressive). Nei periodi il giorno «al» è compreso; se invece un periodo comincia
  // nel giorno in cui finisce un altro, le date sono quelle delle letture e quel giorno si conta una volta sola.
  // → { periodi: [{ d0, d1 (escluso), consumo }], errori: [testi], contatore, letture }
  function leggiLetture(testo, migliaia = true) {
    const righe = String(testo || "").split(/\r?\n/).map((r) => r.trim()).filter((r) => r && !r.startsWith("#") && /\d/.test(r)), errori = [], tre = [], due = [];
    righe.forEach((r) => {
      const c = r.split(/[;\t]/).map((x) => x.trim()).filter((x) => x !== ""), a = data(c[0]), b = data(c[1]);
      if (c.length >= 3 && a !== null && b !== null) { const v = numeroIt(c[2], migliaia); if (v === null) errori.push(`«${r}»: consumo non leggibile`); else if (b < a) errori.push(`«${r}»: la fine viene prima dell'inizio`); else tre.push([a, b, v]); }
      else if (c.length === 2 && a !== null) { const v = numeroIt(c[1], migliaia); if (v === null) errori.push(`«${r}»: lettura non leggibile`); else due.push([a, v]); }
      else errori.push(`«${r.slice(0, 60)}»: serve «dal;al;consumo» oppure «data;lettura»`);
    });
    if (tre.length && due.length) { errori.push("Ci sono sia periodi sia letture del contatore: uso i periodi"); due.length = 0; }
    let periodi;
    if (due.length) {
      due.sort((x, y) => x[0] - y[0]); periodi = [];
      for (let i = 1; i < due.length; i++) { const [a, x] = due[i - 1], [b, y] = due[i]; if (b === a) errori.push("due letture nello stesso giorno: conto la prima"); else if (y < x) errori.push(`la lettura ${i + 1} è più bassa della precedente: contatore cambiato? Quel periodo resta fuori`); else periodi.push({ d0: a, d1: b, consumo: y - x }); }
      if (due.length === 1) errori.push("serve almeno una seconda lettura");
    } else {
      tre.sort((x, y) => x[0] - y[0]); const inizi = new Set(tre.map((x) => x[0])), chiuse = tre.some((x) => x[1] > x[0] && inizi.has(x[1]));
      periodi = tre.map(([a, b, v]) => ({ d0: a, d1: chiuse ? Math.max(a + 1, b) : b + 1, consumo: v }));
    }
    const buoni = []; for (const p of periodi) { if (buoni.length && p.d0 < buoni[buoni.length - 1].d1) errori.push("due periodi si sovrappongono: conto il primo"); else buoni.push(p); }
    return { periodi: buoni, errori, contatore: due.length > 0, letture: due.length };
  }
  const inizioGiorno = (d) => { const x = new Date(d * GIORNO); return F().daCivile(x.getUTCFullYear(), x.getUTCMonth() + 1, x.getUTCDate(), 0); };
  // punti della firma da periodi di durata qualsiasi: potenza media, temperatura media sulle stesse ore, peso uguale alla durata
  function puntiPeriodi(periodi, m, { copertura = 0.9 } = {}) {
    const punti = []; let scartati = 0, k = 0, prima = null;
    for (const p of periodi) {
      const da = inizioGiorno(p.d0), a = inizioGiorno(p.d1), attese = Math.round((a - da) / ORA); let S = 0, c = 0;
      for (let h = 0, j = Math.round((da - m.inizio) / ORA); h < attese; h++, j++) if (j >= 0 && j < m.t.length && m.t[j] !== null && fin(m.t[j])) { S += m.t[j]; c++; }
      k += prima !== null && p.d0 - prima > 1 ? 2 : 1; prima = p.d1;
      if (c < copertura * attese) { scartati++; continue; }
      punti.push({ k, g: 0, da, a, ore: attese, attese, e: p.consumo, t: S / c, y: p.consumo / attese, d0: p.d0, d1: p.d1 });
    }
    const medio = punti.length ? somma(punti, (p) => p.ore) / punti.length : 1; punti.forEach((p) => { p.w = p.ore / medio; });
    return { punti, scartati };
  }

  // ------------------------------------------------------------------ gradi giorno del periodo
  // medie dei giorni civili da una serie oraria { inizio (ms), t }: servono almeno 18 ore
  function giornaliere(m) {
    const f = F(), n = m.t.length, primo = f.giornoLocale(m.inizio), ultimo = f.giornoLocale(m.inizio + (n - 1) * ORA), S = new Float64Array(ultimo - primo + 1), c = new Uint8Array(S.length);
    for (let i = 0; i < n; i++) { const v = m.t[i]; if (v === null || !fin(v)) continue; const d = f.giornoLocale(m.inizio + i * ORA) - primo; S[d] += v; c[d]++; }
    return { primo, t: Float64Array.from(S, (s, i) => (c[i] >= 18 ? s / c[i] : NaN)) };
  }
  const gma = (d) => { const x = new Date(d * GIORNO); return (x.getUTCMonth() + 1) * 100 + x.getUTCDate(); };
  // stagione: [[mese, giorno], [mese, giorno]] di accensione, null = tutto l'anno
  const nella = (d, s) => { if (!s) return true; const g = gma(d), a = s[0][0] * 100 + s[0][1], b = s[1][0] * 100 + s[1][1]; return a <= b ? g >= a && g <= b : g >= a || g <= b; };
  const ggDi = (D, d, s) => { const t = D.t[d - D.primo]; return nella(d, s) ? (t === undefined || !fin(t) ? NaN : Math.max(0, 20 - t)) : 0; };
  function gradiGiorno(D, d0, d1, s = null) {
    let gg = 0, mancano = 0; for (let d = d0; d < d1; d++) { const x = ggDi(D, d, s); if (fin(x)) gg += x; else mancano++; }
    return { gg, giorni: d1 - d0, mancano };
  }
  // clima medio: gradi giorno di ogni giorno del calendario, media degli ultimi `anni` anni della serie
  function climaMedio(D, s = null, anni = 10) {
    const S = new Map(), fine = D.primo + D.t.length; for (let d = Math.max(D.primo, fine - Math.round(365.25 * anni)); d < fine; d++) { const x = ggDi(D, d, s); if (!fin(x)) continue; const k = gma(d), y = S.get(k) || [0, 0]; y[0] += x; y[1]++; S.set(k, y); }
    const giorno = (d) => { const y = S.get(gma(d)) || S.get(228); return y ? y[0] / y[1] : NaN; };
    return { giorno, anno: somma([...S].filter(([k]) => k !== 229), ([, y]) => y[0] / y[1]), anni: Math.min(anni, D.t.length / 365.25), completo: S.size >= 365 };
  }

  // ------------------------------------------------------------------ stagioni, a cavallo dell'anno
  const stagioneDi = (d) => { const x = new Date(d * GIORNO); return x.getUTCFullYear() - (x.getUTCMonth() < 6 ? 1 : 0); };         // dal 1° luglio al 30 giugno
  // periodi: [{ d0, d1, consumo }]; base: consumo al giorno che non dipende dal clima (null = da trovare nei periodi senza freddo, o zero)
  // → { base, origine: "scritta" | "estate" | "firma" | "zero", righe: [{ anno, nome, giorni, consumo, gg, ggMedi, normalizzato, annuo, coperta }], media, scarto }
  function stagioni(periodi, D, { base = null, baseFirma = null, accensione = null, clima = null } = {}) {
    const C = clima || climaMedio(D, accensione), per = periodi.map((p) => ({ ...p, ...gradiGiorno(D, p.d0, p.d1, accensione) })).filter((p) => p.mancano <= 0.1 * p.giorni);
    if (!per.length) return null;
    let b = base, origine = "scritta";
    if (!fin(b)) {
      const e = per.filter((p) => p.gg / p.giorni < 0.5), g = somma(e, (p) => p.giorni);
      if (g >= 20) { b = somma(e, (p) => p.consumo) / g; origine = "estate"; } else if (fin(baseFirma) && baseFirma > 0) { b = baseFirma; origine = "firma"; } else { b = 0; origine = "zero"; }
    }
    const R = new Map();
    for (const p of per) {
      const fisso = Math.min(b, p.consumo / p.giorni), resto = p.consumo - fisso * p.giorni;
      for (let d = p.d0; d < p.d1; d++) {
        const k = stagioneDi(d), r = R.get(k) || { anno: k, giorni: 0, fisso: 0, clima: 0, gg: 0, ggMedi: 0 }, x = ggDi(D, d, accensione), m = C.giorno(d);
        r.giorni++; r.fisso += fisso; r.clima += p.gg > 0 ? resto * (fin(x) ? x : 0) / p.gg : resto / p.giorni; r.gg += fin(x) ? x : 0; r.ggMedi += fin(m) ? m : 0; R.set(k, r);
      }
    }
    const righe = [...R.values()].sort((x, y) => x.anno - y.anno).map((r) => {
      const quota = C.anno > 0 ? r.ggMedi / C.anno : 0, coperta = quota >= 0.9, k = r.gg > 0 ? r.ggMedi / r.gg : null;
      return { anno: r.anno, nome: `${r.anno}/${String((r.anno + 1) % 100).padStart(2, "0")}`, giorni: r.giorni, consumo: r.fisso + r.clima, gg: r.gg, ggMedi: r.ggMedi, quota, coperta,
        normalizzato: k === null ? null : r.fisso + r.clima * k, annuo: coperta && r.gg > 0 ? b * 365 + r.clima * C.anno / r.gg : null };
    });
    const v = righe.filter((r) => r.annuo !== null).map((r) => r.annuo), media = v.length ? v.reduce((x, y) => x + y, 0) / v.length : null;
    return { base: b, origine, righe, media, scarto: v.length > 1 ? (Math.max(...v) - Math.min(...v)) / media : null, clima: C, scartati: periodi.length - per.length };
  }

  // ------------------------------------------------------------------ anno intero da mesi sparsi (firma contro i gradi giorno)
  // mesi: [{ mese: "2025-01", consumo, gg }]; f: { base, pendenza, r2 }; ggMedi: 12 gradi giorno medi, gennaio per primo (null se non ci sono)
  // → { valore, modo: "completo" | "stima" | "manca", mancanti: [1…12], perche }
  function annoDaMesi(mesi, f, ggMedi) {
    const per = Array.from({ length: 12 }, () => []); for (const m of mesi) { const k = +m.mese.slice(5, 7) - 1; if (per[k] && fin(m.consumo)) per[k].push(m.consumo); }
    const mancanti = per.flatMap((v, i) => (v.length ? [] : [i + 1])), visti = somma(per, (v) => (v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0));
    if (!mancanti.length) return { valore: visti, modo: "completo", mancanti, perche: "" };
    const no = (perche) => ({ valore: null, modo: "manca", mancanti, perche }), gg = mesi.map((m) => m.gg).filter(fin);
    if (!f || !(f.pendenza > 0) || f.r2 < 0.5) return no("i consumi seguono troppo poco i gradi giorno");
    if (!ggMedi || ggMedi.some((x) => !fin(x))) return no("non ho i gradi giorno dei mesi che mancano");
    if (Math.min(...gg) > Math.max(...gg) / 3) return no("serve almeno un mese mite, con meno di un terzo dei gradi giorno del mese più freddo");
    return { valore: visti + somma(mancanti, (m) => Math.max(0, f.base + f.pendenza * ggMedi[m - 1])), modo: "stima", mancanti, perche: "" };
  }

  // ------------------------------------------------------------------ potenza del generatore dalla firma
  // P: firma di adatta(); tp: temperatura di progetto; kwh: kWh per unità di consumo; eta: rendimento del generatore (o COP in quel giorno)
  // ore: ore di accensione al giorno; margine: 0,1 = 10 % → { motivo } oppure kW { continua, errore, accesa, scelta } al generatore
  function potenza(P, { tp, kwh = 1, eta = 0.9, ore = 24, margine = 0.1, freddo = null } = {}) {
    if (!P) return { motivo: "manca la firma" };
    if (!fin(tp)) return { motivo: "manca la temperatura di progetto" };
    if (P.sh === null || P.th === null) return { motivo: P.modello === "retta" ? "la firma è una retta sola: non si vede da che temperatura parte il riscaldamento. Scegli il modello «due tratti: riscaldamento» o scrivi la temperatura in «Altre scelte»" : "nella firma non si vede il riscaldamento" };
    if (tp >= P.th) return { motivo: "la temperatura di progetto è più alta di quella da cui parte il riscaldamento" };
    const k = kwh * eta, q = P.sh * (P.th - tp) * k, der = P.nomi.map((x) => (x === "sh" ? P.th - tp : x === "th" ? P.sh : 0)); let V = null;
    if (P.cov) { V = 0; der.forEach((a, i) => der.forEach((b, j) => { V += a * b * P.cov[i][j]; })); }
    const errore = V === null ? null : P.t95 * Math.sqrt(Math.max(0, V)) * k, h = Math.min(24, Math.max(1, ore));
    return { motivo: null, continua: q, errore, accesa: q * 24 / h, erroreAccesa: errore === null ? null : errore * 24 / h, scelta: q * 24 / h * (1 + margine), ore: h, margine, tp, oltre: freddo !== null && freddo > tp ? freddo - tp : 0 };
  }
  // potenza installata contro quella scelta: le soglie sono di EuGEnio
  function confrontoInstallata(installata, x) {
    if (!(installata > 0) || !x || x.motivo) return null; const r = installata / x.scelta;
    return { rapporto: r, esito: installata < x.accesa ? "piccola" : r <= 1.5 ? "giusta" : r <= 2.5 ? "abbondante" : "grande" };
  }

  // ------------------------------------------------------------------ quanto fidarsi della firma (soglie scelte da EuGEnio)
  const PUNTI_MINIMI = { ora: [500, 2000], giorno: [60, 180], settimana: [20, 40], mese: [9, 12] };
  // → { livello: "buona" | "discreta" | "scarsa", voci: [{ id, valore, esito: 2 | 1 | 0 }] }
  function fiducia(P, punti, { periodo = "mese", lontani = 0 } = {}) {
    if (!P) return null;
    const voto = (x, a, b) => (x <= a ? 2 : x <= b ? 1 : 0), T = punti.map((p) => p.t), [m1, m2] = PUNTI_MINIMI[periodo], voci = [], V = (id, valore, esito) => voci.push({ id, valore, esito });
    V("punti", P.n, P.n >= m2 ? 2 : P.n >= m1 ? 1 : 0);
    V("r2", P.r2, P.r2 >= 0.8 ? 2 : P.r2 >= 0.5 ? 1 : 0);
    if (P.cv !== null) V("cv", P.cv, voto(P.cv, 0.15, 0.35));
    for (const [id, s, ic] of [["sh", P.sh, P.ic.sh], ["sc", P.sc, P.ic.sc], ["s", P.s, P.ic.s]]) if (s !== null && s !== undefined) V(id, ic === null || ic === undefined ? null : Math.abs(ic / s), ic === null || ic === undefined ? 0 : voto(Math.abs(ic / s), 0.15, 0.4));
    const campo = Math.max(...T) - Math.min(...T); V("campo", campo, campo >= 15 ? 2 : campo >= 8 ? 1 : 0);
    V("lontani", lontani, voto(lontani / Math.max(1, punti.length), 0.03, 0.1));
    if (P.rho > 0 && periodo !== "ora") V("rho", P.rho, voto(P.rho, 0.3, 0.6));
    const rossi = voci.filter((v) => v.esito === 0).length, gialli = voci.filter((v) => v.esito === 1).length;
    return { livello: rossi ? (rossi > 1 || voci.some((v) => v.esito === 0 && ["punti", "r2", "sh", "s", "sc"].includes(v.id)) ? "scarsa" : "discreta") : gialli > 1 ? "discreta" : "buona", voci };
  }

  // ------------------------------------------------------------------ il mio consumo è normale?
  // Riferimenti misurati, kWh/m² all'anno. Scuole: indagine CRESME per ENEA sui consumi 2011–2012 (media e intervallo al 95 %). Uffici: questionari
  // ENEA–Sapienza, rapporto del 2009, circa 200 edifici; il termico è il gas consumato per 9,59 kWh/m³. La zona A delle scuole non c'è.
  const RIFERIMENTI = {
    scuola: { termico: { B: [71.3, 27, 116], C: [55.0, 48, 62], D: [84.4, 64, 105], E: [102.5, 96, 109], F: [94.4, 77, 112] }, elettrico: { tutte: [16.7, 15.9, 17.5] }, anni: "2011–2012",
      fonte: "ENEA–CRESME, Report RdS/PAR2013/126, Tabelle 7 e 11", url: "https://www2.enea.it/it/Ricerca_sviluppo/documenti/ricerca-di-sistema-elettrico/edifici-pa/2013/rds-par2013-126.pdf" },
    uffici: { termico: { A: [2.9], B: [28.8], C: [57.6], D: [86.4], E: [104.6], F: [221.8] }, elettrico: { A: [155], B: [156], C: [139], D: [125], E: [90], F: [52] }, anni: "rapporto del 2009, circa 200 edifici",
      fonte: "ENEA, Report RSE/2009/121, Tabelle 4.1 e 5.1", url: "https://www2.enea.it/it/Ricerca_sviluppo/documenti/ricerca-di-sistema-elettrico/governance/rse121.pdf" } };
  function riferimento(uso, zona, tipo) {
    const R = RIFERIMENTI[uso], t = R && R[tipo], v = t && (t[zona] || t.tutte); return v ? { media: v[0], da: v[1] ?? null, a: v[2] ?? null, fonte: R.fonte, url: R.url, anni: R.anni } : null;
  }
  // Edificio semplificato, quando non c'è quello della mappa. lati: pareti che guardano fuori su quattro; orientamento medio fra i quattro lati
  const FORME = { isolato: { nome: "isolato, 4 lati liberi", lati: 4, tetto: 1, pavimento: 1 }, schiera: { nome: "a schiera, 2 lati liberi", lati: 2, tetto: 1, pavimento: 1 },
    intermedio: { nome: "alloggio fra altri piani", lati: 2, tetto: 0, pavimento: 0 }, ultimo: { nome: "alloggio all'ultimo piano", lati: 2, tetto: 1, pavimento: 0 }, terra: { nome: "alloggio al piano terra", lati: 2, tetto: 0, pavimento: 1 } };
  const ALTEZZA = 3, NETTA = 0.82, VETRO = 1 / 8;          // m da piano a piano; netta su lorda come nel resto del sito; finestre: un ottavo del pavimento
  function edificioSemplice(netta, forma = "isolato", piani = 1) {
    const f = FORME[forma] || FORME.isolato, p = f.tetto && f.pavimento ? Math.max(1, Math.round(piani || 1)) : 1, pianta = netta / NETTA / p, lato = Math.sqrt(pianta), pareti = f.lati * lato * ALTEZZA * p, vetro = Math.min(0.6 * pareti, netta * VETRO), sup = {};
    for (const s of N().SETTORI) { const q = s.length === 1 ? 0.25 : 0; sup[s] = { lorda: pareti * q, vetrata: vetro * q, opaca: (pareti - vetro) * q }; }
    return { netta, volume: netta * 2.7, superfici: sup, tetto: f.tetto * pianta, pavimento: f.pavimento * pianta, ...(f.pavimento ? { perimetro: f.lati * lato } : {}) };
  }
  // stima di EuGEnio con i valori dell'epoca: calore utile dell'anno di clima dato, acqua calda e potenza a regime
  function stimaEpoca({ ed, epoca, uso, zona, clima, lat, lon }) {
    const M = N(), e = M.epoca(epoca), u = M.USI[uso] || M.USI.altro; if (!e || !ed || !(ed.netta > 0)) return null;
    const inv = { U: { parete: e.parete, tetto: e.tetto, pavimento: e.pavimento, finestra: e.finestra }, g: e.g, infiltrazione: e.n, ponti: 0.1, schermo: 0.6, copertura: "media", massa: "media", telaio: 0.75 }, periodo = M.PERIODI[zona] === undefined ? M.PERIODI.E : M.PERIODI[zona];
    const piani = M.SETTORI.filter((s) => ed.superfici[s].lorda > 0.5).map((s) => ({ id: s, inclinazione: 90, azimut: 45 * M.SETTORI.indexOf(s), orizzonti: [] })); if (ed.tetto > 0) piani.push({ id: "tetto", inclinazione: 0, azimut: 180, orizzonti: [] });
    const r = M.bilancio(ed, inv, { ...u, periodo, recupero: 0, raffresca: false }, clima, M.soleOrario(clima, lat, lon, piani)), D = giornaliere({ inizio: Date.parse(clima.inizio), t: clima.t });
    const gg = gradiGiorno(D, D.primo, D.primo + D.t.length, periodo).gg;
    return { calore: r.anno.riscaldamento, acqua: M.acquaCalda({ litri: ed.netta * u.acs, tErogata: 45 }, clima).annuo, gg, perGG: gg > 0 ? r.anno.riscaldamento / gg : null, regime: r.regime, tProgetto: r.tProgetto, periodo, netta: ed.netta };
  }
  // consumo atteso negli stessi giorni (kWh di combustibile): calore in proporzione ai gradi giorno, acqua calda in proporzione ai giorni
  const atteso = (S, { gg, giorni, eta = 0.75, conAcqua = true }) => (S.perGG * gg + (conAcqua ? S.acqua * giorni / 365 : 0)) / Math.max(0.1, eta);
  const FASCIA = 0.3;                                      // scarto entro cui il consumo è «in linea» con la stima (scelta di EuGEnio)
  const giudizio = (vero, stima, fascia = FASCIA) => { const r = vero / stima; return { rapporto: r, esito: r > 1 + fascia ? "alto" : r < 1 - fascia ? "basso" : "linea" }; };

  // ------------------------------------------------------------------ usi elettrici
  // righe: [{ nome, w, ore, giorni, quanti }]; bolletta: kWh all'anno → kWh per riga, somma, resto non spiegato
  function usiElettrici(righe, bolletta = null) {
    const l = righe.map((r) => { const v = [r.w, r.ore, r.giorni, r.quanti ?? 1], ok = v.every((x) => fin(x) && x >= 0) && r.ore <= 24 && r.giorni <= 366; return { ...r, quanti: r.quanti ?? 1, kwh: ok ? r.w * r.ore * r.giorni * (r.quanti ?? 1) / 1000 : null }; });
    const tot = somma(l, (r) => r.kwh || 0), c = bolletta > 0 ? { bolletta, resto: bolletta - tot, quota: tot / bolletta, esito: tot > 1.1 * bolletta ? "troppo" : tot >= 0.9 * bolletta ? "torna" : "manca" } : null;
    return { righe: l.map((r) => ({ ...r, quota: tot > 0 && r.kwh !== null ? r.kwh / tot : null })), totale: tot, confronto: c, incomplete: l.filter((r) => r.kwh === null).length };
  }

  // ------------------------------------------------------------------ classifica delle sedi, corretta per clima e uso
  // sedi: [{ id, nome, superficie, uso, gg, termico (kWh all'anno, potere calorifico inferiore), elettrico (kWh), sensibilita (kWh/m² per grado
  //   giorno), base_quota, costo_m2, fv_kwh_m2 }]. Termico ed elettrico restano separati: una sede con un vettore solo non sembra migliore.
  // Il termico (tolta la base, se nota) si riporta ai gradi giorno medi delle sedi. Il posto si fa dentro lo stesso uso quando le sedi con quel
  // dato sono almeno tre, altrimenti fra tutte.
  const PESI = { intensita: 0.25, elettrico: 0.1, sensibilita: 0.2, base: 0.1, costo: 0.2, fv: 0.15 }, MINIMO_USO = 3;
  function classifica(sedi, pesi = PESI) {
    const conGG = sedi.filter((s) => s.gg > 0 && fin(s.termico)), rif = conGG.length ? somma(conGG, (s) => s.gg) / conGG.length : null;
    const righe = sedi.map((s) => {
      const t = fin(s.termico) && s.superficie > 0 ? s.termico / s.superficie : null, e = fin(s.elettrico) && s.superficie > 0 ? s.elettrico / s.superficie : null, b = fin(s.base_quota) ? Math.min(1, Math.max(0, s.base_quota)) : 0, corretto = t !== null && s.gg > 0 && rif;
      return { ...s, termico_m2: t, elettrico_m2: e, termico_corretto: corretto ? t * (b + (1 - b) * rif / s.gg) : t, clima: !!corretto, vecchia: !("termico" in s) && !("elettrico" in s) && fin(s.kwh_m2) };
    });
    const crit = { intensita: (s) => s.termico_corretto, elettrico: (s) => s.elettrico_m2, sensibilita: (s) => s.sensibilita, base: (s) => s.base_quota, costo: (s) => s.costo_m2, fv: (s) => s.fv_kwh_m2 };
    const posto = (x, v) => { let sotto = 0, uguali = 0; for (const y of v) { if (y < x) sotto++; else if (y === x) uguali++; } return 100 * (sotto + (uguali - 1) / 2) / (v.length - 1); };
    for (const r of righe) { r.punteggi = {}; r.gruppi = {}; }
    for (const [k, f] of Object.entries(crit)) {
      const con = righe.filter((s) => fin(f(s))); if (con.length < 2) continue;
      for (const r of righe) {
        if (!fin(f(r))) { r.punteggi[k] = null; continue; }
        const pari = r.uso ? con.filter((s) => s.uso === r.uso) : [], g = pari.length >= MINIMO_USO ? pari : con; r.gruppi[k] = g === pari ? r.uso : "tutte"; r.punteggi[k] = posto(f(r), g.map(f));
      }
    }
    for (const r of righe) { let s = 0, p = 0; for (const [k, v] of Object.entries(r.punteggi)) if (v !== null && pesi[k] > 0) { s += v * pesi[k]; p += pesi[k]; } r.punteggio = p ? s / p : null; }
    righe.sort((a, b) => (b.punteggio ?? -1) - (a.punteggio ?? -1)); righe.forEach((r, i) => { r.posto = r.punteggio === null ? null : i + 1; });
    return { righe, ggRiferimento: rif };
  }

  const api = { FONTI, COMBUSTIBILI, NMC, unita, inKwh, qualeCombustibile, numeroIt, data, leggiLetture, puntiPeriodi, giornaliere, gradiGiorno, climaMedio, stagioni, annoDaMesi, potenza, confrontoInstallata, fiducia,
    RIFERIMENTI, riferimento, FORME, edificioSemplice, stimaEpoca, atteso, giudizio, FASCIA, usiElettrici, PESI, MINIMO_USO, classifica };
  radice.EUGENIO_CONSUMI = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
