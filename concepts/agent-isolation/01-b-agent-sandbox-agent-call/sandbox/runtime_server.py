"""Minimal stdlib HTTP runtime server matching the Agent Sandbox v1.0.13 contract."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import signal
import subprocess

PORT = 8888
DEFAULT_TIMEOUT_SECONDS = 150.0
TIMEOUT_EXIT_CODE = 124


def _run_shell_command(command: str, timeout: float) -> dict[str, object]:
    timed_out = False
    with subprocess.Popen(
        ["/bin/sh", "-c", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd="/app",
    ) as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            stdout, stderr = process.communicate()
    return {
        "stdout": stdout,
        "stderr": stderr,
        "exit_code": TIMEOUT_EXIT_CODE if timed_out else process.returncode,
        "timed_out": timed_out,
    }


class SandboxRuntimeHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/":
            self._send_json(200, {"status": "ok", "message": "Sandbox Runtime is active."})
            return
        self._send_json(404, {"message": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/execute":
            self._send_json(404, {"message": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
            command = body["command"]
            if not isinstance(command, str) or not command.strip():
                raise ValueError("command must be a non-empty string")
            timeout = DEFAULT_TIMEOUT_SECONDS
            requested = body.get("timeout_seconds")
            if isinstance(requested, (int, float)) and requested > 0:
                timeout = min(timeout, float(requested))
        except (KeyError, TypeError, ValueError) as exc:
            self._send_json(400, {"message": f"Invalid execute request: {exc}"})
            return

        result = _run_shell_command(command, timeout)
        self._send_json(200, result)

    # Keep the readiness probe, which polls / every 2 seconds, out of the logs.
    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), SandboxRuntimeHandler)
    # PID 1 ignores SIGTERM unless a handler is installed.
    signal.signal(signal.SIGTERM, lambda _signum, _frame: os._exit(0))
    server.serve_forever()


if __name__ == "__main__":
    main()
