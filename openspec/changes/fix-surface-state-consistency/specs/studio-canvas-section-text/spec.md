## ADDED Requirements

### Requirement: The studio canvas follows refined section text
The studio canvas MUST display the joined text of a creation's sections whenever sections exist, and MUST fall back to the creation content, script, or body only when no section text exists.

#### Scenario: A section is refined
- **WHEN** a section refine completes and writes the new text into the creation's structured sections
- **THEN** the canvas shows the joined section text, including the refined section, rather than the pre-refine body

#### Scenario: A creation has no sections
- **WHEN** the canvas renders a creation with no structured sections
- **THEN** it shows the creation content, script, or body as before
