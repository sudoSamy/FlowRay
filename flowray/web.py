"""Read-only local dashboard server."""

import asyncio
from contextlib import contextmanager
import json
from pathlib import Path
from socket import socket
from threading import Event, Thread
from time import monotonic

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from .dashboard import Dashboard


async def events(state, stop):
    while not stop.is_set():
        # Send a full snapshot each second so a reconnecting browser can
        # display current totals without replaying past predictions.
        yield f"data: {json.dumps(state.snapshot())}\n\n"
        await asyncio.sleep(1)


def create_app(state, stop):
    app = FastAPI(openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/api/snapshot")
    async def snapshot():
        return state.snapshot()

    @app.get("/api/health")
    async def health():
        data = state.snapshot()
        return {k: data[k] for k in ("active", "interface", "uptime")}

    @app.get("/api/events")
    async def stream():
        return StreamingResponse(events(state, stop), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store"})

    app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
    return app


@contextmanager
def serve(interface, port):
    if not 1 <= port <= 65535:
        raise ValueError("Dashboard port must be between 1 and 65535")
    state = Dashboard(interface)
    stop = Event()
    config = uvicorn.Config(create_app(state, stop), access_log=False,
                            ws="none", timeout_graceful_shutdown=2)
    server = uvicorn.Server(config)
    with socket() as listener:
        listener.bind(("127.0.0.1", port))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 10
            while not server.started:
                if not thread.is_alive() or monotonic() > deadline:
                    raise OSError("Dashboard startup failed")
                thread.join(0.01)
            state.set_active(True)
            # The capture loop calls this function after prediction. The web
            # thread reads the results without running the classifier again.
            yield state.record
        finally:
            state.set_active(False)
            stop.set()
            server.should_exit = True
            thread.join(5)
