"""LFM3-Audio: one model that hears the question and speaks the reply.

It talks to llama-server's /v1/realtime WebSocket. The model reads the audio
while the person is still talking, so it can answer soon after they stop.
"""

import base64
import json
import logging
import time

from websockets.asyncio.client import connect

from ..llama_server import ROOT, LlamaServer, check_files
from .base import MIC_RATE, Audio, BotText, Engine, UserText

log = logging.getLogger("robot.lfm_audio")

# LFM3-Audio was trained with this prompt. Without it, the model tends to repeat
# or describe what it heard instead of answering. llama-server doesn't add it.
TRAINED_PROMPT = "Respond with interleaved text and audio."
HEARD_TOKENS_PER_SECOND = 13  # what the person's speech takes up in the context


class LFMAudioEngine(Engine):
    def __init__(self, llama, model, projector, voice, transcript, speech_to_text, system_prompt,
                 context, max_tokens, start_buffer, block_seconds):
        self.server = LlamaServer(**llama)
        self.model = ROOT / model
        self.projector = ROOT / projector
        self.context = context
        self.start_buffer = start_buffer
        self.block_seconds = block_seconds
        self.session = {
            "instructions": f"{TRAINED_PROMPT} {system_prompt}",
            "output_modalities": ["text", "audio"],
            "max_output_tokens": max_tokens,
            "audio": {"input": {"format": {"type": "audio/pcm", "rate": MIC_RATE}},
                      "output": {"voice": voice}},
        }
        # Room for one more long question and reply.
        self.reserve = max_tokens + 30 * HEARD_TOKENS_PER_SECOND
        self.speech_to_text = None
        if transcript:
            from ..speech_to_text import SpeechToText
            # No live updates: both models would compete for the CPU while the
            # person talks, which delays the reply by about a second.
            self.speech_to_text = SpeechToText(ROOT / speech_to_text, update_interval=3600)
        self.socket = None
        self.rate = None
        self.used = 0
        self.hearing = False  # still true at the next turn if one was dropped halfway

    async def start(self):
        check_files(self.model, self.projector)
        if self.speech_to_text:
            check_files(self.speech_to_text.path)
            await self.speech_to_text.start()
        # Temperature 0 is Liquid AI's advice for the text. The settings for the
        # voice are stored in the model file.
        await self.server.start("--model", self.model, "--mmproj", self.projector,
                                "--ctx-size", self.context, "--temp", "0")
        await self._open_session()

    async def stop(self):
        await self._close_session()
        await self.server.stop()
        if self.speech_to_text:
            self.speech_to_text.stop()

    async def _open_session(self):
        self.socket = await connect(
            f"ws://127.0.0.1:{self.server.port}/v1/realtime", additional_headers=self.server.headers,
            max_size=None, ping_interval=None, proxy=None)
        await self._receive("session.created")
        await self._send("session.update", session=self.session)
        updated = await self._receive("session.updated")
        self.rate = updated["session"]["audio"]["output"]["format"]["rate"]
        self.used = 200  # about the size of the system prompt
        self.hearing = False

    async def _close_session(self):
        socket, self.socket = self.socket, None
        if socket:
            await socket.close()

    async def respond(self, speech):
        if self.used + self.reserve > self.context:
            # The server gives up when the context is full, so start again first.
            log.info("The conversation is full, starting a new one")
            await self._close_session()
            await self._open_session()
        elif self.hearing:
            # The mic was switched off mid-sentence. The model has already heard
            # that half, so only a new conversation makes it forget.
            log.info("Forgetting an unfinished sentence, starting a new conversation")
            await self._close_session()
            await self._open_session()

        self.hearing = True
        if self.speech_to_text:
            text = ""
            async for text, final in self.speech_to_text.transcribe(self._forward(speech)):
                if text:
                    yield UserText(text, final)
            self.hearing = False
            if not text:  # just a noise. It stays in the model's memory, but gets no reply.
                return
        else:
            async for _ in self._forward(speech):
                pass
            self.hearing = False

        started = time.monotonic()
        await self._send("response.create")
        reply, audio, first = "", bytearray(), True
        wanted = self.start_buffer
        while True:
            event = await self._receive()
            if event["type"] == "response.output_text.delta":
                reply += event["delta"]
                yield BotText(reply.strip(), final=False)
            elif event["type"] == "response.output_audio.delta":
                audio += base64.b64decode(event["delta"])
                if len(audio) >= int(wanted * self.rate) * 2:
                    if first:
                        log.info("first audio: %.2f s", time.monotonic() - started)
                        first, wanted = False, self.block_seconds
                    yield Audio(bytes(audio), self.rate)
                    audio.clear()
            elif event["type"] == "response.done":
                break
        if audio:
            yield Audio(bytes(audio), self.rate)
        if not reply.strip():
            raise RuntimeError("LFM3-Audio returned an empty reply")
        yield BotText(reply.strip(), final=True)
        self.used += event["response"]["usage"]["output_tokens"]

    async def _forward(self, speech):
        """Send the speech to the model as it arrives, and pass it on."""
        async for chunk in speech:
            await self._send("input_audio_buffer.append", audio=base64.b64encode(chunk).decode())
            self.used += len(chunk) / 2 / MIC_RATE * HEARD_TOKENS_PER_SECOND
            yield chunk

    async def _send(self, event_type, **fields):
        await self.socket.send(json.dumps({"type": event_type, **fields}))

    async def _receive(self, wanted=None):
        """Return the next event, or the next one of the wanted type."""
        while True:
            event = json.loads(await self.socket.recv())
            if event["type"] == "error":
                raise RuntimeError(f"llama-server: {event['error']['message']}")
            if wanted in (None, event["type"]):
                return event
