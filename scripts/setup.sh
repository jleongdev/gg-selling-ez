#!/usr/bin/env bash
# One-command macOS developer onboarding for gg-selling-ez.
# Installs Homebrew, OrbStack (Docker), Redis, mise (+ uv, bun, node, infisical,
# lefthook, supabase, vale), Python backend venv, frontend deps (when present),
# git hooks, and runs `infisical login` so `mise run dev` works with zero friction.
#
# Usage:
#   chmod +x scripts/setup.sh && ./scripts/setup.sh

set -euo pipefail

# --- Pretty output helpers ---------------------------------------------------
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

step() { printf "\n${BLUE}${BOLD}==> %s${NC}\n" "$1"; }
ok()   { printf "${GREEN}✓${NC} %s\n" "$1"; }
warn() { printf "${YELLOW}⚠${NC} %s\n" "$1"; }
err()  { printf "${RED}✗${NC} %s\n" "$1" >&2; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

printf "${BOLD}gg-selling-ez — macOS One-Command Setup${NC}\n"
printf "Repo root: %s\n" "$REPO_ROOT"

if [[ "$(uname -s)" != "Darwin" ]]; then
  warn "This script is tailored for macOS (detected $(uname -s)). Proceeding where possible..."
fi

# --- 1. Xcode Command Line Tools / Git ---------------------------------------
step "1/9 Checking Git & Xcode Command Line Tools"
if ! command -v git >/dev/null 2>&1; then
  if [[ "$(uname -s)" == "Darwin" ]]; then
    warn "Git not found. Triggering Xcode Command Line Tools installer..."
    xcode-select --install || true
    err "Finish installing Xcode Command Line Tools, then re-run ./scripts/setup.sh."
    exit 1
  else
    err "Git is required. Please install git and re-run."
    exit 1
  fi
fi
ok "Git $(git --version | awk '{print $3}')"

# --- 2. Homebrew -------------------------------------------------------------
step "2/9 Checking Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [[ -x /usr/local/bin/brew ]]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
fi

if ! command -v brew >/dev/null 2>&1; then
  warn "Homebrew not found — installing Homebrew..."
  NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
    grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null || echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> "$HOME/.zprofile"
  elif [[ -x /usr/local/bin/brew ]]; then
    eval "$(/usr/local/bin/brew shellenv)"
    grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null || echo 'eval "$(/usr/local/bin/brew shellenv)"' >> "$HOME/.zprofile"
  fi
fi
ok "Homebrew $(brew --version | head -n1)"

# --- 3. Container runtime (OrbStack or existing Docker) ----------------------
step "3/9 Checking Docker runtime (OrbStack preferred on macOS)"
if command -v docker >/dev/null 2>&1; then
  ok "Docker CLI already available ($(docker --version))"
elif command -v orb >/dev/null 2>&1 || [[ -d "/Applications/OrbStack.app" ]]; then
  ok "OrbStack is already installed"
elif [[ -d "/Applications/Docker.app" ]]; then
  ok "Docker Desktop is already installed"
else
  warn "Docker runtime not found — installing OrbStack via Homebrew..."
  brew install --cask orbstack
  ok "OrbStack installed"
fi

if ! docker info >/dev/null 2>&1; then
  if [[ -d "/Applications/OrbStack.app" ]]; then
    warn "Starting OrbStack..."
    open -a OrbStack || true
  elif [[ -d "/Applications/Docker.app" ]]; then
    warn "Starting Docker Desktop..."
    open -a Docker || true
  fi

  printf "Waiting for Docker daemon"
  for _ in $(seq 1 15); do
    if docker info >/dev/null 2>&1; then
      printf "\n"
      ok "Docker daemon is running"
      break
    fi
    printf "."
    sleep 2
  done
  if ! docker info >/dev/null 2>&1; then
    printf "\n"
    warn "Docker daemon did not respond yet (OrbStack/Docker Desktop may need first-launch approval). Mailpit will start once Docker is running."
  fi
else
  ok "Docker daemon is running"
fi

# --- 4. Local Redis ----------------------------------------------------------
step "4/9 Checking Redis"
if ! command -v redis-server >/dev/null 2>&1; then
  warn "redis-server not found — installing Redis via Homebrew..."
  brew install redis
fi
ok "Redis $(redis-server --version | awk '{print $3}')"

# --- 5. mise + Shell Integration ---------------------------------------------
step "5/9 Checking mise & installing toolchain (uv, bun, node, infisical, lefthook, supabase)"
if ! command -v mise >/dev/null 2>&1; then
  warn "mise not found — installing via Homebrew..."
  brew install mise
fi
ok "mise $(mise --version | head -n1)"

# Ensure mise activation is added to zsh and bash rc files idempotently
add_shell_init() {
  local rc_file="$1"
  local init_line="$2"
  touch "$rc_file"
  if ! grep -Fq "$init_line" "$rc_file" 2>/dev/null; then
    printf '\n# mise runtime manager\n%s\n' "$init_line" >> "$rc_file"
    ok "Added mise activation to $rc_file"
  fi
}

add_shell_init "$HOME/.zshrc" 'eval "$(mise activate zsh)"'
if [[ -f "$HOME/.bashrc" ]]; then
  add_shell_init "$HOME/.bashrc" 'eval "$(mise activate bash)"'
fi

# Put mise shims on PATH and install all tools declared in mise.toml
export PATH="$HOME/.local/share/mise/shims:$PATH"

mise trust "$REPO_ROOT/mise.toml"
mise install --yes
mise reshim
eval "$(mise env -s bash)"

# Verify core tools are available on PATH
for tool in uv bun node infisical lefthook supabase; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    warn "$tool not found after mise install — installing explicitly..."
    mise install "$tool" --yes
    mise reshim
    eval "$(mise env -s bash)"
  fi
done
ok "All mise.toml tools installed"

# --- 6. Backend Python environment -------------------------------------------
step "6/9 Syncing backend Python environment (uv sync)"
(cd "$REPO_ROOT/backend" && uv sync)
ok "Backend virtualenv ready at backend/.venv"

# --- 7. Frontend dependencies ------------------------------------------------
step "7/9 Checking frontend dependencies"
if [[ -f "$REPO_ROOT/frontend/package.json" ]]; then
  (cd "$REPO_ROOT/frontend" && bun install)
  ok "Frontend dependencies installed"
else
  warn "No frontend/package.json yet (awaiting React/Next.js scaffold) — skipping bun install"
fi

# --- 8. Git hooks (Lefthook) -------------------------------------------------
step "8/9 Installing git hooks (lefthook)"
mise run hooks:install
ok "Lefthook pre-commit & pre-push hooks installed"

# --- 9. Infisical authentication ---------------------------------------------
step "9/9 Checking Infisical authentication"
if infisical run --env=dev --path=/Backend -- true >/dev/null 2>&1; then
  ok "Infisical is already authenticated for this project"
else
  warn "Infisical login required (this unlocks shared dev secrets for Backend & Frontend)."
  infisical login
  if infisical run --env=dev --path=/Backend -- true >/dev/null 2>&1; then
    ok "Infisical authenticated and project secrets verified"
  else
    warn "Logged into Infisical, but could not fetch /Backend dev secrets. Ask Terry to verify your team access in Infisical."
  fi
fi

# --- Summary -----------------------------------------------------------------
printf "\n${GREEN}${BOLD}============================================================${NC}\n"
printf "${GREEN}${BOLD}  Setup complete!${NC}\n"
printf "${GREEN}${BOLD}============================================================${NC}\n"
printf "Installed versions:\n"
printf "  • mise:      %s\n" "$(mise --version 2>/dev/null | tail -n1 || echo 'n/a')"
printf "  • uv:        %s\n" "$(uv --version 2>/dev/null || echo 'n/a')"
printf "  • bun:       %s\n" "$(bun --version 2>/dev/null || echo 'n/a')"
printf "  • node:      %s\n" "$(node --version 2>/dev/null || echo 'n/a')"
printf "  • infisical: %s\n" "$(infisical --version 2>/dev/null | head -n1 || echo 'n/a')"
printf "  • lefthook:  %s\n" "$(lefthook version 2>/dev/null || echo 'n/a')"
printf "  • supabase:  %s\n" "$(supabase --version 2>/dev/null || echo 'n/a')"
printf "  • docker:    %s\n" "$(docker --version 2>/dev/null || echo 'n/a')"
printf "  • redis:     %s\n" "$(redis-server --version 2>/dev/null | awk '{print $3}' || echo 'n/a')"
printf "\nNext steps:\n"
printf "  1. Open a new terminal (or run: ${BOLD}source ~/.zshrc${NC})\n"
printf "  2. Start the full stack:        ${BOLD}mise run dev${NC}\n"
printf "     • Backend API + Swagger:     http://localhost:8000/docs\n"
printf "     • Local email sink (Mailpit):http://localhost:8025\n"
printf "     • Frontend (once scaffolded):http://localhost:3000\n\n"
