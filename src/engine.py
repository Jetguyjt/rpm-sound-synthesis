"""Engine-sound core. synth.py (slider) and live_synth.py (obd) are thin
front-ends on top of EngineSound.

At startup this measures, per recorded rpm, the amplitude and phase of every
partial in the half-order comb (partial k sits at k*(rpm/120), firing is k=8)
plus the noise floor per band; render/callback blend that measured recipe at
whatever rpm is asked for. The phases matter as much as the amplitudes - the
real waveform is a coherent pressure pulse because the partials line up.
"""
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import median_filter
from scipy.signal import butter, hilbert, lfilter, sosfilt, sosfilt_zi, sosfiltfilt

SR = 44100
BLOCK = 512

KMAX = 48                       # partials, half-order spacing (k=8 = firing)
K = np.arange(1, KMAX + 1)
N_PERIODS = 6                   # analysis window length, in full engine cycles

# noise bed bands (Hz). the bed is shaped per rpm from the measured floor
# spectrum instead of one fixed lowpass
NOISE_BANDS = [(20, 150), (150, 400), (400, 900), (900, 2500), (2500, 8000)]

AUDIO = Path(__file__).resolve().parent.parent / "data" / "processed_audio"
CACHE = Path(__file__).resolve().parent.parent / "outputs" / "recipes_cache.npz"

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


# ---------------------------------------------------------------------------
# measurement: pull the recipe out of the recordings
# ---------------------------------------------------------------------------

def _complex_partials(x, sr, base):
    """Single-bin DFT at every partial frequency k*base over x."""
    n = len(x)
    t = np.arange(n) / sr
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


def _noise_floor_bands(seg, sr, base):
    """Broadband floor per band, harmonics excluded, wind gusts discounted.

    The old estimate (total residual rms) scooped up wind gusts and everything
    the tonal stack missed, which is why the synth came out too hissy. This
    one reads the actual floor between the comb peaks: running median over
    frequency kills the peaks, and taking a low percentile across 1 s chunks
    throws away moments where wind buffets the mic. Exhaust turbulence in a
    held rev is steady, gusts aren't."""
    n = sr
    hop = n // 2
    w = np.hanning(n)
    wpow = np.mean(w ** 2)
    df = sr / n
    med_bins = max(3, int(round(2.5 * base / df)) | 1)
    f = np.fft.rfftfreq(n, 1 / sr)

    per_chunk = []
    for s0 in range(0, len(seg) - n + 1, hop):
        mag2 = np.abs(np.fft.rfft(seg[s0:s0 + n] * w)) ** 2
        floor = median_filter(mag2, size=med_bins, mode="nearest")
        ms = [2.0 * floor[(f >= a) & (f < b)].sum() / (n * n * wpow)
              for a, b in NOISE_BANDS]
        per_chunk.append(ms)
    return np.sqrt(np.percentile(np.array(per_chunk), 30, axis=0))


def _firing_stats(seg, sr, base):
    """Cycle-to-cycle spread of the firing bangs (std/mean of per-firing
    envelope peaks, slow drift removed). Real bangs land uneven - measured at
    0.14-0.35 across the clips, rising with rpm. The distribution is also
    right-skewed: a few percent of bangs land 1.5-2x the median, and those
    outliers are most of the crest in a seconds-long window. Returns
    (cv, fraction of big bangs, big-bang size as a ratio to the median)."""
    f0 = 8 * base
    sos = butter(2, [0.6 * f0, 3.5 * f0], "bandpass", fs=sr, output="sos")
    env = np.abs(hilbert(sosfiltfilt(sos, seg)))
    p = sr / f0
    peaks = np.array([env[int(i * p):int((i + 1) * p)].max()
                      for i in range(int(len(env) / p))])
    slow = median_filter(peaks, size=15, mode="nearest")
    r = peaks / slow
    med = np.median(r)
    cv = float(np.std(peaks - slow) / np.mean(peaks))
    big = float(np.mean(r > 1.5 * med))
    # tail top = the loudest observed bang, not a percentile - the rare
    # loudest one is exactly what sets the crest of a seconds-long window
    tail = float(np.clip(r.max() / med, 1.55, 2.1))
    return cv, big, tail


def _fit_pipe_filter(amp_t, bases):
    """Estimate the exhaust plumbing's fixed-frequency coloration.

    The resonance around 330-410 Hz belongs to the pipes, not the engine, so it
    sits at the same absolute frequency in every clip while the partials slide
    underneath it. Per clip: smooth the log-amps over ~180 Hz, keep the bumps.
    The bumps, pooled across all clips in absolute frequency, are the filter."""
    pts_f, pts_r = [], []
    for amps, base in zip(amp_t, bases):
        la = np.log(amps + 1e-9)
        w = max(3, int(round(180.0 / base)) | 1)
        pts_f.append(K * base)
        pts_r.append(la - median_filter(la, size=w, mode="nearest"))
    f = np.concatenate(pts_f)
    r = np.concatenate(pts_r)

    grid = np.arange(0.0, 1500.0, 25.0)
    h = np.zeros_like(grid)
    for i, g in enumerate(grid):
        m = np.abs(f - g) < 37.5
        if m.any():
            h[i] = np.median(r[m])
    # only trust the band where several clips' partials overlap
    h[(grid < 150) | (grid > 1200)] = 0.0
    k5 = np.hanning(5)
    h = np.convolve(h, k5 / k5.sum(), mode="same")
    return grid, np.exp(h)


def build_table(audio_dir=AUDIO, verbose=False):
    """Measured recipes, cached. Re-measures when the wavs or this file change."""
    keys = ("rpms", "amps", "phases", "noise", "bases", "cv", "big",
            "filt_f", "filt_h")
    stamp = np.array([max((audio_dir / f).stat().st_mtime
                          for f, _, _ in WINDOWS.values()),
                      Path(__file__).stat().st_mtime])
    if audio_dir == AUDIO and CACHE.exists():
        z = np.load(CACHE)
        if "stamp" in z and np.array_equal(z["stamp"], stamp):
            return {k: z[k] for k in keys}
    tab = _measure_all(audio_dir, verbose)
    if audio_dir == AUDIO:
        np.savez(CACHE, stamp=stamp, **tab)
    return tab


def _measure_all(audio_dir, verbose=False):
    """Measure the recipe for every clip. Returns a dict of tables.

    Amps are stored with the pipe filter divided OUT (the "source" recipe);
    synthesis multiplies the filter back in at whatever rpm is being played,
    so the resonance stays put in absolute frequency instead of getting
    smeared by the rpm interpolation."""
    rpms = sorted(WINDOWS)
    amp_t, phi_t, noise_t, base_t, cv_t, big_t = [], [], [], [], [], []
    for rpm in rpms:
        fname, a, b = WINDOWS[rpm]
        xx, sr = sf.read(audio_dir / fname)
        if xx.ndim > 1:
            xx = xx.mean(axis=1)
        b = len(xx) / sr if b is None else b
        seg = xx[int(a * sr):int(b * sr)]
        seg = seg - seg.mean()
        amps, phases, resid, corr, base = _extract_clip(seg, sr, rpm)
        bands = _noise_floor_bands(seg, sr, base)
        amp_t.append(amps)
        phi_t.append(phases)
        noise_t.append(bands)
        base_t.append(base)
        cv, big, tail = _firing_stats(seg, sr, base)
        cv_t.append(cv)
        big_t.append((big, tail))
        if verbose:
            print(f"  {rpm:5d} rpm: base {base:6.2f} Hz  fit r={corr:.2f}  "
                  f"floor rms {np.sqrt((bands**2).sum()):.4f}  (old resid {resid:.3f})")

    filt_f, filt_h = _fit_pipe_filter(amp_t, base_t)
    src_t = [amps / np.interp(K * base, filt_f, filt_h)
             for amps, base in zip(amp_t, base_t)]
    return {
        "rpms": np.array(rpms, float),
        "amps": np.array(src_t),          # source recipe (pipe divided out)
        "phases": np.array(phi_t),
        "noise": np.array(noise_t),
        "bases": np.array(base_t),
        "cv": np.array(cv_t),
        "big": np.array(big_t),
        "filt_f": filt_f,
        "filt_h": filt_h,
    }


def output_device():
    """Pick an audio output. Works around macOS sometimes reporting no default
    (PortAudio device -1) even though the speakers exist."""
    import sounddevice as sd
    try:
        sd.query_devices(kind="output")
        return None                      # default is fine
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


# ---------------------------------------------------------------------------
# the engine
# ---------------------------------------------------------------------------

class EngineSound:
    """Measured, rpm-driven exhaust synthesizer. Set the rpm, pull audio."""

    SR = SR
    BLOCK = BLOCK

    def __init__(self, audio_dir=AUDIO, start_rpm=1500, announce=True):
        if announce:
            print("measuring harmonic recipes from the recordings...",
                  end=" ", flush=True)
        tab = build_table(audio_dir)
        # interpolation grid = each clip's MEASURED rpm, not its nominal
        # label - the "3000" clip is really ~3060, and keying recipes to the
        # labels blends every clip with its neighbor even at its own rpm
        self.rpms = tab["bases"] * 120.0
        self.amp_t = tab["amps"]
        self.phi_t = tab["phases"]
        self.noise_t = tab["noise"]
        self.bases = tab["bases"]
        self.cv_t = tab["cv"]
        self.big_t = tab["big"]
        self.filt_f = tab["filt_f"]
        self.filt_h = tab["filt_h"]
        if announce:
            print("done")

        # user-facing controls
        self.gain = 1.0
        self.noise = 1.0            # 1.0 = the measured amount of noise
        self.harmonic = True
        # the recordings are held free revs at light throttle, call that 0.35.
        # more load = stronger firing = brighter/louder (heuristic - no
        # under-load recordings to measure it from)
        self.load = 0.35
        self.overrun = 0.0          # 0..1, lift-throttle burble/pops

        # audio state
        r = start_rpm / 60.0
        self.target_rot = r
        self.cur_rot = r
        self.phase = 0.0
        self.phi = self.phases_for(start_rpm).copy()
        self.wob = 0.0              # slow rpm wobble (never a perfect tone)
        self.aj = 0.0               # slow loudness sway (mic distance, drift)
        self.fire_ph = 0.0          # unwrapped rev phase, for counting firings
        self.fire_idx = -1
        self.fire_gain = 1.0

        # noise filterbank: one bandpass per measured band, white noise in,
        # each band scaled to the floor level measured off the clips
        self.band_sos = [butter(2, band, "bandpass", fs=SR, output="sos")
                         for band in NOISE_BANDS]
        self.band_zi = [sosfilt_zi(s) * 0.0 for s in self.band_sos]
        rng = np.random.default_rng(0)
        test = rng.standard_normal(2 * SR)
        self.band_norm = np.array(
            [np.sqrt(np.mean(sosfilt(s, test) ** 2)) for s in self.band_sos])

        # overrun pops: sparse impulses -> ~35 ms decaying envelope -> gates
        # a burst of low-mid noise
        self.pop_sos = butter(2, [120, 700], "bandpass", fs=SR, output="sos")
        self.pop_zi = sosfilt_zi(self.pop_sos) * 0.0
        self.pop_env_zi = np.zeros(1)

    # ---- recipe lookup ----

    def _bracket(self, rpm):
        j = int(np.clip(np.searchsorted(self.rpms, rpm) - 1, 0,
                        len(self.rpms) - 2))
        w = np.clip((rpm - self.rpms[j]) / (self.rpms[j + 1] - self.rpms[j]),
                    0.0, 1.0)
        return j, w

    def _over_ceiling(self, rpm):
        # how far past the last measured clip, in thousands of rpm (capped).
        # nothing is recorded up there, so everything keyed off this is
        # heuristic - only the pipe filter re-coloring the climbing partials
        # is real
        return min(max(rpm - self.rpms[-1], 0.0), 4000.0) / 1000.0

    def amps_for(self, rpm):
        # interpolate the source recipe, then put the pipe coloration back on
        # at this rpm's actual partial frequencies
        j, w = self._bracket(rpm)
        src = self.amp_t[j] * (1 - w) + self.amp_t[j + 1] * w
        amps = src * np.interp(K * rpm / 120.0, self.filt_f, self.filt_h)
        x = self._over_ceiling(rpm)
        if x:
            # past the ceiling: louder (+2 dB per 1000 rpm, drives the tanh
            # harder = grittier) and the energy migrates UP the comb - at
            # 8000 a v8 is dominated by the 2-5 kHz partials, not the firing
            # fundamental. the tilt is energy-preserving (renormalized) so
            # it moves the scream up without also stacking loudness on top
            # of the dB ramp
            e0 = np.sum(amps ** 2)
            amps = amps * (K / 8.0) ** (0.35 * x)
            amps = amps * np.sqrt(e0 / np.sum(amps ** 2)) * 10 ** (2.0 * x / 20)
        return amps

    def noise_for(self, rpm):
        j, w = self._bracket(rpm)
        bands = self.noise_t[j] * (1 - w) + self.noise_t[j + 1] * w
        x = self._over_ceiling(rpm)
        if x:
            # more turbulence up top, and mostly hiss (intake roar,
            # valvetrain thrash live in the top bands)
            bands = bands * (1 + x * np.array([0.1, 0.15, 0.25, 0.45, 0.6]))
        return bands

    def cv_for(self, rpm):
        j, w = self._bracket(rpm)
        return self.cv_t[j] * (1 - w) + self.cv_t[j + 1] * w

    def big_for(self, rpm):
        j, w = self._bracket(rpm)
        return self.big_t[j] * (1 - w) + self.big_t[j + 1] * w

    def phases_for(self, rpm):
        return self.phi_t[int(np.argmin(np.abs(self.rpms - rpm)))]

    # ---- control ----

    def set_rpm(self, rpm):
        self.target_rot = rpm / 60.0

    # ---- synthesis ----

    def render(self, frames):
        """Compute the next `frames` mono samples as a float array."""
        start = self.cur_rot
        end = start + (self.target_rot - start) * 0.25
        self.cur_rot = end

        # slight rpm wobble - a held rev drifts, it's never a pure tone.
        # near the limit the engine gets ragged: combustion goes less
        # repeatable, so the wobble deepens with rpm past the ceiling
        xc = self._over_ceiling(0.5 * (start + end) * 60)
        self.wob = 0.95 * self.wob + 0.05 * np.random.randn()
        rot = np.linspace(start, end, frames) * (1 + (0.02 + 0.008 * xc) * self.wob)
        cum = np.cumsum(2 * np.pi * rot / SR)
        ph = self.phase + cum
        phu = self.fire_ph + cum        # unwrapped copy, counts firings
        self.fire_ph = phu[-1]
        # partials run at (k/2)*ph, so the full cycle is 4*pi of ph - wrapping
        # at 2*pi would sign-flip every odd (half-order) partial
        self.phase = ph[-1] % (4 * np.pi)
        rpm = 0.5 * (start + end) * 60

        if self.harmonic:
            # glide each partial's phase toward the nearest measured set
            tgt = self.phases_for(rpm)
            d = (tgt - self.phi + np.pi) % (2 * np.pi) - np.pi
            self.phi = self.phi + 0.08 * d

            amps = self.amps_for(rpm)
            # load tilt: more throttle = stronger firing = brighter. overrun
            # counts as fully lifted
            lt = self.load - 0.35 - 0.5 * self.overrun
            if lt:
                amps = amps * (1 + 0.55 * lt * np.clip((K - 8) / 16.0, 0, 1))
            tonal = np.zeros(frames)
            for i, k in enumerate(K):
                tonal += amps[i] * np.sin((k / 2.0) * ph + self.phi[i])

            # broadband turbulence shaped like the measured floor, pulsed at firing
            nz = np.random.randn(frames)
            bands = self.noise_for(rpm)
            bed = np.zeros(frames)
            for i, s in enumerate(self.band_sos):
                y, self.band_zi[i] = sosfilt(s, nz, zi=self.band_zi[i])
                bed += y * (bands[i] / self.band_norm[i])
            fire = np.exp(2.5 * (np.cos(4 * ph) - 1.0))
            sig = tonal + self.noise * (1 + 0.4 * lt) * bed * (0.75 + 0.25 * fire)

            if self.overrun > 1e-3:
                # unburnt fuel lighting off in the pipes: random pops
                imp = ((np.random.rand(frames) < 14.0 * self.overrun / SR)
                       * (0.5 + np.random.rand(frames)))
                env, self.pop_env_zi = lfilter(
                    [1.0], [1.0, -0.99935], imp, zi=self.pop_env_zi)
                pn, self.pop_zi = sosfilt(self.pop_sos, np.random.randn(frames),
                                          zi=self.pop_zi)
                sig = sig + 1.2 * env * pn

            # per-firing unevenness: each bang lands a bit different, at the
            # spread measured off the clips. gain switches between bangs
            # (quarter-cycle offset lands the seam at the fire pulse minimum)
            idxs = np.floor((phu + np.pi / 4) / (np.pi / 2)).astype(np.int64)
            uq = np.unique(idxs)
            # capped at 0.25: above that the measurement is inflated by period
            # slicing drifting against the pulses over 1000+ firings. uniform,
            # not gaussian - a bounded spread, so crest doesn't grow with the
            # number of firings in the window
            # firing spread widens past the ceiling too - unmeasured, but
            # every engine fires more uneven the closer it runs to its limit
            a = np.sqrt(3.0) * min(self.cv_for(rpm) + 0.03 * xc, 0.32)
            # plus the measured chance of a big bang, 1.5x-tail the median -
            # the right tail of the real distribution, and where most of the
            # crest in a seconds-long window comes from
            pbig, tail = self.big_for(rpm)
            pbig = min(pbig + 0.02 * xc, 0.2)
            g = np.empty(len(uq))
            for i, u in enumerate(uq):
                if u == self.fire_idx:
                    g[i] = self.fire_gain
                elif np.random.rand() < pbig:
                    g[i] = 1.5 + (tail - 1.5) * np.random.rand()
                else:
                    g[i] = 1 + a * (2 * np.random.rand() - 1)
            self.fire_idx = uq[-1]
            self.fire_gain = g[-1]
            sig = sig * g[np.searchsorted(uq, idxs)]

            # plus a slow sway on top (mic distance / agc drift scale)
            self.aj = 0.85 * self.aj + 0.15 * np.random.randn()
            sig = sig * (1 + (0.15 + 0.03 * xc) * self.aj) * (1 + 0.25 * lt)
        else:
            sig = 0.25 * np.sin(4 * ph)      # bare firing tone to compare

        # gain drives INTO the tanh: past ~2 it gets louder and grittier
        # (saturates) instead of clipping
        return np.tanh(sig * self.gain)

    def callback(self, outdata, frames, time, status):
        """sounddevice OutputStream callback."""
        outdata[:, 0] = self.render(frames).astype(np.float32)
