"""Manual, opt-in, aggregate-only Bluesky Jetstream connectivity smoke test.

Requires the existing websockets Python package, a working network connection,
and permission to use the public service. Not part of offline unittest/CI.
No post text, author, ticker identity, credentials or record IDs are saved.
"""
import argparse
import asyncio
import collections
import json
import re
import time

import websockets

URI = (
    "wss://jetstream.us-east.bsky.network/xrpc/"
    "network.bsky.jetstream.subscribeEvents?collections=app.bsky.feed.post&kinds=commit"
)
CASHTAG = re.compile(r"(?<!\w)\$([A-Z][A-Z0-9]{0,5})(?!\w)")


async def probe(seconds, maximum):
    counts = collections.Counter()
    matches = collections.Counter()
    started = time.monotonic()
    async with websockets.connect(
        URI, subprotocols=["xrpc.v1.json"], open_timeout=10,
        close_timeout=2, max_size=1048576,
    ) as ws:
        while counts["frames"] < maximum:
            remaining = seconds - (time.monotonic() - started)
            if remaining <= 0:
                break
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=min(remaining, 3))
            except TimeoutError:
                break
            counts["frames"] += 1
            payload = json.loads(raw).get("payload", {})
            op = payload.get("operation", "unknown")
            counts[op] += 1
            if payload.get("collection") == "app.bsky.feed.post" and op in ("create", "update"):
                matches.update(set(CASHTAG.findall(payload.get("record", {}).get("text", ""))))
    print(json.dumps({
        "seconds": round(time.monotonic() - started, 2),
        "events": dict(counts),
        "unverified_cashtag_matches": sum(matches.values()),
        "unique_candidates": len(matches),
        "note": "Connectivity sample, not a financial ranking",
    }))
    return bool(counts["frames"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=15, choices=range(5, 61), metavar="5-60")
    parser.add_argument("--max-events", type=int, default=2500, choices=range(1, 10001), metavar="1-10000")
    args = parser.parse_args()
    raise SystemExit(0 if asyncio.run(probe(args.seconds, args.max_events)) else 1)
