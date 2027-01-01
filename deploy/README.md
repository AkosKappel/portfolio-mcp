# Production deployment

The live server runs from its own folder, not from this repository, so the development
checkout can change without touching it. It is stateless: no database, no volumes.

|                 | Development                      | Production                                                                   |
| --------------- | -------------------------------- | ---------------------------------------------------------------------------- |
| Folder          | `~/projects/portfolio-mcp`       | `~/deploy/portfolio-mcp`                                                     |
| Compose project | none                             | `portfolio-mcp-prod`                                                         |
| Server          | `uv run portfolio-mcp` on `8000` | image from GHCR behind nginx on `127.0.0.1:8088`, public via Cloudflare Tunnel |

## First setup

1. Create the GitHub repository `AkosKappel/portfolio-mcp`, push `main` and wait for CI to
   publish the image. Make the package public (GitHub, Packages, `portfolio-mcp`, Package
   settings, Change visibility), so the server pulls it without logging in.
2. Create the tunnel and its DNS record (needs `~/.cloudflared/cert.pem`, see
   `infra/runbooks/new-public-app.md`):

   ```bash
   cloudflared tunnel create portfolio-mcp
   cloudflared tunnel route dns portfolio-mcp mcp.akoskappel.dev
   ```

3. Create the folder and copy the files from this directory:

   ```bash
   mkdir -p ~/deploy/portfolio-mcp/cloudflared ~/deploy/portfolio-mcp/nginx ~/logs/portfolio-mcp
   cp deploy/compose.yaml deploy/compose.cloudflare.yaml deploy/deploy.sh deploy/smoke.sh ~/deploy/portfolio-mcp/
   cp deploy/nginx/default.conf ~/deploy/portfolio-mcp/nginx/
   cp deploy/.env.example ~/deploy/portfolio-mcp/.env && chmod 600 ~/deploy/portfolio-mcp/.env
   (umask 077; printf 'TUNNEL_TOKEN=%s\n' "$(cloudflared tunnel token portfolio-mcp)" > ~/deploy/portfolio-mcp/cloudflared/tunnel.env)
   ```

4. Fill in `GROQ_API_KEY` and `GEMINI_API_KEY` in `.env` (free tiers, no payment method), and
   a Logfire API key after `Authorization=` in `OTEL_EXPORTER_OTLP_HEADERS` (create a free
   Logfire project in the EU region, then Settings, API keys, New API key with only Send
   telemetry; the server and the weekly eval each get their own key).
5. Deploy: `cd ~/deploy/portfolio-mcp && ./deploy.sh`. It sets `IMAGE_TAG`, so the
   placeholder in `.env` needs no edit.
6. Check that `docker compose logs cloudflared` shows four `Registered tunnel connection`
   lines and that `https://mcp.akoskappel.dev/health` answers `ok` from a phone on mobile data.

## Deploy a new version

After CI on `main` is green, in `~/deploy/portfolio-mcp`:

```bash
./deploy.sh
```

It finds the commit of the latest green CI run (`gh`), checks that the image exists, sets
`IMAGE_TAG`, pulls, starts, waits for the health check and runs `smoke.sh` against the
public URL (health, then a `list_pages` call that reads the live portfolio). Each deploy is
appended to `deploys.log`. Running it again after a failed deploy deploys again.
`./deploy.sh sha-1234567` deploys a given tag, which is also how to go back.

When a file in this `deploy/` folder changed, copy it to the deploy folder before running
the script; after a change to `nginx/default.conf`, `docker compose exec nginx nginx -s reload`.
