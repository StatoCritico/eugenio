"use strict";
// Trattamento aria › Ore di funzionamento (14/11/2026). Invece dei soli punti di progetto estremi, la «nuvola» delle ore
// reali del comune (T a bulbo secco e UR della serie oraria) sul diagramma psicrometrico o di Mollier, in 4 gruppi di ore
// (gruppi_ore.js) con i loro colori; per ogni gruppo statistiche, condizioni di progetto al livello scelto (modificabili a
// mano), tabelle delle classi («metodo dei bin»: ore per classe di T da 2 K e di x da 1 g/kg) e ore dentro/fuori da una
// zona di comfort con le ore che chiedono riscaldamento, raffreddamento, umidificazione, deumidificazione.
//
// Parte pura (anche in node, per i test di parità con fase14-trattamento-aria/aria/ore.py): statistiche, classiT, classiX,
// matriceTX, zona. Tutte lavorano sugli indici delle ore di un gruppo (Uint32Array di gruppi_ore.filtra) e sui vettori x,
// h, twb di psicro.vettori (Float32Array, in cache per serie).
// (30/12/2026) giornata tipo di progetto, tabella BIN, brina sulla batteria esterna di una pompa di calore e avviso sulle
// condizioni irreali: calcoli in clima_aria.js. Con l'anno tipo le ore vengono da lì, le condizioni di progetto e la giornata
// tipo sempre dagli anni reali (serieReale).
// Parte nella pagina: passo 1 da scelta_aria.js, passo 2 gruppi_ore.js, diagramma da diagramma_aria.js.
(function (radice) {
  const P = radice.EUGENIO_PSICRO || (typeof require === "function" ? require("./psicro.js") : null);
  const ANNO = 8766;                                  // ore di un anno medio (bisestili compresi)
  const PASSO_T = 2, PASSO_X = 1;                     // K e g/kg

  // quantile con interpolazione lineare sui valori ordinati (come numpy.quantile e psicro.quantile)
  const quantile = (o, q) => P.quantile(o, q);

  // statistiche di un gruppo. i0 = primo indice della finestra «ultimi N anni» (gruppi_ore.inizioAnni), n = ore della serie
  function statistiche(t, ur, p, indici, i0 = 0, n = t.length, oreAnno = ANNO) {
    const V = P.vettori(t, ur, p), m = indici.length;
    const xs = new Float32Array(m), hs = new Float32Array(m);
    let k = 0, tMin = Infinity, tMax = -Infinity, sT = 0, sU = 0, wMax = -Infinity;
    for (let j = 0; j < m; j++) {
      const i = indici[j], x = V.x[i];
      if (!(x === x)) continue;
      const tt = t[i];
      if (tt < tMin) tMin = tt;
      if (tt > tMax) tMax = tt;
      sT += tt; sU += ur[i];
      xs[k] = x; hs[k] = V.h[i]; k++;
      const w = V.twb[i];
      if (w > wMax) wMax = w;
    }
    const periodo = Math.max(0, n - i0), anni = periodo / oreAnno;
    const X = xs.subarray(0, k).sort(), H = hs.subarray(0, k).sort();
    const q = (o, v, f) => (k ? quantile(o, v) * f : NaN);
    return {
      ore: k, anni, oreAnno: anni > 0 ? k / anni : NaN, quota: periodo ? k / periodo * 100 : NaN,
      tMin: k ? tMin : NaN, tMedia: k ? sT / k : NaN, tMax: k ? tMax : NaN, urMedia: k ? sU / k : NaN,
      x01: q(X, 0.01, 1000), x50: q(X, 0.5, 1000), x99: q(X, 0.99, 1000),
      h01: q(H, 0.01, 1), h50: q(H, 0.5, 1), h99: q(H, 0.99, 1),
      twbMax: k ? wMax : NaN,
    };
  }

  // classi di temperatura [da, a) di «passo» K: ore e valori medi coincidenti (UR, x g/kg, h, bulbo umido)
  function classiT(t, ur, p, indici, passo = PASSO_T) {
    const V = P.vettori(t, ur, p);
    let kMin = Infinity, kMax = -Infinity;
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j];
      if (!(V.x[i] === V.x[i])) continue;
      const c = Math.floor(t[i] / passo);
      if (c < kMin) kMin = c;
      if (c > kMax) kMax = c;
    }
    if (kMin > kMax) return [];
    const L = kMax - kMin + 1, ore = new Float64Array(L), sU = new Float64Array(L), sX = new Float64Array(L), sH = new Float64Array(L), sW = new Float64Array(L);
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j], x = V.x[i];
      if (!(x === x)) continue;
      const c = Math.floor(t[i] / passo) - kMin;
      ore[c]++; sU[c] += ur[i]; sX[c] += x; sH[c] += V.h[i]; sW[c] += V.twb[i];
    }
    const out = [];
    for (let c = 0; c < L; c++) {
      const o = ore[c];
      out.push({ da: (c + kMin) * passo, a: (c + kMin + 1) * passo, ore: o, ur: o ? sU[c] / o : NaN, x: o ? sX[c] / o * 1000 : NaN,
        h: o ? sH[c] / o : NaN, twb: o ? sW[c] / o : NaN });
    }
    return out;
  }

  // classi di umidità specifica [da, a) di «passo» g/kg: ore e T, UR, h medie coincidenti
  function classiX(t, ur, p, indici, passo = PASSO_X) {
    const V = P.vettori(t, ur, p);
    let kMin = Infinity, kMax = -Infinity;
    for (let j = 0; j < indici.length; j++) {
      const x = V.x[indici[j]];
      if (!(x === x)) continue;
      const c = Math.floor(x * 1000 / passo);
      if (c < kMin) kMin = c;
      if (c > kMax) kMax = c;
    }
    if (kMin > kMax) return [];
    const L = kMax - kMin + 1, ore = new Float64Array(L), sT = new Float64Array(L), sU = new Float64Array(L), sH = new Float64Array(L);
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j], x = V.x[i];
      if (!(x === x)) continue;
      const c = Math.floor(x * 1000 / passo) - kMin;
      ore[c]++; sT[c] += t[i]; sU[c] += ur[i]; sH[c] += V.h[i];
    }
    const out = [];
    for (let c = 0; c < L; c++) {
      const o = ore[c];
      out.push({ da: (c + kMin) * passo, a: (c + kMin + 1) * passo, ore: o, t: o ? sT[c] / o : NaN, ur: o ? sU[c] / o : NaN, h: o ? sH[c] / o : NaN });
    }
    return out;
  }

  // tabella a doppia entrata: ore per classe di T (righe) e di x (colonne)
  function matriceTX(t, ur, p, indici, passoT = PASSO_T, passoX = PASSO_X) {
    const V = P.vettori(t, ur, p);
    let a = Infinity, b = -Infinity, c = Infinity, d = -Infinity;
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j], x = V.x[i];
      if (!(x === x)) continue;
      const kt = Math.floor(t[i] / passoT), kx = Math.floor(x * 1000 / passoX);
      if (kt < a) a = kt; if (kt > b) b = kt; if (kx < c) c = kx; if (kx > d) d = kx;
    }
    if (a > b) return { t: [], x: [], ore: [] };
    const nt = b - a + 1, nx = d - c + 1, ore = Array.from({ length: nt }, () => new Array(nx).fill(0));
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j], x = V.x[i];
      if (!(x === x)) continue;
      ore[Math.floor(t[i] / passoT) - a][Math.floor(x * 1000 / passoX) - c]++;
    }
    return { t: Array.from({ length: nt }, (_, k) => (a + k) * passoT), x: Array.from({ length: nx }, (_, k) => (c + k) * passoX), ore };
  }

  // zona di comfort (rettangolo T–UR, limiti compresi). Regole semplici, ora per ora:
  //  - T sotto tMin → riscaldamento, sopra tMax → raffreddamento (sensibile, a x costante, fino al limite più vicino);
  //  - l'UR alla temperatura così raggiunta (stessa pressione del vapore: UR·psat(T)/psat(Tc)) sotto urMin →
  //    umidificazione, sopra urMax → deumidificazione;
  //  - «nella zona» = nessuno dei quattro trattamenti. Un'ora può chiedere due trattamenti (es. riscaldare e umidificare).
  function zona(t, ur, p, indici, z) {
    const V = P.vettori(t, ur, p);
    const tMin = +z.tMin, tMax = +z.tMax, uMin = +z.urMin, uMax = +z.urMax;
    const lMin = P.lnPsat(tMin), lMax = P.lnPsat(tMax);
    let ore = 0, dentro = 0, risc = 0, raff = 0, umid = 0, deum = 0;
    for (let j = 0; j < indici.length; j++) {
      const i = indici[j];
      if (!(V.x[i] === V.x[i])) continue;
      ore++;
      const T = t[i], U = Math.min(ur[i], 100);
      let Uc = U, fatto = false;
      if (T < tMin) { risc++; fatto = true; Uc = U * Math.exp(P.lnPsat(T) - lMin); }
      else if (T > tMax) { raff++; fatto = true; Uc = U * Math.exp(P.lnPsat(T) - lMax); }
      if (Uc < uMin) { umid++; fatto = true; } else if (Uc > uMax) { deum++; fatto = true; }
      if (!fatto) dentro++;
    }
    return { ore, dentro, fuori: ore - dentro, riscaldare: risc, raffreddare: raff, umidificare: umid, deumidificare: deum };
  }

  // l'anno tipo ha 8.760 ore, non quelle di un anno medio: le sue ore all'anno sono proprio quelle contate
  const oreAnnoDi = (s) => (s.annoTipo ? s.n : ANNO);

  const API = { ANNO, PASSO_T, PASSO_X, statistiche, classiT, classiX, matriceTX, zona };
  radice.EUGENIO_ARIA_ORE = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof document === "undefined") return;

  // ==================================================================== la pagina
  const GO = window.EUGENIO_GRUPPI_ORE, SA = window.EUGENIO_SCELTA_ARIA, CA = window.EUGENIO_CLIMA_ARIA, GR = window.EUGENIO_GRAFICI;
  const $ = (id) => document.getElementById(id);
  // migliaia sempre col punto (anche 2.485, come 14.633)
  const fmt = (n, d = 0) => (Number.isFinite(n) ? EUGENIO_NUMERI.formato(n, d) : "—");
  const meno = (s) => String(s).replace(/^-/, "−");
  const fmtS = (n, d = 0) => meno(fmt(n, d));
  function h(tag, cls, testo) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (testo !== undefined && testo !== null) e.textContent = testo;
    return e;
  }
  const titolo = "Ore di funzionamento";
  // nomi dei colori di stampa delle serie 1–4 (tema chiaro), per la fascia delle immagini
  const NOMI_COLORI = ["rosso mattone", "blu", "ocra", "magenta", "verde", "grigio"];
  const INIZIALI = [
    { preset: "estate", anni: 5, nome: "Estate, ultimi 5 anni" },
    { preset: "inverno", anni: 5, nome: "Inverno, ultimi 5 anni" },
    { preset: "estate", anni: 20, nome: "Estate, ultimi 20 anni" },
    { preset: "inverno", anni: 20, nome: "Inverno, ultimi 20 anni" },
  ];
  const RAGGI = [["piccoli", 0.7], ["medi", 1], ["grandi", 1.6]];
  const TRASP = [0.35, 0.6, 1, 1.7, 3];                // fattori sulla trasparenza automatica (indice 2 = automatica)
  const MAX_RIGHE_CSV = 100000;

  const st = {
    raggio: 1, trasp: 2, modo: "punti",
    zona: { tMin: 20, tMax: 26, urMin: 30, urMax: 60 }, mostraZona: true, mostraProgetto: true,
    modifiche: new Map(),          // gruppo → { firma, valori modificati a mano }
    manuale: false,                // l'utente ha scelto a mano gli anni del passo 1: non li cambio più da solo
    prima: new Map(),              // gruppo → { anni, mostra } dell'evento precedente
    nomi: new Map(),               // gruppo → nome scritto dalla pagina (null = scritto dall'utente)
    ris: null, attesa: 0, vista: "confronto", nuvole: [],
    giornata: { ore: "anno", giorni: CA.GIORNI, mostra: true, ris: null },          // giornata tipo di progetto
    bin: { ore: "anno", mese: 0, testo: CA.FASCE.map((f) => f.join("-")).join(", "), fasce: CA.FASCE, ris: null },
    brina: { ore: "anno", ...CA.BRINA, mostra: true, ris: null },
  };
  const cache = { stat: new Map(), prog: new Map(), serie: null, reale: null };
  const ORE = /^(anno|g\d+)$/;
  // (20/11/2026) collegamento a questa simulazione: aspetto della nuvola, zona di comfort, punti di progetto e tabella delle
  // classi dall'indirizzo (comune, anni, livello, gruppi e diagramma li leggono i moduli comuni). Non vanno nell'indirizzo
  // le condizioni di progetto corrette a mano (tornano quelle dei dati).
  {
    const q = new URLSearchParams(location.search);
    if (q.get("nuvola") === "densita") st.modo = "densita";
    if (RAGGI.some(([, v]) => String(v) === q.get("raggio"))) st.raggio = Number(q.get("raggio"));
    if (/^\d$/.test(q.get("trasp") || "") && +q.get("trasp") < TRASP.length) st.trasp = Number(q.get("trasp"));
    const z = (q.get("comfort") || "").split("*").map((x) => Number(x.replace(",", ".")));
    if (z.length === 4 && z.every(Number.isFinite)) st.zona = { tMin: z[0], tMax: z[1], urMin: z[2], urMax: z[3] };
    if (q.has("vedi_comfort")) st.mostraZona = q.get("vedi_comfort") !== "0";
    if (q.has("vedi_progetto")) st.mostraProgetto = q.get("vedi_progetto") !== "0";
    if (/^(confronto|g\d+)$/.test(q.get("tabella") || "")) st.vista = q.get("tabella");
    for (const [k, v] of [["giornata", st.giornata], ["bin_ore", st.bin], ["brina_ore", st.brina]]) if (ORE.test(q.get(k) || "")) v.ore = q.get(k);
    const ng = Number(q.get("giornata_giorni"));
    if (Number.isInteger(ng) && ng >= 1 && ng <= 100) st.giornata.giorni = ng;
    if (q.get("vedi_giornata") === "0") st.giornata.mostra = false;
    if (q.has("bin_fasce")) { const f = CA.leggiFasce(q.get("bin_fasce")); if (!f.errore) Object.assign(st.bin, { testo: q.get("bin_fasce"), fasce: f.fasce }); }
    if (/^(\d|1[0-2])$/.test(q.get("bin_mese") || "")) st.bin.mese = Number(q.get("bin_mese"));
    const b = (q.get("brina") || "").split("*").map((x) => (x === "" ? NaN : Number(x.replace(",", "."))));
    if (b.length === 3 && brinaValida({ tMin: b[0], tMax: b[1], urMin: b[2] })) Object.assign(st.brina, { tMin: b[0], tMax: b[1], urMin: b[2] });
    if (q.get("vedi_brina") === "0") st.brina.mostra = false;
  }
  if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
    chiavi: ["nuvola", "raggio", "trasp", "comfort", "vedi_comfort", "vedi_progetto", "tabella", "giornata", "giornata_giorni", "vedi_giornata",
      "bin_ore", "bin_fasce", "bin_mese", "brina", "brina_ore", "vedi_brina"],
    principali: [],
    leggi: () => ({
      nuvola: st.modo === "densita" ? "densita" : null, raggio: st.raggio === 1 ? null : st.raggio, trasp: st.trasp === 2 ? null : st.trasp,
      comfort: [st.zona.tMin, st.zona.tMax, st.zona.urMin, st.zona.urMax].join("*"),
      vedi_comfort: st.mostraZona ? null : "0", vedi_progetto: st.mostraProgetto ? null : "0",
      tabella: st.vista === "confronto" ? null : st.vista,
      giornata: st.giornata.ore === "anno" ? null : st.giornata.ore, giornata_giorni: st.giornata.giorni === CA.GIORNI ? null : st.giornata.giorni,
      vedi_giornata: st.giornata.mostra ? null : "0", bin_ore: st.bin.ore === "anno" ? null : st.bin.ore,
      bin_fasce: JSON.stringify(st.bin.fasce) === JSON.stringify(CA.FASCE) ? null : st.bin.fasce.map((f) => f.join("-")).join(","),
      bin_mese: st.bin.mese || null, brina_ore: st.brina.ore === "anno" ? null : st.brina.ore, vedi_brina: st.brina.mostra ? null : "0",
      brina: [["tMin", CA.BRINA.tMin], ["tMax", CA.BRINA.tMax], ["urMin", CA.BRINA.urMin]].every(([k, v]) => st.brina[k] === v) ? null : [st.brina.tMin, st.brina.tMax, st.brina.urMin].join("*"),
    }),
  });

  // ---------------------------------------------------------------- moduli comuni
  const D = window.EUGENIO_DIAGRAMMA_ARIA.crea($("diagramma-aria"), {
    titolo,
    nomeFile: () => "eugenio-aria-ore",
    avviso: () => (S && S.serie() && S.serie().sintetica ? "Dati sintetici di prova, non reali." : ""),
    fonti: () => righeFonti(),
  });
  const S = SA.crea({ mappa: "#mappa", passo: "#scelta-aria", annoTipo: true, quota: true });
  const G = GO.crea($("aria-gruppi"), { iniziali: INIZIALI });
  // la serie del passo 1 deve coprire gli anni dei gruppi visibili: la porto subito al massimo che serve (prima che parta il
  // primo caricamento, così non si scarica due volte)
  // (20/11/2026) aperta da un collegamento con ?anni=: gli anni scelti valgono come scelti a mano (non si alzano da soli)
  const anniDalLink = new URLSearchParams(location.search).has("anni");
  if (anniDalLink) { st.manuale = true; G.gruppi().forEach((g) => st.prima.set(g.id, { anni: g.anni, mostra: g.mostra })); }
  {
    const serve = anniNecessari(G.visibili());
    if (!anniDalLink && serve && rango(serve) > rango(S.anni())) S.anni(serve);
  }
  const L = SA.livelloProgetto("#aria-livello", { titolo: "Livello delle condizioni di progetto" });

  // legenda propria (dentro quella del modulo, che la pagina riempie: i gruppi hanno già «Mostra») e aspetto della nuvola
  const boxLegenda = D.elemento.querySelector(".aria-legenda");
  const aspetto = h("div", "aria-ore-aspetto");
  boxLegenda.after(aspetto);
  costruisciAspetto();

  // ---------------------------------------------------------------- anni della serie e dei gruppi
  function rango(a) { return a === 0 ? Infinity : a; }
  // anni che servono: il massimo dei gruppi visibili; «tutta la serie caricata» (0) non chiede niente
  function anniNecessari(gr) { return gr.reduce((m, g) => (g.anni && g.anni > m ? g.anni : m), 0); }
  const testoAnni = (a) => (a === 0 ? "tutta la serie" : a === 1 ? "ultimo anno" : `ultimi ${a} anni`);
  $("aria-anni").addEventListener("change", () => { st.manuale = true; st.notaAlzata = ""; });

  function controllaAnni(gr) {
    let cambiato = false;
    gr.forEach((g) => { const p = st.prima.get(g.id); if (!p || p.anni !== g.anni || p.mostra !== g.mostra) cambiato = true; st.prima.set(g.id, { anni: g.anni, mostra: g.mostra }); });
    const vis = gr.filter((g) => g.mostra), serve = anniNecessari(vis), caricati = S.anni();
    const box = $("aria-ore-nota-anni");
    box.innerHTML = "";
    if (!serve || rango(serve) <= rango(caricati)) { if (st.notaAlzata) box.textContent = st.notaAlzata; return; }
    const chi = vis.filter((g) => g.anni && rango(g.anni) > rango(caricati)).map((g) => `«${g.nome}»`).join(", ");
    if (cambiato || !st.manuale) {
      st.manuale = false;
      st.notaAlzata = `Ho portato la serie del passo 1 a «${testoAnni(serve)}», perché ${chi} ${chi.includes(",") ? "li chiedono" : "li chiede"}.`;
      box.textContent = st.notaAlzata;
      S.anni(serve);
      return;
    }
    box.append(`La serie del passo 1 è «${testoAnni(caricati)}»: ${chi} ${chi.includes(",") ? "chiedono" : "chiede"} ${testoAnni(serve)} e per ora ${chi.includes(",") ? "usano" : "usa"} la serie caricata. `);
    const b = h("button", "bottone secondario piccolo", `Carica ${testoAnni(serve)}`);
    b.type = "button";
    b.addEventListener("click", () => { st.manuale = false; st.notaAlzata = ""; box.textContent = ""; S.anni(serve); });
    box.appendChild(b);
  }

  // nomi automatici: un nome scritto dalla pagina (es. «Estate, ultimi 5 anni») segue i cambi del gruppo; uno scritto
  // dall'utente resta com'è
  // Con l'anno tipo le ore del gruppo sono quelle dell'anno tipo; gli anni scelti restano per le condizioni di progetto
  function nomeAuto(d, tipo = !!(S && S.annoTipo())) {
    const da = GO.leggiData(d.da), a = GO.leggiData(d.a);
    let per = { "601|930": "Estate", "1101|331": "Inverno", "101|1231": "Tutto l'anno" }[`${da}|${a}`];
    if (!per) {
      const z = Object.entries(GO.ZONE).find(([, v]) => GO.leggiData(v[0]) === da && GO.leggiData(v[1]) === a);
      per = z ? `Inverno (zona ${z[0]})` : `${d.da}–${d.a}`;
    }
    const tutte = (+d.oraDa === +d.oraA) || (+d.oraDa === 0 && +d.oraA === 24), fer = d.giorni === "feriali";
    const ore = tutte ? (fer ? "feriali" : "") : (+d.oraDa === 8 && +d.oraA === 18 && fer) ? "ore d'ufficio" : `ore ${d.oraDa}–${d.oraA}${fer ? " feriali" : ""}`;
    const anni = testoAnni(d.anni).replace("tutta la serie", "tutta la serie caricata");
    return [per, tipo ? `anno tipo (progetto: ${anni})` : anni, ore].filter(Boolean).join(", ");
  }
  function nomiAutomatici(gr) {
    let rinomina = false;
    const campi = G.elemento.querySelectorAll(".aria-gruppo");
    gr.forEach((g, i) => {
      const nuovo = nomeAuto(g);
      const auto = st.nomi.has(g.id) ? g.nome === st.nomi.get(g.id) : g.nome === nomeAuto(g, true) || g.nome === nomeAuto(g, false) || INIZIALI.some((x) => x.nome === g.nome);
      if (auto && g.nome !== nuovo && campi[i]) {
        const inp = campi[i].querySelector(".aria-gruppo-nome");
        inp.value = nuovo; inp.dispatchEvent(new Event("input"));
        rinomina = true;
      }
      st.nomi.set(g.id, auto ? nuovo : null);
    });
    return rinomina;
  }

  // ---------------------------------------------------------------- nuvole, zona, punti di progetto
  const colore = (g) => g.colore;
  function alfa(n) {
    const dpr = window.devicePixelRatio || 1, r = st.raggio * dpr;
    let nucleo = 1;
    if (r > 0.75) { nucleo = 0; const R = Math.ceil(r); for (let y = -R; y <= R; y++) for (let x = -R; x <= R; x++) if (x * x + y * y <= r * r + 0.25) nucleo++; }
    const auto = Math.max(0.03, Math.min(0.9, 25 / Math.sqrt(Math.max(1, n)))) / Math.sqrt(nucleo);
    return Math.max(0.004, Math.min(1, auto * TRASP[st.trasp]));
  }
  function disegnaNuvole() {
    st.nuvole.forEach((n) => D.togli(n));
    st.nuvole = [];
    const s = S.serie();
    if (s) {
      const V = P.vettori(s.t, s.ur, s.p);
      // prima i gruppi con più anni (le nuvole lunghe stanno sotto, quelle corte sopra): a parità, nell'ordine dei gruppi
      const vis = G.gruppi().filter((g) => g.mostra && g.indici.length);
      vis.sort((a, b) => rango(b.anni) - rango(a.anni) || a.indice - b.indice);
      vis.forEach((g) => {
        const nome = `nuvola-${g.id}`;
        D.nuvola(nome, colore(g), { t: s.t, x: V.x, indici: g.indici },
          { etichetta: g.nome, legenda: false, raggio: st.raggio, alpha: alfa(g.indici.length), modo: st.modo === "densita" ? "densita" : "punti", cella: 4 });
        st.nuvole.push(nome);
      });
    }
    legenda();
  }
  function disegnaZona() {
    D.togli("zona-comfort");
    const z = st.zona;
    if (st.mostraZona && S.serie() && zonaValida(z))
      D.zona("zona-comfort", { tMin: z.tMin, tMax: z.tMax, urMin: z.urMin, urMax: z.urMax }, { colore: "var(--serie-5)", alpha: 0.12, tratteggio: [6, 3], etichetta: "Zona di comfort", legenda: false });
    legenda();
  }
  const zonaValida = (z) => [z.tMin, z.tMax, z.urMin, z.urMax].every(Number.isFinite) && z.tMin < z.tMax && z.urMin < z.urMax && z.urMin >= 0 && z.urMax <= 100;
  function disegnaProgetto() {
    D.strati().filter((x) => x.nome.startsWith("progetto-")).forEach((x) => D.togli(x.nome));
    if (st.mostraProgetto && st.ris && S.serie()) {
      st.ris.gruppi.forEach((r) => {
        if (!r.mostra || !r.progetto || !r.progetto.inverno) return;
        const v = valoriProgetto(r);
        const n = r.indice + 1;
        if (Number.isFinite(v.invT) && Number.isFinite(v.invUR))
          D.punto(`progetto-i-${r.id}`, { t: v.invT, ur: Math.min(100, v.invUR) }, { colore: r.colore, simbolo: "quadrato", etichetta: `${n} inv.`, posizione: ["l", "t", "b", "r"][r.indice % 4], legenda: false });
        const se = statoEstate(v);
        if (se) D.punto(`progetto-e-${r.id}`, { t: se.t, x: se.x }, { colore: r.colore, simbolo: "rombo", etichetta: `${n} est.`, posizione: ["t", "r", "b", "l"][r.indice % 4], legenda: false });
      });
    }
    legenda();
  }
  function statoEstate(v) {
    const s = S.serie();
    if (!s || !Number.isFinite(v.estT) || !Number.isFinite(v.estTwb)) return null;
    try { return P.stato(v.estT, { twb: Math.min(v.estT, v.estTwb) }, s.p); } catch (e) { return null; }
  }

  // legenda: un rigo per gruppo (casella = «Mostra» del gruppo), zona, punti di progetto
  function legenda() {
    boxLegenda.innerHTML = "";
    const s = S.serie();
    G.gruppi().forEach((g, i) => {
      const l = h("label", "casella aria-voce-legenda");
      const c = document.createElement("input"); c.type = "checkbox"; c.checked = g.mostra;
      c.setAttribute("aria-label", `Mostra il gruppo ${i + 1}: ${g.nome}`);
      c.addEventListener("change", () => {
        const mc = G.elemento.querySelectorAll(".aria-gruppo")[i]?.querySelector(".aria-mostra input");
        if (mc) { mc.checked = c.checked; mc.dispatchEvent(new Event("change")); }
      });
      const camp = h("span", "aria-segno aria-segno-nuvola"); camp.setAttribute("aria-hidden", "true");
      camp.style.setProperty("--colore-strato", g.colore);
      l.append(c, camp, ` ${g.nome}`);
      if (s) l.appendChild(h("span", "aria-nota-legenda", ` (${fmt(g.indici.length)} ore)`));
      boxLegenda.appendChild(l);
    });
    if (s) {
      const voce = (testo, cls, col, val, f) => {
        const l = h("label", "casella aria-voce-legenda");
        const c = document.createElement("input"); c.type = "checkbox"; c.checked = val;
        c.addEventListener("change", () => f(c.checked));
        const camp = h("span", `aria-segno ${cls}`); camp.setAttribute("aria-hidden", "true");
        camp.style.setProperty("--colore-strato", col);
        l.append(c, camp, ` ${testo}`);
        boxLegenda.appendChild(l);
      };
      if (zonaValida(st.zona)) voce(`Zona di comfort ${fmt(st.zona.tMin, 1).replace(",0", "")}–${fmt(st.zona.tMax, 1).replace(",0", "")} °C, UR ${fmt(st.zona.urMin)}–${fmt(st.zona.urMax)} %`, "aria-segno-zona", "var(--serie-5)", st.mostraZona, (v) => { st.mostraZona = v; $("ore-zona-mostra").checked = v; disegnaZona(); });
      voce("Punti di progetto (■ inverno, ◆ estate)", "aria-segno-punto", "var(--tenue)", st.mostraProgetto, (v) => { st.mostraProgetto = v; $("ore-progetto-mostra").checked = v; disegnaProgetto(); });
      if (st.giornata.ris) voce("Giornata tipo di progetto (blu estate, rosso inverno)", "aria-segno-linea", "var(--ore-estate)", st.giornata.mostra, (v) => { st.giornata.mostra = v; $("ore-giornata-mostra").checked = v; disegnaGiornata(); });
      if (brinaValida(st.brina)) voce(`Zona della brina sulla batteria esterna ${fmtS(st.brina.tMin)}…${fmtS(st.brina.tMax)} °C, UR da ${fmt(st.brina.urMin)} %`, "aria-segno-zona", "var(--serie-6)", st.brina.mostra, (v) => { st.brina.mostra = v; $("ore-brina-mostra").checked = v; disegnaBrina(); });
    }
    boxLegenda.hidden = !boxLegenda.childElementCount;
  }

  function costruisciAspetto() {
    aspetto.innerHTML = "";
    const riga = h("div", "aria-ore-aspetto-riga");
    // punti / densità
    const gm = h("div", "aria-vista aria-ore-modo"); gm.setAttribute("role", "group"); gm.setAttribute("aria-label", "Come disegnare le ore");
    [["punti", "Punti", "Un punto per ora, più pieno dove le ore si addensano"], ["densita", "Densità", "Celle colorate secondo quante ore ci cadono (scala logaritmica)"]].forEach(([k, t, ti]) => {
      const b = h("button", "bottone secondario piccolo", t); b.type = "button"; b.dataset.nuvola = k; b.title = ti;
      b.setAttribute("aria-pressed", String(st.modo === k));
      b.addEventListener("click", () => { st.modo = k; gm.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.nuvola === k))); disegnaNuvole(); });
      gm.appendChild(b);
    });
    const lr = h("label", "aria-campo"); lr.append(h("span", null, "Punti"));
    const sr = h("select"); sr.id = "ore-raggio";
    RAGGI.forEach(([t, v]) => { const o = h("option", null, t); o.value = String(v); sr.appendChild(o); });
    sr.value = String(st.raggio);
    sr.addEventListener("change", () => { st.raggio = +sr.value; disegnaNuvole(); });
    lr.appendChild(sr);
    const lt = h("label", "aria-campo aria-ore-trasp"); lt.append(h("span", null, "Trasparenza"));
    const rt = document.createElement("input"); rt.type = "range"; rt.min = "0"; rt.max = String(TRASP.length - 1); rt.step = "1"; rt.value = String(st.trasp); rt.id = "ore-trasp";
    const tt = () => ["molto trasparenti", "più trasparenti", "automatica", "più piene", "molto piene"][+rt.value];
    rt.setAttribute("aria-valuetext", tt());
    let att = 0;
    rt.addEventListener("input", () => { rt.setAttribute("aria-valuetext", tt()); clearTimeout(att); att = setTimeout(() => { st.trasp = +rt.value; disegnaNuvole(); }, 80); });
    lt.appendChild(rt);
    riga.append(gm, lr, lt);
    aspetto.append(riga, h("p", "aiuto aria-ore-aspetto-nota", "Le nuvole con più anni sono disegnate sotto, quelle con meno anni sopra: dove si sovrappongono si vede il colore del gruppo più corto. Passa il mouse sul diagramma per contare le ore di ogni gruppo in quel punto."));
  }

  // ---------------------------------------------------------------- calcoli dei risultati (con copie per gruppo)
  const firma = (g) => JSON.stringify([g.anni, g.da, g.a, g.oraDa, g.oraA, g.giorni]);
  function calcola() {
    const s = S.serie();
    if (!s) { st.ris = null; return null; }
    const sr = S.serieReale() || s;                   // condizioni di progetto: sempre dagli anni reali
    if (cache.serie !== s || cache.reale !== sr) { cache.serie = s; cache.reale = sr; cache.stat.clear(); cache.prog.clear(); }
    const Lv = L.valori(), lk = `${Lv.inverno}|${Lv.estate}`, zk = JSON.stringify(st.zona);
    const gruppi = G.gruppi().map((g) => {
      const f = firma(g);
      let c = cache.stat.get(f);
      if (!c) {
        const i0 = GO.inizioAnni(s, g.anni);
        c = { i0, stat: statistiche(s.t, s.ur, s.p, g.indici, i0, s.n, oreAnnoDi(s)), classiT: classiT(s.t, s.ur, s.p, g.indici), classiX: classiX(s.t, s.ur, s.p, g.indici), zone: new Map() };
        cache.stat.set(f, c);
      }
      let pr = cache.prog.get(`${f}|${lk}`);
      if (!pr) { pr = P.condizioniProgetto(sr.t, sr.ur, sr.p, { inverno: Lv.inverno, estate: Lv.estate, indici: sr === s ? g.indici : GO.filtra(sr, g) }); cache.prog.set(`${f}|${lk}`, pr); }
      let zr = c.zone.get(zk);
      if (!zr && zonaValida(st.zona)) { zr = zona(s.t, s.ur, s.p, g.indici, st.zona); c.zone.set(zk, zr); }
      return { id: g.id, indice: g.indice, nome: g.nome, mostra: g.mostra, colore: g.colore, def: g, indici: g.indici, ...c, progetto: pr, zona: zr || null, firmaProgetto: `${f}|${lk}` };
    });
    st.ris = { serie: s, reale: sr, livelli: Lv, gruppi };
    return st.ris;
  }
  function pianifica(subito) {
    clearTimeout(st.attesa);
    const fai = () => {
      const a = performance.now();
      calcola();
      mostraRisultati();
      disegnaProgetto();
      mostraBin();
      mostraBrina();
      st.msCalcolo = performance.now() - a;
    };
    if (subito) fai(); else st.attesa = setTimeout(fai, 150);
  }

  // valori di progetto: dai dati, o quelli scritti a mano (che valgono finché non cambiano gruppo, serie o livello)
  function valoriProgetto(r) {
    const c = r.progetto, base = c && c.inverno ? { invT: c.inverno.t, invUR: c.inverno.ur, estT: c.estate.t, estTwb: c.estate.twb } : {};
    const m = st.modifiche.get(r.id);
    if (m && m.firma === r.firmaProgetto && m.serie === st.ris.serie) return { ...base, ...m.valori };
    return base;
  }

  // ---------------------------------------------------------------- tabelle
  function tabella(testa, righe, opz = {}) {
    const box = h("div", "tabella-scorre");
    const t = h("table", `mensili aria-ore-tabella${opz.cls ? ` ${opz.cls}` : ""}`);
    if (opz.didascalia) t.appendChild(h("caption", "solo-lettori", opz.didascalia));
    const th = h("thead"), tr = h("tr");
    testa.forEach((c) => { const e = h("th"); e.scope = "col"; if (c instanceof Node) e.appendChild(c.cloneNode(true)); else e.textContent = c; tr.appendChild(e); });
    th.appendChild(tr); t.appendChild(th);
    const tb = h("tbody");
    righe.forEach((r) => {
      const tr2 = h("tr");
      r.forEach((c, i) => {
        const e = h(i === 0 ? "th" : "td");
        if (i === 0) e.scope = "row";
        if (c instanceof Node) e.appendChild(c); else e.textContent = c;
        tr2.appendChild(e);
      });
      tb.appendChild(tr2);
    });
    t.appendChild(tb); box.appendChild(t);
    return box;
  }
  function testaGruppo(r) {
    const s = h("span", "aria-ore-testa");
    const c = h("span", "aria-campione"); c.style.background = r.colore; c.setAttribute("aria-hidden", "true");
    s.append(c, h("span", null, r.nome));
    if (!r.mostra) s.appendChild(h("small", null, " (nascosto)"));
    return s;
  }

  function mostraRisultati() {
    const boxS = $("ore-stat"), box = $("aria-risultati"), boxZ = $("ore-zona-risultati");
    const r = st.ris;
    $("passo-risultati").hidden = !r;
    $("passo-zona").hidden = !r;
    if (!r) { boxS.innerHTML = ""; box.innerHTML = ""; boxZ.innerHTML = ""; return; }
    const s = r.serie, gr = r.gruppi;
    boxS.innerHTML = ""; box.innerHTML = "";
    const testa = ["", ...gr.map(testaGruppo)];
    boxS.appendChild(h("p", "aiuto", `${s.sintetica ? "Dati sintetici di prova" : `Serie oraria di ${s.comune || "comune"}`}: ogni colonna è un gruppo di ore del passo 2. Le statistiche contano solo le ore con temperatura e umidità; «ore l'anno» = ore del gruppo divise per gli anni della sua finestra (anno medio di ${fmt(ANNO)} ore).`));
    if (s.annoTipo) boxS.appendChild(h("p", "messaggio", "Statistiche, classi, zona di comfort, BIN e brina sono sull'anno tipo: i gruppi che cambiano solo per il numero di anni danno gli stessi numeri. Le condizioni di progetto e la giornata tipo di progetto restano sugli anni reali."));

    // statistiche
    const R = (nome, f, d) => [nome, ...gr.map((g) => fmtS(f(g.stat), d))];
    boxS.appendChild(tabella(testa, [
      R("Ore (totale)", (x) => x.ore, 0),
      R("Anni della finestra", (x) => x.anni, 1),
      R("Ore l'anno (media)", (x) => x.oreAnno, 0),
      R("Quota dell'anno (%)", (x) => x.quota, 1),
      R("T minima (°C)", (x) => x.tMin, 1),
      R("T media (°C)", (x) => x.tMedia, 1),
      R("T massima (°C)", (x) => x.tMax, 1),
      R("UR media (%)", (x) => x.urMedia, 0),
      R("x: 1° percentile (g/kg)", (x) => x.x01, 2),
      R("x: mediana (g/kg)", (x) => x.x50, 2),
      R("x: 99° percentile (g/kg)", (x) => x.x99, 2),
      R("h: 1° percentile (kJ/kg)", (x) => x.h01, 1),
      R("h: mediana (kJ/kg)", (x) => x.h50, 1),
      R("h: 99° percentile (kJ/kg)", (x) => x.h99, 1),
      R("Bulbo umido massimo (°C)", (x) => x.twbMax, 1),
    ], { didascalia: "Statistiche delle ore di ogni gruppo", cls: "aria-ore-stat" }));

    // condizioni di progetto (modificabili)
    const Lv = r.livelli, pc = (v) => `${fmt(v, v % 1 ? 1 : 0)} %`;
    box.appendChild(h("p", "aiuto", "Percentili calcolati sulle ore di ciascun gruppo. I campi si possono correggere a mano: i punti sul diagramma e il CSV usano i valori scritti; se cambi gruppo, serie o livello tornano quelli dei dati."));
    const campo = (rr, k, d, lim) => {
      const v = valoriProgetto(rr)[k];
      const inp = document.createElement("input");
      inp.type = "text"; inp.inputMode = "decimal"; inp.className = "aria-ore-campo"; inp.dataset.gruppo = rr.id; inp.dataset.campo = k;
      inp.value = Number.isFinite(v) ? fmt(v, d).replace(/\./g, "") : "";
      inp.setAttribute("aria-label", `${rr.nome}: ${{ invT: "temperatura invernale di progetto", invUR: "UR invernale di progetto", estT: "temperatura estiva di progetto", estTwb: "bulbo umido estivo di progetto" }[k]}`);
      const m = st.modifiche.get(rr.id);
      if (m && m.firma === rr.firmaProgetto && m.valori[k] !== undefined) inp.classList.add("modificato");
      inp.addEventListener("change", () => {
        const n = Number(inp.value.replace(",", "."));
        const ok = inp.value.trim() !== "" && Number.isFinite(n) && n >= lim[0] && n <= lim[1];
        inp.setAttribute("aria-invalid", ok ? "false" : "true");
        if (!ok) return;
        let mm = st.modifiche.get(rr.id);
        if (!mm || mm.firma !== rr.firmaProgetto || mm.serie !== st.ris.serie) { mm = { firma: rr.firmaProgetto, serie: st.ris.serie, valori: {} }; st.modifiche.set(rr.id, mm); }
        mm.valori[k] = n;
        mostraRisultati(); disegnaProgetto();
        const dopo = document.querySelector(`.aria-ore-campo[data-gruppo="${rr.id}"][data-campo="${k}"]`);
        if (dopo) dopo.focus();
      });
      return inp;
    };
    const deriv = (rr, f, d) => { const se = statoEstate(valoriProgetto(rr)); return se ? fmtS(f(se), d) : "—"; };
    const righeP = [
      [`Inverno ${pc(Lv.inverno)}: T (°C)`, ...gr.map((g) => (g.progetto.inverno ? campo(g, "invT", 1, [-60, 50]) : "—"))],
      ["Inverno: UR coincidente (%)", ...gr.map((g) => (g.progetto.inverno ? campo(g, "invUR", 0, [1, 100]) : "—"))],
      [`Estate ${pc(Lv.estate)}: T (°C)`, ...gr.map((g) => (g.progetto.inverno ? campo(g, "estT", 1, [-40, 60]) : "—"))],
      ["Estate: bulbo umido coincidente (°C)", ...gr.map((g) => (g.progetto.inverno ? campo(g, "estTwb", 1, [-40, 45]) : "—"))],
      ["Estate: UR (%)", ...gr.map((g) => deriv(g, (q) => q.ur, 0))],
      ["Estate: x (g/kg)", ...gr.map((g) => deriv(g, (q) => q.xg, 2))],
      ["Estate: h (kJ/kg)", ...gr.map((g) => deriv(g, (q) => q.h, 1))],
      [`Entalpia ${pc(Lv.estate)} (kJ/kg)`, ...gr.map((g) => (g.progetto.entalpia ? fmtS(g.progetto.entalpia.h, 1) : "—"))],
      [`Umidità specifica ${pc(Lv.estate)} (g/kg)`, ...gr.map((g) => (g.progetto.umidita ? fmt(g.progetto.umidita.xg, 2) : "—"))],
      ["… con la T media (°C)", ...gr.map((g) => (g.progetto.umidita ? fmtS(g.progetto.umidita.t, 1) : "—"))],
    ];
    box.appendChild(tabella(testa, righeP, { didascalia: "Condizioni di progetto di ogni gruppo", cls: "aria-ore-progetto" }));
    const rip = h("div", "aria-ore-azioni");
    const bR = h("button", "bottone secondario piccolo", "Ripristina dai dati"); bR.type = "button"; bR.id = "ore-ripristina";
    bR.disabled = !st.modifiche.size;
    bR.addEventListener("click", () => { st.modifiche.clear(); mostraRisultati(); disegnaProgetto(); });
    const lp = h("label", "casella aria-ore-casella");
    const cp = document.createElement("input"); cp.type = "checkbox"; cp.id = "ore-progetto-mostra"; cp.checked = st.mostraProgetto;
    cp.addEventListener("change", () => { st.mostraProgetto = cp.checked; disegnaProgetto(); });
    lp.append(cp, " Mostra i punti di progetto sul diagramma");
    rip.append(bR, lp);
    if (gr.some((g) => !g.progetto.inverno)) rip.appendChild(h("p", "aiuto", "Un gruppo con meno di 24 ore valide non ha condizioni di progetto."));
    box.appendChild(rip);
    const avvisi = avvisiProgetto(gr);
    if (avvisi.length) { const a = h("div", "messaggio attenzione"); a.id = "ore-irreale"; a.appendChild(h("span", null, avvisi.join(" "))); box.appendChild(a); }
    box.appendChild(vGiornata.box);
    mostraGiornata();

    // classi (metodo dei bin)
    box.appendChild(h("h3", null, "Ore per classe (metodo dei bin)"));
    box.appendChild(h("p", "aiuto", "Ore per classe di temperatura (2 K) e di umidità specifica (1 g/kg): servono per stimare l'energia delle batterie e le ore di funzionamento di ogni regime dell'UTA. Classe «da … a»: il primo valore è compreso, il secondo no."));
    const lv = h("label", "aria-campo aria-ore-vista"); lv.append(h("span", null, "Tabella"));
    const sv = h("select"); sv.id = "ore-vista";
    [["confronto", "Confronto dei gruppi (ore l'anno)"], ...gr.map((g) => [g.id, `Gruppo ${g.indice + 1}: ${g.nome} (valori medi)`])].forEach(([v, t]) => { const o = h("option", null, t); o.value = v; sv.appendChild(o); });
    if (st.vista !== "confronto" && !gr.some((g) => g.id === st.vista)) st.vista = "confronto";
    sv.value = st.vista;
    sv.addEventListener("change", () => { st.vista = sv.value; mostraRisultati(); const e = $("ore-vista"); if (e) e.focus(); });
    lv.appendChild(sv);
    box.appendChild(lv);
    box.append(...tabelleClassi(gr));

    // scaricamenti
    const sc = h("div", "scarica aria-ore-scarica");
    const b1 = h("button", "bottone secondario", "Statistiche e classi (CSV)"); b1.type = "button"; b1.id = "ore-csv";
    b1.addEventListener("click", scaricaStatistiche);
    const lg = h("label", "aria-campo"); lg.append(h("span", null, "Ore di un gruppo"));
    const sg = h("select"); sg.id = "ore-csv-gruppo";
    gr.forEach((g) => { const o = h("option", null, `Gruppo ${g.indice + 1}: ${g.nome}`); o.value = g.id; sg.appendChild(o); });
    lg.appendChild(sg);
    const b2 = h("button", "bottone secondario", "Ore del gruppo (CSV)"); b2.type = "button"; b2.id = "ore-csv-orario";
    b2.addEventListener("click", () => scaricaOre(sg.value));
    sc.append(b1, lg, b2);
    box.appendChild(sc);
    box.appendChild(h("p", "aiuto", `Il CSV delle ore ha una riga per ora (ora UTC e locale, T, UR, x, h, bulbo umido): al massimo ${fmt(MAX_RIGHE_CSV)} righe, le più recenti se il gruppo ne ha di più. L'immagine del diagramma si scarica sotto il diagramma (PNG o SVG, con i gruppi elencati nella fascia).`));
    const msg = h("div", "messaggio"); msg.id = "ore-msg"; msg.setAttribute("role", "status"); msg.setAttribute("aria-live", "polite");
    box.appendChild(msg);

    mostraZona(gr);
  }

  // coppie T/UR scritte a mano: si trovano nelle ore vere del comune? Solo un avviso, il calcolo va avanti
  function avvisiProgetto(gr) {
    const out = [], sr = st.ris.reale;
    gr.forEach((g) => {
      const m = st.modifiche.get(g.id);
      if (!m || m.firma !== g.firmaProgetto || m.serie !== st.ris.serie) return;
      const v = valoriProgetto(g), e = statoEstate(v);
      const inv = "invT" in m.valori || "invUR" in m.valori ? CA.avvisoPlausibile(sr, v.invT, v.invUR) : "";
      const est = e && ("estT" in m.valori || "estTwb" in m.valori) ? CA.avvisoPlausibile(sr, v.estT, Math.round(e.ur)) : "";
      if (inv) out.push(`${g.nome}, inverno. ${inv}`);
      if (est) out.push(`${g.nome}, estate. ${est}`);
    });
    return out;
  }

  // ---------------------------------------------------------------- comandi comuni: su quali ore
  // «anno» = tutta la serie caricata, altrimenti il gruppo; con reale = true le ore vengono dagli anni reali
  function oreDi(chi, reale) {
    const r = st.ris, s = reale ? r.reale : r.serie, g = r.gruppi.find((x) => x.id === chi);
    if (!g) return { s, indici: null, anni: s.n / oreAnnoDi(s), nome: s.annoTipo ? "tutto l'anno tipo" : "tutte le ore della serie", filtro: "01/01–31/12, ore 0–24, tutti i giorni" };
    return { s, indici: s === r.serie ? g.indici : GO.filtra(s, g.def), anni: (s.n - GO.inizioAnni(s, g.def.anni)) / oreAnnoDi(s), nome: g.nome, filtro: descriviGruppo(g) };
  }
  const testoMedia = (o) => (o.s.annoTipo ? "anno tipo" : `media di ${fmt(o.anni, Math.abs(o.anni - Math.round(o.anni)) < 0.05 ? 0 : 1)} anni`);
  function sceltaOre(id, etichetta, dove, suCambio) {
    const l = h("label", "aria-campo"), e = h("select");
    e.id = id; l.append(h("span", null, etichetta), e);
    e.addEventListener("change", () => { dove.ore = e.value; suCambio(); });
    return { l, aggiorna() {
      const voci = [["anno", "Tutto l'anno"], ...st.ris.gruppi.map((g) => [g.id, `Gruppo ${g.indice + 1}: ${g.nome}`])];
      if (!voci.some(([v]) => v === dove.ore)) dove.ore = "anno";
      e.replaceChildren(...voci.map(([v, t]) => { const o = h("option", null, t); o.value = v; return o; }));
      e.value = dove.ore;
    } };
  }
  function casella(id, testo, dove, suCambio) {
    const l = h("label", "casella aria-ore-casella"), c = document.createElement("input");
    c.type = "checkbox"; c.id = id; c.checked = dove.mostra;
    c.addEventListener("change", () => { dove.mostra = c.checked; suCambio(); });
    l.append(c, ` ${testo}`);
    return l;
  }
  function campoNumero(id, etichetta, valore, suCambio) {
    const l = h("label", "aria-campo"), i = document.createElement("input");
    i.type = "text"; i.inputMode = "decimal"; i.id = id; i.size = 5; i.value = fmt(valore, valore % 1 ? 1 : 0);
    i.addEventListener("input", () => {
      const v = Number(i.value.replace("−", "-").replace(",", "."));
      i.setAttribute("aria-invalid", i.value.trim() !== "" && Number.isFinite(v) && suCambio(v) ? "false" : "true");
    });
    l.append(h("span", null, etichetta), i);
    return l;
  }
  const svgEl = (tag, a, p) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(a)) { if ((k === "fill" || k === "stroke") && String(v).startsWith("var(")) e.style.setProperty(k, v); else e.setAttribute(k, v); } if (p) p.appendChild(e); return e; };
  const scritta = (svg, x, y, testo, ancora = "middle") => { const t = svgEl("text", { x, y, "text-anchor": ancora, "font-size": 11, fill: "var(--tenue)" }, svg); t.textContent = testo; };

  // ---------------------------------------------------------------- giornata tipo di progetto (sempre dagli anni reali)
  const vGiornata = (() => {
    const box = h("section", "aria-ore-giornata"), gt = st.giornata;
    box.id = "ore-giornata";
    const scelta = sceltaOre("ore-giornata-ore", "Ore per la temperatura di progetto", gt, () => mostraGiornata());
    const campi = h("div", "aria-campi"), corpo = h("div");
    campi.append(scelta.l, campoNumero("ore-giornata-giorni", "Giorni da mediare (al più)", gt.giorni, (v) => {
      if (!Number.isInteger(v) || v < 1 || v > 100) return false;
      gt.giorni = v; mostraGiornata(); return true;
    }));
    box.append(h("h3", null, "Giornata tipo di progetto"),
      h("p", "aiuto", "Le 24 ore di un giorno estivo e di uno invernale di progetto: la media, ora per ora, dei giorni veri con la temperatura massima (d'inverno la minima) più vicina a quella di progetto al livello scelto qui sopra. Serve per vedere a che ora cade il carico più alto: il picco dell'entalpia spesso arriva più tardi di quello della temperatura."),
      campi, casella("ore-giornata-mostra", "Mostra il percorso sul diagramma", gt, () => disegnaGiornata()), corpo);
    return { box, corpo, scelta };
  })();
  function mostraGiornata() {
    const r = st.ris, gt = st.giornata, c = vGiornata.corpo;
    if (!r) return;
    vGiornata.scelta.aggiorna();
    const o = oreDi(gt.ore, true), chiave = [gt.ore, o.filtro, gt.giorni, r.livelli.inverno, r.livelli.estate].join("|");
    if (!gt.ris || gt.chiave !== chiave || gt.serie !== r.reale) {
      const fai = (k) => CA.giornataTipo(o.s, k, r.livelli[k], { giorni: gt.giorni, indici: o.indici });
      Object.assign(gt, { chiave, serie: r.reale, ris: { estate: fai("estate"), inverno: fai("inverno") } });
    }
    c.innerHTML = "";
    const E = gt.ris.estate, I = gt.ris.inverno;
    if (!E || !I) {
      c.appendChild(h("p", "messaggio attenzione", "Nessuna giornata tipo: in queste ore non ci sono abbastanza giorni completi."));
      gt.ris = null; disegnaGiornata();
      return;
    }
    const cifre = h("div", "cifre");
    [["Estate", E, "massima"], ["Inverno", I, "minima"]].forEach(([nome, g, che]) => {
      const cella = (v, u, t, n) => { const d = h("div", "cifra"), b = h("b", null, v); b.appendChild(h("small", null, ` ${u}`)); d.append(b, h("span", null, t), h("small", null, n)); return d; };
      cifre.append(cella(fmtS(g.t[g.oraPiccoT], 1), "°C", `${nome}: T ${che} alle ${g.oraPiccoT}`, `di progetto ${fmtS(g.tProgetto, 1)} °C; media di ${g.giorniUsati} giorni veri`),
        cella(fmtS(g.h[g.oraPiccoH], 1), "kJ/kg", `${nome}: h ${che} alle ${g.oraPiccoH}`, `x = ${fmt(g.x[g.oraPiccoH] * 1000, 1)} g/kg, T = ${fmtS(g.t[g.oraPiccoH], 1)} °C`));
    });
    c.appendChild(cifre);
    const lontani = [["estate", E], ["inverno", I]].filter(([, g]) => g.scartoMax > 1);
    if (lontani.length) c.appendChild(h("p", "messaggio attenzione", `Pochi giorni vicini alla temperatura di progetto: ${lontani.map(([n, g]) => `${n}, fino a ${fmt(g.scartoMax, 1)} °C di distanza`).join("; ")}. Con più anni al passo 1 la giornata è più solida.`));
    const graf = h("div", "grafico aria-ore-grafico"); graf.id = "grafico-giornata";
    c.appendChild(graf);
    GR.registra(graf, disegnaOre24, { titolo: `Giornata tipo di progetto – ${r.reale.comune || ""}`, adatta: true });
    const det = h("details");
    det.append(h("summary", null, "Le 24 ore in tabella"), tabella(["Ora", "Estate T (°C)", "x (g/kg)", "UR (%)", "h (kJ/kg)", "Inverno T (°C)", "x (g/kg)", "UR (%)", "h (kJ/kg)"],
      E.t.map((_, k) => [`${k}`, ...[E, I].flatMap((g) => [fmtS(g.t[k], 1), fmt(g.x[k] * 1000, 2), fmt(g.ur[k], 0), fmtS(g.h[k], 1)])]), { didascalia: "Giornata tipo di progetto ora per ora" }),
    h("p", "aiuto", `Giorni usati. Estate: ${E.giorni.map(dataIt).join(", ")}. Inverno: ${I.giorni.map(dataIt).join(", ")}.`));
    const b = h("button", "bottone secondario", "Giornata tipo (CSV)"); b.type = "button"; b.id = "ore-giornata-csv"; b.addEventListener("click", scaricaGiornata);
    const az = h("div", "scarica"); az.appendChild(b);
    c.append(det, az, h("p", "aiuto", `Ore locali (con l'ora legale d'estate). Temperatura di progetto da: ${o.nome}. UR e h sono calcolate dalla T e dalla x medie. È una statistica della serie, non una giornata di norma.`));
    disegnaGiornata();
  }
  const dataIt = (d) => d.split("-").reverse().join("/");
  function disegnaOre24(dest, mis) {
    const { estate: E, inverno: I } = st.giornata.ris, W = Math.max(300, mis && mis.larghezza || dest.clientWidth || 600), H = mis && mis.riquadro ? mis.altezza : 330;
    const sx = 40, dx = 10, su = 20, gi = 22, mezzo = 30, alto = (H - su - gi - mezzo) / 2;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Temperatura e umidità specifica della giornata tipo estiva e invernale, ora per ora" }, dest);
    const X = (o) => sx + (W - sx - dx) * o / 23, segni = Array.from({ length: 24 }, () => []);
    [["t", "T (°C)", 1, su], ["x", "x (g/kg)", 1000, su + alto + mezzo]].forEach(([k, nome, f, y0]) => {
      const tutti = [...E[k], ...I[k]].map((v) => v * f), passo = [1, 2, 5, 10, 20].find((p) => (Math.max(...tutti) - Math.min(...tutti)) / p <= 5) || 20;
      const lo = k === "x" ? 0 : Math.floor(Math.min(...tutti) / passo) * passo, hi = Math.max(lo + passo, Math.ceil(Math.max(...tutti) / passo) * passo);
      const Y = (v) => y0 + alto * (1 - (v - lo) / (hi - lo));
      scritta(svg, 2, y0 - 8, nome, "start");
      for (let v = lo; v <= hi + 1e-9; v += passo) { svgEl("line", { x1: sx, x2: W - dx, y1: Y(v), y2: Y(v), stroke: "var(--linea)" }, svg); scritta(svg, sx - 6, Y(v) + 4, fmtS(v), "end"); }
      [[E, "var(--ore-estate)"], [I, "var(--ore-inverno)"]].forEach(([g, col]) => {
        svgEl("polyline", { points: g[k].map((v, o) => `${X(o).toFixed(1)},${Y(v * f).toFixed(1)}`).join(" "), fill: "none", stroke: col, "stroke-width": 2.4, "stroke-linejoin": "round" }, svg);
        g[k].forEach((v, o) => segni[o].push([X(o), Y(v * f), col]));
      });
    });
    for (let o = 0; o < 24; o += W < 480 ? 4 : 2) scritta(svg, X(o), H - 6, `${o}`);
    GR.osserva(svg, segni.map((q, o) => ({ x: X(o), titolo: `Ore ${o}`, segni: q, righe: [["var(--ore-estate)", "Estate", E], ["var(--ore-inverno)", "Inverno", I]]
      .map(([c, n, g]) => [c, `${n}: ${fmtS(g.t[o], 1)} °C, ${fmt(g.x[o] * 1000, 1)} g/kg, h ${fmtS(g.h[o], 1)} kJ/kg`]) })), { area: [sx, su, W - dx, H - gi] });
    const leg = h("div", "aria-ore-legenda");
    [["estate", "Estate"], ["inverno", "Inverno"]].forEach(([k, n]) => { const e = h("span"), i = h("i"); i.style.background = `var(--ore-${k})`; e.append(i, ` ${n}`); leg.appendChild(e); });
    dest.appendChild(leg);
  }
  function disegnaGiornata() {
    const gt = st.giornata;
    for (const k of ["estate", "inverno"]) {
      const g = gt.ris && gt.ris[k];
      if (!g || !gt.mostra || !S.serie()) { D.togli(`giornata-${k}`); D.togli(`giornata-${k}-picco`); continue; }
      const punti = g.t.map((t, o) => ({ t, x: g.x[o] }));
      D.spezzata(`giornata-${k}`, [...punti, punti[0]], { colore: k, spessore: 2.2, marcatori: false, legenda: false });
      D.punto(`giornata-${k}-picco`, punti[g.oraPiccoH], { colore: k, dimensione: 4.5, etichetta: `h ${k === "estate" ? "max" : "min"} ore ${g.oraPiccoH}`, posizione: k === "estate" ? "t" : "b", legenda: false });
    }
    legenda();
  }
  function scaricaGiornata() {
    const gt = st.giornata, r = st.ris; if (!r || !gt.ris) return;
    const { estate: E, inverno: I } = gt.ris, o = oreDi(gt.ore, true), out = intestazione(r.reale);
    out.push(["Giornata tipo di progetto", "media ora per ora dei giorni reali con la massima (inverno: la minima) più vicina alla temperatura di progetto"], ["Ore per la temperatura di progetto", `${o.nome} (${o.filtro})`]);
    [["Estate", E], ["Inverno", I]].forEach(([n, g]) => out.push([`${n}: livello (%)`, num(g.livello, 1)], [`${n}: T di progetto (°C)`, num(g.tProgetto, 1)], [`${n}: ora del picco di T`, g.oraPiccoT], [`${n}: ora del picco di h`, g.oraPiccoH], [`${n}: giorni usati`, g.giorni.map(dataIt).join(" ")]));
    out.push([], ["Ora locale", "Estate T (°C)", "Estate x (g/kg)", "Estate UR (%)", "Estate h (kJ/kg)", "Inverno T (°C)", "Inverno x (g/kg)", "Inverno UR (%)", "Inverno h (kJ/kg)"]);
    for (let k = 0; k < 24; k++) out.push([k, ...[E, I].flatMap((g) => [num(g.t[k], 2), num(g.x[k] * 1000, 3), num(g.ur[k], 1), num(g.h[k], 2)])]);
    out.push([], ["Fonte", "EuGEnio – eugenio.statocritico.it (CC BY 4.0)"]);
    scaricaFile(`${nomeBase()}-giornata-tipo.csv`, out);
  }

  // ---------------------------------------------------------------- tabella BIN
  const MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];
  const nomeFascia = ([a, b]) => `${a}–${b}`;
  const oreAnno = (v) => (v ? fmt(v, v < 10 ? 1 : 0) : "");
  const vBin = (() => {
    const box = $("ore-bin"), b = st.bin, campi = h("div", "aria-campi"), stato = h("p", "messaggio"), corpo = h("div"), msg = h("div", "messaggio");
    const scelta = sceltaOre("ore-bin-ore", "Ore da contare", b, () => mostraBin());
    const lm = h("label", "aria-campo"), sm = h("select"); sm.id = "ore-bin-mese";
    ["Anno intero", ...MESI].forEach((t, i) => { const o = h("option", null, t); o.value = String(i); sm.appendChild(o); });
    sm.value = String(b.mese); lm.append(h("span", null, "Mese in tabella"), sm);
    sm.addEventListener("change", () => { b.mese = +sm.value; mostraBin(); });
    const lf = h("label", "aria-campo aria-ore-fasce"), f = document.createElement("input");
    f.type = "text"; f.id = "ore-bin-fasce"; f.value = b.testo; lf.append(h("span", null, "Fasce orarie (ora locale)"), f);
    f.addEventListener("input", () => {
      const e = CA.leggiFasce(f.value);
      f.setAttribute("aria-invalid", e.errore ? "true" : "false");
      stato.textContent = e.errore || e.avviso; stato.classList.toggle("errore", !!e.errore);
      if (!e.errore) { b.testo = f.value; b.fasce = e.fasce; mostraBin(); }
    });
    stato.id = "ore-bin-stato"; stato.setAttribute("role", "status"); msg.id = "ore-bin-msg"; msg.setAttribute("role", "status");
    stato.textContent = CA.leggiFasce(b.testo).avviso;
    campi.append(scelta.l, lm, lf);
    const sc = h("div", "scarica");
    [["csv", "CSV"], ["xlsx", "Excel (.xlsx)"], ["ods", "ODS (LibreOffice)"]].forEach(([k, t]) => {
      const e = h("button", "bottone secondario", t); e.type = "button"; e.dataset.bin = k;
      e.addEventListener("click", () => (k === "csv" ? scaricaBinCsv() : scaricaBinFoglio(k, e))); sc.appendChild(e);
    });
    box.append(campi, stato, corpo, h("p", "aiuto", "I file hanno una riga per ogni classe, mese e fascia (ore, ore all'anno, T, UR, x e h medie di quelle ore) e i riassunti per mese e per fascia."), sc, msg);
    return { corpo, scelta, msg };
  })();
  function mostraBin() {
    const r = st.ris, b = st.bin, c = vBin.corpo;
    $("passo-bin").hidden = !r;
    if (!r) { b.ris = null; c.innerHTML = ""; return; }
    vBin.scelta.aggiorna();
    const o = oreDi(b.ore), righe = CA.bin(o.s, o.indici, { passo: 1, fasce: b.fasce });
    b.ris = { ...o, righe };
    c.innerHTML = "";
    const viste = b.mese ? righe.filter((q) => q.mese === b.mese) : righe;
    if (!viste.length) { c.appendChild(h("p", "messaggio", "Nessuna ora in questo mese con le ore e le fasce scelte.")); return; }
    const perFascia = CA.raccogli(viste, (q) => `${q.da}|${q.fascia}`), tot = [...CA.raccogli(viste, (q) => q.da).values()].sort((x, y) => x.da - y.da);
    const t = tabella(["T (°C)", ...b.fasce.map((f) => `Ore ${nomeFascia(f)}`), "Totale ore", "UR media (%)", "x media (g/kg)", "h media (kJ/kg)"],
      tot.map((q) => [`${fmtS(q.da)} … ${fmtS(q.a)}`, ...b.fasce.map((_, k) => { const v = perFascia.get(`${q.da}|${k}`); return v ? oreAnno(v.ore / o.anni) : ""; }), oreAnno(q.ore / o.anni), fmt(q.ur, 0), fmt(q.x * 1000, 2), fmtS(q.h, 1)]),
      { didascalia: `Tabella BIN, ${b.mese ? MESI[b.mese - 1] : "anno intero"}`, cls: "aria-ore-classi aria-ore-bin" });
    t.dataset.titolo = `Tabella BIN – ${o.s.comune || ""}, ${b.mese ? MESI[b.mese - 1] : "anno intero"}`;
    c.append(h("p", "aiuto", `${b.mese ? `Ore di ${MESI[b.mese - 1]}` : "Ore"} all'anno (${testoMedia(o)}), ${o.nome}: ${fmt(viste.reduce((a, q) => a + q.ore, 0) / o.anni)} in tutto. Classe «da … a»: il primo valore è compreso, il secondo no.`), t);
  }
  // le tre tabelle dei file: completa, classi per mese, classi per fascia
  function tabelleBin() {
    const { righe, anni } = st.bin.ris, fasce = st.bin.fasce, t = (v, d) => +v.toFixed(d);
    const classi = [...new Set(righe.map((q) => q.da))].sort((a, b) => a - b), M = CA.raccogli(righe, (q) => `${q.da}|${q.mese}`), F = CA.raccogli(righe, (q) => `${q.da}|${q.fascia}`), T = CA.raccogli(righe, (q) => q.da);
    const riassunto = (mappa, chiavi) => classi.map((c) => { const q = T.get(c); return [c, c + 1, ...chiavi.map((k) => { const v = mappa.get(`${c}|${k}`); return v ? t(v.ore / anni, 2) : 0; }), t(q.ore / anni, 2), t(q.ur, 1), t(q.x * 1000, 3), t(q.h, 2)]; });
    const coda = ["Totale ore l'anno", "UR media (%)", "x media (g/kg)", "h media (kJ/kg)"], decR = (n) => [0, 0, ...new Array(n + 1).fill(1), 1, 2, 1];
    return [
      { titolo: "BIN mese e fascia", intestazioni: ["T da (°C)", "T a (°C)", "Mese", "Dalle ore", "Alle ore", "Ore", "Ore l'anno", "T media (°C)", "UR media (%)", "x media (g/kg)", "h media (kJ/kg)"],
        righe: righe.map((q) => [q.da, q.a, q.mese, ...fasce[q.fascia], q.ore, t(q.ore / anni, 2), t(q.t, 2), t(q.ur, 1), t(q.x * 1000, 3), t(q.h, 2)]), decimali: [0, 0, 0, 0, 0, 0, 1, 1, 1, 2, 1] },
      { titolo: "Ore l'anno per mese", intestazioni: ["T da (°C)", "T a (°C)", ...MESI, ...coda], righe: riassunto(M, MESI.map((_, k) => k + 1)), decimali: decR(12) },
      { titolo: "Ore l'anno per fascia", intestazioni: ["T da (°C)", "T a (°C)", ...fasce.map((f) => `Ore ${nomeFascia(f)}`), ...coda], righe: riassunto(F, fasce.map((_, k) => k)), decimali: decR(fasce.length) },
    ];
  }
  function scaricaBinCsv() {
    if (!st.bin.ris) return;
    const { nome, filtro, anni, s } = st.bin.ris, out = intestazione(s);
    out.push(["Tabella BIN", "ore per classe di temperatura di 1 °C, mese e fascia oraria (ora locale)"], ["Ore contate", `${nome} (${filtro})`], ["Anni", num(anni, 3)]);
    for (const q of tabelleBin()) out.push([], [q.titolo], q.intestazioni, ...q.righe.map((x) => x.map((v) => String(v).replace(".", ","))));
    out.push([], ["Fonte", "EuGEnio – eugenio.statocritico.it (CC BY 4.0)"]);
    scaricaFile(`${nomeBase()}-bin.csv`, out, vBin.msg);
  }
  // Excel e ODS dal servizio comune dei documenti: mette da sé la citazione in cima a ogni foglio e nel piè di stampa
  const RIGHE_FOGLIO = 5000;
  function documentoBin() {
    const { nome, filtro, anni, s } = st.bin.ris;
    const tab = tabelleBin().flatMap((q) => { const n = Math.ceil(q.righe.length / RIGHE_FOGLIO) || 1; return Array.from({ length: n }, (_, k) => ({ tipo: "tabella", ...q, titolo: n > 1 ? `${q.titolo} ${k + 1}` : q.titolo, righe: q.righe.slice(k * RIGHE_FOGLIO, (k + 1) * RIGHE_FOGLIO) })); });
    return { titolo: `Tabella BIN – ${s.comune || "comune"}`, sottotitolo: "Ore per classe di temperatura di 1 °C, mese e fascia oraria", nome_file: `${nomeBase()}-bin`,
      sezioni: [{ titolo: "Dati", blocchi: [
        ...(s.sintetica ? [{ tipo: "avvertenza", testo: "Dati sintetici di prova, non reali." }] : []),
        { tipo: "chiave_valore", voci: [{ chiave: "Comune", valore: `${s.comune || ""}${s.istat ? ` (${s.istat})` : ""}` }, { chiave: "Serie", valore: s.annoTipo ? "anno tipo, 8.760 ore" : `dal ${dataIt(String(s.dal || "").slice(0, 10))} al ${dataIt(String(s.al || "").slice(0, 10))}` },
          { chiave: "Ore contate", valore: `${nome} (${filtro})` }, { chiave: "Anni", valore: anni, decimali: 2 }, { chiave: "Fasce (ora locale)", valore: st.bin.fasce.map(nomeFascia).join(", ") }, { chiave: "Pressione di calcolo", valore: Math.round(s.p), unita: "Pa" }] },
        { tipo: "paragrafo", testo: "Classe da … a: il primo valore è compreso, il secondo no. T, UR, x e h sono le medie delle ore della classe. Statistiche della serie oraria, non valori di norma." }, ...tab] }],
      fonti: [{ testo: `${s.fonte || "Serie oraria del comune"}${s.licenza && s.licenza !== "—" ? ` – ${s.licenza}` : ""}`.slice(0, 1000) }] };
  }
  async function scaricaBinFoglio(formato, bottone) {
    if (!st.bin.ris) return;
    const dire = (t, errore) => { vBin.msg.textContent = t; vBin.msg.classList.toggle("errore", !!errore); };
    dire("Preparo il file…"); bottone.disabled = true;
    try {
      let rr;
      try { rr = await fetch(`/api/report?formato=${formato}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(documentoBin()) }); }
      catch (e) { throw new Error("Server non raggiungibile."); }
      if (!rr.ok || /text\/html/i.test(rr.headers.get("Content-Type") || "")) {
        const d = await rr.json().catch(() => null);
        throw new Error(rr.status === 429 ? "Hai raggiunto il limite di file per ora: riprova più tardi." : d && typeof d.detail === "string" ? `File non preparato: ${d.detail}.` : `File non preparato (errore ${rr.status}).`);
      }
      const b = await rr.blob(), nome = window.EUGENIO_REPORT.nomeDaIntestazione(rr.headers.get("Content-Disposition")) || `${nomeBase()}-bin.${formato}`;
      scaricaBlob(b, nome); dire(`Download avviato: ${nome}.`);
    } catch (e) { dire(`${e.message} Intanto puoi scaricare il CSV, che si prepara senza server.`, true); } finally { bottone.disabled = false; }
  }

  // ---------------------------------------------------------------- brina sulla batteria esterna di una pompa di calore
  function brinaValida(z) { return [z.tMin, z.tMax, z.urMin].every(Number.isFinite) && z.tMin < z.tMax && z.tMin >= -30 && z.tMax <= 20 && z.urMin >= 0 && z.urMin <= 100; }
  const vBrina = (() => {
    const box = $("ore-brina"), b = st.brina, campi = h("div", "aria-campi"), corpo = h("div");
    const scelta = sceltaOre("ore-brina-ore", "Ore da contare", b, () => mostraBrina());
    campi.append(scelta.l, ...[["tMin", "T da (°C)"], ["tMax", "T a (°C)"], ["urMin", "UR almeno (%)"]].map(([k, t]) => campoNumero(`ore-brina-${k}`, t, b[k], (v) => { b[k] = v; mostraBrina(); return brinaValida(b); })));
    corpo.setAttribute("aria-live", "polite");
    box.append(campi, casella("ore-brina-mostra", "Mostra la zona sul diagramma", b, () => disegnaBrina()), corpo);
    return { corpo, scelta };
  })();
  function mostraBrina() {
    const r = st.ris, b = st.brina, c = vBrina.corpo;
    $("passo-brina").hidden = !r;
    c.innerHTML = ""; b.ris = null;
    if (!r) { disegnaBrina(); return; }
    vBrina.scelta.aggiorna();
    disegnaBrina();
    if (!brinaValida(b)) { c.appendChild(h("p", "messaggio errore", "Controlla le soglie: T da < T a (fra −30 e 20 °C) e UR fra 0 e 100 %.")); return; }
    const o = oreDi(b.ore), q = CA.brinaEsterna(o.s, o.indici, { tMin: b.tMin, tMax: b.tMax, urMin: b.urMin });
    b.ris = { ...q, anni: o.anni, oreAnno: q.ore / o.anni };
    const p = h("p"); p.id = "ore-brina-esito";
    p.append(h("b", null, `${fmt(b.ris.oreAnno)} ore all'anno`), ` con T fra ${fmtS(b.tMin, b.tMin % 1 ? 1 : 0)} e ${fmtS(b.tMax, b.tMax % 1 ? 1 : 0)} °C e UR di almeno ${fmt(b.urMin)} %: il ${fmt(q.oreValide ? q.ore / q.oreValide * 100 : 0, 1)} % delle ore contate (${o.nome}, ${testoMedia(o)}).`);
    c.appendChild(p);
    if (!q.ore) return;
    const g = h("div", "grafico aria-ore-grafico"); g.id = "grafico-brina"; c.appendChild(g);
    GR.registra(g, disegnaMesiBrina, { titolo: `Ore a rischio di brina sulla batteria esterna – ${o.s.comune || ""}`, adatta: true });
  }
  function disegnaMesiBrina(dest, mis) {
    const b = st.brina.ris, v = b.mesi.map((m) => m / b.anni), W = Math.max(300, mis && mis.larghezza || dest.clientWidth || 600), H = mis && mis.riquadro ? mis.altezza : 190;
    const sx = 36, dx = 8, su = 20, gi = 22, svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Ore all'anno a rischio di brina, mese per mese" }, dest);
    const max = Math.max(...v), passo = [0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500].find((p) => max / p <= 5) || 1000, hi = Math.ceil(max / passo) * passo;
    const Y = (q) => su + (H - su - gi) * (1 - q / hi), L = (W - sx - dx) / 12;
    scritta(svg, 2, 10, "ore all'anno", "start");
    for (let q = 0; q <= hi + 1e-9; q += passo) { svgEl("line", { x1: sx, x2: W - dx, y1: Y(q), y2: Y(q), stroke: "var(--linea)" }, svg); scritta(svg, sx - 6, Y(q) + 4, fmt(q, passo < 1 ? 1 : 0), "end"); }
    GR.osserva(svg, v.map((q, k) => {
      const x = sx + L * (k + .5), e = svgEl("rect", { x: x - L * .32, y: Y(q), width: L * .64, height: Y(0) - Y(q), rx: 2, fill: "var(--serie-6)" }, svg);
      scritta(svg, x, H - 6, MESI[k].slice(0, W < 420 ? 1 : 3));
      return { x, titolo: MESI[k], elementi: [e], righe: [["var(--serie-6)", `${fmt(q, q < 10 ? 1 : 0)} ore all'anno`]] };
    }), { area: [sx, su, W - dx, H - gi], guida: false });
  }
  function disegnaBrina() {
    const b = st.brina;
    if (b.mostra && S.serie() && brinaValida(b)) D.zona("zona-brina", { tMin: b.tMin, tMax: b.tMax, urMin: b.urMin, urMax: 100 }, { colore: "var(--serie-6)", alpha: 0.25, etichetta: "Zona della brina sulla batteria esterna", legenda: false });
    else D.togli("zona-brina");
    // il contorno sta sopra le nuvole, che altrimenti coprono una zona così sottile
    if (D.strati().some((q) => q.nome === "zona-brina")) {
      const s = S.serie(), lato = (da, a, ur) => Array.from({ length: 13 }, (_, i) => { const t = da + (a - da) * i / 12; return { t, x: P.xDaUR(t, ur, s.p) }; });
      const punti = [...lato(b.tMin, b.tMax, b.urMin), ...lato(b.tMax, b.tMin, 100)];
      D.spezzata("zona-brina-bordo", [...punti, punti[0]], { colore: "var(--serie-6)", spessore: 2, marcatori: false, legenda: false });
    } else D.togli("zona-brina-bordo");
    legenda();
  }

  function tabelleClassi(gr) {
    const out = [];
    const etT = (c) => `${fmtS(c.da)} … ${fmtS(c.a)}`;
    if (st.vista === "confronto") {
      const testa = ["T (°C)", ...gr.map(testaGruppo)];
      const unisci = (chiave) => {
        const m = new Map();
        gr.forEach((g, j) => g[chiave].forEach((c) => { if (!c.ore) return; const k = c.da; if (!m.has(k)) m.set(k, { c, v: new Array(gr.length).fill(0) }); m.get(k).v[j] = c.ore / (g.stat.anni || 1); }));
        return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([, x]) => x);
      };
      const val = (v) => (v ? fmt(v, v < 10 ? 1 : 0) : "");
      out.push(tabella(testa, unisci("classiT").map((x) => [etT(x.c), ...x.v.map(val)]), { didascalia: "Ore l'anno per classe di temperatura", cls: "aria-ore-classi" }));
      const testaX = ["x (g/kg)", ...gr.map(testaGruppo)];
      out.push(tabella(testaX, unisci("classiX").map((x) => [etT(x.c), ...x.v.map(val)]), { didascalia: "Ore l'anno per classe di umidità specifica", cls: "aria-ore-classi" }));
      return out;
    }
    const g = gr.find((x) => x.id === st.vista), anni = g.stat.anni || 1;
    out.push(tabella(["T (°C)", "Ore", "Ore l'anno", "UR media (%)", "x media (g/kg)", "h media (kJ/kg)", "Bulbo umido medio (°C)"],
      g.classiT.filter((c) => c.ore).map((c) => [etT(c), fmt(c.ore), fmt(c.ore / anni, c.ore / anni < 10 ? 1 : 0), fmt(c.ur, 0), fmt(c.x, 2), fmtS(c.h, 1), fmtS(c.twb, 1)]),
      { didascalia: `Classi di temperatura del gruppo ${g.nome}`, cls: "aria-ore-classi" }));
    out.push(tabella(["x (g/kg)", "Ore", "Ore l'anno", "T media (°C)", "UR media (%)", "h media (kJ/kg)"],
      g.classiX.filter((c) => c.ore).map((c) => [etT(c), fmt(c.ore), fmt(c.ore / anni, c.ore / anni < 10 ? 1 : 0), fmtS(c.t, 1), fmt(c.ur, 0), fmtS(c.h, 1)]),
      { didascalia: `Classi di umidità specifica del gruppo ${g.nome}`, cls: "aria-ore-classi" }));
    return out;
  }

  function mostraZona(gr) {
    const box = $("ore-zona-risultati");
    box.innerHTML = "";
    if (!zonaValida(st.zona)) { box.appendChild(h("p", "messaggio errore", "Controlla i limiti della zona: T minima < T massima e 0 ≤ UR minima < UR massima ≤ 100.")); return; }
    const testa = ["", ...gr.map(testaGruppo)];
    const cella = (g, k) => { const z = g.zona; if (!z || !z.ore) return "—"; const a = g.stat.anni || 1; return `${fmt(z[k] / a, 0)} (${fmt(z[k] / z.ore * 100, 0)} %)`; };
    box.appendChild(tabella(testa, [
      ["Nella zona", ...gr.map((g) => cella(g, "dentro"))],
      ["Fuori dalla zona", ...gr.map((g) => cella(g, "fuori"))],
      ["Riscaldamento", ...gr.map((g) => cella(g, "riscaldare"))],
      ["Raffreddamento", ...gr.map((g) => cella(g, "raffreddare"))],
      ["Umidificazione", ...gr.map((g) => cella(g, "umidificare"))],
      ["Deumidificazione", ...gr.map((g) => cella(g, "deumidificare"))],
    ], { didascalia: "Ore l'anno dentro e fuori dalla zona di comfort", cls: "aria-ore-zona" }));
    box.appendChild(h("p", "aiuto", "Ore l'anno e, tra parentesi, quota delle ore del gruppo. Un'ora può chiedere due trattamenti (per esempio riscaldare e umidificare), quindi le righe dei trattamenti non si sommano."));
  }

  // ---------------------------------------------------------------- scaricamenti
  const num = (v, d) => (Number.isFinite(v) ? v.toFixed(d).replace(".", ",") : "");
  const testoCsv = (v) => (/[;"\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : String(v));
  function scaricaFile(nome, righe, msg) {
    const b = new Blob(["﻿" + righe.map((r) => r.map(testoCsv).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" });
    scaricaBlob(b, nome);
    const m = msg || $("ore-msg"); if (m) { m.classList.remove("errore"); m.textContent = `Download avviato: ${nome} (${fmt(b.size / 1024, 0)} kB).`; }
  }
  function scaricaBlob(b, nome) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(b); a.download = nome; a.hidden = true;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  const nomeBase = () => { const s = st.ris && st.ris.serie; return `eugenio-aria-ore-${s ? (s.sintetica ? "prova" : s.istat) : "comune"}`; };
  function intestazione(s = st.ris.serie) {
    return [["EuGEnio – Trattamento aria › Ore di funzionamento (pagina sperimentale)"],
      ["Comune", `${s.comune || ""}${s.istat ? ` (${s.istat})` : ""}`], ["Serie", s.annoTipo ? `anno tipo, ${s.n} ore (condizioni di progetto dagli anni reali)` : `dal ${s.dal || ""} al ${s.al || ""}, ${s.n} ore`], ["Fonte", s.fonte || ""],
      ["Pressione di calcolo (Pa)", num(s.p, 0)],
      ...(s.sintetica ? [["Avviso", "Dati sintetici di prova, non reali."]] : []),
      ["Nota", "Statistiche della serie oraria, non valori di norma."]];
  }
  function descriviGruppo(g) {
    const d = g.def;
    return `${d.da}–${d.a}, ore ${d.oraDa}–${d.oraA}, giorni ${d.giorni}, ${testoAnni(d.anni).replace("tutta la serie", "tutta la serie caricata")}`;
  }
  function scaricaStatistiche() {
    const r = st.ris; if (!r) return;
    const gr = r.gruppi, out = intestazione();
    out.push([], ["Gruppi"], ["Gruppo", "Nome", "Filtro", "Mostrato"]);
    gr.forEach((g) => out.push([g.indice + 1, g.nome, descriviGruppo(g), g.mostra ? "sì" : "no"]));
    out.push([], ["Statistiche"], ["Grandezza", ...gr.map((g) => `${g.indice + 1} ${g.nome}`)]);
    [["Ore (totale)", "ore", 0], ["Anni della finestra", "anni", 3], ["Ore l'anno", "oreAnno", 1], ["Quota dell'anno (%)", "quota", 2], ["T minima (°C)", "tMin", 1],
      ["T media (°C)", "tMedia", 2], ["T massima (°C)", "tMax", 1], ["UR media (%)", "urMedia", 1], ["x 1° percentile (g/kg)", "x01", 3], ["x mediana (g/kg)", "x50", 3],
      ["x 99° percentile (g/kg)", "x99", 3], ["h 1° percentile (kJ/kg)", "h01", 2], ["h mediana (kJ/kg)", "h50", 2], ["h 99° percentile (kJ/kg)", "h99", 2],
      ["Bulbo umido massimo (°C)", "twbMax", 2]].forEach(([t, k, d]) => out.push([t, ...gr.map((g) => num(g.stat[k], d))]));
    const Lv = r.livelli;
    out.push([], [`Condizioni di progetto (livelli inverno ${num(Lv.inverno, 1)} %, estate ${num(Lv.estate, 1)} %; valori eventualmente corretti a mano)`]);
    out.push(["Grandezza", ...gr.map((g) => `${g.indice + 1} ${g.nome}`)]);
    const V = gr.map((g) => valoriProgetto(g)), SE = V.map((v) => statoEstate(v));
    out.push(["Inverno T (°C)", ...V.map((v) => num(v.invT, 1))], ["Inverno UR (%)", ...V.map((v) => num(v.invUR, 0))],
      ["Estate T (°C)", ...V.map((v) => num(v.estT, 1))], ["Estate bulbo umido (°C)", ...V.map((v) => num(v.estTwb, 1))],
      ["Estate x (g/kg)", ...SE.map((q) => (q ? num(q.xg, 2) : ""))], ["Estate h (kJ/kg)", ...SE.map((q) => (q ? num(q.h, 1) : ""))],
      ["Entalpia di progetto (kJ/kg)", ...gr.map((g) => (g.progetto.entalpia ? num(g.progetto.entalpia.h, 1) : ""))],
      ["Umidità specifica di progetto (g/kg)", ...gr.map((g) => (g.progetto.umidita ? num(g.progetto.umidita.xg, 2) : ""))],
      ["Corretti a mano", ...gr.map((g) => { const m = st.modifiche.get(g.id); return m && m.firma === g.firmaProgetto ? Object.keys(m.valori).join(" ") : ""; })]);
    if (zonaValida(st.zona)) {
      const z = st.zona;
      out.push([], [`Zona di comfort T ${num(z.tMin, 1)}–${num(z.tMax, 1)} °C, UR ${num(z.urMin, 0)}–${num(z.urMax, 0)} % (ore totali del gruppo)`]);
      out.push(["Ore", ...gr.map((g) => `${g.indice + 1} ${g.nome}`)]);
      [["Nella zona", "dentro"], ["Fuori", "fuori"], ["Riscaldamento", "riscaldare"], ["Raffreddamento", "raffreddare"], ["Umidificazione", "umidificare"], ["Deumidificazione", "deumidificare"]]
        .forEach(([t, k]) => out.push([t, ...gr.map((g) => (g.zona ? g.zona[k] : ""))]));
      out.push(["Regole", "T < T min: riscaldamento; T > T max: raffreddamento (a x costante fino al limite); poi UR a quella T < UR min: umidificazione, > UR max: deumidificazione."]);
    }
    gr.forEach((g) => {
      out.push([], [`Gruppo ${g.indice + 1} – ${g.nome}: classi di temperatura (2 K)`], ["T da (°C)", "T a (°C)", "Ore", "Ore l'anno", "UR media (%)", "x media (g/kg)", "h media (kJ/kg)", "Bulbo umido medio (°C)"]);
      g.classiT.forEach((c) => out.push([num(c.da, 0), num(c.a, 0), c.ore, num(c.ore / (g.stat.anni || 1), 1), num(c.ur, 1), num(c.x, 3), num(c.h, 2), num(c.twb, 2)]));
      out.push([], [`Gruppo ${g.indice + 1} – ${g.nome}: classi di umidità specifica (1 g/kg)`], ["x da (g/kg)", "x a (g/kg)", "Ore", "Ore l'anno", "T media (°C)", "UR media (%)", "h media (kJ/kg)"]);
      g.classiX.forEach((c) => out.push([num(c.da, 0), num(c.a, 0), c.ore, num(c.ore / (g.stat.anni || 1), 1), num(c.t, 2), num(c.ur, 1), num(c.h, 2)]));
      const s = r.serie, M = matriceTX(s.t, s.ur, s.p, g.indici);
      out.push([], [`Gruppo ${g.indice + 1} – ${g.nome}: ore per classe di T (righe, °C) e di x (colonne, g/kg)`], ["T \\ x", ...M.x.map((x) => `${x}–${x + PASSO_X}`)]);
      M.ore.forEach((riga, i) => out.push([`${M.t[i]}–${M.t[i] + PASSO_T}`, ...riga]));
    });
    out.push([], ["Fonte", "EuGEnio – eugenio.statocritico.it (CC BY 4.0)"]);
    scaricaFile(`${nomeBase()}-statistiche.csv`, out);
  }
  function scaricaOre(id) {
    const r = st.ris; if (!r) return;
    const g = r.gruppi.find((x) => x.id === id) || r.gruppi[0], s = r.serie;
    const V = P.vettori(s.t, s.ur, s.p), C = GO.campiOrari(s);
    const idx = g.indici, da = Math.max(0, idx.length - MAX_RIGHE_CSV);
    const out = intestazione();
    out.push(["Gruppo", `${g.indice + 1} ${g.nome} (${descriviGruppo(g)})`]);
    if (da) out.push(["Attenzione", `Il gruppo ha ${EUGENIO_NUMERI.formato(idx.length)} ore: qui ci sono solo le ultime ${EUGENIO_NUMERI.formato(MAX_RIGHE_CSV)}.`]);
    out.push([], ["Ora UTC", "Data e ora locale", "T (°C)", "UR (%)", "x (g/kg)", "h (kJ/kg)", "Bulbo umido (°C)"]);
    const due = (v) => String(v).padStart(2, "0");
    for (let k = da; k < idx.length; k++) {
      const i = idx[k];
      out.push([new Date(s.inizio + i * 3600000).toISOString().slice(0, 16) + "Z", `${C.anno[i]}-${due(C.mese[i])}-${due(C.giorno[i])} ${due(C.ora[i])}:00`,
        num(s.t[i], 1), num(s.ur[i], 0), num(V.x[i] * 1000, 2), num(V.h[i], 1), num(V.twb[i], 1)]);
    }
    scaricaFile(`${nomeBase()}-gruppo${g.indice + 1}-ore.csv`, out);
  }

  // righe sotto le immagini del diagramma: serie, gruppi con il loro colore di stampa, zona e punti
  function righeFonti() {
    const s = S && S.serie();
    if (!s) return [];
    const r = [`Serie oraria: ${s.comune || ""}, ${s.fonte}${s.licenza && s.licenza !== "—" ? ` (${s.licenza})` : ""}, ${s.annoTipo ? "anno tipo di 8.760 ore; condizioni di progetto dagli anni reali" : `dal ${s.dal || ""} al ${s.al || ""}`}.`];
    G.gruppi().forEach((g, i) => { if (g.mostra) r.push(`Gruppo ${i + 1} (${NOMI_COLORI[i % 6]}): ${g.nome} – ${fmt(g.indici.length)} ore.`); });
    if (st.mostraZona && zonaValida(st.zona)) r.push(`Zona di comfort (verde, tratteggio): T ${fmt(st.zona.tMin, 1)}–${fmt(st.zona.tMax, 1)} °C, UR ${fmt(st.zona.urMin)}–${fmt(st.zona.urMax)} %.`);
    if (st.mostraProgetto && st.ris) { const Lv = st.ris.livelli; r.push(`Punti di progetto dei gruppi: quadrato = inverno ${fmt(Lv.inverno, 1)} %, rombo = estate ${fmt(Lv.estate, 1)} % (statistiche della serie, non valori di norma).`); }
    if (st.giornata.mostra && st.giornata.ris) r.push(`Giornata tipo di progetto (media di giorni reali): blu = estate, rosso = inverno; il punto è l'ora del picco di entalpia.`);
    if (st.brina.mostra && brinaValida(st.brina)) r.push(`Zona della brina sulla batteria esterna (grigio): T ${fmtS(st.brina.tMin)}…${fmtS(st.brina.tMax)} °C, UR da ${fmt(st.brina.urMin)} %, indicatore.`);
    return r;
  }

  // ---------------------------------------------------------------- passo 4: zona di comfort
  function costruisciZona() {
    const box = $("ore-zona-campi");
    const righe = h("div", "aria-campi");
    [["tMin", "T minima (°C)"], ["tMax", "T massima (°C)"], ["urMin", "UR minima (%)"], ["urMax", "UR massima (%)"]].forEach(([k, t]) => {
      const l = h("label", "aria-campo"); l.append(h("span", null, t));
      const inp = document.createElement("input"); inp.type = "text"; inp.inputMode = "decimal"; inp.id = `ore-zona-${k}`; inp.size = 5;
      inp.value = fmt(st.zona[k], 0);
      let att = 0;
      inp.addEventListener("input", () => {
        const v = Number(inp.value.replace(",", "."));
        const ok = inp.value.trim() !== "" && Number.isFinite(v);
        inp.setAttribute("aria-invalid", ok ? "false" : "true");
        if (!ok) return;
        clearTimeout(att);
        att = setTimeout(() => { st.zona = { ...st.zona, [k]: v }; disegnaZona(); pianifica(true); }, 200);
      });
      l.appendChild(inp); righe.appendChild(l);
    });
    const lm = h("label", "casella aria-ore-casella");
    const cm = document.createElement("input"); cm.type = "checkbox"; cm.id = "ore-zona-mostra"; cm.checked = st.mostraZona;
    cm.addEventListener("change", () => { st.mostraZona = cm.checked; disegnaZona(); });
    lm.append(cm, " Mostra la zona sul diagramma");
    box.append(righe, lm);
  }

  // ---------------------------------------------------------------- collegamenti
  costruisciZona();
  S.su((d) => {
    D.titolo(d.serie ? `${titolo} – ${d.comune}` : titolo);
    if (d.serie) D.pressione(d.serie.p);
    G.zona(d.zona);
    G.serie(d.serie);
    if (!d.serie) { st.ris = null; st.giornata.ris = null; disegnaNuvole(); disegnaZona(); disegnaProgetto(); mostraRisultati(); mostraBin(); mostraBrina(); disegnaGiornata(); }
  });
  G.su((gr) => {
    if (nomiAutomatici(gr)) return;              // arriva subito un altro evento con i nomi nuovi
    controllaAnni(gr);
    disegnaNuvole();
    disegnaZona();
    if (S.serie()) pianifica(false); else { st.ris = null; mostraRisultati(); mostraBin(); mostraBrina(); }
  });
  L.su(() => { if (S.serie()) pianifica(false); });
  document.addEventListener("eugenio:aspetto", () => { legenda(); if (st.ris) mostraRisultati(); });

  legenda();
  // aperta da un collegamento a un passo che compare solo con la serie (per esempio #passo-bin da Dati climatici)
  if (/^#(passo-(bin|brina|zona|risultati)|ore-giornata)$/.test(location.hash)) {
    const meta = location.hash.slice(1), vai = setInterval(() => { const e = $(meta); if (st.ris && e && !e.hidden && !e.closest("[hidden]")) { clearInterval(vai); e.scrollIntoView({ block: "start" }); } }, 200);
    setTimeout(() => clearInterval(vai), 30000);
  }
  window.EUGENIO_ARIA_PAGINA = { diagramma: D, scelta: S, gruppi: G, livello: L, calcoli: API, risultati: () => st.ris, stato: st, documentoBin,
    ricalcola: () => { pianifica(true); return st.ris; } };
})(typeof self !== "undefined" ? self : globalThis);
