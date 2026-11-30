# Fase 18 – Vincoli per il fotovoltaico a terra e agrivoltaico (30/11/2026)

Richiesta di Paolo del 30/11/2026: primo controllo dei vincoli di un terreno per un impianto FV a terra o agrivoltaico
in tutta Italia, con relazione di fattibilità. Il contratto tra gli agenti (formato degli archivi, registro, esiti,
rotte) è in [`CONTRATTO.md`](CONTRATTO.md).

## Strati ambiente e paesaggio

Agente A, 30/11/2026. Moduli `fv_vincoli/strati_ambiente.py` (gruppo «ambiente» e motore comune: scarico, costruzione
degli archivi, valutazione) e `fv_vincoli/strati_paesaggio.py` (gruppi «paesaggio» e «beni_culturali»). Le voci stanno
in `fv_vincoli/registro.toml` (16 strati); le ricerche fatte (cosa risponde, cosa no, cosa manca per Regione) in
[`ricerche/A_ambiente_paesaggio.md`](ricerche/A_ambiente_paesaggio.md).

### Comandi (sull'host, venv della fase 18)

```bash
cd /srv/energia/eugenio/fase18-fv-vincoli          # o dove sta il repository sul server
python3 -m venv /srv/energia/venv-fv18 && /srv/energia/venv-fv18/bin/pip install -r requirements.txt
/srv/energia/venv-fv18/bin/python -m fv_vincoli scarica    --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali
/srv/energia/venv-fv18/bin/python -m fv_vincoli costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --pulisci
# prove su un riquadro (lon0 lat0 lon1 lat1), es. la Murgia:
/srv/energia/venv-fv18/bin/python -m fv_vincoli scarica    --gruppo paesaggio --bbox 16.3 40.6 16.8 41.0
# un solo strato:
/srv/energia/venv-fv18/bin/python -m fv_vincoli scarica    --gruppo ambiente --strati natura2000
```

- Gli stessi comandi: `python -m fv_vincoli.strati_ambiente scarica|costruisci …`. Per il `__main__` dell'agente E i due
  moduli espongono anche `scarica(dest)` e `costruisci(dest)` (ambiente; paesaggio + beni culturali).
- Grezzi in `FV_VINCOLI_TMP` (predefinita `/srv/lavoro/fv_vincoli_tmp/<strato>/<fonte>/`), cancellati da `--pulisci`;
  archivi in `FV_VINCOLI_DATI` o `DATI/fv_vincoli/<id>.sqlite` (predefinita `/srv/energia/dati/fv_vincoli/`), scritti in
  `.tmp` e poi rinominati. Attributi resi JSON semplici (date in ISO), così vanno bene anche con `archivio.py` dell'agente E.
- Un servizio che non risponde non ferma gli altri: finisce in `errori` nell'uscita JSON. Le fonti di **ripiego** si
  scaricano solo se la principale dello strato fallisce; l'archivio lo dice in `info` (`ripiego`, `licenza`,
  `mostrabile`).
- Il Geoportale nazionale (MASE) risponde solo in **http** (in https dà 403) e blocca le raffiche di richieste (403
  dell'Akamai): si scarica a pagine di 500 con 3 s di pausa e 5 tentativi con attesa crescente.
- Il SITAP rifiuta le pagine sulle viste senza chiave primaria («Cannot do natural order without a primary key»): lo
  scaricatore passa da sé a tessere di 1° senza pagine, togliendo i doppioni per `id`.
- Archivi: geometrie riparate (`make_valid`), semplificate a ~1 m (1e-5°), spezzate su una griglia di 0,05°, WKB
  EPSG:4326, indice R*Tree; `nome` e `tipo` leggibili (es. «IT9120007 Murgia Alta», «SIC/ZSC e ZPS»; «art. 142 c. 1 c –
  corsi d'acqua, 150 m (Puglia)»).
- Valutazione: `strati_ambiente.valuta(terreno, ctx)` e `strati_paesaggio.valuta(terreno, ctx)` → un esito per strato
  del modulo (contratto § 4), con aree e distanze in EPSG:3035, sovrapposizioni contate una volta, al più 10 elementi
  (i pezzi della griglia si riuniscono per nome). Archivio mancante → `non_disponibile` con «archivio non ancora
  preparato sul server». `ctx["dati"]` può essere `DATI`, `DATI/fv_vincoli` o `None` (cartella predefinita).
- Oltre al § 4 del contratto ogni esito ha:
  - `effetto_prudente` e `letture = {"norma": {effetto, esclusa_m2, quota_esclusa}, "prudente": {…}}`: le due letture
    del piano del 30/11 (decisione **V1** aperta: il modulo non sceglie; `effetto` resta quello del contratto ed è la
    lettura «norma»);
  - `fasce = [{"m", "tipi", "quota", "area_m2", "distanza_m", "tutto"}]` (proposta dell'agente C): quota del terreno entro
    ogni distanza di `fasce_m` del registro, della fascia di rispetto, di «vicino» e delle regole di `regole_idonee.toml`
    (se c'è; compresa `vincolo_beni_m` per i beni tutelati). `tutto` = quota ≥ 99,9 %;
  - `mostrabile` (registro **e** archivio) e, se `ctx["geometrie_interne"]` non è `False`, la chiave privata `_geom` (parte
    del terreno coperta, per la superficie utilizzabile dell'analisi); `esiti_pubblici(esiti)` toglie le chiavi private.
- Licenze (decisione **V2** aperta): nessuna funzione restituisce geometrie degli elementi tranne
  `elementi_mostrabili(id, bbox, ctx)`, per la mappa, che dà `PermissionError` se lo strato non è mostrabile nel registro o
  nell'archivio (archivio fatto da un ripiego con licenza chiusa).

### Strati, fonti, licenze ed effetti

| id | effetto «norma» / «prudente» | fonte (principale; ripiego) | licenza | mostrabile | peso Italia (stima) |
|---|---|---|---|---|---|
| `natura2000` | condiziona / condiziona (VINCA), vicino 2 km | EEA Natura 2000 end 2024 (https://sdi.eea.europa.eu/webdav/datastore/public/eea_v_3035_100_k_natura2000_p_2024_v01_r00); ripiego WFS MASE http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/SIC_ZSC_ZPS.map | CC BY 4.0; ripiego: solo non commerciale, vietata la distribuzione | sì; ripiego no | grezzo UE ~0,5–1 GB (da scaricare una volta), archivio Italia ~60–100 MB |
| `aree_protette` | condiziona / esclude, vicino 1 km | EEA Nationally designated areas (NatDA), solo Italia (WebDAV `eea_v_3035_100_k_natda-poly_p_2025-2026_v24_r00`, poi `…2024-2025_v23_r00`); ripiego SITAP `parchi_nazionali` + `parchi_regionali` | CC BY 4.0; ripiego non dichiarata | sì; ripiego no | grezzo Europa ~1 GB, archivio Italia ~40 MB |
| `iba` | segnala / condiziona, vicino 1 km | WFS MASE `IBA.map`, strato `IBA_2025` (240 aree) | non dichiarata | no | ~10 MB |
| `ramsar` | condiziona / esclude, vicino 1 km | WFS MASE `RAMSAR.map` | non dichiarata | no | ~2 MB |
| `paesaggio_136` | condiziona / esclude, vicino 500 m | SITAP `sitap_public:wms_sitap_v1497_pol/lin/pun` (9.831 + 6.398 + 6.681) + 17 strati regionali | non dichiarata | no | ~300 MB |
| `paesaggio_142_acque` | condiziona / esclude | SITAP `sitap_public:aree_di_rispetto` (fiumi 150 m, 16.586) + 33 strati regionali (fiumi, laghi, coste) + costa 300 m ricostruita da OpenStreetMap (https://osmdata.openstreetmap.de/download/land-polygons-split-4326.zip, 930 MB, ODbL) | non dichiarata; costa ODbL | no | ~1,5 GB grezzi SITAP, archivio ~400 MB |
| `paesaggio_142_boschi` | condiziona / esclude | SITAP `sitap_ws:vw_vasvia_boschi` (263.364) + 8 regionali | non dichiarata | no | ~600 MB |
| `paesaggio_142_montagne` | condiziona / esclude | SITAP `sitap_public:zone_altimetriche` (2.364, quote 1.200/1.600) + 11 regionali | non dichiarata | no | ~80 MB |
| `paesaggio_142_umide` | condiziona / esclude, vicino 300 m | SITAP `sitap_ws:vw_vasvia_zone_umide` (94) + 6 regionali | non dichiarata | no | ~5 MB |
| `paesaggio_142_usi_civici` | condiziona / esclude, vicino 500 m | SITAP `sitap_ws:tab_usi_civici` (1.109 punti) + 7 regionali | non dichiarata | no | ~30 MB |
| `paesaggio_142_vulcani` | condiziona / esclude | SITAP `sitap_public:vulcani` (80) + Campania | non dichiarata | no | ~2 MB |
| `paesaggio_142_archeo` | condiziona / esclude, vicino 500 m | SITAP `wms_sitap_v1497_pol_lettera_m` (44) + 7 regionali | non dichiarata | no | ~20 MB |
| `beni_culturali_vincolati` | condiziona / esclude, vicino 500 m | Vincoli in Rete dal SITAP `tab_vir_v_geo_anagrafica_beni` (classe «di interesse culturale») + tutela indiretta + 3 regionali | non dichiarata | no | ~40 MB (191.874 beni in tutto) |
| `beni_culturali_schedati` | segnala / condiziona, vicino 500 m | come sopra, le altre classi | non dichiarata | no | (stesso grezzo) |
| `aree_archeologiche` | condiziona / esclude, vicino 500 m | Vincoli in Rete `tab_vir_geo_aree_archeol_vincolate` (2.357) + 4 regionali | non dichiarata | no | ~15 MB |
| `unesco` | segnala / condiziona, vicino 1 km | SITAP `vw_unesco_sito` (187) e `vw_unesco_buffer` (114) | non dichiarata | no | ~10 MB |

I pesi sono stime dai campioni della Murgia e di Rimini (vedi `ricerche/A_ambiente_paesaggio.md`); tutti gli archivi
insieme ~1,5–2 GB, grezzi temporanei fino a ~4 GB (con le terre di OpenStreetMap e i GeoPackage dell'EEA).

Norme (in breve; il testo completo è nel registro):

- **Natura 2000**: non vieta, richiede la valutazione di incidenza (D.P.R. 357/1997 art. 5), anche per progetti
  esterni che possono incidere sul sito → `condiziona`, segnalato entro 2 km.
- **Aree protette**: L. 394/1991 (regolamento, piano, nulla osta dell'Ente, aree contigue) → per norma `condiziona`;
  nella lettura prudente `esclude` (zone A e B dei piani di regola vietano; nelle zone C e D e nelle aree contigue serve
  il nulla osta).
- **Paesaggio (artt. 136 e 142 D.Lgs. 42/2004)**: non vieta, serve l'autorizzazione paesaggistica (art. 146) e l'area
  non è idonea (art. 11-bis del D.Lgs. 190/2024, introdotto dal D.L. 175/2025 convertito dalla L. 4/2026; fascia di
  500 m per il FV dai beni della Parte seconda e dell'art. 136) → per norma `condiziona`; nella lettura prudente
  (criterio dell'analista del webinar) `esclude`, anche **boschi** (trasformazione del bosco, D.Lgs. 34/2018) e **zone
  umide**, che la fase 17 esclude per l'Emilia-Romagna.
- **Beni culturali**: dichiarati e aree archeologiche vincolate → per norma `condiziona` (art. 21, Soprintendenza), nella
  lettura prudente `esclude`; la fascia di 500 m (art. 11-bis c. 4) sta nelle `fasce`; beni solo catalogati → `segnala`
  / `condiziona`.
- La cartografia del SITAP è **ricognitiva, non certificativa** (lo dice il Ministero): la relazione deve dirlo.

Cosa manca (dettagli in `ricerche/A_ambiente_paesaggio.md`): art. 143 (ulteriori contesti, Regione per Regione); PPR
regionali con licenza aperta come fonti **mostrabili** (Piemonte CC BY 4.0, Basilicata IODL 2.0, Toscana CC BY/CC BY-SA,
Veneto IODL 2.0; FVG, Lazio, Sardegna, Puglia da verificare); usi civici quasi ovunque; i nomi degli strati del SITAP
vanno ricontrollati dall'host (dal workspace il SITAP e l'EEA non rispondono, il MASE dà «Access Denied»).

### Prove

```bash
/home/claude/wt/venvA/bin/python -m pytest -q fase18-fv-vincoli/tests/test_ambiente.py     # 31 prove, nessuna rete
```

Campioni **sintetici** in `tests/campioni/` (forme e attributi che imitano SITAP, Geoportale nazionale ed EEA): area
dell'art. 136 e beni puntuali vicino ad Altamura, zona Ramsar in GML con coordinate lat/lon, siti Natura 2000 italiano e
francese, terra con costa diritta per la fascia di 300 m. Le prove coprono anche le due letture, le `fasce` (con un
`regole_idonee.toml` sintetico), il rifiuto delle geometrie degli strati non mostrabili (anche da ripiego), l'interfaccia
`scarica(dest)`/`costruisci(dest)` dell'agente E e la riga di comando. Provate anche, in una copia a parte, con
`archivio.py` dell'agente E e con `regole_idonee.toml` e `idonee.classifica` dell'agente C: passano.
