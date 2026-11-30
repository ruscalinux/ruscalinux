# RuscaModels 1.99.3 — Manuale

**Versione** 1.99.3 · **Autore** Nunzio Curcuruto · **Distribuzione** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **Licenza** GNU GPL v3 o successiva

RuscaModels è il **pannello unico dei modelli di intelligenza artificiale** di RuscaLinux. Qui si importano i modelli di tutti i motori; le altre app li trovano da sole e servono solo a scegliere **quale modello usare** e **su quale scheda grafica** (o sul processore).

RuscaModels **non scarica niente** e non usa la rete: i file si scaricano con il browser e si importano qui.

---

## 1. Le pagine

| Pagina | Che cosa si importa | Chi lo usa |
|---|---|---|
| **Modelli linguistici** | File `.gguf` (e il loro `mmproj` per la visione) | RuscaLLama, RuscaTranslator, RuscaLLisse, RuscaDubbing |
| **Trascrizione (Whisper)** | File `.bin` di Whisper, per esempio `ggml-large-v3-turbo.bin`; il modello Silero per il rilevamento del parlato | RuscaTranscriber, RuscaDubbing, RuscaMark |
| **Ascolto dal vivo (Vosk)** | Lo zip ufficiale di un modello (si estrae da solo) o la sua cartella | RuscaLLisse, RuscaMark |
| **Voci (Piper)** | Il file `.onnx` di una voce: il `.onnx.json` accanto si copia insieme (e il `MODEL_CARD`, se c’è) | RuscaLLisse, RuscaMark |
| **Sintesi vocale** | Il modello `.gguf` e il suo `mmproj`, per esempio Qwen3-TTS | RuscaNarrator, RuscaDubbing |
| **Immagini e video** | Un file solo (`.safetensors`, `.gguf`, `.ckpt`) o i tre file di un modello (modello, codificatore di testo, VAE), o una cartella | RuscaLLama |

## 2. Importare

- **Importa file…** (Ctrl+O, o il pulsante **+**), oppure **trascina** i file sulla finestra: si copiano nella pagina aperta.
- **Importa una cartella…** (Vosk, Immagini e video): la cartella si copia così com’è.
- Nella pagina **Immagini e video**, più file scelti insieme diventano **un modello in una cartella**. **Quali file scaricare?** elenca i modelli consigliati, con le pagine dei tre file e **Importa i file di questo modello…**, che crea la cartella con il nome giusto.
- La copia mostra l’avanzamento in basso e si interrompe con **Annulla**: un file a metà non compare mai nelle app. Se lo spazio non basta, lo si dice prima di cominciare. Niente si sovrascrive: un nome già usato diventa «nome (2)».
- RuscaModels controlla che il file sia del tipo giusto (per esempio, una voce Piper senza il suo `.onnx.json` non si importa).

## 3. Cartelle collegate

I modelli grandi possono restare dove sono, per esempio su un altro disco: **Collega una cartella…** (Modelli linguistici, Immagini e video). I modelli che contiene si usano senza copiarli; **Scollega** non cancella niente.

## 4. Togliere un modello

Il pulsante del cestino sposta il modello nel **cestino**, con **Annulla** per qualche secondo. Una voce Piper va via con il suo `.onnx.json`. I modelli **per tutti** (messi dall’amministratore) sono in sola lettura.

## 5. Dove stanno i modelli

- `~/.local/share/ruscalinux/models/<tipo>/` — i modelli dell’utente (`llm`, `whisper`, `vosk`, `piper`, `tts`, `diffusion`);
- `/usr/share/ruscalinux/models/<tipo>/` — i modelli per tutti, messi dall’amministratore.

Al primo avvio di RuscaModels (o di una delle app) le cartelle delle versioni precedenti — `~/.local/share/ruscallama/models/`, `ruscawhisper/models/`, `ruscavosk/models/`, `ruscapiper/voices/`, `ruscanarrator/models/`, `ruscadiffusion/models/` — si **spostano** nella cartella nuova (nello stesso disco è immediato, anche per molti gigabyte) e al loro posto resta un collegamento. Le cartelle aggiunte in RuscaLLama per le immagini diventano cartelle collegate.

## 6. Nelle altre app

Ogni app ha la riga **Gestisci i modelli…**, che apre RuscaModels sulla pagina giusta. Nell’app resta la scelta del modello e della scheda grafica; un modello appena importato compare da solo, senza riavviare.

## 7. Licenze

Ogni modello e ogni voce ha la propria licenza, che va rispettata: molte voci Piper sono solo per uso non commerciale.

## 8. Privacy

RuscaModels non usa la rete e non scarica niente. Legge e copia solo i file che scegli, nelle cartelle dei modelli.

Nota di sviluppo: menu principale → **Informazioni su RuscaModels**.
