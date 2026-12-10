#!/usr/bin/env bash
# Decide how much of the test suite CI runs (OPS-CI, owner request 2026-12-11).
#
# Prints "records" when every changed file is a record: task records (tasks/), architecture and decision documents
# (docs/, including the registers and their generated files) or a Markdown file at the repository root. Prints "full"
# in every other case, and also when the changed files cannot be listed. A records-only change still runs the contract
# tests (registers in sync, ADR status and closure gate, shipped packages) and the golden vectors.
#
# Usage: change_scope.sh <base-ref> [<head-ref>]   (head defaults to HEAD)
set -u
base="${1:-}"
head="${2:-HEAD}"
if [ -z "$base" ]; then echo full; exit 0; fi
if ! files="$(git diff --name-only "$base" "$head" 2>/dev/null)"; then echo full; exit 0; fi
if [ -z "$files" ]; then echo full; exit 0; fi
while IFS= read -r f; do
  case "$f" in
    tasks/*|docs/*) ;;
    */*) echo full; exit 0 ;;
    *.md) ;;
    *) echo full; exit 0 ;;
  esac
done <<< "$files"
echo records
