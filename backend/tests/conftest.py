import pytest


@pytest.fixture
def anyio_backend():
    """Run tests marked @pytest.mark.anyio with asyncio, Python's built-in async engine."""
    return "asyncio"
