"""Sends messages to every open UI."""

import asyncio

from fastapi import WebSocketDisconnect

MAX_WAITING = 200


class Hub:
    def __init__(self):
        self._queues = set()
        self._state = {"type": "state", "value": "thinking"}

    def send(self, message):
        """Queue a message for each UI. Never waits, so a slow UI can't stall the robot."""
        if message["type"] == "state":
            self._state = message
        for queue in self._queues:
            if queue.full():
                queue.get_nowait()  # drop the oldest message
            queue.put_nowait(message)

    async def serve(self, socket):
        """Look after one UI until it disconnects."""
        await socket.accept()
        queue = asyncio.Queue(MAX_WAITING)
        queue.put_nowait(self._state)
        self._queues.add(queue)
        sender = asyncio.create_task(self._forward(queue, socket))
        try:
            while True:
                await socket.receive_text()  # the UI sends nothing; this notices it leaving
        except WebSocketDisconnect:
            pass
        finally:
            self._queues.discard(queue)
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)

    @staticmethod
    async def _forward(queue, socket):
        while True:
            await socket.send_json(await queue.get())
