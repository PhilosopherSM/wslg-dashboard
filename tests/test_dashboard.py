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
from app import icon_sync
from app.docker_spaces import DockerEvents, discover_gui_containers
from app.single_instance import acquire_single_instance

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestDockerRecovery(unittest.TestCase):
    def test_disconnected_engine_is_not_an_empty_workspace(self):
        with mock.patch('shutil.which', return_value='docker'), mock.patch('subprocess.check_output') as out:
            out.side_effect = subprocess.TimeoutExpired('docker', 2)
            self.assertIsNone(discover_gui_containers())
            out.side_effect = None
            out.return_value = ''
            self.assertEqual(discover_gui_containers(), [])

    def test_container_disappears_during_inspect(self):
        desktop = {'Name': '/desktop', 'Mounts': [{'Destination': '/display/wslg-runtime'}]}
        with mock.patch('shutil.which', return_value='docker'), mock.patch('subprocess.check_output') as out:
            out.side_effect = ['a\nb', subprocess.CalledProcessError(1, 'docker'), 'a', json.dumps([desktop])]
            self.assertEqual(discover_gui_containers()[0]['container'], 'desktop')

    def test_reconnect_even_when_no_new_start_event(self):
        changed = mock.Mock()
        events = DockerEvents(changed)
        events.stopped.wait = mock.Mock(side_effect=[False, False, True])
        streams = [mock.MagicMock(), mock.MagicMock()]
        for stream in streams:
            stream.__enter__.return_value = stream
            stream.stdout = []
        with mock.patch('subprocess.Popen', side_effect=[FileNotFoundError(), *streams]) as popen:
            events.run()
        self.assertEqual(popen.call_count, 3)
        self.assertEqual(changed.call_count, 2)
        self.assertEqual(events.stopped.wait.call_args_list, [mock.call(1), mock.call(2), mock.call(4)])

    def test_stop_terminates_child(self):
        events = DockerEvents(mock.Mock())
        proc = events.process = mock.Mock()
        proc.poll.return_value = None
        events.stop()
        proc.terminate.assert_called_once()
        self.assertTrue(events.stopped.is_set())


class TestTaskbar(unittest.TestCase):
    def test_migrate_long_cached_command_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            entry = root / 'org.example.Editor.desktop'
            entry.write_text('[Desktop Entry]\nX-WSLg-Dashboard-Sync=true\nExec=docker exec ' + 'x'*240)
            (root / 'org.example.Editor.png').touch()
            apps = [{'id': 'docker:work:org.example.Editor', 'name': 'Editor', 'command': 'x'*240}]
            with mock.patch.object(icon_sync, 'SYNC_APP_DIRS', (root,)), mock.patch.object(icon_sync, 'SYNC_ICON_DIR', root):
                self.assertEqual(icon_sync.sync_container_icons('work', apps), 1)
                self.assertIn('Exec=wslg-dashboard --launch-docker work org.example.Editor\n', entry.read_text())
                self.assertEqual(icon_sync.sync_container_icons('work', apps), 0)
                entry.write_text('[Desktop Entry]\nExec=native\n')
                self.assertEqual(icon_sync.sync_container_icons('work', apps), 0)
                self.assertIn('Exec=native', entry.read_text())

    def test_taskbar_argument_bounds(self) -> None:
        self.assertIsNone(icon_sync.taskbar_command('work', '../bad'))
        self.assertIsNone(icon_sync.taskbar_command('-it', 'app'))
        self.assertIsNone(icon_sync.taskbar_command('work', 'a'*200))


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
