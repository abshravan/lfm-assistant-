"""Moonshine (speech to text) -> LFM3 (reply) -> Piper (text to speech)."""

import asyncio
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import aclosing

import numpy as np
from moonshine_voice import LineTextChanged, ModelArch, Transcriber
from piper_tts import PiperVoice

from ..llama_server import ROOT, LlamaServer
from .base import MIC_RATE, Audio, BotText, Engine, UserText

log = logging.getLogger("robot.pipeline")

SENTENCE_PAUSE = 0.15  # seconds of silence after each sentence


class PipelineEngine(Engine):
    def __init__(self, llama, speech_to_text, model, voice, system_prompt, temperature, top_k,
                 repeat_penalty, max_sentences, max_tokens, history_turns):
        self.server = LlamaServer(**llama)
        self.speech_to_text = ROOT / speech_to_text
        self.model = ROOT / model
        self.voice_path = ROOT / voice
        self.system = {"role": "system", "content": system_prompt}
        self.sampling = {"temperature": temperature, "top_k": top_k,
                         "repeat_penalty": repeat_penalty}
        self.max_sentences = max_sentences
        self.max_tokens = max_tokens
        self.history_turns = history_turns
        self.history = []
        self.lines = {}
        self.transcriber = None
        self.voice = None
        self.thread = None

    async def start(self):
        for path in (self.speech_to_text, self.model, self.voice_path):
            if not path.exists():
                raise RuntimeError(f"{path} is missing. Run: python scripts/download_models.py")
        # Moonshine and Piper block, so they run in this one thread. A single
        # thread also means a model is never closed while it is in use.
        self.thread = ThreadPoolExecutor(max_workers=1)
        await self._in_thread(self._load)
        # LFM3 thinks before it answers unless told not to, which is far too slow here.
        await self.server.start("--model", self.model, "--reasoning", "off")
        # Process the system prompt now, so the first reply doesn't have to.
        async for _ in self._generate([self.system, {"role": "user", "content": "Hi"}], max_tokens=1):
            pass

    def _load(self):
        self.transcriber = Transcriber(self.speech_to_text, ModelArch.SMALL_STREAMING,
                                       options={"vad_threshold": 0})  # the mic already did this
        self.voice = PiperVoice.load(self.voice_path)
        self._speak("Ready.")  # the first run is slow, so get it over with

    async def stop(self):
        await self.server.stop()
        thread, self.thread = self.thread, None
        if thread:
            thread.submit(self._unload)
            thread.shutdown(wait=False)

    def _unload(self):
        if self.transcriber:
            self.transcriber.close()
        self.transcriber = self.voice = None

    async def respond(self, speech):
        text = ""
        async for text, final in self._transcribe(speech):
            if text:
                yield UserText(text, final)
        if not text:  # just a noise
            return

        user = {"role": "user", "content": text}
        reply = ""
        async for sentence in self._sentences([self.system, *self.history, user]):
            reply = f"{reply} {sentence}".strip()
            yield BotText(reply, final=False)
            started = time.monotonic()
            pcm, rate = await self._in_thread(self._speak, sentence)
            log.info("speech: %.2f s for %.1f s of audio", time.monotonic() - started,
                     len(pcm) / 2 / rate)
            yield Audio(pcm, rate)
        if not reply:
            raise RuntimeError("The language model returned an empty reply")
        yield BotText(reply, final=True)
        self._remember(user, reply)

    async def _transcribe(self, speech):
        """Yield (text, final) while the person talks, then once more at the end."""
        chunks = asyncio.Queue()

        # A separate task, so a slow computer can't delay noticing the end of speech.
        async def read():
            try:
                async for chunk in speech:
                    chunks.put_nowait(chunk)
            finally:
                chunks.put_nowait(None)

        reader = asyncio.create_task(read())
        stream = await self._in_thread(self._open_stream)
        try:
            last, ended = "", False
            while not ended:
                batch = [await chunks.get()]
                while not chunks.empty():
                    batch.append(chunks.get_nowait())
                ended = batch[-1] is None
                pcm = b"".join(chunk for chunk in batch if chunk)
                text = await self._in_thread(self._hear, stream, pcm)
                if text != last and not ended:
                    last = text
                    yield text, False
            await reader  # raises if the mic failed
            started = time.monotonic()
            transcript = await self._in_thread(stream.stop)
            text = " ".join(line.text.strip() for line in transcript.lines).strip()
            log.info("transcript: %.2f s after the end of speech", time.monotonic() - started)
            yield text, True
        finally:
            reader.cancel()
            if self.thread:
                self.thread.submit(stream.close)

    def _open_stream(self):
        self.lines = {}  # the text of each line so far, updated by Moonshine
        stream = self.transcriber.create_stream()
        stream.add_listener(self._on_transcript)
        stream.start()
        return stream

    def _on_transcript(self, event):
        if isinstance(event, LineTextChanged):
            self.lines[event.line.line_id] = event.line.text.strip()

    def _hear(self, stream, pcm):
        """Add audio. Moonshine decides when it has enough for a new transcript."""
        if pcm:
            stream.add_audio((np.frombuffer(pcm, dtype=np.int16) / 32768).tolist(), MIC_RATE)
        return " ".join(self.lines.values()).strip()

    async def _sentences(self, messages):
        """Yield each sentence of the reply as soon as it is complete."""
        started = time.monotonic()
        pending, count = "", 0
        async with aclosing(self._generate(messages, self.max_tokens)) as pieces:
            async for piece, finish_reason in pieces:
                pending += piece
                *complete, pending = split_sentences(pending)
                if finish_reason and (finish_reason != "length" or not (count or complete)):
                    complete.append(pending)  # else it was cut off mid-sentence, so drop it
                for sentence in filter(None, map(clean, complete)):
                    count += 1
                    if count == 1:
                        log.info("first sentence: %.2f s", time.monotonic() - started)
                    yield sentence
                    if count == self.max_sentences:
                        return  # closes the connection, which stops the model

    async def _generate(self, messages, max_tokens):
        """Yield (text, finish_reason) pieces from llama-server."""
        # With thinking off, LFM3 sometimes still writes a stray </think> and
        # then a second answer. Stop there.
        request = {"messages": messages, "stream": True, "max_tokens": max_tokens,
                   "stop": ["</think>"]} | self.sampling
        async with self.server.client.stream("POST", "/v1/chat/completions", json=request) as response:
            if response.status_code != 200:
                raise RuntimeError(f"llama-server: {(await response.aread()).decode()}")
            async for line in response.aiter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                data = json.loads(line.removeprefix("data: "))
                if "error" in data:
                    raise RuntimeError(f"llama-server: {data['error']}")
                for choice in data.get("choices", []):
                    yield choice["delta"].get("content") or "", choice.get("finish_reason")

    def _speak(self, sentence):
        chunks = list(self.voice.synthesize(sentence))
        rate = self.voice.config.sample_rate
        pause = bytes(int(SENTENCE_PAUSE * rate) * 2)
        return b"".join(chunk.audio_int16_bytes for chunk in chunks) + pause, rate

    def _remember(self, user, reply):
        self.history += [user, {"role": "assistant", "content": reply}]
        # Every trim makes llama-server read the history again, so trim half at a time.
        if len(self.history) > self.history_turns * 2:
            self.history = self.history[-(self.history_turns // 2) * 2:]

    async def _in_thread(self, function, *arguments):
        return await asyncio.get_running_loop().run_in_executor(self.thread, function, *arguments)


# After . ! or ? (and a closing quote or bracket) comes a space, unless it is an abbreviation.
SENTENCE_END = re.compile(r"(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<!\be\.g\.)(?<!\bi\.e\.)"
                          r"(?<!\bvs\.)(?:(?<=[.!?])|(?<=[.!?][\"')\]]))\s+")


def split_sentences(text):
    """Split into sentences. The last item is what may still grow."""
    return SENTENCE_END.split(text)


def clean(sentence):
    """Remove Markdown and symbols that a voice can't say."""
    sentence = re.sub(r"[*_#`~|<>]|[^\w\s.,;:!?'\"()&%$€£°/+=\-–—’‘“”…]", "", sentence)
    return re.sub(r"\s+", " ", sentence).strip() if re.search(r"\w", sentence) else ""
