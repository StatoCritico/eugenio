# Foglio Excel di «Progetto UTA»

Genera `../../fase5-sito/sito/strumenti/progetto_UTA.xlsx`: tutto formule, senza macro né calcolo iterativo (Excel 2016 in poi, LibreOffice).
Separato da `psicro_UTA.xlsx`, che ha il suo generatore in `../foglio/`.

    python genera_foglio.py                    file del sito, con i risultati salvati (vuole LibreOffice)
    python genera_foglio.py --uscita F.xlsx    altrove
    pytest ../tests/test_foglio_progetto.py    prove: struttura, parità con i gemelli Python (circa 3 minuti)

| File | Cosa fa |
|---|---|
| `base.py` | celle con un nome (`[M.t]` nelle formule diventa l'indirizzo), stili, formule dell'aria umida |
| `calcolo.py` | fogli `Calcolo` e `Stati`: `../FORMULE_PROGETTO.md` più i tipi 12–15 di `../aria/psicro.py` |
| `genera_foglio.py` | `Dati`, `Risultati`, `Diagramma`, `Trattamento`, `Guida`, elenchi dei menu |
| `testi.py` | testi della guida, note, parametri del trattamento singolo |
| `ricalcola.py` | ricalcolo in LibreOffice su una copia; nel file si scrivono solo i risultati |

- Ingressi solo in `Dati`, come nel foglio del fotovoltaico: colonna D si scrive, C mostra il valore usato. Nomi `d_…` (scritto) e `u_…` (usato).
- Voci, unità, partenze, limiti e menu vengono da `../progetto_campi.csv`: se cambia, si rigenera. Il gruppo «Trattamento singolo» non è nel CSV: sta in
  `genera_foglio.py` e in fondo a `Dati`, perché la pagina copia la sua colonna a partire da **D7** contando le righe del CSV più una per gruppo.
- Costruito con openpyxl come `../foglio/`. Citazione in riga 2 di ogni foglio, sotto il grafico e nel piè di stampa.
- Inversioni a passi fissi: rugiada 5 (Newton), saturazione da entalpia 10, bulbo umido 28 (bisezione), superficie della batteria 5 per ramo
  (acqua e ghiaccio, con il termine di curvatura).
