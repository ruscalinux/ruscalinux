# RuscaEnglish 2.00.0 — Manual

**Version** 2.00.0 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaEnglish is for learning English **on this computer**, without the network and without an account. This first version does one thing, the one that pays off most for people who understand written English but struggle with spoken English: **intensive listening**.

Open a video or an audio in English. **Whisper** (ruscawhisper-engine, that is whisper.cpp, an external component under the MIT license) splits it into sentences with their times. You listen to **one sentence at a time**, as often as you like, even **slowed down** without the voice getting deeper; you **write what you heard** and compare it with the real sentence, word by word.

---

## 1. Why it works

Many words you know in writing change shape in everyday speech: *going to* becomes "gonna", *do you want to* becomes "d'ya wanna", small words (*to*, *for*, *can*, *and*) become a weak sound, and words run into each other (*pick it up*). Listening a lot without understanding helps little; working in depth on a few minutes helps more:

1. listen to a sentence without text, several times and slowed down if needed;
2. write what you heard;
3. compare: the missed words you **knew** show exactly the spoken forms to learn;
4. listen again at normal speed until you understand it.

Ten minutes like this are worth more than an hour of films with subtitles. Start with **topics you know** (a talk on computing, open source, AI): if you know what it is about, your attention goes to the sounds. Then move on to everyday English (podcasts, news, series).

## 2. Requirements

- RuscaLinux or Debian Stable, GNOME;
- Python ≥ 3.10, GTK ≥ 4.18, libadwaita ≥ 1.7, GStreamer with `gstreamer1.0-plugins-base` and `gstreamer1.0-plugins-good`; MP4 videos also need `gstreamer1.0-libav` (recommended by the package);
- the `ruscawhisper-engine` and `ffmpeg` packages;
- a **Whisper model** (see point 3).

## 3. The Whisper model

Models are imported once with **RuscaModels**, the single model panel of RuscaLinux: main menu → **Preferences** → **Manage Models…**, or the button of the banner that appears when the model is missing. The model goes into `~/.local/share/ruscalinux/models/whisper/` and RuscaEnglish finds it by itself. If you already chose a model in RuscaVox, RuscaEnglish uses that one.

For English, the models with **`.en`** in the name (`ggml-base.en.bin`, `ggml-small.en.bin`, `ggml-medium.en.bin`) are more accurate than the multilingual models of the same size. `ggml-large-v3-turbo.bin` is fine too. A file is transcribed **only once**: even a large model on the CPU is fine, you just wait.

## 4. Listening

1. **Open** (Ctrl+O) a video or an audio, or drop it on the window. The first time Whisper transcribes it: the bar shows the progress, **Stop** (Esc) interrupts it.
2. **Sentence 1** appears, hidden: one dash per letter, so you see how many words it has and how long they are.
3. **Listen** (Ctrl+R) plays it; pressed again while it plays, it stops it. With "Play Each New Sentence" (Preferences, on unless changed) the sentence starts by itself when you reach it.
4. **Speed**: 0.75×, 0.9× or 1× (Ctrl+1, Ctrl+2, Ctrl+3). Slower, the voice keeps its pitch. The choice is remembered.
5. Write what you heard and press **Enter** or **Check**. The sentence is revealed in colours:
   - **green**: word heard;
   - **orange**: almost (a typo, a word that sounds the same such as *there/their* or *its/it's*, or only a part);
   - **red and underlined**: missed.

   Reduced forms and contractions count as the full form: *gonna* = *going to*, *I'm* = *I am*, *don't* = *do not*, even without the apostrophe (*dont*, *im*); numbers also count in words (*3* = *three*). Capitals and punctuation do not matter.
6. **Show the Sentence** (Ctrl+H) reveals it without dictation, and hides it again.
7. **Previous Sentence** and **Next Sentence** (Alt+← and Alt+→, or Ctrl+PgUp and Ctrl+PgDown).

Whisper sometimes joins or splits sentences differently from how you would say them: a very short sentence ("I dunno.") is joined to the next one, a sentence that is too long is split at the comma nearest the middle.

## 5. The work is saved

For each file RuscaEnglish remembers the transcription, the sentence you had reached and the results of the dictations, in `~/.local/share/ruscaenglish/ascolto/` (only you can read them). When you reopen the file it is not transcribed again and you start where you were. The start page lists the **Recent** files.

- **Transcribe Again** (main menu): redoes the transcription, for example after choosing a more accurate model.
- **Forget This File…**: deletes the transcription and the results; the file itself is not touched.
- If the file changes (size or date), the work starts again.

## 6. Where to find English to listen to

Any video or audio on your computer: downloaded talks and lessons, podcasts, recordings of the English channels of **RuscaVision**. For a passage you really cannot understand, **RuscaDubbing** makes subtitles in both languages.

## 7. Privacy

RuscaEnglish does not use the network: no network module, no connection, not even to 127.0.0.1. Whisper and ffmpeg start, work on a file and exit; the work files (the extracted audio) are in `~/.cache/ruscaenglish/trascrizione/` and are deleted at the end of each transcription, at start and at close. The player uses only local files.

## 8. Keyboard shortcuts

| Action | Keys |
|---|---|
| Open a file | Ctrl+O |
| Listen / stop | Ctrl+R |
| Previous / next sentence | Alt+← / Alt+→ |
| Check the dictation | Enter |
| Show or hide the sentence | Ctrl+H |
| Speed 0.75× / 0.9× / 1× | Ctrl+1 / Ctrl+2 / Ctrl+3 |
| Stop (sound or transcription) | Esc |
| Preferences | Ctrl+, |
| Shortcuts | Ctrl+? |
| Close the window / quit | Ctrl+W / Ctrl+Q |

## 9. Troubleshooting

- **"A Whisper model is missing"**: import it with RuscaModels (point 3).
- **"GStreamer is missing"**: install `gstreamer1.0-plugins-base` and `gstreamer1.0-plugins-good`.
- **An MP4 does not play**: install `gstreamer1.0-libav`.
- **"No Speech Found"**: the file has no English speech, or the model is too small; try a larger model and **Transcribe Again**.
- **The transcription stops with an error**: main menu → **Engine Log** shows what ffmpeg and Whisper wrote.
- **A sentence is wrong**: Whisper makes mistakes, especially with music or several voices. If a "missed" word is not in the audio at all, it is not your fault.
