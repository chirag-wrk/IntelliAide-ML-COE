"""Tests for COE entity_key parsing."""

from intelliaide.coe.step7_combine.entity_keys import (
    is_pod_entity_key,
    parse_entity_key,
    pod_name_from_entity_key,
)


def test_parse_legacy_pod_key():
    parsed = parse_entity_key("Pod/web-7666b9ddd7-abcde")
    assert parsed is not None
    assert parsed.kind == "Pod"
    assert parsed.name == "web-7666b9ddd7-abcde"
    assert is_pod_entity_key("Pod/web-7666b9ddd7-abcde")


def test_parse_namespace_kind_uid_key():
    ek = "demo/Pod/web-7666b9ddd7-abcde#uid=abc-123"
    parsed = parse_entity_key(ek)
    assert parsed is not None
    assert parsed.namespace == "demo"
    assert parsed.kind == "Pod"
    assert parsed.name == "web-7666b9ddd7-abcde"
    assert parsed.uid == "abc-123"
    assert is_pod_entity_key(ek)
    assert pod_name_from_entity_key(ek) == "web-7666b9ddd7-abcde"


def test_parse_with_cluster_prefix():
    ek = "prod|demo/Pod/web-7666b9ddd7-abcde#uid=old"
    parsed = parse_entity_key(ek)
    assert parsed is not None
    assert parsed.cluster_id == "prod"
    assert parsed.namespace == "demo"
    assert is_pod_entity_key(ek)
