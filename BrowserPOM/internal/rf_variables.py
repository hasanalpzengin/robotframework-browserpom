"""Robot Framework runtime variable support for BrowserPOM.

To support another Browser argument as a runtime variable:
1. Add the argument to `_ARGUMENT_NORMALIZERS`.
2. If it needs conversion, add a helper function and use it as the mapping value.
3. Otherwise, use `None` as the mapping value.
"""

import contextlib
import inspect
from collections.abc import Callable

from Browser import Browser
from Browser.utils import AutoClosingLevel
from robot.api import logger
from robot.libraries.BuiltIn import BuiltIn, RobotNotRunningError
from robot.utils import is_truthy

ArgumentNormalizer = Callable[[object, str], object]


def _convert_auto_closing_level(value: object, variable: str) -> AutoClosingLevel:
    if isinstance(value, AutoClosingLevel):
        return value
    if isinstance(value, str):
        try:
            return AutoClosingLevel[value.upper()]
        except KeyError as error:
            raise ValueError(f"Invalid value for {variable}: {value!r}. Expected an AutoClosingLevel member.") from error
    raise ValueError(f"Invalid value for {variable}: {value!r}. Expected an AutoClosingLevel member.")


def _convert_auto_delete_passed_tracing(value: object, _variable: str) -> bool:
    return is_truthy(value)


def _warn_conversion_failure(variable: str, error: Exception) -> None:
    logger.warn(
        f"BrowserPOM: ignoring {variable} because its value could not be converted ({type(error).__name__}). The Browser default will be used.",
    )


_ARGUMENT_NORMALIZERS: dict[str, ArgumentNormalizer | None] = {
    "auto_closing_level": _convert_auto_closing_level,
    "auto_delete_passed_tracing": _convert_auto_delete_passed_tracing,
    "retry_assertions_for": None,
    "plugins": None,
}


def _resolve_rf_browser_args(*args: object, **kwargs: object) -> tuple[tuple[object, ...], dict[str, object]]:
    """Fill omitted Browser arguments from import-time Robot variables."""
    supplied_arguments = inspect.signature(Browser.__init__).bind_partial(None, *args, **kwargs).arguments
    missing = object()
    with contextlib.suppress(RobotNotRunningError):
        for argument, normalizer in _ARGUMENT_NORMALIZERS.items():
            if argument in supplied_arguments:
                continue
            variable = f"${{BROWSERPOM_{argument.upper()}}}"
            value = BuiltIn().get_variable_value(variable, missing)
            if value is missing:
                continue
            if normalizer is not None:
                try:
                    value = normalizer(value, variable)
                except (TypeError, ValueError) as error:
                    # fail-safe mechanism - convertion error does not block test execution
                    _warn_conversion_failure(variable, error)
                    continue
            kwargs[argument] = value
    return args, kwargs
