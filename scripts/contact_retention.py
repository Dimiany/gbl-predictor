"""Scheduled contact retention. Only fetch lifecycle metadata."""

import argparse
import os
import re
from datetime import datetime, timezone

import pandas as pd
import requests


def expired(fields, now):
    markers = [key for key in ("closedAt", "spamAt") if key in fields]
    if len(markers) != 1:
        return False
    key = markers[0]
    stamp = fields[key].get("timestampValue")
    created = fields.get("created", {}).get("timestampValue")
    if not stamp or not created:
        return False
    start = pd.Timestamp(stamp)
    duration = pd.DateOffset(months=6) if key == "closedAt" else pd.Timedelta(days=30)
    return pd.Timestamp(created) <= start and start + duration <= now


def clean(session, project, now, apply=False):
    base = f"projects/{project}/databases/(default)/documents"
    api = "https://firestore.googleapis.com/v1/"
    count = 0
    for collection in ("contact_messages", "test_contact_messages"):
        prefix = f"{base}/{collection}/"
        for marker in ("closedAt", "spamAt"):
            query = {
                "from": [{"collectionId": collection}],
                "select": {"fields": [{"fieldPath": k} for k in ("created", "closedAt", "spamAt")]},
                "orderBy": [{"field": {"fieldPath": marker}, "direction": "ASCENDING"}],
            }
            result = session.post(
                api + base + ":runQuery", json={"structuredQuery": query}, timeout=30
            )
            result.raise_for_status()
            for item in result.json():
                doc = item.get("document")
                if not doc or not expired(doc.get("fields", {}), now):
                    continue
                name = doc["name"]
                if not name.startswith(prefix) or not re.fullmatch(
                    r"[a-zA-Z0-9_-]+", name[len(prefix) :]
                ):
                    raise ValueError("Unexpected document path")
                if apply:
                    # A concurrent edit or reopening cancels deletion.
                    result = session.delete(
                        api + name,
                        params={"currentDocument.updateTime": doc["updateTime"]},
                        timeout=30,
                    )
                    if result.status_code in (404, 409, 412):
                        continue
                    result.raise_for_status()
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with requests.Session() as session:
        session.headers["Authorization"] = "Bearer " + os.environ["CONTACT_ACCESS_TOKEN"]
        try:
            count = clean(
                session, os.environ["FIREBASE_PROJECT_ID"], datetime.now(timezone.utc), args.apply
            )
        except (requests.RequestException, ValueError, KeyError) as error:
            raise SystemExit(f"Contact retention failed ({type(error).__name__})") from None
        print("Deleted" if args.apply else "Eligible", count)
