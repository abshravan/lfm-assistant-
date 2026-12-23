"""The web server: serves the UI and one WebSocket, and runs the robot."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles

from .audio import FakeMic, SilentPlayer
from .brain import Robot
from .engines import create_engine
from .hub import Hub

WEB_DIR = Path(__file__).parent.parent / "web"


def create_app(config):
    hub = Hub()
    robot = Robot(
        engine=create_engine(config),
        mic=FakeMic(**config["fake_mic"]),
        player=SilentPlayer(hub.send, **config["audio"]),
        send=hub.send,
        reply_timeout=config["robot"]["reply_timeout"],
        error_pause=config["robot"]["error_pause"],
    )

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
