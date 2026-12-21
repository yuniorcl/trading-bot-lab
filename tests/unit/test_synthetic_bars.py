import pytest

from tests.fixtures.bars import SYNTHETIC_FEED, synthetic_bar


def test_should_build_valid_bar_labelled_synthetic_when_using_defaults() -> None:
    bar = synthetic_bar()

    assert bar.feed == SYNTHETIC_FEED == "SYNTHETIC"
    assert bar.is_available_at(bar.close_at)


def test_should_not_allow_feed_override_when_building_synthetic_bar() -> None:
    with pytest.raises(TypeError):
        synthetic_bar(feed="REAL_FEED")  # type: ignore[call-arg]
