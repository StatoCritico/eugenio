"use strict";
// Superficie in pianta di un edificio (26/12/2026): area dell'unione delle sagome dei suoi corpi, senza contare due volte dove
// un corpo sta sopra l'altro, con i cortili esclusi. Senza DOM: usata da edificio3d.js, fv_dlgs199.js e dalle prove con Node.
//   EUGENIO_IMPRONTA.superficie([{ ring: [[x, y], …], buchi: [[[x, y], …], …] }, …], { aggetto: 0 }) → m²
//   coordinate locali in metri; aggetto = sporto della copertura in metri: la sagoma si allarga in fuori e i cortili si stringono
// Serve lib/clipper-lib/clipper.js (Clipper, Boost Software License), caricato prima.
(function (radice) {
  const SCALA = 1000;                                  // Clipper lavora con interi: millimetri
  const libreria = () => radice.ClipperLib || (typeof module !== "undefined" && module.exports ? require("./lib/clipper-lib/clipper.js") : null);
  function superficie(corpi, { aggetto = 0 } = {}) {
    const C = libreria();
    if (!C) throw new Error("libreria delle sagome non caricata");
    // esterni in un verso, fori nell'altro: con il riempimento «non zero» la somma dei giri è il numero di corpi che coprono il punto
    const percorso = (anello, verso) => {
      const p = anello.map(([x, y]) => ({ X: Math.round(x * SCALA), Y: Math.round(y * SCALA) }));
      if ((C.Clipper.Area(p) > 0) !== verso) p.reverse();
      return p;
    };
    const percorsi = corpi.flatMap((c) => [percorso(c.ring, true), ...(c.buchi || []).map((b) => percorso(b, false))]).filter((p) => p.length >= 3);
    const taglio = new C.Clipper();
    let unione = new C.Paths();
    taglio.AddPaths(percorsi, C.PolyType.ptSubject, true);
    taglio.Execute(C.ClipType.ctUnion, unione, C.PolyFillType.pftNonZero, C.PolyFillType.pftNonZero);
    if (aggetto > 0) {
      const largo = new C.ClipperOffset(2, 0.01 * SCALA), fuori = new C.Paths();
      largo.AddPaths(unione, C.JoinType.jtMiter, C.EndType.etClosedPolygon);
      largo.Execute(fuori, aggetto * SCALA);
      unione = fuori;
    }
    return Math.max(0, unione.reduce((s, p) => s + C.Clipper.Area(p), 0)) / SCALA ** 2;     // i fori hanno area negativa
  }
  radice.EUGENIO_IMPRONTA = { superficie };
  if (typeof module !== "undefined" && module.exports) module.exports = radice.EUGENIO_IMPRONTA;
})(typeof self !== "undefined" ? self : globalThis);
