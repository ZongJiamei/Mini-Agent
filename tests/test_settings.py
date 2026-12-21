import pytest

from app.core.settings import Settings


def test_modes(monkeypatch):
    for key in ("MODEL_NAME", "MODEL_BASE_URL", "MODEL_API_KEY", "MAX_STEPS"):
        monkeypatch.delenv(key, raising=False)
    assert Settings.load("demo").max_steps == 6
    monkeypatch.setenv("MODEL_API_KEY", "TEST_ONLY_MARKER")
    with pytest.raises(ValueError, match="MODEL_NAME") as exc:
        Settings.load("live")
    assert "TEST_ONLY_MARKER" not in str(exc.value)


@pytest.mark.parametrize("value", ["0", "-2", "a", "51"])
def test_invalid_limit(monkeypatch, value):
    monkeypatch.setenv("MAX_STEPS", value)
    with pytest.raises(ValueError, match="MAX_STEPS"):
        Settings.load("demo")


def test_project_config_isolated(tmp_path, monkeypatch):
    for key in ("MODEL_NAME", "MODEL_BASE_URL", "MODEL_API_KEY", "MAX_STEPS"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env.local"
    path.write_text(
        "# local\nMODEL_NAME=test\nMODEL_BASE_URL=https://example.invalid\n"
        "MODEL_API_KEY=TEST_ONLY_MARKER\nMAX_STEPS=5\n",
        encoding="utf-8",
    )
    settings = Settings.load("live", local_path=path)
    assert settings.name == "test" and settings.max_steps == 5
    assert settings.key == "TEST_ONLY_MARKER" and settings.key not in repr(settings)
    assert not Settings.load("demo", local_path=path).key
    monkeypatch.setenv("MODEL_BASE_URL", "https://other.invalid")
    with pytest.raises(ValueError, match="MODEL_API_KEY"):
        Settings.load("live", local_path=path)
    monkeypatch.setenv("MODEL_API_KEY", "from-process")
    monkeypatch.setenv("MODEL_NAME", "other")
    assert Settings.load("live", local_path=path).key == "from-process"


def test_bad_local_file(tmp_path, monkeypatch):
    for key in ("MODEL_NAME", "MODEL_BASE_URL", "MODEL_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env.local"
    path.write_text("MODEL_API_KEY=TEST_ONLY_MARKER\nMODEL_API_KEY=duplicate")
    assert Settings.load("demo", local_path=path).key == ""
    with pytest.raises(ValueError) as exc:
        Settings.load("live", local_path=path)
    assert "TEST_ONLY_MARKER" not in str(exc.value)
