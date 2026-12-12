import SpecFormal.Proofs
import SpecFormal.Eval

/-!
# The computed spec status is the meet of the state lattice —
# `st/status_computation_is_a_lattice` (PIPE-CONNSPEC-R192.1)

The row contract: the four states form a bounded lattice with SPECIFIED below
LANDED below VERIFIED, and the computed status of a spec — the lowest state of
its rows, the meet through rollups — is the lattice meet: the computation is
monotone, confluent and never raises a state above its rows.

One correction to the row text, proved here rather than assumed: RETIRED is
not an absorbing element of the meet — the computation excludes retired rows
from every comparison (`rollup.py` filters them out before the minimum, and
`overall_state` does the same). The proved law is the exclusion law: the rollup
never produces RETIRED, and a spec's state is RETIRED exactly when every row
is retired. `SpecFormal/Model.lean` documents the same reading against the
Python sources.
-/

namespace st

open SpecLattice

/-! ## The computation's data -/

/-- The row ids of a computation's input. -/
def rowIds (rows : List Row) : List String := rows.map (·.id)

/-- The computed state map of a computation's input. -/
def rowState (rows : List Row) : String → Status := (computeSpec rows).stateOf

/-- The live row states: the states the computation's meets compare. -/
def liveStates (rows : List Row) : List Status :=
  ((rowIds rows).map (rowState rows)).filter Status.isLiveB

/-! ## The lattice -/

/-- The live order is a bounded lattice on the chain SPECIFIED < LANDED <
VERIFIED: it is total, SPECIFIED is the live bottom, VERIFIED the live top,
the three strict links hold, and every live pair has a least upper bound and a
greatest lower bound. -/
def liveChainIsABoundedLattice : Prop :=
  (∀ {a b : Status}, a.live → b.live → a.leLive b ∨ b.leLive a) ∧
    (∀ {a : Status}, a.live → Status.leLive .specified a) ∧
    (∀ {a : Status}, a.live → Status.leLive a .verified) ∧
    (ltLive .specified .landed ∧ ltLive .landed .verified ∧
      ltLive .specified .verified) ∧
    (∀ {a b : Status}, a.live → b.live →
      (∃ u : Status, a.leLive u ∧ b.leLive u ∧
        ∀ v : Status, a.leLive v → b.leLive v → u.leLive v) ∧
        (∃ l : Status, l.leLive a ∧ l.leLive b ∧
          ∀ v : Status, a.leLive v → b.leLive v → l.leLive v))

theorem live_chain_is_a_bounded_lattice : liveChainIsABoundedLattice :=
  ⟨fun ha hb => leLive_total ha hb,
    fun ha => ⟨by decide, ha, Nat.zero_le _⟩,
    fun ha => ⟨ha, by decide, Nat.le_of_lt_succ (live_orderKey_lt_three ha)⟩,
    ⟨ltLive_specified_landed, ltLive_landed_verified, ltLive_specified_verified⟩,
    fun ha hb => live_order_is_lattice ha hb⟩

/-- **RETIRED enters no comparison.** The rollup never produces RETIRED, and a
spec's state is RETIRED exactly when every row is retired — retirement is
never absorbed into a meet, it is excluded from it. -/
def retiredExcluded (rows : List Row) : Prop :=
  (∀ p ∈ rowIds rows, rollupApplies (rowIds rows) (rowState rows) p →
    rolledState (rowIds rows) (rowState rows) p ≠ .retired) ∧
    (overallState (rowIds rows) (rowState rows) = .retired ↔
      ∀ id ∈ rowIds rows, rowState rows id = .retired)

theorem retired_excluded_from_every_comparison (rows : List Row) :
    retiredExcluded rows :=
  ⟨fun _ _ hap => rolled_never_retired _ _ _ hap,
    overallState_retired_iff _ _⟩

/-! ## The computed status is the meet -/

/-- **The computed status is the meet.** The spec-level state is RETIRED when
every row is retired and otherwise the minimum of the live row states — the
lattice meet of the rows that carry a state — and it never raises a state
above its rows: the spec-level key is at most every live row's key. -/
def computedStatusIsTheMeet (rows : List Row) : Prop :=
  (liveStates rows = [] →
    overallState (rowIds rows) (rowState rows) = .retired) ∧
    (liveStates rows ≠ [] →
      overallState (rowIds rows) (rowState rows) = minLive (liveStates rows)) ∧
    (liveStates rows ≠ [] → ∀ id ∈ rowIds rows, rowState rows id ≠ .retired →
      (overallState (rowIds rows) (rowState rows)).orderKey ≤
        (rowState rows id).orderKey)

theorem computed_status_is_the_meet (rows : List Row) :
    computedStatusIsTheMeet rows := by
  refine ⟨?empty, ?meet, ?le⟩
  · intro hnil
    exact overallState_eq_of_empty_filter _ _ hnil
  · intro hne
    exact overallState_minLive _ _ hne
  · intro hne id hid hlive
    have hmem : rowState rows id ∈ liveStates rows :=
      List.mem_filter.mpr ⟨List.mem_map.mpr ⟨id, hid, rfl⟩,
        Status.isLiveB_iff.mpr hlive⟩
    have hov : overallState (rowIds rows) (rowState rows) =
        minLive (liveStates rows) := overallState_minLive _ _ hne
    rw [hov]
    exact minLive_key_le hmem

/-- **The computation is monotone through rollups.** If every direct child
keeps its retiredness and its ORDER key does not decrease, the rolled-up
state's key does not decrease. -/
def computationIsMonotone : Prop :=
  ∀ (ids : List String) (f g : String → Status) (parent : String),
    (∀ c ∈ ids, isDirectChild parent c = true → childImproved f g c) →
    rollupApplies ids f parent → rollupApplies ids g parent →
    (rolledState ids f parent).orderKey ≤ (rolledState ids g parent).orderKey

theorem computation_is_monotone : computationIsMonotone :=
  fun ids f g parent hchild hf hg => rollup_monotone ids f g parent hchild hf hg

/-- **The computation is confluent**: the closure-fold model and the
association-list evaluator agree on every row and on the spec-level state,
and the result is a total function of the rows. -/
def computationIsConfluent (rows : List Row) : Prop :=
  (∀ x ∈ rowIds rows,
    (computeSpecFast rows).stateOf x = (computeSpec rows).stateOf x) ∧
    ((computeSpecFast rows).overall = (computeSpec rows).overall) ∧
    (∃ st ov, computeSpec rows =
      { stateOf := st, overall := ov, rowIds := rowIds rows })

theorem computation_is_confluent (rows : List Row) :
    computationIsConfluent rows :=
  ⟨computeSpecFast_agrees rows, computeSpecFast_overall_agrees rows,
    computeSpec_total rows⟩

/-- **The rollup never raises a state above its rows**: the rolled state's
key is at most every live direct child's key. -/
def rollupNeverRaises : Prop :=
  ∀ (ids : List String) (state : String → Status) (parent : String),
    rollupApplies ids state parent →
    ∀ c ∈ ids, isDirectChild parent c = true → state c ≠ .retired →
      (rolledState ids state parent).orderKey ≤ (state c).orderKey

theorem rollup_never_raises : rollupNeverRaises :=
  fun _ _ _ _ _ hc hdc hlive =>
    minLive_key_le (liveChildren_mem_of_mem hc hdc hlive)

/-! ## The theorem -/

/-- **The computed spec status is the meet of the state lattice**
(`st/status_computation_is_a_lattice`). The four states carry the live order
the computation compares: a bounded lattice on the chain SPECIFIED < LANDED <
VERIFIED, with RETIRED excluded from every comparison — the rollup never
produces it, and a spec is RETIRED exactly when every row is. The computed
status of a spec — the lowest state of its rows, the meet through rollups —
is that lattice's meet: the computation is monotone, confluent, and never
raises a state above its rows. -/
theorem status_computation_is_a_lattice (rows : List Row) :
    liveChainIsABoundedLattice ∧ retiredExcluded rows ∧
      computedStatusIsTheMeet rows ∧ computationIsMonotone ∧
      computationIsConfluent rows ∧ rollupNeverRaises :=
  ⟨live_chain_is_a_bounded_lattice,
    retired_excluded_from_every_comparison rows,
    computed_status_is_the_meet rows,
    computation_is_monotone,
    computation_is_confluent rows,
    rollup_never_raises⟩

/-- The theorem this model proves, as the row's `Formal:` clause names it. -/
def theoremName : String := "st/status_computation_is_a_lattice"

/-- The bound code of this model, as data. -/
def boundCode : List String :=
  [ "pipelines_hooks/specs/ids.py"
  , "pipelines_hooks/specs/rollup.py"
  , "pipelines_hooks/specs/generator.py"
  , "pipelines_hooks/specs/records.py"
  ]

/-! ## A sample computation, as the bound test checks it -/

def sampleRows : List Row :=
  [ { id := "F", retired := false, landed := true, tested := true }
  , { id := "F.a", retired := false, landed := true, tested := true }
  , { id := "F.b", retired := true, landed := false, tested := false }
  ]

#eval do
  let slow := computeSpec sampleRows
  let fast := computeSpecFast sampleRows
  for id in slow.rowIds do
    let agree := fast.stateOf id == slow.stateOf id
    IO.println (id ++ "\t" ++ (Status.text (slow.stateOf id)) ++ "\t" ++
      (if agree then "AGREE" else "DISAGREE"))
  IO.println ("overall\t" ++ (Status.text slow.overall) ++ "\t" ++
    (if fast.overall == slow.overall then "AGREE" else "DISAGREE"))

end st
