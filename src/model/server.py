"""Run llama.cpp for the duration of a local recovery session."""
import subprocess
import time
import urllib.request
from contextlib import contextmanager

from .config import LOCAL_HEALTH_URL


def wait_for_server(process, log_path):
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"llama.cpp exited during startup. Check {log_path}")
        try:
            with urllib.request.urlopen(LOCAL_HEALTH_URL, timeout=2) as response:
                if 200 <= response.status < 300:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError(f"llama.cpp did not become ready. Check {log_path}")


@contextmanager
def local_server(model, weights, log_path):
    command = [
        "llama-server", "--model", str(weights), "--alias", model,
        "--host", "127.0.0.1", "--port", "8080", "--ctx-size", "24580",
        "--parallel", "1", "-ctk", "q8_0", "-ctv", "q8_0", "--jinja",
    ]
    with log_path.open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            wait_for_server(process, log_path)
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
