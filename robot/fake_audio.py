"""Stand-ins for the mic and speaker, used by the tests and when audio.enabled is false."""

import asyncio

import numpy as np

from .engines.base import MIC_RATE

CHUNK_SECONDS = 0.1


class FakeMic:
    """Pretends that someone speaks every few seconds. The audio is pure silence."""

    def __init__(self, pause, speech):
        self.pause = pause
        self.speech = speech

    def start(self):
        pass

    def stop(self):
        pass

    def mute(self):
        pass

    def unmute(self):
        pass

    async def wait_for_speech(self):
        await asyncio.sleep(self.pause)

    async def utterance(self):
        chunk = bytes(int(MIC_RATE * CHUNK_SECONDS) * 2)
        for _ in range(round(self.speech / CHUNK_SECONDS)):
            await asyncio.sleep(CHUNK_SECONDS)
            yield chunk


class SilentSpeaker:
    """Takes as long as real playback and moves the mouth, but makes no sound."""

    def __init__(self, on_level, mouth_updates):
        self.on_level = on_level
        self.mouth_updates = mouth_updates

    def stop(self):
        pass

    async def play(self, pcm, rate):
        samples = np.frombuffer(pcm, dtype=np.int16)
        step = rate // self.mouth_updates
        clock = asyncio.get_running_loop().time
        end = clock()
        for start in range(0, len(samples), step):
            piece = samples[start:start + step]
            self.on_level(loudness(piece))
            end += len(piece) / rate
            await asyncio.sleep(end - clock())

    async def finish(self):
        self.on_level(0.0)


def loudness(samples):
    """The volume (RMS) of 16-bit samples, from 0 to 1."""
    if len(samples) == 0:
        return 0.0
    return float(np.sqrt(np.mean((samples / 32768) ** 2)))
