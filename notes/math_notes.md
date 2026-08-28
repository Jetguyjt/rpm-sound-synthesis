# Math Notes

## the engine

Cadillac CT5-V Blackwing - supercharged 6.2L V8, so 8 cylinders, 4-stroke. the
cylinder count is what matters here, everything below depends on it.

## firing frequency

4-stroke means each cylinder fires once every 2 revolutions. so the rate of
exhaust pulses (firing frequency) is:

    firing freq (Hz) = rpm * cylinders / 120

for a V8 that's:

    firing freq = rpm * 8 / 120 = rpm / 15

another way to see it: a V8 fires 4 times per revolution, so the firing
frequency is 4x the crank rotation (rpm/60). this is the "4th engine order".

## what I expected before looking at the audio

| rpm  | rotation (rpm/60) | firing = rpm/15 |
|------|-------------------|-----------------|
| 600 (idle) | 10.0 Hz     | 40.0 Hz  |
| 1000 | 16.7 Hz           | 66.7 Hz  |
| 1500 | 25.0 Hz           | 100.0 Hz |
| 2000 | 33.3 Hz           | 133.3 Hz |
| 2500 | 41.7 Hz           | 166.7 Hz |
| 3000 | 50.0 Hz           | 200.0 Hz |
| 3500 | 58.3 Hz           | 233.3 Hz |
| 4000 | 66.7 Hz           | 266.7 Hz |

## what the recordings actually showed

took the exhaust window of each clip, ran an fft, pulled the peaks with
find_peaks, and grabbed the one closest to the predicted value. full numbers
(and every detected peak) in outputs/fft/rpm_frequency_peaks.csv.

| rpm  | predicted | measured | error |
|------|-----------|----------|-------|
| 600  | 40.0  | 40.0  | +0.0% |
| 1000 | 66.7  | 69.4  | +4.1% |
| 1500 | 100.0 | 99.0  | -1.0% |
| 2000 | 133.3 | 138.5 | +3.9% |
| 2500 | 166.7 | 164.5 | -1.3% |
| 3000 | 200.0 | 204.3 | +2.2% |
| 3500 | 233.3 | 231.2 | -0.9% |
| 4000 | 266.7 | 266.8 | +0.1% |

so the rpm/15 rule holds the whole way up. every measured peak is within ~4% of
the prediction and the errors aren't systematic - they're just from me eyeballing
the tach when I said the rpm. straight line, slope 1/15 Hz per rpm. idle firing
of ~40 Hz means the idle speed is about 40 * 15 = 600 rpm.

## the spectrum is a stack, not a tone

the exhaust isn't a single frequency. the fft of each clip comes out as a whole
ladder of evenly spaced peaks, not one spike. see the all_detected_peaks column
of the csv and the *_fft_peaks.png plots.

the strong peaks sit at the "engine orders" - multiples of the crank rotation
rate (rpm/60) - and the firing frequency (rpm/15) is the 4th order. so far so
good. but looking closer there's also weaker stuff sitting HALFWAY between those,
at multiples of rpm/120. the reason is the engine's real repeat period is 2 whole
revolutions (720 degrees of crank), not 1 - that's when the same cylinder fires
into the same pipe again. fourier says a signal that repeats every T seconds can
only hold frequencies at multiples of 1/T, and here T = 2 revs = 120/rpm seconds,
so the true fundamental is rpm/120. if all 8 cylinders were identical the odd
multiples would cancel and you'd only see the whole orders. they're not identical
(fueling, runner lengths, crossplane firing order), so the half-orders survive,
and they're a big chunk of the v8 burble.

so in the synth i index everything by k where partial k is at k*(rpm/120):
firing = k8, 2x firing = k16, etc.

## the harmonic loudness is NOT fixed (this surprised me)

i first assumed each harmonic had a set loudness and the whole stack just slid up
in frequency with rpm. wrong. two things:

- the sound gets brighter faster than it gets higher. at low rpm the firing
  frequency dominates and it's clean. as rpm climbs the lower orders (rumble) and
  the upper ones (rasp) both come up relative to firing. measured it as "fraction
  of energy above 300 hz": 1000 rpm ~3%, 2500 ~42%, 3000 ~49%, back to ~23% at
  4000. rises, peaks in the mids, comes back down.
- there's a resonance around 330 hz that stays put in absolute frequency (it's the
  exhaust pipe/plumbing, which doesn't change length with rpm). whatever harmonic
  happens to land near 330 gets boosted. at 2500 rpm the 8th order (2x firing) is
  right at ~330 and becomes the loudest peak in the whole clip - louder than the
  firing frequency itself. that's the mid-range scream.

so the recipe has to be measured per rpm, not assumed. that's exactly what the
synth does at startup (src/engine.py).

## phase matters as much as loudness

the fft peak heights only tell you HOW MUCH of each frequency. they don't tell
you where in its cycle each one starts (the phase). and phase is what sets the
shape of the waveform. the real exhaust waveform is a sharp punch on every firing
because all the harmonics reach their peak at the same instant. same peak heights
with random phases = a shapeless drone. so the synth measures the phase of every
harmonic too, not just its loudness.

## the ceiling problem

4000 is as high as the rental would rev (soft limiter), so I have no data above
266.7 Hz firing. higher rpm has to be extrapolated. the rpm/15 line extends
cleanly, but the harmonic loudness mix at higher rpm is a guess based on the
trend from idle to 4000 - so it's an assumption, not a measurement.
