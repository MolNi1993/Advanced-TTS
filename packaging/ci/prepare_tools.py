"""Build-Hilfsskript: stellt ffmpeg, uv, Tesseract (deu+eng) und LibreOffice für den Release bereit."""
import logging
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
CACHE = Path(sys.argv[1])
CACHE.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Advanced-TTS-build"}


def dl(url, dest: Path):
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print("Download", url, flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, 1024 * 1024)
    return dest


what = sys.argv[2:] or ["ffmpeg", "uv", "tesseract", "libreoffice"]

if "ffmpeg" in what:
    z = dl("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip", CACHE / "ffmpeg.zip")
    out = CACHE / "ffmpeg"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if n.endswith(("bin/ffmpeg.exe", "LICENSE")):
                target = out / Path(n).name
                with zf.open(n) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    print("ffmpeg:", list(out.iterdir()), flush=True)

if "uv" in what:
    # uv aus dem PATH oder aus den Skripten der Build-Python (pip install uv)
    src = shutil.which("uv") or str(Path(sys.executable).parent / "Scripts" / "uv.exe")
    if not Path(src).exists():
        sys.exit("uv nicht gefunden – bitte „pip install uv“ in der Build-Umgebung ausführen.")
    (CACHE / "uv").mkdir(exist_ok=True)
    shutil.copy2(src, CACHE / "uv" / "uv.exe")
    print("uv:", src, flush=True)

if "tesseract" in what:
    cands = [Path(r"C:\Program Files\Tesseract-OCR"), Path.home() / r"AppData\Local\Programs\Tesseract-OCR", Path.home() / r"AppData\Local\Tesseract-OCR"]
    inst = next((c for c in cands if (c / "tesseract.exe").exists()), None)
    print("Tesseract-Installation:", inst, flush=True)
    if inst:
        out = CACHE / "tesseract"
        shutil.rmtree(out, ignore_errors=True)
        shutil.copytree(inst, out, ignore=shutil.ignore_patterns("*.html", "doc", "unins*", "*.lnk"))
        td = out / "tessdata"
        keep = {"eng.traineddata", "deu.traineddata", "osd.traineddata"}
        for f in td.glob("*.traineddata"):
            if f.name not in keep:
                f.unlink()
        for lang in ("deu", "eng"):
            dl(f"https://github.com/tesseract-ocr/tessdata_best/raw/main/{lang}.traineddata", td / f"{lang}.traineddata.new")
            (td / f"{lang}.traineddata").unlink(missing_ok=True)
            (td / f"{lang}.traineddata.new").rename(td / f"{lang}.traineddata")
        # übrige Sprachen in der kleinen, schnellen Fassung (zusammen rund 16 MB statt über 100 MB)
        for lang in ("fra", "spa", "por", "rus", "chi_sim", "hin", "ara", "ben", "urd"):
            dl(f"https://github.com/tesseract-ocr/tessdata_fast/raw/main/{lang}.traineddata", td / f"{lang}.traineddata")
        r = subprocess.run([str(out / "tesseract.exe"), "--list-langs"], capture_output=True, text=True)
        print(r.stdout, r.stderr, flush=True)

if "libreoffice" in what:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from advtts import tools_manager

    p = tools_manager.install_libreoffice(lambda d, t, n: None)
    print("LibreOffice:", p, flush=True)
