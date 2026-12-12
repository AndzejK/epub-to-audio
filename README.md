# EPUB to Audiobook (Kokoro TTS)

Converts an EPUB book into per-chapter MP3 audio files with matching `.srt`
subtitle files. Each subtitle cue shows one word at a time, with the spoken
word underlined. Everything runs offline on your own computer.

## Files you need in this folder

```
epub-to-audio/
├── epub_to_audio.py
├── kokoro-v1.0.onnx      (model, downloaded once)
├── voices-v1.0.bin       (voices, downloaded once)
└── README.md
```

## One-time setup

Kokoro needs Python 3.10 to 3.13. Python 3.15 will not work.

```bash
# 1. Create the environment with Python 3.12
/opt/homebrew/bin/python3.12 -m venv tts-env      # Apple Silicon Mac via Homebrew
source tts-env/bin/activate
python --version                                  # should print 3.12.x

# 2. Install the Python packages
python -m pip install -U kokoro-onnx soundfile

# 3. (Optional) Install ffmpeg so the script writes MP3 instead of WAV
brew install ffmpeg
```

Download the two model files into this folder:

```bash
curl -L -o kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -L -o voices-v1.0.bin https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

If the links fail, download both files from the kokoro-onnx GitHub releases page.

## Workflow

Run the three steps in order. Activate the environment first in each new
terminal:

```bash
source tts-env/bin/activate
```

### Step 1: Extract the text

```bash
python3 epub_to_audio.py extract "book.epub"
```

This creates a folder named `book_text` with one `.txt` file per chapter, for
example `05_Chapter_1.txt`. Cover, contents, copyright, index, and very short
sections are skipped. The script prints which sections it skipped.

You can open the `.txt` files and edit them before the next step. Delete any
text you don't want read aloud.

### Step 2: Compare voices (optional)

```bash
python3 epub_to_audio.py sample "book_text" --only 5 --voices bm_george bm_lewis
```

This reads about 600 characters of the chosen chapter in each voice. Samples
are saved in `book_text/_samples/`.

### Step 3: Make the audio

```bash
python3 epub_to_audio.py speak "book_text" --only 5
```

Output goes to `book_text/_audio/`. For each chapter you get:

- `05_Chapter_1.mp3` (or `.wav` if ffmpeg is not installed)
- `05_Chapter_1.srt` with one cue per word

## Command reference

| Command           | Purpose                                   |
| ----------------- | ----------------------------------------- |
| `extract <epub>`  | Convert an EPUB into chapter `.txt` files |
| `sample <folder>` | Make short voice samples for comparison   |
| `speak <folder>`  | Make audio and `.srt` files for chapters  |

### Options

| Option                     | Used with          | Meaning                                      |
| -------------------------- | ------------------ | -------------------------------------------- |
| `--only N [N ...]`         | `sample`, `speak`  | Process only matching chapters (see below)   |
| `--voice NAME`             | `speak`            | Voice to use (default `bm_george`)           |
| `--voices NAME [NAME ...]` | `sample`           | One or more voices to compare                |
| `--speed X`                | `sample`, `speak`  | Speaking speed from 0.5 to 2.0 (default 1.0) |
| `--format mp3\|wav`        | `sample`, `speak`  | Output format (default `mp3`)                |
| `--out FOLDER`             | `extract`, `speak` | Choose a different output folder             |
| `--overwrite`              | `speak`            | Redo chapters that already have audio        |

### Selecting chapters with `--only`

- A number matches the chapter's prefix. `--only 5` matches `05_...`.
- Text matches part of the file name. `--only Chapter_1` matches any file with
  that text in its name.
- Several values can be given at once: `--only 5 7`.

If nothing matches, the script lists the available file names.

### Quoting paths

Put folder and file names in double quotes, and do not add backslashes before
spaces. Inside quotes, a backslash is taken literally, so `"My\ Book"` is wrong
and `"My Book"` is right.

## Recommended voices

| Voice        | Accent   | Gender         |
| ------------ | -------- | -------------- |
| `bm_george`  | British  | Male           |
| `bm_lewis`   | British  | Male (default) |
| `bm_daniel`  | British  | Male           |
| `bm_fable`   | British  | Male           |
| `af_heart`   | American | Female         |
| `am_michael` | American | Male           |
| `am_adam` | American | Male              |
| `am_eric` | American | Male              |
| `am_onyx` | American | Male               |


Voices starting with `a` are American English and voices starting with `b` are
British English.

## Subtitle format

Each word gets its own cue. The current word is wrapped in `<u>` tags:

```
3
00:00:10,500 --> 00:00:10,900
The <u>success</u> of your career depends on ...
```

Word timings are estimated by splitting each sentence's audio length across its
words, weighted by word length. They may be off by a few hundred milliseconds,
especially near pauses and numbers. Kokoro does not provide exact word timings.

## Troubleshooting

| Problem                                        | Fix                                                                                  |
| ---------------------------------------------- | ------------------------------------------------------------------------------------ |
| `unrecognized arguments: --only`               | The script is missing the `--only` option. Replace `main()` as described in the fix. |
| `kokoro-onnx is not installed`                 | Activate the venv, then run `python -m pip install -U kokoro-onnx soundfile`.        |
| pip says `onnxruntime` has no matching version | The venv uses Python 3.13 or newer. Recreate it with Python 3.12.                    |
| `Missing model file`                           | Put `kokoro-v1.0.onnx` and `voices-v1.0.bin` in the same folder as the script.       |
| `No .txt files found`                          | Pass the folder created by `extract`, not a single `.txt` file.                      |
| `No chapter matches`                           | Check the names listed in the error and try a different `--only` value.              |
| Audio is WAV, not MP3                          | Install ffmpeg with `brew install ffmpeg`.                                           |
| Script stopped midway                          | Run the same `speak` command again. Finished chapters are skipped.                   |
