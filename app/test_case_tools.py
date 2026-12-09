import json

import pytest

from app.models.marketplace import Booking
from app.services import document_review, gemini
from app.tests import (API, BUSINESS_PHONE, CLIENT, as_user, ask, django_db_setup,
                       _accepted_booking, _docx, upload)

pytestmark = pytest.mark.django_db


def test_follow_up_stays_in_case(as_user, settings, monkeypatch):
    settings.GEMINI_API_KEY = "testing"
    requests = []

    def generate(instruction, payload, schema):
        requests.append(payload)
        return {"scope": "off_topic" if "плов" in payload["question"] else "legal",
                "language": "ru", "passages": []}

    monkeypatch.setattr(gemini, "generate_json", generate)
    api = as_user(CLIENT)
    first = ask(api, "Мне не платят зарплату, телефон +998901234567")
    follow = ask(api, "А если договор устный?", conversation_id=first["conversation_id"])
    assert follow["triage"]["area"] == "labor"
    assert len(requests[-1]["previous_questions"]) == 1 and "зарплату" in requests[-1]["previous_questions"][0]
    assert "+998901234567" not in json.dumps(requests[-1], ensure_ascii=False)
    assert ask(api, "Как приготовить плов?", conversation_id=first["conversation_id"])["refused"]
    ask(as_user(BUSINESS_PHONE), "Что делать при увольнении?", conversation_id=first["conversation_id"])
    assert requests[-1]["previous_questions"] == []


def test_booking_meet(as_user):
    client, lawyer, bid = _accepted_booking(as_user)
    Booking.objects.filter(id=bid).update(mode="video")
    url = f"{API}/bookings/{bid}/meet/"
    link = "https://meet.google.com/abc-defg-hij"
    assert client.post(url, {"url": link}, format="json").status_code == 403
    assert lawyer.post(url, {"url": link + ".elsewhere"}, format="json").status_code == 400
    assert lawyer.post(url, {"url": link}, format="json").status_code == 200
    assert client.get(f"{API}/bookings/{bid}/").json()["meeting_url"] == link
    Booking.objects.filter(id=bid).update(status="cancelled")
    assert lawyer.post(url, {"url": link}, format="json").status_code == 409
    assert client.get(f"{API}/bookings/{bid}/").json()["meeting_url"] == ""


def test_contract_review_through_documents(as_user, settings, monkeypatch):
    settings.GEMINI_API_KEY = "testing"
    client = as_user(BUSINESS_PHONE)
    clause = "Продавец вправе увеличить цену без согласия покупателя."
    doc = upload(client, "contract.docx", _docx(["Договор поставки", "1. " + clause, "Телефон +998901234567"])).json()
    endpoint = f"{API}/documents/{doc['id']}/analyze/"
    calls = []

    def generate(instruction, payload, schema):
        calls.append(payload)
        row = {"quote": clause, "beneficiary": "Продавец", "burdened": "Покупатель",
               "effect": "Продавец выбирает новую цену.", "risk": "Рост расходов покупателя.",
               "clarify": "Как согласуется новая цена?"}
        return {"scope": "legal", "items": [row, dict(row, quote="Такого условия в договоре нет.")]}

    monkeypatch.setattr(gemini, "generate_json", generate)
    assert client.post(endpoint, {}, format="json").status_code == 201 and not calls
    ans = client.post(endpoint, {"gemini": True, "language": "ru"}, format="json").json()
    result = ans["summary"]["gemini"]
    assert len(calls) == 1 and "+998901234567" not in calls[0]["document"]
    assert result["status"] == "done" and result["omitted"] == 1 and len(result["items"]) == 1
    item = result["items"][0]
    assert item["quote"] == clause and item["beneficiary"] == "Продавец" and item["burdened"] == "Покупатель"
    assert client.get(f"{API}/documents/{doc['id']}/analysis/").json()["summary"]["gemini"] == result


def test_review_fails_closed(settings, monkeypatch):
    settings.GEMINI_API_KEY = ""
    assert document_review.review("text", [], "ru")["status"] == "disabled"
    settings.GEMINI_API_KEY = "testing"
    monkeypatch.setattr(gemini, "generate_json", lambda *args: {"scope": "off_topic", "items": []})
    assert document_review.review("Рецепт", [], "ru") == {"status": "off_topic"}
    monkeypatch.setattr(gemini, "generate_json", lambda *args: {})
    assert document_review.review("Договор", [], "ru") == {"status": "unavailable"}
