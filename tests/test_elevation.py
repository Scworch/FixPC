import os
import unittest

from main import build_elevation_parameters


class ElevationTests(unittest.TestCase):
    def test_builds_quoted_command_line_with_original_arguments(self):
        parameters = build_elevation_parameters(
            os.path.join("C:\\Program Files", "FixPC", "main.py"),
            ["--config", "C:\\Users\\Some User\\fixpc.ini"],
        )

        self.assertIn('"C:\\Program Files\\FixPC\\main.py"', parameters)
        self.assertIn('"C:\\Users\\Some User\\fixpc.ini"', parameters)
        self.assertTrue(parameters.startswith('"C:\\Program Files\\FixPC\\main.py"'))


if __name__ == "__main__":
    unittest.main()
