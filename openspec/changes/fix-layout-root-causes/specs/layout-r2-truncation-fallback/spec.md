## ADDED Requirements

### Requirement: Truncated variable text exposes its full source

The UI MUST set a `title` to the full source string on variable text (user content, titles, names, filenames) that uses `truncate` or `line-clamp` and has no `title` on the element or an ancestor. The attribute MUST be omitted when the source string is empty. Static labels that cannot overflow MUST NOT gain a `title`.

#### Scenario: Sidebar workspace names collide when truncated

- **WHEN** the sidebar renders a workspace name with `truncate`
- **THEN** the name element has a `title` equal to the full workspace name, so two names that share a truncated prefix remain distinguishable

#### Scenario: Publish card title is summarized and clamped

- **WHEN** a publish card renders a title through `summarize` and `line-clamp`
- **THEN** the heading's `title` is the unsummarized source title, and the clamped summary's `title` is the full content text when that text is non-empty

#### Scenario: Offers drawer filename is truncated

- **WHEN** the offers asset drawer heading truncates `title || file_name`
- **THEN** the heading's `title` is that same full string

#### Scenario: Static label cannot overflow

- **WHEN** a truncated element renders a fixed label such as the offer overview's capability labels and details, the brand-kit colour role label resolved from a closed role map, or a settings tab name already handled by marquee
- **THEN** no additional `title` is added

### Requirement: An authored placeholder fits the control that shows it

A form control MUST be tall enough for its own placeholder. A field may scroll a long value the user typed; it may never scroll its own placeholder, because that text is guidance the reader is meant to see. Shortening the placeholder is not an acceptable fix where the copy is required to be derived from context.

#### Scenario: The image brief field at rest

- **WHEN** `/content/image` renders the 「图片描述」 field in its resting state
- **THEN** the field's `scrollHeight` does not exceed its `clientHeight`, so the whole context-derived placeholder is visible instead of being cut by the bottom border

#### Scenario: The derived placeholder is kept

- **WHEN** the field's resting height is chosen
- **THEN** the placeholder remains `placeholder={imageBriefPlaceholder}` — the context sentence, not a shorter hardcoded one
