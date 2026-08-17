from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.runtime_service import RuntimeService  # noqa: E402
from app.storage import Database  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark RadiusLock in-process authorization decisions")
    parser.add_argument("--iterations", type=int, default=2000, choices=range(10, 5001), metavar="10..5000")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="radiuslock-benchmark-") as temp:
        runtime = RuntimeService(Database(Path(temp) / "benchmark.db"))
        try:
            print(json.dumps(runtime.benchmark(args.iterations), indent=2))
        finally:
            runtime.db.close()


if __name__ == "__main__":
    main()
