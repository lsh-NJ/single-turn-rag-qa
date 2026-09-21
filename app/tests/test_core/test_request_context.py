from app.core.request_context import (
    get_request_id,
    normalize_request_id,
    reset_request_id,
    set_request_id,
)


def test_normalize_request_id_preserves_safe_value() -> None:
    assert normalize_request_id("trace-123_abc.def") == "trace-123_abc.def"


def test_normalize_request_id_rejects_unsafe_or_too_long_values() -> None:
    for raw_value in ("", "bad id", "bad/id", "a" * 65, "中文"):
        normalized = normalize_request_id(raw_value)
        assert normalized != raw_value
        assert len(normalized) == 32


def test_request_id_context_var_is_scoped() -> None:
    assert get_request_id() is None

    token = set_request_id("trace-1")
    assert get_request_id() == "trace-1"

    reset_request_id(token)
    assert get_request_id() is None
