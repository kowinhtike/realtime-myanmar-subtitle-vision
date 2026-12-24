#!/bin/zsh
# Subtitle Radio - double-click launcher for the web control panel.
# Starts web_gui.py (autostart) in this Terminal window and opens the panel in the browser.
# Close this Terminal window (or press Ctrl+C) to stop the watcher and the web server.
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -u web_gui.py --autostart
