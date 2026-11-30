# Fase 18 – Valutazione dei vincoli per il fotovoltaico a terra

Contratto comune tra gli agenti: `CONTRATTO.md`. Le sezioni di questo README le scrive ciascun agente per la sua parte.

## Aree idonee

Stato al 30/11/2026, sera (agente C, ramo `claude/fv18-c-idonee`): applicate le decisioni di Paolo del 30/11 (21:16 e
21:31: classe «idonea_da_confermare», Natura 2000 e aree protette «non_idonea», siti potenzialmente inquinati «da
verificare»). Motore delle regole, regole nazionali e regionali, strati
delle infrastrutture da OpenStreetMap e prove pronti; archivi da costruire sul server. Quadro normativo completo, con i
link interi e la data di verifica: `ricerche/C_aree_idonee_normativa.md`.

| File | Che cosa fa |
|---|---|
| `fv_vincoli/idonee.py` | `classifica(esiti, ctx)` (§ 6 del contratto): regime, classe, criteri, procedura probabile, vincolo agricolo, note e fonti |
| `fv_vincoli/regole_idonee.toml` | regole: nazionali (art. 11-bis D.Lgs. 190/2024, art. 7, fasce di rispetto) e regionali (Emilia-Romagna, Piemonte, Lombardia, Sicilia, Liguria, Puglia, Sardegna, Toscana, Veneto, Lazio, Campania, Basilicata, Calabria), ognuna con articolo, testo, condizione, affidabilità, stato, fonte e data di verifica |
| `fv_vincoli/strati_infrastrutture.py` | strati `autostrade`, `strade_principali`, `ferrovie`, `zone_industriali`, `stabilimenti`, `aeroporti`, `discariche`, `servizio_idrico`, `stazioni_elettriche` da OpenStreetMap; `valuta()` con le `fasce` |
| `fv_vincoli/registro.toml` | i nove strati sopra (gruppo `idonee`, effetto `idonea` o `informa`, licenza ODbL 1.0) |
| `tests/test_idonee.py` | 24 prove con esiti e campioni OSM **sintetici** (`tests/campioni/`), senza rete |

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

- `classe` (decisioni V4 e V5 del 30/11/2026):
  - **idonea** solo se un criterio di affidabilità «alta», da una norma vigente, è pieno (terreno **interamente**
    nell'area, art. 11-quater c. 3) **su dati di fonte ufficiale** (oggi: perimetri dei SIN del MASE/ISPRA, strato `sin`;
    domani la cartografia regionale delle aree idonee), senza aree non idonee, verifiche aperte o dati mancanti;
  - **idonea_da_confermare** se il criterio è pieno e la norma vigente, ma la fonte **non è ufficiale** (OpenStreetMap:
    autostrade, zone produttive, stabilimenti, FS, aeroporti, discariche, servizio idrico, cabine; elenco `[fonti]
    non_ufficiali` nelle regole, più ogni strato che cita OpenStreetMap, ODbL o TZ-SAM o non dichiara la fonte) oppure
    dipende da **destinazione urbanistica o titolarità** (affidabilità «media»: FS, aeroporti, cave cessate, discariche
    chiuse, zone produttive, aree idonee regionali). Testo per pagina e relazione (`dichiarazione`): «Il terreno risulta
    in area idonea (art. 11-bis c. 1 lett. …) secondo <fonte>: da confermare con il certificato di destinazione
    urbanistica o con la cartografia ufficiale», seguito dagli effetti **al condizionale** (`effetti`: PAS fino a 12 MW,
    parere paesaggistico non vincolante, verifica di VIA solo oltre 12 MW, FV a terra in zona agricola per le lettere del
    c. 2). La procedura indicata resta quella ordinaria, con la PAS al condizionale nelle note;
  - **da_verificare** per dati mancanti (archivio `non_disponibile`, Natura 2000 o aree protette non controllate, beni
    tutelati non controllati per le regole regionali) o norma incerta (leggi regionali impugnate, non pubblicate o lette
    solo su fonte secondaria; UNESCO; Sardegna), per un terreno solo in parte nell'area e per i **siti potenzialmente
    inquinati** (strato `siti_bonifica` dell'agente B, anagrafi regionali: «un sito potenzialmente inquinato non è
    necessariamente un'area da bonificare»; un'anagrafe non disponibile non blocca, va nelle avvertenze; dentro un SIN
    ufficiale vale il SIN, che resta **idonea**);
  - **non_idonea** per Natura 2000 e aree protette, anche solo in parte e anche se il terreno è in un'area idonea per
    legge (lo dicono i motivi): scelta prudente del progetto (decisioni del 24/11 e del 30/11/2026, V5); la legge statale
    non elenca più aree non idonee e la non idoneità non è un divieto (Corte cost. 156/2026);
  - **ordinaria** quando nessuna regola si applica e tutti i dati ci sono.
- **Prevalenza** (`idonee.CLASSI`): non_idonea > da_verificare > idonea_da_confermare > idonea > ordinaria. Vale per i
  segnali che **limitano**: un'area non idonea vince su tutto, una verifica aperta o un dato mancante vince su qualunque
  idoneità. I criteri di area idonea sono invece **alternativi** (art. 11-bis c. 1: basta una lettera): fra loro conta
  il più solido, quindi un criterio certo dà «idonea» anche se un altro è solo da confermare, e un criterio da
  confermare dà «idonea_da_confermare» anche se un altro è solo parziale. Ogni criterio ha `livello` (`certa`,
  `da_confermare`, `dubbia`), `fonte_dati` e `fonte_ufficiale`.
- **SIN idonei** è un parametro dell'utente (richiesta di Paolo del 30/11, 21:38): `ctx["sin_idonei"]`, predefinito
  `True`. Con `False` la regola dei SIN (art. 11-bis c. 1 lett. b; nel TOML le regole con `parametro = "sin_idonei"`,
  oggi solo `naz_b_bonifiche`) non rende il terreno «idonea»: se il terreno tocca un SIN il criterio compare tra le
  `informazioni` con la nota «esclusa per scelta dell'utente» (`esclusa_utente: true`). Le aree idonee regionali entro
  100 m dai siti di bonifica (Emilia-Romagna, Piemonte) restano: sono altre norme.
- L'idoneità **non dipende dalla lettura** «norma»/«prudente» scelta dall'utente: `effetto_prudente` e `letture` degli
  esiti e `ctx["lettura"]` sono ignorati; delle `fasce` si usa `tutto` quando c'è (altrimenti `quota` ≥ 0,999).
- Uno strato che non esiste proprio nell'analisi (non nel registro) non blocca: finisce nelle `avvertenze`.
- Le aree idonee **regionali** non valgono entro 500 m dai beni tutelati (art. 11-bis c. 4 lett. m) e non aprono al FV a
  terra in zona agricola.
- `agricolo.fv_a_terra`: `ammesso` (nessuna zona agricola negli strati), `ammesso_eccezione` (lett. del c. 2 piena e
  certa), `ammesso_cer`, `ammesso_eccezione_da_confermare` (lett. del c. 2 piena ma da confermare: nota al condizionale), `vietato`, `da_verificare`, `non_pertinente` (agrivoltaico). La zona agricola viene dall'uso del
  suolo (strato `uso_suolo_agricolo` dell'agente B): la classificazione urbanistica va letta nel CDU.
- `procedura` (impianto nuovo): `attività libera`, `PAS`, `AU`, `AU statale` o `non ammesso a terra`, con
  `procedura_dettaglio` (riferimento all'allegato, VIA indicativa, note). Sempre «indicativa».
- `regime`: `cer` con la casella CER e potenza < 1 MWp (`in_evidenza: true`), `aree_idonee` se la classe è idonea,
  altrimenti `ordinario`.
- La regione si prende da `ctx["regione"]` o dalle prime tre cifre del codice ISTAT del comune (`ctx["comune_istat"]`).

Risposta (oltre ai campi del § 6): `classe_testo`, `dichiarazione` e `effetti` (per «idonea» al presente, per
«idonea_da_confermare» al condizionale, con `condizionale: true`), `procedura_dettaglio`, `motivi`, `regione`, `informazioni` (regole «informa» che
valgono: fasce di rispetto, SAU, colture certificate, CER…), `avvertenze`, `fonti` (testo e link), `in_evidenza`,
`versione_regole`. Ogni criterio ha `id`, `codice`, `testo`, `tipo`, `soddisfatto` (true, false o null se parziale o
ignoto), `copertura` (`intera`, `parziale`, `nessuna`, `ignota`, `non_valutata`, `esclusa`), `misura`, `affidabilita`,
`stato`, `eccezione_agricola`, `fonte`, `verificata`, `nota`, `livello`, `fonte_dati`, `fonte_ufficiale`.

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
python -m pytest -q tests/test_idonee.py   # 24 prove, solo dati sintetici: casi del contratto (fascia autostradale
                                           # < 1 MW con CER, agricolo senza eccezioni, Natura 2000, dato mancante,
                                           # regola regionale dell'Emilia-Romagna), idonea da confermare, siti
                                           # potenzialmente inquinati, prevalenze, letture, Sicilia, Sardegna, procedure,
                                           # strati da Overpass JSON e da OSM XML con pyosmium
```

### Da confermare

- Testi primari delle leggi di Liguria, Abruzzo, Sicilia, Puglia (quando pubblicata), Toscana (approvata il 25/11/2026);
  nel frattempo le loro regole sono `incerta`.
- Sorte dell'art. 11-quinquies dopo la Corte cost. 197/2026 e la L. 202/2026.
- Soglie di VIA per le aree idonee (all. II e II-bis D.Lgs. 152/2006): esito sempre indicativo.
- Finestra del contributo PNRR per le CER (Facility CACER) per i progetti nuovi.
- Allineamento con l'agente A: nel suo registro `natura2000` ha `effetto = "condiziona"` in entrambe le letture, mentre la
  decisione V5 del 30/11 dice che Natura 2000 **esclude** come i parchi. Qui (idoneità) entrambi sono già «non_idonea»;
  l'effetto sull'area utile va corretto nel registro dell'agente A.
- Nuovo valore `agricolo.fv_a_terra = "ammesso_eccezione_da_confermare"` e nuova classe `idonea_da_confermare`: il
  giudizio dell'agente E (`analisi.py`) va controllato perché li tratti come condizioni, non come via libera.
