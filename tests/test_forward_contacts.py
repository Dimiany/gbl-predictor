import smtplib
from unittest.mock import patch

import pytest

from scripts.forward_contacts import forward

BASE = "projects/p/databases/(default)/documents"
INBOX = "inbox@example.org"


def contact():
    fields = {
        k: {"stringValue": v}
        for k, v in dict(
            name="—", email="visitor@example.org", topic="Ερώτηση", message="Δοκιμή"
        ).items()
    }
    fields["created"] = fields["queuedAt"] = {"timestampValue": "2026-12-16T00:00:00Z"}
    return {
        "document": {
            "name": BASE + "/contact_messages/abc",
            "updateTime": "revision",
            "fields": fields,
        }
    }


@patch("scripts.forward_contacts.smtplib.SMTP_SSL")
@patch("scripts.forward_contacts.post")
def test_forward_and_acknowledge(post, smtp):
    post.return_value = [contact()]
    forward("p", INBOX, INBOX, "stub")
    call = smtp.return_value.__enter__.return_value.send_message.call_args
    assert call.kwargs["to_addrs"] == [INBOX]
    msg = call.args[0]
    assert msg["Reply-To"] == "visitor@example.org"
    assert "Δοκιμή" in msg.get_content()
    query = post.call_args_list[0].args[1]["structuredQuery"]
    assert query["from"] == [{"collectionId": "contact_messages"}]
    assert query["orderBy"][0]["field"]["fieldPath"] == "queuedAt"
    write = post.call_args.args[1]["writes"][0]
    assert write["updateMask"]["fieldPaths"] == ["queuedAt"]
    assert write["updateTransforms"][0]["fieldPath"] == "mailedAt"
    assert write["currentDocument"]["updateTime"] == "revision"


@patch("scripts.forward_contacts.smtplib.SMTP_SSL")
@patch("scripts.forward_contacts.post")
def test_failure_retains_queue_and_no_header_injection(post, smtp):
    row = contact()
    row["document"]["fields"]["email"]["stringValue"] = "x@example.org\r\nBcc: other@example.org"
    post.return_value = [row]
    send = smtp.return_value.__enter__.return_value.send_message
    send.side_effect = smtplib.SMTPException()
    with pytest.raises(smtplib.SMTPException):
        forward("p", INBOX, INBOX, "stub")
    post.assert_called_once()
    msg = send.call_args.args[0]
    assert "Reply-To" not in msg and "Bcc" not in msg


@patch("scripts.forward_contacts.smtplib.SMTP_SSL")
@patch("scripts.forward_contacts.post")
def test_skip_preview_old_and_closed(post, smtp):
    preview, old = contact(), contact()
    preview["document"]["name"] = BASE + "/test_contact_messages/abc"
    old["document"]["fields"].pop("queuedAt")
    rows = [preview, old, {}]
    for key in ["spamAt", "closedAt", "mailedAt"]:
        row = contact()
        row["document"]["fields"][key] = {}
        rows.append(row)
    post.return_value = rows
    forward("p", INBOX, INBOX, "stub")
    smtp.assert_not_called()
    assert post.call_count == 4
