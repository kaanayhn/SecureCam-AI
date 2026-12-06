# PlatformIO loads this file under this name. Pytest can collect the file without
# importing PlatformIO into the separate application virtual environment.
if __name__ == "platformio.test.runners.custom":
    import sys
    from pathlib import Path
    from subprocess import run

    from platformio.test.result import TestCase, TestStatus
    from platformio.test.runners.base import TestRunnerBase


    class CustomTestRunner(TestRunnerBase):
        def stage_building(self):
            if sys.platform != "win32":
                return super().stage_building()
            if self.options.without_building:
                return None
            build_dir = Path(self.project_config.get("platformio", "build_dir")) / self.test_suite.env_name
            script = Path(self.project_config.path).with_name("test-native.ps1")
            run(["powershell.exe", "-NoProfile", "-File", str(script), "-BuildOnly",
                 "-BuildDirectory", str(build_dir)], check=True)
            return None

        def on_testing_line_output(self, line):
            status, _, body = line.strip().partition(" ")
            if status in ("PASS", "FAIL"):
                name, _, message = body.partition(" ")
                self.test_suite.add_case(TestCase(name, TestStatus.from_string(status), message=message))
            super().on_testing_line_output(line)
