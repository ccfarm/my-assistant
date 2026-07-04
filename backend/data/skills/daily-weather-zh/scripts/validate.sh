#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SKILL_DIR"

errors=0

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

check() {
  local desc="$1"
  local cmd="$2"
  if eval "$cmd" 2>/dev/null; then
    echo -e "  ${GREEN}✓${NC} $desc"
  else
    echo -e "  ${RED}✗${NC} $desc"
    errors=$((errors + 1))
  fi
}

echo "Validating daily-weather-zh skill..."
echo ""

echo "--- Required Files ---"
check "SKILL.md exists"          "test -f SKILL.md"
check "_meta.json exists"        "test -f _meta.json"
check "LICENSE.txt exists"       "test -f LICENSE.txt"

echo ""
echo "--- SKILL.md Validation ---"
check "Has frontmatter (name)"   "head -5 SKILL.md | grep -q '^name:'"
check "Has description"          "head -5 SKILL.md | grep -q '^description:'"
check "Description is English"   "head -5 SKILL.md | grep -qP '^description: \"[A-Za-z]'"
check "Has Use when triggers"    "grep -q 'Use when:' SKILL.md"
check "Under 300 lines"          "[ $(wc -l < SKILL.md) -le 300 ]"

echo ""
echo "--- _meta.json Validation ---"
if command -v python3 &>/dev/null; then
  check "Valid JSON"             "python3 -c 'import json; json.load(open(\"_meta.json\"))'"
elif command -v node &>/dev/null; then
  check "Valid JSON"             "node -e 'JSON.parse(require(\"fs\").readFileSync(\"_meta.json\",\"utf8\"))'"
else
  echo -e "  ${YELLOW}⚠${NC} Skipping JSON validation (no python3/node)"
fi
check "Has name field"           "grep -q '\"name\":' _meta.json"
check "Has version field"        "grep -q '\"version\":' _meta.json"
check "Has tags with latest"     "grep -q '\"latest\"' _meta.json"

echo ""
echo "--- Directory Structure ---"
check "No README.md"             "test ! -f README.md"
check "No CHANGELOG.md"          "test ! -f CHANGELOG.md"
check "References dir exists"    "test -d references"
check "City IDs reference"       "test -f references/city-ids.md"
check "Weather conditions ref"   "test -f references/weather-conditions.md"

# Check for duplicate city IDs
if command -v grep &>/dev/null; then
  dupes=$(grep -oP '\|\s*\d{9}\s*\|' references/city-ids.md 2>/dev/null | grep -oP '\d{9}' | sort | uniq -d)
  if [ -n "$dupes" ]; then
    echo -e "  ${RED}✗${NC} Duplicate city IDs found:"
    echo "$dupes" | sed 's/^/       /'
    errors=$((errors + 1))
  else
    echo -e "  ${GREEN}✓${NC} No duplicate city IDs"
  fi
fi

echo ""
echo "--- Name Consistency ---"
dir_name=$(basename "$SKILL_DIR")
meta_name=$(grep -oP '"name"\s*:\s*"([^"]+)"' _meta.json 2>/dev/null | grep -oP '"[^"]+"$' | tr -d '"')
frontmatter_name=$(grep -oP '^name:\s*\S+' SKILL.md 2>/dev/null | head -1 | awk '{print $2}')
check "Dir name matches _meta.json ($dir_name == $meta_name)" "[ '$dir_name' = '$meta_name' ]"
check "Dir name matches frontmatter ($dir_name == $frontmatter_name)" "[ '$dir_name' = '$frontmatter_name' ]"

echo ""
if [ "$errors" -eq 0 ]; then
  echo -e "${GREEN}All checks passed!${NC}"
else
  echo -e "${RED}$errors check(s) failed${NC}"
fi
exit "$errors"
