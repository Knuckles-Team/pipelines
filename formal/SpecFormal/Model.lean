/-
Model of the pipelines spec-status computation.

Faithful to the reference implementation in this repository
(`pipelines_hooks/specs/`; this file models what it computes):

* `pipelines_hooks/specs/ids.py`       — `ORDER = {SPECIFIED: 0, LANDED: 1, VERIFIED: 2}`;
  the comment there states: "SPECIFIED < LANDED < VERIFIED; RETIRED is excluded from
  rollup comparisons."
* `pipelines_hooks/specs/records.py`   — `_delivery_state(row, landed, tests)`:
  a retired row is RETIRED; else landed + bound tests is VERIFIED; else landed is
  LANDED; else SPECIFIED.
* `pipelines_hooks/specs/rollup.py`    — `apply_rollup(ids, state, records)`:
  parents are processed deepest (most dots) first, stable within a depth; a RETIRED
  parent is skipped; a parent with no live (non-RETIRED) children keeps its own
  state; otherwise the parent takes the minimum ORDER key of its live children.
  `overall_state(state)`: the minimum of every non-retired state, or RETIRED when
  every row is retired.
* `pipelines_hooks/specs/generator.py` — `_spec_document` wires the three together:
  leaf records, `apply_rollup`, then `overall_state`.

Direct children: `rollup.py::_direct_children` keeps `child` when
`child.rsplit(".", 1)[0] == parent` and `"." in child[len(parent):]`. The first
clause says the part of `child` before its LAST dot equals `parent`, i.e.
`child = parent ++ "." ++ tail`; then `child[len(parent):] = "." ++ tail`, which
always contains a dot, so the second clause is implied. `isDirectChild` below
implements the equivalent first-order characterization: `child` starts with
`parent ++ "."` and the remainder holds no further dot (so a child is exactly one
ID segment deeper than its parent; `R001.2.1` is a child of `R001.2`, not of
`R001`).
-/

namespace SpecLattice

/-- The four delivery states of a requirement row. -/
inductive Status where
  | specified : Status
  | landed : Status
  | verified : Status
  | retired : Status
  deriving DecidableEq, Repr, BEq

namespace Status

/-- The wire text of a state (the strings the Python implementation writes). -/
def text : Status → String
  | .specified => "SPECIFIED"
  | .landed => "LANDED"
  | .verified => "VERIFIED"
  | .retired => "RETIRED"

/-- A retired row is excluded from every comparison in the computation. -/
def live (s : Status) : Prop := s ≠ .retired

/-- Bool form of `live`, for list filters. -/
def isLiveB (s : Status) : Bool :=
  match s with
  | .retired => false
  | _ => true

theorem isLiveB_iff {s : Status} : s.isLiveB = true ↔ s ≠ .retired := by
  cases s <;> simp [isLiveB]

/-- The ORDER of the computation (`ids.py`): SPECIFIED 0 < LANDED 1 < VERIFIED 2.
The key of a retired row is never read — `rollup.py` filters retired children out
before the minimum, and `overall_state` does the same — so its value here is
irrelevant to every result; it is set to 0 only to keep the function total. -/
def orderKey : Status → Nat
  | .specified => 0
  | .landed => 1
  | .verified => 2
  | .retired => 0

/-- The order the computation actually compares: both sides live, compared by
ORDER key. This is the only relation `min` in `rollup.py` ever sees. -/
def leLive (a b : Status) : Prop := a.live ∧ b.live ∧ a.orderKey ≤ b.orderKey

end Status

/-! ## Leaf state: `records.py::_delivery_state` -/

/-- A requirement row's evidence: the retired title, landing commits, bound tests.
Only the presence of evidence matters for the state. -/
structure Row where
  id : String
  retired : Bool
  landed : Bool
  tested : Bool
  deriving DecidableEq, Repr

/-- `records.py::_delivery_state`: retirement first; else landed with a bound test
is VERIFIED; landed alone is LANDED; else SPECIFIED. Total: every evidence
combination yields exactly one state. -/
def leafState (retired landed tested : Bool) : Status :=
  if retired then
    .retired
  else if landed && tested then
    .verified
  else if landed then
    .landed
  else
    .specified

/-! ## Direct children and the rollup: `rollup.py` -/

/-- `child` is a direct child of `parent`: `child = parent ++ "." ++ tail` with no
dot in `tail` (the equivalent of `_direct_children`'s two clauses, see module doc). -/
def isDirectChild (parent child : String) : Bool :=
  let withDot := parent.toList ++ ['.']
  let cl := child.toList
  withDot.length ≤ cl.length && withDot == cl.take withDot.length &&
    !((cl.drop withDot.length).any fun c => c == '.')

/-- The number of ID segments minus one: Python's `rid.count(".")`. -/
def dotCount (s : String) : Nat :=
  s.toList.foldl (fun n c => if c == '.' then n + 1 else n) 0

/-- One step of the minimum fold: keep `b` when its ORDER key does not exceed
the accumulator's, else keep the accumulator. On ties the later element wins;
Python's `min` keeps the first — invisible in the result, because two live
statuses with equal ORDER key are equal (`eq_of_live_orderKey` in Proofs.lean)
and retired statuses never reach the fold. -/
def stepKey (acc b : Status) : Status := if b.orderKey ≤ acc.orderKey then b else acc

/-- The minimum of a list of statuses by ORDER key: Python's
`min(live, key=ORDER.get)`. The empty-list branch keeps the function total; the
rollup guard (`rollupApplies`) guarantees the list is non-empty at every call
where the result is read. -/
def minLive (states : List Status) : Status :=
  match states with
  | [] => .specified
  | s :: rest =>
    rest.foldl stepKey s

/-- The live children of `parent` among `ids`, in `ids` order (Python's
`live = [state[child] for child in children if state[child] != "RETIRED"]`). -/
def liveChildren (ids : List String) (state : String → Status) (parent : String) : List Status :=
  ((ids.filter (fun c => isDirectChild parent c)).map state).filter Status.isLiveB

/-- The Python rollup fires for `parent` when the parent is not retired and has
at least one live child. -/
def rollupApplies (ids : List String) (state : String → Status) (parent : String) : Prop :=
  state parent ≠ .retired ∧ liveChildren ids state parent ≠ []

instance rollupApplies.decidable (ids : List String) (state : String → Status)
    (parent : String) : Decidable (rollupApplies ids state parent) := by
  unfold rollupApplies
  infer_instance

/-- The state the Python rollup assigns to `parent`: the minimum ORDER key of
the live children. -/
def rolledState (ids : List String) (state : String → Status) (parent : String) : Status :=
  minLive (liveChildren ids state parent)

/-- One `apply_rollup` iteration for `parent`, as a map update: the Python loop
mutates `state[parent]` in place when it fires, and leaves the map untouched
otherwise (retired parent, no children, or only retired children). -/
def rollupStep (ids : List String) (parent : String) (state : String → Status) :
    String → Status
  | id =>
    if rollupApplies ids state parent then
      if id = parent then rolledState ids state parent else state id
    else
      state id

/-- `apply_rollup` processes parents deepest first (`sorted(ids, key=-dots)`),
stable within a depth (Python's sort is stable). Grouping by descending depth
reproduces that order; the result does not depend on the within-depth order
because a parent's rollup reads only its direct children, each exactly one
segment deeper, and two ids at the same depth are never in a direct
parent/child relation (a direct child has exactly one more dot than its parent). -/
def byDepthDesc (ids : List String) : List String :=
  let maxD := ids.foldl (fun m s => max m (dotCount s)) 0
  (List.range (maxD + 1)).reverse.flatMap fun d => ids.filter fun s => dotCount s == d

/-- The whole `apply_rollup` pass: fold the steps over the depth-ordered ids. -/
def rollupAll (ids : List String) (state : String → Status) : String → Status :=
  (byDepthDesc ids).foldl (fun st parent => rollupStep ids parent st) state

/-! ## The spec-level state: `rollup.py::overall_state` -/

/-- The minimum of every non-retired row state, or RETIRED when every row is
retired. Python reads `state.values()`; the computation's map is total over the
row ids, so reading it through `ids` is the same set. -/
def overallState (ids : List String) (state : String → Status) : Status :=
  let live := (ids.map state).filter Status.isLiveB
  if _h : live = [] then .retired else minLive live

/-! ## The whole computation: `generator.py::_spec_document` -/

/-- The leaf state of `id` from the rows, before any rollup. -/
def leafStateOf (rows : List Row) (id : String) : Status :=
  match rows.find? (fun r => r.id == id) with
  | some r => leafState r.retired r.landed r.tested
  | none => .specified

structure SpecResult where
  stateOf : String → Status
  overall : Status
  rowIds : List String

/-- `generator.py::_spec_document`: leaf records for every row, then
`apply_rollup`, then `overall_state`. A total function of the rows: every row
receives a state, the rollup never fails, and the result is one of the four
statuses everywhere. -/
def computeSpec (rows : List Row) : SpecResult :=
  let ids := rows.map (·.id)
  let state := rollupAll ids (leafStateOf rows)
  { stateOf := state, overall := overallState ids state, rowIds := ids }

end SpecLattice
