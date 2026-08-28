"""Live engine sound from the car's real rpm.

Reads rpm over OBD-II (OBDLink EX in the Civic's port, USB to the mac) and
drives the Blackwing synth with it, out of the mac's speakers.

The Civic's rev range is mapped onto the Blackwing's idle-to-redline, so the
two cars agree at both ends: my idle sounds like its idle, my redline sounds
like its redline. Straight line through those two points:

    synth rpm = BW_IDLE + (car rpm - CIVIC_IDLE)
                * (BW_REDLINE - BW_IDLE) / (CIVIC_REDLINE - CIVIC_IDLE)

2025 Civic Si: idle ~750, redline 6600.
CT5-V Blackwing: idle ~600 (measured from my idle clip - 40 Hz firing peak
* 15 = 600 rpm), redline 6500.

usage:
    python src/live_synth.py                     # find the OBDLink, connect, go
    python src/live_synth.py --port /dev/tty.usbserial-XXXX
    python src/live_synth.py --test              # no car: simulated rev sweep
"""
import argparse
import glob
import sys
import time

import sounddevice as sd

from engine import EngineSound, output_device

eng = EngineSound()   # measures the recipe from the recordings at startup

CIVIC_IDLE = 750.0
CIVIC_REDLINE = 6600.0
BW_IDLE = 600.0            # measured from the idle recording (40 Hz * 15)
BW_REDLINE = 6500.0
SLOPE = (BW_REDLINE - BW_IDLE) / (CIVIC_REDLINE - CIVIC_IDLE)

TICK = 0.02            # main loop period (s) - rpm poll + gain smoothing
STALE_S = 2.0          # mute if no rpm reading for this long
VOLUME = 6.0           # drive into the limiter; loud by default, the mac has
                       # to compete with the actual car (--volume to change)


def map_rpm(car_rpm):
    return max(BW_IDLE + (car_rpm - CIVIC_IDLE) * SLOPE, 0.0)


def set_rpm(car_rpm):
    eng.set_rpm(map_rpm(car_rpm))


def find_port():
    cands = sorted(glob.glob("/dev/tty.usbserial*") +
                   glob.glob("/dev/tty.usbmodem*"))
    return cands[0] if cands else None


def status_line(car_rpm, muted):
    s = map_rpm(car_rpm)
    tag = "   [muted]" if muted else (
        "   [pops] " if eng.overrun > 0.5 else "          ")
    line = (f"\r  car {car_rpm:5.0f} rpm  ->  synth {s:5.0f} rpm"
            f"  (firing {s / 15:5.1f} Hz)  load {eng.load * 100:3.0f}%{tag}")
    sys.stdout.write(line)
    sys.stdout.flush()


def gain_step(target):
    # smooth the master gain toward target so mutes/unmutes don't click
    eng.gain += (target - eng.gain) * 0.25


def run_test(seconds=None):
    """No car needed: idle, rev to redline, back down, repeat."""
    profile = [(0, 750), (2, 750), (6, 6600), (7, 6600), (9, 3000),
               (11, 5500), (13, 750), (15, 750)]     # (time, rpm) corners
    period = profile[-1][0]
    print("test mode: simulated rev sweep (ctrl-c to stop)")
    t0 = time.time()
    while seconds is None or time.time() - t0 < seconds:
        t = (time.time() - t0) % period
        for (t1, r1), (t2, r2) in zip(profile, profile[1:]):
            if t1 <= t <= t2:
                rpm = r1 + (r2 - r1) * (t - t1) / max(t2 - t1, 1e-9)
                slope = (r2 - r1) / max(t2 - t1, 1e-9)
                break
        set_rpm(rpm)
        # fake the load off the sweep's slope: climbing = on it, falling = lifted
        eng.load = 0.85 if slope > 500 else (0.02 if slope < -500 else 0.35)
        want = 1.0 if (slope < -800 and rpm > 1500) else 0.0
        eng.overrun += (want - eng.overrun) * 0.15
        gain_step(VOLUME)
        status_line(rpm, muted=False)
        time.sleep(TICK)


def run_obd(port):
    import obd
    if port is None:
        port = find_port()
    if port is None:
        print("no usb serial device found. is the OBDLink plugged into the mac?")
        print("look for it with:  ls /dev/tty.usb*")
        sys.exit(1)
    print(f"connecting to {port} ...")
    conn = obd.OBD(port, baudrate=115200, fast=True)
    if not conn.is_connected():
        print("couldn't talk to the car. checklist:")
        print("  - ignition on (engine running is best)")
        print("  - OBDLink seated in the port under the dash")
        print("  - try --port with the right /dev/tty.usb* device")
        sys.exit(1)
    print(f"connected ({conn.protocol_name()}). ctrl-c to stop.")

    last_ok = 0.0
    rpm = 0.0
    tick = 0
    load_ok = True
    load_nulls = 0
    hist = []                     # (t, rpm) for the overrun slope
    while True:
        r = conn.query(obd.commands.RPM)
        now = time.time()
        if not r.is_null():
            rpm = float(r.value.magnitude)
            set_rpm(rpm)
            last_ok = now
            hist.append((now, rpm))
            while hist and now - hist[0][0] > 0.5:
                hist.pop(0)

        # engine load every 5th tick (rpm keeps priority on the bus)
        tick += 1
        if load_ok and tick % 5 == 0:
            lr = conn.query(obd.commands.ENGINE_LOAD)
            if lr.is_null():
                load_nulls += 1
                load_ok = load_nulls < 20    # this ecu doesn't serve it, stop asking
            else:
                load_nulls = 0
                eng.load = float(lr.value.magnitude) / 100.0

        # overrun: throttle shut and revs falling from up high
        slope = 0.0
        if len(hist) >= 2 and hist[-1][0] > hist[0][0]:
            slope = (hist[-1][1] - hist[0][1]) / (hist[-1][0] - hist[0][0])
        want = 1.0 if (eng.load < 0.08 and slope < -300
                       and rpm > CIVIC_IDLE + 400) else 0.0
        eng.overrun += (want - eng.overrun) * 0.15

        muted = (now - last_ok) > STALE_S
        gain_step(0.0 if muted else VOLUME)
        status_line(rpm, muted)
        time.sleep(TICK)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="serial device of the OBDLink")
    ap.add_argument("--test", action="store_true", help="simulated rpm sweep")
    ap.add_argument("--seconds", type=float, help="auto-stop (for testing)")
    ap.add_argument("--volume", type=float, default=VOLUME,
                    help="loudness drive, ~1=studio 6=car (default 6)")
    args = ap.parse_args()
    VOLUME = args.volume

    # start silent; gain fades in once rpm readings arrive
    eng.gain = 0.0
    set_rpm(800)

    stream = sd.OutputStream(samplerate=eng.SR, channels=1,
                             blocksize=eng.BLOCK, callback=eng.callback,
                             device=output_device())
    stream.start()
    try:
        if args.test:
            run_test(args.seconds)
        else:
            run_obd(args.port)
    except KeyboardInterrupt:
        pass
    finally:
        print()
        stream.stop()
        stream.close()
