# RuscaLinux @VERSION@ Paperjet

<!--
  Template. @VERSION@, @NOME@, @CODENAME@, @SUITE@, @ARCH@, @KERNEL@,
  @DESKTOP@, @ISO@, @SHA256@, @SIZE@, @DATE@ and @NVIDIA@ (the NVIDIA driver
  version) are filled in by build.sh from release.conf and the image that
  was actually built: on Debian testing, kernel and desktop are read from
  the image. Edit the prose below for each release; never type the
  version, the file name or the checksum by hand.
-->

> **Paperjet is the testing line of RuscaLinux** — the supersonic paper
> plane. It is built on Debian testing (@SUITE@) and carries the newest
> applications. It is not a stable release: expect things to break, and do
> not use it on a computer you depend on. Debian testing does not get
> security updates from the Debian security team.
>
> RuscaLinux has two lines. The **stable** one, on Debian stable, is the
> one that is released (versions X.99.y, now 1.99.3). **Paperjet** is a work
> in progress, not released: its versions are 2.00.y — `00` marks testing,
> as `99` marks stable — and it becomes the next stable release at 2.99.0.

## Highlights

<!-- Rewrite this section for each release. Everything else is automatic. -->

Everything in RuscaLinux 1.99.3, plus:

- **A new boot screen.** On the same plum as the boot menu, the
  ruscalinux name; below it, the paper plane flies along a thin pink bar,
  and little twinkling stars light up as it passes. The password prompt for
  an encrypted disk is now drawn on it, and the bar shows again (the old
  one could not be drawn by Plymouth).
- **New wallpapers.** Two light/dark pairs, each changing by itself with
  the light or dark style: **Incanto di Ametista** (silk auroras, amethyst
  crystals and star dust, the default) and **Binari Neurali** (a toy
  electric train on a viaduct, with AI signals above the track). They
  replace all the previous wallpapers.
- **Debian testing** (@SUITE@) instead of Debian stable, with @DESKTOP@ and
  Linux @KERNEL@.
- **A voice conversation.** RuscaLLisse lets you talk aloud with
  Ellittica, a digital woman in the style of a silent-film star (blonde
  curls, kohl-rimmed eyes, one eyelid that drops in her own odd way) who explains things
  simply and step by step. Only her animated face is on screen: nothing is
  written and nothing is saved, as in a real conversation. She listens with
  **ruscavosk-engine** (Vosk, with Kaldi and OpenFst), thinks with
  ruscallama-engine and speaks with **ruscapiper-engine** (Piper with
  espeak-ng), all three built from source, without network code. Her
  personality is a text file you can edit. Models and voices are not
  included: import a Vosk model, a GGUF model and a Piper voice (for example
  `vosk-model-it-0.22`, a Ministral model and `it_IT-paola-medium`) with
  RuscaModels.
- **Voice in RuscaMark.** You can dictate with Vosk (word by word) or
  Whisper (by sentence, on the processor or on the graphics card you
  choose), turn an audio or video file into a Markdown document, and have
  the document read aloud with Piper — all on your computer.
- **Television from all over the world.** RuscaVision plays the free TV
  channels that broadcasters stream on the internet, starting from the
  Free-TV list (about 2,000 free-to-air channels with their logos, grouped
  by country with flags and your own first), records them for personal use without re-encoding, also
  on a schedule, and lets you add your own streams or M3U lists. With a
  DVB-T or DVB-T2 tuner it also searches and plays digital terrestrial
  channels, and records the channel you are watching with one tuner. It is the
  only RuscaLinux app that connects to the internet, and only for the
  channel lists and the channels you choose: no telemetry, no account.
- **Learning English, offline.** RuscaEnglish, in the new RuscaLabs folder
  (with RuscaLore and RuscaLLisse),
  trains your ear for spoken English: a video or audio file is split into
  sentences (from its English subtitles if it has them, otherwise with
  Whisper); you hear one sentence at a time — and see it, if the file is
  a video — slowed down if you like, and
  fill it in word by word, in any order, with a first-letter hint when you
  are stuck — or write the whole sentence and see word by word what you
  missed. You can say
  the sentence aloud and have Vosk check it, have a local language model
  translate it and explain the idioms, and keep the words you missed with
  the real audio clip to review later. And there is a story: in a room of
  an isolated house (your computer), three characters who once were alive
  appear every night and speak only English; you listen to their scene,
  learn the everyday expressions they use, answer their notes in writing
  and their questions aloud. The room works even before you download any
  model: the scenes of the first nights are included, to read.
- **Boot sticks made in RuscaLinux.** RuscaFlash, in RuscaTools, writes
  the RuscaLinux ISO, or any .iso or .img image (also .xz or .gz), to a
  USB stick or SD card. It only shows removable sticks and cards, never
  the disk you are running on, asks for confirmation with the device's
  name and size, and checks the copy right after writing by reading back
  the length of the image — the only check that still holds once a live
  system has changed the stick on its first boot. It can also turn the
  stick back into a normal FAT32 or exFAT disk. No network, no root: the
  disk is opened by UDisks2 and the system asks for the password.
- **A pinball game.** RuscaPinball brings the “Amethyst” table, seen in
  perspective like the 1980s home computer pinball games: mushroom
  bumpers, a centre target that lights double bumpers, a dome kicker, the
  bonus trap, a ring of bonus lamps that counts down at the
  end of each ball, the SPECIAL for an extra ball, the R-U-S-C-A
  letters, a tunnel with a spinner, two Warp holes joined under the table
  and Paper Flight: hit the paper plane four times and a second ball
  joins in. Original table, graphics and sounds; keyboard or gamepad. It is
  in the RuscaTools folder and in the Games category.

## The image

| | |
|---|---|
| **File** | `@ISO@` |
| **Line** | Paperjet (testing) |
| **Size** | @SIZE@ |
| **SHA256** | `@SHA256@` |
| **Base** | Debian @SUITE@, @ARCH@ |
| **Desktop** | @DESKTOP@ |
| **Kernel** | Linux @KERNEL@ |
| **NVIDIA driver** | @NVIDIA@ (optional, from the boot menu) |
| **Released** | @DATE@ |

Hybrid ISO: a full live system plus its own installer, including a
speech-synthesis option for accessibility. Write it byte-for-byte to a USB
stick of 8 GB or larger.

Download: <https://sourceforge.net/projects/ruscalinux/files/paperjet/@VERSION@/>

Verify before writing:

```sh
sha256sum @ISO@
sha256sum -c SHA256SUMS
```

## Build it yourself

On a Debian testing (@SUITE@) computer or virtual machine: the engines are
compiled against the libraries of the computer that builds them.

```sh
sudo apt install live-build python3-pil openssl squashfs-tools
./build.sh
```

The build also needs the key of the NVIDIA repository in `local/nvidia/`,
downloaded once: see `docs/NVIDIA.md`.

The version of the image lives in `release.conf`. Each utility in `apps/`
carries the same version in its own `make-deb.sh`; `make-debs.sh` warns if
they differ.

## Licensing

Build scripts and original design sources: GPL-3.0. Third-party material keeps
its own licence. The name *RuscaLinux*, its logo and its emblem are not covered
by the GPL — see `TRADEMARK.md`.

RuscaLinux is built almost entirely from free software. Like Debian, it
includes the non-free firmware some hardware needs. It also includes, as an
option in the boot menu, the NVIDIA driver: proprietary software distributed
under the NVIDIA licence, with open-source kernel modules (MIT/GPL-2.0). The
free drivers are the default. Security fixes for the NVIDIA driver, like all
others, arrive with each new release.
