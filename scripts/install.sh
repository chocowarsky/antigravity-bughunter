#!/usr/bin/env bash
# =====================================================================
# install.sh — Install BugHunter (Antigravity native + multi-harness)
#
# DEFAULT (no flags): installs the native Antigravity plugin, CLIs, and tools —
#   - `agy plugin install "$REPO_DIR"` → ~/.gemini/config/plugins/bughunter/
#     (100 skills incl. 15 command skills, 3 agents, safety rule, HackerOne MCP)
#   - scripts/hunt.sh                  → ~/.local/bin/hunt
#   - cbh CLI (`uv tool install`)      → ~/.local/bin/cbh
#
# OPTIONAL FLAGS:
#   --claude       also install flat skills + hunt.sh into ~/.claude/
#   --agents       force-copy skills → ~/.agents/skills/  (Codex; OpenCode reads ~/.claude)
#   --hermes       force-copy skills → ~/.hermes/skills/   (Hermes Agent)
#   --antigravity  also flat-copy skills → ~/.gemini/config/skills/ (not needed when plugin is installed)
#   --all          auto-detect Antigravity / Claude / Codex / OpenCode / Hermes and install to all present
#   --burp-mcp     wire your existing Burp MCP server into selected harnesses (opt-in)
#   --hackerone-mcp  wire mcp/hackerone/server.py into standalone harness configs (plugin already bundles it)
#   --normalize-frontmatter
#                  strip non-standard keys (sources/report_count) from ~/.agents/skills/
#   --no-cbh       skip `uv tool install` for `cbh`
#   --no-shell     don't modify any shell rc; skip legacy ~/.claude/scripts/hunt.sh line
#   --uninstall    remove installed plugin/manifest footprint safely
#   -h|--help      show this help
# =====================================================================
set -e

REPO_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
BACKUP_DEST=""

BUNDLE_NAME="claude-bughunter"
MANIFEST_DIR="$HOME/.claude/.skill-manifests"
MANIFEST="$MANIFEST_DIR/$BUNDLE_NAME.txt"
HARNESS_MANIFEST_DIR="$MANIFEST_DIR/$BUNDLE_NAME-harnesses"
PLUGIN_DIR="$HOME/.gemini/config/plugins/bughunter"
LOCAL_BIN="$HOME/.local/bin"

usage() { sed -n '2,/^# ===/p' "$0" | sed 's/^#\{0,1\} \{0,1\}//'; }

DO_PLUGIN=1; DO_CLAUDE=0; DO_AGENTS=0; DO_HERMES=0; DO_ANTIGRAVITY=0
DO_MCP=0; DO_H1_MCP=0; NORMALIZE=0; DETECT=0; DO_UNINSTALL=0; NO_SHELL=0; NO_CBH=0
HAS_CLAUDE=0; HAS_OPENCODE=0; HAS_CODEX=0; HAS_HERMES=0; HAS_ANTIGRAVITY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --claude) DO_CLAUDE=1 ;;
    --agents) DO_AGENTS=1 ;;
    --hermes) DO_HERMES=1 ;;
    --antigravity) DO_ANTIGRAVITY=1 ;;
    --all)    DETECT=1 ;;
    --burp-mcp) DO_MCP=1 ;;
    --hackerone-mcp) DO_H1_MCP=1 ;;
    --normalize-frontmatter) NORMALIZE=1 ;;
    --no-cbh) NO_CBH=1 ;;
    --no-shell) NO_SHELL=1 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1 (try --help)" >&2; exit 2 ;;
  esac
  shift
done
: "$NO_SHELL"  # --no-shell retained as a no-op compatibility flag (rc files are no longer edited)

# === Uninstall: remove tracked footprint cleanly; preserve other bundles' skills ===
uninstall_bundle() {
  if [ -f "$MANIFEST" ]; then
    echo "Uninstalling $BUNDLE_NAME using $MANIFEST"
    local rel target other owned removed=0 kept=0 label name
    while IFS= read -r rel; do
      rel="${rel%$'\r'}"
      [ -z "$rel" ] && continue
      name="${rel#*/}"
      case "$rel" in skills/*|commands/*|scripts/*) ;; *)
        echo "! skipping unsafe manifest entry: $rel"; continue ;; esac
      case "$name" in */*|''|*..*|[!A-Za-z0-9]*|*[!A-Za-z0-9._-]*)
        echo "! skipping unsafe manifest entry: $rel"; continue ;; esac
      target="$HOME/.claude/$rel"
      owned=0
      for other in "$MANIFEST_DIR"/*.txt; do
        [ -e "$other" ] || continue
        [ "$other" = "$MANIFEST" ] && continue
        if grep -qxF "$rel" "$other" 2>/dev/null; then owned=1; break; fi
      done
      if [ "$owned" = "1" ]; then
        kept=$((kept + 1))
      else
        rm -rf "$target"
        if [[ "$rel" == skills/* ]]; then
          if [ -f "$HARNESS_MANIFEST_DIR/agents" ]; then rm -rf "$HOME/.agents/$rel"; fi
          if [ -f "$HARNESS_MANIFEST_DIR/hermes" ]; then rm -rf "$HOME/.hermes/$rel"; fi
          if [ -f "$HARNESS_MANIFEST_DIR/antigravity" ]; then rm -rf "$HOME/.gemini/config/$rel"; fi
        fi
        removed=$((removed + 1))
      fi
    done < "$MANIFEST"
    for label in agents hermes antigravity; do rm -f "$HARNESS_MANIFEST_DIR/$label"; done
    rm -f "$MANIFEST"
    echo "  ✓ removed $removed legacy manifest item(s); kept $kept still owned by another bundle"
    local source_re='^source ~/\.claude/scripts/hunt\.sh$'
    local comment_re='^# Bug-bounty engagement scaffolding (bug-bounty-claude-skills)$'
    local rc
    for rc in "$HOME/.zshrc" "$HOME/.bashrc" "${ZDOTDIR:-$HOME}/.zshrc"; do
      [ -f "$rc" ] || continue
      if grep -q "$source_re" "$rc" 2>/dev/null; then
        sed -i.bak -e "\|$source_re|d" -e "\|$comment_re|d" "$rc"
        echo "  ✓ removed hunt.sh source line from $rc (backup: $rc.bak)"
      fi
    done
  else
    echo "No legacy ~/.claude manifest at $MANIFEST."
  fi
  if command -v agy >/dev/null 2>&1 && [ -d "$PLUGIN_DIR" ]; then
    agy plugin uninstall bughunter >/dev/null 2>&1 || rm -rf "$PLUGIN_DIR"
    echo "  ✓ uninstalled Antigravity plugin 'bughunter'"
  elif [ -d "$PLUGIN_DIR" ]; then
    rm -rf "$PLUGIN_DIR"
    echo "  ✓ removed $PLUGIN_DIR"
  fi
  if [ -L "$LOCAL_BIN/hunt" ]; then
    local link_target
    link_target="$(readlink "$LOCAL_BIN/hunt" 2>/dev/null || true)"
    case "$link_target" in
      *bughunter*|*"$REPO_DIR"*) rm -f "$LOCAL_BIN/hunt"; echo "  ✓ removed $LOCAL_BIN/hunt" ;;
    esac
  fi
  echo "Done."
}

if [ "$DO_UNINSTALL" = "1" ]; then
  uninstall_bundle
  exit 0
fi

# --all → detect which harnesses are actually installed
if [ "$DETECT" = "1" ]; then
  if command -v agy         >/dev/null 2>&1 || command -v antigravity >/dev/null 2>&1 || [ -d "$HOME/.gemini/config" ]; then HAS_ANTIGRAVITY=1; fi
  if command -v claude      >/dev/null 2>&1 || [ -d "$HOME/.claude" ];             then HAS_CLAUDE=1; fi
  if command -v opencode    >/dev/null 2>&1 || [ -d "$HOME/.config/opencode" ];    then HAS_OPENCODE=1; fi
  if command -v codex       >/dev/null 2>&1 || [ -d "$HOME/.codex" ];              then HAS_CODEX=1; fi
  if command -v hermes      >/dev/null 2>&1 || [ -d "$HOME/.hermes" ];             then HAS_HERMES=1; fi
  echo "Detecting installed harnesses:"
  if [ "$HAS_ANTIGRAVITY" = "1" ]; then echo "  ✓ Antigravity        → $PLUGIN_DIR (native plugin)"; fi
  if [ "$HAS_CLAUDE"      = "1" ]; then echo "  ✓ Claude Code        → ~/.claude/skills"; fi
  if [ "$HAS_OPENCODE"    = "1" ]; then echo "  ✓ OpenCode           → reads ~/.claude/skills (MCP wired separately)"; fi
  if [ "$HAS_CODEX"       = "1" ]; then echo "  ✓ Codex CLI          → ~/.agents/skills"; fi
  if [ "$HAS_HERMES"      = "1" ]; then echo "  ✓ Hermes Agent       → ~/.hermes/skills"; fi
  echo ""
  if [ "$HAS_CLAUDE"      = "1" ] || [ "$HAS_OPENCODE" = "1" ]; then DO_CLAUDE=1; fi
  if [ "$HAS_CODEX"       = "1" ]; then DO_AGENTS=1; fi
  if [ "$HAS_HERMES"      = "1" ]; then DO_HERMES=1; fi
fi

SKILL_COUNT="$(find "$REPO_DIR/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"

prepare_backup_dir() {
  if [ -z "$BACKUP_DEST" ]; then
    local backup_root="$HOME/.claude/install-backups"
    mkdir -p "$backup_root"
    BACKUP_DEST="$(mktemp -d "$backup_root/$(date +%Y%m%d-%H%M%S)-XXXXXX")"
  fi
  mkdir -p "$BACKUP_DEST/$1"
}

install_skills() {
  local dest="$1" label="$2" name
  mkdir -p "$dest"
  echo "Skills →  $dest   ($label)"
  for skill_dir in "$REPO_DIR/skills"/*/; do
    name="$(basename "$skill_dir")"
    if [ -d "$dest/$name" ] && [ ! -L "$dest/$name" ]; then
      if diff -rq --exclude=__pycache__ "$skill_dir" "$dest/$name" >/dev/null 2>&1; then
        continue
      fi
      prepare_backup_dir "$label"
      mv "$dest/$name" "$BACKUP_DEST/$label/$name"
    fi
    cp -r "$skill_dir" "$dest/$name"
  done
  echo "  ✓ $SKILL_COUNT skills installed"
  echo ""
}

echo "Installing BugHunter from $REPO_DIR"
echo ""

# === 1. Antigravity Native Plugin ===
if [ "$DO_PLUGIN" = "1" ]; then
  if command -v agy >/dev/null 2>&1; then
    echo "Antigravity Plugin → $PLUGIN_DIR"
    agy plugin install "$REPO_DIR"
    echo "  ✓ Installed native Antigravity plugin 'bughunter' ($SKILL_COUNT skills)"
  else
    echo "Antigravity CLI ('agy') not found — copying plugin directory to $PLUGIN_DIR"
    mkdir -p "$(dirname "$PLUGIN_DIR")"
    rm -rf "$PLUGIN_DIR"
    cp -r "$REPO_DIR" "$PLUGIN_DIR"
    rm -rf "$PLUGIN_DIR/.git" "$PLUGIN_DIR/recon" "$PLUGIN_DIR/.mock"
    echo "  ✓ Copied plugin files to $PLUGIN_DIR"
  fi
  echo ""
fi

# === 2. `hunt` CLI symlink ===
mkdir -p "$LOCAL_BIN"
chmod +x "$REPO_DIR/scripts/hunt.sh"
HUNT_TARGET="$REPO_DIR/scripts/hunt.sh"
if [ -f "$PLUGIN_DIR/scripts/hunt.sh" ]; then
  chmod +x "$PLUGIN_DIR/scripts/hunt.sh"
  HUNT_TARGET="$PLUGIN_DIR/scripts/hunt.sh"
fi
ln -sf "$HUNT_TARGET" "$LOCAL_BIN/hunt"
echo "  ✓ Installed 'hunt' CLI at $LOCAL_BIN/hunt -> $HUNT_TARGET"

# === 3. `cbh` CLI via uv ===
if [ "$NO_CBH" = "0" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv tool install --force --editable "$REPO_DIR" --with requests
    echo "  ✓ Installed 'cbh' CLI via uv tool install"
  elif command -v python3 >/dev/null 2>&1 && python3 -m pip --version >/dev/null 2>&1; then
    if python3 -m pip install --user --editable "$REPO_DIR"; then
      echo "  ✓ Installed 'cbh' CLI via pip"
    else
      echo "  ⚠ pip install failed (e.g. PEP 668 externally-managed-environment) — use: PYTHONPATH=$REPO_DIR python3 -m cbh.cli"
    fi
  else
    echo "  ⚠ Neither uv nor pip found — skipping 'cbh' CLI install. Use: PYTHONPATH=$REPO_DIR python3 -m cbh.cli"
  fi
fi
echo ""

# === 4. Optional Claude Code flat install ===
if [ "$DO_CLAUDE" = "1" ]; then
  install_skills "$HOME/.claude/skills" "skills"
  SCRIPTS_DEST="$HOME/.claude/scripts"
  mkdir -p "$SCRIPTS_DEST"
  cp "$REPO_DIR/scripts/hunt.sh" "$SCRIPTS_DEST/hunt.sh"
  chmod +x "$SCRIPTS_DEST/hunt.sh"
  echo "  ✓ Installed hunt shell helper at $SCRIPTS_DEST/hunt.sh"
  mkdir -p "$MANIFEST_DIR"
  {
    for d in "$REPO_DIR/skills"/*/; do echo "skills/$(basename "$d")"; done
    echo "scripts/hunt.sh"
  } > "$MANIFEST"
  echo "  ✓ Install manifest ($(wc -l < "$MANIFEST" | tr -d ' ') entries) → $MANIFEST"
  echo ""
fi

# === 5. Optional Codex / OpenCode / Hermes / flat AntiGravity targets ===
record_harness() {
  mkdir -p "$HARNESS_MANIFEST_DIR"
  touch "$HARNESS_MANIFEST_DIR/$1"
}

if [ "$DO_AGENTS" = "1" ]; then
  install_skills "$HOME/.agents/skills" "agents"
  record_harness agents
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$HOME/.agents/skills" "$NORMALIZE" "$REPO_DIR/skills" <<'PY'
import os, re, sys
root, strip_extra = sys.argv[1], sys.argv[2] == "1"
LIMIT = 1024
for name in sorted(os.listdir(sys.argv[3])):
    if not os.path.isdir(os.path.join(sys.argv[3], name)):
        continue
    p = os.path.join(root, name, "SKILL.md")
    if os.path.islink(os.path.dirname(p)) or os.path.islink(p) or not os.path.isfile(p):
        continue
    lines = open(p, encoding="utf-8").read().split("\n")
    if not lines or lines[0] != '---':
        continue
    try:
        end = lines.index('---', 1)
    except ValueError:
        continue
    out, changed = [], False
    for i, line in enumerate(lines):
        m = re.match(r'^description:\s*(.*)$', line) if 0 < i < end else None
        if m:
            val = m.group(1)
            quoted = len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'"
            inner = val[1:-1] if quoted else val
            if len(inner) > LIMIT:
                cut = inner[:LIMIT - 2].rsplit(" ", 1)[0].rstrip(" ,;:—-")
                line = 'description: "' + cut + '…"'
                changed = True
                print(f"    ✂ truncated {name} description {len(inner)}→{len(cut)+1} (Codex 1024 limit)")
        if strip_extra and 0 < i < end and re.match(r'^(sources|report_count):\s', line):
            changed = True
            continue
        out.append(line)
    if changed:
        open(p, "w", encoding="utf-8").write("\n".join(out))
PY
  fi
fi
if [ "$DO_HERMES" = "1" ]; then
  install_skills "$HOME/.hermes/skills" "hermes"
  record_harness hermes
fi
if [ "$DO_ANTIGRAVITY" = "1" ]; then
  install_skills "$HOME/.gemini/config/skills" "antigravity"
  record_harness antigravity
fi

# === 6. Opt-in: wire Burp and/or standalone HackerOne MCP ===
if [ "$DO_MCP" = "1" ] || [ "$DO_H1_MCP" = "1" ]; then
  MCP_TARGETS=""
  if [ "$DETECT" = "1" ]; then
    if [ "$HAS_OPENCODE"    = "1" ]; then MCP_TARGETS="$MCP_TARGETS --opencode"; fi
    if [ "$HAS_CODEX"       = "1" ]; then MCP_TARGETS="$MCP_TARGETS --codex"; fi
    if [ "$HAS_HERMES"      = "1" ]; then MCP_TARGETS="$MCP_TARGETS --hermes"; fi
    if [ "$HAS_ANTIGRAVITY" = "1" ]; then MCP_TARGETS="$MCP_TARGETS --antigravity"; fi
  else
    if [ "$DO_AGENTS"      = "1" ]; then MCP_TARGETS="$MCP_TARGETS --opencode --codex"; fi
    if [ "$DO_HERMES"      = "1" ]; then MCP_TARGETS="$MCP_TARGETS --hermes"; fi
    if [ "$DO_ANTIGRAVITY" = "1" ] || [ "$DO_MCP" = "1" ]; then MCP_TARGETS="$MCP_TARGETS --antigravity"; fi
  fi
  MCP_SERVERS=""
  if [ "$DO_MCP"    = "1" ]; then MCP_SERVERS="$MCP_SERVERS --burp"; fi
  if [ "$DO_H1_MCP" = "1" ]; then MCP_SERVERS="$MCP_SERVERS --hackerone"; fi
  if [ -n "$MCP_TARGETS" ] && command -v python3 >/dev/null 2>&1; then
    # shellcheck disable=SC2086
    python3 "$REPO_DIR/scripts/setup_harness_mcp.py" $MCP_SERVERS $MCP_TARGETS || \
      echo "  ⚠ MCP wiring reported an issue — see scripts/setup_harness_mcp.py output."
  fi
  echo ""
fi

echo "============================================"
echo "✓ BugHunter install complete"
echo "============================================"
echo ""
echo "Antigravity plugin: $PLUGIN_DIR  ($SKILL_COUNT skills, 3 agents, rule, HackerOne MCP)"
echo "CLI tools:          $LOCAL_BIN/cbh, $LOCAL_BIN/hunt"
if [ "$DO_CLAUDE" = "1" ]; then echo "Claude Code:        $HOME/.claude/skills  (+ hunt.sh)"; fi
if [ "$DO_AGENTS" = "1" ]; then echo "Codex+OpenCode:     $HOME/.agents/skills"; fi
if [ "$DO_HERMES" = "1" ]; then echo "Hermes Agent:       $HOME/.hermes/skills"; fi
if [ "$DO_ANTIGRAVITY" = "1" ]; then echo "Flat AGY skills:    $HOME/.gemini/config/skills"; fi
echo ""
echo "Try:  hunt acme-test   |   cbh --help   |   agy plugin list"
