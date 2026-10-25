"""Independent GridCraft adapter; native startup is explicit."""

from .native import NativeSession, SessionConfig

__version__ = "0.1.0.dev0"
__all__ = ["GridCraftMcpServer", "NativeSession", "SessionConfig"]


def __getattr__(name):
    if name == "GridCraftMcpServer":
        from .server import GridCraftMcpServer

        return GridCraftMcpServer
    raise AttributeError(name)
