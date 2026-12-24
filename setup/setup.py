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


def linked(p):
    """A symbolic link, a Windows junction or any other reparse point (Iso R2-1). The same test the engine uses."""
    import os, stat
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def readable(p, what, bad, plural=False):
    """The bytes of a dataset file, or None with the problem added to `bad`: a link, a missing file, or one that
    can't be read (no permission, locked by another program) is a plain problem, never a crash (Iso R2-1, R2-5)."""
    if linked(p):
        bad.append(f"{what} {'are' if plural else 'is'} a link to somewhere else, so {'they weren' if plural else 'it wasn'}'t trusted")
        return None
    if not p.is_file():
        bad.append(f"{what} {'are' if plural else 'is'} missing")
        return None
    try:
        return p.read_bytes()
    except OSError as e:
        bad.append(f"{what} can't be read ({type(e).__name__})")
        return None


def check(folder, want):
    """Compare one built dataset with the fingerprints in datasets.lock.json, by reading the files themselves:
    every token array, every split's text and the tokenizer. The manifest is only a label: its fingerprints and
    the numbers the classroom uses from it (vocabulary size, documents, tokens, characters) must agree with the
    files and the lock, but it's never trusted on its own (Iso #4, V3). Returns a list of problems (empty = match).
    Never raises on a damaged file: every odd shape becomes a plain problem instead."""
    import io
    import numpy as np
    if linked(folder):
        return ["the dataset folder is a link to somewhere else, so it wasn't trusted"]
    if not (folder / "manifest.json").exists():
        return ["not built"]
    bad = []
    tok = folder / "tokenizer.json"
    vocab = None
    raw_tok = readable(tok, "tokenizer", bad)
    if raw_tok is not None and sha(raw_tok) != want["tokenizer_sha256"]:
        bad.append("tokenizer differs")
    elif raw_tok is not None:
        try:
            from tokenizers import Tokenizer
            vocab = Tokenizer.from_str(raw_tok.decode("utf-8")).get_vocab_size()   # the very bytes that were checked
        except Exception:
            bad.append("tokenizer can't be read")
    chars = {}
    for split, w in want["splits"].items():
        raw_arr = readable(folder / f"{split}.npy", f"{split} tokens", bad, plural=True)
        if raw_arr is not None:
            try:
                arr = np.load(io.BytesIO(raw_arr), allow_pickle=False)
                if arr.dtype != np.uint16 or arr.ndim != 1:
                    bad.append(f"{split} tokens have the wrong shape ({arr.dtype}, {arr.ndim} dimensions; expected uint16, 1)")
                elif len(arr) != w["tokens"] or sha(arr.tobytes()) != w["sha256"]:
                    bad.append(f"{split} tokens differ ({len(arr)} tokens; expected {w['tokens']})")
            except Exception:
                bad.append(f"{split} tokens can't be read")
        raw_text = readable(folder / f"{split}.txt", f"{split} text", bad)
        if raw_text is not None:
            if "text_sha256" in w and sha(raw_text) != w["text_sha256"]:
                bad.append(f"{split} text differs")
            else:
                try:   # the text is the documents joined by a blank line, so its length gives the character count
                    chars[split] = len(raw_text.decode("utf-8")) - 2 * max(0, w["docs"] - 1)
                except UnicodeDecodeError:
                    bad.append(f"{split} text can't be read")
    try:
        raw_m = readable(folder / "manifest.json", "its manifest", bad)
        m = json.loads(raw_m.decode("utf-8")) if raw_m is not None else None
        splits = m.get("splits") if isinstance(m, dict) else None
        if raw_m is None:
            pass                                       # already reported: missing, a link, or unreadable
        elif not isinstance(splits, dict) or not all(isinstance(splits.get(s_), dict) for s_ in want["splits"]):
            bad.append("its manifest is the wrong shape")
        else:
            wrong = [k for k, ok in (
                ("tokenizer fingerprint", m.get("tokenizer_sha256") == want["tokenizer_sha256"]),
                ("vocabulary size", vocab is None or m.get("vocab") == vocab),
                *((f"{s_} fingerprint", splits[s_].get("sha256") == w["sha256"]) for s_, w in want["splits"].items()),
                *((f"{s_} documents", splits[s_].get("docs") == w["docs"]) for s_, w in want["splits"].items()),
                *((f"{s_} tokens", splits[s_].get("tokens") == w["tokens"]) for s_, w in want["splits"].items()),
                *((f"{s_} characters", s_ not in chars or splits[s_].get("chars") == chars[s_]) for s_ in want["splits"]),
            ) if not ok]
            if wrong:
                bad.append("its manifest doesn't match its files: " + ", ".join(wrong))
    except (ValueError, OSError):
        bad.append("its manifest can't be read")
    return bad


def ask(question):
    """Yes unless they say no. With nobody at the keyboard (not a terminal), the answer is no."""
    if not sys.stdin.isatty():
        return False
    try:
        return input(question + " [Y/n] ").strip().lower() in ("", "y", "yes")
    except EOFError:
        return False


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
        if bad and bad != ["not built"] and not only_check:
            # Damaged but complete-looking (Iso V3). Ask first; the old copy is moved aside, never deleted.
            print(f"  {target}: DOES NOT MATCH the tested dataset: " + "; ".join(bad))
            if ask(f"  Move the damaged copy aside and build a fresh {target}?"):
                aside = DATA / f"{target}.damaged-{time.strftime('%Y%m%d-%H%M%S')}"
                folder.rename(aside)
                print(f"  Moved to data\\{aside.name}. You can delete it once the new one checks out.")
                print(f"Building {name}" + (f" as {target}" if prefix else "") + "...", flush=True)
                args = [a.replace("storytime", prefix + "storytime") if prev == "--tokenizer-from" else a
                        for prev, a in zip([""] + want["prep"], want["prep"])]
                r = subprocess.run([sys.executable, str(ROOT / "app" / "tinybench.py"), "prep", "--name", target, *args], cwd=ROOT)
                bad = check(folder, want) if not r.returncode else [f"building it again failed (the messages above say why)"]
                if not bad:
                    print(f"  {target}: rebuilt, and it matches the dataset the classroom was tested with.")
                    continue
            else:
                print(f"  Left as it is. To repair it later, run Setup.bat again and answer yes, or move data\\{target}")
                print(f"  somewhere else yourself and run Setup.bat.")
                ok = False
                continue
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
