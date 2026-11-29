#!/usr/bin/env bash
# Fetch third-party source used from sys.path (not on PyPI for py3.11), at pinned commits.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p vendor
if [ ! -d vendor/MemoryOS ]; then
  git clone -q https://github.com/BAI-LAB/MemoryOS vendor/MemoryOS
fi
git -C vendor/MemoryOS checkout -q 587ed7755c7aed179965792830ff1b5ad9a6fa92
echo "vendor/MemoryOS @ $(git -C vendor/MemoryOS rev-parse HEAD)"
