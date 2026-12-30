import argparse
import os
import socket
import threading
import time
import uuid
import webbrowser

import uvicorn

from .common import LOGS, read, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    mark = LOGS / f"service-{args.port}.json"
    flag = LOGS / f"stop-{args.port}.json"
    if args.stop:
        marker = read(mark)
        if not marker:
            print("Chessformer Lab is not running on this port.")
            return
        save(flag, marker)
        for _ in range(80):
            if read(mark) != marker:
                print("Chessformer Lab stopped.")
                return
            time.sleep(0.25)
        raise SystemExit("Service did not confirm shutdown. Check logs.")
    config = uvicorn.Config(
        "backend.main:app",
        host="127.0.0.1",
        port=args.port,
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=10,
        ws_max_size=1024 * 1024,
        ws="websockets-sansio",
    )
    server = uvicorn.Server(config)
    marker = dict(pid=os.getpid(), session=uuid.uuid4().hex)

    def watch_stop():
        while not server.started:
            time.sleep(0.1)
        save(mark, marker)
        while not server.should_exit:
            if read(flag) == marker:
                server.should_exit = True
                break
            time.sleep(0.35)

    threading.Thread(target=watch_stop, daemon=True).start()

    def browser():
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", args.port), timeout=0.1):
                    pass
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
                break
            except OSError:
                time.sleep(0.15)

    if args.open:
        threading.Thread(target=browser, daemon=True).start()
    try:
        server.run()
    finally:
        for path in (mark, flag):
            if read(path) == marker:
                path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
