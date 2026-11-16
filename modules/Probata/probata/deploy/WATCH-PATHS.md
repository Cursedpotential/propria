# Coolify watch paths: Go engine services

> _Byline: Claude Code · Sonnet 5 · 2026-09-02 (first version); rewritten Claude Code · Opus 5.5 · 2026-11-12 after the engine's `vendor/` folder was dropped (owner)._

Coolify matches watch paths against **repository-root paths**, so every pattern carries the `modules/Probata/probata/` prefix. Auto-deploy is off on purpose. These paths only matter if it is turned back on, but they should still describe what changes each image.

## How the Go images get their dependencies (since 2026-11-12)

- `modules/engine/vendor/` was dropped (owner, 2026-11-12). Modules are downloaded at build time and pinned by `go.sum`. Builds use a BuildKit cache, `id=propria-gomod` at `/go/pkg/mod`.
- `modules/engine/go.mod` has `replace github.com/lowcarbdev/sbv => ../forks/sbv`, so every Go Dockerfile copies `modules/forks/sbv/` beside the engine. `.dockerignore` re-includes `modules/forks/sbv/`.
- A change in `modules/forks/sbv/` therefore changes the built binary, so `forks/sbv` is a watch path for every Go app.
  - Under vendoring, an SBV edit only reached the build after someone re-ran `go mod vendor`. The vendored SBV copy had fallen behind the fork's `sms_xml_importer.go` fix.

## Per-app watch paths

### `proffer-worker` (`deploy/proffer-worker.yaml`, build context: repo root)

```
modules/Probata/probata/modules/engine/**
modules/Probata/probata/modules/forks/sbv/**
modules/Probata/probata/deploy/docker/proffer-worker/**
modules/Probata/probata/deploy/docker/temporal-worker/requirements-chunking.txt
modules/Probata/probata/deploy/proffer-worker.yaml
modules/Probata/probata/server/**
modules/Probata/probata/scripts/**
modules/Probata/probata/sql/**
modules/Probata/probata/requirements*.txt
modules/Consignatio/Intake/backend/src/**
modules/Consignatio/Intake/backend/pyproject.toml
modules/Consignatio/ContainerStudio/src/**
modules/Consignatio/ContainerStudio/pyproject.toml
```

The four Consignatio paths (Claude Code · Opus 5.5 · 2026-11-16, task pymove) are the code of the child-process steps
the Go worker runs (`engine/steprunner`, `server/pystep.py`), installed into this image.

### `proffer-starter`, `parser-activity-runtime`, `tool-gateway`, `tsnet-front` (build context: Probata module root)

```
modules/Probata/probata/modules/engine/**
modules/Probata/probata/modules/forks/sbv/**
modules/Probata/probata/deploy/docker/<app>/**
modules/Probata/probata/deploy/<app>.yaml
```
