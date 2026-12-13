#!/usr/bin/env bash
# Decide how much of the test suite CI runs (OPS-CI, owner request 2026-12-11; widened by OPS-CI-FAST, DR-087, owner
# answer Q1 a of 2026-12-13).
#
# Prints "records" when every changed file is a record:
#   - anything under tasks/ or docs/ (task records, architecture and decision documents, registers and their generated
#     files, *.svg drawings),
#   - anything under tools/dashboard/ (the progress dashboard generator),
#   - any Markdown file (*.md) anywhere.
# Prints "full" in every other case, when the changed files cannot be listed, and when the list is empty. A
# records-only change still runs the contract tests (registers in sync, ADR status and closure gate, shipped packages),
# the golden vectors and the dashboard generator.
#
# The list is taken over the whole repository whatever the caller's directory or git configuration: renames are listed
# as a deletion plus an addition (moving src/x.py to docs/ deletes code), file names are NUL-separated and unquoted.
#
# Usage: change_scope.sh <base-ref> [<head-ref>]   (head defaults to HEAD)
set -u
base="${1:-}"
head="${2:-HEAD}"
if [ -z "$base" ]; then echo full; exit 0; fi
case "$base/$head" in -*|*/-*) echo full; exit 0 ;; esac   # a ref never starts with "-": refuse options
if ! top="$(git rev-parse --show-toplevel 2>/dev/null)"; then echo full; exit 0; fi
list="$(mktemp)" || { echo full; exit 0; }
trap 'rm -f "$list"' EXIT
if ! git -C "$top" -c core.quotePath=false diff --no-renames --no-relative --no-ext-diff --name-only -z \
     "$base" "$head" -- > "$list" 2>/dev/null; then
  echo full; exit 0
fi
if [ ! -s "$list" ]; then echo full; exit 0; fi
while IFS= read -r -d '' f; do
  case "$f" in
    tasks/*|docs/*|tools/dashboard/*) ;;
    *.md) ;;
    *) echo full; exit 0 ;;
  esac
done < "$list"
echo records
