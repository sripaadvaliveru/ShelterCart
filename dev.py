"""Start both local servers. Run with the project virtual environment."""
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
servers = []
try:
    servers.append(subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"],
        cwd=root,
    ))
    servers.append(subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--strictPort"],
        cwd=root / "frontend",
    ))
    while all(server.poll() is None for server in servers):
        time.sleep(0.5)
    sys.exit("A development server stopped. Check the logs above.")
except KeyboardInterrupt:
    pass
finally:
    for server in servers:
        if server.poll() is None:
            server.terminate()
        server.wait()
