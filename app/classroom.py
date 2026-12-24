"""
classroom.py -- the teaching page that sits on top of tinybench.py.

    python classroom.py        then open http://127.0.0.1:8770

Only this computer can reach the page. It can do four things: show the frozen
datasets, start or stop ONE training run, read finished runs, and save profiles.
"""
import csv, http.server, json, pathlib, random, re, subprocess, sys, threading, time, webbrowser
import numpy as np
import torch
import torch.nn.functional as F
import tinybench as tb

HERE, ROOT, PORT = tb.HERE, tb.ROOT, 8770     # HERE = app/ (the code), ROOT = the top folder (your things)
SERVER_VERSION = 4   # the page checks this; bump it with NEEDS_SERVER in classroom.html when the page needs something new
MINE = ROOT / "profiles" / "my_profiles.json"   # your saved profiles, in a folder of their own (2026-12-24)
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
job = {"proc": None, "run": None}
lock = threading.Lock()
cache = {}


class Oops(Exception):
    """A problem worth explaining to the person."""


def safe(name):
    if not isinstance(name, str) or not SAFE.match(name) or ".." in name:
        raise Oops("That isn't a valid name.")
    return name


def once(key, make):
    if key not in cache:
        cache[key] = make()
    return cache[key]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def datasets():
    return {p.parent.name: read(p) for p in sorted(tb.DATA.glob("*/manifest.json"))}


def running():
    return job["run"] if job["proc"] and job["proc"].poll() is None else None


def profiles():
    return read(HERE / "profiles.json") + (read(MINE) if MINE.exists() else [])


def state(_):
    speed = {}
    if tb.RESULTS.exists():
        for r in csv.DictReader(open(tb.RESULTS, encoding="utf-8")):
            try:                              # seconds per snippet per step, from this run's own batch size (Iso #12)
                batch = json.loads(r.get("changed") or "{}").get("batch_size", tb.RECIPE["batch_size"])
                speed.setdefault(r["size"], []).append(float(r["train_seconds"]) / max(1, int(r["steps"])) / max(1, int(batch)))
            except (ValueError, TypeError):
                pass
    speed = {k: sorted(v[-5:])[len(v[-5:]) // 2] for k, v in speed.items()}   # middle of the last five, so one odd run can't skew it
    runs = []
    for p in sorted(tb.RUNS.glob("*/lesson.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        s = p.parent / "summary.json"
        runs.append(dict(run=p.parent.name, lesson=read(p), summary=read(s) if s.exists() else None))
    return dict(datasets=datasets(), profiles=profiles(), sizes=tb.PRESETS, recipe=tb.RECIPE,
                speed=speed, runs=runs, running=running(), gpu=torch.cuda.is_available(),
                server_version=SERVER_VERSION, base_dir=str(ROOT), save_dir=str(MINE.parent), runs_dir=str(tb.RUNS), data_dir=str(tb.DATA), can_recycle=recycle_bin())   # where everything is kept, shown in the sidebar


def peek(q):
    name = safe(q["data"])
    arr = once(("arr", name), lambda: np.load(tb.DATA / name / "train.npy"))
    ends = once(("ends", name), lambda: np.flatnonzero(arr == 0))
    i = random.randrange(len(ends) - 1)
    ids = arr[ends[i] + 1:ends[i + 1]].tolist()
    return dict(text=once(("tok", name), lambda: tb.load_tok(name)).decode(ids), tokens=len(ids))


def tokenize(q):
    name, text = safe(q["data"]), str(q["text"])[:600]
    tok = once(("tok", name), lambda: tb.load_tok(name))
    e = tok.encode(text)
    return dict(pieces=[dict(id=i, text=tok.decode([i])) for i in e.ids], chars=len(text))


def check_settings(q):
    if q.get("size") not in tb.PRESETS:
        raise Oops("Pick one of the listed sizes.")
    if safe(q.get("data")) not in datasets():
        raise Oops("That dataset hasn't been prepared.")
    limits = dict(steps=(10, 20000), lr=(1e-7, 1.0), min_lr=(0, 1.0), dropout=(0, 0.9),
                  batch_size=(1, 256), warmup=(1, 5000), eval_every=(10, 5000))
    out = {}
    for k, v in (q.get("set") or {}).items():
        if k not in limits:
            raise Oops(f"{k} can't be changed here.")
        v = type(tb.RECIPE[k])(v)
        if not limits[k][0] <= v <= limits[k][1]:
            raise Oops(f"{k} has to be between {limits[k][0]} and {limits[k][1]}.")
        out[k] = v
    return q["size"], q["data"], out


def start(q):
    size, data, sets = check_settings(q)
    with lock:
        if running():
            raise Oops("A model is already training. Let it finish, or stop it first.")
        pid = safe(q.get("profile", "custom"))
        run = f"class-{pid}-{time.strftime('%Y%m%d-%H%M%S')}"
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


def stop(_):
    if running():
        job["proc"].terminate()
        job["proc"].wait(10)
    return dict(ok=True)


def run_info(q):
    folder = tb.RUNS / safe(q["run"])
    if not (folder / "lesson.json").exists():
        raise Oops("That run isn't here.")
    recs, m = [], folder / "metrics.jsonl"
    if m.exists():
        for line in m.read_text(encoding="utf-8").splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass                                   # half-written last line; next poll gets it
    live = running() == q["run"]
    done = (folder / "summary.json").exists()
    out = dict(lesson=read(folder / "lesson.json"), live=live, records=recs,
               summary=read(folder / "summary.json") if done else None,
               manifest=read(folder / "manifest.json") if (folder / "manifest.json").exists() else None)
    if not live and not done:
        c = folder / "console.txt"
        out["console"] = c.read_text(encoding="utf-8", errors="replace")[-1500:] if c.exists() else ""
    return out


def model_for(q):
    path = tb.RUNS / safe(q["run"]) / ("best.pt" if q.get("which") == "best" else "final.pt")
    if not path.exists():
        raise Oops("That model didn't finish, so there's nobody to talk to yet.")
    m, ck = once(("model", str(path)), lambda: tb.load_ckpt(path, "cpu"))   # CPU: never fights a training run
    return m, tb.load_tok(ck["data"])


def talk(q):
    m, tok = model_for(q)
    t = min(1.5, max(0.1, float(q.get("temp", 0.8))))
    a, b = tb.write_text(m, tok, str(q["prompt"])[:400] or "Once", "cpu", seed=random.randrange(10**6), n=150, temp=t)
    return dict(prompt=a, text=b)


@torch.no_grad()
def guesses(q):
    """What the model thinks comes next: the only thing it ever really does."""
    m, tok = model_for(q)
    ids = ([0] + tok.encode(str(q["prompt"])[:400]).ids)[-m.c["block_size"]:]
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
        MINE.parent.mkdir(exist_ok=True)
        MINE.write_text(json.dumps(mine, indent=2), encoding="utf-8")
    return dict(id=pid)


def recycle_bin():
    """Windows only: True if the runs folder's drive has a Recycle Bin, so a delete can be undone."""
    if sys.platform != "win32":
        return False
    return (pathlib.Path(tb.RUNS.resolve().anchor) / "$Recycle.Bin").exists()


def to_recycle_bin(path):
    """Move one folder to the Windows Recycle Bin (the same as pressing Delete in File Explorer)."""
    import ctypes
    from ctypes import wintypes

    class OP(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                    ("pTo", ctypes.c_void_p), ("fFlags", ctypes.c_uint16), ("aborted", wintypes.BOOL),
                    ("maps", ctypes.c_void_p), ("title", ctypes.c_void_p)]
    buf = ctypes.create_unicode_buffer(str(path) + "\0")          # the list of paths must end in two nulls
    op = OP(wFunc=3, pFrom=ctypes.addressof(buf), fFlags=0x40 | 0x10 | 0x04 | 0x400)   # delete; allow undo; no prompts
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.aborted or path.exists():
        raise Oops("Windows wouldn't move that folder to the Recycle Bin. Nothing was deleted.")


def run_folder(name):
    """A run's folder, checked: a plain name, really inside the runs folder, with a lesson in it."""
    folder = (tb.RUNS / safe(name)).resolve()
    if folder.parent != tb.RUNS.resolve() or not (folder / "lesson.json").exists():
        raise Oops("That run isn't here.")
    return folder


def run_size(q):
    names = q.get("runs") or [q.get("run")]
    total = sum(f.stat().st_size for n in names for f in run_folder(n).rglob("*") if f.is_file())
    return dict(bytes=total, runs=len(names))


def delete_runs(q):
    """Move one or more runs to the Recycle Bin. Refuses a run that is training, and refuses outright
    where there's no Recycle Bin, because there the delete couldn't be undone."""
    if not recycle_bin():
        raise Oops("This computer can't move runs to a Recycle Bin, so deleting here would be permanent. "
                   "If you're sure, delete the folder yourself from the runs folder.")
    names = q.get("runs") or [q.get("run")]
    folders = [run_folder(n) for n in names]                      # check every name before touching any
    if running() in names:
        raise Oops("That run is still training. Stop it first, then delete it.")
    with lock:
        for f in folders:
            for k in [k for k in cache if isinstance(k, tuple) and k[0] == "model" and str(f) in str(k[1])]:
                cache.pop(k)                                      # forget any model we loaded from it
            to_recycle_bin(f)
    return dict(deleted=len(folders))


def open_folder(q):
    """Open one of the classroom's own places in File Explorer (2026-12-24). A web page isn't allowed to
    link straight to a folder on your computer, so the page asks the classroom to open it instead.
    Only these fixed places can be opened, never a path the page sends."""
    places = dict(base=ROOT, runs=tb.RUNS, data=tb.DATA, profiles=MINE.parent, profiles_file=MINE)
    what = q.get("which")
    if what not in places:
        raise Oops("That isn't one of the classroom's folders.")
    p = places[what]
    if what == "profiles_file" and not p.exists():
        p = p.parent                                          # nothing saved yet: open the folder it will go in
    if not p.exists():
        raise Oops(f"That folder isn't there yet: {p}")
    if sys.platform == "win32":
        if p.is_file():
            subprocess.Popen(["explorer", f"/select,{p}"])   # opens the folder with the file picked out
        else:
            import os
            os.startfile(str(p))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p if p.is_dir() else p.parent)])
    return dict(opened=str(p))


def ping(_):
    """The page asks this every few seconds, so it can tell when the classroom has been closed."""
    return dict(ok=True, version=SERVER_VERSION)


def selftest_save(q):
    """Where the browser self-test leaves its report (tests/results/browser-latest.txt)."""
    out = ROOT / "tests" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "browser-latest.txt").write_text(str(q.get("text", ""))[:200_000], encoding="utf-8")
    return dict(ok=True)


API = dict(ping=ping, open_folder=open_folder, run_size=run_size, delete_runs=delete_runs, selftest_save=selftest_save, state=state, peek=peek, tokenize=tokenize, start=start, stop=stop, run=run_info,
           talk=talk, guesses=guesses, save_profile=save_profile)


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def ours(self):          # refuse other websites trying to drive this page
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if self.ours() and self.path.split("?")[0] == "/classroom.css":   # the stylesheet, in its own file since 2026-12-24
            return self.reply(200, (HERE / "classroom.css").read_bytes(), "text/css; charset=utf-8")
        if self.ours() and self.path.split("?")[0] == "/selftest.js":   # the browser self-test, loaded only with ?selftest
            return self.reply(200, (ROOT / "tests" / "selftest.js").read_bytes(), "text/javascript; charset=utf-8")
        if self.ours() and self.path.split("?")[0] == "/before" and (HERE / "classroom.before.html").exists():   # only on the computer that keeps the old copy   # how the classroom looked before the 2026-12-23 design session
            return self.reply(200, (HERE / "classroom.before.html").read_bytes(), "text/html; charset=utf-8")
        if self.ours() and self.path.split("?")[0] == "/":
            return self.reply(200, (HERE / "classroom.html").read_bytes(), "text/html; charset=utf-8")
        self.reply(404, b"{}")

    def do_POST(self):
        fn = API.get(self.path.removeprefix("/api/"))
        if not (self.ours() and fn and self.headers.get("Content-Type") == "application/json"):
            return self.reply(404, b"{}")
        try:
            n = min(int(self.headers.get("Content-Length", 0)), 100_000)
            code, out = 200, fn(json.loads(self.rfile.read(n) or b"{}"))
        except Oops as e:
            code, out = 400, dict(error=str(e))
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
        stop({})
        print("\nThe classroom is closed. Its browser tab will say so within a few seconds.", flush=True)
