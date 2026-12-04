"""Tests for BrowserPOM's import-time Robot variable settings."""

# ruff: noqa: S101

from collections.abc import Iterator
from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
from Browser import Browser
from Browser.base import LibraryComponent
from Browser.utils import AutoClosingLevel, PlaywrightLogTypes
from BrowserPOM import BrowserPOM
from BrowserPOM.internal.rf_variables import _resolve_rf_browser_args
from robot.api.deco import keyword
from robot.libraries.BuiltIn import BuiltIn, RobotNotRunningError


class ExamplePlugin(LibraryComponent):
    """Plugin used to verify Browser's runtime registration."""

    @keyword
    def example_plugin_keyword(self) -> str:
        """Return a value identifying this plugin."""
        return "plugin loaded"


@pytest.fixture
def browser_init() -> Iterator[Mock]:
    """Avoid starting Playwright while retaining Browser's argument signature."""
    annotations = Browser.__init__.__annotations__
    with patch.object(Browser, "__init__", autospec=True, return_value=None) as init:
        init.__annotations__ = annotations
        yield init


@pytest.mark.parametrize(
    ("argument", "value", "expected"),
    [
        ("auto_closing_level", "suite", AutoClosingLevel.SUITE),
        ("auto_closing_level", AutoClosingLevel.MANUAL, AutoClosingLevel.MANUAL),
        ("auto_delete_passed_tracing", "True", True),
        ("auto_delete_passed_tracing", "False", False),
        ("auto_delete_passed_tracing", "OFF", False),
        ("auto_delete_passed_tracing", False, False),
        ("retry_assertions_for", "2 seconds", timedelta(seconds=2)),
        ("retry_assertions_for", timedelta(seconds=2), timedelta(seconds=2)),
        ("retry_assertions_for", 0, timedelta(0)),
        ("plugins", "package.FirstPlugin", "package.FirstPlugin"),
        ("plugins", "package.FirstPlugin,package.SecondPlugin", "package.FirstPlugin,package.SecondPlugin"),
        ("plugins", ["package.FirstPlugin", "package.SecondPlugin"], ["package.FirstPlugin", "package.SecondPlugin"]),
        ("plugins", [], []),
        ("timeout", "3 seconds", timedelta(seconds=3)),
        ("strict", "False", False),
        ("highlight_on_failure", "True", True),
        ("playwright_process_port", "1234", 1234),
        ("selector_prefix", "iframe >>>", "iframe >>>"),
        ("jsextension", None, None),
    ],
)
def test_runtime_variable_is_forwarded(browser_init: Mock, argument: str, value: object, expected: object) -> None:
    """Read and normalise the selected variable before Browser initialisation."""
    variable = f"${{BROWSERPOM_{argument.upper()}}}"
    with patch.object(BuiltIn, "get_variable_value", side_effect=lambda name, default: value if name == variable else default):
        BrowserPOM()

    if argument == "jsextension":
        assert len(browser_init.call_args.kwargs[argument]) == 1
    else:
        assert browser_init.call_args.kwargs[argument] == expected


@pytest.mark.parametrize(
    ("argument", "explicit", "expected"),
    [
        ("auto_closing_level", AutoClosingLevel.TEST, AutoClosingLevel.TEST),
        ("auto_closing_level", "suite", AutoClosingLevel.SUITE),
        ("auto_delete_passed_tracing", False, False),
        ("auto_delete_passed_tracing", "False", False),
        ("retry_assertions_for", 0, timedelta(0)),
        ("plugins", None, None),
        ("plugins", [], []),
        ("strict", "False", False),
        ("playwright_process_port", "1234", 1234),
    ],
)
def test_import_argument_takes_precedence(browser_init: Mock, argument: str, explicit: object, expected: object) -> None:
    """An explicit import argument wins, including falsy values."""
    variable = f"${{BROWSERPOM_{argument.upper()}}}"
    with patch.object(BuiltIn, "get_variable_value", side_effect=lambda name, default: "invalid" if name == variable else default) as get_variable:
        BrowserPOM(**{argument: explicit})

    assert browser_init.call_args.kwargs[argument] == expected
    assert variable not in [call.args[0] for call in get_variable.call_args_list]


@pytest.mark.parametrize("running", [True, False])
def test_missing_variables_preserve_browser_defaults(browser_init: Mock, *, running: bool) -> None:
    """Missing variables and non-Robot imports do not override Browser defaults."""
    with patch.object(
        BuiltIn,
        "get_variable_value",
        side_effect=(lambda _name, default: default) if running else RobotNotRunningError,
    ):
        BrowserPOM()

    assert set(browser_init.call_args.kwargs) == {"jsextension"}


@pytest.mark.parametrize("value", ["invalid", None, 42])
def test_invalid_closing_level_uses_browser_default(browser_init: Mock, value: object) -> None:
    """Invalid variable values are warned about and do not block library initialisation."""
    with (
        patch.object(
            BuiltIn,
            "get_variable_value",
            side_effect=lambda name, default: value if name == "${BROWSERPOM_AUTO_CLOSING_LEVEL}" else default,
        ),
        patch("BrowserPOM.internal.rf_variables.logger.warn") as warn,
    ):
        BrowserPOM()

    assert "auto_closing_level" not in browser_init.call_args.kwargs
    warn.assert_called_once()
    warning = warn.call_args.args[0]
    assert "${BROWSERPOM_AUTO_CLOSING_LEVEL}" in warning
    assert "Browser default" in warning


@pytest.mark.parametrize("source", ["runtime", "keyword", "positional"])
def test_new_browser_argument_uses_registered_converter(source: str) -> None:
    """New constructor arguments and Browser converters need no resolver changes."""

    class FutureBrowser:
        def __init__(self, future_setting: int = 0) -> None:
            pass

    with (
        patch.object(Browser, "__init__", FutureBrowser.__init__),
        patch.object(Browser, "ROBOT_LIBRARY_CONVERTERS", {int: lambda value: int(value) * 2}),
        patch.object(
            BuiltIn,
            "get_variable_value",
            side_effect=lambda name, default: "21" if name == "${BROWSERPOM_FUTURE_SETTING}" else default,
        ),
    ):
        args, kwargs = _resolve_rf_browser_args(
            *(("21",) if source == "positional" else ()),
            **({"future_setting": "21"} if source == "keyword" else {}),
        )

    assert args == ((42,) if source == "positional" else ())
    assert kwargs == ({} if source == "positional" else {"future_setting": 42})


def test_invalid_explicit_argument_fails(browser_init: Mock) -> None:
    """Invalid explicit settings fail before Browser or its JS fallback runs."""
    with pytest.raises(ValueError, match="auto_closing_level"):
        BrowserPOM(auto_closing_level="invalid")

    browser_init.assert_not_called()


def test_unknown_explicit_argument_fails(browser_init: Mock) -> None:
    """Unknown arguments remain errors rather than being silently dropped."""
    with pytest.raises(TypeError, match="unexpected"):
        BrowserPOM(unknown_setting="value")

    browser_init.assert_not_called()


def test_variables_initialise_real_browser_settings() -> None:
    """Browser receives usable settings, and later variable changes have no effect."""
    variables = {
        "${BROWSERPOM_AUTO_CLOSING_LEVEL}": "SUITE",
        "${BROWSERPOM_AUTO_DELETE_PASSED_TRACING}": "False",
        "${BROWSERPOM_RETRY_ASSERTIONS_FOR}": "2 seconds",
        "${BROWSERPOM_STRICT}": "False",
        "${BROWSERPOM_TIMEOUT}": "3 seconds",
    }
    with (
        patch.object(BuiltIn, "get_variable_value", side_effect=lambda name, default: variables.get(name, default)),
        patch.object(Browser, "_create_lib_component_from_jsextension", lambda self, _path: LibraryComponent(self)),
    ):
        browser = BrowserPOM(enable_playwright_debug=PlaywrightLogTypes.disabled)

    variables["${BROWSERPOM_RETRY_ASSERTIONS_FOR}"] = "5 seconds"
    expected_retry_ms = 2000
    assert browser._auto_closing_level is AutoClosingLevel.SUITE  # noqa: SLF001
    assert browser.auto_delete_passed_tracing is False
    assert browser.scope_stack["retry_assertions_for"].get() == expected_retry_ms
    assert browser.scope_stack["strict_mode"].get() is False
    assert browser.scope_stack["timeout"].get() == 3000  # noqa: PLR2004


@pytest.mark.parametrize("as_list", [False, True])
def test_runtime_plugin_is_registered(*, as_list: bool) -> None:
    """Browser loads a plugin supplied by a Robot variable."""
    plugin = f"{__name__}.ExamplePlugin"
    plugins = [plugin] if as_list else plugin
    with (
        patch.object(
            BuiltIn,
            "get_variable_value",
            side_effect=lambda name, default: plugins if name == "${BROWSERPOM_PLUGINS}" else default,
        ),
        patch.object(Browser, "_create_lib_component_from_jsextension", lambda self, _path: LibraryComponent(self)),
    ):
        browser = BrowserPOM(enable_playwright_debug=PlaywrightLogTypes.disabled)

    assert "example_plugin_keyword" in browser.get_keyword_names()
    assert browser.run_keyword("example_plugin_keyword", [], {}) == "plugin loaded"
