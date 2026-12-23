"""The interface that every voice engine shares."""

from collections.abc import AsyncIterator
from dataclasses import dataclass

MIC_RATE = 16000  # Hz


@dataclass
class UserText:
    """What the person said: the full text so far."""
    text: str
    final: bool


@dataclass
class BotText:
    """The reply: the full text so far. Send it just before its audio."""
    text: str
    final: bool


@dataclass
class Audio:
    """A piece of the spoken reply, as 16-bit mono PCM."""
    pcm: bytes
    rate: int


class Engine:
    async def start(self):
        """Load models or start servers. Called again after every failure."""

    async def stop(self):
        """Free what start() made. Must work even if start() failed halfway."""

    def respond(self, speech: AsyncIterator[bytes]) -> AsyncIterator[UserText | BotText | Audio]:
        """Answer one utterance, yielding events as soon as they are ready.

        speech yields 16 kHz 16-bit mono PCM while the person is talking and
        ends when they stop. Read it to the end: that is what switches the
        robot to "thinking". Raise any exception to report a failure.
        """
        raise NotImplementedError
