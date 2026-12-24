"""Tiny Model Classroom: run every test and write one report (2026-12-24).

Easiest way: double-click  tests\\Run Tests.bat  (with the classroom already open).
Or:          python tests\\run_all.py           add --yes to skip the question about training.

What it does, in order:
  1. File and server checks       (under a minute; changes nothing)
  2. Safety tests                 (seconds; a private classroom in a temporary folder, on any free port)
  3. Lesson training test         (about 2 minutes; trains each active lesson once, as "TEST: ...")
  4. Browser self-test            (about 4 minutes; opens the classroom in your browser and clicks through it)
Then it writes tests\\results\\REPORT-latest.md, plus a dated copy so old reports are kept.
"""
import datetime, json, os, pathlib, re, subprocess, sys, time, urllib.request, webbrowser

sys.stdout.reconfigure(encoding="utf-8")
TESTS = pathlib.Path(__file__).resolve().parent
OUT = TESTS / "results"; OUT.mkdir(exist_ok=True)
URL = os.environ.get("TMC_URL", "http://127.0.0.1:8770")   # TMC_URL points every test at another copy, like the other scripts
PY = sys.executable

def classroom_open():
    try:
        req = urllib.request.Request(URL + "/api/state", data=b"{}", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except Exception:
        return None

def run(script):
    print(f"\n######## {script}\n", flush=True)
    return subprocess.run([PY, "-u", str(TESTS / script)]).returncode == 0

def read(name):
    p = OUT / name
    return p.read_text(encoding="utf-8").strip() if p.exists() else "(no results)"

def skipped_none(first):
    return first.split(',')[-1].strip().startswith('0 ')


def files_skipped():
    """How many file and server checks were skipped, from the first line of their saved results."""
    m = re.search(r"(\d+) skipped", read("files-latest.txt").split("\n", 1)[0])
    return int(m.group(1)) if m else 0


def unittest_skips(out):
    """The reasons unittest printed for skipped tests ("... skipped 'why'"), one per skipped test. unittest's own
    summary line "OK (skipped=N)" is checked too, so a skip without a printed reason still counts."""
    why = [m.group(2) for m in re.finditer(r"""(?:\.\.\.\s+|^)skipped (['"])(.*)\1\s*$""", out, re.M)]   # quoted either way ("doesn't" gets double quotes), same line or the next
    m = re.search(r"OK \(.*skipped=(\d+)", out)
    n = int(m.group(1)) if m else 0
    return why + ["no reason given"] * max(0, n - len(why))


def label(v):
    return 'PASS' if v is True else 'FAIL' if v is False else 'INCOMPLETE'


def main():
    start = time.time()
    st = classroom_open()
    if not st:
        print("The classroom isn't open. Double-click 'Open Classroom.bat' first, then run the tests again.")
        sys.exit(2)
    if st.get("running"):
        print(f"A model is training right now ({st['running']}). Let it finish first, then run the tests again.")
        sys.exit(2)

    results, notes = {}, []
    results["File and server checks"] = run("check_files.py")
    n = files_skipped()                                # a skipped check didn't run, so this part can't be a pass (Iso R2-3)
    if results["File and server checks"] and n:
        results["File and server checks"] = None
        notes.append(f"File and server checks: {n} skipped. Those checks didn't run, so this part is INCOMPLETE.")
    print("\n######## test_server.py (safety tests)\n", flush=True)
    r = subprocess.run([PY, "-m", "unittest", "-v", "tests.test_server"], cwd=TESTS.parent,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    (OUT / "server-latest.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    print((r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else "(no output)")
    results["Safety tests"] = r.returncode == 0
    skips = unittest_skips(r.stdout + r.stderr)
    if results["Safety tests"] and skips:              # unittest says OK even with skips; the report mustn't (Iso R2-3)
        results["Safety tests"] = None
        notes.append(f"Safety tests: {len(skips)} skipped ({'; '.join(skips)}). Those didn't run, so this part is INCOMPLETE.")

    train = "--yes" in sys.argv or input("\nAlso train each active lesson once? It takes about 2 minutes. [Y/n] ").strip().lower() in ("", "y", "yes")
    if train:
        results["Lesson training test"] = run("test_lessons.py")
    else:
        results["Lesson training test"] = None         # skipped: the summary can't be green (Iso #18)
        print("Skipping the training test. The browser test will compare the screen with the most recent test runs it can find,")
        print("and the summary will say INCOMPLETE, because the lessons weren't trained this time.")

    print("\n######## browser self-test\n\nOpening the classroom in your browser with ?selftest on the end.")
    print("Leave that tab alone, and in front, while it clicks through the pages (about 4 minutes; it trains one First Look lesson). A panel in the corner shows progress.", flush=True)
    run_id = str(time.time_ns())               # this run's own ID: an older report can't be mistaken for it (Iso #18)
    webbrowser.open(URL + f"/?selftest={run_id}" + (f"&since={int(start)}" if train else ""))   # since: its TEST runs must come from this session
    rep = OUT / "browser-latest.txt"
    for _ in range(720):                       # wait up to 12 minutes for the browser to report back (the lesson statuses part trains one lesson)
        if rep.exists() and f"(run {run_id})" in rep.read_text(encoding="utf-8").split("\n", 1)[0]:
            break
        time.sleep(1)
    lines_ = rep.read_text(encoding="utf-8").splitlines() if rep.exists() else []
    if lines_ and f"(run {run_id})" in lines_[0]:
        first, complete = lines_[1], "Status: complete" in lines_[2:3]
        results["Browser self-test"] = (" 0 fail" in f" {first}" and complete) and (None if not skipped_none(first) else True)   # stopping early is never a pass; skips are incomplete
        skipped = first.split(",")[-1].strip()
        if not skipped.startswith("0 "):
            notes.append(f"Browser self-test: {skipped}. Those checks didn't run, so this part is INCOMPLETE.")
        print("Browser self-test " + ("finished: " if complete else "STOPPED EARLY: ") + first)
    else:
        results["Browser self-test"] = False
        print("The browser never reported back. Is the tab still open? Was the classroom restarted after the tests were added?")

    # ------------------------------------------------------------ one report
    when = datetime.datetime.now()
    lines = [f"# Tiny Model Classroom test report", "", f"**Run:** {when:%A %Y-%m-%d %H:%M}  ", f"**Took:** {(time.time() - start) / 60:.1f} minutes", "",
             "| Part | Result |", "|---|---|"]
    lines += [f"| {k} | {label(v) + (' (skipped)' if v is None and k == 'Lesson training test' else '')} |" for k, v in results.items()]
    if notes:
        lines += [""] + [f"**Note:** {n}" for n in notes]
    for title, name in (("File and server checks", "files-latest.txt"), ("Safety tests", "server-latest.txt"), ("Lesson training test", "lessons-latest.txt"), ("Browser self-test", "browser-latest.txt")):
        if title == "Lesson training test" and not train:
            continue
        lines += ["", f"## {title}", "", "```", read(name), "```"]
    lines += ["", "PASS = fine. FAIL = something to fix. INCOMPLETE = something didn't run, so this isn't a pass.",
              "SKIP (inside a set) = that check couldn't run here: a missing tool, or no test runs to compare.",
              "How to read and rerun these: tests/README_TESTS.md"]
    text = "\n".join(lines) + "\n"
    (OUT / "REPORT-latest.md").write_text(text, encoding="utf-8")
    (OUT / f"REPORT-{when:%Y-%m-%d-%H%M}.md").write_text(text, encoding="utf-8")

    failed = any(v is False for v in results.values())
    incomplete = any(v is None for v in results.values())
    print("\n" + "=" * 60)
    for k, v in results.items():
        print(f"  {label(v):<10}  {k}")
    print("\n" + ("Something failed: the report says what." if failed else
                  "INCOMPLETE: nothing failed, but not everything ran, so this isn't a pass. The report says what's missing." if incomplete else
                  "Everything passed."))
    print(f"Report: {OUT / 'REPORT-latest.md'}")
    sys.exit(1 if failed else 3 if incomplete else 0)

if __name__ == "__main__":
    main()
