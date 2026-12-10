# Lettera alla Regione Toscana – licenza delle ortofoto 2023 (10/12/2026)

Richiesta di conferma della licenza dell'ortofoto 2023 usata da EuGEnio come fonte regionale in Toscana
(`fase10-edifici3d/ortofoto/toscana.toml`, fonte `toscana2023`, stato «da confermare» dal 10/12/2026).

**Perché**: le schede RNDT/INSPIRE delle ortofoto 2021 e 2023
([scheda 2023](https://geodati.gov.it/resource/id/r_toscan:66ca3807-815a-4bd1-b626-98ca240d72a2)) dicono «La risorsa
è liberamente accessibile e usabile con licenza CC BY 4.0»; la vecchia pagina
https://www.regione.toscana.it/-/ortofoto_wms dice invece CC BY-NC-ND 3.0.

**Come spedire**: email normale (non serve la PEC), dalla casella di EuGEnio; annotare data dell'invio e risposta.

**Quando arriva la risposta**:
- CC BY 4.0 confermata → in `toscana.toml` `stato = "confermata"` e citazione senza «(da confermare)»; togliere
  «da confermare» anche in `fase5-sito/sito/ortofoto.html` e `sitografia.html`;
- CC BY-NC-ND o uso tramite copia non consentito → `ORTOFOTO_SPENTE=toscana2023` nel `.env` (vale al riavvio dell'api),
  poi `stato = "spenta"` nel TOML; la pagina passa da sola ad AGEA 2022 in Toscana.

---

**A**: contatto.cartografia@regione.toscana.it

**Oggetto**: Ortofoto 2023 – conferma della licenza CC BY 4.0 per l'uso tramite servizio WMS

> Gentili colleghi del Settore Sistema Informativo e Pianificazione del Territorio,
>
> vi scrivo per EuGEnio (https://eugenio.statocritico.it), un servizio online gratuito e open source di Stato Critico
> che mostra, tra le altre cose, le ortofoto come sfondo delle mappe degli edifici e del territorio.
>
> Vorremmo usare come fonte per la Toscana l'Ortofoto 2023 (strato `rt_ofc.5k23.32bit` del servizio WMS Geoscopio
> OFC_RT, https://www502.regione.toscana.it/ows_ofc/com.rt.wms.RTmap/wms?map=owsofc_rt). La scheda dei metadati
> (r_toscan:66ca3807-815a-4bd1-b626-98ca240d72a2), come quella dell'ortofoto 2021, indica che la risorsa è
> «liberamente accessibile e usabile con licenza CC BY 4.0». La pagina https://www.regione.toscana.it/-/ortofoto_wms
> riporta invece la licenza CC BY-NC-ND 3.0, e non vorremmo sbagliare.
>
> L'uso che ne facciamo è questo:
> - chiediamo al vostro servizio WMS le tessere 256×256 della zona che l'utente sta guardando, a un ritmo contenuto
>   (al più 4 richieste al secondo per tutti gli utenti insieme);
> - teniamo una copia locale delle tessere sul nostro server (al più sei mesi, poi si richiedono), per non chiedervi
>   più volte le stesse immagini;
> - sotto ogni mappa, nelle immagini scaricate e nei report scriviamo la citazione «Ortofoto 2023 © Regione Toscana –
>   CC BY 4.0» con il collegamento alla scheda dei metadati;
> - il servizio è gratuito, ma può essere usato anche da professionisti nel loro lavoro.
>
> Vi chiedo di confermarci che per l'Ortofoto 2023 vale la licenza CC BY 4.0 e che l'uso descritto sopra (accesso
> tramite WMS, copia locale delle tessere, citazione) è consentito. Se preferite una citazione diversa, la adottiamo
> volentieri. Finché non ci rispondete, nel sito la licenza è indicata come «da confermare».
>
> Vi ringrazio per l'attenzione e per il lavoro di pubblicazione dei dati.
>
> Cordiali saluti,
>
> Paolo Bianco – Stato Critico / EuGEnio
> eugenio@statocritico.it
