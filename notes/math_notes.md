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
ladder of evenly spaced peaks, not one spike. the spacing is basically the crank
rotation rate (rpm/60) and the peaks sit at multiples of it - the firing
frequency (rpm/15) is the 4th rung. you can see the full ladder in the
all_detected_peaks column of the csv and in the *_fft_peaks.png plots.

that stack of harmonics is what makes it sound like an exhaust and not a beep, so
recreating it - a bank of harmonics tied to rpm - is the job in phase 3.

## the ceiling problem

4000 is as high as the rental would rev (soft limiter), so I have no data above
266.7 Hz firing. higher rpm has to be extrapolated. the rpm/15 line extends
cleanly, but the harmonic loudness mix at higher rpm is a guess based on the
trend from idle to 4000 - so it's an assumption, not a measurement.
