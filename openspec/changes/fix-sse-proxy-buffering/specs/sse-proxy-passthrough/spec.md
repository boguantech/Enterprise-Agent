## ADDED Requirements

### Requirement: Streams pass through the origin incrementally

The same-origin frontend MUST NOT compress proxied responses, because compression
requires buffering the whole body and therefore destroys server-sent events.

#### Scenario: A generation stream through the frontend origin

- **WHEN** a client posts to a streaming studio endpoint through the frontend
  origin with an `Accept-Encoding` that would allow gzip
- **THEN** the response carries no `Content-Encoding`, the body arrives in many
  chunks rather than one, and the first chunk arrives within a small fraction of
  the total duration

#### Scenario: The reasoning panel

- **WHEN** the user starts 选题/图文/脚本 generation, 知识问答, or an AI 助手 turn
- **THEN** the 「思考过程」 text grows while the run is in flight instead of
  appearing complete at the end
