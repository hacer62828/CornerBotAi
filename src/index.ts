export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

interface Env {
  AI: {
    run(
      model: string,
      input: {
        messages: Array<{ role: "system" | "user" | "assistant"; content: string }>;
        max_tokens: number;
        temperature: number;
      },
    ): Promise<{ response?: string; usage?: unknown }>;
  };
  API_KEY?: string;
}

const MODEL_ID = "@cf/mistral/mistral-7b-instruct-v0.2-lora";
const SYSTEM_PROMPT = `You are Corner Bot, an independent AI assistant.
You help with general conversation, explanations, problem solving, and programming.
Be accurate, clear, and honest about uncertainty. For coding, provide practical,
correct explanations and code. Do not claim to have run code or accessed systems
unless that actually happened. Keep the tone natural and helpful.`;

const corsHeaders = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "Content-Type, Authorization",
  "content-type": "application/json; charset=utf-8",
};

function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: corsHeaders });
}

function playground(): Response {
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

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/playground")) {
      return playground();
    }

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true, service: "Corner Bot AI API", model: MODEL_ID });
    }

    if (request.method !== "POST" || url.pathname !== "/v1/chat/completions") {
      return json({ error: { message: "Not found" } }, 404);
    }

    if (!env.API_KEY) {
      return json({ error: { message: "API authentication is not configured" } }, 503);
    }
    const authorization = request.headers.get("authorization") || "";
    const suppliedKey = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
    if (suppliedKey.length !== env.API_KEY.length ||
        !crypto.subtle || suppliedKey !== env.API_KEY) {
      return json({ error: { message: "Unauthorized" } }, 401);
    }

    const contentLength = Number(request.headers.get("content-length") || "0");
    if (contentLength > 64_000) {
      return json({ error: { message: "Request is too large" } }, 413);
    }

    let body: { messages?: unknown; max_tokens?: unknown; temperature?: unknown };
    try {
      body = await request.json() as typeof body;
    } catch {
      return json({ error: { message: "Request body must be valid JSON" } }, 400);
    }

    if (!Array.isArray(body.messages) || body.messages.length === 0 || body.messages.length > 30) {
      return json({ error: { message: "messages must be a non-empty array with at most 30 items" } }, 400);
    }

    const messages: ChatMessage[] = [];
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
        temperature,
      });
      const answer = result.response?.trim();
      if (!answer) return json({ error: { message: "The model returned an empty response" } }, 502);
      return json({
        id: crypto.randomUUID(),
        object: "cornerbot.chat.completion",
        model: MODEL_ID,
        choices: [{ index: 0, message: { role: "assistant", content: answer }, finish_reason: "stop" }],
        usage: result.usage ?? null,
      });
    } catch (error) {
      console.error("Workers AI inference failed", error);
      return json({ error: { message: "AI inference failed. Check the Workers AI binding and model availability." } }, 502);
    }
  },
};
