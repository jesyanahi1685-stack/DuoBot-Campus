import io
import logging

import pytest
from uvicorn.logging import AccessFormatter

from app.log_redaction import SecretFilter, install_secret_filter


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Authorization: opaque-test-value", "Authorization: ***"),
        ("{'Authorization': 'Basic opaque-test-value'}", "{'Authorization': ***}"),
        ("header Bearer opaque-test-value", "header Bearer ***"),
        ("token eyJheader.test-payload.test-signature", "token ***"),
        ("api sk-ant-example-local", "api ***"),
        ("api sk_test_example_local", "api ***"),
        ("api sk_live_example_local", "api ***"),
        ("api whsec_example_local", "api ***"),
        ("db postgresql://user:private%40pwd@host/db", "db postgresql://user:***@host/db"),
        ("db postgresql+psycopg://user:private%40pwd@host/db", "db postgresql+psycopg://user:***@host/db"),
        ("db mongodb+srv://user:private%40pwd@host/db", "db mongodb+srv://user:***@host/db"),
        ("Mensaje normal del servicio", "Mensaje normal del servicio"),
    ],
)
def test_filter_preserves_safe_text_and_removes_secrets(message, expected):
    record = logging.LogRecord("test", logging.INFO, "", 1, "%s", (message,), None)
    assert SecretFilter().filter(record)
    assert record.getMessage() == expected


def test_handler_redacts_formatted_exception():
    logger = logging.getLogger("duobot.test.redaction")
    output = io.StringIO()
    handler = logging.StreamHandler(output)
    logger.addHandler(handler)
    try:
        install_secret_filter()
        try:
            raise RuntimeError("Authorization: Bearer dummy-exception-token")
        except RuntimeError:
            logger.exception("request failed: %s", "whsec_dummy_message")
    finally:
        logger.removeHandler(handler)
    assert "request failed: ***" in output.getvalue()
    assert "RuntimeError: Authorization: ***" in output.getvalue()
    assert "dummy" not in output.getvalue()


def test_filter_preserves_uvicorn_access_format():
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1", "GET", "/?redirect=sk_test_synthetic", "1.1", 200),
        None,
    )
    assert SecretFilter().filter(record)
    formatted = AccessFormatter("%(client_addr)s - %(request_line)s %(status_code)s").format(record)
    assert formatted == "127.0.0.1 - GET /?redirect=*** HTTP/1.1 200 OK"
