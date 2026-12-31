# Prove di «Condensa e muffa» e «Verifica di Glaser»

`test_pareti.py` + `pareti_node.js`: casi svolti a mano (scritti nei commenti), parità `condensa.js`/`glaser.js` con
`aria/condensa.py`/`aria/glaser.py` sulla serie sintetica del sito, e un confronto con un'esercitazione pubblicata e
indipendente. Pagine nel browser: `fase5-sito/tests/test_aria_pareti_browser.py`.

**Fonte indipendente** (usati solo dati e risultati numerici, nessun testo): prof. Paolo Zazzini, Università «G. d'Annunzio» di
Chieti-Pescara, esercitazione sulla verifica della condensa superficiale e interstiziale,
<https://elearning.unich.it/mod/resource/view.php?id=26896> (consultata il 30/12/2026). Calcestruzzo 10 cm, isolante 3 cm,
calcestruzzo 15 cm; interno 18 °C 70 %, esterno −5 °C 80 %.

| Grandezza | Esercitazione | EuGEnio (tolleranza della prova) |
|---|---|---|
| Resistenza totale, U | 1,28 m²K/W; 0,78 W/m²K | uguali (± 0,005) |
| T superfici e interfacce | 15,7 · 13,2 · −0,32 · −4,2 °C | uguali (± 0,06 °C) |
| Pressioni alle interfacce prima della tangente | 1.037 · 949 Pa | uguali (± 2 Pa) |
| Flusso di vapore | 5,3·10⁻⁹ kg/(s·m²) | uguale (± 0,05) |
| Dove condensa | fra isolante e muro esterno | stesso piano, unico |
| Barriera minima sul lato caldo | 1,9 mm (δ 6,75·10⁻¹⁵) | condensa con 1,7 mm, nessuna con 2,0 mm |

L'esercitazione non dà la quantità condensata né un bilancio annuale: quelli sono verificati con i casi a mano e con la
conservazione della massa.
