#!/usr/bin/env bash
# Builds the image and runs the whole agent inside it with no API key, using saved answers
# (--claude-files). Passes only if the run inside Docker completes with exit code 0 and
# needs no answer that is not already saved.
#
#   scripts/docker-smoke-test.sh [test folder]
#
# The test folder must hold tw-pcc-6.json and files/replies/ (default: the 6-tender test of
# 30 November, runs/agent-files-test-20261130, kept locally).
set -euo pipefail
cd "$(dirname "$0")/.."
test_dir="${1:-runs/agent-files-test-20261130}"
[ -f "$test_dir/tw-pcc-6.json" ] && [ -d "$test_dir/files/replies" ] || {
    echo "FAIL: $test_dir needs tw-pcc-6.json and files/replies/" >&2; exit 1; }

echo "== build"
docker build -t tender-radar .

echo "== help (the image starts)"
docker run --rm tender-radar --help > /dev/null

echo "== full run inside Docker, answers from files, no key"
before=$(ls "$test_dir/files/requests" 2>/dev/null | wc -l)
set +e
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" tender-radar \
    --dataset "/app/$test_dir/tw-pcc-6.json" \
    --claude-files "/app/$test_dir/files" \
    --out "/app/$test_dir/docker-runs"
code=$?
set -e
after=$(ls "$test_dir/files/requests" 2>/dev/null | wc -l)

echo "== result: exit code $code; request files before $before, after $after"
if [ "$code" -ne 0 ] || [ "$after" -ne "$before" ]; then
    echo "FAIL: the run inside Docker was incomplete or asked for new answers" >&2
    exit 1
fi
latest=$(ls -d "$test_dir"/docker-runs/*/ | tail -1)
grep -q "answered from files" "$latest/report.md"
echo "PASS: report at $latest/report.md"
