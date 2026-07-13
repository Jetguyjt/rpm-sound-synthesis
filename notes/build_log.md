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

## Phase 2 Notes

First real look at the actual sound. The car is a Cadillac CT5-V Blackwing, so
it's a V8. A 4-stroke V8 fires 4 times per revolution, which means the firing
frequency is just rpm/15 (rpm * 8 / 120). That's the number I'm trying to find
in the recordings.

Prep was simple. Pulled the audio out of each .MOV to a wav, then cut each clip
down to just the exhaust part by ear (skipping the bit where I say the rpm).
Windows I used are in data/rpm_labels/segments.csv - idle 3-5s, 1000 3-end,
1500 4-8, 2000 4-8, 2500 5-9, 3000 6-12, 3500 7-13, 4000 5-11. idle and 1000 are
long steady holds, the rest hold steady inside those windows.

Did the analysis in two notebooks. first one (check for 1000rpm.ipynb) was just
me poking at the 1000 clip - load it, plot the waveform, zoom in 50ms and see
that it actually repeats. once that made sense I built the real one
(process all rpms.ipynb): set up each clip with its rpm and window, slice out the
exhaust part, run an fft on it, and use find_peaks to pull out the frequency
spikes. saved a labeled fft plot per clip (outputs/fft/*_fft_peaks.png) and a
table (outputs/fft/rpm_frequency_peaks.csv).

The result is the good part. for each clip I grabbed the detected peak closest to
the predicted rpm/15, and it lines up every single time, within about 4%:

  600(idle) -> 40.0    1000 -> 69.4    1500 -> 99.0    2000 -> 138.5
  2500 -> 164.5    3000 -> 204.3    3500 -> 231.2    4000 -> 266.8   (Hz)

so the relationship is basically a straight line, slope 1/15 Hz per rpm. idle
sits around 40 Hz which works out to ~600 rpm.

thing I noticed: it's not one clean tone. every clip has a whole ladder of evenly
spaced peaks (the all_detected_peaks column in the csv), and the firing frequency
is just one rung on that ladder. that stack of harmonics is what makes it sound
like an exhaust instead of a beep, so it's probably what I'll need to recreate in
phase 3.

Limitations:
- the rpm I say out loud is just me reading the tach, so a few % off is expected.
  that's probably where the small mismatches come from.
- 4000 is as high as I could go (soft limiter on a rental), so I have no data
  past ~267 Hz. anything higher I'll have to extrapolate.
- these 9 clips are all I've got. the car was a rental in another state, no way
  to re-record.

Next (phase 3): actually build the synth. stack harmonics locked to rpm/15, set
each harmonic's loudness from what I measured, and compare generated vs real by
ear and by overlaying the ffts.

- built program to play sound at RPM
- only plays sound as RPM / 15
  - sounds nothing like the engine, so the other peaks in the fft's matter a lot more than i initially thought. they aren't just noise