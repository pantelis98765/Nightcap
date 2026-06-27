# Nightcap

A lightweight cocktail-recipe REST API packaged as a Docker container.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/healthz` | Health check |
| GET | `/recipes` | List all recipes |
| GET | `/recipes/:name` | Get a single recipe by name |

## Run locally

```bash
# With Docker Compose
docker compose up

# Or pull the pre-built image
docker run -p 3000:3000 ghcr.io/pantelis98765/nightcap:latest
```

## Docker image

Images are published automatically to the GitHub Container Registry on every push to `main` and on version tags (`v*.*.*`).

```
ghcr.io/pantelis98765/nightcap:latest
ghcr.io/pantelis98765/nightcap:sha-<short-sha>
ghcr.io/pantelis98765/nightcap:1.0.0   # on release tags
```

## CI / Auto-Build

The workflow at `.github/workflows/docker-build.yml`:

- **Pull requests** → builds the image to verify it compiles (no push)
- **Push to `main`** → builds multi-arch image (`linux/amd64` + `linux/arm64`) and pushes `latest` + `sha-<sha>` tags
- **Version tags (`v*.*.*`)** → pushes semantic-version tags as well

Authentication uses the built-in `GITHUB_TOKEN` — no extra secrets needed.
