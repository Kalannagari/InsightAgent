#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
npx --yes aws-cdk@2 destroy InsightAgent
