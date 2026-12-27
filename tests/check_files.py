"""Tiny Model Classroom: file and server checks (2026-12-24).

Fast checks (under a minute) that read the classroom's files and ask the running
classroom a few questions. Nothing is changed and nothing is trained.

    python tests\\check_files.py

Results go to the screen and to tests\\results\\files-latest.txt.
PASS = fine. FAIL = something to fix. SKIP = this check needs a tool you don't have
(for example Node.js for the code-syntax and CSS checks), so it couldn't run.
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HERE = pathlib.Path(__file__).resolve().parent.parent
OUT = HERE / "tests" / "results"; OUT.mkdir(parents=True, exist_ok=True)
LOG = OUT / "files-latest.txt"
BASE = __import__("os").environ.get("TMC_URL", "http://127.0.0.1:8770")   # TMC_URL lets the tests point at another copy
__import__("os").environ["npm_config_update_notifier"] = "false"   # npm's "new version available" notice would read as a CSS failure (2026-12-27)
APP = HERE / "app"
html = (APP / "classroom.html").read_text(encoding="utf-8")
css = (APP / "classroom.css").read_text(encoding="utf-8")
script = html[html.find("<script>") + 8: html.rfind("</script>")]
rows = []

def check(name, ok, detail=""):
    tag = "SKIP" if ok is None else "PASS" if ok else "FAIL"
    rows.append((tag, name, str(detail)))
    print(f"  {tag}  {name}" + (f"   ({detail})" if detail else ""), flush=True)

def section(title):
    rows.append(("", title, "")); print(f"\n== {title}", flush=True)

def api(name, body=None):
    req = urllib.request.Request(f"{BASE}/api/{name}", data=json.dumps(body or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return r.status

def node_tool(*args):
    exe = shutil.which(args[0])
    return [exe, *args[1:]] if exe else None

# ---------------------------------------------------------------- code
section("Code")
cmd = node_tool("node", "--check")
if cmd:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(script)
    r = subprocess.run(cmd + [f.name], capture_output=True, text=True)
    check("page code has no syntax errors", r.returncode == 0, (r.stderr or "").strip().splitlines()[-1:] or "")
    pathlib.Path(f.name).unlink()
else:
    check("page code has no syntax errors", None, "needs Node.js")
r = subprocess.run([sys.executable, "-m", "py_compile", str(APP / "classroom.py"), str(APP / "tinybench.py"), str(HERE / "setup" / "setup.py")], capture_output=True, text=True)
check("server code has no syntax errors", r.returncode == 0, r.stderr.strip()[-200:])
steps = re.search(r"const STEPS=\[(.*?)\];", script)
QUOTED = r"'(?:[^'\\]|\\.)*'"
check("sidebar step list found", bool(steps), f"{len(re.findall(QUOTED, steps.group(1)))} steps" if steps else "")

# ---------------------------------------------------------------- stylesheet
section("Stylesheet")
cmd = node_tool("npx", "-y", "csstree-validator")
if cmd:
    r = subprocess.run(cmd + [str(APP / "classroom.css")], capture_output=True, text=True, shell=sys.platform == "win32")
    out = (r.stdout + r.stderr).strip()
    check("CSS is valid (csstree-validator)", r.returncode == 0 and not out, out[:300])
else:
    check("CSS is valid (csstree-validator)", None, "needs Node.js")
check("exactly one stylesheet link, no style block in the page",
      html.count('rel="stylesheet"') == 1 and "<style" not in html)
defined = set(re.findall(r"(--[\w-]+)\s*:", css))
used = set(re.findall(r"var\((--[\w-]+)", css + html))
check("every named style setting that's used is defined", not (used - defined), ", ".join(sorted(used - defined)))
m = re.search(r"DEFAULT COLOR SCHEME.*?(:root\{.*?\})", css, re.S)
scheme = m.group(1) if m else ""
check("Default Color Scheme block found", bool(scheme))
rest = css.replace(scheme, "")
rest = re.sub(r"/\*.*?\*/", "", rest, flags=re.S)
loose = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", rest)
check("no colors outside the Default Color Scheme", not loose, ", ".join(loose[:5]))
check("no colors written into the page code", not re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", script))
raw = [v for v in re.findall(r"font-size:([^;}]+)", css) if "var(" not in v and v.strip() not in ("inherit", "1em", "100%")]
check("every font size comes from the type scale", not raw, ", ".join(raw[:5]))
inline = [m for m in re.findall(r'style="([^"]*)"', html) if "${" not in m]
check("inline styles only for live values", not inline, ", ".join(inline[:3]))

# ---------------------------------------------------------------- words
section("Words")
qs = re.findall(r"why\(\s*'((?:[^'\\]|\\.)*)'", script) + re.findall(r"why\(\s*`([^`]*)`", script)
names = {"Loss", "Uncertainty", "Steps", "Storyteller", "First", "Look", "Bard", "Training", "I", "Shakespeare", "GPT-3", "Wikipedia"}
bad = []
for q in qs:
    words = re.sub(r"\$\{[^}]*\}|<[^>]+>|\\'", "", q).split()
    for prev, w in zip(words, words[1:]):          # a capital is fine on the first word of each sentence
        if w[:1].isupper() and not prev.endswith((".", "?", "!")) and w.strip("?.,!\"") not in names:
            bad.append(f"{q} ({w})")
check("slide-out questions are in sentence case", not bad, "; ".join(bad[:3]))
code_only = re.sub(r"/\*.*?\*/", "", script, flags=re.S)
code_only = re.sub(r"(^|\s)//[^\n]*", r"\1", code_only)                     # leave comments out: students never see them
visible = re.sub(r"S\.recipe|tb\.RECIPE|recipe=", "", code_only)
check('the word "recipe" is gone from the pages', "recipe" not in visible.lower())

# ---------------------------------------------------------------- accessibility
section("Accessibility")
tips = re.findall(r"\btip\(([^`]*?)\)\}", script)
check("tooltip helper is a real button with a spoken name", 'tip=(t,label=' in script and '<button type="button" class="tip" aria-label=' in script)
unnamed = [t for t in re.findall(r"\$\{tip\((.*?)\)\}", script) if not re.search(r",\s*'What[^']*\?'\s*$", t)]
check("every tooltip has a question as its name", not unnamed, f"{len(unnamed)} without one")
svgs = re.findall(r"<svg[^>]*>", script)
check("every graphic has alt text, or is marked decorative", all(('role="img"' in s and "aria-label=" in s) or 'aria-hidden="true"' in s for s in svgs), f"{len(svgs)} graphics")   # sidebar icons are decorative: the link says what it is (2026-12-27)
check("every image has alt text", all("alt=" in i for i in re.findall(r"<img[^>]*>", script)))
check("the progress bar says its value in words", 'aria-valuetext=' in script or "'aria-valuetext'" in script)
check("the slide-out badge is silent for screen readers", re.search(r'content:"[^"]*"\s*/\s*""', css) is not None)

# ---------------------------------------------------------------- lessons
section("Lessons file")
try:
    prof = json.loads((APP / "profiles.json").read_text(encoding="utf-8"))
    check("lessons file is valid", True, f"{len(prof)} lessons")
    ids = {p["id"]: p for p in prof}
    check("Hatchling (first-look) has limits and is the auto lesson", ids.get("first-look", {}).get("auto") is True and bool(ids.get("first-look", {}).get("limits", {}).get("sizes")))
    off = re.search(r"const LESSONS_OFF=\[(.*?)\]", script)
    off = re.findall(r"'([^']+)'", off.group(1)) if off else []
    check("switched-off lessons still exist", off and all(o in ids for o in off), ", ".join(off))
except Exception as e:
    check("lessons file is valid", False, e)
check("switches set for this version", "const DOORS_ON=false" in script and "const JUST_WATCH_ON=true" in script and "const ALLOW_OWN=false" in script)
for f in ("tests/selftest.js", "requirements.txt", "setup/datasets.lock.json", "LICENSE", "README.md", "Setup.bat", "Open Classroom.bat"):
    check(f"{f} is present", (HERE / f).exists())

# ---------------------------------------------------------------- server
section("Running classroom")
try:
    st = api("state")
    check("classroom answers", True)
    check("it reports where profiles, models and datasets are kept", all(st.get(k) for k in ("save_dir", "runs_dir", "data_dir")))
    data = next(iter(st["datasets"]))
    pk = api("peek", {"data": data})
    check("Meet the data: a sample story comes back", pk.get("tokens", 0) > 0, f"{pk.get('tokens')} tokens")
    ex = re.search(r"const EX='((?:[^'\\]|\\.)*)'", script).group(1).replace("\\'", "'")
    tk = api("tokenize", {"data": data, "text": ex})
    check("See like a model: the example sentence is tokenized", len(tk["pieces"]) > 0, f"{len(tk['pieces'])} tokens")
    for path in ("/", "/classroom.css", "/selftest.js"):
        try: check(f"{path} loads", get(path) == 200)
        except Exception as e: check(f"{path} loads", False, e)
except Exception as e:
    check("classroom answers", False, f"{e}. Open the classroom first (Open Classroom.bat)")

# ---------------------------------------------------------------- write the report
p = sum(r[0] == "PASS" for r in rows); f_ = sum(r[0] == "FAIL" for r in rows); s = sum(r[0] == "SKIP" for r in rows)
lines = [f"File and server checks: {p} pass, {f_} fail, {s} skipped", ""]
for tag, name, detail in rows:
    lines.append(f"\n== {name}" if not tag else f"  {tag}  {name}" + (f"   ({detail})" if detail else ""))
LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\n{p} pass, {f_} fail, {s} skipped.  Saved to {LOG.relative_to(HERE)}")
sys.exit(1 if f_ else 0)
