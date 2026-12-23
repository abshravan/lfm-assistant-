"""Tests switching the mic off and on, from the UI's message to the robot."""

import asyncio
import tomllib
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from robot.app import create_app
from robot.brain import Robot
from robot.fake_audio import FakeMic, SilentSpeaker
from tests.test_robot import ScriptedEngine, states

CONFIG = tomllib.loads((Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8"))


class BrokenMic(FakeMic):
    def mute(self):
        raise RuntimeError("device is gone")


class MuteTest(unittest.IsolatedAsyncioTestCase):
    async def start(self, mic, steps=("ok",) * 20):
        self.sent = []
        speaker = SilentSpeaker(lambda level: None, 20)
        self.engine = ScriptedEngine(steps)
        self.robot = Robot(self.engine, mic, speaker, self.sent.append, reply_timeout=5, error_pause=0.02)
        self.task = asyncio.create_task(self.robot.run())

    async def asyncTearDown(self):
        self.task.cancel()
        await asyncio.wait_for(asyncio.gather(self.task, return_exceptions=True), 1)
        self.assertEqual(self.engine.starts, self.engine.stops)

    async def until(self, state):
        async with asyncio.timeout(2):
            while self.robot.state != state:
                await asyncio.sleep(0.005)

    async def test_no_turns_while_muted(self):
        await self.start(FakeMic(0.05, 0.1))
        await self.until("idle")
        self.robot.set_muted(True)
        await asyncio.sleep(0.4)
        self.assertEqual(states(self.sent), ["thinking", "idle"])
        self.robot.set_muted(False)
        await self.until("speaking")

    async def test_drops_an_unfinished_sentence(self):
        await self.start(FakeMic(0.02, 1.0))
        await self.until("listening")
        self.robot.set_muted(True)
        await asyncio.sleep(0.2)
        self.assertEqual(states(self.sent), ["thinking", "idle", "listening", "idle"])
        self.assertEqual(self.engine.starts, 1)  # no restart needed

    async def test_a_reply_finishes(self):
        await self.start(FakeMic(0.02, 0.1))
        await self.until("speaking")
        self.robot.set_muted(True)
        await asyncio.sleep(0.5)
        self.assertEqual(states(self.sent)[-2:], ["speaking", "idle"])
        self.assertTrue(any(m.get("final") and m["type"] == "bot_text" for m in self.sent))

    async def test_stays_muted_after_an_error(self):
        await self.start(FakeMic(0.02, 0.1), ["fail", "ok"])
        with self.assertLogs("robot", "ERROR"):
            await self.until("error")
        self.robot.set_muted(True)
        await asyncio.sleep(0.4)
        self.assertEqual(states(self.sent)[-2:], ["error", "idle"])

    async def test_quick_taps(self):
        await self.start(FakeMic(0.05, 0.1))
        await self.until("idle")
        for _ in range(5):
            self.robot.set_muted(True)
            self.robot.set_muted(True)
            self.robot.set_muted(False)
        self.assertEqual([m["value"] for m in self.sent if m["type"] == "mute"], [True, False] * 5)
        await self.until("speaking")

    async def test_a_broken_mic_does_not_stop_muting(self):
        await self.start(BrokenMic(0.02, 0.5))
        await self.until("listening")
        with self.assertLogs("robot", "ERROR"):
            self.robot.set_muted(True)
        await asyncio.sleep(0.2)
        self.assertEqual(self.robot.state, "idle")


class MessageTest(unittest.TestCase):
    def test_mute_from_the_ui(self):
        config = CONFIG | {"robot": CONFIG["robot"] | {"engine": "mock"},
                           "audio": CONFIG["audio"] | {"enabled": False}}
        with TestClient(create_app(config)) as client:
            def next_mute(socket):
                while (message := socket.receive_json())["type"] != "mute":
                    pass
                return message["value"]

            with client.websocket_connect("/ws") as first:
                self.assertFalse(next_mute(first))
                with self.assertLogs("robot.hub", "WARNING"):
                    for text in ("nonsense", "[]", '{"type":"mute","value":"yes"}', '{"type":"mute"}'):
                        first.send_text(text)
                    first.send_json({"type": "mute", "value": True})
                    self.assertTrue(next_mute(first))
                with client.websocket_connect("/ws") as second:  # a page opened later
                    self.assertTrue(next_mute(second))


if __name__ == "__main__":
    unittest.main()
