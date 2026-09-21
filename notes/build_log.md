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
correlate 0.5-0.83 once aligned. still not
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
recording, not a spec sheet.

## Phase 4 Notes

went after the two things my ears kept flagging (the hiss and the top end being
soft) plus a pile of stuff the compare numbers pointed at. checked the compare
loop in as src/compare.py first so every change had a number attached.

### the hiss, finally

turns out the noise measurement was the problem, not the noise synthesis. i was
calling "noise" everything the 48 partials didn't explain - which includes wind
gusts hitting the mic. new way: read the actual floor between the harmonic peaks
(running median over frequency kills the peaks), split it into 5 bands, and take
a low percentile across 1s chunks - real turbulence in a held rev is steady,
wind gusts aren't, so the percentile throws them out. comes out 10-35% quieter
than the old estimate and almost all of it lives below 400hz. the synth then
shapes white noise through a matching filterbank instead of one fixed lowpass.
hf% at 1000rpm went from 5.5 to 2.8 against the real clip's 2.5. it was
literally 2x too hissy before.

### the pipe doesn't move

the 330-410 resonance is the exhaust plumbing, fixed in absolute frequency. but
i had it baked into each rpm's recipe, so interpolating 2500->3000 dragged the
bump from 329 to 409 like it was glued to the harmonic. split it out: per clip,
smooth the log-amps and pool the leftover bumps across all clips by absolute
frequency - repeatable structure survives (boosts near 425/800/975, dips near
350/650/880). recipes now store the engine source with the pipe divided out and
the pipe gets multiplied back in at play time. measured the fix: the 2x-firing
partial now dips ~20% crossing the 360-375 trough instead of staying boosted the
whole way through. also means above 4000 the pipe color stays put instead of
pitching up with the recipe.

### bangs that land uneven

measured the cycle-to-cycle spread of the firing bangs off the clips: 0.14-0.35,
rising with rpm. every firing now gets its own gain drawn from that spread
(uniform not gaussian, so the crest doesn't grow with window length; capped at
0.25 because the measurement gets polluted by slicing drift at high rpm). crest
at 2000-3000 came up from ~3.0 flat to 3.3-3.7 vs real 4.0-4.5. 3500/4000 read
hot now, but those are the loudest clips = the ones the phone agc squashed, so
i'm not chasing that number.

### load + overrun

the car knows its own load, so live_synth now reads pid 0x04 alongside rpm and
the synth tilts with it - more load, brighter and harder. and lifting off from
up high (load ~0 + revs falling) fades in overrun pops: sparse impulses gating
bursts of low-mid noise while the tonal stack darkens. both are heuristic - i
have no recordings under load - marked as such everywhere. the --test sweep
fakes load from the slope so you can hear it at a desk, and the slider app got
a load slider and a pops checkbox. demo wavs in outputs/.

### mining the pull

tracked rpm through the whole in-cabin pull (comb score on the half-order
ladder + viterbi, anchored at the idle start - the harmonic families are
genuinely ambiguous in-cabin and continuity from the known idle is what pins
the right one; double-checked with a peak decode at the loudest point, 7 clean
comb hits vs 3 for the rival interpretation). hoped it would give me recipe
data above 4000. it doesn't - the pull only reaches ~3340. but driving the
synth along the tracked trajectory gives the first dynamic comparison, and the
spectrogram contours line up (reference/pull_compare_spectrograms.png). the
trajectory is in data/rpm_labels/pull_rpm.csv.

### small stuff

recipes cache to outputs/recipes_cache.npz, re-measured only when the wavs or
engine.py change - startup is instant now. compare overlays align at best lag
before plotting so you can actually see the pulse-for-pulse tracking.
## phase 5: the big bangs

the crest gap at 2000 (real 4.45, synth ~3.3) has been bugging me. suspects in
order: not enough partials, then the firing spread. extended the comb recon of
the real clips to 128 partials as a test - crest didn't move, and only ~1% of
real energy sits above the k=48 line, so kmax is off the hook.

the actual answer is in the per-firing peak distribution. it isn't just a
spread, it's skewed: at 2000-3500 a few percent of bangs land 1.5-2x the
median, and the single loudest bang in a window is basically what sets a
seconds-long crest. my bounded uniform (capped so crest wouldn't grow with
window length) was clipping exactly that tail off.

so measurement now also grabs the fraction of big bangs and how big the
biggest one is (max/median, capped at 2.1), per clip. synthesis rolls that
dice per firing: usually the uniform spread, occasionally a big one. crest at
2000 now walks 3.2-3.7 across renders vs the real 4.45 - and that real number
is one 4-second draw; the 3000 clip is long enough to slide the window and its
crest swings 3.2-4.1, which the synth now matches (3.9-4.5). so the shapes
overlap, the 2000 target was partly a lucky loud window.

leftover: hf% at 3000 reads 41 vs the real 51 even though the measured recipe
itself is at 46 - a few points die in the tanh and under the noise bed. not
chasing it yet.

## phase 6: no new data, so squeeze the old

can't record anything new for now, so this round is all code against the same
seven clips.

### the label lie

each recipe was keyed to its clip's nominal rpm (1000, 2000, ...) but the
measured rpms are 1054, 2078, 3053... so playing "3000" was actually blending
the 3000 recipe with 13% of the 3500 one - every clip got diluted by its
neighbor at its own rpm. the interpolation grid is now the measured rpms.
hf at 3000 went 41 -> 45 (the recipe itself holds 46, real is 51), rms and
crest at the low end snapped into place, corr up a notch mid-range. cheapest
fix of the whole project.

### tried and thrown away

multi-window recipe measurement (median / rms-mean / best-3 pooling across 7
windows per clip): phase coherence between windows is only 0.5-0.9 so complex
averaging shrinks everything, and amp pooling diluted the recipes and dropped
rms 10-20%. the single best-window pick was already doing the right thing.
reverted. also checked extrapolating per-partial amp trends above 4000: source
level and centroid wander with no rpm trend at all - the phone agc flattened
whatever loudness progression existed, there's nothing to fit.

### past the ceiling

above the last measured clip the recipe used to freeze - only the partials
sliding under the fixed pipe filter changed. now there's a declared heuristic
on top (same spirit as the load tilt), capped 4000 past the ceiling so the
slider to 8000 actually goes somewhere:
- +2 dB per 1000 rpm into the tanh so it grits up
- the energy walks up the comb. first cut was a flat brightening on top of
  the dB ramp, which just stacked loudness. now it's a (k/8)^0.35x tilt
  renormalized to the same energy, then the dB ramp on top - so the scream
  moves up (centroid k 8 at 4000 -> 22 at 8000) without doubling up on gain.
  a v8 at 8000 is the 2-5 kHz partials, not the firing fundamental
- noise bed grows per band, mostly the top ones (intake roar, valvetrain)
- everything that makes a held rev ragged widens a bit: rpm wobble, the
  per-firing spread, the big-bang odds, the slow sway

all of it unmeasured, marked as such in the code. it's what my ear says a
limiter-less version of the same engine does, nothing more.
demo: outputs/demo_sweep_redline.wav, 1000->7000 pull with an overrun fall.
