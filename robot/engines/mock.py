"""Canned replies with a babbling tone for a voice. Needs no model."""

import asyncio
import itertools

import numpy as np

from .base import Audio, BotText, Engine, UserText

RATE = 24000
TURNS = [
    ("Hello, who are you?",
     ["I'm your desk robot.", "This is a canned reply, so I'm not thinking yet."]),
    ("Do you need the internet?",
     ["No, everything runs right here."]),
    ("What happens in the next phase?",
     ["I get a real microphone and speaker.", "Then you can hear me."]),
]


class MockEngine(Engine):
    def __init__(self, think_time, fail_every):
        self.think_time = think_time
        self.fail_every = fail_every
        self.turn = 0
        self.script = itertools.cycle(TURNS)

    async def respond(self, speech):
        async for _ in speech:
            pass
        self.turn += 1
        question, sentences = next(self.script)
        yield UserText(question, final=True)
        await asyncio.sleep(self.think_time)
        if self.fail_every and self.turn % self.fail_every == 0:
            raise RuntimeError("Pretend failure (fail_every in config.toml)")
        for count, sentence in enumerate(sentences, 1):
            yield BotText(" ".join(sentences[:count]), final=count == len(sentences))
            yield Audio(babble(len(sentence) * 0.06), RATE)


def babble(seconds):
    """A soft tone that rises and falls about four times a second, like syllables."""
    t = np.arange(int(seconds * RATE)) / RATE
    wave = 0.3 * np.sin(2 * np.pi * 180 * t) * np.sin(2 * np.pi * 2 * t) ** 2
    return (wave * 32767).astype(np.int16).tobytes()
