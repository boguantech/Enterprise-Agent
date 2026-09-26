## 1. The Fix

- [x] 1.1 Set `compress: false` in `frontend/next.config.ts`, with the measurements and the reasoning in the comment.
- [x] 1.2 Add `frontend/tests/settings-wiring-static.test.mjs` guard: the studio still streams and the origin disables compression.

## 2. Measured Evidence

`POST /api/v1/apps/topic-studio/run/stream`, `count: 1`, same session cookie, same
payload, `compress: false` on the client so Node does not transparently decode:

| path | Content-Encoding | chunks | first chunk | events |
|---|---|---|---|---|
| frontend origin **before** | `gzip` | 6 | 13 531 ms (of 13 964 ms) | 1011 thinking |
| content-api direct | none | 746 | 32 ms (of 8 060 ms) | 896 thinking |
| frontend origin **after** | none | **892** | **693 ms** (of 11 688 ms) | 1258 thinking |
| TLS edge (8443), after | none | **2228** | **73 ms** (of 18 098 ms) | 2503 thinking |

The last row is the public edge from `harden-deployment-and-recovery`: it confirms
that terminating TLS in front of the origin does not bring the buffering back.

## 3. End-to-End Behaviour

Measured with throwaway probes during the run (removed afterwards, per the
operator's instruction to revert added fixtures). The 「思考过程」 panel's text was
sampled every 400 ms during real generations; growth steps are the samples where
the text got longer:

| surface | mode | thinking chars | growth steps |
|---|---|---|---|
| 选题 | default | 1000 (panel cap) | 7 and 9 across two runs |
| 图文 | default | 1000 | 15 and 17 across two runs |
| 脚本 | batch on (default) | n/a — batch streams one version per event into the canvas | canvas 816 / 994 chars |
| 脚本 | batch off | 1000 | 9 and 11 across two runs |

A single late blob would have produced 0–1 growth steps, which is exactly what the
pre-fix behaviour measured.

## 4. Verification

- [x] 4.1 `node --test frontend/tests/*.test.mjs` passes with the new guard.
- [x] 4.2 The frontend image was rebuilt and the acceptance stack re-measured (rows in §2).
- [x] 4.3 The browser suites that existed at the time were re-run against the rebuilt origin: 26 passed, 0 failed. Those suites were later reverted with the rest of the added fixtures.
