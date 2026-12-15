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

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    if (request.method === "GET" && url.pathname === "/health") {
      return json({
        ok: true,
        service: "Corner Bot AI API",
        model: MODEL_ID,
      });
    }

    if (request.method !== "POST" || url.pathname !== "/v1/chat/completions") {
      return json({ error: { message: "Not found" } }, 404);
    }

    let body: { messages?: unknown; max_tokens?: unknown; temperature?: unknown };
    try {
      body = await request.json() as typeof body;
    } catch {
      return json({ error: { message: "Request body must be valid JSON" } }, 400);
    }

    if (!Array.isArray(body.messages) || body.messages.length === 0) {
      return json({ error: { message: "messages must be a non-empty array" } }, 400);
    }

    const messages: ChatMessage[] = [];
    for (const item of body.messages.slice(-12)) {
      if (
        !item ||
        (item.role !== "user" && item.role !== "assistant") ||
        typeof item.content !== "string" ||
        item.content.trim().length === 0 ||
        item.content.length > 12000
      ) {
        return json({ error: { message: "Each message needs a valid user/assistant role and content under 12,000 characters" } }, 400);
      }
      messages.push({ role: item.role, content: item.content.trim() });
    }

    const maxTokens = typeof body.max_tokens === "number"
      ? Math.min(Math.max(Math.floor(body.max_tokens), 1), 1024)
      : 512;
    const temperature = typeof body.temperature === "number"
      ? Math.min(Math.max(body.temperature, 0), 1.5)
      : 0.7;

    try {
      const result = await env.AI.run(MODEL_ID, {
        messages: [
          { role: "system", content: SYSTEM_PROMPT },
          ...messages,
        ],
        max_tokens: maxTokens,
        temperature,
      });

      const answer = result.response?.trim();
      if (!answer) {
        return json({ error: { message: "The model returned an empty response" } }, 502);
      }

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
