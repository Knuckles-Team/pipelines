# Crypto-agility standard (crypto-agility)

This standard is the ecosystem's cryptographic-agility posture. It states which
algorithms are approved, where algorithm selection lives, what every component
must record about its cryptography, and how often the record is refreshed. The
PIPE-GATES rows `PIPE-GATES-R112` to `PIPE-GATES-R112.3` own it. The document
is the one statement; a component that names an algorithm outside it is a
finding, and the fix is the standard's selector, not an exception.

The posture is set by the published standards: NIST publishes the
post-quantum algorithm standards (FIPS 203, FIPS 204, FIPS 205), and the IETF
defines TLS 1.3 (RFC 9846) and the hybrid key agreement groups for it
(RFC 10024, building on the RFC 9954 framework). This document adopts them
without modification.

## Approved algorithm posture

### Transport

- TLS 1.3 is the preferred transport encryption. A component must offer it.
- TLS 1.2 is acceptable only where a peer cannot do TLS 1.3, and only with an
  AEAD cipher suite (AES-GCM or ChaCha20-Poly1305) and ephemeral elliptic-curve
  key exchange. No RSA key transport, no CBC suites, no static key exchange.
- A component must not carry a silent fallback below the approved floor. A
  retry that drops the hybrid groups is an attack surface (RFC 10024), so the
  negotiation either stays inside the approved set or fails.

### Key establishment

- Where peers support it, use a hybrid key exchange that combines a classical
  exchange with a post-quantum key encapsulation. For TLS 1.3 the RFC 10024
  groups are the approved mechanisms: `X25519MLKEM768` (the recommended
  group), `SecP256r1MLKEM768` and `SecP384r1MLKEM1024` for contexts that
  require the named NIST curves. The session stays confidential while either
  component algorithm remains unbroken.
- The classical floor where no hybrid group is available is X25519 or P-256 or
  P-384 ephemeral Diffie-Hellman (RFC 7748 and RFC 9846).
- The migration target is ML-KEM (FIPS 203) for key encapsulation. The hybrid
  form is the path; a ML-KEM-only suite is the destination wherever the
  protocol and the peer list allow it.

### Signatures

- The migration path to standardized post-quantum signatures is ML-DSA
  (FIPS 204) as the default and SLH-DSA (FIPS 205) as the hash-only
  alternative. SLH-DSA is the choice for contexts that must avoid lattice
  assumptions or that keep artifacts for decades.
- Hybrid key agreement alone does not authenticate a post-quantum handshake:
  the certificate signature still vouches for the transcript. Signature
  migration to ML-DSA or SLH-DSA closes that gap as certificate authorities
  and peers adopt the algorithms.
- ECDSA, Ed25519 and RSA signatures remain valid authentication during the
  migration. New signing keys are chosen from the target set first.

### Hashes and credentials

- Hashing is SHA-256 or stronger (SHA-384, SHA-512, SHA-3, SHAKE). SHA-1 and
  MD5 are never acceptable at any size.
- Credential integrity uses HMAC-SHA-256 or stronger. Password storage prefers
  Argon2id; bcrypt and scrypt are approved stopgaps; PBKDF2-HMAC-SHA-256 is
  acceptable only with at least 600000 iterations.

### Phase-out and approved stopgap sizes

| Algorithm | Use | Posture |
|---|---|---|
| TLS 1.3 (RFC 9846) | transport | preferred |
| X25519MLKEM768 (RFC 10024) | TLS 1.3 key agreement | preferred hybrid |
| SecP256r1MLKEM768, SecP384r1MLKEM1024 (RFC 10024) | TLS 1.3 key agreement | approved hybrid for FIPS-curve contexts |
| ML-KEM (FIPS 203) | key encapsulation | target |
| ML-DSA (FIPS 204) | signatures | target default |
| SLH-DSA (FIPS 205) | signatures | target alternative (hash-only) |
| X25519, P-256, P-384 ECDHE | key establishment | approved classical floor |
| ECDSA, Ed25519 | signatures | approved during migration |
| RSA | signatures, key transport | phase out; stopgap RSA-2048 minimum where migration is pending |
| SHA-1, MD5 | hashing | phase out; never acceptable |
| TLS 1.2 and below | transport | phase out; stopgap TLS 1.2 with AEAD and ECDHE where TLS 1.3 is unavailable |
| ECC below 256 bits | key establishment, signatures | phase out; stopgap P-256 minimum where migration is pending |

A stopgap is a migration state, never a destination. Every stopgap use is
recorded in the component's crypto inventory with its expiry owner.

## Where selection lives

- Algorithm selection is centralized. Each component chooses its algorithms in
  one place: one selector module or one configuration block. Consumers take
  the selector's output and never hardcode an algorithm name, curve, size or
  suite list.
- Selection is swappable without touching consumers. Replacing an algorithm
  (ECDSA to ML-DSA, a new hybrid group, a larger RSA stopgap) is a change to
  the selector and to the inventory record, never to a consumer's code.
- Where a peer negotiates, the selector offers the strongest approved
  algorithm the peer supports. It offers a phase-out algorithm only where the
  recorded peer list requires it, and the offer is recorded as a stopgap.

## Crypto inventory

Every component records its algorithms in a crypto inventory, a CBOM-style
crypto bill of materials, in four categories:

1. **Key establishment.** TLS groups, KEMs, ECDHE curves, and at-rest key
   derivation schemes.
2. **Signatures.** Artifact and code signing, message authentication,
   certificate-signature algorithms the component verifies or produces.
3. **Certificates.** Certificate chain signatures, TLS certificate keys, and
   the algorithms of the trust anchors the component ships.
4. **Credentials.** Password hashing, token signing, and API key formats.

One record per component holds: the category, the algorithm, the parameters
(size, curve, iteration count), where it is used (library or endpoint), and
the posture (preferred, approved, stopgap, or phase-out). The inventory is
derived from the component's own configuration and dependency locks and is
reviewed by a person; it is never written from memory.

## Quarterly re-inventory

- Every calendar quarter, each component re-derives its inventory from the
  tree and diffs it against the previous record.
- Every difference is classified: a new algorithm takes its posture from this
  standard; a phase-out entry without a migration note is a finding.
- The re-inventory is advisory. Findings print and never block a push, a pull
  request or a release. The inventory check enters no gate set
  (`pipelines_hooks/gate_sets.toml` lists the blocking gates only).

## Enforcement

The contract test `tests/test_crypto_agility_doc.py` proves this document
carries the mandated posture, inventory categories and cadence, and that the
repository README links it. No gate-set change accompanies this standard. A
blocking inventory gate would need its own row and a gate-set change under
review.
