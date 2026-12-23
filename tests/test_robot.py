"""Run with: python -m unittest"""

import asyncio
import unittest

from robot.brain import Robot
from robot.engines.base import Audio, BotText, Engine, UserText
from robot.engines.mock import babble
from robot.fake_audio import FakeMic, SilentSpeaker


class ScriptedEngine(Engine):
    """Plays one step per turn: "ok", "fail", "hang" or "fail mid-reply"."""

    def __init__(self, steps, broken_starts=0):
        self.steps = iter(steps)
        self.broken_starts = broken_starts
        self.starts = self.stops = 0

    async def start(self):
        self.starts += 1
        if self.starts <= self.broken_starts:
            raise RuntimeError("no model")

    async def stop(self):
        self.stops += 1

    async def respond(self, speech):
        async for _ in speech:
            pass
        step = next(self.steps, "hang")
        yield UserText("question", True)
        if step == "fail":
            raise RuntimeError("broken")
        if step == "hang":
            await asyncio.sleep(3600)
        yield BotText("One.", False)
        yield Audio(babble(0.1), 24000)
        if step == "fail mid-reply":
            raise RuntimeError("broken")
        yield BotText("One. Two.", True)
        yield Audio(babble(0.1), 24000)


async def run_robot(engine, seconds, reply_timeout=5.0, speech=0.1):
    sent = []
    speaker = SilentSpeaker(lambda level: sent.append({"type": "mouth", "level": level}), 20)
    robot = Robot(engine, FakeMic(0.02, speech), speaker, sent.append,
                  reply_timeout=reply_timeout, error_pause=0.02)
    task = asyncio.create_task(robot.run())
    await asyncio.sleep(seconds)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return sent


def states(sent):
    return [m["value"] for m in sent if m["type"] == "state"]


class RobotTest(unittest.IsolatedAsyncioTestCase):
    async def test_turn_sends_messages_in_order(self):
        sent = await run_robot(ScriptedEngine(["ok"]), 0.6)
        self.assertEqual(states(sent)[:6], ["thinking", "idle", "listening", "thinking", "speaking", "idle"])
        order = [m["type"] for m in sent if m["type"] != "mouth"]
        self.assertEqual(order[:9], ["state", "state", "state", "state", "user_text", "bot_text", "state",
                                     "bot_text", "state"])
        levels = [m["level"] for m in sent if m["type"] == "mouth"]
        self.assertTrue(max(levels) > 0 and max(levels) <= 1 and levels[-1] == 0)

    async def check_recovery(self, engine, **options):
        with self.assertLogs("robot", "ERROR"):
            sent = await run_robot(engine, 1.0, **options)
        seen = states(sent)
        self.assertIn("speaking", seen[seen.index("error"):])
        self.assertEqual(engine.starts, engine.stops)

    async def test_recovers_from_failure(self):
        await self.check_recovery(ScriptedEngine(["fail", "ok"]))

    async def test_recovers_from_failure_mid_reply(self):
        await self.check_recovery(ScriptedEngine(["fail mid-reply", "ok"]))

    async def test_recovers_from_failed_start(self):
        await self.check_recovery(ScriptedEngine(["ok"], broken_starts=2))

    async def test_recovers_from_hang(self):
        # The hang starts after a long utterance, which must not use up the timeout.
        await self.check_recovery(ScriptedEngine(["hang", "ok"]), reply_timeout=0.05)

    async def test_long_speech_is_not_a_timeout(self):
        sent = await run_robot(ScriptedEngine(["ok"]), 0.45, reply_timeout=0.05, speech=0.2)
        self.assertNotIn("error", states(sent))


if __name__ == "__main__":
    unittest.main()
