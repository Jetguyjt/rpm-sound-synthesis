"""RPM slider -> live engine tone, learned from the recordings.

At startup it reads the processed clips and measures, for each rpm, the strength
of every partial in a dense half-order comb (partial k sits at k*(rpm/120); the
firing frequency is k=8). Moving the slider interpolates that measured recipe.

On top of the tonal comb it adds the things a pure tone stack is missing, which
the real-vs-generated comparison showed:
  - a broadband turbulence floor present at ALL rpm (the "grass" in the real FFT)
  - an amplitude pulse on each firing, so the waveform punches like the real
    barks instead of being a smooth wave
  - soft saturation for grit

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
PHASE = np.random.RandomState(0).uniform(0, 2 * np.pi, KMAX)

LP_B = [0.18]                   # lowpass for the rumble part of the noise
LP_A = [1.0, -0.82]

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


def build_table():
    """Measure the half-order envelope of each clip (normalized to firing = 1)."""
    rpms = sorted(WINDOWS)
    table = []
    for rpm in rpms:
        fname, a, b = WINDOWS[rpm]
        x, sr = sf.read(AUDIO / fname)
        if x.ndim > 1:
            x = x.mean(axis=1)
        b = len(x) / sr if b is None else b
        seg = x[int(a * sr):int(b * sr)]
        seg = seg - seg.mean()
        mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        f = np.fft.rfftfreq(len(seg), 1 / sr)
        base = rpm / 120
        half = base / 2                        # tile the spectrum, no gaps between bins
        amps = []
        for k in K:
            tgt = k * base
            m = (f >= tgt - half) & (f <= tgt + half)
            amps.append(mag[m].max() if m.any() else 0.0)
        amps = np.array(amps)
        table.append(amps / amps[7])          # normalize to firing (k=8)
    return np.array(rpms, float), np.array(table)


RPMS, ENV = build_table()


def amps_for(rpm):
    # interpolate each partial's strength across the measured rpms
    return np.array([np.interp(rpm, RPMS, ENV[:, i]) for i in range(KMAX)])


def noise_ramp(rpm):
    return np.clip((rpm - 700) / 4800.0, 0.0, 1.3)


state = {
    "target_rot": 1500 / 60,
    "cur_rot": 1500 / 60,
    "gain": 0.25,
    "noise": 0.5,
    "harmonic": True,
    "phase": 0.0,
    "lp_zi": np.zeros(1),
}


def callback(outdata, frames, time, status):
    start = state["cur_rot"]
    end = start + (state["target_rot"] - start) * 0.25
    state["cur_rot"] = end

    rot = np.linspace(start, end, frames)
    ph = state["phase"] + np.cumsum(2 * np.pi * rot / SR)
    state["phase"] = ph[-1] % (2 * np.pi)
    rpm = 0.5 * (start + end) * 60

    if state["harmonic"]:
        amps = amps_for(rpm)
        tonal = np.zeros(frames)
        for i, k in enumerate(K):
            tonal += amps[i] * np.sin((k / 2.0) * ph + PHASE[i])
        tonal /= amps.sum()

        # broadband turbulence floor: rumble (lowpassed) + a touch of full-band air.
        # kept low at idle (the real idle clip is clean) and grows with rpm.
        nz = np.random.randn(frames)
        low, state["lp_zi"] = lfilter(LP_B, LP_A, nz, zi=state["lp_zi"])
        bed = low + 0.05 * nz
        nlev = (0.12 + 0.32 * noise_ramp(rpm)) * state["noise"]

        base = 0.85 * tonal + nlev * bed

        # pulse on every firing (4 per rotation) -> the impulsive "bark".
        # kept shallow so it doesn't smear energy onto the firing frequency and
        # bury the resonance that dominates the real sound in the midrange.
        fire = np.exp(2.5 * (np.cos(4 * ph) - 1.0))
        sig = base * (0.72 + 0.28 * fire)
        sig = np.tanh(1.5 * sig)
    else:
        sig = np.sin(4 * ph)             # bare firing tone to compare

    outdata[:, 0] = (sig * state["gain"]).astype(np.float32)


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

    tk.Label(root, text="chuff / turbulence").pack(pady=(10, 0))
    tk.Scale(root, from_=0.0, to=1.0, resolution=0.01, orient="horizontal",
             length=300, command=on_noise, showvalue=False).set(0.5)

    tk.Label(root, text="volume").pack(pady=(10, 0))
    tk.Scale(root, from_=0.0, to=0.6, resolution=0.01, orient="horizontal",
             length=300, command=on_gain, showvalue=False).set(0.25)

    on_rpm(1500)

    stream = sd.OutputStream(samplerate=SR, channels=1, blocksize=BLOCK,
                             callback=callback)
    stream.start()
    try:
        root.mainloop()
    finally:
        stream.stop()
        stream.close()
