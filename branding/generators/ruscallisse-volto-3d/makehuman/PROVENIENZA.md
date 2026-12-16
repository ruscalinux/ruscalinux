# Dati di MakeHuman (CC0)

Questi file sono **dati**, non codice: la mesh di base di MakeHuman e i suoi
«target» (spostamenti dei vertici, uno per riga: indice e tre numeri), più due
maschere in scala di grigi (labbra, interno della bocca).

- **Provenienza:** repository MPFB2 della MakeHuman Community,
  https://github.com/makehumancommunity/mpfb2, commit
  `232321450cb8f1090efb30dd70465c6749dc94d6`, cartella `src/mpfb/data/`.
- **Licenza:** CC0 1.0 Universal (dominio pubblico), testo in `LICENSE-CC0.md`
  (è il file `LICENSE.ASSETS.md` di MPFB2).
- **Che cosa c'è:** `3dobjs/base.obj`; i target di `targets/` che servono a
  Ellittica (macro: donna giovane; forma del viso; le 34 unità d'espressione di
  `expression/units/caucasian/`); `textures/mpfb_lips.jpg` e
  `textures/mpfb_inside-mouth.jpg`.
- **Che cosa non c'è:** nessun file di codice di MPFB (GPL-3.0). Il generatore
  legge questi dati con un suo caricatore (`mh.py`).

Servono solo per generare le immagini del volto: nessun pacchetto li installa.
