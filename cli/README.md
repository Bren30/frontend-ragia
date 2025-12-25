# CLI helpers

- `generate-config`: genera `cdk.context.json` con project/env/región y flags comunes.
- `aws-exports`: toma outputs de deploy y crea `frontend/react-app/public/aws-exports.json`.
- `preflight`: valida prerequisitos (bucket de artefactos poblado si aplica, layer PyPDF2 presente, env vars básicas).
