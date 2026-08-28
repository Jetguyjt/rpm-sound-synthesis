"""RPM slider -> live engine tone. Thin GUI front-end on the EngineSound core.

run it with:
    python src/synth.py
"""
import tkinter as tk

import sounddevice as sd

from engine import EngineSound, output_device

eng = EngineSound(start_rpm=1500)


def on_rpm(value):
    rpm = int(float(value))
    eng.set_rpm(rpm)
    tag = "  (extrapolated past the 4000 ceiling)" if rpm > 4000 else ""
    readout.set(f"{rpm} rpm    firing = {rpm / 15:.1f} Hz{tag}")


def on_gain(value):
    eng.gain = float(value)


def on_noise(value):
    eng.noise = float(value)


def on_harmonic():
    eng.harmonic = harmonic_var.get()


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

stream = sd.OutputStream(samplerate=eng.SR, channels=1, blocksize=eng.BLOCK,
                         callback=eng.callback, device=output_device())
stream.start()
try:
    root.mainloop()
finally:
    stream.stop()
    stream.close()
