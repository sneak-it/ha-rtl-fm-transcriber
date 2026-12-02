"""Noise squelch: idle hiss and squelch padding are not voice, quieted audio is."""

import math
import random
import struct

from rtl_fm_transcriber.vad import IDLE_HISS_DB, is_voice

N = 2048
rng = random.Random(0)  # noqa: S311 - reproducible test noise


def pcm(samples):
    return struct.pack(f"<{len(samples)}h", *(max(-32768, min(32767, round(x))) for x in samples))


# White noise whose third-difference level sits at the idle reference (white gain is sqrt(20)).
_IDLE_SIGMA = 32768 * 10 ** (IDLE_HISS_DB / 20) / math.sqrt(20)
IDLE = pcm([rng.gauss(0, _IDLE_SIGMA) for _ in range(N)])
TONE = pcm([8000 * math.sin(2 * math.pi * 1000 * i / 16000) for i in range(N)])


def test_noise_squelch():
    assert not is_voice(IDLE, 5)
    assert is_voice(IDLE, 0)  # 0 trusts the power squelch alone
    assert is_voice(TONE, 5)
    assert not is_voice(bytes(2 * N), 5)
    # A squelch closing partway through must not dilute the hiss into "quieted".
    assert not is_voice(IDLE[: N // 5] + bytes(2 * N - N // 5), 5)
