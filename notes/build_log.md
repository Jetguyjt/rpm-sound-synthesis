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

## Phase 3 Notes

built the synth (src/synth.py) - an rpm slider that plays sound live. first
version was dumb simple: sine at rpm/15 plus a few harmonics on top with
loudness i basically made up. sounded like one of those party blowout whistles.
nothing like an engine. that's when it actually clicked that the other fft peaks
aren't noise sitting next to the "real" sound - they ARE the sound. so i had to
actually understand the harmonics.

### the harmonics, what i figured out

the exhaust note is a stack, not one tone. it's the firing frequency (rpm/15)
plus a whole ladder of tones above and below it, evenly spaced.

why they're spaced the way they are: the engine's real repeat cycle is TWO crank
revolutions - that's how long until the same cylinder fires into the same pipe
again, everything identical. so the slowest thing that repeats is once per 2 revs
= rpm/120 hz, and every peak in the fft has to sit at a multiple of that. the
strong peaks are the whole "engine orders" (multiples of rpm/60), and the firing
frequency is the 4th one. but there's also weaker stuff halfway between them (the
half-orders, rpm/120 spacing) - if all 8 cylinders were perfectly identical those
would cancel, but they're not (slightly different fueling, exhaust runner
lengths, the crossplane firing order), so the half-orders are real and they're a
big part of why a v8 sounds lumpy/burbly instead of smooth.

two things i didn't expect:
- the loudness of each harmonic is NOT fixed. at low rpm the firing frequency
  totally dominates and the sound is pretty clean. as rpm climbs the whole thing
  lights up - the lower orders (rumble) and the upper ones (rasp) both come alive.
  the "brightness" (how much energy is up high) climbs way faster than the pitch.
  at 1000 only ~3% of the energy is above 300hz, by 3000 it's ~50%. that's the
  "supporting parts screaming as you push it" feeling.
- there's a resonance around 330hz that stays put (the exhaust plumbing itself -
  the pipe length doesn't change with rpm). whatever harmonic passes through it
  gets boosted, so around 2500-3000 rpm there's this scream in the mids where a
  harmonic lands right on it. at 2500 that resonance peak is actually LOUDER than
  the firing frequency.

### the journey to something that sounds real

went through a bunch of bad versions, each one fixing what the last got wrong:
- pure harmonic stack -> blowout whistle
- added noise bursts to fake the exhaust "chuff" -> sounded like bees buzzing
- hand-tuned the harmonic loudness by hand -> hollow, like a dentist drill
- finally stopped guessing: made the synth measure the actual recipe straight off
  the recordings when it starts up. for each rpm it pulls every harmonic's
  loudness AND its phase (where in its cycle it starts), plus how much airy noise
  the clip has. the slider just blends between the measured recipes.

the phase thing was the real unlock. two sounds can have the exact same harmonic
loudnesses but line up differently in time and look/sound completely different.
the real waveform is a sharp punch on every firing because all the harmonics peak
together at that instant. random phases = shapeless hum. using the measured
phases made the generated waveform actually track the real one shape for shape
(overlaid them in reference/ to check). that one change moved it from
"unrecognizable fuzz" to "yeah that's the same waveform".

### checking it

wrote a compare loop that renders the synth at each rpm and lines it up against
the real clip: loudness matches to ~2%, the brightness curve matches (low ->
peaks mid -> comes back down), the harmonic ladder matches, and the waveforms
correlate 0.5-0.83 once aligned. full math writeup in how_it_works.md. still not
perfect - the real transients punch a little harder than mine, and it's all
extrapolation above 4000 since i have no data up there.

## the car version

live_synth.py - drives the synth off my actual car instead of the slider. reads
live rpm off the obd2 port with an obdlink ex (~50x a second) and plays the
matching sound out the laptop speakers (or the car bluetooth).

my civic and the blackwing don't share an idle or a redline, so it maps my rev
range onto the blackwing's - a straight line through both idle points and both
redline points. that way my idle sounds like its idle and my redline sounds like
its redline, and everything in between scales linearly. civic redlines at 6600,
blackwing at 6500, and the blackwing idle (600 rpm) i actually got from my idle
recording, not a spec sheet. full writeup in how_live_synth_works.md.