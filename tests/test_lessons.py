"""Auto-test every active lesson in the Tiny Model Classroom (written 2026-12-24).

Drives each lesson through the same server calls the page uses: start training with the
lesson's own settings, wait for it to finish, check that every page after training will
have what it needs, then talk to the finished model. One lesson at a time, because the
classroom only trains one model at a time.

Run with the classroom open:   python tests\\test_lessons.py
Results go to the screen and to tests\\results\\lessons-latest.txt. Test runs are named "TEST: <lesson>"
so they're easy to spot in Run history.
"""
import json, time, urllib.request, pathlib, sys
sys.stdout.reconfigure(encoding="utf-8")

BASE = __import__("os").environ.get("TMC_URL", "http://127.0.0.1:8770") + "/api/"
OFF = {"bigger-brain", "longer-practice", "hard-book"}      # lessons switched off in this version
LOG = pathlib.Path(__file__).with_name("results") / "lessons-latest.txt"; LOG.parent.mkdir(exist_ok=True)
LIMIT = 45 * 60                                              # give up on one lesson after 45 minutes

def api(name, body=None):
    req = urllib.request.Request(BASE + name, data=json.dumps(body or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())

lines = []
def say(msg):
    print(msg, flush=True); lines.append(msg); LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")

def test(p):
    name = p["name"]; t0 = time.time(); fails = []
    say(f"\n=== {name}  ({p['data']}, size {p['size']}, settings {p.get('set') or 'standard'})")
    run = api("start", dict(size=p["size"], data=p["data"], set=p.get("set", {}), profile=p["id"],
                            name=f"TEST: {name}", watch=p.get("watch", "")))["run"]
    say(f"  started {run}")
    while True:
        time.sleep(5)
        r = api("run", dict(run=run))
        if not r["live"]:
            break
        if time.time() - t0 > LIMIT:
            api("stop", dict(run=run)); fails.append("took longer than 45 minutes; stopped"); break
    mins = (time.time() - t0) / 60
    recs = r.get("records", []); kinds = {}
    for x in recs: kinds[x.get("type")] = kinds.get(x.get("type"), 0) + 1
    s = r.get("summary")
    if not s: fails.append("no summary: training did not finish" + (f"\n  console tail:\n{r.get('console','')[-600:]}" if r.get("console") else ""))
    if not kinds.get("eval"): fails.append("no exam scores (Watch it learn chart would be empty)")
    if not kinds.get("sample"): fails.append("no samples (Watch it grow up would be empty)")
    ev = [x for x in recs if x.get("type") == "eval"]
    if len(ev) >= 2:
        first, last = ev[0].get("val_loss"), ev[-1].get("val_loss")
        if first is not None and last is not None:
            say(f"  practice-exam loss: {first:.3f} -> {last:.3f}")
            if not last < first: fails.append("loss did not go down: the model did not learn")
    if s:
        say(f"  final loss on unseen text: {float(s.get('final_dev_loss', float('nan'))):.3f}")
        try:
            t = api("talk", dict(run=run, prompt="Once upon a time" if p["data"] != "shakespeare" else "ROMEO:", temp=0.8))
            text = (t.get("text") or "").strip()
            if not text: fails.append("Talk to it returned nothing")
            else: say(f"  it wrote: {text[:140]!r}")
        except Exception as e:
            fails.append(f"Talk to it failed: {e}")
    say(f"  time: {mins:.1f} min   records: {kinds}")
    say("  PASS" if not fails else "  FAIL\n  - " + "\n  - ".join(fails))
    return not fails

def main():
    st = api("state")
    if st.get("running"):
        say(f"Something is already training ({st['running']}). Not starting tests."); sys.exit(1)
    lessons = [p for p in st["profiles"] if p.get("kind") == "good" and p["id"] not in OFF]
    say(f"Testing {len(lessons)} active lessons: " + ", ".join(p["name"] for p in lessons)
        + f"   ({time.strftime('%Y-%m-%d %H:%M')})")
    ok = [test(p) for p in lessons]
    say(f"\n{sum(ok)} of {len(ok)} lessons passed.")
    sys.exit(0 if all(ok) else 1)

if __name__ == "__main__":
    main()
