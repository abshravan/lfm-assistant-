"""Tests the text handling between LFM3 and Piper. Needs no models."""

import unittest

from robot.engines.pipeline import PipelineEngine, clean, split_sentences


class SplitTest(unittest.TestCase):
    def test_waits_for_the_space_after_a_sentence(self):
        self.assertEqual(split_sentences("Hi there."), ["Hi there."])
        self.assertEqual(split_sentences("Hi there. I"), ["Hi there.", "I"])

    def test_numbers_and_abbreviations_stay_together(self):
        for text in ("It is 3.5 metres", "Ask Dr. Smith", "Fruit, e.g. apples"):
            self.assertEqual(split_sentences(text), [text])

    def test_closing_quote(self):
        self.assertEqual(split_sentences('He said "Stop!" Then he left'), ['He said "Stop!"', "Then he left"])

    def test_clean(self):
        self.assertEqual(clean("**Sure!** \U0001f600 It's 5 °C."), "Sure! It's 5 °C.")
        self.assertEqual(clean(" \U0001f600 "), "")


class ReplyTest(unittest.IsolatedAsyncioTestCase):
    async def sentences(self, pieces, finish_reason, max_sentences=2):
        engine = PipelineEngine.__new__(PipelineEngine)
        engine.max_sentences, engine.max_tokens = max_sentences, 100

        async def generate(messages, max_tokens):
            for piece in pieces:
                yield piece, None
            yield "", finish_reason

        engine._generate = generate
        return [sentence async for sentence in engine._sentences([])]

    async def test_last_sentence_without_full_stop(self):
        self.assertEqual(await self.sentences(["One", ". Tw", "o"], "stop"), ["One.", "Two"])

    async def test_unfinished_sentence_is_dropped(self):
        self.assertEqual(await self.sentences(["One. Tw"], "length"), ["One."])

    async def test_unfinished_only_sentence_is_kept(self):
        self.assertEqual(await self.sentences(["One and"], "length"), ["One and"])

    async def test_stops_after_the_limit(self):
        self.assertEqual(await self.sentences(["One. Two. Three. Four"], "stop"), ["One.", "Two."])


if __name__ == "__main__":
    unittest.main()
