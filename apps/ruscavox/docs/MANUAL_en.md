# RuscaVox 2.00.0 — Manual

**Version** 2.00.0 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaVox turns speech into text and text into speech, **on this computer**. It has two modes:

- **Transcribe**: the speech of a **video** or **audio file** becomes text, with a **Whisper** speech recognition model and **ruscawhisper-engine** (whisper.cpp, an external component under the MIT license). The result is saved as a **Markdown** document and as **SRT subtitles**.
- **Read Aloud**: a **Markdown document**, or **SRT subtitles** following their timing, becomes audio, with a **speech synthesis** model and `llama-tts` from **ruscallama-engine** (llama.cpp, an external component under the MIT license). The audio is saved as **WAV**, **FLAC**, **Opus** or **MP3**.

A text you have just transcribed can be read aloud with one click.

---

## 1. Requirements

- RuscaLinux or Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7;
- the `ruscawhisper-engine`, `ruscallama-engine` (with `llama-tts`) and `ffmpeg` packages;
- to transcribe, a **Whisper model** in ggml format (a `.bin` file); to read aloud, a **speech synthesis model** in GGUF with its **mmproj** file. See section 3.

## 2. The two modes

The switcher at the top moves between **Transcribe** (Alt+1) and **Read Aloud** (Alt+2); when the window is narrow, the switcher moves to the bottom. Each mode keeps its own file, its own work and its own engine log: switching loses nothing.

- **Open** (Ctrl+O) picks the mode from the file: video and audio are transcribed, documents (`.md`, `.markdown`, `.txt`) and subtitles (`.srt`) are read aloud. The same goes for a file dragged onto the window and for **Open With → RuscaVox** in the file manager.
- The applications menu (right click on the icon) has **Transcribe a Video or Audio File** and **Read a Document Aloud**, which open the window in the right mode.
- **One model at a time.** The two models do not fit together in the graphics card memory: while one mode works, the other waits. The switcher marks with a dot the mode that is working while you look at the other one.

## 3. The models

Models are not part of the program: they are files you import once, with **RuscaModels**, the single model panel of RuscaLinux. From the main menu, **Manage Models…** opens RuscaModels on the page of the mode you are in (the same entry is in **Preferences**). An imported model appears in RuscaVox on its own, without restarting. RuscaVox downloads nothing, and every model has its own license, which you must respect.

**To transcribe** (*Transcription (Whisper)* page): a file such as `ggml-large-v3-turbo.bin`, which goes into `~/.local/share/ruscalinux/models/whisper/`. Whisper models for whisper.cpp have names such as `ggml-tiny.bin`, `ggml-base.bin`, `ggml-small.bin`, `ggml-medium.bin`, `ggml-large-v3.bin` and `ggml-large-v3-turbo.bin`. Larger models are more accurate, slower and need more memory; those with `.en` in the name understand English only. With several models RuscaVox proposes the largest.

**To read aloud** (*Speech Synthesis* page): the model **and** its mmproj, which go into `~/.local/share/ruscalinux/models/tts/`. For example, from [ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF](https://huggingface.co/ggml-org/Qwen3-TTS-12Hz-1.7B-Base-GGUF):

- `Qwen3-TTS-12Hz-1.7B-Base-Q8_0.gguf` (1.85 GB), or the `bf16` version for the best quality, or `Q4_K_M` if memory is short;
- `mmproj-Qwen3-TTS-12Hz-1.7B-Base-bf16.gguf` (669 MB) or `…-Q8_0.gguf` (446 MB).

RuscaVox pairs each model with the mmproj that has the same name (apart from the word "mmproj" and the precision, such as `Q8_0` or `bf16`); if the folder has a single mmproj it uses that one. Among several suitable mmproj files it picks the most precise. **Preferences** show which mmproj is in use. With several models it proposes the largest file, that is the most precise.

Models are changed in **Preferences** (Ctrl+,). The administrator can put models for all users in `/usr/share/ruscalinux/models/whisper/` and `/usr/share/ruscalinux/models/tts/`.

## 4. Transcribing

1. **Open** the video or audio file (Ctrl+O), or drag it onto the window.
2. Choose the **spoken language**. **Detect language** lets the model decide by listening to the first seconds: convenient, but it can be wrong when the file starts with music or silence.
3. Press **Transcribe** (Ctrl+Enter). The text appears as it is recognized; the bar at the bottom shows the progress, with **Stop** (Esc).
4. Save from the **Save** button in the title bar: **Save as Markdown…** (Ctrl+S) or **Save Subtitles (SRT)…** (Ctrl+E). You can save both.

The proposed name is that of the source file, in the same folder: `lesson.mp4` → `lesson.md` and `lesson.srt`. An `.srt` file with the same name as the video, next to the video, is loaded automatically by most players.

How long it takes depends on the model and on the computer: with a large model and no graphics card, one hour of speech can take more than one hour.

### What you get

| Format | Content |
|---|---|
| Markdown (`.md`) | A heading with the file name and the text in paragraphs. A new paragraph starts after a pause of at least two seconds, or at the end of a sentence when the paragraph is already long. Open it with RuscaMark or RuscaWriter |
| SRT (`.srt`) | One numbered subtitle for each recognized segment, with its start and end time. UTF-8 |

In the Markdown file speech stays text: asterisks, hash signs, addresses and other characters that Markdown would read as formatting are protected with a backslash.

**Spoken language.** Leave it on **Automatic**, or choose the language actually spoken in the video. A wrong language (for example “Italian” for a Russian video) does not translate: Whisper invents a text in the language given, often with sentences repeated endlessly. To translate, transcribe in the original language and use RuscaTranslator or RuscaDubbing.

**Repetitions and silence.** When Whisper gets stuck repeating the same sentence, RuscaVox removes the repetitions. If you download whisper.cpp's Silero VAD model (`ggml-silero-v6.2.0.bin`, from huggingface.co/ggml-org/whisper-vad) and put it among the models, transcription skips silence and music, where Whisper tends to invent sentences; RuscaVox uses it by itself and does not list it among the transcription models.

**Automatic transcription must be reviewed.** A model can get names, numbers and rare words wrong, and during silence or music it can write sentences nobody said. To correct the text, open the saved file with RuscaMark; for subtitles, use a text or subtitle editor.

**Input formats.** Video and audio that **FFmpeg** can read: MP4, MKV, WebM, MOV, AVI, MPEG, MP3, WAV, FLAC, Ogg, Opus, M4A and others. For a video, the first audio track is used. The source file is never modified.

## 5. From transcription to voice

When the transcription is finished, **Read the Text Aloud** appears next to **Transcribe** (the same entry is in the main menu). The text moves to the **Read Aloud** mode, ready to go: the voice language becomes the one Whisper recognized, if the voice model knows it. Press **Generate Audio** to hear it.

The text is read as a document, in paragraphs. For a voice that speaks **in time with the video**, save the subtitles (Ctrl+E) and open them: every sentence will start at the time of its subtitle (section 7). For a dubbing into another language use RuscaDubbing, which transcribes, translates and voices in one go.

The transcription stays in its mode until you save or discard it.

## 6. Reading a document

1. **Open** the document (Ctrl+O), or drag it onto the window. `.md`, `.markdown` and `.txt` files can be opened.
2. The window shows **the text as it will be read**: without asterisks, hash signs, link addresses and footnote references; formulas as symbols.
3. Choose the **voice language** and press **Generate Audio** (Ctrl+Enter). The sentence being read is bold and underlined; the bar at the bottom shows the progress and the time left, with **Stop** (Esc).
4. When the audio is ready, listen to it in the bar at the bottom and save it from the **Save** button: **WAV** (Ctrl+S), **FLAC**, **Opus** or **MP3**.

How a document is read:

| Element | Reading |
|---|---|
| Headings | Read, followed by a long pause |
| Paragraphs | Read; long ones are split at the end of sentences |
| Lists | One item at a time; numbered lists read the number |
| Tables | One row at a time, cells separated by a short pause |
| Formulas | Read as Unicode symbols (x², α, ≈) |
| Horizontal rule | A longer pause |
| Code blocks, footnotes | Skipped, unless you turn them on in **Preferences** |

## 7. Reading subtitles

Open an `.srt` file: the window shows each subtitle with its time. With **Generate Audio** every sentence starts **at the time of its subtitle**, and the audio lasts until the end of the last subtitle. You can use it as a dubbing track, for example with the subtitles of a transcription.

- Tags such as `<i>` and `{\an8}`, sound descriptions in square brackets (`[music]`) and musical notes (♪) are not read; dialogue dashes are removed.
- Each sentence has the time until the next subtitle. If the voice is longer, it is **sped up** without changing the pitch, up to the **maximum speed** chosen in Preferences (1.3 times unless you change it).
- If that is not enough, the sentence **moves later** as much as needed: two voices never overlap. At the end RuscaVox tells you how many subtitles it sped up and moved, and by how much at most.

To fit the timing better: a more concise language, a slightly higher maximum speed, or less dense subtitles.

## 8. Voice quality

- **The same voice for every sentence.** "Base" models such as Qwen3-TTS, without a **reference voice**, make up a voice for each sentence: the seed is not enough, because a different text gives a different voice. With a reference voice every sentence starts from the same voice, from beginning to end. There are two ways to get one:
  - **Create a Voice** (main menu, or Preferences → Read Aloud). RuscaVox reads a trial sentence with one of the model's voices. **Another Voice** tries another one; when you find one you like, give it a name and press **Keep This Voice**: it is saved in `~/.local/share/ruscalinux/voices/` and becomes the reference voice. The trial sentence is in the voice language chosen in the window.
  - **A recording**: in **Preferences**, the button next to **Reference Voice** chooses an audio file (WAV or MP3) with about 10 seconds of clear speech, without music or noise. Use your own voice, or a voice you have permission to use.

  The **Reference Voice** row lists the saved voices: you can change them at any time, or choose **None**. To rename or delete a voice, open the voices folder. RuscaDubbing uses the same voices.
- **Model voice.** Some models, such as Pocket TTS, have ready-made voices: write the name in the **Model Voice** row.
- **Seed.** The same seed always gives the same reading, and it is what keeps the voice consistent from one sentence to the next. If you do not like a reading, change it.
- **Precision.** `bf16` sounds better than `Q8_0`, which sounds better than `Q4_K_M`; more precise files are larger and slower.
- **Volume.** **Adjust the Volume** brings all the audio to an even level (EBU R128, −16 LUFS, as in podcasts).
- **Formats.** WAV and FLAC lose nothing; Opus (160 kbit/s) and MP3 (highest quality) are smaller and fine for listening.

**Speed.** `llama-tts` reads one sentence at a time: for each sentence it loads the model, generates the voice and exits. It is slower than an engine that stays running, but it opens no port, not even inside the computer. With the **graphics card** reading is much faster; a long document or a film still takes time. The bar at the bottom estimates the time left.

## 9. Preferences

Preferences (Ctrl+,) have three pages; they open on the one of the mode you are in.

**Transcribe**

| Option | Effect |
|---|---|
| Model | Choice among the Whisper models found |
| Manage Models… | Opens RuscaModels on the Whisper models page |
| Graphics Card (Vulkan) | Much faster; off by default because some drivers hang |
| Graphics Card to Use | With more than one graphics card (for example the integrated one and an NVIDIA or AMD card): **Automatic** lets the engine choose, otherwise the chosen card is used. If the chosen card is no longer there, the choice goes back to automatic |
| CPU Threads | As many as the physical cores is recommended |

**Read Aloud**

| Option | Effect |
|---|---|
| Model | Choice among the models found; under the name, the paired mmproj |
| Manage Models… | Opens RuscaModels on the speech synthesis page |
| Reference Voice | None, one of the saved voices, or an audio file chosen with the button next to it |
| Create a Voice | Try the model’s voices and save the one you like (section 8) |
| Open the Voices Folder | Opens `~/.local/share/ruscalinux/voices/` |
| Model Voice | Name of a ready-made voice of the model (optional) |
| Read Code Blocks / Read Footnotes | Off by default |
| Maximum Speed in Subtitles | From 1 (never speed up) to 2 |
| Adjust the Volume | On by default |
| Seed | 42 unless you change it |
| Graphics Card (Vulkan) | On by default; turn it off if the driver causes problems |
| Graphics Card to Use | With more than one graphics card: **Automatic** lets the engine choose |
| CPU Threads | As many as the physical cores is recommended |

**Appearance**

| Option | Effect |
|---|---|
| Theme | Follows the system, light or dark |
| Text Size | Of the transcript and of the text to read; also with Ctrl++ and Ctrl+−, Ctrl+0 returns to the system size |

Settings are in `~/.config/ruscavox/settings.json`. The first time it opens, RuscaDubbing uses the models, graphics cards and reference voice chosen here.

## 10. Shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+O | Open |
| Alt+1 / Alt+2 | Transcribe / Read Aloud |
| Ctrl+Enter | Transcribe, or Generate Audio |
| Esc | Stop |
| Ctrl+S | Save as Markdown (Transcribe) or as WAV (Read Aloud) |
| Ctrl+E | Save subtitles (SRT) |
| Ctrl+, | Preferences |
| Ctrl++ / Ctrl+− / Ctrl+0 | Larger text / smaller text / system size |
| Ctrl+? | Keyboard shortcuts |
| F10 | Main menu |
| Ctrl+W / Ctrl+Q | Close window / Quit |

## 11. Privacy and security

- Everything happens on this computer. RuscaVox does not use the network in any way: not even the local connections that other tools use to talk to their engine.
- The engines contain no network code and open no ports: `whisper-cli` reads an audio file and writes the transcription, `llama-tts` reads a text and writes an audio file. They start, work and exit.
- FFmpeg is started so that it reads local files only.
- While working, the audio is kept in `~/.cache/ruscavox/` (`trascrizione/` and `voce/`), readable by the user only; it is deleted at the end of each transcription, when you discard the result, at start and on closing. Source files are never modified.
- Created voices stay in `~/.local/share/ruscalinux/voices/` until you delete them.
- No telemetry.

## 12. Troubleshooting

| Problem | What to do |
|---|---|
| "The transcription engine is not installed" | `sudo apt install ruscawhisper-engine` (RuscaLinux already has it) |
| "The voice engine is not installed" | Install or update `ruscallama-engine`: the version with `llama-tts` is needed |
| "No model: import one with RuscaModels" | Import a model with **Manage Models…** (section 3). The voice needs the model **and** its mmproj |
| **Transcribe** or **Generate Audio** is greyed out | The file or the model is missing, or the other mode is working: one model at a time (section 2) |
| "Could not read the audio of the file" | The file has no audio track, is damaged or is not a video or audio file. The message reports FFmpeg's error |
| "Speech recognition stopped with an error" | Usually the model is incomplete (interrupted copy) or there is not enough memory: try a smaller model. Details are in the main menu → **Engine Log** |
| "No speech recognized" | The file has no voice, or the chosen language is not the one spoken |
| Text in the wrong language | Choose the language by hand instead of **Detect language** |
| "Speech synthesis stopped with an error" | Usually an incomplete file, an mmproj that does not belong to that model, or too little memory. Details are in the **Engine Log** |
| "Reference voice not found" | The file was moved: choose it again in Preferences |
| The voice changes from one sentence to the next | There is no reference voice: create one with **Create a Voice**, or choose a recording (section 8) |
| Wrong language or foreign accent in the voice | Check the **voice language**. Qwen3-TTS knows Italian, English, German, French, Spanish, Portuguese, Russian, Chinese, Japanese and Korean |
| Very slow | Turn on the graphics card and choose the dedicated one in **Graphics Card to Use**; a smaller model (or `Q4_K_M` for the voice) is faster |
| It hangs with the graphics card | Try another card in **Graphics Card to Use**, or turn off **Graphics Card (Vulkan)** |
| The audio cannot be heard in the window | GTK's audio and video support is missing: `sudo apt install libgtk-4-media-gstreamer`. The saved file plays in any player |

The **Engine Log** shows what the engines wrote in the mode you are in, including the graphics card used. To try the engines from a terminal: `/usr/lib/ruscawhisper-engine/whisper-cli --version` and `/usr/lib/ruscallama-engine/llama-tts --version`.

## 13. External components

| Component | License | Where |
|---|---|---|
| whisper.cpp (© The ggml authors) | MIT | Package `ruscawhisper-engine`, in `/usr/lib/ruscawhisper-engine/` |
| llama.cpp (`llama-tts`, © The ggml authors) | MIT | Package `ruscallama-engine`, in `/usr/lib/ruscallama-engine/` |
| Highlight rule of the Markdown engine, a port of markdown-it-mark (© Vitaly Puzrin, Alex Kocharin; ExecutableBookProject) | MIT (Expat) | `/usr/share/ruscavox/markdown_it_mark.py` |

FFmpeg is not included: it is Debian's `ffmpeg` package, used as an external program.

Development note: see the **About** window or `NOTA-IA.md` in the RuscaLinux repository.

Support: info@ruscalinux.org
