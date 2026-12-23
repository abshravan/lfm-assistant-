"""Canned replies, or your own voice played back. Needs no model."""

import asyncio
import itertools

import numpy as np

from .base import MIC_RATE, Audio, BotText, Engine, UserText

RATE = 24000
REPLIES = [
    ["I'm your desk robot.", "This is a canned reply, so I'm not thinking yet."],
    ["No internet needed.", "Everything runs right here."],
]


class MockEngine(Engine):
    def __init__(self, think_time, repeat_speech, fail_every):
        self.think_time = think_time
        self.repeat_speech = repeat_speech
        self.fail_every = fail_every
        self.turn = 0
        self.replies = itertools.cycle(REPLIES)

    async def respond(self, speech):
        recording = b"".join([chunk async for chunk in speech])
        self.turn += 1
        yield UserText(f"({len(recording) / 2 / MIC_RATE:.1f} seconds of speech)", final=True)
        await asyncio.sleep(self.think_time)
        if self.fail_every and self.turn % self.fail_every == 0:
            raise RuntimeError("Pretend failure (fail_every in config.toml)")

        # The fake mic records pure silence, which isn't worth playing back.
        if self.repeat_speech and any(recording):
            yield BotText("This is what I heard.", final=True)
            yield Audio(recording, MIC_RATE)
            return
        sentences = next(self.replies)
        for count, sentence in enumerate(sentences, 1):
            yield BotText(" ".join(sentences[:count]), final=count == len(sentences))
            yield Audio(babble(len(sentence) * 0.06), RATE)


def babble(seconds):
    """A soft tone that rises and falls about four times a second, like syllables."""
    t = np.arange(int(seconds * RATE)) / RATE
    wave = 0.3 * np.sin(2 * np.pi * 180 * t) * np.sin(2 * np.pi * 2 * t) ** 2
    return (wave * 32767).astype(np.int16).tobytes()
