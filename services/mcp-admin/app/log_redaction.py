"""Enmascara credenciales antes de emitir los registros del servicio."""
import logging
import re

_AUTHORIZATION = re.compile(
    r"""(?i)(?<![\w-])(authorization["']?\s*[:=]\s*)(?:"[^"\r\n]*"|'[^'\r\n]*'"""
    r"""|(?:bearer|basic|digest|token)\s+[^\s,}\]\r\n]+|[^\s,}\]\r\n]+)"""
)
_BEARER = re.compile(r"""(?i)(\bbearer[ \t]+)[^\s,;"'{}\[\]()]+""")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")
_API_KEY = re.compile(r"\b(?:sk-ant-|sk_test_|sk_live_|whsec_)[A-Za-z0-9_-]+")
_PASSWORD = re.compile(r"(?i)(\b(?:postgres(?:ql)?|mongodb)(?:[+][\w-]+)?://[^:/@\s]+:)[^@\s]+(@)")


def redact_secrets(message: str) -> str:
    message = _AUTHORIZATION.sub(r"\g<1>***", message)
    message = _BEARER.sub(r"\g<1>***", message)
    message = _JWT.sub("***", message)
    message = _API_KEY.sub("***", message)
    return _PASSWORD.sub(r"\g<1>***\g<2>", message)


class SecretFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        safe_message = redact_secrets(message)
        if safe_message != message:
            if record.name == "uvicorn.access" and isinstance(record.args, tuple):
                # AccessFormatter utiliza sus cinco argumentos además del mensaje.
                record.args = tuple(redact_secrets(arg) if isinstance(arg, str) else arg for arg in record.args)
            else:
                record.msg = safe_message
                record.args = ()
        if record.exc_info:
            record.exc_text = redact_secrets(logging.Formatter().formatException(record.exc_info))
            record.exc_info = None
        elif record.exc_text:
            record.exc_text = redact_secrets(record.exc_text)
        if record.stack_info:
            record.stack_info = redact_secrets(record.stack_info)
        return True


_filter = SecretFilter()


def install_secret_filter() -> None:
    # Los filtros de un logger padre no se aplican al recibir registros propagados.
    # Filtrar en los handlers cubre también uvicorn y bibliotecas de terceros.
    loggers = [logging.getLogger(), *logging.Logger.manager.loggerDict.copy().values()]
    for logger in loggers:
        if isinstance(logger, logging.Logger):
            for handler in logger.handlers:
                handler.addFilter(_filter)
    if logging.lastResort is not None:
        logging.lastResort.addFilter(_filter)
