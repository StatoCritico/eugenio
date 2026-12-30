# Foglio Excel di «Calcolo FV in autoconsumo» (26/12/2026)

Genera `../../fase5-sito/sito/strumenti/FV_autoconsumo.xlsx`: quattro fogli, tutto con formule, uguale alla pagina entro 1e-6.

| Foglio | Da dove viene |
|---|---|
| `Dati` | `dati.py`, con la disposizione di `campi.json` (`../campi.py`): celle, nomi `d_…`, serie dalla riga 1001, controllo `c_…` |
| `PV` | `pv.py` sopra `ossatura/`: il foglio originale di Paolo Bianco, stesse celle, stili, commenti, stampa e 23 grafici |
| `Analisi` | `analisi.py`: formule di `../FORMULE.md`; nomi `a_…`; ore dalla riga 1001; una riga per ogni caso economico |
| `Guida` | `guida.py`: istruzioni, ipotesi, limiti, glossario, fonti |

    python genera_foglio.py                                  file pubblico con esempio sintetico (LibreOffice per i risultati salvati)
    python genera_foglio.py --dati D.json --uscita F.xlsx    stesso foglio con altri dati, fuori dal repository
    pytest ../tests/test_foglio.py                    prove (FV_FOGLIO_CASI=1 per i sei casi, FV_ORIGINALE=… per struttura e riservatezza)

- Nel file nessun nome di persona né storia del foglio: solo «Fonte: EuGEnio» (prova `fase4-server/tests/test_testi_pubblici.py`).
- `xl.py` scrive l'XML direttamente: openpyxl rifarebbe grafici e commenti. Le formule che citano un altro foglio non si condividono mai.
- `ossatura/` contiene celle, stili e grafici dell'originale **senza dati**: l'ha ricavata `estrai_ossatura.py`, che scarta ogni numero che non sia
  un mese, un giorno, un'ora o un anno. Si rifà solo con l'originale, che non sta nel repository.
- Le barre dell'originale stanno «tra» le tacche: la conversione da .xls lo perdeva, `estrai_ossatura.py` lo rimette.
- Nelle formule orarie i nomi si sostituiscono con riferimenti diretti (ricalcolo più che dimezzato); le copie dei dati sono in Analisi, sezione 4.
- Le ore di Analisi non hanno risultati salvati: si calcolano all'apertura (`fullCalcOnLoad`). Provato con LibreOffice, non con Excel.
- Prima di pubblicare: `python riservatezza.py originale.xlsx FILE…` deve dare 0 corrispondenze.
