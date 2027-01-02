"use strict";
// Calcoli degli edifici 3D (fase 10, Fase A), senza DOM: li usano le pagine (edificio3d.js, consumi_edificio.js,
// valori_sedi.js) e il Web Worker delle ombre (ombre_worker.js). Le regole su piani e superfici sono le stesse di
// fase10-edifici3d/edifici3d/modello.py (un test controlla che interpiani e rapporti coincidano).
//
//  Piani e superfici (§ 8): stimaPiani, scegli (CSV → visura → stima), superfici, colonne facoltative di Patrimonio
//  Geometria (§ 9, analisi 1): area, indicatori (volume, S/V, pareti per orientamento e in comune), dividi (linea);
//  corpi con i fori (07/11/2026): c.buchi, areaCorpo, dentroCorpo, latiCorpo (pareti dei cortili comprese)
//  Sole e ombre: sole (in fv_motore.js), ombra (sagoma proiettata sul terreno), orizzonte (profilo per un punto, 72
//  direzioni), svf (fattore di vista del cielo)
//  FV (§ 9, analisi 6): sole, trasponi, perez e producibilita richiamano fv_motore.js (dal 26/12/2026, perdite come PVGIS)
//  Firma energetica (§ 9, analisi 3): firma (minimi quadrati consumo ↔ gradi giorno)
//  Nessun coefficiente delle norme UNI: sono grandezze geometriche e modelli solari di letteratura aperta.
(function (radice) {
  const INTERPIANI = { residenziale: 3.5, uffici: 3.4, scuola: 3.5, ospedale: 4.0, commerciale: 4.0, altro: 3.5 };
  const UN_PIANO = new Set(["capannone", "palestra", "industriale"]);
  const SOVRALZO = 0.3, NETTA_SU_LORDA = 0.82, TOLLERANZA_COMUNE = 0.25;
  const SETTORI = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"];
  const GRAD = Math.PI / 180;

  // ------------------------------------------------------------------ numeri e colonne
  function numero(v) {
    if (v === null || v === undefined || typeof v === "boolean") return null;
    if (typeof v === "number") return Number.isFinite(v) ? v : null;
    let s = String(v).trim().replace(/\s/g, "");
    if (!s) return null;
    if (s.includes(",")) s = s.replace(/\./g, "").replace(",", ".");
    if (!/^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(s)) return null;
    const x = Number(s);
    return Number.isFinite(x) ? x : null;
  }
  const norm = (c) => String(c).trim().toLowerCase().replace(/["']/g, "").replace(/[^a-z0-9àèéìòù_]/g, "_").replace(/_+/g, "_").replace(/^_+|_+$/g, "");
  // colonne facoltative del CSV di Patrimonio (§ 8), con i nomi alternativi accettati; l'unità tra parentesi si ignora
  const FACOLTATIVE = {
    piani_fuori_terra: ["piani_fuori_terra", "piani", "n_piani", "numero_piani", "piani_ft", "piani_f_t"],
    piani_interrati: ["piani_interrati", "interrati", "piani_entro_terra", "n_interrati"],
    superficie_lorda: ["superficie_lorda", "sup_lorda", "slp", "superficie_lorda_di_pavimento"],
    superficie_netta: ["superficie_netta", "sup_netta", "superficie_utile", "superficie_utile_netta"],
    superficie_catastale: ["superficie_catastale", "sup_catastale"],
    anno_costruzione: ["anno_costruzione", "anno_di_costruzione", "anno_costr", "epoca_costruzione"],
  };
  const ETICHETTE = { piani_fuori_terra: "Piani fuori terra", piani_interrati: "Piani interrati", superficie_lorda: "Superficie lorda",
    superficie_netta: "Superficie netta", superficie_catastale: "Superficie catastale", anno_costruzione: "Anno di costruzione" };
  function colonnaFacoltativa(titolo) {
    const k = norm(String(titolo).replace(/\s*[([][^()[\]]*[)\]]\s*$/, ""));
    for (const [std, alias] of Object.entries(FACOLTATIVE)) if (alias.includes(k)) return std;
    return null;
  }
  // { indice di colonna: nome standard } delle colonne facoltative presenti tra i titoli
  function mappaFacoltative(titoli) {
    const m = {}, visti = new Set();
    titoli.forEach((t, i) => { const s = colonnaFacoltativa(t); if (s && !visti.has(s)) { m[i] = s; visti.add(s); } });
    return m;
  }
  function leggiFacoltative(mappa, celle) {
    const o = {};
    for (const [i, s] of Object.entries(mappa)) { const v = numero(celle[i]); if (v !== null && v > 0) o[s] = v; }
    return o;
  }

  // ------------------------------------------------------------------ piani e superfici (§ 8)
  function usoDa(categoria, osm, dichiarato) {
    if (dichiarato) return String(dichiarato).trim().toLowerCase();
    const CAT = { "A/10": "uffici", "B/2": "ospedale", "B/4": "uffici", "B/5": "scuola", "C/1": "commerciale", "D/1": "capannone",
      "D/4": "ospedale", "D/7": "capannone", "D/8": "commerciale", "C/2": "capannone", "C/3": "capannone" };
    if (categoria) {
      const c = String(categoria).toUpperCase().replace(/\s/g, "");
      if (CAT[c]) return CAT[c];
      if (c[0] === "A") return "residenziale";
    }
    const OSM = { house: "residenziale", apartments: "residenziale", residential: "residenziale", office: "uffici", school: "scuola",
      hospital: "ospedale", retail: "commerciale", commercial: "commerciale", industrial: "capannone", warehouse: "capannone" };
    return OSM[String(osm || "").toLowerCase()] || "altro";
  }
  function stimaPiani(gronda, uso = "altro") {
    if (UN_PIANO.has(uso)) return 1;
    if (!Number.isFinite(gronda) || gronda <= 0) return 1;
    return Math.max(1, Math.round((gronda - SOVRALZO) / (INTERPIANI[uso] || INTERPIANI.altro)));
  }
  function scegli(csv, visura, stima) {
    const nomi = ["csv", "visura", "stima"];
    const v = [csv, visura, stima];
    for (let i = 0; i < 3; i++) { const n = numero(v[i]); if (n !== null && n > 0) return { valore: n, fonte: nomi[i] }; }
    return { valore: null, fonte: "mancante" };
  }
  // corpi: [{ ring, gronda, piani, uso }]; csv, visura: oggetti con le colonne facoltative. Dove due corpi occupano la stessa
  // pianta conta solo il più alto, come negli indicatori (02/01/2027)
  function superfici(corpi, csv = {}, visura = {}) {
    let lorda = 0, pmax = 0;
    const perCorpo = corpi.map((c) => {
      const p = c.piani || stimaPiani(c.gronda, c.uso || "altro");
      lorda += areaCorpo(c) * sovrapposti(c, corpi).libera * p; pmax = Math.max(pmax, p);
      return { corpo: c.id, piani: p, fonte: c.piani ? "dato del corpo" : "stima" };
    });
    const l = scegli(csv.superficie_lorda, visura.superficie_lorda, lorda || null);
    return {
      piani_fuori_terra: scegli(csv.piani_fuori_terra, visura.piani_fuori_terra, pmax || null),
      piani_interrati: scegli(csv.piani_interrati, visura.piani_interrati, null),
      superficie_lorda: l,
      superficie_netta: scegli(csv.superficie_netta, visura.superficie_netta, l.valore ? l.valore * NETTA_SU_LORDA : null),
      superficie_catastale: scegli(csv.superficie_catastale, visura.superficie_catastale, null),
      anno_costruzione: scegli(csv.anno_costruzione, visura.anno_costruzione, null),
      per_corpo: perCorpo,
    };
  }

  // ------------------------------------------------------------------ geometria piana (anelli [[x, y], …] in metri)
  function chiudi(r) { return r.length && (r[0][0] !== r[r.length - 1][0] || r[0][1] !== r[r.length - 1][1]) ? [...r, r[0]] : r; }
  function areaConSegno(r) {
    r = chiudi(r); let s = 0;
    for (let i = 0; i < r.length - 1; i++) s += r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1];
    return s / 2;
  }
  const area = (r) => Math.abs(areaConSegno(r));
  function centroide(r) {
    r = chiudi(r); let a = 0, x = 0, y = 0;
    for (let i = 0; i < r.length - 1; i++) {
      const f = r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1];
      a += f; x += (r[i][0] + r[i + 1][0]) * f; y += (r[i][1] + r[i + 1][1]) * f;
    }
    if (Math.abs(a) < 1e-9) return r[0];
    return [x / (3 * a), y / (3 * a)];
  }
  function lati(r) { r = chiudi(r); const o = []; for (let i = 0; i < r.length - 1; i++) if (r[i][0] !== r[i + 1][0] || r[i][1] !== r[i + 1][1]) o.push([r[i], r[i + 1]]); return o; }
  // corpi con i fori (cortili, 07/11/2026): c.ring è l'anello esterno, c.buchi (facoltativo) gli anelli interni. Come in
  // modello.py (shapely): area netta, punto nel foro = fuori, i lati dei fori sono pareti (la normale esterna guarda il
  // cortile: i fori si percorrono nel verso opposto all'esterno)
  const buchiDi = (c) => (c && Array.isArray(c.buchi) ? c.buchi.filter((b) => Array.isArray(b) && b.length >= 3) : []);
  function areaCorpo(c) { return Math.max(0, area(c.ring) - buchiDi(c).reduce((s, b) => s + area(b), 0)); }
  // cortili veri per i tetti (09/11/2026, prova 13 di Paolo a Bagno di Romagna, foglio 54 particella 216: il corpo di 178 m²
  // aveva un «buco» di 8 m² occupato da un altro corpo, un volume interno alto 4 m, e il tetto restava piano): contano solo i
  // buchi di almeno 25 m² o del 10 % della pianta; cavedi e buchi riempiti da corpi interni non rendono piano il tetto
  const CORTILE_MIN_M2 = 25, CORTILE_MIN_QUOTA = 0.10;
  function cortiliDi(c) { const A = c && Array.isArray(c.ring) ? area(c.ring) : 0; return buchiDi(c).filter((b) => area(b) >= CORTILE_MIN_M2 || area(b) >= CORTILE_MIN_QUOTA * A); }
  function dentroCorpo(p, c) { return dentro(p, c.ring) && !buchiDi(c).some((b) => dentro(p, b)); }
  function anelliOrientati(c) {
    const ccw = areaConSegno(c.ring) > 0;
    const verso = (r, voluto) => ((areaConSegno(r) > 0) === voluto ? chiudi(r) : chiudi(r).slice().reverse());
    return [chiudi(c.ring), ...buchiDi(c).map((b) => verso(b, !ccw))];
  }
  function latiCorpo(c) { return anelliOrientati(c).flatMap(lati); }
  function orientamento(a, b, ccw) {
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const [nx, ny] = ccw ? [dy, -dx] : [-dy, dx];
    return (Math.atan2(nx, ny) / GRAD + 360) % 360;
  }
  const settore = (az) => SETTORI[Math.floor(((az + 22.5) % 360) / 45)];
  function inComune(a, b, altro) {
    const lung = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const ux = (b[0] - a[0]) / lung, uy = (b[1] - a[1]) / lung;
    let tot = 0;
    for (const [c, d] of (Array.isArray(altro) ? lati(altro) : latiCorpo(altro))) {
      const l2 = Math.hypot(d[0] - c[0], d[1] - c[1]);
      if (l2 < 1e-6) continue;
      const vx = (d[0] - c[0]) / l2, vy = (d[1] - c[1]) / l2;
      if (Math.abs(ux * vy - uy * vx) > 0.087) continue;
      if (Math.abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) > TOLLERANZA_COMUNE) continue;
      const t1 = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy, t2 = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy;
      tot += Math.max(0, Math.min(lung, Math.max(t1, t2)) - Math.max(0, Math.min(t1, t2)));
    }
    return Math.min(tot, lung);
  }
  function altezzaMedia(c) {
    if (!c.colmo || c.colmo <= c.gronda || c.tetto === "piano") return c.gronda;
    return c.gronda + (c.colmo - c.gronda) / (c.tetto === "capanna" || c.tetto === "monofalda" ? 2 : 3);
  }
  // ---- corpi uno sopra l'altro, timpani e quote del terreno (02/01/2027) ----
  // salto di quota del terreno fra due corpi (0 se una delle due manca)
  const saltoQuota = (c, o) => (Number.isFinite(c.quota) && Number.isFinite(o.quota) ? o.quota - c.quota : 0);
  // pianta di c a strisce orizzontali fra un vertice (o un incrocio di lati) e l'altro: dentro ogni striscia le lunghezze cambiano in modo
  // lineare, perciò la misura a metà altezza è esatta. → { area, con: [m² in comune con ogni altro corpo], libera: m² senza nessuno sopra }
  function strisce(c, altri) {
    const anelliDi = (o) => [o.ring, ...buchiDi(o)], quote = (o) => anelliDi(o).flatMap((r) => r.map((p) => p[1]));
    const tagli = (o, y) => {
      const x = [];
      for (const r of anelliDi(o)) for (const [a, b] of lati(r)) if ((a[1] > y) !== (b[1] > y)) x.push(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]));
      x.sort((u, v) => u - v);
      const iv = []; for (let i = 0; i + 1 < x.length; i += 2) iv.push([x[i], x[i + 1]]);
      return iv;
    };
    const comune = (A, B) => { let t = 0; for (const [a, b] of A) for (const [u, v] of B) t += Math.max(0, Math.min(b, v) - Math.max(a, u)); return t; };
    const unione = (l) => { const o = []; for (const [a, b] of l.sort((u, v) => u[0] - v[0])) { const z = o[o.length - 1]; if (z && a <= z[1]) z[1] = Math.max(z[1], b); else o.push([a, b]); } return o; };
    const yc = quote(c), y0 = Math.min(...yc), y1 = Math.max(...yc), tutti = [c, ...altri].map((o) => anelliDi(o).flatMap(lati)), incroci = [], con = altri.map(() => 0);
    tutti.forEach((l, i) => tutti.slice(i + 1).forEach((m) => { for (const [a, b] of l) for (const [u, v] of m) {
      if (Math.max(a[1], b[1]) < Math.min(u[1], v[1]) || Math.max(u[1], v[1]) < Math.min(a[1], b[1])) continue;
      const dx = b[0] - a[0], dy = b[1] - a[1], ex = v[0] - u[0], ey = v[1] - u[1], den = dx * ey - dy * ex; if (Math.abs(den) < 1e-12) continue;
      const t = ((u[0] - a[0]) * ey - (u[1] - a[1]) * ex) / den; if (t > 0 && t < 1) incroci.push(a[1] + t * dy);
    } }));
    const ys = [...new Set([...yc, ...altri.flatMap(quote), ...incroci])].filter((y) => y >= y0 && y <= y1).sort((a, b) => a - b);
    let A = 0, coperta = 0;
    for (let i = 0; i + 1 < ys.length; i++) {
      const d = ys[i + 1] - ys[i], y = ys[i] + d / 2;
      if (d < 1e-9) continue;
      const io = tagli(c, y), loro = altri.map((o) => tagli(o, y));
      A += io.reduce((t, [a, b]) => t + b - a, 0) * d; loro.forEach((l, m) => { con[m] += comune(io, l) * d; });
      coperta += comune(io, unione(loro.flat().map((v) => [...v]))) * d;
    }
    return { area: A, con, libera: Math.max(0, A - coperta) };
  }
  // corpi dello stesso edificio che occupano la stessa pianta di c (almeno il 2 %) e sono più alti (a pari altezza, il primo):
  // { sopra: [corpi], libera: quota di pianta che resta a c }
  function sovrapposti(c, corpi) {
    const riq = (o) => { const x = o.ring.map((p) => p[0]), y = o.ring.map((p) => p[1]); return [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)]; };
    const k = corpi.indexOf(c), b = riq(c), tocca = (o) => { const r = riq(o); return r[2] > b[0] + 0.3 && r[0] < b[2] - 0.3 && r[3] > b[1] + 0.3 && r[1] < b[3] - 0.3; };
    const cand = corpi.filter((o, j) => o !== c && o.edificio === c.edificio && (o.gronda + saltoQuota(c, o) > c.gronda + 1e-6 || (Math.abs(o.gronda + saltoQuota(c, o) - c.gronda) <= 1e-6 && j < k)) && tocca(o));
    if (!cand.length) return { sopra: [], libera: 1 };
    const t = strisce(c, cand), sopra = cand.filter((_, j) => t.con[j] > 0.02 * t.area);
    if (!(t.area > 0) || !sopra.length) return { sopra: [], libera: 1 };
    return { sopra, libera: (sopra.length === cand.length ? t : strisce(c, sopra)).libera / t.area };
  }
  // c'è qualche sovrapposizione fra i corpi? (di solito no: allora valgono i conti esatti sui lati)
  const ciSonoSovrapposti = (corpi) => corpi.length > 1 && corpi.some((c) => sovrapposti(c, corpi).sopra.length);
  // pareti sopra la gronda: i due triangoli della capanna; con una falda anche la parete alta. [{ tipo, azimut, settore, area }]
  function timpani(c) {
    if (!c || !(c.colmo > c.gronda) || (c.tetto !== "capanna" && c.tetto !== "monofalda")) return [];
    const m = rettangoloMinimo(c.ring), [s, t] = m.lati, lungo = s >= t ? m.dir : m.dir + 90, salto = c.colmo - c.gronda;
    const f = (c.falde || []).find((x) => x && Number.isFinite(x.orientamento) && x.pendenza > 1);
    let giu = f ? f.orientamento : lungo + 90;                                   // verso in cui scende la falda
    if (!f && Math.cos(giu * GRAD) > 1e-9) giu += 180;                          // senza altri dati la falda sola scende verso sud
    const lungoU = Math.abs(Math.cos((giu - m.dir) * GRAD)) > Math.SQRT1_2, luce = lungoU ? s : t, traverso = lungoU ? t : s, pieno = Math.min(1, areaCorpo(c) / Math.max(1e-9, s * t));
    const pezzo = (tipo, az, a) => { const z = ((az % 360) + 360) % 360; return { tipo, azimut: z, settore: settore(z), area: a * pieno }; };
    const out = [pezzo("timpano", giu + 90, luce * salto / 2), pezzo("timpano", giu - 90, luce * salto / 2)];
    if (c.tetto === "monofalda") out.push(pezzo("parete alta", giu + 180, traverso * salto));
    return out;
  }
  // superficie inclinata del tetto: somma delle falde se coprono la pianta, altrimenti dal dislivello sul rettangolo minimo
  function superficieTetto(c) {
    const A = areaCorpo(c);
    if (!c.colmo || c.colmo <= c.gronda || c.tetto === "piano") return A;
    const F = (c.falde || []).filter((f) => f && f.superficie > 0 && f.area_pianta > 0), P = F.reduce((s, f) => s + f.area_pianta, 0);
    if (F.length && Math.abs(P - A) < 0.1 * A) return F.reduce((s, f) => s + f.superficie, 0) * A / P;
    const luce = Math.min(...rettangoloMinimo(c.ring).lati) / (c.tetto === "monofalda" ? 1 : 2);
    return A / Math.cos(Math.atan((c.colmo - c.gronda) / Math.max(luce, 0.5)));
  }
  function rettangoloMinimo(r) {
    // lati del rettangolo minimo orientato su un lato dell'inviluppo convesso (basta per la campata del tetto)
    const h = inviluppo(chiudi(r).slice(0, -1));
    let migliore = null;
    for (let i = 0; i < h.length; i++) {
      const a = h[i], b = h[(i + 1) % h.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (l < 1e-9) continue;
      const ux = (b[0] - a[0]) / l, uy = (b[1] - a[1]) / l;
      let s0 = Infinity, s1 = -Infinity, t0 = Infinity, t1 = -Infinity;
      for (const p of h) { const s = p[0] * ux + p[1] * uy, t = -p[0] * uy + p[1] * ux; s0 = Math.min(s0, s); s1 = Math.max(s1, s); t0 = Math.min(t0, t); t1 = Math.max(t1, t); }
      const A = (s1 - s0) * (t1 - t0);
      if (!migliore || A < migliore.A) migliore = { A, lati: [s1 - s0, t1 - t0], dir: Math.atan2(ux, uy) / GRAD };
    }
    return migliore || { A: 0, lati: [0, 0], dir: 0 };
  }
  // corpi: [{ id, edificio, ring, gronda, colmo, tetto }]; vicini: corpi di altri edifici
  // dettaglio: true aggiunge «voci», una riga per superficie di ogni corpo (per la scheda): { corpo, tipo, confine, azimut, settore, inclinazione, area }.
  // Le pareti in comune vi compaiono intere, viste da ogni corpo; nel totale ogni contatto conta una volta
  function indicatori(corpi, vicini = [], { dettaglio = false } = {}) {
    const altri = vicini.filter((v) => !corpi.some((c) => c.edificio === v.edificio)), strati = ciSonoSovrapposti(corpi);
    let volume = 0, tetti = 0, pavimenti = 0, stesso = 0, conVicini = 0, sottotetto = 0, sopraGronda = 0, perimetro = 0;
    const pareti = Object.fromEntries(SETTORI.map((s) => [s, 0])), alte = Object.fromEntries(SETTORI.map((s) => [s, 0])), voci = [];
    const voce = (c, tipo, confine, az, a, inclinazione = 90) => { if (dettaglio && a > 0.005) voci.push({ corpo: c.id, tipo, confine, azimut: az, settore: az === null ? null : settore(az), inclinazione, area: a }); };
    for (const c of corpi) {
      const sov = strati ? sovrapposti(c, corpi) : { sopra: [], libera: 1 }, A = areaCorpo(c) * sov.libera;
      volume += A * altezzaMedia(c); pavimenti += A; tetti += superficieTetto(c) * sov.libera; sottotetto += A * (altezzaMedia(c) - c.gronda);
      voce(c, "pavimento", "terreno", null, A, 0); vociTetto(c).forEach((t) => voce(c, "tetto", "aria", t.azimut, t.area * sov.libera, t.inclinazione));
      for (const p of timpani(c)) { const a = p.area * sov.libera; pareti[p.settore] += a; alte[p.settore] += a; sopraGronda += a; voce(c, p.tipo, "aria", p.azimut, a); }
      const ccw = areaConSegno(c.ring) > 0;
      for (const [a, b] of latiCorpo(c)) {
        const lung = Math.hypot(b[0] - a[0], b[1] - a[1]), az = orientamento(a, b, ccw);
        if (strati) {                                                            // corpi uno sopra l'altro: tratto per tratto
          let su = 0, st = 0, vi = 0;
          for (const t of tratti(c, a, b, az, sov.sopra, corpi, altri)) {
            if (!t.copre) continue;
            const L = t.fine - t.inizio, h = t.copre, g = Math.min(c.gronda, Math.max(h.stesso, h.vicini)); su += L * (c.gronda - g); if (g <= 0) perimetro += L;
            if (g > 0) { if (h.stesso >= h.vicini) { stesso += L * g / (h.dentro ? 1 : 2); st += L * g; } else { conVicini += L * g; vi += L * g; } }
          }
          pareti[settore(az)] += su; voce(c, "parete", "aria", az, su); voce(c, "parete", "stesso edificio", az, st); voce(c, "parete", "edificio vicino", az, vi);
          continue;
        }
        let esposta = lung * c.gronda, libero = lung, st = 0, vi = 0;
        for (const o of [...corpi, ...altri]) {
          if (o === c) continue;
          const com = inComune(a, b, o);
          if (com <= 0.01) continue;
          const coperta = com * Math.max(0, Math.min(c.gronda, o.gronda + saltoQuota(c, o)));
          esposta -= coperta; if (coperta > 0) libero -= com;
          if (o.edificio === c.edificio) { stesso += coperta / 2; st += coperta; } else { conVicini += coperta; vi += coperta; }
        }
        pareti[settore(az)] += Math.max(esposta, 0); perimetro += Math.max(0, libero);
        voce(c, "parete", "aria", az, Math.max(esposta, 0)); voce(c, "parete", "stesso edificio", az, st); voce(c, "parete", "edificio vicino", az, vi);
      }
    }
    const esposte = Object.values(pareti).reduce((x, y) => x + y, 0), disp = esposte + tetti + pavimenti;
    return { volume_lordo: volume, superficie_pavimento_terra: pavimenti, superficie_tetti: tetti, pareti_esposte: esposte,
      pareti_per_orientamento: pareti, pareti_in_comune_tra_corpi: stesso, pareti_in_comune_con_vicini: conVicini,
      superficie_disperdente: disp, s_su_v: volume > 0 ? disp / volume : null,
      volume_sottotetto: sottotetto, pareti_sopra_gronda: sopraGronda, sopra_gronda_per_orientamento: alte, perimetro_esposto: perimetro, corpi_sovrapposti: strati, ...(dettaglio ? { voci } : {}) };
  }
  // falde di un tetto per la scheda, con la stessa superficie totale di superficieTetto(): [{ azimut, inclinazione, area }]
  function vociTetto(c) {
    const tot = superficieTetto(c), A = areaCorpo(c), F = (c.falde && c.falde.filter ? c.falde : []).filter((f) => f && f.superficie > 0), s = F.reduce((t, f) => t + f.superficie, 0);
    if (!(c.colmo > c.gronda) || c.tetto === "piano") return [{ azimut: null, inclinazione: 0, area: tot }];
    if (s > 0 && Math.abs(s - tot) < 0.1 * tot) return F.map((f) => ({ azimut: f.pendenza > 1 && Number.isFinite(f.orientamento) ? f.orientamento : null, inclinazione: f.pendenza || 0, area: f.superficie * tot / s }));
    return [{ azimut: null, inclinazione: Math.acos(Math.min(1, A / tot)) / GRAD, area: tot }];
  }
  // tratti di un lato a→b dove non cambia ciò che sta davanti (35 cm fuori) e dietro (35 cm dentro): [{ inizio, fine, copre }] in metri dal
  // punto a; copre = copertura() a metà tratto, null se la parete è nascosta in un corpo più alto
  function tratti(c, a, b, az, sopra, corpi, altri) {
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], n = [Math.sin(az * GRAD) * 0.35, Math.cos(az * GRAD) * 0.35], T = [0, L];
    const incrocia = (o, p) => { for (const [q, r] of latiCorpo(o)) {
      const e = [r[0] - q[0], r[1] - q[1]], den = u[0] * e[1] - u[1] * e[0]; if (Math.abs(den) < 1e-12) continue;
      const w = [q[0] - p[0], q[1] - p[1]], t = (w[0] * e[1] - w[1] * e[0]) / den, k = (w[0] * u[1] - w[1] * u[0]) / den; if (t > 0 && t < L && k >= -1e-9 && k <= 1 + 1e-9) T.push(t); } };
    const vicino = (o) => { const x = o.ring.map((p) => p[0]), y = o.ring.map((p) => p[1]); return Math.min(...x) <= Math.max(a[0], b[0]) + 1 && Math.max(...x) >= Math.min(a[0], b[0]) - 1 && Math.min(...y) <= Math.max(a[1], b[1]) + 1 && Math.max(...y) >= Math.min(a[1], b[1]) - 1; };
    const qui = corpi.filter((o) => o !== c && vicino(o)), fuori = altri.filter(vicino);
    [...qui, ...fuori].forEach((o) => incrocia(o, [a[0] + n[0], a[1] + n[1]])); sopra.forEach((o) => incrocia(o, [a[0] - n[0], a[1] - n[1]])); T.sort((x, y) => x - y);
    const out = [];
    for (let i = 0; i + 1 < T.length; i++) {
      if (T[i + 1] - T[i] < 1e-6) continue;
      const t = (T[i] + T[i + 1]) / 2, x = a[0] + u[0] * t, y = a[1] + u[1] * t;
      out.push({ inizio: T[i], fine: T[i + 1], copre: copertura(c, [x + n[0], y + n[1]], [x - n[0], y - n[1]], sopra, qui, fuori) });
    }
    return out;
  }
  // altezza coperta davanti a un punto di parete (fuori: 35 cm oltre il muro; dentro: 35 cm prima): null = parete nascosta dentro un corpo più alto
  function copertura(c, fuori, dentroP, sopra, corpi, altri) {
    if (sopra.some((o) => dentroCorpo(dentroP, o))) return null;
    const alto = (l) => l.reduce((m, o) => { const q = o !== c && dentroCorpo(fuori, o) ? o.gronda + saltoQuota(c, o) : 0; return q > m.q ? { q, o } : m; }, { q: 0, o: null });
    const s = alto(corpi);                                                      // dentro: il corpo davanti prosegue sotto c, e il contatto si vede da un lato solo
    return { stesso: s.q, vicini: alto(altri).q, dentro: !!(s.o && dentroCorpo(dentroP, s.o)) };
  }
  // Parte riscaldata dell'edificio (02/01/2027): toglie dal volume e dall'involucro il sottotetto freddo e i piani bassi non riscaldati.
  // g: indicatori(); opz: { sopra: "riscaldato" | "freddo" | "ventilato", pianiFreddi, interpiano (m) } → stesse chiavi di g, più «tolto»
  function involucroRiscaldato(g, { sopra = "riscaldato", pianiFreddi = 0, interpiano = 3.5 } = {}) {
    if (!g) return null;
    const freddo = sopra === "freddo" || sopra === "ventilato", h = Math.max(0, pianiFreddi || 0) * interpiano, pianta = g.superficie_pavimento_terra;
    const alte = g.sopra_gronda_per_orientamento || {}, base = Math.max(0, g.pareti_esposte - (g.pareti_sopra_gronda || 0)), giu = Math.min(base, (g.perimetro_esposto || 0) * h), k = base > 0 ? 1 - giu / base : 1;
    const pareti = Object.fromEntries(SETTORI.map((s) => [s, Math.max(0, (g.pareti_per_orientamento[s] || 0) - (alte[s] || 0)) * k + (freddo ? 0 : alte[s] || 0)]));
    const volume = Math.max(0, g.volume_lordo - (freddo ? g.volume_sottotetto || 0 : 0) - pianta * h), esposte = Object.values(pareti).reduce((a, b) => a + b, 0);
    const tetti = freddo ? pianta : g.superficie_tetti, disp = esposte + tetti + pianta;
    return { ...g, volume_lordo: volume, superficie_tetti: tetti, pareti_esposte: esposte, pareti_per_orientamento: pareti, superficie_disperdente: disp, s_su_v: volume > 0 ? disp / volume : null,
      pareti_sopra_gronda: freddo ? 0 : g.pareti_sopra_gronda, volume_sottotetto: freddo ? 0 : g.volume_sottotetto,
      tolto: { volume: g.volume_lordo - volume, superficie: g.superficie_disperdente - disp, sottotetto: freddo, piani: pianiFreddi || 0 } };
  }
  // divide un anello con la retta per p1 e p2 (taglio dei semipiani): due anelli, o null se la retta non lo attraversa
  function dividi(r, p1, p2) {
    r = chiudi(r).slice(0, -1);
    const lato = (p) => (p2[0] - p1[0]) * (p[1] - p1[1]) - (p2[1] - p1[1]) * (p[0] - p1[0]);
    const taglia = (segno) => {
      const o = [];
      for (let i = 0; i < r.length; i++) {
        const a = r[i], b = r[(i + 1) % r.length], la = lato(a) * segno, lb = lato(b) * segno;
        if (la >= 0) o.push(a);
        if ((la >= 0) !== (lb >= 0)) { const t = la / (la - lb); o.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]); }
      }
      return o.length >= 3 ? chiudi(o) : null;
    };
    const A = taglia(1), B = taglia(-1);
    if (!A || !B || area(A) < 1 || area(B) < 1) return null;
    return [A, B];
  }
  function inviluppo(p) {
    const q = [...p].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    if (q.length < 3) return q;
    const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], hi = [];
    for (const x of q) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], x) <= 0) lo.pop(); lo.push(x); }
    for (const x of q.reverse()) { while (hi.length >= 2 && cr(hi[hi.length - 2], hi[hi.length - 1], x) <= 0) hi.pop(); hi.push(x); }
    return lo.slice(0, -1).concat(hi.slice(0, -1));
  }
  function dentro(p, r) {
    let d = false; r = chiudi(r);
    for (let i = 0, j = r.length - 2; i < r.length - 1; j = i++) {
      const a = r[i], b = r[j];
      if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) d = !d;
    }
    return d;
  }

  // proiezione locale in metri attorno a (lon0, lat0): basta per i 250 m del contesto
  function proiezione(lon0, lat0) {
    const kx = 111320 * Math.cos(lat0 * GRAD), ky = 110574;
    return { avanti: ([lon, lat]) => [(lon - lon0) * kx, (lat - lat0) * ky], indietro: ([x, y]) => [lon0 + x / kx, lat0 + y / ky] };
  }

  // ------------------------------------------------------------------ sole (algoritmo NOAA) e ombre
  // (26/12/2026) sole, trasposizione e producibilità stanno in fv_motore.js, il motore comune a tutte le pagine del fotovoltaico
  // (da caricare prima di questo file); qui restano con lo stesso nome e gli stessi argomenti
  let motore = null;
  const FV = () => motore || (motore = radice.EUGENIO_FV || (typeof require === "function" ? require("./fv_motore.js") : null));
  const sole = (...a) => FV().sole(...a), massaAria = (...a) => FV().massaAria(...a), perez = (...a) => FV().perez(...a);
  const trasponi = (...a) => FV().trasponi(...a), producibilita = (...a) => FV().producibilita(...a);
  // ombra sul terreno di un prisma alto h (m) con base r: inviluppo della base e della base spostata controsole
  function ombra(r, h, s) {
    if (s.altezza <= 0.5 || h <= 0) return null;
    const L = Math.min(h / Math.tan(s.altezza * GRAD), 400), az = (s.azimut + 180) * GRAD;
    const dx = Math.sin(az) * L, dy = Math.cos(az) * L;
    const base = chiudi(r).slice(0, -1);
    return chiudi(inviluppo([...base, ...base.map(([x, y]) => [x + dx, y + dy])]));
  }
  // profilo d'orizzonte di un punto (x, y, z in m) dato da ostacoli [{ ring, cima }] (cima = quota del tetto, m):
  // per ogni direzione l'angolo massimo (gradi) sotto cui si vedono gli ostacoli entro maxDist
  function orizzonte(p, ostacoli, nDir = 72, maxDist = 250) {
    const h = new Float32Array(nDir);
    for (let k = 0; k < nDir; k++) {
      const az = k * 360 / nDir * GRAD, ux = Math.sin(az), uy = Math.cos(az);
      let max = 0;
      for (const o of ostacoli) {
        if (o.cima <= p[2]) continue;
        for (const [a, b] of lati(o.ring)) {
          // intersezione del raggio p + t·u con il segmento a–b
          const ex = b[0] - a[0], ey = b[1] - a[1], den = ux * ey - uy * ex;
          if (Math.abs(den) < 1e-12) continue;
          const qx = a[0] - p[0], qy = a[1] - p[1];
          const t = (qx * ey - qy * ex) / den, s = (qx * uy - qy * ux) / den;
          if (t <= 0.05 || t > maxDist || s < 0 || s > 1) continue;
          const ang = Math.atan((o.cima - p[2]) / t) / GRAD;
          if (ang > max) max = ang;
        }
      }
      h[k] = max;
    }
    return h;
  }
  function altezzaOrizzonte(h, azimut) {
    const n = h.length, f = ((azimut % 360) + 360) % 360 / 360 * n, i = Math.floor(f) % n, j = (i + 1) % n, t = f - Math.floor(f);
    return h[i] * (1 - t) + h[j] * t;
  }
  const svf = (h) => h.reduce((s, a) => s + Math.cos(a * GRAD) ** 2, 0) / h.length;      // solo per un piano orizzontale
  // altezza sull'orizzonte sotto cui il sole sta dietro un piano inclinato, nella direzione az
  function dietroIlPiano(az, inclinazione, orient) {
    const A = Math.sin(inclinazione * GRAD) * Math.cos((az - orient) * GRAD), B = Math.cos(inclinazione * GRAD);
    if (A >= -1e-12) return 0;
    return B < 1e-9 ? 90 : Math.atan(-A / B) / GRAD;
  }
  // (26/12/2026) cielo isotropo visto da un piano inclinato con l'orizzonte h, rispetto allo stesso piano senza ostacoli
  // (0–1; 1 = libero, anche in facciata). Per una direzione az il contributo del cielo sopra l'altezza a è
  // ∫ cos(incidenza)·cos(a) da = A(a/2 + sen2a/4) + B sen²a/2. Prima le facciate usavano la formula del piano orizzontale:
  // con una casa di pari altezza a 5 m davanti il cielo risultava il 78 % invece del 41 %
  function cieloVisto(h, inclinazione, orient) {
    if (!h || !h.length) return 1;
    const n = h.length, B = Math.cos(inclinazione * GRAD);
    let libero = 0, visto = 0;
    for (let k = 0; k < n; k++) {
      const az = k * 360 / n, A = Math.sin(inclinazione * GRAD) * Math.cos((az - orient) * GRAD), a0 = dietroIlPiano(az, inclinazione, orient);
      const F = (a) => A * (a / 2 + Math.sin(2 * a) / 4) + B * Math.sin(a) ** 2 / 2, su = F(Math.PI / 2);
      libero += Math.max(0, su - F(a0 * GRAD)); visto += Math.max(0, su - F(Math.max(a0, Math.min(90, h[k])) * GRAD));
    }
    return libero > 0 ? Math.min(1, visto / libero) : 1;
  }

  // ------------------------------------------------------------------ fotovoltaico
  // trasposizione (Perez 1990), riflessione del vetro, spettro, poco sole, temperatura e perdite: fv_motore.js
  // ore senza radiazione riempite con la media della stessa ora nello stesso mese: anche questa in fv_motore.js
  const completaClima = (...a) => FV().completaClima(...a);
  // «2025 (121 ore senza dati, sostituite con la media della stessa ora nello stesso mese)», con l'avviso del server
  function testoAnnoClima(clima) {
    const n = clima.ore_mancanti || 0;
    return `${clima.anno}` + (n ? ` (${n} ore senza dati, sostituite con la media della stessa ora nello stesso mese)` : "");
  }
  // clima di prova a cielo sereno (Haurwitz) ridotto del 35 %: **sintetico**, solo quando l'archivio non risponde
  function climaSintetico(anno, lat, lon) {
    const inizio = Date.UTC(anno, 0, 1), n = ((anno % 4 === 0 && anno % 100) || anno % 400 === 0) ? 8784 : 8760;
    const ghi = [], dhi = [], t = [];
    for (let i = 0; i < n; i++) {
      const d = new Date(inizio + (i - 0.5) * 3600000), s = sole(d, lat, lon), cz = Math.sin(Math.max(0, s.altezza) * GRAD);
      const g = cz > 0.01 ? 0.65 * 1098 * cz * Math.exp(-0.057 / cz) : 0;
      ghi.push(Math.round(g)); dhi.push(Math.round(g * 0.35));
      const giorno = i / 24;
      t.push(13.5 - 9.5 * Math.cos(2 * Math.PI * (giorno - 18) / 365) - 4 * Math.cos(2 * Math.PI * ((i % 24) - 3) / 24));
    }
    return { inizio: new Date(inizio).toISOString(), passo_ore: 1, ghi, dhi, t, sintetico: true, anno };
  }

  // ------------------------------------------------------------------ firma energetica
  // punti: [{ consumo, gg }] → retta consumo = base + pendenza × gg (minimi quadrati), R², atteso per punto
  function firma(punti) {
    const p = punti.filter((x) => Number.isFinite(x.consumo) && Number.isFinite(x.gg));
    if (p.length < 3) return null;
    const n = p.length, mx = p.reduce((s, x) => s + x.gg, 0) / n, my = p.reduce((s, x) => s + x.consumo, 0) / n;
    let sxx = 0, sxy = 0, syy = 0;
    for (const x of p) { sxx += (x.gg - mx) ** 2; sxy += (x.gg - mx) * (x.consumo - my); syy += (x.consumo - my) ** 2; }
    if (sxx === 0) return null;
    const pend = sxy / sxx, base = my - pend * mx, r2 = syy > 0 ? (sxy * sxy) / (sxx * syy) : 1;
    return { base, pendenza: pend, r2, n, atteso: punti.map((x) => Number.isFinite(x.gg) ? base + pend * x.gg : null) };
  }

  // ------------------------------------------------------------------ orizzonte combinato (Fase B)
  // massimo, direzione per direzione, tra l'orizzonte vicino dei corpi (stesso numero di direzioni) e quello lontano
  // del terreno (Copernicus DEM, /api/edifici/orizzonte, anche con un numero di direzioni diverso: interpolato)
  function uniscio(vicino, lontano) {
    if (!lontano || !lontano.length) return vicino;
    const n = vicino.length, o = new Float32Array(n);
    for (let k = 0; k < n; k++) o[k] = Math.max(vicino[k], altezzaOrizzonte(lontano, k * 360 / n));
    return o;
  }

  // ------------------------------------------------------------------ facciate segmento per segmento (§ 7, Fase B)
  // Ogni lato di ogni corpo è diviso in segmenti lunghi al più `passo` m e in fasce verticali alte al più `fascia` m.
  // Una fascia è **esposta** se non è coperta da un corpo confinante (stesso edificio o vicino) più alto della sua
  // quota: le parti in comune non ricevono sole. Per ogni parte esposta: centro, normale (azimut), area; l'orizzonte
  // del centro (72 direzioni) lo calcola chi chiama (Web Worker), qui si restano i dati geometrici.
  function partiFacciate(corpi, vicini = [], { passo = 4, fascia = 3 } = {}) {
    const tutti = [...corpi, ...vicini], parti = [], strati = ciSonoSovrapposti(corpi);
    for (const c of corpi) {
      const sopra = strati ? sovrapposti(c, corpi).sopra : [];
      const ccw = areaConSegno(c.ring) > 0, base = c.quota || 0;
      latiCorpo(c).forEach(([a, b], il) => {
        const lung = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (lung < 0.3) return;
        const az = orientamento(a, b, ccw), ns = Math.max(1, Math.ceil(lung / passo)), nf = Math.max(1, Math.ceil(c.gronda / fascia));
        const nx = Math.sin(az * GRAD), ny = Math.cos(az * GRAD);
        for (let i = 0; i < ns; i++) {
          const t0 = i / ns, t1 = (i + 1) / ns;
          const p0 = [a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0], p1 = [a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1];
          // altezza fino a cui il segmento è coperto da un corpo confinante
          let coperto = 0;
          for (const o of strati ? vicini : tutti) {
            if (o === c) continue;
            if (inComune(p0, p1, o) > 0.5 * lung / ns) coperto = Math.max(coperto, Math.min(c.gronda, o.gronda + ((o.quota || 0) - base)));
          }
          if (strati) {
            const mx = (p0[0] + p1[0]) / 2, my = (p0[1] + p1[1]) / 2, h = copertura(c, [mx + nx * 0.35, my + ny * 0.35], [mx - nx * 0.35, my - ny * 0.35], sopra, corpi, []);
            if (h === null) continue;
            coperto = Math.max(coperto, Math.min(c.gronda, h.stesso));
          }
          for (let k = 0; k < nf; k++) {
            const z0 = k * c.gronda / nf, z1 = (k + 1) * c.gronda / nf;
            if (z1 <= coperto + 1e-6) continue;
            const zz0 = Math.max(z0, coperto), lseg = lung / ns;
            parti.push({ corpo: c.id, lato: il, segmento: i, azimut: az, settore: settore(az), area: lseg * (z1 - zz0),
              centro: [(p0[0] + p1[0]) / 2 + nx * 0.05, (p0[1] + p1[1]) / 2 + ny * 0.05, base + (zz0 + z1) / 2],
              estremi: [p0, p1], z: [base + zz0, base + z1] });
          }
        }
      });
    }
    return parti;
  }
  // irraggiamento sulle parti esposte delle facciate (verticali, inclinazione 90°): kWh/m² annui e mensili per parte,
  // con le ombre del loro orizzonte (vicino + lontano). clima come per producibilita.
  function irraggiamentoFacciate(clima, lat, lon, parti, orizzonti, { modello = "perez" } = {}) {
    clima = completaClima(clima);
    const t0 = Date.parse(clima.inizio), n = clima.ghi.length;
    const out = parti.map((p, k) => ({ annuo: 0, libero: 0, mensile: new Array(12).fill(0), svf: orizzonti[k] ? cieloVisto(orizzonti[k], 90, p.azimut) : 1 }));
    for (let i = 0; i < n; i++) {
      const ghi = clima.ghi[i];
      if (!(ghi > 0)) continue;
      const dhi = clima.dhi[i] === null || clima.dhi[i] === undefined ? 0.3 * ghi : clima.dhi[i];
      const d = new Date(t0 + (i * (clima.passo_ore || 1) - 0.5) * 3600000), s = sole(d, lat, lon);
      if (s.altezza <= 0) continue;
      const mese = d.getUTCMonth();
      parti.forEach((p, k) => {
        const h = orizzonti[k], visto = !h || s.altezza > altezzaOrizzonte(h, s.azimut);
        const fc = out[k].svf;           // cielo visto dalla parete, rispetto alla parete libera (cieloVisto)
        const g = trasponi(ghi, dhi, s, 90, p.azimut, { fattoreCielo: fc, beam: visto, modello }).poa / 1000;
        const g0 = trasponi(ghi, dhi, s, 90, p.azimut, { modello }).poa / 1000;
        out[k].annuo += g; out[k].libero += g0; out[k].mensile[mese] += g;
      });
    }
    return out;
  }
  // riepilogo per orientamento: area esposta, kWh/anno, kWh/m² medi, perdita per ombre, estate (giu–ago) e inverno (dic–feb)
  function riepilogoFacciate(parti, irr) {
    const r = Object.fromEntries(SETTORI.map((s) => [s, { area: 0, kwh: 0, libero: 0, estate: 0, inverno: 0, cielo: 0 }]));
    parti.forEach((p, k) => {
      const x = r[p.settore], m = irr[k].mensile;
      x.area += p.area; x.kwh += irr[k].annuo * p.area; x.libero += irr[k].libero * p.area;
      x.estate += (m[5] + m[6] + m[7]) * p.area; x.inverno += (m[11] + m[0] + m[1]) * p.area;
      // analisi 9 (05/11/2026): cielo visibile dalla facciata, 0–1 (1 = nessun ostacolo davanti), media sull'area
      x.cielo += (irr[k].svf ?? 1) * p.area;
    });
    for (const x of Object.values(r)) {
      x.kwh_m2 = x.area ? x.kwh / x.area : 0; x.perdita = x.libero ? 100 * (1 - x.kwh / x.libero) : 0;
      x.cielo = x.area ? x.cielo / x.area : null;
    }
    return r;
  }

  // ------------------------------------------------------------------ obblighi di legge (analisi 14, § 9)
  // Potenza minima e quote delle rinnovabili (D.Lgs. 28/2011, 199/2021 e 5/2026, Emilia-Romagna, Lombardia): dal
  // 26/12/2026 in obbligo_fer.js (EUGENIO_OBBLIGO.calcola), una sola funzione per tutte le pagine.
  // DM 26/6/2015 (Allegato 1, Appendice A, § 2.1), come modificato dal DM 28/10/2025 (GU n. 283 del 5/12/2025, in vigore
  // centottanta giorni dopo): Tabella 10, H'T massimo (W/m²K) per nuova costruzione e demolizione e ricostruzione, per
  // zona climatica e rapporto di forma S/V. Valori dell'atto normativo (non coperti da diritto d'autore).
  const HT_TAB10 = { A: [0.80, 0.63, 0.58], B: [0.80, 0.63, 0.58], C: [0.80, 0.60, 0.55], D: [0.80, 0.58, 0.53], E: [0.75, 0.55, 0.50], F: [0.70, 0.53, 0.48] };
  function htMassimo(zona, sv) {
    const r = HT_TAB10[String(zona || "").toUpperCase()];
    if (!r || !Number.isFinite(sv)) return null;
    const i = sv < 0.4 ? 0 : sv < 0.7 ? 1 : 2;
    return { valore: r[i], fascia: ["S/V < 0,4", "0,4 ≤ S/V < 0,7", "S/V ≥ 0,7"][i] };
  }

  // Stesso DM, Allegato 1, Appendice A, § 2.1, Tabella 11 (GU n. 283 del 5/12/2025, pp. 39–40): H'T massimo (W/m²K) per le
  // ristrutturazioni importanti di primo livello, per zona climatica e rapporto EX ANTE tra la superficie dei componenti
  // vetrati e la superficie di tutti i componenti (vetrati e/o opachi) dell'edificio oggetto di intervento (superfici
  // esterne lorde, § 2.1, comma 4). Valori dell'atto normativo. La norma dà solo le 20 colonne: tra due colonne EuGEnio
  // interpola in modo lineare (scelta sua, dichiarata nella pagina); sotto il 9 % vale la prima colonna.
  const HT_TAB11_QUOTE = [9, 14, 19, 24, 28, 33, 38, 43, 47, 52, 57, 62, 67, 71, 76, 81, 86, 90, 95, 100];
  const _AB = [0.72, 0.82, 0.92, 1.01, 1.1, 1.18, 1.26, 1.34, 1.41, 1.47, 1.53, 1.59, 1.64, 1.68, 1.72, 1.76, 1.79, 1.82, 1.84, 1.86];
  const HT_TAB11 = { A: _AB, B: _AB,
    C: [0.6, 0.64, 0.71, 0.78, 0.85, 0.91, 0.97, 1.03, 1.08, 1.14, 1.18, 1.23, 1.27, 1.31, 1.35, 1.38, 1.42, 1.44, 1.47, 1.49],
    D: [0.58, 0.58, 0.59, 0.65, 0.7, 0.75, 0.81, 0.86, 0.9, 0.95, 0.99, 1.03, 1.07, 1.11, 1.14, 1.18, 1.21, 1.24, 1.26, 1.29],
    E: [0.55, 0.55, 0.55, 0.55, 0.58, 0.62, 0.66, 0.7, 0.74, 0.78, 0.82, 0.85, 0.89, 0.92, 0.95, 0.99, 1.02, 1.04, 1.07, 1.1],
    F: [0.53, 0.53, 0.53, 0.53, 0.53, 0.53, 0.56, 0.6, 0.63, 0.66, 0.69, 0.72, 0.75, 0.79, 0.82, 0.85, 0.87, 0.9, 0.93, 0.96] };
  // quota: percentuale (0–100) di superfici vetrate sul totale dei componenti dell'involucro
  function htMassimoPrimoLivello(zona, quota) {
    const r = HT_TAB11[String(zona || "").toUpperCase()];
    if (!r || !Number.isFinite(quota) || quota < 0 || quota > 100) return null;
    const Q = HT_TAB11_QUOTE;
    if (quota <= Q[0]) return { valore: r[0], colonne: [[Q[0], r[0]]], interpolato: false, nota: quota < Q[0] ? "sotto il 9 %: prima colonna" : "" };
    let j = Q.findIndex((x) => x >= quota);
    if (Q[j] === quota) return { valore: r[j], colonne: [[Q[j], r[j]]], interpolato: false, nota: "" };
    const t = (quota - Q[j - 1]) / (Q[j] - Q[j - 1]);
    return { valore: Math.round((r[j - 1] + t * (r[j] - r[j - 1])) * 1000) / 1000, colonne: [[Q[j - 1], r[j - 1]], [Q[j], r[j]]],
      interpolato: true, nota: "interpolazione lineare tra due colonne (EuGEnio)" };
  }
  // Quota vetrata **stimata** quando l'utente non la conosce: rapporto finestre/pareti tipico per uso (valori assunti da
  // EuGEnio, non presi da norme: da sostituire con il rilievo), applicato alle pareti esposte e diviso per la superficie
  // disperdente (pareti esposte + tetti + pavimento a terra, come per H'T).
  const FINESTRE_SU_PARETI = { residenziale: 0.15, uffici: 0.3, scuola: 0.25, ospedale: 0.22, commerciale: 0.3, capannone: 0.08,
    palestra: 0.12, industriale: 0.08, altro: 0.18 };
  // (02/01/2027) una stima sola per tutte le pagine: se ci sono le finestre disegnate in 3D (vetrate() di vista3d.js) valgono i loro m²,
  // altrimenti il rapporto per uso. fonte: "disegnate" | "uso"
  function quotaVetrataStimata(geometria, uso = "altro", vetrate = null) {
    if (!geometria || !(geometria.superficie_disperdente > 0)) return null;
    const m2 = vetrate && vetrate.finestre > 0 ? Math.min(0.9 * geometria.pareti_esposte, Object.values(vetrate.settori || {}).reduce((a, b) => a + b, 0)) : 0, disegnate = m2 > 0 && geometria.pareti_esposte > 0;
    const wwr = disegnate ? m2 / geometria.pareti_esposte : FINESTRE_SU_PARETI[uso] ?? FINESTRE_SU_PARETI.altro;
    return { quota: 100 * wwr * geometria.pareti_esposte / geometria.superficie_disperdente, finestre_su_pareti: wwr, uso, m2: wwr * geometria.pareti_esposte, fonte: disegnate ? "disegnate" : "uso" };
  }

  // Colonne visura_… di EuGEnio Visure (fase 11) → stesse chiavi delle colonne facoltative, per la precedenza
  // CSV → visura → stima (§ 8). Le visure non danno superficie lorda né netta: solo piani, superficie catastale e uso.
  const DA_VISURA = { piani_fuori_terra: "visura_piani_fuori_terra", piani_interrati: "visura_piani_interrati",
    superficie_catastale: "visura_superficie_catastale" };
  function daVisura(colonne) {
    const o = {};
    if (!colonne || colonne.visura_esito === "nessuna_visura") return o;
    for (const [k, c] of Object.entries(DA_VISURA)) {
      const v = numero(colonne[c]);
      if (v !== null && v > 0) o[k] = v;
    }
    if (o.piani_fuori_terra === undefined) { const p = numero(colonne.visura_piani); if (p !== null && p > 0) o.piani_fuori_terra = p; }
    if (colonne.visura_uso) o.uso = String(colonne.visura_uso);
    return o;
  }
  // { indice di colonna: nome della colonna visura_… } tra i titoli di un file (Valori per sede, Patrimonio)
  function mappaVisura(titoli) {
    const m = {};
    titoli.forEach((t, i) => { const k = String(t).trim().toLowerCase(); if (k.startsWith("visura_")) m[i] = k; });
    return m;
  }
  function leggiVisura(mappa, celle) {
    const c = {};
    for (const [i, k] of Object.entries(mappa)) if (celle[i] !== undefined && String(celle[i]).trim() !== "") c[k] = String(celle[i]).trim();
    return daVisura(c);
  }

  // ------------------------------------------------------------------ posa di un modello sulla sagoma dell'archivio
  // Importa DXF/IFC (05/11/2026): il modello dell'utente (piante dei corpi in metri, coordinate del disegno) si aggancia
  // alla sagoma di un edificio dell'archivio (anelli in lon/lat). Rotazione dai rettangoli minimi delle due impronte
  // (quattro candidati a 90°), traslazione dei baricentri, scelta del candidato con la sovrapposizione (IoU) più alta,
  // stimata su una griglia di 80×80 punti. Nessuna scala: le unità del disegno sono già note; il rapporto delle aree
  // dice se tornano. Restituisce due coppie di punti (disegno → lon/lat), così la pagina usa la stessa posa «due punti».
  function posaDaSagoma(piante, sagomeLonLat) {
    const pm = piante.flatMap((r) => chiudi(r).slice(0, -1));
    const tutti = sagomeLonLat.flatMap((r) => chiudi(r).slice(0, -1));
    if (pm.length < 3 || tutti.length < 3) return null;
    const lon0 = tutti.reduce((s, q) => s + q[0], 0) / tutti.length, lat0 = tutti.reduce((s, q) => s + q[1], 0) / tutti.length;
    const pr = proiezione(lon0, lat0);
    const pa = tutti.map(pr.avanti);
    const hm = inviluppo(pm), ha = inviluppo(pa);
    const cm = centroide([...hm, hm[0]]), ca = centroide([...ha, ha[0]]);
    const rm = rettangoloMinimo([...hm, hm[0]]), ra = rettangoloMinimo([...ha, ha[0]]);
    const am = piante.reduce((x, r) => x + area(r), 0), aa = sagomeLonLat.reduce((x, r) => x + area(r.map(pr.avanti)), 0);
    // trasformazione: punto del disegno → metri locali attorno alla sagoma (rotazione oraria di «rot» gradi, come gli azimut)
    const muovi = (rot) => { const c = Math.cos(rot * GRAD), sn = Math.sin(rot * GRAD);
      return ([x, y]) => { const dx = x - cm[0], dy = y - cm[1]; return [ca[0] + dx * c + dy * sn, ca[1] - dx * sn + dy * c]; }; };
    const anelliA = sagomeLonLat.map((r) => r.map(pr.avanti));
    const iou = (rot) => {
      const f = muovi(rot), anelliM = piante.map((r) => r.map(f));
      const pts = [...anelliM.flat(), ...pa];
      const x0 = Math.min(...pts.map((q) => q[0])), x1 = Math.max(...pts.map((q) => q[0]));
      const y0 = Math.min(...pts.map((q) => q[1])), y1 = Math.max(...pts.map((q) => q[1]));
      let ent = 0, una = 0;
      const N = 80;
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
        const q = [x0 + (i + 0.5) * (x1 - x0) / N, y0 + (j + 0.5) * (y1 - y0) / N];
        const inM = anelliM.some((r) => dentro(q, r)), inA = anelliA.some((r) => dentro(q, r));
        if (inM && inA) ent++;
        if (inM || inA) una++;
      }
      return una ? ent / una : 0;
    };
    const candidati = [0, 90, 180, 270].map((k) => {
      const rot = ((ra.dir - rm.dir + k) % 360 + 360) % 360;
      return { rot, iou: iou(rot) };
    }).sort((a, b) => b.iou - a.iou);
    const best = candidati[0], f = muovi(best.rot);
    // due punti lontani del disegno: gli estremi dell'inviluppo lungo il lato lungo
    let p1 = hm[0], p2 = hm[0], dmax = -1;
    for (const a of hm) for (const b of hm) { const d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (d > dmax) { dmax = d; p1 = a; p2 = b; } }
    const punti = [p1, p2].map((q) => { const [lon, lat] = pr.indietro(f(q)); return [q[0], q[1], lon, lat]; });
    return { rotazione: Math.round(best.rot * 100) / 100, iou: Math.round(best.iou * 1000) / 1000, rapporto_aree: aa > 0 ? am / aa : null,
      candidati, punti, centro: pr.indietro(ca) };
  }

  // ------------------------------------------------------------------ classifica di priorità (analisi 4, § 9)
  // sedi: [{ id, nome, kwh_m2, sensibilita (kWh/m² per grado giorno), base_quota (carico di base / consumo, 0–1),
  //   r2, fv_kwh_m2 (producibilità FV per m² lordo), costo_m2 (€/m², da convenzioni o prezzi ARERA) }]; campi mancanti
  //   ammessi. Ogni criterio diventa un punteggio 0–100 sul patrimonio (rango percentile: robusto agli estremi), poi
  //   media pesata dei criteri disponibili (pesi modificabili). Più alto = intervenire prima.
  const PESI_PRIORITA = { intensita: 0.35, sensibilita: 0.2, base: 0.1, costo: 0.2, fv: 0.15 };
  function priorita(sedi, pesi = PESI_PRIORITA) {
    const crit = { intensita: (s) => s.kwh_m2, sensibilita: (s) => s.sensibilita, base: (s) => s.base_quota, costo: (s) => s.costo_m2, fv: (s) => s.fv_kwh_m2 };
    const punteggi = {};
    for (const [k, f] of Object.entries(crit)) {
      const v = sedi.map(f).filter((x) => Number.isFinite(x));
      if (v.length < 2) continue;
      const ord = [...v].sort((a, b) => a - b);
      punteggi[k] = (x) => {
        if (!Number.isFinite(x)) return null;
        let sotto = 0, uguali = 0;
        for (const y of ord) { if (y < x) sotto++; else if (y === x) uguali++; }
        return 100 * (sotto + (uguali - 1) / 2) / (ord.length - 1);
      };
    }
    const righe = sedi.map((s) => {
      let somma = 0, peso = 0;
      const dettaglio = {};
      for (const [k, p] of Object.entries(punteggi)) {
        const v = p(crit[k](s));
        dettaglio[k] = v;
        if (v !== null && pesi[k] > 0) { somma += v * pesi[k]; peso += pesi[k]; }
      }
      return { ...s, punteggi: dettaglio, punteggio: peso ? somma / peso : null, criteri: Object.values(dettaglio).filter((x) => x !== null).length };
    });
    righe.sort((a, b) => (b.punteggio ?? -1) - (a.punteggio ?? -1));
    righe.forEach((r, i) => { r.posto = r.punteggio === null ? null : i + 1; });
    return righe;
  }

  // ------------------------------------------------------------------ tetto a falde stimato dal colmo (07/11/2026 sera)
  // Dove il DB topografico dà un colmo più alto della gronda (H_COLMO, Rimini 5.798 corpi) ma non ci sono falde misurate
  // (LiDAR), il tetto si stima sul rettangolo minimo orientato del corpo: **a capanna** con il colmo sul lato lungo, o **a
  // padiglione** per i corpi quasi quadrati (lato lungo / lato corto < 1,3) o se l'utente lo sceglie; «a una falda» se lo
  // sceglie l'utente (discesa verso il lato più a sud). Precedenza nella pagina: falde LiDAR → colmo DBTR → tetto piano.
  // Niente stima per i corpi con i cortili o poco rettangolari (area < 70 % del rettangolo): restano come prima.
  // Restituisce { tipo, falde: [{ id, ring, pendenza, orientamento, superficie, area_pianta, alto, basso }] } o null.
  const RAPPORTO_PADIGLIONE = 1.3, RIEMPIMENTO_MIN = 0.7, SALTO_MIN = 0.3;
  function clipConvesso(poli, taglio) {
    // Sutherland–Hodgman: poligono qualsiasi tagliato da un poligono convesso (anelli aperti, versi qualsiasi)
    const ccw = areaConSegno(taglio) > 0;
    let out = poli.slice();
    for (let i = 0; i < taglio.length && out.length; i++) {
      const a = taglio[i], b = taglio[(i + 1) % taglio.length], inp = out; out = [];
      const lato = (p) => { const v = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); return ccw ? v >= -1e-9 : v <= 1e-9; };
      for (let k = 0; k < inp.length; k++) {
        const p = inp[k], q = inp[(k + 1) % inp.length], ip = lato(p), iq = lato(q);
        if (ip) out.push(p);
        if (ip !== iq) {
          const d1 = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]), d2 = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]);
          const t = d1 / (d1 - d2); out.push([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])]);
        }
      }
    }
    return out.length >= 3 && area(out) > 0.05 ? out : null;
  }
  // rettangolo minimo orientato del corpo per il tetto: u lungo il lato lungo (La), v lungo il lato corto (Lb); null se
  // l'anello ha meno di 3 punti. Lo usano la stima dal colmo e l'ipotesi automatica (stesso rettangolo, stessa campata)
  function rettangoloTetto(c) {
    const anello = chiudi(c.ring).slice(0, -1);
    if (anello.length < 3) return null;
    const h = inviluppo(anello);
    let m = null;
    for (let i = 0; i < h.length; i++) {
      const a = h[i], b = h[(i + 1) % h.length], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (l < 1e-9) continue;
      const u = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], v = [-u[1], u[0]];
      let s0 = Infinity, s1 = -Infinity, t0 = Infinity, t1 = -Infinity;
      for (const p of h) { const s = p[0] * u[0] + p[1] * u[1], t = p[0] * v[0] + p[1] * v[1]; s0 = Math.min(s0, s); s1 = Math.max(s1, s); t0 = Math.min(t0, t); t1 = Math.max(t1, t); }
      const A = (s1 - s0) * (t1 - t0);
      if (!m || A < m.A) m = { A, u, v, s0, s1, t0, t1 };
    }
    if (!m) return null;
    // asse a = lato lungo, b = lato corto
    let { u, v, s0, s1, t0, t1 } = m;
    if (s1 - s0 < t1 - t0) { const ou = u; u = v; v = [-ou[0], -ou[1]]; [s0, s1, t0, t1] = [t0, t1, -s1, -s0]; }
    return { A: m.A, u, v, s0, s1, t0, t1, La: s1 - s0, Lb: t1 - t0, anello, h };
  }
  // opz.forza (09/11/2026 c, tetto scelto dall'utente): anche le piante poco rettangolari (sotto il 70 % del rettangolo)
  function faldeStimate(c, tipoVoluto = null, opz = {}) {
    if (!c || !Array.isArray(c.ring) || !(c.colmo > c.gronda + SALTO_MIN) || cortiliDi(c).length) return null;
    const m = rettangoloTetto(c);
    if (!m || m.A < 1 || (!opz.forza && areaCorpo(c) / m.A < RIEMPIMENTO_MIN)) return null;
    const { u, v, s0, s1, t0, t1, anello } = m;
    const La = s1 - s0, Lb = t1 - t0, semi = Lb / 2, salto = c.colmo - c.gronda;
    if (Lb < 2) return null;
    const pt = (s, t) => [s * u[0] + t * v[0], s * u[1] + t * v[1]];
    const az = (d) => ((Math.atan2(d[0], d[1]) / GRAD) + 360) % 360;
    let tipo = tipoVoluto && ["capanna", "padiglione", "monofalda"].includes(tipoVoluto) ? tipoVoluto : (La / Lb < RAPPORTO_PADIGLIONE ? "padiglione" : "capanna");
    // regioni convesse del rettangolo, ognuna con la direzione di discesa (versore) e la distanza dalla gronda
    const reg = [];
    const tm = (t0 + t1) / 2;
    if (tipo === "monofalda") {
      const verso = v[1] <= 0 ? v : [-v[0], -v[1]];      // discesa verso sud (y minore)
      const basso = verso === v ? t1 : t0;
      reg.push({ poli: [pt(s0, t0), pt(s1, t0), pt(s1, t1), pt(s0, t1)], d: verso, gronda: (p) => Math.abs(basso - (p[0] * v[0] + p[1] * v[1])), largo: Lb });
    } else if (tipo === "capanna") {
      reg.push({ poli: [pt(s0, t0), pt(s1, t0), pt(s1, tm), pt(s0, tm)], d: [-v[0], -v[1]], gronda: (p) => (p[0] * v[0] + p[1] * v[1]) - t0, largo: semi });
      reg.push({ poli: [pt(s0, tm), pt(s1, tm), pt(s1, t1), pt(s0, t1)], d: v, gronda: (p) => t1 - (p[0] * v[0] + p[1] * v[1]), largo: semi });
    } else {   // padiglione: due trapezi sui lati lunghi e due triangoli sulle testate, stessa pendenza
      const a0 = s0 + semi, a1 = s1 - semi;
      const S = (p) => p[0] * u[0] + p[1] * u[1], T = (p) => p[0] * v[0] + p[1] * v[1];
      reg.push({ poli: [pt(s0, t0), pt(s1, t0), pt(a1, tm), pt(a0, tm)], d: [-v[0], -v[1]], gronda: (p) => T(p) - t0, largo: semi });
      reg.push({ poli: [pt(a0, tm), pt(a1, tm), pt(s1, t1), pt(s0, t1)], d: v, gronda: (p) => t1 - T(p), largo: semi });
      reg.push({ poli: [pt(s0, t0), pt(a0, tm), pt(s0, t1)], d: [-u[0], -u[1]], gronda: (p) => S(p) - s0, largo: semi });
      reg.push({ poli: [pt(s1, t0), pt(s1, t1), pt(a1, tm)], d: u, gronda: (p) => s1 - S(p), largo: semi });
    }
    const falde = [];
    reg.forEach((r, k) => {
      const pezzo = clipConvesso(anello, r.poli);
      if (!pezzo) return;
      const tanp = salto / r.largo, dist = pezzo.map(r.gronda);
      const ap = area(pezzo), pend = Math.atan(tanp) / GRAD;
      falde.push({ id: `S${k + 1}`, ring: chiudi(pezzo), pendenza: Math.round(pend * 10) / 10, orientamento: Math.round(az(r.d)),
        superficie: Math.round(ap / Math.cos(pend * GRAD) * 10) / 10, area_pianta: Math.round(ap * 10) / 10,
        alto: Math.round((c.gronda + Math.min(salto, Math.max(...dist) * tanp)) * 100) / 100,
        basso: Math.round((c.gronda + Math.max(0, Math.min(...dist)) * tanp) * 100) / 100 });
    });
    return falde.length ? { tipo, falde } : null;
  }

  // ------------------------------------------------------------------ tetto scelto dall'utente (09/11/2026 c, decisione di Paolo)
  // Tutti i tetti partono piani; con la tegola della sezione «Coperture» l'utente dà a un corpo un tetto a falde con
  // l'inclinazione scritta (22° all'inizio). Stessa forma della stima dal colmo: capanna sul lato lungo, padiglione se il
  // corpo è quasi quadrato (lato lungo / lato corto < 1,3) o se la pianta è complessa (sotto il 70 % del rettangolo
  // minimo); colmo = gronda + semiluce × tan(inclinazione). Nessuna regola di «tetto piano» (l'ha scelto l'utente): solo i
  // corpi che non si possono disegnare restano piani (cortile, più stretti di 2 m, senza gronda).
  // c: { ring, buchi, gronda }; inclinazione in gradi (5–60) → { tipo, falde, colmo, inclinazione } o { piano: true, motivo }
  function tettoScelto(c, inclinazione) {
    if (!c || !Array.isArray(c.ring) || !(+c.gronda > 0)) return { piano: true, motivo: "corpo senza gronda" };
    const i = Math.min(60, Math.max(5, Number.isFinite(+inclinazione) ? +inclinazione : 22));
    const m = rettangoloTetto(c);
    if (!m || m.A < 1) return { piano: true, motivo: "forma non valida" };
    if (m.Lb < 2) return { piano: true, motivo: "corpo più stretto di 2 m" };
    const complessa = areaCorpo(c) / m.A < RIEMPIMENTO_MIN, cortile = cortiliDi(c).length > 0;
    // (09/11/2026 d, via Ovidio a Rimini e Bufalini: «corpo con cortile, resta piano») corpi con cortile e piante complesse
    // (L, U, T, sotto il 70 % del rettangolo minimo): falde «a distanza dal bordo» (tettoDistanza)
    if (cortile || complessa) {
      const r = tettoDistanza(c, i);
      return r ? { tipo: "padiglione", falde: r.falde, colmo: r.colmo, inclinazione: i, complessa, cortile } : { piano: true, motivo: "forma non adatta" };
    }
    const colmo = Math.round((+c.gronda + m.Lb / 2 * Math.tan(i * GRAD)) * 100) / 100;
    const r = faldeStimate({ ring: c.ring, buchi: c.buchi, gronda: +c.gronda, colmo }, null, { forza: true });
    if (!r) return { piano: true, motivo: "forma non adatta" };
    return { tipo: r.tipo, falde: r.falde, colmo, inclinazione: i, complessa: false, cortile: false };
  }
  // ---- tetto a falde «a distanza dal bordo» (09/11/2026 d): approssimazione dello straight skeleton per i corpi con
  // cortile e le piante complesse. Ogni punto del tetto è alto gronda + tan(inclinazione) × distanza dal bordo più vicino,
  // esterno o di un cortile (i cavedi piccoli, che non sono cortili, si coprono): il tetto scende verso il bordo esterno e
  // verso quello del cortile. Una falda per ogni lato (lati quasi allineati uniti, < 12°): la zona dei punti più vicini a
  // quel lato, trovata su una griglia (passo da 0,3 m, al più ~15.000 punti), è piana con la pendenza scelta e scende
  // perpendicolare al lato. Per ogni falda: anello (inviluppo dei punti, allargato di mezzo passo e ritagliato sulla
  // sagoma), pendenza, orientamento, superficie in pianta e inclinata, quote in alto e in basso: lo stesso formato delle
  // altre falde (tabella, falde a gradini, aree FV, report). Falde sotto 0,5 m² tralasciate; al più 60.
  function latiUniti(r) {
    const a = chiudi(r).slice(0, -1), n = a.length, out = [];
    if (n < 3) return out;
    const dir = (p, q) => Math.atan2(q[1] - p[1], q[0] - p[0]);
    // parte da un vertice d'angolo, così un lato lungo non resta diviso a metà dall'inizio dell'anello
    let k0 = 0;
    for (let k = 0; k < n; k++) { const d1 = dir(a[(k - 1 + n) % n], a[k]), d2 = dir(a[k], a[(k + 1) % n]);
      if (Math.abs(((d2 - d1 + 3 * Math.PI) % (2 * Math.PI)) - Math.PI) > 12 * GRAD) { k0 = k; break; } }
    let ini = a[k0], prec = a[k0], dprec = null;
    for (let t = 1; t <= n; t++) {
      const q = a[(k0 + t) % n], d = dir(prec, q);
      if (dprec !== null && Math.abs(((d - dprec + 3 * Math.PI) % (2 * Math.PI)) - Math.PI) > 12 * GRAD) { out.push([ini, prec]); ini = prec; }
      dprec = dprec === null ? d : d; prec = q;
    }
    out.push([ini, prec]);
    return out.filter(([p, q]) => Math.hypot(q[0] - p[0], q[1] - p[1]) > 0.05);
  }
  function tettoDistanza(c, inclinazione) {
    const esterno = chiudi(c.ring), cortili = cortiliDi(c), tanp = Math.tan(inclinazione * GRAD);
    const lati = [esterno, ...cortili].flatMap((r) => latiUniti(r));
    if (!lati.length) return null;
    const xs = esterno.map((p) => p[0]), ys = esterno.map((p) => p[1]);
    const A = areaCorpo(c), passo = Math.max(0.3, Math.sqrt(A / 15000));
    const gr = lati.map(() => ({ n: 0, dmin: Infinity, dmax: 0, pts: [] }));
    let dmaxTot = 0;
    for (let x = Math.min(...xs) + passo / 2; x < Math.max(...xs); x += passo) {
      for (let y = Math.min(...ys) + passo / 2; y < Math.max(...ys); y += passo) {
        const p = [x, y];
        if (!dentro(p, esterno) || cortili.some((b) => dentro(p, b))) continue;
        let best = -1, bd = Infinity;
        for (let k = 0; k < lati.length; k++) {
          const [a, b] = lati[k], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey;
          const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / l2));
          const d = Math.hypot(x - a[0] - t * ex, y - a[1] - t * ey);
          if (d < bd) { bd = d; best = k; }
        }
        // la falda è piana: la quota viene dalla distanza dalla retta del lato (vicino agli spigoli rientranti dei
        // cortili la distanza dal segmento è dall'estremo, curva: qui si usa la retta, come lo straight skeleton)
        const [a, b] = lati[best], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const dl = Math.abs((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / L;
        const g = gr[best];
        g.n++; g.dmin = Math.min(g.dmin, dl); g.dmax = Math.max(g.dmax, dl); g.pts.push(p);
        dmaxTot = Math.max(dmaxTot, dl);
      }
    }
    if (!(dmaxTot > 0)) return null;
    const cella = passo * passo, pend = Math.round(inclinazione * 10) / 10, falde = [];
    gr.map((g, k) => ({ g, k })).filter(({ g }) => g.n * cella >= 0.5).sort((u, v) => v.g.n - u.g.n).slice(0, 60).forEach(({ g, k }) => {
      const [a, b] = lati[k], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      let nrm = [-(b[1] - a[1]) / L, (b[0] - a[0]) / L];             // perpendicolare al lato
      const cx = g.pts.reduce((s, p) => s + p[0], 0) / g.n, cy = g.pts.reduce((s, p) => s + p[1], 0) / g.n;
      // la falda scende verso il suo lato: la normale punta dal centro della falda verso il lato
      if ((a[0] - cx) * nrm[0] + (a[1] - cy) * nrm[1] < 0) nrm = [-nrm[0], -nrm[1]];
      const h = inviluppo(g.pts.flatMap((p) => [[p[0] - passo / 2, p[1] - passo / 2], [p[0] + passo / 2, p[1] - passo / 2],
        [p[0] + passo / 2, p[1] + passo / 2], [p[0] - passo / 2, p[1] + passo / 2]]));
      const pezzo = h.length >= 3 ? (clipConvesso(esterno.slice(0, -1), h) || h) : null;
      if (!pezzo) return;
      const ap = Math.round(g.n * cella * 10) / 10;
      falde.push({ id: `D${falde.length + 1}`, ring: chiudi(pezzo), pendenza: pend,
        orientamento: Math.round(((Math.atan2(nrm[0], nrm[1]) / GRAD) + 360) % 360),
        superficie: Math.round(ap / Math.cos(inclinazione * GRAD) * 10) / 10, area_pianta: ap,
        alto: Math.round((+c.gronda + (g.dmax + passo / 2) * tanp) * 100) / 100,
        basso: Math.round((+c.gronda + Math.max(0, g.dmin - passo / 2) * tanp) * 100) / 100 });
    });
    if (!falde.length) return null;
    return { falde, colmo: Math.max(...falde.map((f) => f.alto)) };
  }

  // ------------------------------------------------------------------ tetto ipotizzato (08/11/2026, decisione di Paolo)
  // SOSPESO dal 09/11/2026 c (decisione di Paolo: si faceva ingannare dai tetti complessi con UTA e simili): la vista non
  // lo usa più; resta per eventuali altri usi (stesse regole di edifici3d/tetti.py nella fase 10).
  // Dove non ci sono né falde LiDAR né il colmo del DB topografico, il tetto si **ipotizza a falde**: 22° in pianura (e in
  // collina), 32° in montagna; stessa forma della stima dal colmo (capanna sul lato lungo, padiglione se lato lungo / lato
  // corto < 1,3), con colmo = gronda + semiluce × tan(inclinazione) (semiluce = metà del lato corto del rettangolo minimo).
  // Montagna: quota del terreno sotto il corpo (DTM) ≥ 600 m nei comuni del Nord, ≥ 700 m al Centro, al Sud e nelle isole
  // (soglie della definizione ISTAT di zona altimetrica di montagna); senza la quota del corpo, l'altitudine del comune
  // (DPR 412/93, Allegato A). La classificazione ISTAT dei comuni per zona altimetrica non è tra i dati del sito: la
  // quota sotto l'edificio dà anche il fondovalle di un comune montano (Bagno di Romagna paese, ~490 m: pianura/collina).
  // Restano **piani** i corpi plausibilmente piani: uso produttivo, commerciale o sportivo (DBTR/OSM: capannone,
  // commerciale, palestra; tipi DBTR industriali, tettoie, hangar, serre, cabine, tribune, palazzi dello sport), corpi
  // molto grandi (oltre 1.500 m² in pianta) o con il lato corto oltre 25 m, corpi bassi accessori (gronda sotto 3 m),
  // corpi con cortile, poco rettangolari (sotto il 70 % del rettangolo minimo) o più stretti di 2 m.
  const IPOTESI_TETTO = { pianura: 22, montagna: 32, soglia_nord: 600, soglia_centro_sud: 700, area_piano: 1500, lato_piano: 25, gronda_piano: 3 };
  const USI_TETTO_PIANO = ["capannone", "commerciale", "palestra", "industriale"];
  const TIPI_TETTO_PIANO = /industrial|capannone|hangar|tettoia|palazzo dello sport|tribuna|serra|impiant|cabina/i;
  // province del Nord (codice ISTAT del comune = provincia a 3 cifre + progressivo): Piemonte, Valle d'Aosta, Liguria,
  // Lombardia, Trentino-Alto Adige, Veneto, Friuli-Venezia Giulia, Emilia-Romagna
  const PROVINCE_NORD_NUOVE = [93, 96, 97, 98, 99, 103, 108];
  function comuneDelNord(istat) {
    const p = parseInt(String(istat || "").padStart(6, "0").slice(0, 3), 10);
    return Number.isFinite(p) && p > 0 ? p <= 40 || PROVINCE_NORD_NUOVE.includes(p) : null;
  }
  function zonaAltimetrica(quota, istat = null) {
    const nord = comuneDelNord(istat), soglia = nord === false ? IPOTESI_TETTO.soglia_centro_sud : IPOTESI_TETTO.soglia_nord;
    const q = quota === null || quota === undefined || quota === "" ? NaN : +quota;
    const montagna = Number.isFinite(q) && q >= soglia;
    return { montagna, soglia, quota: Number.isFinite(q) ? q : null, inclinazione: montagna ? IPOTESI_TETTO.montagna : IPOTESI_TETTO.pianura };
  }
  function motivoTettoPiano(c, m = undefined) {
    const uso = String((c && c.uso) || "").toLowerCase(), tipo = String((c && (c.tipo_edificio || c.destinazione)) || "");
    if (USI_TETTO_PIANO.includes(uso)) return `uso ${uso === "palestra" ? "sportivo" : uso === "commerciale" ? "commerciale" : "produttivo"} (${uso})`;
    if (TIPI_TETTO_PIANO.test(tipo)) return `tipo di edificio «${tipo}»`;
    if (cortiliDi(c).length) return "corpo con cortile";
    const A = areaCorpo(c);
    if (A > IPOTESI_TETTO.area_piano) return `corpo molto grande (${Math.round(A)} m²)`;
    if (!(c.gronda >= IPOTESI_TETTO.gronda_piano)) return "corpo basso, accessorio (gronda sotto 3 m)";
    if (m === undefined) m = rettangoloTetto(c);
    if (!m || m.A < 1 || A / m.A < RIEMPIMENTO_MIN) return "forma poco rettangolare";
    if (m.Lb > IPOTESI_TETTO.lato_piano) return `lato corto oltre 25 m (${Math.round(m.Lb)} m)`;
    if (m.Lb < 2) return "corpo più stretto di 2 m";
    return null;
  }
  // c: { ring, buchi, gronda, uso, tipo_edificio }; opz: { quota, istat, tipo } (tipo: capanna/padiglione voluto)
  // → { piano: true, motivo } oppure { tipo, falde, colmo, inclinazione, montagna, quota, soglia }
  function tettoIpotizzato(c, opz = {}) {
    if (!c || !Array.isArray(c.ring) || !Number.isFinite(+c.gronda)) return { piano: true, motivo: "corpo senza gronda" };
    const m = rettangoloTetto(c), motivo = motivoTettoPiano(c, m);
    if (motivo) return { piano: true, motivo };
    const z = zonaAltimetrica(opz.quota, opz.istat);
    const colmo = Math.round((+c.gronda + m.Lb / 2 * Math.tan(z.inclinazione * GRAD)) * 100) / 100;
    const r = faldeStimate({ ring: c.ring, buchi: c.buchi, gronda: +c.gronda, colmo }, opz.tipo || null);
    if (!r) return { piano: true, motivo: "forma poco rettangolare" };
    return { tipo: r.tipo, falde: r.falde, colmo, inclinazione: z.inclinazione, montagna: z.montagna, quota: z.quota, soglia: z.soglia };
  }

  const API = { INTERPIANI, CORTILE_MIN_M2, cortiliDi, faldeStimate, rettangoloTetto, IPOTESI_TETTO, USI_TETTO_PIANO, comuneDelNord, zonaAltimetrica, motivoTettoPiano, tettoIpotizzato, tettoScelto, tettoDistanza, RAPPORTO_PADIGLIONE, UN_PIANO, SOVRALZO, NETTA_SU_LORDA, TOLLERANZA_COMUNE, SETTORI, FACOLTATIVE, ETICHETTE, numero, norm, colonnaFacoltativa,
    mappaFacoltative, leggiFacoltative, usoDa, stimaPiani, scegli, superfici, area, centroide, lati, chiudi, indicatori, timpani, superficieTetto, sovrapposti, tratti, ciSonoSovrapposti, inComune, orientamento, settore, areaConSegno, involucroRiscaldato, dividi,
    areaCorpo, dentroCorpo, latiCorpo, anelliOrientati,
    inviluppo, dentro, rettangoloMinimo, proiezione, sole, ombra, orizzonte, altezzaOrizzonte, svf, cieloVisto, dietroIlPiano, trasponi, producibilita,
    climaSintetico, completaClima, testoAnnoClima, firma, altezzaMedia, uniscio, partiFacciate, irraggiamentoFacciate, riepilogoFacciate,
    HT_TAB10, htMassimo, HT_TAB11, HT_TAB11_QUOTE, htMassimoPrimoLivello, FINESTRE_SU_PARETI, quotaVetrataStimata, DA_VISURA,
    daVisura, mappaVisura, leggiVisura, perez, massaAria, posaDaSagoma, PESI_PRIORITA, priorita };
  radice.EUGENIO_EDIFICI = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;
})(typeof self !== "undefined" ? self : globalThis);

// (10/12/2026) Piani stimati per ogni corpo: gemello di fase10-edifici3d/edifici3d/piani.py (regole pubbliche in
// fase10-edifici3d/fonti/piani.toml, copiate qui in REGOLE_PIANI; tests/test_piani.py controlla che coincidano e che le
// funzioni diano gli stessi numeri in node). Precedenza: piani dell'utente (Patrimonio) → OSM building:levels → stima dalla
// gronda (gronda misurata sul tetto → altezza del DB regionale → LiDAR 90° percentile − 1,5 m). Abitazioni 3,5 m
// (31/12/2026). opz.interpianoSezione (interpiano adattato alla sezione ISTAT 2011) vale solo con calibrazione.attiva.
(function (radice) {
  const E = radice.EUGENIO_EDIFICI || {};
  const REGOLE_PIANI = {
    versione: "2026-12-31", sovralzo: 0.3, frazione_minima: 0.5, tolleranza: 1e-6, gronda_minima: 1.5, area_minima: 4.0,
    gronda: { correzione_p90: 1.5, origini_p90: ["pst_lidar", "lidar_regionale", "pnrr_lidar"], testo_p90: "90° percentile di DSM" },
    categoria: {
      residenziale: { interpiano: 3.5, calibrabile: true }, commerciale: { interpiano: 3.2, piano_terra: 4.0 },
      servizi: { interpiano: 3.5, piano_terra: 4.0 }, uffici: { interpiano: 3.5 }, scuola: { interpiano: 3.5 },
      ospedale: { interpiano: 3.5, piano_terra: 4.0 }, altro: { interpiano: 3.5, calibrabile: true },
    },
    usi: { residenziale: "residenziale", commerciale: "commerciale", uffici: "uffici", scuola: "scuola", ospedale: "ospedale", servizi: "servizi" },
    un_piano: {
      usi: ["capannone", "industriale", "palestra"],
      tipi: ["industrial", "capannone", "tettoia", "hangar", "serra", "cabina", "tribuna", "palazzo dello sport", "baracca", "box", "autorimessa"],
    },
    nessuna_stima: {
      usi: ["culto", "religioso", "monumentale"],
      tipi: ["chiesa", "cattedrale", "basilica", "duomo", "campanile", "cappella", "santuario", "oratorio", "moschea", "sinagoga",
        "tempio", "monument", "castello", "rocca", "mausoleo", "teatro", "culto"],
      codici_uso: ["05"],
    },
    calibrazione: {
      attiva: false, interpiano_min: 2.8, interpiano_max: 3.6, passo: 0.05, minimo_corpi: 5, minimo_edifici: 5, soglia: 0.30,
      miglioramento_minimo: 0.05, fonte: "interpiano adattato alla sezione ISTAT",
      attribuzione: "Fonte: ISTAT, Censimento 2011, dati per sezione di censimento (CC BY 4.0)",
    },
  };
  const arr = (x, d = 2) => Math.round(x * 10 ** d) / 10 ** d;
  function testoMetriPiani(x) { return arr(x, 2).toFixed(2).replace(/0+$/, "").replace(/\.$/, "").replace(".", ","); }
  function numeroPiani(v) {
    if (v === null || v === undefined || typeof v === "boolean" || v === "") return null;
    const x = typeof v === "string" ? Number(v.replace(",", ".")) : Number(v);
    return Number.isFinite(x) ? x : null;
  }
  const testo = (...v) => v.filter((x) => x !== null && x !== undefined && x !== "").map(String).join(" ").toLowerCase();
  function categoriaPiani(uso, tipoEdificio, monumentale = false, codiceUso = null, R = REGOLE_PIANI) {
    const u = String(uso || "").trim().toLowerCase(), t = testo(tipoEdificio), ns = R.nessuna_stima, up = R.un_piano;
    const cod = String(codiceUso || "").trim();
    if (monumentale || ns.usi.includes(u) || ns.tipi.some((k) => t.includes(k)) || (cod && (ns.codici_uso || []).some((c) => cod.startsWith(c)))) return "nessuna";
    if (up.usi.includes(u) || up.tipi.some((k) => t.includes(k))) return "un_piano";
    return Object.prototype.hasOwnProperty.call(R.usi, u) ? R.usi[u] : "altro";
  }
  const calibrazioneAttiva = (R) => R.calibrazione.attiva !== false;
  function nPiani(g, pt, ip, R) { return Math.max(1, 1 + Math.floor((g - R.sovralzo - pt) / ip + 1 - R.frazione_minima + R.tolleranza)); }
  // → { piani, interpiano, piano_terra, motivo, fonte } (piani null con il motivo per monumenti e luoghi di culto)
  function pianiStimati(gronda, uso = null, tipoEdificio = null, monumentale = false, area = null, opz = {}) {
    const R = opz.regole || REGOLE_PIANI, cat = categoriaPiani(uso, tipoEdificio, monumentale, opz.codiceUso, R);
    const vuoto = { piani: null, interpiano: null, piano_terra: null, fonte: null };
    if (cat === "nessuna") return { ...vuoto, motivo: "monumento o luogo di culto: piani non stimati" };
    const a = numeroPiani(area);
    if (a !== null && a < R.area_minima) return { ...vuoto, motivo: `corpo sotto ${testoMetriPiani(R.area_minima)} m²` };
    const g = numeroPiani(gronda), coda = opz.notaGronda ? `; ${opz.notaGronda}` : "";
    if (cat === "un_piano") {   // un piano anche senza gronda (l'altezza del piano solo se c'è)
      const h = g !== null ? arr(Math.max(g - R.sovralzo, 0)) : null;
      return { piani: 1, interpiano: h, piano_terra: h, motivo: "uso produttivo, sportivo o tettoia: un piano",
        fonte: `stima: un piano${g !== null ? ` (gronda ${testoMetriPiani(g)} m)` : ""}${coda}` };
    }
    if (g === null || g < R.gronda_minima) return { ...vuoto, motivo: g === null ? "gronda non disponibile" : `gronda sotto ${testoMetriPiani(R.gronda_minima)} m` };
    const c = R.categoria[cat];
    let ip = +c.interpiano, adattato = false;
    const s = numeroPiani(opz.interpianoSezione);
    if (calibrazioneAttiva(R) && c.calibrabile && s !== null && s > 0) { adattato = Math.abs(s - ip) > 1e-9; ip = s; }
    const pt = c.piano_terra !== undefined ? +c.piano_terra : ip;
    const n = nPiani(g, pt, ip, R);
    const fonte = `stima dalla gronda ${testoMetriPiani(g)} m: interpiano ${testoMetriPiani(ip)} m`
      + (Math.abs(pt - ip) > 1e-9 ? `, piano terra ${testoMetriPiani(pt)} m` : "") + ` (${cat})`
      + (adattato ? `; ${R.calibrazione.fonte} 2011` : "") + coda;
    return { piani: n, interpiano: arr(ip), piano_terra: arr(pt), motivo: null, fonte };
  }
  // proprietà del corpo (feature delle pagine 3D) → [gronda, nota]
  function grondaPerPiani(p, R = REGOLE_PIANI) {
    const t = p && p.tetto, gm = t && typeof t === "object" ? numeroPiani(t.gronda) : null;
    if (gm !== null && gm > 0) return [gm, "gronda misurata sul tetto (DSM)"];
    let h = numeroPiani(p.gronda);
    if (h === null) h = numeroPiani(p.altezza);
    if (h === null) return [null, null];
    const gr = R.gronda;
    if (gr.origini_p90.includes(p.origine_altezza) || String(p.fonte_altezza || "").includes(gr.testo_p90))
      return [arr(h - gr.correzione_p90), `gronda = altezza LiDAR al 90° percentile − ${testoMetriPiani(gr.correzione_p90)} m`];
    return [h, null];
  }
  // precedenza: utente (Patrimonio) → OSM building:levels → stima. opz: { pianiUtente, interpianoSezione, regole }
  function pianiCorpo(p, opz = {}) {
    const R = opz.regole || REGOLE_PIANI, [g, nota] = grondaPerPiani(p, R);
    const dato = (n, fonte) => {
      const ip = g !== null && g > R.sovralzo ? arr(Math.max(g - R.sovralzo, 0) / n) : null;
      return { piani: n, interpiano: ip, piano_terra: ip, motivo: null, fonte };
    };
    const u = numeroPiani(opz.pianiUtente);
    if (u !== null && u >= 1) return dato(Math.floor(u + 0.5), "piani dichiarati dall'utente (Patrimonio)");
    if (p.origine_altezza === "osm_piani") {
      const o = numeroPiani(p.piani_osm !== null && p.piani_osm !== undefined ? p.piani_osm : p.piani);
      if (o !== null && o >= 1) return dato(Math.floor(o + 0.5), "OpenStreetMap building:levels (ODbL 1.0)");
    }
    return pianiStimati(g, p.uso, testo(p.tipo_edificio, p.destinazione) || null, !!p.monumentale, p.area,
      { interpianoSezione: opz.interpianoSezione, codiceUso: p.codice_uso, notaGronda: nota, regole: R });
  }
  function classiPiani(piani) { const c = [0, 0, 0, 0]; for (const n of piani) c[Math.min(Math.max(Math.trunc(n), 1), 4) - 1] += 1; return c; }
  function scartoPiani(a, b) {
    const ta = a.reduce((s, x) => s + x, 0), tb = b.reduce((s, x) => s + x, 0);
    if (!ta || !tb) return 0;
    return a.reduce((s, x, i) => s + Math.abs(x / ta - b[i] / tb), 0);
  }
  // gronde dei residenziali della sezione e conteggi ISTAT [E17, E18, E19, E20] → { interpiano, adattato, scarto_prima, scarto_dopo, motivo }
  function calibraInterpiano(gronde, istat, R = REGOLE_PIANI) {
    const k = R.calibrazione, base = +R.categoria.residenziale.interpiano;
    const gs = gronde.map(numeroPiani).filter((g) => g !== null && g >= R.gronda_minima), ist = istat.map((x) => Math.trunc(+x || 0));
    const esito = (ip, adattato, s0, s1, motivo) => ({ interpiano: arr(ip), adattato, scarto_prima: s0 === null ? null : arr(s0, 3), scarto_dopo: s1 === null ? null : arr(s1, 3), motivo });
    if (gs.length < k.minimo_corpi) return esito(base, false, null, null, `meno di ${k.minimo_corpi} corpi residenziali con la gronda`);
    if (ist.reduce((s, x) => s + x, 0) < k.minimo_edifici) return esito(base, false, null, null, `meno di ${k.minimo_edifici} edifici residenziali ISTAT`);
    const sc = (ip) => scartoPiani(classiPiani(gs.map((g) => nPiani(g, ip, ip, R))), ist);
    const s0 = sc(base);
    if (s0 <= k.soglia + 1e-9) return esito(base, false, s0, s0, "distribuzione vicina a quella ISTAT");
    if (!calibrazioneAttiva(R)) return esito(base, false, s0, s0, "distribuzione lontana da quella ISTAT: solo controllo");
    const passi = Math.round((k.interpiano_max - k.interpiano_min) / k.passo);
    let migliore = null, chiave = null;
    for (let i = 0; i <= passi; i++) {
      const ip = arr(k.interpiano_min + i * k.passo, 4), ch = [arr(sc(ip), 9), Math.abs(ip - base), ip];
      if (chiave === null || ch[0] < chiave[0] || (ch[0] === chiave[0] && (ch[1] < chiave[1] || (ch[1] === chiave[1] && ch[2] < chiave[2])))) { migliore = ip; chiave = ch; }
    }
    const s1 = sc(migliore);
    if (s1 <= s0 - k.miglioramento_minimo + 1e-9) return esito(migliore, Math.abs(migliore - base) > 1e-9, s0, s1, k.fonte);
    return esito(base, false, s0, s0, "nessun interpiano fra i limiti avvicina la distribuzione ISTAT");
  }
  Object.assign(E, { REGOLE_PIANI, testoMetriPiani, categoriaPiani, pianiStimati, grondaPerPiani, pianiCorpo, classiPiani, scartoPiani, calibraInterpiano });
  radice.EUGENIO_EDIFICI = E;
  if (typeof module !== "undefined" && module.exports && module.exports !== E) Object.assign(module.exports, E);
})(typeof self !== "undefined" ? self : globalThis);
