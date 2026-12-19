import { DurableObject } from "cloudflare:workers";

const MODEL_ID = "@cf/mistral/mistral-7b-instruct-v0.2-lora";
const MAX_CHAT_BODY = 64_000;
const MAX_PROMPT_CHARS = 1_600;
const MAX_PROJECT_BYTES = 12 * 1024 * 1024;
const MAX_PREVIEW_BYTES = 4 * 1024 * 1024;
const VALID_OBJECT_TYPES = new Set(["cube", "cylinder", "sphere", "cone", "torus", "plane", "text"]);
const PROJECT_ID_PATTERN = /^[a-zA-Z0-9_-]{1,64}$/;

const SYSTEM_PROMPT = `You are Corner Bot, an independent AI assistant.
You help with general conversation, explanations, problem solving, and programming.
Be accurate, clear, and honest about uncertainty. For coding, provide practical,
correct explanations and code. Do not claim to have run code or accessed systems
unless that actually happened. Keep the tone natural and helpful.`;

const SCENE_PLANNER_PROMPT = `You are Corner Bot's 3D scene planner. Convert the user's request into a Blender scene plan.
Return ONLY one valid JSON object. Never return Python, scripts, markdown, or commentary.
The JSON shape is:
{
  "title": "short model name",
  "description": "one-sentence description",
  "objects": [
    {
      "type": "cube | cylinder | sphere | cone | torus | plane | text",
      "name": "clear object name",
      "location": [x, y, z],
      "rotation_degrees": [x, y, z],
      "scale": [x, y, z],
      "bevel": 0.0,
      "material": {
        "color": [red, green, blue, alpha],
        "metallic": 0.0,
        "roughness": 0.45
      },
      "text": "only for type=text"
    }
  ],
  "camera": { "location": [7, -9, 7], "target": [0, 0, 0] },
  "background_color": [0.018, 0.022, 0.03, 1],
  "ground": true
}
Rules:
- Use 1 to 64 objects. Use only the listed primitive types.
- Use realistic proportions, sensible spacing, and distinct materials.
- Each location and rotation must be a three-number array. Each scale component must be positive.
- Material color values must be between 0 and 1. Metallic and roughness must be between 0 and 1.
- Bevel must be between 0 and 0.5. Keep object names short.
- For vehicles, assemble a coherent recognizable vehicle from a long low body, cabin, four wheels, windows, lights, grille and smaller details. Cylinders used as wheels should be rotated 90 degrees around X so their axes point sideways.
- For machinery or furniture, use multiple appropriately sized parts rather than one oversized primitive.
- If an existing scene is supplied, use it as the starting design and return the complete updated scene plan, preserving parts the user did not ask to change.
- Set the camera far enough away to frame the complete model. Aim it at the center of the model.
- Keep the object count practical; avoid tiny decorative parts that do not improve the result.`;

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "Content-Type, Authorization",
  "content-type": "application/json; charset=utf-8",
};

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: corsHeaders });
}

function authorizationError(request, env) {
  if (!env.API_KEY) {
    return json({ error: { message: "API authentication is not configured" } }, 503);
  }
  const authorization = request.headers.get("authorization") || "";
  const suppliedKey = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
  if (suppliedKey.length !== env.API_KEY.length || suppliedKey !== env.API_KEY) {
    return json({ error: { message: "Unauthorized" } }, 401);
  }
  return null;
}

function isValidProjectId(value) {
  return typeof value === "string" && PROJECT_ID_PATTERN.test(value);
}

function bytesToBase64(bytes) {
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + 0x8000, bytes.length)));
  }
  return btoa(binary);
}

function base64ToBytes(value, maxBytes) {
  if (typeof value !== "string" || value.length > Math.ceil(maxBytes / 3) * 4 + 8) {
    throw new Error("Renderer returned a file that is too large");
  }
  const binary = atob(value);
  if (binary.length > maxBytes) throw new Error("Renderer returned a file that is too large");
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

function extractJson(text) {
  if (typeof text !== "string") throw new Error("The scene planner returned no text");
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("The scene planner did not return valid JSON");
  return JSON.parse(text.slice(start, end + 1));
}

function validateScenePlan(plan) {
  if (!plan || typeof plan !== "object" || Array.isArray(plan)) {
    throw new Error("The scene planner returned an invalid scene");
  }
  if (typeof plan.title !== "string" || !plan.title.trim() || plan.title.length > 100) {
    throw new Error("The scene planner returned an invalid title");
  }
  if (!Array.isArray(plan.objects) || plan.objects.length < 1 || plan.objects.length > 64) {
    throw new Error("The scene must contain between 1 and 64 objects");
  }
  for (const [index, item] of plan.objects.entries()) {
    if (!item || typeof item !== "object" || !VALID_OBJECT_TYPES.has(item.type)) {
      throw new Error(`The scene contains an unsupported object at position ${index + 1}`);
    }
    for (const key of ["location", "rotation_degrees", "scale"]) {
      const vector = item[key];
      if (!Array.isArray(vector) || vector.length !== 3 ||
          !vector.every((n) => typeof n === "number" && Number.isFinite(n))) {
        throw new Error(`Object ${index + 1} has invalid ${key}`);
      }
    }
    if (!item.scale.every((n) => n > 0 && n <= 100)) {
      throw new Error(`Object ${index + 1} has an invalid scale`);
    }
    if (typeof item.name !== "string" || !item.name.trim() || item.name.length > 64) {
      throw new Error(`Object ${index + 1} has an invalid name`);
    }
    const material = item.material || {};
    const color = material.color;
    if (!Array.isArray(color) || color.length !== 4 ||
        !color.every((n) => typeof n === "number" && Number.isFinite(n) && n >= 0 && n <= 1)) {
      throw new Error(`Object ${index + 1} has an invalid material color`);
    }
    if (![material.metallic ?? 0, material.roughness ?? 0.45]
      .every((n) => typeof n === "number" && Number.isFinite(n) && n >= 0 && n <= 1)) {
      throw new Error(`Object ${index + 1} has invalid material settings`);
    }
    const bevel = item.bevel ?? 0;
    if (typeof bevel !== "number" || !Number.isFinite(bevel) || bevel < 0 || bevel > 0.5) {
      throw new Error(`Object ${index + 1} has an invalid bevel value`);
    }
    if (item.type === "text" && (typeof item.text !== "string" || !item.text.trim() || item.text.length > 120)) {
      throw new Error(`Text object ${index + 1} is missing its text`);
    }
  }
  return plan;
}

async function makeScenePlan(env, prompt, existingScene) {
  const request = {
    request: prompt,
    existing_scene: existingScene || null,
    instruction: existingScene
      ? "Edit the existing model according to the request and return the complete updated scene."
      : "Create a new model from the request."
  };
  const result = await env.AI.run(MODEL_ID, {
    messages: [
      { role: "system", content: SCENE_PLANNER_PROMPT },
      { role: "user", content: JSON.stringify(request) }
    ],
    max_tokens: 2048,
    temperature: 0.25
  });
  const raw = result?.response ?? result?.output_text ?? "";
  return validateScenePlan(extractJson(raw));
}

async function readJsonObject(bucket, key) {
  const object = await bucket.get(key);
  if (!object) return null;
  try {
    return await object.json();
  } catch {
    return null;
  }
}

async function saveJob(bucket, jobId, patch) {
  const key = `jobs/${jobId}.json`;
  const current = await readJsonObject(bucket, key) || { id: jobId };
  const next = { ...current, ...patch, updatedAt: new Date().toISOString() };
  await bucket.put(key, JSON.stringify(next), {
    httpMetadata: { contentType: "application/json; charset=utf-8" }
  });
  return next;
}

async function submit3DJob(request, env) {
  const authError = authorizationError(request, env);
  if (authError) return authError;
  if (!env.AI || !env.BLENDER_FILES || !env.BLENDER_JOBS || !env.BLENDER_RUNTIME) {
    return json({ error: { message: "The 3D service is not fully configured yet" } }, 503);
  }

  const contentLength = Number(request.headers.get("content-length") || "0");
  if (contentLength > 12_000) {
    return json({ error: { message: "Request is too large" } }, 413);
  }

  let body;
  try {
    body = await request.json();
  } catch {
    return json({ error: { message: "Request body must be valid JSON" } }, 400);
  }
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return json({ error: { message: "Request body must be a JSON object" } }, 400);
  }

  const prompt = typeof body.prompt === "string" ? body.prompt.trim() : "";
  if (!prompt || prompt.length > MAX_PROMPT_CHARS) {
    return json({ error: { message: `prompt must contain 1 to ${MAX_PROMPT_CHARS} characters` } }, 400);
  }

  let projectId = body.projectId;
  if (projectId === undefined || projectId === null || projectId === "") {
    projectId = crypto.randomUUID();
  } else if (!isValidProjectId(projectId)) {
    return json({ error: { message: "projectId may contain only letters, numbers, underscores and hyphens (up to 64 characters)" } }, 400);
  }

  const existingScene = await readJsonObject(env.BLENDER_FILES, `projects/${projectId}/scene.json`);
  let plan;
  try {
    plan = await makeScenePlan(env, prompt, existingScene);
  } catch (error) {
    console.error("Scene planning failed", error);
    return json({ error: { message: "Corner Bot could not create a valid 3D scene plan. Try describing the model more clearly." } }, 502);
  }

  const jobId = crypto.randomUUID();
  const job = {
    id: jobId,
    projectId,
    status: "queued",
    prompt,
    title: plan.title,
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString()
  };

  try {
    await env.BLENDER_FILES.put(`jobs/${jobId}.json`, JSON.stringify(job), {
      httpMetadata: { contentType: "application/json; charset=utf-8" }
    });
    await env.BLENDER_JOBS.send({ jobId, projectId, plan });
  } catch (error) {
    console.error("Could not enqueue Blender job", error);
    await saveJob(env.BLENDER_FILES, jobId, { status: "failed", error: "Could not add the render job to the queue" });
    return json({ error: { message: "The 3D render queue is unavailable" } }, 503);
  }

  return json({
    jobId,
    projectId,
    status: "queued",
    statusUrl: `/v1/3d/jobs/${jobId}`,
    previewUrl: `/v1/3d/projects/${projectId}/preview`,
    blendUrl: `/v1/3d/projects/${projectId}/blend`
  }, 202);
}

async function processBlenderJob(message, env) {
  const { jobId, projectId, plan } = message;
  if (typeof jobId !== "string" || !isValidProjectId(projectId)) {
    throw new Error("Queue message is malformed");
  }
  validateScenePlan(plan);
  await saveJob(env.BLENDER_FILES, jobId, { status: "rendering", attempt: message.attempts || 1 });

  let existingProjectBase64 = null;
  const previousProject = await env.BLENDER_FILES.get(`projects/${projectId}/project.blend`);
  if (previousProject) {
    const previousBytes = new Uint8Array(await previousProject.arrayBuffer());
    if (previousBytes.length > MAX_PROJECT_BYTES) {
      throw new Error("The saved Blender project is larger than the current edit limit");
    }
    existingProjectBase64 = bytesToBase64(previousBytes);
  }

  const runtimeId = env.BLENDER_RUNTIME.idFromName(projectId);
  const runtime = env.BLENDER_RUNTIME.get(runtimeId);
  const renderResponse = await runtime.fetch("https://blender-runtime/generate", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ scene: plan, existingProjectBase64 })
  });

  if (!renderResponse.ok) {
    const problem = await renderResponse.json().catch(() => ({}));
    throw new Error(problem.error || `Blender renderer returned HTTP ${renderResponse.status}`);
  }
  const rendered = await renderResponse.json();
  const previewBytes = base64ToBytes(rendered.previewPngBase64, MAX_PREVIEW_BYTES);
  const blendBytes = base64ToBytes(rendered.blendFileBase64, MAX_PROJECT_BYTES);
  const prefix = `projects/${projectId}/`;

  await Promise.all([
    env.BLENDER_FILES.put(prefix + "preview.png", previewBytes, {
      httpMetadata: { contentType: "image/png", cacheControl: "private, max-age=60" }
    }),
    env.BLENDER_FILES.put(prefix + "project.blend", blendBytes, {
      httpMetadata: { contentType: "application/octet-stream" }
    }),
    env.BLENDER_FILES.put(prefix + "scene.json", JSON.stringify(plan), {
      httpMetadata: { contentType: "application/json; charset=utf-8" }
    })
  ]);

  await saveJob(env.BLENDER_FILES, jobId, {
    status: "complete",
    title: plan.title,
    description: plan.description || "",
    previewUrl: `/v1/3d/projects/${projectId}/preview`,
    blendUrl: `/v1/3d/projects/${projectId}/blend`,
    completedAt: new Date().toISOString()
  });
}

async function getJob(request, env, jobId) {
  const authError = authorizationError(request, env);
  if (authError) return authError;
  if (!isValidProjectId(jobId)) return json({ error: { message: "Invalid job ID" } }, 400);
  const job = await readJsonObject(env.BLENDER_FILES, `jobs/${jobId}.json`);
  if (!job) return json({ error: { message: "Job not found" } }, 404);
  return json(job);
}

async function getProjectAsset(request, env, projectId, asset) {
  const authError = authorizationError(request, env);
  if (authError) return authError;
  if (!isValidProjectId(projectId)) return json({ error: { message: "Invalid project ID" } }, 400);

  const isPreview = asset === "preview";
  const key = `projects/${projectId}/${isPreview ? "preview.png" : "project.blend"}`;
  const object = await env.BLENDER_FILES.get(key);
  if (!object) return json({ error: { message: "Project file not found" } }, 404);

  const headers = new Headers(corsHeaders);
  headers.set("content-type", isPreview ? "image/png" : "application/octet-stream");
  headers.set("cache-control", "private, max-age=60");
  if (!isPreview) headers.set("content-disposition", `attachment; filename="cornerbot-${projectId}.blend"`);
  return new Response(object.body, { headers });
}

export class BlenderRuntime extends DurableObject {
  async fetch(request) {
    if (request.method !== "POST" || new URL(request.url).pathname !== "/generate") {
      return json({ error: "Not found" }, 404);
    }

    const container = this.ctx.container;
    if (!container) return json({ error: "Blender container is not configured" }, 503);

    try {
      if (!container.running) {
        container.start({
          image: container.images.base,
          instance: "standard-4",
          enableInternet: false
        });
      }
      await container.setInactivityTimeout(5 * 60 * 1000);

      const port = container.getTcpPort(8788);
      let ready = false;
      for (let attempt = 0; attempt < 24; attempt++) {
        try {
          const health = await port.fetch("http://blender-container/health");
          if (health.ok) {
            ready = true;
            break;
          }
        } catch {
          // The container may still be starting.
        }
        await new Promise((resolve) => setTimeout(resolve, 500));
      }
      if (!ready) return json({ error: "Blender container did not become ready" }, 503);

      return port.fetch(new Request("http://blender-container/generate", request));
    } catch (error) {
      console.error("Blender container request failed", error);
      return json({ error: "Blender container could not process the job" }, 502);
    }
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/playground")) {
      return playground();
    }

    if (request.method === "GET" && url.pathname === "/health") {
      return json({
        ok: true,
        service: "Corner Bot AI API",
        model: MODEL_ID,
        modeling: "queued Blender rendering"
      });
    }

    if (request.method === "POST" && url.pathname === "/v1/3d/jobs") {
      return submit3DJob(request, env);
    }

    const jobMatch = url.pathname.match(/^\/v1\/3d\/jobs\/([^/]+)$/);
    if (request.method === "GET" && jobMatch) {
      return getJob(request, env, jobMatch[1]);
    }

    const assetMatch = url.pathname.match(/^\/v1\/3d\/projects\/([^/]+)\/(preview|blend)$/);
    if (request.method === "GET" && assetMatch) {
      return getProjectAsset(request, env, assetMatch[1], assetMatch[2]);
    }

    if (request.method !== "POST" || url.pathname !== "/v1/chat/completions") {
      return json({ error: { message: "Not found" } }, 404);
    }

    const authError = authorizationError(request, env);
    if (authError) return authError;

    const contentLength = Number(request.headers.get("content-length") || "0");
    if (contentLength > MAX_CHAT_BODY) {
      return json({ error: { message: "Request is too large" } }, 413);
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: { message: "Request body must be valid JSON" } }, 400);
    }

    if (!Array.isArray(body.messages) || body.messages.length === 0 || body.messages.length > 30) {
      return json({ error: { message: "messages must be a non-empty array with at most 30 items" } }, 400);
    }

    const messages = [];
    for (const item of body.messages.slice(-12)) {
      if (!item || (item.role !== "user" && item.role !== "assistant") ||
          typeof item.content !== "string" || item.content.trim().length === 0 ||
          item.content.length > 12000) {
        return json({ error: { message: "Each message needs a valid user/assistant role and content under 12,000 characters" } }, 400);
      }
      messages.push({ role: item.role, content: item.content.trim() });
    }

    const maxTokens = typeof body.max_tokens === "number"
      ? Math.min(Math.max(Math.floor(body.max_tokens), 1), 1024) : 512;
    const temperature = typeof body.temperature === "number"
      ? Math.min(Math.max(body.temperature, 0), 1.5) : 0.7;

    try {
      const result = await env.AI.run(MODEL_ID, {
        messages: [{ role: "system", content: SYSTEM_PROMPT }, ...messages],
        max_tokens: maxTokens,
        temperature
      });
      const answer = result.response?.trim();
      if (!answer) return json({ error: { message: "The model returned an empty response" } }, 502);
      return json({
        id: crypto.randomUUID(),
        object: "cornerbot.chat.completion",
        model: MODEL_ID,
        choices: [{ index: 0, message: { role: "assistant", content: answer }, finish_reason: "stop" }],
        usage: result.usage ?? null
      });
    } catch (error) {
      console.error("Workers AI inference failed", error);
      return json({ error: { message: "AI inference failed. Check the Workers AI binding and model availability." } }, 502);
    }
  },

  async queue(batch, env) {
    for (const message of batch.messages) {
      try {
        await processBlenderJob(message.body, env);
        message.ack();
      } catch (error) {
        console.error("Blender job failed", error);
        const body = message.body || {};
        if (typeof body.jobId === "string" && isValidProjectId(body.jobId)) {
          if (message.attempts >= 3) {
            await saveJob(env.BLENDER_FILES, body.jobId, {
              status: "failed",
              error: String(error?.message || "Blender job failed").slice(0, 600),
              failedAt: new Date().toISOString()
            });
            message.ack();
          } else {
            await saveJob(env.BLENDER_FILES, body.jobId, {
              status: "queued",
              lastError: String(error?.message || "Blender job failed").slice(0, 600)
            });
            message.retry({ delaySeconds: Math.min(120, 15 * message.attempts) });
          }
        } else {
          message.ack();
        }
      }
    }
  }
};

function playground() {
  const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#090909"><title>Corner Bot</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#090909;color:#eee;font:15px system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh;display:flex;flex-direction:column}
header{padding:18px 20px;border-bottom:1px solid #252525;display:flex;align-items:center;gap:12px}
.logo{width:34px;height:34px;border-radius:11px;background:#1d1d1d;display:grid;place-items:center;color:#8ee36d;font-weight:800}
h1{font-size:17px;margin:0}small{color:#888}main{width:min(820px,100%);margin:0 auto;padding:20px;display:flex;flex:1;flex-direction:column;gap:14px}
#setup{border:1px solid #292929;border-radius:14px;padding:14px;background:#111}
input,textarea,button{font:inherit}input{width:100%;margin-top:8px;background:#090909;color:#eee;border:1px solid #333;border-radius:9px;padding:11px}
#messages{display:flex;flex-direction:column;gap:12px;flex:1;padding:8px 0}
.msg{max-width:90%;padding:12px 14px;border-radius:14px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5}
.user{align-self:flex-end;background:#202820;border:1px solid #304130}.assistant{align-self:flex-start;background:#151515;border:1px solid #292929}
form{display:flex;gap:9px;align-items:end}textarea{flex:1;resize:vertical;min-height:48px;max-height:160px;background:#111;color:#eee;border:1px solid #333;border-radius:12px;padding:12px}
button{border:0;border-radius:11px;background:#a5e58b;color:#101510;padding:12px 18px;font-weight:700;cursor:pointer}button:disabled{opacity:.5;cursor:wait}
#status{min-height:18px;color:#999;font-size:12px}.hint{font-size:12px;color:#888;line-height:1.5}
</style></head>
<body>
<header><div class="logo">C</div><div><h1>Corner Bot</h1><small>Development playground · Mistral 7B</small></div></header>
<main>
<section id="setup"><label for="key">Temporary development API key</label><input id="key" type="password" autocomplete="off" placeholder="Paste the key provided for this test"><p class="hint">The key stays in this page's memory and is not saved. Do not share it.</p></section>
<div id="messages"><div class="msg assistant">Hello. I'm Corner Bot. Ask me something or give me a programming task.</div></div>
<div id="status" role="status"></div>
<form id="chat"><textarea id="prompt" placeholder="Message Corner Bot..." required></textarea><button id="send" type="submit">Send</button></form>
<p class="hint">This is an early test interface. Chats are not saved. Refreshing this page clears the conversation.</p>
</main>
<script>
const key=document.getElementById('key'),form=document.getElementById('chat'),promptBox=document.getElementById('prompt'),messages=document.getElementById('messages'),status=document.getElementById('status'),send=document.getElementById('send');
const history=[];
function add(role,content){const el=document.createElement('div');el.className='msg '+role;el.textContent=content;messages.appendChild(el);el.scrollIntoView({behavior:'smooth',block:'end'});}
form.addEventListener('submit',async e=>{e.preventDefault();const content=promptBox.value.trim();if(!content)return;if(!key.value.trim()){status.textContent='Enter the temporary API key first.';key.focus();return;}
promptBox.value='';history.push({role:'user',content});add('user',content);send.disabled=true;status.textContent='Corner Bot is thinking...';
try{const response=await fetch('/v1/chat/completions',{method:'POST',headers:{'content-type':'application/json','authorization':'Bearer '+key.value.trim()},body:JSON.stringify({messages:history})});const data=await response.json();if(!response.ok)throw new Error(data?.error?.message||'Request failed ('+response.status+')');const answer=data.choices?.[0]?.message?.content;if(typeof answer!=='string')throw new Error('Unexpected API response');history.push({role:'assistant',content:answer});add('assistant',answer);status.textContent='';}
catch(err){history.pop();status.textContent=err.message;add('assistant','Request error: '+err.message);}
finally{send.disabled=false;promptBox.focus();}});
</script></body></html>`;
  return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}
