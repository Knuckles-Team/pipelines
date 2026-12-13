import SpecFormal.Proofs

/-!
# The typed formal field — `st/formal_field_is_typed` (PIPE-CONNSPEC-R191.1)

The row contract of `reference/spec-standard.md` ("States"): a row may carry a
`Formal:` clause naming its theorem as `<namespace>/<name>`. The field is a
total part of the row contract: every row that holds it parses as typed data —
either it names exactly one theorem reference, or the clause is malformed and
the spec gate refuses the row (`FORMAL_CHECK_FAILED`) instead of ignoring it.

The row parser `pipelines_hooks/specs/formal_field.py` implements this
contract over the requirement text; this model states and proves it total and
typed. The bound code is declared as data below (`boundCode`).
-/

namespace st

/-- The theorem reference a formal row names: `<namespace>/<name>`. -/
structure TheoremRef where
  ns : String
  name : String
  deriving DecidableEq, Repr

/-- A requirement row's formal field, as the row parser reads it: absent, or
the clause text the row carries after `Formal:`. -/
inductive FormalField where
  | absent
  | clause (text : String)
  deriving DecidableEq, Repr

/-- The typed parse of a row's formal field: no clause, exactly one theorem
reference, or a malformed clause the gate refuses. -/
inductive TypedField where
  | none
  | one (thm : TheoremRef)
  | malformed (text : String)
  deriving DecidableEq, Repr

/-- Trim leading and trailing whitespace (core-only reimplementation of the
contract's "surrounding whitespace is ignored"). -/
def trimStr (s : String) : String :=
  String.ofList ((s.toList.dropWhile Char.isWhitespace).reverse
    |>.dropWhile Char.isWhitespace
    |>.reverse)

/-- A namespace token character: `[a-z0-9-]`. -/
def nsChar (c : Char) : Bool :=
  (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-'

/-- A theorem-name token character: `[a-z0-9_]`. -/
def nameChar (c : Char) : Bool :=
  (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'

def allNs (s : String) : Bool := s.toList.all nsChar
def allName (s : String) : Bool := s.toList.all nameChar

/-- Split on exactly one `/`: `none` when the clause holds zero or two or more. -/
def splitOne (s : String) : Option (String × String) :=
  match s.splitOn "/" with
  | [left, right] => some (left, right)
  | _ => none

/-- A well-formed reference: both tokens non-empty and inside their character
classes. -/
def validRef (ns name : String) : Bool :=
  ns.length > 0 && name.length > 0 && allNs ns && allName name

/-- The typed parse of a clause payload (the text the row carries after
`Formal:`): `.one` for exactly one well-formed `<namespace>/<name>` reference,
`.malformed` for anything else — a malformed clause is refused, never ignored. -/
def parseClause (text : String) : TypedField :=
  match splitOne (trimStr text) with
  | some (ns, name) =>
    if validRef ns name then
      .one ⟨ns, name⟩
    else
      .malformed text
  | none => .malformed text

/-- A row's formal field parsed as typed data. -/
def parseField (field : FormalField) : TypedField :=
  match field with
  | .absent => .none
  | .clause text => parseClause text

/-- **The formal field is typed** (`st/formal_field_is_typed`). The field is a
total part of the row contract: every row's field is either absent, or names
exactly one theorem reference, or is malformed and refused. A well-formed parse
names exactly one theorem — uniqueness of the reference the row carries. -/
theorem formal_field_is_typed (field : FormalField) :
    (field = .absent ∧ parseField field = .none) ∨
      (∃ thm, parseField field = .one thm ∧ ∀ y, parseField field = .one y → y = thm) ∨
      (∃ text, parseField field = .malformed text) := by
  cases field with
  | absent =>
    exact Or.inl ⟨rfl, rfl⟩
  | clause text =>
    cases hsplit : splitOne (trimStr text) with
    | none =>
      refine Or.inr (Or.inr ⟨text, ?bad⟩)
      simp [parseField, parseClause, hsplit]
    | some pair =>
      cases hv : validRef pair.1 pair.2 with
      | true =>
        refine Or.inr (Or.inl ⟨⟨pair.1, pair.2⟩, ?eq, ?uniq⟩)
        · simp [parseField, parseClause, hsplit, hv]
        · intro y hy
          have hy' : parseClause text = .one y := hy
          simp [parseClause, hsplit, hv] at hy'
          exact hy'.symm
      | false =>
        refine Or.inr (Or.inr ⟨text, ?bad2⟩)
        simp [parseField, parseClause, hsplit, hv]

/-- A well-formed parse names a theorem inside its family namespace: the
reference is well-formed (both tokens non-empty, inside the contract's
character classes). -/
theorem one_is_wellformed (field : FormalField) (thm : TheoremRef)
    (h : parseField field = .one thm) :
    validRef thm.ns thm.name = true := by
  cases field with
  | absent =>
    simp [parseField] at h
  | clause text =>
    cases hsplit : splitOne (trimStr text) with
    | none =>
      simp [parseField, parseClause, hsplit] at h
    | some pair =>
      have hvalid : validRef pair.1 pair.2 = true := by
        by_cases hc : validRef pair.1 pair.2 = true
        · exact hc
        · simp [parseField, parseClause, hsplit, hc] at h
      simp [parseField, parseClause, hsplit, hvalid] at h
      subst h
      exact hvalid

/-- The clause texts the formal rows of `PIPE-CONNSPEC-R191`/`R192` carry, and
the malformed clauses the gate refuses instead of ignoring. Each entry is
`(clause text, expected admission)`. -/
def sampleClauses : List (String × Bool) :=
  [ ("st/formal_field_is_typed", true)
  , ("st/verified_requires_current_proof", true)
  , ("st/spec_graph_laws", true)
  , ("st/status_computation_is_a_lattice", true)
  , (" st/formal_field_is_typed ", true)
  , ("st/a/b", false)
  , ("st/", false)
  , ("/formal_field_is_typed", false)
  , ("st/Formal Field", false)
  , ("st/formal field", false)
  ]

/-- The bound code of this model, as data. -/
def boundCode : List String :=
  [ "pipelines_hooks/specs/formal_field.py"
  , "pipelines_hooks/specs/requirements_doc.py"
  ]

/-- The theorem this model proves, as the row's `Formal:` clause names it. -/
def theoremName : String := "st/formal_field_is_typed"

#eval do
  for (text, admitted) in sampleClauses do
    let parsed := parseClause text
    let ok :=
      match parsed with
      | .one _ => admitted
      | .malformed _ => !admitted
      | .none => false
    IO.println (text ++ "\t" ++ (if ok then "OK" else "MISMATCH"))

end st
