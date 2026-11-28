"""
VA Assist - Backend Main Entry Point
Supports: python -m backend [args]
"""
import sys
from .main import run_server

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start VA Assist Backend API Server")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind")
    parser.add_argument("--no-reload", action="store_true", help="Disable auto-reload")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, reload=not args.no_reload)
