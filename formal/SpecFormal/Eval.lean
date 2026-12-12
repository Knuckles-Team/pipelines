import SpecFormal.Model

namespace SpecLattice

/-!
# The executable evaluation layer

`SpecFormal/Model.lean` defines the computation the way the implementation
defines it: the rollup is a fold of map-update closures (`rollupStep`), and
states are read through the closure that fold produces. That is the
*specification*, and `Proofs.lean` proves its laws. But reading a state through
the closure chain re-evaluates the whole fold history per query without
sharing, so evaluating `computeSpec` on a real spec family is infeasible.

This file gives the same computation a strict, association-list implementation
(`computeSpecFast`) and proves it agrees with the model pointwise on every row
id (`computeSpecFast_agrees`) and on the overall state
(`computeSpecFast_overall_agrees`). The differential oracle runs
`computeSpecFast`; these theorems certify that it computes exactly what the
proven model computes.
-/

/-- A strict state: an association list of `(id, state)` pairs. An `abbrev` so
that list lemmas see through it during rewriting. -/
abbrev StateList := List (String × Status)

/-- Read a state. The `.specified` fallback is never read by the oracle: every
queried id is a row id, and the association list covers every row id. -/
def lookupS (sl : StateList) (id : String) : Status :=
  match sl.find? (fun p => p.1 == id) with
  | some (_, s) => s
  | none => .specified

/-- Set an entry: drop every older entry for `id`, append `(id, v)` at the
end. Every other entry keeps its position and value. -/
def updS (sl : StateList) (id : String) (v : Status) : StateList :=
  sl.filter (fun p => !(p.1 == id)) ++ [(id, v)]

/-- `leafStateOf` materialised as an association list: first match wins,
exactly like `rows.find?`. -/
def leafAssoc (rows : List Row) : StateList :=
  rows.map fun r => (r.id, leafState r.retired r.landed r.tested)

/-- `liveChildren` over an association list. -/
def liveChildrenS (ids : List String) (sl : StateList) (parent : String) : List Status :=
  ((ids.filter fun c => isDirectChild parent c).map fun c => lookupS sl c).filter Status.isLiveB

/-- The rollup guard, over an association list. -/
def rollupAppliesS (ids : List String) (sl : StateList) (parent : String) : Prop :=
  lookupS sl parent ≠ .retired ∧ liveChildrenS ids sl parent ≠ []

instance rollupAppliesS.decidable (ids : List String) (sl : StateList)
    (parent : String) : Decidable (rollupAppliesS ids sl parent) := by
  unfold rollupAppliesS
  infer_instance

/-- The state the rollup assigns to `parent`, over an association list. -/
def rolledStateS (ids : List String) (sl : StateList) (parent : String) : Status :=
  minLive (liveChildrenS ids sl parent)

/-- One `apply_rollup` iteration for `parent`, as an association-list update. -/
def rollupStepS (ids : List String) (p : String) (sl : StateList) : StateList :=
  if rollupAppliesS ids sl p then
    updS sl p (rolledStateS ids sl p)
  else
    sl

/-- The whole rollup pass, strictly, over the model's depth ordering. -/
def rollupAllS (ids : List String) (sl : StateList) : StateList :=
  (byDepthDesc ids).foldl (fun acc p => rollupStepS ids p acc) sl

/-- **The executable computation.** `generator.py::_spec_document` with a strict
state representation: leaf states, the rollup pass over `byDepthDesc ids`,
then `overallState` (the proven `rollup.py::overall_state`) read through the
association list. The `let`s make the rollup run once per family and share the
result across queries. -/
def computeSpecFast (rows : List Row) : SpecResult :=
  let ids := rows.map (fun r => r.id)
  let sl := rollupAllS ids (leafAssoc rows)
  { stateOf := fun x => lookupS sl x
    overall := overallState ids (fun x => lookupS sl x)
    rowIds := ids }

/-! ## List-agreement helpers -/

theorem mem_byDepthDesc {ids : List String} {p : String}
    (h : p ∈ byDepthDesc ids) : p ∈ ids := by
  unfold byDepthDesc at h
  simp only [List.mem_flatMap, List.mem_filter] at h
  rcases h with ⟨_d, _hd, hp, _hdeq⟩
  exact hp

theorem map_agree {α β : Type} {l : List α} (f g : α → β)
    (h : ∀ x ∈ l, f x = g x) : l.map f = l.map g := by
  induction l with
  | nil => rfl
  | cons a as ih =>
    rw [List.map_cons, List.map_cons, h a (by simp),
      ih fun x hx => h x (List.mem_cons_of_mem a hx)]

theorem find?_append_none {α : Type} (l₁ l₂ : List α) (p : α → Bool)
    (h : ∀ x ∈ l₁, p x = false) : (l₁ ++ l₂).find? p = l₂.find? p := by
  induction l₁ with
  | nil => rfl
  | cons a as ih =>
    have ha : p a = false := h a (by simp)
    simp [ha, ih fun x hx => h x (List.mem_cons_of_mem a hx)]

theorem find?_append_left_none {α : Type} (l₁ l₂ : List α) (p : α → Bool)
    (h : ∀ x ∈ l₂, p x = false) : (l₁ ++ l₂).find? p = l₁.find? p := by
  induction l₁ with
  | nil =>
    have hn : l₂.find? p = none := by
      rw [List.find?_eq_none]
      intro x hx
      have hpx := h x hx
      simp [hpx]
    simp [hn]
  | cons a as ih =>
    have happ : (a :: as) ++ l₂ = a :: (as ++ l₂) := rfl
    rw [happ, List.find?_cons, List.find?_cons]
    cases hpa : p a with
    | true => rfl
    | false => exact ih

theorem find?_filter_of {α : Type} (l : List α) (p r : α → Bool)
    (h : ∀ a, p a = true → r a = true) :
    (l.filter r).find? p = l.find? p := by
  induction l with
  | nil => rfl
  | cons a as ih =>
    cases hpa : p a with
    | true =>
      have hra : r a = true := h a hpa
      simp [hpa, hra]
    | false =>
      cases hra : r a with
      | true => simp [hpa, hra, ih]
      | false => simp [hpa, hra, ih]

theorem lookupS_updS_same (sl : StateList) (id : String) (v : Status) :
    lookupS (updS sl id v) id = v := by
  have hnone : ∀ q ∈ sl.filter (fun p => !(p.1 == id)), (q.1 == id) = false := by
    intro q hq
    have hq' := (List.mem_filter.mp hq).2
    cases h : (q.1 == id) <;> simp_all
  simp only [updS, lookupS, find?_append_none _ _ _ hnone]
  simp

theorem lookupS_updS_other (sl : StateList) (id : String) (v : Status) (x : String)
    (hx : x ≠ id) : lookupS (updS sl id v) x = lookupS sl x := by
  have hskip : ∀ b ∈ ([(id, v)] : StateList), (b.1 == x) = false := by
    intro b hb
    have hb' : b = (id, v) := by simpa using hb
    rw [hb']
    simpa using hx.symm
  have hsurv : ∀ a : String × Status, (a.1 == x) = true → !(a.1 == id) = true := by
    intro a ha
    have hne : a.1 ≠ id := by
      intro heq
      have hbid : (id == x) = true := by rw [← heq]; exact ha
      have : id = x := by simpa using hbid
      exact hx this.symm
    cases h : (a.1 == id) <;> simp_all
  have hA : ((sl.filter fun p => !(p.1 == id)) ++ [(id, v)]).find? (fun p => p.1 == x)
      = (sl.filter fun p => !(p.1 == id)).find? (fun p => p.1 == x) :=
    find?_append_left_none (sl.filter fun p => !(p.1 == id)) [(id, v)]
      (fun p => p.1 == x) hskip
  have hB : (sl.filter fun p => !(p.1 == id)).find? (fun p => p.1 == x)
      = sl.find? (fun p => p.1 == x) :=
    find?_filter_of sl (fun p => p.1 == x) (fun p => !(p.1 == id)) hsurv
  simp only [updS, lookupS, hA, hB]

/-! ## The agreement proofs -/

theorem lookupS_leafAssoc : ∀ (rows : List Row) (x : String),
    x ∈ rows.map (fun r => r.id) → lookupS (leafAssoc rows) x = leafStateOf rows x := by
  intro rows
  induction rows with
  | nil => intro x hx; exact absurd hx (by simp)
  | cons r rs ih =>
    intro x hx
    by_cases hxe : r.id = x
    · have hbid : (r.id == x) = true := by simp [hxe]
      have hL : lookupS (leafAssoc (r :: rs)) x = leafState r.retired r.landed r.tested := by
        simp [lookupS, leafAssoc, hbid]
      have hR : leafStateOf (r :: rs) x = leafState r.retired r.landed r.tested := by
        simp [leafStateOf, hbid]
      rw [hL, hR]
    · have hne : (r.id == x) = false := by simpa using hxe
      have htail : x ∈ rs.map (fun r => r.id) := by
        simp only [List.map_cons, List.mem_cons] at hx
        rcases hx with h | h
        · exact absurd h.symm hxe
        · exact h
      have key := ih x htail
      have hL : lookupS (leafAssoc (r :: rs)) x = lookupS (leafAssoc rs) x := by
        simp [lookupS, leafAssoc, hne]
      have hR : leafStateOf (r :: rs) x = leafStateOf rs x := by
        simp [leafStateOf, hne]
      rw [hL, hR]
      exact key

theorem liveChildrenS_agree (ids : List String) (sl : StateList) (st : String → Status)
    (h : ∀ x ∈ ids, lookupS sl x = st x) (parent : String) :
    liveChildrenS ids sl parent = liveChildren ids st parent := by
  simp only [liveChildrenS, liveChildren]
  rw [map_agree (fun c => lookupS sl c) st]
  intro c hc
  exact h c ((List.mem_filter.mp hc).1)

theorem rollupAppliesS_agree (ids : List String) (sl : StateList) (st : String → Status)
    (h : ∀ x ∈ ids, lookupS sl x = st x) (p : String) (hp : p ∈ ids) :
    rollupAppliesS ids sl p ↔ rollupApplies ids st p := by
  have h1 : lookupS sl p = st p := h p hp
  have h2 : liveChildrenS ids sl p = liveChildren ids st p :=
    liveChildrenS_agree ids sl st h p
  simp only [rollupAppliesS, rollupApplies, h1, h2]

/-- One model step, unfolded. -/
theorem rollupStep_unfold (ids : List String) (p : String) (st : String → Status)
    (x : String) :
    rollupStep ids p st x =
      if rollupApplies ids st p then
        if x = p then rolledState ids st p else st x
      else
        st x := rfl

theorem rollupStepS_agree (ids : List String) (sl : StateList) (st : String → Status)
    (h : ∀ x ∈ ids, lookupS sl x = st x) (p : String) (hp : p ∈ ids) :
    ∀ x ∈ ids, lookupS (rollupStepS ids p sl) x = rollupStep ids p st x := by
  intro x hx
  have hg : rollupAppliesS ids sl p ↔ rollupApplies ids st p :=
    rollupAppliesS_agree ids sl st h p hp
  have huS : rollupStepS ids p sl =
      if rollupAppliesS ids sl p then updS sl p (rolledStateS ids sl p) else sl := rfl
  by_cases H : rollupAppliesS ids sl p
  · have H' : rollupApplies ids st p := hg.mp H
    have eS : rollupStepS ids p sl = updS sl p (rolledStateS ids sl p) := by
      rw [huS, ite_eq_left H]
    by_cases hxp : x = p
    · have eT : rollupStep ids p st x = rolledState ids st p := by
        rw [rollupStep_unfold, ite_eq_left H', ite_eq_left hxp]
      have hrs : rolledStateS ids sl p = rolledState ids st p := by
        simp only [rolledStateS, rolledState, liveChildrenS_agree ids sl st h p]
      rw [eS, eT, hxp, lookupS_updS_same, hrs]
    · have eT : rollupStep ids p st x = st x := by
        rw [rollupStep_unfold, ite_eq_left H', ite_eq_right hxp]
      rw [eS, eT, lookupS_updS_other sl p (rolledStateS ids sl p) x hxp]
      exact h x hx
  · have H' : ¬ rollupApplies ids st p := fun hh => H (hg.mpr hh)
    have eS : rollupStepS ids p sl = sl := by
      rw [huS, ite_eq_right H]
    have eT : rollupStep ids p st x = st x := by
      rw [rollupStep_unfold, ite_eq_right H']
    rw [eS, eT]
    exact h x hx

theorem foldl_rollupS_agree (ids : List String) :
    ∀ (ps : List String) (sl : StateList) (st : String → Status),
      (∀ x ∈ ids, lookupS sl x = st x) →
      (∀ p ∈ ps, p ∈ ids) →
      ∀ x ∈ ids,
        lookupS (ps.foldl (fun acc q => rollupStepS ids q acc) sl) x =
          ps.foldl (fun s q => rollupStep ids q s) st x := by
  intro ps
  induction ps with
  | nil => intro sl st h _ x hx; exact h x hx
  | cons p ps ih =>
    intro sl st h hps x hx
    have hp : p ∈ ids := hps p (by simp)
    have h1 : ∀ y ∈ ids, lookupS (rollupStepS ids p sl) y = rollupStep ids p st y :=
      rollupStepS_agree ids sl st h p hp
    have h2 := ih (rollupStepS ids p sl) (rollupStep ids p st) h1
      (fun q hq => hps q (List.mem_cons_of_mem p hq)) x hx
    simp only [List.foldl_cons]
    exact h2

theorem computeSpecFast_agrees (rows : List Row) :
    ∀ x ∈ rows.map (fun r => r.id),
      (computeSpecFast rows).stateOf x = (computeSpec rows).stateOf x := by
  intro x hx
  exact
    foldl_rollupS_agree (rows.map (fun r => r.id))
      (byDepthDesc (rows.map (fun r => r.id)))
      (leafAssoc rows) (leafStateOf rows) (lookupS_leafAssoc rows)
      (fun p hp => mem_byDepthDesc hp) x hx

theorem overallState_congr (ids : List String) (f g : String → Status)
    (h : ∀ x ∈ ids, f x = g x) : overallState ids f = overallState ids g := by
  have hm : (ids.map f).filter Status.isLiveB = (ids.map g).filter Status.isLiveB :=
    congrArg (List.filter Status.isLiveB) (map_agree _ _ h)
  simp [overallState, hm]

theorem computeSpecFast_overall_agrees (rows : List Row) :
    (computeSpecFast rows).overall = (computeSpec rows).overall := by
  simp only [computeSpecFast, computeSpec]
  exact overallState_congr _ _ _ (computeSpecFast_agrees rows)

end SpecLattice
