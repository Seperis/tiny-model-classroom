# Testing the Tiny Model Classroom

Four sets of tests, one button to run them all.

## The quick way

1. Open the classroom as usual (double-click **Open Classroom.bat**, keep the black window open).
2. Double-click **tests\Run Tests.bat**.
3. When it asks *"Also train each active lesson once?"*, press Enter for yes, or type `n` to skip training.
4. A browser tab opens and clicks through the classroom by itself. **Leave that tab alone** until the panel in its corner says *Self-test finished*.
5. Press any key in the black test window. The report opens.

All of it takes about 5 minutes with training, and about 3 without.
The report is **tests\results\REPORT-latest.md**. Every run also leaves a dated copy, so you can compare runs.

**PASS** means fine. **FAIL** means something to fix, and the line says what. **INCOMPLETE** means nothing failed but something didn't run (for example, you skipped training), so it isn't a pass. Inside a set, **SKIP** means one check couldn't run here: a missing tool, or no test runs to compare.

## The four sets

| Set | File | Time | What it checks | Changes anything? |
|---|---|---|---|---|
| File and server checks | `check_files.py` | under 1 minute | Code syntax, CSS validity, the style-guide rules (colors only from the scheme, font sizes only from the scale, no stray inline styles), wording rules (sentence-case slide-out questions, no "recipe"), accessibility rules (named tooltips, alt text on every graphic, progress bar in words), the lessons file and switches, and whether the running classroom answers | No |
| Safety tests | `test_server.py` | a few seconds | Every lesson status change in `STATUS_MATRIX.md` that must or must not happen, plus the protections around your files and the server: run names and folder links that try to escape the classroom, Delete, Restore and Empty trash, Stop naming its run, settings that aren't real numbers, data fingerprints catching a doctored dataset, and the server refusing other websites, oversized requests and being framed | No. It works on a private copy in a temporary folder, on any free port |
| Lesson training test | `test_lessons.py` | about 2 minutes | Trains every active lesson for real, checks that loss went down, that there are exam scores and writing samples, and that *Talk to it* answers | Adds 3 runs named **TEST: …** to Run history |
| Browser self-test | `selftest.js` | about 4 minutes | Opens every page for every active lesson: titles, sideways scrolling, leaked code, empty fields; the tour pins (no overlaps, nothing covered); accessibility on every page; and, for each finished TEST run, that every number on screen matches what the server recorded. It also presses *Let it write*. Then it clicks through the lesson statuses like a student (STATUS_MATRIX rows, by ID), training one First Look lesson, and is skipped if you have a lesson of your own going. Keep its tab in front: Chrome slows down tabs that are behind others. | Makes a few lessons named **TEST: …**, then moves them to the trash (restorable) |

## Running one set on its own

From the classroom's top folder, using the classroom's Python:

```
.venv\Scripts\python.exe tests\check_files.py
.venv\Scripts\python.exe -m unittest -v tests.test_server
.venv\Scripts\python.exe tests\test_lessons.py
```

For the browser self-test alone, open **http://127.0.0.1:8770/?selftest** in your browser.

## Things to know

- **The classroom must be open** for the file checks, the training test and the browser test. The tests refuse to start while a model is training. The safety tests don't need it: they start their own private classroom.
- **Each browser test has its own ID.** Run Tests.bat waits for the report with that ID, so an old report is never mistaken for a new one. If the browser test stops partway, its report says **INCOMPLETE**, and that counts as a fail.
- **After the classroom's own code changes, restart it** (close the black window, double-click Open Classroom.bat again). Otherwise the tests talk to the old version. If you see `/selftest.js loads: FAIL (404)`, this is why.
- **Node.js** is needed for two checks: code syntax and CSS validity. Without it those two say SKIP. Install it from nodejs.org if you want them.
- **Test runs pile up** in Run history as *TEST: First Look* and so on. They're real runs in the `runs` folder and safe to delete there.
- The browser test compares the screen with the **newest** TEST run of each lesson. If you skipped training and there are no TEST runs yet, that part says SKIP.

## Adding a test

- **A rule about the files** (a word to ban, a new style rule): add a `check("what it checks", condition, "detail")` line to `check_files.py`, in the section it belongs to.
- **Something you'd see on a page**: add a `check(...)` line to `selftest.js`, in the section it belongs to. The page's own functions (`go`, `choose`, `api`, `STEPS`) are all available there.
- Name each check as a plain statement of what should be true, like *"every graphic has alt text"*, so a FAIL reads as the problem.

## One more tool: check_profiles.py

Trains **every** lesson in `app\profiles.json` once, all nine, including the switched-off and Broken on Purpose ones, straight through the training engine, and prints what each one wrote. Nothing passes or fails automatically: you read the output and judge whether each lesson shows what it promises. Use it before switching a lesson on. It takes much longer than the other tests.

```n.venv\Scripts\python.exe tests\check_profiles.py              every lesson
.venv\Scripts\python.exe tests\check_profiles.py too-fast     just one, by its id
```

To point any test at a second copy of the classroom, set `TMC_URL` first, e.g. `set TMC_URL=http://127.0.0.1:8771`.
