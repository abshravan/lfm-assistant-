"""Tests the conversation with llama-server, using a fake one. Needs no models."""

import asyncio
import base64
import json
import tomllib
import unittest
from pathlib import Path

from websockets.asyncio.server import serve

from robot.engines.base import Audio, BotText
from robot.engines.lfm_audio import TRAINED_PROMPT, LFMAudioEngine

CONFIG = tomllib.loads((Path(__file__).parent.parent / "config.toml").read_text(encoding="utf-8"))
RATE = 24000


class LFMAudioTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sessions = []  # the events that each session received
        self.reply = [("text", "Hi "), ("audio", 0.5), ("text", "there."), ("audio", 0.7), ("audio", 0.2)]
        self.error = None
        self.fake = await serve(self.serve, "127.0.0.1", 0)
        settings = CONFIG["engines"]["lfm_audio"] | {
            "transcript": False, "start_buffer": 1.0, "block_seconds": 0.4}
        self.engine = LFMAudioEngine(CONFIG["llama"], **settings)
        self.engine.server.port = self.fake.sockets[0].getsockname()[1]
        await self.engine._open_session()

    async def asyncTearDown(self):
        await self.engine._close_session()
        self.fake.close()

    async def serve(self, socket):
        events = []
        self.sessions.append(events)

        async def send(event_type, **fields):
            await socket.send(json.dumps({"type": event_type, **fields}))

        await send("session.created")
        async for message in socket:
            event = json.loads(message)
            events.append(event)
            if event["type"] == "session.update":
                await send("session.updated", session={"audio": {"output": {"format": {"rate": RATE}}}})
            elif event["type"] == "response.create" and self.error:
                await send("error", error={"message": self.error})
            elif event["type"] == "response.create":
                await send("input_audio_buffer.committed")
                for kind, value in self.reply:
                    if kind == "text":
                        await send("response.output_text.delta", delta=value)
                    else:
                        pcm = bytes(int(value * RATE) * 2)
                        await send("response.output_audio.delta", delta=base64.b64encode(pcm).decode())
                await send("response.done", response={"usage": {"output_tokens": 50}})

    async def ask(self):
        async def speech():
            for _ in range(10):
                yield bytes(1024)
        return [event async for event in self.engine.respond(speech())]

    async def test_reply(self):
        events = await self.ask()
        self.assertEqual([e.text for e in events if isinstance(e, BotText)], ["Hi", "Hi there.", "Hi there."])
        self.assertTrue(events[-1].final)
        # Nothing plays until start_buffer is ready, and the rest isn't lost.
        self.assertEqual([len(e.pcm) / 2 / RATE for e in events if isinstance(e, Audio)], [1.2, 0.2])
        self.assertTrue(self.sessions[0][0]["session"]["instructions"].startswith(TRAINED_PROMPT))
        sent = [e["type"] for e in self.sessions[0]]
        self.assertEqual(sent, ["session.update"] + ["input_audio_buffer.append"] * 10 + ["response.create"])

    async def test_starts_again_before_the_context_is_full(self):
        await self.ask()
        self.assertEqual(len(self.sessions), 1)
        self.engine.used = self.engine.context - 100
        await self.ask()
        self.assertEqual(len(self.sessions), 2)

    async def test_forgets_a_sentence_that_was_dropped_halfway(self):
        async def endless():
            while True:
                yield bytes(1024)
                await asyncio.sleep(0.01)

        async def listen():
            async for _ in self.engine.respond(endless()):
                pass

        task = asyncio.create_task(listen())
        await asyncio.sleep(0.1)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await self.ask()
        await self.ask()
        self.assertEqual(len(self.sessions), 2)
        heard = [event["type"] for event in self.sessions[1]].count("input_audio_buffer.append")
        self.assertEqual(heard, 20)

    async def test_error_is_raised(self):
        self.error = "out of luck"
        with self.assertRaisesRegex(RuntimeError, "out of luck"):
            await self.ask()

    async def test_empty_reply_is_an_error(self):
        self.reply = []
        with self.assertRaises(RuntimeError):
            await self.ask()


if __name__ == "__main__":
    unittest.main()
