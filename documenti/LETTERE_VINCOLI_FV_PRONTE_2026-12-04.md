# Lettere vincoli FV – testi pronti per l'invio (04/12/2026)

Versione da spedire delle lettere di `LETTERE_VINCOLI_FV_2026-12-02.md` (dove ci sono le fonti di ogni indirizzo),
aggiornata il 04/12/2026:
- contatto nella firma: eugenio@statocritico.it;
- esempi numerici inventati tolti;
- lettera all'Autorità di bacino del Po allineata alla decisione del 04/12 sulle fasce;
- frase sulle condizioni Natura 2000 riformulata (l'area di scarico del MASE non risponde e il testo non si può allegare);
- indirizzi da verificare messi in copia.

**Come spedire**
- Le lettere 1, 2, 3, 5, 6 e 7 vanno **dalla tua casella PEC**: una PEC vale come tale solo se parte da una PEC.
- Copia l'oggetto e il testo così come sono, con le domande dentro il testo.
- Gli allegati non servono: ogni lettera offre di mandare un esempio di relazione su richiesta.
- La lettera 4 (TransitionZero) è un'email normale, in inglese.
- Dopo ogni invio, aggiungi una riga in `documenti/REGISTRO_INVII.md`, con data e numero di protocollo quando arriva la
  ricevuta.

| N. | Ente | A (PEC) | Copia |
|---|---|---|---|
| 1 | Ministero della Cultura – DG ABAP | dg-abap@pec.cultura.gov.it | dg-abap.servizio5@pec.cultura.gov.it, icr@pec.cultura.gov.it, is-cr@pec.cultura.gov.it, icri@pec.cultura.gov.it, ic-cd@pec.cultura.gov.it |
| 2 | MASE – DG USSA (Geoportale) | ussa@pec.mase.gov.it | tbm@pec.mase.gov.it |
| 3 | MASE – DG Valutazioni ambientali | va@pec.mase.gov.it | – |
| 4 | TransitionZero (email normale) | info@transitionzero.org | – |
| 5 | Regione Emilia-Romagna – Area VIA | vipsa@postacert.regione.emilia-romagna.it | – |
| 6 | Regione Puglia e Autorità di bacino dell'Appennino meridionale | servizio.energierinnovabili@pec.rupar.puglia.it, protocollo@pec.distrettoappenninomeridionale.it | sezioneautorizzazioniambientali@pec.rupar.puglia.it, dipartimento.ambiente.territorio@pec.rupar.puglia.it |
| 7 | Autorità di bacino distrettuale del fiume Po | protocollo@postacert.adbpo.it | – |

Note sugli indirizzi:
- Lettera 1: `dg-abap.servizio5@` (Servizio V) compare solo in un documento sul portale del MASE. Per l'ICR il sito
  dell'istituto e la scheda del MiC danno due indirizzi diversi, quindi li metto in copia tutti e due: se uno non
  esiste, arriva solo un avviso di mancata consegna.
- Lettera 6: non si sa chi gestisca oggi il SIT pugliese; il Dipartimento Ambiente in copia è il destinatario più
  probabile.

---

## 1. Ministero della Cultura – SITAP e Vincoli in Rete

**A**: dg-abap@pec.cultura.gov.it
**Copia**: dg-abap.servizio5@pec.cultura.gov.it; icr@pec.cultura.gov.it; is-cr@pec.cultura.gov.it; icri@pec.cultura.gov.it; ic-cd@pec.cultura.gov.it

**Oggetto**: Richiesta di informazioni sulla licenza d'uso dei servizi WFS/WMS del SITAP e dei dati di Vincoli in Rete per un progetto open source non commerciale (EuGEnio – eugenio.statocritico.it)

**Testo**

Alla Direzione generale Archeologia, belle arti e paesaggio, alla cortese attenzione del Servizio che gestisce il SITAP;
per conoscenza all'Istituto Centrale per il Restauro, all'Istituto centrale per la gestione dei rischi del patrimonio
culturale e all'Istituto centrale per il catalogo e la documentazione, per Vincoli in Rete.

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno (una particella
catastale), il servizio fa un primo controllo indicativo su:
- paesaggio;
- ambiente;
- pericolosità;
- aree idonee;
- cumulo con altri impianti.

Il risultato è una relazione PDF. Lo scopo è aiutare cittadini, Comuni e piccoli professionisti a capire in anticipo
dove guardare, non sostituire la verifica presso gli uffici competenti. La relazione lo dice in modo esplicito e
rimanda sempre al visualizzatore del Ministero e alle Soprintendenze.

Per la parte paesaggistica e culturale vorremmo usare due fonti, anche nelle copie presenti nel SITAP:
- i servizi WFS/WMS del SITAP, in particolare gli strati dei beni dichiarati di notevole interesse pubblico (art. 136),
  delle aree tutelate per legge (art. 142, comprese le zone altimetriche e gli usi civici) e dei siti UNESCO;
- i dati di Vincoli in Rete: beni culturali dichiarati e aree archeologiche vincolate.

Nelle pagine del Ministero e nei metadati INSPIRE non abbiamo trovato una licenza di riuso. I metadati dicono solo
«Nessuna limitazione al pubblico accesso», che riguarda l'accesso e non il riuso; per Vincoli in Rete la pagina chiede
di citare la fonte.

Finché la licenza non è chiarita, useremo questi strati così:
- **solo per elaborazioni automatiche**: la quota del terreno che ricade in un'area tutelata, la distanza dal bene più
  vicino, il nome e il riferimento del vincolo;
- **nessuna geometria viene servita, scaricata o disegnata**, né nella mappa né nel PDF;
- la mappa mostra soltanto l'area esclusa o condizionata con **un unico retino cumulativo**, da cui non si risale ai
  singoli strati;
- ogni esito riporta la fonte «Ministero della Cultura – SITAP» o «Vincoli in Rete – MiC» e l'avvertenza che la banca
  dati non è esaustiva e non ha valore certificativo.

Vi chiedo cortesemente di indicarci a quali condizioni possiamo usare questi dati:
1. Con quale licenza sono rilasciati i dati dei servizi WFS/WMS del SITAP e quelli di Vincoli in Rete? È possibile
   applicare una licenza aperta, preferibilmente CC BY 4.0 o IODL 2.0 (Linee guida AgID sulla valorizzazione del
   patrimonio informativo pubblico)?
2. In attesa di una licenza, ci confermate che possiamo usarli per elaborazioni automatiche (esiti, percentuali,
   distanze, nomi dei vincoli) con l'attribuzione indicata?
3. Con una licenza aperta, possiamo mostrare gli strati in mappa e nel PDF con attribuzione? Quale formula di citazione
   preferite, per il SITAP e per Vincoli in Rete?
4. Con quale frequenza vengono aggiornati i dati? C'è una data di aggiornamento per strato o per Regione che possiamo
   riportare nella relazione?
5. Ci confermate che la cartografia ha carattere ricognitivo e non certificativo, e che fanno fede i decreti e i piani
   paesaggistici? C'è un testo di avvertenza che preferite riportiamo?
6. Esiste un canale di scarico completo (file nazionali o per Regione) da usare al posto di molte richieste WFS? Nelle
   nostre prove del 30/11/2026 il servizio del SITAP non ha risposto e Vincoli in Rete ha risposto con errore 503.
7. Per Vincoli in Rete: a quale ufficio dobbiamo rivolgerci oggi per le questioni sui dati e sulla licenza?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione o mostrarvi la pagina
prima della pubblicazione.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 2. MASE – Direzione generale Uso sostenibile del suolo e delle acque (Geoportale nazionale)

**A**: ussa@pec.mase.gov.it
**Copia**: tbm@pec.mase.gov.it

**Oggetto**: Richiesta di informazioni sulla licenza d'uso dei servizi WFS del Geoportale nazionale (SIC/ZSC/ZPS, IBA, Ramsar, EUAP) e di un canale di scarico, per un progetto open source non commerciale (EuGEnio)

**Testo**

Alla Direzione generale Uso sostenibile del suolo e delle acque, Geoportale nazionale; per conoscenza alla Direzione
generale Tutela della biodiversità e del mare, per i siti Natura 2000, le IBA, le zone Ramsar e le aree protette EUAP.

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno, il servizio fa un primo
controllo indicativo dei vincoli (paesaggio, ambiente, pericolosità, aree idonee, cumulo) e produce una relazione PDF.
Non sostituisce le verifiche presso gli enti competenti e lo dice in modo esplicito.

Per la parte ambientale vorremmo usare i servizi WFS del Geoportale nazionale per:
- i siti Natura 2000 (SIC/ZSC/ZPS);
- le IBA;
- le zone umide Ramsar;
- le aree protette dell'Elenco ufficiale (EUAP).

Sulla licenza abbiamo trovato indicazioni diverse:
- le note legali del Geoportale (https://gn.mase.gov.it/portale/note-legali) dicono che i dati del servizio di Download
  sono rilasciati con licenza CC BY 4.0 e che i vincoli d'uso degli altri prodotti, compresi i servizi, sono nei
  rispettivi metadati, che non siamo riusciti a leggere;
- per i dati Natura 2000 dell'area di scarico del Ministero (https://download.mase.gov.it/Natura2000/) in passato erano
  indicate condizioni che limitavano l'uso a fini non commerciali e non consentivano distribuzione e modifiche; oggi
  quella pagina non risponde e non riusciamo a rileggerle;
- versioni precedenti delle note legali citavano CC BY-SA 3.0 IT e CC BY-NC-SA 3.0 IT.

Finché la licenza non è chiarita, useremo questi strati così:
- **solo per elaborazioni automatiche**: la distanza del terreno dal sito più vicino, la quota del terreno dentro
  un'area protetta, il nome del sito;
- **nessuna geometria viene servita, scaricata o disegnata**, né nella mappa né nel PDF;
- la mappa mostra soltanto l'area esclusa o condizionata con **un unico retino cumulativo**, da cui non si risale ai
  singoli strati;
- ogni esito riporta la fonte «MASE – Geoportale nazionale».

C'è poi un problema tecnico. Nelle nostre prove del 30/11/2026 i servizi WFS hanno risposto «Access Denied» alle
richieste automatiche, anche a ritmo molto basso (pagine da 500 elementi con pause di alcuni secondi), e in https con
errore 403. Per esempio `http://wms.pcn.minambiente.it/ogc?map=/ms_ogc/wfs/IBA.map`, e così `RAMSAR.map` e
`SIC_ZSC_ZPS.map`. Ci servirebbe un canale di scarico dei file completi, da aggiornare una o due volte l'anno, così da
non pesare sul servizio.

Vi chiedo cortesemente di rispondere alle domande seguenti:
1. Con quale licenza sono rilasciati i dati dei servizi WFS SIC/ZSC/ZPS, IBA, Ramsar ed EUAP? Vale anche per loro la
   CC BY 4.0 indicata nelle note legali per il servizio di Download?
2. Per i dati Natura 2000 valgono ancora condizioni d'uso limitate (solo fini non commerciali, divieto di distribuzione
   e modifiche)? Se sì, è possibile rilasciarli con una licenza aperta (CC BY 4.0 o IODL 2.0)?
3. In attesa di una licenza aperta, ci confermate che possiamo usarli per elaborazioni automatiche (esiti, percentuali,
   distanze, nomi dei siti) con l'attribuzione «MASE – Geoportale nazionale»?
4. Con una licenza aperta, possiamo mostrare gli strati in mappa e nel PDF? Quale formula di citazione preferite?
5. Quando sono stati aggiornati l'ultima volta gli strati IBA, Ramsar ed EUAP, e ogni quanto si aggiornano?
6. Il blocco «Access Denied» alle richieste automatiche è voluto? Esiste un canale di scarico (file GeoPackage o
   shapefile nazionali) o un modo per essere autorizzati (indirizzo, chiave, orari)?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione e una breve nota
tecnica sulle richieste fatte.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 3. MASE – Direzione generale Valutazioni ambientali (portale delle valutazioni ambientali)

**A**: va@pec.mase.gov.it

**Oggetto**: Richiesta di informazioni sulla licenza d'uso dei dati e metadati delle procedure di VIA/VAS pubblicati sul portale delle valutazioni ambientali e di un servizio di accesso ai dati, per un progetto open source non commerciale (EuGEnio – eugenio.statocritico.it)

**Testo**

Alla Direzione generale Valutazioni ambientali, alla cortese attenzione della Divisione V e del gruppo che gestisce il
sito https://va.mite.gov.it.

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno, il servizio fa un primo
controllo indicativo dei vincoli e della presenza di altri impianti nei dintorni, e produce una relazione PDF. Non
sostituisce le verifiche presso gli enti competenti e lo dice in modo esplicito.

Per la parte sulla concorrenza vorremmo usare i dati delle procedure di VIA e di verifica di assoggettabilità dei
progetti fotovoltaici e agrivoltaici pubblicati sul portale delle valutazioni ambientali (https://va.mite.gov.it):
- titolo;
- Regioni, Province e Comuni interessati;
- potenza, oggi ricavabile solo dal titolo;
- tipo e stato della procedura;
- date ed esito.

Ne ricaviamo **soltanto numeri aggregati**: quanti progetti e quanti MW per fascia di distanza dal terreno e per stato
della procedura. Non pubblichiamo l'elenco dei progetti, non conserviamo nomi di persone né di proponenti e rimandiamo
sempre alla scheda ufficiale sul vostro portale.

Sulla licenza non abbiamo trovato indicazioni. Il piè di pagina del portale riporta «Copyright M.A.T.T.M 2017. Tutti i
diritti riservati», mentre l'art. 52, comma 2, del Codice dell'amministrazione digitale (D.Lgs. 82/2005) considera
aperti i dati pubblicati dalle amministrazioni senza una licenza espressa. Finché la questione non è chiarita abbiamo
deciso di usare questi dati **solo per elaborazioni automatiche** e per totali aggregati, con l'attribuzione «MASE –
Portale delle valutazioni ambientali».

C'è anche un aspetto pratico: il portale non offre un'esportazione né un'API. Oggi l'unico modo di avere un quadro
nazionale è leggere le schede una per una: sono circa 1.700 schede di progetti fotovoltaici e agrivoltaici, che leggiamo
lentamente, con una pausa di almeno un secondo tra le richieste, solo per aggiornare il nostro archivio.
Un'esportazione o un servizio dedicato sarebbe più leggero per il vostro server e più affidabile per tutti. La Regione
Puglia, per esempio, ripubblica già con licenza CC BY 4.0 l'elenco delle procedure statali FER del suo territorio
(dati.puglia.it, dataset «impianti-proposti-via-fer»).

Vi chiedo cortesemente di rispondere alle domande seguenti:
1. Con quale licenza sono rilasciati i dati e i metadati delle procedure pubblicati sul portale (titolo, localizzazione,
   tipo, stato, date, esito, provvedimenti)? Il «Tutti i diritti riservati» del piè di pagina riguarda anche questi dati
   o solo il sito e i suoi contenuti editoriali?
2. È possibile pubblicare in modo esplicito una licenza aperta per questi dati, preferibilmente CC BY 4.0 o IODL 2.0,
   per esempio nelle note legali del portale o su dati.gov.it?
3. In attesa di una licenza, ci confermate che possiamo usarli per totali aggregati (numero di progetti e MW per fascia
   di distanza e per stato) con l'attribuzione indicata? Quale formula di citazione preferite?
4. È previsto un servizio di accesso (API, WFS) o un'esportazione massiva (CSV, XLSX, GeoPackage) delle procedure? Ci
   servirebbero almeno: codice e titolo, tipologia, Comuni, potenza, tipo di procedura, stato, esito, date di avvio e di
   conclusione, numero del provvedimento. Esistono geometrie dei progetti (aree di impianto, opere di connessione) oltre
   ai file allegati ai singoli progetti?
5. Con quale frequenza il portale viene aggiornato? Le schede chiuse da molti anni restano consultabili?
6. Ci sono condizioni o limiti per la lettura automatica delle schede (ritmo massimo, orari, identificazione del client)
   che preferite rispettiamo?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 4. TransitionZero – Solar Asset Mapper (email normale, in inglese)

**To**: info@transitionzero.org

**Subject**: Use of TZ-SAM in EuGEnio, a non-commercial open-source project – licence questions and access to recent releases

**Text**

Dear TransitionZero team,

I am writing on behalf of EuGEnio (https://eugenio.statocritico.it), a non-commercial, open-source project by Stato
Critico (Italy) that publishes free data and tools on energy and land use. The code is on GitHub
(https://github.com/StatoCritico/eugenio) under AGPL-3.0; the data and reports we produce are released under CC BY 4.0
with the citation "Source: EuGEnio – eugenio.statocritico.it".

We are building a page called "Constraints assessment for ground-mounted PV". For a given land parcel in Italy it runs
a first, indicative check of:
- landscape, environmental and hazard constraints;
- suitable areas;
- the cumulative presence of other PV plants.

It then produces a PDF report. For the cumulative part we would like to use the Solar Asset Mapper (TZ-SAM, DOI
10.5281/zenodo.11368204), released under CC BY-NC 4.0.

This is how we plan to use it:
- TZ-SAM polygons are kept in a separate archive, used only within EuGEnio, which is non-commercial (no fees, no ads,
  no paid services);
- we modify the data: polygons are shrunk by 10 m to remove the Sentinel-2 edge effect, merged with OpenStreetMap (ODbL)
  to avoid double counting and filtered (plants of at least 2,000 m²), and their capacity is re-estimated from the area;
  every change is documented in the report and in the public code, as your terms of use require;
- the report shows aggregated figures, obtained by summing OSM and TZ-SAM, such as the number of plants, hectares and
  estimated MWp within a given distance; it carries the attribution "TransitionZero Solar Asset Mapper (TZ-SAM),
  CC BY-NC 4.0" and a note on the non-commercial clause;
- on the map, TZ-SAM is an optional layer that the user can switch on, with the attribution.

Separately, for data sources without a declared open licence (from Italian ministries) we only compute results and show
the excluded area as a single combined hatch, from which individual layers cannot be reconstructed. TZ-SAM is not in
this group, since its licence is clear.

I would be grateful if you could answer the following questions:
1. Is the use described above (non-commercial project, aggregated figures summed with OSM, optional map layer with
   attribution) compatible with CC BY-NC 4.0?
2. Can the aggregated figures (number of plants, hectares, estimated MWp around a parcel) be published in reports
   released under CC BY 4.0, provided we keep the TZ-SAM attribution and the NC note? Or must the whole report carry the
   NC clause?
3. Your terms ask for a TransitionZero logo on visual content: is a text attribution on the map and in the PDF enough,
   or should we add the logo? Where can we find the logo files?
4. Could we have access to the 2025–2026 releases (Zenodo only holds Q1 2024)? Is registration through your website the
   only way, and may the downloaded files be kept on our server for the purposes above?
5. Would you consider granting EuGEnio a permission, or releasing the Italian subset, under a licence compatible with
   ODbL or CC BY 4.0, so that the merged archive with OpenStreetMap can be shared?
6. What citation do you prefer? The Zenodo page suggests "TransitionZero Solar Asset Mapper, TransitionZero, May 2024
   release".

I would be happy to send a sample report and a short note on the method if useful.

Kind regards,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 5. Regione Emilia-Romagna – Area valutazione impatto ambientale e autorizzazioni (ViaVas)

**A**: vipsa@postacert.regione.emilia-romagna.it

**Oggetto**: Richiesta di informazioni sulla licenza d'uso dei dati della banca dati ViaVas e di un servizio di accesso ai dati, per un progetto open source non commerciale (EuGEnio – eugenio.statocritico.it)

**Testo**

Alla Regione Emilia-Romagna, Direzione generale Cura del territorio e dell'ambiente, Settore Tutela dell'ambiente ed
economia circolare, Area Valutazione impatto ambientale e autorizzazioni.

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno, il servizio fa un primo
controllo indicativo dei vincoli e della presenza di altri impianti nei dintorni, e produce una relazione PDF. Per
l'Emilia-Romagna usiamo già molti dati regionali rilasciati con licenza CC BY 4.0, che citiamo come fonte: per esempio
il catasto delle aree percorse dal fuoco, l'inventario delle frane, il DBTR e i siti della Rete Natura 2000. Vi
ringraziamo per questa scelta.

Per la parte sulla concorrenza vorremmo usare anche le procedure di VIA e di verifica di assoggettabilità (screening)
dei progetti fotovoltaici e agrivoltaici pubblicate su ViaVas:
- titolo;
- Comune e altre localizzazioni;
- tipo di procedura e stato;
- decisioni, esito e date.

Ne ricaviamo **soltanto numeri aggregati**: quante procedure e quanti MW per fascia di distanza dal terreno e per
stato. Non pubblichiamo l'elenco dei progetti, non conserviamo nomi di persone o di proponenti e rimandiamo sempre alla
scheda su ViaVas.

Su ViaVas non abbiamo trovato una licenza dei dati. In attesa di un chiarimento li usiamo **solo per elaborazioni
automatiche** e per totali aggregati, con l'attribuzione «Regione Emilia-Romagna – ViaVas». C'è anche un aspetto
pratico: non esistono un'esportazione né un servizio. Oggi le circa 290 procedure fotovoltaiche vanno lette scheda per
scheda attraverso il modulo di ricerca, e alcune schede rispondono con errore 500. Un'esportazione o un servizio
sarebbe più leggero per il vostro server e più affidabile.

Vi chiedo cortesemente di rispondere alle domande seguenti:
1. Con quale licenza sono rilasciati i dati e i metadati delle procedure pubblicati su ViaVas?
2. È possibile pubblicare in modo esplicito una licenza aperta, preferibilmente CC BY 4.0 come per gli altri dati
   ambientali della Regione (o IODL 2.0), per esempio nella pagina di ViaVas o nel catalogo dei dati aperti regionale?
3. In attesa di una licenza, ci confermate che possiamo usarli per totali aggregati (numero di procedure e MW per fascia
   di distanza e per stato) con l'attribuzione indicata? Quale formula di citazione preferite?
4. È previsto un servizio di accesso (API, WFS) o un'esportazione massiva (CSV, XLSX, GeoPackage) delle procedure? Ci
   servirebbero almeno: codice e titolo, tipo di procedura, Comuni, potenza, stato, esito, date di avvio e di
   conclusione, numero dell'atto conclusivo. Esistono geometrie dei progetti (per esempio nel sistema regionale o dalle
   istruttorie Arpae) che possano essere pubblicate?
5. Le procedure di competenza statale (VIA ministeriali) e quelle istruite da Arpae compaiono tutte in ViaVas, o ce ne
   sono altre da cercare altrove?
6. Ci sono condizioni o limiti per la lettura automatica delle schede (ritmo massimo, orari) che preferite rispettiamo?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 6. Regione Puglia – Sezione transizione energetica, e Autorità di bacino distrettuale dell'Appennino meridionale

**A**: servizio.energierinnovabili@pec.rupar.puglia.it; protocollo@pec.distrettoappenninomeridionale.it
**Copia**: sezioneautorizzazioniambientali@pec.rupar.puglia.it; dipartimento.ambiente.territorio@pec.rupar.puglia.it

**Oggetto**: Richiesta di informazioni sulla licenza d'uso dell'anagrafe degli impianti FER e degli strati del SIT (aree non idonee R.R. 24/2010, PAI) e di un servizio WFS, per un progetto open source non commerciale (EuGEnio – eugenio.statocritico.it)

**Testo**

Alla Regione Puglia, Sezione transizione energetica, e all'Autorità di bacino distrettuale dell'Appennino meridionale
per la parte relativa al PAI; per conoscenza alla Sezione Autorizzazioni ambientali e al Dipartimento Ambiente,
paesaggio e qualità urbana.

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno, il servizio fa un primo
controllo indicativo di paesaggio, ambiente, pericolosità, aree idonee e cumulo con altri impianti, e produce una
relazione PDF. Non sostituisce le verifiche presso gli uffici competenti e lo dice in modo esplicito.

Per la Puglia usiamo già due fonti con licenza aperta, e vi ringraziamo per entrambe le scelte:
- gli strati del PPTR pubblicati sul SIT, che i metadati rilasciano con licenza IODL 2.0 e che quindi mostriamo in mappa
  con l'attribuzione;
- l'elenco delle procedure statali FER che la Regione ripubblica in CC BY 4.0 su dati.puglia.it.

Vorremmo usare anche tre strati del SIT, per i quali la licenza non è indicata:
- l'**anagrafe degli impianti FER** (servizio `Operationals/ImpiantiFERDGR2122`; scheda dei metadati
  r_puglia:f7189d9b-d639-4594-9b15-8ad06eb14435, licenza «Nessuno»). Su dati.gov.it compare la CC BY 4.0, ma come
  licenza del catalogo dei metadati, non del dato. Ne ricaviamo numeri ed ettari di impianti realizzati, autorizzati e
  in valutazione per fascia di distanza;
- le **aree non idonee del R.R. 24/2010** (servizio `Operationals/FERAreeNonIdonee`; metadati
  r_puglia:13af9210-2f6a-4c75-8923-568bbec48f58, licenza «Nessuno»);
- gli strati del **PAI** presenti nello stesso servizio: pericolosità idraulica e geomorfologica, rischio.

Finché la licenza non è chiarita, useremo questi strati così:
- **solo per elaborazioni automatiche**: la quota del terreno che ricade in un'area non idonea ai sensi del R.R.
  24/2010, il numero e gli ettari degli impianti entro una certa distanza;
- **nessuna geometria viene servita, scaricata o disegnata**;
- la mappa mostra soltanto l'area esclusa o condizionata con **un unico retino cumulativo**;
- ogni esito riporta la fonte «Regione Puglia – SIT».

Sul piano tecnico, i servizi sono pubblicati come ArcGIS REST (MapServer) e non come WFS. Nelle nostre prove il
parametro di paginazione `resultOffset` viene ignorato e il server chiude talvolta la connessione, per cui lo scarico
completo dell'anagrafe richiede molte richieste ripetute.

Vi chiedo cortesemente di rispondere alle domande seguenti:
1. Con quale licenza sono rilasciati l'anagrafe degli impianti FER (D.G.R. 2122/2012, anche `ImpiantiFER` e
   `ImpiantiFERNotDGR2122`) e lo strato delle aree non idonee del R.R. 24/2010?
2. È possibile pubblicarli con una licenza aperta, come già avviene per il PPTR (IODL 2.0) o con CC BY 4.0, indicandola
   nei metadati RNDT?
3. Per gli strati del PAI presenti nel SIT (date 2019–2022), chiediamo alla Regione e all'Autorità di bacino
   distrettuale dell'Appennino meridionale:
   - con quale licenza sono rilasciati?
   - sono la versione vigente o una copia da aggiornare?
   - l'Autorità pubblica la versione vigente di PAI e PGRA per la Puglia come servizio WFS o scarico vettoriale, con una
     licenza aperta?
4. In attesa di una licenza, ci confermate che possiamo usarli per elaborazioni automatiche e totali aggregati con
   l'attribuzione «Regione Puglia – SIT»? Quale formula di citazione preferite?
5. È previsto un servizio WFS (o uno scarico completo in GeoPackage o shapefile) per questi strati, con i campi di stato
   dell'impianto e della pratica autorizzativa, la potenza e le date?
6. Con quale frequenza vengono aggiornati l'anagrafe e lo strato delle aree non idonee? C'è una data di aggiornamento
   che possiamo riportare nella relazione?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it

---

## 7. Autorità di bacino distrettuale del fiume Po – fasce fluviali della variante PAI 2025

**A**: protocollo@postacert.adbpo.it

**Oggetto**: Fasce fluviali del Progetto di variante al PAI Po (Delibera CIP n. 13/2025) per Reno, Bacini romagnoli e Marecchia-Conca: conferma del file vettoriale, della licenza e richiesta di pubblicazione come servizio WFS – progetto open source non commerciale EuGEnio

**Testo**

Gentili responsabili,

scrivo per EuGEnio (https://eugenio.statocritico.it), un progetto open source e non commerciale di Stato Critico che
pubblica dati e strumenti gratuiti sull'energia e sul territorio. Il codice è su GitHub
(https://github.com/StatoCritico/eugenio) con licenza AGPL-3.0; i dati e le relazioni prodotte sono rilasciati con
licenza CC BY 4.0 e la citazione «Fonte: EuGEnio – eugenio.statocritico.it».

Stiamo preparando la pagina «Valutazione vincoli per fotovoltaico a terra». Dato un terreno, il servizio fa un primo
controllo indicativo dei vincoli e produce una relazione PDF, che rimanda sempre agli strumenti ufficiali. Per
l'Emilia-Romagna la pericolosità idraulica e geologica viene dai dati della vostra Autorità pubblicati sul GeoNode
(https://webgis.adbpo.it):
- PGRA vigente e del III ciclo;
- rischio R1–R4;
- dissesti della variante PAI 2025;
- aree PS267;
- fasce fluviali del PAI Po.

Vi ringraziamo in modo particolare per aver dichiarato in ciascun dataset la licenza **CC BY 4.0**. Ci permette di
mostrare questi strati in mappa e nel PDF con l'attribuzione «Autorità di bacino distrettuale del fiume Po», cosa che
per molti altri dati pubblici non è ancora possibile.

Le fasce fluviali pesano molto nella valutazione: nella nostra lettura la fascia A esclude l'impianto, mentre le fasce B
e C lo condizionano, cioè l'impianto è ammesso con le verifiche idrauliche richieste. Per le aree del PGRA del III ciclo
la relazione riporta anche le misure temporanee di salvaguardia (Delibera CIP n. 11/2025 e Decreto del Segretario
Generale n. 4/2026).

Per Reno, Bacini romagnoli e Marecchia-Conca le fasce sono quelle del Progetto di variante al PAI Po adottato con la
Delibera CIP n. 13 del 18/12/2025 e soggette a misure temporanee di salvaguardia. Sul GeoNode e nel servizio WFS non le
abbiamo trovate. Nella cartella della variante
(https://www.adbpo.it/PAI/PAI_PROG_VARIANTE_2026/Tavole_delle_fasce_fluviali_PAI/), accanto alle tavole PDF, c'è il file
`PAI_Po_FasceFluviali.gpkg` (29/01/2026), con le fasce A, B e C e i relativi limiti.

Prima di usarlo vorremmo essere sicuri di farlo correttamente. Finché non avremo la vostra conferma lo useremo solo per
elaborazioni, accanto alle fasce vigenti, con la dicitura «Progetto di variante PAI 2025 – in salvaguardia». Vi chiedo
per questo un breve riscontro sulle domande seguenti:
1. Il file `PAI_Po_FasceFluviali.gpkg` corrisponde alle tavole delle fasce fluviali adottate con la Delibera CIP n.
   13/2025, e può essere usato come loro versione vettoriale? In caso di differenze, fanno fede le tavole PDF?
2. Al file si applica la stessa licenza CC BY 4.0 dichiarata per i dataset del GeoNode? Nella cartella non abbiamo
   trovato un'indicazione di licenza né i metadati.
3. È prevista la pubblicazione delle fasce della variante nel GeoNode e nel servizio WFS, come per le fasce vigenti
   (`paipo_fascia{a,b,c}_dis_fiume_vigente`) e per i dissesti della variante (`dissesto_versante_20260127`), con i
   metadati e una data di riferimento? Il campo `DATAAPP` del file è vuoto.
4. Le fasce della variante riguardano solo i corsi d'acqua presenti nel file, o ne sono previste altre (per esempio
   Fissero-Tartaro-Canalbianco, o il reticolo secondario)?
5. Dopo le osservazioni e l'approvazione definitiva, come e dove saranno pubblicati gli aggiornamenti? Ci sono modifiche
   già note rispetto alla versione adottata?
6. Quale formula di citazione preferite per le fasce della variante e per gli altri strati del GeoNode?

Resto a disposizione per qualunque chiarimento e, se utile, per inviarvi un esempio di relazione con le fasce fluviali
in mappa e l'attribuzione.

Cordiali saluti,

Paolo Bianco – Stato Critico
https://eugenio.statocritico.it
eugenio@statocritico.it
