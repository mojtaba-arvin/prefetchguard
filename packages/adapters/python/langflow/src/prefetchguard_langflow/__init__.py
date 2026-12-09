"""Optional PrefetchGuard integration primitives for Langflow hosts.

Importing this package does not import Langflow. The server-side component is
loaded explicitly by Langflow from the trusted component directory.
"""

from .guard import guarded_invoke, guarded_retrieve

__all__ = ["guarded_invoke", "guarded_retrieve"]
