"""Moonshine speech to text. Transcribes while the person is still talking."""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from moonshine_voice import LineTextChanged, ModelArch, Transcriber

from .engines.base import MIC_RATE

log = logging.getLogger("robot.speech_to_text")


class SpeechToText:
    def __init__(self, path, update_interval=0.5):
        """update_interval: seconds of speech between live updates of the text."""
        self.path = path
        self.update_interval = update_interval
        self.transcriber = None
        self.thread = None
        self.lines = {}

    async def start(self):
        # Moonshine blocks, so it runs in its own thread. Using a single thread
        # also means the model is never closed while it is in use.
        self.thread = ThreadPoolExecutor(max_workers=1)
        await self._in_thread(self._load)

    def _load(self):
        self.transcriber = Transcriber(self.path, ModelArch.SMALL_STREAMING, self.update_interval,
                                       options={"vad_threshold": 0})  # the mic already did this

    def stop(self):
        thread, self.thread = self.thread, None
        if thread:
            thread.submit(self._unload)
            thread.shutdown(wait=False)

    def _unload(self):
        if self.transcriber:
            self.transcriber.close()
        self.transcriber = None

    async def transcribe(self, speech):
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

    async def _in_thread(self, function, *arguments):
        return await asyncio.get_running_loop().run_in_executor(self.thread, function, *arguments)
