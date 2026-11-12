## Edge-assertion model

Sensitive or disputed relationships should not be bare edges. Reify them as assertion records:

```text
subject
  → ctx_relationship_assertion
      → predicate
      → object
      → supporting source accounts
      → conflicting accounts
      → valid-time interval
      → known-time interval
      → uncertainty dimensions
      → review state
      → transformation lineage
```

Do not create:

```text
person:A → gaslights → person:B
person:A → alienates → child:C
person:A → lied_about_location → place:X
```

Create:

```text
ctx_act:123 → directed_toward → person:B
ctx_account:456 → describes → ctx_act:123
ana_pattern_instance:42 → examines → ctx_act:123
ana_pattern_instance:42 → candidate_category → pattern:reality_destabilization
ana_pattern_instance:42 → conflicted_by → ctx_account:902
ana_pattern_instance:42 → has_alternative_explanation → ana_alternative:17
ana_pattern_instance:42 → reviewed_by → ana_review:88
```

