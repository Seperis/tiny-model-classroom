"""
classroom.py -- the teaching page that sits on top of tinybench.py.

    python classroom.py        then open http://127.0.0.1:8770

Only this computer can reach the page. It can show the frozen datasets, start or stop ONE training
run, read finished runs, talk to a finished model, save profiles, and move runs to and from the
classroom's own trash folder.

Safety rules (Iso's review, 2026-12-24):
- Every name the page sends is checked the same way, and every run or dataset folder must really be
  inside its own folder (no links pointing elsewhere, no other spellings of the same name).
- Deleting never destroys anything: it moves the run into trash/, in one step, and Restore moves it back.
  Only "Empty trash" deletes for good, and the page asks first.
- The page can't be shown inside another website, and requests from other websites are refused.
"""
import csv, http.server, json, math, os, pathlib, random, re, shutil, subprocess, sys, threading, time, webbrowser
import numpy as np
import torch
import torch.nn.functional as F
import tinybench as tb

HERE, ROOT, PORT = tb.HERE, tb.ROOT, 8770     # HERE = app/ (the code), ROOT = the top folder (your things)
SERVER_VERSION = 5   # the page checks this; bump it with NEEDS_SERVER in classroom.html when the page needs something new
MINE = ROOT / "profiles" / "my_profiles.json"   # your saved profiles, in a folder of their own (2026-12-24)
TRASH = ROOT / "trash"                          # deleted runs wait here until "Empty trash" (Iso #1)
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,120}")
# Names Windows reserves for devices: a folder called CON or nul.txt can't be made or reached normally (Iso #3)
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
MAX_MODELS = 3                                  # finished models kept loaded for Talk to it; older ones are let go (Iso #15)
job = {"proc": None, "run": None}
lock = threading.Lock()
cache = {}


class Oops(Exception):
    """A problem worth explaining to the person."""


def safe(name):
    """A plain name: letters, digits, _ . -  (whole string, no hidden newline), not a Windows device name,
    and not ending in a dot, which Windows silently drops."""
    if (not isinstance(name, str) or not SAFE.fullmatch(name) or ".." in name or name.endswith(".")
            or name.split(".")[0].lower() in RESERVED):
        raise Oops("That isn't a valid name.")
    return name


def inside(base, name, must):
    """The folder `name` inside `base`, checked: a safe name, no link or junction, really in `base` and
    spelled the way it is on disk, with the file `must` in it (and that file not a link either)."""
    folder = base / safe(name)
    try:
        real = folder.resolve(strict=True)
    except OSError:
        raise Oops("That isn't here.")
    if (folder.is_symlink() or getattr(folder, "is_junction", lambda: False)() or real.parent != base.resolve()
            or real.name.lower() != name.lower()):
        raise Oops("That isn't here.")
    inner = real / must
    if not inner.is_file() or inner.is_symlink() or inner.resolve().parent != real:
        raise Oops("That isn't here.")
    return real


def run_folder(name):
    return inside(tb.RUNS, name, "lesson.json")


def data_folder(name):
    return inside(tb.DATA, name, "manifest.json")


def once(key, make):
    if key not in cache:
        cache[key] = make()
    return cache[key]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_atomic(path, text):
    """Write a whole file at once: readers see the old version or the new one, never half of one (Iso #15)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def datasets():
    out = {}
    for p in sorted(tb.DATA.glob("*/manifest.json")):
        try:
            data_folder(p.parent.name)
            out[p.parent.name] = read(p)
        except (Oops, ValueError, OSError):
            pass                                     # something odd in the data folder: leave it out rather than trust it
    return out


def running():
    return job["run"] if job["proc"] and job["proc"].poll() is None else None


def profiles():
    return read(HERE / "profiles.json") + (read(MINE) if MINE.exists() else [])


def trash_items():
    out = []
    if TRASH.exists():
        for d in sorted(TRASH.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                real = inside(TRASH, d.name, "lesson.json")
                out.append(dict(run=real.name, lesson=read(real / "lesson.json"), trashed=d.stat().st_mtime,
                                bytes=sum(f.stat().st_size for f in real.rglob("*") if f.is_file() and not f.is_symlink())))
            except (Oops, ValueError, OSError):
                pass
    return out


def state(_):
    speed = {}
    if tb.RESULTS.exists():
        with open(tb.RESULTS, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        for r in rows:
            try:                              # seconds per snippet per step, from this run's own batch size (Iso #12)
                batch = json.loads(r.get("changed") or "{}").get("batch_size", tb.RECIPE["batch_size"])
                speed.setdefault(r["size"], []).append(float(r["train_seconds"]) / max(1, int(r["steps"])) / max(1, int(batch)))
            except (ValueError, TypeError):
                pass
    speed = {k: sorted(v[-5:])[len(v[-5:]) // 2] for k, v in speed.items()}   # middle of the last five, so one odd run can't skew it
    runs = []
    for p in sorted(tb.RUNS.glob("*/lesson.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            folder = run_folder(p.parent.name)
        except Oops:
            continue                          # a link or an oddly named folder: not listed
        s = folder / "summary.json"
        runs.append(dict(run=folder.name, lesson=read(folder / "lesson.json"), summary=read(s) if s.exists() else None))
    return dict(datasets=datasets(), profiles=profiles(), sizes=tb.PRESETS, recipe=tb.RECIPE,
                speed=speed, runs=runs, running=running(), gpu=torch.cuda.is_available(), trash=len(trash_items()),
                server_version=SERVER_VERSION, base_dir=str(ROOT), save_dir=str(MINE.parent), runs_dir=str(tb.RUNS),
                data_dir=str(tb.DATA), trash_dir=str(TRASH))   # where everything is kept, shown in the sidebar


def peek(q):
    folder = data_folder(q.get("data"))
    arr = once(("arr", folder.name), lambda: np.load(folder / "train.npy"))
    ends = once(("ends", folder.name), lambda: np.flatnonzero(arr == 0))
    i = random.randrange(len(ends) - 1)
    ids = arr[ends[i] + 1:ends[i + 1]].tolist()
    return dict(text=once(("tok", folder.name), lambda: tb.load_tok(folder.name)).decode(ids), tokens=len(ids))


def tokenize(q):
    folder, text = data_folder(q.get("data")), str(q.get("text", ""))[:600]
    tok = once(("tok", folder.name), lambda: tb.load_tok(folder.name))
    e = tok.encode(text)
    return dict(pieces=[dict(id=i, text=tok.decode([i])) for i in e.ids], chars=len(text))


def number(k, v, kind):
    """One setting from the page, strictly: a real finite number, and a whole number where one is needed.
    10.9 steps is refused, not quietly turned into 10 (Iso #15)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Oops(f"{k} has to be a number.")
    if kind is int:
        if v != int(v):
            raise Oops(f"{k} has to be a whole number.")
        return int(v)
    return float(v)


def check_settings(q):
    if not isinstance(q.get("size"), str) or q.get("size") not in tb.PRESETS:
        raise Oops("Pick one of the listed sizes.")
    folder = data_folder(q.get("data"))
    if folder.name not in datasets():
        raise Oops("That dataset hasn't been prepared.")
    limits = dict(steps=(10, 20000), lr=(1e-7, 1.0), min_lr=(0, 1.0), dropout=(0, 0.9),
                  batch_size=(1, 256), warmup=(1, 5000), eval_every=(10, 5000))
    sets = q.get("set") or {}
    if not isinstance(sets, dict):
        raise Oops("The settings didn't arrive in a form the classroom understands.")
    out = {}
    for k, v in sets.items():
        if k not in limits:
            raise Oops(f"{k} can't be changed here.")
        v = number(k, v, type(tb.RECIPE[k]))
        if not limits[k][0] <= v <= limits[k][1]:
            raise Oops(f"{k} has to be between {limits[k][0]} and {limits[k][1]}.")
        out[k] = v
    return q["size"], folder.name, out


def start(q):
    size, data, sets = check_settings(q)
    with lock:
        if running():
            raise Oops("A model is already training. Let it finish, or stop it first.")
        pid = safe(q.get("profile", "custom"))
        base = f"class-{pid}-{time.strftime('%Y%m%d-%H%M%S')}"
        run, n = base, 2
        while (tb.RUNS / run).exists() or (TRASH / run).exists():   # two starts in the same second get different names
            run, n = f"{base}-{n}", n + 1
        folder = tb.RUNS / run
        folder.mkdir(parents=True)
        (folder / "lesson.json").write_text(json.dumps(dict(
            profile=pid, name=str(q.get("name", "My own"))[:60], watch=str(q.get("watch", ""))[:400],
            size=size, data=data, set=sets, guess=str(q.get("guess", ""))[:60], started=time.time())), encoding="utf-8")
        cmd = [sys.executable, "-u", str(HERE / "tinybench.py"), "train", "--data", data, "--size", size,
               "--seeds", "1", "--tag", f"class-{pid}", "--run-name", run,
               "--device", "cuda" if torch.cuda.is_available() else "cpu"]
        if sets:
            cmd += ["--set"] + [f"{k}={v}" for k, v in sets.items()]
        out = open(folder / "console.txt", "w", encoding="utf-8")
        job["proc"] = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, cwd=HERE)
        job["run"] = run
    return dict(run=run)


def _stop_current():
    if running():
        job["proc"].terminate()
        job["proc"].wait(10)


def stop(q):
    """Stop the run the page names, and only that one, so an old tab can't stop a newer run (Iso #2)."""
    want = q.get("run")
    with lock:
        now = running()
        if not now or not isinstance(want, str) or want.lower() != now.lower():
            return dict(stopped=False, running=now)
        _stop_current()
    return dict(stopped=True)


def run_info(q):
    folder = run_folder(q.get("run"))
    recs, m = [], folder / "metrics.jsonl"
    if m.exists():
        for line in m.read_text(encoding="utf-8").splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass                                   # half-written last line; next poll gets it
    live = (running() or "").lower() == folder.name.lower()
    done = (folder / "summary.json").exists()
    out = dict(lesson=read(folder / "lesson.json"), live=live, records=recs,
               summary=read(folder / "summary.json") if done else None,
               manifest=read(folder / "manifest.json") if (folder / "manifest.json").exists() else None)
    if not live and not done:
        c = folder / "console.txt"
        out["console"] = c.read_text(encoding="utf-8", errors="replace")[-1500:] if c.exists() else ""
    return out


def model_for(q):
    folder = run_folder(q.get("run"))
    path = folder / ("best.pt" if q.get("which") == "best" else "final.pt")
    if not path.is_file() or path.is_symlink():
        raise Oops("That model didn't finish, so there's nobody to talk to yet.")
    key = ("model", str(path))
    with lock:
        if key not in cache:
            loaded = [k for k in cache if isinstance(k, tuple) and k[0] == "model"]
            for old in loaded[:max(0, len(loaded) - MAX_MODELS + 1)]:
                cache.pop(old)                          # keep memory bounded: let the oldest loaded models go
    m, ck = once(key, lambda: tb.load_ckpt(path, "cpu"))   # CPU: never fights a training run
    return m, tb.load_tok(data_folder(ck["data"]).name)


def talk(q):
    m, tok = model_for(q)
    t = min(1.5, max(0.1, number("temperature", q.get("temp", 0.8), float)))
    a, b = tb.write_text(m, tok, str(q.get("prompt", ""))[:400] or "Once", "cpu", seed=random.randrange(10**6), n=150, temp=t)
    return dict(prompt=a, text=b)


@torch.no_grad()
def guesses(q):
    """What the model thinks comes next: the only thing it ever really does."""
    m, tok = model_for(q)
    ids = ([0] + tok.encode(str(q.get("prompt", ""))[:400]).ids)[-m.c["block_size"]:]
    p = F.softmax(m(torch.tensor([ids]))[0, -1].float(), dim=-1)
    top = torch.topk(p, 8)
    return dict(top=[dict(text="(the end)" if i == 0 else tok.decode([i]), p=v, end=i == 0)
                     for v, i in zip(top.values.tolist(), top.indices.tolist())])


def save_profile(q):
    size, data, sets = check_settings(q)
    name = str(q.get("name", "")).strip()[:40]
    pid = "my-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if pid == "my-":
        raise Oops("Give the profile a name with at least one letter or number.")
    with lock:
        mine = [p for p in (read(MINE) if MINE.exists() else []) if p["id"] != pid]
        mine.append(dict(id=pid, name=name, kind="mine", data=data, size=size, set=sets,
                         blurb=str(q.get("blurb", ""))[:300] or "Saved by you.", watch=""))
        write_atomic(MINE, json.dumps(mine, indent=2))
    return dict(id=pid)


def names_from(q):
    names = q.get("runs") if q.get("runs") is not None else [q.get("run")]
    if not isinstance(names, list) or not names:
        raise Oops("No runs were named.")
    return list(dict.fromkeys(names))                  # the same run named twice counts once


def run_size(q):
    total = sum(f.stat().st_size for n in names_from(q) for f in run_folder(n).rglob("*") if f.is_file() and not f.is_symlink())
    return dict(bytes=total)


def drop_cached_models(folder):
    for k in [k for k in cache if isinstance(k, tuple) and k[0] == "model" and pathlib.Path(k[1]).parent == folder]:
        cache.pop(k)


def delete_runs(q):
    """Move runs into the classroom's trash folder. Each move is one rename on the same drive, so a run is
    either still in runs or whole in trash; nothing is ever half-deleted. Reports each run's outcome (Iso #1, #2)."""
    names = names_from(q)
    with lock:                                         # check and move under one lock, so nothing can start in between
        folders = [run_folder(n) for n in names]
        now = (running() or "").lower()
        if any(f.name.lower() == now for f in folders):
            raise Oops("That run is still training. Stop it first, then delete it.")
        TRASH.mkdir(exist_ok=True)
        moved, failed = [], []
        for f in folders:
            drop_cached_models(f)
            dest = TRASH / f.name
            if dest.exists():
                dest = TRASH / f"{f.name}-{time.strftime('%H%M%S')}"
            try:
                os.replace(f, dest)
                moved.append(f.name)
            except OSError as e:
                failed.append(dict(run=f.name, why=str(e)))
    return dict(moved=moved, failed=failed)


def trash_list(_):
    return dict(items=trash_items())


def restore_run(q):
    names = names_from(q)
    with lock:
        restored, failed = [], []
        for n in names:
            try:
                src = inside(TRASH, n, "lesson.json")
                dest = tb.RUNS / src.name
                if dest.exists():
                    raise Oops("a run with that name is already in Run history")
                os.replace(src, dest)
                restored.append(src.name)
            except (Oops, OSError) as e:
                failed.append(dict(run=n, why=str(e)))
    return dict(restored=restored, failed=failed)


def empty_trash(q):
    """The one action that deletes for good. The page asks first and sends confirm=true."""
    if q.get("confirm") is not True:
        raise Oops("Emptying the trash needs a yes first.")
    with lock:
        gone, failed = 0, []
        if TRASH.exists():
            for d in list(TRASH.iterdir()):
                try:
                    if d.is_symlink() or getattr(d, "is_junction", lambda: False)():
                        d.unlink()                     # a link: remove only the link, never what it points at
                    elif d.resolve().parent == TRASH.resolve():
                        shutil.rmtree(d) if d.is_dir() else d.unlink()
                    gone += 1
                except OSError as e:
                    failed.append(dict(run=d.name, why=str(e)))
    return dict(deleted=gone, failed=failed)


def open_folder(q):
    """Open one of the classroom's own places in File Explorer (2026-12-24). A web page isn't allowed to
    link straight to a folder on your computer, so the page asks the classroom to open it instead.
    Only these fixed places can be opened, never a path the page sends."""
    places = dict(base=ROOT, runs=tb.RUNS, data=tb.DATA, profiles=MINE.parent, profiles_file=MINE, trash=TRASH)
    what = q.get("which")
    if not isinstance(what, str) or what not in places:
        raise Oops("That isn't one of the classroom's folders.")
    p = places[what]
    if what == "profiles_file" and not p.exists():
        p = p.parent                                          # nothing saved yet: open the folder it will go in
    if what == "trash":
        p.mkdir(exist_ok=True)
    if not p.exists():
        raise Oops(f"That folder isn't there yet: {p}")
    if sys.platform == "win32":
        if p.is_file():
            subprocess.Popen(["explorer", f"/select,{p}"])   # opens the folder with the file picked out
        else:
            os.startfile(str(p))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p if p.is_dir() else p.parent)])
    return dict(opened=str(p))


def ping(_):
    """The page asks this every few seconds, so it can tell when the classroom has been closed."""
    return dict(ok=True, version=SERVER_VERSION)


def selftest_save(q):
    """Where the browser self-test leaves its report (tests/results/browser-latest.txt)."""
    write_atomic(ROOT / "tests" / "results" / "browser-latest.txt", str(q.get("text", ""))[:200_000])
    return dict(ok=True)


API = dict(ping=ping, open_folder=open_folder, run_size=run_size, delete_runs=delete_runs, trash_list=trash_list,
           restore_run=restore_run, empty_trash=empty_trash, selftest_save=selftest_save, state=state, peek=peek,
           tokenize=tokenize, start=start, stop=stop, run=run_info, talk=talk, guesses=guesses, save_profile=save_profile)
MAX_BODY = 100_000


class Handler(http.server.BaseHTTPRequestHandler):
    timeout = 30                                     # a request that stalls is dropped instead of holding a thread forever (Iso #15)

    def reply(self, code, body, kind="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")                          # never shown inside another site (Iso #5)
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def ours(self):          # refuse other websites trying to drive this page
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def same_site(self):
        """Requests must come from the classroom's own page (or from a program on this computer, which sends no Origin).
        Browsers say where a request came from; anything from another website is refused (Iso #5)."""
        origin = self.headers.get("Origin")
        if origin is not None and origin not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            return False
        return self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")

    def do_GET(self):
        path = self.path.split("?")[0]
        if self.ours() and path == "/classroom.css":   # the stylesheet, in its own file since 2026-12-24
            return self.reply(200, (HERE / "classroom.css").read_bytes(), "text/css; charset=utf-8")
        if self.ours() and path == "/selftest.js":   # the browser self-test, loaded only with ?selftest
            return self.reply(200, (ROOT / "tests" / "selftest.js").read_bytes(), "text/javascript; charset=utf-8")
        if self.ours() and path == "/before" and (HERE / "classroom.before.html").exists():   # only on the computer that keeps the old copy
            return self.reply(200, (HERE / "classroom.before.html").read_bytes(), "text/html; charset=utf-8")
        if self.ours() and path == "/":
            return self.reply(200, (HERE / "classroom.html").read_bytes(), "text/html; charset=utf-8")
        self.reply(404, b"{}")

    def do_POST(self):
        fn = API.get(self.path.removeprefix("/api/"))
        if not (self.ours() and fn and self.headers.get("Content-Type") == "application/json"):
            return self.reply(404, b"{}")
        if not self.same_site():
            return self.reply(403, json.dumps(dict(error="Only the classroom's own page can do that.")).encode("utf-8"))
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if n < 0:
            return self.reply(400, json.dumps(dict(error="That request was malformed.")).encode("utf-8"))
        if n > MAX_BODY:
            return self.reply(413, json.dumps(dict(error="That request was too big.")).encode("utf-8"))
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise Oops("That request was malformed.")
            code, out = 200, fn(body)
        except Oops as e:
            code, out = 400, dict(error=str(e))
        except ValueError:
            code, out = 400, dict(error="That request was malformed.")
        except Exception as e:
            code, out = 500, dict(error=f"Something broke in the classroom itself: {type(e).__name__}: {e}")
        self.reply(code, json.dumps(out).encode("utf-8"))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    tb.RUNS.mkdir(exist_ok=True)
    MINE.parent.mkdir(exist_ok=True)
    http.server.ThreadingHTTPServer.allow_reuse_address = False   # Windows would allow two at once
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print("The classroom is already open, so here it is.")
        webbrowser.open(f"http://127.0.0.1:{PORT}")
        sys.exit()
    print(f"Classroom is open: http://127.0.0.1:{PORT}   (Ctrl+C closes it)", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        with lock:
            _stop_current()
        print("\nThe classroom is closed. Its browser tab will say so within a few seconds.", flush=True)
