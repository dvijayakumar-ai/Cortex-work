import argparse
from http.server import ThreadingHTTPServer

from .api import TriageRequestHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Phoenix triage API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), TriageRequestHandler)
    print(f"Phoenix triage API listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
