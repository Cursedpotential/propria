# RAGFlow frontend donor

Source is [infiniflow/ragflow at `551ef9272a37521f63714d41e73371af0c07e9fe`](https://github.com/infiniflow/ragflow/tree/551ef9272a37521f63714d41e73371af0c07e9fe), under the included Apache-2.0 license. This tree contains upstream `web/` and its sibling API reference Markdown. The settings screen imports that document during the Vite build. `.gitattributes` preserves upstream source bytes across platforms. [Upstream build](https://github.com/infiniflow/ragflow/blob/551ef9272a37521f63714d41e73371af0c07e9fe/Dockerfile#L155) · [Browser import](web/src/pages/user-setting/setting-api/index.tsx)

Build on the VPS devbox from `web/` with the pinned lockfile and upstream production mode.

```sh
npm ci --no-audit --no-fund
VITE_BUILD_SOURCEMAP=false VITE_MINIFY=esbuild npm run build
```

The build emits `web/dist`. The untouched web source targets upstream RAGFlow JSON, preview, and SSE routes. The integration audit maps these calls to existing Platform API owners and identifies gaps for the replacement application. [API audit](../../../../../../docs/reviews/2026-12-04-ragflow-platform-api-audit.md) · [Backend donor](../ragflow-backend/UPSTREAM.md)
