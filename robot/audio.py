"""Audio input and output.

Phase 2 has stand-ins: FakeMic pretends someone speaks, and SilentPlayer takes
as long as real playback but makes no sound. Phase 3 replaces both with real
devices that have the same methods.
"""

import asyncio

import numpy as np

MIC_RATE = 16000  # Hz. Mic audio is 16-bit mono PCM.
CHUNK_SECONDS = 0.1


class FakeMic:
    def __init__(self, pause, speech):
        self.pause = pause
        self.speech = speech

    async def wait_for_speech(self):
        await asyncio.sleep(self.pause)

    async def utterance(self):
        """Yield PCM chunks until the person stops talking."""
        chunk = bytes(int(MIC_RATE * CHUNK_SECONDS) * 2)
        for _ in range(round(self.speech / CHUNK_SECONDS)):
            await asyncio.sleep(CHUNK_SECONDS)
            yield chunk


class SilentPlayer:
    def __init__(self, send, mouth_updates, mouth_gain):
        self.send = send
        self.mouth_updates = mouth_updates
        self.mouth_gain = mouth_gain

    async def play(self, pcm, rate):
        """Return when the audio has finished playing."""
        samples = np.frombuffer(pcm, dtype=np.int16) / 32768
        step = rate // self.mouth_updates
        clock = asyncio.get_running_loop().time
        end = clock()
        for start in range(0, len(samples), step):
            piece = samples[start:start + step]
            self._send_level(np.sqrt(np.mean(piece ** 2)) * self.mouth_gain)
            end += len(piece) / rate
            await asyncio.sleep(end - clock())
        self._send_level(0)

    def _send_level(self, level):
        self.send({"type": "mouth", "level": round(min(1.0, float(level)), 2)})
