#!/bin/zsh
# usage: ./run_target.sh <target_minor>   (22, 25, 26, 29 or 32)
# Needs kind, kubectl, kubectl-convert (v1.34.1) on PATH, Docker, and AWS credentials with Bedrock access.
export PATH="$PWD/tools:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")"
t=$1
./cluster.sh up $t
python3 run.py --scenarios scenarios --only-target $t --methods M0,M1,M2,M3 \
  --models us.anthropic.claude-haiku-4-5-20251001-v1:0,us.anthropic.claude-sonnet-4-5-20250929-v1:0 \
  --seeds 1 --rounds 3 --out results/t$t
./cluster.sh down $t
