import pytest

from agents.llm.tests.helpers import blocked_network


@pytest.fixture(autouse=True, scope="module")
def no_network():
    """No test here may reach the network (.kiro/steering/testing.md)."""
    with blocked_network():
        yield
