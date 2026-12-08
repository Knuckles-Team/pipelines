# PIPE-DESIGN — Data model

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Entities

### Token source

One tracked JSON file at `templates/design-language/tokens.json` (planned). Fields: `schema` (string, the format marker), `groups` (object holding the eight token groups), `meta` (object with the `updated` date). No secret-bearing field exists.

### Token group

One of eight named groups: `color`, `type`, `spacing`, `material`, `motion`, `floors`, `fallback`, `state`. Every group holds concrete values. No group is optional, and no placeholder value is allowed.

### Token entry

One named value inside a group. A color entry holds hex values and a light/dark pair where the token has modes. A motion entry holds a duration in milliseconds and one easing. A material level entry holds blur, fill alpha, elevation and edge tokens. A floors entry holds a ratio minimum and one rule. A fallback entry holds a medium trigger and the fallback artifact kind.

### Material level

Exactly three levels: `chrome`, `control`, `reading`. Each names a backdrop blur, a fill alpha, an elevation and a hairline edge with a top highlight. A surface uses exactly one level. A layered surface stays translucent. A fill alpha never exceeds its level alpha.

### Motion scale

One fast, one context and one panel duration plus one easing. The press feedback (scale 0.97, spring-back within 180 ms) and the reduced-motion rule are entries of the scale, not separate systems.

### Surface artifact

The native token artifact of one surface: CSS custom properties (overstory, pages theme, explorer template), a palette table (tuig), a generated colors module (axil), or DOM chrome (arbora-city, deferred). Each artifact derives from the token source. No artifact copies another surface's artifact.

### Seam

One provider/consumer pair of rows across two repositories, recorded as one contract document. Three seams exist today (overstory, tuig, axil); the city seam is deferred with its surface.

## Relations

- The token source contains exactly the eight token groups; each group contains token entries.
- Each surface artifact derives from the token source; the sync script and the conformance gate compare artifact values with source values.
- Each seam names one provider row and one consumer row; the contract document names both.
- Surface artifacts reference material levels; surface motion artifacts reference motion scale entries.
