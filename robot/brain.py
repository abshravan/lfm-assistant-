"""The conversation loop: listen, think, speak, and recover from errors."""

import asyncio
import logging

from .engines.base import Audio, BotText, UserText

log = logging.getLogger("robot")


class Robot:
    def __init__(self, engine, mic, speaker, send, reply_timeout, error_pause):
        self.engine = engine
        self.mic = mic
        self.speaker = speaker
        self.send = send
        self.reply_timeout = reply_timeout
        self.error_pause = error_pause
        self.state = None
        self._deadline = None

    async def run(self):
        """Run turns forever. Any failure shows the error face and restarts everything."""
        self._set_state("thinking")  # loading a model can take a while
        while True:
            try:
                self.mic.start()
                await self.engine.start()
                while True:
                    self._set_state("idle")
                    await self.mic.wait_for_speech()
                    await self._turn()
            except Exception:
                log.exception("Turn failed, restarting")
                self._set_state("error")
            finally:
                await self._stop()
            await asyncio.sleep(self.error_pause)

    async def _turn(self):
        self._set_state("listening")
        # The engine fills this queue in its own task, so it keeps generating
        # the next sentence while the current one plays.
        events = asyncio.Queue()
        producer = asyncio.create_task(self._produce(events))
        try:
            async with asyncio.timeout(None) as self._deadline:
                while True:
                    self._expect_output()
                    event = await events.get()
                    self._deadline.reschedule(None)  # playback may take as long as it likes
                    if event is None:
                        await self.speaker.finish()
                        return
                    await self._handle(event)
        finally:
            producer.cancel()
            await asyncio.gather(producer, return_exceptions=True)

    async def _produce(self, events):
        try:
            async for event in self.engine.respond(self._listen()):
                events.put_nowait(event)
            events.put_nowait(None)
        except Exception as error:
            events.put_nowait(error)

    async def _listen(self):
        async for chunk in self.mic.utterance():
            yield chunk
        self._set_state("thinking")
        self._expect_output()

    def _expect_output(self):
        """Start the reply timeout, unless the person is still talking."""
        if self.state != "listening":
            self._deadline.reschedule(asyncio.get_running_loop().time() + self.reply_timeout)

    async def _handle(self, event):
        if isinstance(event, Exception):
            raise event
        if isinstance(event, UserText):
            self.send({"type": "user_text", "text": event.text, "final": event.final})
        elif isinstance(event, BotText):
            self.send({"type": "bot_text", "text": event.text, "final": event.final})
        elif isinstance(event, Audio):
            self._set_state("speaking")
            await self.speaker.play(event.pcm, event.rate)

    async def _stop(self):
        try:
            self.mic.stop()
            self.speaker.stop()
        except Exception:
            log.exception("The audio devices did not stop cleanly")
        try:
            await self.engine.stop()
        except Exception:
            log.exception("The engine did not stop cleanly")

    def _set_state(self, state):
        if state != self.state:
            self.state = state
            log.info("state: %s", state)
            self.send({"type": "state", "value": state})
