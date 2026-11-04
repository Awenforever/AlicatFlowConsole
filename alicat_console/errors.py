"""Shared exception types, kept free of pyserial/Qt imports."""
from __future__ import annotations


class TransportError(Exception):
    """Base transport/communication error."""


class PortBusyError(TransportError):
    """The COM port is held by another program."""


class PortNotFoundError(TransportError):
    """The configured physical port could not be resolved."""


class ReadOnlyViolation(TransportError):
    """A write command was attempted in read-only safety mode."""
