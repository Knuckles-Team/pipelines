import SpecFormal.Proofs

/-!
# Proof-bound VERIFIED — `st/verified_requires_current_proof` (PIPE-CONNSPEC-R191.2)

The row contract: the status computation returns VERIFIED for a formal row
only when its bound theorem's check is recorded against the row's current
content hash. A stale proof downgrades the row, a missing check never reports
VERIFIED, and the bound test stays required as for every row.

`pipelines_hooks/specs/records.py::_delivery_state` computes the leaf state
from the evidence below; the formal-row rule adds the proof-check condition
the `formal-proofs` gate records. This model states and proves the rule total
over every evidence combination.
-/

namespace st

open SpecLattice (Status)

/-- The proof check the touched-proof gate records for a formal row: the
theorem's check verdict against a content hash of the row's bound code. -/
structure ProofCheck where
  recordedHash : String
  verdict : Bool
  deriving DecidableEq, Repr

/-- One row's evidence for the proof-bound status computation: the formal
flag, the landing evidence, the bound-test evidence, the row's current
content hash, and the recorded proof check if any. -/
structure ProofRowEvidence where
  formal : Bool
  landed : Bool
  tested : Bool
  currentHash : String
  check : Option ProofCheck
  deriving DecidableEq, Repr

/-- The recorded check is current when it exists, its verdict was a success,
and its recorded hash is the row's current content hash. A missing check is
never current. -/
def checkCurrent (e : ProofRowEvidence) : Bool :=
  match e.check with
  | none => false
  | some c => c.verdict && (c.recordedHash == e.currentHash)

/-- The proof-bound leaf state (`records.py::_delivery_state` plus the
formal-row rule of PIPE-CONNSPEC-R191.2): landed with the bound test is
VERIFIED — for a formal row, only with a current proof check; otherwise the
row is downgraded, never refused silently. Landed alone stays LANDED and an
unlanded row stays SPECIFIED, exactly as the ordinary rule computes. -/
def proofBoundState (e : ProofRowEvidence) : Status :=
  if e.landed && e.tested && (!e.formal || checkCurrent e) then
    .verified
  else if e.landed then
    .landed
  else
    .specified

/-- **VERIFIED requires a current proof** (`st/verified_requires_current_proof`).
The status computation returns VERIFIED for a formal row only when the bound
theorem's check is recorded against the row's current content hash; a row
without the formal field keeps the ordinary rule. -/
theorem verified_requires_current_proof (e : ProofRowEvidence)
    (h : proofBoundState e = .verified) :
    e.formal = false ∨ checkCurrent e = true := by
  cases e with
  | mk formal landed tested currentHash check =>
    cases formal with
    | false => exact Or.inl rfl
    | true =>
      right
      cases check with
      | none =>
        exfalso
        have hred : proofBoundState ⟨true, landed, tested, currentHash, none⟩ =
            (if landed then .landed else .specified) := by
          simp [proofBoundState, checkCurrent]
        rw [hred] at h
        split at h
        · injection h
        · injection h
      | some c =>
        cases hc : checkCurrent ⟨true, landed, tested, currentHash, some c⟩ with
        | true => exact rfl
        | false =>
          exfalso
          have hred : proofBoundState ⟨true, landed, tested, currentHash, some c⟩ =
              (if landed then .landed else .specified) := by
            simp [proofBoundState, hc]
          rw [hred] at h
          split at h
          · injection h
          · injection h

/-- A stale proof downgrades the row: a formal row that landed computes LANDED
when its check is not current, instead of VERIFIED. -/
theorem stale_proof_downgrades_the_row (e : ProofRowEvidence)
    (hf : e.formal = true) (hstale : checkCurrent e = false)
    (hland : e.landed = true) :
    proofBoundState e = .landed := by
  have hred : proofBoundState e =
      (if e.landed then .landed else .specified) := by
    simp [proofBoundState, hf, hstale]
  rw [hred]
  simp [hland]

/-- A missing check never reports VERIFIED: a formal row without a recorded
check is downgraded, whatever its other evidence. -/
theorem missing_check_never_verified (e : ProofRowEvidence)
    (hf : e.formal = true) (hnone : e.check = none) :
    proofBoundState e ≠ .verified := by
  have hcur : checkCurrent e = false := by simp [checkCurrent, hnone]
  have hred : proofBoundState e =
      (if e.landed then .landed else .specified) := by
    simp [proofBoundState, hf, hcur]
  intro hh
  rw [hred] at hh
  split at hh
  · injection hh
  · injection hh

/-- The bound test stays required as for every row: VERIFIED implies the row
landed and carries its bound test, formal or not. -/
theorem bound_test_stays_required (e : ProofRowEvidence)
    (h : proofBoundState e = .verified) :
    e.landed = true ∧ e.tested = true := by
  cases e with
  | mk formal landed tested currentHash check =>
    have hstep :
        (landed && tested &&
            (!formal || checkCurrent ⟨formal, landed, tested, currentHash, check⟩)) = true := by
      dsimp [proofBoundState] at h
      split at h
      · assumption
      · exfalso
        split at h
        · injection h
        · injection h
    cases hland : landed with
    | false =>
      simp [hland] at hstep
    | true =>
      cases htest : tested with
      | false =>
        simp [htest] at hstep
      | true => exact ⟨rfl, rfl⟩

/-- The evidence cases the bound test checks, as data: `(name, evidence,
expected state)`. The planted cases are the stale-proof and missing-check
downgrades the row names. -/
def proofCases : List (String × ProofRowEvidence × Status) :=
  [ ("ordinary-verified", ⟨false, true, true, "h", none⟩, .verified)
  , ("ordinary-landed-only", ⟨false, true, false, "h", none⟩, .landed)
  , ("ordinary-specified", ⟨false, false, false, "h", none⟩, .specified)
  , ("formal-verified-current", ⟨true, true, true, "h1", some ⟨"h1", true⟩⟩, .verified)
  , ("formal-stale-downgrades", ⟨true, true, true, "h2", some ⟨"h1", true⟩⟩, .landed)
  , ("formal-missing-check", ⟨true, true, true, "h3", none⟩, .landed)
  , ("formal-failed-verdict", ⟨true, true, true, "h4", some ⟨"h4", false⟩⟩, .landed)
  , ("formal-not-landed", ⟨true, false, true, "h5", some ⟨"h5", true⟩⟩, .specified)
  , ("formal-no-test", ⟨true, true, false, "h6", some ⟨"h6", true⟩⟩, .landed)
  ]

/-- The theorem this model proves, as the row's `Formal:` clause names it. -/
def theoremName : String := "st/verified_requires_current_proof"

/-- The bound code of this model, as data. -/
def boundCode : List String :=
  [ "pipelines_hooks/specs/records.py"
  , "pipelines_hooks/specs/generator.py"
  , "pipelines_hooks/formal/gate.py"
  ]

#eval do
  for (name, e, expected) in proofCases do
    let got := proofBoundState e
    IO.println (name ++ "\t" ++ (Status.text got) ++ "\t" ++
      (if got == expected then "OK" else "MISMATCH"))

end st
