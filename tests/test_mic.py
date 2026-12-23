"""Tests how the mic finds the start and end of speech. Needs no audio device."""

import asyncio
import unittest
from unittest.mock import patch

try:
    from robot.audio import CHUNK, Mic, chunks
except OSError:  # PortAudio is not installed
    Mic = None

SCORES = {b"s": 0.9, b"m": 0.4, b".": 0.0}  # speech, unclear, silence


class FakeDetector:
    def reset(self):
        pass

    def __call__(self, chunk):
        return SCORES[chunk[:1]]


@unittest.skipIf(Mic is None, "PortAudio is not installed")
class MicTest(unittest.IsolatedAsyncioTestCase):
    async def hear(self, pattern, **options):
        """Feed one character per chunk. Return what the engine gets, as characters."""
        settings = dict(threshold=0.5, start_speech=0.096, end_silence=0.128, max_speech=5,
                        echo_pause=0)
        mic = Mic("", **(settings | options))
        mic._vad = FakeDetector()
        task = asyncio.create_task(mic.wait_for_speech())
        while not mic._listening:
            await asyncio.sleep(0)
        for char in pattern:
            mic._received(char.encode() * CHUNK * 2)
        await task
        return "".join([chunk[:1].decode() async for chunk in mic.utterance()]), mic

    async def test_keeps_audio_from_before_the_trigger(self):
        heard, _ = await self.hear("." * 40 + "sssss" + "." * 10)
        self.assertEqual(heard, "." * chunks(0.4) + "sssss" + "....")

    async def test_short_noise_does_not_start_a_turn(self):
        heard, _ = await self.hear("ss...ss." + "." * 20 + "ssss" + "." * 10)
        self.assertEqual(heard.strip("."), "ssss")

    async def test_short_pause_does_not_end_a_turn(self):
        heard, _ = await self.hear("ssss...ssss" + "." * 10)
        self.assertEqual(heard, "ssss...ssss....")

    async def test_unclear_sound_does_not_end_a_turn(self):
        heard, _ = await self.hear("ssssmmmmmmss" + "." * 10)
        self.assertEqual(heard, "ssssmmmmmmss....")

    async def test_long_speech_is_cut(self):
        heard, _ = await self.hear("s" * 60, max_speech=0.32)
        self.assertEqual(len(heard), 3 + 10)

    async def test_mute_closes_the_device(self):
        opened = []

        class Stream:
            def close(self):
                opened.remove(self)

        mic = Mic("", 0.5, 0.096, 0.128, 5, 0)
        def open_stream():
            mic._stream = Stream()
            opened.append(mic._stream)
        mic._open = open_stream
        mic.unmute()
        mic.unmute()
        self.assertEqual(len(opened), 1)
        mic._listening = True
        mic._recent.append(b"s")
        mic.mute()
        mic._received(b"s" * CHUNK * 2)
        self.assertEqual((opened, len(mic._recent), mic._queue.qsize()), ([], 0, 0))
        with patch("robot.audio.sd"):  # a restart after an error doesn't open it again
            mic.start()
        self.assertEqual(opened, [])
        mic.unmute()
        self.assertEqual(len(opened), 1)

    async def test_ignores_the_mic_between_turns(self):
        _, mic = await self.hear("ssss" + "." * 10)
        mic._queue = type(mic._queue)()
        mic._received(b"s" * CHUNK * 2)
        self.assertTrue(mic._queue.empty())


if __name__ == "__main__":
    unittest.main()
