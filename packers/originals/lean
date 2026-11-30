import Std

namespace MarkerNonOverlap

def Prefix {α : Type} (initial word : List α) : Prop :=
  ∃ rest, word = initial ++ rest

def Suffix {α : Type} (terminal word : List α) : Prop :=
  ∃ rest, word = rest ++ terminal

def LaterOccurrence {α : Type} (marker word : List α) : Prop :=
  ∃ before after, before ≠ [] ∧ word = before ++ (marker ++ after)

structure Admissible {α : Type} (m : Nat) (markers : List α → Prop)
    (word : List α) : Prop where
  initial : ∃ marker, markers marker ∧ marker.length = m ∧ Prefix marker word
  noLater : ∀ marker, markers marker → ¬ LaterOccurrence marker word
  noTerminalPrefix : ∀ marker, markers marker → ∀ part, part ≠ [] →
    part.length < m → Prefix part marker → ¬ Suffix part word

def NonOverlapping {α : Type} (n : Nat) (code : List α → Prop) : Prop :=
  ∀ ⦃left right part⦄, code left → code right → part ≠ [] → part.length < n →
    Prefix part left → ¬ Suffix part right

private theorem prefixOfAppendEq {α : Type} (shorter : List α) :
    ∀ {longer shortRest longRest : List α}, shorter.length ≤ longer.length →
      shorter ++ shortRest = longer ++ longRest → Prefix shorter longer := by
  induction shorter with
  | nil =>
    intro longer _ _ _ _
    exact ⟨longer, rfl⟩
  | cons first tail ih =>
    intro longer shortRest longRest ordered split
    cases longer with
    | nil => simp at ordered
    | cons second otherTail =>
      have same : first = second ∧ tail ++ shortRest = otherTail ++ longRest := by
        simpa only [List.cons_append, List.cons.injEq] using split
      have tailOrder : tail.length ≤ otherTail.length := by simpa using ordered
      obtain ⟨rest, tailSplit⟩ := ih tailOrder same.2
      exact ⟨rest, by simp only [List.cons_append, same.1, tailSplit]⟩

private theorem prefixOfSharedWord {α : Type} {p q word : List α}
    (hp : Prefix p word) (hq : Prefix q word) (ordered : p.length ≤ q.length) :
    Prefix p q := by
  obtain ⟨pRest, pSplit⟩ := hp
  obtain ⟨qRest, qSplit⟩ := hq
  exact prefixOfAppendEq p ordered (pSplit.symm.trans qSplit)

theorem markerCodeNonOverlapping {α : Type} {m n : Nat}
    {markers code : List α → Prop}
    (wordLength : ∀ word, code word → word.length = n)
    (admissible : ∀ word, code word → Admissible m markers word) :
    NonOverlapping n code := by
  intro left right part leftIn rightIn partNonempty partProper partPrefix partSuffix
  obtain ⟨marker, chosen, markerLength, initial⟩ := (admissible left leftIn).initial
  by_cases short : part.length < m
  · have shortPrefix : Prefix part marker :=
      prefixOfSharedWord partPrefix initial (by rw [markerLength]; exact Nat.le_of_lt short)
    exact (admissible right rightIn).noTerminalPrefix marker chosen part
      partNonempty short shortPrefix partSuffix
  · have markerPrefix : Prefix marker part :=
      prefixOfSharedWord initial partPrefix (by rw [markerLength]; exact Nat.le_of_not_lt short)
    obtain ⟨after, partSplit⟩ := markerPrefix
    obtain ⟨before, rightSplit⟩ := partSuffix
    have beforeNonempty : before ≠ [] := by
      intro empty
      have wholeWord : right = part := by simpa [empty] using rightSplit
      rw [← wholeWord, wordLength right rightIn] at partProper
      exact (Nat.lt_irrefl n) partProper
    exact (admissible right rightIn).noLater marker chosen
      ⟨before, after, beforeNonempty, by rw [rightSplit, partSplit]⟩

end MarkerNonOverlap

#print axioms MarkerNonOverlap.markerCodeNonOverlapping
