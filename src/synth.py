"""RPM slider -> live engine tone, resynthesized from the recordings.

At startup this measures, for each recorded rpm, the amplitude AND phase of
every partial in the half-order comb (partial k sits at k*(rpm/120); the firing
frequency is k=8), plus how much broadband noise the real clip has and how loud
it is. The slider then interpolates that measured recipe.

The phases are the important part: the real waveform is a big coherent pressure
pulse because the partials are phase-aligned. Random phases (the earlier
version) turn that pulse into a shapeless hum. Using the measured phases makes
the generated waveform take the same shape as the real one.

run it with:
    python src/synth.py
"""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import lfilter

SR = 44100
BLOCK = 512

KMAX = 48                       # partials, half-order spacing (k=8 = firing)
K = np.arange(1, KMAX + 1)
N_PERIODS = 6                   # analysis window length, in full engine cycles

LP_B = [0.10]                   # lowpass for the rumble part of the noise
LP_A = [1.0, -0.90]             # darker than before - the real texture is smooth
BED_RMS = 0.23                  # rms of the raw noise bed (for normalizing)

AUDIO = Path(__file__).resolve().parent.parent / "data" / "processed_audio"

# clip -> (file, exhaust window start, end)  (end None = to end of clip)
WINDOWS = {
    1000: ("1000rpm.wav", 3, None),
    1500: ("1500rpm.wav", 4, 8),
    2000: ("2000rpm.wav", 4, 8),
    2500: ("2500rpm.wav", 5, 9),
    3000: ("3000rpm.wav", 6, 12),
    3500: ("3500rpm.wav", 7, 13),
    4000: ("4000rpm.wav", 5, 11),
}


def _complex_partials(x, sr, base):
    """Single-bin DFT at every partial frequency k*base over x."""
    n = len(x)
    t = np.arange(n) / sr
    # (KMAX, n) matrix of probes; fine at these sizes
    probes = np.exp(-2j * np.pi * np.outer(K * base, t))
    return probes @ x * (2.0 / n)


def _extract_clip(seg, sr, rpm):
    """Measure partial amps+phases, noise level, and fit quality for one clip."""
    # coarse base frequency from the FFT peak near the predicted firing freq
    mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1 / sr)
    m = (f > rpm / 15 * 0.92) & (f < rpm / 15 * 1.08)
    base0 = f[m][np.argmax(mag[m])] / 8.0

    cycle = sr / base0                       # samples per full engine cycle
    n_win = int(round(N_PERIODS * cycle))
    best = None
    for s0 in np.linspace(0, len(seg) - n_win, 5).astype(int):
        x = seg[s0:s0 + n_win]
        # refine base: maximize energy at the strong partials
        for base in base0 * (1 + np.linspace(-0.015, 0.015, 31)):
            n = int(round(N_PERIODS * sr / base))
            if s0 + n > len(seg):
                continue
            xx = seg[s0:s0 + n]
            t = np.arange(n) / sr
            e = 0.0
            for k in (6, 8, 16):
                e += np.abs(np.exp(-2j * np.pi * k * base * t) @ xx) ** 2
            if best is None or e > best[0]:
                best = (e, s0, base)
    _, s0, base = best
    n = int(round(N_PERIODS * sr / base))
    x = seg[s0:s0 + n]

    c = _complex_partials(x, sr, base)
    amps = np.abs(c)
    phases = np.angle(c)
    # common time origin: firing partial (k=8) phase = 0
    phases = phases - (K / 8.0) * phases[7]

    # how well does the tonal stack alone explain the real window?
    t = np.arange(n) / sr
    recon = sum(amps[i] * np.cos(2 * np.pi * K[i] * base * t + np.angle(c)[i])
                for i in range(KMAX))
    corr = np.corrcoef(x, recon)[0, 1]
    resid_rms = np.sqrt(max(np.mean(x ** 2) - np.mean(recon ** 2), 0.0))
    return amps, phases, resid_rms, corr, base


def build_table():
    rpms = sorted(WINDOWS)
    amp_t, phi_t, noise_t, base_t = [], [], [], []
    for rpm in rpms:
        fname, a, b = WINDOWS[rpm]
        xx, sr = sf.read(AUDIO / fname)
        if xx.ndim > 1:
            xx = xx.mean(axis=1)
        b = len(xx) / sr if b is None else b
        seg = xx[int(a * sr):int(b * sr)]
        seg = seg - seg.mean()
        amps, phases, resid, corr, base = _extract_clip(seg, sr, rpm)
        amp_t.append(amps)
        phi_t.append(phases)
        noise_t.append(resid)
        base_t.append(base)
    return (np.array(rpms, float), np.array(amp_t), np.array(phi_t),
            np.array(noise_t), np.array(base_t))


print("measuring harmonic recipes from the recordings...", end=" ", flush=True)
RPMS, AMP_T, PHI_T, NOISE_T, BASES = build_table()
print("done")


def output_device():
    """Pick an audio output. Works around macOS sometimes having no default
    (PortAudio reports device -1 even though the speakers exist)."""
    import sounddevice as sd
    try:
        sd.query_devices(kind="output")
        return None                      # default is fine, use it
    except Exception:
        pass
    devs = sd.query_devices()
    outs = [i for i, d in enumerate(devs) if d["max_output_channels"] > 0]
    if not outs:
        raise RuntimeError("no audio output device found")
    for i in outs:
        if "speaker" in devs[i]["name"].lower():
            return i
    return outs[0]


def _bracket(rpm):
    j = int(np.clip(np.searchsorted(RPMS, rpm) - 1, 0, len(RPMS) - 2))
    w = np.clip((rpm - RPMS[j]) / (RPMS[j + 1] - RPMS[j]), 0.0, 1.0)
    return j, w


def amps_for(rpm):
    j, w = _bracket(rpm)
    return AMP_T[j] * (1 - w) + AMP_T[j + 1] * w


def noise_for(rpm):
    j, w = _bracket(rpm)
    return NOISE_T[j] * (1 - w) + NOISE_T[j + 1] * w


def phases_for(rpm):
    return PHI_T[int(np.argmin(np.abs(RPMS - rpm)))]


state = {
    "target_rot": 1500 / 60,
    "cur_rot": 1500 / 60,
    "gain": 1.0,
    "noise": 1.0,               # 1.0 = the measured amount of noise
    "harmonic": True,
    "phase": 0.0,
    "phi": phases_for(1500).copy(),
    "lp_zi": np.zeros(1),
    "wob": 0.0,                 # slow rpm wobble (real engines aren't steady)
    "aj": 0.0,                  # slow amplitude unevenness, cycle to cycle
}


def callback(outdata, frames, time, status):
    start = state["cur_rot"]
    end = start + (state["target_rot"] - start) * 0.25
    state["cur_rot"] = end

    # slight rpm wobble - a held rev drifts a little, it's never a pure tone
    state["wob"] = 0.95 * state["wob"] + 0.05 * np.random.randn()
    rot = np.linspace(start, end, frames) * (1 + 0.02 * state["wob"])
    ph = state["phase"] + np.cumsum(2 * np.pi * rot / SR)
    # partials run at (k/2)*ph, so the full cycle is 4*pi of ph - wrapping at
    # 2*pi would sign-flip every odd (half-order) partial
    state["phase"] = ph[-1] % (4 * np.pi)
    rpm = 0.5 * (start + end) * 60

    if state["harmonic"]:
        # glide each partial's phase toward the nearest measured set (no clicks)
        tgt = phases_for(rpm)
        d = (tgt - state["phi"] + np.pi) % (2 * np.pi) - np.pi
        state["phi"] += 0.08 * d

        amps = amps_for(rpm)
        tonal = np.zeros(frames)
        for i, k in enumerate(K):
            tonal += amps[i] * np.sin((k / 2.0) * ph + state["phi"][i])

        # broadband turbulence at the measured level, gently pulsed at firing
        nz = np.random.randn(frames)
        low, state["lp_zi"] = lfilter(LP_B, LP_A, nz, zi=state["lp_zi"])
        bed = (low + 0.05 * nz) / BED_RMS
        fire = np.exp(2.5 * (np.cos(4 * ph) - 1.0))
        sig = tonal + noise_for(rpm) * state["noise"] * bed * (0.75 + 0.25 * fire)

        # cycle-to-cycle unevenness: some bangs land harder than others
        state["aj"] = 0.85 * state["aj"] + 0.15 * np.random.randn()
        sig = sig * (1 + 0.3 * state["aj"])
    else:
        sig = 0.25 * np.sin(4 * ph)      # bare firing tone to compare

    # gain drives INTO the tanh: past ~2 it gets louder and a little grittier
    # (saturates) instead of clipping, so it can be cranked for the car
    outdata[:, 0] = np.tanh(sig * state["gain"]).astype(np.float32)


def on_rpm(value):
    rpm = int(float(value))
    state["target_rot"] = rpm / 60
    tag = "  (extrapolated past the 4000 ceiling)" if rpm > 4000 else ""
    readout.set(f"{rpm} rpm    firing = {rpm / 15:.1f} Hz{tag}")


def on_gain(value):
    state["gain"] = float(value)


def on_noise(value):
    state["noise"] = float(value)


def on_harmonic():
    state["harmonic"] = harmonic_var.get()


if __name__ == "__main__":
    import tkinter as tk
    import sounddevice as sd

    root = tk.Tk()
    root.title("rpm -> engine tone")

    tk.Label(root, text="RPM", font=("Helvetica", 14)).pack(pady=(14, 0))

    rpm_slider = tk.Scale(root, from_=600, to=8000, resolution=50,
                          orient="horizontal", length=460, command=on_rpm,
                          showvalue=False)
    rpm_slider.set(1500)
    rpm_slider.pack(padx=20)

    readout = tk.StringVar()
    tk.Label(root, textvariable=readout, font=("Helvetica", 16)).pack(pady=6)

    harmonic_var = tk.BooleanVar(value=True)
    tk.Checkbutton(root, text="engine harmonics (off = bare firing tone)",
                   variable=harmonic_var, command=on_harmonic).pack()

    tk.Label(root, text="chuff / turbulence (1.0 = measured)").pack(pady=(10, 0))
    tk.Scale(root, from_=0.0, to=2.0, resolution=0.05, orient="horizontal",
             length=300, command=on_noise, showvalue=False).set(1.0)

    tk.Label(root, text="volume (past ~2 it saturates, on purpose)").pack(pady=(10, 0))
    tk.Scale(root, from_=0.0, to=8.0, resolution=0.1, orient="horizontal",
             length=300, command=on_gain, showvalue=False).set(1.0)

    on_rpm(1500)

    stream = sd.OutputStream(samplerate=SR, channels=1, blocksize=BLOCK,
                             callback=callback, device=output_device())
    stream.start()
    try:
        root.mainloop()
    finally:
        stream.stop()
        stream.close()
