# EPUB to Audiobook (Kokoro TTS)

Converts an EPUB book into one audio file per chapter, each with a matching `.srt` subtitle file. Each subtitle cue underlines the word being spoken, so you can follow along in a reader app. Everything runs offline on your own computer, on **Windows** or **macOS**.

Numbers are written as words before speaking (`1984` → `nineteen eighty-four`), so the subtitles show exactly what the voice says and stay in sync.

Where the steps differ, you will see a **Windows** and a **macOS** version. The Windows commands are for **PowerShell**.

---

## Files you need in this folder

```
epub-to-audio/
├── epub_to_audio.py
├── kokoro-v1.0.onnx      (model, downloaded once)
├── voices-v1.0.bin       (voices, downloaded once)
└── README.md
```

You can also put the two model files in a `models` folder next to the script.

The Python environment (venv) is kept **in a separate folder** (`$HOME\venvs\tts-env`), not here. That keeps the project folder clean, and the venv never ends up in Git.

---

## One-time setup

Kokoro needs **Python 3.10 to 3.13**. Use Python 3.12. Newer versions will not work.

### 1. Install Python 3.12 and ffmpeg

**Windows**

```powershell
winget install --id Python.Python.3.12 -e
winget install --id Gyan.FFmpeg -e
```

Close and reopen PowerShell, then check: `py -3.12 --version` and `ffmpeg -version`.

**macOS**

```bash
brew install python@3.12 ffmpeg
```

ffmpeg is optional. Without it, you get WAV files instead of MP3.

### 2. Create the environment and install the packages

**Windows**

```powershell
mkdir $HOME\venvs                              # folder for all your venvs (once)
py -3.12 -m venv $HOME\venvs\tts-env           # create the venv there
& $HOME\venvs\tts-env\Scripts\Activate.ps1     # turn it on
python --version                               # should print 3.12.x
python -m pip install -U pip
python -m pip install -U kokoro-onnx soundfile
```

If PowerShell says *"running scripts is disabled on this system"*, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**macOS**

```bash
mkdir -p ~/venvs
python3.12 -m venv ~/venvs/tts-env
source ~/venvs/tts-env/bin/activate
python -m pip install -U pip
python -m pip install -U kokoro-onnx soundfile
```

### 3. Download the two model files into this folder

Go to the script folder first, for example `cd $HOME\Documents\Code\python\epub-to-audio`.

**Windows** (type `curl.exe`, not `curl`. In PowerShell, `curl` is a different command.)

```powershell
curl.exe -L -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl.exe -L -o voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

**macOS**

```bash
curl -L -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -L -o voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

If the links fail, download both files from the kokoro-onnx GitHub releases page.

The model files are large. Keep them out of Git by adding both names to `.gitignore`.

---

## How to start (every time)

1. Open **PowerShell** (Windows) or **Terminal** (macOS).
2. Turn on the environment:
   - Windows: `& $HOME\venvs\tts-env\Scripts\Activate.ps1`
   - macOS: `source ~/venvs/tts-env/bin/activate`

   You should see `(tts-env)` at the start of the line.
3. Go to the script folder:
   - Windows: `cd $HOME\Documents\Code\python\epub-to-audio`
   - macOS: `cd ~/Documents/Code/python/epub-to-audio`

The commands below are the same on Windows and macOS. When you are done, type `deactivate`.

**Tip (Windows):** to turn on the environment with one word, run `notepad $PROFILE` and add this line:

```powershell
function tts { & $HOME\venvs\tts-env\Scripts\Activate.ps1 }
```

Save, then reopen PowerShell. Now `tts` turns it on. If Notepad says the file does not exist, run `New-Item -Path $PROFILE -ItemType File -Force` first.

---

## Workflow

### Step 1: Extract the text

```
python epub_to_audio.py extract "book.epub"
```

This creates a folder named `book_text` with one `.txt` file per chapter, for example `05_Chapter_1.txt`. Cover, contents, copyright, index, and very short sections are skipped. The script prints which sections it skipped.

You can open the `.txt` files and edit them before the next step. Delete any text you don't want read aloud. Line 1 is the title, then one paragraph per line.

If the folder already has chapter files, extract stops, so your edits are never overwritten. To extract again, delete the folder or add `--overwrite`.

### Step 2: Compare voices (optional)

```
python epub_to_audio.py sample "book_text" --only 5 --voices bm_lewis bm_george af_heart
```

This reads about 600 characters of the chosen chapter in each voice. Samples are saved in `book_text\_samples`.

### Step 3: Make the audio

```
python epub_to_audio.py speak "book_text" --only 5
```

Output goes to `book_text\_audio`. For each chapter you get:

- `05_Chapter_1.mp3` (or `.wav` if ffmpeg is not installed)
- `05_Chapter_1.srt` with one cue per word

Chapters that are already done are skipped. You can stop with **Ctrl+C** and run the same command later to continue.

### How `--only` picks chapters

`--only` matches the **chapter file names** in the folder, not the chapter titles inside the book.

Extract numbers the saved files in reading order: `01_`, `02_`, `03_` and so on. Skipped sections (cover, contents, copyright, very short pages) get no number. So the number is the file's position in the folder, **not** the chapter number printed in the book:

```
book_text/
├── 01_Foreword.txt
├── 02_Prologue.txt
├── 03_Introduction.txt
├── 04_Part_One.txt
├── 05_Chapter_1.txt      <- --only 5
├── 06_Chapter_2.txt
...
└── 14_Chapter_10.txt
```

There are two ways to pick:

| You type | It matches | Example |
|---|---|---|
| A **number** | The file that **starts with** that number and `_` | `--only 5` → `05_Chapter_1.txt` |
| **Text** | Every file whose name **contains** that text (case is ignored) | `--only Prologue` → `02_Prologue.txt` |

Examples:

```
python epub_to_audio.py speak "book_text" --only 5            # one chapter
python epub_to_audio.py speak "book_text" --only 5 6 7        # several chapters
python epub_to_audio.py speak "book_text" --only Prologue 5   # numbers and text together
python epub_to_audio.py speak "book_text"                     # no --only = all chapters
```

Good to know:

- `5` and `05` both mean `05_`. It does **not** match `15_` or `50_`.
- **Text can match more than you expect.** `Chapter_1` also matches `Chapter_10`, `Chapter_11` and so on. To pick exactly one file, use its number.
- **The order you type is ignored.** `--only 7 5` still makes 5 first, then 7, in folder order.
- **Keep the number when you rename a file.** If you rename `05_Chapter_1.txt` to `Chapter_1.txt`, `--only 5` no longer finds it. Renaming it to `05_The_Beginning.txt` is fine.
- **Check the numbers:** if nothing matches, the script lists all file names. You can also run `dir book_text` (Windows) or `ls book_text` (macOS).
- `sample` uses the **first** matching file.

---

## Recommended voices

The first letter is the accent and the second is the gender: `a` = American, `b` = British, `f` = female, `m` = male.

| Voice | Accent | Notes |
|---|---|---|
| `bm_lewis` | British, male | Default in this script |
| `bm_george` | British, male | Calm, a good alternative |
| `bm_daniel` | British, male | |
| `bm_fable` | British, male | Often listed as the best British male voice |
| `bf_emma` | British, female | Often listed as the best British female voice |
| `am_michael` | American, male | |
| `am_fenrir` | American, male | Often listed as the best American male voice |
| `af_heart` | American, female | Highest-rated Kokoro voice overall |
| `af_bella` | American, female | High quality |

The best way to choose is to listen. Make a sample of the same chapter in a few voices (step 2), then use the one you like:

```
python epub_to_audio.py speak "book_text" --voice bm_george
```

To make it the default, change `DEFAULT_VOICE` at the top of `epub_to_audio.py`.

Tips:

- **Match the accent to your goal.** For British English, use a `b…` voice. For American English, use an `a…` voice. The script sets the right pronunciation from the first letter.
- **For listen-and-repeat**, try `--speed 0.9`.
- If you type a voice that does not exist, the script lists all available voices.
- **Other languages** (Spanish, French, Japanese and more) are in the same voice file. See the Kokoro `VOICES.md` list for the names.

---

## Command reference

| Command | Purpose |
|---|---|
| `extract <epub>` | Convert an EPUB into chapter `.txt` files |
| `sample <folder>` | Make short voice samples for comparison |
| `speak <folder>` | Make audio and `.srt` files for chapters |

| Option | Used with | Meaning |
|---|---|---|
| `--only N [N ...]` | sample, speak | Only matching chapters: numbers (`5 7`) or name parts (`Prologue`). See above |
| `--voice NAME` | speak | Voice to use (default `bm_lewis`) |
| `--voices NAME [NAME ...]` | sample | One or more voices to compare |
| `--speed X` | sample, speak | Speaking speed from 0.5 to 2.0 (default 1.0) |
| `--format mp3\|wav` | sample, speak | Output format (default mp3) |
| `--no-numbers` | sample, speak | Keep digits as they are (subtitles may drift) |
| `--words-per-line N` | speak | Words per subtitle line, `0` = whole sentence (default 0) |
| `--align [MODEL]` | speak | Exact word timing with Whisper (default model `base`) |
| `--out FOLDER` | extract, speak | Choose a different output folder |
| `--overwrite` | extract, speak | Extract again / redo chapters that already have audio |

---

## How the subtitle timing works

Kokoro makes the audio one sentence at a time, so the start and end of each **sentence** are exact. Inside a sentence, the time is shared between the words by their **syllables**, and a comma gets a little extra time for the short pause. Each subtitle line stays on screen during the pause after it.

**Why numbers are turned into words:** a written `1984` is only 4 characters, but the voice says *nineteen eighty-four*. If the digits stay in the text, the highlight runs ahead of the voice. So numbers are turned into words before speaking, and the speech and the `.srt` both use the same words:

| In the book | Spoken and shown as |
|---|---|
| `1984` / `1990s` | nineteen eighty-four / nineteen nineties |
| `$1,200.50` | one thousand two hundred dollars and fifty cents |
| `45%` | forty-five percent |
| `21st` | twenty-first |
| `10:30` | ten thirty |
| `1914–1918` | nineteen fourteen to nineteen eighteen |
| `Chapter IV` | Chapter four |

This happens when you run `sample` or `speak`. Your `.txt` files are not changed. It is used only with English voices.

**Exact timing (optional):** with `--align`, Whisper listens to each finished chapter and uses its word times. If Whisper hears a different number of words in a sentence, that sentence keeps the syllable timing. It is slower and needs Whisper in the same environment:

```
python -m pip install -U openai-whisper
python epub_to_audio.py speak "book_text" --only 5 --align
```

---

## Changing default settings

Change the values near the top of `epub_to_audio.py`:

```python
DEFAULT_VOICE = "bm_lewis"  # bm_lewis am_michael bm_daniel
DEFAULT_SPEED = 1.0         # 0.9 is good for listen-and-repeat
NUMBERS_TO_WORDS = True     # 1984 -> nineteen eighty-four
WORDS_PER_LINE = 0          # 0 = whole sentence per subtitle
PAUSE_SENTENCE = 0.25       # seconds of silence after each sentence
PAUSE_PARAGRAPH = 0.6       # ... after each paragraph
PAUSE_HEADING = 1.0         # ... after the chapter title
MP3_BITRATE = "64k"         # mono speech: clear and small
MIN_CHAPTER_WORDS = 80      # shorter sections are skipped by extract
```

Pauses follow the speed. At `--speed 0.8`, the pauses are a little longer too.

---

## Troubleshooting

| Message | What to do |
|---|---|
| `kokoro-onnx is not installed` | Turn on the environment first (How to start, step 2), then `python -m pip install -U kokoro-onnx soundfile` |
| Install fails | The venv uses Python 3.14 or newer. Delete `$HOME\venvs\tts-env` and create it again with `py -3.12` |
| `Missing model file` | Download both model files next to the script, or into a `models` folder |
| `running scripts is disabled` (Windows) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once |
| `ffmpeg not found - keeping WAV` | Windows: `winget install --id Gyan.FFmpeg -e`, then reopen PowerShell |
| `Unknown voice` | Use one of the names listed in the message |
| `already has chapter files` | Use that folder, delete it, or add `--overwrite` |
| `No chapter matches` | Use a number or name from the list the script prints (see *How `--only` picks chapters*) |
| `Cannot replace ... Close it in your audio player` | Close the file in your player and run again |
| `--align needs Whisper` | `python -m pip install -U openai-whisper` |
| Words like `curl` fail in PowerShell | Use `curl.exe` |
