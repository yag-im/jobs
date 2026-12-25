#!/usr/bin/env bash

mkdir -p /workspaces/jobs/.vscode
cp /workspaces/jobs/.devcontainer/vscode/* /workspaces/jobs/.vscode

make bootstrap

if ! command -v openspec >/dev/null 2>&1; then
    echo "Installing OpenSpec..."
    curl -fsSL https://openspec.dev/cli/install.sh | sh
fi

# Generate OpenSpec agent skills in .agents/skills (overwritten on every run; don't hand-edit).
# Add "verify" to the core workflows;
openspec config set profile custom >/dev/null
openspec config set workflows '["propose","explore","apply","update","sync","archive","verify"]' >/dev/null
openspec init --tools github-copilot --scope project --no-animation --no-copilot-cloud </dev/null
openspec store register /workspaces/specs || true
