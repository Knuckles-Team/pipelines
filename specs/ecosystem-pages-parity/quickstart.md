# PIPE-PAGES — Quickstart

The shortest path to see the feature work is to run the served proofs from a checkout of `pipelines`.

## Pages workflow

1. Install the test environment: `uv sync`.
2. Run the workflow and redirect proofs: `uv run pytest tests/test_pages_pipeline_contract.py tests/test_connector_pages_redirects.py`.
3. Write the redirects for a checkout: `uv run python scripts/connector_pages_redirects.py --help` lists the options.

## Canopy

1. Run the explorer proofs: `uv run pytest tests/test_architecture_explorer.py`.
2. Build the page: `uv run python scripts/architecture_explorer/build.py --help` lists the modes; `main` writes the page, the per-family detail files and `llms.txt`.

## Hooks

1. Run the hook proofs: `uv run pytest tests/hooks`.
2. Run one gate on a repository: `pipelines-hook public-surface --root <repository>`; exit 0 is clean, 1 is a finding, 2 is a gate that cannot run.

## Benchmarks, case studies and first-agent time

1. Build the benchmarks page from a receipt directory: `uv run python scripts/benchmarks_page.py --receipts <dir> --cases reference/benchmark-cases.json --out pages` (PIPE-PAGES-R105.1).
2. Check the case studies: `uv run python scripts/case_study_gate.py` (PIPE-PAGES-R126).
3. Summarize five first-agent transcripts: `uv run python scripts/time_to_first_agent.py --transcripts <dir> --previous <receipt> --out <file>` (PIPE-PAGES-R127).
