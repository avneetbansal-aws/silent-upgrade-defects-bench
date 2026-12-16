# Pilot benchmark harness (real runs)

Code, scenarios and per-run results for the pilot reported in the manuscript.

- `generate.py`, `catalog.py`: build 30 scenarios (6 per target 1.22, 1.25, 1.26, 1.29, 1.32; seed 7) with answer keys.
- `methods.py`: M0 (deprecation table plus `kubectl convert`), M1 (one shot), M2 (dry-run agent), M3 (dry-run plus live sandbox signals).
- `score.py`: scores each applied plan against the answer key on a kind cluster of the target version.
- `run.py`, `run_target.sh`, `cluster.sh`, `llm.py`: runner, one kind cluster per target, Bedrock Converse wrapper (temperature 0).
- `analyze.py`: aggregates `results/t*/runs.jsonl` into the summary tables (`results/summary.md`).
- `make_paper_tables.py`: builds the tables and Figure 2 used in the manuscript from the same files.

Not included: the `kubectl-convert` v1.34.1 binary (download it from the Kubernetes release page) and the run logs.
Model calls use temperature 0 and one seed, so the runs are one sample, not a distribution.
