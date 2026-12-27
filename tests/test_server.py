"""Unit tests for the classroom's server and setup (2026-12-24), written from Iso's code review.

Each test is one promise the code makes, checked directly. Everything happens in a temporary folder with
pretend runs, so your real runs, datasets and trash are never touched.

    .venv\\Scripts\\python.exe -m unittest tests.test_server -v
"""
import http.client, json, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app")); sys.path.insert(0, str(ROOT / "setup"))
import classroom as c        # noqa: E402
import tinybench as tb       # noqa: E402
import setup as st           # noqa: E402


class Sandbox(unittest.TestCase):
    """Points the classroom at a temporary runs folder and trash folder for each test."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.old = (tb.RUNS, c.TRASH, dict(c.job))
        tb.RUNS = self.tmp / "runs"; tb.RUNS.mkdir()
        c.TRASH = self.tmp / "trash"
        c.job.update(proc=None, run=None)

    def tearDown(self):
        tb.RUNS, c.TRASH = self.old[0], self.old[1]; c.job.clear(); c.job.update(self.old[2])
        for top, dirs, files in os.walk(self.tmp, topdown=True, followlinks=False):   # remove links as links, never following them
            for n in dirs + files:
                p = os.path.join(top, n)
                if c.is_link(p):
                    c.remove_link(p)                 # works for Windows junctions and Mac/Linux symlinks (Iso)
            dirs[:] = [d for d in dirs if os.path.isdir(os.path.join(top, d))]
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_run(self, name, where=None):
        f = (where or tb.RUNS) / name; f.mkdir(parents=True)
        (f / "lesson.json").write_text(json.dumps(dict(name=f"Pretend {name}", started=time.time())), encoding="utf-8")
        (f / "metrics.jsonl").write_text("", encoding="utf-8")
        return f

    def pretend_running(self, name):
        class Proc:
            def poll(self): return None
        c.job.update(proc=Proc(), run=name)


class Names(unittest.TestCase):
    def test_plain_names_pass(self):
        for n in ("storytime", "class-first-look-20261224-043006", "a.b_c-1"):
            self.assertEqual(c.safe(n), n)

    def test_bad_names_refused(self):          # Iso #3: hidden newline, Windows device names, trailing dot, dot-dot
        for n in ("foo\n", "CON", "con.txt", "nul", "COM1", "lpt9.json", "foo.", "..", "a..b", "../x", "x/y", "x\\y", "", " x", None, 5):
            with self.assertRaises(c.Oops, msg=repr(n)):
                c.safe(n)


class Containment(Sandbox):
    def test_ordinary_run_found(self):
        self.make_run("good-run")
        self.assertEqual(c.run_folder("good-run").name, "good-run")

    def test_missing_run(self):
        with self.assertRaises(c.Oops):
            c.run_folder("nope")

    def _link(self, link, target):
        if sys.platform == "win32":             # a junction needs no special permission on Windows
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        else:
            link.symlink_to(target, target_is_directory=True)

    def test_link_to_outside_refused_everywhere(self):     # Iso #3: run_info used to follow it
        outside = self.make_run("outside", where=self.tmp / "elsewhere")
        self._link(tb.RUNS / "sneaky", outside)
        for call in (lambda: c.run_folder("sneaky"), lambda: c.run_info({"run": "sneaky"}),
                     lambda: c.model_for({"run": "sneaky"}), lambda: c.run_size({"runs": ["sneaky"]}),
                     lambda: c.delete_runs({"runs": ["sneaky"]})):
            with self.assertRaises(c.Oops):
                call()
        self.assertTrue(outside.exists())
        self.assertNotIn("sneaky", [r["run"] for r in c.state({})["runs"]])

    def test_other_capitals_refused(self):                # Iso verification #3: names match exactly
        self.make_run("exact-run")
        for n in ("EXACT-RUN", "Exact-Run"):
            with self.assertRaises(c.Oops, msg=n):
                c.run_folder(n)

    def test_linked_file_inside_a_run_refused(self):      # Iso V2: a real run with a link inside it
        outside = self.tmp / "elsewhere"; outside.mkdir()
        (outside / "secret.jsonl").write_text('{"marker":"outside-fixture"}\n', encoding="utf-8")
        run = self.make_run("good-looking"); (run / "metrics.jsonl").unlink()
        try:
            (run / "metrics.jsonl").symlink_to(outside / "secret.jsonl")
        except OSError:
            self.skipTest("this computer doesn't allow file links without Developer Mode")
        with self.assertRaises(c.Oops):
            c.run_info({"run": "good-looking"})
        # Iso R2-1, same kind of link, in a dataset: the engine, the classroom's tokenizer and setup all refuse it
        ds = self.tmp / "data" / "linked-ds"; ds.mkdir(parents=True)
        (ds / "tokenizer.json").symlink_to(outside / "secret.jsonl")
        with self.assertRaises(OSError):
            tb.plain_file(ds / "tokenizer.json")
        (ds / "manifest.json").write_text("{}", encoding="utf-8")
        old = tb.DATA; tb.DATA = self.tmp / "data"; self.addCleanup(setattr, tb, "DATA", old)
        with self.assertRaises(c.Oops):
            c.tokenizer(c.data_folder("linked-ds"))
        self.assertIn("tokenizer is a link to somewhere else, so it wasn't trusted", st.check(ds, st.LOCK["storytime"]))

    def test_linked_runs_folder_refused(self):            # Iso V1: the runs folder itself leads elsewhere
        real = self.tmp / "elsewhere-runs"; real.mkdir(); self.make_run("r9", where=real)
        tb.RUNS.rmdir(); self._link(tb.RUNS, real)
        for call in (lambda: c.run_folder("r9"), lambda: c.delete_runs({"runs": ["r9"]})):
            with self.assertRaises(c.Oops):
                call()
        st_ = c.state({})
        self.assertEqual(st_["runs"], []); self.assertTrue(st_["problems"])
        self.assertTrue((real / "r9" / "lesson.json").exists())

    def test_link_to_another_run_refused(self):           # Iso #3: a second name for the same run
        self.make_run("real-run")
        self._link(tb.RUNS / "alias-run", tb.RUNS / "real-run")
        with self.assertRaises(c.Oops):
            c.run_folder("alias-run")


class LinkedDatasets(Sandbox):
    """Iso R2-1 and R2-5 (round 3): dataset files are read only from real files in real folders, and a file that
    can't be read is a plain problem, never a crash. Folder links (junctions) need no special permission on Windows."""

    def test_R2_1_a_dataset_folder_that_leads_elsewhere_is_refused(self):
        real = self.tmp / "elsewhere-ds"; real.mkdir()
        for n in ("tokenizer.json", "manifest.json", "train.npy", "train.txt"):
            (real / n).write_text("{}", encoding="utf-8")
        (self.tmp / "data").mkdir(); link = self.tmp / "data" / "sneaky-ds"
        Containment._link(self, link, real)
        for n in ("tokenizer.json", "manifest.json", "train.npy", "train.txt"):
            with self.assertRaises(OSError, msg=n):
                tb.plain_file(link / n)
        self.assertEqual(st.check(link, st.LOCK["storytime"]), ["the dataset folder is a link to somewhere else, so it wasn't trusted"])
        self.assertEqual(tb.plain_file(real / "train.txt"), real / "train.txt")   # the real folder itself is fine

    def test_R2_5_an_unreadable_file_is_a_problem_not_a_crash(self):
        f = self.tmp / "tokenizer.json"; f.write_text("{}", encoding="utf-8")
        real = pathlib.Path.read_bytes
        def locked(self_):
            if self_.name == "tokenizer.json":
                raise PermissionError("pretend another program has it locked")
            return real(self_)
        self.addCleanup(setattr, pathlib.Path, "read_bytes", real); pathlib.Path.read_bytes = locked
        bad = []
        self.assertIsNone(st.readable(f, "tokenizer", bad))
        self.assertEqual(bad, ["tokenizer can't be read (PermissionError)"])


class Runner(unittest.TestCase):
    """Iso R2-3 (round 3): the test runner's report never calls a part PASS when something in it was skipped."""

    def test_R2_3_skips_are_counted_never_passed(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("run_all", ROOT / "tests" / "run_all.py")
        ra = importlib.util.module_from_spec(spec); spec.loader.exec_module(ra)
        self.assertEqual(ra.unittest_skips("t (x) ... skipped \"doesn't work here\"\n\nOK (skipped=1)\n"), ["doesn't work here"])
        self.assertEqual(ra.unittest_skips("t (x) ... skipped 'no tool'\nOK (skipped=1)"), ["no tool"])
        self.assertEqual(ra.unittest_skips("OK (skipped=2)"), ["no reason given", "no reason given"])
        self.assertEqual(ra.unittest_skips("Ran 3 tests\n\nOK\n"), [])
        ra.read = lambda name: "File and server checks: 30 pass, 0 fail, 2 skipped\n\n  SKIP ..."
        self.assertEqual(ra.files_skipped(), 2)
        ra.read = lambda name: "File and server checks: 37 pass, 0 fail, 0 skipped"
        self.assertEqual(ra.files_skipped(), 0)
        self.assertEqual(ra.label(None), "INCOMPLETE")


class Trash(Sandbox):
    def test_delete_moves_to_trash_and_restore_brings_back(self):     # Iso #1
        self.make_run("r1")
        out = c.delete_runs({"runs": ["r1"]})
        self.assertEqual(out, dict(moved=["r1"], failed=[]))
        self.assertFalse((tb.RUNS / "r1").exists())
        self.assertTrue((c.TRASH / "r1" / "lesson.json").exists())
        self.assertEqual([x["run"] for x in c.trash_list({})["items"]], ["r1"])
        self.assertEqual(c.restore_run({"runs": ["r1"]})["restored"], ["r1"])
        self.assertTrue((tb.RUNS / "r1" / "lesson.json").exists())

    def test_same_name_twice_counts_once(self):
        self.make_run("r2")
        self.assertEqual(c.delete_runs({"runs": ["r2", "r2"]})["moved"], ["r2"])

    def test_running_run_refused_even_with_other_spelling(self):    # Iso #2
        self.make_run("live-run")
        self.pretend_running("live-run")
        for spelling in ("live-run", "LIVE-RUN", "Live-Run"):
            if spelling != "live-run" and not (tb.RUNS / spelling).exists():
                continue                        # case-sensitive file system: the other spelling simply isn't a run
            with self.assertRaises(c.Oops):
                c.delete_runs({"runs": [spelling]})
        self.assertTrue((tb.RUNS / "live-run").exists())

    def test_one_bad_name_moves_nothing(self):
        self.make_run("keep-me")
        with self.assertRaises(c.Oops):
            c.delete_runs({"runs": ["keep-me", "does-not-exist"]})
        self.assertTrue((tb.RUNS / "keep-me").exists())

    def test_empty_trash_needs_a_yes_and_never_follows_links(self):
        outside = self.make_run("precious", where=self.tmp / "elsewhere")
        self.make_run("r3"); c.delete_runs({"runs": ["r3"]})
        Containment._link(self, c.TRASH / "link-in-trash", outside)
        with self.assertRaises(c.Oops):
            c.empty_trash({})
        (c.TRASH / "not-a-run.txt").write_text("keep me", encoding="utf-8")
        out = c.empty_trash({"confirm": True})
        self.assertEqual(out["deleted"], 2)
        self.assertEqual(out["kept"], ["not-a-run.txt"])       # only recognizable runs are deleted (Iso V1)
        (c.TRASH / "not-a-run.txt").unlink()
        self.assertTrue((outside / "lesson.json").exists(), "emptying the trash must not delete what a link points at")
        self.assertEqual(list(c.TRASH.iterdir()), [])

    def test_restore_refuses_to_overwrite(self):
        self.make_run("twin"); c.delete_runs({"runs": ["twin"]}); self.make_run("twin")
        out = c.restore_run({"runs": ["twin"]})
        self.assertEqual(out["restored"], []); self.assertEqual(len(out["failed"]), 1)


class LinkedTrash(Sandbox):
    def test_trash_that_is_a_link_is_refused(self):       # Iso V1, reproduced: trash itself leads outside
        outside = self.tmp / "outside"; outside.mkdir()
        (outside / "fixture.txt").write_text("must survive", encoding="utf-8")
        self.make_run("fixture-run", where=outside)
        Containment._link(self, c.TRASH, outside)
        self.make_run("r10")
        for call in (lambda: c.empty_trash({"confirm": True}), lambda: c.delete_runs({"runs": ["r10"]}),
                     lambda: c.trash_list({}), lambda: c.restore_run({"runs": ["fixture-run"]})):
            try:
                out = call()
            except c.Oops:
                continue
            self.assertFalse(out and out.get("restored"), "restore must not take runs from a linked trash")
        self.assertTrue((outside / "fixture.txt").exists(), "the marker outside must survive")
        self.assertTrue((outside / "fixture-run" / "lesson.json").exists())
        self.assertTrue((tb.RUNS / "r10").exists())


class Stopping(Sandbox):
    def test_stop_needs_the_right_run(self):               # Iso #2: an old tab can't stop a newer run
        killed = []
        class Proc:
            def poll(self): return None
            def terminate(self): killed.append(1)
            def wait(self, t): pass
        c.job.update(proc=Proc(), run="new-run")
        self.assertFalse(c.stop({"run": "old-run"})["stopped"])
        self.assertFalse(c.stop({})["stopped"])
        self.assertEqual(killed, [])
        self.assertTrue(c.stop({"run": "new-run"})["stopped"])
        self.assertEqual(killed, [1])


class Settings(unittest.TestCase):
    base = dict(size="1m", data="storytime")

    def test_ui_choices_accepted(self):                    # Iso #6: every dropout the page offers must train
        for d in (0, 0.1, 0.2, 0.5, 0.8):
            self.assertEqual(c.check_settings({**self.base, "set": {"dropout": d}})[2]["dropout"], d)

    def test_out_of_range_refused(self):
        for k, v in (("dropout", 0.95), ("steps", 5), ("steps", 50000), ("lr", 2.0), ("batch_size", 0)):
            with self.assertRaises(c.Oops, msg=f"{k}={v}"):
                c.check_settings({**self.base, "set": {k: v}})

    def test_wrong_types_refused(self):                     # Iso #15: no silent 10.9 -> 10
        for k, v in (("steps", 10.9), ("steps", "300"), ("steps", True), ("lr", float("nan")), ("lr", float("inf")), ("batch_size", None)):
            with self.assertRaises(c.Oops, msg=f"{k}={v!r}"):
                c.check_settings({**self.base, "set": {k: v}})

    def test_whole_float_is_fine(self):
        self.assertEqual(c.check_settings({**self.base, "set": {"steps": 300.0}})[2]["steps"], 300)

    def test_unknown_setting_and_bad_shape_refused(self):
        for q in ({**self.base, "set": {"seed": 1}}, {**self.base, "set": [1]}, {"size": "huge", "data": "storytime"},
                  {"size": "1m", "data": "CON"}, {"size": "1m", "data": "../data"}):
            with self.assertRaises(c.Oops, msg=repr(q)):
                c.check_settings(q)


class StrictInput(Sandbox):                                 # Iso V7
    def test_wrong_shapes_refused(self):
        base = dict(size=next(iter(tb.PRESETS)), data="shakespeare")
        for bad in ("", 0, False, [], "steps=10"):
            with self.assertRaises(c.Oops, msg=repr(bad)):
                c.check_settings(dict(base, set=bad))
        self.assertEqual(c.check_settings(dict(base, set=None))[2], {})
        self.assertEqual(c.check_settings(base)[2], {})
        with self.assertRaises(c.Oops):
            c.check_settings(dict(base, set={"steps": 10 ** 400}))
        for runs in ([["x"]], [{"a": 1}], [None], [5]):
            with self.assertRaises(c.Oops, msg=repr(runs)):
                c.names_from({"runs": runs})

    def test_model_limit_holds_when_many_ask_at_once(self):   # Iso V7: five at once used to keep five
        import threading as th
        made = []
        def fake_load(path, device):
            time.sleep(0.2); made.append(path)
            return object(), {"data": "shakespeare"}
        old = (tb.load_ckpt, tb.write_text)
        tb.load_ckpt, tb.write_text = fake_load, (lambda *a, **k: ("p", "t"))
        try:
            for k in range(5):
                (self.make_run(f"m{k}") / "final.pt").write_bytes(b"x")
            for k in [k for k in c.cache if isinstance(k, tuple) and k[0] == "model"]:
                c.cache.pop(k)
            threads = [th.Thread(target=c.talk, args=({"run": f"m{k}"},)) for k in range(5)]
            [t.start() for t in threads]; [t.join() for t in threads]
            self.assertEqual(len(made), 5)
            self.assertLessEqual(len([k for k in c.cache if isinstance(k, tuple) and k[0] == "model"]), c.MAX_MODELS)
        finally:
            tb.load_ckpt, tb.write_text = old
            for k in [k for k in c.cache if isinstance(k, tuple) and k[0] == "model"]:
                c.cache.pop(k)


class CopyMeasure(unittest.TestCase):                       # Iso V5: her table, plus the rules Jenn approved
    def test_iso_cases(self):
        for prompt, new, text, want in (
                ("cat", " dog", "scatter dogmatic", 0),
                ("cat", " dog", "cat\n\ndog", 1),
                ("cat ", "dog", "cat dog", 2),
                ("cat", " dog", "cat dog.", 2),
                ("cat", " dog", "cat dog", 2),
                ("cat", " dog\nfish", "cat dog\nfish", 3),
                ("Once", " upon", "once upon", 1),           # capitals count
                ("The", " ca", "The cat", 0)):               # half a word is no word
            n, words, at = tb.longest_copy(prompt, new, tb.copy_corpus(text))
            self.assertEqual(n, want, f"{prompt!r}+{new!r} in {text!r}: got {n} ({words!r})")
            if n:
                self.assertEqual((prompt + new)[at:at + len(words)], words, "the stretch is quoted exactly where it was written")

    def test_must_touch_the_new_part(self):
        n, words, at = tb.longest_copy("Once upon a time", " zzz", tb.copy_corpus("Once upon a time"))
        self.assertEqual(n, 0)


class Fingerprints(unittest.TestCase):                   # Iso #4: setup must read the real files
    def test_real_dataset_matches(self):
        self.assertEqual(st.check(ROOT / "data" / "shakespeare", st.LOCK["shakespeare"]), [])

    def test_fakes_are_caught(self):
        import numpy as np
        want = st.LOCK["shakespeare"]
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            a = t / "only-a-manifest"; a.mkdir(); shutil.copy(ROOT / "data/shakespeare/manifest.json", a)
            self.assertTrue(st.check(a, want))
            b = t / "bad-tokenizer"; shutil.copytree(ROOT / "data/shakespeare", b)
            (b / "tokenizer.json").write_bytes((b / "tokenizer.json").read_bytes()[:-5])
            self.assertIn("tokenizer differs", st.check(b, want))
            d = t / "doctored"; shutil.copytree(ROOT / "data/shakespeare", d)
            arr = np.load(d / "dev.npy"); arr[0] ^= 1; np.save(d / "dev.npy", arr)
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8")); m["splits"]["dev"]["sha256"] = st.sha(arr.tobytes())
            (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
            self.assertTrue(any("dev tokens differ" in x for x in st.check(d, want)))
            e = t / "text-changed"; shutil.copytree(ROOT / "data/shakespeare", e)
            (e / "train.txt").write_text("not Shakespeare", encoding="utf-8")
            self.assertIn("train text differs", st.check(e, want))

    def test_odd_shapes_are_problems_not_crashes(self):         # Iso V3
        import numpy as np
        want = st.LOCK["shakespeare"]
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            a = t / "scalar"; shutil.copytree(ROOT / "data/shakespeare", a)
            np.save(a / "dev.npy", np.array(7, dtype=np.uint16))           # right type, no length at all
            self.assertTrue(any("dev tokens have the wrong shape" in x for x in st.check(a, want)))
            b = t / "manifest-list"; shutil.copytree(ROOT / "data/shakespeare", b)
            (b / "manifest.json").write_text("[1, 2, 3]", encoding="utf-8")
            self.assertIn("its manifest is the wrong shape", st.check(b, want))
            c_ = t / "pickle"; shutil.copytree(ROOT / "data/shakespeare", c_)
            np.save(c_ / "train.npy", np.array([{"x": 1}], dtype=object), allow_pickle=True)
            self.assertIn("train tokens can't be read", st.check(c_, want))

    def test_manifest_numbers_must_match(self):                 # Iso V3: right files, wrong label
        want = st.LOCK["shakespeare"]
        for field, path, value in (("vocabulary size", ("vocab",), 4096), ("train tokens", ("splits", "train", "tokens"), 12),
                                   ("dev documents", ("splits", "dev", "docs"), 1), ("test characters", ("splits", "test", "chars"), 5)):
            with tempfile.TemporaryDirectory() as t:
                d = pathlib.Path(t) / "relabelled"; shutil.copytree(ROOT / "data/shakespeare", d)
                m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
                box = m
                for k in path[:-1]:
                    box = box[k]
                box[path[-1]] = value
                (d / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
                got = st.check(d, want)
                self.assertTrue(any(field in x for x in got), f"{field}: {got}")


class Http(unittest.TestCase):
    """The real request handler, on a spare port, from outside: headers, origins and malformed requests."""

    @classmethod
    def setUpClass(cls):
        import http.server as hs
        hs.ThreadingHTTPServer.allow_reuse_address = False
        cls.srv = hs.ThreadingHTTPServer(("127.0.0.1", 0), c.Handler)   # any free port: a busy 8772 can't make it fail
        cls.port = cls.srv.server_address[1]
        c.PORT = cls.port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); c.PORT = 8770

    def req(self, method, path, body=None, headers=None, raw_length=None):
        h = {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json", **(headers or {})}
        data = json.dumps(body).encode() if body is not None else b""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in h.items(): conn.putheader(k, v)
        conn.putheader("Content-Length", str(len(data) if raw_length is None else raw_length)); conn.endheaders()
        if data: conn.send(data)
        r = conn.getresponse(); out = (r.status, dict(r.getheaders()), r.read()); conn.close(); return out

    def test_page_cannot_be_framed(self):                   # Iso #5
        s, h, _ = self.req("GET", "/")
        self.assertEqual(s, 200); self.assertEqual(h.get("X-Frame-Options"), "DENY")
        self.assertIn("frame-ancestors 'none'", h.get("Content-Security-Policy", ""))

    def test_other_websites_refused(self):                 # Iso #5
        self.assertEqual(self.req("POST", "/api/ping", {}, {"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/ping", {}, {"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.req("POST", "/api/ping", {}, {"Origin": f"http://127.0.0.1:{self.port}", "Sec-Fetch-Site": "same-origin"})[0], 200)
        self.assertEqual(self.req("POST", "/api/ping", {})[0], 200)     # a program on this computer sends no Origin

    def test_wrong_host_refused(self):
        self.assertEqual(self.req("POST", "/api/ping", {}, {"Host": "evil.example"})[0], 404)

    def test_malformed_requests(self):                     # Iso #15
        self.assertEqual(self.req("POST", "/api/ping", None, raw_length=-1)[0], 400)
        self.assertEqual(self.req("POST", "/api/ping", None, raw_length=10_000_000)[0], 413)
        self.assertEqual(self.req("POST", "/api/ping", [1, 2])[0], 400)
        self.assertEqual(self.req("POST", "/api/start", {"size": "1m", "data": "storytime", "set": {"steps": 10.9}})[0], 400)



class LessonStatuses(Sandbox):
    """Jenn's status table, row by row (tests/STATUS_MATRIX.md). Each test name starts with its matrix ID.
    Profiles, setting checks and training are pretend, so this needs no datasets and trains nothing."""

    PROFILES = [dict(id="storyteller", name="Storyteller", kind="good", size="small", data="storytime", set={}),
                dict(id="first-look", name="First Look", kind="good", size="tiny", data="storytime", set={"steps": 300}, locked=True),
                dict(id="bard", name="Bard in Training", kind="good", size="small", data="shakespeare", set={}),
                dict(id="my-mine", name="Mine", kind="mine", size="small", data="storytime", set={"steps": 500}),
                dict(id="hatch", name="Hatchling", kind="good", size="tiny", data="storytime", set={"steps": 300}, auto=True,
                     limits={"sizes": ["tiny"], "steps": [100, 600]})]

    class Proc:
        def __init__(self): self.code = None
        def poll(self): return self.code
        def terminate(self): self.code = -15
        def wait(self, t=None): return self.code

    def setUp(self):
        super().setUp()
        def check(q):
            if q.get("size") not in ("tiny", "small"):
                raise c.Oops("Pick one of the listed sizes.")
            sets = q.get("set") or {}
            if not isinstance(sets, dict):
                raise c.Oops("The settings didn't arrive in a form the classroom understands.")
            return q["size"], q.get("data"), dict(sets)
        def train(folder, *a):
            c.job.update(proc=self.Proc(), run=folder.name)
        for name, fake in (("profiles", lambda: [dict(p) for p in self.PROFILES]), ("check_settings", check), ("_train", train)):
            self.addCleanup(setattr, c, name, getattr(c, name)); setattr(c, name, fake)

    # helpers: every call goes through the same functions the page calls
    def new(self, pid="storyteller", cancel=None):
        return c.lesson_new(dict(profile=pid, cancel=cancel))["lesson"]
    def save(self, L, **kw):
        return c.lesson_save(dict(lesson=L["id"], **kw))["lesson"]
    def choices(self, L, **kw):
        base = dict(size=L["lesson"]["size"], data=L["lesson"]["data"], set=L["lesson"]["set"])
        return dict(base, **kw)
    def status(self, L):
        return c.status_of(c.run_folder(L["id"]))
    def current(self):
        return c.state({})["lesson"]
    def in_progress(self, pid="storyteller"):          # reach See like a model, Continue (A2, Jenn 10:40), then on to Choose the settings
        L = self.save(self.new(pid), page=4)
        L = self.save(L, to="In Progress", action="continue", page=5)
        return self.save(L, page=6)
    def training(self):                                # reach Make a guess, then Start training (A5)
        L = self.save(self.in_progress(), page=9)
        return c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="Random noise")))["lesson"]
    def finish(self, L):
        (c.run_folder(L["id"]) / "summary.json").write_text("{}", encoding="utf-8"); c.job["proc"].code = 0
    def trained(self):                                 # training finished, waiting for Continue (note 61's lock)
        L = self.training(); self.finish(L); return L
    def complete(self):                                # Continue on Watch it learn: the lesson ends at What happened? (A12, note 61)
        return self.save(self.trained(), to="Complete", action="continue")
    def refused(self, call):
        with self.assertRaises(c.Oops):
            call()

    def clear(self):
        """End the current lesson directly, so one test can try several starting points."""
        L = self.current()
        if L:
            c.write_status(c.run_folder(L["id"]), dict(c.status_of(c.run_folder(L["id"])), status="Canceled", reason="test"))
        c.job.update(proc=None, run=None)

    # ---- A. changes that must happen ----
    def test_A1_pick_a_lesson_starts_it(self):
        L = self.new()
        self.assertEqual((L["status"], L["page"]), ("Started", 2))
        self.assertEqual(self.current()["id"], L["id"])
        self.assertEqual(c.state({})["runs"][0]["status"]["status"], "Started")        # F1: listed from Started on, untrained

    def test_A2_continue_on_see_like_a_model(self):
        self.assertEqual(self.in_progress()["status"], "In Progress")

    def test_A3_A6_leaving_pauses_and_remembers(self):
        self.assertEqual(self.save(self.new(), to="Paused")["paused_from"], "Started")
        self.clear()
        self.assertEqual(self.save(self.in_progress(), to="Paused")["paused_from"], "In Progress")

    def test_A4_A8_A11_picking_a_lesson_cancels_the_current_one(self):
        for get in (self.new, self.in_progress, lambda: self.save(self.new(), to="Paused")):
            for pid in ("storyteller", "bard"):              # A4a the same lesson, A4b another one
                self.clear()
                old = get(); new = self.new(pid, cancel=old["id"])
                self.assertEqual((self.status(old)["status"], self.status(old)["reason"]), ("Canceled", "new_lesson"))
                self.assertEqual((new["status"], self.current()["id"], new["lesson"]["profile"]), ("Started", new["id"], pid))

    def test_A5_start_training(self):
        L = self.training()
        self.assertEqual((L["status"], L["page"], c.running()), ("In Training", 10, L["id"]))
        self.assertEqual(c.read(c.run_folder(L["id"]) / "lesson.json")["guess"], "Random noise")

    def test_A7_start_over(self):
        L = self.save(self.in_progress(), to="Canceled")
        self.assertEqual((L["status"], L["reason"], self.current()), ("Canceled", "start_over", None))

    def test_A9_A10_back_from_paused_is_what_it_was(self):
        # Coming back by an earlier page keeps the last page reached (Jenn, 17:39): Started had reached Meet the data,
        # so page 3 is new ground; In Progress had reached Choose the settings, so rereading page 3 doesn't move it back.
        for get, was, place in ((self.new, "Started", 3), (self.in_progress, "In Progress", 6)):
            self.clear()
            L = self.save(self.save(get(), to="Paused"), to=was, page=3)
            self.assertEqual((L["status"], L["paused_from"], L["page"]), (was, None, place))

    def test_A12_continue_after_training(self):
        L = self.complete()
        self.assertEqual((L["status"], self.current()), ("Complete", None))

    def test_A13_stop_cancels(self):
        L = self.training()
        self.assertTrue(c.stop(dict(run=L["id"]))["stopped"])
        self.assertEqual((self.status(L)["status"], self.status(L)["reason"], self.current()), ("Canceled", "stopped", None))

    def test_A14_training_breaks_off(self):
        L = self.training(); c.job["proc"].code = 1                      # the program ended, no finished model
        self.assertIsNone(self.current())
        self.assertEqual((self.status(L)["status"], self.status(L)["reason"]), ("Canceled", "broke_down"))

    def test_A14_seen_by_the_watching_page(self):
        L = self.training(); c.job["proc"].code = 1
        self.assertEqual(c.run_info(dict(run=L["id"]))["status"]["status"], "Canceled")

    def test_A15_classroom_closed_during_training(self):
        L = self.training(); c.job.update(proc=None, run=None)            # what a fresh start of the classroom knows
        self.assertIsNone(self.current())
        self.assertEqual(self.status(L)["reason"], "closed")

    def test_A16_old_wrapping_up_and_not_complete_read_as_complete(self):   # note 61: those statuses are gone
        for old in ("Wrapping Up", "Not Complete"):
            self.clear(); L = self.trained(); f = c.run_folder(L["id"]); c.job.update(proc=None, run=None)
            c.write_status(f, dict(c.status_of(f), status=old, page=11))
            self.assertEqual((self.status(L)["status"], self.current()), ("Complete", None))
            self.assertEqual(next(r for r in c.state({})["runs"] if r["run"] == L["id"])["status"]["status"], "Complete")
            self.refused(lambda: self.save(L, to="Complete", action="continue"))      # it isn't the current lesson any more
        f = self.make_run("old-wrap-no-model"); c.write_status(f, dict(status="Wrapping Up", page=11))
        self.assertEqual(c.status_of(f)["status"], "Canceled")                       # no finished model: it can't be Complete

    # ---- B. changes that must not happen ----
    def test_B1_no_training_from_started(self):
        L = self.new()
        self.refused(lambda: c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="Random noise"))))
        self.refused(lambda: self.save(L, to="In Training"))
        self.assertEqual(self.status(L)["status"], "Started")

    def test_B4_nothing_new_while_frozen(self):
        for get in (self.training, self.trained):
            self.clear(); L = get()
            self.refused(lambda: self.new("bard", cancel=L["id"]))
            self.refused(lambda: self.new("bard"))
            self.assertEqual(self.current()["id"], L["id"])

    def test_B6_no_complete_before_training_finishes(self):
        L = self.training()
        self.refused(lambda: self.save(L, to="Complete", action="continue"))   # Continue can't end it before the model has finished
        self.refused(lambda: self.save(L, to="Complete"))
        self.refused(lambda: self.save(L, to="Canceled"))                 # only Stop cancels training
        self.refused(lambda: self.save(L, to="Paused"))                   # B5: leaving Watch it learn pauses nothing
        self.assertEqual(self.status(L)["status"], "In Training")

    def test_B7_stop_after_training_finished_does_nothing(self):
        L = self.training(); self.finish(L)
        self.assertFalse(c.stop(dict(run=L["id"]))["stopped"])
        self.assertEqual(self.current()["status"], "In Training")

    def test_B8_B9_a_finished_model_waits_for_continue(self):        # note 61's lock: Continue is the only way on
        L = self.trained()
        for to in ("Canceled", "Paused", "Started", "In Progress", "Wrapping Up", "Not Complete"):
            self.refused(lambda: self.save(L, to=to))
        self.refused(lambda: self.save(L, page=11))                              # no page past Watch it learn
        self.refused(lambda: self.new("bard", cancel=L["id"]))
        self.assertEqual((self.current()["status"], self.save(L, page=3)["page"]), ("In Training", 10))

    def test_B10_paused_resumes_only_what_it_was(self):
        L = self.save(self.new(), to="Paused")
        for to in ("In Progress", "Canceled", "In Training", "Complete"):
            self.refused(lambda: self.save(L, to=to))

    def test_B11_finished_entries_never_change(self):
        L = self.save(self.in_progress(), to="Canceled")
        for kw in (dict(to="In Progress"), dict(page=3), dict(choices=self.choices(L))):
            self.refused(lambda: self.save(L, **kw))
        done = self.complete()
        self.refused(lambda: self.save(done, to="In Training"))

    def test_B12_choices_locked_from_in_training_on(self):
        for get in (self.training, self.trained, lambda: self.save(self.new(), to="Paused")):
            self.clear(); L = get()
            self.refused(lambda: self.save(L, choices=self.choices(L, size="tiny")))
        self.clear(); L = self.new()
        self.assertEqual(self.save(L, choices=self.choices(L, size="tiny"))["lesson"]["size"], "tiny")

    def test_B13_first_look_keeps_its_settings(self):
        L = self.new("first-look")
        self.refused(lambda: self.save(L, choices=self.choices(L, size="small")))
        self.refused(lambda: self.save(L, choices=self.choices(L, set={"steps": 900})))
        self.assertEqual(self.save(L, choices=self.choices(L, guess="Random noise"))["lesson"]["guess"], "Random noise")

    def test_B15_reading_never_changes_a_status(self):
        L = self.in_progress()
        for _ in range(3):
            c.state({}); c.run_info(dict(run=L["id"]))
        self.assertEqual(self.status(L)["status"], "In Progress")

    def test_B17_current_lesson_cannot_be_deleted(self):
        L = self.new()
        self.refused(lambda: c.delete_runs(dict(runs=[L["id"]])))
        self.clear()
        self.assertEqual(c.delete_runs(dict(runs=[L["id"]]))["moved"], [L["id"]])
        c.restore_run(dict(runs=[L["id"]]))
        self.assertEqual(self.status(L)["status"], "Canceled")             # F4: Restore keeps the status

    def test_B18_an_old_tab_cannot_change_a_newer_lesson(self):
        old = self.new(); new = self.new("bard", cancel=old["id"])
        self.refused(lambda: self.save(old, to="In Progress"))
        self.refused(lambda: self.new("storyteller"))                       # no cancel named: the page didn't ask
        self.refused(lambda: self.new("storyteller", cancel=old["id"]))     # names the wrong lesson
        self.assertEqual(self.current()["id"], new["id"])

    # ---- F and the rest ----
    def test_F5_runs_from_before_statuses(self):
        done = self.make_run("old-finished"); (done / "summary.json").write_text("{}", encoding="utf-8")
        self.make_run("old-stopped")
        got = {r["run"]: r["status"] for r in c.state({})["runs"]}
        self.assertEqual((got["old-finished"]["status"], got["old-stopped"]["status"]), ("Complete", "Canceled"))
        self.assertTrue(got["old-finished"]["old"]); self.assertIsNone(self.current())

    def test_pages_are_checked(self):
        L = self.new()
        for pg in (1, 13, True, "3", 2.5, None, 5, 6, 9):  # 5, 6 and 9: past See like a model while Started (B1, Jenn 10:40)
            self.refused(lambda: self.save(L, page=pg))
        self.assertEqual(self.save(L, page=4)["page"], 4)
        self.refused(lambda: self.save(L, action="sideways"))

    # ---- Iso's round 3 (2026-12-24): each test reproduces her finding and checks it can't happen any more ----
    def test_R3_1_B1_started_cannot_save_a_later_page(self):          # her first probe: page 9 while Started
        L = self.new("storyteller")
        self.refused(lambda: self.save(L, page=9))
        self.assertEqual((self.status(L)["status"], c.reach(self.status(L))), ("Started", 2))

    def test_R3_1_A2_only_continue_from_see_like_a_model(self):
        L = self.new()
        self.refused(lambda: self.save(L, to="In Progress", page=5))                      # no Continue: the sidebar, a stale tab
        self.refused(lambda: self.save(L, to="In Progress", action="continue", page=5))   # Continue, but See like a model never reached
        L = self.save(L, page=4)
        self.assertEqual(self.save(L, to="In Progress", action="continue", page=5)["status"], "In Progress")

    def test_R3_1_A12_needs_continue(self):
        L = self.trained()
        self.refused(lambda: self.save(L, to="Complete"))                                  # no Continue: the sidebar, a stale tab
        self.refused(lambda: self.save(L, to="Complete", action="continue", page=11))      # a page that isn't the lesson's any more
        self.assertEqual(self.save(L, to="Complete", action="continue")["status"], "Complete")

    def test_R3_1_B18_E1_a_stale_page_never_moves_your_place(self):     # her second probe: page 3 during training
        L = self.training()
        self.assertEqual(self.save(L, page=3)["page"], 10)                    # rereading: your place stays on Watch it learn
        self.refused(lambda: self.save(L, page=11))                           # past where In Training can be
        self.assertEqual(c.reach(self.status(L)), 10)

    def test_R3_1_E1_paused_keeps_its_place(self):                         # her third probe: a page save while Paused
        L = self.save(self.save(self.in_progress(), page=8), to="Paused")
        self.refused(lambda: self.save(L, page=9))
        self.assertEqual((self.status(L)["status"], c.reach(self.status(L))), ("Paused", 8))
        self.assertEqual(self.save(L, to="In Progress", page=3)["page"], 8)  # coming back: the last page you reached

    def test_E1_last_page_reached_not_the_page_you_reread(self):          # Jenn's decision, 17:39
        L = self.save(self.new(), page=4)
        self.assertEqual(self.save(L, page=2)["page"], 4)

    def test_R3_1_old_lessons_land_inside_their_status(self):             # saved before this rule: page 3 while In Progress
        L = self.in_progress(); f = c.run_folder(L["id"])
        c.write_status(f, dict(c.status_of(f), page=3))
        self.assertEqual(self.current()["page"], 5)                         # In Progress starts at Choose a size (Jenn, 10:40)

    def test_A5_training_starts_only_from_make_a_guess(self):
        L = self.in_progress()
        self.refused(lambda: c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="Random noise"))))
        self.assertIsNone(c.running())

    # Just Watch (2026-12-25): the same steps as any lesson, but no guess, and only for a lesson whose settings are fixed
    def test_JW1_just_watch_trains_without_a_guess(self):
        L = c.lesson_new(dict(profile="first-look", mode="watch"))["lesson"]
        L = self.save(self.save(self.save(L, page=4), to="In Progress", action="continue"), page=9)
        L = c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="")))["lesson"]
        self.assertEqual((L["status"], L["page"], L["lesson"]["guess"]), ("In Training", 10, ""))
        self.assertEqual(L["lesson"]["name"], "Watch First: First Look")

    def test_JW1b_test_runs_still_start_with_TEST(self):                # Delete all test runs looks for "TEST: " first
        L = c.lesson_new(dict(profile="first-look", mode="watch", test=True))["lesson"]
        self.assertEqual(L["lesson"]["name"], "TEST: Watch First: First Look")

    def test_JW1c_model_workshop_is_named_and_needs_no_guess(self):
        L = c.lesson_new(dict(profile="first-look", mode="quick"))["lesson"]
        self.assertEqual((L["lesson"]["name"], L["lesson"]["auto"]), ("Model Workshop: First Look", "quick"))
        L = self.save(self.save(self.save(L, page=4), to="In Progress", action="continue"), page=9)
        self.assertEqual(c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="")))["lesson"]["status"], "In Training")

    def test_JW1d_unknown_modes_refused(self):
        for m in ("auto", True, "Watch", "", ["watch"], {"watch": 1}):
            self.refused(lambda: c.lesson_new(dict(profile="first-look", mode=m)))
        self.assertIsNone(self.current())

    def test_JW2_other_lessons_still_need_a_guess(self):
        L = self.save(self.in_progress("first-look"), page=9)
        self.refused(lambda: c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess=""))))
        self.assertIsNone(c.running())

    def test_JW3_just_watch_only_with_fixed_settings(self):
        self.refused(lambda: c.lesson_new(dict(profile="storyteller", mode="watch")))
        self.assertIsNone(self.current())

    def test_JW4_just_watch_still_needs_make_a_guess(self):             # no shortcut past the status rules
        L = c.lesson_new(dict(profile="first-look", mode="watch"))["lesson"]
        self.refused(lambda: c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess=""))))
        self.assertIsNone(c.running())

    # Watch First keeps only its newest finished run (Jenn, 2026-12-27 11:06: "so it can be used for comparison")
    def watch_done(self, test=False):
        self.clear()
        L = c.lesson_new(dict(profile="first-look", mode="watch", test=test or None))["lesson"]
        L = self.save(self.save(self.save(L, page=4), to="In Progress", action="continue"), page=9)
        L = c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="")))["lesson"]
        self.finish(L)
        return c.lesson_save(dict(lesson=L["id"], to="Complete", action="continue"))

    def test_JW9_only_the_newest_watch_first_run_is_kept(self):
        old = self.watch_done()["lesson"]
        self.clear(); canceled = c.lesson_new(dict(profile="first-look", mode="watch"))["lesson"]; self.clear()
        self.clear(); other = self.complete()                                   # a Storyteller lesson: never touched
        got = self.watch_done(); new = got["lesson"]
        self.assertEqual(sorted(got["tidied"]), sorted([old["id"], canceled["id"]]))
        runs = {r["run"] for r in c.state({})["runs"]}
        self.assertEqual([x in runs for x in (old["id"], canceled["id"], other["id"], new["id"])], [False, False, True, True])
        self.assertTrue({old["id"], canceled["id"]} <= {x["run"] for x in c.trash_items()})   # in the trash, so Restore works
        test = self.watch_done(test=True)                                       # a TEST run never tidies a real one
        self.assertEqual(test["tidied"], [])
        self.assertIn(new["id"], {r["run"] for r in c.state({})["runs"]})
        c.restore_run(dict(runs=[old["id"]]))                                   # a restored older run stays only until the next finish (Jenn, 12:47)
        self.assertIn(old["id"], {r["run"] for r in c.state({})["runs"]})
        self.assertIn(old["id"], self.watch_done()["tidied"])

    # Hatchling (2026-12-27, note 66): unlocked within its limits; Watch First and Model Workshop may use it and keep it fixed
    def test_LIM1_hatchling_changes_inside_its_limits(self):
        L = self.new("hatch")
        L = self.save(L, choices=self.choices(L, set={"steps": 600}))
        self.assertEqual(L["lesson"]["set"], {"steps": 600})

    def test_LIM2_hatchling_refuses_a_size_or_setting_outside_them(self):
        L = self.new("hatch")
        for ch in (dict(size="small"), dict(set={"steps": 601}), dict(set={"steps": 99})):
            self.refused(lambda: self.save(L, choices=self.choices(L, **ch)))
        self.assertEqual(c.read(c.run_folder(L["id"]) / "lesson.json")["set"], {"steps": 300})

    def test_LIM3_a_saved_profile_cant_lift_the_limits(self):           # my-mine: same dataset, size small
        L = self.new("hatch")
        self.refused(lambda: self.save(L, choices=self.choices(L, profile="my-mine", size="small", set={})))
        got = self.save(L, choices=self.choices(L, profile="my-mine", size="tiny", set={"steps": 500}))
        self.assertEqual((got["lesson"]["profile"], got["lesson"]["limits"]["sizes"]), ("my-mine", ["tiny"]))

    def test_LIM4_limits_hold_at_start_too(self):
        L = self.save(self.in_progress("hatch"), page=9)
        self.refused(lambda: c.start_lesson(dict(lesson=L["id"], **self.choices(L, size="small", guess="Words"))))
        self.assertIsNone(c.running())

    def test_JW3b_watch_first_uses_an_auto_lesson_and_keeps_it_fixed(self):
        L = c.lesson_new(dict(profile="hatch", mode="watch"))["lesson"]
        self.assertEqual((L["lesson"]["name"], L["lesson"]["locked"], L["lesson"]["limits"]), ("Watch First: Hatchling", True, None))
        self.refused(lambda: self.save(L, choices=self.choices(L, set={"steps": 200})))

    # Start clean (2026-12-25), from Welcome Back: before training, or once the model has finished; never while it trains
    def test_SC1_start_clean_cancels_a_lesson_before_training(self):
        for make in (lambda: self.new(), lambda: self.in_progress(), lambda: self.save(self.new(), to="Paused")):
            self.clear(); L = make()
            got = c.lesson_start_clean(dict(lesson=L["id"]))["lesson"]
            self.assertEqual((got["status"], self.status(L)["reason"]), ("Canceled", "start_clean"))
            self.assertIsNone(self.current())

    def test_SC2_start_clean_refused_once_training_has_started(self):
        L = self.training()
        self.refused(lambda: c.lesson_start_clean(dict(lesson=L["id"])))
        self.assertEqual(self.status(L)["status"], "In Training")

    def test_ISO_020_02_no_test_route_run_beside_a_lesson_in_training(self):   # Iso's report on c5e61bf
        L = self.trained()                                                  # at the lock
        q = dict(profile="first-look", size="tiny", data="storytime", set={}, name="NON-TEST bypass")
        self.refused(lambda: c.start(dict(q)))
        self.save(L, to="Complete", action="continue")
        self.assertTrue(c.start(dict(q))["run"])                           # after Continue the test route works again

    def test_ISO_020_04_a_damaged_old_watch_first_record_never_breaks_continue(self):
        old = self.watch_done()["lesson"]
        bad = tb.RUNS / "class-first-look-damaged"; bad.mkdir()
        (bad / "lesson.json").write_text(json.dumps(dict(name="Watch First: Damaged", auto="watch", started=time.time())), encoding="utf-8")
        (bad / "status.json").write_text("{", encoding="utf-8")
        got = self.watch_done()                                                # Continue succeeds
        self.assertEqual((got["lesson"]["status"], got["tidied"]), ("Complete", [old["id"]]))
        self.assertTrue(bad.exists())                                          # the damaged record is kept, not trashed

    def test_ISO_020_05_only_a_readable_finished_status_is_tidied(self):   # Iso's retest of e224fa0
        for i, content in enumerate(("[]", "null", '{"status": "UNKNOWN"}', '"Complete"', "{", None)):   # None: no status.json at all
            old = self.watch_done()["lesson"]
            bad = tb.RUNS / f"class-first-look-odd-{i}"; bad.mkdir()
            (bad / "lesson.json").write_text(json.dumps(dict(name="Watch First: Odd", auto="watch", started=time.time())), encoding="utf-8")
            if content is not None:
                (bad / "status.json").write_text(content, encoding="utf-8")
            got = self.watch_done()
            self.assertEqual(got["lesson"]["status"], "Complete", content)
            self.assertIn(old["id"], got["tidied"], content)                  # the healthy old run still goes
            self.assertNotIn(bad.name, got["tidied"], content)
            self.assertTrue(bad.exists(), content)                             # the odd one is kept

    def test_SC2b_start_clean_refused_at_the_lock(self):              # Iso's review (Jenn, 2026-12-27 12:47): the lock holds on the server
        L = self.trained()
        self.refused(lambda: c.lesson_start_clean(dict(lesson=L["id"])))
        self.assertEqual(self.status(L)["status"], "In Training")
        self.assertEqual(self.save(L, to="Complete", action="continue")["status"], "Complete")   # Continue still ends it

    def test_SC3_start_clean_needs_the_current_lesson(self):
        L = self.new()
        self.refused(lambda: c.lesson_start_clean(dict(lesson="class-not-mine")))
        self.assertEqual(self.status(L)["status"], "Started")

    def test_R3_2_B13_first_look_cannot_switch_to_an_unlocked_profile(self):
        L = self.new("first-look")                                          # my-mine: saved by you, same dataset, unlocked
        self.refused(lambda: self.save(L, choices=self.choices(L, profile="my-mine", size="small", set={})))
        got = c.read(c.run_folder(L["id"]) / "lesson.json")
        self.assertEqual((got["profile"], got["locked"], got["size"]), ("first-look", True, "tiny"))

    def test_R3_3_a_broken_saved_profile_keeps_your_lesson(self):
        self.PROFILES.append(dict(id="my-broken", name="Broken", kind="mine", size="huge", data="storytime", set={}))
        self.addCleanup(self.PROFILES.pop)
        L = self.in_progress()
        self.refused(lambda: self.new("my-broken", cancel=L["id"]))
        self.assertEqual((self.current()["id"], self.status(L)["status"]), (L["id"], "In Progress"))

    def test_R3_3_a_failed_write_puts_the_old_lesson_back(self):
        L = self.in_progress(); before = sorted(p.name for p in tb.RUNS.iterdir()); real = c.write_status
        def flaky(folder, st):
            if st.get("status") == "Started":
                raise OSError("pretend the disk is full")
            return real(folder, st)
        self.addCleanup(setattr, c, "write_status", real); c.write_status = flaky
        with self.assertRaises(OSError):
            self.new("bard", cancel=L["id"])
        c.write_status = real
        self.assertEqual((self.current()["id"], self.status(L)["status"]), (L["id"], "In Progress"))
        self.assertEqual(sorted(p.name for p in tb.RUNS.iterdir()), before)   # no half-made lesson left behind

    def test_R3_3_training_that_its_lesson_cannot_record_is_stopped(self):
        L = self.save(self.in_progress(), page=9); real = c.write_status
        def flaky(folder, st):
            if st.get("status") == "In Training":
                raise OSError("pretend the disk is full")
            return real(folder, st)
        self.addCleanup(setattr, c, "write_status", real); c.write_status = flaky
        with self.assertRaises(OSError):
            c.start_lesson(dict(lesson=L["id"], **self.choices(L, guess="Random noise")))
        c.write_status = real
        self.assertIsNone(c.running())
        self.assertEqual(self.status(L)["status"], "In Progress")

    def test_R3_5_B7_too_late_to_stop(self):                               # summary written, program still tidying up
        L = self.training(); (c.run_folder(L["id"]) / "summary.json").write_text("{}", encoding="utf-8")
        self.assertEqual(c.stop(dict(run=L["id"])), dict(stopped=False, finished=True))
        self.assertIsNone(c.job["proc"].code)                                 # not killed
        self.assertEqual(self.status(L)["status"], "In Training")

    def test_R3_5_a_stop_that_times_out_cancels_nothing(self):
        L = self.training()
        class Stuck:
            def poll(self): return None
            def terminate(self): pass
            def kill(self): pass
            def wait(self, t=None): raise subprocess.TimeoutExpired("train", t)
        c.job["proc"] = Stuck()
        self.refused(lambda: c.stop(dict(run=L["id"])))
        self.assertEqual(self.status(L)["status"], "In Training")             # truthful: it's still training

    def test_R2_2_writes_never_use_a_predictable_temporary_name(self):
        L = self.new(); f = c.run_folder(L["id"])
        (f / "status.json.tmp").write_text("keep me", encoding="utf-8")       # the old fixed name: a planted link would sit here
        self.save(L, page=3)
        self.assertEqual((f / "status.json.tmp").read_text(encoding="utf-8"), "keep me")
        self.assertEqual(c.status_of(f)["page"], 3)
        self.assertEqual([p.name for p in f.iterdir() if p.name.endswith(".tmp") and p.name != "status.json.tmp"], [])

    def test_a_saved_profile_can_take_the_lesson_over(self):     # Save training profile on Review your choices
        L = self.in_progress()
        L = self.save(L, choices=self.choices(L, profile="my-mine", set={"steps": 500}))
        self.assertEqual((L["lesson"]["profile"], L["lesson"]["name"]), ("my-mine", "Mine"))
        self.refused(lambda: self.save(L, choices=self.choices(L, profile="bard")))   # not saved from it, and another dataset

    def test_two_unfinished_lessons_newest_wins(self):           # only possible by moving folders by hand
        a = self.new(); self.clear(); b = self.new()
        c.write_status(c.run_folder(a["id"]), dict(status="Started", created=1))
        self.assertEqual(self.current()["id"], b["id"])
        self.assertEqual(self.status(a)["status"], "Canceled")

    def test_self_test_lessons_are_named_TEST(self):
        self.assertEqual(c.lesson_new(dict(profile="storyteller", test=True))["lesson"]["lesson"]["name"], "TEST: Storyteller")
        self.clear()
        self.assertEqual(c.lesson_new(dict(profile="storyteller", test="yes"))["lesson"]["lesson"]["name"], "Storyteller")

    def test_ordered_by_when_picked(self):
        a = self.new(); self.save(a, to="Paused"); b = self.new(cancel=a["id"])
        time.sleep(0.01); self.save(b, choices=self.choices(b, guess="x"))    # a later save doesn't move it
        self.assertEqual([r["run"] for r in c.state({})["runs"]][:2], [b["id"], a["id"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
