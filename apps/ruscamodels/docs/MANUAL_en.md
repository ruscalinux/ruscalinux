# RuscaModels 1.99.3 — Manual

**Version** 1.99.3 · **Author** Nunzio Curcuruto · **Distribution** RuscaLinux ([ruscalinux.org](https://www.ruscalinux.org/)) · **License** GNU GPL v3 or later

RuscaModels is the **single panel for the AI models** of RuscaLinux. The models of every engine are imported here; the other apps find them on their own and are used only to choose **which model to use** and **on which graphics card** (or the processor).

RuscaModels **downloads nothing** and uses no network: download the files with the browser and import them here.

---

## 1. The pages

| Page | What is imported | Used by |
|---|---|---|
| **Language Models** | `.gguf` files (and their `mmproj` for vision) | RuscaLLama, RuscaTranslator, RuscaLLisse, RuscaDubbing |
| **Transcription (Whisper)** | Whisper `.bin` files, for example `ggml-large-v3-turbo.bin`; the Silero model for speech detection | RuscaTranscriber, RuscaDubbing, RuscaMark |
| **Live Listening (Vosk)** | The official zip of a model (extracted automatically) or its folder | RuscaLLisse, RuscaMark |
| **Voices (Piper)** | The `.onnx` file of a voice: the `.onnx.json` next to it is copied too (and the `MODEL_CARD`, if present) | RuscaLLisse, RuscaMark |
| **Speech Synthesis** | The `.gguf` model and its `mmproj`, for example Qwen3-TTS | RuscaNarrator, RuscaDubbing |
| **Images and Video** | A single file (`.safetensors`, `.gguf`, `.ckpt`), the three files of a model (model, text encoder, VAE), or a folder | RuscaLLama |

## 2. Importing

- **Import Files…** (Ctrl+O, or the **+** button), or **drag** the files onto the window: they are copied into the open page.
- **Import a Folder…** (Vosk, Images and Video): the folder is copied as it is.
- On the **Images and Video** page, several files chosen together become **one model in a folder**. **Which Files to Download?** lists the recommended models, with the pages of the three files and **Import the Files of This Model…**, which creates the folder with the right name.
- The copy shows its progress at the bottom and stops with **Cancel**: a half-copied file never appears in the apps. If there is not enough space, you are told before it starts. Nothing is overwritten: a name already in use becomes “name (2)”.
- RuscaModels checks that the file is of the right kind (for example, a Piper voice without its `.onnx.json` is not imported).

## 3. Linked folders

Big models can stay where they are, for example on another disk: **Link a Folder…** (Language Models, Images and Video). The models it contains are used without copying them; **Unlink** deletes nothing.

## 4. Removing a model

The trash button moves the model to the **trash**, with **Undo** for a few seconds. A Piper voice goes together with its `.onnx.json`. Models **for everyone** (installed by the administrator) are read-only.

## 5. Where the models are

- `~/.local/share/ruscalinux/models/<kind>/` — the user’s models (`llm`, `whisper`, `vosk`, `piper`, `tts`, `diffusion`);
- `/usr/share/ruscalinux/models/<kind>/` — models for everyone, installed by the administrator.

At the first start of RuscaModels (or of one of the apps) the folders of earlier versions — `~/.local/share/ruscallama/models/`, `ruscawhisper/models/`, `ruscavosk/models/`, `ruscapiper/voices/`, `ruscanarrator/models/`, `ruscadiffusion/models/` — are **moved** into the new folder (on the same disk this is instant, even for many gigabytes) and a link is left in their place. Folders added in RuscaLLama for images become linked folders.

## 6. In the other apps

Every app has a **Manage Models…** row, which opens RuscaModels on the right page. The app keeps the choice of the model and of the graphics card; a model you have just imported appears on its own, without restarting.

## 7. Licenses

Every model and every voice has its own license, which must be respected: many Piper voices are for non-commercial use only.

## 8. Privacy

RuscaModels uses no network and downloads nothing. It only reads and copies the files you choose, into the model folders.

Development note: main menu → **About RuscaModels**.
