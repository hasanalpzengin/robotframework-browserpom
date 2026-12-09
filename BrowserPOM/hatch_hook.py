"""Hatchling build hook that ships Robot Framework suites as resource files in the wheel.

Enable it in the consuming project's pyproject.toml::

    [build-system]
    requires = ["hatchling", "robotframework-browserpom"]
    build-backend = "hatchling.build"

    [tool.hatch.build.targets.wheel.hooks.robot-resource]
    source-dirs = ["src/my_package/robot"]
    exclude = ["**/deprecated/**"]
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface
from hatchling.plugin import hookimpl
from pathspec import GitIgnoreSpec

from BrowserPOM.resource_builder import convert


class RobotResourceBuildHook(BuildHookInterface):
    """Generate a ``.resource`` file next to every ``.robot`` file of the configured source directories."""

    PLUGIN_NAME = "robot-resource"
    _tmp: Path | None = None

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        """Convert the suites into a temporary directory and force-include the results."""
        # Editable installs import the sources directly; the sdist ships the .robot files and is converted when the wheel is built.
        if self.target_name != "wheel" or version == "editable":
            return
        root = Path(self.root).resolve()
        source_dirs = self.config.get("source-dirs")
        exclude = self.config.get("exclude", [])
        if not isinstance(source_dirs, list) or not source_dirs or not isinstance(exclude, list):
            raise TypeError(f"[{self.PLUGIN_NAME}] 'source-dirs' must be a non-empty list and 'exclude' a list of patterns")
        missing = [d for d in source_dirs if not (root / d).is_dir()]
        if missing:
            raise FileNotFoundError(f"[{self.PLUGIN_NAME}] source-dirs not found: {missing}")
        excluded = GitIgnoreSpec.from_lines(exclude)
        converted = {p.resolve() for d in source_dirs for p in (root / d).rglob("*.robot") if not excluded.match_file(p.relative_to(root).as_posix())}
        clashes = [str(p.with_suffix(".resource").relative_to(root)) for p in converted if p.with_suffix(".resource").exists()]
        if clashes:
            raise FileExistsError(f"[{self.PLUGIN_NAME}] cannot generate resources that already exist: {sorted(clashes)}")

        self._tmp = Path(tempfile.mkdtemp(prefix="robot-resource-"))
        try:
            for suite in sorted(converted):
                relative = suite.relative_to(root).with_suffix(".resource")
                target = self._tmp / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                removed, warnings = convert(suite, target, converted)
                self.app.display_info(f"[{self.PLUGIN_NAME}] {relative}" + (f" (removed: {', '.join(removed)})" if removed else ""))
                for warning in warnings:
                    self.app.display_warning(f"[{self.PLUGIN_NAME}] {warning}")
                # Project-relative target: hatch maps it like the .robot file next to it (e.g. src/pkg/x -> pkg/x).
                build_data["force_include"][str(target)] = relative.as_posix()
        except BaseException:
            self._cleanup()
            raise

    def finalize(self, version: str, build_data: dict[str, Any], artifact_path: str) -> None:  # noqa: ARG002
        """Remove the temporary resources once the wheel is written."""
        self._cleanup()

    def _cleanup(self) -> None:
        if self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)
            self._tmp = None


@hookimpl
def hatch_register_build_hook() -> type[BuildHookInterface]:
    """Register the hook under the ``robot-resource`` name."""
    return RobotResourceBuildHook
