# Manual tests

These are the checks a person has to do by hand, because they involve the real world: Windows, File Explorer, the print window, a screen reader, or a human reading the pages. Run them before every release, after `tests\Run Tests.bat` passes.

**Version covered: v0.1.0.** Add a section here whenever a feature is added.

Each line is a test. Tick it when the **expected result** happens. If it doesn't, write down what happened instead.

---

## 1. Fresh install, from the GitHub ZIP

Use a new folder, and a path with a space in it (for example `C:\Tiny Model Classroom`).

- [ ] **Code → Download ZIP → Extract All** gives a folder that contains `Setup.bat` (note how many folder levels deep it is).
- [ ] Double-click `Open Classroom.bat` *before* setup → it says "The classroom isn't set up on this computer yet. Double-click Setup.bat first." and waits.
- [ ] Double-click `Setup.bat` → it shows steps 1 to 3, and says whether it found an NVIDIA card. It finishes with "Setup is finished." Write down how long it took.
- [ ] Setup's last lines say all four datasets **match the dataset the classroom was tested with**.
- [ ] Run `Setup.bat` a second time → it skips making the environment and finishes quickly, still matching.

## 2. Starting and stopping

- [ ] `Open Classroom.bat` → a terminal window titled **Tiny Model Classroom** opens, and the classroom opens in the browser.
- [ ] Double-click `Open Classroom.bat` again while it's open → no second classroom starts; the browser opens to the one already running.
- [ ] Close the terminal window → within about 6 seconds the tab shows **The Classroom Is Closed**.
- [ ] With that tab still open, start the classroom again → the tab reloads to Welcome by itself.
- [ ] In the terminal, press **Ctrl+C**, then **Y** → the window closes, and the tab says the classroom is closed.
- [ ] Refresh the page mid-lesson (say, on Choose the settings after changing a setting) → the same page comes back, with your change (STATUS_MATRIX E1).
- [ ] Go to Welcome, then refresh → Welcome, saying "You have a lesson going", and **Go back to it** opens the last page you reached (E2). Then go back two pages, leave for Welcome, and **Go back to it** again → still the last page you reached, not the one you were rereading (E5).
- [ ] Close the terminal window mid-lesson (before training), start the classroom again → your lesson is still there, as above (E3).
- [ ] Close the terminal window **during training**, start the classroom again → Run history says "Canceled: the classroom was closed", and nothing is frozen (A15, E4).

## 2a. Lesson statuses that need a person

The full list is `tests\STATUS_MATRIX.md`. Most of it is checked by the safety tests and the browser self-test; these few need a person.

- [ ] **Training breaks off by itself** (A14): start Storyteller training and stay on Watch it learn. In Task Manager, end the Python process whose command line has `tinybench.py train` (the classroom's own window stays open). The page says "This run stopped before it finished, so this lesson is over" with **Start over**, and the other pages unlock within about 3 seconds.
- [ ] **Two tabs** (B18): open the classroom in two tabs. In tab 1, start a lesson and pick a size. In tab 2 (refreshed), pick a different lesson and say yes. Back in tab 1, press Continue → a plain message says the lesson isn't current any more, and the page catches up.
- [ ] **Two tabs, same lesson** (B19, E6, Iso R3-1): in tab 1, a Storyteller lesson on Meet the data. In tab 2 (refreshed), Continue to Choose a size, then Continue to Choose the settings. In tab 1, click Choose the settings in the sidebar → it's off; refresh tab 1 → it opens on Choose the settings, In Progress.
- [ ] **Stop at the very end** (B21, Iso R3-5): start First Look, open the Stop question, and press **Yes, cancel it** in the last second or two before it finishes. Either it stops (Run history: "Canceled: you stopped it") or the page says "Training had already finished, so there was nothing to stop." and the run is finished. It must never say it canceled a run that Run history then lists as finished.
- [ ] **Keyboard and Narrator** on the new parts: the "Start a new lesson?" question (Tab between the two buttons, Escape closes it as "Keep my lesson"), the frozen-page notice and its link, the "You have a lesson going" link, and the past-run bar.

## 3. Each lesson, start to finish

Do this once each for **First Look**, **Storyteller** and **Bard in Training**. Read every page as if you'd never seen it.

- [ ] Welcome: only **Create a Model** is clickable; Just Watch and Broken on Purpose say Coming soon.
- [ ] Sidebar: steps you haven't reached are greyed out and can't be clicked.
- [ ] Pick a lesson: clicking a lesson goes straight to the next page; the three Coming soon lessons can't be picked.
- [ ] Every page: Back and Continue go where they say. Every **•••** question opens and closes.
- [ ] See like a model: typing in the box updates the tokens live; **Reset textbox** brings the example back.
- [ ] Choose a size and Choose the settings:
    - **First Look:** the size and settings are locked, and a "Why can't I…?" note explains why.
    - **Storyteller and Bard:** they can be changed. Changing a dropdown updates the three boxes below, and **Reset hyperparameters** puts them back.
- [ ] Review your choices: any change you made is marked "Your change", with what the lesson would have used.
- [ ] Review → **Start Over** → **Keep going** stays; **Yes, start over** goes to Welcome with everything cleared.
- [ ] Make a guess → **Start training** → Watch it learn fills in live: the progress bar, the three boxes, the coach line, the chart, and the writing. Write down how long it took.
- [ ] Watch it grow up: the slider steps through every age, and the writing changes with it.
- [ ] Talk to it: **Let it write** writes something. Temperature at 0.1 is repetitive; at 1.5 it's strange. Clicking a guess adds it to the text and updates the guesses.
- [ ] What happened?: the numbers match the end of Watch it learn; your guess is shown.
- [ ] **Print or save as PDF** → the print window opens → **Save as PDF** → open the PDF: every section is there and readable, and the chart is lines, not blocks.

Once per release:
- [ ] **Stop this run** partway through training → the run stops; Run history lists it as "Canceled: you stopped it".
- [ ] **Save a training profile** on Storyteller after changing one setting → it appears on the Pick a lesson page, and in `profiles\my_profiles.json`.
- [ ] While a model is training, refresh the page → Welcome says a model is still training and offers to go watch it.

## 4. Run history

- [ ] With more than 15 runs: it shows 15, says "Showing last 15 of N runs", and **Show more** adds the rest.
- [ ] **Open** on an old run → its Watch it learn page, as it finished.
- [ ] **Print** on a finished run → the print window, with that run's report. The run you had open stays open.
- [ ] **Delete** → the popup names the run and its size → **Keep it** changes nothing.
- [ ] **Delete** → **Yes, delete** → the run disappears from the list → find it in the **Recycle Bin**, restore it → refresh, and it's back.
- [ ] **Delete all test runs** → the popup gives the count → after deleting, no "TEST:" runs are left.
- [ ] Unfinished runs have no Print button.

## 5. The sidebar's folder links

- [ ] **Go to base folder**, **Go to Training Profiles**, **Go to Training Runs** and **Go to Training Datasets** each open File Explorer in the right folder.
- [ ] **my_profiles.json** → before any profile is saved, it opens the profiles folder; after one is saved, it opens that folder with the file selected.

## 6. Accessibility and display

- [ ] **Keyboard only** (no mouse): get from Welcome through to Start training with Tab, Enter and Space. Every ••• question opens. Tab reaches each **?** tooltip, and **Esc** closes it.
- [ ] **Narrator** (Ctrl+Win+Enter) on Watch it learn: the step heading reads cleanly, each **?** says its question, the chart gives a description in words, and the progress bar says "N of M steps".
- [ ] **Browser zoom at 100%, 125% and 200%:** nothing overlaps or runs off the side; the What you'll see tour pins stay beside their parts of the picture.

## 7. The tests themselves

- [ ] `tests\Run Tests.bat` with the classroom **closed** → it says to open the classroom first.
- [ ] With the classroom open → all three sets run, the browser test finishes on its own, and the report opens.

## 8. The GitHub page

- [ ] README: the Welcome picture shows; the three small screenshots sit in a row, and each opens full size when clicked.
- [ ] README links work: AI Assistance in detail, tests/README_TESTS.md, both Hugging Face dataset links.
- [ ] The clone address in Installation works: `git clone` into an empty folder gives the full repo.
- [ ] Nothing personal is visible: no email address, no real name, no folders outside the repo.
