from datetime import time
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


@pytest.mark.parametrize("page", ["Laboratorio", "Ejecuciones", "Ejecución", "Comparar"])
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


def test_should_run_the_lab_on_a_stored_day_and_show_the_chart(reports: Path) -> None:
    app = _app("Laboratorio")

    assert any("13/390" in o or "/390" in o for o in app.selectbox[0].options)
    app.button(key="lab-run").click().run()

    assert not app.exception, app.exception
    assert len(app.get("plotly_chart")) == 1
    assert any("no es point-in-time" in w.value or "point-in-time" in w.value for w in app.warning)


def test_should_refuse_invalid_parameters_in_the_lab(reports: Path) -> None:
    app = _app("Laboratorio")
    app.time_input(key="lab-entry-start").set_value(time(15, 0)).run()
    app.time_input(key="lab-entry-end").set_value(time(10, 0)).run()
    app.button(key="lab-run").click().run()

    assert any("entry_window" in e.value for e in app.error)
    assert len(app.get("plotly_chart")) == 0


def test_should_compare_two_lab_runs_and_save_one(reports: Path) -> None:
    app = _app("Laboratorio")
    app.button(key="lab-run").click().run()
    app.number_input(key="lab-stop-offset").set_value(0.05).run()
    app.button(key="lab-run").click().run()

    assert not app.exception, app.exception
    changed = " ".join(m.value for m in app.markdown)
    assert "stop_offset" in changed
    app.button(key="lab-save").click().run()
    assert any((reports / "lab").iterdir())


def test_should_run_the_lab_with_premarket_and_an_early_window(reports: Path) -> None:
    app = _app("Laboratorio")
    app.checkbox(key="lab-premarket").check().run()
    app.time_input(key="lab-entry-start").set_value(time(7, 0)).run()
    app.button(key="lab-run").click().run()

    assert not app.exception, app.exception
    assert not app.error
    assert len(app.get("plotly_chart")) == 1
