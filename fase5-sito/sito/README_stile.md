# Stile del sito: vestiti, temi e variabili

Nota tecnica sullo stile grafico di EuGEnio (27/10/2026, aggiornata il 29/10/2026: mappe e barre a mattoncini). Il progetto è di Claude Design, adattato al sito esistente.

## Temi e vestiti

- Il **tema** può essere scuro (predefinito) o chiaro. Il tema chiaro si attiva con `data-theme="light"` su `<html>`.
- Il **vestito** è la tavolozza dei colori del sito. Corallo è il predefinito e vale quando su `<html>` non c'è
  `data-vestito`. Gli altri sono `ambra`, `indaco`, `lime` e `verde`.
- Il tema e il vestito sono indipendenti tra loro.
- Ogni pagina ha nel `<head>`, **prima** del CSS, uno script breve che legge `localStorage` e imposta i due attributi
  sui valori `tema` e `vestito`. Così al caricamento non si vedono lampi di colori sbagliati. Lo stesso script definisce
  `eugenioLoghi()`, che sceglie i file dei loghi.
- `aspetto.js` collega i pulsanti:
  - **◐ (`.tema`)** cambia il tema. Ce n'è uno nella riga del menu e uno, per il telefono, nella riga del marchio.
  - **asterisco (`.vestito-pulsante`)** è disegnato nel colore `--primario` del vestito attivo. Apre un elenco
    (`role="listbox"`) con un asterisco per vestito, ciascuno nel proprio colore principale. Sul telefono lo stesso
    elenco è sempre aperto nel menu, alla voce «Aspetto».
  - **Tastiera:** frecce, Inizio e Fine per muoversi, Invio o Spazio per scegliere, Esc per chiudere. Un clic fuori
    dall'elenco lo chiude.
- Dopo la scelta di un tema o di un vestito **la pagina non si ricarica** (dal 27/10/2026): mappe e grafici scrivono i
  colori come `var(--…)` nello stile degli elementi SVG e cambiano da soli; i colori calcolati (fondo dei comuni,
  scala dei gradi giorno, striscia delle zone) li rifanno gli script all'evento `eugenio:aspetto` che `aspetto.js`
  emette dopo il cambio. Chi aggiunge un disegno: colori come `"var(--nome)"` (la funzione `el()` degli script li mette
  nello stile), oppure ascoltare `eugenio:aspetto`. Se il browser non salva le scelte, il cambio vale per la pagina
  aperta.

## Testata e colonne (29/10/2026, terza versione)

- **Testata** (`parti/testata.html`): riga 1 = marchio e «un servizio per uno Stato Critico» a sinistra, voci
  informative (Come funziona … Contattaci) a destra sulla stessa riga; riga 2 = voci dei servizi (Dati climatici,
  Legge 10, Previsioni, Patrimonio, Indicatori) alte `--alto-comando` (36 px) come il pulsante Iscriviti, poi Iscriviti,
  ✱ e ◐ con i cerchi della stessa altezza e sulla stessa linea. Tra 861 e 1060 px frase e voci informative sono più
  piccole; sotto gli 861 px resta il menu del telefono (dal 15/11/2026 niente Iscriviti: «Newsletter e avvisi» è in Clima e meteo). L'altezza resta in `--alto-testata`.
- **Colonne con scorrimento indipendente** (solo Patrimonio, `main.pagina-patrimonio`, da 861 px; quarta versione):
  `main` è alto quanto la finestra meno la testata e le due colonne scorrono ciascuna per conto suo, **senza barre di
  scorrimento visibili** (`scrollbar-width: none` e `::-webkit-scrollbar`; rotella, tastiera e dito funzionano); la
  maniglia del divisore resta. Il piè di pagina di Patrimonio (`<footer id="piede" class="piede piede-colonna">`, con
  le parti comuni tra i marcatori `<!-- piede -->` come nelle altre pagine) sta in fondo alla colonna sinistra; sul
  telefono `patrimonio.js` lo riporta in fondo alla pagina. Nelle altre pagine dei servizi tutto come prima: mappa a
  sinistra fissa (sticky) che occupa lo spazio disponibile, pagina che scorre, piè a tutta larghezza in fondo.
- **Titoli senza articolo**: «Elenco degli edifici», «Risultato», «Sedi e valori», «Totali», «Comune», «Consumi»…
  (vale per i titoli dei passi e delle sezioni; le domande delle F.A.Q. restano frasi).

## Grafici (regole dal 28/10/2026)

Valgono per **tutti** i grafici del sito, anche quelli futuri. Il modulo comune è `grafici.js` (oggetto
`window.EUGENIO_GRAFICI`), incluso nelle cinque pagine dei servizi dopo `aspetto.js`; il divisore delle colonne è in
`divisore.js`. Nessuna libreria esterna: SVG scritto a mano, colori come `"var(--…)"`.

1. **Pulsante con la freccina e riquadro flottante.** Ogni grafico ha in alto a destra un piccolo pulsante
   (`.grafico-apri`, aria-label «Apri il grafico in un riquadro») che apre il grafico in un riquadro sopra la pagina
   (`<dialog>` modale, sfondo scurito). Nel riquadro:
   - il grafico è ridisegnato con le misure del riquadro (le scritte restano di 12 px) e si rifà se la finestra cambia;
   - zoom con la rotella del mouse o con due dita, trascinamento col mouse o col dito, doppio clic o «Vista iniziale»
     per tornare all'inizio; da tastiera `+`, `-` e `0`;
   - ci sono **✱** e **◐**, che fanno esattamente quello che fanno nella testata (sono gli stessi comandi di
     `aspetto.js`, esposti in `window.EUGENIO_ASPETTO`): cambiano vestito e tema di tutta la pagina e il grafico nel
     riquadro si aggiorna mantenendo lo zoom;
   - si chiude con ×, con Esc (se l'elenco dei vestiti è aperto, Esc chiude prima quello) o con un clic fuori.
2. **Grafici osservabili.** I grafici a barre o a linee con dati mensili, annuali o per stagione (e anche la
   previsione oraria) mostrano i valori: passando il mouse vicino a una barra o a un punto, la barra si evidenzia
   (classe `.evidenziata`), i punti delle curve prendono un cerchio, compare una linea guida verticale e un
   suggerimento con l'etichetta (mese, anno, stagione) e i valori **formattati all'italiana** (virgola decimale,
   punto per le migliaia anche a 4 cifre, unità: `EUGENIO_NUMERI.formato` di `numeri.js`, vedi «Numeri»). Funziona nella pagina e nel riquadro, col tocco (si
   tocca il grafico; un tocco fuori lo spegne) e con la tastiera (l'SVG prende il fuoco; frecce, Inizio e Fine; il
   valore è letto anche dai lettori di schermo). Non usare `<title>` sulle barre: il suggerimento lo sostituisce.
3. **Pannelli ridimensionabili.** Nelle pagine dei servizi il confine tra la colonna di sinistra (`.mappa-area`) e il
   pannello di destra (`.pannello`) ha una maniglia (`.divisore`, `role="separator"`, cursore col-resize): si
   trascina col mouse o col dito, oppure con le frecce quando ha il fuoco (Maiuscolo per passi grandi, Inizio e Fine
   per i limiti, Canc o doppio clic per la larghezza predefinita). Limiti: pannello almeno 340 px, sinistra almeno
   300 px. La larghezza si ricorda per pagina nel browser (`localStorage`, chiave `larghezza-pannello:<pagina>`, come
   frazione della larghezza). Sotto gli 861 px la colonna è una sola e la maniglia sparisce. A ogni cambio
   `divisore.js` emette `eugenio:ridimensiona` su `document`; mappe e grafici con viewBox si adattano da soli, quelli
   registrati con `adatta: true` si ridisegnano col loro ResizeObserver.

4. **Anche le tabelle hanno la freccina** (29/10/2026, vale per le tabelle future): ogni contenitore `.tabella-scorre` e
   ogni elemento con `data-riquadro-tabella` (anche creati dopo dagli script: li trova un `MutationObserver`) riceve in
   alto a destra il pulsante `.grafico-apri` («Apri la tabella in un riquadro»). Il riquadro è lo stesso dei grafici
   (classe `con-tabella`): larghezza naturale della tabella se sta nella finestra, altrimenti il 95 % con scorrimento
   interno; altezza al massimo il 95 % della finestra; ✱ e ◐; niente zoom. La tabella vera si sposta nel riquadro e torna
   al suo posto alla chiusura, così caselle e pulsanti funzionano anche lì. Titolo: `data-titolo`, `<caption>` o il
   titolo h2/h3 che la precede. A mano: `EUGENIO_GRAFICI.registraTabella(elemento)`.

### Come aggiungere un grafico

La funzione di disegno riceve **dove** disegnare e **le misure**: nella pagina `misure.riquadro` è `false` e il grafico
usa le sue misure solite (o `misure.larghezza`, la larghezza del box); nel riquadro usa `misure.larghezza` e
`misure.altezza` come viewBox. La legenda (HTML) va nella stessa destinazione, sotto l'SVG: il riquadro la misura e
dà al grafico l'altezza che resta.

```js
const G = window.EUGENIO_GRAFICI;
function disegnaConsumi(dest, misure, dati) {          // dati: [{ mese: "gen", kwh: 1234.5 }, …]
  const W = misure && misure.riquadro ? misure.larghezza : 640, H = misure && misure.riquadro ? misure.altezza : 240;
  const sx = 48, dx = 8, su = 12, gi = 26;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Consumi mensili" }, dest);
  const max = Math.max(...dati.map((d) => d.kwh)), passo = (W - sx - dx) / dati.length;
  const Y = (v) => su + (H - su - gi) * (1 - v / max);
  const punti = dati.map((d, i) => {
    const x = sx + passo * (i + .5);
    const barra = el("rect", { x: x - passo * .3, y: Y(d.kwh), width: passo * .6, height: Y(0) - Y(d.kwh), fill: "var(--primario)" }, svg);
    return { x, titolo: d.mese, elementi: [barra],
      righe: [["var(--primario)", `consumo: ${d.kwh.toLocaleString("it-IT", { maximumFractionDigits: 1 })} kWh`]] };
  });
  G.osserva(svg, punti, { area: [sx, su, W - dx, H - gi], guida: false });   // guida: false per le sole barre
  // legenda, se serve: dest.appendChild(…)
}
G.registra(document.getElementById("grafico-consumi"), (dest, misure) => disegnaConsumi(dest, misure, dati),
  { titolo: "Consumi mensili", adatta: false });
```

- `registra(box, disegna, { titolo, adatta })` svuota il box, disegna, aggiunge il pulsante con la freccina; si
  richiama ogni volta che i dati cambiano (sostituisce il disegno precedente). `adatta: true` se il disegno nella
  pagina usa `misure.larghezza` (come gli Indicatori).
- `osserva(svg, punti, { area, guida })`: un elemento di `punti` per ogni mese/anno, con `x` in coordinate SVG,
  `titolo`, `righe` (`[colore, testo]`, colore `null` per una riga senza campione), `segni` (`[x, y, colore]`, i
  cerchi sulle curve) ed `elementi` (le barre da evidenziare). Si chiama alla fine del disegno.
- I colori calcolati (non `var(--…)`) vanno rifatti all'evento `eugenio:aspetto`, come già scritto sopra: il riquadro
  aperto ridisegna comunque il suo grafico a ogni cambio di tema o di vestito.
- **Grafici con molti punti e zoom nella pagina** (20/11/2026, Carichi elettrici, `carichi.js`): con decine di
  migliaia di valori il grafico non si ingrandisce col viewBox ma si ridisegna con i dati della vista (percorsi
  aggregati per pixel). L'SVG ha la classe `zoom-proprio` (cursore a mano, `touch-action: pan-y`) e
  `svg.__zoomProprio = { zoom(fattore, clientX), vistaIniziale() }`: nel riquadro `grafici.js` non tocca rotella,
  trascinamento e doppio clic (li gestisce l'SVG) e manda `+ − 0` e «Vista iniziale» a queste due funzioni.

## Mappe (regole dal 29/10/2026)

1. **Riquadretti.** Tutte le mappe grandi (Previsioni, Patrimonio, Legge 10, Dati climatici) usano un solo meccanismo,
   `EUGENIO.suggerimenti(svg, opz)` in `minimappa.js`, che `mappaGrande()` e `sfondoItalia()` attivano da sole. Passando
   col mouse sopra una **regione non selezionata** compare il suo nome (con «clic per aprirla»); sopra un **comune della
   regione scelta** il nome con la sigla della provincia, e le righe che la pagina mette in `data-dettaglio` (nella
   Previsione i gradi giorno e la temperatura dei prossimi 7 giorni). La piccola mappa accanto al titolo resta com'era.
   - Gli elementi si descrivono con gli attributi `data-nome`, `data-prov` e `data-dettaglio` (righe separate da `\n`);
     niente `<title>` sui percorsi, che farebbe un secondo suggerimento del browser.
   - Il riquadretto è il `<div class="etichetta-mappa">` dentro `.mappa` (creato se manca), con lo stesso aspetto dei
     riquadretti dei grafici: titolo in grassetto, righe in `--tenue`, campione di colore facoltativo.
   - Chi vuole un contenuto diverso passa `{ contenuto(elemento, tocco) }` che restituisce `{ titolo, righe: [[colore,
     testo]] }`, `null` (niente riquadretto) o `undefined` (vale quello predefinito): così fa la mappa 3D per le barre.
   - **Tocco:** il riquadretto compare dove si tocca e sparisce dopo 3,5 secondi o al tocco successivo; il tocco su un
     comune lo sceglie come prima (Legge 10, Previsioni, Dati climatici). Su una **regione vicina** il primo tocco mostra
     solo il nome («tocca di nuovo per aprirla») e il secondo, entro 4 secondi, la apre: sul telefono non si cambia
     regione per sbaglio. Durante il trascinamento e lo zoom il riquadretto si spegne.
2. **Patrimonio: solo la regione scelta, in tre dimensioni** (`mappa3d.js`, `EUGENIO_MAPPA3D.crea(box)`). La mappa
   grande mostra i comuni della regione scelta (stesso fondo delle altre pagine, `EUGENIO.fondoComuni`) e il contorno
   della regione, senza le regioni vicine; la regione cambia solo dalla piccola mappa (la freccia ↓ lì è nascosta).
   - I percorsi di `dati/mappa/RR.json` (solo `M`, `L`, `Z`) diventano poligoni; ogni punto passa per una matrice di
     rotazione (imbardata attorno alla verticale, inclinazione da 0° = dall'alto a 80°, rollio dell'immagine) e una
     prospettiva leggera (distanza 2,6 volte la regione). A ogni fotogramma (`requestAnimationFrame`) si riscrivono i
     percorsi; durante il movimento i poligoni lunghi usano un punto su due e le barre sono senza linee dei mattoncini.
   - Comandi (dal 29/10/2026, terza versione): **trascinamento = spostamento** (come nelle altre mappe);
     Ctrl (o ⌘, o tasto destro)+trascinamento = imbardata e inclinazione; Ctrl+Maiuscolo+trascinamento = rollio;
     Alt+trascinamento = vista delle barre; tasto centrale = spostamento; rotella = zoom attorno al puntatore; doppio
     clic = vista iniziale. Dito: uno sposta, due ingrandiscono, ruotano e spostano. Tastiera sulla mappa: frecce =
     spostamento, Ctrl+frecce = rotazione e inclinazione, Ctrl+Maiuscolo+frecce = rollio, Alt+frecce = barre, `+`, `-`, `0` (dall'alto),
     `3` (vista 3D), `I` (isometrica). Sotto la mappa ci sono i pulsanti (zoom, «Dall'alto», «3D», «Isometrica»,
     ruota, inclina, rollio e, con due mappe, «Copia la vista sull'altra mappa»).
   - Vista «Dall'alto» = come le altre pagine; vista «3D» predefinita = imbardata −20°, inclinazione 55°, con lo
     zoccolo della regione (spessore costante di circa 12 pixel). La pagina si apre dall'alto e passa alla vista 3D
     quando si caricano i valori per sede. **Inquadratura delle viste predefinite** (`adatta()`, all'apertura con i valori,
     «Dall'alto», «3D», «Isometrica», doppio clic): zoom e centro calcolati sulle proiezioni sullo schermo di mappa
     visibile, zoccolo, punti e cime delle barre, con un bordo del 5 % della finestra su ogni lato (qualche passaggio,
     perché le barre crescono un po' con lo zoom). Vista «Isometrica» (da videogioco, 29/10/2026): proiezione **ortografica**
     (`prospettiva: false`), imbardata −45° (il **nord in alto a destra**), inclinazione 60° cioè mappa vista 30° sopra l'orizzonte, così un quadrato
     della mappa diventa un rombo largo il doppio dell'alto (il 2:1 dei videogiochi; l'isometria «vera» a 35,26° darebbe
     1,73:1); barre allineate agli assi della mappa (rotazione 0 che segue l'imbardata) e viste anche loro a 30°. Il
     resto della grafica non cambia.
   - **Colori delle regioni** (quarta versione, richiesta di Paolo): le regioni restano colorate come nelle altre mappe
     (`fondoRegione`: nel tema scuro `EUGENIO.fondoComuni`, il colore della regione schiarito; nel chiaro il colore della
     regione mescolato al 55 % col bianco). Con **più di 10 regioni visibili** tutte grigie (`fondoNeutro()`: `--bordo`
     mescolato con `--carta`, circa rgb(92,88,100) nel tema scuro e rgb(201,197,206) nel chiaro). `coloriVisibili()`
     dice alle barre quali colori di fondo evitare.
   - **Riquadretto sulle aree senza comuni**: le sagome delle regioni hanno `data-nome` (con «regione» o «regione
     scelta»), quindi nelle province senza comuni disegnati compare il nome della regione; nelle altre pagine la regione
     scelta mostra il suo nome dove non ci sono comuni sopra (vuoti lungo i confini).
   - **Più regioni** (`scena({ sagome, comuni })`, 29/10/2026): con i valori per sede la mappa mostra le regioni intere
     che contengono sedi (sagome col loro fondo, contorno e zoccolo comuni) e, sopra, i comuni delle sole province con
     sedi con dati; inquadratura automatica sul loro insieme. La piccola mappa allora cambia solo la regione ricordata e
     i collegamenti (`EUGENIO_PATRIMONIO.territorioAutomatico`). `regione(dati)` resta il caso di una sola regione.
   - L'esportazione (`esporta()`) copia l'SVG e scrive come attributi i colori e gli spessori calcolati dal CSS: fuori
     dal sito `var(--…)` non vale. La copia piatta è `EUGENIO_MAPPA3D.appiattisci(svg, leggero)` (anche per i Pareto):
     toglie classi, dati e strati di servizio, scrive i numeri senza «px» (fpdf2 non li legge); `leggero` (report)
     porta gli attributi comuni sul gruppo e `esporta({ leggero: true })` scrive coordinate intere senza i punti a meno
     di un pixel dal precedente.

### Barre a mattoncini (Patrimonio, «Valori per sede», `valori_sedi.js`)

- **Barre di fronte** (terza versione): la fila di barre di ogni sede è frontale sullo schermo (`rotazione` 0) e ogni
  barra è girata di 30° su se stessa (`torsione`), così si vedono due facce. Con «Le barre ruotano insieme alla mappa»
  **spenta (predefinito)** girando la mappa le barre «controruotano»: ogni gruppo resta con lo stesso orientamento e la
  stessa spaziatura sullo schermo, attorno al punto della sede; accesa, la fila gira con la mappa. Il pulsante «Barre di
  fronte» azzera la rotazione propria delle barre (`barreDiFronte()`). Nella vista isometrica la fila va lungo gli assi
  della mappa, senza torsione.
- **Colori delle barre** (quarta versione): famiglie di tinte per tipo di consumo: **elettricità = verdi**, **gas ed
  energia termica = gialli, arancioni e rossi**, **acqua = azzurri**, **rifiuti, combustibili ed emissioni =
  marroni**, le altre colonne colori liberi. Il tipo si riconosce prima dal nome, nell'ordine: marrone (rifiuti,
  combustibil…, gasolio, olio, pellet, legna, emissioni, CO2/CO₂, anidride carbonica), elettricità (elettric, luce,
  EE, energia attiva), termica (gas, metano, Smc, termic, calore, riscaldamento, vapore, GPL, servizio energia, «S.E.»
  o «SE» come parola a sé), acqua (acqua, idric); se il nome non basta, dall'unità (kg, t, ton, tonnellate, tCO2,
  kgCO2 → marrone; kWh → elettricità; MWh e Smc → termica; m³ e litri → acqua). Dentro la famiglia si sceglie la
  tonalità più lontana (ΔE CIE76) dai colori delle regioni visibili e diversa da quelle già date (due colonne
  elettriche = due verdi distinti); i costi ereditano il colore del consumo abbinato. Il menu del colore offre le
  tonalità delle quattro famiglie e poi gli altri colori.
- **Grattacieli.** La base di ogni sede si proietta con la camera della mappa; la barra si disegna sempre in piedi
  (dal basso verso l'alto dello schermo) come un parallelepipedo con una vista sua: rotazione delle barre (che segue
  l'imbardata della mappa se è spuntato «Le barre ruotano insieme alla mappa») e inclinazione delle barre, regolabili
  dai cursori o con Alt+trascinamento. Facce in tre toni dello stesso colore (tetto schiarito del 30 %, un fianco pieno,
  l'altro scurito del 30 %), linee dei mattoncini più scure, ordine dal fondo al davanti (algoritmo del pittore: prima
  le sedi più in alto sullo schermo, nel gruppo prima le barre più lontane). Più colonne della stessa sede = barre
  affiancate in fila, centrate sulla sede. La prospettiva rimpicciolisce le barre lontane.
- **Unità.** Riga delle unità: se la riga subito sotto i titoli ha solo testo non numerico nelle colonne dei valori, è
  quella delle unità; altrimenti l'unità si cerca nel titolo tra parentesi. Le unità con multipli (Wh…TWh, W…GW,
  J…TJ, g/kg/t, litri e m³, € e k€) si portano all'unità base: kWh e MWh sono la «stessa unità». Senza unità ogni
  colonna ha la sua scala.
- **Scale.** Stessa unità = stessa scala e stesso mattoncino. Unità diverse = una scala per unità: il valore più alto
  di ciascuna arriva all'altezza massima (circa il 28 % del lato corto della mappa, cursore «Altezza delle barre»).
- **Mattoncino.** Vale il più piccolo numero tondo 1, 2, 2,5 o 5 × 10^k (nell'unità più comoda: 2 GWh, non 2.000 MWh;
  litri e m³ restano come nel file) tale che il valore più alto stia in **20 mattoncini al massimo**. I mattoncini sono
  cubi (altezza = lato della base). **Tutte le barre di una mappa hanno la stessa base** (decisione di Paolo, 29/10/2026):
  il lato è l'altezza massima divisa per i mattoncini della scala che ne ha di più; le scale con meno mattoncini arrivano
  più in basso, quindi barre di unità diverse hanno altezze massime diverse. L'ultimo mattoncino in cima è
  parziale.
- **Colori.** All'inizio i sei colori `--serie-1…6` del vestito, prima quelli che si staccano di più dal fondo dei
  comuni; ogni colonna di costo prende il colore del consumo abbinato (stessa posizione). Per ogni colonna si può
  scegliere un altro colore (anche fissi: blu, turchese, verde, viola, arancio, rosso, grigio) e spegnere le barre,
  dalla legenda sotto la sua mappa o dalla casella nel titolo della colonna in tabella. I toni delle facce si rifanno
  all'evento `eugenio:aspetto`.
- **Sedi nello stesso punto** (centro del comune, o coordinate entro circa 100 m): in fila lungo la profondità della
  vista delle barre, la più grande in fondo e la più piccola davanti (`pila: { rango, n }` del gruppo), così si
  vedono tutte.
- **Disegno SVG.** «Scarica il disegno (SVG)» salva la vista così com'è, piatta: titolo, legenda dei colori, valore del
  mattoncino, «Fonte: EuGEnio – eugenio.statocritico.it» con la data e l'attribuzione di Zornade, ANNCSU e ISTAT.
  Con due mappe ci sono due pulsanti (consumi, costi).

### Valori per sede (seconda versione, 29/10/2026)

- **Passi** (terza versione): Elenco degli edifici, Risultato, Sedi e valori, Totali, Costi unitari medi, Consumi per
  sede, Costi per sede, Vista tridimensionale, Generazione del report. Le legende sotto le mappe hanno una riga per
  colonna (casella, colore, nome, «1 mattoncino = …»); «Consumi» e «Costi» sopra le mappe hanno lo stile dei titoli dei
  passi; i pulsanti Accendi/Spegni/Ripristina sono piccoli e sotto le tabelle; le schede dei Pareto vanno a capo
  (nessuna barra di scorrimento).
- **Un solo flusso nella colonna destra**, senza schede: passi numerati di seguito (`EUGENIO_PATRIMONIO.numeraPassi()`
  numera i passi visibili): l'elenco degli edifici, il risultato, le sedi con i valori (`#valori`), i totali, i costi
  unitari medi, i consumi per sede (tabella + Pareto), i costi per sede (tabella + Pareto), la vista delle barre e il
  report. Il colore e la casella «mostra» di ogni colonna stanno nella legenda sotto la sua mappa (vicino a ciò che
  cambiano); la casella «mostra» c'è anche nel titolo della colonna in tabella, e le due restano allineate.
- **Valute** = costi: unità con un simbolo o un codice di valuta (€, EUR, euro, €/anno, k€, migliaia di euro, $, USD,
  £, GBP, CHF, ¥, JPY, CNY, ₹, zł…), anche tra parentesi nel titolo, oppure simboli accanto ai numeri in almeno metà
  delle celle («€ 1.234,56»). Le altre colonne sono consumi. Con entrambi: due mappe nella colonna sinistra (sopra i
  consumi, sotto i costi, `.mappa-area.due-mappe`, non più fissa), due tabelle, due riquadri di Pareto; con un solo
  tipo una sola mappa.
- **Abbinamento per posizione**: la i-esima colonna di consumo (da sinistra) va con la i-esima di costo; costo unitario
  medio = Σ costi / Σ consumi sulle sole sedi con entrambi i valori, in unità composta (valuta/unità del consumo: €/MWh,
  €/Smc, €/m³); per l'energia sempre **€/MWh con 2 decimali**, anche se i consumi sono in kWh (decisione di Paolo, 29/10/2026: il
  file d'esempio mostra 302,38 €/MWh); gli altri prezzi con 3 decimali sotto 10; `k€` si porta in €. Nella tabella dei costi, a richiesta, anche il costo unitario di ogni sede.
- **Territorio**: regione di ogni sede con le coordinate (punto nel poligono della regione, altrimenti la più vicina);
  sedi senza coordinate col comune riconosciuto → **centro del comune** (`x`, `y` di `RR.json`, cercato prima nelle
  regioni delle altre sedi, poi nelle altre), segnalato in tabella («posizione: centro del comune»); comune e provincia
  di ogni sede col punto nel poligono del comune.
- **Sedi accese**: casella sull'intestazione di riga (tutte e due le tabelle, allineate) e pulsanti «Accendi tutte»,
  «Spegni tutte», «Ripristina» per le sedi e per le colonne di ogni tabella. Scelta automatica (e «Ripristina»): in un
  comune con più di tre sedi con dati sono accese le **tre col valore più alto nella prima colonna di consumo** (se
  manca, nella prima colonna con un valore; scelta documentata: sommare colonne di unità diverse non ha senso); le
  altre restano in tabella, spente. **Totali e Pareto usano sempre tutte le sedi del file**; le mappe solo le accese.
- **Totali** (`table.totali`, cifre grandi): somma di ogni colonna, prima i consumi e poi i costi, con il numero di
  sedi che hanno il dato.
- **Pareto**: un riquadro a schede (una per colonna) per i consumi e uno per i costi; ogni scheda è un grafico di
  `grafici.js` (`registra` con il pulsante ↗, `osserva` col riquadretto): sedi in ordine decrescente a barre, curva
  cumulata in % sull'asse destro, linea dell'80 % (`--segno`, tratteggio `7 4`), frase «le prime k sedi su n fanno
  l'80 %».
- **Report** `valori_sedi` (PDF, Excel, ODS con `report.js`): totali e costi unitari medi, mappe, Pareto dei consumi e
  dei costi, tabelle dei consumi e dei costi. Mappe e Pareto vanno al server come SVG piatti in base64 disegnati coi
  **colori di stampa** (tema chiaro, vestito Corallo, applicati e tolti nello stesso istante con le transizioni spente:
  l'utente non vede nulla). In Excel e ODS solo totali e tabelle.
- **File d'esempio** (`esempi/valori_sedi_esempio.csv`, generato con seme fisso): 13 ospedali con energia elettrica
  (kWh, da 500.000 a 14.000.000), gas (Smc), acqua (m³) e i tre costi (€) nello stesso ordine; il prezzo
  dell'elettricità va da 280 a 320 €/MWh (costo = kWh / 1000 × prezzo). La prima riga è una nota che comincia con `#`
  (ignorata da valori e geolocalizzazione) e fa riconoscere il file: allora l'avviso «Dati di esempio non reali»
  compare in fondo alla colonna sinistra (subito prima delle fonti «Particelle catastali…»), sotto i titoli di
  totali e tabelle e in cima al report. Titolo «Dati di esempio non reali» (senza virgola).

## File caricati (`tabelle.js`, dal 29/10/2026)

Tutti i campi di caricamento accettano CSV e TXT, Excel (`.xlsx`) e OpenDocument (`.ods`). `EUGENIO_TABELLE.leggi(file)`
riconosce il tipo dall'estensione e dai primi byte (`PK` = archivio zip, cioè xlsx o ods; `D0 CF 11 E0` = vecchio `.xls`):
i CSV si leggono nel browser (UTF-8, altrimenti Windows-1252), i fogli di calcolo vanno a `/api/converti`, che restituisce
il primo foglio come CSV col punto decimale; se i fogli sono più di uno la pagina lo dice («è stato letto il primo,
«X»»). Il `.xls` si ferma con un messaggio che chiede di salvarlo come `.xlsx`, `.ods` o `.csv`. La Previsione manda il
file al server così com'è (anche `/api/previsione` legge xlsx e ods) e controlla solo il `.xls`.

## Loghi

I loghi sono in `logo/<vestito>/`, in versione `_scuro` e `_chiaro`:

- `logo_orizzontale`;
- `scritta`;
- `simbolo`;
- `icona_64`, `icona_32` e `icona_16`.

Tutte le `<img data-logo="NOME">` prendono il file `logo/<vestito>/NOME_<tema>.svg`. Lo fanno così:

- nella testata, `<script>eugenioLoghi()</script>` subito dopo il marchio;
- nel piè di pagina, il simbolo viene aggiornato da `aspetto.js`.

Il `logo_orizzontale` (27/10/2026 sera) ha la stessa geometria del logo dei report: la E di «EuGEnio» è alta quanto
l'edificio, la base del simbolo è sulla linea di base della scritta e il tetto sporge un po' sopra la E
(simbolo `scale(0.85)` traslato, scritta spostata a sinistra di 34,4 unità, `viewBox="0 30 333 61"`). In testata è
alto 28 px sul computer (153 px di larghezza, circa +40 % rispetto a prima) e `min(30px, 7.7vw)` sul telefono.

L'icona del browser è sempre Corallo chiaro (`icona_32_chiaro.svg`, `icona_16_chiaro.svg`).

## Variabili principali (`stile.css`)

| Variabile | Uso |
|---|---|
| `--carta`, `--foglio`, `--rialzo`, `--tinta`, `--linea`, `--bordo` | fondi, riquadri, bordi |
| `--inchiostro`, `--tenue` | testo e testo secondario |
| `--primario`, `--primario-forte`, `--su-primario`, `--profondo` | colore del vestito: link, pulsanti, barre, titoli dei grafici |
| `--segno` | valore di legge e comune scelto |
| `--successo`, `--attenzione`, `--errore` (e i `-fondo`) | stati e messaggi |
| `--serie-1` … `--serie-6` | serie dei grafici, una per tratto: continua, `7 4`, `2 3`, `10 3 2 3`, `12 5`, `1 4` |
| `--scala-da`, `--scala-a` | mappa della Previsione e striscia delle zone climatiche, dal chiaro allo scuro |
| `--reg-01` … `--reg-20` | colori delle regioni (codice ISTAT), letti da `minimappa.js`; cambiano con il tema e sono uguali in tutti i vestiti. Nel tema scuro (27/10/2026 sera): regioni vicine al 50 %, piccola mappa all'80 %, e i comuni della regione scelta riempiti con il colore della regione schiarito del 18 % (`EUGENIO.fondoComuni`), così la regione scelta è la più luminosa e i confini comunali scuri si vedono; nel tema chiaro tutto come prima (comuni in `--linea`) |
| `--freddo`, `--gelo`, `--avviso`, `--fuoco` | vecchi nomi, rimasti come alias di `--primario`, `--profondo`, `--segno`, `--tinta` |
| `--ind-ente`, `--ind-regione`, `--ind-italia`, `--ind-risc`, `--ind-ele`, `--ind-altre` | alias delle serie per `indicatori.js` |

Ogni vestito ridefinisce solo:

- fondi e testo;
- `--primario`, `--primario-forte`, `--su-primario`, `--profondo`, `--curva`;
- `--segno`;
- `--scala-da` e `--scala-a`.

Serie, regioni e stati restano quelli di Corallo.

I caratteri sono in `font/`. Hanken Grotesk, variabile, è usato per il testo. Barlow 500, 600 e 700, da
`@fontsource/barlow` 5.3.0 con licenza OFL, è usato per i titoli.

## Come aggiungere un vestito (per esempio in un mirror)

1. **In `stile.css`**, copia i due blocchi di un vestito esistente:
   - `:root[data-vestito="…"]:not([data-theme="light"])`;
   - `:root[data-vestito="…"][data-theme="light"]`.

   Cambia il nome e i colori. Controlla il contrasto: almeno 4,5:1 per testo e link su `--carta` e `--foglio`, e per
   `--su-primario` su `--primario`.
2. **Sempre in `stile.css`**, aggiungi i due colori del campione dell'elenco:
   - `.vestito-elenco li[data-vestito="…"] .asterisco`;
   - la stessa regola preceduta da `[data-theme="light"]`.
3. **Loghi:** crea `logo/<nome>/` con gli stessi 12 file SVG. I quattro colori da sostituire sono nelle note di
   Claude Design: E-G-E, palazzo e lettere, curva, punto.
4. **Nell'HTML di ogni pagina:**
   - aggiungi il nome all'espressione `/^(ambra|indaco|lime|verde)$/` dello script nel `<head>`;
   - aggiungi una voce `<li role="option" …>` nei due elenchi `#vestiti-elenco` e `#vestiti-telefono`.
5. **In `aspetto.js`**, aggiungi il nome in `VESTITI`.
6. **Versione nella cache:** aumenta il numero `?v=` in tutte le pagine.

I report (PDF, Excel e ODS) non cambiano con il vestito. Usano:

- testo nero;
- link in blu scuro #1A3F8F;
- il logo Corallo chiaro;
- `SERIE_STAMPA` in `report.py` per i grafici.

## Menu a gruppi (dal 03/11/2026)

- Seconda riga della testata: sette gruppi di servizi dal 14/11/2026 (Clima e meteo, Patrimonio, Edificio, Trattamento aria, Cogenerazione,
  Fotovoltaico e, dal 05/11/2026, **Statistiche** con «Costi energetici Sanità»), ognuno un `<details class="voce-gruppo">` con `<summary>` (titolo con la freccina) e
  `<ul class="tendina">`. Il gruppo della pagina aperta ha `data-attivo` (sottolineato nel colore `--primario`), la voce
  `aria-current="page"`: li mette `costruisci_pagine.py`.
- La tendina è un riquadro `--foglio` con `--ombra-2`, voci alte almeno 2,6rem; gli ultimi tre gruppi (dal 14/11/2026) si aprono verso
  sinistra per non uscire dalla finestra. Le voci non ancora pronte hanno l'etichetta `.cantiere` («in sviluppo» o
  «licenza GME»).
- **Comportamento dal 04/11/2026** (`aspetto.js`; senza JavaScript il clic apre e chiude la tendina come prima):
  - **tendina a scomparsa**: si apre al passaggio del mouse sul gruppo e al fuoco da tastiera sul titolo (Tab), si chiude
    quando il mouse esce (dopo 180 ms; un ponte invisibile `.tendina::before` copre lo spazio tra titolo e tendina), con
    Esc, con un clic fuori o quando il fuoco esce;
  - **clic sul titolo = fissa il gruppo** (anche Invio o Spazio): le voci compaiono **in orizzontale** in
    `nav.riga-fissata`, una riga a tutta larghezza **nera** (`--nero-riga: #000`) sotto la barra dei menu, e il titolo
    diventa una linguetta nera unita alla riga; la tendina di quel gruppo non si apre più. Clic su un altro gruppo: la
    riga passa a quello. Secondo clic sullo stesso titolo: la riga sparisce e torna la tendina;
  - la riga è nera in tutti e cinque i vestiti e in tutti e due i temi; testo `--testo-riga` (#f2f2f2, 19:1), voci GME
    `--tenue-riga` (#a3a3a3, 8:1), accento `--accento-riga` = primario del vestito nel tema scuro (Corallo #ff7a50, Ambra
    #f4b13e, Indaco #8aa4ff, Lime #c6e85a, Verde #2ecc7a: sul nero sempre ≥ 6:1) per la voce della pagina aperta
    (sottolineata), l'etichetta «sperimentale» e il contorno del fuoco; etichette `.cantiere` più piccole (.62rem);
  - sul computer le voci che non stanno in una riga vanno a capo (Edificio, 8 voci, a 1366 px: due righe); sotto gli
    861 px la riga scorre in orizzontale **dentro di sé** (la pagina no), mostra il nome del gruppo e il pulsante × per
    chiuderla, e parte già scorsa fino alla voce della pagina aperta;
  - la scelta resta nel browser (`localStorage` «menu-fissato», sempre in try/catch): lo script del `<head>` mette
    `data-menu-fissato` su `<html>` prima del CSS, così la riga ha il suo posto (2,75rem) e la pagina non salta;
  - suggerimento sul titolo (`title` e descrizione per i lettori di schermo con `aria-describedby`), secondo lo stato:
    «Clicca qui per fissare il menu Patrimonio sotto la barra» / «Clicca qui per richiudere la barra di Patrimonio e
    tornare al menu a tendina»; `aria-pressed` dice se il gruppo è fissato, `aria-controls` punta alla riga;
  - tastiera: ↓ e ↑ portano alle voci (sul gruppo fissato ↓ porta nella riga), Inizio e Fine alla prima e all'ultima;
    ← e → passano al gruppo vicino (nella riga: tra le voci); Esc chiude la tendina (nella riga rimette il fuoco sul
    titolo); Tab fuori dal gruppo e clic fuori lo chiudono. Un solo gruppo aperto alla volta.
- **Voci in attesa della licenza GME** (dal 04/11/2026; Cogenerazione: Spark spread, Cogeneratore, Confronto, Rischio,
  CAR; Fotovoltaico: Prezzo catturato): **non sono collegamenti** ma `<span class="voce-gme" data-pagina=…
  aria-disabled="true" title="In attesa di autorizzazione dal GME">` con il nome in `.voce-nome`, l'etichetta «licenza
  GME» a bordo tratteggiato e un testo per i lettori di schermo; colore `--tenue`, `cursor: not-allowed`, non prendono il
  fuoco. Vale nella tendina, nella riga fissata, nel menu del telefono e negli elenchi «Nello stesso gruppo» delle pagine
  segnaposto. Un tocco o un clic mostra la nota scritta (classe `con-nota`, per il telefono dove il `title` non compare).
  Le pagine restano; sulla loro pagina la voce ha `aria-current` e il gruppo `data-attivo`.
- Sotto gli 861 px la seconda riga sparisce: i gruppi sono `<details class="pannello-gruppo">` richiudibili dentro il
  pulsante Menu, con quello della pagina già aperto; poi «Altre pagine» e «Aspetto».
- **Esempi** e **Contributi** (15/11/2026) tra le voci informative della prima riga (e tra le «Altre pagine» del
  telefono): … Novità · Esempi · Contributi · Contattaci. Esempi era all'inizio l'ultima voce della seconda riga
  (`a.voce-diretta`), spostato la sera del 15/11. Da 861 px la riga dei gruppi va a capo quando non ci sta (sotto
  ~1.000 px due righe, approvato da Paolo) e `aspetto.js` gira le tendine che uscirebbero dalla finestra.
- Voci informative (Come funziona, F.A.Q., Sitografia, Mirror, Contattaci) nella prima riga a destra; «Indicatori» è
  diventato «Costi energetici Sanità» nel gruppo Statistiche (05/11/2026, stesso indirizzo `indicatori.html`).
- **Etichette brevi** (05/11/2026, seconda pubblicazione) nella tendina e quindi nella riga fissata, che la copia:
  - «sperimentale» → `<span class="cantiere prova breve" title="sperimentale">` con «S» (`aria-hidden`) e il testo intero in
    `.solo-lettori`; stessi colori di prima (bordo e testo `--primario`; nella riga `--accento-riga`);
  - «licenza GME» → `<span class="cantiere breve" title="licenza GME: …" aria-hidden="true">GME</span>` (il testo per i
    lettori di schermo è già sulla voce), bordo tratteggiato come prima;
  - «in sviluppo» → `<span class="cantiere sviluppo breve" title="in sviluppo">` con un **triangolo giallo** SVG in linea
    (`fill="#f5c400"`, bordo e punto esclamativo `#1a1a1a`, 1,15rem): il bordo scuro lo stacca dal bianco del tema chiaro
    (giallo da solo 1,6:1), il giallo dal fondo scuro e dal nero della riga (oltre 10:1); non dipende dal vestito;
  - nel **menu del telefono** e negli elenchi «Nello stesso gruppo» restano le parole intere (c'è spazio);
  - le etichette brevi hanno `position: relative` (e `.riga-voci > li` anche): i testi `.solo-lettori` assoluti restano
    dentro la riga che scorre e non allargano la pagina sul telefono.
- Pagine segnaposto: `<main class="articolo segnaposto">` con `.gruppo-servizio`, `.stato-pagina` (pallino nel colore
  `--attenzione`), sezioni «Cosa farà», «Come funzionerà», «Fonti previste» (`.fonti-pagina`, licenza in
  `.licenza`), «Nello stesso gruppo» (`.stesso-gruppo`, pillole). Mai dati inventati.

## Ortofoto e pagina 3D, Fase B (04/11/2026)

- **Attribuzione delle ortofoto sempre visibile**: sotto ogni mappa con un'ortofoto c'è `.attribuzione-ortofoto` con la
  citazione, la licenza (collegamento alla scheda della fonte) e, se serve, «in attesa di conferma» o «solo
  consultazione». Vale anche per le mappe future con ortofoto; nei report la stessa citazione va nella didascalia.
- **Fonti** nella pagina Ortofoto: `fieldset.fonti-ortofoto` con una `label` per fonte (radio, nome in grassetto, dettagli
  in `--tenue`), bordo `--primario` sulla scelta; etichetta di stato `.stato-fonte` (`confermata` in `--successo`,
  `da-confermare` in `--attenzione`).
- **Facciate al sole**: lastre sottili (0,4 m) davanti ai pezzi esposti, colori fissi da `#ffffcc` a `#41b6c4` a
  `#253494` (più scuro = più kWh/m²), lontani dal corallo dell'edificio scelto; campione `.pallino.facciate` nella legenda.
- `label.casella` (casella e testo sulla stessa riga, testo normale) e `.carica-file` (etichetta-pulsante per i file).

## Mappe MapLibre: confini, avvisi e immagini (05/11/2026)

- Ogni mappa MapLibre che serve a orientarsi (Ortofoto, Modelli 3D) ha i **confini ISTAT** di `confini_gl.js`: regioni
  sempre, con un alone del colore della carta sotto la linea dell'inchiostro; province da zoom 7; comuni tratteggiati da
  zoom 9; regione e comune scelti nel colore principale del vestito. Seguono tema e vestito (`eugenio:aspetto`).
- Gli **avvisi sulla mappa** (`.avviso-mappa`) stanno in alto a sinistra, sul fondo del foglio con il bordo sinistro
  arancio di attenzione, non intercettano il mouse e dicono cosa si vede al posto di quello che manca.
- **Immagini scaricate** (`esporta_mappa.js`): la vista com'è, sotto una fascia bianca con testo nero (come i report) con
  titolo, eventuale avviso dei dati sintetici in rosso scuro, licenza e citazione di ogni fonte e «Fonte: EuGEnio –
  eugenio.statocritico.it (CC BY 4.0)». Pulsanti «Scarica l'immagine: JPG PNG PDF» sotto la mappa.
- La piccola mappa d'Italia va in alto a destra accanto al titolo anche in queste pagine (`minimappa.js`, stesse regole).
- **Salvataggio** (05/11/2026, seconda pubblicazione): dove il browser ha `showSaveFilePicker` (Chrome, Edge sul computer)
  la finestra «Salva con nome» si apre nel clic e il messaggio «Immagine salvata: nome (dimensione)» compare solo dopo la
  scrittura; altrove «Download avviato…» e un collegamento `.salva-a-mano` «Salva …» da cliccare. Mai «scaricata» prima di
  saperlo. Il messaggio va nell'elemento passato a `pulsanti()` (`#messaggio-immagine`).
- **Livelli e legenda degli strati** (05/11/2026, `strati_gl.js`): caselle `label.casella-strato` in `.caselle-strati`
  (in Modelli 3D dentro `fieldset.livelli-mappa` «Livelli della mappa» con la casella Ortofoto e la scelta della fonte);
  con un livello acceso `.legenda-strati` sotto la mappa mostra per ogni strato un segno `.segno-strato` (linea di 22 px nel
  colore dello strato: giallo `#ffd400` le particelle, azzurro `#00e5ff` i contorni degli edifici, scelti per staccarsi
  dalle foto e dal corallo dell'edificio scelto), la legenda, la fonte e la licenza (collegamento); le stesse righe vanno
  nella fascia dell'immagine scaricata. Gli strati si vedono da zoom 16: sotto, la legenda dice «avvicinati».
- **Ricerca** (`cerca_luogo.js`): stessi due moduli in Ortofoto e Modelli 3D (`.cerca-edificio`), con la riga
  `#messaggio-cerca` che cita la fonte del punto (ANNCSU o Zornade come collegamento); il punto è un pallino nel colore
  principale con il bordo bianco; in Modelli 3D si trascina (cursore «move», poi «grabbing»).

## Sotto la mappa: frecce, limiti, colore degli edifici, ricerca (09/11/2026)

- **Frecce dell'ortofoto** (`.sposta-ortofoto`): una sola riga, mai a capo: quattro frecce quadrate di 1,85 rem (← ↑ ↓ →),
  «1 m» in tenue, lo stato (`.sposta-stato`, accorciato con i puntini e intero nel `title`; in grassetto quando la foto è
  spostata) e «Azzera» (`.bottone.secondario.piccolo`). Il contenitore `#sposta-ortofoto` si restringe (`min-width: 0`).
- **Nota dei limiti** (`.aiuto.nota-limiti`, creata da `protezione.js`): stesso testo delle altre note sotto la mappa, ma
  con il colore dell'inchiostro, in grassetto e con il bordo sinistro `--attenzione` (come `.fonti-corpi` usa il primario):
  si vede, non è un errore rosso. Va **subito sotto la mappa, prima di «Genera il 3D»** (`#comandi-edificio`) o dei comandi
  di Ortofoto; sparisce da sola quando la fonte risponde.
- **Colore degli edifici** (Modelli 3D e pagine 3D): menu a discesa con le classi del menu dell'asterisco della testata
  (`.vestito.colore-edifici`, `.vestito-pulsante`, `.vestito-elenco.a-discesa`, voce scelta «in uso»), ma il pulsante è
  una pillola con un quadratino del colore (`.campione-colore`) e il nome; l'elenco si apre verso destra (`left: 0`). Colori
  fissi uguali nei due temi (giallo `#e0b400`, rosso `#c62828`, indaco `#4757c9`, violetto `#8a4fd0`; grigio = `--serie-6`
  del tema); l'edificio scelto resta nel colore principale del vestito, gli edifici OSM marroni `#9a6440`. Accanto la
  casella «Alberi» (`label.casella-strato`), pallino `.pallino.alberi` `#5f9a45` in legenda. Dal 09/11/2026 b sotto la
  mappa (vedi sotto), non più nel pannello di destra.
- **Ricerca** (09/11/2026 b): **un solo modulo** `.cerca-edificio form.cerca-modulo` a righe (`.riga-cerca`): Comune
  (tutta la larghezza), Indirizzo (tutta la larghezza), Foglio e Particella affiancati (`.riga-catasto`, ognuno almeno
  8rem; sotto 600 px metà e metà), poi `.riga-pulsanti` con «Cerca l'indirizzo», «Cerca la particella» e un solo «Reset»
  (`.cerca-reset`), tutti `.bottone.secondario`; modulo al più 36rem. Niente più due blocchi con due «Comune».
- **Colore e Alberi sotto la mappa** (09/11/2026 b): `.aspetto-3d` sta in `.comandi-edificio`, dopo `#sposta-ortofoto`
  (che prende solo il suo spazio, `flex: 0 1 auto`; stato al più 10rem con i puntini); etichetta visibile breve «Colore»,
  nome intero nel `title`. A colonna stretta il gruppo va a capo intero.
- **Clic sulla mappa**: non sposta mai la vista (regione e comune si evidenziano con il bordo nel colore principale).
- **Coperture** (09/11/2026 c): passo `#passo-coperture` del pannello di destra, tra «Edificio» e «Corpi». Tegola: pulsante
  `.bottone.secondario.tegola` con l'icona `svg.icona-tegola` (24×24, tratto `currentColor` 1,6, rombo isometrico con lo
  spessore e due scanalature) e la scritta «Tegola»; acceso (`aria-pressed="true"`) sfondo mattone `#b04a24` e testo
  bianco (contrasto 5,4:1); sulla mappa il cursore è una tegola mattone `#c4572e` con il mirino (data URI, ripiego
  `crosshair`) e nel 2D i corpi con il tetto a falde hanno il bordo `#c4572e`. Inclinazione: campo numerico 5,5em con «°».
  «Reset piani» apre accanto `.conferma-reset` («Sì, riporta tutti piani» pieno, «Annulla» secondario): mai `confirm()`.
  «Importa tetti» è un'etichetta-pulsante con il campo file trasparente sopra (focus visibile con `:focus-within`).
- **Modelli 3D senza Coperture** (10/12/2026): la sezione resta solo nelle pagine Edificio e Fotovoltaico; in Modelli 3D
  i tetti sono stimati e la vista three.js (`vista3d.js`) disegna falde vere e finestre ipotetiche: vetro scuro
  (circa `#0b0f14` mescolato al colore del corpo), di notte luce calda (`#ffc27a` circa), marcapiani più scuri del 10 %,
  volumi tecnici più scuri del 28 %, retino degli edifici pubblici (`#c2185b` su `rgb(214,210,218)`) anche lì; campione
  `.pallino.finestre` in legenda; casella «Finestre (stima)» (`label.casella-strato`) nei Livelli della mappa.
- **Rilievo** (09/11/2026 c): niente più gruppo «Rilievo ×1 ×1,5 ×2» nella barra della vista 3D.
- **Maniglia della mappa** (09/11/2026 d): `.maniglia-mappa` sotto la mappa, alta 16 px, con una barretta di 56 × 5 px
  (`--bordo`, `--inchiostro` al passaggio e durante il trascinamento), cursore `ns-resize`, `touch-action: none`, focus
  visibile; la mappa con l'altezza scelta ha `.altezza-scelta` (`flex: none`).
- **Indicatore di caricamento** (09/11/2026 d, e): `.carico-mappa` in basso a sinistra sopra la scala, pillola con fondo
  `--foglio` all'88 %, bordo `--bordo`, al più 40 px di altezza, testo `clamp(11px, .85vw, 14px)`; **clessidra** SVG
  (`svg.carico-icona`, width/height espliciti, `clamp(16px, 1.4vw, 26px)`, tratto `currentColor`) che si capovolge in 2,4 s
  (ferma con `prefers-reduced-motion`); non intercetta il mouse. Attenzione: dentro `.mappa` la regola generica `.mappa svg
  { width: 100% }` vale per ogni SVG: un'icona va sempre dimensionata con un selettore più forte.
- **Alberi indicativi da OpenStreetMap** (09/11/2026 d): verde chiaro `#a9c98a`, distinto dalle chiome LiDAR (dal `#3f6f2f`
  al `#86b860` secondo l'altezza).

## Trattamento aria: diagramma dell'aria, passo 1 e gruppi di ore (14/11/2026)

- **Menu**: gruppo «Trattamento aria» con il sottotitolo non cliccabile «Psicrometria» (`li.voce-sottotitolo`: maiuscoletto
  `--c-xs` in `--tenue`, nella riga nera `--tenue-riga`); le voci hanno la «S» come le altre sperimentali.
- **Layout** (`main.strumento.pagina-aria`): la colonna sinistra non è fissa (mappa alta `clamp(240px, 38vh, 440px)` e sotto
  il diagramma), la pagina scorre; il divisore funziona come nelle altre pagine.
- **Diagramma** (`diagramma_aria.js`): canvas nitido con `devicePixelRatio`, ridisegnato a `eugenio:aspetto`,
  `eugenio:ridimensiona` e al cambio di larghezza. Pulsanti a pillola «Psicrometrico» / «Mollier» (`.aria-vista`, scelto =
  fondo `--primario`), a destra il pulsante ↗ di `grafici.js` (il riquadro mostra lo stesso disegno in SVG, con zoom e
  suggerimenti). Scale fisse del foglio Excel: T −10…50 °C e x 0…30 g/kg (x a destra); Mollier x 0…30 g/kg e Y −10…50.
  Colori: nel tema chiaro e nelle immagini quelli del foglio (saturazione nera 2,25 px, UR grigie `#7F7F7F`, entalpia
  `#2E75B6`, volume `#548235` tratteggiato `5 3`, isoterme `#C9C9C9` e ogni 5 °C `#7F7F7F`, griglia `#BFBFBF`/`#E7E6E6`);
  nel tema scuro inchiostro, `--tenue` e `--linea` del tema, entalpia `#6EA8DE`, volume `#8CC46A`. ESTATE blu `#0070C0`
  (scuro `#4DA3FF`), INVERNO rosso `#C00000` (scuro `#FF6B6B`): colori `"estate"` e `"inverno"` degli strati. Scritte
  12 px (tacche e titoli degli assi) e 10,5 px (curve); le etichette delle curve che si sovrapporrebbero si saltano, quelle
  dei punti hanno la precedenza e un fondo.
- **Nuvole di punti**: accumulo per pixel su un canvas a parte (o celle di densità, `modo: "densita"`), trasparenza che
  scende con il numero di punti (25/√n, tra 0,03 e 0,9) così le zone fitte sono più piene; colori delle serie `--serie-1…6`
  (i gruppi di ore usano `--serie-1…4`).
- **Immagini** «Scarica l'immagine: PNG SVG» (1200 × 840 px, PNG al doppio): fondo bianco e colori del foglio, fascia sotto
  con titolo, avviso dei dati sintetici in rosso scuro, fonti, pressione e «Fonte: EuGEnio – eugenio.statocritico.it (CC BY
  4.0) · vista del …», come le immagini delle mappe (`esporta_mappa.js`); stesso messaggio «Download avviato…» con il
  collegamento «Salva …».
- **Passo 1** (`scelta_aria.js`): «Comune» (elenco dei comuni della regione, o tocco sulla mappa), cursore a scatti
  `input[type=range]` con le etichette sotto (`.aria-cursore-scala`), riga della disponibilità in `.aiuto`, messaggi in
  `.messaggio`; in prova il riquadro giallo «Dati sintetici di prova». Livello di progetto: `fieldset.aria-livello-campi`
  con due `select` (e il campo libero per «altro…»).
- **Gruppi di ore** (`gruppi_ore.js`): un `fieldset.aria-gruppo` per gruppo con il bordo sinistro nel colore del gruppo,
  campione, nome (va in legenda), «Mostra», «Togli»; pulsanti dei preset piccoli; campi data «gg/mm», ore 0–24, giorni;
  conteggio delle ore sotto; «Aggiungi un gruppo» fino a 4.

## Numeri (20/11/2026, regola per tutte le pagine)

**Numeri sempre con il punto delle migliaia, anche a 4 cifre** (1.234, 8.760 ore, 2.250 GG; non 1234) e la virgola dei
decimali. `Intl.NumberFormat("it-IT")` e `toLocaleString("it-IT")` raggruppano da soli solo da 5 cifre: non usarli
direttamente per i numeri, ma il modulo comune **`numeri.js`** (`window.EUGENIO_NUMERI`), caricato nella testa di ogni
pagina (`parti/testa.html`, prima degli script delle pagine):

- `EUGENIO_NUMERI.formato(v, decimali = 0, minimi = decimali, vuoto = "–")`: al più `decimali` cifre decimali, almeno
  `minimi` (`formato(1234.5, 1)` = «1.234,5», `formato(0.25, 2, 0)` = «0,25»); `vuoto` per null, "" e valori non finiti.
  Usa `useGrouping: "always"` dove il browser lo conosce, altrimenti mette il punto a mano nella parte intera.
- `EUGENIO_NUMERI.raggruppa(testo)`: il punto nella parte intera di un numero già scritto senza raggruppamento.
- Nei moduli che girano anche in node (prove) o in un Web Worker: `const NUMERI = () => (typeof EUGENIO_NUMERI !==
  "undefined" ? EUGENIO_NUMERI : require("./numeri.js"))` (il worker lo carica con `importScripts`, come `dbtr_worker.js`).
- **Solo per il testo mostrato** (pagina, suggerimenti, riepiloghi, messaggi, assi, immagini e PDF). Mai nei file CSV,
  Excel e ODS (lì i numeri restano numeri, o testo con la sola virgola decimale per Excel italiano), nei campi
  modificabili, negli indirizzi e nei parametri, e mai per date, anni, codici (ISTAT, CAP, catastali), numeri di
  versione e coordinate.

## Collegamento a questa simulazione (20/11/2026, regola per le pagine future)

Richiesta di Paolo: nelle pagine che funzionano a scelte (non con un file caricato) l'utente salva un indirizzo e,
riaprendolo, riparte esattamente dalle stesse scelte. Modulo comune `collegamento.js` (`window.EUGENIO_COLLEGAMENTO`),
stile `.collegamento-simulazione` in `stile.css`; inventario delle pagine nel README della fase 5 (§ «Collegamento a questa
simulazione»), prove in `tests/test_collegamento_browser.py`.

- **Riquadro** «Collegamento a questa simulazione» creato dal modulo **in fondo al pannello di destra** (`main > .pannello`)
  o, nelle pagine a una colonna (`main.articolo`), in fondo a `main`; in tutte e due, se c'è, subito prima di «Nello stesso
  gruppo» (titolo `#stesso-gruppo`). Un elemento `#collegamento-simulazione` nella pagina, se c'è, lo ospita al posto di
  questi. Dentro: titolo
  (h2 `.collegamento-titolo`, `--c-l`), campo di sola lettura con l'indirizzo completo (carattere a spaziatura fissa, fondo
  `--rialzo`, si seleziona tutto al fuoco), pulsante «Copia» (`.bottone.secondario`; Clipboard API, ripiego su selezione +
  `document.execCommand("copy")`; esito «Copiato» in `--successo`, `role="status"`), la riga di aiuto «Salvalo o mandalo:
  riaprendolo la pagina riparte con le stesse scelte; non contiene file caricati.» e, se serve, l'avviso dell'indirizzo
  troppo lungo (bordo sinistro `--attenzione`). Nel pannello niente riga sopra (c'è già quella dei passi). A 375 px il campo
  si restringe e il pulsante va a capo se serve: nessuno scorrimento orizzontale.
- **Stato nella query string**, con parametri leggibili e nomi brevi in italiano (`comune`, `anni`, `regione`, `modo`,
  `lat`, `lon`, `z`, `fonte`…); liste separate da virgole (`var=t_media,pioggia`), valori composti con `*` e voci con `_`
  (`punti=44.139412*12.243101_44.06*12.56`, `gruppi=Estate*1*10*0106*3009*0*24*t`): caratteri che l'indirizzo non trasforma
  in `%..`. Il modulo riscrive l'indirizzo con `history.replaceState` dopo ogni `input`, `change` o clic (350 ms di ritardo,
  non a ogni tasto) e anche quando la pagina lo cambia da sé (avvolge `history.replaceState`): il campo segue sempre
  l'indirizzo. All'apertura senza parametri l'indirizzo non si tocca finché l'utente non cambia qualcosa.
- **Parametri che le pagine usavano già** (`?regione=`, `?comune=`, `?vista=italia`, `?modo=`, `?lat=&lon=&z=`, `?dataset=`,
  `?ente=`, `?edificio=`, `?istat=`, `?prova=1`…): restano com'erano e sono la base del collegamento; il modulo aggiunge e
  toglie solo i suoi. La regione della piccola mappa (`minimappa.js`) va nell'indirizzo, così vale più di quella ricordata
  nel browser; le pagine in cui la regione è solo un'evidenziazione (MapLibre) la escludono con `regione: false`.
- **Limiti**: niente dati di file caricati (CSV, Excel, DXF/IFC, DBTR, visure, sedi o punti di un elenco), niente nomi né
  dati personali (email, nomi delle sedi), niente segreti; tutto nel browser, niente al server. Oltre 2.000 caratteri il
  collegamento tiene solo le scelte principali (`principali` della registrazione; i controlli con
  `data-collegamento-secondario` cadono per primi) e lo dice.

### Come aggiungere il collegamento a una pagina nuova

1. `<script src="collegamento.js?v=…"></script>` subito dopo `aspetto.js` e **prima** dello script della pagina (la
   versione la tiene allineata `costruisci_pagine.py`).
2. **Controlli semplici** (`input`, `select`, `textarea` con un `id`): attributo `data-collegamento` (vuoto = l'id come
   nome del parametro, altrimenti il nome breve: `data-collegamento="anno"`); i radio con lo stesso `name` hanno tutti
   `data-collegamento="nome"`. Anche quelli creati dallo script (`campo.dataset.collegamento = "…"`). Il modulo li legge
   (caselle `1`/`0`) e all'apertura li rimette **nell'ordine della pagina**, aspettando le opzioni dei menu che arrivano
   dopo (regione → comune → ente…), con gli eventi `input` e `change`: la pagina reagisce come a una scelta a mano.
   Mai sui campi di file, password ed email (il modulo li salta comunque).
3. **Scelte che non sono controlli** (clic sulla mappa, pulsanti, elenchi, vista della mappa) con una registrazione:
   ```js
   if (window.EUGENIO_COLLEGAMENTO) window.EUGENIO_COLLEGAMENTO.registra({
     chiavi: ["anno", "punti"],                 // parametri gestiti (tolti quando la scelta sparisce)
     principali: ["anno"],                      // restano anche con un indirizzo troppo lungo
     pronto: () => stato.pronto,                // facoltativo: si aspetta prima di rimettere controlli e scelte
     leggi: () => (stato.pronto ? { anno: stato.anno, punti: … } : null),   // null = non ancora pronta, parametri lasciati
     applica: async (p) => { … },               // p = URLSearchParams dell'indirizzo aperto; dopo i controlli semplici
   });
   ```
   Se l'apertura della pagina legge già i parametri (come `?lat=&lon=&z=` delle mappe), basta `leggi`. Dopo una scelta che
   non passa da un evento (per esempio la fine di uno spostamento della mappa) si chiama `EUGENIO_COLLEGAMENTO.aggiorna()`.
   Una pagina che si prepara in modo asincrono mette un `stato.pronto = true` alla fine dell'avvio (anche in caso di errore,
   con `.finally`) e lo passa in `pronto`.
4. Un risultato che si ottiene con un pulsante («Calcola») e senza file si rifà da solo: parametro `calcolato=1` scritto
   solo con il risultato in vista e `applica` che richiama il calcolo (Emissioni, Previsioni «Solo il clima»).
5. Una riga nella tabella del README della fase 5 e una prova in `tests/test_collegamento_browser.py`: scelte, collegamento,
   pagina nuova (contesto nuovo, senza la memoria del browser) con quell'indirizzo, stesse scelte, campo uguale
   all'indirizzo, 375 px senza scorrimento orizzontale.

## Scelta di un comune scrivendo (25/12/2026)

`scelta_comune.js`: campo libero con autocompletamento su **tutti i comuni d'Italia**, qualunque regione sia sulla mappa (Paolo,
25/12). Finché non si sceglie una proposta (clic, tocco, Invio) nella pagina non cambia niente; uscendo o con Esc torna il comune
di prima. `EUGENIO_SCELTA_COMUNE.attacca(input, { suScelta })` e `.mostra(istat)`; HTML `.combo-comune` con `label for` e `input`. Se il
comune è di un'altra regione la pagina cambia mappa senza ricaricarsi: `EUGENIO_SCELTA_COMUNE.mappe(disegna)` con `.apri(regione)` e
`.vai(regione)`, più `EUGENIO.suRegione` (esempio più semplice: `legge10.js`). Se la mappa nuova non si carica resta tutto com'era. Elenco: `dati/mappa/comuni.json`, da `python costruisci_mappa.py --solo-elenco`. Usato in Download anni
tipo, Previsioni, Legge 10, Trattamento aria (`scelta_aria.js`), Dati storici e Stato della rete elettrica. Prove:
`tests/test_scelta_comune_browser.py`.

## Tabelle ordinabili (22/11/2026, regola per le tabelle future)

Componente comune `tabella_ordinabile.js` (oggetto `window.EUGENIO_TABELLA_ORDINABILE`), senza dipendenze; prima pagina che
lo usa: Territorio › Edifici pubblici, scheda «Per ente» (`pubblici_enti.js`). Uso e opzioni sono descritti in testa al file.

- **Clic sull'intestazione**: crescente → decrescente → non ordinato (torna l'ordine di partenza delle righe). Le
  intestazioni sono pulsanti dentro i `<th>` (Tab, Invio, Spazio) con `aria-sort` = `ascending`, `descending` o `none` e
  un'icona (▲, ▼, ↕) nascosta ai lettori di schermo.
- **Confronto**: testi in italiano con `localeCompare(…, "it", { numeric: true, sensitivity: "base" })` (maiuscole e
  accenti non contano, «Via 2» prima di «Via 10»), numeri come numeri (colonne `tipo: "numero"`, allineate a destra),
  **celle vuote sempre in fondo** in tutti e due i versi.
- **Righe con il dettaglio** (19/12/2026, Paolo, prima pagina Opportunità idroelettriche): quando una colonna avrebbe testi
  lunghi (motivi, note) la tabella mostra solo codici brevi (colorati, con il significato nel `title` e in una legenda
  sotto la tabella) e l'opzione `dettaglio(riga)` apre con un **clic** (o Spazio) una riga a tutta larghezza con il testo
  per esteso; la scelta della riga passa al **doppio clic** (o Invio, `suDoppioClic`) e il dettaglio ha anche un pulsante
  «Scegli…» per i telefoni. `chiave(riga)` tiene aperte le stesse righe dopo un riordino. Il contenuto del dettaglio resta
  largo quanto la parte visibile della tabella (`position: sticky` e unità `cqw` sul contenitore che scorre).
- **Scelta con la scheda più in basso**: se la scheda della riga scelta sta sotto una tabella lunga, un riquadro flottante
  in basso a destra (10 s, chiudibile) offre «Vai alla scheda ↓» invece di spostare la pagina da solo.
- **Ordinamento nel browser o sul server**: senza `suOrdina` ordina il componente; con `suOrdina(chiave, verso)` la pagina
  chiede al server la prima pagina con quell'ordine e poi chiama `imposta(righe)` (elenchi paginati, come gli enti con più
  di 200 righe).
- **Righe cliccabili** (`suRiga`): `tabindex="0"`, Invio o Spazio come il clic; la riga scelta ha la classe `evidenziata`
  (`evidenzia(predicato)`).
- **Numeri** formattati con `EUGENIO_NUMERI.formato` nella funzione `formato` delle colonne (punto delle migliaia, virgola
  decimale); i valori delle righe restano numeri, così l'ordinamento è giusto.
- Una riga di **totali** va in `<tfoot>` (`piede([{ testo, colonne, intestazione }])`) e resta in fondo anche ordinando.
- La tabella va in un contenitore `.tabella-scorre` (riceve da solo il pulsante «Apri la tabella in un riquadro», § 4 dei
  grafici); le colonne con la classe `solo-largo` si nascondono sotto i 600 px.
- Niente pulsanti di download nelle tabelle di dati non scaricabili (Edifici pubblici per ente, dati Terna, GME): resta la
  stampa del browser.

## Orologio (10/12/2026)

Componente comune `orologio.js` (`window.EUGENIO_OROLOGIO`), CSS `.orologio-…` in `stile.css`. Oggi solo sopra la mappa di
Modelli 3D; da riusare così nelle pagine di Edificio:

```js
const o = EUGENIO_OROLOGIO.crea(document.getElementById("orologio-mappa"), {
  giorno: "2026-06-21", minuti: 600,             // ora italiana, minuti dalla mezzanotte
  posizione: () => ({ lat, lon }),               // punto di alba, tramonto e sole (null = non ancora)
  sole: EUGENIO_EDIFICI.sole });                 // facoltativo
o.box.addEventListener("eugenio:ora", (ev) => { /* ev.detail = { data (Date UTC), giorno, minuti, sole } */ });
o.imposta({ giorno, minuti }, { silenzioso: true });   // valori dall'esterno; anche { data: Date }
o.aggiornaSole();                                // dopo uno spostamento del punto
```

- Il contenitore può avere figli con `data-orologio-accanto` (per esempio «Ciclo del giorno»): vanno nella riga dell'ora.
- L'evento parte al più una volta per fotogramma; chi ascolta può ricalcolare subito (ombre, luce, vista 3D).
- Quadrante a 12 ore con interruttore «0–12 / 12–24», numeri della metà scelta e arco delle ore di sole sul bordo; ora in
  cifre sempre a 24 ore (campo di testo, non `type="time"`). Colori solo `var(--…)` (foglio, rialzo, bordo, inchiostro,
  tenue, primario, attenzione): temi e vestiti cambiano senza ridisegnare.
- Accessibilità: il quadrante è un `role="slider"` (0–1439 minuti, `aria-valuetext` con ora e giorno); frecce ±15 minuti,
  Maiuscolo+frecce o Pagina su/giù ±1 ora, Inizio e Fine; date e metà del giorno con pulsanti veri.
- Sotto gli 861 px griglia: quadrante accanto a ora e sole, data e solstizi sotto; niente scorrimento di lato a 375 px.
