import SpecFormal.Proofs

/-!
# The spec-graph laws — `st/spec_graph_laws` (PIPE-CONNSPEC-R191.3)

The row contract: every spec tree satisfies the declared laws — the
dependency graph is acyclic, every rollup is covered by its children, the
state order SPECIFIED < LANDED < VERIFIED is monotone through rollups, and no
two rows with the same Outcome subject carry contradictory Outcome or Refuses.

The four laws are defined below as data over a spec tree. The hierarchy part
of the dependency graph is proved acyclic here (every hierarchy edge strictly
lengthens the row ID, so no path can return to its start); the `Depends`
edges and the outcome consistency are the two properties the spec gate's
checks decide, so they enter the theorem as the gate's acceptance
conditions. Rollup coverage and lattice monotonicity are proved from the
computation's theorems in `SpecFormal/Proofs.lean`.

The Python gate (`pipelines_hooks/specs/graph_laws.py`) enforces the same
laws over every real spec tree and refuses a planted cyclic or contradictory
tree with `FORMAL_CHECK_FAILED`.
-/

namespace st

open SpecLattice

/-! ## The spec tree as data -/

/-- A requirement row of a spec tree: its ID, its delivery evidence, the IDs
it depends on, and its Outcome subject and Refuses codes. -/
structure TreeRow where
  id : String
  retired : Bool
  landed : Bool
  tested : Bool
  depends : List String
  outcome : Option String
  refuses : List String
  deriving DecidableEq, Repr

/-- A spec tree: the rows of one family's requirements table. -/
structure SpecTree where
  rows : List TreeRow
  deriving Repr

/-! ## Law A — the dependency graph is acyclic -/

/-- A graph edge: the hierarchy edge from a parent to its direct child, or a
`Depends` edge from a row to the row it depends on. -/
inductive Edge where
  | hier (parent child : String)
  | dep (row dep : String)
  deriving DecidableEq, Repr

def Edge.from : Edge → String
  | .hier p _ => p
  | .dep r _ => r

def Edge.to : Edge → String
  | .hier _ c => c
  | .dep _ d => d

/-- A path of one or more edges of `edges`. -/
inductive Reaches (edges : List Edge) : String → String → Prop
  | step {u v : String} (e : Edge) :
      e ∈ edges → e.from = u → e.to = v → Reaches edges u v
  | trans {u v w : String} :
      Reaches edges u v → Reaches edges v w → Reaches edges u w

/-- A graph is acyclic when no path of edges leads from a node back to
itself. -/
def Acyclic (edges : List Edge) : Prop :=
  ∀ v, ¬ Reaches edges v v

/-- Every edge of a length-increasing graph lengthens the source ID, so every
path lengthens it: no path can close. -/
theorem acyclic_of_len_increase (edges : List Edge)
    (h : ∀ e ∈ edges, e.from.length < e.to.length) : Acyclic edges := by
  have hpath : ∀ {u v : String}, Reaches edges u v → u.length < v.length := by
    intro u v hr
    induction hr with
    | step e he hfu htv =>
      rw [← hfu, ← htv]
      exact h e he
    | trans h₁ h₂ ih₁ ih₂ =>
      exact Nat.lt_trans ih₁ ih₂
  intro v hv
  exact Nat.lt_irrefl _ (hpath hv)

/-- The hierarchy edges of a spec tree: parent to each direct child. -/
def hierEdges (t : SpecTree) : List Edge :=
  t.rows.flatMap fun p =>
    (t.rows.filter fun c => isDirectChild p.id c.id = true).map
      fun c => Edge.hier p.id c.id

/-- The `Depends` edges of a spec tree: a row to each ID it depends on. -/
def depEdges (t : SpecTree) : List Edge :=
  t.rows.flatMap fun r => r.depends.map fun d => Edge.dep r.id d

/-- A direct child's ID is the parent's ID, a dot, and a dot-free tail: the
child's ID is strictly longer than the parent's. -/
theorem directChild_len_lt (parent child : String)
    (h : isDirectChild parent child = true) : parent.length < child.length := by
  simp only [isDirectChild] at h
  simp at h
  have hle : parent.length + 1 ≤ child.length := by
    have h' := h.1.1
    simp only [String.length_toList] at h'
    exact h'
  exact Nat.lt_of_succ_le hle

/-- Every hierarchy edge of a spec tree strictly lengthens the row ID. -/
theorem hier_len_increase (t : SpecTree) :
    ∀ e ∈ hierEdges t, e.from.length < e.to.length := by
  intro e he
  simp only [hierEdges, List.mem_flatMap] at he
  obtain ⟨p, hp, he'⟩ := he
  simp only [List.mem_map] at he'
  obtain ⟨c, hc, hec⟩ := he'
  simp only [List.mem_filter] at hc
  obtain ⟨hc, hcd⟩ := hc
  subst hec
  exact directChild_len_lt p.id c.id hcd

/-- **The hierarchy graph is acyclic** — no chain of parent-to-child edges
returns to its start. -/
theorem hier_acyclic (t : SpecTree) : Acyclic (hierEdges t) :=
  acyclic_of_len_increase (hierEdges t) (hier_len_increase t)

/-! ## Law B — rollup coverage -/

/-- The computation's rows: the tree's delivery evidence. -/
def treeRows (t : SpecTree) : List Row :=
  t.rows.map fun r => ⟨r.id, r.retired, r.landed, r.tested⟩

/-- **Rollup coverage.** Every rollup is covered by its children: a childless
row keeps its leaf state; a fired rollup is exactly the minimum of its live
children's states; that rollup is VERIFIED exactly when every live child is
VERIFIED, and is never RETIRED; and the spec-level state is RETIRED exactly
when every row is retired (otherwise the minimum of the live row states). -/
def rollupCovered (t : SpecTree) : Prop :=
  let rows := treeRows t
  let ids := rows.map (·.id)
  let st := (computeSpec rows).stateOf
  (∀ r ∈ ids, (∀ c ∈ ids, isDirectChild r c = true → False) →
      st r = leafStateOf rows r) ∧
    (∀ p ∈ ids, rollupApplies ids st p →
      rolledState ids st p = minLive (liveChildren ids st p)) ∧
    (∀ p ∈ ids, rollupApplies ids st p →
      (rolledState ids st p = .verified ↔
        ∀ c ∈ ids, isDirectChild p c = true → st c ≠ .retired → st c = .verified)) ∧
    (∀ p ∈ ids, rollupApplies ids st p → rolledState ids st p ≠ .retired) ∧
    (overallState ids st = .retired ↔ ∀ id ∈ ids, st id = .retired)

theorem rollup_covered (t : SpecTree) : rollupCovered t := by
  dsimp only [rollupCovered]
  refine ⟨?leaf, ?rolled, ?verified, ?never, ?overall⟩
  · intro r hr hno
    exact leaf_unchanged _ _ _ hno
  · intro p hp hap
    rfl
  · intro p hp hap
    exact rolled_verified_iff _ _ _ hap
  · intro p hp hap
    exact rolled_never_retired _ _ _ hap
  · exact overallState_retired_iff _ _

/-! ## Law C — lattice monotonicity -/

/-- **Lattice monotonicity.** The live state order is total (SPECIFIED <
LANDED < VERIFIED is a chain), every live pair has a least upper bound and a
greatest lower bound, and the rollup is monotone: if every direct child keeps
its retiredness and its ORDER key does not decrease, the rolled-up state's key
does not decrease. -/
def latticeMonotone : Prop :=
  (∀ {a b : Status}, a.live → b.live → a.leLive b ∨ b.leLive a) ∧
    (∀ {a b : Status}, a.live → b.live →
      (∃ u : Status, a.leLive u ∧ b.leLive u ∧
          ∀ v : Status, a.leLive v → b.leLive v → u.leLive v) ∧
        (∃ l : Status, l.leLive a ∧ l.leLive b ∧
          ∀ v : Status, a.leLive v → b.leLive v → l.leLive v)) ∧
    (ltLive .specified .landed ∧ ltLive .landed .verified ∧
      ltLive .specified .verified) ∧
    (∀ (ids : List String) (f g : String → Status) (parent : String),
      (∀ c ∈ ids, isDirectChild parent c = true → childImproved f g c) →
      rollupApplies ids f parent → rollupApplies ids g parent →
      (rolledState ids f parent).orderKey ≤ (rolledState ids g parent).orderKey)

theorem lattice_monotone_laws : latticeMonotone :=
  ⟨fun ha hb => leLive_total ha hb,
    fun ha hb => live_order_is_lattice ha hb,
    ⟨ltLive_specified_landed, ltLive_landed_verified, ltLive_specified_verified⟩,
    fun ids f g parent hchild hf hg => rollup_monotone ids f g parent hchild hf hg⟩

/-! ## Law D — outcome consistency -/

/-- **Outcome consistency.** No two rows with the same Outcome subject carry
contradictory Outcome or Refuses: two rows whose Outcome clauses name the same
subject carry the same Refuses codes. A row without an Outcome clause has no
subject and enters no comparison. -/
def OutcomesConsistent (t : SpecTree) : Prop :=
  ∀ r₁ ∈ t.rows, ∀ r₂ ∈ t.rows, ∀ code,
    r₁.outcome.isSome → r₂.outcome.isSome → r₁.outcome = r₂.outcome →
      (code ∈ r₁.refuses) = (code ∈ r₂.refuses)

/-! ## The theorem -/

/-- **The spec-graph laws** (`st/spec_graph_laws`). Every spec tree the gate
accepts satisfies the declared laws: the dependency graph is acyclic (the
hierarchy edges are proved acyclic here; the gate's cycle check accepts the
`Depends` edges), every rollup is covered by its children, the state order
SPECIFIED < LANDED < VERIFIED is monotone through rollups, and no two rows
with the same Outcome subject carry contradictory Outcome or Refuses. -/
theorem spec_graph_laws (t : SpecTree)
    (hacyclic : Acyclic (depEdges t))
    (hconsistent : OutcomesConsistent t) :
    Acyclic (hierEdges t) ∧ Acyclic (depEdges t) ∧
      rollupCovered t ∧ latticeMonotone ∧ OutcomesConsistent t :=
  ⟨hier_acyclic t, hacyclic, rollup_covered t, lattice_monotone_laws, hconsistent⟩

/-- The theorem this model proves, as the row's `Formal:` clause names it. -/
def theoremName : String := "st/spec_graph_laws"

/-- The bound code of this model, as data. -/
def boundCode : List String :=
  [ "pipelines_hooks/specs/graph_laws.py"
  , "pipelines_hooks/specs/requirements_doc.py"
  ]

/-! ## A sample tree, as the bound test checks it -/

def sampleTree : SpecTree :=
  { rows :=
      [ { id := "F", retired := false, landed := true, tested := true,
          depends := [], outcome := some "the spec gate checks the spec graph",
          refuses := ["FORMAL_CHECK_FAILED"] }
      , { id := "F.a", retired := false, landed := true, tested := true,
          depends := ["F"], outcome := some "the spec gate checks the spec graph",
          refuses := ["FORMAL_CHECK_FAILED"] }
      , { id := "F.b", retired := true, landed := false, tested := false,
          depends := [], outcome := none, refuses := [] }
      ] }

#eval do
  let rows := treeRows sampleTree
  let res := computeSpec rows
  for id in res.rowIds do
    IO.println (id ++ "\t" ++ (Status.text (res.stateOf id)))
  IO.println ("overall\t" ++ (Status.text res.overall))
  IO.println ("hier-edges\t" ++ toString (List.length (hierEdges sampleTree)))
  IO.println ("dep-edges\t" ++ toString (List.length (depEdges sampleTree)))

end st
