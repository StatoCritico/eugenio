"use strict";
// Scelta di un comune scrivendo (25/12/2026): campo libero con autocompletamento su tutti i comuni d'Italia, qualunque
// regione sia sulla mappa. Finché non si sceglie una proposta (clic, tocco o Invio) nella pagina non cambia niente:
// uscendo dal campo o con Esc torna il comune di prima.
//
//   const campo = EUGENIO_SCELTA_COMUNE.attacca(input, { suScelta: (c) => … });   // c = { istat, nome, prov, regione }
//   campo.mostra(istat | null)        comune scelto altrove (mappa, collegamento): solo il testo, senza chiamare suScelta
//   attacca(input, { suScelta, nota: (c) => "già scelto" })                     // riga in più nella proposta
//   await EUGENIO_SCELTA_COMUNE.trova(istat)        await …conNome("Cesena", …)     // comuni con uno di quei nomi
//   const mappe = EUGENIO_SCELTA_COMUNE.mappe(async (regione, ancora) => { … })     // disegna la mappa di una regione
//   await mappe.vai(regione)                        regione cambiata dalla piccola mappa
//   if (await mappe.apri(c.regione)) scegli(c.istat)   comune scelto: cambia mappa solo se serve; false = intanto altra regione
// input.dataset.istat è il comune scelto.
// L'elenco è dati/mappa/comuni.json (costruisci_mappa.py), letto alla prima richiesta. Combobox ARIA, stile .combo-comune.
(function () {
  const PROPOSTE = 30;
  const pulisci = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const testo = (c) => (c ? `${c.nome} (${c.prov})` : "");
  let promessa = null;

  function elenco() {
    if (!promessa) promessa = fetch("dati/mappa/comuni.json").then((r) => {
      if (!r.ok) throw new Error(`elenco dei comuni non disponibile (${r.status})`);
      return r.json();
    }).then((d) => {
      const tutti = [], per = new Map();
      for (const [regione, comuni] of Object.entries(d.comuni)) for (const [istat, nome, prov, capoluogo] of comuni) {
        const parole = pulisci(nome).split(" ");
        const c = { istat, nome, prov, regione, nomeRegione: d.regioni[regione] || "" };
        tutti.push({ c, parole, code: parole.map((_, i) => parole.slice(i).join("")), sigla: prov.toLowerCase(), capoluogo: capoluogo || 0 });
        per.set(istat, c);
      }
      return { tutti, per };
    }).catch((e) => { promessa = null; throw e; });              // si riprova alla richiesta dopo
    return promessa;
  }
  async function trova(istat) { return (await elenco()).per.get(istat) || null; }
  async function conNome(...testi) {
    const nomi = new Set(testi.map(pulisci).filter(Boolean));
    return (await elenco()).tutti.filter((x) => nomi.has(x.parole.join(" "))).map((x) => x.c);
  }

  // Mappa della regione, cambiata senza ricaricare la pagina. disegna(regione, ancora) legge il file e, se ancora() è vero (nel
  // frattempo non è stata chiesta un'altra regione), sostituisce la mappa; se fallisce resta quella di prima.
  function mappe(disegna) {
    let giro = 0, chiesta = null, vista = null, corso = null;
    function vai(regione) {
      const mio = ++giro;
      chiesta = regione;
      corso = Promise.resolve(disegna(regione, () => mio === giro)).then(() => { if (mio === giro) vista = regione; }, (e) => {
        if (mio === giro) { chiesta = vista; corso = vista ? Promise.resolve() : null; }
        throw e;
      });
      return corso;
    }
    async function apri(regione) {
      const E = window.EUGENIO, prima = E.regione;
      if (corso && regione === chiesta) { const mio = giro; await corso; return mio === giro; }
      E.seleziona(regione);
      const p = vai(regione), mio = giro;
      try { await p; } catch (e) {
        if (mio !== giro) return false;
        E.seleziona(vista || prima);
        throw e;
      }
      return mio === giro;
    }
    return { vai, apri };
  }

  // 0 nome uguale, 1 comincia così, 2 una parola comincia così, 3 tutte le parole scritte («reggio em», «rimini rn»), 4 dentro
  function punti(x, q, parole) {
    if (x.code[0] === q) return 0;
    if (x.code[0].startsWith(q)) return 1;
    if (x.code.some((k) => k.startsWith(q))) return 2;
    if (parole.length > 1 && parole.every((p) => x.sigla === p || x.parole.some((w) => w.startsWith(p)))) return 3;
    return q.length > 2 && x.code[0].includes(q) ? 4 : 9;
  }
  function cerca(tutti, scritto) {
    const parole = pulisci(scritto).split(" ").filter(Boolean), q = parole.join("");
    if (!q) return [];
    return tutti.map((x) => [punti(x, q, parole), x]).filter((x) => x[0] < 9)
      .sort((a, b) => a[0] - b[0] || b[1].capoluogo - a[1].capoluogo || a[1].c.nome.localeCompare(b[1].c.nome, "it")
        || a[1].c.istat.localeCompare(b[1].c.istat)).slice(0, PROPOSTE).map((x) => x[1].c);
  }

  function attacca(campo, { suScelta, nota: notaDi }) {
    const lista = document.createElement("ul"), id = `${campo.id}-proposte`;
    lista.id = id; lista.className = "proposte-comuni"; lista.hidden = true;
    lista.setAttribute("role", "listbox"); lista.setAttribute("aria-label", "Comuni trovati");
    campo.after(lista);
    for (const [k, v] of Object.entries({ role: "combobox", "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": id,
      autocomplete: "off", spellcheck: "false" })) campo.setAttribute(k, v);
    let scelto = null, proposte = [], attiva = -1, giro = 0, detto = 0;

    function chiudi() {
      giro++; proposte = []; attiva = -1;
      lista.hidden = true; campo.setAttribute("aria-expanded", "false"); campo.removeAttribute("aria-activedescendant");
    }
    function evidenzia(k) {
      if (!proposte.length) return;
      attiva = (k + proposte.length) % proposte.length;
      [...lista.children].forEach((v, j) => v.setAttribute("aria-selected", String(j === attiva)));
      campo.setAttribute("aria-activedescendant", lista.children[attiva].id);
      lista.children[attiva].scrollIntoView({ block: "nearest" });
    }
    function nota(t) {
      const li = document.createElement("li");
      li.className = "nessuna"; li.textContent = t; li.setAttribute("role", "option"); li.setAttribute("aria-disabled", "true");
      lista.replaceChildren(li);
    }
    async function apri() {
      const mio = ++giro, t = campo.value;
      if (!pulisci(t)) return chiudi();
      let trovati = [], errore = "";
      try { trovati = cerca((await elenco()).tutti, t); } catch (e) { errore = "Elenco dei comuni non disponibile: riprova o usa la mappa."; }
      if (mio !== giro) return;                                       // nel frattempo si è scritto altro o si è usciti
      proposte = trovati; attiva = -1; campo.removeAttribute("aria-activedescendant");
      if (trovati.length) lista.replaceChildren(...trovati.map((c, k) => {
        const li = document.createElement("li"), r = document.createElement("span");
        li.id = `${id}-${k}`; li.setAttribute("role", "option"); li.setAttribute("aria-selected", "false");
        r.className = "aiuto-breve"; r.textContent = ` ${c.nomeRegione}${notaDi && notaDi(c) ? ` – ${notaDi(c)}` : ""}`;
        li.append(testo(c), r);
        li.addEventListener("click", () => scegli(c));
        return li;
      }));
      else nota(errore || "Nessun comune con questo nome.");
      lista.hidden = false; campo.setAttribute("aria-expanded", "true");
      evidenzia(0);                                                   // Invio prende la prima, che si vede evidenziata
    }
    function scegli(c) {
      chiudi();
      scelto = c; campo.value = testo(c);
      suScelta(c);
    }
    const ripristina = () => { chiudi(); campo.value = testo(scelto); };

    lista.addEventListener("mousedown", (e) => e.preventDefault());   // toccando la lista il campo non perde il fuoco
    campo.addEventListener("focus", () => { campo.select(); elenco().catch(() => {}); });
    campo.addEventListener("input", apri);
    campo.addEventListener("blur", ripristina);
    campo.addEventListener("keydown", (e) => {
      if (e.isComposing) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (lista.hidden) apri(); else evidenzia(attiva + (e.key === "ArrowDown" ? 1 : -1));
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (!lista.hidden && proposte[attiva]) scegli(proposte[attiva]);
      } else if (e.key === "Escape") { ripristina(); campo.select(); }
    });
    return {
      async mostra(istat) {
        const mio = ++detto, c = istat ? await trova(istat).catch(() => null) : null;
        if (mio !== detto) return;
        scelto = c;
        if (c) campo.dataset.istat = c.istat; else delete campo.dataset.istat;
        if (document.activeElement !== campo || lista.hidden) campo.value = testo(c);
      },
    };
  }

  window.EUGENIO_SCELTA_COMUNE = { attacca, trova, conNome, mappe, cerca: async (t) => cerca((await elenco()).tutti, t) };
})();
