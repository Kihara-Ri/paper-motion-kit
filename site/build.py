"""Build the static version of the studio: the same page, with the same Python running in the browser.

python site/build.py build/site
Downloads are pinned, checked against their SHA-256 and kept in build/site-cache.
"""
import hashlib
import json
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT/"build/site-cache"
PYODIDE = "314.0.8"
CORE = (f"https://github.com/pyodide/pyodide/releases/download/{PYODIDE}/pyodide-core-{PYODIDE}.tar.bz2",
        "ff3e5f9d9bc8e98ff30b99515535fc24d375994f47a978c61975d653e162ca37")
REPORTLAB = ("https://files.pythonhosted.org/packages/17/77/546e50edfaba6a0e58e8ec5fdc4446510227cec9e8f40172b60941d5a633/reportlab-4.4.9-py3-none-any.whl",
             "68e2d103ae8041a37714e8896ec9b79a1c1e911d68c3bd2ea17546568cf17bfd")
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
PACKAGES = ("numpy", "pillow", "charset-normalizer")


def get(url, digest):
    file = CACHE/url.rsplit("/", 1)[1]
    if not file.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        print("downloading", url, flush=True)
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"checksum mismatch: {url}")
        file.write_bytes(data)
    elif hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"checksum mismatch: {file}")
    return file


def build(out):
    if out.exists():
        if any(out.iterdir()) and not (out/"worker.js").exists():
            raise SystemExit(f"{out} is not a previous build")
        shutil.rmtree(out)
    shutil.copytree(ROOT/"papermotion/studio", out, ignore=shutil.ignore_patterns(".DS_Store"))
    for name in ("engine.js", "worker.js"):
        shutil.copy(HERE/name, out/name)
    page = (out/"index.html").read_text(encoding="utf-8")
    first = '<script src="advisor.js"></script>'
    if page.count(first) != 1:
        raise SystemExit("index.html has changed: cannot place engine.js")
    (out/"index.html").write_text(page.replace(first, '<script src="engine.js"></script>'+first), encoding="utf-8")
    (out/".nojekyll").touch()

    runtime = out/"python"
    runtime.mkdir()
    with tarfile.open(get(*CORE)) as core:
        for name in RUNTIME:
            (runtime/name).write_bytes(core.extractfile("pyodide/"+name).read())
    lock = json.loads((runtime/"pyodide-lock.json").read_text())["packages"]
    for name in PACKAGES:
        wheel = lock[name]
        shutil.copy(get(f'https://cdn.jsdelivr.net/pyodide/v{PYODIDE}/full/{wheel["file_name"]}', wheel["sha256"]), runtime)
    shutil.copy(get(*REPORTLAB), runtime/"reportlab.whl")
    with zipfile.ZipFile(runtime/"papermotion.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted((ROOT/"papermotion").glob("*.py")):
            z.write(file, f"papermotion/{file.name}")
        for name in ("preset.json", "cards/cards.json", "srgb.icc", "paper-sizes.json"):
            z.write(ROOT/"papermotion/studio"/name, "papermotion/studio/"+name)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out}  {size/1e6:.1f} MB")


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT/"build/site").resolve())
