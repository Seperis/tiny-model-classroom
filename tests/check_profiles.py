"""Runs every built-in profile once, to check that each lesson really shows what it promises."""
import json, pathlib, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
here = pathlib.Path(__file__).resolve().parents[1] / "app"      # the classroom's code folder
for p in json.loads((here / "profiles.json").read_text(encoding="utf-8")):
    if len(sys.argv) > 1 and p["id"] not in sys.argv[1:]:
        continue
    cmd = [sys.executable, "tinybench.py", "train", "--data", p["data"], "--size", p["size"],
           "--seeds", "1", "--tag", "check-" + p["id"]]
    if p["set"]:
        cmd += ["--set"] + [f"{k}={v}" for k, v in p["set"].items()]
    out = subprocess.run(cmd, cwd=here, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("#" * 8, p["id"])
    print("\n".join((out.stdout + out.stderr[-600:]).splitlines()), flush=True)
