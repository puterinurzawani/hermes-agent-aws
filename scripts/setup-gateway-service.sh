#!/usr/bin/env bash
# Install the Hermes gateway as a systemd user service that survives logout and reboot.
# Run as the user that owns the Hermes install (ubuntu on EC2).
set -euo pipefail

PROFILE="${HERMES_PROFILE:-default}"

echo "Stopping any gateway that is already running..."
hermes -p "$PROFILE" gateway stop || true

echo "Enabling systemd linger for $USER..."
sudo loginctl enable-linger "$USER"

echo "Installing the gateway service (answer Y to both prompts)..."
hermes gateway install

hermes gateway status