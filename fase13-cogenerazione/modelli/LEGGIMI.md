# Database pubblico dei cogeneratori a gas naturale

`costruisci_modelli.py` scrive `fase5-sito/sito/dati/chp/modelli.json` (181 modelli, 43 documenti). `esempi.py` scrive i
file inventati `chp_*_dati_inventati.csv` in `fase5-sito/sito/esempi/`.

```
python3 costruisci_modelli.py --origine <cartella della raccolta completa>
python3 esempi.py
```

La raccolta completa (331 modelli, con note e costi indicativi) resta fuori dal repository: contiene anche le fonti che
non permettono il riuso. Una fonte nuova ferma lo script finché non se ne scrive l'esito in `FONTI` o in `ESCLUSE`.

## Che cosa c'è in `modelli.json`

| Campo | Colonna del foglio | Significato |
|---|---|---|
| `nome`, `marca`, `tecnologia` | `ElencoModelli`, `DB_marca`, `DB_tec` | |
| `kWe` | `DB_kWe` | potenza elettrica |
| `kWt` | – | calore a pieno carico, senza il circuito a bassa temperatura quando la scheda lo separa |
| `el50/75/100`, `th50/75/100` | `DB_el*`, `DB_th*` | rendimenti sul PCI, da 0 a 1 |
| `min` | `DB_min` | minimo tecnico, da 0 a 1 |
| `orerev` | `DB_orerev` | ore fino alla revisione generale, solo se dichiarate dal costruttore; altrimenti `null` |
| `tMandata`, `tRitorno`, `condensazione` | – | temperature dell'acqua (°C) e condensazione, se note |
| `stimato`, `calcolato` | – | campi stimati con una regola di EuGEnio, o ricavati dai numeri della scheda |
| `fonte` | `DB_fonte` | id nell'elenco `fonti` (titolo, indirizzo, data di lettura) |
| `avvisi` | – | valori sospetti |

Costo dell'impianto (`DB_eurkwe`) e manutenzione (`DB_manut`) mancano di proposito: li scrive l'utente.
176 modelli su 181 hanno almeno un campo stimato, quasi sempre i carichi parziali o il minimo tecnico.

## Condizioni d'uso: che cosa è stato verificato (30/12/2026)

Potenze e rendimenti sono dati di fatto, riscritti uno a uno: nessun testo, tabella, immagine o documento è copiato. Sono
fuori i modelli presi da siti che vietano di raccogliere i dati, di usarli o di pubblicarli altrove, e quelli letti su
copie ospitate da terzi. Non è un parere legale.

«Letta» = pagina delle condizioni aperta. «Estratto» = visto solo il brano mostrato dalla ricerca.
«Non trovata» = una ricerca sul sito non ha dato condizioni d'uso: non significa che non esistano.

### Fonti usate

| Fonte | Modelli | Verificato | Esito |
|---|---|---|---|
| 2G Energy | 38 | note legali lette | nessuna regola sul riuso dei dati. La pagina per la stampa (estratto) riserva a 2G i diritti sui materiali e chiede di citare la fonte |
| AB Energy, su key-expo.com | 12 | pagina «Copyright» della fiera letta | nessun divieto. Condizioni del sito di AB non cercate |
| Enerblu, su ice.it | 28 | pagina «Copyright» di ICE letta, «Note legali» in estratto | vieta i collegamenti «non trasparenti» a parti del sito: titolo e indirizzo vanno sempre mostrati. Condizioni di Enerblu non cercate |
| Bloom Energy | 1 | condizioni lette (copia d'archivio) | solo diritto d'autore. La pagina legale più recente è vista in estratto |
| mtu | 4 | estratto della nota legale | vieta di copiare testi e immagini su altri siti. Altri manuali mtu vietano la memorizzazione in banche dati: **non verificato se vale per la brochure usata** |
| Kawasaki | 5 | estratto delle condizioni | uso personale e non commerciale, copia vietata salvo ciò che la legge sul diritto d'autore permette |
| TEDOM | 47 | non trovata | c'è una pagina di condizioni di una società inglese del gruppo, non del sito da cui vengono i cataloghi |
| Sokratherm | 14 | non trovata | l'estratto delle note legali non parla di riuso |
| Energifera | 12 | non trovata | |
| Capstone | 9 | non trovata | documenti pubblicati sulla rete di distribuzione usata dal costruttore |
| EC POWER | 4 | non trovata | esiste una pagina «Legal notices», non aperta |
| TOTEM (Asja) | 3 | non trovata | solo «tutti i diritti riservati» |
| FlexEnergy | 3 | non trovata | solo «tutti i diritti riservati» |
| Green Power Technologies | 1 | non cercata | presentazione su uno spazio aruba.it |

### Fonti escluse (108 modelli che si potevano simulare)

| Fonte | Modelli | Verificato | Motivo |
|---|---|---|---|
| Jenbacher | 20 | condizioni lette | vietano di scaricare, copiare o estrarre qualunque dato |
| Caterpillar, MWM, Solar Turbines | 22 | condizioni di Caterpillar lette | valgono per i siti gestiti dal gruppo; vietano di estrarre dati per creare banche dati e di ripubblicarli. Che valgano per mwm.net e solarturbines.com è una deduzione |
| Schede Caterpillar su siti di rivenditori | 14 | condizioni non trovate | copie di documenti Caterpillar; un sito respinge gli accessi automatici |
| Cummins | 5 | condizioni lette | vietano ogni uso delle informazioni su altri siti |
| Lancio Cummins su una rivista | 1 | non cercate | notizia con soli valori massimi |
| Guascor | 11 | estratto della nota legale | vieta di copiare o pubblicare informazioni e dati senza consenso |
| Viessmann | 9 | nota legale letta | vieta di riprodurre o usare in altro modo tutto il materiale; non parla di banche dati. **Caso dubbio, escluso per prudenza** |
| Siemens Energy (oggi Omterra) | 5 | condizioni lette | vietano di copiare o usare le informazioni e di darle a terzi |
| Centrax | 4 | condizioni lette | vietano di ripubblicare i contenuti, informazioni comprese |
| SenerTec | 1 | estratto della nota legale | vieta di riportare i contenuti in banche dati |
| Ansaldo Energia | 1 | estratto di un'altra brochure | vieta uso e comunicazione a terzi: **esclusa per prudenza**, la scheda usata non è stata ricontrollata |
| Copie su siti terzi (mtu 2014, Jenbacher, MAN, OPRA, SOLIDpower) | 15 | condizioni non trovate, o non cercate | permesso di pubblicazione non accertato |

Per riammettere una fonte (per esempio dopo un consenso scritto) si sposta la riga da `ESCLUSE` a `FONTI` e si rilancia.

## Controllo fisico

Limiti: rendimento globale fino a 95 % senza condensazione, fino a 108 % con condensazione; rapporto fra le potenze uguale a
quello fra i rendimenti entro il 3 %. Tredici modelli li superano. Restano nell'elenco con il motivo in `avvisi`: i numeri sono quelli
della fonte, e di solito la scheda è misurata con acqua di ritorno a 45–60 °C, più fredda di quella di molti impianti.

- oltre il 95 %: EC POWER XRGI 9 e 20; Energifera TEMA FIX 45, 165, 200 e 255 (quest'ultima 99,0 %); TEDOM Micro 30; TOTEM 12 e 30
- oltre il 108 %: TEDOM neoTower 11.0 (108,9 %) e 20.0 TY (109,2 %)
- potenze e rendimenti non coerenti: 2G avus 800b C05 (−3,0 %), Bloom Energy Server (−6,1 %)
