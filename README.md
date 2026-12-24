# Tiny Model Classroom
Learn the basics of pretraining an LLM, the vocabulary needed to understand what's going on, and in the process, actually pretrain a tiny LLM of your very own.

![The Welcome page of Tiny Model Classroom: three choices (Just Watch, Create a Model, and Broken on Purpose), with the lesson steps listed down the left side](docs/images/welcome.png)
<p align="center">
  <a href="docs/images/teach-model-write.png"><img src="docs/images/teach-model-write.png" width="32%" alt="Pick a lesson: three ready lessons (First Look, Storyteller and Bard in Training) and three marked Coming soon"></a>
  <a href="docs/images/model-practice.png"><img src="docs/images/model-practice.png" width="32%" alt="How does it practice? Four hyperparameter settings with plain explanations, and what they add up to"></a>
  <a href="docs/images/model-what-you-see.png"><img src="docs/images/model-what-you-see.png" width="32%" alt="What You'll See While It Learns: a numbered picture of the training page, with an explanation for each number"></a>
</p>

## Current status (v0.1.0)

**Works now**
- Windows only
- Create a Model workflow, with three lessons: First Look, Storyteller, and Bard in Training
- The full walkthrough: meet the data, split it, see how a model reads, choose a size and settings, review, predict, then watch it train live
- Watch it grow up: its writing at every stage of training
- Talk to it, with a temperature setting, and see its top guesses for the next token
- What happened?, plus a printable PDF report of any run
- Run history: open, print, or delete any past run
- Save your own training profiles from Storyteller or Bard in Training
- Works with screen readers and the keyboard

**Coming soon**
- Just Watch (auto mode)
- Broken on Purpose lessons
- Intermediate and Advanced lessons: *Bigger Brain*, *Longer Practice*, and *Bigger Brain, Hard Book*

**Currently planned**
- Additional Beginner, Intermediate, Advanced, and Broken on Purpose lessons
- Additional Just Watch (auto mode) model options
- Additional tiny datasets
- Option for user to use their own datasets
- Settings that are remembered between visits
- Mac and Linux

**Good to know**
- Only one model trains at a time.
- Without an NVIDIA graphics card it still works, just more slowly.
- Setup downloads about 1 GB of stories, plus PyTorch.

## About
You are my target audience if you:
- have never taken Machine Learning and/or didn't even know Machine Learning was a thing (it happens)
- *have* taken Machine Learning and forgot it/learned nothing/learned jupyter notebook personally hated you and it left a scar (not uncommon)
- have never trained a small LLM 
- *have* trained a small LLM and you:
	- have no idea what happened between it not existing and it existing (possible reasons: drugs, alcohol, way too many graphs, panic due to someone mentioning linear algebra)
	- used straight up python because people said it was easy and haven't recovered yet (guess: they didn't tell you a python version did they?)
	- used jupyter notebook because people said it was easy and have no memory after clicking Run All (yep)
- like testing programs of random people; please test this one, doing my day job on my hobbies is miserable and I need someone to break this please

## Installation
- **Get the classroom:** 
	- Download Zip: 
		- click the green Code button above
		- choose 'Download ZIP'
		- navigate to location of zip file
		- unzip (right-click → Extract All). Don't run anything from inside the ZIP.
		- move contents of unzipped folder to installation location
	- Clone: 
		- in terminal, cd to installatoin location
		- git clone
	- Where to Install: 
		- installation drive should have at least 10 GB free
		- avoid Desktop and Documents folders if your computer syncs them to OneDrive
		- use a short path (example: C:\TinyModelClassroom)
		
- **Install Python:**
	- website: python.org:
	- version: 3.12 
	- tick "Add python.exe to PATH" during installation.

- **Setup and Run:** 
	- double-click Setup.bat. It takes 10 to 20 minutes the first time and tells you when it's done.
	- double-click Open Classroom.bat.

## Usage

## Notes

## AI Assistance
This was brainstormed, designed, and coded with the assistance of Claude Opus 5.5 and ChatGPT-6.2 Sol. See docs/AI_ASSISTANCE.md for more information.
