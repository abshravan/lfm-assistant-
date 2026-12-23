"""The web server: serves the UI and one WebSocket, and runs the robot."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles

from .brain import Robot
from .engines import create_engine
from .fake_audio import FakeMic, SilentSpeaker
from .hub import Hub

WEB_DIR = Path(__file__).parent.parent / "web"


def create_audio(config, on_level):
    """Return the mic and speaker: real ones, or stand-ins."""
    audio = config["audio"]
    if not audio["enabled"]:
        return FakeMic(**config["fake_mic"]), SilentSpeaker(on_level, audio["mouth_updates"])
    # Imported here, so the robot can run without PortAudio when audio is off.
    from .audio import Mic, Speaker
    return (Mic(audio["input_device"], **config["vad"]),
            Speaker(on_level, audio["mouth_updates"], audio["output_device"]))


def create_app(config):
    hub = Hub()

    def send_mouth(loudness):
        level = min(1.0, loudness * config["audio"]["mouth_gain"])
        hub.send({"type": "mouth", "level": round(level, 2)})

    mic, speaker = create_audio(config, send_mouth)
    robot = Robot(
        engine=create_engine(config),
        mic=mic,
        speaker=speaker,
        send=hub.send,
        reply_timeout=config["robot"]["reply_timeout"],
        error_pause=config["robot"]["error_pause"],
    )

    hub.on_mute = robot.set_muted

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(robot.run())
        yield
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    # FastAPI's built-in docs pages load from a CDN, so they are switched off.
    app = FastAPI(lifespan=lifespan, openapi_url=None)

    @app.websocket("/ws")
    async def websocket(socket: WebSocket):
        # Browsers let any site open a WebSocket to localhost. Accept only our
        # own page, so other sites can't read the transcript.
        origin = socket.headers.get("origin")
        if origin and urlsplit(origin).netloc != socket.headers.get("host"):
            await socket.close()
            return
        await hub.serve(socket)

    app.mount("/", StaticFiles(directory=WEB_DIR, html=True))
    return app
