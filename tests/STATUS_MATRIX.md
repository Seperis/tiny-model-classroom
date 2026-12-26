# Lesson status test matrix (2026-12-24, updated about 18:00 after Iso's round 3)

Built from Jenn's status table (the spreadsheet "Tiny Model Classroom - Run history statuses", as of 13:31 on Dec 24) and the decisions made the same afternoon. Jenn's sheet and this matrix were checked against each other, row by row, at 14:24 on Dec 24, and agree. Each row has an ID that the tests quote, so a failure points straight back here.

How each row is checked: **S** = server unit test (`tests/test_server.py`), **B** = browser self-test (`tests/selftest.js`), **M** = by hand (`tests/MANUAL_TESTS.md`).

## The statuses

| Status | Its pages | Frozen pages show | Ends |
|---|---|---|---|
| Started | Meet the data → Choose a size | nothing (everything usable) | no |
| In Progress | Choose the settings → Make a guess (Meet the data → Choose a size still count as inside the lesson) | nothing | no |
| In Training | Watch it learn | training notice | no |
| Wrapping Up | Watch it grow up → Talk to it | (never seen: leaving makes it Not Complete) | no |
| Not Complete | Watch it grow up → Talk to it | "Finish it" notice | no |
| Paused | (none: you're outside the lesson) | nothing | no |
| Complete | What happened? | nothing | **yes** |
| Canceled | (none) | nothing | **yes** |

**Rules that every row depends on:**
- At most one lesson is unfinished at any time: the **current lesson**. Every other entry is Complete or Canceled.
- **Pick a lesson is the lesson's front door.** Being on it never pauses anything. Picking a lesson name there while the current lesson is Started, In Progress or Paused asks first; "Yes" cancels it and starts the new one.
- **Paused** means leaving the lesson's pages for anywhere except Pick a lesson (Welcome, Run history). It remembers what it was paused from and goes back to exactly that.
- **Point of No Return:** from In Training until Complete or Canceled, every page before Watch it learn is read-only.
- When a lesson ends (Complete or Canceled), it isn't the current lesson any more. Anything still on screen from it is a past run.
- Coming back to a lesson opens **the last page in the workflow you reached**, not the page you happened to be rereading (Jenn, 17:39). Going back to an earlier page never moves your place back, and your place never goes past the pages your status allows (Started: Meet the data → Choose a size; In Progress: Choose the settings → Make a guess; In Training: Watch it learn; Wrapping Up and Not Complete: Watch it grow up → Talk to it).
- **Only Continue moves a lesson on** (Iso R3-1). A2, A12, A16 and A18 happen only when Continue is pressed on their page, and only after that page has been reached. Arriving at the next page any other way (the sidebar, an old tab, a past run's sidebar) changes nothing, and the server checks the same thing.
- **Changes reach the classroom in the order you made them** (Iso R3-4): one save waits for the one before, and a move you've already overtaken with a newer one never redraws the page.
- Statuses are internal names. Students see the friendly labels in section F.

**Where it's kept:** every lesson is a folder in `runs/` from Started on: `lesson.json` (the choices) and `status.json` (status, what it was paused from, why it was canceled, the last page reached). Training writes into the same folder. Trash, Restore and Empty trash work on these folders exactly as on runs. Runs from before this change have no `status.json`: finished ones count as Complete, the rest as Canceled.

**Why a lesson was canceled** (stored, shown in Run history): `start_over` (Start over), `new_lesson` (picked another lesson), `stopped` (Stop this run), `broke_down` (training broke off, for example loss stopped being a number), `closed` (the classroom was closed during training).

## A. Changes that must happen

| ID | From → To | How (page → button) | Then | Check |
|---|---|---|---|---|
| A1 | (none) → Started | Pick a lesson → a lesson name, with no current lesson | Meet the data opens with that lesson | S B |
| A2 | Started → In Progress | Choose a size → Continue | Choose the settings opens | S B |
| A3 | Started → Paused | from Meet the data → Choose a size, go to Welcome or Run history | paused from Started | S B |
| A4a | Started → Canceled | Back to Pick a lesson → **the same** lesson name → "Yes, start over" | old lesson Canceled (`new_lesson`), a new one Started, Meet the data | S B |
| A4b | Started → Canceled | Back to Pick a lesson → **another** lesson name → "Yes, start X" | same, with the other lesson | S B |
| A5 | In Progress → In Training | Make a guess → a guess → Start training | Watch it learn, training | S B |
| A6 | In Progress → Paused | from Choose the settings → Make a guess (or back on Meet the data → Choose a size), go to Welcome or Run history | paused from In Progress | S B |
| A7 | In Progress → Canceled | Review your choices → Start Over → "Yes, start over" | `start_over`; Welcome, no current lesson | S B |
| A8 | In Progress → Canceled | sidebar → Pick a lesson → a lesson name → "Yes" | `new_lesson`; the new lesson Started (Claude's addition, follows the front-door rule) | S B |
| A9 | Paused → Started | (paused from Started) back to a page from Meet the data to Choose a size: sidebar, "Go back to it", or its Run history entry | "Go back to it" and Run history: the last page you reached | S B |
| A10 | Paused → In Progress | (paused from In Progress) the same ways | the same | S B |
| A11 | Paused → Canceled | Pick a lesson → a lesson name → "Yes" | `new_lesson` | S B |
| A12 | In Training → Wrapping Up | Watch it learn → Continue (on once training has finished) | Watch it grow up | S B |
| A13 | In Training → Canceled | Watch it learn → Stop this run → "Yes, cancel it" | `stopped`; Welcome, no current lesson; the run stays in Run history | S B |
| A14 | In Training → Canceled | training breaks off by itself (loss stops being a number, the program crashes) | `broke_down`; you stay on Watch it learn, with a note and a Start over button | S M |
| A15 | In Training → Canceled | the classroom is closed during training, then opened again | `closed` | S M |
| A16 | Wrapping Up → Complete | Talk to it → Continue | What happened? opens; the pages unfreeze; the lesson is now a past run | S B |
| A17 | Wrapping Up → Not Complete | leave Watch it grow up / Talk to it for any other page, Back to Watch it learn included | frozen pages show "Finish it" | S B |
| A18 | Not Complete → Complete | Talk to it → Continue | as A16 | S B |

## B. Changes that must NOT happen

| ID | Status | Attempt | Must happen instead | Check |
|---|---|---|---|---|
| B1 | Started | reach Choose the settings → Make a guess without Continue on Choose a size (sidebar) | those sidebar entries are off; the server refuses In Progress-only actions | S B |
| B2 | Started | click a size card | still Started (only Continue moves it on); First Look's other sizes stay off | B |
| B3 | Started / In Progress | Back to Pick a lesson, or the sidebar to it | no change (front door, not Paused) | S B |
| B4 | In Training, Wrapping Up, Not Complete | start another lesson | lesson names are off on Pick a lesson; the server refuses a new lesson | S B |
| B5 | In Training | leave Watch it learn for any page | still In Training; training goes on | S B |
| B6 | In Training | Continue on Watch it learn before training has finished | Continue is off; the server refuses Wrapping Up without a finished model | S B |
| B7 | In Training, training finished | Stop this run | Stop is off; the server refuses (nothing left to cancel) | S B |
| B8 | Wrapping Up, Not Complete | cancel in any way | there's no button; the server refuses | S |
| B9 | Not Complete | go back to Watch it grow up or Talk to it | stays Not Complete (only Continue on Talk to it ends it) | S B |
| B10 | Paused | go straight to the other regular status (paused from Started → In Progress) | refused; it resumes what it was paused from, then follows the normal path | S |
| B11 | Complete, Canceled | any change at all | refused; finished entries never change | S |
| B12 | In Training → Not Complete | change any choice (size, settings, guess, profile) | every control before Watch it learn is off; the server refuses choice changes outside Started and In Progress | S B |
| B13 | First Look, any status | change its size or settings | refused by the page and the server | S B |
| B14 | Started, In Progress, Paused | "Keep my lesson" in the question | nothing changes; you stay on Pick a lesson | B |
| B15 | any | refresh the page | the status never changes (a refresh isn't leaving) | S B |
| B16 | any | open a past run from Run history | the current lesson's status, choices and page don't change | B |
| B17 | any unfinished | delete the current lesson from Run history | it has no Delete button; the server refuses | S B |
| B18 | any | a second tab tries a change the first tab has already made impossible | the server refuses with a plain message; the tab redraws from the real state | S M |
| B19 | Started, In Training, Wrapping Up, Not Complete | make a Continue-only change (A2, A12, A16, A18) without Continue, or before its page was reached: the sidebar, an old tab, a past run's sidebar (Iso R3-1) | nothing changes; the sidebar entry is off, and the server refuses | S B |
| B20 | Started, In Progress, Paused | pick a lesson whose saved profile is broken, or a write fails while the new lesson is being made (Iso R3-3) | the new lesson doesn't start, and the old one stays exactly as it was; no half-made lesson is left behind | S |
| B21 | In Training, training finished, program still tidying up | Stop this run (Iso R3-5) | nothing is canceled: the server says it's too late, and the page says so instead of announcing a cancel | S |
| B22 | In Training | Stop this run, but the training program won't end even when forced (Iso R3-5) | still In Training (that's the truth); the server says it couldn't stop it | S |

## D. The freeze (Point of No Return)

| ID | Status | On every page before Watch it learn | Check |
|---|---|---|---|
| D1 | In Training, still training | notice: training wording, with **Go watch it**. Every control off except moving around, slide-outs, tooltips, the Welcome doors, "Show me another", and the tokenizer box with its Reset textbox | B |
| D2 | In Training, training finished, Continue not pressed yet | notice: finished-training wording, with **Go see it** (to Watch it learn) | B |
| D3 | Not Complete | notice: "This lesson isn't finished yet. **Finish it**, then you can start another." Finish it opens the last page you reached | B |
| D4 | none, Started, In Progress, Paused | no notice; everything usable | B |
| D5 | frozen, then Complete or Canceled (including A14 and A15 seen from a frozen page) | the pages unlock by themselves within about 3 seconds | B M |

## E. Keeping your place

| ID | Situation | Expected | Check |
|---|---|---|---|
| E1 | refresh on a lesson page (Started, In Progress, In Training, Wrapping Up) | the same page, the same choices, the same status | B |
| E2 | refresh while Paused or Not Complete | Welcome, with the way back to the lesson; status unchanged | B |
| E3 | close and reopen the classroom: Started, In Progress, Wrapping Up, Not Complete | as E1 and E2 | M |
| E4 | close and reopen during training | A15 | S M |
| E5 | go back to reread an earlier page, then leave and come back | the last page you reached, not the page you were rereading (Jenn, 17:39) | S B |
| E6 | a page save arrives late, out of order, or from an old tab (Iso R3-1, R3-4) | your place never moves back, never goes past what your status allows, and never changes while Paused | S B |

## F. Run history

| ID | Expected | Check |
|---|---|---|
| F1 | every lesson from Started on is listed, newest first, 15 at a time; untrained ones too | S B |
| F2 | each entry shows its current status as a friendly label (wording in section H): current lesson, training now, trained but not finished, finished (with its loss), canceled (with why) | B |
| F3 | Open: the current lesson takes you back in (A9, A10, or the last page you reached for Not Complete); a finished or canceled entry with training opens as a past run (G); a canceled entry that never trained has no Open | B |
| F4 | Delete: never on the current lesson; anything else goes to the trash, and Restore brings it back with its status unchanged | S B |
| F5 | runs made before this change show as Complete (finished) or Canceled (didn't finish) | S |

## G. Looking at past runs

| ID | Expected | Check |
|---|---|---|
| G1 | a past run opens with a bar saying it's a past run; the current lesson isn't touched. A Complete run opens on What happened? (G8); one that trained but didn't finish opens on Watch it learn | B |
| G2 | the bar's **Back to your lesson** goes to the last page you reached, with A9/A10 for a Paused lesson | B |
| G3 | going to any page before Watch it learn from a past run puts the current lesson back; while a past run is open, the sidebar still follows the current lesson's status (Iso R3-1: it used to open Choose the settings while Started) | B |
| G4 | with no current lesson, the bar offers **Back to Run history** instead | B |
| G5 | Continue on a past run's pages only moves between pages; no status changes | B |
| G6 | of two Opens clicked quickly, the newer one wins, whichever answer arrives first (Iso R2-4) | B |
| G7 | on What happened? right after finishing a lesson (A16, A18), every sidebar step is on. Leaving it ends the visit: any earlier step (sidebar or Back) goes to Welcome; Run history opens Run history, with Welcome on but not current. Either way, every step after Welcome is off again (Jenn, 20:01 and 20:11) | B |
| G8 | Open on a Complete run in Run history lands on its What happened?, with every step on; leaving it follows G7 (no lesson going) or G2/G3 (a lesson going) (Jenn, 20:47) | B |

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

And (Jenn, 20:32): **going back to an earlier page doesn't make the pages you left future pages; it only makes the page you're on current (bold).** "Future" means not reached yet: every page you've reached stays white. (Jenn, 20:47) **Open on a Complete run in Run history** lands on its What happened?, as the last rule block describes (G8).

| ID | Expected | Check |
|---|---|---|
| S1 | steps you haven't reached are off: a lesson's pages open only up to the last page reached (E5), not the whole stretch its status allows | B |
| S2 | the page you're on and every page you've reached are on, including after going back to an earlier page | B |
| S3 | What happened? of a finished run (just finished, or opened from Run history): every step on; leaving it as in G7 | B |
| S4 | (Jenn, 2026-12-25) the steps belong to the lesson: with no lesson going and no past run open, the sidebar shows only Welcome and Pick a lesson (where the ways in are), with "The rest of the steps appear once you pick a lesson."; the other steps are hidden, not just greyed out. This also changes what "every step after Welcome is off" looks like in the rule block above: those steps are now hidden. Just Watch and Quick Start lessons (and their past runs) have no Pick a lesson step unless a door has been chosen. The header above the steps names the workflow (Lesson Steps when there's none) | B |

## W. Welcome and the ways in (2026-12-25)

Welcome only introduces: who we are, what pretraining is, and the How Pretraining Works timeline, then a "Ready?" button. The three ways in (Just Watch, Create a Model, Broken on Purpose) are on Pick a lesson, which is always open. Until a way in is chosen, Pick a lesson shows only those three; Create a Model shows its lessons on the same page, and Back there returns to the three ways in.

## JW. Just Watch and Quick Start (2026-12-25)

Both make every choice in First Look for you (lesson.json `auto`: `watch` or `quick`) and skip the guess. **Just Watch** goes through every page like any lesson: same statuses, same Continue rules, each choice shown as already made with a line on why (profiles.json `why`). **Quick Start** (the sidebar's Tools section, under the workflow; it works from any page) takes the lesson through A1, A2 and A5 in one click and opens Watch it learn. Nothing skips a rule: the server checks each change exactly as it does for a person pressing the buttons.

| ID | Expected | Check |
|---|---|---|
| JW1 | Pick a lesson → Just Watch, no lesson going: a lesson named "Just Watch: First Look", Started, on Meet the data; the top bar says "Just Watch: every choice is made for you" | S B |
| JW1b | test runs are named "TEST: Just Watch: First Look", so Delete all test runs still finds them | S |
| JW1c | sidebar → Quick Start: "Quick Start: First Look" goes (none) → Started → In Progress → In Training, with no guess, and Watch it learn opens | S B |
| JW1d | any other mode is refused | S |
| JW2 | a lesson not started by Just Watch or Quick Start still needs a guess before Start training | S |
| JW3 | both only work with a lesson whose settings are fixed (First Look) | S |
| JW4 | a Just Watch lesson still can't train before reaching Make a guess | S |
| JW5 | with a lesson going (Started, In Progress, Paused): both ask first ("Start Just Watch?" / "Start Quick Start?"); "Yes" cancels it (`new_lesson`, as A4/A8/A11), "Keep my lesson" changes nothing | B |
| JW6 | from In Training until Complete or Canceled, the Just Watch card is off on Pick a lesson and Quick Start is off in the sidebar ("Finish your lesson first") (the freeze, D) | B |
| JW7 | Just Watch pages: Choose a size and Choose the settings show why each was picked instead of "Why can't I…?", with no Reset; Review says the classroom picked everything, "Picked for you", and has no Save training profile; Make a guess is **Here We Go**, with no guess and Start training on | B |
| JW7b | Just Watch, picking while you watch: the first time Choose a size opens, no size is picked; a dashed highlight steps down from the biggest size to the picked one, which then lights up, and the reason fades in. The first time Choose the settings opens, each setting says "Choosing…" and is filled in one at a time, top to bottom, then the totals and the reason appear. Going back shows the choice already made. Reduced motion: no animation. Screen readers hear what was picked | B |
| JW8 | Just Watch after training: Watch it grow up plays by itself (Pause, Play, Play again; dragging the slider stops it); Talk to it writes once by itself | B |

## SC. Welcome Back: reopening with a lesson left unfinished (2026-12-25)

A page outside the workflow, like Run history. No sidebar step is current while it shows.

| ID | Expected | Check |
|---|---|---|
| SC1 | the classroom opens in a new tab (or the tab reloads because the classroom came back) with a lesson Started, In Progress, Paused, or trained but not finished (In Training with its model finished, Wrapping Up, Not Complete): the Welcome Back page, with the lesson's name, when it started, where you left off, what it reads, its size, its steps, your guess if any, and its final loss if trained | B |
| SC2 | "Continue where I left off": the last page you reached, as "Go back to it" does (A9, A10 for Paused) | B |
| SC3 | "Start clean": the lesson is Canceled (`start_clean`, "Canceled: you started clean" in Run history), a trained model stays in its folder and can be opened from Run history; Welcome, no current lesson | S B |
| SC4 | a refresh in the same tab doesn't show it; you come back to your place as before (E1, E2) | B |
| SC5 | a model still training: no Welcome Back, straight to Watch it learn; the server refuses Start clean ("Stop it on Watch it learn first") | S B |
| SC6 | the lesson notices ("You have a lesson going", and the freeze notices D1-D3) are in the top bar, on the right, not in the page | B |

## H. Wording (approved by Jenn, 2026-12-24 14:25)

Jenn approved all of it. Change any of it and the tests that quote it change too.

| Where | Draft |
|---|---|
| Freeze notice, still training (D1) | Your model is training, so these pages are read-only until your lesson is finished or you cancel the run. **Go watch it** |
| Freeze notice, training finished (D2) | Your model has finished training. **Go see it**, then finish your lesson. |
| Freeze notice, Not Complete (D3) | This lesson isn't finished yet. **Finish it**, then you can start another. |
| Welcome and Pick a lesson, with a current lesson that isn't frozen | You have a lesson going: **Storyteller**. **Go back to it** |
| Question, same lesson (A4a) | **Start Storyteller over?** This cancels your current lesson and clears the choices you've made for it. [Keep my lesson] [Yes, start over] |
| Question, another lesson (A4b, A8, A11) | **Start a new lesson?** Picking **X** cancels your current lesson, **Y**, and clears the choices you've made for it. Your saved profiles and past runs stay safe. [Keep my lesson] [Yes, start X] |
| Watch it learn after A14 | This run stopped before it finished, so this lesson is over. Its charts and writing stay in Run history. **Start over** |
| Spoken, when frozen pages unlock after A14/A15 | Training stopped before it finished, so your lesson was canceled. |
| Sidebar tooltip, Choose the settings → Make a guess while Started (B1) | Continue from Choose a size first |
| Sidebar tooltip, Watch it grow up and Talk to it while In Training | Press Continue on Watch it learn first (while still training: "Opens when training finishes", as before) |
| Sidebar tooltip, What happened? during Wrapping Up and Not Complete | Press Continue on Talk to it first |
| Past-run bar (G1, G4) | You're looking at a past run: **Storyteller**, started 12/24/2026, 2:05:00 PM (the computer's own date format). [Back to your lesson] or [Back to Run history] |
| Run history intro, first sentence | Every lesson you've started is kept here, trained or not. |
| Run history status labels (F2) | Your current lesson · Training now · Trained, not finished · Finished · Canceled: you stopped it · Canceled: you started over · Canceled: you picked another lesson · Canceled: training broke off · Canceled: the classroom was closed · Canceled before training |
| Sidebar "Settings" note | now just "Coming soon.": the sentence "At this time, your choices reset each time the page loads" stops being true, so it's gone |
| Pick a lesson question, the Yes button before it's filled in | Yes (only for screen readers; it's replaced before anyone sees it) |

**Approved by Jenn at 14:29, from the morning's drafts:**

| Where | Wording |
|---|---|
| Stop question (A13) | **Stop training?** Stopping now will cancel this run. It can't pick up again where it left off. Like Start over, it clears your lesson and every choice you've made and takes you back to the Welcome page. The canceled run stays in Run history, and your saved profiles and past runs stay safe. [Keep training] [Yes, cancel it] |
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
| Spoken after a real Stop (was "Training cancelled…") | Training canceled. You're back at the Welcome page. |
| Stop that couldn't stop the program (B22) | The training program didn't stop when asked. Close the classroom's black window to stop it. |
| A Continue-only change without Continue (B19; only an old tab or a hand-made request sees it) | That only happens with Continue, from the page before it. Refresh the page to catch up. |
| A page past where the lesson can be (old tab) | That page isn't open yet. Refresh the page to catch up. |
| A page save while Paused (old tab) | That lesson is paused. Refresh the page to catch up. |
| Switching a lesson to a saved profile it can't use (unchanged text, now inaccurate) | Currently "A lesson can only switch to a training profile you saved from it." The rule is really "one you saved, for the same dataset" (Iso R3-2 asked to enforce or clarify; clarified). Suggested: A lesson can only switch to a training profile you saved for the same dataset. |
