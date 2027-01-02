# Falda e geotermia: calcoli 48–52 (`sito/pdc_geotermia.js`)

Unità: °C, K, kW, kWh, m³/h, m. Serve il comune per 48, 49, 51. Somme della serie divise per gli anni. Prove: `tests/test_pdc_geotermia.py`.

**Riscaldamento acceso** (48 e 49): mesi scelti dall'utente, di partenza ottobre–aprile, come nei calcoli 2–5 (`B.STAGIONI`). Il raffrescamento non ha limiti di mese.

## 48. Acqua di falda, pompa compresa
- Calore dall'acqua `P·(1 − 1/COP)`, d'estate ceduto `P·(1 + 1/EER)`. Portata `kW/(1,163·salto)`. Pompa `m³/h · m / (367·rendimento)`.
- Resa ora per ora: Carnot tarato sulla targa, con l'evaporazione 2 °C sotto l'acqua in **uscita** (condensazione 2 °C sopra, d'estate): uscita = T acqua ∓ gradi persi nello scambiatore ∓ salto. Targa: 10/7 e 30/35; 30/35 e 12/7. EER al massimo 9 (ipotesi).
- Portata variabile: perdite di carico con il quadrato della portata, dislivello fisso, minimo 20 %. Portata fissa: pompa sempre a pieno.
- Limite allo scarico: acqua pompata × salto/limite. Corso d'acqua: `Vs·ΔT/(Vs + Vf)`.
- Prevalenza a cui il vantaggio sparisce: `H · (E aria − E macchina − E ausiliari) / E pompa`.
- Confronto ad aria: `simulaPdc` (con la brina) e `frigo` ad aria di `pdc_base.js`, potenza doppia del picco per non avere resistenza.
- Mare, lago o fiume: onda annua con minimo a febbraio e massimo ad agosto; pulizie in €/anno.
- Esempio: 100 kW, COP 5, 4 K, 40 m, rendimento 0,5 → 80 kW dall'acqua, 17,2 m³/h, 3,75 kW, resa da 5,0 a 4,2.
- Limiti: niente raffrescamento gratuito, niente cortocircuito termico fra i pozzi, abbassamento da sommare al dislivello.

## 49. Campo sonde
- Sorgente lineare **finita** con superficie a temperatura costante, media sulla profondità (Claesson e Javed, 2011):
  `g(t,r) = ∫ da 1/√(4at) a ∞ di e^(−r²s²) · [4·ierf(Hs) − ierf(2Hs)] / (H s²) ds`, `ierf(x) = x·erf(x) − (1 − e^(−x²))/√π`, risposta `g/(4πλ)` in m·K/W. Con H → ∞ è `E1(r²/4at)`. A regime vale `2·(ln(H/r) − 1)`.
- E1: serie fino a 1, poi frazione continua. erf: serie fino a 2,5, poi frazione continua.
- Interferenza: somma delle risposte a tutte le distanze del campo (uguale carico per metro). Carichi mensili (730 h) sovrapposti per tutti gli anni, più punta di 6 ore.
- Fluido: `T parete ∓ (punta − media)·g(6 h)/(4πλ)/metri ∓ punta·Rb/metri`. Numero di sonde: il più piccolo che tiene il fluido nei limiti in tutti gli anni (al massimo 150).
- Terreno indisturbato, se vuoto: media dell'aria + 0,03 °C/m · H/2.
- Controllo a tre impulsi (10 anni, 1 mese, 6 ore) con la sorgente infinita: `metri = (qa·R10a + qm·R1m + qh·(R6h + Rb)) / (Tterreno − Tfluido)`.
- Esempio (r 0,075 m, λ 2, a 10⁻⁶ m²/s, Rb 0,1; 1, 3 e 8 kW; 12 K di salto): il test ricalcola E1 con un'integrazione numerica indipendente. La sorgente finita è confrontata con l'integrale doppio della sorgente puntiforme.
- Limiti: COP ed EER fissi, falda ferma, terreno uniforme, niente gelo. Prima stima, non progetto.

## 50. Scambiatore sporco
- COP di oggi dal Carnot tarato sul pulito, evaporazione 2 °C sotto l'uscita. Sporco lineare nei giorni di marcia.
- Costo medio al giorno `C/t + k·t/2`, minimo a `t = √(2C/k)`, `k` = aumento del costo giornaliero per giorno. Mai oltre l'80 % dei giorni che portano al blocco (ipotesi). La temperatura di blocco deve stare sotto l'uscita a scambiatore pulito, altrimenti il conto si ferma.
- Esempi: uscita da 13 a 5 °C con acqua a 35 °C → −21,6 %. C = 200 €, k = 0,02 €/giorno² → 141 giorni.

## 51. Temperatura del terreno
- Prima armonica della serie oraria ai minimi quadrati → media, ampiezza, giorno più freddo (le ore mancanti si saltano; la fase tiene conto dell'inizio della serie).
- `T(z,g) = Tm + 0,03·z − A·e^(−z/d)·cos(2π/365,25·(g − g0) − z/d)`, `d = √(365,25·a/π)`, a in m²/giorno. Alla media si somma lo scarto della superficie rispetto all'aria (ipotesi 1 °C).
- Tubo interrato: `Tout = Tt + (Tin − Tt)·e^(−U·S/(0,34·V))`; calore utile solo sotto 16 e sopra 24 °C fuori, aria diretta quando conviene; d'inverno × (1 − recuperatore).
- Esempio: a = 0,05 m²/giorno → d = 2,41 m; lì l'ampiezza è 1/e e il ritardo 58 giorni.

## 52. Permessi
Oggetto `REGOLE`: testo, articolo, indirizzo, data (02/01/2027), `verificata`, nota. Solo regole nazionali; per le Regioni c'è il rimando.
- Il DM 30/09/2022 è stato **sostituito** dal DM 2/4/2026 n. 108 (Gazzetta Ufficiale n. 87 del 15/04/2026): attività libera sotto 50 kW e fino a 80 m (2 m in orizzontale), PAS sotto 500 kW e fino a 250 m (3 m).
- Circuito aperto: concessione (D.Lgs. 22/2010 art. 10 c. 4, R.D. 1775/1933), autorizzazione allo scarico (D.Lgs. 152/2006 artt. 104 e 124), DM 11/11/2026 n. 364.
- `verificata: false` = letto su copia o in un dossier, non sul sito ufficiale; la tabella della pagina lo scrive.
- A 50 kW esatti il DM scrive «inferiore a 50» per l'attività libera e gli allegati del D.Lgs. 190/2024 «fino a 50»: si prende la strada più severa (PAS).
