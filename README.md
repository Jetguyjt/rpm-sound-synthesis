# RPM Sound Synthesis
This project analyzes real car exhaust recordings and builds a simplified RPM-driven sound model.
The goal is to understand exhaust sound as a physical signal, using waveform plots, FFTs, spectrograms, harmonics, and listening comparisons.
This is a math and engineering project. Python is the tool used to analyze, model, and compare the sound.
## Current Status
Synth working: measures each recording's harmonic recipe at startup and plays it back live, driven by an rpm slider (src/synth.py) or real car rpm over OBD-II (src/live_synth.py). Full math writeup in how_it_works.md, live-rig writeup in how_live_synth_works.md.
## Core Pipeline
real exhaust recording -> signal analysis -> model -> generated sound -> real-vs-generated comparison
