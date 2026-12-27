# Tiny Model Classroom
Learn the basics of pretraining a Large Language Model (LLM), the vocabulary needed to understand what's going on, and in the process, actually pretrain one of your very own.

![The Welcome page of Tiny Model Classroom: three choices (Just Watch, Create a Model, and Broken on Purpose), with the lesson steps listed down the left side](docs/images/welcome.png)
<p align="center">
  <a href="docs/images/teach-model-write.png"><img src="docs/images/teach-model-write.png" width="32%" alt="Pick a lesson: three ready lessons (First Look, Storyteller and Bard in Training) and three marked Coming soon"></a>
  <a href="docs/images/model-practice.png"><img src="docs/images/model-practice.png" width="32%" alt="How does it practice? Four hyperparameter settings with plain explanations, and what they add up to"></a>
  <a href="docs/images/model-what-you-see.png"><img src="docs/images/model-what-you-see.png" width="32%" alt="What You'll See While It Learns: a numbered picture of the training page, with an explanation for each number"></a>
</p>

Please note: this is a public barely-beta release. I'm releasing it now in the hope that a least a few people will be willing to try it and report any bugs they find. 

## About
You are my target audience if you:
- have never taken Machine Learning and/or didn't even know Machine Learning was a thing (it happens)
- *have* taken Machine Learning and you:
  	- forgot it/learned nothing/learned that Jupyter Notebook personally hated you and it left a scar (not uncommon)
  	- don't want to talk about it.  Ever. (understandable)
- have never trained an LLM (super common)
- *have* trained an LLM and you:
	- have no idea what happened between it not existing and it existing (possible reasons: prevalence of unexplained scatter-graphs, panic due to someone mentioning linear algebra, 'stochastic' inexplicably paired with far too many nouns)
	- used straight up Python because people said it was easy and you haven't recovered yet (guess: they didn't tell you the Python version, did they?)
	- used Jupyter Notebook because people said it was easy and you can't remember anything after clicking Run All (exception: the sound of someone hysterically sobbing)
- are reading this and realize you want to try and do it.
- like testing the programs of random people you stumble across on GitHub; please test this until it breaks.  Please.  I will be grateful forever.

## How it runs
Tiny Model Classroom runs on your own computer and opens in your regular web browser. To start, simply double-click "Open Classroom.bat".
- **Your browser:** displays the classroom, workflows, lessons, and training results using HTML, CSS, and JavaScript.
- **Python:** works behind the scenes to run the classroom and train your model.

Note: A terminal window will open when you start the program and will stay open. That is normal. Leave it open. When you're finished training, learning, testing (please?), close the terminal window or click inside it, press **Ctrl+C**, then type **Y**, then press **Enter**.  This will stop Tiny Model Classroom. If the classroom's browser tab is still open, you can close it too.

That's it. You don't need to write any code, build any packages, type a list of commands into a terminal window, or start anything separately.

## Current status (v0.1.0)
**Works now**
- Support for Microsoft Windows
- Train a Tiny Model workflow
	- Beginner lessons
		- Hatchling
  		- Storyteller
  		- Bard in Training
	- The full walkthrough
	  	- Lesson Selection: Pick a lesson
		- Data exploration: Meet the data, Split the data, See like a model
		- Model and training settings: Choose the size, Choose the settings, Review your choices
		- Preview training: What you'll see, Make a guess
		- Watch training (live): Watch it learn
		- Review training: Watch it grow up, Talk to it
		- Review and understand results: What happened? (print a finished run's report, or save it as a PDF from your browser's print window)
- Review your choices: Save your customized model training profiles from Storyteller or Bard in Training lessons
- Run history: open or delete any past run, and print any finished one
- Leave a lesson partway through and come back to it later, even after closing the classroom (except during training, which can't be paused yet)
- Built to work with screen readers and the keyboard

**Coming soon**
- Watch First (auto mode) workflow: create a Hatchling model with one click
- Broken on Purpose workflow and lessons: get familiar with common types of failure in pretraining
- Train a Tiny Model workflow
  - Add Intermediate lessons: *Bigger Brain* and *Longer Practice*
  - Add Advanced lesson: *Bigger Brain, Hard Book*

**Currently planned**
- Train a Tiny Model workflow
	-  Additional Beginner, Intermediate, and Advanced lessons
- Broken on Purpose workflow
  	- Additional Beginner lessons
  	- Add Intermediate lessons
- Watch First (auto mode) workflow
	- Add more model training profiles
- Additional training datasets
- Additional model training profiles
- Increase the maximum size of models (number of parameters) 
- Support for Watch First (auto mode) user-created model training profiles
- Support for user-provided/user-created model training datasets
- Support for custom training settings (hyperparameter values)
- Support for Mac and Linux

**Good to know**
- Only one model trains at a time.
- Without an NVIDIA graphics card it still works, just more slowly.
- Setup takes about 5 GB of space (mostly PyTorch, plus about 1 GB of stories). Leave 10 GB free so there's room for the models you train.

## Installation

- **Install Python 3.12 (64-bit):**
  - [Download the Python 3.12.10 Windows installer](https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe)
  - Open your Downloads folder (usually: `C:\Users\<your-username>\Downloads`)
  - Double-click the file `python-3.12.10-amd64.exe`
  - A window titled "Install Python 3.12.10 (64-bit)" opens
  - WAIT
  - At the bottom of the window there are two checkboxes:
    - "Use admin privileges when installing py.exe": checked. DO NOT CHANGE THIS
    - "Add python.exe to PATH": not checked. CHECK THIS
  - Click "Install Now", located just above midpoint, and finish the installation.

- **Get Tiny Model Classroom:** 
	- Download Zip: 
		- Click on the green Code button on this page, just up and to the right of where your eyes are looking...now
		- Select 'Download ZIP' from the drop down to download the zip file into your default folder for downloads (usually: Downloads)
		- Go to that folder and verify the zip file is there (name: tiny-model-classroom-main.zip)
		- Right-click the zip file and select **Properties**. If there's an **Unblock** checkbox near the bottom, check it, then click **OK**. (This keeps Windows from blocking Setup.bat later.)
		- Right-click on the zip file and select **Extract All**.
		- A pop up window will appear. Click Extract. A new folder will be created (name: tiny-model-classroom-main)
		- Open the new folder; it will contain another folder with the same name. Rename that folder to TinyModelClassroom
		- Copy TinyModelClassroom to the location you want to install it/run it.
		- See "Where to Install" if you're not sure where that should be
	- Clone Repo: 
		- in terminal, cd to installation location
		- git clone https://github.com/Seperis/tiny-model-classroom.git
	- Where to Install: 
		- installation drive should have at least 10 GB free
		- avoid Desktop and Documents folders if your computer syncs them to OneDrive
		- use a short path
		- if in doubt, default:
		  	- click on This PC in Windows Explorer
		  	- click on your C Drive (path: `C:\`)
		  	- copy TinyModelClassroom to there (final location: `C:\TinyModelClassroom`)
		- if it won't let you do that,
		  	- click on Users, then on `<your-username>` (path: `C:\Users\<your-username>`)
		   	- copy TinyModelClassroom to there (final location: `C:\Users\<your-username>\TinyModelClassroom`)

- **Setup and Run:** 
	- Double-click Setup.bat. Setup usually takes 10–20 minutes and will tell you when it's finished.
	- If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
	- Once setup completes successfully, double-click Open Classroom.bat.
	
## Usage
**Starting and stopping**
- Double-click `Open Classroom.bat`. Two things will open.
    - the classroom itself, in your default web browser
    - a **terminal window**: a plain window of text, usually black, with **Tiny Model Classroom** in its title bar. You may also hear it called *Command Prompt*, the *command window*, or the *console*; they all mean this window.
- The terminal window is the classroom's engine, and the browser tab is only its screen. Keep the terminal window open the whole time you're using the classroom. You can minimize it, but don't close it.
- To stop, close the terminal window (or click into it and press **Ctrl+C**, then type **Y**, then press **Enter**). The browser tab will say the classroom is closed within a few seconds.

**Your first model**
1. In the sidebar, open **Classroom** and choose **Train a Tiny Model**.
2. Choose **Hatchling**. It's the smallest, fastest lesson, and it finishes in about a minute with an NVIDIA graphics card; longer without.
3. Follow the pages in order. Each one explains one idea, and **Continue** takes you to the next. If you want more detail, open the questions with ••• in front of them.
4. Make a guess about what the model will write, then press **Start training** and watch it learn.
5. When it's finished, **Talk to it**, then see **What happened?** From there you can print its report, or save it as a PDF from your browser's print window.

**After that**
- Try **Storyteller**: the same steps with a bigger model and more practice, where you can change the settings yourself.
- **Run history** (in the sidebar) keeps every model you've trained. Open one to look at it again, print a finished one's report (or save it as a PDF), or delete it.
- **Where everything is kept** (bottom of the sidebar) shows the folders for your models, datasets and saved profiles, with links that open them.

**Testing**
- With the classroom open, double-click `tests\Run Tests.bat` to run the automated tests. They take several minutes and open a test page in your browser. **Keep that tab in front until they finish:** browsers slow down tabs you aren't looking at, and the tests will crawl. Runs named `TEST:` in your Run history come from the tests, and you can delete them. See [tests/README_TESTS.md](tests/README_TESTS.md) for what they check.

**Uninstalling**
- Close the classroom first (close its terminal window).
- Want to keep anything? Copy the `runs` folder (your trained models) and the `profiles` folder (your saved training profiles) somewhere else first.
- Delete the classroom's folder (for example, `C:\TinyModelClassroom`). Everything the classroom made lives inside it: its own copy of Python and PyTorch, the datasets, your runs, your profiles, and the trash.
- Optional, to free more space: two downloads were cached outside that folder, so the next install would be faster. You can delete them too:
	- the Hugging Face download cache, where the stories came from: `C:\Users\<your-username>\.cache\huggingface`
	- pip's download cache, which can hold a copy of PyTorch (a few GB): `C:\Users\<your-username>\AppData\Local\pip\Cache`
- Python itself was installed separately. If nothing else on your computer uses it, uninstall it from **Settings → Apps → Installed apps → Python 3.12**.
  
## Found a bug?
Please tell me! [Open an issue](https://github.com/Seperis/tiny-model-classroom/issues) and include:
- what you were doing
- what you expected to happen
- what happened instead
- a screenshot, if you can
  
## Who can talk to the classroom
The classroom only listens to this computer, and it refuses requests from websites, so a page you visit can't start, stop or delete anything. Programs running on your computer can still reach it, the same way they can reach your files, so this isn't a lock against software you've installed.

## Datasets
- **TinyStories:** Ronen Eldan and Yuanzhi Li (2023), "TinyStories: How Small Can Language Models Be and Still Speak Coherent English?", arXiv:2305.07759. CDLA-Sharing-1.0 license. Downloaded from Hugging Face [roneneldan/TinyStories](https://huggingface.co/datasets/roneneldan/TinyStories), snapshot `f54c09fd23315a6f9c86f9dc80f725de7d8f9c64`. These stories were themselves written by AI (GPT-3.5 and GPT-4).
- **Tiny Shakespeare:** Andrej Karpathy (char-rnn, 2015). MIT license. Downloaded from Hugging Face [Trelis/tiny-shakespeare](https://huggingface.co/datasets/Trelis/tiny-shakespeare), revision `2225a5674b252d623cfb151ef099d179629c2f49`.

## AI Assistance
This was brainstormed, designed, and coded with the assistance of Claude Opus 5.5, ChatGPT-6.2 Sol, and Gemini Auto (Neon/Helium; routing unconfirmed). See [docs/AI_ASSISTANCE.md](docs/AI_ASSISTANCE.md) for more information.

## License
MIT. See [LICENSE](LICENSE). The datasets have their own licenses, listed under Datasets above.
