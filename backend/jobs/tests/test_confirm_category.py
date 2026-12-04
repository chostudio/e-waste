"""A live "gaming controller" settles the game controller template (teardown requirement 9.5)."""

import pytest
from django.conf import settings

from agents.tools.template_match import load_templates, match_template

TEMPLATES = load_templates(settings.DATA_ROOT / "templates" / "categories")


@pytest.mark.parametrize(
    "category", ["gaming controller", "Wireless Gaming Controller", "gaming gamepad", "game controller"]
)
def test_a_gaming_controller_settles_the_game_controller_template__teardown_9_5(category):
    assert match_template(category, TEMPLATES).template_category == "game_controller"


def test_a_gaming_mouse_still_matches_the_mouse_template__teardown_9_5():
    assert match_template("wireless gaming mouse", TEMPLATES).template_category == "wireless_mouse"
