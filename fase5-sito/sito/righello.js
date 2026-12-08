"use strict";
// Righello delle mappe (19/11/2026, richiesta di Paolo; spezzate, gomma e più misure dall'8/12/2026): in tutte le pagine con
// una mappa MapLibre che lo chiedono (Modelli 3D e pagine 3D, Ortofoto, Edifici pubblici, Aggiungi edifici, Cabine primarie,
// CER, Comunità energetiche, Vincoli FV, Stato della rete elettrica, Elettricità, Suolo, Dati pluviometrici, Atlante meteo).
//  - Due piccoli pulsanti nella prima riga sotto la mappa (dopo i pulsanti d'azione come «Genera il 3D», prima delle caselle
//    e delle altre scelte): righello e gomma.
//  - Righello acceso: ogni clic sinistro aggiunge un vertice (dal terzo la linea è una spezzata, misurata lungo tutta la sua
//    lunghezza); clic sul primo vertice (con almeno tre vertici) = la spezzata si chiude e se ne misura anche l'area; i
//    vertici (pallini) si trascinano col mouse; col dito un tocco sul vertice lo prende e il tocco successivo lo posa.
//  - Clic destro: la spezzata in corso si interrompe (resta misurata) e il clic successivo ne comincia un'altra, dove si vuole.
//  - Passando sopra una misura compare un riquadretto con lunghezza (e area se chiusa); con più misure anche i totali di
//    tutte. Sopra i tratti il puntatore diventa una mano: un clic su un tratto fissa il riquadretto (un clic altrove o Esc lo
//    toglie).
//  - Gomma: accesa, un clic su una misura la cancella; doppio clic sul pulsante della gomma = cancella tutte le misure.
//  - Esc: annulla lo spostamento di un vertice, spegne la gomma, toglie il riquadretto fisso, altrimenti spegne il righello
//    (anche un secondo clic sul pulsante lo spegne); spento, le misure si cancellano.
//  - Distanze orizzontali sull'ellissoide (formula dell'emisenoverso), aree nella proiezione locale equivalente attorno al
//    centro (errore trascurabile sotto qualche chilometro): misure indicative, non sostituiscono un rilievo.
//  - Con il righello acceso i clic sulla mappa non arrivano alla pagina (non scelgono edifici, non spostano punti): gli
//    eventi si fermano sul contenitore della mappa prima di MapLibre; spostamento e zoom restano quelli di sempre (tranne il
//    trascinamento che parte da un vertice, che sposta il vertice).
//
//  EUGENIO_RIGHELLO.aggiungi(mappa, { dove, prima, dopo })  → { attivo(), misura(), spegni(), accendi(), azzera(), punti(), linee() }
//  dove: elemento in cui mettere i pulsanti (in fondo; in testa con prima: true; subito dopo l'elemento «dopo», se c'è);
//  senza, una riga subito sotto la mappa.
(function () {
  const R = 6371008.8;                      // raggio medio della Terra (m)
  const ID = { fondo: "righello-area", bordo: "righello-bordo", linea: "righello-linea", anteprima: "righello-anteprima", punti: "righello-punti" };
  const VICINO = 9;                         // px: presa di un punto, chiusura sul primo punto
  const SOPRA = 8;                          // px: distanza dalla linea per il riquadretto
  const MOSSO = 4;                          // px: oltre, un clic è la fine di uno spostamento della mappa
  const ICONA = '<svg class="icona-righello" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">'
    + '<path d="M2.8 15.6 15.6 2.8l5.6 5.6L8.4 21.2z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'
    + '<path d="M6.4 12l2 2M8.8 9.6l1.3 1.3M11.2 7.2l2 2M13.6 4.8l1.3 1.3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>';
  // gomma (8/12/2026): un parallelepipedo inclinato con la punta chiara e la riga di base
  const GOMMA = '<svg class="icona-righello" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">'
    + '<path d="M14.2 3.6 21 10.4 11.4 20H7.2L3 15.8z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/>'
    + '<path d="M8.6 9.2l6.8 6.8" stroke="currentColor" stroke-width="1.6"/><path d="M11.4 20H21" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined && t !== null) e.textContent = t; return e; }
  const rad = (g) => g * Math.PI / 180;

  // ------------------------------------------------------------------ misure
  function distanza(a, b) {
    const f1 = rad(a[1]), f2 = rad(b[1]), df = f2 - f1, dl = rad(b[0] - a[0]);
    const s = Math.sin(df / 2) ** 2 + Math.cos(f1) * Math.cos(f2) * Math.sin(dl / 2) ** 2;
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(s)));
  }
  function lunghezza(pts, chiuso) {
    let l = 0;
    for (let i = 1; i < pts.length; i++) l += distanza(pts[i - 1], pts[i]);
    if (chiuso && pts.length > 2) l += distanza(pts[pts.length - 1], pts[0]);
    return l;
  }
  // area in m²: proiezione cilindrica equivalente (Lambert) attorno alla latitudine media, formula di Gauss
  function area(pts) {
    if (pts.length < 3) return 0;
    const lat0 = pts.reduce((s, p) => s + p[1], 0) / pts.length, lon0 = pts[0][0], c = Math.cos(rad(lat0));
    const xy = pts.map((p) => [R * rad(p[0] - lon0) * c, R * Math.sin(rad(p[1])) / c]);
    let a = 0;
    for (let i = 0; i < xy.length; i++) { const p = xy[i], q = xy[(i + 1) % xy.length]; a += p[0] * q[1] - q[0] * p[1]; }
    return Math.abs(a) / 2;
  }
  const num = (v, d) => EUGENIO_NUMERI.formato(v, d);
  const testoL = (m) => (m < 1000 ? `${num(m, m < 100 ? 2 : 1)} m` : `${num(m / 1000, 3)} km`);
  function testoA(a) {
    if (a < 10000) return `${num(a, a < 100 ? 2 : 0)} m²`;
    if (a < 1e6) return `${num(a, 0)} m² (${num(a / 10000, 2)} ha)`;
    return `${num(a / 1e6, 3)} km² (${num(a / 10000, 0)} ha)`;
  }

  // ------------------------------------------------------------------ geometria in pixel
  function distSegmento(p, a, b) {
    const ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey || 1;
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / l2));
    return Math.hypot(a[0] + t * ex - p[0], a[1] + t * ey - p[1]);
  }
  function dentro(p, poli) {
    let s = false;
    for (let i = 0, j = poli.length - 1; i < poli.length; j = i++) {
      const [xi, yi] = poli[i], [xj, yj] = poli[j];
      if ((yi > p[1]) !== (yj > p[1]) && p[0] < (xj - xi) * (p[1] - yi) / (yj - yi) + xi) s = !s;
    }
    return s;
  }

  function aggiungi(m, opz = {}) {
    if (!m) return null;
    if (m._eugenioRighello) return m._eugenioRighello;
    const box = m.getContainer(), canvas = () => m.getCanvas(), tela = () => m.getCanvasContainer();
    // linee: [{ punti: [[lon, lat]…], chiuso }]; cur: la spezzata che si sta disegnando (-1: nessuna, il clic ne comincia una)
    const st = { attivo: false, gomma: false, linee: [], cur: -1, cursore: null, evid: -1, fisso: null,
      trascina: null, preso: null, saltaClic: false, giu: null, giuDestro: null, tocco: 0, toccoInizio: null, zoomDoppio: null };

    // ---------------------------------------------------------------- pulsanti e aiuto
    const b = h("button", "bottone secondario righello");
    b.type = "button"; b.innerHTML = ICONA;
    const titolo = "Righello: misura distanze e aree sulla mappa (clic per i vertici, clic destro per interrompere la spezzata)";
    b.title = titolo; b.setAttribute("aria-label", titolo); b.setAttribute("aria-pressed", "false");
    const g0 = h("button", "bottone secondario righello-gomma");
    g0.type = "button"; g0.innerHTML = GOMMA; g0.disabled = true;
    const titoloG = "Gomma: clic su una misura per cancellarla; doppio clic sulla gomma per cancellarle tutte";
    g0.title = titoloG; g0.setAttribute("aria-label", titoloG); g0.setAttribute("aria-pressed", "false");
    const aiuto = h("span", "aiuto-breve righello-aiuto",
      "Clic: vertice · clic sul primo vertice: area · trascina un vertice per spostarlo · clic destro: interrompi e ricomincia altrove · " +
      "clic su un tratto: misura fissa · gomma: clic su una misura per cancellarla, doppio clic sulla gomma per cancellarle tutte · Esc: spegni.");
    aiuto.hidden = true;
    const g = h("span", "righello-gruppo"); g.id = `righello-${box.id || "mappa"}`; g.append(b, g0);
    if (opz.dove) {
      if (opz.dopo && opz.dopo.parentNode === opz.dove) opz.dopo.after(g);
      else if (opz.prima) opz.dove.prepend(g); else opz.dove.appendChild(g);
      // l'aiuto sotto la riga dei comandi (non in mezzo alle caselle): dopo l'antenato della riga che sta accanto alla mappa
      let riga = g;
      while (riga.parentElement && riga.parentElement !== box.parentElement && riga.parentElement !== document.body) riga = riga.parentElement;
      if (riga.parentElement === box.parentElement && riga !== g) { aiuto.classList.add("righello-aiuto-riga"); riga.after(aiuto); }
      else g.appendChild(aiuto);
    } else {
      const riga = h("div", "righello-riga"); riga.append(g, aiuto);
      // subito sotto la mappa; se c'è la maniglia dell'altezza (divisore.js), sotto la maniglia
      const dopo = box.nextElementSibling && box.nextElementSibling.classList.contains("maniglia-mappa") ? box.nextElementSibling : box;
      dopo.after(riga);
    }
    const et = h("div", "etichetta-mappa righello-etichetta");
    et.setAttribute("aria-hidden", "true");
    box.appendChild(et);
    const stato = h("span", "solo-lettori");
    stato.setAttribute("role", "status"); stato.setAttribute("aria-live", "polite");
    g.appendChild(stato);

    // ---------------------------------------------------------------- strati della mappa
    const vuota = () => ({ type: "FeatureCollection", features: [] });
    function strati() {
      if (m.getSource("righello")) return true;
      try {
        m.addSource("righello", { type: "geojson", data: vuota() });
        m.addSource("righello-punti", { type: "geojson", data: vuota() });
        m.addLayer({ id: ID.fondo, type: "fill", source: "righello", filter: ["==", ["geometry-type"], "Polygon"],
          paint: { "fill-color": ["case", ["get", "via"], "#e0362c", "#ffd23f"], "fill-opacity": ["case", ["get", "evid"], 0.32, 0.2] } });
        m.addLayer({ id: ID.bordo, type: "line", source: "righello", layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": "#1a1a1a", "line-width": ["case", ["get", "evid"], 7, 5], "line-opacity": 0.75 } });
        m.addLayer({ id: ID.linea, type: "line", source: "righello", filter: ["!", ["has", "anteprima"]], layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": ["case", ["get", "via"], "#e0362c", ["get", "evid"], "#ff9f1a", "#ffd23f"], "line-width": ["case", ["get", "evid"], 4, 2.6] } });
        // tratto verso il puntatore mentre si disegna: tratteggiato (strato a parte: line-dasharray non dipende dai dati)
        m.addLayer({ id: ID.anteprima, type: "line", source: "righello", filter: ["has", "anteprima"],
          paint: { "line-color": "#ffd23f", "line-width": 2.2, "line-dasharray": [2, 1.5] } });
        m.addLayer({ id: ID.punti, type: "circle", source: "righello-punti",
          paint: { "circle-radius": ["case", ["get", "preso"], 8, ["get", "primo"], 6, 4.5], "circle-color": ["case", ["get", "preso"], "#ff7a1a", ["get", "primo"], "#ffd23f", "#ffffff"],
            "circle-stroke-color": "#1a1a1a", "circle-stroke-width": 1.6 } });
        return true;
      } catch { return false; }
    }
    // sempre in cima: le pagine aggiungono strati anche dopo (ortofoto, particelle, edifici…)
    function inCima() {
      const ls = (m.getStyle() && m.getStyle().layers) || [];
      const ids = [ID.fondo, ID.bordo, ID.linea, ID.anteprima, ID.punti];
      const coda = ls.slice(-ids.length).map((l) => l.id);
      if (coda.join("|") === ids.join("|")) return;
      ids.forEach((id) => { if (m.getLayer(id)) m.moveLayer(id); });
    }
    const chiusa = (L) => L.chiuso && L.punti.length > 2;
    const preso = (l, i) => !!((st.trascina && st.trascina.l === l && st.trascina.i === i) || (st.preso && st.preso.l === l && st.preso.i === i));
    function disegna() {
      if (!strati()) return;
      inCima();
      const fs = [], ps = [];
      st.linee.forEach((L, l) => {
        const P = L.punti, pr = { l, evid: l === st.evid, via: st.gomma && l === st.evid };
        if (chiusa(L)) fs.push({ type: "Feature", properties: pr, geometry: { type: "Polygon", coordinates: [[...P, P[0]]] } });
        else if (P.length > 1) fs.push({ type: "Feature", properties: pr, geometry: { type: "LineString", coordinates: P } });
        P.forEach((p, i) => ps.push({ type: "Feature", properties: { primo: i === 0 && l === st.cur && !L.chiuso && P.length > 2, preso: preso(l, i) },
          geometry: { type: "Point", coordinates: p } }));
      });
      const C = st.linee[st.cur];
      if (st.attivo && !st.gomma && C && C.punti.length && st.cursore && !st.trascina && !st.preso)
        fs.push({ type: "Feature", properties: { anteprima: true }, geometry: { type: "LineString", coordinates: [C.punti[C.punti.length - 1], st.cursore] } });
      m.getSource("righello").setData({ type: "FeatureCollection", features: fs });
      m.getSource("righello-punti").setData({ type: "FeatureCollection", features: ps });
    }

    // ---------------------------------------------------------------- misure e testi
    const misuraLinea = (L) => ({ punti: L.punti.map((p) => [...p]), chiuso: chiusa(L), lunghezza: lunghezza(L.punti, chiusa(L)), area: chiusa(L) ? area(L.punti) : null });
    const contate = () => st.linee.filter((L) => L.punti.length > 1);
    function totale() {
      const ls = contate();
      return { n: ls.length, lunghezza: ls.reduce((s, L) => s + lunghezza(L.punti, chiusa(L)), 0),
        area: ls.reduce((s, L) => s + (chiusa(L) ? area(L.punti) : 0), 0), aree: ls.filter(chiusa).length };
    }
    function righe(l, conCursore = false) {
      const L = st.linee[l];
      if (!L || !L.punti.length) return null;
      const P = L.punti, r = [], T = totale(), piu = T.n > 1;
      const n = contate().indexOf(L) + 1;
      let titolo;
      if (chiusa(L)) {
        titolo = "Area misurata";
        r.push(`Area: ${testoA(area(P))}`, `Perimetro: ${testoL(lunghezza(P, true))}`, `${P.length} vertici`);
      } else {
        titolo = "Distanza misurata";
        const tot = lunghezza(P, false);
        if (conCursore && st.cursore && st.attivo) {
          const ult = distanza(P[P.length - 1], st.cursore);
          r.push(`Fino al puntatore: ${testoL(tot + ult)}`, `Ultimo tratto: ${testoL(ult)}`);
          if (P.length > 1) r.push(`Fissata: ${testoL(tot)}`);
        } else r.push(`Lunghezza: ${testoL(tot)}`, `${P.length} ${P.length === 1 ? "vertice" : "vertici"}${P.length > 1 ? `, ${P.length - 1} ${P.length === 2 ? "tratto" : "tratti"}` : ""}`);
      }
      if (piu && n > 0) titolo += ` (${n} di ${T.n})`;
      if (piu) {
        r.push({ tot: `Totale di ${T.n} misure: ${testoL(T.lunghezza)}` });
        if (T.aree) r.push({ tot: `Totale ${T.aree === 1 ? "dell'area" : `di ${T.aree} aree`}: ${testoA(T.area)}` });
      }
      if (st.attivo && l === st.cur && !L.chiuso) {
        if (P.length > 2) r.push({ nota: "clic sul primo vertice: chiudi l'area" });
        r.push({ nota: "clic destro: interrompi la spezzata" });
      }
      if (st.fisso && st.fisso.l === l) r.push({ nota: "misura fissa: clic altrove o Esc per toglierla" });
      if (st.gomma && l === st.evid) r.push({ nota: "clic: cancella questa misura" });
      return { titolo, righe: r };
    }
    function mostra(c, px) {
      if (!c) { et.style.display = "none"; return; }
      et.innerHTML = "";
      et.appendChild(h("b", null, c.titolo));
      c.righe.forEach((x) => {
        if (typeof x === "string") et.appendChild(h("div", null, x));
        else if (x.tot) et.appendChild(h("div", "righello-totale", x.tot));
        else et.appendChild(h("div", "righello-nota", x.nota));
      });
      et.style.display = "block";
      const W = box.clientWidth, H = box.clientHeight, w = et.offsetWidth, hh = et.offsetHeight;
      let x = px[0] + 14, y = px[1] + 16;
      if (x + w > W - 4) x = px[0] - 14 - w;
      if (y + hh > H - 4) y = px[1] - 16 - hh;
      et.style.left = `${Math.max(4, Math.min(x, W - w - 4))}px`; et.style.top = `${Math.max(4, y)}px`;
    }
    function annuncia(l = st.cur >= 0 ? st.cur : st.linee.length - 1) {
      const c = righe(l, false), T = totale();
      stato.textContent = c ? `${c.titolo}: ${c.righe[0]}${T.n > 1 ? `; totale ${testoL(T.lunghezza)}` : ""}` : "";
    }
    function pulsanti() {
      const ci = st.linee.some((L) => L.punti.length);
      g0.disabled = !st.attivo || !ci;
      if (g0.disabled && st.gomma) gomma(false);
    }
    function aggiorna(px, l) { disegna(); pulsanti(); if (px) mostra(righe(l), px); annuncia(); }

    // ---------------------------------------------------------------- geometria sotto il puntatore
    const pixel = (e) => { const r = canvas().getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const sullaTela = (e) => !!(e.target && tela().contains(e.target));
    const proietta = (q) => { const p = m.project(q); return [p.x, p.y]; };
    const ll = (px) => { const p = m.unproject(px); return [p.lng, p.lat]; };
    function verticeVicino(px) {
      let k = null, d = VICINO;
      st.linee.forEach((L, l) => L.punti.forEach((p, i) => {
        const q = proietta(p), x = Math.hypot(q[0] - px[0], q[1] - px[1]);
        if (x <= d || (k && x === d && l === st.cur)) { d = x; k = { l, i }; }
      }));
      return k;
    }
    // la misura sotto il puntatore: prima i tratti (in tutte), poi l'interno delle aree chiuse
    function lineaSotto(px, interno = true) {
      let k = -1, d = SOPRA;
      st.linee.forEach((L, l) => {
        const P = L.punti.map(proietta);
        if (P.length === 1) { const x = Math.hypot(P[0][0] - px[0], P[0][1] - px[1]); if (x <= Math.min(d, VICINO)) { d = x; k = l; } return; }
        const giri = chiusa(L) ? [...P, P[0]] : P;
        for (let i = 1; i < giri.length; i++) { const x = distSegmento(px, giri[i - 1], giri[i]); if (x <= d) { d = x; k = l; } }
      });
      if (k >= 0 || !interno) return k;
      for (let l = st.linee.length - 1; l >= 0; l--) if (chiusa(st.linee[l]) && dentro(px, st.linee[l].punti.map(proietta))) return l;
      return -1;
    }

    // ---------------------------------------------------------------- azioni
    function nuovoVertice(px) {
      if (st.cur < 0 || !st.linee[st.cur]) { st.linee.push({ punti: [], chiuso: false }); st.cur = st.linee.length - 1; }
      st.linee[st.cur].punti.push(ll(px));
      st.cursore = ll(px);
      disegna(); pulsanti(); mostra(righe(st.cur, true), px); annuncia();
    }
    function chiudi(l, px) {
      st.linee[l].chiuso = true; st.cur = -1; st.cursore = null;
      aggiorna(px, l);
    }
    function interrompi() {
      const C = st.linee[st.cur];
      if (C && C.punti.length < 2) st.linee.splice(st.cur, 1);
      st.cur = -1; st.cursore = null; st.evid = -1;
      mostra(null); disegna(); pulsanti(); annuncia(st.linee.length - 1);
      if (st.attivo) stato.textContent = `${stato.textContent ? `${stato.textContent}. ` : ""}Spezzata interrotta: il prossimo clic ne comincia un'altra.`;
    }
    function cancella(l) {
      st.linee.splice(l, 1);
      if (st.cur === l) st.cur = -1; else if (st.cur > l) st.cur--;
      st.evid = -1; st.fisso = null;
      mostra(null); disegna(); pulsanti();
      stato.textContent = st.linee.length ? `Misura cancellata; ne restano ${st.linee.length}.` : "Misure cancellate.";
    }
    function fissa(l, px) { st.fisso = { l, px }; st.evid = l; disegna(); mostra(righe(l), px); annuncia(l); }
    function sfissa() { if (!st.fisso) return false; st.fisso = null; st.evid = -1; mostra(null); disegna(); return true; }
    // clic (o tocco) sulla mappa a righello acceso
    function azione(px, dito = false) {
      if (st.preso) {                                                     // col dito: posa il vertice preso
        const { l, i } = st.preso; st.linee[l].punti[i] = ll(px); st.preso = null; box.classList.remove("righello-preso");
        aggiorna(px, l); return;
      }
      if (st.gomma) { const l = lineaSotto(px); if (l >= 0) cancella(l); return; }
      const C = st.linee[st.cur];
      const v = verticeVicino(px);
      if (v && C && v.l === st.cur && v.i === 0 && !C.chiuso && C.punti.length > 2) { chiudi(st.cur, px); return; }   // primo vertice: area
      if (v && dito) {                                                    // col dito: un tocco prende il vertice
        st.preso = { ...v, originale: [...st.linee[v.l].punti[v.i]] }; st.cursore = null; box.classList.add("righello-preso"); sfissa();
        disegna(); mostra({ titolo: "Vertice preso", righe: ["tocca dove posarlo", "clic destro o Esc: annulla"] }, px);
        stato.textContent = "Vertice preso: tocca dove posarlo."; return;
      }
      if (st.fisso) sfissa();
      if (st.cur < 0) {                                                   // nessuna spezzata in corso: clic su un tratto = misura fissa
        const l = lineaSotto(px, false);
        if (l >= 0) { fissa(l, px); return; }
      }
      nuovoVertice(px);
    }
    function annullaSpostamento() {
      const t = st.trascina || st.preso;
      if (!t) return false;
      st.linee[t.l].punti[t.i] = t.originale;
      st.trascina = null; st.preso = null; box.classList.remove("righello-preso", "righello-trascina");
      mostra(null); disegna(); annuncia(); return true;
    }

    // ---------------------------------------------------------------- eventi
    // il trascinamento di un vertice parte dal mousedown sul pallino: l'evento non arriva a MapLibre (la mappa non si sposta)
    function giu(e) {
      st.saltaClic = false;                                               // (se il rilascio del trascinamento non ha dato un clic)
      if (!st.attivo || !sullaTela(e)) return;
      const px = pixel(e);
      if (e.button === 2) { st.giuDestro = px; return; }
      if (e.button !== 0) return;
      st.giu = px;
      if (st.gomma || st.preso) return;
      const v = verticeVicino(px);
      if (!v) return;
      e.stopPropagation(); e.preventDefault();
      st.trascina = { ...v, originale: [...st.linee[v.l].punti[v.i]], px0: px, mosso: false };
      document.addEventListener("mousemove", trascinaMuovi, true);
      document.addEventListener("mouseup", trascinaSu, true);
    }
    function trascinaMuovi(e) {
      const t = st.trascina;
      if (!t) return;
      e.preventDefault();
      const px = pixel(e);
      if (!t.mosso && Math.hypot(px[0] - t.px0[0], px[1] - t.px0[1]) <= MOSSO) return;
      if (!t.mosso) { t.mosso = true; box.classList.add("righello-trascina"); sfissa(); }
      st.linee[t.l].punti[t.i] = ll(px); st.evid = t.l;
      disegna(); mostra(righe(t.l), px);
    }
    function trascinaSu(e) {
      document.removeEventListener("mousemove", trascinaMuovi, true);
      document.removeEventListener("mouseup", trascinaSu, true);
      const t = st.trascina;
      if (!t) return;
      st.trascina = null; box.classList.remove("righello-trascina");
      const px = pixel(e);
      st.saltaClic = sullaTela(e);                                        // il clic che segue il rilascio non aggiunge vertici
      if (t.mosso) { st.linee[t.l].punti[t.i] = ll(px); st.evid = t.l; aggiorna(px, t.l); return; }
      // fermo sul vertice: è un clic su un vertice (il primo chiude l'area; gli altri non fanno nulla)
      const L = st.linee[t.l];
      if (t.l === st.cur && t.i === 0 && !L.chiuso && L.punti.length > 2) chiudi(t.l, px);
      else { disegna(); mostra(righe(t.l), px); }
    }
    function clic(e) {
      if (!st.attivo || !sullaTela(e)) { st.saltaClic = false; return; }
      e.stopPropagation(); e.preventDefault();
      if (st.saltaClic) { st.saltaClic = false; return; }
      const px = pixel(e);
      if (Date.now() - st.tocco < 600 && st.toccoPx && Math.hypot(st.toccoPx[0] - px[0], st.toccoPx[1] - px[1]) < 3 * MOSSO) return;   // già fatto dal tocco
      if (st.giu && Math.hypot(st.giu[0] - px[0], st.giu[1] - px[1]) > MOSSO) return;   // fine di uno spostamento della mappa
      st.giu = null;
      azione(px);
    }
    // tocchi: un tocco breve e fermo con un dito vale un clic (senza aspettare il clic simulato dal browser); spostamenti,
    // pizzichi e rotazioni della mappa restano a MapLibre
    function toccoGiu(e) {
      if (!st.attivo || !sullaTela(e)) return;
      st.toccoInizio = e.touches.length === 1 ? { px: pixel(e.touches[0]), t: Date.now() } : null;
    }
    function toccoSu(e) {
      const t0 = st.toccoInizio; st.toccoInizio = null;
      if (!st.attivo || !t0 || e.touches.length || e.changedTouches.length !== 1) return;
      const px = pixel(e.changedTouches[0]);
      if (Date.now() - t0.t > 600 || Math.hypot(px[0] - t0.px[0], px[1] - t0.px[1]) > 2 * MOSSO) return;
      e.preventDefault();                                                 // niente clic simulato verso la pagina
      st.tocco = Date.now(); st.toccoPx = px;
      azione(px, true);
    }
    function destro(e) {
      if (!st.attivo || !sullaTela(e)) return;
      e.preventDefault(); e.stopPropagation();
      const px = pixel(e);
      // dopo una rotazione col tasto destro (pagine 3D) le misure restano
      if (st.giuDestro && Math.hypot(st.giuDestro[0] - px[0], st.giuDestro[1] - px[1]) > MOSSO) { st.giuDestro = null; return; }
      st.giuDestro = null;
      if (annullaSpostamento()) return;
      if (st.gomma) { gomma(false); return; }
      sfissa();
      interrompi();
    }
    function ferma(e) { if (st.attivo && sullaTela(e)) { e.stopPropagation(); e.preventDefault(); } }
    function muovi(e) {
      if (st.trascina) return;
      if (!sullaTela(e)) { if (!st.fisso) mostra(null); return; }
      const px = pixel(e);
      if (st.attivo && st.preso) {                                        // vertice preso col dito: segue anche il mouse
        st.linee[st.preso.l].punti[st.preso.i] = ll(px); disegna(); mostra(righe(st.preso.l), px); return;
      }
      const v = st.attivo && !st.gomma ? verticeVicino(px) : null;
      const sopraTratto = lineaSotto(px, false);
      box.classList.toggle("righello-su-punto", !!v);
      box.classList.toggle("righello-su-linea", st.attivo && !v && sopraTratto >= 0 && (st.gomma || st.cur < 0));
      if (st.attivo && !st.gomma && st.cur >= 0 && st.linee[st.cur] && !v) {
        st.cursore = ll(px); if (st.evid !== -1) st.evid = -1; disegna(); mostra(righe(st.cur, true), px); return;
      }
      if (st.fisso) return;                                               // riquadretto fisso: resta dov'è
      const l = v ? v.l : lineaSotto(px);
      if (l !== st.evid) { st.evid = l; disegna(); }
      mostra(l >= 0 ? righe(l) : null, px);
    }
    const fuori = () => {
      if (!st.fisso) mostra(null);
      box.classList.remove("righello-su-punto", "righello-su-linea");
      let cambia = false;
      if (st.attivo && st.cursore && st.cur >= 0) { st.cursore = null; cambia = true; }
      if (!st.fisso && st.evid >= 0 && !st.trascina) { st.evid = -1; cambia = true; }
      if (cambia) disegna();
    };
    function tasto(e) {
      if (!st.attivo || e.key !== "Escape") return;
      const t = e.target && e.target.tagName;
      if (/^(INPUT|SELECT|TEXTAREA)$/.test(t || "")) return;
      if (annullaSpostamento()) return;
      if (st.gomma) { gomma(false); return; }
      if (sfissa()) return;
      spegni();
    }
    box.addEventListener("mousedown", giu, true);
    box.addEventListener("click", clic, true);
    box.addEventListener("contextmenu", destro, true);
    box.addEventListener("dblclick", ferma, true);
    box.addEventListener("touchstart", toccoGiu, { capture: true, passive: true });
    box.addEventListener("touchend", toccoSu, { capture: true, passive: false });
    box.addEventListener("mousemove", muovi);
    box.addEventListener("mouseleave", fuori);
    document.addEventListener("keydown", tasto);

    function gomma(si) {
      si = !!si && st.attivo && st.linee.length > 0;
      st.gomma = si; g0.setAttribute("aria-pressed", String(si)); box.classList.toggle("righello-gomma-attiva", si);
      if (si) { if (st.cur >= 0) interrompi(); sfissa(); stato.textContent = "Gomma accesa: clic su una misura per cancellarla."; }
      else { st.evid = -1; box.classList.remove("righello-su-linea"); mostra(null); disegna(); }
    }
    function azzera() {
      st.linee = []; st.cur = -1; st.cursore = null; st.preso = null; st.trascina = null; st.fisso = null; st.evid = -1;
      box.classList.remove("righello-preso", "righello-trascina"); mostra(null); disegna(); pulsanti(); annuncia();
    }
    function accendi() {
      st.attivo = true; b.setAttribute("aria-pressed", "true"); aiuto.hidden = false; box.classList.add("righello-attivo");
      // due tocchi veloci (due punti) non devono ingrandire la mappa: zoom col doppio clic/tocco sospeso finché è acceso
      st.zoomDoppio = m.doubleClickZoom.isEnabled(); m.doubleClickZoom.disable();
      disegna(); pulsanti(); stato.textContent = "Righello acceso: clic sulla mappa per i vertici.";
    }
    function spegni() {
      if (st.gomma) gomma(false);
      st.attivo = false; b.setAttribute("aria-pressed", "false"); aiuto.hidden = true;
      if (st.zoomDoppio) m.doubleClickZoom.enable();
      st.zoomDoppio = null;
      box.classList.remove("righello-attivo", "righello-su-punto", "righello-su-linea");
      azzera(); stato.textContent = "Righello spento.";
    }
    b.addEventListener("click", () => (st.attivo ? spegni() : accendi()));
    g0.addEventListener("click", () => gomma(!st.gomma));
    // doppio clic sulla gomma: i due clic l'hanno accesa e spenta, il doppio clic cancella tutte le misure
    g0.addEventListener("dblclick", (e) => {
      e.preventDefault();
      if (!st.attivo) return;
      gomma(false); azzera(); stato.textContent = "Tutte le misure cancellate.";
    });

    const api = {
      attivo: () => st.attivo, spegni, accendi, azzera, pulsante: b, gomma: g0, accendiGomma: gomma, gommaAttiva: () => st.gomma,
      // la misura in corso (o l'ultima), con tutte le misure e i totali
      misura: () => {
        const L = st.linee[st.cur] || st.linee[st.linee.length - 1] || { punti: [], chiuso: false };
        const T = totale();
        return { ...misuraLinea(L), linee: st.linee.map(misuraLinea), totale: { lunghezza: T.lunghezza, area: T.area, misure: T.n } };
      },
      // una sola misura (come prima dell'8/12): sostituisce tutte le altre
      punti: (pts, chiuso = false) => api.linee([{ punti: pts, chiuso }]),
      linee: (ls) => {
        st.linee = (ls || []).map((L) => { const p = (L.punti || []).map((q) => [+q[0], +q[1]]); return { punti: p, chiuso: !!L.chiuso && p.length > 2 }; })
          .filter((L) => L.punti.length);
        st.cur = -1; st.cursore = null; st.fisso = null; st.evid = -1; disegna(); pulsanti(); annuncia();
      },
    };
    m._eugenioRighello = api;
    return api;
  }

  window.EUGENIO_RIGHELLO = { aggiungi, distanza, lunghezza, area, testoL, testoA };
})();
