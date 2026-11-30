# Fase 18 – Valutazione dei vincoli per il fotovoltaico a terra

Contratto comune tra gli agenti: `CONTRATTO.md`. Le sezioni di questo README le scrive ciascun agente per la sua parte.

## Aree idonee

Stato al 30/11/2026 (agente C, ramo `claude/fv18-c-idonee`): motore delle regole, regole nazionali e regionali, strati
delle infrastrutture da OpenStreetMap e prove pronti; archivi da costruire sul server. Quadro normativo completo, con i
link interi e la data di verifica: `ricerche/C_aree_idonee_normativa.md`.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/idonee.py` | `classifica(esiti, ctx)` (§ 6 del contratto): regime, classe, criteri, procedura probabile, vincolo agricolo, note e fonti |
| `fv_vincoli/regole_idonee.toml` | regole: nazionali (art. 11-bis D.Lgs. 190/2024, art. 7, fasce di rispetto) e regionali (Emilia-Romagna, Piemonte, Lombardia, Sicilia, Liguria, Puglia, Sardegna, Toscana, Veneto, Lazio, Campania, Basilicata, Calabria), ognuna con articolo, testo, condizione, affidabilità, stato, fonte e data di verifica |
| `fv_vincoli/strati_infrastrutture.py` | strati `autostrade`, `strade_principali`, `ferrovie`, `zone_industriali`, `stabilimenti`, `aeroporti`, `discariche`, `servizio_idrico`, `stazioni_elettriche` da OpenStreetMap; `valuta()` con le `fasce` |
| `fv_vincoli/registro.toml` | i nove strati sopra (gruppo `idonee`, effetto `idonea` o `informa`, licenza ODbL 1.0) |
| `tests/test_idonee.py` | 18 prove con esiti e campioni OSM **sintetici** (`tests/campioni/`), senza rete |

### Il quadro in breve (30/11/2026)

- L'art. 20 del D.Lgs. 199/2021 è abrogato dal 22/11/2025: le aree idonee sono nell'**art. 11-bis del D.Lgs. 190/2024**
  (DL 175/2025, L. 4/2026; c. 4 modificato dalla L. 202/2026 dal 10/11/2026). Per il FV: tra l'altro siti FS e
  autostradali, sedimi aeroportuali, cave cessate, discariche chiuse, bonifiche, stabilimenti con le aree agricole entro
  350 m, **aree entro 300 m dalla rete autostradale**, aree a destinazione industriale/commerciale.
- **Zone agricole** (art. 11-bis c. 2, ex art. 5 DL 63/2024, legittimo per Corte cost. 127 e 156/2026): FV con moduli a
  terra solo nelle lett. a, c, d, e, f, l n. 1 e 2; non vale per le **CER** e per il PNRR; l'**agrivoltaico** con moduli
  elevati è sempre ammesso (asseverazione: ≥ 80 % della produzione lorda vendibile).
- Corte cost. 197/2026 (12/11/2026): illegittimo l'art. 11-quinquies (UNESCO) e in parte il potere sostitutivo; il resto
  dell'art. 11-bis è legittimo. DM aree idonee 21/06/2024: superato.
- Regimi: attività libera (FV a terra < 5 MW in zone produttive, discariche, cave; agrivoltaico < 5 MW), PAS (fino a 1 MW;
  < 12 MW in area idonea), AU (da 1 MW). Allegati A e B senza VIA (art. 13), resta la VINCA.
- CER: incentivi per impianti ≤ 1 MW sotto la stessa cabina primaria, fino al 31/12/2027 (DM 414/2023); il limite di 1 MW
  non vale per la deroga agricola.

### Come classifica (prudenza)

- `classe`:
  - **idonea** solo se una regola di affidabilità «alta» e vigente è piena (terreno **interamente** nell'area, come chiede
    l'art. 11-quater c. 3) e non ci sono aree non idonee, verifiche aperte o archivi mancanti per gli strati che contano.
    Oggi l'unica regola «alta» geometrica è la fascia di 300 m dalle autostrade (sigla A) e la bonifica (strato `sin`);
  - **da_verificare** se il criterio dipende da titolarità, stato o destinazione urbanistica (FS, aeroporti, cave
    cessate, discariche chiuse, zone produttive: affidabilità «media»), se il terreno è solo in parte nell'area, se la
    norma è incerta (leggi regionali impugnate, non pubblicate o lette solo su fonte secondaria; UNESCO), se un archivio
    non è ancora sul server (`non_disponibile`), se un'area idonea per legge cade in Natura 2000 o in un'area protetta,
    e sempre in Sardegna (allegati della L.R. 20/2024 non controllati);
  - **non_idonea** per Natura 2000 e aree protette: scelta prudente del progetto (decisione del 24/11/2026), detta nella
    nota (la legge statale non elenca più aree non idonee; la non idoneità non è un divieto, Corte cost. 156/2026);
  - **ordinaria** quando nessuna regola si applica e tutti i dati ci sono.
- Uno strato che non esiste proprio nell'analisi (non nel registro) non blocca: finisce nelle `avvertenze`.
- Le aree idonee **regionali** non valgono entro 500 m dai beni tutelati (art. 11-bis c. 4 lett. m) e non aprono al FV a
  terra in zona agricola.
- `agricolo.fv_a_terra`: `ammesso` (nessuna zona agricola negli strati), `ammesso_eccezione` (lett. del c. 2 piena e
  certa), `ammesso_cer`, `vietato`, `da_verificare`, `non_pertinente` (agrivoltaico). La zona agricola viene dall'uso del
  suolo (strato `uso_suolo_agricolo` dell'agente B): la classificazione urbanistica va letta nel CDU.
- `procedura` (impianto nuovo): `attività libera`, `PAS`, `AU`, `AU statale` o `non ammesso a terra`, con
  `procedura_dettaglio` (riferimento all'allegato, VIA indicativa, note). Sempre «indicativa».
- `regime`: `cer` con la casella CER e potenza < 1 MWp (`in_evidenza: true`), `aree_idonee` se la classe è idonea,
  altrimenti `ordinario`.
- La regione si prende da `ctx["regione"]` o dalle prime tre cifre del codice ISTAT del comune (`ctx["comune_istat"]`).

Risposta (oltre ai campi del § 6): `procedura_dettaglio`, `motivi`, `regione`, `informazioni` (regole «informa» che
valgono: fasce di rispetto, SAU, colture certificate, CER…), `avvertenze`, `fonti` (testo e link), `in_evidenza`,
`versione_regole`. Ogni criterio ha `id`, `codice`, `testo`, `tipo`, `soddisfatto` (true, false o null se parziale o
ignoto), `copertura` (`intera`, `parziale`, `nessuna`, `ignota`, `non_valutata`, `esclusa`), `misura`, `affidabilita`,
`stato`, `eccezione_agricola`, `fonte`, `verificata`, `nota`.

### Strati delle infrastrutture (OpenStreetMap, ODbL)

Ogni esito ha, oltre al formato del § 4, `fasce`: per ogni distanza e tipo di elemento usati dalle regole (300 m dalle
autostrade, 60 m di fascia stradale, 350 m da stabilimenti e zone produttive, 150 m dalle superstrade, 30 m dai binari,
500/300/50 m dalle cabine, 5 km dagli aeroporti) la quota del terreno coperta e la distanza minima. Così le regole sanno
se il terreno è **tutto** entro la distanza. Le coppie (distanza, tipi) si leggono da `regole_idonee.toml`.

Sull'host, venv della fase 18 con `shapely`, `pyproj` e `osmium` (pyosmium ≥ 4):

```bash
cd ~/energia/fase18-fv-vincoli
# estratto Geofabrik Italia (~2 GB) scaricato in /srv/lavoro/fv_vincoli_tmp, filtrato e cancellato alla fine
.venv/bin/python -m fv_vincoli scarica --modulo strati_infrastrutture
# oppure da un estratto già presente
FV_VINCOLI_PBF=/percorso/italy-latest.osm.pbf .venv/bin/python -m fv_vincoli costruisci --modulo strati_infrastrutture
# riquadro di prova da Overpass (ovp.dresel.systems)
.venv/bin/python -m fv_vincoli.strati_infrastrutture overpass --bbox 12.50 44.00 12.58 44.05 --dest /tmp/prova
```

Scrive `/srv/energia/dati/fv_vincoli/<id>.sqlite` (formato § 2) e `LEGGIMI_ODbL_infrastrutture.txt`: banca dati derivata
da OpenStreetMap, da citare «© contributori OpenStreetMap (ODbL 1.0)» e ridistribuire con la stessa licenza. Prova del
30/11/2026 su un riquadro vero di Rimini (Overpass, dati del 29/11/2026): 56 tratti dell'A14 e svincoli, 59 zone
produttive, 12 elementi ferroviari, 3 cabine; un terreno a 150 m dall'A14 risulta interamente entro 300 m. L'estratto
di tutta Italia non è ancora stato elaborato (da fare sul server).

### Prove

```bash
python -m pytest -q tests/test_idonee.py   # 18 prove, solo dati sintetici: casi del contratto (fascia autostradale
                                           # < 1 MW con CER, agricolo senza eccezioni, Natura 2000, dato mancante,
                                           # regola regionale dell'Emilia-Romagna), Sicilia, Sardegna, procedure e soglie,
                                           # strati da Overpass JSON e da OSM XML con pyosmium
```

### Da confermare

- Testi primari delle leggi di Liguria, Abruzzo, Sicilia, Puglia (quando pubblicata), Toscana (approvata il 25/11/2026);
  nel frattempo le loro regole sono `incerta`.
- Sorte dell'art. 11-quinquies dopo la Corte cost. 197/2026 e la L. 202/2026.
- Soglie di VIA per le aree idonee (all. II e II-bis D.Lgs. 152/2006): esito sempre indicativo.
- Finestra del contributo PNRR per le CER (Facility CACER) per i progetti nuovi.
