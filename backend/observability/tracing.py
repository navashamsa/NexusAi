"""Dependency-free trace context propagation for request handling."""

from contextvars import ContextVar
from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    request_id: str


_current_trace: ContextVar[TraceContext | None] = ContextVar(
    "nexus_trace_context", default=None
)


def start_trace(trace_id: str | None, request_id: str) -> TraceContext:
    context = TraceContext(trace_id=trace_id or uuid4().hex, request_id=request_id)
    _current_trace.set(context)
    return context


def current_trace() -> TraceContext | None:
    return _current_trace.get()


def clear_trace() -> None:
    _current_trace.set(None)
