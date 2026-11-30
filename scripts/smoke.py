"""Smoke test a deployed app: is the new version live, alive and ready?

    uv run python scripts/smoke.py https://your-app.onrender.com --expect-version <sha>

Exit code 0 = passed, 1 = failed.
Standard library only, so it runs anywhere.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def get(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "NutriNIN-smoke-test"},
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read() or b"null")

    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read() or b"null")
        except ValueError:
            return error.code, None

    except (OSError, ValueError) as error:
        return None, str(error)


def wait_for(
    url,
    *,
    label,
    timeout,
    success,
    interval=10,
):
    """Retry an endpoint until its success condition is met or timeout expires."""

    deadline = time.monotonic() + timeout
    last_status = None
    last_body = None

    while time.monotonic() < deadline:
        last_status, last_body = get(url)

        if success(last_status, last_body):
            print(f"OK {label} -> {last_status}")
            return last_status, last_body

        print(f"Waiting for {label}: status={last_status}, response={last_body}")

        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(interval, remaining))

    print(f"FAIL {label} after {timeout}s: status={last_status}, response={last_body}")

    return last_status, last_body


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("base_url")
    parser.add_argument("--expect-version")
    parser.add_argument("--timeout", type=int, default=600)

    args = parser.parse_args()

    base = args.base_url.rstrip("/")

    # 1. Check application health and deployed version.
    health_status, health_body = wait_for(
        f"{base}/health",
        label="/health",
        timeout=args.timeout,
        success=lambda status, body: (
            status == 200
            and isinstance(body, dict)
            and (args.expect_version is None or body.get("version") == args.expect_version)
        ),
    )

    if health_status != 200 or not isinstance(health_body, dict):
        return 1

    if args.expect_version is not None and health_body.get("version") != args.expect_version:
        return 1

    # 2. Wait for database readiness.
    ready_status, ready_body = wait_for(
        f"{base}/ready",
        label="/ready",
        timeout=args.timeout,
        success=lambda status, body: (
            status == 200 and isinstance(body, dict) and body.get("status") == "ready"
        ),
    )

    if ready_status != 200:
        return 1

    # 3. Check the actual database-backed documents endpoint.
    documents_status, documents_body = wait_for(
        f"{base}/v1/documents?limit=1",
        label="/v1/documents",
        timeout=args.timeout,
        success=lambda status, body: status == 200 and isinstance(body, dict) and "items" in body,
    )

    if documents_status != 200:
        return 1

    print("Smoke test passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
