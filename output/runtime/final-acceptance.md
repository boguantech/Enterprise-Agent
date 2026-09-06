# Runtime acceptance evidence
- Real DAM IAM HMAC actor creation: passed; actor `65f87caa-7356-437c-a1b3-6cb75bdd1042` / `runtime3@example.com`.
- DAM missing-signature rejection: 401.
- Cross-workspace unauthenticated access rejection: 403.
- Browser screenshot: `output/playwright/unified-auth/login.png`.
- Compose: postgres and redis healthy; Content, DAM, frontend running.
- Health: Content 200; DAM 200; frontend login 200.
- Golden Seed: blocked; `app.scripts.golden_seed` and requested fixture directory are absent in current Content source.
- GitHub push: previously blocked by github.com:443 connection failure.
