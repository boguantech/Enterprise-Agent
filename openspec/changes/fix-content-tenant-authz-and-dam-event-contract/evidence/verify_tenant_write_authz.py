"""Real-container Content tenant-authorization acceptance probe.

Logs in with the real Golden Seed source-admin over the HttpOnly cookie, then
exercises the four write surfaces that were audited:

  * strategy-units  (POST / PATCH / DELETE / GET)
  * topic-plans     (GET scoping)
  * script-writer   (suggest-topic, generate/stream)

Prints raw HTTP statuses only — no assertions — so the same script is valid
evidence both before and after the fix.

  FOREIGN_WORKSPACE_ID / FOREIGN_OFFER_ID  workspace the actor is NOT a member of
  FOREIGN_UNIT_ID                          a pre-seeded unit inside that workspace
  OWN_OFFER_ID                             an offer inside the actor's own workspace
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid

import httpx

CONTENT = "http://127.0.0.1:8001"
EMAIL = "golden.source-admin@golden.internal"


def golden_password() -> str:
    out = subprocess.run(
        ["docker", "compose", "exec", "-T", "content-api", "sh", "-c",
         "grep '^GOLDEN_SEED_ACCOUNT_PASSWORD=' /golden-secrets/providers.env"],
        capture_output=True, text=True, check=True, encoding="utf-8",
    ).stdout.strip()
    return out.split("=", 1)[1].strip().strip('"')


def show(label: str, response: httpx.Response) -> None:
    print(f"{label}: {response.status_code} {response.text[:200]}")


def main() -> int:
    password = os.environ.get("GOLDEN_PASSWORD") or golden_password()
    foreign_ws = os.environ["FOREIGN_WORKSPACE_ID"]
    foreign_offer = os.environ["FOREIGN_OFFER_ID"]
    own_offer = os.environ["OWN_OFFER_ID"]
    foreign_unit = os.environ.get("FOREIGN_UNIT_ID")

    with httpx.Client(base_url=CONTENT, timeout=60.0) as client:
        login = client.post("/api/v1/auth/signin", json={"email": EMAIL, "password": password})
        print("login:", login.status_code)
        if login.status_code != 200:
            print(login.text[:400])
            return 1
        actor_ws = login.json()["workspace_id"]
        print("actor workspace:", actor_ws, "role:", login.json()["content_role"])

        print("\n--- strategy-units ---")
        own_unit_ids: list[str] = []
        for _ in range(2):
            same = client.post(
                "/api/v1/strategy-units",
                json={"workspace_id": actor_ws, "offer_id": own_offer, "name": f"ok-{uuid.uuid4()}"},
            )
            show("POST own workspace      (expect 201)", same)
            if same.status_code == 201:
                own_unit_ids.append(same.json()["id"])

        # The foreign fixture unit exists in the database but belongs to a
        # workspace the actor is not a member of, so it must not be listed.
        listed = client.get("/api/v1/strategy-units")
        if listed.status_code == 200:
            found = [row["workspace_id"] for row in listed.json()["items"]]
            print("GET  list scoping       (expect only own ws):", sorted(set(found)))
            print("GET  list count         (own units seeded = 2):", len(found))
        else:
            show("GET  list", listed)

        show("POST foreign workspace  (expect 403)", client.post(
            "/api/v1/strategy-units",
            json={"workspace_id": foreign_ws, "offer_id": foreign_offer, "name": f"leak-{uuid.uuid4()}"},
        ))
        show("POST foreign offer      (expect 403)", client.post(
            "/api/v1/strategy-units",
            json={"workspace_id": actor_ws, "offer_id": foreign_offer, "name": f"leak-{uuid.uuid4()}"},
        ))
        if foreign_unit:
            show("PATCH foreign unit      (expect 403)",
                 client.patch(f"/api/v1/strategy-units/{foreign_unit}", json={"name": "renamed"}))
            show("DELETE foreign unit     (expect 403)",
                 client.delete(f"/api/v1/strategy-units/{foreign_unit}"))

        for unit_id in own_unit_ids:
            show("DELETE own unit         (expect 204)",
                 client.delete(f"/api/v1/strategy-units/{unit_id}"))

        print("\n--- topic-plans ---")
        plans = client.get("/api/v1/topic-plans")
        if plans.status_code == 200:
            found = {row["workspace_id"] for row in plans.json()["items"]}
            print("GET  list scoping       (expect only own ws):", found)
        else:
            show("GET  list", plans)

        print("\n--- script-writer ---")
        show("suggest-topic foreign   (expect 403)", client.post(
            "/api/v1/apps/script-writer/suggest-topic", json={"offer_id": foreign_offer}))
        show("generate/stream foreign (expect 403)", client.post(
            "/api/v1/apps/script-writer/generate/stream",
            json={"offer_id": foreign_offer, "goal": "seeding", "topic": "t"},
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
