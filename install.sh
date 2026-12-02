#!/bin/bash
# =============================================================================
# install.sh — Idempotent bootstrap for the Agent Ecosystem v4.0.0-alpha
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$SCRIPT_DIR"
cd "$REPO_ROOT"

# Prefer python3.12 if available (certified venv was built on 3.12)
PYTHON_BIN="$(command -v python3.12 || command -v python3)"
export PYTHON_BIN

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*" >&2; exit 1; }

# --- 1. Prerequisites -------------------------------------------------------
info "Checking prerequisites..."
for cmd in python3 pip3 git psql curl envsubst; do
  command -v "$cmd" >/dev/null 2>&1 || fail "Missing: $cmd (install with apt)"
done
PY_VER=$("$PYTHON_BIN" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
[[ "$PY_VER" == "3.12" ]] || warn "Python 3.12 recommended, found $PY_VER"

# --- 2. .env ----------------------------------------------------------------
if [[ ! -f .env ]]; then
  [[ -f .env.example ]] || fail ".env.example missing"
  cp .env.example .env
  chmod 600 .env
  warn ".env created from template — EDIT IT before running start_all.sh"
  warn "  Required: GROQ_API_KEY (or GEMINI_API_KEY / OPENROUTER_API_KEY)"
  warn "  Required: DB_USER, DB_PASSWORD (match your PostgreSQL setup)"
else
  info ".env already present — keeping existing"
fi
set -a; source .env; set +a

# --- 3. Defaults for paths (overridable from .env) --------------------------
: "${REPO_ROOT:=$SCRIPT_DIR}"
: "${ODOO_HOME:=$REPO_ROOT/.odoo/odoo19}"
: "${VENV_ODOO:=$REPO_ROOT/.odoo/venv-19}"
: "${VENV_AGENTS:=$REPO_ROOT/venv_agents}"
: "${ODOO_CONF:=${ODOO_CONF_PATH:-$HOME/odoo19.conf}}"
: "${ODOO_LOG:=$HOME/odoo.log}"
: "${ODOO_ADMIN_PASSWD:=admin}"
: "${DB_HOST:=localhost}"; : "${DB_PORT:=5432}"
: "${DB_USER:=odoo}"; : "${DB_PASSWORD:=odoo}"; : "${DB_NAME:=odoo}"
: "${ODOO_PORT:=8069}"
: "${DEFAULT_COMPANY_ID:=1}"

export REPO_ROOT ODOO_HOME VENV_ODOO VENV_AGENTS ODOO_CONF ODOO_LOG \
       ODOO_ADMIN_PASSWD DB_HOST DB_PORT DB_USER DB_PASSWORD DB_NAME ODOO_PORT

# --- 4. venv_agents ---------------------------------------------------------
info "Setting up venv_agents at $VENV_AGENTS ..."
[[ -d "$VENV_AGENTS" ]] || "$PYTHON_BIN" -m venv "$VENV_AGENTS"
"$VENV_AGENTS/bin/pip" install --upgrade pip -q
"$VENV_AGENTS/bin/pip" install -q -r "$REPO_ROOT/requirements.txt"
info "venv_agents ready"

# --- 5. Odoo 19 source + venv ----------------------------------------------
if [[ ! -d "$ODOO_HOME" ]]; then
  info "Cloning Odoo 19 (branch 19.0) into $ODOO_HOME ..."
  mkdir -p "$(dirname "$ODOO_HOME")"
  git clone -b 19.0 --depth 1 https://github.com/odoo/odoo.git "$ODOO_HOME"
else
  info "Odoo 19 already at $ODOO_HOME — skipping clone"
fi
if [[ ! -d "$VENV_ODOO" ]]; then
  info "Creating Odoo venv at $VENV_ODOO ..."
  "$PYTHON_BIN" -m venv "$VENV_ODOO"
fi
"$VENV_ODOO/bin/pip" install --upgrade pip -q
"$VENV_ODOO/bin/pip" install -q -r "$ODOO_HOME/requirements.txt"
info "Odoo venv ready"

# --- 6. Symlink module into Odoo addons ------------------------------------
MODULE_LINK="$ODOO_HOME/addons/meu_assistente_ia"
if [[ ! -e "$MODULE_LINK" ]]; then
  ln -s "$REPO_ROOT/odoo-module" "$MODULE_LINK"
  info "Module symlinked: $MODULE_LINK -> $REPO_ROOT/odoo-module"
else
  info "Module symlink already present"
fi

# --- 7. Materialize odoo19.conf from template ------------------------------
info "Generating $ODOO_CONF from template ..."
envsubst < "$REPO_ROOT/scripts/odoo19.conf.template" > "$ODOO_CONF"
chmod 600 "$ODOO_CONF"
info "odoo19.conf written ($ODOO_CONF)"

# --- 8. PostgreSQL role + database -----------------------------------------
info "Ensuring PostgreSQL role '$DB_USER' and database '$DB_NAME' exist..."
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='$DB_USER'" | grep -q 1; then
  sudo -u postgres psql -c "CREATE ROLE $DB_USER LOGIN PASSWORD '$DB_PASSWORD' CREATEDB;"
  info "Role '$DB_USER' created"
else
  info "Role '$DB_USER' already exists"
fi
if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='$DB_NAME'" | grep -q 1; then
  sudo -u postgres createdb -O "$DB_USER" "$DB_NAME"
  info "Database '$DB_NAME' created"
else
  info "Database '$DB_NAME' already exists"
fi

# --- 9. Initialize Odoo module ---------------------------------------------
info "Initializing Odoo module 'meu_assistente_ia' on database '$DB_NAME' ..."
"$VENV_ODOO/bin/python" "$ODOO_HOME/odoo-bin" \
  -c "$ODOO_CONF" -d "$DB_NAME" -i meu_assistente_ia --stop-after-init \
  > /tmp/odoo_install.log 2>&1 || {
    fail "Odoo init failed — see /tmp/odoo_install.log"
  }
info "Module initialized"

# --- 10. Seed tools ---------------------------------------------------------
info "Syncing tools for company_id=$DEFAULT_COMPANY_ID ..."
cd "$REPO_ROOT/agent"
if "$VENV_AGENTS/bin/python" sync_tools.py --company_id="$DEFAULT_COMPANY_ID" 2>/dev/null; then
  info "Tools synced"
else
  warn "Tool sync deferred — MCP servers not running yet (expected during install)."
  warn "  After 'bash scripts/start_all.sh', run:"
  warn "    cd agent && ../venv_agents/bin/python sync_tools.py --company_id=$DEFAULT_COMPANY_ID"
fi
cd "$REPO_ROOT"

echo ""
info "✅ Installation complete."
echo "  Next:  1) edit .env if needed"
echo "         2) bash scripts/start_all.sh"
echo "         3) cd agent && ../venv_agents/bin/python sync_tools.py --company_id=$DEFAULT_COMPANY_ID"
echo "  UI:    http://localhost:$ODOO_PORT/assistente"
echo "  Logs:  /tmp/agents_api.log  /tmp/odoo.log  $ODOO_LOG"
