# Certificati intermedi in più

Alcuni servizi pubblici non mandano il certificato intermedio della loro catena: i browser lo scaricano da soli (AIA),
`httpx` e `curl` no e chiudono la connessione con «unable to get local issuer certificate». Qui stanno quegli
intermedi, **solo certificati pubblici di autorità riconosciute**, aggiunti alle radici di `certifi`: il controllo dei
certificati resta sempre acceso (`scaricatori.contesto_ssl`).

| File | Per | Scaricato da | Verificato |
|---|---|---|---|
| `digicert_g2_tls_rsa_sha256_2020_ca1.pem` | `siat.regione.umbria.it` (WebGIS umbro delle aree idonee, 07/12/2026) | http://cacerts.digicert.com/DigiCertGlobalG2TLSRSASHA2562020CA1-1.crt | firmato da DigiCert Global Root G2 (`openssl verify` con certifi); SHA-256 C8:02:5F:9F:C6:5F:DF:C9:5B:3C:A8:CC:78:67:B9:A5:87:B5:27:79:73:95:79:17:46:3F:C8:13:D0:B6:25:A9; scade il 29/03/2031 |
| `globalsign_rsa_ov_ssl_ca_2018.pem` | `static.regione.marche.it` (repertorio cartografico della Regione Marche, reticolo idrografico 2019; 18/12/2026) | http://secure.globalsign.com/cacert/gsrsaovsslca2018.crt | firmato da GlobalSign Root CA - R3 (`openssl verify` con certifi); SHA-256 B6:76:FF:A3:17:9E:88:12:09:3A:1B:5E:AF:EE:87:6A:E7:A6:AA:F2:31:07:8D:AD:1B:FB:21:CD:28:93:76:4A; scade il 21/11/2028 |
