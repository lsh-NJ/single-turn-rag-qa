import json
import logging

from app.core.logging import JsonFormatter, RequestIdFilter
from app.core.request_context import reset_request_id, set_request_id


def _record(message: str = "hello") -> logging.LogRecord:
    return logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )


def test_json_formatter_includes_structured_fields_and_redacts_sensitive() -> None:
    record = _record()
    record.user_id = 7
    record.document_id = "doc-1"
    record.api_key = "sk-secret"
    record.error_message = "用户正文不应该进日志"

    payload = json.loads(JsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert payload["message"] == "hello"
    assert payload["request_id"] == "-"
    assert payload["user_id"] == 7
    assert payload["document_id"] == "doc-1"
    assert payload["api_key"] == "[REDACTED]"
    assert payload["error_message"] == "[REDACTED]"
    assert "sk-secret" not in json.dumps(payload, ensure_ascii=False)


def test_json_formatter_reads_request_context() -> None:
    token = set_request_id("trace-123")
    try:
        payload = json.loads(JsonFormatter().format(_record()))
    finally:
        reset_request_id(token)

    assert payload["request_id"] == "trace-123"


def test_request_id_filter_sets_default() -> None:
    record = _record()
    assert RequestIdFilter().filter(record) is True
    assert record.request_id == "-"


def test_json_formatter_omits_traceback_by_default(monkeypatch) -> None:
    monkeypatch.delenv("LOG_EXCEPTION_TRACEBACK", raising=False)
    record = _record()
    record.exc_info = (RuntimeError, RuntimeError("boom secret"), None)

    raw = JsonFormatter().format(record)
    payload = json.loads(raw)

    assert payload["exception_type"] == "RuntimeError"
    assert "exception" not in payload
    assert "boom secret" not in raw


def test_json_formatter_can_opt_into_traceback(monkeypatch) -> None:
    monkeypatch.setenv("LOG_EXCEPTION_TRACEBACK", "true")
    record = _record()
    record.exc_info = (RuntimeError, RuntimeError("boom secret"), None)

    payload = json.loads(JsonFormatter().format(record))

    assert payload["exception_type"] == "RuntimeError"
    assert "RuntimeError: boom secret" in payload["exception"]
