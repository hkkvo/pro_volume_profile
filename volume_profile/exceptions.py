"""
Custom exceptions for the Volume Profile Engine.

Typed exceptions allow callers to handle specific failure modes
without catching broad Exception types.
"""


class VolumeProfileError(Exception):
    """Base exception for all Volume Profile errors."""

    pass


class InvalidTickSizeError(VolumeProfileError):
    """Raised when tick size is invalid (zero, negative, or cannot be detected)."""

    def __init__(self, tick_size=None, message: str = ""):
        if message:
            super().__init__(message)
        elif tick_size is not None:
            super().__init__(f"Invalid tick size: {tick_size}. Must be positive.")
        else:
            super().__init__("Could not determine tick size from data.")


class InsufficientDataError(VolumeProfileError):
    """Raised when there is not enough data to compute a meaningful profile."""

    def __init__(self, required: int = 0, available: int = 0, message: str = ""):
        if message:
            super().__init__(message)
        else:
            super().__init__(
                f"Insufficient data: need at least {required} points, got {available}."
            )


class SessionBoundaryError(VolumeProfileError):
    """Raised when session boundary configuration is invalid."""

    def __init__(self, message: str = "Invalid session boundary configuration."):
        super().__init__(message)


class SerializationError(VolumeProfileError):
    """Raised when serialization or deserialization fails."""

    def __init__(self, message: str = "Serialization/deserialization failed."):
        super().__init__(message)


class DataFormatError(VolumeProfileError):
    """Raised when input data format is unrecognized or malformed."""

    def __init__(self, message: str = "Unrecognized data format."):
        super().__init__(message)


class PriceBucketError(VolumeProfileError):
    """Raised when a price cannot be mapped to a valid tick bucket."""

    def __init__(self, price=None, tick_size=None, message: str = ""):
        if message:
            super().__init__(message)
        elif price is not None and tick_size is not None:
            super().__init__(
                f"Price {price} is not on a tick boundary (tick_size={tick_size})."
            )
        else:
            super().__init__("Price bucket error.")
