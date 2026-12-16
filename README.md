# silent-upgrade-defects-bench

Code, scenarios and results for the pilot benchmark in "Silent Upgrade Defects: Benchmarking LLM Agents for Kubernetes Platform Upgrades with Sandbox Verification".

The question: when an LLM agent rewrites Kubernetes manifests for a version upgrade, the API server may accept the result even though the behaviour has changed. This repository measures accepted versus correct plans.

## Layout

- `pilot-bench/` holds the real pilot: the harness (`generate.py`, `catalog.py`, `methods.py`, `score.py`, `run.py`, `run_target.sh`, `cluster.sh`, `llm.py`, `kube.py`, `analyze.py`, `make_paper_tables.py`), the 30 scenarios with answer keys (`scenarios/`), and the per-run results (`results/`, summary in `results/summary.md`). See `pilot-bench/README.md`.
- `Simulation-and-results/` holds the synthetic simulation used in the appendix: script, parameters and outputs. Every probability there is an assumed parameter, so it is not pilot data. See `Simulation-and-results/simulation_README.md`.

## Requirements

- Docker and kind, one kind cluster per target version (1.22, 1.25, 1.26, 1.29, 1.32).
- Python 3 with boto3 for the Amazon Bedrock Converse calls.
- `kubectl-convert` v1.34.1. The 56 MB binary is not included. Download it from the Kubernetes release page (https://kubernetes.io/releases/download/) and place it on your PATH.

## Notes

- Model calls use temperature 0 and one seed, so the runs are one sample, not a distribution.
- The scenario manifests are synthetic. A generator made them to resemble typical production manifests. They were not downloaded from public sources and were not taken from any client.
- Run logs are not included.

## Licence

Code: MIT. Scenarios, answer keys and results: CC BY 4.0. See `LICENSE`.
