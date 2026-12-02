"""Voice detection for a squelch-gated rtl_fm stream.

rtl_fm runs with `-l <squelch> -t <blocks>`: while the squelch is closed it
writes zeros, and when a carrier opens it writes real audio. That power squelch
also opens on an idle channel if set too low, and an idle channel demodulates to
loud hiss. A carrier quiets that hiss, so a chunk only counts as voice when its
hiss is `noise_squelch` dB below the idle level, like an FM radio's noise squelch.
"""

import math
import struct

from .audio import compute_rms

# sox dither leaves closed-squelch output near 1 LSB (2e-5); real audio is far above this.
SILENCE_FLOOR = 0.001
# Idle-channel hiss_db() after the sox chain in pipeline.py, measured on a real channel.
# Set by the FM demodulator, not the dongle or its gain; other bandpass settings shift it.
IDLE_HISS_DB = -12.0
# Squelch padding stays within a few LSB of zero after sox's dither.
PAD_LSB = 4


def hiss_db(chunk: bytes) -> float:
    """Third-difference RMS in dBFS, which tracks hiss above the voice band.

    Averaged over non-padding samples only, so a chunk the squelch closed partway
    through still reads its true hiss level.
    """
    n = len(chunk) // 2
    s = struct.unpack(f"<{n}h", chunk[: n * 2])
    d = [a - 3 * b + 3 * c - e for a, b, c, e in zip(s, s[1:], s[2:], s[3:], strict=False)]
    active = sum(abs(x) > PAD_LSB for x in s)
    power = math.sumprod(d, d) if d else 0
    if not active or not power:
        return -math.inf
    return 10 * math.log10(power / active / 32768**2)


def is_voice(chunk: bytes, noise_squelch: float = 0) -> bool:
    """True when a chunk carries a carrier's audio rather than padding or idle hiss.

    `noise_squelch` is the quieting in dB a chunk needs; 0 trusts the power squelch alone.
    """
    if compute_rms(chunk) <= SILENCE_FLOOR:
        return False
    return noise_squelch <= 0 or hiss_db(chunk) <= IDLE_HISS_DB - noise_squelch
