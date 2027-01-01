"""Install the exact upstream Blackboard MCP bundle used by ModelVerse."""

from pathlib import Path
from urllib.request import urlopen
import hashlib
import os
import tempfile

COMMIT = "4015f9b56a351e6428232879f20391ea8e6c4ecb"
VERSION = "1.1.0"
DIGEST = "8bd50c53a63f22141cd403a0c6647cd9e77aaa955c0eece237b72047a7ee3bbd"
URL = (
    f"https://raw.githubusercontent.com/dl1683/irys-stateful-swarms/{COMMIT}"
    "/packages/blackboard-mcp/claude-plugin/server/index.mjs"
)
BUNDLE = Path(__file__).resolve().parents[1] / ".dissentra" / "upstream" / f"blackboard-{VERSION}.mjs"


def install() -> None:
    if BUNDLE.is_file() and hashlib.sha256(BUNDLE.read_bytes()).hexdigest() == DIGEST:
        print(f"Blackboard MCP {VERSION} already installed. SHA-256 verified.")
        return
    with urlopen(URL, timeout=20) as response:
        payload = response.read(1_000_001)
    if hashlib.sha256(payload).hexdigest() != DIGEST:
        raise SystemExit("Blackboard MCP bundle checksum did not match the pinned upstream revision.")
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=BUNDLE.parent, delete=False) as pending:
        pending.write(payload)
    try:
        os.replace(pending.name, BUNDLE)
    finally:
        Path(pending.name).unlink(missing_ok=True)
    print(f"Installed Blackboard MCP {VERSION} at upstream revision {COMMIT}.")


if __name__ == "__main__":
    install()
