"""Estimate prominent attacks and a single stable pulse from a mono signal."""

import numpy as np


def _onsets(x, sr, hop):
    # Use overlapping Hann windows in batches, avoiding a whole-track spectrogram.
    width = 6 * hop
    window = np.hanning(width).astype("f")
    blocks = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, (width, width)), width
    )[::hop]
    flux = np.zeros(len(blocks))
    for first in range(1, len(blocks), 512):
        batch = blocks[first - 1:first + 512] * window
        spec = np.log1p(np.abs(np.fft.rfft(batch)) * (20 / np.sqrt(width)))
        diff = np.maximum(0, np.diff(spec, axis=0))
        flux[first:first + len(diff)] = np.linalg.norm(diff, axis=1)
    # The local floor adapts to material such as noisy foley tails.
    neighborhoods = np.lib.stride_tricks.sliding_window_view(np.pad(flux, 25), 51)
    lo, mid, hi = np.percentile(neighborhoods, [25, 50, 75], axis=1)
    floor = np.maximum(1.3 * mid + 2.1 * (hi - lo), 0.02 * flux.max())
    peaks = np.flatnonzero((flux > floor) & (flux > np.roll(flux, 1))
                           & (flux >= np.roll(flux, -1)))
    keep = []
    for i in peaks:
        # A lone steady tone leaks into neighboring bins as its phase changes.
        # Reject locally sinusoidal spans via the cosine recurrence at a 2 ms lag.
        center = (i - 1) * hop
        pre = x[max(0, center - 8 * hop):max(0, center - 2 * hop)]
        post = x[center:center + 3 * hop]
        if np.max(np.abs(post), initial=0) < 0.02 * np.max(np.abs(pre), initial=0):
            continue  # A hard cutoff also creates high-frequency flux.
        span = x[max(0, center - 8 * hop):center + 5 * hop]
        step = round(0.002 * sr)
        if len(span) > 4 * step:
            y = span[step:-step]
            z = span[2 * step:] + span[:-2 * step]
            norm = float(y @ y)
            if norm > 0 and np.linalg.norm(z - y * ((y @ z) / norm)) ** 2 < 1e-6 * norm:
                continue
        if keep and i - keep[-1] < 12:
            if flux[i] > flux[keep[-1]]:
                keep[-1] = i
        else:
            keep.append(i)
    # Refine isolated attacks in the original waveform when a clear edge exists.
    times = []
    for i in keep:
        center = (i - 1) * hop
        start = max(0, center - 3 * hop)
        segment = np.abs(x[start:center + 3 * hop])
        if segment.size and np.mean(segment[:hop]) < 0.06 * segment.max():
            center = start + np.argmax(segment >= segment.max() * 0.13)
        times.append(np.clip(center, 0, x.size - 1) / sr)
    return np.array(times), flux[keep]


def _fit(t, w, period, phase):
    # Fit the periodic grid repeatedly, tightening tolerance to suppress offbeats.
    for width in (0.17, 0.105, 0.075):
        k = np.rint((t - phase) / period)
        error = np.abs(t - (phase + period * k))
        selected = error <= min(0.065, period * width)
        if selected.sum() < 5:
            return None
        indices = k[selected]
        weights = w[selected]
        x = indices - np.average(indices, weights=weights)
        y = t[selected]
        denominator = (weights * x ** 2).sum()
        if denominator < 1e-9:
            return None
        period = (weights * x * y).sum() / denominator
        phase = np.average(y - period * indices, weights=weights)

    if not 54.9 <= 60 / period <= 205.1:
        return None
    # Penalize both missing beats and prominent attacks outside the grid.
    indices = indices.astype(int)
    jitter = np.abs(y - phase - indices * period)
    hits = np.zeros(indices.max() - indices.min() + 1)
    np.maximum.at(hits, indices - indices.min(), weights)
    if np.count_nonzero(hits) < 5:
        return None
    matches = hits.sum() / w.sum()
    coverage = np.minimum(hits, 1).mean()
    precision = np.exp(-0.5 * (np.average(jitter, weights=weights) / (period * 0.05)) ** 2)
    score = np.sqrt(matches * coverage) * precision
    if score < (0.75 if len(t) < 12 else 0.54) or coverage < 0.4 or matches < 0.36:
        return None
    grid = phase + period * np.arange(indices.min(), indices.max() + 1)
    return float(score), float(60 / period), grid


def estimate(samples, sr):
    """Return a JSON-safe global pulse estimate. Confidence is a fit score, not probability."""
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim != 1 or not np.isfinite(x).all() or not np.isfinite(sr) or sr < 1000:
        raise ValueError("Expected finite mono samples and a sample rate of at least 1000 Hz")
    result = dict(bpm=None, beat_seconds=[], onset_seconds=[], confidence=0.0, half_double_bpm=[])
    peak = np.max(np.abs(x), initial=0)
    if peak < 1e-6:
        return result
    hop = round(sr * 0.005)
    t, strength = _onsets(x / peak, sr, hop)
    result["onset_seconds"] = np.round(t, 5).tolist()
    if len(t) < 5:
        return result
    # Zero-padded Fourier peaks give candidate periods and phases; fit in real time.
    w = np.minimum(strength / np.percentile(strength, 80), 2)
    bins = np.rint(t * (sr / hop)).astype(int)
    spikes = np.bincount(bins, weights=w)
    n = 1 << (len(spikes) * 8).bit_length()
    frequencies = np.fft.rfftfreq(n, hop / sr)
    transform = np.fft.rfft(spikes, n)
    magnitude = np.abs(transform)
    peaks = np.flatnonzero((frequencies * 60 >= 53) & (frequencies * 60 <= 207)
                           & (magnitude > 0.12 * w.sum())
                           & (magnitude > np.roll(magnitude, 1))
                           & (magnitude >= np.roll(magnitude, -1)))
    best = None
    for i in peaks[np.argsort(magnitude[peaks])[-16:]]:
        period = 1 / frequencies[i]
        phase = -np.angle(transform[i]) * period / (2 * np.pi)
        fit = _fit(t, w, period, phase)
        if fit is not None and (best is None or fit[0] > best[0]):
            best = fit
    if best is not None:
        score, bpm, grid = best
        grid = grid[(grid >= -0.005) & (grid < len(x) / sr)]
        result.update(bpm=round(bpm, 2), beat_seconds=np.maximum(grid, 0).round(5).tolist(),
                      confidence=round(score, 3), half_double_bpm=[round(bpm / 2, 2), round(bpm * 2, 2)])
    return result
