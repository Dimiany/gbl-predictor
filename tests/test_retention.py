from unittest.mock import Mock

import pandas as pd

from scripts.contact_retention import clean, expired

NOW = pd.Timestamp("2026-12-16T12:00Z")
CREATED = {"created": {"timestampValue": "2026-01-01T00:00Z"}}
CLOSED = {"closedAt": {"timestampValue": "2026-06-16T12:00Z"}}
SPAM = {"spamAt": {"timestampValue": "2026-11-16T12:00Z"}}


def test_only_explicit_classification_expires():
    assert not expired(CREATED, NOW)
    assert not expired(CREATED | CLOSED | SPAM, NOW)
    for marker in (CLOSED, SPAM):
        assert expired(CREATED | marker, NOW)
        assert not expired(CREATED | marker, NOW - pd.Timedelta(seconds=1))
        assert not expired(marker, NOW)


def test_cleanup_mask_dry_run_and_reopening():
    session = Mock()
    doc = {
        "fields": CREATED | CLOSED,
        "name": "projects/p/databases/(default)/documents/contact_messages/abc",
        "updateTime": "revision",
    }
    session.post.return_value.json.side_effect = [[{"document": doc}], [], [], []] * 2
    assert clean(session, "p", NOW) == 1
    session.delete.assert_not_called()
    session.delete.return_value.status_code = 412
    assert clean(session, "p", NOW, apply=True) == 0
    session.delete.assert_called_once()
    assert session.delete.call_args.kwargs["params"] == {"currentDocument.updateTime": "revision"}
    for call in session.post.call_args_list:
        query = call.kwargs["json"]["structuredQuery"]
        assert {k["fieldPath"] for k in query["select"]["fields"]} == {
            "created",
            "closedAt",
            "spamAt",
        }
