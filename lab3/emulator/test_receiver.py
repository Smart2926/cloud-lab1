from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import uuid


class Receiver(BaseHTTPRequestHandler):

    def do_POST(self):

        if self.headers.get("x-api-key") != os.environ["API_KEY"]:
            self.send_error(401)
            return

        try:
            length = int(self.headers["Content-Length"])
            data = json.loads(self.rfile.read(length))

            print(data, flush=True)

            body = json.dumps({
                "message_id": str(uuid.uuid4())
            }).encode()

            self.send_response(202)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        except (ValueError, KeyError):
            self.send_error(400)


print("Server running on port 8000")

ThreadingHTTPServer(
    ("0.0.0.0", 8000),
    Receiver
).serve_forever()