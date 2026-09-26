## ADDED Requirements

### Requirement: Account table columns fit their labels

The `/admin/users` account table MUST define column widths that sum to its minimum width, and the status text and the delete action MUST stay on one line.

#### Scenario: Status and delete no longer wrap by character

- **WHEN** the account table renders 「启用中」 and 「删除」
- **THEN** those cells use nowrap, the header row uses nowrap, and the column widths are 22/11/14/9/13/15/16 percent of `min-w-[1120px]`

#### Scenario: The action column is reachable without scrolling

- **WHEN** the table is rendered at 1440×900, where its container is 1118px wide
- **THEN** the table is 1120px — 2px wider than the container instead of the 162px it used to overflow — so 「重置密码」 and 「删除」 are on screen rather than clipped at the right edge
