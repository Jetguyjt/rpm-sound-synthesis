"""Real vs generated check. Renders the synth at each clip's true rpm and
scores it against the real recording (metrics from how_it_works.md section 7).

    python src/compare.py            # print the table
    python src/compare.py --save     # also write wavs + overlay plots to reference/
"""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf

from engine import EngineSound, WINDOWS, AUDIO, SR

REF = Path(__file__).resolve().parent.parent / "reference"


def load_window(rpm):
    fname, a, b = WINDOWS[rpm]
    x, sr = sf.read(AUDIO / fname)
    if x.ndim > 1:
        x = x.mean(axis=1)
    b = len(x) / sr if b is None else b
    seg = x[int(a * sr):int(b * sr)]
    return seg - seg.mean(), sr


def metrics(x, sr):
    rms = np.sqrt(np.mean(x ** 2))
    crest = np.max(np.abs(x)) / rms
    mag = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / sr)
    hf = np.sum(mag[f > 300] ** 2) / np.sum(mag ** 2)
    floor = np.median(mag) / np.max(mag)
    return rms, crest, hf, floor


def render(eng, rpm, seconds=4.0, settle=1.0):
    eng.set_rpm(rpm)
    eng.cur_rot = eng.target_rot          # snap, don't glide in from elsewhere
    eng.phi = eng.phases_for(rpm).copy()
    n_settle = int(settle * SR / eng.BLOCK)
    n_keep = int(seconds * SR / eng.BLOCK)
    for _ in range(n_settle):
        eng.render(eng.BLOCK)
    return np.concatenate([eng.render(eng.BLOCK) for _ in range(n_keep)])


def best_corr(real, gen, sr, base):
    """Slide 4 generated cycles across the whole real window, best correlation."""
    from scipy.signal import fftconvolve
    n = int(4 * sr / base)
    tpl = gen[:n] - gen[:n].mean()
    num = fftconvolve(real, tpl[::-1], mode="valid")
    c1 = np.cumsum(np.insert(real, 0, 0.0))
    c2 = np.cumsum(np.insert(real ** 2, 0, 0.0))
    s = c1[n:] - c1[:-n]
    var = (c2[n:] - c2[:-n]) - s ** 2 / n
    ncc = num / np.sqrt(np.maximum(var, 1e-12) * np.sum(tpl ** 2))
    return float(np.max(ncc)), int(np.argmax(ncc))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true",
                    help="write generated wavs + overlay plots to reference/")
    args = ap.parse_args()

    np.random.seed(0)
    eng = EngineSound(announce=True)

    print(f"\n  {'rpm':>5}  {'rms r/g':>13}  {'crest r/g':>11}  "
          f"{'hf% r/g':>11}  {'floor r/g':>13}  {'corr':>5}")
    for i, rpm in enumerate(sorted(WINDOWS)):
        real, sr = load_window(rpm)
        true_rpm = eng.bases[i] * 120.0
        gen = render(eng, true_rpm)
        rr, rc, rh, rf = metrics(real[:int(4 * sr)], sr)   # same length as gen
        gr, gc, gh, gf = metrics(gen, SR)
        corr, off = best_corr(real, gen, sr, eng.bases[i])
        print(f"  {rpm:5d}  {rr:.3f}/{gr:.3f}  {rc:5.2f}/{gc:5.2f}  "
              f"{100*rh:4.1f}/{100*gh:4.1f}  {rf:.1e}/{gf:.1e}  {corr:5.2f}")

        if args.save:
            sf.write(REF / f"generated_{rpm}rpm.wav", gen, SR)
            overlay(real[off:], gen, sr, rpm, eng.bases[i])


def overlay(real, gen, sr, rpm, base):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n = int(4 * sr / base)
    fig, ax = plt.subplots(figsize=(10, 4))
    t = np.arange(n) / sr * 1000
    ax.plot(t, real[:n], label="real", lw=1)
    ax.plot(t, gen[:n], label="generated", lw=1, alpha=0.8)
    ax.set_xlabel("ms")
    ax.set_title(f"{rpm} rpm - waveform (4 cycles)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REF / f"overlay_{rpm}rpm_waveform.png", dpi=110)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4))
    for x, lab in ((real, "real"), (gen, "generated")):
        mag = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        f = np.fft.rfftfreq(len(x), 1 / sr)
        m = f < 1400
        ax.semilogy(f[m], mag[m] / mag.max(), label=lab, lw=1)
    ax.set_xlabel("Hz")
    ax.set_title(f"{rpm} rpm - spectrum")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REF / f"overlay_{rpm}rpm_fft.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
