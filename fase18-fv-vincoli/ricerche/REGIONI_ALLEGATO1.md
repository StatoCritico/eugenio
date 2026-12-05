# Allegato 1 – verifica di piano paesaggistico, Autorità di bacino e leggi sulle aree idonee (02/12/2026)

Decisione di Paolo del 02/12/2026: per le 16 regioni senza modulo regionale (Piemonte, Valle d'Aosta, Lombardia,
Trentino-Alto Adige, Veneto, Friuli-Venezia Giulia, Liguria, Toscana, Marche, Lazio, Abruzzo, Molise, Campania, Calabria,
Sicilia, Sardegna) e per la Basilicata i testi dell'Allegato 1 su piano paesaggistico e Autorità di bacino erano scritti da
conoscenze generali. Qui la verifica sulle fonti ufficiali (siti delle Regioni e delle Province autonome, bollettini,
Ministero della cultura, Autorità di bacino distrettuali, Gazzetta Ufficiale, Corte costituzionale) fatta con ricerche web
il **02/12/2026** (data di lettura di tutte le fonti qui sotto, salvo dove scritto). Parafrasi, niente citazioni lunghe.

Risultato nel codice: `fv_vincoli/allegati.toml` (blocchi `[[regione]]`, campo nuovo **`ancora_da_verificare`**: vuoto
se tutto è confermato da una fonte ufficiale, altrimenti dice che cosa manca), `allegati.py` (lo passa in
`legislazione.ancora_da_verificare`), `fase4-server/servizio/fv_vincoli_relazione.py` (l'avvertenza del PDF non dice più
«informazioni generali»: stampa «Da verificare presso la Regione: …» solo per quello che manca).

Legenda: **art. 143** = piano approvato d'intesa con il Ministero ai sensi del Codice; **vecchio regime** = piano
anteriore al Codice o non copianificato; AdB = Autorità di bacino distrettuale; CIP = Conferenza istituzionale permanente.

## 1. Tabella di sintesi

| Regione | Piano paesaggistico | Autorità di bacino e piani | Legge aree idonee (02/12/2026) | Ancora da verificare |
|---|---|---|---|---|
| Piemonte | **art. 143**: Ppr, D.C.R. 233-35836 del 03/10/2017 (BU 42 del 19/10/2017) | Po: PAI (DPCM 24/05/2001), PGRA II (DPCM 01/12/2022); salvaguardia nuove aree allagabili (CIP 10–11/2025) | L.R. 15/2026 in vigore, non impugnata | — |
| Valle d'Aosta | vecchio regime: PTP, L.R. 13/1998 | Po (applicato secondo Statuto) | L.R. 24/2025 (vecchio art. 20) | testo L.R. 24/2025; ambiti inedificabili |
| Lombardia | vecchio regime: PPR 2010 (D.C.R. 951/2010) vigente fino al piano copianificato; protocollo con MiC–MASE D.G.R. 4041/2025; nuovo PTR (D.C.R. 1157/2025) non lo sostituisce | Po | L.R. 10/2026 in vigore, non impugnata | testo ufficiale L.R. 10/2026 (letta su copia) |
| Trentino-Alto Adige | Trento: PUP, L.P. 5/2008 (Carta del paesaggio); Bolzano: L.P. 9/2018, piani paesaggistici comunali | Alpi orientali e Po | Trento: L.P. 4/2022 all. B modificato da L.P. 6/2026 art. 56, in vigore 08/08/2026; Bolzano: nessuna | piani delle zone di pericolo di Bolzano |
| Veneto | nessun piano art. 143: PTRC 2020 (D.C.R. 62/2020) senza valenza paesaggistica; variante I stralcio in copianificazione (doc. preliminare D.G.R. 759/2024), non adottata | Alpi orientali (PGRA DPCM 01/12/2022; mappe in salvaguardia CIP 12/2025) e Po (variante PAI CIP 13/2025) | DDL Giunta 28/07/2026 in Consiglio; PIZAT adottato (D.G.R. 798/2026) | PPRA Arco costiero |
| Friuli-Venezia Giulia | **art. 143**: PPR, D.P.Reg. 0111/Pres del 24/04/2018 (BUR 19 del 09/05/2018), variante 01/2023 | Alpi orientali: PGRA (DPCM 01/12/2022) sostituisce la parte idraulica; PAI per frane e valanghe; mappe in salvaguardia (CIP 12 del 18/12/2025) | L.R. 2/2025 (vecchio art. 20) | estremi dei PAI frane/valanghe |
| Liguria | vecchio regime: PTCP 1990; nuovo PPR in elaborazione con MiC (protocollo 17/07/2017) | Appennino settentrionale (PGRA; PAI dissesti DPCM 29/01/2026) e Po (versante padano) | L.R. 12/2026 in vigore dal 22/10/2026; CdM non ancora (termine inizio dicembre) | testo su BURL; PAI dissesti vs piani di bacino liguri; estremi PTCP |
| Toscana | **art. 143**: PIT-PPR, D.C.R. 37 del 27/03/2015 | Appennino settentrionale: PGRA; **PAI dissesti** adottato CIP 39/2024, approvato DPCM 29/01/2026 (G.U. 75 del 31/03/2026) | PdL 35 approvata 25/11/2026, non pubblicata | pubblicazione legge; PAI frana sostituiti |
| Marche | vecchio regime: PPAR 1989; nuovo PPR (L.R. 19/2023) in elaborazione | Appennino centrale (**PAI distrettuali frane e idraulico adottati 26/05/2026**, salvaguardia) e Po (Conca-Marecchia) | **in vigore L.R. 4/2024** (transitoria, vecchio art. 20); PdL Giunta 19/10/2026 che la abroga | estremi PPAR; numero PdL |
| Lazio | **art. 143**: PTPR, D.C.R. 5 del 21/04/2021 (BURL 56 del 10/06/2021), accordo MiC 27/05/2021; rettifiche fino a D.G.R. 1078/2025 e 183/2026 | Appennino centrale (PAI Tevere, variante NTA DPCM 04/06/2025; PAI distrettuali adottati 26/05/2026) e meridionale (Liri-Garigliano) | nessuna legge | — |
| Abruzzo | vecchio regime: PRP 1990; nuovo piano sospeso | Appennino centrale (PAI distrettuali adottati 26/05/2026) e meridionale (Trigno) | L.R. 9/2026 mod. L.R. 34/2026; CdM non ancora | estremi PRP; testi su BURA |
| Molise | vecchio regime: 8 PTPAAV (L.R. 24/1989) | Appennino meridionale: PAI ex AdB, PGRA | proposta della Giunta 2026 (fonte secondaria) | estremi PTPAAV; PdL |
| Campania | nessun piano art. 143: PPR in elaborazione con MiC; stralcio Ischia adottato; restano piani paesistici d'ambito e PUT sorrentino-amalfitano | Appennino meridionale | nessuna legge | data stralcio Ischia; elenco PTP |
| Basilicata | **NON approvato né adottato**: progetto di piano approvato come documentazione tecnica (D.G.R. 814 del 30/11/2023), VAS in corso | Appennino meridionale | nessuna legge | piani di area vasta L.R. 3/1990 |
| Calabria | QTRP a valenza paesaggistica, D.C.R. 134 del 01/08/2016 (BURC 84 del 05/08/2016); 16 piani d'ambito in copianificazione | Appennino meridionale | PdL 116 (vecchio art. 20) | stato piani d'ambito; estremi PAI |
| Sicilia | piani per ambiti provinciali (competenza esclusiva): approvati TP1, CL, SR, RG, AG, TP2-3 (D.A. 18/GAB 01/04/2026); adottati CT, ME9; Palermo adottato 10/06/2026 e poi ritirato (annuncio); **NdA modificate dal D.A. 25/GAB 10/06/2026** | AdB distretto Sicilia: PAI (NdA D.P.Reg. 9/2021) aggiornato di continuo, PGRA | L.R. 21/2026 in vigore, non impugnata | revoca formale D.A. 24/2026; testo su GURS |
| Sardegna | PPR 2006 ambiti costieri (D.G.R. 36/7 del 05/09/2006), non art. 143; revisione avviata nel 2026 | AdB regionale: PAI (D.P.G.R. 67/2006), PSFF, PGRA II (DPCM 01/12/2022); **variante PAI frane adottata in via definitiva 16/12/2025** (salvaguardia) | L.R. 20/2024 in parte illegittima; nessuna legge sull'11-bis | approvazione della variante PAI frane |

## 2. Dettaglio per regione, con fonti

### Piemonte
- **Piano paesaggistico**: Ppr approvato con D.C.R. 233-35836 del 03/10/2017 sulla base dell'Accordo MiBAC–Regione del
  14/03/2017; in vigore dal giorno dopo il BU n. 42 del 19/10/2017 (s.o. 1). Regolamento D.P.G.R. 4/R del 22/03/2019;
  ultima delibera di aggiornamento letta D.G.R. 8-2423 del 13/04/2026.
  Fonti: https://www.regione.piemonte.it/web/node/1245 ;
  https://www.regione.piemonte.it/governo/bollettino/abbonati/2026/15/attach/dgr_02423_1050_13042026.pdf
- **Bacino**: AdBPo; PAI Po (CI 18/2001, DPCM 24/05/2001), PAI Delta (DPCM 13/11/2008), PGRA 2015–2021 (DPCM
  27/10/2016), PGRA II ciclo (CIP 5/2021, DPCM 01/12/2022), variante di coordinamento PAI–PGRA (DPCM 22/02/2018).
  Delibera CIP **10/2025** (18/12/2025): presa d'atto del riesame delle mappe del PGRA ai soli fini comunitari; Delibera CIP
  **11/2025**: misure temporanee di salvaguardia sulle nuove aree allagabili, dal giorno dopo la pubblicazione delle mappe
  con decreto del Segretario generale, fino al progetto di PGRA 2027–2033 (Valle d'Aosta e Trento secondo i propri
  ordinamenti). Fonte (copia comunale della delibera 11/2025):
  https://baranzate-api.municipiumapp.it/s3/501/allegati/cip_11_2025_misure_temp_salvaguardia.pdf
- **Legge**: invariata (L.R. 15/2026, BU 29/2026). Nessuna novità dopo il 30/11.

### Valle d'Aosta
- **Piano paesaggistico**: PTP approvato con L.R. 10/04/1998 n. 13 (BUR n. 32 del 28/07/1998), piano urbanistico-
  territoriale con specifica considerazione dei valori paesistici; nessun piano copianificato trovato.
  Fonte: https://gestionewww.regione.vda.it/amministrazione/leggi/bollettino_ufficiale_new/archive/1998/32-1998-1.pdf
- **Bacino**: AdBPo (vedi Piemonte). **Legge**: invariata (L.R. 24/2025, fonte secondaria).

### Lombardia
- **Piano paesaggistico**: PPR, sezione del PTR, approvato con D.C.R. 951 del 19/01/2010; resta vigente fino al piano
  copianificato; protocollo d'intesa Regione–MiC–MASE per il riavvio (D.G.R. 4041 del 10/03/2025). Revisione generale del
  PTR approvata con D.C.R. 1157 del 18/11/2025 (BURL n. 50 dell'11/12/2025; avviso «in vigore» del 28/01/2026): non
  sostituisce la componente paesaggistica del 2010. **Correzione** rispetto al testo del 30/11 («stato dell'adeguamento da
  verificare»).
  Fonti: https://www.regione.lombardia.it/ambiente-e-territorio/paesaggio/piano-paesaggistico-regionale-ppr ;
  https://www.regione.lombardia.it/ambiente-e-territorio/pianificazione-territoriale/pianificazione-regionale/in-vigore-nuovo-piano-territoriale-regionale-ptr
- **Bacino**: AdBPo. **Legge**: invariata (L.R. 10/2026, letta su copia del BURL).

### Trentino-Alto Adige
- **Trento**: PUP approvato con L.P. 27/05/2008 n. 5 (BUR 10/06/2008, in vigore 26/06/2008), con Carta del paesaggio e
  carta delle tutele paesistiche; Carta di sintesi della pericolosità (CSP) elemento del PUP.
  Fonti: https://www.provincia.tn.it/Amministrazione/Documenti/Piano-urbanistico-provinciale-aggiornamenti-e-varianti ;
  https://www.provincia.tn.it/Argomenti/Territorio-urbanistica-ed-edilizia/Urbanistica/Pianificazione-urbanistica
- **Bolzano**: L.P. 10/07/2018 n. 9 «Territorio e paesaggio» (modificata da L.P. 1/2026 e 7/2026); vincoli posti con il
  piano paesaggistico di ciascun comune (metadati del geocatalogo provinciale). Questione di legittimità sulla tutela degli
  «insiemi» (ordinanza TAR Bolzano 07/07/2026, reg. ord. 158/2026).
  Fonti: https://demo-geonetwork1.civis.bz.it/geonetwork/srv/api/records/p_bz:TerritorialPlans:LandscapePlan ;
  https://www.cortecostituzionale.it/scheda-ordinanza/2026/158
- **Legge**: Trento L.P. 4/2022, allegato B integrato dall'art. 56 della L.P. 07/08/2026 n. 6, **in vigore dall'08/08/2026**
  (circolare dell'assessore del 12/08/2026: confermato su fonte ufficiale; prima solo fonte secondaria). Bolzano: nessuna
  legge trovata.
  Fonte: https://www.provincia.tn.it/Amministrazione/Documenti/Circolare-assessore-Gottardi-12-agosto-2026
- **Bacino**: Alpi orientali (Adige, Brenta) e Po (Sarca-Mincio, Chiese).

### Veneto
- **Piano paesaggistico**: PTRC 2020 (D.C.R. 62 del 30/06/2020, BUR 107 del 17/07/2020) privo della specifica
  considerazione dei valori paesaggistici; protocollo MiC–Regione dell'11/11/2022; variante I stralcio (beni
  paesaggistici) avviata con D.G.R. 745/2023, documento preliminare e rapporto ambientale preliminare con D.G.R. 759 del
  02/07/2024; nel 2025 la Regione annunciava l'adozione «entro l'estate», non trovata al 02/12/2026.
  Fonti: https://www.regione.veneto.it/web/ptrc/ptrc-variante-con-specifica-considerazione-dei-valori-paesaggistici-i-stralcio ;
  https://www.regione.veneto.it/web/ptrc/ptrc-2020
- **Bacino**: Alpi orientali (CIP n. 12 del 18/12/2025: mappe PGRA riesaminate adottate in salvaguardia, art. 65 cc. 7–8)
  e Po (CIP n. 13 del 18/12/2025: progetto di variante al PAI Po esteso a Reno, Romagnoli, Conca-Marecchia e
  Fissero-Tartaro-Canalbianco; decreto SG AdBPo 4/2026 del 19/01/2026).
  Fonte: https://www.regione.veneto.it/web/ambiente-e-territorio/pianificazione-bacino
- **Legge**: DDL della Giunta del 28/07/2026 (comunicato regionale) non ancora approvato; PIZAT adottato con D.G.R. 798 del
  28/07/2026 (BUR 110 dell'11/08/2026). Fonte: https://www.regione.veneto.it/article-detail?articleId=14400165

### Friuli-Venezia Giulia
- **Piano paesaggistico**: PPR approvato con D.P.Reg. 0111/Pres del 24/04/2018 (s.o. 25 al BUR 19 del 09/05/2018, efficace
  dal 10/05/2018) previo accordo MiBAC–Regione del 14/03/2018; variante 01/2023; accordo di attuazione MiC–Regione del
  26/10/2021; regolamento di conformazione modificato con D.P.Reg. 031/Pres del 28/03/2025.
  Fonti: https://www.regione.fvg.it/rafvg/cms/RAFVG/ambiente-territorio/pianificazione-gestione-territorio/FOGLIA21/ ;
  https://sabapfvg.cultura.gov.it/wp-content/uploads/2021/10/2021_10_26-ACCORDO-ATTUAZIONE-PPR-signed.pdf
- **Bacino**: Alpi orientali; PGRA primo aggiornamento DPCM 01/12/2022 (ha fatto cessare i piani per la sicurezza
  idraulica; per frane e valanghe restano i PAI, per esempio il PAI «4 bacini»); PGA DPCM 07/06/2023.
  Fonte: parere AdB del 10/03/2026 in un procedimento regionale,
  https://lexview-int.regione.fvg.it/serviziovia/documentazione/SCR2073/DOCUMENTAZIONE%20ISTRUTTORIA/2026-03-10%20AUTORITA%20DI%20BACINO%20DISTRETTUALE%20DELLE%20ALPI%20ORIENTALI.PDF
- **Legge**: invariata (L.R. 2/2025).

### Liguria
- **Piano paesaggistico**: PTCP approvato nel 1990; protocollo MiBACT–MATTM–Regione del 17/07/2017 per il nuovo PPR; un
  accordo MiC–Regione del 2025 dice che l'elaborazione è ancora in corso.
  Fonte: https://ordinearchitetti.ge.it/wp-content/uploads/2025/12/signed_A12025AM9557S05LIGURIAAccordoMicRegioneart8bisLR4909signed1.pdf
- **Bacino**: Appennino settentrionale (bacini regionali liguri, Magra) e Po. Vedi Toscana per il PAI dissesti.
- **Legge**: L.R. 05/10/2026 n. 12, testo promulgato letto su copia
  (https://www.rinnovabili.it/wp-content/uploads/2026/10/Aree-Idonee-Liguiria-Versione-Promulgata.doc.pdf). Il comunicato
  del CdM n. 198 del 18/11/2026 non la esamina; con BURL del 07/10/2026 il termine di 60 giorni scade intorno al 06/12/2026.

### Toscana
- **Piano paesaggistico**: PIT-PPR, D.C.R. 37 del 27/03/2015 (citato in D.C.R. 63/2025, progetto di paesaggio Lunigiana).
  Fonte: https://www.regione.toscana.it/documents/d/guest/dcr_63_2025-pdf
- **Bacino**: Appennino settentrionale. **Novità** (non nei testi del 30/11): **PAI dissesti geomorfologici del distretto**
  adottato con Delibera CIP 39 del 28/03/2024 (salvaguardia Delibera 40/2024), **approvato con DPCM 29/01/2026, G.U. n. 75
  del 31/03/2026, in vigore dal 01/04/2026**. Il PGRA ha sostituito la parte idraulica dei vecchi PAI. PGRA 2027–2033 in
  verifica di VAS (2026).
  Fonti: https://www.appenninosettentrionale.it/rep/trasparenzaatti/DelibCIP/delibera_39_2024_Adozione_PAI_dissesti_def-signed_signed.pdf ;
  https://certifico.com/ambiente/legislazione-ambiente/legislazione-acque/dpcm-29-gennaio-2026 (riassunto del DPCM; G.U.
  non riletta direttamente)
- **Legge**: nessuna pubblicazione sul BURT trovata al 02/12/2026.

### Marche
- **Piano paesaggistico**: PPAR del 1989; L.R. 19/2023 (governo del territorio) prevede il PPR d'intesa con il MiC;
  documento preliminare pubblicato sul sito regionale.
  Fonti: https://www.regione.marche.it/Portals/0/Paesaggio_Territorio_Urbanistica/Paesaggio/PPR/DP_PPR_schema%20degli%20elaborati.pdf ;
  https://www.regione.marche.it/portals/0/Paesaggio_Territorio_Urbanistica/LEGGE%20GOVERNO%20DEL%20TERRITORIO/legge%20governo%20del%20territorio/DGR_1248-2023_PdL_GovernoTerritorio_All.A.pdf
- **Bacino**: Appennino centrale (vedi Lazio/Abruzzo) e Po per il Conca-Marecchia.
- **Legge – correzione**: il testo del 30/11 diceva «solo progetti di legge». In realtà è **in vigore la L.R. 21/03/2024
  n. 4** (BUR n. 28 del 28/03/2024, modificata dalla L.R. 11/2024), norme transitorie sul FV con indicatori di non idoneità
  (anche ambiti del PPAR), scritta sul vecchio art. 20; la **Giunta ha approvato il 19/10/2026** una proposta di legge
  sulle ulteriori aree idonee che la abroga (aree agricole idonee fra 0,8 e 3 % della SAU). Nel TOML lo stato resta
  «progetto di legge» (EuGEnio non aggiunge la voce «legge regionale non applicata»: la L.R. 4/2024 dopo la sentenza
  156/2026 vale come indicazione).
  Fonti: https://gse.it/normativa_site/GSE%20Documenti%20normativa/MARCHE_LR_n4__21_03_2024.pdf ;
  https://www.rinnovabili.it/wp-content/uploads/2026/10/ALLEGATO-A-Pdl-Aree-Idonee.pdf ;
  https://www.qualenergia.it/pro/articoli-pro/aree-idonee-proposta-legge-marche/ (data della Giunta, fonte secondaria)

### Lazio
- **Piano paesaggistico**: PTPR approvato con D.C.R. 5 del 21/04/2021 (BURL 56 del 10/06/2021, s. 2), accordo MiC del
  27/05/2021; sostituisce i PTP salvo il 15/12 di Roma; rettifiche D.G.R. 228/2022, 670/2022, 259/2024, 1078/2025;
  D.C.R. 4 del 02/07/2025 (classificazione Tavole A dopo TAR 11183/2022); D.G.R. 183 del 02/04/2026.
  Fonti: https://www.regione.lazio.it/cittadini/urbanistica/pianificazione-paesaggistica/ptpr ;
  https://regione.lazio.it/cittadini/urbanistica/pianificazione-paesaggistica/comunicazioni
- **Bacino**: Appennino centrale. **Novità**: PAI distrettuale **frane** (Delibera CIP 68 del 26/05/2026) e **idraulico**
  (Delibera CIP 67 del 26/05/2026) adottati in via definitiva, con misure di salvaguardia vincolanti dalla pubblicazione
  dell'avviso in G.U., fino al DPCM e al massimo tre anni (progetti adottati già nell'agosto 2025). Variante NTA PAI Tevere
  approvata con DPCM 04/06/2025 (G.U. 234 dell'08/10/2025).
  Fonti: https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2026-06-15/avviso-pai-frane-adozione-definitiva-signed.pdf ;
  https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2026-06-15/avviso-pai-idraulico-adozione-definitiva-signed.pdf ;
  https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2025-10-27/avviso-signed-1.pdf
- **Legge**: nessuna.

### Abruzzo
- **Piano paesaggistico**: PRP del 1990 (varianti approvate dal Consiglio, per esempio Scoppito, verbale 12/05/2026); nota
  INU: il nuovo piano copianificato è «sospeso».
  Fonti: https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2026-08-11/bollettino-ordinario-numero-32-del-12-08-2026.pdf ;
  https://www.inu.it/wp-content/uploads/nota-sulle-linee-guida-per-la-nuova-lur-abruzzo.pdf
- **Bacino**: Appennino centrale (vedi Lazio) e meridionale per il Trigno.
- **Legge**: invariata; L.R. 34/2026 non nel comunicato del CdM del 18/11/2026.

### Molise
- **Piano paesaggistico**: piano territoriale paesistico-ambientale regionale formato da 8 PTPAAV (L.R. 24/1989), primi
  anni '90 (relazioni paesaggistiche pubblicate sul portale VIA del MASE; sentenza Corte cost. 45/2022 che cita la L.R.
  24/1989). Fonti: https://www.cortecostituzionale.it/scheda-pronuncia/2022/45 ; https://va.mite.gov.it/File/Documento/754806
- **Bacino**: Appennino meridionale. Delibera CIP n. 2 del 18/12/2025: presa d'atto delle mappe PGRA aggiornate ai soli fini
  comunitari (nessuna salvaguardia).
  Fonte: https://bura.regione.abruzzo.it/sites/bura.regione.abruzzo.it/files/bollettini/2026-02-20/avviso-del-2-cip-18-12-2025-bur-abruzzo-signed.pdf
- **Legge**: proposta della Giunta dopo la L. 4/2026 (fonte secondaria:
  https://www.qualenergia.it/pro/articoli-pro/aree-idonee-rinnovabili-giunta-molise-approva-proposta/).

### Campania
- **Piano paesaggistico**: PPR in elaborazione con il MiC dal 2016 (guida del percorso partecipativo 2025; comunicato
  Italpress sullo stralcio per Ischia adottato dalla Giunta insieme al Piano di ricostruzione, data non riletta).
  Fonti: https://benevento.ordingegneri.it/wp-content/uploads/sites/74/2025/02/Guida-informativa-II-Laboratorio_PaesaggiInFormazione-PPR-Campania.pdf ;
  https://www.italpress.com/?p=494663
- **Bacino**: Appennino meridionale. **Legge**: nessuna.

### Basilicata
- **Piano paesaggistico – risposta alla domanda**: **non approvato e non adottato**. Protocollo d'intesa 14/09/2011,
  documento programmatico D.G.R. 1372/2018, validazione del Comitato tecnico paritetico del 27/06/2023, documentazione
  tecnica approvata con D.G.R. 814 del 30/11/2023, elaborati firmati pubblicati sulla RSDI (febbraio 2025); VAS avviata
  (fase preliminare chiusa il 23/02/2022), poi restano rapporto ambientale, adozione, osservazioni, approvazione.
  Fonti: https://ppr.regione.basilicata.it/ ;
  https://protezionecivile.regione.basilicata.it/protcivbas/files/docs/10/70/56/DOCUMENT_FILE_107056.pdf
- **Bacino**: Appennino meridionale. **Legge**: nessuna; il DDL annunciato a novembre non è stato trovato.

### Calabria
- **Piano paesaggistico**: QTRP, D.C.R. 134 del 01/08/2016 (BURC 84 del 05/08/2016), con disposizioni di salvaguardia;
  piano paesaggistico di 16 piani d'ambito in copianificazione con il MiC (atto regionale del 03/10/2024).
  Fonti: https://www.regione.calabria.it/wp-content/uploads/2019/12/su_det_dubc_122_2019.pdf ;
  https://www.regione.calabria.it/wp-content/uploads/2024/10/ProgettoAtto_numero_13904_del_03102024.pdf
- **Bacino**: Appennino meridionale (tutta la regione). **Legge**: PdL 116, invariata.

### Sicilia
- **Piani paesaggistici**: stato per ambito dalla pagina del Dipartimento urbanistica e dai decreti dell'Assessorato dei
  beni culturali. **Novità 2026**: approvato Trapani ambiti 2–3 (D.A. 18/GAB del 01/04/2026); norme di attuazione di tutti
  i piani modificate con **D.A. 25/GAB del 10/06/2026** (GURS n. 28 del 26/06/2026), contestato dall'ANCE Sicilia;
  piano di **Palermo** adottato con D.A. 24/GAB del 10/06/2026 (misure di salvaguardia dall'albo pretorio) e poi
  **ritirato** per annuncio dell'assessore (stampa del 29/09/2026); atto formale di revoca non trovato. Rettifiche
  Caltanissetta (D.A. 20 del 16/04/2026) e Catania (D.A. 42 del 26/08/2026).
  Fonti: https://www.regione.sicilia.it/istituzioni/regione/strutture-regionali/assessorato-territorio-ambiente/dipartimento-urbanistica/piani-paesaggistici ;
  https://www.regione.sicilia.it/sites/default/files/2026-06/D.A.%20N.25%20%20DEL%2010%20GIUGNO%202026%20MODIFICHE%20DELLE%20NORME%20DI%20ATTUAZIONE%20DEI%20PIANI%20PAESAGGISTICI%20%20.pdf ;
  https://www.regione.sicilia.it/index%2Ephp/la-regione-informa/norme-tecniche-attuazione-piano-paesaggistico-provincia-palermo ;
  https://ance.it/wp-content/uploads/allegati/2026_09_29_COMUNICATO_STAMPA.pdf
- **Bacino**: AdB del distretto della Sicilia (L.R. 8/2018); NdA PAI D.P.Reg. 9 del 06/05/2021; aggiornamenti PAI per
  comune con decreti SG (pagina «PAI anno 2026»); Delibera CIP 2 dell'08/04/2026 (valutazione globale provvisoria PGRA).
  Fonti: https://www.regione.sicilia.it/istituzioni/regione/strutture-regionali/presidenza-regione/autorita-bacino-distretto-idrografico-sicilia/pai-anno-2026 ;
  https://www.regione.sicilia.it/sites/default/files/2026-04/delibera_02_2026_adozione_valutazione_pgra_signed.pdf
- **Legge**: invariata.

### Sardegna
- **Piano paesaggistico**: PPR primo ambito omogeneo (costiero), D.G.R. 36/7 del 05/09/2006, in vigore dall'08/09/2006;
  revisione avviata nel 2026 (convocazione incontri territoriali del 04/06/2026).
  Fonti: https://nuoro.ordingegneri.it/wp-content/uploads/sites/45/2026/06/CONVOCAZIONE-INCONTRI-PPR-4.06.2026_signed.pdf ;
  https://sardegnameridionale.ance.it/wp-content/uploads/archivet/10415-Commento%20Ance.pdf
- **Bacino**: AdB regionale; PAI (D.P.G.R. 67 del 10/07/2006), NdA aggiornate (CI 10 del 14/05/2025, CI 1 del 19/02/2026),
  PGRA I aggiornamento DPCM 01/12/2022. **Novità**: variante generale PAI frane (sub-bacini 1, 2, 4, 5, 6, 7) adottata in
  via definitiva con Delibera CI 20 del 16/12/2025, in salvaguardia fino al decreto del Presidente.
  Fonti: https://autoritadibacino.regione.sardegna.it/wp-content/uploads/2025/12/2025_12_16_dici_20_-Adozione-definitiva-variante-PAI-frana_Final.pdf ;
  https://autoritadibacino.regione.sardegna.it/wp-content/uploads/2026/02/2026_02_19_dCI_01.pdf
- **Legge**: invariata.

## 3. Novità rispetto al 30/11/2026 (e correzioni)

1. **Marche**: c'è una legge in vigore (L.R. 4/2024, transitoria) e una proposta della Giunta del 19/10/2026 (prima:
   «solo progetti di legge»).
2. **Toscana e Liguria tirrenica**: PAI dissesti dell'Appennino settentrionale **approvato** (DPCM 29/01/2026, in vigore
   01/04/2026).
3. **Lazio, Abruzzo, Marche (Appennino centrale)**: PAI distrettuali frane e idraulico **adottati in via definitiva il
   26/05/2026** con misure di salvaguardia.
4. **Sardegna**: variante PAI frane in salvaguardia (16/12/2025).
5. **Sicilia**: D.A. 25/GAB/2026 sulle norme di attuazione, piano di Palermo adottato e poi ritirato, Trapani 2–3 approvato.
6. **Lombardia**: il PPR vigente è quello del 2010 (nuovo PTR 2025 senza nuova componente paesaggistica).
7. **Basilicata**: PPR non approvato né adottato (confermato).
8. **Trento**: data di entrata in vigore della L.P. 6/2026 (08/08/2026) confermata su fonte ufficiale.
9. **Liguria**: il termine del Consiglio dei ministri per impugnare la L.R. 12/2026 scade all'inizio di dicembre 2026:
   da ricontrollare dopo il 06/12.
10. Nessuna impugnazione, sentenza o pubblicazione nuova sulle leggi regionali delle aree idonee trovata fra il 30/11 e
    il 02/12/2026 (comunicato del CdM n. 198 del 18/11/2026 letto; nessuna legge sulle aree idonee fra quelle esaminate).

**Da segnalare (fuori dalle 17 regioni)**: il testo dell'Emilia-Romagna chiama le Delibere CIP AdBPo 10 e 11/2025
«PGRA del III ciclo 2027–2033 adottato». Secondo la delibera 11/2025 la n. 10 è la **presa d'atto** del riesame delle mappe
ai soli fini comunitari e la n. 11 fissa **misure temporanee di salvaguardia** per le nuove aree allagabili fino al
progetto di PGRA 2027–2033: l'effetto pratico per EuGEnio (strato in salvaguardia) non cambia, ma la frase andrebbe
corretta da chi cura il modulo ER (non toccata qui).

## 4. Cartografie pubbliche con dati aperti (solo nota, nulla di implementato)

- Piemonte: tavole e shapefile del Ppr sul sito regionale (pagina del Ppr) e Geoportale Piemonte.
- Lombardia: elaborati del PPR 2010 e del nuovo PTR; Geoportale della Lombardia.
- Trento: «Carta del paesaggio – PUP» e «Inquadramento strutturale – PUP» come open data (metadati INSPIRE,
  https://inspire-geoportal.ec.europa.eu/srv/api/records/p_TN:aebe04bc-2e61-4c5c-aa76-d561aebb6111).
- Bolzano: piani paesaggistici comunali (servizi WMS del geocatalogo provinciale, p_bz:TerritorialPlans:LandscapePlan).
- Veneto: PTRC 2020 e quadro conoscitivo scaricabili dal geoportale https://idt2.regione.veneto.it/portfolio/ptrc-2020-vigente.
- Friuli-Venezia Giulia: strati del PPR (IRDAT; metadati INSPIRE r_friuve).
- Lazio: tavole A–D del PTPR in PDF e servizi del geoportale regionale.
- Sardegna: strati del PPR 2006 dichiarati «opendata» (metadati INSPIRE R_SARDEG).
- Basilicata: ricognizione dei beni del PPR e ambiti di paesaggio scaricabili dalla RSDI (vettoriali aggiornati).
- Autorità di bacino: geoportali e servizi delle mappe PGRA/PAI (AdBPo, Alpi orientali, Appennino settentrionale e
  centrale `www.aubac.it`, Appennino meridionale, Sicilia, Sardegna); licenze da verificare caso per caso.
Licenze non verificate: prima di usarle in EuGEnio vanno lette le condizioni di ciascun servizio.
