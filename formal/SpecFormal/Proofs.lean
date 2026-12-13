import SpecFormal.Model

/-!
# Proofs about the spec-status computation

The lattice and safety laws, proved for the model in `SpecFormal/Model.lean`
(which mirrors the implementation in `pipelines_hooks/specs/`; the proofs are
core-only, so a check needs no library cache):

1. **The order is a lattice.** The relation the computation compares — live
   statuses ordered by `ORDER` key — is a total order on the chain
   SPECIFIED < LANDED < VERIFIED, hence a lattice: every live pair has a least
   upper bound and a greatest lower bound (`live_order_is_lattice`).
2. **Rollup is monotone.** If every direct child keeps its retiredness and its
   ORDER key does not decrease, the rolled-up state's key does not decrease
   (`rollup_monotone`). The retiredness hypothesis cannot be dropped:
   `rollup_monotone_needs_retiredness_preservation` exhibits f, g where every
   child is one-sidedly improved yet the rollup gets strictly worse when a
   retired child is un-retired.
3. **VERIFIED iff all non-retired children are** (`rolled_verified_iff`).
4. **The computation is total** (`computeSpec_total`), and safely so: the rollup
   never invents RETIRED (`rolled_never_retired`), never rewrites a childless
   row (`leaf_unchanged`), and the spec-level state is RETIRED exactly when
   every row is retired (`overallState_retired_iff`).
-/

namespace SpecLattice

open Status

/-! ## 0. ORDER facts -/

theorem orderKey_specified : orderKey (.specified : Status) = 0 := rfl
theorem orderKey_landed : orderKey (.landed : Status) = 1 := rfl
theorem orderKey_verified : orderKey (.verified : Status) = 2 := rfl

/-- On live statuses the ORDER key determines the state: equal keys force equal
statuses (this is what makes the fold's tie-breaking invisible). -/
theorem eq_of_live_orderKey {a b : Status} (ha : a.live) (hb : b.live)
    (h : orderKey a = orderKey b) : a = b := by
  rcases a with _ | _ | _ | _ <;> rcases b with _ | _ | _ | _ <;>
    simp_all [orderKey, live] <;> omega

theorem live_orderKey_lt_three {a : Status} (ha : a.live) : orderKey a < 3 := by
  rcases a with _ | _ | _ | _ <;> simp_all [orderKey]

theorem eq_verified_of_live_orderKey {s : Status} (hs : s.live)
    (h : orderKey s = 2) : s = .verified := by
  rcases s with _ | _ | _ | _ <;> simp_all [orderKey]

/-! ## 1. The order the computation compares is a lattice -/

/-- Strict delivery order: both live, ordered by ORDER key, not conversely. -/
def ltLive (a b : Status) : Prop := a.leLive b ∧ ¬b.leLive a

instance decidableLive (s : Status) : Decidable (s.live) := by
  unfold live
  infer_instance

instance decidableLeLive (a b : Status) : Decidable (a.leLive b) := by
  unfold leLive
  infer_instance

instance decidableLtLive (a b : Status) : Decidable (ltLive a b) := by
  unfold ltLive
  infer_instance

theorem leLive_refl {a : Status} (ha : a.live) : a.leLive a :=
  ⟨ha, ha, Nat.le_refl _⟩

theorem leLive_antisymm {a b : Status} (h₁ : a.leLive b) (h₂ : b.leLive a) : a = b :=
  eq_of_live_orderKey h₁.1 h₂.1 (Nat.le_antisymm h₁.2.2 h₂.2.2)

theorem leLive_trans {a b c : Status} (h₁ : a.leLive b) (h₂ : b.leLive c) : a.leLive c :=
  ⟨h₁.1, h₂.2.1, Nat.le_trans h₁.2.2 h₂.2.2⟩

theorem leLive_total {a b : Status} (ha : a.live) (hb : b.live) :
    a.leLive b ∨ b.leLive a :=
  (Nat.le_total (orderKey a) (orderKey b)).imp
    (fun h => ⟨ha, hb, h⟩) (fun h => ⟨hb, ha, h⟩)

/-- The chain the computation compares: SPECIFIED < LANDED < VERIFIED. -/
theorem ltLive_specified_landed : ltLive .specified .landed := by decide
theorem ltLive_landed_verified : ltLive .landed .verified := by decide
theorem ltLive_specified_verified : ltLive .specified .verified := by decide

/-- Least upper bound of a live pair: the larger of the two. -/
def liveSup (a b : Status) : Status := if a.leLive b then b else a

/-- Greatest lower bound of a live pair: the smaller of the two. -/
def liveInf (a b : Status) : Status := if a.leLive b then a else b

theorem liveSup_isLUB {a b : Status} (ha : a.live) (hb : b.live) :
    a.leLive (liveSup a b) ∧ b.leLive (liveSup a b) ∧
      ∀ u, a.leLive u → b.leLive u → (liveSup a b).leLive u := by
  by_cases h : a.leLive b
  · have e : liveSup a b = b := by simp [liveSup, h]
    rw [e]
    exact ⟨h, leLive_refl hb, fun _ _ hbU => hbU⟩
  · have hba : b.leLive a := (leLive_total ha hb).resolve_left h
    have e : liveSup a b = a := by simp [liveSup, h]
    rw [e]
    exact ⟨leLive_refl ha, hba, fun _ haU _ => haU⟩

theorem liveInf_isGLB {a b : Status} (ha : a.live) (hb : b.live) :
    (liveInf a b).leLive a ∧ (liveInf a b).leLive b ∧
      ∀ v, a.leLive v → b.leLive v → (liveInf a b).leLive v := by
  by_cases h : a.leLive b
  · have e : liveInf a b = a := by simp [liveInf, h]
    rw [e]
    exact ⟨leLive_refl ha, h, fun _ haU _ => haU⟩
  · have hba : b.leLive a := (leLive_total ha hb).resolve_left h
    have e : liveInf a b = b := by simp [liveInf, h]
    rw [e]
    exact ⟨hba, leLive_refl hb, fun _ _ hbV => hbV⟩

/-- **The order is a lattice.** For every pair of live statuses there is a
least upper bound and a greatest lower bound. (In the three-status chain the
sup and inf of a pair are its two members; RETIRED is excluded from every
comparison by the implementation, which is exactly why the exclusion is part
of the model.) -/
theorem live_order_is_lattice {a b : Status} (ha : a.live) (hb : b.live) :
    (∃ u, a.leLive u ∧ b.leLive u ∧ ∀ v, a.leLive v → b.leLive v → u.leLive v) ∧
      (∃ l : Status, l.leLive a ∧ l.leLive b ∧ ∀ v, a.leLive v → b.leLive v → l.leLive v) :=
  ⟨⟨liveSup a b, (liveSup_isLUB ha hb).1, (liveSup_isLUB ha hb).2.1,
      (liveSup_isLUB ha hb).2.2⟩,
    ⟨liveInf a b, (liveInf_isGLB ha hb).1, (liveInf_isGLB ha hb).2.1,
      (liveInf_isGLB ha hb).2.2⟩⟩

/-! ## 2. The minimum fold: bounds, membership, tie-breaking -/

theorem stepKey_le_left (acc b : Status) : (stepKey acc b).orderKey ≤ acc.orderKey := by
  by_cases h : b.orderKey ≤ acc.orderKey
  · have e : stepKey acc b = b := by simp [stepKey, h]
    rw [e]
    exact h
  · have e : stepKey acc b = acc := by simp [stepKey, h]
    rw [e]
    exact Nat.le_refl _

theorem stepKey_le_right (acc b : Status) : (stepKey acc b).orderKey ≤ b.orderKey := by
  by_cases h : b.orderKey ≤ acc.orderKey
  · have e : stepKey acc b = b := by simp [stepKey, h]
    rw [e]
    exact Nat.le_refl _
  · have e : stepKey acc b = acc := by simp [stepKey, h]
    rw [e]
    omega

theorem stepKey_mem (acc b : Status) (l : List Status) :
    stepKey acc b ∈ acc :: b :: l := by
  by_cases h : b.orderKey ≤ acc.orderKey
  · have e : stepKey acc b = b := by simp [stepKey, h]
    rw [e]
    simp
  · have e : stepKey acc b = acc := by simp [stepKey, h]
    rw [e]
    simp

/-- The fold result never exceeds the initial accumulator's key. -/
theorem fold_stepKey_le_init (l : List Status) (acc : Status) :
    (l.foldl stepKey acc).orderKey ≤ acc.orderKey := by
  induction l generalizing acc with
  | nil => exact Nat.le_refl _
  | cons u us ih =>
    rw [List.foldl_cons]
    exact Nat.le_trans (ih (stepKey acc u)) (stepKey_le_left acc u)

/-- The fold result never exceeds any element of the folded list's key. -/
theorem fold_stepKey_le_mem (l : List Status) :
    ∀ (acc s : Status), s ∈ l → (l.foldl stepKey acc).orderKey ≤ s.orderKey := by
  induction l with
  | nil => intro acc s hs; cases hs
  | cons u us ih =>
    intro acc s hs
    rw [List.foldl_cons]
    rcases List.mem_cons.mp hs with hsu | hs
    · rw [hsu]
      exact Nat.le_trans (fold_stepKey_le_init us (stepKey acc u)) (stepKey_le_right acc u)
    · exact ih (stepKey acc u) s hs

/-- The fold result is always the initial accumulator or one of the list's
elements. -/
theorem fold_stepKey_mem (l : List Status) : ∀ acc, l.foldl stepKey acc ∈ acc :: l := by
  induction l with
  | nil => intro acc; simp
  | cons u us ih =>
    intro acc
    rw [List.foldl_cons]
    have h := ih (stepKey acc u)
    rcases List.mem_cons.mp h with h | h
    · rw [h]
      exact stepKey_mem acc u us
    · exact List.mem_cons_of_mem acc (List.mem_cons_of_mem u h)

/-- `minLive` of a non-empty list is one of its elements. -/
theorem minLive_mem {l : List Status} (h : l ≠ []) : minLive l ∈ l := by
  cases l with
  | nil => exact (h rfl).elim
  | cons t rest => exact fold_stepKey_mem rest t

/-- `minLive` of a non-empty list has key ≤ every element's key. -/
theorem minLive_key_le {l : List Status} {s : Status} (hs : s ∈ l) :
    (minLive l).orderKey ≤ s.orderKey := by
  cases l with
  | nil => cases hs
  | cons t rest =>
    rcases List.mem_cons.mp hs with hst | hsrest
    · rw [hst]
      exact fold_stepKey_le_init rest t
    · exact fold_stepKey_le_mem rest t s hsrest

/-- If every element of a non-empty list equals `v`, the minimum is `v`. -/
theorem minLive_eq_of_all_eq {l : List Status} (hne : l ≠ []) {v : Status}
    (hall : ∀ s ∈ l, s = v) : minLive l = v :=
  hall (minLive l) (minLive_mem hne)

/-! ## 3. Live children: membership and rollup monotonicity -/

/-- Membership in `liveChildren`, unpacked: a live state of some direct child
of `parent` appearing in `ids`. -/
theorem mem_liveChildren {ids : List String} {state : String → Status} {parent : String}
    {x : Status} :
    x ∈ liveChildren ids state parent ↔
      x ≠ .retired ∧ ∃ c ∈ ids, isDirectChild parent c = true ∧ state c = x := by
  simp only [liveChildren, List.mem_filter, List.mem_map]
  constructor
  · rintro ⟨⟨c, hc, hsc⟩, hx⟩
    rcases hc with ⟨hci, hdc⟩
    exact ⟨Status.isLiveB_iff.mp hx, c, hci, hdc, hsc⟩
  · rintro ⟨hlive, c, hci, hdc, rfl⟩
    exact ⟨⟨c, ⟨hci, hdc⟩, rfl⟩, Status.isLiveB_iff.mpr hlive⟩

theorem liveChildren_mem_of_mem {ids : List String} {state : String → Status}
    {parent : String} {c : String} (hci : c ∈ ids) (hdc : isDirectChild parent c = true)
    (hl : state c ≠ .retired) :
    state c ∈ liveChildren ids state parent :=
  mem_liveChildren.mpr ⟨hl, c, hci, hdc, rfl⟩

/-- A child is "improved" from `f` to `g` when its retiredness is unchanged and,
when both are live, its ORDER key does not decrease. -/
def childImproved (f g : String → Status) (c : String) : Prop :=
  (f c = .retired ↔ g c = .retired) ∧
    (f c = .retired ∨ (f c).orderKey ≤ (g c).orderKey)

set_option linter.unusedVariables false in
/-- **Rollup is monotone.** If every direct child of `parent` keeps its
retiredness and its ORDER key does not decrease, the rolled-up state's key does
not decrease. (Both sides fire: retiredness preservation makes the live child
sets equal, so `hg` follows from `hf`; it is kept for symmetry.) -/
theorem rollup_monotone (ids : List String) (f g : String → Status) (parent : String)
    (hchild : ∀ c ∈ ids, isDirectChild parent c = true → childImproved f g c)
    (hf : rollupApplies ids f parent) (hg : rollupApplies ids g parent) :
    (rolledState ids f parent).orderKey ≤ (rolledState ids g parent).orderKey := by
  have hne : liveChildren ids g parent ≠ [] := hg.2
  have hmin : rolledState ids g parent ∈ liveChildren ids g parent := minLive_mem hne
  have hmin' := mem_liveChildren.mp hmin
  obtain ⟨c, hci, hdc, hsc⟩ := hmin'.2
  -- c is a direct child whose g-state is the rolled minimum; f keeps it live and no lower
  have hgcl : g c ≠ .retired := by rw [hsc]; exact hmin'.1
  have hfc := hchild c hci hdc
  have hfcl : f c ≠ .retired := fun hfr => hgcl (hfc.1.mp hfr)
  have hkey : (f c).orderKey ≤ (g c).orderKey := hfc.2.resolve_left hfcl
  have hfl : f c ∈ liveChildren ids f parent :=
    mem_liveChildren.mpr ⟨hfcl, c, hci, hdc, rfl⟩
  calc
    (rolledState ids f parent).orderKey ≤ (f c).orderKey := minLive_key_le hfl
    _ ≤ (g c).orderKey := hkey
    _ = (rolledState ids g parent).orderKey := by rw [hsc]

/-- Counterexample data: `f` has a retired child `P.a` and a verified child
`P.b`; `g` un-retires `P.a` as SPECIFIED. Every child of `f` is one-sidedly
improved in `g`, but the rollup drops from VERIFIED to SPECIFIED. -/
def cntF : String → Status
  | "P" => .specified
  | "P.a" => .retired
  | "P.b" => .verified
  | _ => .specified

def cntG : String → Status
  | "P" => .specified
  | "P.a" => .specified
  | "P.b" => .verified
  | _ => .specified

/-- The retiredness-preservation hypothesis in `rollup_monotone` cannot be
dropped: un-retiring a child can only add low states to the minimum. -/
theorem rollup_monotone_needs_retiredness_preservation :
    ∃ (ids : List String) (f g : String → Status) (parent : String),
      rollupApplies ids f parent ∧ rollupApplies ids g parent ∧
        (∀ c ∈ ids, isDirectChild parent c = true →
          f c = .retired ∨ (f c).orderKey ≤ (g c).orderKey) ∧
        (rolledState ids g parent).orderKey < (rolledState ids f parent).orderKey := by
  refine ⟨["P", "P.a", "P.b"], cntF, cntG, "P", ?apF, ?apG, ?child, ?lt⟩
  · decide
  · decide
  · intro c hc
    have hcases : c = "P" ∨ c = "P.a" ∨ c = "P.b" := by
      simp at hc
      exact hc
    rcases hcases with rfl | rfl | rfl <;> decide
  · decide

/-! ## 4. A rollup is VERIFIED iff all non-retired children are -/

/-- **VERIFIED iff all non-retired children are.** Under `rollupApplies` (at
least one live child), the rolled state is VERIFIED exactly when every live
direct child is VERIFIED. -/
theorem rolled_verified_iff (ids : List String) (state : String → Status) (parent : String)
    (hf : rollupApplies ids state parent) :
    rolledState ids state parent = .verified ↔
      ∀ c ∈ ids, isDirectChild parent c = true → state c ≠ .retired → state c = .verified := by
  constructor
  · intro hroll c hci hdc hlive
    have hmem : state c ∈ liveChildren ids state parent :=
      mem_liveChildren.mpr ⟨hlive, c, hci, hdc, rfl⟩
    have hkey : (rolledState ids state parent).orderKey ≤ (state c).orderKey :=
      minLive_key_le hmem
    rw [hroll] at hkey
    have hvr : orderKey (.verified : Status) = 2 := rfl
    rw [hvr] at hkey
    have hlt : (state c).orderKey < 3 := live_orderKey_lt_three hlive
    have h2 : (state c).orderKey = 2 := by omega
    exact eq_verified_of_live_orderKey hlive h2
  · intro hall
    have hne : liveChildren ids state parent ≠ [] := hf.2
    refine minLive_eq_of_all_eq hne ?all
    intro x hx
    have hx' := mem_liveChildren.mp hx
    obtain ⟨c, hci, hdc, hsc⟩ := hx'.2
    have hlive : state c ≠ .retired := by rw [hsc]; exact hx'.1
    rw [← hsc]
    exact hall c hci hdc hlive

/-! ## 5. Totality and safety of the computation -/

/-- The rollup never produces RETIRED: it fires only with at least one live
child, and its result is one of those children's states. -/
theorem rolled_never_retired (ids : List String) (state : String → Status) (parent : String)
    (hf : rollupApplies ids state parent) : rolledState ids state parent ≠ .retired := by
  have hne : liveChildren ids state parent ≠ [] := hf.2
  have hmem : rolledState ids state parent ∈ liveChildren ids state parent :=
    minLive_mem hne
  exact (mem_liveChildren.mp hmem).1

/-- A filter whose predicate is false everywhere is empty. -/
theorem filter_nil_of_not {α : Type} (p : α → Bool) : ∀ (l : List α),
    (∀ x ∈ l, p x = true → False) → l.filter p = [] := by
  intro l
  induction l with
  | nil => intro _; rfl
  | cons a as ih =>
    intro h
    have hcons : (a :: as).filter p = as.filter p := by
      rw [List.filter_cons]
      by_cases hpt : p a = true
      · exact absurd hpt (h a (by simp))
      · simp [hpt]
    rw [hcons]
    exact ih (fun x hx => h x (List.mem_cons_of_mem a hx))

/-- With no children in `ids`, `liveChildren` is empty. -/
theorem liveChildren_nil_of_no_child (ids : List String) (state : String → Status)
    (r : String) (h : ∀ c ∈ ids, isDirectChild r c = true → False) :
    liveChildren ids state r = [] := by
  have hf : ids.filter (fun c => isDirectChild r c) = [] :=
    filter_nil_of_not (fun c => isDirectChild r c) ids h
  simp [liveChildren, hf]

/-- One rollup step never changes the component of a childless row. -/
theorem rollupStep_unchanged (ids : List String) (state : String → Status) (p r : String)
    (h : ∀ c ∈ ids, isDirectChild r c = true → False) :
    rollupStep ids p state r = state r := by
  have hnil : liveChildren ids state r = [] := liveChildren_nil_of_no_child ids state r h
  simp only [rollupStep]
  by_cases hap : rollupApplies ids state p
  · by_cases hrp : r = p
    · exfalso
      have hne := hap.2
      have hrc : p = r := hrp.symm
      rw [hrc] at hne
      exact hne hnil
    · simp [hrp]
  · simp [hap]

/-- Folding the rollup steps never changes the component of a childless row. -/
theorem foldl_rollup_component (ids : List String) (r : String)
    (h : ∀ c ∈ ids, isDirectChild r c = true → False) :
    ∀ (ps : List String) (st : String → Status),
      ps.foldl (fun s p => rollupStep ids p s) st r = st r := by
  intro ps
  induction ps with
  | nil => intro st; rfl
  | cons p ps ih =>
    intro st
    rw [List.foldl_cons]
    rw [ih (rollupStep ids p st)]
    exact rollupStep_unchanged ids st p r h

/-- **A row without children is never rewritten by the rollup pass**: it keeps
its leaf state (the Python rule that a parent whose children are all retired "is
a leaf again and keeps its own state"). -/
theorem leaf_unchanged (ids : List String) (state : String → Status) (r : String)
    (h : ∀ c ∈ ids, isDirectChild r c = true → False) :
    rollupAll ids state r = state r :=
  foldl_rollup_component ids r h (byDepthDesc ids) state

/-- When every row is retired, the spec-level state is RETIRED. -/
theorem overallState_eq_of_empty_filter (ids : List String) (state : String → Status)
    (hnil : ((ids.map state).filter Status.isLiveB) = []) :
    overallState ids state = .retired := by
  have hz : overallState ids state =
      (if _h : (ids.map state).filter Status.isLiveB = [] then .retired
       else minLive ((ids.map state).filter Status.isLiveB)) := by rfl
  rw [hz, dite_eq_left hnil]

/-- Otherwise the spec-level state is the minimum of the live row states. -/
theorem overallState_minLive (ids : List String) (state : String → Status)
    (hne : ((ids.map state).filter Status.isLiveB) ≠ []) :
    overallState ids state = minLive ((ids.map state).filter Status.isLiveB) := by
  have hz : overallState ids state =
      (if _h : (ids.map state).filter Status.isLiveB = [] then .retired
       else minLive ((ids.map state).filter Status.isLiveB)) := by rfl
  rw [hz, dite_eq_right hne]

/-- **The spec-level state is RETIRED exactly when every row is retired.** -/
theorem overallState_retired_iff (ids : List String) (state : String → Status) :
    overallState ids state = .retired ↔ ∀ id ∈ ids, state id = .retired := by
  constructor
  · intro hov
    by_cases hl : ((ids.map state).filter Status.isLiveB) = []
    · intro id hid
      by_cases hr : state id = .retired
      · exact hr
      · have hmem : state id ∈ (ids.map state).filter Status.isLiveB :=
          List.mem_filter.mpr
            ⟨List.mem_map.mpr ⟨id, hid, rfl⟩, Status.isLiveB_iff.mpr hr⟩
        rw [hl] at hmem
        cases hmem
    · rw [overallState_minLive ids state hl] at hov
      have hmem := minLive_mem hl
      have hne : minLive ((ids.map state).filter Status.isLiveB) ≠ .retired := by
        intro hcon
        have := (List.mem_filter.mp hmem).2
        rw [hcon] at this
        have hfr : Status.isLiveB (.retired : Status) = false := rfl
        rw [hfr] at this
        cases this
      exact absurd hov hne
  · intro hall
    have hnil : ((ids.map state).filter Status.isLiveB) = [] := by
      apply List.eq_nil_iff_forall_not_mem.mpr
      intro x hx
      have hlx := List.mem_filter.mp hx
      obtain ⟨id, hid, hsid⟩ := List.mem_map.mp hlx.1
      have hret : x = .retired := hsid.symm.trans (hall id hid)
      have hlive : Status.isLiveB x = true := hlx.2
      rw [hret] at hlive
      have hfr : Status.isLiveB (.retired : Status) = false := rfl
      rw [hfr] at hlive
      cases hlive
    exact overallState_eq_of_empty_filter ids state hnil

/-- **`computeSpec` is total**: it is a total function of the rows, its result
covers every row id, and every row receives one of the four statuses. -/
theorem computeSpec_total (rows : List Row) :
    ∃ st ov, computeSpec rows =
      { stateOf := st, overall := ov, rowIds := rows.map (fun r => r.id) } :=
  ⟨(computeSpec rows).stateOf, (computeSpec rows).overall, rfl⟩

end SpecLattice
