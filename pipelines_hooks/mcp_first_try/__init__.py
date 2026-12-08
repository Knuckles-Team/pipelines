"""The MCP first-try release gate (PIPE-GATES-R107).

A release of a product repository is refused unless a first-try report from the
reference-model suite passes a declared threshold on the declared profile, does
not regress against the last release, replays from the recorded transcripts
without a model, and ships as a release artifact.
"""
