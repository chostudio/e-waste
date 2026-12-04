"""traceability.py: ids, ranges inside one requirement, and "Validates:" count as references."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from traceability import references  # noqa: E402


def test_plain_ids_and_the_validates_prefix() -> None:
    assert references("_Requirements: 1.1, 3.2_") == {"1.1", "3.2"}
    assert references("_Validates: 2.4_") == {"2.4"}
    assert references("Validates: Requirements 1.2") == {"1.2"}


def test_a_range_covers_every_criterion_between_its_ends() -> None:
    assert references("_Requirements: 2.1 to 2.4, 3.7_") == {"2.1", "2.2", "2.3", "2.4", "3.7"}


def test_a_range_across_requirements_is_not_expanded() -> None:
    assert references("_Requirements: 1.1 to 2.3_") == set()


def test_text_after_the_ids_is_ignored() -> None:
    assert references("Requirements 4.1 to 4.3 are measured with 9 clips") == {"4.1", "4.2", "4.3"}
