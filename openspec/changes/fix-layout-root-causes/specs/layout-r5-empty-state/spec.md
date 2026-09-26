## ADDED Requirements

### Requirement: Script drawers say when nothing is linked

The `/dam` and `/dam/videos` detail drawers MUST render an empty-state line on 「关联的拍摄脚本」 when the script list has zero items.

#### Scenario: Dam drawer has no scripts

- **WHEN** the `/dam` drawer scripts tab is shown and `availableScripts` is empty
- **THEN** the panel shows 「暂无关联的拍摄脚本」 instead of only the explanatory sentence

#### Scenario: Video drawer has no scripts

- **WHEN** the `/dam/videos` drawer scripts tab is shown and `availableScripts` is empty
- **THEN** the panel shows 「暂无关联的拍摄脚本」
