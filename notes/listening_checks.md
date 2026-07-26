# Listening Checks
This file will track what I hear when comparing real and generated exhaust sounds.
The ear is part of the measurement system for this project.
## Notes
blackwing clips
-all stable rpm clips + idle are clear and have enough time to be listened to
-pull is in cabin so sounds bit diff but gives idea of how sound changes as rpm goes up

## Phase 2 - exhaust-only windows
went through each clip and marked where the steady exhaust is, after the part
where I say the rpm. times are seconds into the clip (also in segments.csv):
- idle: 3-5
- 1000: 3-end
- 1500: 4-8
- 2000: 4-8
- 2500: 5-9
- 3000: 6-12
- 3500: 7-13
- 4000: 5-11

these windows are what I'll compare against in phase 3 when I check the generated
sound against the real one by ear.

## Phase 3 - what the synth sounded like as i went

my ear was basically the debugger for this whole phase. each version was wrong in
a way i could hear, and the sound of the wrongness told me what to fix:
- v1 (pure harmonics): a party blowout whistle. too clean, too pure.
- v2 (added noise): bees buzzing. the noise bursts were too regular.
- v3 (hand-tuned harmonics): hollow, like a dentist drill. missing the low body.
- v4 (measured recipe + phases): finally reads as an engine. rumble at the bottom,
  brightens as it revs, the mid scream around 2500-3000 is there.

still-wrong stuff i can hear:
- too much wind / hiss. there's a constant airy layer over the top that's louder
  than the real thing. i think it's the wind noise from the recordings leaking
  into what the synth thinks is exhaust turbulence (see limitations). makes it
  sound a little staticy/fake even when the pitch and harmonics are right.
- the real clips punch a bit harder on each firing than mine do.
- above 4000 it's a guess (no recordings up there), so the top end is the least
  convincing part.

best A/B is in reference/ - generated_*.wav next to the real clips, plus the
overlay plots.