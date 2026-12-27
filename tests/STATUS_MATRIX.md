# Workflow status matrix (2026-12-24, updated about 18:00 after Iso's round 3; renamed and updated 2026-12-27)

Built from Jenn's status table (the spreadsheet "Tiny Model Classroom - Run history statuses", as of 13:31 on Dec 24) and the decisions made the same afternoon. Jenn's sheet and this matrix were checked against each other, row by row, at 14:24 on Dec 24, and agree. Each row has an ID that the tests quote, so a failure points straight back here.

How each row is checked: **S** = server unit test (`tests/test_server.py`), **B** = browser self-test (`tests/selftest.js`), **M** = by hand (`tests/MANUAL_TESTS.md`).

**Names** (2026-12-27): this matrix uses the names on screen. The tests and the code use the internal step names:

| On screen | In the tests and code |
|---|---|
| The Big Picture (step 0, in the Welcome section) | `Welcome` |
| Classroom: the lesson list (step 1) | `Pick a lesson` |
| Classroom: the doors (How Do You Want to Learn?; an extra page, not a step) | `xp='classroom'` |
| Welcome Aboard / Where Are My Files Stored? (sidebar link: "Wait, where are my files stored?") | `xp='aboard'` / `xp='files'` |
| Meet the Data, Split the Data, See like a Model, Choose the Size, Choose the Settings, Review Your Choices, What You'll See, Make a Guess, Watch It Learn, Watch It Grow Up, Talk to It, What Happened? | the same words in sentence case (`Meet the data` and so on) |
| Meet Your Model (an extra page, not a step; tabs Watch It Grow Up and Talk to It; note 62) | `xp='meet'`. Its tabs are the steps `Watch it grow up` and `Talk to it`, which left the flow: Continue and Back step over them, and the sidebar doesn't list them |
| Run History | `history` |
| Stages (Current lesson box, top bar markers): Explore Your Training Data, Configure Your Model, Get Ready to Train, Train Your Model, Wrapping Up | `STAGES` in classroom.html. Since note 61, Train Your Model is Watch It Learn alone and Wrapping Up is What Happened? alone. The Wrapping Up *status* is gone; only the stage has that name |
| Model Workshop | mode `quick` |
| Watch First (was Watch First) | mode `watch` |
| Hatchling (was Hatchling) | lesson id `first-look` |

## The statuses

| Status | Its pages | Frozen pages show | Ends |
|---|---|---|---|
| Started | Meet the Data → See like a Model (stage 1) | nothing (everything usable) | no |
| In Progress | Choose the Size → Make a Guess (stages 2 and 3; Meet the Data → See like a Model still count as inside the lesson) | nothing | no |
| In Training | Watch It Learn | training notice; once the model has finished, the lock (D2) | no |
| Paused | (none: you're outside the lesson) | nothing | no |
| Complete | What Happened? | nothing | **yes** |
| Canceled | (none) | nothing | **yes** |

**Gone since note 61 (Jenn, 2026-12-27):** Wrapping Up and Not Complete. The lesson ends at What Happened?: Continue on Watch It Learn makes it Complete. A lesson saved in one of the old statuses reads as Complete (Canceled if it has no finished model), so it's a past run, never the current lesson (A16).

**The statuses follow the stages** (Jenn, 2026-12-27 10:40): Started = stage 1, In Progress = stages 2 and 3, In Training = stage 4, Complete = stage 5. Until then, In Progress began with Continue on Choose the Size. A lesson saved as Started on Choose the Size comes back on See like a Model (its place is kept inside Started's pages).

**Rules that every row depends on:**
- At most one lesson is unfinished at any time: the **current lesson**. Every other entry is Complete or Canceled.
- **Classroom is the lesson's front door:** both its pages, the doors (How Do You Want to Learn?) and the lesson list. Being on either never pauses anything. Picking a lesson name on the lesson list while the current lesson is Started, In Progress or Paused asks first; "Yes" cancels it and starts the new one.
- **Paused** means leaving the lesson's pages for anywhere except Classroom (The Big Picture, Welcome Aboard, Where Are My Files Stored?, Run History). (Jenn, 2026-12-27 07:51: pages renamed and added since notes 56-58.) It remembers what it was paused from and goes back to exactly that.
- **Point of No Return:** from In Training until Complete or Canceled, every page before Watch It Learn is read-only.
- When a lesson ends (Complete or Canceled), it isn't the current lesson any more. Anything still on screen from it is a past run.
- Coming back to a lesson opens **the last page in the workflow you reached**, not the page you happened to be rereading (Jenn, 17:39). Going back to an earlier page never moves your place back, and your place never goes past the pages your status allows (Started: Meet the Data → See like a Model; In Progress: Choose the Size → Make a Guess; In Training: Watch It Learn).
- **The lock** (note 61; Jenn, 08:49: "If they try to leave, don't let them."): once training has finished, Continue on Watch It Learn is the only way on. Every sidebar link is off except Watch It Learn (Run History too), there's no Back, and the top bar says the model is ready. Someone on another page when it finishes stays there, with the page frozen and **Go see it** as the only way on (D2). Closing or refreshing can't be stopped: coming back opens Watch It Learn with Continue waiting, without Welcome Back. Stopped or broken training (A13, A14) is Canceled, with no lock.
- **Only Continue moves a lesson on** (Iso R3-1). A2 and A12 happen only when Continue is pressed on their page, and only after that page has been reached. Arriving at the next page any other way (the sidebar, an old tab, a past run's sidebar) changes nothing, and the server checks the same thing.
- **Changes reach the classroom in the order you made them** (Iso R3-4): one save waits for the one before, and a move you've already overtaken with a newer one never redraws the page.
- Statuses are internal names. Students see the friendly labels in section F.

**Where it's kept:** every lesson is a folder in `runs/` from Started on: `lesson.json` (the choices) and `status.json` (status, what it was paused from, why it was canceled, the last page reached). Training writes into the same folder. Trash, Restore and Empty trash work on these folders exactly as on runs. Runs from before this change have no `status.json`: finished ones count as Complete, the rest as Canceled.

**Why a lesson was canceled** (stored, shown in Run History): `start_over` (Start over), `new_lesson` (picked another lesson), `stopped` (Stop this run), `broke_down` (training broke off, for example loss stopped being a number), `closed` (the classroom was closed during training).

## A. Changes that must happen

| ID | From → To | How (page → button) | Then | Check |
|---|---|---|---|---|
| A1 | (none) → Started | Classroom → a lesson name, with no current lesson | Meet the Data opens with that lesson | S B |
| A2 | Started → In Progress | See like a Model → Continue (Jenn, 2026-12-27 10:40; was Choose the Size) | Choose the Size opens | S B |
| A3 | Started → Paused | from Meet the Data → See like a Model, go to The Big Picture or Run History | paused from Started | S B |
| A4a | Started → Canceled | Back to the lesson list → **the same** lesson name → "Yes, start over" | old lesson Canceled (`new_lesson`), a new one Started, Meet the Data | S B |
| A4b | Started → Canceled | Back to the lesson list → **another** lesson name → "Yes, start X" | same, with the other lesson | S B |
| A5 | In Progress → In Training | Make a Guess → a guess → Start training | Watch It Learn, training | S B |
| A6 | In Progress → Paused | from Choose the Size → Make a Guess (or back on Meet the Data → See like a Model), go to The Big Picture or Run History | paused from In Progress | S B |
| A7 | In Progress → Canceled | Review Your Choices → Start Over → "Yes, start over" | `start_over`; The Big Picture, no current lesson | S B |
| A8 | In Progress → Canceled | sidebar → Classroom → a lesson name → "Yes" | `new_lesson`; the new lesson Started (Claude's addition, follows the front-door rule) | S B |
| A9 | Paused → Started | (paused from Started) back to a page from Meet the Data to See like a Model: sidebar, "Ready to go back?" in the top bar, or its Run History entry | "Go back to it" and Run History: the last page you reached | S B |
| A10 | Paused → In Progress | (paused from In Progress) the same ways | the same | S B |
| A11 | Paused → Canceled | Classroom → a lesson name → "Yes" | `new_lesson` | S B |
| A12 | In Training → Complete | Watch It Learn → Continue (on once training has finished) | What Happened? opens; the pages unfreeze; the lesson is now a past run (note 61) | S B |
| A13 | In Training → Canceled | Watch It Learn → Stop this run → "Yes, cancel it" | `stopped`; The Big Picture, no current lesson; the run stays in Run History | S B |
| A14 | In Training → Canceled | training breaks off by itself (loss stops being a number, the program crashes) | `broke_down`; you stay on Watch It Learn, with a note and a Start over button | S M |
| A15 | In Training → Canceled | the classroom is closed during training, then opened again | `closed` | S M |
| A16 | Wrapping Up or Not Complete, saved before note 61 → read as Complete | open the classroom with such a lesson | a past run, Complete (Canceled if it has no finished model); never the current lesson; nothing is rewritten | S |
| ~~A17~~ | | **Removed (note 61):** Wrapping Up is gone, so there's nothing to leave | | |
| ~~A18~~ | | **Removed (note 61):** Not Complete is gone | | |

## B. Changes that must NOT happen

| ID | Status | Attempt | Must happen instead | Check |
|---|---|---|---|---|
| B1 | Started | reach Choose the Size → Make a Guess without Continue on See like a Model (sidebar) | those sidebar entries are off; the server refuses In Progress-only actions | S B |
| B2 | In Progress | click a size card | only the choice changes (a Started lesson can't reach Choose the Size since 10:40, B1); Hatchling's sizes beyond its limits stay off | B |
| B3 | Started / In Progress | Back to the lesson list, or the sidebar to Classroom | no change (front door, not Paused) | S B |
| B4 | In Training (training, or finished and waiting for Continue) | start another lesson | lesson names are off on the lesson list; the server refuses a new lesson | S B |
| B5 | In Training | leave Watch It Learn for any page | still In Training; training goes on | S B |
| B6 | In Training | Continue on Watch It Learn before training has finished | Continue is off; the server refuses Complete without a finished model | S B |
| B7 | In Training, training finished | Stop this run | Stop is off; the server refuses (nothing left to cancel) | S B |
| B8 | In Training, training finished (the lock) | leave, cancel or change status any way but Continue | the page refuses the move (sidebar off, no Back, the page freezes elsewhere: D2); the server refuses every status but Complete, any page past Watch It Learn, Start clean (Iso's review, Jenn 12:47), and a test-route run (ISO-020-02). During the lock, no click in the page does anything except Go see it, tooltips, slide-outs and folder links, including controls drawn later such as the trash list (ISO-020-03) | S B |
| ~~B9~~ | | **Removed (note 61):** Not Complete is gone | | |
| B10 | Paused | go straight to the other regular status (paused from Started → In Progress) | refused; it resumes what it was paused from, then follows the normal path | S |
| B11 | Complete, Canceled | any change at all | refused; finished entries never change | S |
| B12 | In Training, until Complete or Canceled | change any choice (size, settings, guess, profile) | every control before Watch It Learn is off; the server refuses choice changes outside Started and In Progress | S B |
| B13 | Hatchling, any status | change its size or settings outside its limits (sizes 350k and 650k, steps 100-600, batch size 1-64), including by switching to a saved training profile (2026-12-27, note 66; it was locked until then) | refused by the page and the server; the lesson keeps its limits (LIM1-LIM4) | S B |
| B14 | Started, In Progress, Paused | "Keep my lesson" in the question | nothing changes; you stay on the lesson list | B |
| B15 | any | refresh the page | the status never changes (a refresh isn't leaving) | S B |
| B16 | any | open a past run from Run History | the current lesson's status, choices and page don't change | B |
| B17 | any unfinished | delete the current lesson from Run History | it has no Delete button; the server refuses | S B |
| B18 | any | a second tab tries a change the first tab has already made impossible | the server refuses with a plain message; the tab redraws from the real state | S M |
| B19 | Started, In Training | make a Continue-only change (A2, A12) without Continue, or before its page was reached: the sidebar, an old tab, a past run's sidebar (Iso R3-1) | nothing changes; the sidebar entry is off, and the server refuses | S B |
| B20 | Started, In Progress, Paused | pick a lesson whose saved profile is broken, or a write fails while the new lesson is being made (Iso R3-3) | the new lesson doesn't start, and the old one stays exactly as it was; no half-made lesson is left behind | S |
| B21 | In Training, training finished, program still tidying up | Stop this run (Iso R3-5) | nothing is canceled: the server says it's too late, and the page says so instead of announcing a cancel | S |
| B22 | In Training | Stop this run, but the training program won't end even when forced (Iso R3-5) | still In Training (that's the truth); the server says it couldn't stop it | S |

## D. The freeze (Point of No Return)

| ID | Status | On every page before Watch It Learn | Check |
|---|---|---|---|
| D1 | In Training, still training | notice: training wording, with **Go watch it**. Every control off except moving around, slide-outs, tooltips, the doors, "Show me another", and the tokenizer box with its Reset textbox | B |
| D2 | In Training, training finished, Continue not pressed yet: **the lock** (note 61) | the page freezes: every control off (slide-outs, tooltips and folder links still work), every sidebar link off except Watch It Learn; notice: finished-training wording, with **Go see it** (to Watch It Learn), the only way on. The same on Run History, Welcome Aboard, the files page, the doors and a past run. On Watch It Learn itself: no Back, Continue on, the top bar says the model is ready | B |
| ~~D3~~ | | **Removed (note 61):** Not Complete and its Finish it notice are gone | |
| D4 | none, Started, In Progress, Paused | no notice; everything usable | B |
| D5 | frozen, then Complete or Canceled (including A14 and A15 seen from a frozen page) | the pages unlock by themselves within about 3 seconds | B M |

## E. Keeping your place

| ID | Situation | Expected | Check |
|---|---|---|---|
| E1 | refresh on a lesson page (Started, In Progress, In Training) | the same page, the same choices, the same status | B |
| E2 | refresh while Paused | Welcome Aboard, with **Ready to go back?** in the top bar (The Big Picture in the self-test, which skips Welcome Aboard); status unchanged | B |
| E3 | close and reopen the classroom: Started, In Progress, or a finished model waiting for Continue | as E1 and E2; the finished model: Watch It Learn with Continue waiting, no Welcome Back (the lock) | B (the rule) M |
| E4 | close and reopen during training | A15 | S M |
| E5 | go back to reread an earlier page, then leave and come back | the last page you reached, not the page you were rereading (Jenn, 17:39) | S B |
| E6 | a page save arrives late, out of order, or from an old tab (Iso R3-1, R3-4) | your place never moves back, never goes past what your status allows, and never changes while Paused | S B |

## F. Run History

| ID | Expected | Check |
|---|---|---|
| F1 | every lesson from Started on is listed, newest first, 15 at a time; untrained ones too | S B |
| F2 | each entry shows its current status as a friendly label (wording in section H): current lesson, training now, trained but not finished, finished (with its loss), canceled (with why) | B |
| F3 | Open: the current lesson takes you back in (A9, A10); a finished or canceled entry with training opens as a past run (G); a canceled entry that never trained has no Open | B |
| F4 | Delete: never on the current lesson; anything else goes to the trash, and Restore brings it back with its status unchanged | S B |
| F5 | runs made before this change show as Complete (finished) or Canceled (didn't finish) | S |
| F6 | every finished run (one with a trained model) has **Meet it**, which opens Meet Your Model for that run (note 62); the current lesson has none | B |

## G. Looking at past runs

| ID | Expected | Check |
|---|---|---|
| G1 | a past run opens with a bar saying it's a past run; the current lesson isn't touched. A Complete run opens on What Happened? (G8); one that trained but didn't finish opens on Watch It Learn | B |
| G2 | the bar's **Back to your lesson** goes to the last page you reached, with A9/A10 for a Paused lesson | B |
| G3 | going to any page before Watch It Learn from a past run puts the current lesson back; while a past run is open, the sidebar still follows the current lesson's status (Iso R3-1: it used to open Choose the Settings while Started) | B |
| G4 | with no current lesson, the bar offers **Back to Run History** instead | B |
| G5 | Continue on a past run's pages only moves between pages (Watch It Learn to What Happened?); no status changes | B |
| G6 | of two Opens clicked quickly, the newer one wins, whichever answer arrives first (Iso R2-4) | B |
| G7 | on What Happened? right after finishing a lesson (A12), every sidebar step is on. Meet Your Model counts as part of it (note 62). Leaving it ends the visit: any earlier step (sidebar or Back) goes to The Big Picture; Run History opens Run History, with The Big Picture and Classroom on, neither current. Either way, every lesson step is off again, and Classroom opens the doors (the visit ended, so no way in is kept) (Jenn, 20:01 and 20:11; Jenn, 2026-12-27 07:34) | B |
| G8 | Open on a Complete run in Run History lands on its What Happened?, with every step on; leaving it follows G7 (no lesson going) or G2/G3 (a lesson going) (Jenn, 20:47) | B |

## S. The sidebar (Jenn's rules, 2026-12-24 20:31, from her fresh-download test)

Jenn's rules, as she wrote them ("white" = on, "greyed out" = off, "bold" = the page you're on):

```
- Starting new run,
	- when user is on first workflow item Welcome
		- workflow item Welcome is bold and white
		- no previous workflow items
		- all future workflow items are greyed out
	- when user reaches workflow item Pick a lesson
		- workflow item Pick a lesson is bold and white
		- previous workflow item Welcome is white
		- all future workflow items are greyed out
	- when user reaches workflow item Meet the data
		- workflow item Meet the data is bold and white
		- previous workflow items Welcome and Pick a lesson are white
		- all future workflow items are greyed out
	- when user reaches workflow items $current_item
		- workflow item $current_item is bold and white
		- previous workflow items $previous_items are white
		- future workflow items $future_items are greyed out
	- when user reaches last workflow item What happened?
		- workflow item What happened? is bold and white
		- previous workflow items Welcome, Pick a lesson, Meet the data, Split the data, See like a model, Choose a size, Choose the settings, Review your choices, What you'll see, Make a guess, Watch it learn, Watch it grow up, and Talk to it are white
		- no future workflow items

- After completing run:
	- when user leaves What happened?
		- by clicking ANY PREVIOUS WORKFLOW ITEM
			- user is sent to first workflow item, Welcome
				- when user is on first workflow item Welcome
					- workflow item Welcome is bold and white
					- no previous workflow items
					- all future workflow items are greyed out
		- by clicking Run history
			- user is taken to Run history
				- when user is on Run history
					- Run history is bold and white
			- first workflow item Welcome is NOT bold but IS white
			- all other workflow items are greyed out
```

And (Jenn, 20:32): **going back to an earlier page doesn't make the pages you left future pages; it only makes the page you're on current (bold).** "Future" means not reached yet: every page you've reached stays white. (Jenn, 20:47) **Open on a Complete run in Run History** lands on its What Happened?, as the last rule block describes (G8).

*Names since 2026-12-27 (notes 55-58): Welcome = The Big Picture, Pick a lesson = Classroom's lesson list. Classroom is now always on, so read "every step after Welcome is off" as "every lesson step is off" (see G7).*

| ID | Expected | Check |
|---|---|---|
| S1 | steps you haven't reached are off: a lesson's pages open only up to the last page reached (E5), not the whole stretch its status allows | B |
| S2 | the page you're on and every page you've reached are on, including after going back to an earlier page | B |
| S3 | What Happened? of a finished run (just finished, or opened from Run History): every step on; leaving it as in G7 | B |
| S4 | (Jenn, 2026-12-25; rewritten 2026-12-27 for notes 56-58) the steps belong to the lesson. With no lesson going and no past run open, the Current lesson box is hidden. Classroom always shows and is always on; under it, the way in you chose, in teal, with "change?" (to the doors). Open: whether Watch First and Model Workshop lessons follow this rule (an older rule hid Pick a lesson for them) | B (partly; task #11) |
| S5 | the Wrapping Up stage: a Complete run's box shows all five stages done (Jenn, 2026-12-27 11:14: a lesson never sits in stage 5, since Continue makes it Complete at once); a canceled run shows how far it got | B |

## W. Welcome and the ways in (2026-12-25, rewritten 2026-12-27)

The classroom opens on **Welcome Aboard** (three cards). **The Big Picture** (step 0, in the Welcome section) introduces pretraining and the timeline. **Classroom** has two pages: **the doors** (Watch First, Train a Tiny Model, Broken on Purpose; an extra page, not a step) and **the lesson list** (step 1). Without a way in chosen, Classroom opens the doors; with one, the lesson list. Back on the lesson list returns to the doors and keeps the way in.

## JW. Watch First and Model Workshop (2026-12-25; Quick Start renamed Model Workshop 2026-12-27)

Both make every choice in Hatchling for you (lesson.json `auto`: `watch` or `quick`) and skip the guess. **Watch First** goes through every page like any lesson: same statuses, same Continue rules, each choice shown as already made with a line on why (profiles.json `why`). **Model Workshop** (was Quick Start; the sidebar's Tools section, under the workflow; it works from any page) takes the lesson through A1, A2 and A5 in one click and opens Watch It Learn. Nothing skips a rule: the server checks each change exactly as it does for a person pressing the buttons.

| ID | Expected | Check |
|---|---|---|
| JW1 | the doors → Watch First, no lesson going: a lesson named "Watch First: Hatchling" (its name in Run History), Started, on Meet the Data. It reads like any lesson: the sidebar's Current lesson box and the top bar name it **Hatchling** (the way in under Classroom says Watch First; Jenn, 10:09), and the top bar's state says **(Read Only)** after it wherever it shows one, e.g. "Started (Read Only)" (Jenn, 10:14), "Now Training (Read Only)" and, once finished, "Complete (Read Only)" (Jenn, 14:24) | S B |
| JW1b | test runs are named "TEST: Watch First: Hatchling", so Delete all test runs still finds them | S |
| JW1c | sidebar → Model Workshop: "Model Workshop: Hatchling" (runs made before 2026-12-27: "Quick Start: First Look") goes (none) → Started → In Progress → In Training, with no guess, and Watch It Learn opens | S B |
| JW1d | any other mode is refused | S |
| JW2 | a lesson not started by Watch First or Model Workshop still needs a guess before Start training | S |
| JW3 | both only work with a lesson marked `auto` (Hatchling) or one whose settings are fixed; the lesson they make stays fixed, with no limits to check (JW3b) | S |
| JW4 | a Watch First lesson still can't train before reaching Make a Guess | S |
| JW5 | with a lesson going (Started, In Progress, Paused): both ask first ("Start Watch First?" / "Start Model Workshop?"); "Yes" cancels it (`new_lesson`, as A4/A8/A11), "Keep my lesson" changes nothing | B |
| JW6 | from In Training until Complete or Canceled, the Watch First card is off on the doors and Model Workshop is off in the sidebar ("Finish your lesson first") (the freeze, D) | B |
| JW7 | (ISO-020-01: the page reads the lock from the lesson, not from Hatchling's own settings, which are unlocked) Watch First pages: Choose the Size and Choose the Settings show why each was picked instead of "Why can't I…?", with no Reset; Review Your Choices is skipped, both ways, and the sidebar doesn't list it (Jenn, 2026-12-27 09:11); Make a Guess is **Here We Go**, with no guess and Start training on | B |
| JW7b | Watch First, picking while you watch: the first time Choose the Size opens, no size is picked; a dashed highlight steps down from the biggest size to the picked one, which then lights up, and the reason fades in. The first time Choose the Settings opens, each setting says "Choosing…" and is filled in one at a time, top to bottom, then the totals and the reason appear. Going back shows the choice already made. Reduced motion: no animation. Screen readers hear what was picked | B |
| JW9 | only the newest finished Watch First run is kept, so it can be used for comparison (Jenn, 2026-12-27 11:06): when a Watch First lesson becomes Complete, every older Watch First run (finished or canceled) goes to the trash, where Restore works. Canceling a new one never loses the last good one. Test runs and real runs never tidy each other; a damaged old record is skipped and kept, and Continue still succeeds (ISO-020-04): only a readable status.json that names a finished status counts, so broken JSON, valid-JSON nonsense, an unknown status or a missing file are all kept (ISO-020-05); other lessons and Model Workshop are never touched. A restored older run stays until the next Watch First finishes, then goes too: one rule, newest only (Jenn, 12:47) | S |
| JW8 | Watch First after training, on Meet Your Model (note 62): the Watch It Grow Up tab plays by itself (Pause, Play, Play again; dragging the slider stops it) and the Talk to It tab writes once by itself, each the first time it opens on a visit. Its What happened? has no Try next section (heading, line, Pick another lesson, Print or save as PDF and the print note), so GO MEET YOUR MODEL! is the way on; a lesson you made keeps it (Jenn, 2026-12-27 14:08) | M (the self-test trains no Watch First run; it checks that a lesson you made keeps Try next) |

## LIM. Hatchling's limits (2026-12-27, note 66)

Hatchling is unlocked, but only inside its limits (profiles.json `limits`). The lesson keeps them in lesson.json, decided before anything can replace it, so a saved training profile can't lift them (found while building).

| ID | Expected | Check |
|---|---|---|
| LIM1 | a size and settings inside the limits are saved | S |
| LIM2 | a size or setting outside them is refused, and the lesson's choices don't change | S |
| LIM3 | switching to a saved training profile outside the limits is refused; one inside them is allowed, and the lesson keeps its limits | S |
| LIM4 | the limits hold at Start training too | S |
| LIM5 | the page offers only the allowed sizes, and its own dropdown values for steps and batch size | B (sizes) |
| JW3b | Watch First on Hatchling: named "Watch First: Hatchling", fixed, no limits, and a changed choice is refused | S |

## SC. Welcome Back: reopening with a lesson left unfinished (2026-12-25)

A page outside the workflow, like Run History. No sidebar step is current while it shows.

| ID | Expected | Check |
|---|---|---|
| SC1 | the classroom opens in a new tab (or the tab reloads because the classroom came back) with a lesson Started, In Progress, Paused, (a finished model waiting for Continue skips it: SC5): the Welcome Back page, with the lesson's name, when it started, where you left off, what it reads, its size, its steps, your guess if any, and its final loss if trained | B |
| SC2 | "Continue where I left off": the last page you reached, as "Ready to go back?" does (A9, A10 for Paused) | B |
| SC3 | "Start clean": the lesson is Canceled (`start_clean`, "Canceled: you started clean" in Run History), The Big Picture, no current lesson | S B |
| SC4 | a refresh in the same tab doesn't show it; you come back to your place as before (E1, E2) | B |
| SC5 | a model still training, or finished and waiting for Continue (the lock, note 61): no Welcome Back, straight to Watch It Learn; the server refuses Start clean ("Stop it on Watch it learn first" while training; "Press Continue on Watch it learn first" at the lock, since Iso's review) | S B |
| SC6 | the top bar shows the lesson line (section T); the freeze notices D1 and D2 are in it too, on the right, not in the page | B |

## T. The top bar (note 54, 2026-12-27)

| ID | Expected | Check |
|---|---|---|
| T1 | With a lesson going: its name in italics, five stage markers (done, current, coming up), and its state: Started, In Progress, Paused, **Now Training**. A finished model waiting for Continue: **Your model is ready. Press Continue to see what happened.** (DRAFT, note 61) | B (the ready line); the rest none yet (task #11) |
| T2 | Away from the lesson's pages (Classroom, The Big Picture, Welcome Aboard, the files page, Run History, a past run), a lesson that's Started, In Progress or Paused shows **Ready to go back?** instead of the state, which opens the last page you reached | B (partly: the button and where it goes) |
| T3 | No lesson going, or it's Complete or Canceled: no lesson line, except T4 | B (after leaving a just-finished lesson) |
| T4 | Right after finishing (A12), on What Happened? and Meet Your Model: the lesson's name, five done markers and **Complete**, until you leave; not for a run opened from Run History (Jenn, 2026-12-27 11:14) | B |

## X. Pages outside the workflow (2026-12-27)

| ID | Expected | Check |
|---|---|---|
| X1 | Welcome Aboard, Where Are My Files Stored? and the doors are pages, not steps: no step is current while they show | none yet (task #11) |
| X2 | Welcome Aboard and the files page pause a Started or In Progress lesson, as Run History does (Jenn, 07:51); the doors never pause anything | none yet (task #11) |
| X3 | Meet Your Model (note 62): an extra page, off the sidebar, for the run that's open; tabs Watch It Grow Up and Talk to It (arrow keys, Home and End move between them); opened from What Happened?'s **GO MEET YOUR MODEL!** and Run History's **Meet it** | B |

## H. Wording (approved by Jenn, 2026-12-24 14:25)

Jenn approved all of it. Change any of it and the tests that quote it change too.

| Where | Draft |
|---|---|
| Freeze notice, still training (D1) | Your model is training, so these pages are read-only until your lesson is finished or you cancel the run. **Go watch it** |
| Freeze notice, training finished (D2) | Your model has finished training. **Go see it**, then finish your lesson. |
| ~~Freeze notice, Not Complete (D3)~~ | **Removed 2026-12-27 (note 61).** |
| ~~Welcome and Pick a lesson, with a current lesson that isn't frozen~~ | **Removed 2026-12-27:** replaced by the top bar's **Ready to go back?** (note 54) |
| Question, same lesson (A4a) | **Start Storyteller over?** This cancels your current lesson and clears the choices you've made for it. [Keep my lesson] [Yes, start over] |
| Question, another lesson (A4b, A8, A11) | **Start a new lesson?** Picking **X** cancels your current lesson, **Y**, and clears the choices you've made for it. Your saved profiles and past runs stay safe. [Keep my lesson] [Yes, start X] |
| Watch it learn after A14 | This run stopped before it finished, so this lesson is over. Its charts and writing stay in Run history. **Start over** |
| Spoken, when frozen pages unlock after A14/A15 | Training stopped before it finished, so your lesson was canceled. |
| Sidebar tooltip, Choose the Size → Make a Guess while Started (B1) | Continue from See like a Model first (DRAFT, moved with A2, Jenn 10:40; was "Continue from Choose the Size first") |
| Sidebar tooltip, every sidebar link during the lock (D2; was: Watch it grow up and Talk to it while In Training, which left the sidebar, note 62) | Press Continue on Watch it learn first (What happened? while still training: "Opens when training finishes", as before) |
| ~~Sidebar tooltip, What happened? during Wrapping Up and Not Complete~~ | **Removed 2026-12-27 (note 61).** |
| Past-run bar (G1, G4) | You're looking at a past run: **Storyteller**, started 12/24/2026, 2:05:00 PM (the computer's own date format). [Back to your lesson] or [Back to Run history] |
| Run history intro, first sentence | Every lesson you've started is kept here, trained or not. |
| Run history status labels (F2) | Your current lesson · Training now · Finished training (was "Trained, not finished"; Jenn, 11:14) · Finished · Canceled: you stopped it · Canceled: you started over · Canceled: you picked another lesson · Canceled: training broke off · Canceled: the classroom was closed · Canceled before training |
| Sidebar "Settings" note | now just "Coming soon.": the sentence "At this time, your choices reset each time the page loads" stops being true, so it's gone |
| Pick a lesson question, the Yes button before it's filled in | Yes (only for screen readers; it's replaced before anyone sees it) |

**Approved by Jenn at 14:29, from the morning's drafts:**

| Where | Wording |
|---|---|
| Stop question (A13) | **Stop training?** Stopping now will cancel this run. It can't pick up again where it left off. Like Start over, it clears your lesson and every choice you've made and takes you back to The Big Picture (was "the Welcome page"; Jenn, 11:14). The canceled run stays in Run history, and your saved profiles and past runs stay safe. [Keep training] [Yes, cancel it] |
| Watch it learn, when a run outside your lesson is training | A model is still training. **Go watch it**. |
| What stays usable while frozen (D1) | moving around, slide-outs, tooltips, the Welcome doors, "Show me another", and the tokenizer box with its Reset textbox |

**Removed, because the table makes them untrue:** "Training is over. These pages can be changed again." (the pages stay frozen through Wrapping Up), and the Welcome sentence "A model is still training from before. Go watch it, or start something new above." (the freeze notice replaces it).

**Decided by Jenn at 17:37 to 17:39, after Iso's round 3:**

| What | Decision |
|---|---|
| Run history with nothing in it | No runs yet. Your first lesson will show up here as soon as you pick it. (Iso's wording; the old one said "as soon as it starts training", which F1 made untrue) |
| Spelling | US spelling everywhere, on screen and in code: **Canceled**, canceling. Every "Cancelled" in the labels above is now "Canceled". |
| Where coming back opens | The last page in the workflow you reached (the rule at the top of this file). It replaces "the page you left", which was Claude's assumption. |
| Training outside a lesson (the test suite's way) | Stays, as a test hook only. The page always names its lesson. |

**Drafts waiting for Jenn** (new since round 3; each is in the code now, so the tests can quote it, and changes if she rewords it):

| Where | Draft |
|---|---|
| Sidebar tooltip, a step you haven't reached yet (S1) | You haven't reached this page yet |
| Stop pressed after training has already finished (B21) | Training had already finished, so there was nothing to stop. |
| Stop pressed for a run that had already ended (an old tab) | That run had already stopped, so there was nothing to stop. |
| Spoken after a real Stop (was "Training cancelled…") | Training canceled. You're back at The Big Picture. (was "the Welcome page"; Jenn, 11:14) |
| Stop that couldn't stop the program (B22) | The training program didn't stop when asked. Close the classroom's black window to stop it. |
| A Continue-only change without Continue (B19; only an old tab or a hand-made request sees it) | That only happens with Continue, from the page before it. Refresh the page to catch up. |
| A page past where the lesson can be (old tab) | That page isn't open yet. Refresh the page to catch up. |
| A page save while Paused (old tab) | That lesson is paused. Refresh the page to catch up. |
| What Happened?, the jump link near the top (Jenn, 11:14) | Meet Your Model ↓ (left-aligned under the summary paragraph) |
| Top bar, the lock on Watch It Learn (T1; note 61, 2026-12-27) | Your model is ready. Press Continue to see what happened. |
| What Happened?, the big button (note 62) | **GO MEET YOUR MODEL!** is Jenn's; Claude's draft is where it sits: centered, at the very end of the page |
| Meet Your Model | title Meet Your Model (Jenn's); subtitle = the run's name, in small caps (draft); tabs Watch It Grow Up, Talk to It (Jenn's) |
| Talk to It tab, no finished model (only a hand-made address reaches it) | It has to finish training first. (was "...This page will open by itself when it's ready.", no longer true) |
| Run History, finished runs (F6) | button **Meet it**; intro: Finished runs also have **Meet it**, which opens Meet Your Model for that run, and **Print**, which opens... |
| Switching a lesson to a saved profile it can't use (unchanged text, now inaccurate) | Currently "A lesson can only switch to a training profile you saved from it." The rule is really "one you saved, for the same dataset" (Iso R3-2 asked to enforce or clarify; clarified). Suggested: A lesson can only switch to a training profile you saved for the same dataset. |
