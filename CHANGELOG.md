# Changelog

## v0.1.3 (2027-01-02)

- **Docker recovery:** Dashboard reconnects when the engine starts late or its event stream ends. It refreshes the workspace list even if the container already started before reconnection. The space menu remains accessible from Host and includes an immediate rescan action.
- **Workspace switching:** A transient Docker error preserves the last successful list. If another container disappears during discovery, Dashboard retries the snapshot. Switching to a known workspace no longer requires a second Docker listing.
- **Taskbar:** Existing Dashboard-managed shortcuts migrate to a short launcher command. The original container command is resolved at launch. Native `.desktop` entries are preserved.
- **Validation:** Unit tests plus a GTK test with an interrupted event subprocess, and a separate smoke test using a live Docker workspace. Docker Desktop itself was left running.
