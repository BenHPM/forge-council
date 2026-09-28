---
name: migration-secret-handling-policy
description: 凭证扫描命中时的处理方式——打包期排除 .env 类文件，绝不放宽扫描规则、绝不脱敏后提交
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 9d1d3dce-85ca-4191-be17-8301631bf6b7
  modified: 2026-09-24T11:51:46.694Z
---

打包迁移数据时若凭证扫描命中，唯一被接受的处理是**在打包期排除该文件类别**（robocopy `/XF` + 全树兜底删除 + 命中即 `exit 1`），
**不要**放宽/删除扫描正则，也**不要**把密钥脱敏后提交（脱敏后的密钥无用，只污染历史）。

**Why:** 密钥一旦进 git 历史就永久存在，事后删文件无效。2026-09 打包时 `skills/vision/.env` 携带真实 OpenRouter key
被扫出，`.gitignore` 里的 `!migration/**` 例外规则会连带撤销 `.env` 规则把它放行。

**How to apply:** 改 `scripts/pack-migration.ps1`，不动 `$patterns`。相关：[[forgecouncil-migration-payload-2026-09]]
