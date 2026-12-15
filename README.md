# Corner Bot AI

Corner Bot AI is an independent assistant project. The first milestone is a server-side chat API powered by Cloudflare Workers AI. The Android client will be a native app that talks to this API; it will not be a website or WebView.

## Current backend

- Runtime: Cloudflare Workers
- Inference: Cloudflare Workers AI
- Initial foundation model: `@cf/mistral/mistral-7b-instruct-v0.2-lora`
- API: `GET /health` and `POST /v1/chat/completions`
- No Google sign-in, persistent chat storage, or app UI yet.

## Develop locally

1. Install Node.js and Wrangler.
2. Run `npm install --save-dev wrangler typescript`.
3. Authenticate with `npx wrangler login`.
4. Run `npx wrangler dev`.

The Worker needs a Workers AI binding, configured in `wrangler.toml`.

## Test

Health check:

```sh
curl http://localhost:8787/health
```

Chat:

```sh
curl http://localhost:8787/v1/chat/completions \
  -H 'content-type: application/json' \
  -d '{
    "messages": [
      { "role": "user", "content": "Explain what a Python function is." }
    ]
  }'
```

## Important

This is an initial development API, not a production deployment. Before making it publicly available, add authentication, abuse protection, and usage limits. Never embed a Cloudflare API token or private server secret in the Android app.

The first version uses the selected base model so the API can be tested. The custom Corner Bot LoRA adapter will be trained and connected in a later model-training step.
