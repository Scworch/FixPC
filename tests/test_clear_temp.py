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

            clear_temp.clear_directory_contents(root, LogCollector())

            self.assertTrue(os.path.isdir(root))
            self.assertEqual(os.listdir(root), [])

    def test_skips_failed_entry_and_continues(self):
        with tempfile.TemporaryDirectory() as root:
            blocked = os.path.join(root, "blocked")
            removable = os.path.join(root, "removable")
            os.mkdir(blocked)
            os.mkdir(removable)
            log = LogCollector()
            real_rmtree = clear_temp.shutil.rmtree

            def rmtree(path):
                if path == blocked:
                    raise PermissionError("access denied")
                real_rmtree(path)

            with patch("actions.clear_temp.shutil.rmtree", side_effect=rmtree):
                clear_temp.clear_directory_contents(root, log)

            self.assertTrue(os.path.isdir(blocked))
            self.assertFalse(os.path.exists(removable))
            self.assertTrue(any("Пропуск" in message for message in log.messages))

    def test_runs_component_store_dism_commands_in_order(self):
        log = LogCollector()

        def fake_run(command, **kwargs):
            return clear_temp.subprocess.CompletedProcess(
                command, 0, stdout="", stderr=""
            )

        with patch.dict(os.environ, {"USERPROFILE": r"C:\Users\scworch"}), patch(
            "actions.clear_temp.clear_directory_contents"
        ) as clean_directory, patch(
            "actions.clear_temp.subprocess.run", side_effect=fake_run
        ) as run:
            clear_temp.action(log)

        self.assertEqual(
            [call.args[0] for call in run.call_args_list],
            [
                ["DISM", "/Online", "/Cleanup-Image", "/AnalyzeComponentStore"],
                ["DISM", "/Online", "/Cleanup-Image", "/StartComponentCleanup"],
            ],
        )
        cleaned_paths = [call.args[0] for call in clean_directory.call_args_list]
        for expected_path in (
            r"C:\Users\scworch\AppData\Local\Temp",
            r"C:\Users\scworch\AppData\Local\NVIDIA\GLCache",
            r"C:\Users\scworch\AppData\Local\NVIDIA\DXCache",
            r"C:\Users\scworch\AppData\Local\D3DSCache",
            r"C:\ProgramData\Package Cache",
            r"C:\Users\scworch\.cache",
        ):
            self.assertIn(expected_path, cleaned_paths)


if __name__ == "__main__":
    unittest.main()
