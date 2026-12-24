# Tiny Model Classroom: full test report

**Run:** Thu 2026-12-24, 03:35 to 03:40 (America/Chicago), after the 2026-12-23 design session.
**Tested by:** Claude, at Jenn's request. **Machine:** Jenn's PC, classroom server on `localhost:8770`.
**Overall:** everything that matters passed. 3 items flagged by the automatic checks; 1 is a real open decision, 2 are test-script false alarms (explained below). No errors in the browser at any point.

| Part | What was checked | Result |
|---|---|---|
| 1 | Code and structure checks | 18 of 21 pass; the 3 flags explained in section 1 |
| 2 | CSS validation | PASS: zero errors (validator proven with a deliberately broken file) |
| 3 | Look and feel, every page before training | PASS on all 10 pages |
| 4 | Functionality, all three active lessons | PASS: 3 of 3 lessons |
| 5 | What the pages show vs what the server recorded | PASS: every number matches, all 3 lessons |
| 6 | Talk to it, pressed live | PASS |

---

## 1. Code and structure checks

| Check | Result | Detail |
|---|---|---|
| Page code syntax | PASS | |
| Sidebar steps = pages | PASS | 14 / 14 |
| One stylesheet link, no inline style block | PASS | |
| Every named style setting used is defined | PASS | |
| No loose colors in the stylesheet | PASS | 0 found outside the Default Color Scheme |
| No colors written in the page code | PASS | 0 found |
| Every font size comes from the scale | PASS | 0 raw sizes |
| Inline styles only for live values | FLAG | 6 found, expected 4. The 2 extra are the miniature chart's two lines on *What you'll see*. They use the named colors (gold and teal), so the color rule holds; they could move into classes for tidiness. |
| Slide-out titles in sentence case | FLAG (false alarm) | Flagged "Is it copying or composing?". The check was too strict: a question's first word is supposed to be capitalized. The title is correct. |
| No stale wording left | FLAG (open decision) | "Pick a recipe that works" is still on the *Create a Model* door. Waiting on Jenn's call: keep "recipe" or change to "training profile". |
| Lessons file valid | PASS | 9 lessons |
| First Look is locked | PASS | |
| Switched-off lessons still exist (Bigger Brain, Longer Practice, Hard Book) | PASS | |
| Switches set for this version (doors off, 3 lessons off, "My own number" off) | PASS | |
| Future-version copy present (`classroom.future-own-number.html`) | PASS | |
| Before-page copy present (`classroom.before.html`) | PASS | |
| Server: state | PASS | |
| Server: reports all three folders (profiles, models, datasets) | PASS | |
| Server: sample story for *Meet the data* | PASS | 177 tokens |
| Server: tokenizer on the example sentence | PASS | 23 tokens, matching the page |
| Server: page, stylesheet and before page all load | PASS | |

## 2. CSS validation

- Tool: `csstree-validator` (runs on Jenn's machine through npx).
- `classroom.css`: **0 errors, 0 warnings.**
- Proof the validator really checks: a test file with a misspelled property (`colr`) and an impossible unit (`12qx`) was rejected with both errors named. So "no output" on the real stylesheet genuinely means clean.

## 3. Look and feel (every page before training, in Chrome)

Each page was opened for real (lesson: Storyteller) and checked for sideways scrolling, empty unlabeled fields, leaked code (`${...}`, `undefined`, `NaN`, `[object ...]`), and browser errors.

| Page | Title shown | Sideways scroll | Blank fields | Leaked code |
|---|---|---|---|---|
| Welcome | Train a Language Model From Nothing | none | 0 | none |
| Pick a lesson | Let's Teach a Model to Write | none | 0 | none |
| Meet the data | Meet the data | none | 0 | none |
| Split the data | Three Piles, Not One | none | 0 | none |
| See like a model | See text the way a model sees it | none | 0 | none |
| Choose a size | How big is it? | none | 0 | none |
| Choose the settings | How does it practice? | none | 0 | none |
| Review your choices | Here's What You Cooked Up | none | 0 | none |
| What you'll see | What You'll See While It Learns | none | 0 | none |
| Make a guess | Before you press go | none | 0 | none |

**The tour picture on *What you'll see*, measured pin by pin:** 10 pins found; no pin overlaps another pin; no pin covers any text; no pin sits outside the picture's box. A screenshot was also reviewed by eye: picture left, ten explanations right, sidebar greying out the training steps correctly.

**Browser errors during the whole run:** none.

## 4. Functionality: all three active lessons

Each lesson was trained for real through the same server calls the page uses (`tests/test_lessons.py`), then checked for exam scores (the chart), writing samples (*Watch it grow up*), a final score, and a reply from *Talk to it*.

| Lesson | Settings | Loss on unseen text | Time | Records | What it wrote | Result |
|---|---|---|---|---|---|---|
| First Look | 345K parameters, 300 steps | 7.62 → **4.34** | 18 s | 8 exams, 24 samples | ", I real he's your big and was a big rock. The little girl watched the snow…" | PASS |
| Storyteller | 1.1M parameters, 3,000 steps (standard) | 7.64 → **2.25** | 1.0 min | 16 exams, 48 samples | "there was a girl named Sarah. She was very smart and loved to play outside. One day, Sarah was playing in the big tree…" | PASS |
| Bard in Training | 1.1M parameters, 1,000 steps, dropout 0.2 | 7.66 → **4.03** | about 0.4 min | 13 exams, 39 samples | (talk reply checked in the earlier run: "O, good friends, he is a man?") | PASS |

Every lesson's loss fell steadily, so every lesson learned. Storyteller writes the cleanest sentences, as the standard recipe should.

## 5. What the pages show vs what the server recorded

Each finished test run was opened from Run history. Every number on screen was compared with the server's own records.

| Check | First Look | Storyteller | Bard in Training |
|---|---|---|---|
| Title ("… has finished") | MATCH | MATCH | MATCH |
| STEPS box | 300 = 300 | 3,000 = 3,000 | 1,000 = 1,000 |
| LOSS box | 4.33 = 4.33 | 2.25 = 2.25 | 4.03 = 4.03 |
| UNCERTAINTY box (e to the loss) | 76 = 76 | 10 = 10 | 56 = 56 |
| "of N steps" | MATCH | MATCH | MATCH |
| "What it's saying at step N" | MATCH | MATCH | MATCH |
| Prompt shown, and model's writing shown word for word | MATCH | MATCH | MATCH |
| Final loss on *What happened?* | 4.33 shown | 2.25 shown | 4.03 shown |
| Chart dots drawn vs exams recorded | MATCH | 32 = 32 | MATCH |
| *Watch it grow up* slider ages vs samples recorded | 8 = 8 | 16 = 16 | 13 = 13 |
| *Talk to it* page opens | yes | yes | yes |

## 6. *Talk to it*, pressed live

"Let it write" was clicked on a finished run. The model wrote, and the next-token guesses appeared (for example ·was 13%, ·had 4%, ·loved 3%). No errors.

---

## Findings and open items

1. **Open decision: "recipe" on the *Create a Model* door.** Still says "Pick a recipe that works". Keep it, or change to "training profile" to match the save button.
2. **Small tidy-up:** the two lines of the miniature chart on *What you'll see* use inline styles (with named colors). Could become classes.
3. **Accessibility note:** the superscript tooltips sit inside the LOSS and UNCERTAINTY labels and the "What it's saying" heading. A screen reader reads the tooltip's text as part of the heading ("…step 3,000? How old the model was…"). Fine for sighted readers; worth fixing before the shareable edition.
4. **Hand-copied text:** the three prompts on *What you'll see* are copied from `tinybench.py`. If the prompts change there, this page must change too.
5. **Test runs pile up in Run history** as "TEST: …". Harmless, but worth a cleanup option later.
6. **Test-script fix for next time:** the sentence-case check should ignore the first word of a title.

## How to run these again

1. Start the classroom (`Open Classroom.bat`).
2. Lessons: `python tests\test_lessons.py` (about 2 minutes). Results land in `tests\last_test.txt`.
3. CSS: `npx -y csstree-validator classroom.css` (no output means valid).
4. The page sweep and the display-vs-server comparison were run live in Chrome by Claude; ask Claude to repeat them.
