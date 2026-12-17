# RuscaTranslator — RAG linguistico (raglin.py)

Il RAG lavora solo tra **italiano e inglese**, in entrambi i versi. Tutto è locale e leggibile: niente pesi nascosti, solo file JSON e regole dichiarate.

## File

| Dove | Cosa | Chi lo modifica |
|---|---|---|
| `raglin.py` (seme interno) | Voci di base e correzioni finali generali | Il pacchetto |
| `/usr/share/ruscatranslator/rag/*.json` | Base di conoscenza del pacchetto | Il pacchetto |
| `~/.config/ruscatranslator/rag/*.json` | Voci personali: vincono su quelle del pacchetto | L'utente |
| `~/.local/share/ruscatranslator/tm_<src>_<tgt>.jsonl` | Memoria di traduzione | Il programma, al salvataggio |
| `~/.local/share/ruscatranslator/glossario_*.json` | Glossari dei documenti già tradotti | Il programma |
| `~/.local/share/ruscatranslator/scheda_*.json` | Schede dei documenti (revisione automatica) | Il programma |
| `rag/grammatica_it_en.json` | Regole grammaticali con i loro fenomeni (`tag`) | Il pacchetto |
| `rag/falsi_amici_en_it.json` | Falsi amici dall'inglese, con le rese vietate | Il pacchetto |
| `rag/esempi_it_en.jsonl` e `~/.config/ruscatranslator/rag/esempi_*.jsonl` | Esempi tradotti a mano per la revisione | Il pacchetto, l'utente |

## Formato di una voce

```json
{"tipo": "falso_amico", "it": "attuale", "en": "current",
 "rx_it": "\\battual\\w*", "nota": "non 'actual'", "warn": "…"}
```

`tipo` può essere: idioma, falso_amico, pragmatica, terminologia, connettivo, hedging, culturema, metafora, convenzione, latinismo, stile, letteratura, regola. `rx_it` / `rx_en` sono espressioni regolari facoltative per riconoscere la voce nel testo.

Campi facoltativi:

- `vietato_en` / `vietato_it`: espressioni che **non** devono comparire nella traduzione quando la voce compare nella sorgente (`"vietato_en": ["\\beventually\\b"]` per *eventualmente*). Non correggono niente da sole: la verifica della revisione automatica le segnala al modello, che decide.
- `tag`: il fenomeno della voce; la revisione sceglie gli esempi con lo stesso tag.

Se la stessa voce (stessi `tipo`, `it`, `en`) è in più file, vince quella dell'utente, poi quella del pacchetto, poi quella del programma; `vietato_*` e `tag` di un livello più basso restano se quello più alto non li ha.

## Regole grammaticali

```json
{"tipo": "grammatica", "tag": "da_temporale", "it": "presente + da", "en": "present perfect + for/since",
 "rx_it": "\\bda\\s+(\\w+\\s+){0,2}(anni|mesi|giorni)\\b",
 "regola": "Italian present + 'da' with a duration → English present perfect (continuous) + for/since."}
```

La `regola`, in inglese, va al modello nel blocco dei suggerimenti («GRAMMAR»). `rx_it` riconosce il fenomeno in un testo italiano (verso l'inglese), `rx_en` in un testo inglese (verso l'italiano).

## Esempi (revisione automatica)

Una coppia per riga, in JSON:

```json
{"tag": ["da_temporale"], "uso": ["generale", "dialoghi"], "it": "Studio il violino da quando avevo otto anni.", "en": "I have been studying the violin since I was eight."}
```

Per ogni parte da tradurre si prendono al massimo tre esempi (1400 caratteri): prima uno per ogni fenomeno trovato dalle regole, poi i più simili. Arrivano al modello come turni di conversazione già tradotti. Le righe che cominciano con `#` sono commenti.

**Non mettere fra gli esempi frasi del banco di prova** (`tests/bench_ruscatranslator/`): la misura direbbe che il modello è migliorato, ma avrebbe solo copiato. `bench.py controlla` lo verifica.

## Correzioni finali (post-fix)

```json
{"tipo": "postfix", "rx_en": "\\bsmart\\s+working\\b", "fix_en": "remote work",
 "usi": ["generale", "saggistica"], "nota": "italianismo aziendale"}
```

- Valgono dopo la generazione, solo fuori da codice, link e HTML.
- `usi` (facoltativo) limita la correzione ai tipi di testo indicati: generale, saggistica, letteratura, dialoghi.
- Devono essere **di portata generale**. Una regola costruita su una singola frase di prova non migliora i testi nuovi e può peggiorarli: nella 1.99.2 le regole di questo tipo sono state tolte e, se ancora presenti nei file personali, vengono ignorate.

## Riga di comando

```bash
python3 /usr/share/ruscatranslator/raglin.py stats
python3 /usr/share/ruscatranslator/raglin.py hints testo.md it en
python3 /usr/share/ruscatranslator/raglin.py fix tradotto.md en letteratura
```

## Revisione automatica (revisore.py)

| Passo | Che cosa fa | Modello |
|---|---|---|
| Scheda | Argomento, registro, forma di cortesia, voce narrante, tempo, fino a 15 termini (scartati quelli che non sono nel testo) | Una richiesta per documento, uscita vincolata a uno schema JSON |
| Esempi | Due o tre coppie per parte, per fenomeno e per somiglianza (BM25) | No |
| Verifica | Numeri, Markdown, codice, link, righe, lunghezza, frasi, glossario, `vietato_*`, residui, genere dell'oggetto (*l'ha vista* → *her*) | No |
| Stima | Elenco degli errori (MQM: categoria, gravità, span, correzione) | Una richiesta per parte (sempre, o solo se la verifica trova qualcosa) |
| Correzione | Span sostituiti se compaiono una volta sola; per gli altri errori gravi una riscrittura | Al più una richiesta per parte |
| Guardia | La correzione si tiene solo se la verifica non peggiora e se il testo resta vicino alla bozza (chrF ≥ 45) | No |
