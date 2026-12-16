"""Forward only queued live submissions, always to the configured mailbox."""

import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.policy import SMTP
from http.client import HTTPSConnection


def post(path, payload):
    connection = HTTPSConnection("firestore.googleapis.com", timeout=25)
    try:
        connection.request(
            "POST",
            "/v1/" + path,
            json.dumps(payload),
            {
                "Authorization": "Bearer " + os.environ["CONTACT_ACCESS_TOKEN"],
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Firestore HTTP {response.status}")
        return json.loads(response.read())
    finally:
        connection.close()


def notification(doc, sender, inbox):
    fields = doc["fields"]
    reply = fields["email"]["stringValue"]
    msg = EmailMessage(policy=SMTP)
    msg["From"] = sender
    msg["To"] = inbox
    msg["Subject"] = "TipOff | Νέο μήνυμα επικοινωνίας"
    msg["Message-ID"] = f"<{doc['name'].split('/')[-1]}@{inbox.split('@')[-1]}>"
    # Untrusted form input never sets envelope recipients or the subject.
    if re.fullmatch(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", reply):
        msg["Reply-To"] = reply
    msg.set_content(
        f"Όνομα · {fields['name']['stringValue']}\nEmail · {reply}\n"
        f"Θέμα · {fields['topic']['stringValue']}\n"
        f"Υποβολή · {fields['created']['timestampValue']}\n\n" + fields["message"]["stringValue"],
        cte="base64",
    )
    return msg


def forward(project, sender, inbox, password):
    base = f"projects/{project}/databases/(default)/documents"
    query = {
        "from": [{"collectionId": "contact_messages"}],
        "orderBy": [{"field": {"fieldPath": "queuedAt"}, "direction": "ASCENDING"}],
        "limit": 10,
    }
    rows = post(base + ":runQuery", {"structuredQuery": query})
    for row in rows:
        if "document" not in row:
            continue
        doc = row["document"]
        fields = doc["fields"]
        if "queuedAt" not in fields or not re.fullmatch(
            re.escape(base + "/contact_messages/") + r"[A-Za-z0-9_-]+", doc["name"]
        ):
            continue
        # A field mask with no replacement value removes the queue marker.
        write = {
            "update": {"name": doc["name"], "fields": {}},
            "updateMask": {"fieldPaths": ["queuedAt"]},
            "currentDocument": {"updateTime": doc["updateTime"]},
        }
        if fields.keys().isdisjoint({"spamAt", "closedAt", "mailedAt"}):
            message = notification(doc, sender, inbox)
            with smtplib.SMTP_SSL(
                "smtp-gr.securemail.pro", 465, context=ssl.create_default_context(), timeout=25
            ) as smtp:
                smtp.login(sender, password)
                smtp.send_message(message, from_addr=sender, to_addrs=[inbox])
            write["updateTransforms"] = [
                {"fieldPath": "mailedAt", "setToServerValue": "REQUEST_TIME"}
            ]
        post(base + ":commit", {"writes": [write]})


if __name__ == "__main__":
    try:
        mailbox = os.environ["GBL_CONTACT_EMAIL"]
        forward(
            os.environ["FIREBASE_PROJECT_ID"],
            os.getenv("SMTP_SENDER") or mailbox,
            mailbox,
            os.environ["TIPOFF_SMTP_PASSWORD"],
        )
    except Exception as error:
        # SMTP and API diagnostics may contain addresses or raw message data.
        raise SystemExit(f"Contact forwarding failed ({type(error).__name__})") from None
