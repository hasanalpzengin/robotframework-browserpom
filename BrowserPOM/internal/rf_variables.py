"""Discover and convert Browser constructor settings using Robot Framework."""

import contextlib
import inspect

from Browser import Browser
from robot.api import logger
from robot.libraries.BuiltIn import BuiltIn, RobotNotRunningError
from robot.running.arguments import CustomArgumentConverters, PythonArgumentParser


def _warn_conversion_failure(variable: str, error: Exception) -> None:
    logger.warn(
        f"BrowserPOM: ignoring {variable} because its value could not be converted ({type(error).__name__}). The Browser default will be used.",
    )


def _resolve_rf_browser_args(*args: object, **kwargs: object) -> tuple[tuple[object, ...], dict[str, object]]:
    """Fill omitted arguments from Robot variables and apply Browser's types."""
    signature = inspect.signature(Browser.__init__)
    supplied_arguments = signature.bind_partial(None, *args, **kwargs).arguments
    argument_spec = PythonArgumentParser().parse(Browser.__init__)
    converters = CustomArgumentConverters.from_dict(getattr(Browser, "ROBOT_LIBRARY_CONVERTERS", {}))
    positional, named = argument_spec.convert(args, list(kwargs.items()), converters)
    kwargs = dict(named)
    missing = object()
    with contextlib.suppress(RobotNotRunningError):
        for argument, parameter in list(signature.parameters.items())[1:]:
            if argument in supplied_arguments or parameter.kind not in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            ):
                continue
            variable = f"${{BROWSERPOM_{argument.upper()}}}"
            value = BuiltIn().get_variable_value(variable, missing)
            if value is missing:
                continue
            try:
                _, converted = argument_spec.convert([], [(argument, value)], converters)
            except (TypeError, ValueError) as error:
                _warn_conversion_failure(variable, error)
                continue
            kwargs.update(converted)
    return tuple(positional), kwargs
