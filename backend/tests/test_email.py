"""Email routing and parsing checks (no network)."""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import email_accounts as ea  # noqa: E402


def test_graph_message_parsing():
    row = ea.graph_to_row({
        "id": "AAMk1", "subject": "Interview", "isRead": False, "bodyPreview": "Hi Vamsee,\nAre you free",
        "receivedDateTime": "2026-11-09T08:30:00Z", "from": {"emailAddress": {"name": "Acme HR", "address": "hr@acme.com"}},
    })
    assert row["id"] == "outlook:AAMk1" and row["unread"] is True
    assert row["from"] == "Acme HR <hr@acme.com>" and "\n" not in row["preview"]
    assert row["date"].tzinfo is not None


def test_nothing_connected_explains_how(monkeypatch):
    monkeypatch.setattr(ea, "gmail_connected", lambda: False)
    monkeypatch.setattr(ea, "outlook_status", lambda: {"connected": False})
    out = asyncio.run(ea.search("", False, 7, 10))
    assert "No inbox is connected" in out and "Connect Outlook" in out


def test_read_rejects_unknown_ids():
    with pytest.raises(ValueError):
        asyncio.run(ea.read("123"))


def test_html_to_text():
    assert ea.html_to_text("<style>x{}</style><p>Hi&nbsp;there</p><br>A &amp; B") == "Hi there\n\nA & B"
