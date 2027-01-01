"""Launch the local ModelVerse workspace."""
from argparse import ArgumentParser

import uvicorn


def main():
    parser = ArgumentParser(description="Serve ModelVerse on the local loopback interface.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    uvicorn.run("modelverse.api:app", host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
