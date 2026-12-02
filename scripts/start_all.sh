#!/bin/bash
# ============================================================
# Start all services for the Multi-Agent Project System
# ============================================================

echo "🚀 Starting Multi-Agent Project Ecosystem..."

# --- Resolve paths (override via environment if needed) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${REPO_ROOT:-$(dirname "$SCRIPT_DIR")}"
VENV_AGENTS="${VENV_AGENTS:-$REPO_ROOT/venv_agents}"
ODOO_HOME="${ODOO_HOME:-$REPO_ROOT/.odoo/odoo19}"
VENV_ODOO="${VENV_ODOO:-$REPO_ROOT/.odoo/venv-19}"
ODOO_CONF="${ODOO_CONF:-$HOME/odoo19.conf}"

# Clean old PID files
rm -f /tmp/agents_api.pid /tmp/odoo.pid

# 1. PostgreSQL
echo "📦 [1/3] Starting PostgreSQL..."
sudo service postgresql start > /dev/null 2>&1
sleep 2

# 2. FastAPI (agents microservice)
echo "🤖 [2/3] Starting FastAPI on port 8001..."
cd "$REPO_ROOT/agent"
source "$VENV_AGENTS/bin/activate"
nohup uvicorn agents_api.main:app --host 127.0.0.1 --port 8001 > /tmp/agents_api.log 2>&1 &
echo $! > /tmp/agents_api.pid
deactivate
sleep 3

# 3. Odoo
echo "🛍️  [3/3] Starting Odoo on port 8069..."
cd "$ODOO_HOME"
source "$VENV_ODOO/bin/activate"
nohup python odoo-bin -c "$ODOO_CONF" > /tmp/odoo.log 2>&1 &
echo $! > /tmp/odoo.pid
deactivate

echo ""
echo "✅ All services started!"
echo ""
echo "🌐 Open in browser: http://localhost:8069/assistente"
echo ""
echo "📋 To stop:  bash scripts/stop_all.sh (from repo root)"
echo "📋 Logs:     tail -f /tmp/agents_api.log"
echo "             tail -f /tmp/odoo.log"
