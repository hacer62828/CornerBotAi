# Corner Bot AI

Corner Bot AI is an independent assistant project. Its first milestone is a server-side chat API powered by Cloudflare Workers AI. The planned Android client will be a native app that talks to this API; it will not be a website or WebView.

## Live development deployment

- Browser playground: https://cornerbot-ai-api.hacer62828.workers.dev/
- Health check: https://cornerbot-ai-api.hacer62828.workers.dev/health
- Chat endpoint: `POST https://cornerbot-ai-api.hacer62828.workers.dev/v1/chat/completions`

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
curl https://cornerbot-ai-api.hacer62828.workers.dev/v1/chat/completions \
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


## Cloud Blender modeling

Open the browser-based 3D Studio:

- https://cornerbot-ai-api.hacer62828.workers.dev/modeling

The 3D Studio sends a model description to the Worker. Workers AI creates a constrained JSON scene plan (not executable model-generated Python), and the Worker dispatches a `workflow_dispatch` run in GitHub Actions. A temporary GitHub-hosted Ubuntu runner installs Blender, renders the scene on CPU, and sends the PNG preview and editable `.blend` file back to the Worker. The runner is temporary; it starts for a job and shuts down afterward, so the user's phone or PC does not need to stay on.

### Required configuration

The live Worker has these bindings/secrets:

- Workers AI binding: `AI`
- Workers KV binding: `BLENDER_KV`, using the `cornerbot-blender-projects` namespace
- Worker secret: `API_KEY`, used by the 3D Studio and 3D API
- Worker secret: `GITHUB_TOKEN`, a fine-grained GitHub token scoped to this repository with Actions read/write and Contents read-only

The GitHub workflow is `.github/workflows/blender-render.yml`. It must remain on the repository's default branch because the Worker dispatches it from `main`.

### Upload your own model

In 3D Studio, use **Upload your own model** to choose a model file from your phone or computer. Corner Bot passes that exact file to the temporary GitHub Actions runner, imports it into Blender, then creates the editable `.blend` project, a PNG preview, and a GLB preview.

- Supported inputs: `.glb`, `.gltf`, `.fbx`, `.obj`, `.stl`, and `.ply`.
- Maximum upload size: 80 MiB.
- GLB is the simplest option because geometry and textures are normally bundled in one file.
- For OBJ/GLTF/FBX models with separate material or texture files, upload a ZIP containing the model and all companion files while preserving their folder structure.
- Temporary uploads are stored in KV in small chunks, removed after a successful render, and expire automatically after four hours if a job does not finish.

The built-in public model search remains available as an alternative. A user-uploaded file takes priority and is imported directly rather than replaced by an automatically searched model.

### API flow

1. `POST /v1/3d/jobs` with `{"prompt":"Create a detailed rally car" }` and `Authorization: Bearer YOUR_API_KEY`.
2. Poll `GET /v1/3d/jobs/{jobId}` until the job is `complete` or `failed`.
3. Fetch `GET /v1/3d/projects/{projectId}/preview` for the PNG or `GET /v1/3d/projects/{projectId}/blend` for the editable project.
4. To revise a project, submit another job with the same `projectId`.

The browser 3D Studio handles this flow and keeps the API key only in page memory. It does not save the key in browser storage.

### Limits

- Rendering is CPU-based at 720 × 720; there is no GPU rendering.
- Each project preview and `.blend` file is stored in KV with a 30-day expiry; job records expire after 14 days.
- GitHub Actions has monthly included usage limits. The free allowance depends on the GitHub plan and repository visibility; this is not unlimited compute. A render can take several minutes because the runner starts and installs Blender on demand.
- The Worker rejects scenes outside its supported primitive/material limits and rejects oversized render files.
- This is an early implementation. The first live render still needs to be tested end to end.
