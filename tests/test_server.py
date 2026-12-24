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


if __name__ == "__main__":
    unittest.main(verbosity=2)
