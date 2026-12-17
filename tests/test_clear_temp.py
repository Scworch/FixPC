import os
import tempfile
import unittest
from unittest.mock import patch

from actions import clear_temp


class LogCollector:
    def __init__(self):
        self.messages = []

    def emit(self, message):
        self.messages.append(message)


class ClearTempTests(unittest.TestCase):
    def test_clears_directory_contents_but_keeps_directory(self):
        with tempfile.TemporaryDirectory() as root:
            nested = os.path.join(root, "nested")
            os.makedirs(nested)
            with open(os.path.join(root, "file.txt"), "w") as file:
                file.write("temporary")
            with open(os.path.join(nested, "nested.txt"), "w") as file:
                file.write("temporary")

            summary = clear_temp.clear_directory_contents(root, LogCollector())

            self.assertTrue(os.path.isdir(root))
            self.assertEqual(os.listdir(root), [])
            self.assertEqual(summary["files"], 2)
            self.assertEqual(summary["folders"], 1)
            self.assertEqual(summary["bytes"], 18)
            self.assertEqual(summary["skipped"], 0)

    def test_skips_failed_entry_and_continues(self):
        with tempfile.TemporaryDirectory() as root:
            blocked = os.path.join(root, "blocked")
            removable = os.path.join(root, "removable")
            os.mkdir(blocked)
            os.mkdir(removable)
            log = LogCollector()
            real_rmdir = os.rmdir

            def rmdir(path):
                if path == blocked:
                    raise PermissionError("access denied")
                real_rmdir(path)

            with patch("actions.clear_temp.os.rmdir", side_effect=rmdir):
                summary = clear_temp.clear_directory_contents(root, log)

            self.assertTrue(os.path.isdir(blocked))
            self.assertFalse(os.path.exists(removable))
            self.assertTrue(any("Пропуск" in message for message in log.messages))
            self.assertEqual(summary["skipped"], 1)

    def test_runs_component_store_dism_commands_in_order(self):
        log = LogCollector()
        profile = os.path.join(tempfile.gettempdir(), "FixPC test user")

        def fake_run(command, **kwargs):
            return clear_temp.subprocess.CompletedProcess(
                command, 0, stdout="", stderr=""
            )

        with patch.dict(os.environ, {"USERPROFILE": profile}), patch(
            "actions.clear_temp.clear_directory_contents"
        ) as clean_directory, patch(
            "actions.clear_temp.subprocess.run", side_effect=fake_run
        ) as run:
            summary = clear_temp.action(log)

        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [
                ["DISM", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore"],
                ["DISM", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
            ],
        )
        self.assertEqual(summary["command_failures"], 0)
        cleaned_paths = [call.args[0] for call in clean_directory.call_args_list]
        for expected_path in (
            os.path.join(profile, "AppData", "Local", "Temp"),
            os.path.join(profile, "AppData", "Local", "NVIDIA", "GLCache"),
            os.path.join(profile, "AppData", "Local", "NVIDIA", "DXCache"),
            os.path.join(profile, "AppData", "Local", "D3DSCache"),
            r"C:\ProgramData\Package Cache",
            os.path.join(profile, ".cache"),
        ):
            self.assertIn(expected_path, cleaned_paths)

    def test_format_bytes_uses_readable_units(self):
        from main import format_bytes

        self.assertEqual(format_bytes(512), "512 Б")
        self.assertEqual(format_bytes(1536), "1.5 КБ")


if __name__ == "__main__":
    unittest.main()
