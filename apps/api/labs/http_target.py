
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from time import sleep


class Handler(BaseHTTPRequestHandler):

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


server = ThreadingHTTPServer(
    ("127.0.0.1", 8081),
    Handler
)

print("Test server listening on port 8081")

server.serve_forever()


