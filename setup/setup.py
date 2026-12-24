"""Tiny Model Classroom setup: build the four datasets and prove they're the right ones (2026-12-24).

Setup.bat runs this for you after installing Python packages. You can also run it yourself:

    .venv\\Scripts\\python.exe setup\\setup.py       build any missing datasets, then check all of them
    .venv\\Scripts\\python.exe setup\\setup.py --check only check the ones you have
    .venv\\Scripts\\python.exe setup\\setup.py --as zz- build fresh copies named zz-storytime etc. (for testing setup itself)

Each dataset is built from Hugging Face at a pinned version, then its fingerprint (SHA-256) is compared with
datasets.lock.json: the exact data the classroom was tested with. A match means your classroom is the same
classroom, byte for byte. A mismatch is reported plainly and nothing is trusted silently.
"""
import json, pathlib, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = pathlib.Path(__file__).resolve().parent      # setup/
ROOT = HERE.parent
DATA = ROOT / "data"
LOCK = json.loads((HERE / "datasets.lock.json").read_text(encoding="utf-8"))["datasets"]


def check(folder, want):
    """Compare one built dataset with its expected fingerprints. Returns a list of problems (empty = match)."""
    mf = folder / "manifest.json"
    if not mf.exists():
        return ["not built"]
    m = json.loads(mf.read_text(encoding="utf-8"))
    bad = []
    if m.get("tokenizer_sha256") != want["tokenizer_sha256"]:
        bad.append("tokenizer differs")
    for split, w in want["splits"].items():
        got = m.get("splits", {}).get(split, {})
        if got.get("sha256") != w["sha256"]:
            bad.append(f"{split} differs ({got.get('docs')} docs, {got.get('tokens')} tokens; expected {w['docs']} docs, {w['tokens']} tokens)")
    return bad


def main():
    if sys.version_info < (3, 10):
        sys.exit(f"This needs Python 3.10 or newer (3.12 is what it was tested with). You have {sys.version.split()[0]}.")
    if sys.version_info[:2] != (3, 12):
        print(f"Note: this was tested with Python 3.12. You have {sys.version.split()[0]}; it will probably work.\n")
    only_check = "--check" in sys.argv
    prefix = sys.argv[sys.argv.index("--as") + 1] if "--as" in sys.argv else ""
    ok = True
    for name, want in LOCK.items():
        target = prefix + name
        folder = DATA / target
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
        else:
            print(f"  {target}: matches the dataset the classroom was tested with.")
    print("\nAll datasets are ready and verified. Double-click Open Classroom.bat to start." if ok
          else "\nSomething above needs attention before the classroom will behave as tested.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
