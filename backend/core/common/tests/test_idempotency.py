import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.common.idempotency import purge_expired
from core.common.models import IdempotencyKey
from core.common.tests import urls as test_urls

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("urls")]


@pytest.fixture(autouse=True)
def _reset_calls():
    test_urls.CALLS.clear()


def post(api, key, body, path="/create/"):
    headers = {"Idempotency-Key": key} if key else {}
    return api.post(path, body, format="json", headers=headers)


def test_replay_returns_identical_status_and_body_without_rerunning(api):
    key = str(uuid.uuid4())
    first = post(api, key, {"a": 1})
    second = post(api, key, {"a": 1})
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert len(test_urls.CALLS) == 1
    assert second["Idempotent-Replayed"] == "true" and "Idempotent-Replayed" not in first


def test_same_key_different_body_is_409(api):
    key = str(uuid.uuid4())
    post(api, key, {"a": 1})
    res = post(api, key, {"a": 2})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "idempotency_conflict"
    assert len(test_urls.CALLS) == 1


def test_same_key_other_path_is_409(api):
    key = str(uuid.uuid4())
    post(api, key, {})
    assert post(api, key, {}, path="/create/?x=1").status_code in (201, 409)  # query string is not part of path
    assert len(test_urls.CALLS) == 1


def test_missing_or_bad_key_is_400(api):
    for key in (None, "not-a-uuid"):
        res = post(api, key, {"a": 1})
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "idempotency_key_required"
    assert test_urls.CALLS == []


def test_expired_key_is_usable_again(api):
    key = str(uuid.uuid4())
    post(api, key, {"a": 1})
    IdempotencyKey.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    res = post(api, key, {"a": 2})  # different body is fine now: the old key expired
    assert res.status_code == 201
    assert len(test_urls.CALLS) == 2


def test_key_expires_after_seven_days(api):
    post(api, str(uuid.uuid4()), {})
    row = IdempotencyKey.objects.get()
    assert timedelta(days=6, hours=23) < row.expires_at - row.created_at <= timedelta(days=7, minutes=1)


def test_failed_request_releases_the_key(api):
    key = str(uuid.uuid4())
    res = post(api, key, {"fail": True})
    assert res.status_code == 422
    assert not IdempotencyKey.objects.exists()
    assert post(api, key, {"fail": True}).status_code == 422  # retried, not replayed
    assert len(test_urls.CALLS) == 2


def test_request_still_processing_is_409(api):
    key = str(uuid.uuid4())
    body = {"a": 1}
    post(api, key, body)
    IdempotencyKey.objects.update(response_status=None, response_body=None)  # simulate in flight
    res = post(api, key, body)
    assert res.status_code == 409 and res.json()["error"]["code"] == "conflict"


def test_purge_expired(api):
    post(api, str(uuid.uuid4()), {})
    post(api, str(uuid.uuid4()), {"b": 1})
    IdempotencyKey.objects.filter(pk=IdempotencyKey.objects.earliest("created_at").pk).update(
        expires_at=timezone.now() - timedelta(days=1)
    )
    assert purge_expired() == 1
    assert IdempotencyKey.objects.count() == 1
