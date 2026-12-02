# Fase 18 – Decisioni di Paolo del 02/12/2026 (D1–D19): procedura per il server

Ramo `claude/fv18-decisioni`. Cosa cambia sul server: il codice (rotte, relazione, pagina, registro) e **tre gruppi di
archivi**: i tre UCP del PPTR Puglia da ripartire con la tabella nuova (doline e reticolo RER passano a «esclude»), due
strati nuovi del PTPR dell'Emilia-Romagna (D15) e le fasce fluviali della variante PAI 2025 (GeoPackage dell'AdBPo, solo
elaborazioni). Il server non è stato toccato. Un'azione per passo.

## D0 – Codice aggiornato (server, dopo l'unione del coordinatore)
1. **Server**: `~/energia/fase4-server/aggiorna_da_github.sh` (copia anche `fase18-fv-vincoli` e ricostruisce l'api).
2. Deve finire senza «torna indietro»; `cat ~/.eugenio_versione` mostra il commit unito.

## D1 – UCP del PPTR con la tabella nuova (server, senza rete, 1–3 minuti)
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.puglia ripartisci-ucp --dest /srv/energia/dati/fv_vincoli`
   (legge il vecchio `pug_pptr_ucp.sqlite` se c'è ancora, altrimenti i tre archivi già costruiti, e li riscrive).
3. Deve comparire un JSON con `pug_pptr_ucp_esclude` (più di prima: ora con doline e reticolo RER),
   `pug_pptr_ucp_condiziona` (molti meno, solo aree a rischio archeologico e contesti nuovi; può essere `0`) e
   `pug_pptr_ucp_segnala`.
4. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/pug_pptr_ucp_condiziona.sqlite "SELECT tipo, COUNT(*) FROM elementi GROUP BY tipo"`
   → **nessuna** riga «UCP – Doline» o «UCP – Reticolo idrografico…».

## D2 – Strati nuovi dell'Emilia-Romagna (server, con rete, 5–20 minuti)
1. **Server**: `cd /srv/energia/eugenio/fase18-fv-vincoli`
2. **Server**: `sudo -u '#1000' /srv/energia/venv-fv18/bin/python -m fv_vincoli.regioni.emilia_romagna scarica --solo er_tutele_ptpr_sistemi er_tutele_ptpr_29 er_fasce_pai_var_a er_fasce_pai_var_b er_fasce_pai_var_c --tmp /srv/lavoro/fv_vincoli_tmp/er`
3. Deve comparire un JSON con `"elementi"` per ognuno dei cinque id (prova del 02/12/2026 sul GeoPackage: fasce A 32,
   B 886, C 373 poligoni prima della divisione in pezzi). Un «errore»: rilanciare solo quell'id.
4. **Server**: `ls -la /srv/energia/dati/fv_vincoli/er_tutele_ptpr_*.sqlite /srv/energia/dati/fv_vincoli/er_fasce_pai_var_*.sqlite`
   → file di proprietà 1000:1000 (se no: `sudo chown 1000:1000` sugli stessi file).
5. **Server**: `sqlite3 /srv/energia/dati/fv_vincoli/er_fasce_pai_var_a.sqlite "SELECT valore FROM info WHERE chiave='mostrabile'"`
   → `false` (licenza non dichiarata: solo elaborazioni).
6. Lo scarico cancella da solo `/srv/lavoro/fv_vincoli_tmp/er`.

## D3 – Prova (browser)
L'api legge gli archivi a ogni richiesta: non serve riavviarla.
1. **Browser**: https://eugenio.statocritico.it/api/fv-vincoli/info → ogni strato ha `origine_effetto` («legge» o
   «decisione»), `effetto_legge`, `norma_legge`, `bloccato`; non c'è più `vieta` né `nota_tetto`; c'è
   `"fascia_strade_senza_classifica_m": 20`; `er_fasce_pai_var_a` ha `"mostrabile": false` e `"pronto": true`.
2. **Browser**: pagina Fotovoltaico › Valutazione vincoli, «Personalizza gli effetti dei vincoli», gruppo Ambiente →
   accanto a «Rete Natura 2000» il lucchetto e «per legge condiziona (D.P.R. 357/1997 art. 5 …)»; nel menu l'opzione
   «da verificare (non sotto la legge)» è spenta.
3. **Browser**: Rimini foglio 73 particella 140, 900 kWp, «Analizza» → nel terzo blocco «Concorrenza sulla rete» non c'è
   più la colonna «Pesata»; c'è la tabella «Progetti in VIA per stato» con «Scadute*» ed «Esito non noto*» (se ci sono
   archivi VIA). «Scarica i numeri (CSV)» → nel file la sezione «Concorrenza sulla rete: progetti FV in iter per fascia».
4. **Browser**: «Scarica la relazione (PDF)» → nei «Parametri scelti» la riga «Fascia delle strade senza classifica
   (DBTR)»; sotto la tabella degli impianti esistenti la nota «* I numeri degli impianti FV esistenti includono dati
   TZ-SAM…» e nel piè di pagina «CC BY 4.0*» (o «CC BY-SA 4.0*»).
