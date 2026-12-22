import argparse
from pathlib import Path

from .api import create_server

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Phoenix triage API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "emails.json")
    parser.add_argument("--audit", type=Path, default=ROOT / "data" / "audit.jsonl")
    args = parser.parse_args()

    server = create_server(args.data, args.audit, args.port, args.host)
    print(f"Phoenix triage API listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
