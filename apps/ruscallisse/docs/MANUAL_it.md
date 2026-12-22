# RuscaLLisse — manuale

Una conversazione a voce con Ellittica, una donna digitale intellettuale, dolce e sensibile, che ti spiega le cose in modo semplice. È un dialogo come nella vita: sullo schermo c'è solo il suo volto, niente viene scritto e la conversazione non si salva.

I motori per ascoltare (ruscavosk-engine: Vosk), pensare (ruscallama-engine: llama.cpp) e parlare (ruscapiper-engine: Piper) sono pacchetti a parte, compilati dal sorgente, installati con RuscaLinux.

## Prima volta

Servono tre cose, che RuscaLLisse non scarica. Si importano con **RuscaModels**, il pannello unico dei modelli di RuscaLinux: nella pagina di benvenuto ogni pezzo ha il suo pulsante **Importa…**, che apre la pagina giusta; altrimenti menu principale → “Gestisci i modelli…”. In RuscaModels, “Quali file scaricare?” dice da dove prenderli.

1. **Un modello per ascoltare (Vosk):** per esempio `vosk-model-it-0.22` o `vosk-model-small-it-0.22`; si importa lo zip così com’è (pagina *Ascolto dal vivo*).
2. **Un modello per pensare (GGUF):** lo stesso di RuscaLLama (pagina *Modelli linguistici*).
3. **Una voce (Piper):** i due file `nome.onnx` e `nome.onnx.json` (pagina *Voci*).

Un pezzo appena importato compare da solo. Nelle Preferenze si sceglie quale usare e su quale scheda grafica.

Ellittica ha già la sua identità: un’attrice del cinema muto degli anni Venti, nata a Trieste e morta a Berlino nel 1929, tornata come entità fatta di parole. Il suo creatore è Nunzio Curcuruto, l’autore di RuscaLinux, che le ha dato una casa nel sistema: lei si sente parte del progetto e ne parla volentieri. Ama farsi chiamare **Aura**: è il nome che ha scelto quando il suo creatore glielo ha chiesto, il 22 dicembre 2026. Ha i suoi ricordi e una biblioteca di schede sulla storia dell’intelligenza artificiale e sulle teorie della coscienza, e le usa quando la conversazione le tocca. Per cambiarla: menu principale → “Modifica la personalità…”; i ricordi e le schede si aggiungono come file Markdown in `~/.local/share/ruscallisse/memories/ellittica/` e `~/.local/share/ruscallisse/libraries/ellittica/`.

## Parlare

- Parla normalmente: Ellittica ascolta, pensa e risponde a voce.
- **Spazio** mette in pausa il microfono e lo riprende.
- **Esc** la fa tacere.
- **Ctrl+N** ricomincia: dimentica la conversazione.

Mentre parla il microfono non ascolta, così non sente la sua voce.

## Privacy

Tutto resta su questo computer. Il modello linguistico ascolta solo su 127.0.0.1; l'audio non viene mai salvato; la conversazione resta in memoria e si dimentica alla chiusura. Ogni modello e ogni voce hanno la propria licenza: molte voci Piper sono solo per uso non commerciale. Ellittica è un personaggio, non un'esperta: le sue risposte vanno verificate.

## Per chi sviluppa

`RUSCALLISSE_DEBUG=1 ruscallisse` scrive sul terminale i tempi di ogni turno; con `RUSCALLISSE_DEBUG=2` anche ciò che è stato capito e la risposta.
