"""Automated unit and out-of-the-box installation tests for WSLg Dashboard."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from app.config import load_config, save_config
from app.desktop_scan import clean_exec, parse_desktop_text, scan_desktop_apps
from app.env_detect import detect_environment
from app.single_instance import acquire_single_instance

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestDesktopScan(unittest.TestCase):
    def test_clean_exec_strips_field_codes(self) -> None:
        self.assertEqual(clean_exec("firefox --new-window %u"), "firefox --new-window")
        self.assertEqual(clean_exec("code --reuse-window %F"), "code --reuse-window")

    def test_parse_desktop_filters_hidden_and_nodisplay(self) -> None:
        hidden = "[Desktop Entry]\nType=Application\nName=Hidden\nExec=foo\nNoDisplay=true\n"
        self.assertIsNone(parse_desktop_text("hidden", hidden))

        visible = (
            "[Desktop Entry]\nType=Application\nName=Sample App\n"
            "Exec=sample-bin --flag %u\nIcon=sample-icon\nComment=Demo\n"
        )
        parsed = parse_desktop_text("sample", visible)
        assert parsed is not None
        self.assertEqual(parsed["name"], "Sample App")
        self.assertEqual(parsed["command"], "sample-bin --flag")
        self.assertEqual(parsed["icon"], "sample-icon")

    def test_scan_desktop_apps_from_temp_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d / "alpha.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Alpha\nExec=alpha %f\n", encoding="utf-8"
            )
            (d / "skip.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Skip\nExec=skip\nHidden=true\n", encoding="utf-8"
            )
            apps = scan_desktop_apps([d])
            self.assertEqual([a["name"] for a in apps], ["Alpha"])


class TestEnvironmentDetection(unittest.TestCase):
    def test_detect_host_vs_docker(self) -> None:
        with mock.patch("app.env_detect.is_in_container", return_value=False), \
             mock.patch("app.env_detect.get_distro_name", return_value="Ubuntu"):
            info = detect_environment()
            self.assertFalse(info["in_container"])
            self.assertEqual(info["kind"], "HOST")
            self.assertEqual(info["badge"], "HOST · Ubuntu")

        with mock.patch("app.env_detect.is_in_container", return_value=True), \
             mock.patch("socket.gethostname", return_value="dev-box"):
            info = detect_environment()
            self.assertTrue(info["in_container"])
            self.assertEqual(info["kind"], "DOCKER")
            self.assertEqual(info["badge"], "DOCKER · dev-box")


class TestConfigAndSingleInstance(unittest.TestCase):
    def test_config_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = tmp
            try:
                cfg = load_config()
                self.assertEqual(cfg["title"], "WSLg Dashboard")
                cfg["pinned"].append("desktop:firefox")
                save_config(cfg)
                reloaded = load_config()
                self.assertEqual(reloaded["pinned"], ["desktop:firefox"])
            finally:
                if old is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old

    def test_single_instance_flock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = tmp
            try:
                lock1 = acquire_single_instance("TestWindow", focus_existing=False)
                self.assertIsNotNone(lock1)
                lock2 = acquire_single_instance("TestWindow", focus_existing=False)
                self.assertIsNone(lock2)
                assert lock1 is not None
                lock1.close()
                lock3 = acquire_single_instance("TestWindow", focus_existing=False)
                self.assertIsNotNone(lock3)
                assert lock3 is not None
                lock3.close()
            finally:
                if old is None:
                    os.environ.pop("XDG_CONFIG_HOME", None)
                else:
                    os.environ["XDG_CONFIG_HOME"] = old


class TestOutOfBoxInstaller(unittest.TestCase):
    def test_install_check_and_uninstall_in_fresh_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_home:
            env = dict(os.environ, HOME=tmp_home, XDG_CONFIG_HOME=os.path.join(tmp_home, ".config"))
            res = subprocess.run(
                ["bash", str(REPO_ROOT / "install.sh")],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            bin_path = pathlib.Path(tmp_home) / ".local/bin/wslg-dashboard"
            desktop_path = pathlib.Path(tmp_home) / ".local/share/applications/wslg-dashboard.desktop"
            icon_path = pathlib.Path(tmp_home) / ".local/share/icons/hicolor/scalable/apps/wslg-dashboard.svg"
            self.assertTrue(bin_path.is_file() and os.access(bin_path, os.X_OK))
            self.assertTrue(desktop_path.is_file())
            self.assertTrue(icon_path.is_file())
            self.assertIn("Name=WSLg Dashboard", desktop_path.read_text(encoding="utf-8"))

            chk = subprocess.run(
                [str(bin_path), "--check"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)
            data = json.loads(chk.stdout)
            self.assertTrue(data["ok"])
            self.assertIn("environment", data)

            un = subprocess.run(
                ["bash", str(REPO_ROOT / "install.sh"), "--uninstall"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(un.returncode, 0, msg=un.stderr)
            self.assertFalse(bin_path.exists())
            self.assertFalse(desktop_path.exists())


if __name__ == "__main__":
    unittest.main()
