# Build Log
## Starting Point
I like cars and want to understand what is inside exhaust sound.
The first dataset is iPhone recordings where I say the RPM and then record the exhaust.
The goal is to analyze the real sound, build a simplified RPM-driven sound model, and compare generated audio against real clips.
This is mainly a math and engineering project. Python is the tool.
## Phase 1 Notes
### Environment Setup
Python version: 3.13.7
Environment check result: Environment check passed.
### What I set up
I transferred the raw recordings using airdrop
The files were saved in:
data/raw_recordings/
### What recordings I copied
1000,1500,2000,2500,3000,3500,4000 rpm stables
idle
in-cabin pull

23

### Which recording seems best to analyze first
1000 rpm
### First Anchor Clip
first_anchor_clip = 1000rpm.mov
reason = all are clear so seems smart to start at lowest rpm
## Phase 1 Completion
### What exists now
- GitHub repo
- project folders
- Python virtual environment
- raw recordings
- audio inventory
- build log
- math notes
- limitations note
- selected anchor clip