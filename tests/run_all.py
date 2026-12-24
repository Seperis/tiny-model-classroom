"""Tiny Model Classroom: run every test and write one report (2026-12-24).

Easiest way: double-click  tests\\Run Tests.bat  (with the classroom already open).
Or:          python tests\\run_all.py           add --yes to skip the question about training.

What it does, in order:
  1. File and server checks       (under a minute; changes nothing)
  2. Lesson training test         (about 2 minutes; trains each active lesson once, as "TEST: ...")
  3. Browser self-test            (about 2 minutes; opens the classroom in your browser and clicks through it)
Then it writes tests\\results\\REPORT-latest.md, plus a dated copy so old reports are kept.
"""
import datetime, json, pathlib, subprocess, sys, time, urllib.request, webbrowser

sys.stdout.reconfigure(encoding="utf-8")
TESTS = pathlib.Path(__file__).resolve().parent
OUT = TESTS / "results"; OUT.mkdir(exist_ok=True)
URL = "http://127.0.0.1:8770"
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

def main():
    start = time.time()
    st = classroom_open()
    if not st:
        print("The classroom isn't open. Double-click 'Open Classroom.bat' first, then run the tests again.")
        sys.exit(2)
    if st.get("running"):
        print(f"A model is training right now ({st['running']}). Let it finish first, then run the tests again.")
        sys.exit(2)

    results = {}
    results["File and server checks"] = run("check_files.py")

    train = "--yes" in sys.argv or input("\nAlso train each active lesson once? It takes about 2 minutes. [Y/n] ").strip().lower() in ("", "y", "yes")
    if train:
        results["Lesson training test"] = run("test_lessons.py")
    else:
        print("Skipping the training test. The browser test will compare the screen with the most recent test runs it can find.")

    print("\n######## browser self-test\n\nOpening the classroom in your browser with ?selftest on the end.")
    print("Leave that tab alone while it clicks through the pages (about 2 minutes). A panel in the corner shows progress.", flush=True)
    webbrowser.open(URL + "/?selftest")
    rep = OUT / "browser-latest.txt"
    for _ in range(360):                       # wait up to 6 minutes for the browser to report back
        if rep.exists() and rep.stat().st_mtime > start:
            break
        time.sleep(1)
    if rep.exists() and rep.stat().st_mtime > start:
        first = rep.read_text(encoding="utf-8").splitlines()[1]
        results["Browser self-test"] = " 0 fail" in f" {first}"
        print("Browser self-test finished: " + first)
    else:
        results["Browser self-test"] = False
        print("The browser never reported back. Is the tab still open? Was the classroom restarted after the tests were added?")

    # ------------------------------------------------------------ one report
    when = datetime.datetime.now()
    lines = [f"# Tiny Model Classroom test report", "", f"**Run:** {when:%A %Y-%m-%d %H:%M}  ", f"**Took:** {(time.time() - start) / 60:.1f} minutes", "",
             "| Part | Result |", "|---|---|"]
    lines += [f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in results.items()]
    if not train:
        lines.append("| Lesson training test | skipped |")
    for title, name in (("File and server checks", "files-latest.txt"), ("Lesson training test", "lessons-latest.txt"), ("Browser self-test", "browser-latest.txt")):
        if title == "Lesson training test" and not train:
            continue
        lines += ["", f"## {title}", "", "```", read(name), "```"]
    lines += ["", "PASS = fine. FAIL = something to fix. SKIP = that check needs a tool this computer doesn't have.",
              "How to read and rerun these: tests/README_TESTS.md"]
    text = "\n".join(lines) + "\n"
    (OUT / "REPORT-latest.md").write_text(text, encoding="utf-8")
    (OUT / f"REPORT-{when:%Y-%m-%d-%H%M}.md").write_text(text, encoding="utf-8")

    ok = all(results.values())
    print("\n" + "=" * 60)
    for k, v in results.items():
        print(f"  {'PASS' if v else 'FAIL'}  {k}")
    print(f"\n{'Everything passed.' if ok else 'Something failed: the report says what.'}")
    print(f"Report: {OUT / 'REPORT-latest.md'}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
