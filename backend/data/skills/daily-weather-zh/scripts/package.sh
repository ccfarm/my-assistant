#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SKILL_DIR"

output_dir="${1:-./dist}"
mkdir -p "$output_dir"

skill_name=$(basename "$SKILL_DIR")
version=$(grep -oP '"version"\s*:\s*"([^"]+)"' _meta.json | grep -oP '\d+\.\d+\.\d+')
package_name="${skill_name}-v${version}.skill"
output_path="${output_dir}/${package_name}"

echo "Packaging $skill_name v$version..."
echo ""

# Run validation first
if bash scripts/validate.sh; then
  echo ""
  echo "Creating package..."
  tar -czf "$output_path" \
    SKILL.md _meta.json LICENSE.txt \
    references/ scripts/ \
    --exclude='*.skill'
  echo "Package created: $output_path"
else
  echo "Validation failed. Aborting packaging."
  exit 1
fi
