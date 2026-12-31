# RuscaWriter — User Manual

| Field | Value |
|---|---|
| Program | RuscaWriter |
| Version | 2.00.0 |
| Project | RuscaLinux OS Apps |
| Website | https://www.ruscalinux.org |
| Source | https://github.com/ruscalinux/ruscalinux (folder `apps/ruscawriter`) |
| Contact | info@ruscalinux.org |
| Author | Nunzio Curcuruto (ruscalinux-dev) |
| License | GPL-3.0 or later |

---

## 1. What it is

RuscaWriter is a writing environment for books, designed for non-fiction. The window has three columns: the chapter list on the left, your text in the middle and the chapter's notes on the right. You write in Markdown, and the same program typesets the result and exports it to PDF, EPUB, AZW3, ODT, DOCX, HTML, Markdown or TXT.

For **short essays** there are schemes, a sheet with the thesis, an outline, sources and citations, and a review that asks questions about the text; an optional **Editor** uses a local language model.

The program works entirely on your machine: it never connects to the internet.

---

## 2. Installation

Requirements: RuscaLinux or Debian Stable, GNOME, GTK 4.18 and libadwaita 1.7 or later, Python 3.10 or later. RuscaLinux ships RuscaWriter preinstalled.

Check the package integrity, then install it:

```bash
sha256sum -c SHA256SUMS
sudo apt install ./ruscawriter-ruscalinux_2.00.0_all.deb
```

Alternatively, use `sudo dpkg -i` followed by `sudo apt -f install` to pull in any missing dependencies.

Optional packages, recommended by the deb:

| Package | Purpose |
|---|---|
| `gir1.2-gtksource-5` | Markdown highlighting in the editor |
| `gir1.2-spelling-1` | Spell checking |
| `hunspell-en-gb`, `hunspell-it`, … | Spelling dictionaries per language |
| `hyphen-en-gb`, `hyphen-it`, … | Hyphenation in PDF |
| `python3-pyphen` | PDF hyphenation engine |
| `python3-pil` | Cover generator |
| `calibre` | Only for AZW3 (Kindle) export |

---

## 3. Launching and the window

From the GNOME applications menu, by searching for "RuscaWriter" in Activities, by double-clicking a `.rwr` file, or from a terminal:

```bash
ruscawriter                 # start the program
ruscawriter book.rwr        # open a project directly
```

At start, if you did not open a file, RuscaWriter asks whether to create a new project or open an existing one.

The window:

- **Header bar**: on the left show/hide chapters, **+** (new chapter) and **Format** (bold, italic, sections, lists, footnotes: see below); in the middle the project title; on the right show/hide notes, preview, Save and the **main menu**.
- **Main menu**: at the top new project, open, import and export; then the **Chapter** and **Format** submenus, editorial sections, page setup and word goal; then search, dictionaries and paragraph reflow; then the **View** and **Appearance** submenus; at the bottom the Markdown guide, keyboard shortcuts and About.
- **Three columns**: chapters (with arrows to move them), text, chapter notes.
- **Bottom bar**: chapter words, characters and estimated pages, project total, spell-check language and text size.

The interface language is the system's (Settings → System → Region & Language), among the languages the RuscaLinux OS Apps are translated into. Slovak users see Czech; anything untranslated falls back to English.

---

## 4. The project

A project is a `.rwr` file: a `tar.gz` archive holding one Markdown file per chapter, one for each chapter's notes, the metadata in JSON and any attached images. The text can be recovered with ordinary tools even without RuscaWriter.

| Action | Menu | Shortcut |
|---|---|---|
| New project | Main menu → New project | Ctrl+N |
| Open | Main menu → Open | Ctrl+O |
| Save | Save button in the header bar | Ctrl+S |
| Save As… | Main menu → Save As… | Ctrl+Shift+S |
| Import chapters from .md/.txt files | Main menu → Import as chapters | Ctrl+Shift+O |
| Editorial sections (frontispiece, colophon, cover) | Main menu → Editorial sections | — |
| Quit | — | Ctrl+Q |

**Autosave.** Every 60 seconds, if there are unsaved changes, RuscaWriter writes a copy called `filename.rwr.autosave` next to the project. If the program closes unexpectedly, it offers to recover that copy the next time you open the project. A normal save deletes the copy.

**Safe saving.** The project is first written to a temporary file in the same folder and then renamed. An interruption therefore leaves either the old project or the new one, never half a file.

---

## 5. Chapters and writing

| Action | Shortcut |
|---|---|
| New chapter | Ctrl+Shift+N |
| Rename chapter | F2 |
| Move up / down | Ctrl+Shift+↑ / ↓ |
| Find and replace | Ctrl+F |
| Insert image (PNG, JPEG, WebP) | Ctrl+Shift+I |
| Preview the chapter | Ctrl+E |
| Preview the whole book | Ctrl+Shift+E |
| Show line breaks | Ctrl+Shift+B |
| Markdown guide | Shift+F1 |
| Look up the word in the dictionary | Ctrl+D or Ctrl+click |

### Formatting without knowing Markdown

The **Format** button in the header bar (the same menu is in the main menu; bold and italic are also in the right-click menu) writes the Markdown for you:

| Command | Shortcut | What it writes |
|---|---|---|
| Bold | Ctrl+B | `**text**` |
| Italic | Ctrl+I | `*text*` |
| Normal text | — | removes heading, quote or list (so does pressing Ctrl+2 or Ctrl+3 again) |
| Section | Ctrl+2 | `## …` |
| Subsection | Ctrl+3 | `### …` |
| Quote | — | `> …` |
| Bulleted / numbered list | — | `- …` / `1. …` |
| Footnote | Ctrl+Alt+F | `[^1]` in the text and `[^1]: ` at the end of the chapter, with the cursor ready |
| Scene break | — | `* * *` on a line of its own |
| Image… | Ctrl+Shift+I | `![caption](image)` |
| Chapter title… | F2 | the chapter's name (see below) |

Each command applies its formatting or, if it is already there, removes it. With nothing selected it works on the word under the cursor (bold, italic) or on the cursor's line (sections, quotes, lists). A selection over several lines is formatted line by line, and heading and list marks stay in place. One Ctrl+Z undoes the command. In the preview the commands are off.

There is no strikethrough or highlight: the book formats (PDF, EPUB, ODT, DOCX) do not print them.

### Chapter titles, sections and subsections

| In the text | What it is | ODT / DOCX | EPUB / HTML | Typeset PDF |
|---|---|---|---|---|
| `# Title`, at the top of the chapter | chapter title | Heading 1 | `h1` | `\chapter` |
| `## Title` | section | Heading 2 | `h2` | `\section` |
| `### Title` | subsection | Heading 3 | `h3` | `\subsection` |

- **A chapter's title is its name in the chapter column.** You do not need to write it in the text: RuscaWriter puts it at the top of the chapter in every export, once. To change it: F2, or Format → Chapter title.
- If the text starts with `# Title`, that is the chapter title: it names the chapter and is not repeated in the book. Renaming the chapter also changes that line, so the name and the page always agree. A first line all in capitals (`CHAPTER ONE`) works too, as in imported texts.
- Every other heading in the text is a section or a subsection. A chapter holds no chapters: a `#` further down counts as `##`.
- In files that hold the whole book (single-file HTML export and Markdown) the book title is the top level: chapters move down to `h2`/`##` and sections to `h3`/`###`. Re-importing the Markdown file gives back the same chapters.

### Short essays

"Create new" asks for the **kind**: Book or **Short essay**. For an essay you choose a **scheme** (Explanation, Argument, Exposition, Comparison, Review or analysis, Free), which creates the **parts** in the left column, each with its purpose.

- On the right, the **Sheet**: title, author, date, the question the essay answers, the **thesis** in one or two sentences, the reader (general public, informed readers, specialists), the register, the target length and part titles on or off. Below, the purpose and target words of the open part.
- Expand Guide to view the question, thesis, purpose and prompts while writing. Restore the guide in the essay sheet if hidden.
- The bottom bar counts the words of the part and of the essay against the targets.
- The exports print one text: title, author and date, the parts as sections, with no cover, table of contents or page breaks.

### Outline

**View → Outline** (Ctrl+Shift+L) shows every part or chapter with the **first sentence** of each paragraph. If the reasoning is clear from the first sentences alone, the structure holds.

- A paragraph moves by **dragging** or with **Alt+↑/↓**, also into another part; its footnotes follow. "Undo" in the notification puts everything back.
- At the bottom of each part you write a new **topic sentence**; Enter on a paragraph opens it in the editor.
- Beside paragraphs that open with a connective you see its **function**, with one colour per family: green for reasoning (cause, consequence, conclusion), orange for turns (contrast, concession), the accent colour for examples and rephrasing, grey for additions and sequence. A part that is all grey is a list, not reasoning. It works for Italian and English.

### Sources and citations

In the **Sources** page on the right, **+** adds a source (authors as "Surname, Name; Surname, Name"). Each source has a readable key, such as `bohren1987`.

- **Format → Cite a source…** (Ctrl+Shift+C) writes `[@key, 12]` at the cursor.
- In the preview and the exports the citation becomes a **footnote** (in full the first time, short afterwards) or an **author-year** reference, as you choose, with the **bibliography** of the cited sources at the end. The written text does not change.

### Review

**F7** (or the check button in the header bar) rereads the whole text, without any language model, and asks questions about flow, structure, cohesion, readability and rigour: data without a source, "it is proven that", a paragraph with no link to the one before, a 45-word sentence. The findings are in the **Review** page on the right and underlined in the text; a click takes you to the spot, **Ignore** hides a finding and the project remembers it. Language checks exist for Italian and English.

In essays, at the bottom of the **Review** page there is the **Final read-through**: the question and the thesis are clear at the start, every argument has support, there is an objection (in the argumentative and comparative schemes), the conclusion answers, every figure has its source, the length is close to the target, you have reread aloud. You tick the items by hand and the project remembers them; beside those it can check, the Review puts a green mark (no problems) or a warning.

### Editor (local model, optional)

A language model running **on this computer** can read the text like a publisher's editor. It never writes for you: it points at passages and asks questions.

1. Import a GGUF model with **RuscaModels** (the `ruscallama-engine` package is needed too).
2. Main menu → **Preferences** (Ctrl+,) → **Editor** → choose the model. The default is **No model**: as long as it stays so, RuscaWriter starts nothing and opens no connection.
3. The **Editor** page appears on the right:
   - **Editor's notes** (one card per note, with its kind, the quoted passage, the problem and, highlighted, how to fix it; **Go to passage** selects it, **Done** dims the note): where a reader would stop in the open part (clarity, logic, evidence and sources, terms to explain, reader's level, order). Each note quotes the passage, says what the problem is and **how to fix it** ("split the sentence in two", "move the figure after the example", "add the source"); a click selects the passage. Notes that propose rewritten sentences, or quote a passage that is not there, are dropped;
   - **Assessment of the part**: what works and up to three changes, in order of importance, each with how to make it, plus an overall sentence;
   - **Reverse outline**: what each paragraph really says, to compare with what you meant;
   - **Reader's questions**: three questions of a sceptical reader;
   - **Strongest objection** (essays only).
4. The engine starts at the first request (the first time it may take a few minutes) and stops when you close the window or change model. **Stop** interrupts the reading in progress.

Before reading, the Editor gives the model what the **Review** has already found in the part (figures with no source, long sentences, paragraphs with no link…), a few **editor's rules** for popular non-fiction and some example notes chosen for those problems. The model does not have to find everything by itself: it explains why those points matter to the reader, says how to fix them and adds what only a reader sees (a missing logical step, an example that comes too late). Two notes on the same point become one, and there are no more than two notes of the same kind.

**Reflow paragraphs** (main menu) joins lines that were broken by hand, for example in text pasted from a PDF.

Markdown follows the CommonMark standard, as in RuscaMark and RuscaLLama: preview, highlighting and exports all read it the same way. Besides headings, bold, italic, lists, quotes, links, images and tables you can use code blocks between three backticks, task lists (`- [x]`), footnotes (`text[^1]` and, further down, `[^1]: the note`, which end up at the bottom of the chapter) and formulas (`$x^2$`, which become symbols). One rule differs from CommonMark, because it is more natural in a book: **every line break is a line break in the book too**, and lines written one under the other are not merged into a single paragraph. A blank line separates blocks of text. When exporting to Markdown, RuscaWriter adds the blank lines needed for the file to read the same in any program that follows CommonMark.

---

## 6. View and appearance

When the writing area is wider than the reading column, the text sits on a **sheet** laid on a desk one shade darker, in the colours of the chosen theme (dark mode too). In essays, a thin bar under each part's name shows the words written against the part's target, and a bar at the bottom those of the whole essay; once a target is reached the bar turns quieter. Review findings are a thin line under the words, not the red wave of spelling mistakes.

| Action | Shortcut |
|---|---|
| Show/hide the chapters column | Ctrl+L |
| Show/hide the notes column | Ctrl+R |
| Full screen | F11 |
| Larger / smaller / default text size | Ctrl++ / Ctrl+− / Ctrl+0 |
| Switch between light and dark | Ctrl+Shift+D |
| Keyboard shortcuts | Ctrl+? |

View → Column width lets you select Normal (up to 760 logical pixels of text) or Wide (920). Both adapt to small windows and keep the sheet width independent of font changes.

**Appearance.** The Appearance submenu offers three choices. *Automatic* follows GNOME's light or dark mode (Settings → Appearance) and changes with the system, even while you write. *Light* and *Dark* fix the choice. Ctrl+Shift+D switches between the two. Bars, menus and dialogs follow the common theme of the RuscaLinux OS Apps.

**Page themes.** The same submenu sets the colours of the writing page, the preview and the notes. There are five, each in a light and a dark version:

| Theme | Character |
|---|---|
| Ametista | The official RuscaLinux colours: a white page with a breath of pink, plum headings and code; in dark mode a plum page with pink headings. |
| Classico | The style of a professional writing studio: a crisp white page, near-black ink, cool greys, and blue headings, code and selection; in dark mode a charcoal page with light-grey text and a muted blue. |
| Avorio · Salvia · Mezzanotte | Ctrl+Shift+F9 |

In all themes the writing text is around 11:1, headings, code and notes at least 7:1, and Markdown marks (`**`, `#`, `` ` ``) at least 4.5:1: subdued, but always readable.

---

## 7. Spell checking

Spell checking works when `gir1.2-spelling-1` and a Hunspell dictionary are installed. The language is chosen per document and saved in the project. Elided apostrophes (for example Italian *dell'anima*) are handled correctly. For British English, install `hunspell-en-gb` and `hyphen-en-gb`.

---

## 8. MDict dictionaries

RuscaWriter reads dictionaries in MDict format, with no extra software needed.

**Adding a dictionary.** Open main menu → Dictionaries. There are two ways.

- **Add folder…** is the recommended one: choose the dictionary's folder just as you downloaded it. RuscaWriter copies the whole folder into the library and adds every `.mdx` inside it, with its `.mdd` files, icon and style sheets.
- **Add** picks a single file. You may point at the `.mdx`, the `.mdd` or the `.png`: the program always takes the `.mdx` with the same name and brings along the files that belong to it.

An MDict dictionary is often a family of files sharing the same name:

| File | Contents | Use in RuscaWriter |
|---|---|---|
| `name.mdx` | Headwords and definitions | The dictionary itself |
| `name.mdd`, `name.1.mdd`, … | Pictures, sounds, style sheets | The entry's pictures, in "Show all" |
| `name.png` | Icon | Beside the name, in the list and on the sheet |
| `name.css` | Style | Copied along with the dictionary |

Sounds and style sheets are not used: the sheet shows text with bold and italics, not a web page. Pictures are taken only from the `.mdd` archives, never from the internet.

**Supported formats:** MDict engine 1.x, 2.x and 3.0; uncompressed, zlib or LZO; UTF-8, UTF-16, GB18030 and Big5 encodings; protected key index. Registered dictionaries, which need a purchase code, are not supported and are refused with a clear message.

**First opening.** The first time, the dictionary is indexed in the background with a progress bar. The index is kept in `~/.cache/ruscawriter/mdict/`, so from then on the dictionary is ready at once. If you delete that folder, the index is simply rebuilt.

**Looking up a word.** There are three ways:

| How | What to do |
|---|---|
| Keyboard | Cursor on the word (or the word selected) and **Ctrl+D** |
| Mouse | **Ctrl+click** on the word |
| Menu | Right-click on the word → **Look up** |

A small sheet with the definition appears beside the word. **Show all** opens the full entry with its pictures; a long entry scrolls inside the sheet.

To close the sheet, click its **✕**, click anywhere in the text, press **Esc**, or just carry on typing.

If the exact word is not in the dictionary, RuscaWriter tries its dictionary forms (*houses* → *house*, *case* → *casa*). Failing that, it shows the closest headword and says plainly that it is not the word you asked for.

**Dictionary folder.** By default, added files are copied into `~/.local/share/ruscawriter/dictionaries/`, and added folders become subfolders there. When you remove a dictionary you can delete its files too: the `.mdx` with its companions or, for a copied folder, exactly the files that were copied. Nothing outside the library is ever deleted. The same window lets you change the folder or turn copying off. The order of the list is the order in which dictionaries are searched; change it with the arrows.

**If a dictionary does not work.** The list shows "⚠" followed by the reason, and the other dictionaries keep working. If none of them works, the message appears in a window.

---

## 9. Export

Main menu → Export:

| Format | Notes |
|---|---|
| PDF | Book page sizes, binding margins, justified text, embedded fonts. Each line break starts an indented paragraph; a chapter's opening page has no running head. Hyphenation needs `python3-pyphen` and `hyphen-<lang>`. |
| Typeset PDF (LuaLaTeX) | The book typeset by LuaLaTeX, for print: see below. Needs `texlive-luatex` and `texlive-latex-recommended`, already in RuscaLinux. |
| EPUB | With cover, frontispiece, colophon and table of contents |
| AZW3 | Needs Calibre (`ebook-convert`), run locally |
| ODT, DOCX | For LibreOffice or Word |
| HTML, Markdown, TXT | Simple, open formats |

### Typeset PDF

Main menu → Export → *Export to typeset PDF (LuaLaTeX)…* typesets the book with LuaLaTeX, the TeX engine, the way books for the printer are made. Compared with the ordinary PDF:

- **whole-paragraph line breaking**: TeX picks the line breaks looking at the whole paragraph, so justified text has no lines that are too loose or too tight;
- **microtypography**: punctuation hangs slightly into the margin and letters widen or narrow imperceptibly, for more even columns;
- kerning and ligatures from EB Garamond. Check glyphs in your print proof.
- **book structure**: full-page cover, title page, colophon on its back, table of contents with page numbers, chapters opening on a right-hand page, running heads (book title on left-hand pages, chapter on right-hand ones), no widows or orphans.

Page size and margins come from the page setup, which opens before the file chooser. Justification and hyphenation start switched on, and the typeset PDF remembers them separately, without changing those of the ordinary PDF. Hyphenation works for the languages that have a `hyphen-<lang>` dictionary: in RuscaLinux all those that split words into syllables, except Finnish and Turkish, which have none in Debian. The typeface is the book's (usually EB Garamond); symbols it lacks come from GNU FreeFont. As in the ordinary PDF, each line break in the text starts a paragraph with a first-line indent, and a blank line leaves half a line of space.

Typesetting takes from a few seconds to a minute, depending on the length of the book, and runs in the background: you can keep writing. Hyphenation is Pyphen's, the same as the ordinary PDF. Everything happens on the computer, in a temporary folder that is deleted afterwards; the text of the book can never become a TeX command.

### Page setup

Main menu → Page setup (Ctrl+Shift+P) sets the book's format and margins. The same dialog opens before every PDF export, together with the justification and hyphenation options.

| Field | Meaning |
|---|---|
| Format | A5, 17 × 24 cm, A4, 5 × 8 inches… |
| Preset | *Format margins* (the ones designed for each format), *Classical canon* (inside, top, outside and bottom in the proportion 2:3:4:6, as in traditional books), *Wide outer margin for notes*, *Manuscript* (1 inch on every side). Changing a value turns the preset into *Custom*. |
| Facing pages | Mirrored margins: the inside margin is on the left of odd pages and on the right of even ones. Without this option the margins are simply left and right. |
| Top, bottom, inside, outside | The four margins, in millimetres, centimetres or inches. |
| Gutter | Space added to the inside edge for the fold or glue of the binding. |

The preview shows the spread with the text block. Below it you read the size of the block and the characters per line: between 45 and 75 is comfortable, and outside that range a hint appears. A margin under 5 mm, or a text block that is too narrow or too short, turns the button off and says why.

Margins are saved **in the document**, one set per format, so a book reopened later prints as before. They apply to the PDF and also to ODT and DOCX, which open in LibreOffice or Word already laid out. Running heads and page numbers are centred on the text block.

---

## 10. Files used by the program

| Path | Contents |
|---|---|
| `~/.config/ruscawriter/settings.json` | Settings |
| `~/.local/share/ruscawriter/dictionaries/` | Added dictionaries |
| `~/.cache/ruscawriter/mdict/` | Dictionary indexes (safe to delete) |
| `~/.cache/ruscawriter/pdf-tipografico/` | Source and log of the last typeset PDF that failed, to attach to a bug report (safe to delete) |
| `<project>.rwr.autosave` | Automatic copy, next to the project |
| `/usr/share/ruscawriter/` | Installed program |
| `/usr/share/doc/ruscawriter/` | This manual and the Italian edition |

---

## 11. Troubleshooting

| Problem | What to do |
|---|---|
| The program does not start | Check that `python3`, `python3-gi` and `gir1.2-gtk-4.0` are installed; run `ruscawriter` from a terminal to read the error |
| No spell checking | Install `gir1.2-spelling-1` and `hunspell-<lang>` |
| PDF without hyphenation | Install `python3-pyphen` and `hyphen-<lang>` |
| No typeset PDF | `sudo apt install texlive-luatex texlive-latex-recommended` |
| "Typesetting failed" | The message quotes TeX's error and the folder with source and log; export the ordinary PDF and report the problem, attaching those files |
| AZW3 export not possible | Install Calibre, or export to EPUB instead |
| Dictionary marked "⚠" | Read the reason in the list; make sure you chose the `.mdx`, not the `.mdd` |
| Odd settings | Close the program and rename `~/.config/ruscawriter/settings.json` |
| The Editor does not start | Install `ruscallama-engine`, import a model with RuscaModels and choose it in Preferences → Editor |
| The Editor is slow | A smaller model, or Preferences → Editor → Use the graphics card |
| Suspicious package | Run `sha256sum -c SHA256SUMS`, then reinstall |

---

## 12. Privacy and security

### Principles

| Principle | Rule |
|---|---|
| Processed data | Local only |
| Sending to remote servers | No |
| Sending over the internet | No |
| Telemetry | No |
| Dangerous or harmful commands | No |
| Personal data collection | No |
| Sensitive operations | Clear and user-controlled |

All data processed by RuscaWriter remains local. No data or files are sent to remote servers or over the internet. The program contains no dangerous or harmful commands for the operating system.

### How this is achieved

- **No network.** The code opens no connections to the internet. The two links in the About window (website and source) open in your browser only if you click them. **One optional exception:** if you choose a model for the Editor, RuscaWriter starts `ruscallama-engine` and talks to it only inside the computer (`127.0.0.1`), on a free port and with a random key only you can read (`rusca_engine.py`, the same module as RuscaLLama and RuscaTranslator). With "No model", the default, no connection is opened.
- **`.rwr` projects.** The archive is read into memory and never extracted to disk, so a malicious path inside it (such as `../../.bashrc`) cannot write anywhere. Limits of 20,000 entries and 1 GB uncompressed stop archives built to exhaust memory. Text with a broken encoding still opens, without crashing.
- **`.mdx` and `.mdd` dictionaries.** They are treated as untrusted files. Every size read from the file is checked against a ceiling before any memory is allocated, decompression is capped per block, and every read and back-reference of the LZO decompressor is bounds-checked. Definitions are cleaned before display: no scripts, no styles, no external links. Pictures come only from the dictionary's own `.mdd` archives (never from the internet or other files on disk); only PNG, JPEG, GIF and WebP are decoded, up to 8 MB each. When a folder is copied, symbolic links are not followed. The reader has been tested against hundreds of deliberately corrupted files, and it always answers with an error message, never a crash.
- **Ciphers.** RIPEMD-128, Salsa20/8 and XXH64 are there only to *read* dictionaries that use them, never to protect user data.
- **Atomic writes.** Projects and settings are written to a temporary file and then renamed.
- **External programs.** The only one is Calibre (`ebook-convert`). It runs only when you export to AZW3, without a shell, with arguments passed as a list, and with a 5-minute limit.
- **Permissions.** Project files are created readable by their owner only (0600). The program neither needs nor uses administrator privileges; only installing the package requires `sudo`.
- **Dependencies.** Only the Python standard library and GTK 4. Optional components come from the Debian repositories.
- **Integrity.** Every package ships with `SHA256SUMS`: always check it before installing.

### Reporting a security issue

Write to **info@ruscalinux.org**. Include the version (main menu → About), the steps to reproduce the problem and, if you can, a sample file. Please do not publish the details of a vulnerability before it is fixed. Only the latest released version is supported.

---

## 13. Licenses

The code is released under GPL-3.0 or later: https://www.gnu.org/licenses/gpl-3.0.html

| Component | License | Path |
|---|---|---|
| Highlight rule `==text==` (port of markdown-it-mark, structure from markdown-it-py) | MIT | `src/ruscawriter/markdown_it_mark.py` |

The MDict reader, the decompressors and the ciphers were written from scratch for this project and are covered by GPL-3.0.

---

## 14. AI note

The note on the use of AI tools is in the program's About window and in the `NOTA-IA.md` file of the RuscaLinux repository.

## 15. From draft to book (F1)

Press F1 or use the main menu. Select a row to launch its tool.
Write and save an editable .rwr project, then review it with F7. Local AI is
optional. A partial reading excludes the end of the text. Run it again after
edits. Set up front matter and page size in Layout. Open Export to check
empty parts, author and LuaLaTeX availability. Reopen to refresh these checks.
Test the EPUB at different font sizes and print a PDF proof at actual size.
Confirm bleed, colour and file specifications with your print provider.

## 16. Writing desk

Each chapter row shows the chapter number and an approximate word count
including Markdown. Hover for the full title. Use F9 to hide the side
panes and press F9 again to restore them. The toolbar beside the chapter
title includes focus, page setup and export. F11 controls fullscreen separately.

## Papers and edition sections

Use Ctrl+Shift+F9 to preview the five papers. Set light or dark mode separately. Paper colours affect the screen only.

In the editorial dialog, enter the title and author, check the cover, then expand each section to add text and choose PDF, EPUB or both. Empty sections are skipped. Order is fixed. The Edition tab controls book language, ebook metadata and PDF font family and size. Page Setup controls page size and margins. Save the project before closing.

Install fonts-freefont-ttf for FreeSerif, FreeSans and FreeMono. Check page breaks in older projects and verify uncommon symbols. EPUB readers can use their own fonts.

## Manuscript progress

Select a chapter and use the status button beneath the list to mark it Draft, To review or Ready. Status is manual and saved with the project. Older projects start as Draft. Use copies with older versions. The Review button cycles through flagged chapters independently of F7. Use the buttons above the sheet for papers and publication options. Reading time assumes 200 words per minute. Preview is a reading view. Check final pagination in the PDF.

## Legibility

Use Ctrl+Shift+K to preview the screen family. Courier Prime is the screen default. An explicit choice applies across projects, including older ones. Choose FreeMono again if preferred. The second selector controls PDF typography. The main window follows the chosen paper.

## Writing desk

The default screen size is 14 pt. Existing project and user settings are respected. Book groups sections, page setup and export. Under Edition, choose Custom to set PDF type size separately from screen size. New projects use 14 pt for custom PDF output. Older projects retain their saved value.

Progress appears from two chapters onwards. Use the status menu to reorder chapters. Next note cycles through chapters with notes and appears only if another annotated chapter exists.

## Original typography

Ctrl+Shift+K opens searchable selectors. Courier Prime is the screen default. EB Garamond is used in book profiles except Manual (FreeSans). Use Custom to select the PDF font. Screen and print sizes remain independent. EPUB readers can replace the suggested family. The PDF selector filters static TrueType outlines and checks OS/2 fsType for zero. Verify system font licences and check page breaks before publishing.

## Update 0.9

Open previous .rwr files directly. Numbered chapters and notes can mix .md and .txt. Saving uses the current format. Conflicting texts or unreadable metadata stop loading. The first overwrite after opening creates a sibling .rwr.bak file, adding .1, .2 and so on if needed: the highest number is the latest copy. The last 5 copies are kept; older ones are deleted after a successful save. If backup fails, saving stops. To restore, copy a backup to a new name ending in .rwr. Backups contain the entire manuscript. Older releases may discard newer fields when saving.

Both panels fit at 1200 logical pixels and above. From 800 to 1199 switch between panels. Below 800 they overlay the sheet. Below 960 language and size move to a bottom menu. Amethyst, with the common RuscaLinux colours, is the default in light and dark. In the other themes bars and panels take the tint of the paper. Pergamena maps to Ivory and Grafite to Classic. The initial screen size is 14 pt.

## Update 0.10

Book → Chapter versions captures Markdown and notes. Preview before restoring. Restore automatically captures current text and notes. Custom titles, images, stage and page settings stay unchanged. Book → Editorial comments records an optional selection excerpt (500 characters). Bookmark a chapter finding in Review, resolve or reopen it manually. Save with Ctrl+S. Deleting a chapter also deletes its history and comments.

Private drafts and comments travel inside .rwr and backups. Optional revisions.json and editorial.json use rw_chapter_id in meta.json parts. Share a PDF or EPUB for reading. Earlier applications can discard new data when saving, so work on copies.

## Update 0.11

With ruscallama-engine and a local GGUF model imported via RuscaModels, select the model in Preferences → Editor. Choose a proofreading, fiction or non-fiction profile. Guided review checks the chapter or, with Selection only, the selected Markdown. These controls apply only to Guided review. Blocks of up to 3600 characters are read independently. With Non-fiction, the first profile, each block is read with the editor's rules and examples and there is no second pass. With Proofreading and Fiction the same model filters its own findings, up to four per block. At most 60 are shown per run. Invalid replies are reported. This cannot verify facts or guarantee correct advice. The bookmark saves a comment to the project. Save with Ctrl+S. The manuscript is unchanged.

### Essay coherence

In essays, the Editor page also has **Essay coherence**. It reads every part and checks two things: whether the same term is defined in two ways in different parts, and whether the last part answers the question and thesis in the Sheet or argues the opposite. It does not look for other contradictions between parts (dates, quantities, conclusions that are too broad): in our tests the model was wrong too often. Check those yourself. For a single passage use Guided review.

At least two parts with text are needed. Progress counts the readings, then the comparisons; a long essay takes several minutes and Stop interrupts it. Each finding shows its two passages: Go to passage selects them, the bookmark saves the finding among the editorial comments, Ignore removes it from the page. If the text, the Sheet or the order of the parts changes, the findings stay readable but their links switch off. Run the check again: while the program stays open, only the changed parts are read again.

The program keeps only passages it can find in the text, and drops findings that do not point at two different parts. Findings are questions: the model can be wrong, and "no conflict found" does not prove that the essay is coherent. Parts it could not read are listed. Private notes, versions and comments are never read. The model does not check sources.

## Update 0.14

Accented initials capitalize after sentence stops. Book → Editorial sections → Cover → Generate offers type with a single, double, literary or no frame. Classic, Editorial, Contemporary and Photographic require your own PNG, JPEG or WebP. Adjust crop, zoom and brightness. Check thumbnail legibility and effective image resolution after cropping. Values below 300 ppi trigger a warning. A flat-background contrast warning appears below 4.5 to 1. Check photographs visually. Save the finished RGB front cover in the project and retain the original photograph separately. No spine, back or bleed. Use Attach for an already finished cover.

## Update 0.15

Save As (Ctrl+Shift+S) lets you choose another name or folder. Saving to a different destination leaves the original intact. Future saves and autosaves follow the new file. The essay title remains independent. Hover over the window title to see the file path. In essays, expand Guide while writing. Allocate divides remaining target words among parts with no target. Existing targets are preserved. Essay replaces Book in the toolbar.
