"use strict";
// Trattamento aria › Condensa e muffa: la pagina. I calcoli sono in condensa.js (gemello Python aria/condensa.py).
(function () {
  const C = window.EUGENIO_CONDENSA, P = window.EUGENIO_PSICRO, Q = window.EUGENIO_PARETI, GO = window.EUGENIO_GRUPPI_ORE, GR = window.EUGENIO_GRAFICI;
  const { MESI, MESI_INTERI, fmt, h, cifra, tabella } = Q, $ = (id) => document.getElementById(id);
  // «l'80 %», «all'8 %», «all'11 %», altrimenti «il 70 %», «al 70 %»
  const artPc = (a, v) => (/^(8|11(?!\d)|1(?!\d))/.test(v) ? { al: "all'", il: "l'", del: "dell'" }[a] : a + " ") + v;
  const segno = (v, d = 0) => (v > 0 ? "+" : "") + fmt(v, d);
  // esempi con trasmittanza tipica (W/m²K), resistenza superficiale Rsi e ore di inerzia
  const PARETI = [["Muro di mattoni pieni, 30 cm, non isolato", 1.6, "0.25", 24], ["Muro di pietra, 40–50 cm", 2.3, "0.25", 24], ["Muro a cassetta vuoto, anni ’60–’80", 1.1, "0.25", 24],
    ["Muro poco isolato, anni ’90", 0.7, "0.25", 24], ["Muro con cappotto", 0.28, "0.25", 24], ["Pilastro o trave di cemento non isolati", 2.6, "0.25", 24],
    ["Vetro singolo", 5.7, "0.13", 1], ["Doppio vetro vecchio", 2.8, "0.13", 1], ["Doppio vetro basso emissivo", 1.2, "0.13", 1]];
  const ESITI = { condensa: ["Condensa", "sulla parete si forma acqua: l'aria a contatto con la superficie è satura (UR 100 %)"],
    muffa: ["Rischio di muffa", "la parete non gocciola, ma l'aria che la tocca è troppo umida: se dura per giorni la muffa può crescere"],
    tranquillo: ["Tranquillo", "l'aria a contatto con la parete resta sotto la soglia della muffa"] };
  const st = { serie: null, mese: null, anni: 1, clima: null, freddo: null, ris: null };

  const D = window.EUGENIO_DIAGRAMMA_ARIA.crea($("diagramma-aria"), { titolo: "Condensa e muffa", nomeFile: () => "eugenio-condensa-muffa",
    avviso: () => (st.serie && st.serie.sintetica ? "Dati sintetici di prova, non reali." : ""),
    fonti: () => (st.serie ? [`Serie oraria: ${st.serie.comune || ""}, ${st.serie.fonte}${st.serie.licenza && st.serie.licenza !== "—" ? ` (${st.serie.licenza})` : ""}.`] : []) });
  const S = window.EUGENIO_SCELTA_ARIA.crea({ mappa: "#mappa", passo: "#scelta-aria" });

  PARETI.forEach(([nome, u], i) => { const o = h("option", null, `${nome} (U ≈ ${fmt(u, u % 1 && u < 1 ? 2 : 1)})`); o.value = String(i); $("cond-parete").appendChild(o); });
  const modo = () => document.querySelector("input[name=cond-modo]:checked").value;
  const umidita = () => document.querySelector("input[name=cond-umidita]:checked").value;

  // ------------------------------------------------------------------------------------------------ dati scritti
  function leggi() {
    const v = {}, m = modo();
    document.querySelectorAll("[data-modo]").forEach((e) => { e.hidden = !e.dataset.modo.split(" ").includes(m); });
    const N = (k, id) => { v[k] = Q.campo(id); };
    N("ti", "cond-ti"); N("ur", "cond-ur"); N("soglia", "cond-soglia"); N("inerzia", "cond-inerzia");
    v.modo = m; v.rsi = m === "parete" ? Number($("cond-rsi").value) : 0.25;
    const teScelta = Q.campo("cond-te");
    v.teAuto = m !== "misura" && teScelta === null; v.te = v.teAuto ? (st.freddo ? st.freddo.t : 0) : teScelta;
    if (m === "misura") { if (teScelta === null) { $("cond-te").setAttribute("aria-invalid", "true"); v.te = NaN; } N("tsup", "cond-tsup"); }
    if (m === "parete") { N("U", "cond-u"); v.f = C.fRsiDaU(v.U, v.rsi); }
    if (m === "frsi") N("f", "cond-frsi");
    if (m === "misura") v.f = C.fRsiDaMisura(v.ti, v.tsup, v.te);
    v.motivo = [v.ti, v.ur, v.te, v.soglia, v.inerzia].some(Number.isNaN) || (m === "parete" && Number.isNaN(v.U)) || (m === "frsi" && Number.isNaN(v.f)) || (m === "misura" && Number.isNaN(v.tsup))
      ? "Controlla i campi segnati in rosso." : v.f === null ? "Tra dentro e fuori ci sono meno di 3 °C: con una differenza così piccola la misura non dice com'è la parete. Rifalla in una giornata fredda."
        : v.f < 0 || v.f > 1 ? "La temperatura della parete deve stare tra quella esterna e quella interna: controlla le tre misure." : "";
    // vapore, ricambio ed estate
    const q = {}, K = { persone: "persone", ore: "ore", pasti: "pasti", docce: "docce", bucati: "bucati", kgOra: "kg-ora", kgPasto: "kg-pasto", kgDoccia: "kg-doccia", kgBucato: "kg-bucato" };
    for (const [k, id] of Object.entries(K)) q[k] = Q.campo(`cond-${id}`);
    N("V", "cond-volume"); N("nBase", "cond-n-base"); N("nMax", "cond-n-max"); N("urMax", "cond-ur-max");
    const te = Q.campo("cond-ti-estate"); N("urEstate", "cond-ur-estate");
    v.tiEstate = te === null ? (st.estateFresca ? 20 : 26) : te;
    v.vapore = C.vapore(q); v.G = v.vapore.totale;
    v.motivoVapore = [v.G, v.V, v.nBase, v.nMax, v.urMax, v.tiEstate, v.urEstate].some(Number.isNaN) ? "Controlla i campi segnati in rosso in «Vapore e ricambio d'aria»." : "";
    $("cond-vapore-totale").textContent = Number.isFinite(v.G) ? `In tutto circa ${fmt(v.G, 1)} kg di vapore al giorno: persone ${fmt(v.vapore.persone, 1)}, cucina ${fmt(v.vapore.cucina, 1)}, docce ${fmt(v.vapore.docce, 1)}, panni ${fmt(v.vapore.panni, 1)}.` : "—";
    v.interni = { inverno: { t: v.ti, ur: v.ur }, estate: { t: v.tiEstate, ur: v.urEstate }, mesiEstate: C.MESI_ESTATE, modo: umidita(), G: v.G, V: v.V, n: v.nBase };
    return v;
  }

  // ------------------------------------------------------------------------------------------------ esito e rimedi
  // lo stesso fattore fRsi nella Verifica di Glaser, che lo controlla accanto agli strati della parete
  function versoGlaser(v) {
    const p = $("cond-a-glaser"), a = h("a", null, "Verifica di Glaser"), it = (x) => String(+x.toFixed(4)).replace(".", ",");
    p.textContent = "";
    if (v.motivo || v.motivoVapore) return;
    const indirizzo = () => {
      const qui = new URLSearchParams(location.search), q = new URLSearchParams();
      for (const k of ["regione", "comune", "anni", "prova"]) if (qui.get(k)) q.set(k, qui.get(k));
      const campi = { frsi_ponte: v.f, soglia_muffa: v.soglia, ti: v.ti, ti_estate: v.tiEstate, ...(umidita() === "produzione" ? { vapore: v.G, volume: v.V, ricambio: v.nBase } : { ur: v.ur, ur_estate: v.urEstate }) };
      if (umidita() === "produzione") q.set("umidita", "produzione");
      for (const [k, x] of Object.entries(campi)) q.set(k, it(x));
      return `aria-glaser.html?${q}`;
    };
    a.href = indirizzo(); a.addEventListener("click", () => { a.href = indirizzo(); });
    p.append("Se conosci gli strati della parete, apri la ", a, ": porta con sé questo punto e controlla anche la condensa dentro.");
  }
  function esito(v) {
    const box = $("cond-esito");
    box.textContent = "";
    box.className = "cond-esito";
    versoGlaser(v);
    if (v.motivo) { box.append(h("b", "cond-parola", "—"), h("p", null, v.motivo)); $("cond-rimedi").replaceChildren(h("p", "aiuto", v.motivo)); return null; }
    const r = C.rimedi({ ti: v.ti, ur: v.ur, te: v.te, f: v.f, rsi: v.rsi, soglia: v.soglia }), a = r.partenza, e = ESITI[a.esito];
    box.classList.add(`esito-${a.esito}`);
    const dove = v.modo === "misura" ? `con le tue misure (fuori ${fmt(v.te, 1)} °C)` : v.teAuto && st.freddo ? `con fuori ${fmt(v.te, 1)} °C, la media di ${MESI_INTERI[st.freddo.mese - 1]} a ${st.serie.comune || "questo comune"}` : `con fuori ${fmt(v.te, 1)} °C`;
    box.append(h("b", "cond-parola", e[0]), h("p", null, `${dove[0].toUpperCase()}${dove.slice(1)}, ${e[1]}.`));
    const c = h("div", "cifre");
    c.append(cifra(fmt(Math.min(100, a.urSup)), "%", "umidità relativa sulla parete", `limite per la muffa ${fmt(v.soglia)} %`),
      cifra(fmt(a.tsup, 1), "°C", "temperatura della parete", `muffa sotto ${fmt(a.tMuffa, 1)} °C, condensa sotto ${fmt(a.tCondensa, 1)} °C`),
      cifra(segno(a.margineT, 1), "°C", a.margineT >= 0 ? "margine prima del rischio di muffa" : "quanto manca per uscire dal rischio", `in stanza al più ${fmt(Math.min(100, a.urMax))} % di umidità con questa parete`),
      cifra(fmt(v.f, 2), "", "fattore fRsi della parete", a.fMuffa === null ? "fuori non è più freddo che dentro" : a.fMuffa >= 1 ? "nessuna parete basta: l'aria della stanza è già oltre la soglia" : `necessario almeno ${fmt(a.fMuffa, 2)}`));
    box.appendChild(c);
    if (v.modo === "misura" && Math.abs(v.ti - v.te) < 10) box.appendChild(h("p", "messaggio attenzione", "Tra dentro e fuori ci sono meno di 10 °C: la misura è incerta. Meglio rifarla di mattina presto in una giornata fredda, senza sole sulla parete."));

    const R = $("cond-rimedi");
    R.textContent = "";
    const NOMI = { scaldare: ["Scaldare", "2 °C in più in stanza, con lo stesso vapore"], ventilare: ["Ventilare o deumidificare", "10 punti di umidità in meno in stanza"],
      isolare: ["Isolare", "10 cm di isolante in più sulla parete"] };
    const quanto = (x) => (x.chi === "scaldare" ? (x.basta === null ? "non basta" : x.basta <= v.ti ? "già a posto" : x.basta > 26 ? `servirebbero ${fmt(x.basta, 1)} °C: troppi` : `${fmt(x.basta, 1)} °C in stanza`)
      : x.chi === "ventilare" ? (x.basta >= v.ur ? "già a posto" : `${fmt(Math.floor(x.basta))} % in stanza`)
        : x.basta === null ? (a.fMuffa === null ? "già a posto" : "non basta") : x.basta >= r.U - 1e-9 ? "già a posto" : `U di ${fmt(x.basta, 2)} W/m²K o meno`);
    const mig = r.passi.find((x) => x.chi === r.migliore);
    if (mig.guadagno > 0.05) {
      const p = h("p", "cond-migliore");
      p.append("Fra i tre passi qui sotto conta di più ", h("b", null, NOMI[mig.chi][0].toLowerCase()), `: l'umidità sulla parete scende da ${fmt(a.urSup)} a ${fmt(mig.urSup)} %.`);
      R.appendChild(p);
    }
    R.append(tabella(["Che cosa fai", "Umidità sulla parete", "Cambia di", "Da solo basta con"], r.passi.map((x) => {
      const riga = [`${NOMI[x.chi][0]}: ${NOMI[x.chi][1]}`, `${fmt(x.urSup)} %`, `${segno(-x.guadagno)} punti`, quanto(x)];
      return { celle: riga, classe: x.chi === r.migliore && mig.guadagno > 0.05 ? "cond-riga-migliore" : "" };
    }), "Che cosa cambia di più", [null, "num", "num", "cond-testo"]),
    h("p", "aiuto", `«Basta» vuol dire scendere ${artPc('al', fmt(v.soglia))} % di umidità sulla parete con quel solo intervento. Un valore oltre il 100 % significa acqua sulla superficie. Scaldare fa effetto finché resti a quella temperatura e costa ogni giorno; isolare cambia la parete per sempre.`));
    st.rimedi = r;
    return r;
  }

  // ------------------------------------------------------------------------------------------------ diagramma
  function diagramma(v) {
    ["bagna", "asciuga", "soglia", "raffredda", "dentro", "parete"].forEach((n) => D.togli(n));
    if (st.serie && !v.motivoVapore && !Number.isNaN(v.ti) && !Number.isNaN(v.ur)) {
      const s = st.serie, X = P.vettori(s.t, s.ur, s.p).x, a = [], b = [];
      const xi = MESI.map((_, i) => { const c = C.MESI_ESTATE.includes(i + 1) ? v.interni.estate : v.interni.inverno; return P.xDaUR(c.t, c.ur, s.p); });
      for (let i = 0; i < s.n; i++) { if (!(X[i] === X[i])) continue; (X[i] < xi[st.mese[i] - 1] ? a : b).push(i); }
      D.nuvola("asciuga", "var(--serie-1)", { t: s.t, x: X, indici: Uint32Array.from(a) }, { etichetta: "Aprire asciuga: fuori meno vapore che dentro", nota: `(${fmt(a.length / st.anni)} ore/anno)` });
      D.nuvola("bagna", "var(--serie-2)", { t: s.t, x: X, indici: Uint32Array.from(b) }, { etichetta: "Aprire bagna: fuori più vapore che dentro", nota: `(${fmt(b.length / st.anni)} ore/anno)` });
    }
    if (v.motivo) return;
    const p = D.pressione() || 101325, a = C.superficie(v), x = P.xDaPw(a.pw, p), curva = [];
    for (let t = -10; t <= 40; t += 1) curva.push({ t, x: P.xDaUR(t, v.soglia, p) });
    D.spezzata("soglia", curva, { colore: "var(--segno)", spessore: 2, marcatori: false, tratteggio: [7, 4], etichetta: `Soglia della muffa: UR ${fmt(v.soglia)} %` });
    D.spezzata("raffredda", [{ t: v.ti, x }, { t: a.tsup, x: Math.min(x, P.xSat(a.tsup, p)) }], { colore: "var(--inchiostro)", spessore: 2, marcatori: false, legenda: false });
    D.punto("dentro", { t: v.ti, x }, { colore: "var(--inchiostro)", etichetta: "Aria in stanza", posizione: "r", legenda: false });
    D.punto("parete", { t: a.tsup, x: Math.min(x, P.xSat(a.tsup, p)) }, { colore: a.esito === "tranquillo" ? "var(--successo)" : "var(--errore)", simbolo: "quadrato", etichetta: "Aria sulla parete", posizione: "l", legenda: false });
  }

  // ------------------------------------------------------------------------------------------------ risultati col clima
  const somma = (l, mesi, k) => mesi.reduce((a, m) => a + l[m - 1][k], 0);
  function grafico(id, titolo, o) {
    const g = h("div", "grafico"); g.id = id;
    requestAnimationFrame(() => GR.registra(g, (dest, m) => Q.graficoMesi(dest, m, o), { titolo, adatta: true }));
    return g;
  }
  function risultati(v) {
    const box = $("aria-risultati"), s = st.serie;
    $("passo-risultati").hidden = !s;
    box.textContent = ""; st.ris = null;
    if (!s) return;
    const motivo = v.motivo || v.motivoVapore;
    if (motivo) { box.append(h("p", "messaggio attenzione", `— ${motivo}`)); return; }
    const base = { t: s.t, ur: s.ur, mese: st.mese, anni: st.anni, p: s.p, ...v.interni };
    const r = C.rischio({ ...base, f: v.f, soglia: v.soglia, inerzia: v.inerzia }), a = C.ventilazione(base).mesi;
    const ric = a.map((x) => C.ricambio({ G: v.G, V: v.V, ti: (C.MESI_ESTATE.includes(x.mese) ? v.interni.estate : v.interni.inverno).t, urMax: v.urMax, xe: x.xe, p: s.p, nBase: v.nBase, nMax: v.nMax }));
    st.ris = { rischio: r, ventilazione: a, ricambio: ric, valori: v };
    if (s.sintetica) box.appendChild(h("p", "messaggio attenzione", "Dati sintetici di prova: i numeri servono solo a vedere come funziona la pagina."));

    // 1. mese per mese
    const critici = r.mesi.filter((m) => m.sup && m.sup.esito !== "tranquillo");
    box.append(h("h3", null, "La parete mese per mese"));
    const c1 = h("div", "cifre");
    c1.append(cifra(fmt(r.oreMuffa), "ore/anno", `con la parete oltre ${artPc('il', fmt(v.soglia))} % di umidità`, `${fmt(r.oreMuffa / r.oreAnno * 100, 1)} % dell'anno`),
      cifra(fmt(r.oreCondensa), "ore/anno", "con condensa", "sono comprese nelle ore a sinistra"),
      cifra(critici.length ? critici.map((m) => MESI[m.mese - 1]).join(", ") : "nessuno", "", "mesi a rischio nella media", "contano più delle singole ore: la muffa vuole giorni di fila"));
    box.append(c1, h("p", "aiuto", v.interni.modo === "produzione" ? `Umidità in stanza calcolata mese per mese da ${fmt(v.G, 1)} kg di vapore al giorno e ${fmt(v.nBase, 2)} ricambi l'ora.`
      : `Umidità in stanza tenuta fissa: ${fmt(v.ti, 1)} °C e ${fmt(v.ur)} %; da giugno a settembre ${fmt(v.tiEstate, 1)} °C e ${fmt(v.urEstate)} %.`));
    const coloreMese = (i) => (!r.mesi[i].sup || r.mesi[i].sup.esito === "tranquillo" ? "--successo" : r.mesi[i].sup.esito === "muffa" ? "--attenzione" : "--errore");
    box.append(grafico("grafico-parete", "Umidità sulla parete mese per mese", { unita: "%", max: 100, descrizione: "Umidità relativa sulla parete mese per mese",
      colonne: [{ nome: "umidità sulla parete", colore: "--successo", coloreMese, valori: r.mesi.map((m) => (m.sup ? m.sup.urSup : NaN)) }],
      soglie: [{ v: v.soglia, nome: `soglia della muffa ${fmt(v.soglia)} %`, colore: "--segno" }],
      legenda: [["var(--successo)", "tranquillo"], ["var(--attenzione)", "rischio di muffa"], ["var(--errore)", "condensa"]] }));
    box.append(tabella(["Mese", "Fuori °C", "In stanza UR %", "Parete °C", "Parete UR %", "In stanza al più UR %", "Ore/anno a rischio", "Ore/anno condensa", "Esito"],
      r.mesi.map((m) => [MESI[m.mese - 1], fmt(m.t, 1), fmt(m.urInt), ...(m.sup ? [fmt(m.sup.tsup, 1), fmt(m.sup.urSup), fmt(Math.min(100, m.sup.urMax))] : ["—", "—", "—"]), fmt(m.oreMuffa), fmt(m.oreCondensa),
        m.sup ? ESITI[m.sup.esito][0].toLowerCase() : "—"]), "La parete mese per mese", { 8: "cond-testo" }));

    // 2. aprire le finestre
    box.append(h("h3", null, "Quando aprire le finestre asciuga"));
    const INV = [11, 12, 1, 2, 3], EST = C.MESI_ESTATE, c2 = h("div", "cifre");
    const inv = [somma(a, INV, "asciuga"), somma(a, INV, "ore")], est = [somma(a, EST, "bagna"), somma(a, EST, "ore")];
    c2.append(cifra(fmt(inv[0]), "ore", `su ${fmt(inv[1])}: da novembre a marzo aprire asciuga`, `con ${fmt(v.ti, 1)} °C e ${fmt(v.ur)} % in stanza`),
      cifra(fmt(est[0]), "ore", `su ${fmt(est[1])}: da giugno a settembre aprire bagna`, `con ${fmt(v.tiEstate, 1)} °C e ${fmt(v.urEstate)} % in stanza`));
    box.append(c2, h("p", "aiuto", "Conta il vapore nell'aria, non l'umidità relativa del bollettino: d'inverno anche l'aria di una giornata piovosa, una volta scaldata, è secca. D'estate succede il contrario, e in cantina ancora di più: aprire nelle ore calde porta acqua sui muri freschi."));
    box.append(grafico("grafico-finestre", "Ore in cui aprire asciuga o bagna", { unita: "ore", descrizione: "Ore all'anno in cui l'aria esterna asciuga o bagna, mese per mese",
      colonne: [{ nome: "aprire asciuga", colore: "--serie-1", valori: a.map((x) => x.asciuga) }, { nome: "aprire bagna", colore: "--serie-2", valori: a.map((x) => x.bagna) }] }));

    // 3. ricambio e deumidificatore
    box.append(h("h3", null, "Quanto ricambiare l'aria"));
    const freddi = INV.map((m) => ric[m - 1]), peggiore = freddi.every((x) => x.n !== null) ? Math.max(...freddi.map((x) => x.n)) : null;
    const lit = Math.max(...ric.map((x) => x.litri)), ml = ric.findIndex((x) => x.litri === lit), c3 = h("div", "cifre");
    c3.append(cifra(peggiore === null ? "—" : fmt(peggiore * v.V), "m³/h", `di aria nuova da novembre a marzo per restare sotto ${artPc('il', fmt(v.urMax))} %`, peggiore === null ? "in almeno un mese l'aria esterna è già troppo umida" : `${fmt(peggiore, 2)} ricambi l'ora nel mese più difficile`),
      cifra(lit > 0 ? fmt(lit, 1) : "0", "litri/giorno", "da togliere con un deumidificatore", lit > 0 ? `nel mese peggiore (${MESI_INTERI[ml]})` : "ventilare basta tutto l'anno"));
    const viaM3 = a.map((x, i) => (ric[i].xi - x.xe) * 1000 / P.volume((C.MESI_ESTATE.includes(x.mese) ? v.interni.estate : v.interni.inverno).t, ric[i].xi, s.p));
    st.ris.viaM3 = viaM3;
    const TESTI = { basta: "basta così", ventilare: "apri di più", deumidificare: "apri e deumidifica", "fuori-umido": "deumidifica" };
    box.append(c3, tabella(["Mese", "Acqua portata via, g per m³", "UR col ricambio che hai %", "Aria nuova m³/h", "Ricambi l'ora", "Litri/giorno", "Che cosa fare"],
      a.map((x, i) => [MESI[i], fmt(viaM3[i], 1), fmt(ric[i].urBase), fmt(ric[i].portata), fmt(ric[i].n, 2), ric[i].litri > 0 ? fmt(ric[i].litri, 1) : "0", TESTI[ric[i].esito]]), "Quanto ricambiare l'aria", { 6: "cond-testo" }),
    h("p", "aiuto", `Medie del mese con ${fmt(v.G, 1)} kg di vapore al giorno in ${fmt(v.V)} m³. «Acqua portata via» è la differenza tra il vapore in un metro cubo d'aria di stanza ${artPc('al', fmt(v.urMax))} % e quello dell'aria che lo sostituisce: se è negativa, aprire non può bastare. I litri valgono al ricambio massimo che puoi fare o, se fuori è più umido, col solo ricambio che hai comunque.`));
    const b = h("button", "bottone secondario", "Scarica i risultati (CSV)"); b.type = "button"; b.id = "cond-csv"; b.addEventListener("click", scaricaCsv);
    const sc = h("div", "scarica"); sc.appendChild(b); box.appendChild(sc);
  }
  function scaricaCsv() {
    const { rischio: r, ventilazione: a, ricambio: c, valori: v } = st.ris, s = st.serie, e = st.rimedi.partenza;
    Q.csv(`eugenio-condensa-${Q.nomeFile(s.comune)}.csv`, [
      { titolo: "Condensa e muffa", righe: [...(s.sintetica ? [["ATTENZIONE", "DATI SINTETICI DI PROVA, non reali"]] : []), ["Comune", s.comune || ""], ["Serie", `${s.dal} – ${s.al}`], ["Fonte della serie", s.fonte], ["Licenza della serie", s.licenza],
        ["T in stanza (°C)", v.ti], ["UR in stanza (%)", v.ur], ["T in stanza giu-set (°C)", v.tiEstate], ["UR in stanza giu-set (%)", v.urEstate], ["Umidità in stanza", v.interni.modo === "produzione" ? "dal vapore prodotto" : "fissa"],
        ["fRsi della parete", v.f], ["T esterna dell'esito (°C)", v.te], ["T della parete (°C)", e.tsup], ["UR sulla parete (%)", e.urSup], ["fRsi necessario", e.fMuffa], ["Soglia della muffa (%)", v.soglia], ["Esito", ESITI[e.esito][0]],
        ["Vapore prodotto (kg/giorno)", v.G], ["Volume (m³)", v.V], ["Ricambio che c'è comunque (1/h)", v.nBase], ["Ricambio massimo (1/h)", v.nMax], ["UR da non superare (%)", v.urMax]] },
      { titolo: "Mese per mese", righe: [["Mese", "T esterna °C", "UR in stanza %", "T parete °C", "UR parete %", "UR massima in stanza %", "ore/anno a rischio", "ore/anno condensa", "esito", "ore/anno", "ore aprire asciuga", "ore aprire bagna", "acqua portata via al limite di UR g/m³",
        "UR col ricambio di base %", "aria nuova m³/h", "ricambi 1/h", "litri/giorno"], ...r.mesi.map((m, i) => [MESI[i], m.t, m.urInt, ...(m.sup ? [m.sup.tsup, m.sup.urSup, Math.min(100, m.sup.urMax)] : ["", "", ""]), m.oreMuffa, m.oreCondensa, m.sup ? ESITI[m.sup.esito][0] : "",
        a[i].ore, a[i].asciuga, a[i].bagna, st.ris.viaM3[i], c[i].urBase, c[i].portata, c[i].n, c[i].litri])] },
      { titolo: "Avvertenza", righe: [["Indicazione di rischio: non è una verifica di norma né una diagnosi sanitaria."]] }]);
  }

  // ------------------------------------------------------------------------------------------------ giro
  let attesa = 0;
  function calcola() {
    const v = leggi();
    $("cond-te").placeholder = modo() === "misura" ? "" : st.freddo ? `${fmt(st.freddo.t, 1)} (${MESI[st.freddo.mese - 1]})` : "0";
    $("cond-ti-estate").placeholder = st.estateFresca ? "20" : "26";
    esito(v); diagramma(v); risultati(v);
  }
  const programma = () => { clearTimeout(attesa); attesa = setTimeout(calcola, 150); };
  $("cond-parete").addEventListener("change", (e) => {
    const p = PARETI[Number(e.target.value)];
    if (e.target.value === "" || !p) return;
    $("cond-u").value = String(p[1]).replace(".", ","); $("cond-rsi").value = p[2]; $("cond-inerzia").value = String(p[3]);
  });
  $("cond-u").addEventListener("input", (e) => { if (e.isTrusted) $("cond-parete").value = ""; });
  document.querySelectorAll(".pannello .cond-passo").forEach((e) => { e.addEventListener("input", programma); e.addEventListener("change", programma); });
  S.su((d) => {
    st.serie = d.serie;
    if (d.serie) {
      const s = d.serie;
      D.pressione(s.p); D.titolo(`Condensa e muffa – ${d.comune}`);
      st.mese = GO.campiOrari(s).mese; st.anni = (s.n - s.mancanti) / 8766; st.clima = C.climaMensile(s.t, s.ur, st.mese);
      st.freddo = st.clima.filter((c) => c.ore).reduce((a, c) => (a && a.t <= c.t ? a : c), null);
      const e = st.clima.filter((c) => c.ore && C.MESI_ESTATE.includes(c.mese));
      st.estateFresca = e.length > 0 && e.reduce((a, c) => a + c.t, 0) / e.length < 18;
    } else { st.clima = null; st.freddo = null; st.estateFresca = false; D.titolo("Condensa e muffa"); }
    calcola();
  });
  calcola();
  window.EUGENIO_ARIA_PAGINA = { diagramma: D, scelta: S, risultati: () => st.ris, rimedi: () => st.rimedi, calcola };
})();
