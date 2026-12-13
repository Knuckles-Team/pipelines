"""The shared formal-verification mechanism: the toolchain pin, the proof registry and the touched-proof gate.

The pin schema (``formal/toolchain.toml``) and the gate design follow
MEDULLA-FORMAL-VERIFICATION-R001.1/R001.2, which every repository reuses; the
pipelines spec-status rows (PIPE-CONNSPEC-R191/R192) are the rows this
mechanism serves in this repository.

The gate spawns the pinned ``lake``/``lean`` binaries under the pin's own
elan home. That spawn is this repository's own proof check — its pre-push
hook and its reusable CI workflow — not a product build crossing the
engine's lean boundary: nothing here builds an engine artifact, and the
spawn runs only inside the gate's own check budget.
"""
