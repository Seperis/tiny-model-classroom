"""
classroom.py -- the teaching page that sits on top of tinybench.py.

    python classroom.py        then open http://127.0.0.1:8770

Only this computer can reach the page. It can show the frozen datasets, start or stop ONE training
run, read finished runs, talk to a finished model, save profiles, and move runs to and from the
classroom's own trash folder. Each lesson keeps its status (Jenn's table: Started, In Progress, In Training,
Wrapping Up, Complete, Canceled, Paused, Not Complete) in its own folder, and the classroom refuses any change the
table doesn't allow (tests/STATUS_MATRIX.md).

Safety rules (Iso's review, 2026-12-24):
- Every name the page sends is checked the same way, and every run or dataset folder must really be
  inside its own folder (no links pointing elsewhere, no other spellings of the same name).
- The classroom's own folders (runs, data, trash, profiles) must be real folders, not links, and every file
  it reads from a run or dataset must be a real file in that folder (Iso's verification, V1 and V2).
- Empty trash deletes only things that are recognizably runs; anything else in trash/ is left alone.
- Deleting never destroys anything: it moves the run into trash/, in one step, and Restore moves it back.
  Only "Empty trash" deletes for good, and the page asks first.
- The page can't be shown inside another website, and requests from other websites are refused.
"""
import csv, http.server, json, math, os, pathlib, random, re, shutil, stat, subprocess, sys, threading, time, webbrowser
import numpy as np
import torch
import torch.nn.functional as F
import tinybench as tb

HERE, ROOT, PORT = tb.HERE, tb.ROOT, 8770     # HERE = app/ (the code), ROOT = the top folder (your things)
SERVER_VERSION = 19  # 19: the Watch First tidy-up only trashes runs with a readable, finished status (ISO-020-05). 18: Iso's report on c5e61bf: no test-route run during a lesson's training or lock, and a damaged old Watch First record can't break Continue (2026-12-27). 17: Start clean is refused at the lock, so only Continue ends a lesson whose model has finished (Iso's review, Jenn 2026-12-27 12:47). 16: only the newest finished Watch First run is kept; older ones go to the trash (Jenn, 2026-12-27 11:06). 15: In Progress starts with Continue on See like a model, so the statuses follow the stages (Jenn, 2026-12-27 10:40). 14: the lesson ends at What happened? (In Training -> Complete with Continue); Wrapping Up and Not Complete are gone, and lessons saved in them read as Complete (Jenn, 2026-12-27, note 61). 13: Watch First (was Just Watch); lessons can have limits ("limits" in profiles.json), and "auto" lessons are the ones Watch First and Model Workshop may use (Hatchling, Jenn, 2026-12-27). 12: Model Workshop runs are named "Model Workshop: ..." (was Quick Start; Jenn, 2026-12-27). 11: Just Watch (every page) and Quick Start as named modes. 10: Start clean for a trained lesson (Welcome Back). 9: Just Watch (no guess) and Start clean (2026-12-25). 8: Continue is checked, saved places follow the status (Iso round 3). The page checks this; bump it with NEEDS_SERVER in classroom.html when the page needs something new
MINE = ROOT / "profiles" / "my_profiles.json"   # your saved profiles, in a folder of their own (2026-12-24)
TRASH = ROOT / "trash"                          # deleted runs wait here until "Empty trash" (Iso #1)
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,120}")
# Names Windows reserves for devices: a folder called CON or nul.txt can't be made or reached normally (Iso #3)
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
MAX_MODELS = 3                                  # finished models kept loaded for Talk to it; older ones are let go (Iso #15)
job = {"proc": None, "run": None}
lock = threading.Lock()
model_lock = threading.Lock()                   # one model is loaded or used at a time, so the limit below is real (Iso V7)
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


def is_link(p):
    """A symbolic link, a Windows junction, or any other reparse point: something that leads elsewhere."""
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return (stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
            or bool(getattr(pathlib.Path(p), "is_junction", lambda: False)()))


def remove_link(p):
    """Remove a link itself, never what it points at. On Windows a link to a folder is removed with rmdir."""
    if sys.platform == "win32" and os.path.isdir(p):
        os.rmdir(p)
    else:
        os.unlink(p)


def home(base):
    """One of the classroom's own folders, checked (Iso V1): if it exists, it must be a real folder sitting
    where it says it is, not a link or junction leading somewhere else. The classroom's top folder may live
    anywhere; only the folders inside it are checked. Returns the folder's real path."""
    if not os.path.lexists(base):
        return base
    if is_link(base) or not base.is_dir() or base.resolve() != base.parent.resolve() / base.name:
        raise Oops(f"The classroom's {base.name} folder is a link to somewhere else, so the classroom won't use it. "
                   f"Make {base} an ordinary folder again.")
    return base.resolve()


def leaf(folder, name, required=False):
    """A file inside an already-checked folder, checked the same way (Iso V2): a real file, not a link, really
    in that folder. Missing: None, or "That isn't here." if it's required."""
    p = folder / name
    if not os.path.lexists(p):
        if required:
            raise Oops("That isn't here.")
        return None
    if is_link(p) or not p.is_file() or p.resolve().parent != folder:
        raise Oops(f"{name} in {folder.name} leads outside the classroom, so it wasn't opened.")
    return p


def size_of(folder):
    """Bytes in a folder, counting only real files and never walking into a link."""
    total = 0
    for top, dirs, files in os.walk(folder, followlinks=False):
        dirs[:] = [d for d in dirs if not is_link(os.path.join(top, d))]
        total += sum(os.lstat(os.path.join(top, f)).st_size for f in files if not is_link(os.path.join(top, f)))
    return total


def inside(base, name, must):
    """The folder `name` inside `base`, checked: `base` is a real folder (home), the name is safe, the folder
    is no link or junction, it's really in `base`, it's spelled exactly as on disk (no other capitals), and
    the file `must` is a real file in it."""
    root = home(base)
    folder = root / safe(name)
    if is_link(folder):
        raise Oops("That isn't here.")
    try:
        real = folder.resolve(strict=True)
    except OSError:
        raise Oops("That isn't here.")
    if real.parent != root or real.name != name or not real.is_dir():
        raise Oops("That isn't here.")
    leaf(real, must, required=True)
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


def read_in(folder, name, default=None):
    """Read a JSON file from a checked folder, checking the file too (Iso V2)."""
    p = leaf(folder, name)
    return read(p) if p else default


def write_atomic(path, text):
    """Write a whole file at once: readers see the old version or the new one, never half of one (Iso #15).
    The engine's helper does it, with a fresh temporary name for every write, so a planted link can't redirect it (Iso R2-2)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    tb.atomic_write(path, lambda f: f.write(data))


def datasets():
    out = {}
    for p in sorted(home(tb.DATA).glob("*/manifest.json")):
        try:
            folder = data_folder(p.parent.name)
            out[folder.name] = read_in(folder, "manifest.json")
        except (Oops, ValueError, OSError):
            pass                                     # something odd in the data folder: leave it out rather than trust it
    return out


def running():
    return job["run"] if job["proc"] and job["proc"].poll() is None else None


def profiles():
    return read(HERE / "profiles.json") + read_in(home(MINE.parent), MINE.name, [])


def trash_items():
    out = []
    root = home(TRASH)
    if root.exists():
        for d in sorted(root.iterdir(), key=lambda p: os.lstat(p).st_mtime, reverse=True):
            try:
                real = inside(TRASH, d.name, "lesson.json")
                out.append(dict(run=real.name, lesson=read_in(real, "lesson.json"), trashed=os.lstat(d).st_mtime, bytes=size_of(real)))
            except (Oops, ValueError, OSError):
                pass
    return out

# ---- Lessons and their statuses (2026-12-24, Jenn's status table; tests/STATUS_MATRIX.md has every rule) ----
# A lesson is a folder in runs/ from the moment it's picked: lesson.json holds its choices, status.json its status.
# Training writes into the same folder, so trash, restore and empty work on lessons exactly as on runs.
STARTED, IN_PROGRESS, IN_TRAINING = "Started", "In Progress", "In Training"
COMPLETE, CANCELED, PAUSED = "Complete", "Canceled", "Paused"
FINISHED = {COMPLETE, CANCELED}
# The lesson ends at What happened? (Jenn, 2026-12-27, note 61): Continue on Watch it learn, once the model has finished,
# makes it Complete. Wrapping Up and Not Complete are gone; a lesson saved in one of them reads as Complete (status_of).
OLD_STATUSES = {"Wrapping Up", "Not Complete"}
# What the page may change by itself (lesson_save). Starting training, picking a new lesson and Stop have calls of their own.
PAGE_CHANGES = {STARTED: {IN_PROGRESS, PAUSED}, IN_PROGRESS: {PAUSED, CANCELED}, PAUSED: set(),   # Paused: only what it was paused from
                IN_TRAINING: {COMPLETE}}
STATUSES = set(PAGE_CHANGES) | FINISHED
CHOICES_OPEN = {STARTED, IN_PROGRESS}                 # the Point of No Return: no choice changes from In Training on
AUTO_MODES = {"watch": "Watch First", "quick": "Model Workshop"}   # lessons that make every choice for you (2026-12-25)
NEW_LESSON_CANCELS = {STARTED, IN_PROGRESS, PAUSED}   # picking a lesson cancels these (after the page asks); nothing else
FIRST_PAGE, WATCH_PAGE, LAST_PAGE = 2, 10, 10         # Meet the data, Watch it learn, the last page a lesson saves (Watch it learn since note 61): the page's own numbering
SEE_PAGE, SIZE_PAGE, GUESS_PAGE = 4, 5, 9              # See like a model, Choose a size, Make a guess. Started = stage 1, In Progress = stages 2-3 (Jenn, 10:40)
# Where you come back to (Jenn, 2026-12-24 17:39): the last page in the workflow you reached, not the page you happened
# to be reading. Each status has its own stretch of pages. The saved place never goes past its status's stretch, and
# going back to reread a page never moves it back (Iso R3-1; STATUS_MATRIX E1). Paused keeps what it was paused from.
REACH = {STARTED: (FIRST_PAGE, SEE_PAGE), IN_PROGRESS: (SIZE_PAGE, GUESS_PAGE), IN_TRAINING: (WATCH_PAGE, WATCH_PAGE)}
# Changes only Continue makes, and the page you must have reached before it counts (Iso R3-1: arriving at a page,
# from the sidebar or anywhere else, isn't proof that Continue was pressed). STATUS_MATRIX A2, A12.
BY_CONTINUE = {(STARTED, IN_PROGRESS): SEE_PAGE, (IN_TRAINING, COMPLETE): WATCH_PAGE}


def reach(st):
    """The last page reached, kept inside the stretch its status allows (a lesson saved before this rule may say less)."""
    span = REACH.get(st.get("paused_from") if st.get("status") == PAUSED else st.get("status"))
    pg = st.get("page")
    if span is None:
        return pg
    if isinstance(pg, bool) or not isinstance(pg, int):
        pg = span[0]
    return min(max(pg, span[0]), span[1])


def status_of(folder):
    """A lesson's status record. A run from before statuses (no status.json) counts as Complete if it finished,
    In Training if it's the one training now, and Canceled otherwise; those are marked old and are never the current lesson."""
    st = read_in(folder, "status.json")
    if isinstance(st, dict) and st.get("status") in OLD_STATUSES:   # saved before note 61: its model had finished, so Complete
        return dict(st, status=COMPLETE if leaf(folder, "summary.json") else CANCELED, was=st["status"])
    if isinstance(st, dict) and st.get("status") in STATUSES:
        return st
    if leaf(folder, "summary.json"):
        return dict(status=COMPLETE, old=True)
    if (running() or "").lower() == folder.name.lower():
        return dict(status=IN_TRAINING, old=True)
    return dict(status=CANCELED, reason=None, old=True)


def write_status(folder, st):
    st = {k: v for k, v in st.items() if k != "old"}
    st["updated"] = time.time()
    write_atomic(folder / "status.json", json.dumps(st, indent=2))
    return st


def public(st):
    return dict({k: st.get(k) for k in ("status", "reason", "paused_from", "old")}, page=reach(st))


def _settle(folder, st):
    """In Training, but the training program is gone and left no finished model: the lesson is Canceled, with why.
    The caller holds lock, so Stop (which writes its own reason under the same lock) can't be mistaken for a breakdown."""
    if st.get("status") != IN_TRAINING or st.get("old"):
        return st
    if (running() or "").lower() == folder.name.lower() or leaf(folder, "summary.json"):
        return st
    why = "broke_down" if (job["run"] or "").lower() == folder.name.lower() else "closed"   # not ours: the classroom was closed
    return write_status(folder, dict(st, status=CANCELED, reason=why))


def _current():
    """The current lesson: the one lesson whose status isn't Complete or Canceled. (folder, status) or (None, None).
    If there are ever two (only by moving folders by hand), the newest wins and the others are canceled. Caller holds lock.
    The classroom itself never leaves two behind: picking a lesson prepares the new one before it ends the old (Iso R3-3)."""
    found = []
    for p in home(tb.RUNS).glob("*/status.json"):
        try:
            f = run_folder(p.parent.name)
            st = _settle(f, status_of(f))
        except (Oops, ValueError, OSError):
            continue
        if not st.get("old") and st["status"] not in FINISHED:
            found.append((st.get("created", 0), f, st))
    found.sort(key=lambda x: x[0], reverse=True)
    for _, f, st in found[1:]:
        write_status(f, dict(st, status=CANCELED, reason="new_lesson"))
    return (found[0][1], found[0][2]) if found else (None, None)


def lesson_view(folder, st):
    return dict(id=folder.name, lesson=read_in(folder, "lesson.json"), created=st.get("created"),
                summary=leaf(folder, "summary.json") is not None, trained=leaf(folder, "metrics.jsonl") is not None, **public(st))


def profile_by_id(pid):
    for p in profiles():
        if isinstance(p, dict) and p.get("id") == pid:
            return p
    raise Oops("That lesson isn't on the lesson page.")


def from_profile(p):
    return dict(profile=safe(p["id"]), name=str(p.get("name", ""))[:60], watch=str(p.get("watch", ""))[:400],
                kind=p.get("kind"), locked=bool(p.get("locked")), limits=limits_of(p))


def limits_of(p):
    """A lesson's limits (Hatchling, Jenn, 2026-12-27): the sizes it may use and a range for some settings, from profiles.json.
    None means no limits. Anything malformed is refused, so a bad file can't quietly lift them."""
    m = p.get("limits")
    if m is None:
        return None
    if not isinstance(m, dict):
        raise Oops("A lesson's limits aren't in a form the classroom understands.")
    out = {}
    for k, v in m.items():
        if k == "sizes":
            if not (isinstance(v, list) and v and all(isinstance(s, str) for s in v)):
                raise Oops("A lesson's sizes have to be a list of sizes.")
            out[k] = list(v)
        elif k in tb.RECIPE and isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
            out[k] = [v[0], v[1]]
        else:
            raise Oops(f"A lesson's limit for {k} isn't in a form the classroom understands.")
    return out


def check_limits(L, size, sets):
    """Every choice has to fit the lesson's limits, at Save and at Start (the page keeps the same ones off)."""
    m = L.get("limits")
    if not m:
        return
    name = L.get("name", "This lesson")
    if "sizes" in m and size not in m["sizes"]:
        raise Oops(f"{name} keeps to its smallest sizes.")
    for k, (lo, hi) in ((k, v) for k, v in m.items() if k != "sizes"):
        v = sets.get(k, tb.RECIPE[k])
        if not lo <= v <= hi:
            raise Oops(f"{name} keeps {k} between {lo} and {hi}.")


def _choices(L, c):
    """New choices for a lesson, checked: settings as strictly as at Start, the dataset fixed by the lesson,
    a locked lesson (First Look) keeps its size and settings, and a training profile you saved, for the same
    dataset, can take an unlocked lesson over (Save training profile on Review your choices)."""
    if not isinstance(c, dict):
        raise Oops("The choices didn't arrive in a form the classroom understands.")
    locked = bool(L.get("locked"))          # decided from the lesson as it is, before anything can replace it (Iso R3-2)
    limits = L.get("limits")                # the same for limits: a saved profile can't lift them (2026-12-27)
    if c.get("profile") is not None and c["profile"] != L.get("profile"):
        if locked:
            raise Oops(f"{L.get('name', 'This lesson')} keeps its settings fixed.")
        p = profile_by_id(c["profile"])
        if p.get("kind") != "mine" or p.get("data") != L.get("data"):
            raise Oops("A lesson can only switch to a training profile you saved from it.")
        L = dict(L, **from_profile(p))
        L["limits"] = limits            # the lesson's own limits, not the saved profile's
    size, data, sets = check_settings(dict(size=c.get("size"), data=c.get("data"), set=c.get("set")))
    if data != L.get("data"):
        raise Oops("A lesson's dataset can't change.")
    if locked and (size != L.get("size") or sets != (L.get("set") or {})):
        raise Oops(f"{L.get('name', 'This lesson')} keeps its settings fixed.")
    check_limits(dict(L, limits=limits), size, sets)
    guess = c.get("guess", L.get("guess", ""))
    if guess is None:
        guess = ""
    if not isinstance(guess, str):
        raise Oops("That guess didn't arrive in a form the classroom understands.")
    return dict(L, size=size, data=data, set=sets, guess=guess[:60])


def _new_folder(pid):
    base = f"class-{pid}-{time.strftime('%Y%m%d-%H%M%S')}"
    run, n = base, 2
    runs_root, trash_root = home(tb.RUNS), home(TRASH)
    while os.path.lexists(runs_root / run) or os.path.lexists(trash_root / run):   # two in the same second get different names
        run, n = f"{base}-{n}", n + 1
    folder = runs_root / run
    folder.mkdir(parents=True)
    return folder


def lesson_new(q):
    """Pick a lesson: a new lesson, Started, on Meet the data. If a lesson is going, the page asks first and names it in
    `cancel`. Started, In Progress and Paused are canceled; from In Training until Complete nothing new can start.
    Order matters (Iso R3-3): everything about the new lesson is checked and its folder made BEFORE the old lesson
    is canceled, so a broken saved profile or a failed write never costs you the lesson you had."""
    p = profile_by_id(q.get("profile"))
    L = from_profile(p)
    mode = q.get("mode")                               # 2026-12-25. watch: Watch First (was Just Watch), every page with every choice made for you.
    if mode is not None:                               # quick: Model Workshop (was Quick Start), one click straight to training. Neither asks for a guess.
        if not isinstance(mode, str) or mode not in AUTO_MODES:   # a list or a dict would otherwise crash the lookup
            raise Oops("That mode isn't one the classroom knows.")
        if not (L["locked"] or p.get("auto") is True):   # Hatchling is unlocked, but marked "auto" (2026-12-27)
            raise Oops(f"{AUTO_MODES[mode]} only works with a lesson whose settings are fixed.")
        L["auto"], L["locked"], L["limits"] = mode, True, None   # the classroom's choices, fixed: nothing to limit
        L["name"] = (f"{AUTO_MODES[mode]}: " + L["name"])[:60]   # Jenn: Run history says how the run was made, e.g. "Watch First: Hatchling"
    if q.get("test") is True:                          # made by the browser self-test: named like the test suite's runs
        L["name"] = ("TEST: " + L["name"])[:60]
    size, data, sets = check_settings(dict(size=p.get("size"), data=p.get("data"), set=p.get("set")))   # a saved profile is a file anyone can edit
    with lock:
        f, st = _current()
        if f is not None:
            if st["status"] not in NEW_LESSON_CANCELS:
                raise Oops("Your lesson isn't finished yet, so another one can't start.")
            if q.get("cancel") != f.name:
                raise Oops("Another lesson is already going. Refresh the page to see it.")
        folder, now = _new_folder(L["profile"]), time.time()
        try:
            write_atomic(folder / "lesson.json", json.dumps(dict(L, size=size, data=data, set=sets, guess="", created=now)))
            if f is not None:                          # the new lesson is ready: now the old one ends
                write_status(f, dict(st, status=CANCELED, reason="new_lesson"))
            try:
                new = write_status(folder, dict(status=STARTED, page=FIRST_PAGE, created=now))
            except OSError:
                if f is not None:
                    write_status(f, st)                # put the old lesson back exactly as it was
                raise
        except OSError:
            shutil.rmtree(folder, ignore_errors=True)  # the new lesson never started: leave no half of it behind
            raise
    return dict(lesson=lesson_view(folder, new))


def _mine(q):
    """The current lesson, which must be the one the page names (an old tab can't change a newer lesson). Caller holds lock."""
    f, st = _current()
    if f is None or q.get("lesson") != f.name:
        raise Oops("That lesson isn't your current lesson any more. Refresh the page to catch up.")
    return f, st


def lesson_start_clean(q):
    """Start clean (Jenn, 2026-12-25), from the Welcome Back page: the classroom reopens with a lesson left unfinished, and
    the learner ends it instead of continuing. Only before training (Started, In Progress, Paused). Never while a model is
    training (that's Stop), and never once it has finished: that's the lock, and only Continue ends it (note 61; refused on the
    server too since Iso's review, Jenn 2026-12-27 12:47). The lesson is Canceled and kept in Run history."""
    with lock:
        f, st = _mine(q)
        if (running() or "").lower() == f.name.lower():
            raise Oops("Its model is still training. Stop it on Watch it learn first.")
        if st["status"] == IN_TRAINING and leaf(f, "summary.json") is not None:
            raise Oops("Its model has finished training. Press Continue on Watch it learn first.")
        if st["status"] not in NEW_LESSON_CANCELS:
            raise Oops("That lesson can't be started clean.")
        st = write_status(f, dict(st, status=CANCELED, reason="start_clean"))
    return dict(lesson=lesson_view(f, st))


def lesson_save(q):
    """The page tells the classroom what changed: a new status (`to`), the page you've reached (`page`), new `choices`,
    and `action: "continue"` when the change comes from a Continue button. Every status change is checked against
    Jenn's table, the changes only Continue makes need Continue and the page before it (BY_CONTINUE), and the
    saved place is checked against the status (REACH). Anything else is refused before anything is written."""
    with lock:
        f, st = _mine(q)
        status, L = st["status"], read_in(f, "lesson.json")
        action = q.get("action")
        if action not in (None, "continue"):
            raise Oops("That request was malformed.")
        if "choices" in q:
            if status not in CHOICES_OPEN:
                raise Oops("Your choices can't change once training has started.")
            L = _choices(L, q["choices"])
        to = q.get("to")
        if to is not None and to != status:
            allowed = PAGE_CHANGES.get(status, set()) | ({st.get("paused_from")} if status == PAUSED else set())
            if to not in allowed:
                raise Oops(f"A lesson can't go from {status} to {to}.")
            need = BY_CONTINUE.get((status, to))
            if need is not None and (action != "continue" or reach(st) < need):
                raise Oops("That only happens with Continue, from the page before it. Refresh the page to catch up.")
            if to == COMPLETE and not leaf(f, "summary.json"):
                raise Oops("The model hasn't finished training yet.")
            st = dict(st, status=to)
            if to == PAUSED:
                st["paused_from"] = status
            elif status == PAUSED:
                st.pop("paused_from", None)
            if to == CANCELED:
                st["reason"] = "start_over"            # the only cancel the page sends itself: Start over
        if "page" in q:
            pg = q["page"]
            if isinstance(pg, bool) or not isinstance(pg, int) or not FIRST_PAGE <= pg <= LAST_PAGE:
                raise Oops("That isn't one of the lesson's pages.")
            if st["status"] == PAUSED:                 # a paused lesson keeps its place until you go back to it (Iso R3-1)
                raise Oops("That lesson is paused. Refresh the page to catch up.")
            span = REACH.get(st["status"])
            if span is not None:
                if pg > span[1]:                       # past where this status can be: a stale tab or a skipped Continue (B1, B18)
                    raise Oops("That page isn't open yet. Refresh the page to catch up.")
                st["page"] = max(reach(st), pg)        # rereading an earlier page never moves your place back
        elif st["status"] in REACH:
            st["page"] = reach(st)                     # a new status starts at the first page of its own stretch
        if "choices" in q:
            write_atomic(f / "lesson.json", json.dumps(L))
        st = write_status(f, st)
        tidied = []
        if st["status"] == COMPLETE and status != COMPLETE and (L or {}).get("auto") == "watch":
            try:
                tidied = _keep_newest_watch_first(f)
            except (Oops, OSError, ValueError):        # tidying never stops a lesson from finishing (ISO-020-04)
                pass
    return dict(lesson=lesson_view(f, st), tidied=tidied)


def _train(folder, pid, size, data, sets):
    cmd = [sys.executable, "-u", str(HERE / "tinybench.py"), "train", "--data", data, "--size", size,
           "--seeds", "1", "--tag", f"class-{pid}", "--run-name", folder.name,
           "--device", "cuda" if torch.cuda.is_available() else "cpu"]
    if sets:
        cmd += ["--set"] + [f"{k}={v}" for k, v in sets.items()]
    out = open(folder / "console.txt", "w", encoding="utf-8")
    job["proc"] = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, cwd=HERE)
    job["run"] = folder.name


def start_lesson(q):
    """Start training (Make a guess → Start training): In Progress becomes In Training, in the lesson's own folder,
    with the choices sent along so nothing saved a moment earlier can be lost."""
    with lock:
        f, st = _mine(q)
        if st["status"] != IN_PROGRESS or reach(st) < GUESS_PAGE:
            raise Oops("Training starts from Make a guess, once your choices are made.")
        if running():
            raise Oops("A model is already training. Let it finish, or stop it first.")
        L = _choices(read_in(f, "lesson.json"), q)
        if not L.get("guess") and not L.get("auto"):  # Watch First and Model Workshop make no decisions, the guess included
            raise Oops("Pick a guess first.")
        L["started"] = time.time()
        write_atomic(f / "lesson.json", json.dumps(L))
        _train(f, L["profile"], L["size"], L["data"], L["set"])
        try:
            st = write_status(f, dict(st, status=IN_TRAINING, page=WATCH_PAGE))
        except OSError:                                # a run that its lesson doesn't know about is worse than no run (Iso R3-3)
            _stop_current()
            job.update(proc=None, run=None)
            raise
    return dict(run=f.name, lesson=lesson_view(f, st))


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
    runs, problems, current = [], [], None
    try:
        with lock:
            f, st = _current()                # this also settles a lesson whose training broke off or was closed
            current = lesson_view(f, st) if f else None
        for p in home(tb.RUNS).glob("*/lesson.json"):
            try:
                folder = run_folder(p.parent.name)
                lesson = read_in(folder, "lesson.json")
                when = os.lstat(p).st_mtime
                if isinstance(lesson, dict):    # when it was picked (or trained, for older runs): saving choices never reorders it
                    w = lesson.get("created") or lesson.get("started")
                    when = float(w) if isinstance(w, (int, float)) and not isinstance(w, bool) and math.isfinite(w) else when
                runs.append(dict(run=folder.name, lesson=lesson, summary=read_in(folder, "summary.json"), when=when,
                                 status=public(status_of(folder)), trained=leaf(folder, "metrics.jsonl") is not None))
            except (Oops, ValueError, OSError):
                continue                      # a link, an oddly named folder or a damaged file: not listed
        runs.sort(key=lambda r: r["when"], reverse=True)
    except Oops as e:
        problems.append(str(e))
    try:
        trash = len(trash_items())
    except Oops as e:
        trash = 0; problems.append(str(e))
    try:
        data = datasets()
    except Oops as e:
        data = {}; problems.append(str(e))
    try:
        profs = profiles()
    except Oops as e:
        profs = read(HERE / "profiles.json"); problems.append(str(e))
    return dict(datasets=data, profiles=profs, sizes=tb.PRESETS, recipe=tb.RECIPE, problems=problems,
                speed=speed, runs=runs, lesson=current, running=running(), gpu=torch.cuda.is_available(), trash=trash,
                server_version=SERVER_VERSION, base_dir=str(ROOT), save_dir=str(MINE.parent), runs_dir=str(tb.RUNS),
                data_dir=str(tb.DATA), trash_dir=str(TRASH))   # where everything is kept, shown in the sidebar


def peek(q):
    folder = data_folder(q.get("data"))
    arr = once(("arr", folder.name), lambda: np.load(leaf(folder, "train.npy", True), allow_pickle=False))
    ends = once(("ends", folder.name), lambda: np.flatnonzero(arr == 0))
    i = random.randrange(len(ends) - 1)
    ids = arr[ends[i] + 1:ends[i + 1]].tolist()
    return dict(text=tokenizer(folder).decode(ids), tokens=len(ids))


def tokenizer(folder):
    """A dataset's tokenizer, only from a real file in its own folder (Iso R2-1: it used to follow a link)."""
    return once(("tok", folder.name), lambda: (leaf(folder, "tokenizer.json", True), tb.load_tok(folder.name))[1])


def tokenize(q):
    folder, text = data_folder(q.get("data")), str(q.get("text", ""))[:600]
    tok = tokenizer(folder)
    e = tok.encode(text)
    return dict(pieces=[dict(id=i, text=tok.decode([i])) for i in e.ids], chars=len(text))


def number(k, v, kind):
    """One setting from the page, strictly: a real finite number, and a whole number where one is needed.
    10.9 steps is refused, not quietly turned into 10 (Iso #15)."""
    try:
        finite = not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
    except OverflowError:                              # a whole number too big to be a float (Iso V7)
        finite = False
    if not finite:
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
    sets = q.get("set")
    if sets is None:                                   # nothing changed: the lesson's own settings
        sets = {}
    if not isinstance(sets, dict):                     # "", 0, false and [] are refused, not read as "nothing" (Iso V7)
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
    if q.get("lesson") is not None:                   # the classroom page always names its lesson (2026-12-24)
        return start_lesson(q)
    size, data, sets = check_settings(q)              # no lesson: the test suite trains this way, outside any lesson
    with lock:
        if running():
            raise Oops("A model is already training. Let it finish, or stop it first.")
        cur, cst = _current()                          # ISO-020-02: never beside a lesson that's training or at the lock
        if cur is not None and cst["status"] == IN_TRAINING:
            raise Oops("Your lesson's model has finished training. Press Continue on Watch it learn first.")
        pid = safe(q.get("profile", "custom"))
        base = f"class-{pid}-{time.strftime('%Y%m%d-%H%M%S')}"
        run, n = base, 2
        runs_root, trash_root = home(tb.RUNS), home(TRASH)
        while os.path.lexists(runs_root / run) or os.path.lexists(trash_root / run):   # two starts in the same second get different names
            run, n = f"{base}-{n}", n + 1
        folder = runs_root / run
        folder.mkdir(parents=True)
        (folder / "lesson.json").write_text(json.dumps(dict(
            profile=pid, name=str(q.get("name", "My own"))[:60], watch=str(q.get("watch", ""))[:400],
            size=size, data=data, set=sets, guess=str(q.get("guess", ""))[:60], started=time.time())), encoding="utf-8")
        _train(folder, pid, size, data, sets)
    return dict(run=run)


def _stop_current():
    """Stop the training program and wait until it has really ended. True once it has; False if it won't end even
    after being killed. A stop that times out is a failed stop, never a cancel (Iso R3-5)."""
    p = job["proc"]
    if not p or p.poll() is not None:
        return True
    p.terminate()
    try:
        p.wait(10)
    except subprocess.TimeoutExpired:
        p.kill()                                       # asked nicely for 10 seconds; now insist
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            return False
    return True


def _finished(name):
    """Training counts as finished once its summary is written: the model is saved by then, and the program is
    only tidying up (Iso R3-5; STATUS_MATRIX A12 and B7 use the same test)."""
    try:
        return leaf(run_folder(name), "summary.json") is not None
    except (Oops, OSError):
        return False


def stop(q):
    """Stop the run the page names, and only that one, so an old tab can't stop a newer run (Iso #2).
    Too late to stop (training already finished) says so with finished=true, and changes nothing (B7)."""
    want = q.get("run")
    with lock:
        now = running()
        if not now or not isinstance(want, str) or want.lower() != now.lower():
            return dict(stopped=False, running=now)
        if _finished(now):
            return dict(stopped=False, finished=True)
        if not _stop_current():
            raise Oops("The training program didn't stop when asked. Close the classroom's black window to stop it.")
        if _finished(now):                             # it finished in the moment between: finished, not canceled
            return dict(stopped=False, finished=True)
        try:                                           # the lesson it belonged to is Canceled: you stopped it
            f = run_folder(now)
            st = status_of(f)
            if not st.get("old") and st["status"] == IN_TRAINING:
                write_status(f, dict(st, status=CANCELED, reason="stopped"))
        except (Oops, ValueError, OSError):
            pass
    return dict(stopped=True)


def run_info(q):
    folder = run_folder(q.get("run"))
    recs, m = [], leaf(folder, "metrics.jsonl")
    if m:
        for line in m.read_text(encoding="utf-8").splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass                                   # half-written last line; next poll gets it
    live = (running() or "").lower() == folder.name.lower()
    summary = read_in(folder, "summary.json")
    with lock:
        st = public(_settle(folder, status_of(folder)))   # a run that just broke off is Canceled by the time the page hears
    out = dict(lesson=read_in(folder, "lesson.json"), live=live, records=recs, summary=summary, status=st,
               manifest=read_in(folder, "manifest.json"))
    if not live and summary is None:
        c = leaf(folder, "console.txt")
        out["console"] = c.read_text(encoding="utf-8", errors="replace")[-1500:] if c else ""
    return out


def model_for(q):
    folder = run_folder(q.get("run"))
    path = leaf(folder, "best.pt" if q.get("which") == "best" else "final.pt")
    if not path:
        raise Oops("That model didn't finish, so there's nobody to talk to yet.")
    key = ("model", str(path))                       # the caller holds model_lock (Iso V7)
    if key in cache:
        cache[key] = cache.pop(key)                     # just used: now the newest
    else:
        cache[key] = tb.load_ckpt(path, "cpu")          # CPU: never fights a training run
        loaded = [k for k in cache if isinstance(k, tuple) and k[0] == "model"]
        for old in loaded[:max(0, len(loaded) - MAX_MODELS)]:
            cache.pop(old)                              # keep memory bounded: the least recently used go first
    m, ck = cache[key]
    data = data_folder(ck["data"]); leaf(data, "tokenizer.json", True)
    return m, tb.load_tok(data.name)


def talk(q):
    t = min(1.5, max(0.1, number("temperature", q.get("temp", 0.8), float)))
    with model_lock:
        m, tok = model_for(q)
        a, b = tb.write_text(m, tok, str(q.get("prompt", ""))[:400] or "Once", "cpu", seed=random.randrange(10**6), n=150, temp=t)
    return dict(prompt=a, text=b)


@torch.no_grad()
def guesses(q):
    """What the model thinks comes next: the only thing it ever really does."""
    with model_lock:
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
        mine = [p for p in read_in(home(MINE.parent), MINE.name, []) if p["id"] != pid]
        mine.append(dict(id=pid, name=name, kind="mine", data=data, size=size, set=sets,
                         blurb=str(q.get("blurb", ""))[:300] or "Saved by you.", watch=""))
        write_atomic(MINE, json.dumps(mine, indent=2))
    return dict(id=pid)


def names_from(q):
    names = q.get("runs") if q.get("runs") is not None else [q.get("run")]
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        raise Oops("No runs were named.")
    return list(dict.fromkeys(names))                  # the same run named twice counts once


def run_size(q):
    return dict(bytes=sum(size_of(run_folder(n)) for n in names_from(q)))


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
        cur, _ = _current()
        if cur is not None and any(f.name.lower() == cur.name.lower() for f in folders):
            raise Oops("That's your current lesson, so it can't be deleted. Finish it or cancel it first.")
        moved, failed = _to_trash(folders)
    return dict(moved=moved, failed=failed)


def _to_trash(folders):
    """The one move both Delete and the Watch First tidy-up use: one rename each, into trash/. Caller holds lock."""
    home(TRASH); TRASH.mkdir(exist_ok=True)
    trash_root = home(TRASH)
    moved, failed = [], []
    for f in folders:
        with model_lock:                                # order is always lock, then model_lock: never the other way
            drop_cached_models(f)
        dest = trash_root / f.name
        if os.path.lexists(dest):
            dest = trash_root / f"{f.name}-{time.strftime('%H%M%S')}"
        try:
            os.replace(f, dest)
            moved.append(f.name)
        except OSError as e:
            failed.append(dict(run=f.name, why=str(e)))
    return moved, failed


def _keep_newest_watch_first(done):
    """Jenn, 2026-12-27 11:06: "keep only the most recent Watch First so it can be used for comparison". Called once a Watch First
    lesson is Complete: every other Watch First run (older, finished or canceled) goes to the trash, where Restore still works.
    Test runs and real runs never tidy each other. A move that fails is left in Run History. Caller holds lock."""
    test = str(read_in(done, "lesson.json").get("name", "")).startswith("TEST: ")
    now, old = (running() or "").lower(), []
    for p in home(tb.RUNS).glob("*/lesson.json"):
        try:                                           # a damaged record is skipped and kept, never trashed (ISO-020-04)
            f = run_folder(p.parent.name)
            L = read_in(f, "lesson.json")
            if not (isinstance(L, dict) and L.get("auto") == "watch" and f.name.lower() not in (done.name.lower(), now)
                    and str(L.get("name", "")).startswith("TEST: ") == test):
                continue
            raw = read_in(f, "status.json")            # ISO-020-05: only a readable, finished status counts; missing or nonsense is kept
            if not (isinstance(raw, dict) and raw.get("status") in FINISHED | OLD_STATUSES):
                continue
            finished = status_of(f)["status"] in FINISHED
        except (Oops, ValueError, OSError, KeyError, TypeError):
            continue
        if finished:
            old.append(f)
    return _to_trash(old)[0] if old else []


def trash_list(_):
    return dict(items=trash_items())


def restore_run(q):
    names = names_from(q)
    with lock:
        restored, failed = [], []
        for n in names:
            try:
                src = inside(TRASH, n, "lesson.json")
                dest = home(tb.RUNS) / src.name
                if os.path.lexists(dest):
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
        gone, failed, kept = 0, [], []
        root = home(TRASH)                             # a trash folder that is itself a link is refused (Iso V1)
        if root.exists():
            for d in list(root.iterdir()):
                try:
                    if is_link(d):
                        remove_link(d)                 # a link: remove only the link, never what it points at
                        gone += 1
                        continue
                    try:
                        real = inside(TRASH, d.name, "lesson.json")
                    except Oops:
                        kept.append(d.name)            # not recognizably a run: left alone, and reported
                        continue
                    shutil.rmtree(real)                # Python 3.12 never follows links or junctions inside
                    gone += 1
                except OSError as e:
                    failed.append(dict(run=d.name, why=str(e)))
    return dict(deleted=gone, failed=failed, kept=kept)


def open_folder(q):
    """Open one of the classroom's own places in File Explorer (2026-12-24). A web page isn't allowed to
    link straight to a folder on your computer, so the page asks the classroom to open it instead.
    Only these fixed places can be opened, never a path the page sends."""
    places = dict(base=ROOT, runs=tb.RUNS, data=tb.DATA, profiles=MINE.parent, profiles_file=MINE, trash=TRASH)
    what = q.get("which")
    if not isinstance(what, str) or what not in places:
        raise Oops("That isn't one of the classroom's folders.")
    p = places[what]
    if what in ("runs", "data", "profiles", "trash"):
        home(p)                                               # never open a folder that leads somewhere else
    elif what == "profiles_file":
        home(p.parent)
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
           tokenize=tokenize, start=start, stop=stop, run=run_info, talk=talk, guesses=guesses, save_profile=save_profile,
           lesson_new=lesson_new, lesson_save=lesson_save, lesson_start_clean=lesson_start_clean)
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
