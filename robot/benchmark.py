"""Measure how fast each engine replies on this computer.

    python -m robot.benchmark                     pipeline and lfm_audio
    python -m robot.benchmark lfm_audio --runs 3  one engine, more questions

It needs no mic or speaker: Piper speaks the questions, and they are fed to the
engine at the speed of real speech, because the engines already work while you
talk. Close other programs first, the robot included.
"""

import argparse
import asyncio
import logging
import os
import platform
import statistics
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .engines import create_engine
from .engines.base import MIC_RATE, Audio, BotText

ROOT = Path(__file__).parent.parent
CHUNK = 512 * 2  # bytes, the same as the real mic
QUESTION_SECONDS = 180  # give up on a question after this long
QUESTIONS = [
    "What can you do without the internet?",
    "My name is Sam and I like astronomy.",
    "Which planet is the largest?",
    "Why is the sky blue?",
    "Can you suggest something nice to cook tonight?",
]


@dataclass
class Result:
    first_audio: float  # seconds from the end of speech to the first audio
    audio: float        # seconds of speech in the reply
    work: float         # seconds from the end of speech to the last audio
    gaps: float         # seconds of silence while playback waits for more audio

    @property
    def speed(self):
        return self.audio / self.work


def measure(ended, arrivals):
    """arrivals: (time, seconds of audio) for each piece, in order."""
    first = playing_until = arrivals[0][0]
    gaps = 0.0
    for arrived, seconds in arrivals:
        gaps += max(0.0, arrived - playing_until)
        playing_until = max(playing_until, arrived) + seconds
    return Result(first - ended, sum(seconds for _, seconds in arrivals), arrivals[-1][0] - ended, gaps)


def speak_questions(voice_path, end_silence):
    """Return each question as mic audio, ending with the silence that the mic waits for."""
    from piper_tts import PiperVoice
    voice = PiperVoice.load(ROOT / voice_path)
    rate = voice.config.sample_rate
    questions = []
    for text in QUESTIONS:
        speech = np.concatenate([np.frombuffer(chunk.audio_int16_bytes, dtype=np.int16)
                                 for chunk in voice.synthesize(text)])
        times = np.arange(0, len(speech) / rate, 1 / MIC_RATE)
        speech = np.interp(times, np.arange(len(speech)) / rate, speech).astype(np.int16)
        silence = np.zeros(int(end_silence * MIC_RATE), dtype=np.int16)
        questions.append((text, np.concatenate([speech, silence]).tobytes()))
    return questions


async def ask(engine, pcm):
    ended = None

    async def speech():
        nonlocal ended
        started = time.perf_counter()
        for position in range(0, len(pcm), CHUNK):
            due = started + (position + CHUNK) / 2 / MIC_RATE
            await asyncio.sleep(max(0, due - time.perf_counter()))
            yield pcm[position:position + CHUNK]
        ended = time.perf_counter()

    arrivals, reply = [], ""
    async with asyncio.timeout(QUESTION_SECONDS):
        async for event in engine.respond(speech()):
            if isinstance(event, Audio):
                arrivals.append((time.perf_counter(), len(event.pcm) / 2 / event.rate))
            elif isinstance(event, BotText):
                reply = event.text
    if not arrivals:
        raise RuntimeError("The engine gave no reply")
    return measure(ended, arrivals), reply


async def benchmark(name, config, questions, runs):
    """Return the results of every question for one engine."""
    config["robot"]["engine"] = name
    engine = create_engine(config)
    results = []
    print(f"\n{name}", flush=True)
    try:
        started = time.perf_counter()
        await engine.start()
        print(f"  loaded in {time.perf_counter() - started:.1f} s", flush=True)
        await ask(engine, questions[0][1])  # a warm-up that doesn't count
        for _ in range(runs):
            for text, pcm in questions:
                result, reply = await ask(engine, pcm)
                results.append(result)
                print(f"  {text}\n    -> {reply}\n    first audio {result.first_audio:.2f} s,"
                      f" speed {result.speed:.2f}x, gaps {result.gaps:.1f} s", flush=True)
    finally:
        await engine.stop()
    return results


def print_summary(results, end_silence):
    print("\n| Engine | Replies | First audio (median) | First audio (worst) | Wait after you stop"
          " | Speed (median) | Gaps per reply |")
    print("|---|---|---|---|---|---|---|")
    for name, rows in results.items():
        first = [row.first_audio for row in rows]
        print(f"| {name} | {len(rows)} | {statistics.median(first):.2f} s | {max(first):.2f} s"
              f" | {statistics.median(first) + end_silence:.2f} s"
              f" | {statistics.median(row.speed for row in rows):.2f}x"
              f" | {statistics.mean(row.gaps for row in rows):.1f} s |")
    print(f"""
First audio: from the moment the robot notices you stopped, to the first sound.
Wait after you stop: the same plus end_silence ({end_silence} s), which is what you feel.
Speed: seconds of speech made per second of work, thinking included. More is better.
Gaps per reply: silence in the middle of a reply because speech wasn't ready. 0 is best.""")


def main():
    parser = argparse.ArgumentParser(description="Measure how fast each engine replies.")
    parser.add_argument("engines", nargs="*", default=["pipeline", "lfm_audio"],
                        help="pipeline, lfm_audio or mock")
    parser.add_argument("--runs", type=int, default=1, help=f"times to ask the {len(QUESTIONS)} questions")
    parser.add_argument("--config", type=Path, default=ROOT / "config.toml")
    options = parser.parse_args()
    if options.runs < 1:
        parser.error("--runs must be 1 or more")
    logging.basicConfig(level=logging.WARNING)

    config = tomllib.loads(options.config.read_text(encoding="utf-8"))
    end_silence = config["vad"]["end_silence"]
    print(f"{platform.machine()}, {os.cpu_count()} CPU cores, {platform.platform()},"
          f" llama threads: {config['llama']['threads'] or 'auto'}")
    questions = speak_questions(config["engines"]["pipeline"]["voice"], end_silence)

    results = {}
    for name in options.engines:
        try:
            results[name] = asyncio.run(benchmark(name, config, questions, options.runs))
        except Exception as error:  # go on with the next engine
            print(f"  FAILED: {type(error).__name__}: {error}")
    if results:
        print_summary(results, end_silence)
    if len(results) < len(options.engines):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
