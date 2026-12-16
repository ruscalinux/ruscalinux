# Il volto 3D di Ellittica

Gli script che creano, con Blender, le immagini del volto di RuscaLLisse
(specifiche, sezione 1.7.8) e la sua icona.

```bash
blender --background --python branding/generators/ruscallisse-volto-3d/genera_volto_3d.py
# per rifare solo alcuni strati, per esempio le bocche:
blender --background --python branding/generators/ruscallisse-volto-3d/genera_volto_3d.py -- --solo bocca
```

Servono i pacchetti `blender`, `python3-numpy`, `python3-pil` e
`fonts-freefont-ttf`. La generazione completa richiede circa un'ora su due
processori, molto meno con più processori. Le immagini vanno in
`apps/ruscallisse/volto/`, l'icona in `apps/ruscallisse/ruscallisse.svg`:
entrambe si mettono nel repository, perché i pacchetti non usano Blender.

| File | Che cosa fa |
|---|---|
| `genera_volto_3d.py` | renderizza gli strati e scrive `volto3d.json` e l'icona |
| `scena.py` | la scena: pelle e trucco, occhi, ciglia e sopracciglia, luci, camera, le pose |
| `testa.py`, `mh.py` | la testa dai dati CC0 di MakeHuman e le chiavi di forma delle espressioni |
| `capelli.py` | il caschetto a onde, fatto di peli veri |
| `abiti.py` | cappotto, abito, catenina, gli orecchini con l'aeroplanino |
| `parole.py` | l'orbita di parole, le lettere che si staccano, la lettera sul cappotto, lo sfondo |
| `nodi.py` | un piccolo linguaggio per scrivere i materiali come conti |
| `makehuman/` | i dati CC0 della testa (vedi `PROVENIENZA.md`) |

Tutto è a seme fisso. I testi sul cappotto e nell'orbita sono originali,
scritti per RuscaLinux. Ellittica è un personaggio inventato: la scena non
copia nessuna persona reale né nessun film o costume esistente.
