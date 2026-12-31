# Banco di prova dell'Editor di RuscaWriter

Misura le **note dell'editor** (`apps/ruscawriter/src/ruscawriter/ai_editor.py`)
con un modello vero, su 30 brevi passi di divulgazione scritti apposta
(`passi.json`, 24 in italiano e 6 in inglese). Ogni passo ha i suoi problemi
annotati a mano: un'**ancora** (le parole del testo dove sta il problema),
una categoria (`clarity`, `logic`, `evidence`, `term`, `reader`, `order`) e
una spiegazione. Quattro passi non hanno problemi: servono a vedere quanto
l'Editor segnala a vuoto.

## Le due catene

- `base`: la richiesta della versione 0007, senza guida.
- `guidata`: prima del testo il modello riceve le **regole da editor**, le
  **segnalazioni della Revisione** sulla parte (trovate senza modello) e fino
  a due **note d'esempio** scelte in base a quelle segnalazioni
  (`apps/ruscawriter/lang/editor/<lingua>.json`, `editor_guide.py`). È la
  catena che l'app usa.

## Come si usa (dalla radice del repository)

```bash
python3 tests/bench_ruscawriter_editor/bench.py controlla
python3 tests/bench_ruscawriter_editor/bench.py esegui --pipeline base
python3 tests/bench_ruscawriter_editor/bench.py esegui --pipeline guidata
python3 tests/bench_ruscawriter_editor/bench.py confronta CARTELLA_BASE CARTELLA_GUIDATA
python3 tests/bench_ruscawriter_editor/bench.py valuta CARTELLA
```

`esegui` usa il primo Gemma 4 trovato da RuscaModels (`--modello FILE` per
un altro, `--gpu` per la scheda grafica, `--filtro it-` per una parte dei
passi). Le uscite vanno in `~/.local/share/ruscawriter/banco/<data>-<catena>/`:
`risultati.json`, `rapporto.md` e, in `uscite/`, la risposta grezza del
modello per ogni passo. `valuta` ricalcola le misure dalle risposte salvate
(utile dopo aver cambiato i controlli di `read_notes`).

## Sulla macchina RuscaLinux, senza repository

Il modo più semplice è lo script `prova-editor.sh`: controlla pacchetto,
motore e modello, fa due giri delle due letture, le confronta e mette tutto
in `~/prova-editor-<data>.tar.gz` (opzioni `--gpu`, `--veloce`, `--giri N`).

```bash
bash prova-editor.sh
```

A mano:

Basta il pacchetto `ruscawriter` della 0008 (o successivo) installato, con un
modello importato da RuscaModels. Copia questa cartella (`bench.py`,
`passi.json`, `README.md`), per esempio su una chiavetta, e lanciala da lì:

```bash
cd bench_ruscawriter_editor
python3 bench.py controlla
python3 bench.py esegui --pipeline base
python3 bench.py esegui --pipeline guidata
```

Il banco cerca RuscaWriter nel repository e, se non c'è, in
`/usr/share/ruscawriter`; `--app CARTELLA` ne indica un altro. `controlla`
stampa quale sta usando.

## Le misure

- **richiamo**: quota dei problemi annotati su cui cade almeno una nota (la
  citazione della nota si sovrappone all'ancora);
- **richiamo_categoria**: lo stesso, con la categoria giusta o vicina;
- **precisione**: quota delle note che cadono su un problema annotato;
- **fuori_bersaglio** e **note_su_passi_puliti**: note che non corrispondono
  a niente. Non tutte sono sbagliate (un buon editor può vedere un problema
  che non abbiamo annotato): si leggono nelle uscite prima di decidere;
- **con_consiglio**: quota delle note con il «come intervenire»;
- **scartate** su **grezze**: note tolte dai controlli (citazione assente,
  riscrittura, doppione);
- **secondi_medi** per passo.

## La coerenza del saggio

`coerenza.py` misura «Coerenza del saggio» (`essay_coherence.py`) sui ventitré
saggi brevi di `saggi.json`: tredici hanno un contrasto messo apposta fra parti
lontane, dieci non ne hanno. I gruppi sono quattro, da «primo» a «quarto»:
ognuno è stato scritto dopo le correzioni nate dalla prova precedente, quindi
guarda soprattutto l'ultimo.

```bash
python3 coerenza.py controlla
python3 coerenza.py esegui --giri 2                  # --gruppo terzo quarto per una parte
python3 coerenza.py valuta RAPPORTO.json             # ricalcola, senza modello
```

RuscaWriter mostra solo i tipi di rilievo affidabili (un termine definito in due
modi, un finale che non risponde): gli altri contrasti dei saggi si contano a
parte come «non cercati».

Conta i contrasti trovati, i rilievi fuori bersaglio, quelli sui saggi
puliti, le parti da cui il modello non ha ricavato niente e il tempo. Il rapporto va in
`~/.local/share/ruscawriter/banco/` e contiene anche le risposte grezze del
modello: `valuta` le ripassa nei controlli del programma, utile quando si
cambiano i controlli e non le istruzioni.

## Regole per chi modifica

- Le note d'esempio della guida trattano **argomenti diversi** dai passi del
  banco: se si somigliano il modello copia e la misura è falsa. `controlla`
  lo verifica (parole in comune oltre il 40%).
- Ogni ancora compare **una volta sola** nel suo passo. Per i problemi che
  riguardano tutta la frase (frase lunga, passivi) il campo `zone` contiene
  la frase intera: vale una nota su qualunque punto della frase.
- Si giudica su **due esecuzioni per catena**: una sola può ingannare.
