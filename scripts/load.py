"""Read-only traffic that looks like people using the application.

uv run python scripts/load.py [http://127.0.0.1:8081] --rps 20 --seconds 30
"""

import argparse
import asyncio
import collections
import json
import random
import time

import httpx

STAGES = ["lead", "qualified", "proposal", "negotiation", "won", "lost"]
PATHS = [
    "/api/dashboard",
    "/api/customers?limit=20",
    "/api/contacts?limit=20",
    "/api/activities?limit=20",
    "/api/deals/stats",
    "/api/deals?limit=20",
    *(f"/api/deals?stage={stage}&limit=50" for stage in STAGES),
]


async def run(url: str, rps: float, seconds: float) -> dict:
    results = collections.Counter()
    durations = []
    async with httpx.AsyncClient(base_url=url, timeout=10) as client:

        async def one():
            start = time.perf_counter()
            try:
                status = (await client.get(random.choice(PATHS))).status_code  # noqa: S311
            except httpx.HTTPError as error:
                status = type(error).__name__
            results[status] += 1
            durations.append(time.perf_counter() - start)

        async with asyncio.TaskGroup() as tasks:
            begin = time.perf_counter()
            # Requests leave on schedule, even when earlier ones are slow
            for n in range(int(rps * seconds)):
                await asyncio.sleep(max(0, begin + n / rps - time.perf_counter()))
                tasks.create_task(one())
    durations.sort()
    return {
        "requests": len(durations),
        "failed": sum(n for status, n in results.items() if status != 200),
        "p95_ms": round(durations[int(len(durations) * 0.95)] * 1000, 1),
        "answers": {str(status): n for status, n in results.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8081")
    parser.add_argument("--rps", type=float, default=20)
    parser.add_argument("--seconds", type=float, default=30)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run(args.url, args.rps, args.seconds))))
