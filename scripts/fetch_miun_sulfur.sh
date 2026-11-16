#!/bin/sh
# Fetch the Mid Sweden University multi-sensor H2S / methyl mercaptan dataset (Hussain 2023,
# doi 10.5878/7zs8-5611, CC BY 4.0, Swedish National Data Service record 2024-393) into
# data/miun_sulfur/. Checksums are the ones published in the SND record.
set -e
cd "$(dirname "$0")/.."
mkdir -p data/miun_sulfur
B=https://api.researchdata.se/dataset/2024-393/1/file/data
curl -sSL -o data/miun_sulfur/DATASET01.csv "$B/DATASET01.csv"
curl -sSL -o data/miun_sulfur/SUMMARY01.pdf "$B/SUMMARY01.pdf"
cd data/miun_sulfur
printf '%s  %s\n' 234ea1cb6ca856a9bea3eba5a8b489a8885c16f7d10d07b08fd7c5f78cce1313 DATASET01.csv \
                  036d794ab06cb0624f147bb9385d3c4fe178e88c414cbf589e96e3e9adf30a60 SUMMARY01.pdf | sha256sum -c
