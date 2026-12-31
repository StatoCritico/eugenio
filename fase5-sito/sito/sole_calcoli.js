"use strict";
// Sole, ombre e orizzonte sui tetti veri (26/12/2026), senza DOM: lo usano le pagine «Ombre e percorso del sole», «Sole e
// irradiazione su tetti e facciate» e «Producibilità con le ombre» (sole_grafici.js, fv_producibilita.js), edificio3d.js per
// gli ostacoli e il Web Worker ombre_worker.js. Coordinate locali in metri (x est, y nord), angoli in gradi, azimut da nord
// in senso orario (180 = sud), come edifici_calcoli.js, che va caricato prima.
//
//  volumi(c, dz)       corpo → volumi con la gronda e le falde che si vedono nella vista 3D (stesse regole di vista3d.js:
//                      pezzi della sagoma, falde 3D del rilievo, falde stimate o scelte a mano, volumi tecnici)
//  orizzonte(p, …)     profilo d'orizzonte di un punto con le falde vere: un edificio isolato non fa ombra al proprio tetto
//  liberaPiano(h, …)   toglie dal profilo ciò che sta dietro il piano dei moduli (il sole lì non li colpirebbe comunque)
//  cieloVisto(h, …)    quota di cielo che un piano inclinato vede davvero (1 = libero, anche in facciata)
//  percorso, oreDiSole diagramma del percorso del sole e ore di sole di un punto
//  leggiOrizzonte, scriviOrizzonte   «azimut:altezza, …» (stesso formato di Download anni tipo) e CSV
(function (radice) {
  const E = radice.EUGENIO_EDIFICI || (typeof require === "function" ? require("./edifici_calcoli.js") : null);
  const GRAD = Math.PI / 180, PENDENZA_MIN = 2;      // sotto 2° la falda è piana, come in vista3d.js
  const finito = (v) => v !== null && v !== undefined && v !== "" && Number.isFinite(+v);
  const aperto = (r) => { const o = r.slice(); while (o.length > 1 && o[0][0] === o[o.length - 1][0] && o[0][1] === o[o.length - 1][1]) o.pop(); return o; };

  // ------------------------------------------------------------------ falde
  // piano ai minimi quadrati z = a·x + b·y + c dei vertici 3D
  function pianoDi(pts) {
    const n = pts.length, mx = pts.reduce((s, q) => s + q[0], 0) / n, my = pts.reduce((s, q) => s + q[1], 0) / n, mz = pts.reduce((s, q) => s + q[2], 0) / n;
    let xx = 0, xy = 0, yy = 0, xz = 0, yz = 0;
    for (const q of pts) { const x = q[0] - mx, y = q[1] - my, z = q[2] - mz; xx += x * x; xy += x * y; yy += y * y; xz += x * z; yz += y * z; }
    const det = xx * yy - xy * xy;
    const a = Math.abs(det) < 1e-9 ? 0 : (xz * yy - yz * xy) / det, b = Math.abs(det) < 1e-9 ? 0 : (yz * xx - xz * xy) / det;
    return [a, b, mz - a * mx - b * my];
  }
  const quota = (P, p) => P[0] * p[0] + P[1] * p[1] + P[2];
  const pendenza = (P) => Math.atan(Math.hypot(P[0], P[1])) / GRAD;
  const orientamento = (P) => (Math.atan2(-P[0], -P[1]) / GRAD + 360) % 360;
  // falde del corpo [{ id, ring, piano: [a, b, c] }], quote sopra il piede: dal rilievo (falde3d) o dai piani stimati
  function faldeDi(c) {
    const out = [];
    if (Array.isArray(c.falde3d) && c.falde3d.length) {
      c.falde3d.forEach((a, k) => {
        const pts = aperto(a).filter((q) => q.length >= 3 && q.every(Number.isFinite));
        if (pts.length >= 3) out.push({ id: `D${k + 1}`, ring: pts.map((q) => [q[0], q[1]]), piano: pianoDi(pts), fonte: (c.falde && c.falde[k] && c.falde[k].fonte) || null });
      });
      if (out.length) return out;
    }
    for (const f of Array.isArray(c.falde) ? c.falde : []) {
      if (!(f.pendenza >= PENDENZA_MIN) || !finito(f.alto) || !finito(f.basso) || !Array.isArray(f.ring)) continue;
      const r = aperto(f.ring);
      if (r.length < 3) continue;
      const az = (+f.orientamento || 0) * GRAD, d = [Math.sin(az), Math.cos(az)];
      const s = r.map((q) => q[0] * d[0] + q[1] * d[1]), s0 = Math.min(...s), s1 = Math.max(...s);
      // la pendenza è quella della falda; l'orientamento è scritto in gradi interi, quindi la quota si aggancia a metà discesa
      const g = Math.tan(Math.min(80, +f.pendenza) * GRAD), c = (+f.alto + +f.basso) / 2 + g * (s0 + s1) / 2;
      out.push({ id: f.id, ring: r, piano: [-g * d[0], -g * d[1], c], fonte: f.fonte || null });
    }
    return out;
  }
  // volumi di un corpo: [{ corpo, ring, buchi, gronda, falde, tecnico }] con quote assolute (piede = dz)
  function volumi(c, dz = 0) {
    const su = (f) => ({ ...f, piano: [f.piano[0], f.piano[1], f.piano[2] + dz] }), out = [];
    const tecnici = (l) => (l || []).forEach((v) => out.push({ corpo: c.id, edificio: c.edificio, ring: aperto(v.ring), buchi: [], gronda: +v.alto + dz, falde: [], tecnico: true }));
    if (Array.isArray(c.pezzi) && c.pezzi.length >= 2) {
      const tutte = faldeDi(c);
      c.pezzi.forEach((q, k) => {
        const r = aperto(q.ring || []);
        if (r.length < 3 || !(+q.gronda > 0)) return;
        let f = Array.isArray(q.falde3d) && q.falde3d.length ? faldeDi({ falde3d: q.falde3d, falde: (q.fonti || []).map((fonte) => ({ fonte })) }) : [];
        if (!f.length) f = tutte.filter((x) => E.dentro(E.centroide(x.ring), r));
        if (!f.length && finito(q.colmo) && +q.colmo > +q.gronda + 0.3 && q.forma !== "piano" && E.faldeStimate) {
          const s = E.faldeStimate({ ring: r, buchi: [], gronda: +q.gronda, colmo: +q.colmo }, q.forma || null);
          if (s) f = faldeDi({ falde: s.falde });
        }
        if (q.forma === "piano") f = [];
        out.push({ corpo: c.id, edificio: c.edificio, ring: r, buchi: [], gronda: +q.gronda + dz, falde: f.map((x) => su({ ...x, id: `P${k + 1}·${x.id}` })), pezzo: k + 1 });
        tecnici(q.volumi);
      });
      if (out.length) return out;
    }
    out.push({ corpo: c.id, edificio: c.edificio, ring: aperto(c.ring), buchi: (c.buchi || []).map(aperto).filter((b) => b.length >= 3), gronda: +c.gronda + dz, falde: faldeDi(c).map(su) });
    tecnici(c.volumi);
    return out;
  }
  const cima = (v) => Math.max(v.gronda, ...v.falde.flatMap((f) => f.ring.map((q) => quota(f.piano, q))));
  // quota del tetto di un volume sopra (x, y): la falda che contiene il punto, altrimenti la gronda; null fuori dalla pianta
  function quotaTetto(v, p) {
    if (!E.dentro(p, v.ring) || (v.buchi || []).some((b) => E.dentro(p, b))) return null;
    let z = -Infinity;
    for (const f of v.falde) if (E.dentro(p, f.ring)) z = Math.max(z, quota(f.piano, p));
    return Number.isFinite(z) ? z : v.gronda;
  }

  // ------------------------------------------------------------------ orizzonte
  // ostacoli: [{ ring, cima }] (prismi: alberi, volumi piani) o volumi con falde ({ ring, buchi, gronda, falde }). Per ogni
  // lato: le sole direzioni che attraversa, con la quota del tetto in quel punto (lungo una falda l'angolo più alto è
  // sempre su uno dei suoi lati, perciò bastano i lati). `chi`: { di: [], a: [] } riceve
  // anche l'indice dell'ostacolo che fa da orizzonte e la sua distanza (m).
  function orizzonte(p, ostacoli, nDir = 72, maxDist = 250, chi = null) {
    const h = new Float32Array(nDir), passo = 2 * Math.PI / nDir;
    const lato = (a, b, za, zb, io) => {
      const ax = a[0] - p[0], ay = a[1] - p[1], bx = b[0] - p[0], by = b[1] - p[1];
      if (za <= p[2] && zb <= p[2]) return;
      let t0 = Math.atan2(ax, ay), dt = Math.atan2(bx, by) - t0;
      if (dt > Math.PI) dt -= 2 * Math.PI; else if (dt < -Math.PI) dt += 2 * Math.PI;
      if (dt < 0) { t0 += dt; dt = -dt; }
      const ex = bx - ax, ey = by - ay;
      for (let k = Math.ceil(t0 / passo - 1e-9); k * passo <= t0 + dt + 1e-9; k++) {
        const ux = Math.sin(k * passo), uy = Math.cos(k * passo), den = ux * ey - uy * ex;
        if (Math.abs(den) < 1e-12) continue;
        const t = (ax * ey - ay * ex) / den, s = Math.min(1, Math.max(0, (ax * uy - ay * ux) / den));
        if (t <= 0.05 || t > maxDist) continue;
        const dz = za + (zb - za) * s - p[2];
        if (dz <= 0) continue;
        const ang = Math.atan(dz / t) / GRAD, i = ((k % nDir) + nDir) % nDir;
        if (ang > h[i]) { h[i] = ang; if (chi) { chi.di[i] = io; chi.a[i] = t; } }
      }
    };
    ostacoli.forEach((o, io) => {
      const g = o.gronda === undefined ? o.cima : o.gronda;
      for (const r of [o.ring, ...(o.buchi || [])]) for (let i = 0, n = r.length; i < n; i++) lato(r[i], r[(i + 1) % n], g, g, io);
      for (const f of o.falde || []) for (let i = 0, r = f.ring, n = r.length; i < n; i++) {
        const a = r[i], b = r[(i + 1) % n];
        lato(a, b, quota(f.piano, a), quota(f.piano, b), io);
      }
    });
    return h;
  }
  const altezza = (h, az) => E.altezzaOrizzonte(h, az);
  const { dietroIlPiano, cieloVisto } = E;
  function liberaPiano(h, inclinazione, orient, tolleranza = 0.5) {
    const n = h.length;
    return Array.from(h, (x, k) => (x <= dietroIlPiano(k * 360 / n, inclinazione, orient) + tolleranza ? 0 : x));
  }

  // ------------------------------------------------------------------ percorso del sole
  const GIORNI = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  // curve del giorno 21 dei mesi scelti: [{ mese, giorno, punti: [{ az, alt, minuti }] }], minuti in ora solare (UTC+1)
  function percorso(lat, lon, anno, { mesi = [11, 0, 1, 2, 3, 4, 5], giorno = 21, passo = 10 } = {}) {
    return mesi.map((mese) => {
      const punti = [];
      for (let m = 0; m < 1440; m += passo) {
        const s = E.sole(new Date(Date.UTC(anno, mese, giorno, 0, m) - 3600000), lat, lon);
        if (s.altezza > -1) punti.push({ az: s.azimut, alt: s.altezza, minuti: m });
      }
      return { mese, giorno, punti };
    });
  }
  // linee delle ore solari: per ogni ora intera il punto del sole dal solstizio d'inverno a quello d'estate
  function lineeOre(lat, lon, anno) {
    const out = [];
    for (let o = 4; o <= 21; o++) {
      const punti = [];
      for (let g = -10; g <= 171; g += 6) {
        const s = E.sole(new Date(Date.UTC(anno, 0, 1 + g, o) - 3600000), lat, lon);
        if (s.altezza > 0) punti.push({ az: s.azimut, alt: s.altezza });
      }
      if (punti.length > 1) out.push({ ora: o, punti });
    }
    return out;
  }
  // ore di sole di un giorno (UTC) in un punto con l'orizzonte h; con un piano (inclinazione, orientamento) conta solo il
  // sole davanti alla superficie. → { possibili (sole sopra l'orizzonte libero), sole, tratti: [[inizio, fine] in Date] }
  function oreGiorno(lat, lon, anno, mese, giorno, h, piano = null, passo = 5) {
    const t0 = Date.UTC(anno, mese, giorno) - 3600000; // il giorno solare italiano
    let possibili = 0, sole = 0;
    const tratti = [];
    for (let m = passo / 2; m < 1440; m += passo) {
      const t = t0 + m * 60000, s = E.sole(new Date(t), lat, lon);
      if (s.altezza <= 0) continue;
      possibili += passo;
      if (h && s.altezza <= altezza(h, s.azimut)) continue;
      if (piano && s.altezza <= 90 && Math.cos(s.altezza * GRAD) * Math.sin(piano.inclinazione * GRAD) * Math.cos((s.azimut - piano.orientamento) * GRAD)
        + Math.sin(s.altezza * GRAD) * Math.cos(piano.inclinazione * GRAD) <= 0) continue;
      sole += passo;
      const a = t - passo * 30000, b = t + passo * 30000, u = tratti[tratti.length - 1];
      if (u && a - u[1] < 1000) u[1] = b; else tratti.push([a, b]);
    }
    return { possibili: possibili / 60, sole: sole / 60, tratti: tratti.map((x) => x.map((t) => new Date(t))) };
  }
  // ore di sole dell'anno: totale, mensile (12) e media al giorno; ogni quinto giorno, pesato per i giorni del mese
  function oreAnno(lat, lon, anno, h, piano = null) {
    const mensile = new Array(12).fill(0), possibili = new Array(12).fill(0);
    for (let m = 0; m < 12; m++) {
      const gg = [3, 8, 13, 18, 23, 28];
      for (const g of gg) { const r = oreGiorno(lat, lon, anno, m, g, h, piano, 10); mensile[m] += r.sole * GIORNI[m] / gg.length; possibili[m] += r.possibili * GIORNI[m] / gg.length; }
    }
    const somma = (v) => v.reduce((a, b) => a + b, 0);
    return { mensile, possibili, sole: somma(mensile), totale: somma(possibili) };
  }

  // ------------------------------------------------------------------ irradiazione su piani qualsiasi (tetti e facciate)
  // radiazione diffusa dell'ora: dal meteo o, dove manca, dal modello di Erbs, come fv_motore.js
  const FV = () => radice.EUGENIO_FV || (typeof require === "function" ? require("./fv_motore.js") : null);
  const diffusa = (clima, i, ghi, s) => (clima.dhi && finito(clima.dhi[i]) ? Math.min(clima.dhi[i], ghi) : FV().diffusaErbs(ghi, s.extra, Math.sin(s.altezza * GRAD)));
  // clima come per producibilita (medie dell'ora che finisce all'istante scritto, UTC), piani [{ inclinazione, orientamento }],
  // orizzonti uno per piano (o null) → [{ annuo, libero (senza ombre), mensile, liberoMensile, cielo }] in kWh/m²
  function irradiazione(clima, lat, lon, piani, orizzonti, { albedo = 0.2 } = {}) {
    const t0 = Date.parse(clima.inizio), n = clima.ghi.length, fine = clima.riferimento === "inizio" ? 0.5 : -0.5;
    const out = piani.map((p, k) => ({ annuo: 0, libero: 0, mensile: new Array(12).fill(0), liberoMensile: new Array(12).fill(0),
      cielo: orizzonti && orizzonti[k] ? cieloVisto(orizzonti[k], p.inclinazione, p.orientamento) : 1 }));
    // piani uguali (stessa inclinazione, stesso orientamento) si trasporpongono una volta sola: con centinaia di pezzi conta
    const gruppi = new Map();
    piani.forEach((p, k) => { const q = `${p.inclinazione}|${p.orientamento}`; if (!gruppi.has(q)) gruppi.set(q, []); gruppi.get(q).push(k); });
    for (let i = 0; i < n; i++) {
      const ghi = clima.ghi[i];
      if (!(ghi > 0)) continue;
      const d = new Date(t0 + (i * (clima.passo_ore || 1) + fine) * 3600000), s = E.sole(d, lat, lon);
      if (s.altezza <= 0) continue;
      const dhi = diffusa(clima, i, ghi, s);
      const mese = new Date(d.getTime() + 3600000).getUTCMonth(), alb = Array.isArray(albedo) ? albedo[mese] : albedo;
      for (const ks of gruppi.values()) {
        const p = piani[ks[0]];
        const l = E.trasponi(ghi, dhi, s, p.inclinazione, p.orientamento, { albedo: alb }).poa / 1000;
        // con un cielo visto c il risultato è lineare in c: bastano due trasposizioni (sole visto e sole coperto) per tutti
        const v0 = E.trasponi(ghi, dhi, s, p.inclinazione, p.orientamento, { albedo: alb, fattoreCielo: 0 }).poa / 1000;
        let c0 = null, c1 = null;
        for (const k of ks) {
          const h = orizzonti && orizzonti[k];
          let g = l;
          if (h) {
            if (s.altezza > altezza(h, s.azimut)) g = v0 + (l - v0) * out[k].cielo;
            else {
              if (c0 === null) { c0 = E.trasponi(ghi, dhi, s, p.inclinazione, p.orientamento, { albedo: alb, fattoreCielo: 0, beam: false }).poa / 1000;
                c1 = E.trasponi(ghi, dhi, s, p.inclinazione, p.orientamento, { albedo: alb, fattoreCielo: 1, beam: false }).poa / 1000; }
              g = c0 + (c1 - c0) * out[k].cielo;
            }
          }
          const o = out[k]; o.annuo += g; o.libero += l; o.mensile[mese] += g; o.liberoMensile[mese] += l;
        }
      }
    }
    return out;
  }

  // perdita per ombre di una falda con l'elettronica ai due estremi, sull'irradiazione dei suoi punti: «ogni modulo da solo»
  // (media dei punti ora per ora) e «stringa unica» (vale per tutti il punto più in ombra di quell'ora). Il vero sta in mezzo.
  function dueEstremi(clima, lat, lon, piano, orizzonti, { albedo = 0.2 } = {}) {
    const t0 = Date.parse(clima.inizio), n = clima.ghi.length, fine = clima.riferimento === "inizio" ? 0.5 : -0.5;
    const cielo = orizzonti.map((h) => cieloVisto(h, piano.inclinazione, piano.orientamento));
    const o = { libero: 0, media: 0, peggiore: 0, mensile: new Array(12).fill(0), liberoMensile: new Array(12).fill(0) };
    for (let i = 0; i < n; i++) {
      const ghi = clima.ghi[i];
      if (!(ghi > 0)) continue;
      const d = new Date(t0 + (i * (clima.passo_ore || 1) + fine) * 3600000), s = E.sole(d, lat, lon);
      if (s.altezza <= 0) continue;
      const dhi = diffusa(clima, i, ghi, s);
      const mese = new Date(d.getTime() + 3600000).getUTCMonth(), alb = Array.isArray(albedo) ? albedo[mese] : albedo;
      const poa = (fattoreCielo, beam) => E.trasponi(ghi, dhi, s, piano.inclinazione, piano.orientamento, { albedo: alb, fattoreCielo, beam }).poa / 1000;
      const l = poa(1, true), v0 = poa(0, true), c1 = poa(1, false), c0 = poa(0, false);
      let somma = 0, min = Infinity;
      orizzonti.forEach((h, k) => {
        const g = s.altezza > altezza(h, s.azimut) ? v0 + (l - v0) * cielo[k] : c0 + (c1 - c0) * cielo[k];
        somma += g; if (g < min) min = g;
      });
      const m = orizzonti.length ? somma / orizzonti.length : l;
      o.libero += l; o.media += m; o.peggiore += orizzonti.length ? min : l; o.mensile[mese] += m; o.liberoMensile[mese] += l;
    }
    return o;
  }
  // chi toglie il sole a un punto: ore dell'anno in cui il sole, davanti alla superficie, sta dietro ciascun ostacolo
  // chi = { di, a } di orizzonte() (indice e distanza per direzione); `lontano` = orizzonte del terreno → Map(indice o "terreno" → ore)
  function oreCoperte(lat, lon, anno, h, chi, lontano, piano) {
    const n = h.length, out = new Map();
    for (let m = 0; m < 12; m++) for (const g of [3, 8, 13, 18, 23, 28]) for (let q = 7.5; q < 1440; q += 15) {
      const s = E.sole(new Date(Date.UTC(anno, m, g, 0, q) - 3600000), lat, lon);
      if (s.altezza <= dietroIlPiano(s.azimut, piano.inclinazione, piano.orientamento) || s.altezza <= 0) continue;
      const k = Math.round(s.azimut / 360 * n) % n, hv = altezza(h, s.azimut), hl = lontano && lontano.length ? altezza(lontano, s.azimut) : 0;
      if (s.altezza > Math.max(hv, hl)) continue;
      const chiave = hl >= hv ? "terreno" : chi.di[k] === undefined ? chi.di[(k + 1) % n] ?? chi.di[(k - 1 + n) % n] : chi.di[k];
      if (chiave !== undefined) out.set(chiave, (out.get(chiave) || 0) + 0.25 * GIORNI[m] / 6);
    }
    return out;
  }

  // ------------------------------------------------------------------ pezzi delle falde (griglia allineata alla discesa)
  function taglia(pts, d, lim, segno) {
    const out = [], val = (q) => segno * (q[0] * d[0] + q[1] * d[1] - lim);
    for (let i = 0; i < pts.length; i++) {
      const a = pts[i], b = pts[(i + 1) % pts.length], va = val(a), vb = val(b);
      if (va >= 0) out.push(a);
      if ((va >= 0) !== (vb >= 0)) { const t = va / (va - vb); out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]); }
    }
    return out;
  }
  // falde di un volume (o il tetto piano) divise in pezzi di circa `passo` metri: [{ ring, piano, area (inclinata), centro }]
  function pezziTetto(v, passo = 3) {
    const piani = v.falde.length ? v.falde : [{ id: "piano", ring: v.ring, piano: [0, 0, v.gronda], buchi: v.buchi }];
    return piani.map((f) => {
      const incl = pendenza(f.piano), or = incl < PENDENZA_MIN ? 180 : orientamento(f.piano), cos = Math.cos(incl * GRAD);
      const lat0 = E.lati(f.ring).sort((x, y) => Math.hypot(y[1][0] - y[0][0], y[1][1] - y[0][1]) - Math.hypot(x[1][0] - x[0][0], x[1][1] - x[0][1]))[0] || [[0, 0], [1, 0]];
      const L = Math.hypot(lat0[1][0] - lat0[0][0], lat0[1][1] - lat0[0][1]) || 1;
      const d = incl < PENDENZA_MIN ? [(lat0[1][0] - lat0[0][0]) / L, (lat0[1][1] - lat0[0][1]) / L] : [Math.sin(or * GRAD), Math.cos(or * GRAD)], u = [d[1], -d[0]];
      const S = f.ring.map((q) => q[0] * u[0] + q[1] * u[1]), T = f.ring.map((q) => q[0] * d[0] + q[1] * d[1]);
      const s0 = Math.min(...S), s1 = Math.max(...S), t0 = Math.min(...T), t1 = Math.max(...T);
      const ns = Math.max(1, Math.min(60, Math.round((s1 - s0) / passo))), nt = Math.max(1, Math.min(60, Math.round((t1 - t0) / (passo * cos)))), pezzi = [];
      for (let i = 0; i < ns; i++) for (let j = 0; j < nt; j++) {
        let r = taglia(f.ring, u, s0 + (s1 - s0) * i / ns, 1);
        r = taglia(r, u, s0 + (s1 - s0) * (i + 1) / ns, -1); r = taglia(r, d, t0 + (t1 - t0) * j / nt, 1); r = taglia(r, d, t0 + (t1 - t0) * (j + 1) / nt, -1);
        if (r.length < 3) continue;
        let a = E.area(r);
        const centro = E.centroide(r);
        if (a < 0.05 || !centro.every(Number.isFinite)) continue;
        if ((f.buchi || []).some((b) => E.dentro(centro, b))) continue;
        pezzi.push({ ring: r, area: a / cos, centro: [centro[0], centro[1], quota(f.piano, centro)] });
      }
      // le aree dei pezzi si riportano a quella vera (cortili tagliati a metà)
      const vera = Math.max(0, E.area(f.ring) - (f.buchi || []).reduce((q, b) => q + E.area(b), 0)) / cos, somma = pezzi.reduce((q, x) => q + x.area, 0);
      if (somma > 0) pezzi.forEach((x) => { x.area *= vera / somma; });
      return { id: f.id, corpo: v.corpo, ring: f.ring, piano: f.piano, inclinazione: incl, orientamento: or, area: vera, area_pianta: vera * cos, piana: incl < PENDENZA_MIN, pezzi, fonte: f.fonte || null };
    });
  }
  // superficie utile di una falda togliendo la fascia di rispetto dai bordi: campionata su una griglia fine
  function areaUtile(ring, fascia, buchi = []) {
    if (!(fascia > 0)) return Math.max(0, E.area(ring) - buchi.reduce((s, b) => s + E.area(b), 0));
    const x = ring.map((q) => q[0]), y = ring.map((q) => q[1]), x0 = Math.min(...x), x1 = Math.max(...x), y0 = Math.min(...y), y1 = Math.max(...y);
    const p = Math.max(0.05, Math.sqrt((x1 - x0) * (y1 - y0) / 30000)), lati = [ring, ...buchi].flatMap((r) => E.lati(r));
    let n = 0;
    for (let i = x0 + p / 2; i < x1; i += p) for (let j = y0 + p / 2; j < y1; j += p) {
      const q = [i, j];
      if (!E.dentro(q, ring) || buchi.some((b) => E.dentro(q, b))) continue;
      if (lati.every(([a, b]) => distanza(q, a, b) >= fascia)) n++;
    }
    return n * p * p;
  }
  function distanza(p, a, b) {
    const ex = b[0] - a[0], ey = b[1] - a[1], t = Math.max(0, Math.min(1, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / (ex * ex + ey * ey || 1e-12)));
    return Math.hypot(a[0] + t * ex - p[0], a[1] + t * ey - p[1]);
  }

  // rettangolo più grande allineato a (u, d) dentro un anello, a `fascia` metri dai bordi: griglia di vertici validi e poi il
  // rettangolo massimo di celle piene (istogramma riga per riga). Precisione: il passo della griglia (0,2–0,5 m)
  function rettangoloDentro(ring, u, d, fascia = 0, buchi = []) {
    const r = aperto(ring), S = r.map((q) => q[0] * u[0] + q[1] * u[1]), T = r.map((q) => q[0] * d[0] + q[1] * d[1]);
    const s0 = Math.min(...S) + fascia, t0 = Math.min(...T) + fascia, L = Math.max(...S) - fascia - s0, H = Math.max(...T) - fascia - t0;
    if (!(L > 0.5) || !(H > 0.5)) return null;
    const p = Math.max(0.2, Math.sqrt(L * H / 14000)), nx = Math.max(2, Math.floor(L / p)), ny = Math.max(2, Math.floor(H / p)), px = L / nx, py = H / ny;
    const P = (s, t) => [s * u[0] + t * d[0], s * u[1] + t * d[1]], bordi = [r, ...buchi].flatMap((x) => E.lati(x));
    const ok = [];
    for (let j = 0; j <= ny; j++) { const riga = []; for (let i = 0; i <= nx; i++) {
      const q = P(s0 + i * px, t0 + j * py);
      riga.push(E.dentro(q, r) && !buchi.some((b) => E.dentro(q, b)) && bordi.every(([a, b]) => distanza(q, a, b) >= fascia - 1e-6));
    } ok.push(riga); }
    let best = null;
    const alt = new Array(nx).fill(0);
    for (let j = 0; j < ny; j++) {
      for (let i = 0; i < nx; i++) alt[i] = ok[j][i] && ok[j][i + 1] && ok[j + 1][i] && ok[j + 1][i + 1] ? alt[i] + 1 : 0;
      const pila = [];
      for (let i = 0; i <= nx; i++) {
        const a = i < nx ? alt[i] : 0;
        let da = i;
        while (pila.length && pila[pila.length - 1][1] >= a) {
          const [k, x] = pila.pop(), A = x * py * (i - k) * px;
          if (x > 0 && (!best || A > best.A)) best = { A, i0: k, i1: i, j0: j + 1 - x, j1: j + 1 };
          da = k;
        }
        pila.push([da, a]);
      }
    }
    if (!best || (best.i1 - best.i0) * px < 1 || (best.j1 - best.j0) * py < 1) return null;
    const a = s0 + best.i0 * px, b = s0 + best.i1 * px, c = t0 + best.j0 * py, e = t0 + best.j1 * py;
    return [P(a, c), P(b, c), P(b, e), P(a, e)];
  }

  // ------------------------------------------------------------------ orizzonte scritto a mano ed esportato
  // «0:5, 90:12,5; 180:3» → [[az, h], …] ordinati; errore in italiano se non va (stesse regole di Download anni tipo)
  function leggiOrizzonte(testo) {
    const t = String(testo || "").trim();
    if (!t) return [];
    const coppie = t.match(/-?\d+(?:[.,]\d+)?\s*:\s*-?\d+(?:[.,]\d+)?/g) || [], resto = t.replace(/-?\d+(?:[.,]\d+)?\s*:\s*-?\d+(?:[.,]\d+)?/g, "").replace(/[\s,;]+/g, "");
    if (!coppie.length || resto) throw new Error("scrivi coppie azimut:altezza separate da virgola, per esempio 90:12, 180:5");
    const v = coppie.map((x) => x.split(":").map((y) => +y.trim().replace(",", "."))).map(([a, h]) => [((a % 360) + 360) % 360, h]);
    if (v.length > 360 || v.some(([, h]) => !(h >= 0 && h <= 89))) throw new Error("altezze fra 0 e 89 gradi, al massimo 360 punti");
    return v.sort((a, b) => a[0] - b[0]);
  }
  function daPunti(punti, n = 72) {
    if (!punti.length) return new Array(n).fill(0);
    return Array.from({ length: n }, (_, k) => {
      const az = k * 360 / n;
      let i = punti.findIndex((q) => q[0] >= az);
      if (i < 0) i = 0;
      const b = punti[i], a = punti[(i - 1 + punti.length) % punti.length], L = ((b[0] - a[0]) % 360 + 360) % 360, d = ((az - a[0]) % 360 + 360) % 360;
      return L < 1e-9 ? b[1] : a[1] + (b[1] - a[1]) * Math.min(1, d / L);
    });
  }
  const scriviOrizzonte = (h) => Array.from(h, (x, k) => `${Math.round(k * 3600 / h.length) / 10}:${Math.round(x * 10) / 10}`).join(", ");

  const api = { volumi, faldeDi, pianoDi, quota, pendenza, orientamento, cima, quotaTetto, orizzonte, dietroIlPiano, liberaPiano, cieloVisto, percorso, lineeOre,
    oreGiorno, oreAnno, irradiazione, dueEstremi, oreCoperte, pezziTetto, areaUtile, rettangoloDentro, leggiOrizzonte, daPunti, scriviOrizzonte };
  radice.EUGENIO_SOLE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
