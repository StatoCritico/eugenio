# Aggiornamento del 06/12/2026 – Correzione dei PDF e punto della parte B (vincoli FV)

> **Aggiornato alle 17:30**: #32 pubblicata (G1–G4 fatti); W1–W9 e W11 di B2 fatti; **W10 fermato dal sistema per
> memoria**: correzione nella #33 (`v2026.12.06b`), parte D in fondo.

Release **`v2026.12.06`**, ramo `claude/2026-12-06-pdf-colonne`, pull request **#32**. Sito invariato
(`?v=20261204a`), nessuna voce di Novità.

## 1. Dove siamo (06/12, 10:45)

| Cosa | Stato |
|---|---|
| #30 – vincoli FV, ENTSO-E, CTI, ISTAT (`v2026.12.04`) | ✅ unita e pubblicata il 05/12; parte A (P1–P8) fatta, 93 testi ISTAT rimessi |
| #31 – ENTSO-E, un mese in 599 non ferma lo scarico (`v2026.12.05`) | ✅ unita e pubblicata il 05/12; installata dalle 4:40 del 06/12 |
| #32 – PDF con testi lunghissimi (`v2026.12.06`) | ⏳ **da pubblicare**: parte A qui sotto |
| Parte B, **B1** (nucleo nazionale) | ✅ fatta il 05–06/12 (dettagli sotto) |
| Parte B, **B2–B7** | da fare: parte C qui sotto |
| Atlante meteo dettagliato (ramo `claude/2026-12-06-atlante-meteo`) | pronto, **non** in questa release: aspetta il via di Paolo |

**B1 – esito** (procedura `AGGIORNAMENTO_2026-12-04.md`, V1–V16):
- infrastrutture da OSM: 11 archivi, linee MT comprese (V7);
- impianti FV: OSM 6.976 impianti a terra (4,8 MB), TZ-SAM 4.549 (V8, V9);
- frane PAI: P4 148.294, P3 267.808, P2 387.312, P1 223.582, AA 33.088, esatti (V11);
- Natura 2000 14.155 elementi e aree protette 6.404 **dai ripieghi** (MASE e SITAP, solo elaborazioni): l'EEA rispondeva
  503 (V12, ancora 503 il 06/12 alle 10:26);
- carta d'uso del suolo ISPRA 2023 (199 MB); carta del consumo di suolo **non disponibile** (groupware ISPRA in 404) (V13);
- V15: 20 archivi pronti; V16: Rimini «da verificare», Gravina «non_idonea» (Natura 2000 di ripiego funziona).
- Trovato al V16 il difetto dei PDF corretto dalla #32.

Correzioni alla procedura del 04/12 fatte il 05/12 (già su `main`): cartelle della parte B a `ubuntu` durante il
lavoro (`chown 1000:1000` solo alla fine dei gruppi).

## 2. Parte A – Pubblicazione della #32

**Che cosa corregge**: la relazione PDF di un terreno di Rimini (12.475407, 44.079422) si fermava con «Not enough
horizontal space to render a single character», **anche nel sito**: in una tabella un testo lunghissimo senza spazi
lasciava alle colonne accanto meno di un carattere. Ora una parola conta al più 60 mm nel calcolo delle larghezze (la
spezza fpdf2) e la stima delle righe non scende sotto un carattere. Dalla riga di comando (`analizza --pdf`) un errore
del PDF non fa più perdere l'analisi. Prove: 73 passate con fpdf2 2.8.9 e 2.9.0, prova nuova
`test_pdf_tabella_con_parola_lunghissima`.

- **G1** – [Browser] Merge della pull request #32: https://github.com/StatoCritico/eugenio/pull/32
- **G2** – [Browser] Release `v2026.12.06` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.06&target=main&title=v2026.12.06%20%E2%80%93%20Relazione%20PDF%3A%20tabelle%20con%20testi%20lunghissimi&body=%2A%2ARelazione%20PDF%3A%20tabelle%20con%20testi%20lunghissimi%2A%2A%20%2806%2F12%2F2026%2C%20correzione%2C%20sito%20invariato%29%0A%0A-%20Fotovoltaico%20%E2%80%BA%20Valutazione%20vincoli%20per%20fotovoltaico%20a%20terra%3A%20la%20relazione%20PDF%20di%20alcuni%20terreni%20%28con%20un%20testo%20lunghissimo%20senza%20spazi%20in%20una%20tabella%29%20non%20si%20generava%3B%20ora%20s%C3%AC.%20Vale%20per%20tutti%20i%20report%20PDF%20di%20EuGEnio.%0A%0ADopo%20l%27installazione%3A%20passi%20G3%E2%80%93G4%20di%20AGGIORNAMENTO_2026-12-06.md.
- **G3** – [Server] Installazione subito (oppure niente: la installa da solo l'aggiornamento delle 4:40):

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.06`. Non va lanciato mentre gira un passo pesante della parte B (V7, V11, R4).
- **G4** – [Server] Prova della relazione dalla riga di comando (20–40 s):

  ```bash
  cd ~/energia/fase18-fv-vincoli && export DATI=/srv/energia/dati && .venv/bin/python -m fv_vincoli analizza --punto 12.475407,44.079422 --wfs --potenza 800 --cer --uscita /tmp/fv_r2.json --pdf /tmp/fv_r2.pdf > /tmp/g4.txt 2>&1; ls -lh /tmp/fv_r2.pdf; rm -f /tmp/fv_r2.json /tmp/fv_r2.pdf /tmp/g4.txt
  ```

  Deve comparire il file `/tmp/fv_r2.pdf` (qualche centinaio di kB). Facoltativo, dal browser:
  https://eugenio.statocritico.it/fv-vincoli.html, un clic sullo stesso punto di Rimini, «Analizza», poi «Scarica la
  relazione (PDF)».

## 3. Parte C – Seguito della parte B (server)

I passi sono in `AGGIORNAMENTO_2026-12-04.md`. Tre regole valgono per tutti i gruppi:
- **All'inizio di ogni gruppo** (e a ogni «Permission denied»):

  ```bash
  sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp
  ```

- comandi lunghi **dentro tmux** (`tmux attach -t fv18`, oppure `tmux new -s fv18`), e in ogni finestra nuova:

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati
  ```

- uscite lunghe in un file (`comando > ~/nome.txt 2>&1; tail -40 ~/nome.txt`), così non si perdono; in tmux si risale
  con **Ctrl+b** poi **[** (frecce o Pagina su, **q** per uscire).

I passi di «codice aggiornato» e del venv (W1–W3, U0, D0, C1) sono già fatti: saltarli.

| Gruppo | Che cosa | Da dove si parte | Tempo |
|---|---|---|---|
| **B2** | paesaggio, beni culturali (SITAP), IBA/Ramsar, alluvioni e IFFI ISPRA | W4 → W5 → W6 (mandare l'uscita a Claude) → W7–W9 (prove Murgia e Rimini, mandare le uscite) → W10 dopo il via di Claude → W11–W14 | ore |
| **B3** | Emilia-Romagna (51 strati, CC BY 4.0) | R1 (con il `chown` della regola sopra) → R2 → R3 → R4 (1–2 ore) → R5–R7 | 1–2 ore |
| **B4** | Puglia, Basilicata, Umbria | S1 → S2 → S3 → S4 (serve il browser sul PC per l'Umbria) → S5 | 1–2 ore |
| **B5** | iter e concorrenza (VIA MASE, ViaVas ER, anagrafe FER Puglia, Econnextion) | C2 (~1 ora) → C3 → C4 → C5 → C6 → C7 → C8 | ~1,5 ore |
| **B6** | UCP del PPTR Puglia in tre archivi | U1 (dopo S1 di B4) → U3 → U4 | minuti |
| **B7** | decisioni del 02/12 (UCP, PTPR, fasce PAI del Po) | D1 (dopo B6) → D2 → D3 | 5–20 minuti |
| **B-fine** | proprietario e spazio | `chown 1000:1000`, poi l'elenco degli strati con `"archivio": false` a Claude | minuti |

**Da rifare più avanti (B1-bis)**: V12 di nuovo quando l'EEA risponde (`curl -s -o /dev/null -w "%{http_code}\n"
https://sdi.eea.europa.eu/webdav/datastore/public/` → `200`): gli archivi EEA (CC BY 4.0, mostrabili sulla mappa)
prendono il posto di quelli di ripiego. V13 per il consumo di suolo quando torna il groupware ISPRA.

## 4. Altre cose rimaste per strada

- **ENTSO-E (E5 di `AGGIORNAMENTO_2026-12-05.md`)**: nessuna email «ENTSO-E: produzione per zona non scaricata» dopo le
  6:30; il numero dei file cresce: `ls /srv/energia/dati/entsoe/A75_*.json | wc -l`.
- **ISPRA**: la fase 16 manderà l'email «le fonti non rispondono da due mesi» (attesa, decisione del 04/12: si aspetta).
- **Lettere PEC dei vincoli FV**: pronte in `documenti/LETTERE_VINCOLI_FV_PRONTE_2026-12-04.md`, da spedire.
- **Atlante meteo dettagliato**: pronto sul ramo, si pubblica al via di Paolo.

## 5. Parte D – Correzione di W10 e ripresa (pull request #33, `v2026.12.06b`)

**Che cosa è successo**: W10 (paesaggio e beni culturali dal SITAP, tutta Italia) si è fermato alle 13:29 con
`Killed`: il sistema l'ha chiuso per mancanza di memoria mentre scaricava i boschi della **Basilicata** (un elemento da
130 MB; ogni pagina si leggeva tutta solo per contarne gli elementi). Prima erano già scaricati i grezzi di
`paesaggio_136`, `paesaggio_142_acque` e `paesaggio_142_boschi` nazionale (281.568 elementi). W11 (alluvioni, IFFI) è
riuscito: P3 35.621, P2 37.799, P1 36.258, IFFI 498.246.

**Correzione**: il numero degli elementi di ogni pagina si legge da `numberReturned`, in fondo alla risposta, senza
leggere il JSON.

- **D1** – [Browser] Merge della pull request #33: https://github.com/StatoCritico/eugenio/pull/33
- **D2** – [Browser] Release `v2026.12.06b` da questo collegamento già compilato, con **Publish release**:
  https://github.com/StatoCritico/eugenio/releases/new?tag=v2026.12.06b&target=main&title=v2026.12.06b%20%E2%80%93%20Vincoli%20FV%3A%20scarico%20degli%20strati%20senza%20esaurire%20la%20memoria&body=%2A%2AVincoli%20FV%3A%20scarico%20degli%20strati%20senza%20esaurire%20la%20memoria%2A%2A%20%2806%2F12%2F2026%2C%20correzione%20interna%2C%20sito%20invariato%29%0A%0A-%20Lo%20scarico%20degli%20strati%20del%20SITAP%20%28paesaggio%20e%20beni%20culturali%29%20non%20legge%20pi%C3%B9%20ogni%20pagina%20per%20contarne%20gli%20elementi%3A%20i%20boschi%20della%20Basilicata%2C%20con%20un%20elemento%20da%20130%20MB%2C%20portavano%20il%20server%20fuori%20memoria.%0A%0ADopo%20l%27installazione%3A%20parte%20D%20di%20AGGIORNAMENTO_2026-12-06.md.
- **D3** – [Server, finestra normale, fuori da tmux] installazione:

  ```bash
  ~/energia/fase4-server/aggiorna_da_github.sh --forza && cat ~/.eugenio_versione
  ```

  Ultima riga: `v2026.12.06b`.
- **D4** – [Server, in tmux] che cosa c'è già nei temporanei (i grezzi restano finché non si costruisce):

  ```bash
  cd ~/energia/fase18-fv-vincoli && export FV_VINCOLI_DATI=/srv/energia/dati/fv_vincoli FV_VINCOLI_TMP=/srv/lavoro/fv_vincoli_tmp DATI=/srv/energia/dati && sudo chown -R ubuntu:ubuntu /srv/energia/dati/fv_vincoli /srv/lavoro/fv_vincoli_tmp && ls /srv/lavoro/fv_vincoli_tmp; free -h
  ```

  Devono esserci almeno `paesaggio_136` e `paesaggio_142_acque`.
- **D5** – [Server, in tmux] scarico dei soli strati che mancano (lo scarico di uno strato ricomincia da capo, quindi si
  rifanno solo boschi e i successivi; ~1–2 ore):

  ```bash
  { .venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo paesaggio --strati paesaggio_142_boschi paesaggio_142_montagne paesaggio_142_umide paesaggio_142_usi_civici paesaggio_142_vulcani paesaggio_142_archeo && .venv/bin/python -m fv_vincoli.strati_ambiente scarica --gruppo beni_culturali; } > ~/d5.txt 2>&1; grep -E "non scaricato|Killed|Traceback" ~/d5.txt | head; tail -3 ~/d5.txt
  ```

  Nessuna riga «non scaricato», «Killed» o «Traceback» (se una fonte regionale non risponde, la riga compare ma gli
  altri strati vanno avanti: mandarla a Claude). Se D4 non mostra `natura2000`, `aree_protette`, `iba` e `ramsar`,
  scaricare anche `--gruppo ambiente` (Natura 2000 e aree protette restano dai ripieghi finché l'EEA dà 503).
- **D6** – [Server, in tmux] costruzione dei tre gruppi e riassunto:

  ```bash
  .venv/bin/python -m fv_vincoli.strati_ambiente costruisci --gruppo ambiente --gruppo paesaggio --gruppo beni_culturali --pulisci > ~/d6.txt 2>&1; python3 - <<'X'
  import json
  t=open('/home/ubuntu/d6.txt').read(); j=json.loads(t[t.rfind('\n{')+1:])
  for g,s in j.items():
      for k,v in s.items(): print(g, k, v.get('elementi'), v.get('mb'), v.get('ripiego',''), v.get('esito',''), v.get('errore',''))
  X
  ```

  Mandare l'elenco a Claude. Poi W12 (proprietario e pulizia), W13 e W14 nel browser, e si passa a B3.
