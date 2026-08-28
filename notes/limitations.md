# Limitations
These recordings are from an iPhone, not a calibrated microphone.
Possible limitations:
- automatic gain control
- clipping on loud exhaust
- reduced low bass
- wind or background noise

24

- microphone position changes
- spoken RPM labels may be approximate
- recording distance may not be consistent
These limitations do not ruin the project. They are part of the measurement problem.

## stuff i actually ran into (phase 2/3)

the big one is the windy sound. these were recorded outside on a phone, so
there's a constant airy/windy hiss baked into every clip - wind moving across the
mic, road, background. problem is real exhaust has its own airy turbulence too
(gas rushing past the valves and down the pipe), and to a phone mic the two are
basically the same thing: broadband noise with no pitch.

(phase 4 update: mostly beaten. the fix wasn't separating wind from exhaust -
still can't - it was measuring the noise floor properly (between the harmonic
peaks instead of "everything the tonal stack missed") and discounting gusts by
taking a low percentile over time, since held-rev turbulence is steady and
gusts aren't. hf% now sits within a point or two of the real clips instead of
2x over. what remains: any STEADY wind in a clip is still counted as exhaust
turbulence - only the gusty part gets thrown out.)

other stuff:
- the iphone mic isn't calibrated and almost certainly has auto gain control, so
  it quietly turns the loud parts down. means i can't trust absolute loudness
  between clips, only the shape of each one.
- weak on low bass, so the deep rumble (the low orders) is under-recorded. the
  chest-feel part of a v8 barely made it into the files.
- only 9 clips, one afternoon, a rental in another state - no way to go back and
  get more or cleaner recordings.
- nothing above 4000 rpm (soft limiter on the rental), so the whole top of the
  rev range is extrapolation, not measurement.
- rpm labels are just me reading the tach out loud, so every clip is off by a few
  percent from what i said.
- the synth still can't quite match the real transients at 2000 - the real
  exhaust there punches harder than mine (crest 4.45 vs 3.3). above 3000 the
  crest comparison is muddied by the agc squashing the real peaks.
- load response and overrun pops are heuristic - nothing was recorded under
  load, so those layers have no measurement behind them, just physics
  direction and ear.