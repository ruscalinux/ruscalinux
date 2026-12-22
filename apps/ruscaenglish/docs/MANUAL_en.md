# RuscaEnglish 2.00.0 — Manual

**Version** 2.00.0 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaEnglish is for learning English **on this computer**, without the network and without an account. This first version works on what pays off most for people who understand written English but struggle with spoken English: **intensive listening**.

Open a video or an audio in English. The sentences with their times come from **ready-made subtitles**, if the file has English ones, otherwise from **Whisper** (ruscawhisper-engine, that is whisper.cpp, an external component under the MIT license). You listen to **one sentence at a time**, as often as you like, even **slowed down** without the voice getting deeper; you **write what you heard** and compare it with the real sentence, word by word. Then you can **say it aloud** (Vosk listens to you), have a local model **translate** it and put the words you missed into the **review**, with the real audio.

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
- a **Whisper model** (see point 3), if the file has no English subtitles;
- optional: `ruscavosk-engine`, `pipewire-bin` and an English Vosk model to **repeat aloud** (point 6); `ruscallama-engine` and a GGUF language model to **translate** (point 7); for **the Room** (point 9) also `ruscapiper-engine` and English Piper voices.

## 3. The Whisper model

Models are imported once with **RuscaModels**, the single model panel of RuscaLinux: main menu → **Preferences** → **Manage Models…**, or the button of the banner that appears when the model is missing. The model goes into `~/.local/share/ruscalinux/models/whisper/` and RuscaEnglish finds it by itself. If you already chose a model in RuscaVox, RuscaEnglish uses that one.

For English, the models with **`.en`** in the name (`ggml-base.en.bin`, `ggml-small.en.bin`, `ggml-medium.en.bin`) are more accurate than the multilingual models of the same size. `ggml-large-v3-turbo.bin` is fine too. A file is transcribed **only once**: even a large model on the CPU is fine, you just wait.

## 4. Listening

1. **Open** (Ctrl+O) a video or an audio, or drop it on the window. The first time RuscaEnglish looks for English subtitles (point 5); if there are none, Whisper transcribes the file: the bar shows the progress, **Stop** (Esc) interrupts it.
2. **Sentence 1** appears, hidden: one dash per letter, so you see how many words it has and how long they are.
3. **Listen** (Ctrl+R) plays it; pressed again while it plays, it stops it. With "Play Each New Sentence" (Preferences, on unless changed) the sentence starts by itself when you reach it.
   If the file is a video, the video is shown above the sentence: still on the sentence's first frame, moving while it plays (also slowed down). Seeing who speaks helps you understand. If the subtitles are part of the picture, and would give the sentence away, turn it off in Preferences → **Show the Video**.
4. **Speed**: 0.75×, 0.9× or 1× (Ctrl+1, Ctrl+2, Ctrl+3). Slower, the voice keeps its pitch. The choice is remembered.
5. Choose a mode and press **Enter** after each attempt. The app remembers your choice.
   - **Words in any order** (default). Enter a word or a consecutive phrase anywhere in the sentence. Wrong guesses leave the missing words hidden.
   - **Words in sequence**. Start at the first blank. Enter repeated words once per occurrence.
   - **First letter** and **Reveal word** help with the first blank. Assisted words turn orange. Progress is saved separately for each mode. **Try again** resets this attempt and preserves historical results.
   - **Full dictation**. Enter the whole sentence. Extra words reduce the score. The feedback uses these colours.
   - **green**: word heard;
   - **orange**: almost (a typo, a word that sounds the same such as *there/their* or *its/it's*, or only a part);
   - **red and underlined**: missed.

   Reduced forms and contractions count as the full form: *gonna* = *going to*, *I'm* = *I am*, *don't* = *do not*, even without the apostrophe (*dont*, *im*); numbers also count in words (*3* = *three*). Capitals and punctuation do not matter.
6. **Show the Sentence** (Ctrl+H) reveals it without dictation, and hides it again.
7. **Previous Sentence** and **Next Sentence** (Alt+← and Alt+→, or Ctrl+PgUp and Ctrl+PgDown).

Whisper sometimes joins or splits sentences differently from how you would say them: a very short sentence ("I dunno.") is joined to the next one, a sentence that is too long is split at the comma nearest the middle.

## 5. Ready-made subtitles

If the file already has English subtitles, RuscaEnglish uses them and Whisper is not needed: it is ready at once, and subtitles made by people are usually more accurate. It looks, in this order, for:

1. a file **next to the video** with the same name and the English language in the name: `talk.en.srt`, `talk.eng.vtt`, `talk.english.srt`;
2. a file next to it with the same name and no language: `talk.srt`, `talk.vtt`. Files with another language in the name (`talk.it.srt`) are skipped;
3. the subtitles **inside the video** (MKV, MP4, WebM): first those marked as English, then those with no language. They must be text subtitles (SRT, ASS, WebVTT, mov_text); image subtitles (Blu-ray, DVD) cannot be read.

In every case RuscaEnglish checks that the text really is English, and removes what is not speech: `[Music]`, `(laughs)`, `♪`, the speaker's name (`JOHN:`), the dialogue dash, formatting tags. The repeated lines of "rolling" subtitles (YouTube) are joined. A notice at the bottom says where the sentences come from.

- **Transcribe Again** always uses Whisper, even if there were subtitles: useful when the subtitles are condensed and do not say exactly the words of the audio.
- To never use them: Preferences → **Use Ready-Made Subtitles**.

## 6. Repeat aloud

Once you have understood a sentence, say it yourself. **Repeat Aloud** (Ctrl+M) turns on the microphone; speak, and when you pause Vosk closes the sentence by itself (press the button again to finish earlier). Vosk writes what it heard and RuscaEnglish compares it with the real sentence, with the same colours as the dictation: the **red** words are those Vosk did not recognize, usually because the pronunciation was far off.

You need:

- the `ruscavosk-engine` package (Vosk, an external component under the Apache 2.0 license) and `pipewire-bin` (the `pw-record` command);
- an **English Vosk model**, imported with RuscaModels: `vosk-model-small-en-us-0.15` (40 MB) is fine, `vosk-model-en-us-0.22` is better if the computer has the memory. If you have more than one, choose it in Preferences.

Vosk recognizes clear speakers well, but it is not a pronunciation teacher: a perfect result means the sentence is understandable, not that the accent is American. The microphone audio goes from `pw-record` to Vosk and **is not saved**.

## 7. Translate the sentence

**Translate** (Ctrl+T) asks a **local language model** (ruscallama-engine, that is llama.cpp, an external component under the MIT license) to translate the sentence into the interface language. If the sentence has idioms, spoken words or reduced forms (*gonna*, *y'know*, *kinda*), a line under the translation explains them. The model also gets the sentence before and the one after, only to understand the context.

- The model is chosen in Preferences → **Translation**. The default is **No Model**: until you choose one, the engine does not start and the button stays off. GGUF models are imported with RuscaModels; small models (3–8 billion parameters) are enough to translate.
- The first translation starts the engine and takes a few seconds (more on a slow CPU); then it stays on while the window is open.
- Each translation is saved with the work on the file: when you come back to the sentence it appears at once.
- With the interface in English, the model rewrites the sentence in simpler English.

A small model can be wrong: the translation helps you understand, it is not the truth.

## 8. Words to review

When the sentence is revealed (after the dictation, after **Show the Sentence** or after saying it aloud) every word is a button: **click it** and it goes into the review, together with its sentence and the **real audio clip** of the sentence, cut by FFmpeg. With **Save the Sentence for Review** (Ctrl+D, the bookmark icon) the whole sentence goes in.

The button with the number, at the top, opens **Words to Review** (Ctrl+J): for each word you see the sentence, with the word in bold, and you can listen to it again or remove it. The clip stays even if you move or delete the video. The cards are in `~/.local/share/ruscaenglish/ripasso.json` and the clips in `~/.local/share/ruscaenglish/ripasso/` (only you can read them).

## 9. The Room

**The Room** (Ctrl+N, the moon icon at the top, or **Enter the Room** on the start page) is the RuscaEnglish series. It is the fun heart of the program, built on the tools of the previous sections; this is its first complete structure, and it will grow night after night.

An isolated country house: it is your computer, which is not connected to anything. In a room where someone unknown once lived there is a **neural universe**: the models on your disk. Every night three characters appear there, who once were people of flesh and blood and now live in the world of language. They speak only English:

- **Abe**, a programmer from the first generation of free software: American English, fast, full of reduced forms;
- **Professor Hale**, a Heideggerian, expert in language and philosophy of mind: British English, slow and precise;
- **Isla**, who organised international conferences: Scottish English, direct, full of everyday expressions.

**You are the landlord.** The names are provisional; the characters are original and do not portray real people.

**The room is always available.** Enter your name. Without models you can read the included scenes, take the quiz and save a written answer without feedback. Piper enables audio. Confirm completion after reading or on the last audio sentence. The speaking step is required only when both Vosk and a language model are available. Optional components:

- a GGUF language model, chosen in Preferences → Translation (it writes the nights);
- English Piper voices (`ruscapiper-engine`; for example `en_US-ryan`, `en_GB-alan`, `en_GB-alba`);
- an English Vosk model (it hears you).

Then they ask your name.

**What to download.** Voices and models are not in the ISO: you download them by hand and import them with RuscaModels (for voices, the two files `.onnx` and `.onnx.json` in the same folder). The room shows the same suggestions.

| What | Suggested | Where | License |
|---|---|---|---|
| Abe's voice | `en_US-ryan-high` | [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices) on Hugging Face, folder `en/en_US/ryan/high` | CC BY-NC-SA 4.0: non-commercial use only |
| Professor Hale's voice | `en_GB-alan-medium` | same collection, `en/en_GB/alan/medium` | that of the source named in its `MODEL_CARD` |
| Isla's voice | `en_GB-alba-medium` (Scottish) | same collection, `en/en_GB/alba/medium` | CC BY 4.0 |
| English Vosk | `vosk-model-small-en-us-0.15` (40 MB), or `vosk-model-en-us-0.22-lgraph` (more accurate) | [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) | Apache 2.0 |
| Language model | an "instruct" GGUF model with 4–12 billion parameters, Q4 quantized | the ones you already use with RuscaLLama are fine | the model's own |

If a suggested voice is missing, the character uses another English voice you have; with a single voice, they all speak with it.

With all models available, **a night** has four steps.

1. **Listen to the Scene.** The model writes a scene among the three, with three everyday expressions from a curated list; Piper reads it with one voice per character. The scene opens in the listening page: sentence by sentence, slowed down, with dictation, Repeat Aloud, Translate and the review, like a video.
2. **What Does It Really Mean?** For each expression of the night, choose between the real meaning and the literal trap (*I'm good* = no thanks, not "I am a good person"). Each expression you understand lights a neuron; if you get it wrong, it also goes into the review.
3. **The Note on the Desk.** A character leaves you a note: answer in writing. They give back the corrections, explained in your language, and reply. The correct forms go into the review.
4. **Answer Aloud.** The character asks the question the scene ended with (**Hear the Question**); answer aloud. They reply, recasting what was wrong as a teacher does, and say it with their own voice.

When the available steps are done, **the night ends** and you go on to the next one. The first seven nights have a written plot, with a clue in the room each night; then the nights become free. The story never fully says who lived in the room. The characters remember a few facts you said or wrote (your work, for example) and come back to them in later nights.

The drawing of the room shows the universe growing: one neuron lit for each expression understood and each word in the review.

Everything stays on the computer. The state of the series (name, night, expressions understood, notes, memories) is in `~/.local/share/ruscaenglish/stanza/stato.json`, and the scenes in `~/.local/share/ruscaenglish/stanza/notti/`; only you can read them. A small model may write weak scenes or get a correction wrong: if a scene is unusable, RuscaEnglish asks for a new version at once, and if that fails too it tells you.

## 10. The work is saved

For each file RuscaEnglish remembers the sentences (from the subtitles or from Whisper), the sentence you had reached, the results of the dictations and of the spoken repetitions, and the translations, in `~/.local/share/ruscaenglish/ascolto/` (only you can read them). When you reopen the file it is not transcribed again and you start where you were. The start page lists the **Recent** files.

- **Transcribe Again** (main menu): redoes the transcription with Whisper, for example after choosing a more accurate model.
- **Forget This File…**: deletes the sentences, the results and the translations; the file itself is not touched, and the words to review stay. When you reopen it, the subtitles are looked for again.
- If the file changes (size or date), the work starts again.

## 11. Where to find English to listen to

Any video or audio on your computer: downloaded talks and lessons (often with the English subtitles next to them), podcasts, recordings of the English channels of **RuscaVision**. For a passage you really cannot understand, **RuscaDubbing** makes subtitles in both languages.

## 12. Privacy

RuscaEnglish does not go on the Internet. The only connection is the one with the language model engine (translation and the Room), if you choose a model: `llama-server` listens **only on 127.0.0.1**, on a port chosen each time, with a random key only you can read, and downloads nothing. With "No Model" (the default) there is no connection at all.

Whisper and FFmpeg start, work on a local file and exit; the work files (the extracted audio) are in `~/.cache/ruscaenglish/trascrizione/` and are deleted at the end of each transcription, at start and at close. The microphone audio goes to Vosk and is not saved. The characters' voices are written by Piper to local files. The player uses only local files.

## 13. Keyboard shortcuts

| Action | Keys |
|---|---|
| Open a file | Ctrl+O |
| Listen / stop | Ctrl+R |
| Previous / next sentence | Alt+← / Alt+→ |
| Check the dictation | Enter |
| Show or hide the sentence | Ctrl+H |
| Speed 0.75× / 0.9× / 1× | Ctrl+1 / Ctrl+2 / Ctrl+3 |
| Repeat aloud | Ctrl+M |
| Translate the sentence | Ctrl+T |
| Save the sentence for review | Ctrl+D |
| Words to review | Ctrl+J |
| The Room | Ctrl+N |
| Stop (sound, transcription, microphone) | Esc |
| Preferences | Ctrl+, |
| Shortcuts | Ctrl+? |
| Close the window / quit | Ctrl+W / Ctrl+Q |

## 14. Troubleshooting

- **"A Whisper model is missing"**: import it with RuscaModels (point 3).
- **"GStreamer is missing"**: install `gstreamer1.0-plugins-base` and `gstreamer1.0-plugins-good`.
- **An MP4 does not play**: install `gstreamer1.0-libav`.
- **"No Speech Found"**: the file has no English speech, or the model is too small; try a larger model and **Transcribe Again**.
- **The transcription stops with an error**: main menu → **Engine Log** shows what ffmpeg and Whisper wrote.
- **A sentence is wrong**: Whisper makes mistakes, especially with music or several voices. If a "missed" word is not in the audio at all, it is not your fault.
- **The sentences do not match the audio**: the subtitles are condensed or out of sync. Use **Transcribe Again** (Whisper), and if needed turn off "Use Ready-Made Subtitles".
- **"Repeat Aloud" is off**: hold the pointer over the button, it says what is missing (`ruscavosk-engine`, `pipewire-bin` or an English Vosk model, point 6).
- **"The microphone is not recording"**: check in Settings → Sound that the right microphone is chosen and not muted.
- **"Translate" is off**: choose a model in Preferences → Translation and check that `ruscallama-engine` is installed.
- **"The language model did not start"**: the model is too large for the memory, or the graphics card is not enough; try without the graphics card or with a smaller model. The **Engine Log** shows what llama-server wrote.
