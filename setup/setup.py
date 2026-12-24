"""Tiny Model Classroom setup: build the four datasets and prove they're the right ones (2026-12-24).

Setup.bat runs this for you after installing Python packages. You can also run it yourself:

    .venv\\Scripts\\python.exe setup\\setup.py       build any missing datasets, then check all of them
    .venv\\Scripts\\python.exe setup\\setup.py --check only check the ones you have
    .venv\\Scripts\\python.exe setup\\setup.py --as zz- build fresh copies named zz-storytime etc. (for testing setup itself)
    add --quiet to print only problems (Open Classroom.bat does this every time it starts)

Each dataset is built from Hugging Face at a pinned version, then its fingerprint (SHA-256) is compared with
datasets.lock.json: the exact data the classroom was tested with. A match means your classroom is the same
classroom, byte for byte. A mismatch is reported plainly and nothing is trusted silently.
"""
import hashlib, json, pathlib, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = pathlib.Path(__file__).resolve().parent      # setup/
ROOT = HERE.parent
DATA = ROOT / "data"
LOCK = json.loads((HERE / "datasets.lock.json").read_text(encoding="utf-8"))["datasets"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(folder, want):
    """Compare one built dataset with the fingerprints in datasets.lock.json, by reading the files themselves:
    every token array, every split's text and the tokenizer. The manifest is only a label; it's checked too,
    but never trusted on its own (Iso #4). Returns a list of problems (empty = match)."""
    import numpy as np
    if not (folder / "manifest.json").exists():
        return ["not built"]
    bad = []
    tok = folder / "tokenizer.json"
    if not tok.is_file():
        bad.append("tokenizer is missing")
    elif sha(tok.read_bytes()) != want["tokenizer_sha256"]:
        bad.append("tokenizer differs")
    for split, w in want["splits"].items():
        arr_path, txt_path = folder / f"{split}.npy", folder / f"{split}.txt"
        if not arr_path.is_file():
            bad.append(f"{split} tokens are missing"); continue
        try:
            arr = np.load(arr_path, allow_pickle=False)
        except Exception:
            bad.append(f"{split} tokens can't be read"); continue
        if arr.dtype != np.uint16 or arr.ndim != 1 or len(arr) != w["tokens"] or sha(arr.tobytes()) != w["sha256"]:
            bad.append(f"{split} tokens differ ({len(arr)} tokens; expected {w['tokens']})")
        if not txt_path.is_file():
            bad.append(f"{split} text is missing")
        elif "text_sha256" in w and sha(txt_path.read_bytes()) != w["text_sha256"]:
            bad.append(f"{split} text differs")
    try:
        m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        if m.get("tokenizer_sha256") != want["tokenizer_sha256"] or any(
                m.get("splits", {}).get(s, {}).get("sha256") != w["sha256"] for s, w in want["splits"].items()):
            bad.append("its manifest doesn't match its files")
    except ValueError:
        bad.append("its manifest can't be read")
    return bad


def main():
    if sys.version_info < (3, 10):
        sys.exit(f"This needs Python 3.10 or newer (3.12 is what it was tested with). You have {sys.version.split()[0]}.")
    if sys.version_info[:2] != (3, 12) and "--quiet" not in sys.argv:
        print(f"Note: this was tested with Python 3.12. You have {sys.version.split()[0]}; it will probably work.\n")
    only_check = "--check" in sys.argv
    quiet = "--quiet" in sys.argv                 # Open Classroom.bat: say nothing unless something is wrong
    prefix = sys.argv[sys.argv.index("--as") + 1] if "--as" in sys.argv else ""
    ok = True
    for name, want in LOCK.items():
        target = prefix + name
        folder = DATA / target
        if folder.exists() and not (folder / "manifest.json").exists() and not only_check:
            # Half-made by an older setup that was interrupted (Iso #14). Moved aside, never deleted.
            aside = DATA / f"{target}.incomplete-{time.strftime('%Y%m%d-%H%M%S')}"
            folder.rename(aside)
            print(f"  {target} was only partly built, so it was moved aside to data\\{aside.name} and will be built again.")
        if not folder.exists() and not only_check:
            print(f"Building {name}" + (f" as {target}" if prefix else "") + ("... (this one downloads about 1 GB of stories the first time, so it can take a while)" if name == "storytime" else "..."), flush=True)
            args = [a.replace("storytime", prefix + "storytime") if prev == "--tokenizer-from" else a
                    for prev, a in zip([""] + want["prep"], want["prep"])]
            r = subprocess.run([sys.executable, str(ROOT / "app" / "tinybench.py"), "prep", "--name", target, *args], cwd=ROOT)
            if r.returncode:
                print(f"  Building {name} failed. The messages above say why.\n"); ok = False; continue
        bad = check(folder, want)
        if bad == ["not built"]:
            print(f"  {target}: not built yet. Run setup.py without --check to build it."); ok = False
        elif bad:
            ok = False
            print(f"  {target}: DOES NOT MATCH the tested dataset: " + "; ".join(bad))
        elif not quiet:
            print(f"  {target}: matches the dataset the classroom was tested with.")
    if not quiet or not ok:
        print("\nAll datasets are ready and verified. Double-click Open Classroom.bat to start." if ok
              else "\nSomething above needs attention before the classroom will behave as tested.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
