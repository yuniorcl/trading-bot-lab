from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from .builders import write_run

APP = str(Path(__file__).resolve().parents[3] / "src/trading_bot_lab/dashboard/app.py")


@pytest.fixture
def reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    write_run(tmp_path, "good")
    write_run(tmp_path, "other")
    broken = tmp_path / "reports" / "backtests" / "broken"
    broken.mkdir()
    monkeypatch.setenv("LAB_REPORTS", str(tmp_path / "reports"))
    monkeypatch.setenv("LAB_STORE", str(tmp_path / "store"))
    return tmp_path / "reports"


def _app(page: str) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception, app.exception
    return app


@pytest.mark.parametrize("page", ["Ejecuciones", "Ejecución", "Comparar"])
def test_should_start_every_page_with_the_simulation_banner(reports: Path, page: str) -> None:
    app = _app(page)

    assert app.warning[0].value.startswith("SIMULACIÓN")


def test_should_list_runs_with_incomplete_ones_marked(reports: Path) -> None:
    app = _app("Ejecuciones")

    table = app.dataframe[0].value
    assert set(table["run"]) == {"good", "other", "broken"}
    broken = table[table["run"] == "broken"].iloc[0]
    assert broken["estado"] == "INCOMPLETE"
    assert "manifest.json missing" in broken["motivo"]


def test_should_show_a_run_with_its_chart_and_equity(reports: Path) -> None:
    app = _app("Ejecución")

    assert any("lower_high_short" in m.value for m in app.markdown)
    assert len(app.get("plotly_chart")) == 2  # price chart of CSBR 2026-12-18 and equity


def test_should_compare_runs_and_list_manifest_differences(reports: Path) -> None:
    app = _app("Comparar")
    app.multiselect[0].set_value(["backtests/good", "backtests/other"]).run()

    assert not app.exception
    differences = " ".join(m.value for m in app.markdown)
    assert "Diferencias en el manifiesto:** run_id" in differences  # same data, same config
