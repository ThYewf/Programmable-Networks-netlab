#!/usr/bin/env python3
"""Reconcile the lab API with a validated network intent."""

import argparse
import os
import sys
import time
import uuid
from pathlib import Path

import requests
import yaml

from validate import validate


BASE = os.environ.get("API_URL", "http://api:8000").rstrip("/")


class APIClient:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.session = requests.Session()

        # Avoid reusing connections when the lab API rejects
        # a request before consuming its HTTP request body.
        self.session.headers.update({"Connection": "close"})
        self.token = None

    def login(self):
        response = self.session.post(
            BASE + "/api/v1/auth/token",
            json={
                "username": self.username,
                "password": self.password,
            },
            timeout=10,
        )
        response.raise_for_status()
        self.token = response.json()["token"]

    def request(self, method, path, body=None):
        headers = {}

        # Generate one key per logical POST operation.
        # Reuse that key for every retry of this operation.
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid.uuid4())

        renewed = False

        for attempt in range(8):
            if self.token is None:
                self.login()

            headers["Authorization"] = f"Bearer {self.token}"

            try:
                response = self.session.request(
                    method,
                    BASE + path,
                    json=body,
                    headers=headers,
                    timeout=10,
                )
            except (requests.ConnectionError, requests.Timeout):
                if attempt == 7:
                    raise

                delay = min(2 ** attempt, 8)
                print(f"Connection lost; retrying in {delay}s")
                time.sleep(delay)
                continue

            if response.status_code == 401 and not renewed:
                print("Token expired or invalid; authenticating again")
                self.login()
                renewed = True
                continue

            if response.status_code == 429:
                delay = float(response.headers.get("Retry-After", "1"))
                print(f"Rate limited; waiting {delay}s")
                time.sleep(delay)
                continue

            if response.status_code in (500, 502, 503, 504):
                delay = min(2 ** attempt, 8)
                print(f"HTTP {response.status_code}; retrying in {delay}s")
                time.sleep(delay)
                continue

            # A repeated DELETE may return 404 because the
            # original request already removed the resource.
            if method == "DELETE" and response.status_code == 404:
                return None

            if not response.ok:
                raise RuntimeError(
                    f"{method} {path}: HTTP "
                    f"{response.status_code}: {response.text}"
                )

            if response.status_code == 204:
                return None

            return response.json()

        raise RuntimeError(
            f"Retry limit exceeded: {method} {path}"
        )


def acl_fields(entry):
    """Compare ACL content, excluding the server-generated ID."""
    return {
        "action": entry["action"],
        "src": entry["src"],
        "dst": entry["dst"],
        "protocol": entry.get("protocol", "any"),
        "port": entry.get("port"),
        "description": entry["description"],
    }


def build_plan(intent, current_vlans, current_acl):
    plan = []

    desired_vlans = {
        vlan["id"]: vlan["name"]
        for vlan in intent["vlans"]
    }

    actual_vlans = {
        vlan["id"]: vlan["name"]
        for vlan in current_vlans
    }

    # Create missing VLANs and update changed names.
    for vid, name in sorted(desired_vlans.items()):
        if actual_vlans.get(vid) != name:
            operation = "CREATE" if vid not in actual_vlans else "UPDATE"

            plan.append((
                "PUT",
                f"/api/v1/vlans/{vid}",
                {"name": name},
                f"{operation} VLAN {vid}: {name}",
            ))

    # Delete undesired VLANs, but preserve reserved VLAN 1.
    for vid in sorted(actual_vlans):
        if vid != 1 and vid not in desired_vlans:
            plan.append((
                "DELETE",
                f"/api/v1/vlans/{vid}",
                None,
                f"DELETE VLAN {vid}",
            ))

    desired_acl = {
        entry["description"]: acl_fields(entry)
        for entry in intent["acl"]
    }

    kept = set()

    # Preserve matching ACL entries. Remove obsolete,
    # changed or duplicate entries.
    for entry in current_acl:
        description = entry["description"]

        if (
            description in desired_acl
            and acl_fields(entry) == desired_acl[description]
            and description not in kept
        ):
            kept.add(description)
        else:
            plan.append((
                "DELETE",
                f"/api/v1/acl/entries/{entry['id']}",
                None,
                f"DELETE ACL {entry['id']}: {description}",
            ))

    # Create ACL entries that are not already present.
    for description, entry in desired_acl.items():
        if description not in kept:
            plan.append((
                "POST",
                "/api/v1/acl/entries",
                entry,
                f"CREATE ACL: {description}",
            ))

    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intent", nargs="?", default="intent.yaml")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    # Week 8: validation MUST precede authentication,
    # API reads, planning and all configuration writes.
    ok, message = validate(args.intent)

    if not ok:
        print(f"INVALID: {args.intent}")
        print(message)
        return 1

    print(f"VALID: {args.intent}")

    username = os.environ.get("LAB_USERNAME") or os.environ.get("API_USER")
    password = os.environ.get("LAB_PASSWORD") or os.environ.get("API_PASS")

    if not username or not password:
        print("Set LAB_USERNAME and LAB_PASSWORD before connecting.")
        return 1

    intent = yaml.safe_load(Path(args.intent).read_text())

    client = APIClient(username, password)

    try:
        current_vlans = client.request(
            "GET", "/api/v1/vlans"
        )["items"]

        current_acl = client.request(
            "GET", "/api/v1/acl/entries"
        )["items"]

        plan = build_plan(intent, current_vlans, current_acl)

        print(f"Planned changes: {len(plan)}")

        for method, path, body, description in plan:
            print(f"  {description}")

        if args.dry_run:
            print("DRY RUN: no changes applied")
            return 0

        if not plan:
            print("Already converged: no changes needed")
            return 0

        for method, path, body, description in plan:
            client.request(method, path, body)
            print(f"APPLIED: {description}")

        # Read back the state and check convergence.
        final_vlans = client.request(
            "GET", "/api/v1/vlans"
        )["items"]

        final_acl = client.request(
            "GET", "/api/v1/acl/entries"
        )["items"]

        remaining = build_plan(intent, final_vlans, final_acl)

        if remaining:
            print(f"ERROR: {len(remaining)} changes still needed")
            return 1

        print(f"SUCCESS: {len(plan)} changes applied")
        print("Convergence verified")
        return 0

    except (requests.RequestException, RuntimeError) as exc:
        print(f"API ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
