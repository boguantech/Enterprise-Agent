## ADDED Requirements

### Requirement: Contrast root stays blocked until it is measured

The system MUST NOT change secondary-text color classes as part of this change. Register #27 is vision-only, and the color is raw Tailwind `text-slate-400` / `text-slate-500` rather than a single token.

#### Scenario: No contrast edit lands

- **WHEN** this change is reviewed
- **THEN** no `text-slate-400` or `text-slate-500` class is darkened, and the recorded next step is to darken only text below WCAG AA 4.5:1 and show before/after screenshots before any edit

### Requirement: The contrast claim is measured, not judged

The register's R1 finding MUST be backed by computed WCAG ratios from the real pages before any color decision, so the next change starts from numbers instead of a screenshot opinion.

#### Scenario: Measured on the acceptance stack at 1440×900

- **WHEN** the contrast of the real pages is computed from their rendered styles (Lane: a one-off DOM measurement, since reverted with the other added fixtures)
- **THEN** the recorded readings are: `text-slate-400` resolves to `lab(65.53 -2.25 -14.51)` at **2.51–2.63:1**, `text-amber-500` at **2.13:1**, and `text-slate-500` at **4.35:1** on white — all below the 4.5:1 normal-text threshold, on 9–12px text
- **THEN** the affected routes and sample counts are recorded (samples: `/content/image` 51 in 8 groups, `/content/knowledge` 17 in 1, `/content` 15 in 3, `/content/offers` 10 in 3, `/dam` 8 in 1, `/admin/users` 8 in 2, `/settings` 6 in 5, `/dam/videos` 4 in 2, `/content/publish` 2 in 2)
