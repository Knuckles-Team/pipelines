# Contract: harness plugin install lines on Canopy

Provider: arbora ARBORA-HARNESS-PLUGINS-R018.1
Consumer: pipelines PIPE-PAGES-R064

Canopy names each published harness plugin package and its install command. Arbora owns the package names. Canopy holds a constant copy that changes only when arbora adds or renames a package.

## Wire shape

One entry per harness, in `PLUGINS` in `scripts/architecture_explorer/build.py`:

```python
PLUGINS = (
    ("Claude Code", "@knuckles-team/arbora-plugin-claude-code", "<install command>"),
    ("opencode", "@knuckles-team/arbora-plugin-opencode", "<install command>"),
)
```

The header renders each entry as one line: harness name, package name linked to its npm page, then the install command in inline code.

## Refusal codes

- None at runtime. A package name that is not published on npm is a build finding of the Canopy test, which checks each name against the arbora rows of R018.1.

## Authoritative types

- Provider: arbora `arbora/harness_plugins/cli.py::package_command` (`ARBORA-HARNESS-PLUGINS-R018.1`).
- Consumer: pipelines `scripts/architecture_explorer/build.py` `PLUGINS` and `llms_txt`.

## Test vectors

- Consumer: `tests/test_architecture_explorer.py::test_header_and_llms_txt_list_each_harness_plugin` (planned).
- Provider: `tests/harness_plugins/test_package.py::test_package_holds_the_tree_version_and_digest_only` in the arbora repository (planned).
