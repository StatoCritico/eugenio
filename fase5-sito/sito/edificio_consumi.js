"use strict";
// Pagina «Consumi, firma energetica e priorità» (02/01/2027): quanto fidarsi della firma, stagione per stagione, potenza del generatore dal
// consumo vero, «Il mio consumo è normale?», usi elettrici, poteri calorifici modificabili. I calcoli sono in consumi_calcoli.js; consumi,
// meteo e firma arrivano da edificio_firma.js (EUGENIO_FIRMA_PAGINA). I dati dell'utente restano nel browser: al server vanno solo il codice
// del comune, per il clima, e il corpo del report quando l'utente lo chiede.
(function () {
  const CO = window.EUGENIO_CONSUMI, P = window.EUGENIO_FIRMA_PAGINA, F = window.EUGENIO_FIRMA, N = window.EUGENIO_ENERGIA, E = window.EUGENIO_EDIFICI, COL = window.EUGENIO_COLLEGAMENTO;
  const $ = (id) => document.getElementById(id);
  if (!CO || !P || !$("co-stagioni")) return;
  const GIORNO = 24 * F.ORA, fin = (x) => typeof x === "number" && Number.isFinite(x);
  const fmt = (v, d = 0, m = d) => (fin(v) ? EUGENIO_NUMERI.formato(v, d, m) : "—"), cifre = (x) => { const a = Math.abs(x); return a >= 100 ? 0 : a >= 10 ? 1 : 2; };
  const h = (tag, cls, testo) => { const e = document.createElement(tag); if (cls) e.className = cls; if (testo !== undefined && testo !== null) e.textContent = testo; return e; };
  const num = (id) => { const x = $(id).value.trim(); return x === "" ? null : E.numero(x); }, piu = (n, uno, tanti) => `${fmt(n)} ${n === 1 ? uno : tanti}`;
  const st = { pci: {}, giorni: null, per: null, clima: new Map(), dpr: null, zona: null, zonaDi: "", S3: null, stagioni: null, potenza: null, fiducia: null, normale: null, usi: [], giro: 0 };
  const PCI_SCRITTI = ["gas", "gpl", "gasolio", "olio", "pellet", "legna"];
  const dataIt = (d) => { const x = new Date(d * GIORNO); return `${String(x.getUTCDate()).padStart(2, "0")}/${String(x.getUTCMonth() + 1).padStart(2, "0")}/${x.getUTCFullYear()}`; };
  const cifra = (v, u, t, nota) => { const c = h("div", "cifra"), b = h("b", null, v); if (u) b.appendChild(h("small", null, ` ${u}`)); c.append(b, h("span", null, t)); if (nota) c.appendChild(h("small", null, nota)); return c; };
  const riquadro = (...l) => { const d = h("div", "cifre"); d.append(...l.filter(Boolean)); return d; };
  const aiuto = (t) => h("p", "aiuto", t);
  function avviso(t) { const m = h("div", "messaggio attenzione"); m.appendChild(h("div", null, t)); return m; }
  function tabella(titolo, testa, righe) {
    const t = h("table", "fe-tab"), r0 = t.createTHead().insertRow(), b = t.createTBody(), s = h("div", "tabella-scorre"); s.dataset.titolo = titolo;
    testa.forEach((x) => { const y = h("th", null, x); y.scope = "col"; r0.appendChild(y); });
    righe.forEach((r) => { const q = b.insertRow(); r.forEach((c, i) => { const y = h(i ? "td" : "th"); if (!i) y.scope = "row"; if (c instanceof Node) y.appendChild(c); else y.textContent = c; q.appendChild(y); }); });
    s.appendChild(t); return s;
  }
  const collega = (testo, url) => { const a = h("a", null, testo); a.href = url; return a; };

  // ------------------------------------------------------------------ poteri calorifici
  const poteri = () => st.pci;
  function tabellaPoteri() {
    const righe = PCI_SCRITTI.map((id) => {
      const c = CO.COMBUSTIBILI[id], i = h("input"); i.type = "text"; i.inputMode = "decimal"; i.placeholder = fmt(c.pci, 3, 2); i.value = fin(st.pci[id]) ? String(st.pci[id]).replace(".", ",") : ""; i.dataset.pci = id;
      i.setAttribute("aria-label", `Energia del combustibile ${c.nome}, kWh per ${c.rif}`);
      i.addEventListener("change", () => { const v = E.numero(i.value); if (v > 0 && v < 50) st.pci[id] = v; else { delete st.pci[id]; i.value = ""; } tabellaPoteri(); aggiorna(); if (COL) COL.aggiorna(); });
      const p = st.pci[id] || c.pci, altre = [c.kgL ? `${fmt(p * c.kgL, 2)} kWh al litro` : "", c.kgM3 ? `${fmt(p * c.kgM3, 1)} kWh al mc di vapore` : "", id === "gas" ? `${fmt(p * CO.NMC, 2)} kWh al Nmc` : ""].filter(Boolean).join("; "), f = h("span"), x = CO.FONTI[c.fonte];
      f.append(collega(x.breve, x.url)); if (c.densita) f.append("; densità: ", collega(CO.FONTI.densita.breve, CO.FONTI.densita.url));
      return [c.nome, i, c.rif, altre || "—", f];
    });
    const t = tabella("Energia dei combustibili", ["Combustibile", "kWh per unità", "Unità", "Cioè", "Fonte"], righe); t.classList.add("co-poteri");
    $("co-tabella-poteri").replaceChildren(t, aiuto("Calore ed elettricità sono già energia: kWh, MWh (1.000 kWh), GJ (277,8 kWh). I metri cubi letti al contatore del gas valgono qui come Smc: la bolletta li corregge con il coefficiente C. Legna e pellet variano molto con l'umidità."),
      aiuto(`Fonti: ${Object.values(CO.FONTI).map((x) => `${x.breve} = ${x.nome}`).join("; ")}.`));
  }
  const kwhPer = () => { const v = P.vettore(), r = CO.inKwh(1, v.u, v.comb, st.pci); return r.kwh; };

  // ------------------------------------------------------------------ dati comuni: giorni, zona climatica, periodi
  function giornaliere() { const m = P.stato.meteo; if (!m) return null; if (st.per !== m) { st.per = m; st.giorni = CO.giornaliere(m); st.clima.clear(); } return st.giorni; }
  const clima = (D, a) => { const k = JSON.stringify(a); if (!st.clima.has(k)) st.clima.set(k, CO.climaMedio(D, a)); return st.clima.get(k); };
  async function trovaZona() {
    const c = P.stato.esempio && P.fonte() === "curva" ? null : P.stato.comune, k = c ? c.istat : ""; if (k === st.zonaDi) return; st.zonaDi = k; st.zona = null;
    if (c) try { st.dpr = st.dpr || fetch("dati/dpr412.json").then((r) => r.json()); const x = (await st.dpr).comuni[k]; if (st.zonaDi !== k) return; st.zona = x ? x[1] : null; } catch { st.dpr = null; }
    aggiorna();
  }
  const zona = () => $("co-zona").value || st.zona, accensione = () => N.PERIODI[zona() || "E"];
  // i consumi del passo «Firma» come periodi di giorni interi: letture, mesi delle bollette, mesi completi della curva
  function periodi() {
    const g = (ms) => F.giornoLocale(ms), s = P.stato;
    if (P.fonte() === "letture") return P.letture().periodi;
    const mese = (da, e) => { const d0 = g(da), x = new Date(d0 * GIORNO); return { d0, d1: Date.UTC(x.getUTCFullYear(), x.getUTCMonth() + 1, 1) / GIORNO, consumo: e }; };
    if (P.fonte() === "bollette") return P.bollette().map((b) => mese(F.daCivile(+b.mese.slice(0, 4), +b.mese.slice(5, 7), 1, 0), b.consumo)).sort((a, b) => a.d0 - b.d0).filter((p, i, l) => !i || p.d0 > l[i - 1].d0);
    return s.S ? F.periodi(s.S, null, { periodo: "mese", copertura: 0.9, escluse: s.escluse }).punti.map((p) => mese(p.da, p.e * p.attese / p.ore)) : [];
  }
  // con feriali e festivi separati la potenza si legge dove serve di più
  function firmaCalda(tp = 0) { const l = (P.stato.ris ? P.stato.ris.gruppi : []).filter((g) => g.F); return l.filter((g) => g.F.sh !== null).sort((a, b) => b.F.sh * (b.F.th - tp) - a.F.sh * (a.F.th - tp))[0] || l[0] || null; }

  // ------------------------------------------------------------------ quanto fidarsi
  const VOCI = { punti: ["Numero di punti", (v) => fmt(v), "più periodi, meglio se di due inverni"], r2: ["Quanto conta la temperatura (R²)", (v) => fmt(v, 2), "contano anche orari, occupazione o processi: prova a separare feriali e festivi"], cv: ["Errore tipico sulla media", (v) => `${fmt(100 * v)} %`, "i punti sono dispersi intorno alla firma"],
    sh: ["Incertezza sulla pendenza del riscaldamento", (v) => (v === null ? "—" : `± ${fmt(100 * v)} %`), "servono più periodi freddi"], sc: ["Incertezza sulla pendenza del raffrescamento", (v) => (v === null ? "—" : `± ${fmt(100 * v)} %`), "servono più periodi caldi"], s: ["Incertezza sulla pendenza", (v) => (v === null ? "—" : `± ${fmt(100 * v)} %`), "servono più periodi"],
    campo: ["Differenza fra il periodo più caldo e il più freddo", (v) => `${fmt(v, 1)} °C`, "mancano mesi freddi o miti"], lontani: ["Punti lontani dalla firma", (v) => fmt(v), "guardali nell'elenco qui sotto: possono essere errori di lettura"], rho: ["Scarti che si ripetono nel tempo", (v) => fmt(v, 2), "qualcosa può essere cambiato: orari, impianti, occupazione"] };
  const TESTO_VOTO = { buona: "Firma buona: la puoi usare per stimare consumi e potenza.", discreta: "Firma discreta: va bene per un ordine di grandezza, controlla le voci segnate.", scarsa: "Firma debole: non prendere decisioni con questi numeri." };
  function mostraFiducia() {
    const box = $("co-fiducia"); box.replaceChildren(); st.fiducia = null; const gg = (P.stato.ris ? P.stato.ris.gruppi : []).filter((g) => g.F); if (!gg.length) return;
    const ORD = ["scarsa", "discreta", "buona"], R = gg.map((g) => ({ g, V: CO.fiducia(g.F, g.usati, { periodo: P.fonte() === "letture" ? "mese" : P.stato.ris.o.periodo, lontani: [...g.L].filter((k) => !P.stato.fuori.has(k)).length }) })), peggio = R.reduce((a, b) => (ORD.indexOf(b.V.livello) < ORD.indexOf(a.V.livello) ? b : a));
    const p = h("p", "co-voto"); p.append(h("b", null, "Quanto fidarsi: "), TESTO_VOTO[peggio.V.livello]); p.dataset.livello = peggio.V.livello; box.appendChild(p);
    const deboli = R.flatMap(({ g, V }) => V.voci.filter((v) => v.esito < 2).map((v) => `${gg.length > 1 ? `${g.nome}, ` : ""}${VOCI[v.id][0].toLowerCase().replace("r²", "R²")} (${VOCI[v.id][1](v.valore)}): ${VOCI[v.id][2]}`));
    const d = h("details"), righe = R.flatMap(({ g, V }) => V.voci.map((v) => { const e = h("span", `fe-esito ${["fe-att", "fe-nv", "fe-ok"][v.esito]}`, ["debole", "discreto", "buono"][v.esito]); return [`${gg.length > 1 ? `${g.nome}: ` : ""}${VOCI[v.id][0]}`, VOCI[v.id][1](v.valore), e]; }));
    d.append(h("summary", null, "Perché questo voto"), tabella("Quanto fidarsi della firma", ["Voce", "Valore", "Voto"], righe)); if (deboli.length) { const ul = h("ul", "aiuto"); deboli.forEach((x) => ul.appendChild(h("li", null, `${x[0].toUpperCase()}${x.slice(1)}.`))); d.appendChild(ul); }
    d.appendChild(aiuto("Le soglie dei voti sono una scelta di EuGEnio. In un edificio molto isolato o con tanto sole la firma descrive peggio il riscaldamento, e con i valori mensili può sottostimare il giorno più freddo."));
    box.appendChild(d); st.fiducia = { voto: TESTO_VOTO[peggio.V.livello], righe: righe.map((r) => [r[0], r[1], r[2].textContent]) };
  }

  // ------------------------------------------------------------------ stagioni
  const ORIGINE = { scritta: "scritto da te", estate: "dai periodi senza freddo", firma: "dalla base della firma" };
  function mostraStagioni() {
    const box = $("co-stagioni"); box.replaceChildren(); st.stagioni = null; const D = giornaliere(), per = periodi(), u = P.vettore().u, g = firmaCalda(); $("co-base-u").textContent = u; $("co-base").placeholder = "dai mesi estivi";
    if (!D || !per.length) { box.appendChild(aiuto(`— ${!per.length ? "Mancano i consumi" : "Manca la temperatura: scrivi il comune"}.`)); return; }
    const b = num("co-base"), S = CO.stagioni(per, D, { base: fin(b) && b >= 0 ? b : null, baseFirma: g && g.F.modello !== "retta" && g.F.sh !== null ? g.F.base * 24 : null, accensione: accensione(), clima: clima(D, accensione()) });
    if (!S) { box.appendChild(aiuto("— Nelle date dei consumi non c'è la temperatura del comune.")); return; }
    if (S.origine !== "scritta" && S.origine !== "zero") $("co-base").placeholder = fmt(S.base, cifre(S.base));
    const righe = S.righe.map((r) => [r.nome, `${fmt(r.giorni)}${r.coperta ? "" : " (inverno non completo)"}`, `${fmt(r.consumo)} ${u}`, fmt(r.gg), fmt(r.ggMedi), r.normalizzato === null ? "—" : `${fmt(r.normalizzato)} ${u}`, r.annuo === null ? "—" : `${fmt(r.annuo)} ${u}`]), testa = ["Stagione", "Giorni", "Consumo", "Gradi giorno", "Gradi giorno medi", "Consumo a clima medio", "In un anno, a clima medio"];
    if (S.media !== null) box.appendChild(riquadro(cifra(fmt(S.media), u, "consumo di un anno a clima medio", S.righe.filter((r) => r.annuo !== null).length > 1 ? "media delle stagioni complete" : "da una stagione")));
    box.appendChild(tabella("Stagione per stagione", testa, righe));
    const note = [S.origine === "zero" ? "Non so quanto consumi senza riscaldamento (acqua calda, cucina): la correzione per il clima riguarda tutto il consumo ed è troppo forte. Scrivi il consumo al giorno di un periodo estivo." : `Consumo che non dipende dal clima: ${fmt(S.base, cifre(S.base))} ${u} al giorno, ${ORIGINE[S.origine]}.`,
      `Gradi giorno: 20 °C meno la temperatura media del giorno, solo nei giorni in cui la zona ${zona() || "E (il comune non è noto)"} permette il riscaldamento. Clima medio degli ultimi ${fmt(S.clima.anni)} anni. Un periodo a cavallo di due stagioni si divide in base al freddo dei giorni.`];
    if (S.scarto !== null && S.scarto > 0.15) note.unshift(`A parità di clima le stagioni differiscono del ${fmt(100 * S.scarto)} %: qualcosa è cambiato (orari, persone, impianto) o una lettura non torna.`);
    if (S.righe.some((r) => !r.coperta)) note.push("Una stagione senza almeno il 90 % del freddo di un anno medio non dà un consumo annuo: moltiplicare i mesi che ci sono lo sbaglierebbe.");
    if (g && g.F.sc !== null) note.push("Questo consumo cresce anche con il caldo: qui il raffrescamento resta nella parte fissa, per correggere anche quello usa «Consumo normalizzato sul clima».");
    if (S.scartati) note.push(`${piu(S.scartati, "periodo resta fuori", "periodi restano fuori")}: manca la temperatura in più del 10 % dei giorni.`);
    note.forEach((x) => box.appendChild(aiuto(x))); st.stagioni = { S, testa, righe, note };
  }

  // ------------------------------------------------------------------ potenza del generatore
  const ESITO_POTENZA = { piccola: "è più piccola di quella che serve senza margine: controlla se nei giorni freddi la casa resta fredda o se le ore di accensione sono di più.", giusta: "è in linea con quella che serve.", abbondante: "è abbondante: alla prossima sostituzione si può scendere.", grande: "è molto più grande di quella che serve: un generatore troppo grande si accende e si spegne di continuo e rende meno." };
  function mostraPotenza() {
    const box = $("co-potenza"); box.replaceChildren(); st.potenza = null; const v = P.vettore(), el = v.comb === "elettricita", m = P.stato.meteo;
    $("co-eta-nome").textContent = el ? "COP della pompa di calore nel freddo" : v.comb === "calore" ? "Resa dello scambiatore (%)" : "Rendimento del generatore (%)"; $("co-eta").placeholder = el ? "da scrivere" : v.comb === "calore" ? "100" : "90";
    let proposta = null; if (m) { if (st.tpDi !== m) { st.tpDi = m; const t = Float64Array.from(m.t.slice(-87660)).filter(fin).sort(); st.tp = t.length ? F.quantile(t, 0.004) : null; } proposta = st.tp; } $("co-tp").placeholder = proposta === null ? "" : fmt(proposta, 1);
    const g = firmaCalda(num("co-tp") ?? proposta ?? 0); if (!g) { box.appendChild(aiuto("— Serve prima la firma, qui sopra.")); return; }
    const e = num("co-eta"); if (el && !(e > 0)) { box.appendChild(aiuto("— Con l'elettricità serve il COP: scrivi quanto calore fa la pompa di calore per ogni kWh nel giorno più freddo (con le stufe elettriche scrivi 1).")); return; }
    const tp = num("co-tp") ?? proposta, ore = num("co-ore") ?? 24, mar = num("co-margine") ?? 10, eta = el ? e : (e > 0 ? e : v.comb === "calore" ? 100 : 90) / 100, freddo = Math.min(...g.usati.map((p) => p.t));
    const X = CO.potenza(g.F, { tp, kwh: kwhPer(), eta, ore, margine: Math.max(0, mar) / 100, freddo }); if (X.motivo) { box.appendChild(aiuto(`— ${X.motivo[0].toUpperCase()}${X.motivo.slice(1)}.`)); return; }
    const k = (x) => fmt(x, x < 100 ? 1 : 0), netta = num("no-netta") || null, inst = num("co-installata"), C = CO.confrontoInstallata(inst, X), pm = (x, y) => `${k(x)}${y === null ? "" : ` ± ${k(y)}`} kW`;
    box.appendChild(riquadro(cifra(k(X.scelta), "kW", "potenza da scegliere", `con il ${fmt(mar)} % di margine`), cifra(k(X.continua), "kW", "potenza media nel giorno di progetto", X.errore === null ? "" : `± ${k(X.errore)} kW, intervallo al 95 %`), X.ore < 24 ? cifra(k(X.accesa), "kW", `se l'impianto lavora ${fmt(X.ore, 1, 0)} ore`, "") : null, netta ? cifra(fmt(1000 * X.continua / netta), "W/m²", "sulla superficie netta", "") : null));
    const righe = [["Temperatura di progetto", `${fmt(tp, 1)} °C${num("co-tp") === null ? " (proposta)" : " (scritta da te)"}`], ["Parte il riscaldamento sotto", `${fmt(g.F.th, 1)} °C`], ["Ogni grado in meno chiede", `${fmt(1000 * g.F.sh * kwhPer() * eta)} W di calore`], ["Potenza media sulle 24 ore", pm(X.continua, X.errore)], ...(X.ore < 24 ? [[`Potenza con ${fmt(X.ore, 1, 0)} ore di accensione`, pm(X.accesa, X.erroreAccesa)]] : []), [`Con il margine del ${fmt(mar)} %`, `${k(X.scelta)} kW`]], note = [];
    if (C) { righe.push(["Potenza installata", `${k(inst)} kW, ${fmt(C.rapporto, 1)} volte quella da scegliere`]); note.push(`La potenza installata ${ESITO_POTENZA[C.esito]}`); }
    if (num("co-tp") === null) note.push(`Temperatura di progetto proposta: quella superata in basso solo nello 0,4 % delle ore degli ultimi ${fmt(Math.min(10, m.t.length / 8766))} anni. Se il progetto ne usa un'altra, scrivila.`);
    if (X.oltre > 0) note.push(`Il periodo più freddo dei dati è a ${fmt(freddo, 1)} °C: la firma è prolungata di ${fmt(X.oltre, 1)} °C oltre ciò che si è visto.`);
    if (P.fonte() !== "curva" || P.stato.ris.o.periodo === "mese") note.push("Con periodi lunghi un mese o più le punte di freddo si perdono nella media: il valore può essere basso. Con letture ogni settimana è più sicuro.");
    if (X.ore < 24) note.push("Con meno ore la potenza cresce in proporzione: è un calcolo prudente, perché a impianto spento l'edificio si raffredda e disperde un po' meno.");
    if (g.F.ic.th === undefined) note.push("La temperatura in cui parte il riscaldamento è scritta da te: l'intervallo non ne tiene conto.");
    note.push("È la potenza al generatore per tenere caldo l'edificio come lo si è usato finora: se alcuni locali erano spenti o freddi, ne serve di più. L'acqua calda va aggiunta a parte. Non è il carico di ogni stanza, che serve per scegliere radiatori e ventilconvettori, e non sostituisce il progetto.");
    box.appendChild(tabella("Potenza del generatore dal consumo vero", ["Voce", "Valore"], righe)); note.forEach((x) => box.appendChild(aiuto(x))); st.potenza = { X, C, righe, note };
  }

  // ------------------------------------------------------------------ il mio consumo è normale?
  const messaggio = (id, t, tipo) => { const m = $(id); m.textContent = t || ""; m.classList.toggle("errore", tipo === "errore"); };
  function voceForma() {
    const s = $("no-forma"), S3 = st.S3, c = S3 && S3.geometria && S3.corpi.length ? 1 : 0; let o = s.querySelector("option[value=mappa]");
    if (c && !o) { o = new Option("edificio scelto sulla mappa", "mappa"); s.prepend(o); if (!st.formaScelta) s.value = "mappa"; } else if (!c && o) { const era = s.value === "mappa"; o.remove(); if (era) s.value = "isolato"; }
    $("no-riga-piani").hidden = !["isolato", "schiera"].includes(s.value);
    const n = S3 && S3.superfici && S3.superfici.superficie_netta; $("no-netta").placeholder = s.value === "mappa" && n && n.valore ? fmt(n.valore) : "";
    const calore = P.vettore().comb === "calore"; $("no-eta").placeholder = P.vettore().comb === "elettricita" ? "COP medio × 100" : calore ? "83" : "75";
  }
  function edificioDaMappa(netta) {
    const g = st.S3.geometria, sup = {}, tot = N.SETTORI.reduce((a, s) => a + (g.pareti_per_orientamento[s] || 0), 0), vetro = Math.min(0.6 * tot, netta / 8);
    for (const s of N.SETTORI) { const x = g.pareti_per_orientamento[s] || 0, q = tot > 0 ? x / tot : 0; sup[s] = { lorda: x, vetrata: vetro * q, opaca: x - vetro * q }; }
    return { netta, volume: g.volume_lordo * 0.72, superfici: sup, tetto: g.superficie_tetti, pavimento: g.superficie_pavimento_terra, perimetro: g.perimetro_esposto };
  }
  async function confronta() {
    const box = $("no-esito"), giro = ++st.giro; box.replaceChildren(); st.normale = null; voceForma();
    const c = P.stato.comune, v = P.vettore(), el = v.comb === "elettricita", uso = $("no-uso").value, forma = $("no-forma").value, S3 = st.S3, sup = S3 && S3.superfici && S3.superfici.superficie_netta, netta = num("no-netta") ?? (forma === "mappa" && sup ? sup.valore : null), per = periodi(), ko = (t) => messaggio("no-msg", t, "errore");
    if (P.stato.esempio && P.fonte() === "curva") return ko("La curva d'esempio è inventata, con un meteo inventato: per il confronto servono consumi veri.");
    if (!per.length) return ko("Mancano i consumi: scrivili nel passo «Firma con la temperatura»."); if (!c) return ko("Manca il comune: scrivilo nel passo «Firma con la temperatura».");
    if (!(netta > 0)) return ko("Scrivi la superficie netta riscaldata."); const D = giornaliere(); if (!D) return ko("La temperatura del comune non è disponibile.");
    await trovaZona(); const z = zona(); if (!z) return ko("Zona climatica del comune non trovata: sceglila in «Stagione per stagione».");
    const k = kwhPer(), S = st.stagioni && st.stagioni.S, righe = [], note = [], R = []; messaggio("no-msg", "Calcolo…");
    // riferimenti misurati: solo con un consumo annuo
    const annuo = S && S.media !== null ? S.media * k / netta : el && P.stato.confronto && P.stato.confronto.ne ? P.stato.confronto.ne.valore / netta : null, rif = CO.riferimento(uso, z, el ? "elettrico" : "termico");
    if (rif && annuo !== null) { const G = CO.giudizio(annuo, rif.media); R.push(`${uso === "scuola" ? "Scuole" : "Uffici"} ${el && uso === "scuola" ? "in Italia" : `in zona ${z}`}, consumi misurati: ${fmt(rif.media, 1)} kWh/m² all'anno${rif.da !== null ? ` (da ${fmt(rif.da)} a ${fmt(rif.a)} al 95 %)` : ""}. Il tuo: ${fmt(annuo, 1)} kWh/m², il ${fmt(100 * G.rapporto)} %.`);
      righe.push([`Media misurata da ENEA (${rif.anni})`, `${fmt(rif.media, 1)} kWh/m² all'anno`], ["Il tuo consumo, a clima medio", `${fmt(annuo, 1)} kWh/m² all'anno`]); note.push([`I consumi misurati sono di molti anni fa (${rif.anni}) e sono una media di edifici diversi: dicono l'ordine di grandezza. Fonte: `, rif]); }
    else if (rif) note.push([`Per il confronto con i consumi misurati da ENEA serve un inverno intero di consumi.`]);
    // stima con l'epoca: calore, quindi non per l'elettricità senza COP
    const eta = num("no-eta"), epoca = $("no-epoca").value; let T = null;
    if (el && !(eta > 0)) note.push(["Per la stima con l'epoca servono consumi di riscaldamento. Se l'elettricità è quasi tutta di una pompa di calore, scrivi il COP medio di stagione per 100 (per esempio 300)."]);
    else if (!epoca) { if (!righe.length) return ko("Scegli l'epoca di costruzione."); note.push(["Scegli l'epoca di costruzione per avere anche la stima di EuGEnio."]); }
    else {
      const d = await climaOrario(c.istat).catch(() => null); if (giro !== st.giro) return;
      if (!d) note.push(["Il clima orario del comune non è disponibile: la stima con l'epoca non si può fare ora."]);
      else {
        const [lon, lat] = S3 && S3.proj && S3.corpi.length ? S3.proj.indietro([0, 0]) : [12.5, 42.5], ed = forma === "mappa" ? edificioDaMappa(netta) : CO.edificioSemplice(netta, forma, num("no-piani") || 1);
        await new Promise((ok) => setTimeout(ok, 15)); const s = CO.stimaEpoca({ ed, epoca, uso, zona: z, clima: d, lat, lon });
        const q = per.map((p) => ({ ...p, ...CO.gradiGiorno(D, p.d0, p.d1, s.periodo) })).filter((p) => p.mancano <= 0.1 * p.giorni), somma = (f) => q.reduce((a, p) => a + f(p), 0), gg = somma((p) => p.gg), giorni = somma((p) => p.giorni), e = (eta > 0 ? eta : v.comb === "calore" ? 83 : 75) / 100;
        if (!giorni) note.push(["Nelle date dei consumi non c'è la temperatura del comune."]);
        else if (!(gg > 0) || !s.perGG) note.push(["Nelle date dei consumi non c'è stato freddo: il confronto riguarda il riscaldamento."]);
        else {
          const vero = somma((p) => p.consumo) * k, att = CO.atteso(s, { gg, giorni, eta: e, conAcqua: $("no-acqua").checked }), G = CO.giudizio(vero, att); T = { vero, att, G, s };
          righe.push(["Periodo dei consumi", `dal ${dataIt(q[0].d0)} al ${dataIt(q[q.length - 1].d1 - 1)}, ${fmt(giorni)} giorni`], ["Consumo vero", `${fmt(vero)} kWh, ${fmt(vero / netta, 1)} kWh/m²`], ["Atteso da EuGEnio negli stessi giorni", `${fmt(att)} kWh, da ${fmt(att * (1 - CO.FASCIA))} a ${fmt(att * (1 + CO.FASCIA))}`], ["Potenza media nel periodo", `${fmt(vero / giorni / 24, 1)} kW`]);
          note.push([`Stima di EuGEnio con trasmittanze, aria e orari di partenza dell'epoca ${N.epoca(epoca).nome}, clima del ${d.anno ?? "periodo"}, ${forma === "mappa" ? "geometria dell'edificio sulla mappa" : `un ${forma === "isolato" || forma === "schiera" ? "edificio" : "alloggio"} semplificato con finestre per un ottavo del pavimento`}. L'atteso segue i gradi giorno dei giorni veri; rendimento ${fmt(100 * e)} %. Un singolo edificio può stare lontano dalla stima senza essere un errore.`]);
        }
      }
    }
    messaggio("no-msg", "");
    if (T) {
      const t = { alto: "più alto del previsto", basso: "più basso del previsto", linea: "in linea con il previsto" }[T.G.esito];
      box.appendChild(riquadro(cifra(`${fmt(100 * T.G.rapporto)} %`, "", `del consumo atteso: ${t}`, "in linea fra 70 e 130 %"), annuo !== null ? cifra(fmt(annuo, 1), "kWh/m²", "il tuo consumo di un anno, a clima medio", "") : cifra(fmt(T.vero / netta, 1), "kWh/m²", "consumo vero nel periodo", "")));
      R.unshift(`Il consumo è ${t}: ${fmt(100 * T.G.rapporto)} % di quello stimato negli stessi giorni.`);
      const cause = { alto: ["temperatura interna e ore di accensione", "tubi, ricircolo e regolazione dell'impianto", "superficie riscaldata scritta e locali aperti verso zone fredde"], basso: ["locali spenti o poco usati", "lavori già fatti (cappotto, finestre, tetto): scegli un'epoca più recente", "altre fonti di calore: stufa, caminetto, condizionatori"], linea: [] }[T.G.esito];
      if (cause.length) { const ul = h("ul"); cause.forEach((x) => ul.appendChild(h("li", null, x))); box.append(aiuto("Che cosa controllare prima:"), ul); }
    } else if (R.length) box.appendChild(h("p", "co-voto", R[0]));
    if (T && R.length > 1) box.appendChild(h("p", null, R[1]));
    if (righe.length) box.appendChild(tabella("Il mio consumo è normale?", ["Voce", "Valore"], righe));
    note.forEach(([t, r]) => { const p = aiuto(t); if (r) p.append(collega(r.fonte, r.url), "."); box.appendChild(p); });
    st.normale = { esito: R, righe, note: note.map(([t, r]) => (r ? `${t}${r.fonte}, ${r.url}.` : t)), T };
  }
  const climi = new Map();
  function climaOrario(istat) {
    if (!climi.has(istat)) climi.set(istat, fetch(`/api/edifici/clima-orario/${istat}`).then((r) => { if (!r.ok || !/json/.test(r.headers.get("Content-Type") || "")) throw new Error(r.status); return r.json(); }).catch((e) => { climi.delete(istat); throw e; }));
    return climi.get(istat);
  }
  function vecchio() { if (st.normale) { st.normale = null; $("no-esito").replaceChildren(); messaggio("no-msg", "Hai cambiato i dati: premi di nuovo «Confronta»."); } }

  // ------------------------------------------------------------------ usi elettrici
  const TIPICHE = ["Luci", "Computer", "Frigoriferi", "Lavatrice", "Forno e piano", "Scaldacqua", "Condizionatori", "Pompa di calore", "Ascensore", "Pompe", "Ventilatori", "Rete e server", "Macchinari"];
  const CAMPI = [["w", "W"], ["ore", "Ore al giorno"], ["giorni", "Giorni all'anno"], ["quanti", "Quanti"]];
  const nuova = (nome = "") => ({ nome, w: null, ore: null, giorni: null, quanti: 1 });
  function disegnaUsi() {
    const t = $("us-tabella"); t.replaceChildren(); const r0 = t.createTHead().insertRow(), b = t.createTBody(); ["Apparecchio", ...CAMPI.map((c) => c[1]), "kWh all'anno", ""].forEach((x) => { const y = h("th", null, x); y.scope = "col"; r0.appendChild(y); });
    if (!st.usi.length) { const c = b.insertRow().insertCell(); c.colSpan = 7; c.textContent = "Nessuna riga: aggiungine una."; }
    st.usi.forEach((u, i) => {
      const r = b.insertRow(), th = h("th"), n = h("input", "us-nome"); th.scope = "row"; n.type = "text"; n.maxLength = 60; n.value = u.nome; n.setAttribute("aria-label", `Nome della riga ${i + 1}`); n.addEventListener("input", () => { u.nome = n.value; sommaUsi(); }); th.appendChild(n); r.appendChild(th);
      for (const [k, nome] of CAMPI) { const x = h("input"), d = r.insertCell(); x.type = "text"; x.inputMode = "decimal"; x.value = u[k] === null ? "" : String(u[k]).replace(".", ","); x.dataset.campo = k; x.setAttribute("aria-label", `${nome}, ${u.nome || `riga ${i + 1}`}`); x.addEventListener("input", () => { u[k] = E.numero(x.value); sommaUsi(); }); d.appendChild(x); }
      r.insertCell().dataset.kwh = i; const q = h("button", "filtro", "Togli"); q.type = "button"; q.setAttribute("aria-label", `Togli ${u.nome || `riga ${i + 1}`}`); q.addEventListener("click", () => { st.usi.splice(i, 1); disegnaUsi(); }); r.insertCell().appendChild(q);
    });
    sommaUsi();
  }
  function risultatoUsi() { const b = num("us-bolletta"), f = num("us-fv") || 0; return CO.usiElettrici(st.usi, b > 0 ? b + f : annoElettrico()); }
  // senza il numero scritto vale la firma dell'elettricità, se c'è un anno a clima medio
  function annoElettrico() { const s = P.stato; if (P.vettore().comb !== "elettricita" || s.esempio || !s.confronto) return null; const x = s.confronto.ne || s.confronto.nr; return x ? x.valore + (num("us-fv") || 0) : null; }
  function sommaUsi() {
    const U = risultatoUsi(), box = $("us-esito"); box.replaceChildren(); document.querySelectorAll("#us-tabella [data-kwh]").forEach((d) => { const r = U.righe[+d.dataset.kwh]; d.textContent = r.kwh === null ? "—" : `${fmt(r.kwh)}${r.quota === null ? "" : ` (${fmt(100 * r.quota)} %)`}`; });
    const base = num("us-bolletta") > 0 ? null : annoElettrico(); $("us-bolletta").placeholder = base ? fmt(base) : "dalle bollette"; $("us-scarica").hidden = !(U.totale > 0); st.usiRis = U.totale > 0 ? U : null;
    if (U.totale > 0) {
      const C = U.confronto; box.appendChild(riquadro(cifra(fmt(U.totale), "kWh", "somma degli apparecchi, all'anno", ""), C ? cifra(`${fmt(100 * C.quota)} %`, "", "del consumo vero spiegato", `consumo vero ${fmt(C.bolletta)} kWh`) : null, C && C.resto > 0 ? cifra(fmt(C.resto), "kWh", "non spiegati", "") : null));
      if (C) box.appendChild(aiuto({ torna: "La somma torna con il consumo vero entro il 10 %.", manca: "Manca qualcosa: di solito apparecchi sempre accesi (rete, frigoriferi, pompe, stand-by) o ore più lunghe. Confronta il resto con la base della firma.", troppo: "La somma supera il consumo vero: controlla le potenze (la targa è il massimo, non la media), le ore e l'autoconsumo del fotovoltaico." }[C.esito]));
      if (!C) box.appendChild(aiuto("Scrivi il consumo di un anno per il confronto."));
    }
    if (U.incomplete && U.totale > 0) box.appendChild(aiuto(`${piu(U.incomplete, "riga non è contata", "righe non sono contate")}: mancano W, ore o giorni, oppure sono fuori misura.`)); if (COL && st.pronto) COL.aggiorna();
  }
  const CITAZIONE = "Fonte: EuGEnio – eugenio.statocritico.it (CC BY 4.0)";
  function csvUsi() {
    const U = risultatoUsi(), n = (x) => (x === null ? "" : String(+x.toFixed(2)).replace(".", ",")), C = U.confronto, t = (x) => String(x).replace(/[;\r\n"]/g, " ").replace(/^[=+\-@\t]/, "'$&");
    return ["apparecchio;W;ore_al_giorno;giorni_anno;quanti;kWh_anno", ...U.righe.map((r) => [t(r.nome), n(r.w), n(r.ore), n(r.giorni), n(r.quanti), n(r.kwh)].join(";")), `totale;;;;;${n(U.totale)}`, ...(C ? [`consumo vero;;;;;${n(C.bolletta)}`, `non spiegato;;;;;${n(C.resto)}`] : []), "", CITAZIONE].join("\r\n") + "\r\n";
  }

  // ------------------------------------------------------------------ report
  function report(r) {
    const s = [], piu_ = (titolo, testi, intestazioni = [], righe = []) => s.push({ titolo, testi: testi.slice(0, 12), intestazioni, righe });
    if (st.fiducia) piu_("Quanto fidarsi della firma", [st.fiducia.voto], ["Voce", "Valore", "Voto"], st.fiducia.righe);
    if (st.stagioni) piu_("Stagione per stagione", st.stagioni.note, st.stagioni.testa, st.stagioni.righe);
    if (st.potenza) piu_("Potenza del generatore dal consumo vero", st.potenza.note, ["Voce", "Valore"], st.potenza.righe);
    if (st.normale) piu_("Il mio consumo è normale?", [...st.normale.esito, ...st.normale.note], ["Voce", "Valore"], st.normale.righe);
    if (st.usiRis) { const U = st.usiRis, C = U.confronto; piu_("Usi elettrici", [`Somma ${fmt(U.totale)} kWh all'anno${C ? `, il ${fmt(100 * C.quota)} % del consumo vero di ${fmt(C.bolletta)} kWh` : ""}. Potenze e ore scritte dall'utente.`], ["Apparecchio", "W", "Ore al giorno", "Giorni all'anno", "Quanti", "kWh all'anno"], U.righe.filter((x) => x.kwh !== null).slice(0, 60).map((x) => [x.nome || "—", fmt(x.w, 1, 0), fmt(x.ore, 1, 0), fmt(x.giorni), fmt(x.quanti), fmt(x.kwh)])); }
    const K = st.S3 && st.S3.priorita; if (K && K.note) piu_("Classifica: consumi corretti per il clima", K.note, ["Sede", "Uso", "Gradi giorno", "Termico kWh/m²", "A pari clima", "Elettrico kWh/m²"], K.righe.slice(0, 60).map((x) => [x.nome, x.uso || "—", fmt(x.gg), fmt(x.termico_m2), x.clima ? fmt(x.termico_corretto) : "—", fmt(x.elettrico_m2)]));
    if (!s.length) return r; r.sezioni_edificio = [...(r.sezioni_edificio || []), ...s];
    const c = CO.COMBUSTIBILI[P.vettore().comb]; if ((st.potenza || st.normale) && c.fonte) r.fonti = [...(r.fonti || []), `Energia del combustibile (${c.nome}): ${fin(st.pci[P.vettore().comb]) ? "valore scritto dall'utente" : CO.FONTI[c.fonte].nome}`];
    return r;
  }

  // ------------------------------------------------------------------ avvio
  function aggiorna() { trovaZona(); mostraFiducia(); mostraStagioni(); mostraPotenza(); voceForma(); vecchio(); if (st.usi.length || num("us-bolletta")) sommaUsi(); }
  for (const [k, f] of Object.entries(CO.FORME)) $("no-forma").append(new Option(f.nome, k)); N.EPOCHE.forEach((e) => $("no-epoca").append(new Option(e.nome, e.id)));
  ["co-tp", "co-eta", "co-ore", "co-margine", "co-installata"].forEach((i) => $(i).addEventListener("input", mostraPotenza)); $("co-base").addEventListener("input", () => { mostraStagioni(); vecchio(); }); $("co-zona").addEventListener("change", () => { mostraStagioni(); vecchio(); });
  ["no-uso", "no-epoca", "no-forma", "no-acqua"].forEach((i) => $(i).addEventListener("change", () => { if (i === "no-forma") st.formaScelta = true; voceForma(); vecchio(); })); ["no-netta", "no-piani", "no-eta"].forEach((i) => $(i).addEventListener("input", () => { if (i === "no-netta") mostraPotenza(); vecchio(); }));
  $("no-calcola").addEventListener("click", async () => { const b = $("no-calcola"); b.disabled = true; try { await confronta(); } catch (e) { console.warn(e); messaggio("no-msg", "Confronto non riuscito: controlla i dati scritti.", "errore"); } finally { b.disabled = false; } });
  $("us-aggiungi").addEventListener("click", () => { st.usi.push(nuova()); disegnaUsi(); $("us-tabella").querySelector("tbody tr:last-child input").focus(); });
  $("us-tipiche").addEventListener("click", () => { const c = new Set(st.usi.map((u) => u.nome)); TIPICHE.filter((x) => !c.has(x)).forEach((x) => st.usi.push(nuova(x))); disegnaUsi(); });
  $("us-svuota").addEventListener("click", () => { st.usi = []; disegnaUsi(); }); ["us-bolletta", "us-fv"].forEach((i) => $(i).addEventListener("input", sommaUsi));
  $("us-csv").addEventListener("click", () => { const a = h("a"); a.href = URL.createObjectURL(new Blob(["\ufeff", csvUsi()], { type: "text/csv;charset=utf-8" })); a.download = "usi_elettrici.csv"; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); });
  (window.EUGENIO_PAGINE_FV = window.EUGENIO_PAGINE_FV || []).push({ collega(api) { st.S3 = api.stato; }, scelto() { voceForma(); }, aggiorna() { voceForma(); vecchio(); } });
  // indirizzo: poteri calorifici cambiati e usi elettrici (nome~W~ore~giorni~quanti)
  if (COL) COL.registra({ chiavi: ["poteri", "usi"], leggi: () => ({ poteri: Object.entries(st.pci).map(([k, v]) => `${k}:${v}`).join("_") || null, usi: st.usi.length ? st.usi.map((u) => [u.nome.replace(/[~|]/g, " "), ...CAMPI.map(([k]) => u[k] ?? "")].join("~")).join("|") : null }),
    applica: async (p) => {
      (p.get("poteri") || "").split("_").forEach((t) => { const [k, v] = t.split(":"); if (PCI_SCRITTI.includes(k) && +v > 0 && +v < 50) st.pci[k] = +v; });
      const u = p.get("usi"); if (u) st.usi = u.split("|").slice(0, 60).map((t) => { const [nome, ...v] = t.split("~"), q = v.map((x) => (x === undefined || x === "" || !(+x >= 0) ? null : +x)); return { nome: nome.slice(0, 60), w: q[0] ?? null, ore: q[1] ?? null, giorni: q[2] ?? null, quanti: q[3] ?? 1 }; });
      if (p.get("normale_forma")) st.formaScelta = true; tabellaPoteri(); disegnaUsi(); aggiorna();
    } });
  window.EUGENIO_CONSUMI_PAGINA = { stato: st, poteri, report, aggiorna, confronta, periodi, csvUsi };
  tabellaPoteri(); disegnaUsi(); P.seguito(aggiorna); st.pronto = true;
})();
