"""
Volume Profile Engine — Production-grade volume profile computation from first principles.
"""

from volume_profile.config import VolumeProfileConfig, InstrumentConfig, TickDataMode

__all__ = [
    "VolumeProfileConfig",
    "InstrumentConfig",
    "TickDataMode",
]

__version__ = "1.0.0"


def __getattr__(name):
    """Lazy import for VolumeProfileEngine to avoid circular imports."""
    if name == "VolumeProfileEngine":
        from volume_profile.orchestrator import VolumeProfileEngine
        return VolumeProfileEngine
    raise AttributeError(f"module 'volume_profile' has no attribute {name}")
