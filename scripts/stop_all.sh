#!/bin/bash
# ============================================================
# Stop all services for the Multi-Agent Project System (safe)
# ============================================================

echo "🛑 Stopping Multi-Agent Project Ecosystem..."

# --- Resolve paths (must match start_all.sh) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="${REPO_ROOT:-$(dirname "$SCRIPT_DIR")}"
ODOO_CONF="${ODOO_CONF:-${ODOO_CONF_PATH:-$HOME/odoo19.conf}}"
export REPO_ROOT ODOO_CONF

# Stop FastAPI: PID file + residual check (covers stale PIDs / orphans)
STOPPED_API=0
if [ -f /tmp/agents_api.pid ]; then
    PID=$(cat /tmp/agents_api.pid 2>/dev/null)
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        kill -9 "$PID" 2>/dev/null && STOPPED_API=1
    fi
    rm -f /tmp/agents_api.pid
fi
RESIDUAL_API=$(pgrep -f "uvicorn.*agents_api" 2>/dev/null)
if [ -n "$RESIDUAL_API" ]; then
    echo "   ⚠️  Found residual FastAPI PIDs: $RESIDUAL_API"
    echo "$RESIDUAL_API" | xargs -r kill -9 2>/dev/null
    STOPPED_API=1
fi
if [ "$STOPPED_API" = "1" ]; then
    echo "   ✅ FastAPI stopped"
else
    echo "   ℹ️  No FastAPI running"
fi

# Stop Odoo: PID file + residual check (covers stale PIDs / cross-config leaks)
STOPPED_ODOO=0
if [ -f /tmp/odoo.pid ]; then
    PID=$(cat /tmp/odoo.pid 2>/dev/null)
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        kill -9 "$PID" 2>/dev/null && STOPPED_ODOO=1
    fi
    rm -f /tmp/odoo.pid
fi
# Always check residuals — catches test instances whose PID file was overwritten
RESIDUAL_ODOO=$(pgrep -f "python.*odoo-bin" 2>/dev/null)
if [ -n "$RESIDUAL_ODOO" ]; then
    COUNT=$(echo "$RESIDUAL_ODOO" | wc -w)
    echo "   ⚠️  Found $COUNT residual odoo-bin PIDs: $RESIDUAL_ODOO"
    echo "$RESIDUAL_ODOO" | xargs -r kill -9 2>/dev/null
    STOPPED_ODOO=1
fi
if [ "$STOPPED_ODOO" = "1" ]; then
    echo "   ✅ Odoo stopped"
else
    echo "   ℹ️  No Odoo running"
fi

# NOTE: Postgres is NOT stopped — keep it running so next start is faster

echo ""
echo "✅ All services stopped."
