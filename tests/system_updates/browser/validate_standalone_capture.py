"""Verify real Home captures without printing the captured settings."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
runpy.run_path(str(ROOT / "tests/system_updates/test_core.py"))
from updater.profile import validate
from system_updater.core import validate_profile


def verify_captures(captures):
    legacy = captures["standalone"]
    assert validate(legacy) == legacy
    for profile in captures.values():
        assert validate_profile(profile, "root", captured=True) == profile
    try:
        validate(captures["generation2"])
    except ValueError:
        pass
    else:
        raise AssertionError("Standalone validator accepted browser state")


def verify_screensaver(captures):
    sys.path.insert(0, str(ROOT / "root-edition/runtime"))
    import intent_runtime as runtime

    with tempfile.TemporaryDirectory() as directory, patch.multiple(
        runtime.d, STATE=Path(directory), EXPECTED_UID=os.geteuid()
    ):
        defaults = runtime.screensaver_settings()
        settings = dict(enabled=True, scope="global", mode="video", assetId="ribbon-video",
                        idleTimeoutMs=300000, clockOverlay=False, quality="1080p",
                        clock=dict(locale="ru-RU", hour12=False))
        assert defaults["scope"] == "cytv" and defaults["mode"] == "ambient"
        assert runtime.screensaver_configure(settings) == settings
        private_file = Path(directory) / "screensaver-settings.json"
        original = private_file.read_bytes()
        verify_captures(captures)
        assert runtime.screensaver_settings() == settings
        assert private_file.read_bytes() == original
        private_file.unlink()
        verify_captures(captures)
        assert runtime.screensaver_settings() == defaults


if __name__ == "__main__":
    profiles = json.load(sys.stdin)
    if os.name == "posix":
        verify_screensaver(profiles)
    else:
        verify_captures(profiles)
