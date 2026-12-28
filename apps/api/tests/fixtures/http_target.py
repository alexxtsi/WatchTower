from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from time import sleep


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):

        if self.path == "/healthy":
            status = 200

        elif self.path == "/unavailable":
            status = 503

        elif self.path == "/slow":
            sleep(5)
            status = 200

        else:
            status = 404

        self.send_response(status)
        self.end_headers()


if __name__ == "__main__":
    parser = ArgumentParser(description="Run the loopback monitoring fixture")
    parser.add_argument("--port", type=int, default=8000)
    port = parser.parse_args().port
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Test server listening on port {port}")
        server.serve_forever()

