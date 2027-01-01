"""Run under WSLg: python3 tests/gtk_reconnect.py. Does not stop Docker."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import main
from app.config import load_config


def dispatch_until(predicate):
    deadline = time.monotonic() + 12
    ctx = main.GLib.MainContext.default()
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError('Dashboard did not converge within 12 seconds')
        ctx.iteration(False)
        time.sleep(.01)


def test_reconnect():
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
        'XDG_CONFIG_HOME': tmp, 'PATH': tmp + os.pathsep + os.environ['PATH'],
    }), patch.object(main, 'sync_container_icons'):
        cli = Path(tmp) / 'docker'
        cli.write_text('''#!/bin/sh
case "$1" in
    events) exec sleep 60 ;;
    ps) test -e "$XDG_CONFIG_HOME/ready" || exit 1; echo simulated ;;
    inspect) echo '[{"Name":"/simulated","Mounts":[{"Destination":"/display"}]}]' ;;
    exec) printf '===FILE:test===\\n[Desktop Entry]\\nName=Test\\nType=Application\\nExec=test\\n' ;;
    *) exit 2 ;;
esac
''')
        cli.chmod(0o700)
        window = main.DashboardWindow(load_config())
        try:
            assert len(window.spaces) == 1 and window.space_btn.get_sensitive()
            watcher = window._docker_events
            dispatch_until(lambda: watcher.process is not None and not window._debounce_id and not window._scan_busy)
            first = watcher.process
            first.send_signal(signal.SIGTERM)
            (Path(tmp) / 'ready').touch()
            dispatch_until(lambda: watcher.process not in (None, first) and len(window.spaces) == 2)
            window.space_btn.get_popup().get_children()[0].activate()
            assert window.current_space['container'] == 'simulated'
            assert [i['name'] for i in window.apps] == ['Test']
            window._finish_scan(None)
            assert window.current_space['container'] == 'simulated'
            window._finish_scan([])
            assert window.current_space['id'] == 'host'
            child = watcher.process
        finally:
            window.destroy()
        child.wait(timeout=3)
        print('PASS: disconnected stream, no start event, Docker selection and child cleanup')


if __name__ == '__main__':
    test_reconnect()
