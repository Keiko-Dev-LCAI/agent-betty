# Handing off the Agent Betty demo

The product is the self-hosted kit. agentbetty.win is only a demo.

## What runs the demo

- Railway project `agentbetty`: the app service `agentbetty-demo`, the private `betty-browser` service, and one volume.
- Domain `agentbetty.win` on Cloudflare, on the current host's account.
- The sample biller is not its own service. It is served by the app when the request Host is the app's `*.up.railway.app` hostname.

The Railway usage page is behind the project login. This file does not copy that account view. The public size estimate, read on 2026-12-17 from a 7-day estimate, is in the README: the browser about 549 MB (about $5.40 a month at that size) and the app about 131 MB (about $1.30 a month), about $6.70 a month of usage together.

Keep awake, in Settings, keeps that browser service running during chosen hours so a pay run does not wait for a cold start. It costs more than letting the service sleep, and more than the 2026-12-17 browser figure above. Turning off Railway Serverless on betty-browser is the other way to stop the sleep. The demo leaves Keep awake off.

## Backups

Railway's volume backups are the first line, and they move with the project when it is handed off. On the app service, open the volume Backups tab. Daily keeps 6 days, weekly keeps 27 days, and monthly keeps 89 days. Restore is the Restore button on a backup in that tab. It mounts a new volume and leaves the old one unmounted. Do not copy plan prices into this file.

The Owner can also download an encrypted `.betty-backup` from Settings. That file needs the owner's wallet to read the records. It is a second copy, not a replacement for the volume backup.

## Option 1, hand off

The DAO takes over.

1. Transfer the Railway project to their workspace, or they deploy the template themselves.
2. Point or transfer the domain.
3. They set their own `SESSION_SECRET`, `BROWSER_TOKEN`, and their own Lightchain key.

The current host's values are never handed over.

## Option 2, shut down

1. Set `DEMO_CLOSED=1` on the app. The site then serves only a static page that says the demo has ended. It shows a repo link only when `PUBLIC_REPO_URL` is an https link. There is no sign-in and no browser call. `/api/health` stays up so the host can see the build.
2. Delete the `betty-browser` service.
3. Delete the volume and the app.

Demo data is sample-only. Nothing needs exporting.
