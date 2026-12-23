import unittest

from robot.benchmark import measure


class MeasureTest(unittest.TestCase):
    def test_smooth_reply(self):
        # 2 s of audio after 1 s, then 2 s more, while the first is still playing.
        result = measure(10.0, [(11.0, 2.0), (12.0, 2.0)])
        self.assertEqual((result.first_audio, result.audio, result.work, result.gaps), (1, 4, 2, 0))
        self.assertEqual(result.speed, 2)

    def test_gaps(self):
        # The second piece comes 1 s late, and the third 0.5 s after the second ends.
        result = measure(0.0, [(1.0, 1.0), (3.0, 1.0), (4.5, 1.0)])
        self.assertEqual(result.gaps, 1.5)

    def test_early_audio_makes_up_for_late_audio(self):
        self.assertEqual(measure(0.0, [(1.0, 1.0), (1.5, 3.0), (4.5, 1.0)]).gaps, 0)


if __name__ == "__main__":
    unittest.main()
