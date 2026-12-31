# Scarico guidato del DBTR dell'Emilia-Romagna (Windows)

**A cosa serve.** Al DBTR originale (foglio e numero, destinazione d'uso, legame corpo–edificio, aggiornamenti dopo il 2021) e
ai comuni che mancano nell'edizione 2021. Per le sole altezze di tutta la regione non serve: ci sono i comandi automatici
`eubucco` e `dbsn-altezze --regione emilia_romagna` (README della fase 10).

La regione si chiede in **57 fogli 1:50.000** invece che in 330 comuni. Il più grande misura 597,6 km²; il tetto scritto nel
Geoportale è 653 km² per gli edifici e 654 per le unità volumetriche (letto il 31/12/2026). Le richieste sono **al massimo 10
al giorno** per utente, quindi servono sei giorni. Non è detto che servano tutti: i primi bastano per i comuni scoperti.

## Prima volta

1. Se manca Python: Microsoft Store, «Python 3.13», Installa. Altro non serve.
2. Copia la cartella `dbtr_guidato` in una cartella a tua scelta.
3. Doppio clic su `avvia.bat`. Si apre la pagina `http://127.0.0.1:8765`. Lascia aperta la finestra nera.
   Se vuoi far leggere anche gli zip che hai già, apri il Prompt dei comandi in quella cartella e scrivi:
   `avvia.bat --cartella C:\percorso\degli\zip --cartella %USERPROFILE%\Downloads`

## La prova: un foglio solo

Fai il primo foglio proposto (267) e aspetta lo zip prima di chiederne altri. Il limite è stato controllato nella pagina
del Geoportale fino ad «Applica», senza inviare: l'ultima parola è del server, e si vede solo così.

1. «Copia il codice e apri il Geoportale».
2. Nel filtro scrivi `EDI_GPG` e spunta «DBTR - Edificio»; poi scrivi `UVL_GPG` e spunta «DBTR - Unità volumetrica».
3. «Area personalizzata» → «Scegli l'area» → «Quadri d'unione» → `Quadro50000`.
4. Incolla il codice in «o inseriscilo qui», premi il **+ azzurro**: a destra compare «(Quadro50000) 267». «Applica».
5. Formato «GeoPakage (*.gpkg)»; sistema «RDN2008 UTM Zone 32N, EPSG:7791» (già scelto).
6. Email due volte (la seconda va scritta a mano), eventuale controllo «non sono un robot», «Avvia Download».
7. Quando il sito dice che la richiesta è accettata, nella pagina del programma premi **«L'ho inviata»**. Senza questo
   passo il programma non sa che lo zip doveva essere un foglio intero.
8. Dall'email scarica lo zip e lascialo in Download: entro una decina di secondi compare in «Zip arrivati».

## Come capire se un foglio è arrivato troncato

Il programma confronta le unità volumetriche dello zip con quelle attese, cella per cella di 1 km. In «Zip arrivati»:

- **«foglio 267: 97 %»** (dal 90 % in su): va bene. Il poco che manca sta sul bordo e arriva col foglio accanto.
- **«foglio … arrivato al …: sembra troncato»**: sotto il 90 %. Il programma dice in quali comuni manca di più. Rifai la
  richiesta una volta; se torna uguale, fermati: il server taglia l'area, e bisogna passare a fogli più piccoli
  (`Quadro25000`, 147 km² l'uno, quattro per foglio).
- **«manca lo strato…»**: nella richiesta mancava una delle due spunte.
- **«zip incompleto o rovinato»**: riscaricalo dal collegamento dell'email.
- **Il sito rifiuta subito** («limite di download inferiore all'area selezionata»): il tetto è cambiato. Fermati e segnalalo.

## Ordine dei fogli

1. comuni scoperti: Montecopiolo, Sassofeltrio, Verucchio;
2. comuni parziali: San Leo, Rimini, Montescudo-Monte Colombo, Bettola, Galliera, Coriano, Nonantola, Poggio Torriana, Goro;
3. capoluoghi; 4. gli altri, da quello con più edifici ancora senza altezza.

- **Comuni scoperti** (3 fogli): 267, 256, 266
- **Comuni parziali** (9 fogli): 202, 197, 203, 187, 179, 188, 180, 198, 206
- **Capoluoghi** (20 fogli): 240, 255, 223, 221, 201, 200, 185, 162, 220, 181, 182, 199, 186, 239, 161, 219, 204, 254, 241, 205
- **Gli altri** (25 fogli): 183, 268, 222, 184, 236, 237, 238, 218, 235, 251, 216, 217, 252, 265, 215, 234, 278, 163, 196, 250, 178, 253, 277, 264, 233

Un foglio tocca più comuni, quindi alcuni fogli dei primi gruppi coprono anche un capoluogo.

## Cosa trovi alla fine

In `Documenti\claude\dbtr_er`: `estrazioni\` (una cartella per zip), `comandi_prepara.txt` (`dividi` e `prepara` dei comuni
completi), `comuni_stato.csv`, `stato.json`. Gli zip originali restano dove sono. Puoi chiudere quando vuoi: si riparte da lì.

«Fatto» = arrivato almeno il 95 % delle unità volumetriche dell'edizione 2021, sia per foglio sia per comune. Per Montecopiolo e
Sassofeltrio, assenti nel 2021, il numero atteso è una stima dalle sagome DBSN: guardali a occhio.
