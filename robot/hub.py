"""Passes messages between the robot and every open UI."""

import asyncio
import json
import logging

from fastapi import WebSocketDisconnect

MAX_WAITING = 200
log = logging.getLogger("robot.hub")


class Hub:
    def __init__(self):
        self._queues = set()
        self.on_mute = lambda muted: None  # called when a UI switches the mic off or on
        # What a new UI has to know: the last message of these types.
        self._latest = {"mute": {"type": "mute", "value": False},
                        "state": {"type": "state", "value": "thinking"}}

    def send(self, message):
        """Queue a message for each UI. Never waits, so a slow UI can't stall the robot."""
        if message["type"] in self._latest:
            self._latest[message["type"]] = message
        for queue in self._queues:
            if queue.full():
                queue.get_nowait()  # drop the oldest message
            queue.put_nowait(message)

    async def serve(self, socket):
        """Look after one UI until it disconnects."""
        await socket.accept()
        queue = asyncio.Queue(MAX_WAITING)
        for message in self._latest.values():
            queue.put_nowait(message)
        self._queues.add(queue)
        sender = asyncio.create_task(self._forward(queue, socket))
        try:
            while True:
                self._received(await socket.receive_text())
        except WebSocketDisconnect:
            pass
        finally:
            self._queues.discard(queue)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    def _received(self, text):
        try:
            message = json.loads(text)
        except ValueError:
            message = None
        match message:
            case {"type": "mute", "value": bool(muted)}:
                self.on_mute(muted)
            case _:
                log.warning("Ignored a message from the UI: %.100r", text)

    @staticmethod
    async def _forward(queue, socket):
        while True:
            await socket.send_json(await queue.get())
