from datetime import timedelta

import pytest

from app.config import AISettings
from app.detection.contracts import Detection
from app.detection.policy import ViolationPolicy
from app.detection.zone import Zone

INSIDE = Detection("person", 0.9, 40, 20, 60, 60)
BOX_OVERLAPS = Detection("person", 0.9, 30, 30, 70, 95)
LOW_CONFIDENCE = Detection("person", 0.59, 40, 20, 60, 60)


@pytest.fixture
def policy(clock):
    return ViolationPolicy(AISettings(), clock=clock)


def observe(policy, *detections):
    inside = policy.people_in_zone(detections, Zone(), 100, 100)
    return policy.observe(inside)


def test_in_zone_person_can_generate_event(policy):
    for _ in range(2):
        observe(policy, INSIDE)
    assert observe(policy, INSIDE).zone_violated


def test_box_overlap_without_foot_inside_never_generates_event(policy):
    for _ in range(4):
        assert observe(policy, BOX_OVERLAPS) is None


@pytest.mark.parametrize("class_name", ["cat", "dog"])
def test_animals_do_not_generate_event(policy, class_name):
    animal = Detection(class_name, 0.95, 40, 20, 60, 60)
    for _ in range(4):
        assert observe(policy, animal) is None


def test_low_confidence_person_never_generates_event(policy):
    for _ in range(4):
        assert observe(policy, LOW_CONFIDENCE) is None


def test_first_two_frames_do_not_create_event(policy):
    assert observe(policy, INSIDE) is None
    assert observe(policy, INSIDE) is None


def test_third_frame_creates_event_with_utc_timestamp(policy):
    observe(policy, INSIDE)
    observe(policy, INSIDE)
    event = observe(policy, INSIDE)
    assert event.event_type == "zone_violation"
    assert event.timestamp.utcoffset() == timedelta(0)
    assert event.person_count == 1
    assert event.confidence == 0.9


@pytest.mark.parametrize("interruption", [(), (BOX_OVERLAPS,)])
def test_absent_or_exiting_person_resets_streak(policy, interruption):
    observe(policy, INSIDE)
    observe(policy, INSIDE)
    assert observe(policy, *interruption) is None
    assert observe(policy, INSIDE) is None
    assert observe(policy, INSIDE) is None
    assert observe(policy, INSIDE) is not None


def test_cooldown_blocks_second_event(policy, clock):
    for _ in range(3):
        observe(policy, INSIDE)
    clock.advance(29)
    for _ in range(4):
        assert observe(policy, INSIDE) is None


def test_cooldown_requires_three_fresh_frames_and_new_id(policy, clock):
    observe(policy, INSIDE)
    observe(policy, INSIDE)
    first = observe(policy, INSIDE)
    clock.advance(29)
    assert observe(policy, INSIDE) is None
    assert observe(policy, INSIDE) is None
    clock.advance(1)
    assert observe(policy, INSIDE) is None
    assert observe(policy, INSIDE) is None
    second = observe(policy, INSIDE)
    assert second is not None and second.event_id != first.event_id


def test_event_counts_people_inside_and_uses_peak_confidence(policy):
    second = Detection("person", 0.96, 30, 22, 50, 60)
    for _ in range(3):
        event = observe(policy, INSIDE, second, BOX_OVERLAPS, LOW_CONFIDENCE)
    assert event.person_count == 2
    assert event.confidence == 0.96
