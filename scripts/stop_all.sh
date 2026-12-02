#!/bin/bash
# ============================================================
# Stop all services for the Multi-Agent Project System (safe)
# ============================================================

echo "🛑 Stopping Multi-Agent Project Ecosystem..."

# Stop FastAPI via PID file
if [ -f /tmp/agents_api.pid ]; then
    kill -9 $(cat /tmp/agents_api.pid) 2>/dev/null
    rm -f /tmp/agents_api.pid
    echo "   ✅ FastAPI stopped"
else
    # Fallback: kill by exact process name match
    pkill -9 -f "uvicorn agents_api.main:app" 2>/dev/null && echo "   ✅ FastAPI stopped (fallback)"
fi

# Stop Odoo via PID file
if [ -f /tmp/odoo.pid ]; then
    kill -9 $(cat /tmp/odoo.pid) 2>/dev/null
    rm -f /tmp/odoo.pid
    echo "   ✅ Odoo stopped"
else
    # Fallback: only match python processes running odoo-bin (excludes pkill itself)
    ps aux | grep -E "[o]doo-bin.*odoo19.conf" | awk '{print $2}' | xargs -r kill -9 2>/dev/null
    echo "   ✅ Odoo stopped (fallback)"
fi

# NOTE: Postgres is NOT stopped — keep it running so next start is faster

echo ""
echo "✅ All services stopped."
