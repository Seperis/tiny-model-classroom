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
- [ ] **Two tabs, same lesson** (B19, E6, Iso R3-1): in tab 1, a Storyteller lesson on Meet the data. In tab 2 (refreshed), Continue to See like a model, then Continue to Choose a size. In tab 1, click Choose a size in the sidebar → it's off; refresh tab 1 → it opens on Choose a size, In Progress.
- [ ] **Stop at the very end** (B21, Iso R3-5): start Hatchling, open the Stop question, and press **Yes, cancel it** in the last second or two before it finishes. Either it stops (Run history: "Canceled: you stopped it") or the page says "Training had already finished, so there was nothing to stop." and the run is finished. It must never say it canceled a run that Run history then lists as finished.
- [ ] **Keyboard and Narrator** on the new parts: the "Start a new lesson?" question (Tab between the two buttons, Escape closes it as "Keep my lesson"), the frozen-page notice and its link, the "You have a lesson going" link, and the past-run bar.

## 3. Each lesson, start to finish

Do this once each for **Hatchling**, **Storyteller** and **Bard in Training**. Read every page as if you'd never seen it.

- [ ] Welcome: the introduction and the How Pretraining Works timeline, then a **Ready?** button. No lesson choices on Welcome.
- [ ] Pick a lesson, first: **How Do You Want to Learn?** with the three ways in. **Watch First** and **Train a Tiny Model** are clickable; Broken on Purpose says Coming soon. **Train a Tiny Model** shows its lessons on the same page; **Back** there returns to the three ways in. The three ways in have no Back button (Welcome is in the sidebar).
- [ ] Sidebar, before you pick a lesson: only **Welcome** shows and **Pick a lesson**, with "The rest of the steps appear once you pick a lesson." Pick a lesson → the lesson's steps appear.
- [ ] Sidebar: steps you haven't reached are greyed out and can't be clicked.
- [ ] Watch First or Quick Start lesson: the sidebar has no **Pick a lesson** step.
- [ ] Pick a lesson: clicking a lesson goes straight to the next page; the three Coming soon lessons can't be picked.
- [ ] Every page: Back and Continue go where they say. Every **•••** question opens and closes.
- [ ] See like a model: typing in the box updates the tokens live; **Reset textbox** brings the example back.
- [ ] Choose a size and Choose the settings:
    - **Hatchling:** only its two smallest sizes can be picked, and steps and batch size stay in a small range (a note under each page's intro says so); learning rate and dropout can change freely. Anything outside its limits is refused, even through a saved training profile.
    - **Storyteller and Bard:** they can be changed. Changing a dropdown updates the three boxes below, and **Reset hyperparameters** puts them back.
- [ ] Review your choices: any change you made is marked "Your change", with what the lesson would have used.
- [ ] Review → **Start Over** → **Keep going** stays; **Yes, start over** goes to Welcome with everything cleared.
- [ ] Make a guess → **Start training** → Watch it learn fills in live: the progress bar, the three boxes, the coach line, the chart, and the writing. Write down how long it took.
- [ ] When training finishes, Watch it learn's **Continue** goes straight to **What happened?**, and the lesson is finished (Run history: Finished).
- [ ] What happened? ends with **GO MEET YOUR MODEL!** → Meet Your Model, with two tabs, **Watch It Grow Up** first.
- [ ] Watch It Grow Up tab: the slider steps through every age, and the writing changes with it.
- [ ] Talk to It tab: **Let it write** writes something. Temperature at 0.1 is repetitive; at 1.5 it's strange. Clicking a guess adds it to the text and updates the guesses.
- [ ] What happened?: the numbers match the end of Watch it learn; your guess is shown.
- [ ] **Print or save as PDF** → the print window opens → **Save as PDF** → open the PDF: every section is there and readable, and the chart is lines, not blocks.

Once per release:
- [ ] **Stop this run** partway through training → the run stops; Run history lists it as "Canceled: you stopped it".
- [ ] **Save a training profile** on Storyteller after changing one setting → it appears on the Pick a lesson page, and in `profiles\my_profiles.json`.
- [ ] While a model is training, refresh the page → Welcome says a model is still training and offers to go watch it.

## 3a. Watch First and Quick Start (auto modes)

Watch First, start to finish, with no lesson going:
- [ ] Welcome → **Ready?** → **Watch First** → Meet the data. The top bar shows *Hatchling*, its stage markers and **Started (Read Only)** (later **Now Training (Read Only)**, and **Complete (Read Only)** on What happened? and Meet Your Model); the sidebar's Current lesson box says **Hatchling**, and WATCH FIRST is under Classroom. Run history still calls the run **Watch First: Hatchling**.
- [ ] Choose a size: says "Below is the size picked for this lesson". The first time, no size is picked; a dashed highlight steps down from the biggest size to the smallest, that one lights up, and then the line on why fades in (no "Why can't I…?" slide-out). Only the picked size can be clicked.
- [ ] Choose the settings: says they're picked for you. The first time, each setting says "Choosing…" and fills in one at a time, then the three totals and the line on why appear. No Reset hyperparameters button.
- [ ] Back to Choose a size, then forward again: both pages show their choices already made, with no animation.
- [ ] With Windows' "Animation effects" turned off (Settings → Accessibility → Visual effects), the choices are simply there, with no animation.
- [ ] Review: **Here's What We Cooked Up**, "Picked for you", no Save training profile. Start Over still works.
- [ ] Make a guess: **Here We Go**, no guess cards, **Start training** is on → Watch it learn fills in live.
- [ ] Meet Your Model, Watch It Grow Up tab: plays from birth to the end by itself. **Pause** stops it; **Play** goes on; at the end it says **Play again**. Dragging the slider stops it.
- [ ] Watch First, What happened?: no **Try next** section (no Pick another lesson, no Print or save as PDF); **GO MEET YOUR MODEL!** is the way on. A lesson you made still has Try next.
- [ ] Talk to It tab: it has already written once the first time the tab opens; **Let it write** still works with your own beginning.
- [ ] Do Watch First twice, to the end. Run history has only the newer **Watch First: Hatchling**; the older one is in **What's in the trash?** and **Restore** brings it back. Start a third and Start Over partway → the second one is still there.
- [ ] What happened? says **Its final work**, not "Your guess was". Run history: the first column is headed **Run**, and the run is **Watch First: Hatchling**.

Quick Start:
- [ ] The sidebar has a header above Welcome that names the workflow you're in (**Lesson Steps** with nothing going; **Watch First**, **Quick Start**, **Train a Tiny Model** or **Broken on Purpose** once you've started one, including for a past run you open), and a **Tools** section under the workflow steps, above Run history: **Quick Start**, with "A Hatchling model in one click, straight to training." under it. Welcome has no Quick Start line.
- [ ] Sidebar → **Quick Start**, from any page → Watch it learn, training, with no other page in between. Run history: **Model Workshop: Hatchling** (runs made before 2026-12-27 keep **Quick Start: First Look**).
- [ ] While it trains, the sidebar shows every page up to Make a guess as reached, each read-only. Quick Start is greyed out ("Finish your lesson first") and the Watch First card is off on Welcome until the lesson is finished.

Both:
- [ ] With a Storyteller lesson going (say, on Choose a size), Pick a lesson → **Watch First** asks **Start Watch First?**, and **Quick Start** asks **Start Quick Start?**, naming your lesson. **Keep my lesson** changes nothing; **Yes** cancels it (Run history: canceled for a new lesson).
- [ ] A Hatchling started from Train a Tiny Model is still plain **Hatchling**, asks for a guess, and shows "Why can't I…?" as before.
- [ ] Keyboard and Narrator: the Start question (Tab between the buttons, Escape closes it as "Keep my lesson"); Pause on the Watch It Grow Up tab can be reached and pressed.

## 3c. The lock and Meet Your Model (notes 61 and 62, 2026-12-27)

- [ ] Start a Hatchling lesson and train it. While it trains, go to Meet the data. When training finishes (within about 3 seconds) → the page freezes: everything on it is off, the top bar says "Your model has finished training. **Go see it**, then finish your lesson.", and every sidebar link is off except Watch it learn.
- [ ] Do the same on Run History, Welcome Aboard and the files page → each freezes the same way.
- [ ] **Go see it** → Watch it learn: no Back, **Continue** on, every sidebar link off except Watch it learn (Run History too), the top bar says "Your model is ready. Press Continue to see what happened."
- [ ] Close the tab and open the classroom's address again → straight back to Watch it learn, Continue waiting (no Welcome Back).
- [ ] Stop a run partway through (A13) → no lock: Canceled, as before.
- [ ] **Continue** → What happened?, the lesson is finished. **GO MEET YOUR MODEL!** → Meet Your Model. Click **Talk to It** → its tab; Left and Right arrow keys move between tabs, Home and End too.
- [ ] Run History: a finished run has **Meet it** → Meet Your Model for that run. An unfinished or canceled-before-training run has none.
- [ ] On What happened?, right after Continue: the top bar shows the lesson, five checked markers and **Complete**; the sidebar's box shows all five stages done. **Meet Your Model ↓** near the top jumps to GO MEET YOUR MODEL!. Leave the page → the top bar's lesson line is gone.
- [ ] Run History says **Finished training** for your lesson while it waits at the lock. Stop and Start Over both say they take you back to **The Big Picture**, and do.
- [ ] Keyboard and Narrator: the tabs are read as tabs, "1 of 2"; Tab moves from the chosen tab into its contents.

## 3b. Welcome Back (reopening with a lesson left unfinished)

- [ ] Start Storyteller and Continue to Choose the settings. Close the black window, then open **Open Classroom.bat** again → the **Welcome Back** page: Storyteller, when it started, Choose the settings, Storytime, its size, its steps. No sidebar step is bold.
- [ ] **Continue where I left off** → Choose the settings, with your choices kept.
- [ ] Do it again, and choose **Start clean** → Welcome with no lesson going; Run history says "Canceled: you started clean".
- [ ] Finish training a lesson but don't press Continue on Watch it learn. Close and reopen → no Welcome Back: straight to Watch it learn, with **Continue** on (note 61, the lock).
- [ ] With a lesson going, refresh the page (F5) → no Welcome Back; you stay where you were.
- [ ] Leave the tab open, close the black window (the tab says the classroom is closed), then open **Open Classroom.bat** → the old tab reloads by itself and shows Welcome Back too.
- [ ] While a model is still training, close the tab and open the classroom's address again → no Welcome Back, straight to Watch it learn.
- [ ] Top bar: with a lesson going, Welcome shows "You have a lesson going" on the right of the top bar, not in the page. While training, earlier pages show the read-only notice there too, and its link works.
- [ ] Keyboard and Narrator: Welcome Back's heading is read first; Tab reaches both buttons; the top-bar notice and its link can be reached.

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
