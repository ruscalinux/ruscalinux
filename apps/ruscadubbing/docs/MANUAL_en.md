# RuscaDubbing 1.99.3 — User Guide

**Version** 1.99.3 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaDubbing is the RuscaLinux **dubbing room**. From a video in its own language it makes:

- **subtitles** in the original language, in the dubbing language and in both together (SRT);
- the **dubbed audio** (Opus);
- the **dubbed video** (MKV or MP4): the original picture, the original and the dubbed audio, subtitles in both languages.

Everything happens **on this computer**, with three external engines under the MIT license: **whisper.cpp** (`ruscawhisper-engine`) transcribes, **llama.cpp** (`ruscallama-engine`) translates and gives the voice, **FFmpeg** mixes and writes the video.

---

## 1. Requirements

- RuscaLinux or Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7;
- the packages `ruscawhisper-engine`, `ruscallama-engine` (with `llama-tts`) and `ffmpeg`;
- three models, the same as the other apps (next section).

A Vulkan graphics card makes everything much faster. On a laptop without one, a video of a few minutes still takes some patience.

## 2. Models

RuscaDubbing **has no models of its own**: it uses those imported with **RuscaModels**, the single model panel of RuscaLinux, the same as the other apps.

| Step | Model | RuscaModels page | Also used by |
|---|---|---|---|
| Transcription | Whisper (`ggml-….bin`) | Transcription (Whisper) | RuscaTranscriber |
| Translation | GGUF language model | Language Models | RuscaTranslator, RuscaLLama |
| Voice | Qwen3-TTS GGUF + mmproj | Speech Synthesis | RuscaNarrator |

On first start RuscaDubbing uses the models you chose in the other apps. In **Preferences** you choose which one each step uses; for the voice the **1.7B** model is better: the 0.6B gets Italian stress wrong more often; the button next to it opens RuscaModels on the right page. If one is missing, a bar at the top says so, with **Manage Models…**.

**The voice.** Without a reference voice the model invents a voice for every line. A dubbing needs **one voice**: make one with **Create a Voice** in RuscaNarrator and choose it in Preferences → **Reference Voice**. On first start RuscaDubbing picks the first voice it finds.

### A voice similar to the original

The reference voice should speak **the dubbing language**: the model also copies its accent. With the original voice of a Russian video, the Italian comes out with a Russian accent.

To get a voice in the dubbing language that resembles the original, press **Find a Similar Voice…** on the video page. RuscaDubbing:

1. listens to up to one minute of the original voice and **measures** its pitch, how much it varies and how bright or dark it is (the voice model never hears or copies it);
2. **invents** eight voices in the dubbing language;
3. suggests them **most similar first**, with a similarity percentage and what differs (“higher”, “darker”…).

Listen to them, compare them with the original (the button next to **Listen to the Original**) and press **Use** on the one you prefer: it is saved among the RuscaNarrator voices and becomes the reference voice. **More Voices** makes eight more. The voices found resemble the original in register, not in timbre: they are not a copy of the person.

## 3. Dubbing a video

1. **Open** the video (Ctrl+O), drop it on the window, or from the file manager: **Open With → RuscaDubbing**.
2. Choose the **original language** (“Automatic” detects it) and the **dubbing language**.
3. Choose **what to make**: subtitles, dubbed audio, dubbed video.
4. Press **Dub** (Ctrl+Enter).

The window shows the four steps:

| Step | What happens |
|---|---|
| **Transcription** | Whisper writes the original subtitles. Pieces of one sentence separated by a short pause become a single line, so the voice says them together. |
| **Translation** | The lines are grouped into **whole sentences**, even when a sentence is split across lines or ends in the middle of one. The language model translates the sentences in groups, with the previous ones as context: the translation flows, with no dangling pieces. The translated subtitles are split back onto the original lines, which keep their times. For each sentence it knows **how many characters** it may use to fit its time; if a translation is much longer, it is asked for a short version, as an adapter would do. Then the model is closed, to leave the graphics card to the voice. |
| **Dubbing** | The voice says each **whole sentence at its time**, with the intonation of a real sentence. If it is too long it is sped up without changing the pitch, up to the maximum speed; if that is not enough it moves later: two lines never overlap. |
| **Check** | Each spoken sentence is measured. If one does not fit its time even sped up, the language model rewrites it shorter, knowing how fast the voice speaks, and the voice says only that one again. |
| **Mixing** | FFmpeg lowers the original audio while the voice speaks (music and effects stay, quieter) and writes the files. The picture is **copied** without re-encoding: no quality loss and a few seconds even for a film. |

**Stop** (Esc) interrupts at any time. At the end RuscaDubbing lists the files: a click opens them, **Watch** opens the video.

### Try one minute and saved work

**Try One Minute** dubs only the beginning of the video: in a couple of minutes you hear the voice, the level of the original audio and the quality of the translation, before dubbing everything. The files of the trial have “.prova” in their name.

RuscaDubbing **remembers** the transcription and translation of each video. If you dub it again (with another voice, another level of the original audio, another format) only voice and mixing are redone: a few minutes instead of the whole job. The sentences translated in the trial are used by the full dubbing too. The **Saved Work** row on the video page says what is there; **Forget** deletes it and makes everything be redone.

### Speaker and glossary

**Speaker** matters for languages where what speakers say about themselves changes with gender (in Italian, “sono stato” or “sono stata”). With **Automatic** RuscaDubbing listens to the pitch of the original voice and reads the grammar of the transcript; if you know who speaks, choose it.

The **Glossary** is optional and applies to the open video: names and terms to translate always the same way, separated by semicolons, for example `Polyglot = Poliglotta; Dmitry Petrov`. A term without “=” stays as it is. Before translating, the model reads the whole talk anyway and prepares notes with topic, register and recurring terms: the glossary is for when you want to decide.

### Pronunciation

The voice does not read the subtitles exactly, but a copy prepared for it:
- **numbers** are written in words (“16” → “sixteen”), if `python3-num2words` is installed;
- in Italian, **ambiguous words** such as “principi” (princìpi or prìncipi?) get the right stress for their meaning: the translation model decides;
- the words of the **pronunciation lexicon** are written as they should be said. If the voice always gets a word wrong, add it: Preferences → Voice → **Pronunciation Lexicon** opens your file. One line per word: the word, a Tab, the word with the accent on the right syllable.

The subtitles do not change.

## 4. The files

Next to the video, or in the folder chosen in **Output Folder**. A video `film.mp4` dubbed from English to Italian gives:

| File | Content |
|---|---|
| `film.en.srt` | original subtitles |
| `film.it.srt` | translated subtitles, split as professional ones: at most two lines of 42 characters, line breaks after punctuation, comfortable reading times |
| `film.en-it.srt` | both languages together, line by line: original above, translation below (useful to study or check) |
| `film.it.opus` | the dubbed audio alone |
| `film.it.mkv` | the dubbed video |

An existing file is never overwritten: the new one is called `film.it (2).mkv`.

In the dubbed video the **dubbed track is the default**; the original audio and the subtitles are extra tracks, tagged with their language, to choose in the player (in Videos/Totem: menu → **Languages** and **Subtitles**; in VLC: **Audio** → **Audio Track**). **MKV** accepts any video and copies the original audio as it is; **MP4** is more common on phones and TVs but does not accept every kind of picture: if it fails, choose MKV.

## 5. Original subtitles from a file

If you already have the original subtitles (the film's own, or RuscaTranscriber's corrected by hand), press the folder button in the **Original Subtitles** row and choose the `.srt` file: transcription is skipped and those are used. Set the **original language**: it cannot be detected from the text. This is also how to dub a video **without audio**.

For a careful dubbing: transcribe with RuscaTranscriber, correct the text, then give it to RuscaDubbing.

## 6. Original audio under the voice

**A little**, **Quite a lot** or **A lot**: how much the original audio is lowered while the dubbed voice speaks. It is the “voice-over” dubbing of documentaries: the original voice is barely heard underneath. Removing the original voice entirely while keeping music and effects needs separating voices from the rest: it will come in a future version.

## 7. Preferences

| Group | What |
|---|---|
| Appearance | Light, dark or system theme |
| Models | The model to transcribe, translate and give the voice |
| Voice | Reference voice; model voice (for models with named voices); **maximum speed** (how much a line may be sped up, 1.3× by default); **seed** (the same seed gives the same performance) |
| Engine | Graphics card on/off; **one card for each step** (transcription, translation, voice); CPU threads; translation context |

**Two graphics cards.** Each step can use a different card: for example the language model, the largest, on the card with more memory and the voice on the other. With translation and voice on different cards, the two steps work **together**: the voice starts speaking the sentences already translated while the model translates the next ones, and the dubbing finishes sooner. On first start each step uses the card chosen in the matching app (RuscaTranscriber, RuscaTranslator, RuscaNarrator).

**Subtitles in the picture.** Some sites and TVs do not read subtitle tracks. With **Subtitles in the Picture** the translated ones are burned into the video: always visible, but they can no longer be turned off, and the picture is re-encoded (slower, still high quality).

**Volume.** The dubbed track always comes out at the same volume, the one recommended for video on the web.

**More accurate Whisper.** If you download whisper.cpp's Silero VAD model (`ggml-silero-v6.2.0.bin`, from huggingface.co/ggml-org/whisper-vad) and put it among the Whisper models, transcription skips silence and music, where Whisper tends to invent sentences. Typical repetitions are removed anyway.

## 8. Privacy

- **No data leaves the machine.** The only connection is to `llama-server`, on the computer itself (`127.0.0.1`), with a random key that changes at every start.
- Programs are started without a shell; FFmpeg reads only local files.
- Working files (extracted audio, lines, voice) are kept in `~/.cache/ruscadubbing/` and **deleted** at the end of each dubbing, at start and at close.
- The transcription and translations of each video stay in `~/.local/share/ruscadubbing/progetti/`, readable only by you, until you press **Forget**.

## 9. Rights and voices

Dub only videos you have the right to use. Each model has its own license, to check before publishing. Use as reference voice only your own voice or that of someone who gave you permission.

## 10. Shortcuts

| Keys | Action |
|---|---|
| Ctrl+O | Open a video |
| Ctrl+Enter | Dub |
| Esc | Stop |
| Ctrl+, | Preferences |
| Ctrl+? | Shortcuts |
| F10 | Main menu |
| Ctrl+W / Ctrl+Q | Close / Quit |

## 11. Troubleshooting

| Problem | Solution |
|---|---|
| The bar at the top says a model is missing | Copy the model into its folder (section 2) and reopen Preferences |
| The voice changes from line to line | Choose a **reference voice** (section 2) |
| Many lines sped up or moved | Raise the maximum speed a little, or use less dense subtitles |
| Some lines stay in the original language | The language model did not translate them: try a larger one |
| The MP4 video cannot be written | Choose **MKV** |
| Something is wrong | Main menu → **Engine Log** shows what the programs wrote |
