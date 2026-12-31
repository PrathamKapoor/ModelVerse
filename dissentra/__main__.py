from argparse import ArgumentParser
import uvicorn

parser = ArgumentParser(description="Serve Dissentra on the local loopback interface.")
parser.add_argument("--port", type=int, default=8765)
args = parser.parse_args()
uvicorn.run("dissentra.api:app", host="127.0.0.1", port=args.port, access_log=False)
