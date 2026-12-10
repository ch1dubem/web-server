import pytest

from webserver import greeting, load_application


def test_loader_finds_named_object():
    assert load_application("webserver:greeting") is greeting


@pytest.mark.parametrize("spec", ["missing-name", "webserver:__name__", ":app"])
def test_loader_rejects_invalid_spec(spec):
    with pytest.raises(ValueError):
        load_application(spec)
