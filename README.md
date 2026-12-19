# Corner Bot AI

Corner Bot AI is an independent assistant project. Its first milestone is a server-side chat API powered by Cloudflare Workers AI. The planned Android client will be a native app that talks to this API; it will not be a website or WebView.

## Live development deployment

- Browser playground: https://cornerbot-ai-api.silsalkurainers.workers.dev/
- Health check: https://cornerbot-ai-api.silsalkurainers.workers.dev/health
- Chat endpoint: `POST https://cornerbot-ai-api.silsalkurainers.workers.dev/v1/chat/completions`

The chat endpoint requires the private `API_KEY` Worker secret. Until that secret is configured, chat requests return `503 API authentication is not configured`. The playground asks for the key and keeps it only in page memory; it does not save chats or the key.

### Configure the temporary development key

In the Cloudflare dashboard, open Workers & Pages → `cornerbot-ai-api` → Settings → Variables and Secrets → Add → Secret.

- Variable name: `API_KEY`
- Value: generate a long, unique random value and keep it private.
- Save and deploy the Worker.

Then open the playground link, paste that same value into the API-key field, and send a message. Do not put this key in GitHub or inside an Android APK. This temporary bearer-key setup is for development; the planned app will use a proper user-authentication flow.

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

1. Finish the temporary API-key setup and verify live chat requests.
2. Build the native Android client.
3. Add Google sign-in and persistent chat storage/memory.
4. Curate a training dataset and train a custom LoRA adapter for Corner Bot.

The public playground is a development interface, not a production app. Add stronger authentication, abuse protection, and usage limits before wider release.


## Cloud Blender modeling (new feature branch)

The Blender prototype lets the Android client submit a modeling request and then close the app. A Cloudflare Queue processes the request in the background. The Worker asks the AI model for a constrained scene description, a private Linux Container runs Blender in background mode, and R2 stores the rendered PNG, editable `.blend` project, and scene description.

The renderer does **not** execute Python written by the model. The model returns a limited JSON scene plan (supported primitives, transforms, materials, camera and lighting); the Blender script validates that plan and creates the scene. This is intentionally safer than executing unrestricted generated scripts.

### Cloud services

- Workers AI: converts the user's description into a scene plan.
- Workers + Queues: accept jobs and process them after the Android request ends.
- Cloudflare Containers: run headless Blender on demand.
- R2: persist Blender projects and preview images between jobs.
- Durable Objects: manage the renderer container lifecycle.

The container is started when a render job arrives and is allowed to sleep after five minutes without work. Project files live in R2, not in the temporary container filesystem.

### One-time Cloudflare setup

This feature requires a **Workers Paid** plan for Containers. The configured renderer uses the `standard-4` CPU instance (4 vCPU and 12 GiB memory). The current Container instance types are CPU/memory/disk sizes; this implementation uses CPU rendering, not GPU rendering. Container usage is billed separately from storage and queue use, so check the current Cloudflare pricing before enabling it.

Create the bucket and queues:

```sh
npx wrangler r2 bucket create cornerbot-blender-projects
npx wrangler queues create cornerbot-blender-jobs
npx wrangler queues create cornerbot-blender-jobs-dlq
```

Set the existing Worker API secret if it has not already been set:

```sh
npx wrangler secret put API_KEY
```

Then deploy from the repository root with Docker running:

```sh
npx wrangler deploy
```

The first deployment builds the Blender container image, so it takes longer than a Worker-only deployment. The queue and R2 bucket names must match `wrangler.toml`.

### Android API flow

All endpoints use the existing `Authorization: Bearer YOUR_API_KEY` header during development. Do not embed a permanent shared API key in a public APK; replace the temporary key with per-user authentication before release.

1. Submit a new model:

```http
POST /v1/3d/jobs
Content-Type: application/json
Authorization: Bearer YOUR_API_KEY

{"prompt":"Create a detailed low-poly rally car with four wheels, windows and rally lights."}
```

The response is `202 Accepted` and contains `jobId`, `projectId`, and `statusUrl`. The app can close after this response; processing continues in the queue.

2. Poll `GET /v1/3d/jobs/{jobId}` until `status` is `complete` or `failed`. Jobs move through `queued`, `rendering`, and a terminal state.

3. When complete, load the PNG from `GET /v1/3d/projects/{projectId}/preview`. Download the editable Blender file from `GET /v1/3d/projects/{projectId}/blend`.

4. To revise a model, submit another `POST /v1/3d/jobs` with the same `projectId` and a new prompt, for example `{"projectId":"THE_PROJECT_ID","prompt":"Make the wheels larger and change the paint to dark blue."}`. Corner Bot uses the saved scene plan as context and keeps the project ID.

### Current prototype limits

- Scene plans support cubes, cylinders, spheres, cones, toruses, planes and text objects, with materials, transforms and bevels.
- A render is a 720 × 720 CPU preview. It is intended for iteration, not final production rendering.
- The API can preserve and revise the saved scene, but the Android UI still needs to call the endpoints and display the preview. This repository currently contains the Worker backend rather than the native Android application.
- The renderer rejects oversized projects and scenes with more than 64 objects. It also never executes arbitrary Python returned by the AI model.
- This is a first end-to-end implementation and still needs a deployed Cloudflare environment plus a live render test before it can be called operational.
