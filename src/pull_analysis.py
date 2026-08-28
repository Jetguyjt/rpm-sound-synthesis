"""Pull the rpm trajectory out of the in-cabin pull and compare the synth
driven along it against the real clip.

The pull is the only recording where rpm actually moves, so it's the only
dynamic check available. Tracking is a comb score over the half-order ladder
(spacing rpm/120) with viterbi smoothing - the firing line alone is too easy
to lose in the cabin boom.

    python src/pull_analysis.py

writes:
    data/rpm_labels/pull_rpm.csv           t, rpm
    reference/pull_rpm_track.png           spectrogram with the track on it
    reference/generated_pull.wav           synth driven along the trajectory
    reference/pull_compare_spectrograms.png
"""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from engine import EngineSound, SR

ROOT = Path(__file__).resolve().parent.parent
PULL = ROOT / "data" / "processed_audio" / "in cabin pull.wav"
REF = ROOT / "reference"

# blackwing idle->4000 measured range maps rpm/120 base to 5-33 Hz; leave
# headroom above in case the pull went higher than the held clips
BASE_LO, BASE_HI = 4.6, 57.0


def track_rpm(x, sr, n=16384, hop=2048):
    """Comb-score every candidate base per frame, viterbi the smoothest path."""
    w = np.hanning(n)
    f = np.fft.rfftfreq(n, 1 / sr)
    frames = []
    for i in range(0, len(x) - n, hop):
        L = np.log(np.abs(np.fft.rfft(x[i:i + n] * w)) + 1e-9)
        frames.append(np.clip(L - median_filter(L, size=201), 0, None))
    frames = np.array(frames)
    t = np.arange(len(frames)) * hop / sr

    bases = np.exp(np.arange(np.log(BASE_LO), np.log(BASE_HI), 0.005))
    kw = {2: 0.6, 3: 0.4, 4: 1.0, 6: 0.6, 8: 1.6, 10: 0.5, 12: 0.8, 16: 0.9}
    S = np.zeros((len(frames), len(bases)))
    used = np.zeros(len(bases))
    for k, wgt in kw.items():
        cols = np.clip((bases * k / f[1]).astype(int), 0, len(f) - 1)
        # midpoints of the comb should be empty for the true base - penalizing
        # them keeps the track off broadband cabin boom, which scores on-grid
        # and off-grid alike
        mid = np.clip((bases * (k + 0.5) / f[1]).astype(int), 0, len(f) - 1)
        ok = bases * k >= 30.0        # below ~30 Hz there's nothing to score
        S[:, ok] += wgt * (frames[:, cols[ok]] - 0.6 * frames[:, mid[ok]])
        used[ok] += wgt
    S /= np.maximum(used, 1e-9)

    # anchor the start: the clip opens at idle (strong lone firing line ~44 Hz)
    # and an engine can't teleport - a tight slew keeps the track from hopping
    # onto the 1.5x/2x harmonic families mid-clip
    width = 8                      # +-4% per frame ~= 87%/s, enough for shifts
    cost = S[0].copy()
    cost[bases > 7.0] = -1e9       # start below ~840 rpm
    back = np.zeros((len(frames), len(bases)), dtype=int)
    for i in range(1, len(frames)):
        for j in range(len(bases)):
            lo, hi = max(0, j - width), min(len(bases), j + width + 1)
            a = lo + np.argmax(cost[lo:hi])
            back[i, j] = a
        cost = cost[back[i]] + S[i]

    path = np.zeros(len(frames), dtype=int)
    path[-1] = np.argmax(cost)
    for i in range(len(frames) - 1, 0, -1):
        path[i - 1] = back[i, path[i]]
    return t, bases[path] * 120.0


def render_along(eng, t, rpm):
    """Drive the synth along the trajectory, load faked from the slope."""
    out = []
    hop_s = eng.BLOCK / SR
    tt = np.arange(0, t[-1], hop_s)
    rr = np.interp(tt, t, rpm)
    slope = np.gradient(rr, hop_s)
    for r, sl in zip(rr, slope):
        eng.set_rpm(r)
        eng.load = 0.85 if sl > 500 else (0.02 if sl < -500 else 0.35)
        want = 1.0 if (sl < -800 and r > 1500) else 0.0
        eng.overrun += (want - eng.overrun) * 0.05
        out.append(eng.render(eng.BLOCK))
    return np.concatenate(out)


def spec(ax, x, sr, title):
    n, hop = 8192, 1024
    w = np.hanning(n)
    S = np.array([np.abs(np.fft.rfft(x[i:i + n] * w))
                  for i in range(0, len(x) - n, hop)])
    f = np.fft.rfftfreq(n, 1 / sr)
    t = np.arange(S.shape[0]) * hop / sr
    m = f < 900
    ax.pcolormesh(t, f[m], 20 * np.log10(S[:, m].T + 1e-6),
                  cmap="magma", shading="auto")
    ax.set_ylabel("Hz")
    ax.set_title(title, fontsize=10)
    return t, f


def main():
    x, sr = sf.read(PULL)
    if x.ndim > 1:
        x = x.mean(axis=1)

    print("tracking rpm through the pull...")
    t, rpm = track_rpm(x, sr)
    print(f"  {t[-1]:.1f} s, rpm {rpm.min():.0f}-{rpm.max():.0f}")

    with open(ROOT / "data" / "rpm_labels" / "pull_rpm.csv", "w") as fh:
        fh.write("t_seconds,rpm\n")
        for a, b in zip(t, rpm):
            fh.write(f"{a:.3f},{b:.0f}\n")

    fig, ax = plt.subplots(figsize=(14, 6))
    spec(ax, x, sr, "in-cabin pull, tracked firing line")
    ax.plot(t, rpm / 15, "c-", lw=1.5, label="tracked firing (rpm/15)")
    ax.set_xlabel("s")
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(REF / "pull_rpm_track.png", dpi=110)
    plt.close(fig)

    print("rendering the synth along the trajectory...")
    eng = EngineSound(announce=False)
    eng.gain = 1.0
    gen = render_along(eng, t, rpm)
    sf.write(REF / "generated_pull.wav", gen, SR)

    fig, axes = plt.subplots(2, 1, figsize=(14, 9), sharex=True)
    spec(axes[0], x, sr, "real (in-cabin - cabin boom and road noise included)")
    spec(axes[1], gen, SR, "generated, driven along the tracked rpm")
    axes[1].set_xlabel("s")
    fig.tight_layout()
    fig.savefig(REF / "pull_compare_spectrograms.png", dpi=110)
    plt.close(fig)
    print("wrote pull_rpm.csv, pull_rpm_track.png, generated_pull.wav, "
          "pull_compare_spectrograms.png")


if __name__ == "__main__":
    main()
