# CI runtime compatibility note

The CI workflow previously referenced `actions/checkout@v4` and `actions/setup-node@v4`. The current Pages workflow already uses the v5 action releases. The CI workflow update is included in the security-review branch to align both workflows and avoid relying on older action runtime generations.

This note is historical implementation context; the authoritative workflow is `.github/workflows/ci.yml`.
