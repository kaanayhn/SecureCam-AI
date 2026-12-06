from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.camera.source import jpeg_size

pytestmark = pytest.mark.anyio


async def test_events_pagination_filters_and_timezone(signed_web, new_violation):
    app, client, _ = signed_web
    archive = app.state.panel.repository
    early = new_violation(datetime(2026, 12, 6, 20, 30, tzinfo=UTC))
    late = new_violation(datetime(2026, 12, 6, 21, 30, tzinfo=UTC))
    other = replace(new_violation(datetime(2026, 12, 7, 2, tzinfo=UTC)), event_type="diagnostic")
    for item in (early, late, other):
        archive.reserve(item, "AI_ACTIVE")
    paged = (await client.get("/api/events", params={"limit": 1, "offset": 1})).json()
    assert paged["has_more"] and paged["items"][0]["id"] == str(late.event_id)
    filtered = (await client.get("/api/events", params={
        "start": "2026-12-07", "end": "2026-12-07", "type": "zone_violation",
    })).json()["items"]
    assert len(filtered) == 1 and filtered[0]["id"] == str(late.event_id)
    assert filtered[0]["created_at"] == "2026-12-07T00:30:00+03:00"
    assert (await client.get("/api/events", params={"limit": 500})).status_code == 422
    assert (await client.get("/api/events", params={"start": "2026-12-07", "end": "2026-12-06"})).status_code == 422


async def test_event_photo_private_validated_and_missing(signed_web, new_violation, test_jpeg):
    app, client, _ = signed_web
    panel = app.state.panel
    event = new_violation()
    panel.repository.reserve(event, "AI_ACTIVE")
    address = f"/api/events/{event.event_id}/image"
    assert (await client.get(address)).status_code == 404
    relative = panel.photos.save(event.event_id, test_jpeg)
    panel.repository.update(event.event_id, image_path=relative)
    image = await client.get(address)
    assert image.status_code == 200 and image.headers["cache-control"] == "no-store"
    assert jpeg_size(image.content) == (640, 480)
    assert (await client.get("/static/" + relative)).status_code == 404
    client.cookies.clear()
    assert (await client.get(address)).status_code == 401
    assert (await client.get("/api/events")).status_code == 401


async def test_event_photo_rejects_untrusted_paths(signed_web, new_violation, test_jpeg):
    app, client, _ = signed_web
    panel = app.state.panel
    event = new_violation()
    panel.repository.reserve(event, "AI_ACTIVE")
    panel.repository.update(event.event_id, image_path="../external.jpg")
    outside = panel.photos.root.parent / "external.jpg"
    outside.write_bytes(test_jpeg)
    address = f"/api/events/{event.event_id}/image"
    assert (await client.get(address)).status_code == 404
    assert (await client.get("/api/events/not-a-uuid/image")).status_code == 422
    assert (await client.get("/api/events/%2e%2e%2fexternal.jpg/image")).status_code != 200


async def test_snapshot_symlink_target_is_not_exposed(signed_web, new_violation, test_jpeg):
    app, client, _ = signed_web
    panel = app.state.panel
    event = new_violation()
    panel.repository.reserve(event, "AI_ACTIVE")
    relative = panel.photos.relative_path(event.event_id)
    panel.repository.update(event.event_id, image_path=relative)
    panel.photos.root.mkdir(exist_ok=True)
    target = panel.photos.root.parent / f"{uuid4()}.jpg"
    target.write_bytes(test_jpeg)
    try:
        (panel.photos.root / f"{event.event_id}.jpg").symlink_to(target)
    except OSError:
        pytest.skip("Sembolik bağlantı izni yok")
    assert (await client.get(f"/api/events/{event.event_id}/image")).status_code == 404
