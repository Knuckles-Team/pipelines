"""The pinned resolver and the fleet theme contract (PIPE-PAGES-R071.1, R071.5).

Every test here is network-free: the package payload is the fabricated
fixture tarball and the opener seam serves it. The real registry fetch and
its drift proof live in the Pages workflows.
"""

import io
import json
import tarfile
import tempfile
from pathlib import Path

import pytest

from scripts import pages_tokens
from tests import theme_fixture


# spec: PIPE-PAGES-R071.1
def test_the_lock_pins_the_package_and_the_dark_block_is_reexpressed():
    lock = pages_tokens.load_lock()
    assert lock["package"] == "@knuckles-team/arbora-design-tokens"
    assert lock["version"] == "0.1.0"
    assert lock["tarball"].startswith("https://registry.npmjs.org/")
    assert lock["tarball"].endswith(".tgz")
    assert lock["integrity"].startswith("sha512-")
    # A loose pin is refused in every position.
    for bad in (
        {"version": "0.1"},
        {"version": "latest"},
        {"tarball": "https://example.invalid/package.tgz"},
        {"integrity": "sha1-abc"},
        {"integrity": ""},
        {"package": ""},
    ):
        loose = theme_fixture.lock(b"payload", **bad)
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "lock.json"
            lock_path.write_text(json.dumps(loose), encoding="utf-8")
            with pytest.raises(pages_tokens.TokenError):
                pages_tokens.load_lock(lock_path)
    # The dark block is re-expressed under both selectors, values untouched.
    out = pages_tokens.theme_css(theme_fixture.FIXTURE_CSS, version="0.1.0")
    assert ":root{--background:#e9ede5;--foreground:#111111;" in out
    assert ':root[data-theme="dark"]{--background:#121c17;--foreground:#f1f5eb;' in out
    assert "@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--background:#121c17;" in out
    # The fixture's dark colour surface rides along, values untouched.
    assert "--muted-foreground:#c2d2bd;" in out
    assert "--status-info:#a8d3e8;" in out
    assert "--motion-ease:cubic-bezier(0.2, 0, 0, 1);" in out
    assert f"/* {theme_fixture.PACKAGE} 0.1.0: verified against the lock" in out


# spec: PIPE-PAGES-R071.1
def test_fetch_extracts_the_token_css_from_the_tarball():
    payload = theme_fixture.tarball()
    lock = theme_fixture.lock(payload)
    downloaded = pages_tokens.fetch_payload(lock, opener=theme_fixture.opener(payload))
    assert downloaded == payload
    css, tokens = pages_tokens.extract_tokens(payload, integrity=lock["integrity"])
    assert "--background: #e9ede5;" in css
    assert tokens["color"]["ring"]["$value"] == "#173f4d"
    # The whole pipeline from the lock to the emitted blocks, offline.
    block = pages_tokens.token_css(lock, opener=theme_fixture.opener(payload))
    assert ':root[data-theme="dark"]{' in block
    explorer = pages_tokens.explorer_theme_css(lock, opener=theme_fixture.opener(payload))
    assert explorer.count(":root{") == 2
    assert "--node-top:rgb(" in explorer
    assert "/* canopy palette derived from" in explorer


# spec: PIPE-PAGES-R071.5
def test_a_tampered_tarball_or_an_unparsable_package_fails_the_fetch():
    payload = theme_fixture.tarball()
    lock = theme_fixture.lock(payload)
    # One flipped byte fails the pinned integrity before any parsing.
    tampered = bytearray(payload)
    tampered[200] ^= 0xFF
    with pytest.raises(pages_tokens.TokenError, match="pinned integrity"):
        pages_tokens.extract_tokens_css(bytes(tampered), integrity=lock["integrity"])
    # A package without the token CSS member is refused, never read blind.
    no_css = theme_fixture.tarball(members=("tokens.json",))
    with pytest.raises((pages_tokens.TokenError, KeyError)):
        pages_tokens.extract_tokens_css(no_css, integrity=theme_fixture.integrity(no_css))
    # A token JSON that does not parse, or holds no colours, is refused too.
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        data = b"{not json"
        info = tarfile.TarInfo("package/tokens.json")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    broken = buffer.getvalue()
    with pytest.raises(pages_tokens.TokenError, match="does not parse"):
        pages_tokens.extract_tokens_json(broken, integrity=theme_fixture.integrity(broken))
    empty = theme_fixture.tarball(tokens={"spacing": {}})
    with pytest.raises(pages_tokens.TokenError, match="no colour section"):
        pages_tokens.extract_tokens_json(empty, integrity=theme_fixture.integrity(empty))
    # An unparsable CSS block is refused, never silently dropped.
    with pytest.raises(pages_tokens.TokenError):
        pages_tokens.theme_css(":root { --broken\n", version="0.1.0")
    with pytest.raises(pages_tokens.TokenError):
        pages_tokens.theme_css(":root { --a: 1; }\n", version="0.1.0")
    # A derivation over a package whose tokens carry no dark variants refuses
    # instead of quietly reusing light values in the dark theme.
    light_only = {
        section: {
            name: {"$type": entry.get("$type", "color"), "$value": entry["$value"]} for name, entry in entries.items()
        }
        for section, entries in theme_fixture.FIXTURE_TOKENS.items()
    }
    light_only_package = theme_fixture.tarball(tokens=light_only)
    _, stripped = pages_tokens.extract_tokens(light_only_package, integrity=theme_fixture.integrity(light_only_package))
    with pytest.raises(pages_tokens.TokenError, match="no dark value"):
        pages_tokens.derive_canopy(stripped)
