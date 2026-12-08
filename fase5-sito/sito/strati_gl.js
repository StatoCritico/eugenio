"use strict";
// Strati attivabili sopra le ortofoto in una mappa MapLibre (05/11/2026, seconda pubblicazione; Modelli 3D e Ortofoto):
//  - confini delle particelle catastali (Agenzia delle Entrate, WMS INSPIRE, CC BY 4.0) dal proxy del server, che
//    riproietta in web mercator e lascia solo linee e numeri (servizio/strati.py);
//  - contorni degli edifici: lo strato della regione al centro della mappa se c'è (DBTR dell'Emilia-Romagna, CC BY 4.0),
//    altrove le sagome di OpenStreetMap (ODbL 1.0) a tessere dello zoom 16.
// Elenco e licenze da GET /api/ortofoto/strati. Con un livello acceso la legenda e l'attribuzione sono sempre visibili
// sotto la mappa, e righe() le restituisce per la fascia dell'immagine scaricata (esporta_mappa.js).
//
//  const s = await EUGENIO_STRATI.aggiungi(mappa, { caselle, legenda, sotto: () => idStrato|undefined })
//  s.righe()  → testi di legenda e attribuzione dei livelli visibili;  s.stato  → { particelle, edifici, … }
(function () {
  const C = () => window.EUGENIO_CONFINI;
  function h(tag, cls, t) { const e = document.createElement(tag); if (cls) e.className = cls; if (t !== undefined) e.textContent = t; return e; }
  const vuota = () => ({ type: "FeatureCollection", features: [] });
  // (08/12/2026, richiesta di Paolo delle 13:29) particelle scelte con il «retino pieno» quando i confini delle particelle
  // sono accesi (altrimenti, con le linee gialle sopra l'ortofoto, risaltano poco): le pagine registrano i loro strati
  // di riempimento delle particelle scelte con EUGENIO_STRATI.riempi(mappa, id, base, pieno) e questo modulo ne cambia
  // l'opacità a ogni casella accesa o spenta.
  function applicaRiempimenti(m) {
    const si = !!m._eugenioParticelleAccese;
    for (const [id, [base, pieno]] of m._eugenioRiempi || []) if (m.getLayer(id)) m.setPaintProperty(id, "fill-opacity", si ? pieno : base);
  }
  function riempi(m, id, base, pieno = 0.5) {
    if (!m) return;
    (m._eugenioRiempi || (m._eugenioRiempi = new Map())).set(id, [base, pieno]);
    applicaRiempimenti(m);
  }
  const tessera = (lon, lat, z) => {
    const n = 2 ** z, x = Math.floor((lon + 180) / 360 * n);
    const y = Math.floor((1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * n);
    return [Math.max(0, Math.min(n - 1, x)), Math.max(0, Math.min(n - 1, y))];
  };

  async function aggiungi(m, opz = {}) {
    let elenco = [];
    try {
      const r = await fetch("/api/ortofoto/strati");
      if (r.ok && /json/.test(r.headers.get("Content-Type") || "")) elenco = (await r.json()).strati || [];
    } catch { /* server senza strati: le caselle restano spente */ }
    const st = { particelle: false, edifici: false, regione: null, edificiStrato: null, osm: new Map(), errori: 0, elenco };
    const particelle = elenco.find((s) => s.tema === "particelle");
    const edificiRegionali = elenco.filter((s) => s.tema === "edifici" && s.regioni.length);
    const osm = elenco.find((s) => s.tema === "edifici" && !s.regioni.length);
    const sotto = () => (opz.sotto ? opz.sotto() : undefined);

    // ---------------------------------------------------------------- caselle
    const box = opz.caselle;
    const casella = (id, testo, attiva) => {
      const l = h("label", "casella-strato"), i = h("input");
      i.type = "checkbox"; i.id = id; i.disabled = !attiva;
      l.append(i, ` ${testo}`);
      if (!attiva) l.append(h("span", "aiuto-breve", " (non disponibile su questo server)"));
      if (box) box.appendChild(l);
      return i;
    };
    const cP = casella("strato-particelle", "Confini delle particelle catastali", !!particelle);
    const cE = casella("strato-edifici", "Contorni degli edifici", !!(edificiRegionali.length || osm));
    // collegamento a questa simulazione (collegamento.js, 20/11/2026): le due caselle vanno nell'indirizzo
    cP.dataset.collegamento = "particelle"; cE.dataset.collegamento = "contorni";
    // (18/11/2026, segnalazione di Paolo su Edifici pubblici) accanto alla casella accesa, se la mappa è troppo lontana:
    // «si vede dallo zoom 16: avvicinati» (prima l'avviso c'era solo nella legenda sotto la mappa e non si notava)
    const avviso = (c) => { const s = h("span", "aiuto-breve avviso-zoom-strato"); s.hidden = true; c.parentNode.append(s); return s; };
    const aP = avviso(cP), aE = avviso(cE);
    function avvisiZoom() {
      const z = m.getZoom();
      const metti = (a, acceso, s) => {
        const lontano = acceso && s && z < s.zoom[0] - 0.5;
        a.hidden = !lontano;
        a.textContent = lontano ? ` – si vede dallo zoom ${s.zoom[0]}: avvicinati` : "";
      };
      metti(aP, st.particelle, particelle);
      metti(aE, st.edifici, st.edificiStrato || edificiRegionali[0] || osm);
    }

    // ---------------------------------------------------------------- particelle (immagini trasparenti)
    if (particelle) {
      m.addSource("strato-particelle", { type: "raster", tiles: [location.origin + particelle.tessere], tileSize: 256,
        minzoom: particelle.zoom[0], maxzoom: particelle.zoom[1], bounds: particelle.riquadro, attribution: particelle.citazione });
      m.addLayer({ id: "strato-particelle", type: "raster", source: "strato-particelle", minzoom: particelle.zoom[0] - 0.5,
        layout: { visibility: "none" } }, sotto());
    }
    // ---------------------------------------------------------------- edifici: regionale (immagini) o OSM (vettori)
    edificiRegionali.forEach((s) => {
      m.addSource(`strato-${s.id}`, { type: "raster", tiles: [location.origin + s.tessere], tileSize: 256, minzoom: s.zoom[0],
        maxzoom: s.zoom[1], bounds: s.riquadro, attribution: s.citazione });
      m.addLayer({ id: `strato-${s.id}`, type: "raster", source: `strato-${s.id}`, minzoom: s.zoom[0] - 0.5, layout: { visibility: "none" } }, sotto());
    });
    if (osm) {
      m.addSource("strato-osm", { type: "geojson", data: vuota(), attribution: osm.citazione });
      m.addLayer({ id: "strato-osm", type: "line", source: "strato-osm", minzoom: osm.zoom[0] - 0.5, layout: { visibility: "none" },
        paint: { "line-color": osm.colore, "line-width": ["interpolate", ["linear"], ["zoom"], 14, 0.6, 16, 1, 20, 2.2] } }, sotto());
    }

    function vedi(id, si) { if (m.getLayer(id)) m.setLayoutProperty(id, "visibility", si ? "visible" : "none"); }
    async function scegliEdifici() {
      const c = m.getCenter();
      const cod = C() ? await C().regioneNelPunto(c.lng, c.lat) : null;
      st.regione = cod;
      const reg = edificiRegionali.find((s) => cod && s.regioni.includes(cod)) || null;
      st.edificiStrato = reg || osm || null;
      edificiRegionali.forEach((s) => vedi(`strato-${s.id}`, st.edifici && reg === s));
      vedi("strato-osm", st.edifici && !reg && !!osm);
      if (st.edifici && !reg && osm) await caricaOsm();
      legenda();
    }
    async function caricaOsm() {
      // (07/12/2026, Paolo: «devono vedersi almeno in uno zoom così», ~14) da lontano tessere dello zoom 14 (una
      // interrogazione a Overpass per 16 tessere del 16), da vicino quelle del 16 come prima
      const zv = m.getZoom(), lontano = Math.min(...osm.zoom), vicino = Math.max(...osm.zoom);
      if (zv < lontano - 0.5) return;
      const zt = zv < 15.5 ? lontano : vicino;
      const b = m.getBounds(), [x0, y0] = tessera(b.getWest(), b.getNorth(), zt), [x1, y1] = tessera(b.getEast(), b.getSouth(), zt);
      const chiavi = [];
      for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) chiavi.push(`${zt}/${x}/${y}`);
      if (chiavi.length > 16) return;                       // vista troppo larga: si aspetta di avvicinarsi
      const nuove = chiavi.filter((k) => !st.osm.has(k));
      await Promise.all(nuove.map(async (k) => {
        try {
          const r = await fetch(location.origin + osm.tessere.replace("{z}/{x}/{y}", k));
          // (09/11/2026) solo le risposte buone si ricordano: dopo un 429 o un errore la tessera si richiede più tardi (prima
          // restava vuota fino al ricaricamento della pagina)
          if (r.ok) st.osm.set(k, (await r.json()).features || []); else st.errori++;
        } catch { st.errori++; }
      }));
      if (st.osm.size > 200) [...st.osm.keys()].slice(0, st.osm.size - 200).forEach((k) => st.osm.delete(k));
      const src = m.getSource("strato-osm");
      // si disegnano solo le tessere dello zoom in uso (quelle del 14 e del 16 si sovrappongono)
      if (src) src.setData({ type: "FeatureCollection", features: [...st.osm].filter(([k]) => k.startsWith(`${zt}/`)).flatMap(([, f]) => f) });
    }

    // ---------------------------------------------------------------- legenda e attribuzioni (sempre visibili se acceso)
    const leg = opz.legenda;
    function voce(s, nome) {
      const p = h("p", "voce-strato");
      const seg = h("i", "segno-strato"); seg.style.borderColor = s.colore; seg.setAttribute("aria-hidden", "true");
      p.append(seg, `${nome}: ${s.legenda || s.nome}. Fonte: ${s.citazione} – licenza `);
      const a = h("a", null, s.licenza); a.href = s.scheda; p.append(a, ".");
      if (m.getZoom() < s.zoom[0] - 0.5) p.append(` Si vede dallo zoom ${s.zoom[0]}: avvicinati.`);
      if (s.nota) p.append(` ${s.nota}`);
      return p;
    }
    function legenda() {
      if (!leg) { avvisiZoom(); return; }
      leg.innerHTML = "";
      if (st.particelle && particelle) leg.appendChild(voce(particelle, "Particelle catastali"));
      if (st.edifici && st.edificiStrato) {
        const p = voce(st.edificiStrato, "Contorni degli edifici");
        if (st.edificiStrato === osm && st.errori && !st.osm.size) p.append(" Le sagome di OpenStreetMap non sono arrivate: riprova più tardi.");
        leg.appendChild(p);
      }
      leg.hidden = !leg.childNodes.length;
      avvisiZoom();
    }

    cP.addEventListener("change", () => {
      st.particelle = cP.checked; vedi("strato-particelle", cP.checked); legenda();
      m._eugenioParticelleAccese = cP.checked; applicaRiempimenti(m);
    });
    cE.addEventListener("change", () => { st.edifici = cE.checked; scegliEdifici(); });
    m.on("moveend", () => { if (st.edifici) scegliEdifici(); else legenda(); });
    // fine della pausa dopo un limite orario (protezione.js): si richiedono le tessere OSM mancanti
    document.addEventListener("eugenio:limite", (ev) => { if (ev.detail && !ev.detail.fermo && st.edifici) scegliEdifici(); });

    function righe() {
      const out = [], z = m.getZoom();
      if (st.particelle && particelle && z >= particelle.zoom[0] - 0.5)
        out.push(`Particelle catastali (${particelle.legenda || "linee"}): ${particelle.citazione} (${particelle.scheda}).`);
      const s = st.edificiStrato;
      if (st.edifici && s && z >= s.zoom[0] - 0.5) out.push(`Contorni degli edifici (${s.legenda || "linee"}): ${s.citazione} (${s.scheda}).`);
      return out;
    }
    function alza() {   // dopo l'aggiunta di un'ortofoto: gli strati restano sopra la foto
      ["strato-particelle", ...edificiRegionali.map((s) => `strato-${s.id}`), "strato-osm"].forEach((id) => {
        if (m.getLayer(id)) m.moveLayer(id, sotto());
      });
    }
    function accendi(tema, si) {   // per le prove e per gli altri script
      const c = tema === "particelle" ? cP : cE;
      if (c.disabled) return false;
      c.checked = si; c.dispatchEvent(new Event("change", { bubbles: true }));
      return true;
    }
    legenda();
    m._eugenioParticelleAccese = cP.checked; applicaRiempimenti(m);
    return { stato: st, righe, alza, accendi, legenda };
  }

  window.EUGENIO_STRATI = { aggiungi, riempi };
})();
