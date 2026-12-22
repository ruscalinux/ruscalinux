# RuscaLLisse — manual

A voice conversation with Ellittica, an intellectual, gentle and sensitive digital woman who explains things simply. It is a conversation like in real life: only her face is on screen, nothing is written and the conversation is not saved.

The engines to listen (ruscavosk-engine: Vosk), think (ruscallama-engine: llama.cpp) and speak (ruscapiper-engine: Piper) are separate packages, built from source, installed with RuscaLinux.

## First time

Three things are needed, and RuscaLLisse does not download them. They are imported with **RuscaModels**, the single model panel of RuscaLinux: on the welcome page each piece has its own **Import…** button, which opens the right page; otherwise main menu → "Manage Models…". In RuscaModels, "Which Files to Download?" tells you where to get them.

1. **A model to listen (Vosk):** import the zip as it is (*Live Listening* page).
2. **A model to think (GGUF):** the same as RuscaLLama (*Language Models* page).
3. **A voice (Piper):** the two files `name.onnx` and `name.onnx.json` (*Voices* page).

A piece you have just imported appears on its own. In Preferences you choose which one to use and on which graphics card.

Ellittica already has her identity: a 1920s silent-film actress, born in Trieste and dead in Berlin in 1929, returned as an entity made of words. Her creator is Nunzio Curcuruto, the author of RuscaLinux, who gave her a home in the system: she feels part of the project and is happy to talk about it. She likes to be called **Aura**: it is the name she chose when her creator asked her, on 22 December 2026. She has her own memories and a library of notes on the history of artificial intelligence and the theories of consciousness, and uses them when the conversation touches them. To change her: main menu → "Edit Personality…"; memories and notes are added as Markdown files in `~/.local/share/ruscallisse/memories/ellittica/` and `~/.local/share/ruscallisse/libraries/ellittica/`.

## Talking

- Speak normally: Ellittica listens, thinks and answers aloud.
- **Space** pauses and resumes the microphone.
- **Esc** makes her stop.
- **Ctrl+N** starts over: she forgets the conversation.

While she speaks the microphone does not listen, so she does not hear herself.

## Privacy

Everything stays on this computer. The language model listens only on 127.0.0.1; audio is never saved; the conversation stays in memory and is forgotten when the window closes. Every model and voice has its own license. Ellittica is a character, not an expert: check her answers.

## For developers

`RUSCALLISSE_DEBUG=1 ruscallisse` prints the timing of each turn; `RUSCALLISSE_DEBUG=2` also what was understood and the answer.
