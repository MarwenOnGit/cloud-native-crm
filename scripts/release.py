"""Release a new version of a service, and cancel it if it is worse than the current one.

uv run python scripts/release.py deal-service 0.2.0

One canary pod of the new version runs beside the stable pods and receives part of the real traffic.
Prometheus says how both behave. The canary is then promoted or removed, and the decision is
recorded with the value of the deals exposed meanwhile. In doubt, the new version is not promoted.
Exit code: 0 promoted, 1 cancelled.
"""

import argparse
import json
import math
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

KUBECTL = ["kubectl", "--context", "kind-crm", "-n", "crm"]
POLL_SECONDS = 5
READY_SECONDS = 90  # to start the canary
MIN_SECONDS = 45  # shortest observation before promoting
MAX_SECONDS = 300  # then give up: not enough traffic to judge
MIN_REQUESTS = 100  # on each side, before promoting
MIN_ERRORS = 5  # to cancel at once: a single failure proves nothing
# Standard deviations between the two error rates. 3 and not the usual 2, because the comparison is
# repeated every few seconds and each look is another chance of a false alarm.
MAX_Z = 3
SLOWER_FACTOR, SLOWER_SECONDS = 2, 0.1  # p95 twice as long and at least 100 ms more


@dataclass
class Sample:
    # Prometheus extrapolates between two readings: counts are not whole numbers
    requests: float
    errors: float
    p95: float | None = None

    @property
    def error_rate(self) -> float:
        return self.errors / self.requests if self.requests else 0


def z_score(stable: Sample, canary: Sample) -> float:
    """Two-proportion z-test: how surprising the difference would be if both were equal."""
    if not stable.requests or not canary.requests:
        return 0
    pooled = (stable.errors + canary.errors) / (stable.requests + canary.requests)
    spread = pooled * (1 - pooled) * (1 / stable.requests + 1 / canary.requests)
    if spread == 0:
        return 0
    return (canary.error_rate - stable.error_rate) / math.sqrt(spread)


def decide(stable: Sample, canary: Sample, seconds: float, restarts: int = 0) -> tuple[str, str]:
    """Returns ("promote" | "cancel" | "wait", reason)."""
    if restarts:
        return "cancel", "the canary pod crashed"
    worse = z_score(stable, canary) > MAX_Z
    if worse and canary.errors >= MIN_ERRORS:
        return "cancel", (
            f"{canary.error_rate:.1%} of its requests fail, "
            f"against {stable.error_rate:.1%} for the current version"
        )
    enough = min(stable.requests, canary.requests) >= MIN_REQUESTS and seconds >= MIN_SECONDS
    if enough and stable.p95 and canary.p95:
        if canary.p95 > max(stable.p95 * SLOWER_FACTOR, stable.p95 + SLOWER_SECONDS):
            return "cancel", (
                f"it is too slow: 95% of requests within {canary.p95 * 1000:.0f} ms, "
                f"against {stable.p95 * 1000:.0f} ms for the current version"
            )
    if enough and not worse:
        return "promote", (
            f"no significant difference over {canary.requests:.0f} requests: "
            f"{canary.error_rate:.1%} fail, against {stable.error_rate:.1%}"
        )
    if seconds >= MAX_SECONDS and worse:
        return "cancel", f"still in doubt: {canary.errors:.0f} of its requests failed"
    if seconds >= MAX_SECONDS:
        return "cancel", f"not enough traffic to judge ({canary.requests:.0f} requests)"
    return "wait", ""


def kubectl(*args: str, stdin: str | None = None) -> str:
    result = subprocess.run(  # noqa: S603
        [*KUBECTL, *args], input=stdin, capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise RuntimeError(f"kubectl {' '.join(args[:3])}: {result.stderr.strip()}")
    return result.stdout


def canary_manifest(stable: dict, name: str, image: str) -> dict:
    """The stable Deployment with one replica, another image and the canary label."""
    spec = json.loads(json.dumps(stable["spec"]))
    spec["replicas"] = 1
    spec["selector"]["matchLabels"]["track"] = "canary"
    spec["template"]["metadata"]["labels"]["track"] = "canary"
    pod = spec["template"]["spec"]
    for container in [*pod.get("initContainers", []), *pod["containers"]]:
        container["image"] = image
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": name, "labels": stable["metadata"]["labels"] | {"track": "canary"}},
        "spec": spec,
    }


class Prometheus:
    def __init__(self, url: str):
        self.client = httpx.Client(base_url=url, timeout=10)

    def value(self, query: str) -> float | None:
        response = self.client.get("/api/v1/query", params={"query": query})
        response.raise_for_status()
        result = response.json()["data"]["result"]
        value = float(result[0]["value"][1]) if result else math.nan
        return None if math.isnan(value) else value

    def sample(self, selector: str, seconds: float) -> Sample:
        window = f"[{max(int(seconds), 15)}s]"

        def total(extra: str) -> float:
            series = f"http_requests_total{{{selector}{extra}}}"
            return self.value(f"sum(increase({series}{window}))") or 0

        buckets = f"rate(http_request_duration_seconds_bucket{{{selector}}}{window})"
        return Sample(
            requests=total(""),
            errors=total(',status=~"5.."'),
            p95=self.value(f"histogram_quantile(0.95, sum by (le) ({buckets}))"),
        )


def observe(prometheus: Prometheus, app: str, pod: str) -> dict:
    """Compare until there is a decision."""
    start = time.monotonic()
    peak = 0.0
    while True:
        time.sleep(POLL_SECONDS)
        seconds = time.monotonic() - start
        stable = prometheus.sample(f'app="{app}",track="stable"', seconds)
        canary = prometheus.sample(f'app="{app}",pod="{pod}"', seconds)
        peak = max(peak, prometheus.value("crm:exposed_tnd") or 0)
        restarts = int(
            kubectl("get", "pod", pod, "-o", "jsonpath={.status.containerStatuses[0].restartCount}")
            or 0
        )
        verdict, reason = decide(stable, canary, seconds, restarts)
        print(
            f"{seconds:4.0f} s"
            f"  |  stable {stable.requests:5.0f} requests, {stable.error_rate:6.1%} failed"
            f"  |  canary {canary.requests:5.0f} requests, {canary.error_rate:6.1%} failed"
            f"  |  exposed {peak:,.0f} TND",
            flush=True,
        )
        if verdict != "wait":
            return {
                "decision": "promoted" if verdict == "promote" else "cancelled",
                "reason": reason,
                "seconds": round(seconds),
                "stable": {k: v and round(v, 4) for k, v in asdict(stable).items()},
                "canary": {k: v and round(v, 4) for k, v in asdict(canary).items()},
                "peak_exposed_tnd": round(peak),
            }


def release(app: str, version: str, prometheus: Prometheus) -> dict:
    image, name = f"crm/{app}:{version}", f"{app}-canary"
    stable = json.loads(kubectl("get", "deployment", app, "-o", "json"))
    current = stable["spec"]["template"]["spec"]["containers"][0]["image"]
    if current == image:
        sys.exit(f"{app} already runs {version}")
    if prometheus.value(f'sum(up{{app="{app}",track="stable"}})') is None:
        sys.exit("Prometheus does not see the current version: nothing to compare with")
    open_deals = prometheus.value("crm:open_deals_tnd") or 0

    print(f"{app}: {current} -> {image}, one canary pod")
    kubectl("create", "-f", "-", stdin=json.dumps(canary_manifest(stable, name, image)))
    try:
        try:
            kubectl("rollout", "status", f"deployment/{name}", f"--timeout={READY_SECONDS}s")
        except RuntimeError:
            result = {"decision": "cancelled", "reason": "the canary pod never became ready"}
        else:
            pod = kubectl(
                "get",
                "pods",
                "-l",
                f"app={app},track=canary",
                "-o",
                "jsonpath={.items[0].metadata.name}",
            )
            result = observe(prometheus, app, pod)
        if result["decision"] == "promoted":
            kubectl("set", "image", f"deployment/{app}", f"*={image}")
            try:
                kubectl("rollout", "status", f"deployment/{app}", "--timeout=180s")
            except RuntimeError as error:
                kubectl("rollout", "undo", f"deployment/{app}")
                result |= {"decision": "cancelled", "reason": f"the full rollout failed: {error}"}
    finally:
        # Also when interrupted or when Prometheus stops answering: no decision, no new version
        kubectl("delete", "deployment", name, "--ignore-not-found")

    if "canary" in result:
        rate = result["canary"]["errors"] / max(result["canary"]["requests"], 1)
        # Estimate: the same failures, had every pod been replaced as in a normal rolling update
        result["estimated_exposed_without_canary_tnd"] = round(open_deals * rate)
    return {
        "service": app,
        "from": current,
        "to": image,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "open_deals_tnd": round(open_deals),
    } | result


def main() -> int:
    parser = argparse.ArgumentParser(description="Release a version, cancel it if it is worse.")
    parser.add_argument("app")
    parser.add_argument("version")
    parser.add_argument("--prometheus", default="http://127.0.0.1:9090")
    parser.add_argument("--record", type=Path, help="folder that keeps the decision as JSON")
    args = parser.parse_args()
    result = release(args.app, args.version, Prometheus(args.prometheus))

    print(f"\n{result['decision'].upper()}: {result['reason']}")
    if "peak_exposed_tnd" in result:
        print(
            f"Deals exposed at worst: {result['peak_exposed_tnd']:,} TND "
            f"of {result['open_deals_tnd']:,}. "
            f"Estimate without a canary: {result['estimated_exposed_without_canary_tnd']:,} TND."
        )
    if args.record:
        args.record.mkdir(parents=True, exist_ok=True)
        file = args.record / f"{args.app}-{args.version}.json"
        file.write_text(json.dumps(result, indent=2) + "\n")
        print(f"Recorded in {file}")
    return 0 if result["decision"] == "promoted" else 1


if __name__ == "__main__":
    sys.exit(main())
