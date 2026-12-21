#!/usr/bin/env bash
# Download the UCC 5G production dataset (Raca et al., ACM MMSys 2020)
# into data/raw/5G-production-dataset.
set -euo pipefail
mkdir -p data
if [ ! -d data/5Gdataset ]; then
  git clone --depth 1 https://github.com/uccmisl/5Gdataset.git data/5Gdataset
fi
mkdir -p data/raw
unzip -q -o data/5Gdataset/5G-production-dataset.zip -d data/raw
echo "Dataset ready in data/raw/5G-production-dataset"
