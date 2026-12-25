"""Local command audio conditioning and optional session-only phrase matching."""
from __future__ import annotations

import array
import math

RATE = 16000
HOP = 240
WINDOW = [0.5 - 0.5 * math.cos(2 * math.pi * i / (2 * HOP - 1)) for i in range(2 * HOP)]
# Two spectral probes per band, from the lower speech range to 5.8 kHz.
COEFFS = [2 * math.cos(2 * math.pi * (760 * 8.6 ** (i / 47) - 610) / RATE) for i in range(48)]


def rms(samples):
    return math.sqrt(sum(x*x for x in samples) / max(1, len(samples)))


def level(pcm):
    power = rms(array.array("h", pcm))
    return min(10, max(0, round((20 * math.log10(max(1, power) / 32768) + 58) / 4)))


def trimmed(pcm):
    """Keep the entire utterance including inter-word pauses. Never slice out one command."""
    data = array.array("h", pcm)
    energies = [rms(data[i:i+HOP]) for i in range(0, len(data), HOP)]
    threshold = max(48, max(energies, default=0) * 0.045)
    active = [i for i in range(1, len(energies)-1) if min(energies[i-1:i+2]) >= threshold]
    if len(active) < 7:
        return array.array("h")
    return data[max(0, active[0]-6)*HOP:(active[-1]+7)*HOP]


def prepare(pcm):
    """Pad the start and end and lift quiet clips by at most 18 dB, without clipping."""
    data = trimmed(pcm)
    if not data:
        return pcm
    peak = max(map(abs, data))
    gain = max(1, min(8, 22000 / peak))
    samples = array.array("h", (int(x*gain) for x in data))
    # A second recognition pass checks for extra commands. Leave enough
    # trailing silence for Windows to finalize the first pass before EOF.
    conditioned = bytes(4800) + samples.tobytes() + bytes(41600)
    return conditioned if len(conditioned) <= 30*RATE else pcm


def features(pcm):
    """Coarse, normalized spectral envelopes, never raw samples or recognized text."""
    data = trimmed(pcm)
    if not RATE * .42 < len(data) < RATE * 3.2:
        return ()
    out = []
    prev = 0
    filtered = []
    for x in data:
        filtered.append(x - .95 * prev)
        prev = x
    floor = max(45, rms(data) * .09)
    for pos in range(0, len(data)-2*HOP+1, HOP):
        if rms(data[pos:pos+2*HOP]) < floor:
            continue
        frame = [x*w for x, w in zip(filtered[pos:pos+2*HOP], WINDOW)]
        energy = []
        for coeff in COEFFS:
            a = b = 0.
            for x in frame:
                a, b = x + coeff*a - b, a
            energy.append(max(0, a*a + b*b - coeff*a*b))
        bands = [x+y for x, y in zip(energy[::2], energy[1::2])]
        noise = max(bands)*.0001 + 1
        logs = [math.log(x + noise) for x in bands]
        mean = sum(logs)/len(logs)
        norm = math.sqrt(sum((x-mean)**2 for x in logs)) or 1
        out.append(tuple((x-mean)/norm for x in logs))
    return tuple(out) if len(out) >= 20 else ()


def distance(left, right):
    """Band-limited dynamic time warping with a penalty for timing differences."""
    n, m = len(left), len(right)
    if not min(n, m) or max(n, m) > 1.65*min(n, m):
        return math.inf
    last = [0.] + [math.inf]*m
    for i, a in enumerate(left, 1):
        row = [math.inf]*(m+1)
        for j in range(max(1, int(i*m/n)-m//5), min(m, int(i*m/n)+m//5)+1):
            cost = 1 - sum(x*y for x, y in zip(a, right[j-1]))
            row[j] = min(last[j-1]+2*cost, last[j]+cost+.08, row[j-1]+cost+.08)
        last = row
    return last[-1]/(n+m)


def learned_pair(first, second):
    # Only accept two independently recorded, similar short examples.
    if not first or not second or distance(first, second) > .30:
        return None
    return (first, second)


def taught_match(pcm, pair):
    if not pair:
        return False
    heard = features(pcm)
    return bool(heard and all(distance(heard, ref) <= .29 for ref in pair))
