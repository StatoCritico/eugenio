"use strict";
// Motore fotovoltaico comune a tutte le pagine (fase 20, 26/12/2026), senza DOM: sole, irradianza sul piano, produzione oraria.
// Formule e fonti: fase20-fv-autoconsumo/FORMULE.md, parte A; gemello Python in fase20-fv-autoconsumo/fv/.
// Lo richiamano edifici_calcoli.js (pagine 3D), cer_fv_calcolo.js (CER) e fv_autoconsumo_calcolo.js: un solo numero in tutto il sito.
//
//  sole(data, lat, lon)            posizione del sole (NOAA) e irradianza extraterrestre; azimut da nord, 180 = sud
//  trasponi(ghi, dhi, sole, inclinazione, orientamento, opzioni)   Perez 1990, Hay-Davies o isotropo → { poa, diretta, diffusa,
//                                  riflessa, efficace }; `efficace` = dopo la riflessione del vetro (Martin e Ruiz)
//  potenzaDc(efficace, poa, ta, { gamma, noct })   kW per kWp: spettro, poco sole (Huld, coefficienti di PVGIS), temperatura
//  producibilita(clima, lat, lon, aree, opzioni)   pagine 3D: aree con orizzonti, orientamento 180 = sud, perdite come frazione
//  produzione({ lat, lon, anno, meteo, campi, impianto })   8.760 ore civili, azimut 0 = sud, inverter con curva e taglio
//  calendario(anno, opzioni)       mese, ora, giorno, fascia ARERA, ora legale delle 8.760 ore civili
//
// Perdite come PVGIS: il «14 %» sono cavi, inverter, differenze tra moduli, sporco; vetro, spettro, poco sole e temperatura si
// calcolano ora per ora.
(function (radice) {
  const ORE = 8760, GRAD = Math.PI / 180;
  const GIORNI_MESE = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const AR = 0.16, SPETTRO = 1.009, SOGLIA_GAMMA = -0.0032;
  // poco sole: k1, k2 di PVGIS per il silicio cristallino, moduli recenti («crystSi2025») e precedenti («crystSi»)
  const POCO_SOLE = { recenti: [-0.006756, -0.016444], precedenti: [-0.017237, -0.040465] };
  // PVGIS dà alla posa aderente coefficienti di Faiman più caldi (20/3,2 invece di 26,9/6,2): a 800 W/m² e 1 m/s sono 10 °C
  const NOCT_ADERENTE = 10;
  const PREDEFINITI = { perdite: 0.14, gamma: -0.0029, noct: 43, albedo: 0.2, modello: "perez" };

  // ------------------------------------------------------------------ sole (algoritmo NOAA)
  // data: Date (UTC); restituisce azimut (gradi da nord, orario) e altezza sull'orizzonte (gradi, con rifrazione)
  function sole(data, lat, lon) {
    const jd = data.getTime() / 86400000 + 2440587.5, T = (jd - 2451545) / 36525;
    const L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360;
    const M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
    const e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
    const C = Math.sin(M * GRAD) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * M * GRAD) * (0.019993 - 0.000101 * T) + Math.sin(3 * M * GRAD) * 0.000289;
    const om = 125.04 - 1934.136 * T, lam = L0 + C - 0.00569 - 0.00478 * Math.sin(om * GRAD);
    const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60, eps = eps0 + 0.00256 * Math.cos(om * GRAD);
    const decl = Math.asin(Math.sin(eps * GRAD) * Math.sin(lam * GRAD));
    const y = Math.tan(eps * GRAD / 2) ** 2;
    const eqt = 4 / GRAD * (y * Math.sin(2 * L0 * GRAD) - 2 * e * Math.sin(M * GRAD) + 4 * e * y * Math.sin(M * GRAD) * Math.cos(2 * L0 * GRAD)
      - 0.5 * y * y * Math.sin(4 * L0 * GRAD) - 1.25 * e * e * Math.sin(2 * M * GRAD));
    const minuti = data.getUTCHours() * 60 + data.getUTCMinutes() + data.getUTCSeconds() / 60;
    const ha = ((minuti + eqt + 4 * lon) / 4 - 180) * GRAD, fi = lat * GRAD;
    const cz = Math.min(1, Math.max(-1, Math.sin(fi) * Math.sin(decl) + Math.cos(fi) * Math.cos(decl) * Math.cos(ha)));
    const zen = Math.acos(cz);
    const az = Math.atan2(Math.sin(ha), Math.cos(ha) * Math.sin(fi) - Math.tan(decl) * Math.cos(fi)) / GRAD + 180;
    let alt = 90 - zen / GRAD;
    if (alt > -0.575) alt += 1.02 / Math.tan((alt + 10.3 / (alt + 5.11)) * GRAD) / 60;   // rifrazione (Saemundsson)
    // irradianza extraterrestre normale (W/m²) con la distanza Terra–Sole (Spencer, forma breve)
    const giorno = Math.floor((jd - 2451544.5) % 365.25), extra = 1367 * (1 + 0.033 * Math.cos(2 * Math.PI * giorno / 365.25));
    return { azimut: (az + 360) % 360, altezza: alt, declinazione: decl / GRAD, extra };
  }

  // ------------------------------------------------------------------ irradianza sul piano
  // Perez, Ineichen, Seals, Michalsky, Stewart, Solar Energy 44(5), 1990, pp. 271–289, coefficienti «allsitescomposite1990», gli
  // stessi di pvlib-python (BSD). Massa d'aria di Kasten e Young (1989).
  const PEREZ_EPS = [1.065, 1.23, 1.5, 1.95, 2.8, 4.5, 6.2];
  const PEREZ_F1 = [[-0.008, 0.588, -0.062], [0.13, 0.683, -0.151], [0.33, 0.487, -0.221], [0.568, 0.187, -0.295],
    [0.873, -0.392, -0.362], [1.132, -1.237, -0.412], [1.06, -1.6, -0.359], [0.678, -0.327, -0.25]];
  const PEREZ_F2 = [[-0.06, 0.072, -0.022], [-0.019, 0.066, -0.029], [0.055, -0.064, -0.026], [0.109, -0.152, -0.014],
    [0.226, -0.462, 0.001], [0.288, -0.823, 0.056], [0.264, -1.127, 0.131], [0.156, -1.377, 0.251]];
  function massaAria(zenGradi) {
    if (zenGradi >= 90) return null;
    return 1 / (Math.cos(zenGradi * GRAD) + 0.50572 * (96.07995 - zenGradi) ** -1.6364);
  }
  // parti del cielo diffuso sul piano secondo Perez: { isotropa, circumsolare, orizzonte } (W/m²)
  function perez(dhi, dni, zenGradi, extra, cosAoi, inclinazione) {
    const zero = { isotropa: 0, circumsolare: 0, orizzonte: 0 };
    if (!(dhi > 0)) return zero;
    const z = zenGradi * GRAD, b = inclinazione * GRAD, am = massaAria(zenGradi);
    if (am === null) return { isotropa: dhi * (1 + Math.cos(b)) / 2, circumsolare: 0, orizzonte: 0 };
    const k = 1.041, eps = ((dhi + dni) / dhi + k * z ** 3) / (1 + k * z ** 3), delta = dhi * am / (extra || 1367);
    let i = 0;
    while (i < PEREZ_EPS.length && eps >= PEREZ_EPS[i]) i++;
    const f1 = PEREZ_F1[i], f2 = PEREZ_F2[i];
    const F1 = Math.max(0, f1[0] + f1[1] * delta + f1[2] * z), F2 = f2[0] + f2[1] * delta + f2[2] * z;
    const a = Math.max(0, cosAoi), bb = Math.max(Math.cos(85 * GRAD), Math.cos(z));
    const r = { isotropa: dhi * (1 - F1) * (1 + Math.cos(b)) / 2, circumsolare: dhi * F1 * a / bb, orizzonte: dhi * F2 * Math.sin(b) };
    if (r.isotropa + r.circumsolare + r.orizzonte < 0) return zero;
    return r;
  }
  function hayDavies(dhi, dni, cz, extra, cosAoi, inclinazione) {
    const ai = Math.min(1, dni / extra);
    return { isotropa: dhi * (1 - ai) * (1 + Math.cos(inclinazione * GRAD)) / 2, circumsolare: dhi * ai * Math.max(0, cosAoi) / Math.max(cz, 0.01745), orizzonte: 0 };
  }
  // frazione diffusa oraria di Erbs, Klein e Duffie (Solar Energy 28, 1982) quando la diffusa manca
  function diffusaErbs(ghi, extra, cz) {
    if (cz <= 0.01) return ghi;
    const kt = Math.min(1, ghi / (extra * cz));
    const f = kt <= 0.22 ? 1 - 0.09 * kt : kt <= 0.8 ? 0.9511 - 0.1604 * kt + 4.388 * kt ** 2 - 16.638 * kt ** 3 + 12.336 * kt ** 4 : 0.165;
    return ghi * f;
  }

  // ------------------------------------------------------------------ vetro (Martin e Ruiz, 2001 e 2013)
  const DEN_AR = 1 - Math.exp(-1 / AR);
  const vetroDiretta = (cosAoi) => (cosAoi > 0 ? (1 - Math.exp(-cosAoi / AR)) / DEN_AR : 0);
  const copiaVetro = new Map();
  function vetroDiffusa(inclinazione) {
    let r = copiaVetro.get(inclinazione);
    if (r) return r;
    const b = Math.max(1e-6, inclinazione * GRAD), s = Math.sin(b), c1 = 4 / (3 * Math.PI), c2 = 0.5 * AR - 0.154;
    const k = (t) => 1 - Math.exp(-(c1 + c2 * t) * t / AR);
    r = { cielo: k(s + (Math.PI - b - s) / (1 + Math.cos(b))), terreno: k(s + (b - s) / (1 - Math.cos(b))) };
    if (copiaVetro.size > 500) copiaVetro.clear();
    copiaVetro.set(inclinazione, r);
    return r;
  }

  // Irradianza sul piano (W/m²). beam = false se il sole è dietro l'orizzonte del punto (si perdono la diretta e la
  // circumsolare); fattoreCielo riduce cielo isotropo e fascia all'orizzonte
  function trasponi(ghi, dhi, s, inclinazione, orientamento, { albedo = 0.2, fattoreCielo = 1, beam = true, modello = "perez", bifaccialita = 0 } = {}) {
    if (!(ghi > 0) || s.altezza <= 0) return { poa: 0, diretta: 0, diffusa: 0, riflessa: 0, efficace: 0 };
    const cz = Math.sin(s.altezza * GRAD), b = inclinazione * GRAD, cb = Math.cos(b);
    let dni = cz > 0.087 ? Math.max(0, (ghi - dhi) / cz) : 0;
    dni = Math.min(dni, 1100);
    const cosAoi = Math.cos(s.altezza * GRAD) * Math.sin(b) * Math.cos((s.azimut - orientamento) * GRAD) + cz * cb;
    const diretta = beam ? dni * Math.max(0, cosAoi) : 0, riflessa = ghi * albedo * (1 - cb) / 2;
    const p = modello === "isotropo" ? { isotropa: dhi * (1 + cb) / 2, circumsolare: 0, orizzonte: 0 }
      : modello === "haydavies" ? hayDavies(dhi, dni, cz, s.extra, cosAoi, inclinazione)
        : perez(dhi, dni, 90 - s.altezza, s.extra, cosAoi, inclinazione);
    const circ = beam ? p.circumsolare : 0, cielo = (p.isotropa + p.orizzonte) * fattoreCielo, diffusa = cielo + circ;
    const v = vetroDiffusa(inclinazione);
    let efficace = vetroDiretta(cosAoi) * (diretta + circ) + v.cielo * cielo + v.terreno * riflessa;
    if (bifaccialita > 0) {
      efficace += bifaccialita * ((beam ? dni * Math.max(0, -cosAoi) : 0) + fattoreCielo * dhi * (1 - cb) / 2 + ghi * albedo * (1 + cb) / 2);
    }
    return { poa: diretta + diffusa + riflessa, diretta, diffusa, riflessa, efficace };
  }

  // ------------------------------------------------------------------ modulo
  const pocoSole = (gamma) => (gamma >= SOGLIA_GAMMA - 1e-12 ? POCO_SOLE.recenti : POCO_SOLE.precedenti);
  // kW in continua per kWp, prima delle perdite di sistema; gamma in 1/°C (negativo)
  function potenzaDc(efficace, poa, ta, { gamma = PREDEFINITI.gamma, noct = PREDEFINITI.noct } = {}) {
    const g = Math.max(0, efficace) * SPETTRO / 1000;
    if (!(g > 0)) return 0;
    const k = pocoSole(gamma), l = Math.log(g), tc = ta + poa * (noct - 20) / 800;
    return Math.max(0, g * Math.max(0, 1 + k[0] * l + k[1] * l * l) * (1 + gamma * (tc - 25)));
  }

  // ------------------------------------------------------------------ pagine 3D: aree con orizzonti
  function altezzaOrizzonte(h, azimut) {
    const n = h.length, f = ((azimut % 360) + 360) % 360 / 360 * n, i = Math.floor(f) % n, j = (i + 1) % n, t = f - Math.floor(f);
    return h[i] * (1 - t) + h[j] * t;
  }
  const svf = (h) => h.reduce((s, a) => s + Math.cos(a * GRAD) ** 2, 0) / h.length;
  // cielo visto dal piano inclinato con quell'orizzonte: la funzione è di edifici_calcoli.js, se c'è
  function cieloVistoPred(h, inclinazione, orientamento) {
    const E = radice.EUGENIO_EDIFICI;
    return E && typeof E.cieloVisto === "function" ? E.cieloVisto(h, inclinazione, orientamento) : svf(h);
  }
  // (26/12/2026) ore senza radiazione (null): si riempiono con la media della stessa ora UTC nello stesso mese, come fa la
  // CER per le curve, altrimenti varrebbero zero. Restituisce una copia con ore_ricostruite; senza null, l'oggetto stesso.
  function completaClima(clima) {
    const manca = (x) => x === null || x === undefined;
    if (!clima || !Array.isArray(clima.ghi) || !clima.ghi.some(manca)) return clima;
    const t0 = Date.parse(clima.inizio), passo = clima.passo_ore || 1;
    const chiave = clima.ghi.map((_, i) => { const d = new Date(t0 + i * passo * 3600000); return d.getUTCMonth() * 24 + d.getUTCHours(); });
    const riempi = (v) => {
      if (!Array.isArray(v)) return v;
      const somma = new Float64Array(288), conta = new Uint32Array(288);
      v.forEach((x, i) => { if (!manca(x)) { somma[chiave[i]] += x; conta[chiave[i]]++; } });
      return v.map((x, i) => (manca(x) && conta[chiave[i]] ? somma[chiave[i]] / conta[chiave[i]] : x));
    };
    return { ...clima, ghi: riempi(clima.ghi), dhi: riempi(clima.dhi), t: riempi(clima.t), ore_ricostruite: clima.ghi.filter(manca).length };
  }
  // clima: { inizio (ISO UTC), passo_ore: 1, ghi[], dhi[], t[] } (W/m² medi dell'ora precedente);
  // aree: [{ id, inclinazione, orientamento (180 = sud), kwp, montaggio: "telai"|"aderente", orizzonti: [profilo per punto] }]
  // perdite: frazione, come PVGIS (vetro, spettro, poco sole e temperatura si calcolano a parte)
  function producibilita(clima, lat, lon, aree, opzioni = {}) {
    const { perdite, gamma, noct, albedo, modello } = { ...PREDEFINITI, ...Object.fromEntries(Object.entries(opzioni).filter(([, v]) => v !== undefined && v !== null)) };
    clima = completaClima(clima);
    const cielo = opzioni.cieloVisto || cieloVistoPred, alb = Array.isArray(albedo) ? albedo : new Array(12).fill(albedo);
    const t0 = Date.parse(clima.inizio), n = clima.ghi.length, passo = clima.passo_ore || 1;
    const viste = aree.map((a) => (a.orizzonti || []).map((h) => cielo(h, a.inclinazione, a.orientamento)));
    const out = aree.map((a, k) => ({ id: a.id, kwh: 0, kwhSenzaOmbre: 0, mensile: new Array(12).fill(0), mensileSenzaOmbre: new Array(12).fill(0),
      svf: viste[k].length ? viste[k].reduce((s, x) => s + x, 0) / viste[k].length : 1, poa: 0, poa_libera: 0, poa_mensile: new Array(12).fill(0),
      ...(opzioni.ore ? { ore: new Float64Array(n) } : {}) }));
    for (let i = 0; i < n; i++) {
      const ghi = clima.ghi[i];
      if (!(ghi > 0)) continue;
      const d = new Date(t0 + (i * passo - 0.5) * 3600000), s = sole(d, lat, lon);
      if (s.altezza <= 0) continue;
      const dd = clima.dhi ? clima.dhi[i] : null, dhi = dd === null || dd === undefined ? diffusaErbs(ghi, s.extra, Math.sin(s.altezza * GRAD)) : Math.min(dd, ghi);
      const ta = clima.t && clima.t[i] !== null && clima.t[i] !== undefined ? clima.t[i] : 15, mese = d.getUTCMonth(), al = alb[mese];
      aree.forEach((a, k) => {
        const mod = { gamma, noct: noct + (a.montaggio === "aderente" ? NOCT_ADERENTE : 0) }, o = out[k];
        const libero = trasponi(ghi, dhi, s, a.inclinazione, a.orientamento, { modello, albedo: al });
        let poa = libero.poa, eff = libero.efficace;
        const pts = a.orizzonti || [];
        if (pts.length) {
          poa = 0; eff = 0;
          pts.forEach((h, j) => {
            const r = trasponi(ghi, dhi, s, a.inclinazione, a.orientamento, { fattoreCielo: viste[k][j], beam: s.altezza > altezzaOrizzonte(h, s.azimut), modello, albedo: al });
            poa += r.poa; eff += r.efficace;
          });
          poa /= pts.length; eff /= pts.length;
        }
        const e0 = a.kwp * potenzaDc(libero.efficace, libero.poa, ta, mod) * (1 - perdite) * passo;
        const e = pts.length ? a.kwp * potenzaDc(eff, poa, ta, mod) * (1 - perdite) * passo : e0;
        o.kwh += e; o.kwhSenzaOmbre += e0; o.mensile[mese] += e; o.mensileSenzaOmbre[mese] += e0;
        o.poa += poa * passo / 1000; o.poa_libera += libero.poa * passo / 1000; o.poa_mensile[mese] += poa * passo / 1000;
        if (o.ore) o.ore[i] = e;
      });
    }
    out.forEach((o) => { o.perdita = o.kwhSenzaOmbre > 0 ? 100 * (1 - o.kwh / o.kwhSenzaOmbre) : 0; });
    return out;
  }

  // ------------------------------------------------------------------ calendario civile (FORMULE.md, A1)
  const bisestile = (a) => (a % 4 === 0 && a % 100 !== 0) || a % 400 === 0;
  function pasqua(anno) {              // Meeus: [mese, giorno]
    const a = anno % 19, b = Math.floor(anno / 100), c = anno % 100, d = Math.floor(b / 4), e = b % 4, g = Math.floor((8 * b + 13) / 25);
    const j = (19 * a + b - d - g + 15) % 30, k = Math.floor(c / 4), l = c % 4, n = (32 + 2 * e + 2 * k - j - l) % 7, q = Math.floor((a + 11 * j + 22 * n) / 451);
    const x = j + n - 7 * q + 114;
    return [Math.floor(x / 31), x % 31 + 1];
  }
  const FESTIVI = ["01-01", "01-06", "pasquetta", "04-25", "05-01", "06-02", "08-15", "10-04", "11-01", "12-08", "12-25", "12-26"];
  const ultimaDomenica = (anno, mese0) => { const d = new Date(Date.UTC(anno, mese0 + 1, 0)); return d.getUTCDate() - d.getUTCDay(); };
  function fasciaDi(giornoSettimana, festivo, ora) {
    if (festivo || giornoSettimana === 0) return 3;
    if (giornoSettimana === 6) return ora >= 7 && ora < 23 ? 2 : 3;
    return ora >= 8 && ora < 19 ? 1 : ora >= 7 && ora < 23 ? 2 : 3;
  }
  const copiaCal = new Map();
  function calendario(anno, { oraLegale = true, festivi = FESTIVI, quattroOttobre = null } = {}) {
    const chiave = JSON.stringify([anno, oraLegale, festivi, quattroOttobre]);
    if (copiaCal.has(chiave)) return copiaCal.get(chiave);
    const ott4 = quattroOttobre === null || quattroOttobre === undefined ? anno >= 2026 : quattroOttobre, insieme = new Set();
    const mg = (m, g) => `${String(m).padStart(2, "0")}-${String(g).padStart(2, "0")}`;
    for (const f of festivi) {
      if (!f) continue;
      if (f === "pasquetta") { const [m, g] = pasqua(anno), d = new Date(Date.UTC(anno, m - 1, g + 1)); insieme.add(mg(d.getUTCMonth() + 1, d.getUTCDate())); }
      else if (f !== "10-04" || ott4) insieme.add(f);
    }
    const dm = ultimaDomenica(anno, 2), dott = ultimaDomenica(anno, 9);
    const c = { anno, mese: new Uint8Array(ORE), giornoMese: new Uint8Array(ORE), ora: new Uint8Array(ORE), fascia: new Uint8Array(ORE), tipo: new Uint8Array(ORE),
      ol: new Uint8Array(ORE), fisiche: new Uint8Array(ORE), utcMezzo: new Float64Array(ORE), bisestile: bisestile(anno) };
    let h = 0;
    for (let m = 1; m <= 12; m++) for (let g = 1; g <= GIORNI_MESE[m - 1]; g++) {
      const gs = new Date(Date.UTC(anno, m - 1, g)).getUTCDay(), fest = insieme.has(mg(m, g)), t0 = Date.UTC(anno, m - 1, g);
      for (let o = 0; o < 24; o++, h++) {
        const x = m * 10000 + g * 100 + o, dentro = x >= 30000 + dm * 100 + 2 && x < 100000 + dott * 100 + 3;
        c.mese[h] = m - 1; c.giornoMese[h] = g; c.ora[h] = o; c.fascia[h] = fasciaDi(gs, fest, o) - 1;
        c.tipo[h] = fest || gs === 0 ? 2 : gs === 6 ? 1 : 0;       // 0 feriale, 1 sabato, 2 domenica o festivo
        c.ol[h] = oraLegale && dentro ? 1 : 0;
        c.fisiche[h] = !oraLegale ? 1 : x === 30000 + dm * 100 + 2 ? 0 : x === 100000 + dott * 100 + 2 ? 2 : 1;
        c.utcMezzo[h] = t0 + (o + 0.5 - 1 - c.ol[h]) * 3600000;
      }
    }
    if (copiaCal.size > 12) copiaCal.clear();
    copiaCal.set(chiave, c);
    return c;
  }
  // riga del meteo da leggere per l'ora civile h
  const rigaMeteo = (h, ol, rif) => ((h - (rif === "utc" ? 1 + ol : rif === "solare" ? ol : 0)) % ORE + ORE) % ORE;
  const copiaSole = new Map();
  function soleAnno(cal, lat, lon) {       // il sole delle 8.760 ore: si riusa quando cambiano solo gli altri ingressi
    const chiave = [cal.anno, lat, lon, cal.ol[4000]].join("|");
    let r = copiaSole.get(chiave);
    if (!r) { r = Array.from(cal.utcMezzo, (t) => sole(new Date(t), lat, lon)); if (copiaSole.size > 3) copiaSole.clear(); copiaSole.set(chiave, r); }
    return r;
  }

  // ------------------------------------------------------------------ inverter (FORMULE.md, A6)
  const CURVA_INVERTER = [[5, 10, 20, 30, 50, 100], [95.4, 98.4, 99.9, 100.4, 100.4, 99.9]];
  function interpola(x, [xs, ys]) {
    let n = xs.length; while (n > 1 && (xs[n - 1] === null || xs[n - 1] === undefined)) n--;
    if (x <= xs[0]) return ys[0];
    for (let i = 1; i < n; i++) if (x <= xs[i]) return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]);
    return ys[n - 1];
  }
  // dentro l'ora (FORMULE.md, A7): quattro quarti con la stessa media; pendenza dalle ore vicine e variabilità tipica delle nuvole
  const TAU = [-0.375, -0.125, 0.125, 0.375], UU = [1, -3, 3, -1].map((x) => x / Math.sqrt(5));
  function forma(sereno, pin) {             // sereno: indice di cielo sereno, -1 = non definito
    const k = new Float64Array(4 * ORE).fill(1);
    for (let h = 0; h < ORE; h++) {
      if (!(pin[h] > 0) && sereno[h] < 0) continue;
      const x = sereno[h], a = h > 0 && sereno[h - 1] >= 0 ? sereno[h - 1] : x, b = h < ORE - 1 && sereno[h + 1] >= 0 ? sereno[h + 1] : x;
      const s = x < 0 ? 0 : Math.min(0.45, 0.8 * x * Math.max(0, 1 - x) + 0.5 * Math.sqrt(((x - a) ** 2 + (x - b) ** 2) / 2));
      const t = pin[h] > 0 ? Math.max(-1, Math.min(1, ((h < ORE - 1 ? pin[h + 1] : 0) - (h > 0 ? pin[h - 1] : 0)) / 2 / pin[h])) : 0;
      for (let q = 0; q < 4; q++) k[4 * h + q] = 1 + t * TAU[q] + s * UU[q];
    }
    return k;
  }
  // uscita dell'inverter quarto per quarto: { ac, quarti (kWh), inverter (kW medi), tagliata }
  function versoRete(utile, k, pac, k0, distacchi) {
    const ac = new Float64Array(ORE), quarti = new Float64Array(4 * ORE), inverter = new Float64Array(ORE), tagliata = new Float64Array(ORE), f = 1 - distacchi / 100;
    for (let h = 0; h < ORE; h++) {
      if (!(utile[h] > 0)) continue;
      let t = 0, s = 0;
      for (let q = 0; q < 4; q++) {
        const x = utile[h] * k[4 * h + q], i = Math.min(x, pac); t += Math.max(0, x - pac);
        s += quarti[4 * h + q] = (i - k0 * i * i) * (i > 0.7 * pac ? f : 1) / 4;
      }
      ac[h] = s; tagliata[h] = t / 4; inverter[h] = utile[h] - t / 4;
    }
    return { ac, quarti, inverter, tagliata };
  }
  // campi: [{ kwp, inclinazione, azimut (0 = sud), ombre (%), ombre_mensili? (12 valori %) }]
  // impianto, percentuali in punti: { gamma, noct, perdite, dc_ac, potenza_ac, rendimento_inverter, soglia_avvio, curva_inverter, albedo[12],
  //   bifaccialita, trasposizione, fornitura, cavo_lunghezza, cavo_sezione, perdita_distacchi, riferimento, ora_legale, festivo_4_ottobre, festivi,
  //   temperatura_mensile[12], escursione_mensile[12] }
  function produzione({ lat, lon, anno = 2025, meteo, campi, impianto = {} }) {
    const I = { gamma: -0.29, noct: 43, perdite: 14, dc_ac: 1.2, potenza_ac: null, rendimento_inverter: 98.4, soglia_avvio: 0.5, curva_inverter: CURVA_INVERTER, albedo: 0.2,
      bifaccialita: 0, trasposizione: "perez", fornitura: "trifase", cavo_lunghezza: 0, cavo_sezione: null, perdita_distacchi: 0, riferimento: "utc", ora_legale: true,
      festivo_4_ottobre: null, festivi: FESTIVI, temperatura_mensile: null, escursione_mensile: null,
      ...Object.fromEntries(Object.entries(impianto).filter(([, v]) => v !== undefined && v !== null)) };
    if (!meteo || !meteo.ghi || meteo.ghi.length !== ORE) throw new Error("servono 8.760 valori orari di irradianza");
    const cal = calendario(anno, { oraLegale: I.ora_legale, festivi: I.festivi, quattroOttobre: I.festivo_4_ottobre }), S = soleAnno(cal, lat, lon);
    const C = campi.filter((c) => c.kwp > 0), kwp = C.reduce((s, c) => s + c.kwp, 0), alb = Array.isArray(I.albedo) ? I.albedo : new Array(12).fill(I.albedo);
    const pac = I.potenza_ac || kwp / I.dc_ac, eta = I.rendimento_inverter / 100, ks = Math.min(1, (1 - I.perdite / 100) / eta), gamma = I.gamma / 100;
    const vuoto = (x) => x === null || x === undefined || Number.isNaN(x);
    const kc = I.cavo_lunghezza > 0 && I.cavo_sezione > 0 ? (I.fornitura === "monofase" ? 2 * 0.0225 * I.cavo_lunghezza * pac * 1000 / (I.cavo_sezione * 230 ** 2)
      : 0.0225 * I.cavo_lunghezza * pac * 1000 / (I.cavo_sezione * 400 ** 2)) : 0;
    const V = () => new Float64Array(ORE), dc = V(), piano = V(), utile = V(), ta = V(), ghiCivile = V(), pinO = V(), sereno = V().fill(-1);
    const perCampo = C.map((c) => ({ ...c, dc: 0, piano: 0 }));
    let mancanti = 0, senzaDiffusa = 0;
    for (let h = 0; h < ORE; h++) {
      const r = rigaMeteo(h, cal.ol[h], I.riferimento), m = cal.mese[h], g0 = meteo.ghi[r], t0 = meteo.t ? meteo.t[r] : null;
      if (vuoto(g0)) mancanti++;
      const tm = I.temperatura_mensile && !vuoto(I.temperatura_mensile[m]) ? I.temperatura_mensile[m] : null;
      ta[h] = !vuoto(t0) ? t0 : tm === null ? 15 : tm + ((I.escursione_mensile && I.escursione_mensile[m]) || 0) / 2 * Math.cos(2 * Math.PI * (cal.ora[h] - 15) / 24);
      const ghi = g0 > 0 ? g0 : 0, s = S[h];
      ghiCivile[h] = ghi;
      if (!(ghi > 0) || s.altezza <= 0 || cal.fisiche[h] === 0) continue;
      const d0 = meteo.dhi ? meteo.dhi[r] : null;
      if (vuoto(d0)) senzaDiffusa++;
      const dhi = vuoto(d0) ? diffusaErbs(ghi, s.extra, Math.sin(s.altezza * GRAD)) : Math.min(Math.max(0, d0), ghi);
      let pdc = 0, poa = 0;
      for (let k = 0; k < C.length; k++) {
        const c = C[k], x = trasponi(ghi, dhi, s, c.inclinazione, c.azimut + 180, { albedo: alb[m], modello: I.trasposizione, bifaccialita: I.bifaccialita });
        const omb = c.ombre_mensili ? c.ombre_mensili[m] : c.ombre || 0, e = c.kwp * potenzaDc(x.efficace, x.poa, ta[h], { gamma, noct: I.noct }) * (1 - omb / 100);
        pdc += e; poa += c.kwp * x.poa; perCampo[k].dc += e; perCampo[k].piano += x.poa / 1000;
      }
      piano[h] = poa / kwp; dc[h] = pdc;
      const pin = ks * pdc, x = 100 * pin * eta / pac, cz = Math.sin(s.altezza * GRAD);
      utile[h] = x < I.soglia_avvio ? 0 : pin * eta * interpola(x, I.curva_inverter) / 100; pinO[h] = pin;
      if (cz > 0.1) sereno[h] = Math.min(1.2, ghi / (1098 * cz * Math.exp(-0.057 / cz)));
    }
    const fattori = forma(sereno, pinO), { ac, quarti, inverter, tagliata } = versoRete(utile, fattori, pac, kc / pac, I.perdita_distacchi);
    const som = (v) => { let s = 0; for (let h = 0; h < ORE; h++) s += v[h]; return s; }, tac = som(ac), tdc = som(dc);
    perCampo.forEach((c) => { c.kwh = tdc > 0 ? tac * c.dc / tdc : 0; });
    return { ac, quarti, fattori, dc, piano, tagliata, utile, inverter, temperatura: ta, ghi: ghiCivile, perCampo, kwp, pac, caduta: 100 * kc, oreMeteoMancanti: mancanti, oreSenzaDiffusa: senzaDiffusa,
      totale: tac, irradiazione: som(piano) / 1000, calendario: cal };
  }

  const API = { ORE, GIORNI_MESE, PREDEFINITI, SPETTRO, POCO_SOLE, SOGLIA_GAMMA, NOCT_ADERENTE, FESTIVI, CURVA_INVERTER, sole, massaAria, perez, hayDavies, diffusaErbs,
    vetroDiretta, vetroDiffusa, trasponi, pocoSole, potenzaDc, completaClima, producibilita, pasqua, fasciaDi, calendario, rigaMeteo, interpola, versoRete, produzione };
  radice.EUGENIO_FV = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);
