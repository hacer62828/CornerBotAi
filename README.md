# Corner Bot AI

Corner Bot AI is an independent assistant project. Its first milestone is a server-side chat API powered by Cloudflare Workers AI. The planned Android client will be a native app that talks to this API; it will not be a website or WebView.

## Live development deployment

- Browser playground: https://cornerbot-ai-api.silsalkurainers.workers.dev/
- Health check: https://cornerbot-ai-api.silsalkurainers.workers.dev/health
- Chat endpoint: `POST https://cornerbot-ai-api.silsalkurainers.workers.dev/v1/chat/completions`

The chat endpoint requires the private `API_KEY` Worker secret. A temporary development secret is configured on the live Worker as of 2026-12-19; its value is not stored in this repository. The playground asks for the key and keeps it only in page memory; it does not save chats or the key.

Keep the development key private. Do not put it in GitHub or inside an Android APK. This temporary bearer-key setup is for development; the planned app will use a proper user-authentication flow.

### Rotate the temporary development key

In the Cloudflare dashboard, open Workers & Pages → `cornerbot-ai-api` → Settings → Variables and Secrets → Add → Secret.

- Variable name: `API_KEY`
- Value: generate a long, unique random value and keep it private.
- Save and deploy the Worker.

Then open the playground link and paste that same value into the API-key field. Do not commit the key.

## Current backend

- Runtime: Cloudflare Workers
- Inference: Cloudflare Workers AI
- Initial foundation model: `@cf/mistral/mistral-7b-instruct-v0.2-lora`
- API: `GET /health` and authenticated `POST /v1/chat/completions`
- Browser test UI: `GET /` and `GET /playground`
- No Google sign-in or persistent chat storage yet.
- The model is currently the base model; a custom Corner Bot LoRA adapter has not been trained.

## Local development

1. Install Node.js and Wrangler.
2. Run `npm install --save-dev wrangler typescript`.
3. Authenticate with `npx wrangler login`.
4. Run `npx wrangler dev`.

The Worker needs a Workers AI binding named `AI`, configured in `wrangler.toml`. For local chat testing, add an `API_KEY` value to a local `.dev.vars` file (do not commit that file).

## API example

```sh
curl https://cornerbot-ai-api.silsalkurainers.workers.dev/v1/chat/completions \
  -H 'content-type: application/json' \
  -H 'authorization: Bearer YOUR_API_KEY' \
  -d '{
    "messages": [
      { "role": "user", "content": "Explain what a Python function is." }
    ]
  }'
```

## Next milestones

1. Verify live chat requests with the configured temporary development key.
2. Build the native Android client.
3. Add Google sign-in and persistent chat storage/memory.
4. Curate a training dataset and train a custom LoRA adapter for Corner Bot.

The public playground is a development interface, not a production app. Add stronger authentication, abuse protection, and usage limits before wider release.
