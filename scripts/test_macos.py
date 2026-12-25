"""Fresh macOS checks for installer PRs and each native desktop build."""
import os
import sys
import unittest

CASES = (
    'tests.setup.test_reviewed_feedback.Feedback.test_native_lipo_accepts_arm64_and_rejects_intel_only',
    'tests.cytv.test_python_download_tls.PythonDownloadTLSTests.test_macos_download_trusts_system_roots_without_build_machine_ca_paths',
    'tests.cytv.test_gui.GuiTests.test_russian_macos_permission_help_and_actions_fit_small_window',
    'tests.cytv.test_operations.OperationTests.test_macos_payload_alias_accepts_verified_packages',
    'tests.cytv.test_operations.OperationTests.test_graphics_alias_still_rejects_linked_package_and_bundle_directory',
    'tests.cytv.test_system_updates.SystemBootstrapTests.test_packaged_payload_root_alias_is_supported',
    'tests.cytv.test_system_updates.SystemBootstrapTests.test_link_inside_payload_is_rejected_before_tv_access',
    'tests.cytv.test_wallpaper_package.WallpaperPackageTests.test_desktop_frozen_runtime_probe_executes_actual_bundled_ffmpeg',
)


def main():
    if sys.platform != 'darwin':
        raise SystemExit('Native macOS runner required')
    names = list(CASES)
    if os.getuid() == 501:
        names.append('tests.cytv.test_no_root_simple_removal.SimpleRemoval.'
                     'test_legacy_shared_package_service_containers_do_not_block_own_cleanup')
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun != len(names):
        raise SystemExit('Every native macOS check must run and pass')


if __name__ == '__main__':
    main()
