# Aggiornamento del 19/12/2026 – Opportunità idroelettriche: tabella compatta, schede per potenza, punteggio rifatto

Richiesta di Paolo del 19/12 alle 10:24, dopo la prova su Bardi: in Rinnovabili › Opportunità idroelettriche la tabella
delle alternative veniva con una riga e poi un blocco vuoto, perché tutto il testo stava nell'ultima colonna dei motivi; e
per scegliere un'alternativa e arrivare ad «Approfondisci» bisognava scorrere fino in fondo senza saperlo.

Alle 10:34 Paolo ha aggiunto: schede per gli impianti sopra e sotto i 50 kW, verifiche e correzione della formula del
punteggio, tutto nella #69.

Cosa cambia (sito e motore della fase 19; nessun passo a mano sul server oltre all'aggiornamento: gli archivi restano):

- **schede per potenza** sopra la tabella: «≥ 50 kW» (predefinita), «< 50 kW» e, se ce ne sono, «potenza non stimata»;
  la soglia è la potenza minima dell'analisi; numeri dei tipi, mappa e CSV seguono la scheda; nel collegamento `pot=`;
- colonna **Motivi** con i soli codici H1–H11 dei controlli non «ok», colorati per esito, legenda sotto la tabella;
  **clic** su una riga = motivi per esteso; **doppio clic** (o Invio) = scelta; nel dettaglio «Scegli e apri la scheda»;
- scelta un'alternativa, **riquadro in basso a destra** «Vai alla scheda ↓» (si chiude da solo dopo 10 s);
- **punteggio rifatto**: prima toglieva 15 punti per ogni «condiziona» e a Bardi H3 (copertura < 70 %), H5 e H7, che
  condizionano quasi ogni derivazione, portavano a 0 quasi tutte. Ora: potenza fino a 50 punti (scala logaritmica da
  50 kW a 5 MW), ore equivalenti fino a 20, facilità autorizzativa fino a 30 (3 per ogni «condiziona», 1 per «da
  verificare», 0,5 per «dato non disponibile», su un massimo di 33); 0 se un controllo esclude. Con i valori di Bardi:
  B sul Ceno 951 kW → 67, 485 kW con Natura 2000 → 58, salto A da 87 kW → 39;
- **portata nei rii di testata** (Rio Rosta senza portata a Bardi): l'archivio EFAS ha solo celle con almeno 10 km² a
  monte; se entro 3 km non ce n'è nessuna e RiverATLAS manca, si prende la cella più simile fino a 10 km, scalata per
  area, con l'avviso «aggancio incerto, da verificare»;
- nel componente comune delle tabelle (`tabella_ordinabile.js`) le opzioni `dettaglio`, `suDoppioClic`, `chiave`: le
  altre pagine (Edifici pubblici) non cambiano.

Pull request: **#69** – https://github.com/StatoCritico/eugenio/pull/69 · release **`v2026.12.19`** · sito **`?v=20261219a`**.
Prove: fase 19 85; fase 4 557 (11 saltate); fase 5 69 + 1 saltata; nel browser Opportunità idroelettriche, menu, pagina
iniziale ed Edifici pubblici 21.

## Passi

1. **[Browser]** Apri https://github.com/StatoCritico/eugenio/pull/69 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Apri il collegamento già compilato della release e premi **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.19&target=main&title=v2026.12.19+%E2%80%93+Opportunit%C3%A0+idroelettriche%3A+tabella+compatta%2C+schede+per+potenza%2C+punteggio+rifatto&body=Opportunit%C3%A0+idroelettriche%3A+tabella+pi%C3%B9+compatta%2C+schede+per+potenza%2C+punteggio+rifatto%0A%0AMigliorato%0A-+Rinnovabili+%E2%80%BA+Opportunit%C3%A0+idroelettriche%3A+le+alternative+stanno+in+due+schede%2C+sopra+e+sotto+la+potenza+minima+dell%27analisi+%2850+kW+per+difetto%29%2C+pi%C3%B9+una+per+quelle+senza+stima+della+potenza.%0A-+Il+punteggio+che+ordina+le+alternative+distingue+davvero%3A+potenza%2C+ore+equivalenti+e+facilit%C3%A0+autorizzativa%3B+prima+quasi+tutte+valevano+0.%0A-+Nei+rii+di+testata+lontani+dalle+celle+del+modello+EFAS+la+portata+%C3%A8+stimata+dalla+cella+pi%C3%B9+vicina+entro+10+km%2C+segnata+come+incerta.%0A-+Nella+tabella+delle+alternative+i+motivi+sono+codici+H1%E2%80%93H11+colorati+per+esito%3B+un+clic+su+una+riga+mostra+i+motivi+per+esteso%2C+un+doppio+clic+%28o+Invio%29+sceglie+l%27alternativa.%0A-+Scelta+un%27alternativa%2C+un+riquadro+in+basso+offre+di+scendere+alla+sua+scheda%2C+dove+ci+sono+i+dettagli+e+il+pulsante+%C2%ABApprofondisci%C2%BB.%0A%0ASito+%3Fv%3D20261219a+%E2%80%93+pull+request+%2369.
3. **[Server]** Aggiornamento:
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Aggiornamento da v2026.12.18d a v2026.12.19`, `Release v2026.12.19 installata`, `Sito aggiornato a ?v=20261219a`.
4. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/idro.html → **Bardi** → **Analizza**. Deve comparire:
   - sopra la tabella le schede **«≥ 50 kW (…)»** e **«< 50 kW (…)»** (e «potenza non stimata» solo se ce ne sono); i
     salti A piccoli dei rii (es. sul T. Porcellana, sul T. Dorbora) stanno in «< 50 kW»;
   - la colonna **Punteggio** con valori diversi (le B sul Ceno intorno a 60–70), non più quasi tutti 0;
   - le alternative sul **R. Rosta** con la Q media e, nel dettaglio di H2 o nella scheda, l'avviso «aggancio incerto»;
   - nella colonna «Motivi» i codici colorati; un clic su una riga apre i motivi; un doppio clic mostra «Vai alla
     scheda ↓» in basso a destra, che porta alla scheda con **Approfondisci**.
   Se il Rio Rosta è ancora senza portata, mandami l'uscita di questo comando (sola lettura, ~1 minuto):
   ```bash
   cd ~/energia/fase4-server && docker compose exec -T api python - <<'FINE' 2>&1 | tail -30
   import traceback
   from shapely.geometry import box, mapping
   from servizio import idro as S
   from idro import scouting as IS, portate as P
   out = IS.analizza(mapping(box(9.62, 44.55, 9.86, 44.72)), {"tipo_area": "comune", "regione": "Emilia-Romagna"}, S.archivi(), dati_fv=S.dati_fv())
   alts = out["alternative"]; senza = [a for a in alts if a.get("q_media") is None]
   print("alternative", len(alts), "senza portata", len(senza))
   for a in senza[:6]:
       print(a["id"], a.get("fiume"), "area", a.get("area_km2"), "presa", a.get("presa"))
       try:
           q = P.q_nodo(a["presa"][0], a["presa"][1], float(a.get("area_km2") or 0), S.archivi())
           print("   q_nodo:", None if q is None else (round(q["q_media"], 3), q["avvisi"][-1:]))
       except Exception:
           traceback.print_exc(limit=3)
   FINE
   ```
5. **[PC] Clone allineato**: in `C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio`
   ```powershell
   git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.
