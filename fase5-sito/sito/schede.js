"use strict";
// Schede che dividono una pagina (26/12/2026, prima usata in «Calcolo FV in autoconsumo»). Stile .schede di stile.css.
//   <div class="schede" role="tablist" aria-label="…" id="schede">
//     <button type="button" role="tab" data-scheda="luogo" aria-controls="pannello-luogo">Luogo e meteo</button> …
//   </div>
//   <section role="tabpanel" id="pannello-luogo"> … </section>
//   const s = EUGENIO_SCHEDE.crea(document.getElementById("schede"), { suCambio: (nome) => … });
//   s.scegli("risultati")   s.scelta   (la prima scheda è quella predefinita)
// Tastiera come nelle altre schede ARIA: ← → tra le schede (girano), Inizio e Fine; una sola è raggiungibile con Tab. La scheda va
// nell'indirizzo come ?scheda= (con collegamento.js) e in stampa si vedono tutte (schede.js aggiunge la regola).
(function () {
  function crea(lista, { suCambio = null, parametro = "scheda" } = {}) {
    const schede = [...lista.querySelectorAll('[role="tab"]')], nomi = schede.map((b) => b.dataset.scheda);
    const pannello = (b) => document.getElementById(b.getAttribute("aria-controls"));
    const st = { scelta: null };
    schede.forEach((b) => {
      if (!b.id) b.id = `scheda-${b.dataset.scheda}`;
      const p = pannello(b);
      p.setAttribute("aria-labelledby", b.id); p.dataset.pannelloScheda = "";
    });
    function scegli(nome, { fuoco = false } = {}) {
      const i = nomi.indexOf(nome);
      if (i < 0) return false;
      const cambia = st.scelta !== nome, prima = st.scelta ? lista.getBoundingClientRect().top : null;
      st.scelta = nome;
      schede.forEach((b, k) => { b.setAttribute("aria-selected", String(k === i)); b.tabIndex = k === i ? 0 : -1; pannello(b).hidden = k !== i; });
      if (fuoco) schede[i].focus();
      if (cambia) { if (suCambio) suCambio(nome);
        // se sopra le schede cambia qualcosa (telefono: una colonna sola) le schede restano dove le ha toccate il dito
        if (prima !== null) { const d = lista.getBoundingClientRect().top - prima; if (Math.abs(d) > 1) window.scrollBy(0, d); }
        if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.aggiorna(); }
      return true;
    }
    lista.addEventListener("click", (e) => { const b = e.target.closest('[role="tab"]'); if (b) scegli(b.dataset.scheda); });
    lista.addEventListener("keydown", (e) => {
      const i = nomi.indexOf(st.scelta), n = nomi.length, v = { ArrowRight: (i + 1) % n, ArrowLeft: (i + n - 1) % n, Home: 0, End: n - 1 }[e.key];
      if (v === undefined || e.ctrlKey || e.altKey || e.metaKey) return;
      e.preventDefault(); scegli(nomi[v], { fuoco: true });
    });
    if (!document.getElementById("stile-schede-stampa")) {
      const s = document.createElement("style"); s.id = "stile-schede-stampa";
      s.textContent = "@media print { [data-pannello-scheda][hidden] { display: block !important; } .schede { display: none; } }";
      document.head.appendChild(s);
    }
    scegli(nomi.includes(new URLSearchParams(location.search).get(parametro)) ? new URLSearchParams(location.search).get(parametro) : nomi[0]);
    if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({ chiavi: [parametro], principali: [parametro],
      leggi: () => ({ [parametro]: st.scelta === nomi[0] ? null : st.scelta }), applica: async (p) => { scegli(p.get(parametro)); } });
    return { scegli, get scelta() { return st.scelta; }, nomi };
  }
  window.EUGENIO_SCHEDE = { crea };
})();
