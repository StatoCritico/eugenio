"use strict";
// Strumenti della pagina Edifici › Fabbisogno (02/01/2027): taratura sul consumo vero, gestione, ordine degli interventi, spessori, piani,
// distacco, zone al sole e all'ombra, nicchie, muffa, quota fissa. Solo calcoli, senza DOM; il bilancio è quello di edificio_energia.js.
// Limiti, passi e soglie sono scelte di EuGEnio, dichiarate nella pagina. Formule in fase5-sito/FORMULE_EDIFICI.md.
(function (radice) {
  const N = () => radice.EUGENIO_ENERGIA || require("./edificio_energia.js");
  const fin = (x) => typeof x === "number" && Number.isFinite(x);
  const lega = (v, a, b) => Math.max(a, Math.min(b, v));

  // ------------------------------------------------------------------ uso e orari
  // la stessa modifica su tutto l'edificio oppure (soloMio) sulla sola parte principale, quella con i campi della pagina
  function mutaUso(us, f, soloMio = false) {
    const u = { ...us, ...f(us) };
    if (Array.isArray(us.parti)) u.parti = us.parti.map((p, i) => (i && soloMio ? p : { ...p, uso: { ...p.uso, ...f(p.uso) } }));
    return u;
  }
  // una parte dell'edificio prende la sua quota dell'aria delle lavorazioni e della potenza scritta
  const usoQuota = (us, q) => ({ ...us, ...(us.processo ? { processo: { ...us.processo, portata: us.processo.portata * q } } : {}), ...(fin(us.potenza) ? { potenza: us.potenza * q } : {}) });
  // d ore in più (o in meno) al giorno, tolte o aggiunte a turno alla sera e al mattino; mai meno di 4 ore
  function orarioCon([a, b], d) {
    const verso = Math.sign(d);
    for (let k = 0; k < Math.abs(Math.round(d)); k++) {
      if (verso < 0) { if (b - a <= 4) break; if (k % 2) a++; else b--; }
      else if (k % 2 ? a > 0 : b >= 24) { if (a <= 0) break; a--; } else if (b < 24) b++;
    }
    return [a, b];
  }

  // ------------------------------------------------------------------ gestione: che cosa cambia senza lavori
  function gestione(us, { gradi = 1, ore = 1 } = {}) {
    const l = [], p = us.parti ? us.parti[0].uso : us, sempre = p.orario[0] === 0 && p.orario[1] === 24 && p.giorni === 7;
    l.push({ id: "gradi", nome: `${String(gradi).replace(".", ",")} ${gradi === 1 ? "grado" : "gradi"} in meno`, uso: mutaUso(us, (u) => ({ inverno: u.inverno - gradi, attenuata: Math.min(u.attenuata, u.inverno - gradi) })) });
    if (ore >= 1) l.push({ id: "ore", nome: `${Math.round(ore)} ${Math.round(ore) === 1 ? "ora" : "ore"} in meno al giorno`, uso: mutaUso(us, (u) => ({ orario: orarioCon(u.orario, -ore) })) });
    if (!sempre) {
      l.push({ id: "notte", nome: "Fuori orario 2 gradi più basso", uso: mutaUso(us, (u) => ({ attenuata: Math.max(5, u.attenuata - 2) })) });
      l.push({ id: "spento", nome: "Fuori orario spento", nota: "antigelo a 5 °C", uso: mutaUso(us, () => ({ attenuata: 5 })) });
      l.push({ id: "continuo", nome: "Stessa temperatura giorno e notte", uso: mutaUso(us, (u) => ({ attenuata: u.inverno })) });
    }
    if (p.giorni > 5) l.push({ id: "giorni", nome: `${p.giorni === 7 ? "Due giorni" : "Un giorno"} alla settimana fuori orario`, uso: mutaUso(us, (u) => ({ giorni: Math.min(u.giorni, 5) })) });
    if (p.rinnovo > 0) l.push({ id: "aria", nome: "Un quinto di aria in meno", nota: "solo se oggi si arieggia troppo", uso: mutaUso(us, (u) => ({ rinnovo: u.rinnovo * 0.8 })) });
    return l;
  }
  // temperatura più bassa in casa nelle ore d'uso della stagione fredda (5 % delle ore): dice se con quella gestione fa freddo
  function minimaInCasa(r, us) {
    const p = us.parti ? us.parti[0].uso : us, n = N(), v = [];
    for (let i = 0; i < r.ti.length; i++) if ((r.cal.mese[i] < 2 || r.cal.mese[i] === 11) && r.cal.giorno[i] < p.giorni && r.cal.ora[i] >= p.orario[0] && r.cal.ora[i] < p.orario[1]) v.push(r.ti[i]);
    return v.length ? n.quantile(v, 0.05) : null;
  }

  // ------------------------------------------------------------------ taratura
  // Ogni dato incerto si muove da solo, entro limiti plausibili, finché calore stimato e calore vero coincidono.
  // x: { ed, inv, us }, eta: rendimento; noti: id dei campi scritti dall'utente; combustibile: false se il consumo è già calore
  const LIMITI_TARATURA = { gradi: 2, ore: 4, aria: [0.5, 1.5], U: [0.8, 1.2], ponti: [0.8, 1.2], eta: 0.1 };
  function incerti({ inv, us }, eta, { noti = [], combustibile = true } = {}) {
    const p = us.parti ? us.parti[0].uso : us, L = LIMITI_TARATURA, h = p.orario[1] - p.orario[0], si = (id) => noti.includes(id), libero = (...id) => { const l = id.filter((k) => !si(k)); return l.length ? l : id; };      // di un gruppo si muovono solo i dati non scritti
    const A = libero("infiltrazione", "rinnovo"), T = libero("u-parete", "u-tetto", "u-pavimento", "u-finestra"), kA = (id, v) => (A.includes(id) ? v : 1), kT = (k, v) => (T.includes(`u-${k}`) ? v : 1);
    const l = [
      { id: "temperatura", nome: "Temperatura d'inverno", u: "°C", dec: 1, base: p.inverno, min: Math.max(16, p.inverno - L.gradi), max: Math.min(24, p.inverno + L.gradi), noto: si("t-inverno"), cambia: (v) => ({ us: mutaUso(us, (y) => ({ inverno: y.inverno + v - p.inverno, attenuata: Math.min(y.attenuata, y.inverno + v - p.inverno) }), true) }), campi: (v) => ({ "t-inverno": v.toFixed(1), ...(p.attenuata > v ? { "t-attenuata": v.toFixed(1) } : {}) }) },
      { id: "orario", nome: "Ore d'uso al giorno", u: "ore", dec: 0, intero: true, base: h, min: Math.max(4, h - L.ore), max: Math.min(24, h + L.ore), noto: si("orario"), cambia: (v) => ({ us: mutaUso(us, (y) => ({ orario: orarioCon(y.orario, Math.round(v - h)) }), true) }), campi: (v) => ({ orario: orarioCon(p.orario, Math.round(v - h)).join("-") }) },
      { id: "aria", nome: "Aria: spifferi e rinnovo", u: "%", dec: 0, perc: true, base: 1, min: L.aria[0], max: L.aria[1], noto: si("infiltrazione") && si("rinnovo"), cambia: (v) => ({ inv: { infiltrazione: inv.infiltrazione * kA("infiltrazione", v) }, us: mutaUso(us, (y) => ({ rinnovo: y.rinnovo * kA("rinnovo", v) }), true) }), campi: (v) => Object.fromEntries(A.map((k) => [k, ((k === "rinnovo" ? p.rinnovo : inv.infiltrazione) * v).toFixed(2)])) },
      { id: "U", nome: "Trasmittanze di muri, tetto, pavimento e finestre", u: "%", dec: 0, perc: true, base: 1, min: L.U[0], max: L.U[1], noto: ["u-parete", "u-tetto", "u-pavimento", "u-finestra"].every(si), cambia: (v) => ({ inv: { U: Object.fromEntries(Object.entries(inv.U).map(([k, y]) => [k, y * kT(k, v)])) } }), campi: (v) => Object.fromEntries(T.map((k) => [k, (inv.U[k.slice(2)] * v).toFixed(2)])) }];
    if (combustibile) l.push({ id: "rendimento", nome: "Rendimento dell'impianto", u: "%", dec: 0, perc: true, base: eta, min: Math.max(0.5, eta - L.eta), max: Math.min(Math.max(1, eta), eta + L.eta), noto: si("rendimento"), cambia: (v) => ({ eta: v }), campi: (v) => ({ rendimento: (100 * v).toFixed(0) }) });
    return l;
  }
  // scarto(stato) = calore stimato − calore vero, in kWh. stati(variabili) → [{ ...variabile, valore, copre, basta }] e combinazione
  function unisci(x, eta, cambi) { const o = { inv: x.inv, us: x.us, eta }; for (const c of cambi) { if (c.inv) o.inv = { ...o.inv, ...c.inv }; if (c.us) o.us = c.us; if (fin(c.eta)) o.eta = c.eta; } return o; }
  // le modifiche all'uso si compongono una sull'altra: per questo ogni variabile si ricalcola sullo stato già cambiato
  function applicaIncerti(x, eta, opz, valori) {
    let y = { inv: x.inv, us: x.us, eta };
    for (const [id, v] of Object.entries(valori)) { const q = incerti(y, y.eta, opz).find((z) => z.id === id); if (q) y = unisci(y, y.eta, [q.cambia(v)]); }
    return y;
  }
  const quantizza = (q, v) => (q.intero ? Math.round(v) : q.id === "temperatura" ? Math.round(10 * v) / 10 : Math.round(100 * v) / 100);
  async function taratura(x, eta, scarto, opz = {}, respira = async () => {}) {
    const g0 = scarto(unisci(x, eta, [])), vars = incerti(x, eta, opz), righe = [];
    const cerca = (f, g1) => { let a = 0, b = 1; if (g1 * g0 > 0) return 1; for (let k = 0; k < 9; k++) { const m = (a + b) / 2; if (f(m) * g0 > 0) a = m; else b = m; } return (a + b) / 2; };
    for (const q of vars) {
      await respira();
      const f = (v) => scarto(unisci(x, eta, [q.cambia(v)])), g = [q.min, q.max].map(f), k = (g0 > 0) === (g[0] < g[1]) ? 0 : 1, lim = k ? q.max : q.min;       // il verso che riduce lo scarto
      if (Math.abs(lim - q.base) < 1e-9 || Math.abs(g[k] - g0) < 1e-6) { righe.push({ ...q, valore: q.base, copre: 0, basta: false, lim }); continue; }
      const t = cerca((s) => f(q.base + s * (lim - q.base)), g[k]), valore = quantizza(q, q.base + t * (lim - q.base)), copre = 1 - f(valore) / g0;
      righe.push({ ...q, valore, lim, copre, basta: Math.abs(1 - copre) < 0.1 });
    }
    // insieme: tutti i dati non scritti dall'utente si spostano della stessa quota del loro intervallo
    const liberi = righe.filter((q) => !q.noto && Math.abs(q.lim - q.base) > 1e-9 && q.copre !== 0), valori = (t) => Object.fromEntries(liberi.map((q) => [q.id, quantizza(q, q.base + t * (q.lim - q.base))]));
    let insieme = null;
    if (liberi.length > 1) { await respira(); const f = (t) => scarto(applicaIncerti(x, eta, opz, valori(t))), t = cerca(f, f(1)), v = valori(t); insieme = { quota: t, valori: v, copre: 1 - f(t) / g0, righe: liberi.map((q) => ({ ...q, valore: v[q.id] })) }; }
    return { scarto: g0, righe, insieme };
  }

  // ------------------------------------------------------------------ ordine degli interventi
  // l: [{ id, nome, x (per applica), costo (€ o null) }]; calore(x unito) → kWh all'anno. Sequenza: ogni volta l'intervento che, aggiunto
  // a quelli già fatti, rende di più (per euro se ci sono tutti i costi, altrimenti in assoluto)
  const unisciLavori = (l) => Object.assign({}, ...l.map((y) => y.x));
  async function ordine(l, calore, respira = async () => {}) {
    const q0 = calore({}), euro = l.length > 0 && l.every((y) => y.costo > 0), fatti = [], passi = []; let q = q0, resto = [...l];
    while (resto.length) {
      await respira();
      const prove = resto.map((y) => { const c = calore(unisciLavori([...fatti, y])); return { y, c, d: q - c, voto: euro ? (q - c) / y.costo : q - c }; }).sort((a, b) => b.voto - a.voto), m = prove[0];
      passi.push({ id: m.y.id, nome: m.y.nome, costo: m.y.costo ?? null, risparmio: m.d, calore: m.c, cumulato: q0 - m.c }); fatti.push(m.y); q = m.c; resto = resto.filter((y) => y !== m.y);
    }
    return { q0, euro, passi };
  }
  // combinazione che risparmia di più dentro la spesa massima: tutte le combinazioni (al più 2^7 = 128)
  async function combinazione(l, calore, spesa, respira = async () => {}) {
    const c = l.filter((y) => y.costo > 0).slice(0, 7); let meglio = null;
    for (let m = 1; m < 1 << c.length; m++) {
      const s = c.filter((_, k) => m & (1 << k)), costo = s.reduce((a, y) => a + y.costo, 0);
      if (costo > spesa) continue;
      if (m % 8 === 0) await respira();
      const q = calore(unisciLavori(s)); if (!meglio || q < meglio.calore - 1e-6) meglio = { nomi: s.map((y) => y.nome), costo, calore: q };
    }
    return meglio;
  }

  // ------------------------------------------------------------------ spessori
  // calore all'anno con 0, 2, 4 … 30 cm; «basta»: primo spessore oltre il quale un centimetro in più toglie meno di `soglia` del calore di oggi
  const SOGLIA_CM = 0.0025;
  function curva(calore, massimo = 30, passo = 2) { const o = []; for (let cm = 0; cm <= massimo; cm += passo) o.push({ cm, kwh: calore(cm) }); return o; }
  function basta(c, soglia = SOGLIA_CM) { for (let k = 1; k < c.length - 1; k++) if ((c[k].kwh - c[k + 1].kwh) / (c[k + 1].cm - c[k].cm) < soglia * c[0].kwh) return c[k].cm; return c[c.length - 1].cm; }
  const cmPer = (U, obiettivo, lambda) => (obiettivo >= U ? 0 : 100 * lambda * (1 / obiettivo - 1 / U));
  // superficie utile persa isolando da dentro: m² di parete / altezza del piano × (isolante + lastra)
  const LASTRA_CM = 1.5;
  const superficiePersa = (areaPareti, altezza, cm) => (areaPareti / altezza) * (cm + LASTRA_CM) / 100;

  // ------------------------------------------------------------------ piani e distacco
  // un piano dell'edificio: terra (pavimento), intermedio, ultimo (tetto), unico. Tra piani alla stessa temperatura non passa calore
  function piano(ed, inv, n, tipo) {
    const q = 1 / n, e = N().scala(ed, q), giu = tipo === "terra" || tipo === "unico", su = tipo === "ultimo" || tipo === "unico";
    return { ed: { ...e, tetto: su ? ed.tetto : 0, falde: ed.falde, volumeSottotetto: ed.volumeSottotetto, pavimento: giu ? ed.pavimento : 0, perimetro: ed.perimetro },
      inv: { ...inv, ...(fin(inv.pontiWK) ? { pontiWK: inv.pontiWK * q } : {}), cassonettiWK: (inv.cassonettiWK || 0) * q } };
  }
  const gruppi = (n) => (n <= 1 ? [["unico", 1]] : n === 2 ? [["terra", 1], ["ultimo", 1]] : [["terra", 1], ["intermedio", n - 2], ["ultimo", 1]]);
  // distacco di una quota di un piano. o: { calori: { tipo: kWh di un piano }, n, tipo, quota (del piano), daiVicini (kWh), fissa (0–1), etaPrima, etaDopo }
  // → combustibile dell'impianto comune prima e dopo, diviso fra chi resta e chi si stacca con la sola quota fissa divisa per superficie
  function distacco(o) {
    const tot = gruppi(o.n).reduce((a, [t, k]) => a + k * o.calori[t], 0), suo = o.calori[o.tipo] * o.quota, sup = o.quota / o.n, comb = (q, e) => q / Math.max(0.1, e);
    const prima = comb(tot, o.etaPrima), dopo = comb(tot - suo + (o.daiVicini || 0), o.etaDopo), quotaCalore = suo / tot;
    const suoPrima = prima * (o.fissa * sup + (1 - o.fissa) * quotaCalore), suoDopo = dopo * o.fissa * sup;
    return { tot, suo, prima, dopo, suoPrima, suoDopo, restoPrima: prima - suoPrima, restoDopo: dopo - suoDopo, superficie: sup,
      pareggio: (() => { const altri = prima - suoPrima, u = tot - suo + (o.daiVicini || 0); return u * (1 - o.fissa * sup) / altri; })() };       // rendimento sotto il quale gli altri pagano di più
  }

  // ------------------------------------------------------------------ parte al sole e parte all'ombra
  // metà dell'edificio per parte, con tetto e pavimento a metà; ogni facciata sta dalla sua parte, est e ovest si dividono
  const AL_SOLE = { SE: 1, S: 1, SO: 1, E: 0.5, O: 0.5, NE: 0, N: 0, NO: 0 };
  function meta(ed, inv, sole) {
    const e = N().scala(ed, 0.5), sup = {};
    for (const s of N().SETTORI) { const k = sole ? AL_SOLE[s] : 1 - AL_SOLE[s], a = ed.superfici[s]; sup[s] = { ...a, lorda: a.lorda * k, vetrata: a.vetrata * k, opaca: a.opaca * k }; }
    return { ed: { ...e, superfici: sup }, inv: { ...inv, ...(fin(inv.pontiWK) ? { pontiWK: inv.pontiWK / 2 } : {}), cassonettiWK: (inv.cassonettiWK || 0) / 2 } };
  }

  // ------------------------------------------------------------------ nicchie sotto le finestre
  // muro più sottile dove sta il radiatore: senza altri dati metà della resistenza del muro
  const uNicchia = (U) => { const Rs = N().RSI + N().RSE; return 1 / (Rs + Math.max(0, 1 / U - Rs) / 2); };

  // ------------------------------------------------------------------ muffa
  // umidità in casa se cambia il ricambio d'aria e il vapore prodotto resta lo stesso: il vapore in più rispetto a fuori va come 1/n
  function umiditaDopo({ ti, ur, te, urEst, nPrima, nDopo }, P) { const pi = ur / 100 * P.psat(ti), pe = urEst / 100 * P.psat(te); return pi <= pe || !(nDopo > 0) ? ur : Math.min(100, 100 * (pe + (pi - pe) * nPrima / nDopo) / P.psat(ti)); }

  // ------------------------------------------------------------------ quota fissa e quota a consumo
  // spesa: € della stagione di riferimento; fissa: quota (0–1); calo: riduzione dei prelievi dai radiatori (0–1); appartamenti uguali che prelevano `tipi` volte la media.
  // Le perdite della rete non calano: con la regola «percento» la quota fissa segue la spesa, con «importo» resta quella di prima.
  function quotaFissa({ spesa, fissa, calo, appartamenti, tipi = [0.3, 1, 2] }) {
    const perso = spesa * fissa, dopo = perso + (spesa - perso) * (1 - calo), f = { percento: dopo * fissa, importo: perso };
    const riga = (k, tot, fi) => (fi + (tot - fi) * k) / appartamenti;
    return { dopo, fissaVera: perso / dopo, righe: tipi.map((k) => ({ k, prima: riga(k, spesa, perso), percento: riga(k, dopo, f.percento), importo: riga(k, dopo, f.importo) })) };
  }

  const X = { mutaUso, usoQuota, orarioCon, gestione, minimaInCasa, LIMITI_TARATURA, incerti, applicaIncerti, taratura, unisciLavori, ordine, combinazione, SOGLIA_CM, curva, basta, cmPer, LASTRA_CM, superficiePersa, piano, gruppi, distacco, AL_SOLE, meta, uNicchia, umiditaDopo, quotaFissa };
  radice.EUGENIO_ANALISI_EDIFICIO = X;
  if (typeof module !== "undefined" && module.exports) module.exports = X;
})(typeof self !== "undefined" ? self : globalThis);
