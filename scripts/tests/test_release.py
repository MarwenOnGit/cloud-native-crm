import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from release import Sample, canary_manifest, decide  # noqa: E402

HEALTHY = Sample(1000, 0, 0.02)


@pytest.mark.parametrize(
    ("canary", "seconds", "expected"),
    [
        (Sample(200, 0, 0.02), 60, "promote"),
        (Sample(200, 0, 0.02), 10, "wait"),  # too early
        (Sample(20, 0, 0.02), 60, "wait"),  # too little traffic
        (Sample(20, 0, 0.02), 301, "cancel"),  # and it never came
        (Sample(0, 0), 301, "cancel"),
        (Sample(40, 10, 0.02), 10, "cancel"),  # clearly worse: no need to wait
        (Sample(4, 4, 0.02), 10, "wait"),  # four failures are not a proof
        (Sample(100, 4, 0.02), 60, "wait"),  # nor do they allow promoting: z is above 3
        (Sample(100, 4, 0.02), 301, "cancel"),  # still in doubt at the end
        (Sample(200, 0, 0.2), 60, "cancel"),  # ten times slower
        (Sample(200, 0, 0.05), 60, "promote"),  # 30 ms more is not worth a cancellation
    ],
)
def test_decision(canary, seconds, expected):
    assert decide(HEALTHY, canary, seconds)[0] == expected


def test_a_problem_that_both_versions_have_is_not_blamed_on_the_new_one():
    assert decide(Sample(1000, 100, 0.02), Sample(200, 22, 0.02), 60)[0] == "promote"


def test_everything_failing_on_both_sides_does_not_divide_by_zero():
    assert decide(Sample(100, 100), Sample(100, 100), 10)[0] == "wait"


def test_crash_cancels():
    assert decide(HEALTHY, Sample(500, 0, 0.02), 60, restarts=1)[0] == "cancel"


def test_canary_does_not_change_the_stable_deployment():
    stable = {
        "metadata": {"name": "deal-service", "labels": {"app": "deal-service"}},
        "spec": {
            "replicas": 4,
            "selector": {"matchLabels": {"app": "deal-service", "track": "stable"}},
            "template": {
                "metadata": {"labels": {"app": "deal-service", "track": "stable"}},
                "spec": {"initContainers": [{"image": "old"}], "containers": [{"image": "old"}]},
            },
        },
    }
    canary = canary_manifest(stable, "deal-service-canary", "new")
    assert canary["spec"]["replicas"] == 1
    # The Service selects on "app" only, so the canary receives real traffic
    assert canary["spec"]["template"]["metadata"]["labels"] == {
        "app": "deal-service",
        "track": "canary",
    }
    assert canary["spec"]["selector"]["matchLabels"]["track"] == "canary"
    pod = canary["spec"]["template"]["spec"]
    assert [pod["initContainers"][0]["image"], pod["containers"][0]["image"]] == ["new", "new"]
    assert stable["spec"]["template"]["spec"]["containers"][0]["image"] == "old"
    assert stable["spec"]["selector"]["matchLabels"]["track"] == "stable"
