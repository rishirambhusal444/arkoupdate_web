"""Open the staff portal on this computer, starting the development API if needed."""
from contextlib import closing
from json import load
from socket import socket
from threading import Thread
from time import sleep
from urllib.request import urlopen
import webbrowser
import sys

import uvicorn

HOST = "127.0.0.1"
READER = "--reader" in sys.argv
PORT = 8031
BASE = f"http://localhost:{PORT}"


def ready():
    try:
        with urlopen(BASE + "/reader-config.json", timeout=1) as response:
            config = load(response)
            return config.get("control") == "/control/" and config.get("editor_docs") is True
    except (OSError, ValueError, AttributeError):
        return False


def show():
    for _ in range(40):
        if ready():
            webbrowser.open(BASE + ("/" if READER else "/control/"))
            return
        sleep(0.25)
    print("The control room could not start. Check the server messages above.")


if __name__ == "__main__":
    with closing(socket()) as probe:
        in_use = probe.connect_ex((HOST, PORT)) == 0
    if in_use:
        if not ready():
            raise SystemExit(f"Port {PORT} is busy. Check the server before signing in.")
        show()
    else:
        print(f"Keep this window open to use {BASE}")
        Thread(target=show, daemon=True).start()
        uvicorn.run("news_api.main:create_app", factory=True, host=HOST, port=PORT)

