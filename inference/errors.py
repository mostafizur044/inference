class InferenceConfigError(RuntimeError):
    """Raised when backend selection or backend dependencies are invalid."""


class InferenceQueueFullError(RuntimeError):
    """Raised when the request queue is full and cannot accept more work."""


class InferenceTimeoutError(RuntimeError):
    """Raised when a queued inference request exceeds its allowed time budget."""

