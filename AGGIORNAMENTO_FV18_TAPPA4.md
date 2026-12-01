# Fase 18, tappa 4 – iter e concorrenza (01/12/2026)

Ramo `claude/fv18-tappa-t4`. Pagina **Fotovoltaico › Valutazione vincoli per fotovoltaico a terra**, terzo gruppo «Cosa
c'è intorno?»: nuovo blocco **«Concorrenza sulla rete»** (progetti FV in iter nei comuni dentro le fasce dell'utente:
procedure di VIA del MASE e dell'Emilia-Romagna, richieste di connessione a Terna, anagrafe FER della Puglia; per comune
il massimo tra le fonti, senza doppi conteggi; cabina primaria più vicina con la saturazione) e **IPC** del Criterio A
pugliese corretto (S_IT senza l'impianto in valutazione; con gli autorizzati e quelli in valutazione dell'anagrafe FER),
mostrato solo per i terreni in Puglia. Stessi blocchi nella relazione PDF. Ricerca:
`fase18-fv-vincoli/ricerche/T4_iter_concorrenza.md`.

Tutti gli archivi nuovi sono **solo per elaborazioni** (licenze non dichiarate o «tutti i diritti riservati»): stanno
solo sul server, mai nel repository, e la pagina mostra solo numeri aggregati.

## Passi sul server (dopo l'aggiornamento del codice)

I comandi usano il venv della fase 18 (`/srv/energia/venv-fv18`, vedi il README della fase); la cartella dei dati è
`/srv/energia/dati/fv_vincoli/` (proprietario 1000:1000), le pagine scaricate vanno in `/srv/lavoro/fv_vincoli_tmp/`.

**C1 – Server**: controlla che il codice nuovo ci sia:

```bash
ls ~/energia/fase18-fv-vincoli/fv_vincoli/progetti_via.py ~/energia/fase18-fv-vincoli/fv_vincoli/concorrenza.py
```

Devono comparire i due file.

**C2 – Server**: progetti FV e agrivoltaici in VIA statale (portale del MASE, ~1.730 schede con 1,5 s di pausa: **~1 ora**,
il sito risponde lentamente; meglio dentro `tmux` o `screen`):

```bash
cd ~/energia/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.progetti_via mase \
  --uscita /srv/energia/dati/fv_vincoli/progetti_via_mase.sqlite --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/mase
```

Alla fine stampa un riassunto JSON: `"progetti"` intorno a 1.700, `"stati"` con `in_corso`, `positivo`, `preliminare`,
`negativo`; `"n_non_abbinati"` deve essere piccolo (poche decine di nomi di comuni scritti in modo diverso). Se si ferma
(rete), rilancia lo stesso comando: le schede già scaricate restano nella cartella `--cache`.

**C3 – Server**: procedure VIA regionali dell'Emilia-Romagna (ViaVas, ~290 procedure: **~10 minuti**; alcune schede
rispondono «500» e si saltano dopo 4 tentativi):

```bash
cd ~/energia/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.progetti_via er \
  --uscita /srv/energia/dati/fv_vincoli/progetti_via_er.sqlite --cache /srv/lavoro/fv_vincoli_tmp/progetti_via/er
```

Riassunto con `"progetti"` sotto 290 (le procedure dello stesso progetto si riuniscono).

**C4 – Server**: anagrafe FER della Puglia (SIT Puglia, ~3.700 poligoni: **~1 minuto**):

```bash
cd ~/energia/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.progetti_via puglia \
  --uscita /srv/energia/dati/fv_vincoli/impianti_fer_puglia.sqlite
```

Riassunto con `"categorie"`: circa `realizzato` 3.200, `autorizzato` 300, `in_valutazione` 160, `escluso` 40.

**C5 – Server**: Econnextion, se non è già stato preparato (passo della tappa 1, ~5 secondi):

```bash
ls -l /srv/energia/dati/fv_vincoli/econnextion.sqlite || (cd ~/energia/fase18-fv-vincoli && \
  /srv/energia/venv-fv18/bin/python -m fv_vincoli.econnextion --uscita /srv/energia/dati/fv_vincoli/econnextion.sqlite)
```

**C6 – Server**: proprietario dei file e pulizia dei temporanei:

```bash
sudo chown 1000:1000 /srv/energia/dati/fv_vincoli/progetti_via_*.sqlite /srv/energia/dati/fv_vincoli/impianti_fer_puglia.sqlite \
  /srv/energia/dati/fv_vincoli/econnextion.sqlite && rm -rf /srv/lavoro/fv_vincoli_tmp/progetti_via
```

**C7 – Server**: prova veloce (un terreno vicino a Cerignola, fasce fino a 10 km):

```bash
cd ~/energia/fase18-fv-vincoli && /srv/energia/venv-fv18/bin/python -m fv_vincoli.concorrenza 15.90 41.27 \
  /srv/energia/dati/fv_vincoli | head -60
```

Deve comparire `"disponibile": true`, una voce in `"fasce"` per ogni fascia con `stima_mw`, `econnextion`, `via` e
`puglia`, e in `"archivi"` le quattro fonti. Nessun titolo di progetto.

**C8 – Browser**: apri `https://eugenio.statocritico.it/fv-vincoli.html`, scegli un terreno in Puglia e premi «Analizza»:
nel terzo gruppo compaiono «Concorrenza sulla rete» (tabella per fascia) e la riga dell'IPC; scarica la relazione PDF e
controlla le stesse sezioni.

**C9 – Server (una volta al mese)**: aggiornamento. Ripeti C2 (con `--cache` su una cartella vuota, così le schede si
riscaricano), C3, C4, C6.
