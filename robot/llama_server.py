"""Runs llama.cpp's server as a child process."""

import asyncio
import os
import secrets
import socket
from pathlib import Path

import httpx

ROOT = Path(__file__).parent.parent
START_SECONDS = 120


class LlamaServer:
    def __init__(self, server, threads):
        self.command = [
            find_program(server),
            "--host", "127.0.0.1",
            "--offline",            # never touch the network
            "--parallel", "1",      # one conversation
            "--cache-ram", "0",     # the default may use 8 GB of RAM
            "--log-verbosity", "1",  # errors only
        ]
        if threads:
            self.command += ["--threads", str(threads)]
        self.process = None
        self.client = None
        self.port = None
        self.headers = {}

    async def start(self, *arguments):
        """Start the server and wait until the model is loaded."""
        with socket.socket() as probe:  # let the system pick a free port
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        # A random key, because otherwise any web page could send it requests.
        key = secrets.token_hex(16)
        self.process = await asyncio.create_subprocess_exec(
            *self.command, "--port", str(self.port), *map(str, arguments),
            env=os.environ | {"LLAMA_API_KEY": key})
        # trust_env=False: a proxy setting must not reroute local requests.
        self.headers = {"Authorization": f"Bearer {key}"}
        self.client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{self.port}", timeout=60,
                                        headers=self.headers, trust_env=False)
        async with asyncio.timeout(START_SECONDS):
            while not await self._is_ready():
                if self.process.returncode is not None:
                    raise RuntimeError("llama-server stopped while starting. See its message above.")
                await asyncio.sleep(0.2)

    async def _is_ready(self):
        try:
            return (await self.client.get("/health")).status_code == 200
        except httpx.TransportError:
            return False

    async def stop(self):
        client, self.client = self.client, None
        process, self.process = self.process, None
        if client:
            await client.aclose()
        if process and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 5)
            except TimeoutError:
                process.kill()
                await process.wait()


def check_files(*paths):
    for path in paths:
        if not path.exists():
            raise RuntimeError(f"{path} is missing. Run: python scripts/download_models.py")


def find_program(name):
    """A path inside the project if there is one, else a program on the PATH."""
    for path in (ROOT / name, ROOT / f"{name}.exe"):
        if path.is_file():
            return str(path)
    return name
