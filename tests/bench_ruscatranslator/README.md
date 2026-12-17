# Banco di prova di RuscaTranslator (italiano ↔ inglese)

Serve a rispondere a una domanda sola: **una modifica migliora davvero le traduzioni?** Si traduce lo stesso insieme di testi difficili prima e dopo la modifica, con lo stesso modello, e si confrontano i numeri.

## Che cosa contiene

| File | Contenuto |
|---|---|
| `casi.json` | 67 frasi e brevi passi (46 da italiano a inglese, 21 da inglese a italiano), ognuno su un fenomeno preciso |
| `documenti.json` e `documenti/` | 5 documenti completi con la traduzione di riferimento: una relazione d'archivio lunga, in più parti (scheda del documento, nomi delle serie uguali in tutte le parti), un saggio sul restauro (secoli, note, tabella, bibliografia), un racconto (discorso indiretto libero, dialoghi, *Magari*, passaggio dal tu al Lei), un avviso comunale (cifre, date, elenco, tabella, link, registro amministrativo), una guida tecnica inglese (codice da non toccare, falsi amici, seconda persona) |
| `bench.py` | Esegue, valuta, scrive il rapporto, confronta |

Ogni caso ha:

- `src` e `ref`: l'originale e una traduzione di riferimento scritta a mano;
- `deve`: espressioni regolari che la traduzione **deve** contenere (per esempio `\b(have|'ve) (been living|lived) in Bologna for six years` per *Vivo a Bologna da sei anni*);
- `non_deve`: espressioni che **non** deve contenere (`\beventually\b` per *eventualmente*, `[«»]` in inglese);
- `categoria`, `uso` (il tipo di testo scelto in RuscaTranslator) e una `nota`.

I controlli `deve` / `non_deve` sono il dato principale: dicono se il fenomeno è stato reso bene. chrF e chrF++ misurano quanto la traduzione somiglia al riferimento, ma una traduzione buona e diversa dal riferimento prende un chrF più basso: servono per vedere le tendenze, non per giudicare un caso.

Il banco controlla anche, con le stesse funzioni della revisione automatica, che la traduzione conservi numeri, Markdown, codice, link e righe.

## Come si usa

Dalla radice del repository, sul computer con il modello:

```bash
# 1. Senza modello: casi, riferimenti ed esempi in ordine?
python3 tests/bench_ruscatranslator/bench.py controlla

# 2. La versione di prima (RAG di RuscaTranslator 2.00.0, senza revisione)
python3 tests/bench_ruscatranslator/bench.py esegui --pipeline base

# 3. La versione nuova (scheda, esempi, revisione quando serve)
python3 tests/bench_ruscatranslator/bench.py esegui --pipeline revisione

# 4. Il confronto
python3 tests/bench_ruscatranslator/bench.py confronta \
    ~/.local/share/ruscatranslator/banco/<cartella base> \
    ~/.local/share/ruscatranslator/banco/<cartella revisione>
```

| Pipeline | Che cosa misura |
|---|---|
| `nuda` | Il modello da solo, con il prompt di base |
| `base` | RuscaTranslator com'era: base di conoscenza, glossario, residui, correzioni finali |
| `revisione` | `base` + regole grammaticali, scheda, esempi, revisione «Solo quando serve» (il valore predefinito) |
| `completa` | `revisione` con la revisione di ogni parte («Sempre») |

Opzioni utili:

- `--solo casi` o `--solo documenti`, `--dir it-en`, `--filtro 'ie-ff|ei-ff'` per provare una parte sola;
- `--gpu` per la scheda grafica, `--thread N`, `--contesto 16384`;
- `--etichetta prova-esempi` per dare un nome alla cartella;
- `--senza-voci-personali` per ignorare le voci in `~/.config/ruscatranslator/rag/`.

La memoria di traduzione e le schede salvate dell'utente **non** si usano: se hai salvato in RuscaTranslator una traduzione di un testo del banco, il modello la ritroverebbe e la misura sarebbe falsa. `--usa-memoria` le riattiva, per provare apposta la memoria.

## Il rapporto

In ogni cartella dei risultati:

- `rapporto.md`: la tabella generale (tutto, it → en, en → it, documenti), la tabella per fenomeno e, per ogni caso non riuscito, i controlli mancati con originale, uscita e riferimento uno sotto l'altro;
- `risultati.json`: i numeri, caso per caso, con i tempi per fase (glossario, scheda, traduzione, revisione);
- `uscite/`: le traduzioni.

Dopo aver corretto a mano un controllo troppo severo, `bench.py valuta CARTELLA` ricalcola il rapporto senza ritradurre.

## Come leggere i numeri

- **Ripeti.** Con temperatura 0,2 due esecuzioni non sono identiche. Prima di decidere, esegui due volte la stessa pipeline: la differenza fra le due è il rumore. Una differenza fra pipeline più piccola del rumore non dice niente.
- **Guarda i casi peggiorati.** `confronta` li elenca: una modifica che migliora dieci casi e ne rompe due va capita, non solo contata.
- **Il tempo conta.** Sul computer di riferimento (Ryzen, 32 GB, solo processore) la revisione costa tempo: il rapporto lo dice per fase.
- **I documenti valgono più delle frasi.** Le frasi isolano un fenomeno; i documenti mostrano coerenza, registro e struttura, cioè ciò che l'utente vede.

## Aggiungere casi

Un buon caso:

1. contiene **un** fenomeno difficile, in una frase naturale e scritta da te (non copiata da libri o siti);
2. ha controlli che riconoscono le rese giuste **tutte**, non solo quella del riferimento (`\b(if necessary|if need be|possibly)\b`, non solo `If necessary`);
3. ha almeno un controllo che la sorgente non tradotta non supera.

`bench.py controlla` verifica che il riferimento superi i suoi controlli, che la sorgente non li superi tutti e che nessun esempio di `rag/esempi_*.jsonl` somigli a un caso del banco. Un caso che finisce fra gli esempi non misura più niente: il modello lo copierebbe.
