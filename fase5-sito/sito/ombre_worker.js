"use strict";
// Web Worker delle ombre (fase 10): profilo d'orizzonte di ogni punto di campionamento delle aree FV e delle parti
// esposte delle facciate (72 direzioni, ostacoli entro 250 m), così l'ombra di ogni ora è solo una consultazione.
// Messaggio: { id, punti: [[x, y, z]], ostacoli: [{ ring, cima }], direzioni, lontano? } in metri locali; `lontano` è
// l'orizzonte del terreno (Copernicus DEM, dal server), unito con il massimo direzione per direzione (Fase B).
// (26/12/2026) Gli ostacoli possono avere le falde vere ({ ring, buchi, gronda, falde }, sole_calcoli.js): così un edificio non
// fa ombra al proprio tetto.
// Risposta: { id, orizzonti: [Array(72)] }.
importScripts("fv_motore.js?v=20261231a", "edifici_calcoli.js?v=20261231a", "sole_calcoli.js?v=20261231a");
self.onmessage = (e) => {
  const { id, punti, ostacoli, direzioni, lontano } = e.data;
  const E = self.EUGENIO_EDIFICI, S = self.EUGENIO_SOLE;
  const orizzonti = punti.map((p) => Array.from(E.uniscio(S.orizzonte(p, ostacoli, direzioni || 72, 250), lontano)));
  self.postMessage({ id, orizzonti });
};
