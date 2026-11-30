class WorkspaceError(Exception):
    """Base exception for workspace persistence errors."""


class RunNotFoundError(WorkspaceError):
    """Raised when a requested run does not exist in the workspace."""


class RunStateError(WorkspaceError):
    """Raised when an operation is not valid for the run's current state."""


class ConfigMismatchError(WorkspaceError):
    """Raised when a run is resumed with a different configuration."""
