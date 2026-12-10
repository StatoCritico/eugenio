# Campioni veri delle risposte ENTSO-E (prove dei lettori)

Regola del progetto dal 07/12/2026: le prove dei lettori usano risposte vere, non strutture immaginate.

| File | Cosa è | Da dove viene |
|---|---|---|
| `A11_DK1_GB_vero.xml` | risposta vera della ENTSO-E Transparency Platform a `documentType=A11` (flussi fisici), Danimarca ovest → Gran Bretagna (Viking Link), 20–22/12/2023: `Publication_MarketDocument` con tre `TimeSeries` (periodi separati da buchi), `in_Domain.mRID` / `out_Domain.mRID`, `PT60M` | copia identica del file `electricitymap/contrib/parsers/tests/mocks/ENTSOE/DK-DK1_GB_exchange_exports.xml` del repository pubblico `electricitymaps/electricitymaps-contrib` (AGPL-3.0, come EuGEnio), commit `3af298c3b5ee` del 09/12/2026; SHA-256 `b9f464d4332966bfe6d7138233ce81015020cf04520bf5aeb954c61a323d6966` |

Si è scelta una frontiera non italiana di proposito: i dati di Terna non entrano nel repository (decisione di Paolo del
20/11/2026). La struttura della risposta è la stessa per le frontiere italiane (lo stesso repository ha campioni delle
frontiere Sardegna–Corsica con le stesse etichette). Da ricontrollare dal vivo, con il token, una risposta vera per una
frontiera italiana (README della fase 15, «Intensità di carbonio e flussi»).
