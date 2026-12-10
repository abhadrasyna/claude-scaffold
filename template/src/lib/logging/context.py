"""FCID (flow-correlation-id) ``contextvars`` propagation and an auto-injecting log filter.

``bind_fcid`` stores one id for the current run. ``FcidLogFilter`` copies that id into every log record,
so the format string of ``setup_logging()`` can print ``%(fcid)s``. ``contextvars`` carry the id across
``asyncio`` tasks. A ``ThreadPoolExecutor`` does not copy the context by itself: submit work with
``contextvars.copy_context().run`` when a worker thread must log the same id.
"""

from __future__ import annotations

import contextvars
import logging

_fcid_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("fcid", default=None)


def bind_fcid(fcid: str) -> None:
    """Binds ``fcid`` for the current ``contextvars`` context.

    Call once per run at an entry point; never re-bind from inside an adapter or a downstream helper.
    """
    _fcid_var.set(fcid)


def current_fcid() -> str | None:
    """Returns the FCID bound in the current ``contextvars`` context, or ``None`` if none has been bound."""
    return _fcid_var.get()


class FcidLogFilter(logging.Filter):
    """Injects ``record.fcid`` from ``current_fcid()`` into every log record passing through it.

    Attach it to the **handlers**, not to the root logger: the standard library does not consult a filter
    of a parent logger for a record that starts on a child logger. ``setup_logging()`` already does this.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        record.fcid = current_fcid() or "no-fcid"
        return True
