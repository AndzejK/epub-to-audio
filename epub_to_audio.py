"""
EPUB to audiobook (shadow-studio prototype) - uses Kokoro TTS, runs offline.

Step 1 - extract clean chapter text (review/edit the .txt files after this):
    python epub_to_audio.py extract "book.epub"

Step 2 - try a few voices on a short sample:
    python epub_to_audio.py sample "book_text" --voices af_heart am_michael bf_emma

Step 3 - make the audiobook (one audio file + one .srt per chapter):
    python epub_to_audio.py speak "book_text" --voice af_heart --speed 1.0

Needs: kokoro-onnx, soundfile, and these two files next to this script:
    kokoro-v1.0.onnx, voices-v1.0.bin
MP3 output also needs ffmpeg on PATH (otherwise WAV is kept).
"""
import argparse
import html
import posixpath
import re
import shutil
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ---- Settings ---------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
MODEL_FILE = SCRIPT_DIR / "kokoro-v1.0.onnx"
VOICES_FILE = SCRIPT_DIR / "voices-v1.0.bin"

DEFAULT_VOICE = "bm_lewis" # bm_lewis am_michael bm_daniel
DEFAULT_SPEED = 1.0
SAMPLE_CHARS = 600          # length of the voice sample text

PAUSE_SENTENCE = 0.25       # seconds of silence after each sentence
PAUSE_PARAGRAPH = 0.6       # ... after each paragraph
PAUSE_HEADING = 1.0         # ... after the chapter title
MAX_CHUNK_CHARS = 350       # long sentences are split at , ; : before this

MIN_CHAPTER_WORDS = 80      # shorter sections (title page, etc.) are skipped
SKIP_NAMES = re.compile(
    r"(cover|toc|contents|copyright|index|titlepage|halftitle|colophon|"
    r"acknowledg|also[-_ ]?by|nav)", re.I)

BLOCK_TAGS = {"p", "div", "li", "blockquote", "h1", "h2", "h3", "h4", "h5",
              "h6", "br", "tr", "section", "article", "pre"}
HEADING_TAGS = {"h1", "h2", "h3"}
DROP_TAGS = {"script", "style", "sup", "img", "svg", "figure", "figcaption",
             "table", "head", "title", "aside"}


# ---- Step 1: EPUB -> clean text ---------------------------------------------
class _TextExtractor(HTMLParser):
    """Collects paragraphs and the first heading from one XHTML file."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs, self.buf = [], []
        self.title, self.in_heading, self.drop_depth = None, False, 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP_TAGS:
            self.drop_depth += 1
            return
        # epub footnote links: <a epub:type="noteref">
        if tag == "a" and any(v and "noteref" in v for _, v in attrs):
            self.drop_depth += 1
            self._noteref = True
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in HEADING_TAGS:
            self.in_heading = True

    def handle_endtag(self, tag):
        if tag in DROP_TAGS or (tag == "a" and getattr(self, "_noteref", False)):
            self.drop_depth = max(0, self.drop_depth - 1)
            self._noteref = False
            return
        if tag in BLOCK_TAGS:
            text = self._flush()
            if tag in HEADING_TAGS and text and not self.title:
                self.title = text
            if tag in HEADING_TAGS:
                self.in_heading = False

    def handle_data(self, data):
        if self.drop_depth == 0:
            self.buf.append(data)

    def _flush(self):
        text = clean_text("".join(self.buf))
        self.buf = []
        if text:
            self.paragraphs.append(text)
        return text

    def close(self):
        super().close()
        self._flush()


def clean_text(text):
    text = html.unescape(text)
    text = re.sub(r"\[\d+\]|\(\d+\)(?=\s|$)", "", text)   # [12] footnote marks
    text = text.replace("\u00ad", "")                       # soft hyphens
    text = re.sub(r"\s+", " ", text).strip()
    return text


def read_epub(epub_path):
    """Returns a list of (file name, title, paragraphs) in reading order."""
    with zipfile.ZipFile(epub_path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        opf_path = container.find(".//{*}rootfile").get("full-path")
        opf = ET.fromstring(z.read(opf_path))
        base = posixpath.dirname(opf_path)

        manifest = {i.get("id"): i for i in opf.iter() if i.tag.endswith("item")}
        spine = [r.get("idref") for r in opf.iter() if r.tag.endswith("itemref")]

        sections = []
        for idref in spine:
            item = manifest.get(idref)
            if item is None or "html" not in (item.get("media-type") or ""):
                continue
            if "nav" in (item.get("properties") or ""):
                continue
            href = posixpath.normpath(posixpath.join(base, item.get("href")))
            try:
                raw = z.read(href).decode("utf-8", errors="replace")
            except KeyError:
                continue
            parser = _TextExtractor()
            parser.feed(raw)
            parser.close()
            sections.append((posixpath.basename(href), parser.title,
                             parser.paragraphs))
    return sections


def safe_name(text, limit=50):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text or "").strip()
    return re.sub(r"\s+", "_", text)[:limit] or "chapter"


def cmd_extract(args):
    epub = Path(args.epub)
    out_dir = Path(args.out) if args.out else epub.with_name(epub.stem + "_text")
    out_dir.mkdir(parents=True, exist_ok=True)

    kept, skipped = 0, []
    for name, title, paras in read_epub(epub):
        words = sum(len(p.split()) for p in paras)
        if SKIP_NAMES.search(name) or SKIP_NAMES.search(title or "") \
                or words < MIN_CHAPTER_WORDS:
            skipped.append(f"{name} ({words} words)")
            continue
        kept += 1
        title = title or f"Chapter {kept}"
        if paras and paras[0] == title:
            paras = paras[1:]
        path = out_dir / f"{kept:02d}_{safe_name(title)}.txt"
        # Line 1 = title, then one paragraph per line
        path.write_text(title + "\n" + "\n".join(paras) + "\n", encoding="utf-8")
        print(f"  {path.name}  ({words} words)")

    print(f"\nSaved {kept} chapters to: {out_dir}")
    if skipped:
        print("Skipped (cover, contents, copyright, very short...):")
        for s in skipped:
            print(f"  - {s}")
    print("\nNext: open the .txt files, delete anything you don't want read,"
          "\nthen run:  python epub_to_audio.py sample \"%s\"" % out_dir)


# ---- Text -> speech chunks ---------------------------------------------------
ABBREVIATIONS = re.compile(
    r"\b(Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e|No|Fig|Vol|Ch)\.$", re.I)


def split_sentences(paragraph):
    parts = re.split(r'(?<=[.!?…])["\'”’)\]]*\s+(?=[A-Z0-9"“‘\'(\[])', paragraph)
    merged = []
    for p in parts:                       # undo splits after "Mr." etc.
        if merged and ABBREVIATIONS.search(merged[-1]):
            merged[-1] += " " + p
        else:
            merged.append(p)
    chunks = []
    for s in (p.strip() for p in merged):
        while len(s) > MAX_CHUNK_CHARS:            # very long sentence
            cut = max(s.rfind(c, 0, MAX_CHUNK_CHARS) for c in ",;:—")
            cut = cut if cut > 40 else s.rfind(" ", 0, MAX_CHUNK_CHARS)
            chunks.append(s[:cut + 1].strip())
            s = s[cut + 1:].strip()
        if s:
            chunks.append(s)
    return chunks


def chapter_plan(txt_path):
    """[(text, pause_after_seconds), ...] for one chapter file."""
    lines = [l.strip() for l in
             txt_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return []
    plan = [(lines[0], PAUSE_HEADING)]
    for para in lines[1:]:
        sents = split_sentences(para)
        for i, s in enumerate(sents):
            last = i == len(sents) - 1
            plan.append((s, PAUSE_PARAGRAPH if last else PAUSE_SENTENCE))
    return plan


# ---- Kokoro ------------------------------------------------------------------
def load_kokoro():
    try:
        from kokoro_onnx import Kokoro
    except ImportError:
        sys.exit("kokoro-onnx is not installed. Run:\n"
                 "  python -m pip install -U kokoro-onnx soundfile")
    for f in (MODEL_FILE, VOICES_FILE):
        if not f.exists():
            sys.exit(f"Missing model file: {f}\nDownload kokoro-v1.0.onnx and "
                     "voices-v1.0.bin into the same folder as this script.")
    return Kokoro(str(MODEL_FILE), str(VOICES_FILE))


def lang_for(voice):
    # a* = American, b* = British. Other languages: see Kokoro VOICES.md
    return {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi",
            "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}.get(voice[:1], "en-us")


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def word_cues(spans):
    """spans: [(start_seconds, duration_seconds, sentence_text), ...]
    Returns one cue per word, with the current word underlined."""
    cues = []
    for start, dur, text in spans:
        words = text.split()
        if not words:
            continue
        # Longer words get more time; punctuation adds a little pause weight
        weights = [max(1, len(re.sub(r"\W", "", w)))
                   + (0.5 if w[-1:] in ".,;:!?" else 0) for w in words]
        total, t = sum(weights), start
        for i, w in enumerate(words):
            wd = dur * weights[i] / total
            line = " ".join(f"<u>{x}</u>" if j == i else x
                            for j, x in enumerate(words))
            cues.append((t, t + wd, line))
            t += wd
    return cues

def speak_chapter(kokoro, plan, voice, speed, wav_path, srt_path=None):
    import numpy as np
    import soundfile as sf

    lang, rate, t, spans = lang_for(voice), 24000, 0.0, []
    with sf.SoundFile(str(wav_path), "w", samplerate=rate, channels=1) as wav:
        for n, (text, pause) in enumerate(plan, 1):
            samples, rate_out = kokoro.create(text, voice=voice, speed=speed,
                                              lang=lang)
            if rate_out != rate:
                sys.exit(f"Unexpected sample rate {rate_out}")
            wav.write(samples)
            dur = len(samples) / rate
            spans.append((t, dur, text))
            wav.write(np.zeros(int(pause * rate), dtype="float32"))
            t += dur + pause
            print(f"\r    {n}/{len(plan)} sentences", end="", flush=True)
    print()

    if srt_path:
        cues = word_cues(spans)
        srt_path.write_text("".join(
            f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n\n"
            for i, (a, b, txt) in enumerate(cues, 1)), encoding="utf-8")
    return t

def to_mp3(wav_path):
    if not shutil.which("ffmpeg"):
        print("    ffmpeg not found - keeping WAV")
        return wav_path
    mp3 = wav_path.with_suffix(".mp3")
    tmp = wav_path.with_name(wav_path.stem + ".part.mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path),
                    "-codec:a", "libmp3lame", "-q:a", "4", str(tmp)], check=True)
    tmp.replace(mp3)
    wav_path.unlink()
    return mp3


def chapter_files(folder, only=None):
    files = sorted(Path(folder).glob("*.txt"))
    if not files:
        sys.exit(f"No .txt files found in: {folder}\nRun 'extract' first.")
    if only:
        keep = []
        for f in files:
            for key in only:
                if key.isdigit() and f.stem.startswith(f"{int(key):02d}_"):
                    keep.append(f)
                    break
                if not key.isdigit() and key.lower() in f.stem.lower():
                    keep.append(f)
                    break
        if not keep:
            sys.exit(f"No chapter matches {only}. Files are:\n  " +
                     "\n  ".join(f.name for f in files))
        files = keep
    return files


def cmd_sample(args):
    kokoro = load_kokoro()
    first = chapter_files(args.folder, args.only)[0]
    plan, total = [], 0
    for text, pause in chapter_plan(first):
        plan.append((text, pause))
        total += len(text)
        if total >= SAMPLE_CHARS:
            break
    out_dir = Path(args.folder) / "_samples"
    out_dir.mkdir(exist_ok=True)
    for voice in args.voices:
        print(f"  {voice} (speed {args.speed})")
        wav = out_dir / f"sample_{voice}_{args.speed}.wav"
        speak_chapter(kokoro, plan, voice, args.speed, wav)
        print(f"    -> {to_mp3(wav) if args.format == 'mp3' else wav}")
    print(f"\nListen to the samples in: {out_dir}")


def cmd_speak(args):
    kokoro = load_kokoro()
    files = chapter_files(args.folder, args.only)
    out_dir = Path(args.out) if args.out else Path(args.folder) / "_audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    failed = []

    for i, txt in enumerate(files, 1):
        audio = out_dir / f"{txt.stem}.{args.format}"
        srt = out_dir / f"{txt.stem}.srt"
        if audio.exists() and srt.exists() and not args.overwrite:
            print(f"[{i}/{len(files)}] {txt.stem} - already done, skipping")
            continue
        print(f"[{i}/{len(files)}] {txt.stem}")
        wav = out_dir / f"{txt.stem}.wav"
        try:
            secs = speak_chapter(kokoro, chapter_plan(txt), args.voice,
                                 args.speed, wav, srt)
            if args.format == "mp3":
                to_mp3(wav)
            print(f"    {secs / 60:.1f} min")
        except Exception as e:  # Ctrl+C still stops the whole run
            print(f"\n    FAILED: {e}")
            failed.append(txt.stem)

    print(f"\nDone. Audio and .srt files are in: {out_dir}")
    if failed:
        print("Failed chapters (run the same command again to retry):")
        for name in failed:
            print(f"  - {name}")


# ---- Command line ------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="EPUB to audiobook with Kokoro TTS")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("extract", help="EPUB -> one clean .txt per chapter")
    p.add_argument("epub")
    p.add_argument("--out", help="output folder (default: <book>_text)")
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("sample", help="short sample in one or more voices")
    p.add_argument("folder", help="folder with the chapter .txt files")
    p.add_argument("--voices", nargs="+", default=[DEFAULT_VOICE])
    p.add_argument("--speed", type=float, default=DEFAULT_SPEED)
    p.add_argument("--format", choices=["mp3", "wav"], default="mp3")
    p.add_argument("--only", nargs="+",
                   help="chapter numbers or name parts, e.g. 5 7 or Chapter_1")
    p.set_defaults(func=cmd_sample)

    p = sub.add_parser("speak", help="make audio + .srt for every chapter")
    p.add_argument("folder", help="folder with the chapter .txt files")
    p.add_argument("--voice", default=DEFAULT_VOICE)
    p.add_argument("--speed", type=float, default=DEFAULT_SPEED)
    p.add_argument("--format", choices=["mp3", "wav"], default="mp3")
    p.add_argument("--out", help="output folder (default: <folder>/_audio)")
    p.add_argument("--overwrite", action="store_true",
                   help="redo chapters that already have audio")
    p.add_argument("--only", nargs="+",
                   help="chapter numbers or name parts, e.g. 5 7 or Chapter_1")
    p.set_defaults(func=cmd_speak)

    args = ap.parse_args()
    if hasattr(args, "speed") and not 0.5 <= args.speed <= 2.0:
        sys.exit("--speed must be between 0.5 and 2.0")
    args.func(args)


if __name__ == "__main__":
    main()
