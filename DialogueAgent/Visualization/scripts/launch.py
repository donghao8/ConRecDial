"""Double-click entry point for Windows. Reuse this viewer when already running."""
from http.client import HTTPConnection
import multiprocessing
import webbrowser

from scripts import RUN
from server import HOST, serve

PORT = 8212
URL = f"http://{HOST}:{PORT}/"


def already_running():
    connection = HTTPConnection(HOST, PORT, timeout=3)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        if response.status == 200 and b"DialogueAgent" in response.read(4096):
            return True
        raise RuntimeError("Another application is using this port. Run python -B server.py --port 8213 instead.") from None
    except ConnectionRefusedError:
        return False
    finally:
        connection.close()


def main():
    if already_running():
        webbrowser.open(URL)
        return
    serve(PORT, open_browser=True, demo=not RUN.is_dir())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
