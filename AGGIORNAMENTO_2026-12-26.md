# Aggiornamento del 26/12/2026 – CER e Obblighi di legge: calcoli corretti

Correzioni scelte da Paolo il 26/12 mattina, separate dalle pagine nuove del fotovoltaico. Ramo
`claude/2026-12-26-correzioni-cer-obblighi` · pull request **#83** · release **`v2026.12.26`** · sito **`?v=20261226a`**.
Nessun archivio da costruire, nessuna libreria nuova, `.env` invariato.

## Passi

1. **[Browser]** https://github.com/StatoCritico/eugenio/pull/83 → **Merge pull request** → **Confirm merge**.
2. **[Browser]** Release già compilata → **Publish release**:
   https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.26&target=main&title=v2026.12.26+%E2%80%93+CER+e+Obblighi+di+legge%3A+calcoli+corretti&body=CER+e+Obblighi+di+legge%3A+calcoli+corretti%0A%0AMigliorato%0A-+Rinnovabili+%E2%80%BA+CER+%E2%80%93+Sviluppo+impianti+FV%3A+corretta+la+produzione+del+fotovoltaico%2C+che+usava+un+anno+con+dati+mancanti+e+dava+zero+a+novembre+e+dicembre.+Chi+ha+fatto+calcoli+nelle+ultime+settimane+li+rifaccia%3A+la+produzione+annua+sale+di+circa+il+3%E2%80%9311+%25+secondo+il+comune.%0A-+CER+%E2%80%93+Sviluppo+impianti+FV%3A+si+caricano+direttamente+i+file+delle+curve+di+carico+scaricati+da+e-distribuzione%2C+uno+per+POD%2C+anche+pi%C3%B9+file+insieme.%0A-+Edifici+%E2%80%BA+Obblighi+di+legge%3A+potenza+minima+e+quote+delle+rinnovabili+secondo+la+data+della+richiesta+del+titolo+e+la+regione+%28Emilia-Romagna+e+Lombardia%3B+altrove+il+minimo+nazionale%2C+con+un+avviso%29.%0A%0ASito+%3Fv%3D20261226a
3. **[Server]** Aggiornamento (se non lo lanci, parte da solo alle 4:40):
   ```bash
   ~/energia/fase4-server/aggiorna_da_github.sh
   ```
   Atteso: `Release v2026.12.26 installata`, `Sito aggiornato a ?v=20261226a`.
4. **[Browser]** https://eugenio.statocritico.it/api/edifici/clima-orario/099014 (Rimini): all'inizio deve comparire `"anno":2025`
   (prima era 2026) e poco dopo `"ore_mancanti"`.
5. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/fv-cer.html: rifai un calcolo. Il grafico della produzione non deve più
   essere a zero a novembre e dicembre, e la pagina scrive l'anno del meteo usato.
6. **[Browser, Ctrl+F5]** https://eugenio.statocritico.it/edificio-obblighi.html: scegli un edificio in Emilia-Romagna, «nuova
   costruzione», data di oggi. Quote attese: 80 % della Regione, con accanto il 60 % nazionale; con «edificio pubblico» 88 % e 65 %.
7. **[PC] Clone allineato** (se il PC è collegato lo fa Claude):
   ```powershell
   cd C:\Users\ingpa\Documents\claude\pj\statocritico\eugenio; git checkout main; git pull --ff-only
   ```
   e copia nel clone `RIEPILOGO.md` e `DA_FARE.md` del Project.

## Se qualcosa non va
Manda a Claude il messaggio d'errore del passo che si è fermato. Lo script dell'aggiornamento torna da solo alla versione di prima
se l'installazione non riesce.
