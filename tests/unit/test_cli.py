import pytest

from tech_trends.cli import main


def test_no_options_shows_help(capsys: pytest.CaptureFixture[str]) -> None:
    main([])

    assert "usage: tech-trends" in capsys.readouterr().out


def test_unknown_option_is_an_error() -> None:
    with pytest.raises(SystemExit) as error:
        main(["--unknown"])

    assert error.value.code == 2
