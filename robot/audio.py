"""The real microphone, with voice activity detection, and the real speaker."""

import asyncio
import logging
import os
import threading
from collections import deque

import numpy as np
import sounddevice as sd

# The detector's helper threads busy-wait between chunks, which wastes about
# half a CPU core. One thread is plenty. The limit is read during the import and
# removed again, so programs that the robot starts don't inherit it.
os.environ["OMP_THREAD_LIMIT"] = "1"
from pysilero_vad import SileroVoiceActivityDetector  # noqa: E402
del os.environ["OMP_THREAD_LIMIT"]

from .engines.base import MIC_RATE  # noqa: E402
from .fake_audio import loudness  # noqa: E402

log = logging.getLogger("robot.audio")

CHUNK = SileroVoiceActivityDetector.chunk_samples()  # 512 samples, 32 ms
STALLED_SECONDS = 2.0   # a device that does nothing for this long has failed
BUFFER_SECONDS = 0.3    # play() returns when this much audio is left to play
PRE_ROLL_SECONDS = 0.4  # audio kept from before speech was detected


def chunks(seconds):
    return max(1, round(seconds * MIC_RATE / CHUNK))


class Mic:
    def __init__(self, device, threshold, start_speech, end_silence, max_speech, echo_pause):
        self.device = device or None
        self.threshold = threshold
        self.start_chunks = chunks(start_speech)
        self.end_chunks = chunks(end_silence)
        self.max_chunks = chunks(max_speech)
        self.echo_pause = echo_pause
        self._vad = SileroVoiceActivityDetector()
        self._stream = None
        self._muted = False
        self._listening = False
        self._queue = asyncio.Queue()
        self._recent = deque(maxlen=self.start_chunks + chunks(PRE_ROLL_SECONDS))

    def start(self):
        # PortAudio lists the devices only once. sounddevice has no public way
        # to refresh that list, and without it a replugged device is not found.
        sd._terminate()
        sd._initialize()
        if not self._muted:
            self._open()

    def _open(self):
        loop = asyncio.get_running_loop()

        def callback(data, frames, time, status):  # runs in an audio thread
            loop.call_soon_threadsafe(self._received, bytes(data))

        self._stream = sd.RawInputStream(samplerate=MIC_RATE, blocksize=CHUNK, channels=1,
                                         dtype="int16", device=self.device, callback=callback)
        self._stream.start()
        log.info("microphone: %s", sd.query_devices(self._stream.device)["name"])

    def stop(self):
        self._listening = False
        stream, self._stream = self._stream, None
        if stream:
            stream.close()

    def mute(self):
        """Close the device, so nothing is recorded, and forget what was heard."""
        self._muted = True
        self._recent.clear()
        self.stop()

    def unmute(self):
        self._muted = False
        if not self._stream:
            self._open()

    async def wait_for_speech(self):
        # Let the room go quiet, then start with an empty queue. Whatever the
        # mic heard while the robot was thinking or speaking is ignored.
        await asyncio.sleep(self.echo_pause)
        self._queue = asyncio.Queue()
        self._recent.clear()
        self._vad.reset()
        self._listening = True
        in_a_row = 0
        while in_a_row < self.start_chunks:
            chunk = await self._next_chunk()
            self._recent.append(chunk)
            in_a_row = in_a_row + 1 if self._vad(chunk) >= self.threshold else 0

    async def utterance(self):
        """Yield PCM chunks, from just before speech began until the person stops."""
        try:
            for chunk in self._recent:
                yield chunk
            silent = 0
            for _ in range(self.max_chunks):
                chunk = await self._next_chunk()
                yield chunk
                # Silero's rule: speech ends only when the score is clearly
                # below the threshold, so a wavering voice isn't cut off.
                score = self._vad(chunk)
                if score >= self.threshold:
                    silent = 0
                elif silent or score < self.threshold - 0.15:
                    silent += 1
                if silent >= self.end_chunks:
                    return
        finally:
            self._listening = False

    def _received(self, chunk):
        if self._listening:
            self._queue.put_nowait(chunk)

    async def _next_chunk(self):
        try:
            return await asyncio.wait_for(self._queue.get(), STALLED_SECONDS)
        except TimeoutError:
            raise RuntimeError("The microphone stopped sending audio") from None


class Speaker:
    def __init__(self, on_level, mouth_updates, device):
        self.on_level = on_level
        self.mouth_updates = mouth_updates
        self.device = device or None
        self._stream = None
        self._rate = None
        self._delay = 0.0
        self._buffer = bytearray()
        self._lock = threading.Lock()

    def stop(self):
        stream, self._stream = self._stream, None
        if stream:
            stream.close()
        self._buffer.clear()

    async def play(self, pcm, rate):
        """Queue audio. Returns shortly before it ends, so the next piece follows without a gap."""
        if not self._stream or not self._stream.active or rate != self._rate:
            await self.finish()
            self.stop()
            self._open(rate)
        with self._lock:
            self._buffer += pcm
        await self._play_down_to(int(BUFFER_SECONDS * rate) * 2)

    async def finish(self):
        """Wait until everything has been heard."""
        if self._stream:
            await self._play_down_to(0)
            await asyncio.sleep(self._delay + 1 / self.mouth_updates)

    def _open(self, rate):
        loop = asyncio.get_running_loop()
        sounding = False

        def callback(out, frames, time, status):  # runs in an audio thread
            nonlocal sounding
            with self._lock:
                data = bytes(self._buffer[:len(out)])
                del self._buffer[:len(out)]
            out[:len(data)] = data
            out[len(data):] = bytes(len(out) - len(data))
            if data or sounding:  # one last level of 0 closes the mouth
                level = loudness(np.frombuffer(data, dtype=np.int16))
                # Wait until this block leaves the speaker, to match the sound.
                loop.call_soon_threadsafe(loop.call_later, self._delay, self.on_level, level)
            sounding = bool(data)

        # One block per mouth update.
        self._stream = sd.RawOutputStream(samplerate=rate, blocksize=rate // self.mouth_updates,
                                          channels=1, dtype="int16", device=self.device,
                                          callback=callback)
        self._rate = rate
        self._delay = self._stream.latency
        self._stream.start()
        log.info("speaker: %s, %d Hz, %.0f ms delay",
                 sd.query_devices(self._stream.device)["name"], rate, self._delay * 1000)

    async def _play_down_to(self, size):
        clock = asyncio.get_running_loop().time
        last_size, last_change = None, clock()
        while (left := len(self._buffer)) > size:
            if left != last_size:
                last_size, last_change = left, clock()
            elif clock() - last_change > STALLED_SECONDS:
                raise RuntimeError("The speaker stopped playing audio")
            await asyncio.sleep(0.02)
