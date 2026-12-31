"""Start the loopback desktop server or an explicit HTTPS deployment."""
from __future__ import annotations

import argparse
import asyncio
import os
import socket
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .api import ROOT, create_app


class StudioServer(uvicorn.Server):
    def __init__(self, config, url, browser):
        super().__init__(config)
        self.url = url
        self.browser = browser

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            print(f"TMC Studio   {self.url}\nPress Ctrl+C to stop.", flush=True)
            if self.browser:
                threading.Thread(target=webbrowser.open, args=(self.url,), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="require HTTPS and secure cookies")
    parser.add_argument("--browser", action="store_true", help="open the local app in the default browser")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--allowed-host", action="append", help="public hostname without port")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
    parser.add_argument("--ttl", type=int, default=None, help="idle session lifetime in seconds")
    args = parser.parse_args()
    if not args.online and (args.host != "127.0.0.1" or args.cert or args.key or args.allowed_host):
        parser.error("Desktop mode only accepts loopback, without TLS options.")
    if args.online and not (args.cert and args.key and args.allowed_host):
        parser.error("Specify --cert, --key and --allowed-host for HTTPS.")
    if args.ttl is not None and args.ttl < 1:
        parser.error("Use a positive TTL.")
    if not (ROOT / "studio-web/dist/index.html").is_file():
        parser.error("Build the Studio frontend first: npm --prefix studio-web run build")
    hosts = tuple(args.allowed_host or ("localhost", "127.0.0.1"))
    app = create_app(online=args.online, hosts=hosts, ttl=args.ttl)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if os.name == "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((args.host, args.port))
        port = sock.getsockname()[1]
        url = f"https://{hosts[0]}:{port}/" if args.online else f"http://127.0.0.1:{port}/"
        config = uvicorn.Config(
            app, host=args.host, port=port, ssl_certfile=args.cert, ssl_keyfile=args.key,
            proxy_headers=False, access_log=False, log_level="warning", server_header=False,
            limit_concurrency=48, timeout_keep_alive=5, ws="none",
        )
        server = StudioServer(config, url, args.browser and not args.online)
        if os.name == "nt" and sys.version_info >= (3, 12):
            # Windows' proactor may fault on TLS sockets reset by a closed tab.
            # Studio handles network sockets only and does not spawn asyncio subprocesses.
            asyncio.run(server.serve(sockets=[sock]), loop_factory=asyncio.SelectorEventLoop)
        else:
            server.run(sockets=[sock])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
