"""Start the robot: python -m robot [path/to/config.toml]"""

import logging
import sys
import tomllib
from pathlib import Path

import uvicorn

from .app import create_app

DEFAULT_CONFIG = Path(__file__).parent.parent / "config.toml"


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CONFIG
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    server = config["server"]
    uvicorn.run(create_app(config), host=server["host"], port=server["port"],
                access_log=False, timeout_graceful_shutdown=3)


if __name__ == "__main__":
    main()
