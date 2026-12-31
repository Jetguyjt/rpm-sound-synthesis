# RPM Sound Synthesis

I recorded the exhaust of a Cadillac CT5-V Blackwing, analyzed the recordings using Fourier transforms, and recreated the sound in Python. I then hooked it up to my Honda Civic so the sound changes with the car’s actual RPM.

## How it works

I recorded the exhaust at different RPMs from 1000 to 4000. I used Fourier transforms to find the frequencies that make up the sound, along with their amplitudes and phases.

The synth uses these measurements to generate sound in real time and interpolates between recordings as the RPM changes. Anything above 4000 RPM is extrapolated.

## Try it yourself

You'll need Python with Tkinter and a working audio output. I tested this on macOS with Python 3.13.

Download the project, open a terminal in the project folder and run:

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install numpy scipy soundfile sounddevice
.venv/bin/python src/synth.py
```

Start with your volume low and move the RPM slider around. No car or additional hardware is needed.

## Running it in my car

I used an OBDLink EX connected to my Honda Civic Si's OBD-II port to read live RPM data. I mapped the Civic's idle and redline to the Blackwing's so the two rev ranges line up.

The code for this is in [live_synth.py](src/live_synth.py).
