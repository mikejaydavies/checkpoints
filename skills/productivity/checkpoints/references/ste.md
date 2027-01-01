# STE-aligned report contract

Load this reference and pass `--request-ste` only when Michael explicitly requests STE for an artefact. Ordinary checkpoint messages and requested status cards do not inherit STE gates. Formal technical and procedural documents follow `technical-writing`.

The profile aligns selected rules from ASD-STE100 Issue 9. No certification is claimed. Use the label STE-aligned only for an artefact that explicitly requested it.

## Provenance

- Standard: ASD-STE100 Simplified Technical English, Issue 9, dated 2025-01-15.
- Source URL: https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf
- PDF SHA-256: d1f4ea9e7cd6e46b47aa9057209f99e78c0e9cfc4e27a5b07895b05c1a166431
- Profile ID: ASD-STE100-ISSUE9-LOCAL-V1
- dictionary_status: not_assessed
- certification_status: not_claimed
- manual_review_status: required

Without `--request-ste`, the sidecar stores `ste_profile` and `ste_checks` as `{"status": "not_requested"}`. With the flag, the renderer stores this provenance in `ste_profile` with the fields `profile_id`, `source_url`, `source_sha256`, `dictionary_status`, `certification_status` and `manual_review_status`.

## Local directives

Michael's UK English directive is recorded under rule 1.14 as an official local directive. Use UK spelling, including UK -ise forms where a choice exists. Keep code identifiers, quoted interface text and proper nouns unchanged. The local directives override American spelling in the dictionary.

House rules sit beside the selected Issue 9 rules:

- No em dash characters (U+2014) in dynamic prose, visible labels or package source, with or without STE.
- When STE is explicitly requested, no semicolons in dynamic prose or visible labels (rule 8.1).
- Dynamic prose remains below 150 words, checked by a separate house counter that is not the STE sentence counter.

## Selected rules and automated checks

When `--request-ste` is present, the renderer implements three separate functions: `ste_word_count`, `ste_sentence_count` and `ste_rule_check`. `ste_rule_check` accepts `descriptive` or `procedural` mode and returns objects with `rule` and `message` fields. Errors name the rule and the field.

Automated checks cover:

- Rules 4.1 and 6.3: descriptive sentences contain at most 25 STE-counted words. A 25 word sentence passes and a 26 word sentence fails.
- Rule 5.1: procedural sentences in user-input text and generated requests contain at most 20 STE-counted words. A 20 word sentence passes and a 21 word sentence fails.
- Rule 6.6: a descriptive paragraph contains at most six sentences. Six sentences pass and seven sentences fail.
- Rule 4.2: reject contractions such as "don't", "isn't", "won't" and "let's" in dynamic prose and visible labels. Possessive proper nouns such as "Michael's plan" stay available for editorial review.
- Rule 8.1: reject semicolons in dynamic prose and visible labels.
- House rule: reject U+2014 em dash characters and name the em dash in the error.
- Rules 8.4, 8.5, 8.6 and 8.7: the STE word counter treats a list colon as a sentence boundary, parenthesised text as one word, numbers with units as one word including minutes, hours, days and degrees, abbreviations, alphanumeric identifiers, double, single and curly quotations, labels and proper nouns as one word, and hyphenated words as one word. Sentence boundary masking preserves the original text for word counting, so decimals and abbreviations keep the same count in direct and rule-check paths.
- URL handling: contains_machine_local_path ignores HTTP and HTTPS URL spans so an official source URL renders as escaped prose, while file URLs, absolute POSIX paths, Windows drive paths, UNC paths and home-directory paths stay rejected.

When STE is requested, the field identifiers stored in the sidecar under `ste_checks` are `Task title`, `Completed`, `Verified`, `Blockers`, `Estimate`, `next_steps` and `user_input`. Each entry stores the mode, the sentence word counts and any violations. `Task title`, `Completed`, `Verified`, `Blockers`, `Estimate` and the next-step summaries use descriptive mode. User-input text uses procedural mode, and `user_input` also stores `generated_requests` with the same instruction, `target_checkpoint`, `kind`, `sentence_word_counts` and `violations`. Generated requests are checked in procedural mode.

## Manual checklist

An automated pass does not prove controlled-dictionary meanings, technical-noun status, active voice, imperative mood, one topic or one instruction. These rules need the documented editorial review before a report is described as STE-aligned in a stronger sense:

- Rules 1.1 to 1.4: use only approved words in the dictionary, with the approved meaning and part of speech.
- Rules 2.1 to 2.2: write noun groups of at most three words where the dictionary allows it.
- Rules 3.1 to 3.7: use permitted verb forms and the active voice.
- Rule 4.5: use articles and demonstrative adjectives correctly.
- Rules 5.2 to 5.4: write one instruction per sentence, use the imperative mood and state the condition before the action.
- Rule 6.1: give information gradually.
- Rules 6.4 and 6.5: keep paragraph topics and linking clear.
- Rules 9.2 to 9.4: keep terminology consistent across the report.
- Writing rules GR-1 to GR-8: review the Issue 9 grammar and writing rules. GR-1 covers the conjunction that. GR-2 covers the preposition with. GR-3 covers pronouns. GR-4 covers the pronoun this. GR-5 covers false friends. GR-6 covers Latin abbreviations. GR-7 covers inclusive language. GR-8 covers the possessive form.

## Residual limits

- The counter resolves double-quoted, single-quoted and curly-quoted titles, labels and personal names automatically when the closing quotation mark is present and unambiguous. Unquoted multiword titles and proper nouns, unmatched quotation marks and single quotation marks that overlap apostrophes need a manual decision and remain a documented limit.
- The automated screen is a bounded grammar and style aid. Dictionary meanings, technical-noun status, grammar quality, active voice, imperative mood, one topic per sentence and one instruction per sentence are not proved and remain manual review items.
- UK spelling is a local directive. The automated screen does not reject American spelling and relies on editorial review.
- The automated screen covers the listed rules only. It does not prove dictionary meanings, technical-noun status, active voice, imperative mood, one topic per paragraph or one instruction per sentence.
- A passing automated run supports the STE-aligned label only. It is not a compliance certificate and does not replace the required manual review.
- Comparative model evals for the STE-aligned report contract are deferred and unrun.
