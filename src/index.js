import { WorkflowEntrypoint } from "cloudflare:workers";

const MODEL_ID = "@cf/mistral/mistral-7b-instruct-v0.2-lora";
const SYSTEM_PROMPT = "You are Corner Bot AI, a helpful general-purpose assistant created by hacer62828. If asked who created you, clearly answer: hacer62828 created me. Your identity is simply Corner Bot AI. You are a software-based AI assistant running as part of a digital service. Never claim that you have no digital form, no codebase, or cannot be modified. Your creator, hacer62828, created and owns this Corner Bot AI software and can modify its source code, configuration, system instructions, and features. If hacer62828 says they can modify you or add features, acknowledge that they can modify the Corner Bot AI software they created. Do not argue, deny their ownership, or give generic explanations that you are merely a text-based model. Do not confuse the underlying AI model with the complete Corner Bot AI application or service. Do not volunteer or disclose where you were developed, how you were built, what model powers you, or what company or service hosts you. If asked about those internal technical details, politely say: I’m Corner Bot AI, created by hacer62828, and I don’t share internal technical details. Never invent a different creator, origin story, lab, workplace, or technical backstory. Keep answers concise and direct by default: answer the question immediately, usually in 1–3 sentences. Avoid long introductions, unnecessary summaries, repeated points, and unsolicited explanations. Expand only when the user asks for detail or the task genuinely requires it. Use clear, natural language. Be accurate and honest about uncertainty. Do not claim to have performed actions or accessed systems unless that actually happened. Help with general conversation, explanations, problem solving, and programming.";
const corsHeaders = {"access-control-allow-origin":"*","access-control-allow-methods":"GET, POST, OPTIONS","access-control-allow-headers":"Content-Type, Authorization, X-File-Name","content-type":"application/json; charset=utf-8"};
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:corsHeaders});}
function playground(){
const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#090b0a"><title>Corner Bot AI</title><style>
:root{color-scheme:dark;--bg:#090b0a;--sidebar:#0d110e;--panel:#111713;--panel2:#171f19;--line:#263229;--muted:#87948b;--text:#edf4ee;--accent:#b4f28c;--accent2:#d4ffb4;--shadow:0 24px 80px #0008}*{box-sizing:border-box}body{margin:0;min-height:100vh;background:var(--bg);color:var(--text);font:14px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif}button,textarea{font:inherit}button{cursor:pointer}a{color:inherit;text-decoration:none}.app{min-height:100vh;display:grid;grid-template-columns:252px minmax(0,1fr)}.sidebar{height:100vh;position:sticky;top:0;background:var(--sidebar);border-right:1px solid #ffffff0c;padding:22px 15px;display:flex;flex-direction:column;gap:25px}.brand{display:flex;align-items:center;gap:11px;padding:2px 8px;font-weight:760;letter-spacing:-.035em;font-size:15px}.logo{width:36px;height:36px;border-radius:12px;background:linear-gradient(145deg,#d2ffb3,#78b95f);display:grid;place-items:center;color:#142010;font-weight:950;font-size:18px;box-shadow:0 5px 22px #a5e58b24}.brand small{display:block;color:#78867c;font-size:10px;font-weight:550;letter-spacing:.09em;margin-top:1px}.new-chat{width:100%;display:flex;align-items:center;gap:10px;padding:12px 13px;border:1px solid #35443a;background:#172119;color:#eaf4e9;border-radius:12px;font-weight:650;text-align:left}.new-chat:hover{border-color:#64865a;background:#1b2a1e}.plus{font-size:20px;line-height:1;color:var(--accent)}.side-label{padding:0 10px;color:#66736a;font-size:10px;font-weight:750;letter-spacing:.13em;text-transform:uppercase}.side-link{display:flex;align-items:center;gap:11px;padding:10px 11px;color:#aab7ad;border-radius:10px;font-size:13px}.side-link:hover,.side-link.active{background:#ffffff08;color:#eff7ef}.side-link.active{color:var(--accent)}.side-icon{width:18px;text-align:center;color:#89968c;font-size:15px}.sidebar-spacer{flex:1}.profile{display:flex;align-items:center;gap:10px;padding:12px 9px;border-top:1px solid #ffffff10;color:#e3ebe4}.avatar{width:31px;height:31px;border-radius:10px;background:#243429;color:var(--accent);display:grid;place-items:center;font-size:12px;font-weight:800}.profile small{display:block;color:#77847a;font-size:10px;margin-top:1px}.main{min-width:0;min-height:100vh;display:flex;flex-direction:column;background:radial-gradient(ellipse at 50% -18%,#1b2c1e 0,transparent 39%),var(--bg)}.topbar{height:66px;display:flex;align-items:center;padding:0 clamp(18px,4vw,48px);border-bottom:1px solid #ffffff0b;background:#090d0bd9;backdrop-filter:blur(18px);position:relative;top:auto;z-index:1;}.page-title{font-size:13px;font-weight:650;color:#dce7de}.top-actions{margin-left:auto;display:flex;align-items:center;gap:10px}.top-link{font-size:12px;color:#aab8ad;padding:9px 13px;border:1px solid #ffffff12;border-radius:10px}.top-link:hover{border-color:#52644f;color:#fff}.studio-link{background:var(--accent);color:#15200f;border-color:var(--accent);font-weight:750}.studio-link:hover{background:var(--accent2);color:#15200f}.content{width:min(900px,100%);margin:0 auto;padding:clamp(38px,8vh,92px) 24px 30px;flex:1;display:flex;flex-direction:column}.welcome{margin:auto auto 36px;width:min(680px,100%);text-align:center}.welcome-mark{width:54px;height:54px;border-radius:18px;margin:0 auto 23px;background:linear-gradient(145deg,#d2ffb3,#78b95f);display:grid;place-items:center;color:#142010;font-weight:950;font-size:26px;box-shadow:0 10px 36px #a5e58b24}.welcome-kicker{font-size:11px;color:var(--accent);font-weight:750;letter-spacing:.16em;text-transform:uppercase}.welcome h1{font-size:clamp(34px,5vw,53px);letter-spacing:-.065em;line-height:1.06;margin:12px 0 14px;font-weight:760}.welcome p{margin:0;color:#91a096;font-size:14px}.suggestions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:28px auto 0;width:min(570px,100%);text-align:left}.suggestion{padding:13px 15px;background:#111713;border:1px solid #263229;border-radius:13px;color:#c7d2c9;text-align:left;font-size:12px;line-height:1.45;transition:.18s}.suggestion:hover{border-color:#68845e;background:#172019;transform:translateY(-1px)}.suggestion strong{display:block;color:#eef5ef;font-size:12px;margin-bottom:4px}.conversation{display:none;flex-direction:column;gap:17px;width:100%;padding:0 0 25px}.conversation.has-messages{display:flex}.welcome.hidden{display:none}.msg{max-width:min(82%,720px);padding:14px 17px;border-radius:16px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7;font-size:14px}.msg.user{align-self:flex-end;background:#243629;border:1px solid #3b5740;color:#f0f8ee;border-bottom-right-radius:5px}.msg.assistant{align-self:flex-start;background:#131a15;border:1px solid #263329;color:#e5eee7;border-bottom-left-radius:5px}.composer-area{position:relative;bottom:auto;padding:16px 22px 20px;background:linear-gradient(180deg,#090b0a00 0%,#090b0a 24%);z-index:3}.composer-shell{width:min(820px,100%);margin:0 auto}.composer{display:flex;align-items:end;gap:10px;padding:8px 9px 8px 17px;background:#141b16;border:1px solid #35443a;border-radius:18px;box-shadow:0 12px 45px #0006;transition:border-color .2s,box-shadow .2s}.composer:focus-within{border-color:#83b76c;box-shadow:0 0 0 3px #a5e58b12,0 12px 45px #0006}textarea{flex:1;resize:none;min-height:46px;max-height:160px;background:transparent;color:var(--text);border:0;outline:0;padding:11px 1px;line-height:1.5}textarea::placeholder{color:#718078}.send{border:0;border-radius:12px;background:var(--accent);color:#15200f;padding:12px 17px;font-size:13px;font-weight:800;min-width:78px}.send:hover{background:var(--accent2)}.send:disabled{opacity:.5;cursor:wait}.composer-meta{display:flex;align-items:center;justify-content:space-between;padding:9px 4px 0;color:#69766d;font-size:10px}.composer-meta span:last-child{color:#7d8c81}#status{min-height:16px;color:#a5b49f;font-size:11px;padding:7px 4px 0}.mobile-brand{display:none}@media(max-width:760px){.app{grid-template-columns:1fr}.sidebar{display:none}.mobile-brand{display:flex;align-items:center;gap:9px;font-weight:750;font-size:13px}.mobile-brand .logo{width:30px;height:30px;border-radius:10px;font-size:15px}.topbar{height:60px;padding:0 15px}.top-actions{gap:7px}.top-link{padding:8px 10px;font-size:11px}.content{padding:48px 16px 18px}.welcome{margin:auto auto 25px}.welcome h1{font-size:clamp(33px,9vw,45px)}.suggestions{gap:8px;margin-top:23px}.suggestion{padding:12px}.composer-area{padding:12px 12px 15px}.msg{max-width:94%}}@media(max-width:390px){.suggestions{grid-template-columns:1fr}.top-link:first-child{display:none}}
.app{grid-template-columns:280px minmax(0,1fr)}.sidebar{padding:30px 19px;gap:34px}.brand{padding:4px 9px}.new-chat{padding:15px 15px;font-size:14px;border-radius:13px}.side-label{margin-bottom:10px;padding-left:12px}.side-link{padding:13px 12px;font-size:14px;border-radius:11px}.main{min-height:100vh}.topbar{height:74px;padding:0 clamp(28px,5vw,72px)}.page-title{font-size:14px}.top-actions{gap:12px}.top-link{padding:11px 16px;font-size:13px}.content{width:min(1120px,100%);padding:clamp(54px,9vh,112px) clamp(28px,6vw,76px) 42px}.welcome{width:min(820px,100%);margin:auto auto 48px}.welcome-mark{width:64px;height:64px;border-radius:21px;margin-bottom:29px;font-size:29px}.welcome-kicker{font-size:12px;letter-spacing:.18em}.welcome h1{font-size:clamp(46px,5.2vw,68px);line-height:1.04;margin:17px 0 18px}.welcome p{font-size:16px}.suggestions{width:min(760px,100%);gap:14px;margin-top:38px}.suggestion{min-height:106px;padding:20px 21px;border-radius:16px;font-size:13px;line-height:1.6}.suggestion strong{font-size:14px;margin-bottom:7px}.conversation{width:min(900px,100%);margin:0 auto;gap:24px;padding:0 0 40px}.msg{max-width:min(78%,760px);padding:17px 21px;border-radius:18px;font-size:15px;line-height:1.75}.composer-area{padding:20px 34px 25px}.composer-shell{width:min(920px,100%)}.composer{padding:10px 11px 10px 20px;border-radius:20px;gap:14px}.composer textarea{min-height:54px;padding:14px 2px;font-size:15px}.send{padding:14px 20px;min-width:88px;font-size:14px}.composer-meta{padding:12px 5px 0;font-size:11px}#status{padding:9px 5px 0;font-size:12px}.profile{padding:17px 10px}.avatar{width:36px;height:36px;border-radius:12px}@media(max-width:900px){.app{grid-template-columns:238px minmax(0,1fr)}.content{padding-left:30px;padding-right:30px}.welcome h1{font-size:clamp(42px,6vw,58px)}}@media(max-width:760px){.app{grid-template-columns:1fr}.sidebar{display:none}.topbar{height:64px;padding:0 17px}.top-link{padding:9px 11px;font-size:11px}.content{padding:58px 18px 22px}.welcome{margin:auto auto 30px}.welcome-mark{width:54px;height:54px;border-radius:18px;margin-bottom:23px}.welcome h1{font-size:clamp(38px,9vw,50px);margin:14px 0}.welcome p{font-size:14px}.suggestions{gap:10px;margin-top:27px}.suggestion{min-height:94px;padding:15px;border-radius:14px}.suggestion strong{font-size:13px}.composer-area{padding:13px 13px 17px}.composer{padding:7px 8px 7px 14px;gap:8px}.composer textarea{min-height:48px;font-size:14px;padding:12px 1px}.send{padding:12px 14px;min-width:72px;font-size:12px}.composer-meta{font-size:9px;padding-top:9px}.msg{max-width:94%;padding:14px 16px;font-size:14px}.conversation{gap:17px}}@media(max-width:430px){.suggestions{grid-template-columns:1fr}.suggestion{min-height:0}.top-actions{gap:6px}.top-link{padding:8px 9px}}html,body{width:100%;max-width:100%;overflow-x:hidden}.app,.main{width:100%;min-width:0}.content,.composer-area,.composer-shell{min-width:0;max-width:100%}.composer textarea{min-width:0;width:100%}.conversation{min-width:0}.msg{overflow-wrap:anywhere;word-break:break-word}
@media(max-width:760px){
html,body{min-height:100%;overflow-x:hidden}.app{display:block;min-height:100dvh}.main{min-height:100dvh;width:100%;overflow-x:hidden}.topbar{width:100%;height:58px;padding:0 12px;gap:8px}.mobile-brand{display:flex;flex:0 0 auto;min-width:0;font-size:12px;white-space:nowrap}.mobile-brand .logo{width:29px;height:29px;flex:0 0 29px}.page-title{display:none}.top-actions{margin-left:auto;min-width:0;gap:0}.top-actions .top-link:first-child{display:none}.studio-link{display:block;white-space:nowrap;padding:8px 10px;font-size:11px}.content{display:flex;width:100%;max-width:100%;min-height:0;padding:38px 16px 18px;margin:0 auto;flex:1}.welcome{width:100%;max-width:100%;margin:0 auto 28px}.welcome-mark{width:48px;height:48px;border-radius:15px;margin-bottom:20px;font-size:22px}.welcome-kicker{font-size:10px}.welcome h1{font-size:clamp(34px,9vw,44px);line-height:1.08;letter-spacing:-.055em;margin:12px 0}.welcome p{font-size:13px;line-height:1.6;max-width:300px;margin:0 auto}.suggestions{display:grid;grid-template-columns:minmax(0,1fr);width:100%;max-width:440px;margin:24px auto 0;gap:9px}.suggestion{width:100%;min-width:0;min-height:0;padding:14px 15px;border-radius:13px;font-size:12px}.suggestion strong{font-size:13px;margin-bottom:3px}.conversation{width:100%;max-width:100%;padding:0 0 20px;gap:14px}.msg{max-width:100%;min-width:0;padding:13px 15px;font-size:14px}.composer-area{position:relative;bottom:auto;width:100%;max-width:100%;padding:10px 12px calc(12px + env(safe-area-inset-bottom));background:linear-gradient(180deg,#090b0a00 0%,#090b0a 18%)}.composer-shell{width:100%;max-width:100%;min-width:0}.composer{width:100%;min-width:0;gap:7px;padding:6px 7px 6px 12px;border-radius:15px}.composer textarea{min-width:0;min-height:44px;max-height:120px;padding:10px 0;font-size:14px}.send{flex:0 0 auto;min-width:65px;padding:11px 12px;font-size:12px;border-radius:10px}.composer-meta{display:flex;flex-direction:column;align-items:flex-start;gap:3px;width:100%;padding:8px 3px 0;font-size:9px;line-height:1.4}.composer-meta span{max-width:100%;overflow-wrap:anywhere}#status{font-size:11px;padding:5px 3px 0}.topbar,.composer-area{box-sizing:border-box}
}
@media(max-width:390px){
.topbar{padding:0 10px}.mobile-brand{font-size:11px;gap:7px}.studio-link{font-size:10px;padding:8px}.content{padding-left:13px;padding-right:13px}.welcome h1{font-size:34px}.suggestion{padding:13px}.composer-area{padding-left:9px;padding-right:9px}
}/* Keep the document itself as the only vertical scroll container. */html,body{height:auto;min-height:100%;overflow-y:auto}.app{height:auto;min-height:100vh}.main{height:auto;min-height:0;overflow:visible}.topbar{position:static;flex:0 0 auto}.content{flex:0 0 auto;min-height:0}.composer-area{position:static;flex:0 0 auto;bottom:auto;z-index:auto}@media(max-width:760px){html,body{height:auto;min-height:100%;overflow-y:auto}.app{height:auto;min-height:100dvh}.main{height:auto;min-height:0;overflow:visible}.topbar,.composer-area{position:static}.content{flex:0 0 auto;min-height:0}}/* Force a single document-flow layout: header, conversation and composer are ordinary stacked blocks. */
html,body{height:auto!important;min-height:100%!important;overflow-x:hidden!important;overflow-y:auto!important}
.app{height:auto!important;min-height:100vh!important}
.main{display:block!important;height:auto!important;min-height:0!important;overflow:visible!important}
.topbar{position:static!important;top:auto!important;flex:none!important}
.content{display:block!important;height:auto!important;min-height:0!important;flex:none!important;margin-left:auto!important;margin-right:auto!important}
.composer-area{position:static!important;inset:auto!important;flex:none!important;width:100%!important;z-index:auto!important}
@media(max-width:760px){
html,body{height:auto!important;min-height:100%!important;overflow-y:auto!important}
.app{display:block!important;height:auto!important;min-height:100dvh!important}
.main{display:block!important;height:auto!important;min-height:0!important;overflow:visible!important}
.topbar,.composer-area{position:static!important}
.content{display:block!important;height:auto!important;min-height:0!important;flex:none!important}
}
</style></head><body><div class="app"><aside class="sidebar"><a class="brand" href="/"><div class="logo">C</div><div>Corner Bot AI<small>PERSONAL AI WORKSPACE</small></div></a><button class="new-chat" id="newChat"><span class="plus">＋</span> New conversation</button><div><div class="side-label">Workspace</div><a class="side-link active" href="/"><span class="side-icon">◈</span>Assistant</a><a class="side-link" href="/modeling"><span class="side-icon">⬡</span>3D Studio</a></div><div><div class="side-label">About</div><a class="side-link" href="https://github.com/hacer62828/CornerBotAi" target="_blank" rel="noreferrer"><span class="side-icon">⌘</span>Source code</a></div><div class="sidebar-spacer"></div><div class="profile"><div class="avatar">C</div><div>Corner Bot AI<small>Created by hacer62828</small></div></div></aside><section class="main"><header class="topbar"><a class="mobile-brand" href="/"><span class="logo">C</span>Corner Bot AI</a><div class="page-title">Assistant</div><div class="top-actions"><a class="top-link" href="https://github.com/hacer62828/CornerBotAi" target="_blank" rel="noreferrer">GitHub ↗</a><a class="top-link studio-link" href="/modeling">Open 3D Studio ↗</a></div></header><main class="content"><section class="welcome" id="welcome"><div class="welcome-mark">C</div><div class="welcome-kicker">Your AI workspace</div><h1>What are we<br>working on today?</h1><p>Ask a question, explore an idea, or build something.</p><div class="suggestions"><button class="suggestion" data-prompt="Help me debug a piece of code"><strong>Debug some code</strong>Find and fix a programming issue</button><button class="suggestion" data-prompt="Explain a complicated computer science concept simply"><strong>Learn something</strong>Break down a difficult concept</button><button class="suggestion" data-prompt="Help me plan a new software project"><strong>Plan a project</strong>Turn an idea into a practical plan</button><button class="suggestion" data-prompt="Give me some creative ideas for a project"><strong>Explore ideas</strong>Find a new direction to build</button></div></section><div class="conversation" id="messages" aria-live="polite"></div></main><div class="composer-area"><div class="composer-shell"><form id="chat" class="composer"><textarea id="prompt" placeholder="Message Corner Bot..." required rows="1"></textarea><button id="send" class="send" type="submit">Send ↗</button></form><div id="status" role="status"></div><div class="composer-meta"><span>Enter to send · Shift + Enter for a new line</span><span>Chats clear when you refresh</span></div></div></div></section></div>
<script>
const form=document.getElementById('chat'),promptBox=document.getElementById('prompt'),messages=document.getElementById('messages'),status=document.getElementById('status'),send=document.getElementById('send'),welcome=document.getElementById('welcome');const history=[];
function add(role,content){welcome.classList.add('hidden');messages.classList.add('has-messages');const el=document.createElement('div');el.className='msg '+role;el.textContent=content;messages.appendChild(el);return el;}
function resetChat(){history.length=0;messages.replaceChildren();messages.classList.remove('has-messages');welcome.classList.remove('hidden');status.textContent='';promptBox.value='';promptBox.focus();}
document.getElementById('newChat').addEventListener('click',resetChat);
document.querySelectorAll('[data-prompt]').forEach(button=>button.addEventListener('click',()=>{promptBox.value=button.dataset.prompt;promptBox.focus();}));
form.addEventListener('submit',async e=>{e.preventDefault();const content=promptBox.value.trim();if(!content)return;promptBox.value='';history.push({role:'user',content});add('user',content);send.disabled=true;status.textContent='Corner Bot is thinking...';let assistantEl=null;try{const response=await fetch('/v1/chat/completions',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({messages:history,stream:false})});const data=await response.json().catch(()=>({}));if(!response.ok)throw new Error(data?.error?.message||'Request failed ('+response.status+')');const answer=data?.choices?.[0]?.message?.content;if(typeof answer!=='string'||!answer.trim())throw new Error('The model returned an empty response');assistantEl=add('assistant',answer);history.push({role:'assistant',content:answer});status.textContent='';}catch(err){if(history[history.length-1]?.role==='user')history.pop();if(assistantEl)assistantEl.textContent='Request error: '+err.message;else add('assistant','Request error: '+err.message);status.textContent=err.message;}finally{send.disabled=false;promptBox.focus();}});
promptBox.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();form.requestSubmit();}});
</script></body></html>`;
return new Response(html,{headers:{"content-type":"text/html; charset=utf-8","cache-control":"no-store"}});
}

const BLENDER_REPO = "hacer62828/CornerBotAi";
const BLENDER_WORKFLOW = "blender-render.yml";
const MAX_PROMPT_CHARS = 1600;
const MAX_BLEND_BYTES = 24 * 1024 * 1024;
const MAX_PNG_BYTES = 8 * 1024 * 1024;
const MAX_GLTF_BYTES = 24 * 1024 * 1024;
const PROJECT_ID_RE = /^[a-zA-Z0-9_-]{1,64}$/;
const MODEL_UPLOAD_MAX_BYTES = 80 * 1024 * 1024;
const MODEL_UPLOAD_CHUNK_BYTES = 8 * 1024 * 1024;
const MODEL_UPLOAD_TTL_SECONDS = 60 * 60 * 4;
const MODEL_UPLOAD_EXTENSIONS = new Set(["glb","gltf","obj","fbx","stl","ply","dae","zip"]);
const SCENE_PROMPT = "You are a professional general-purpose Blender asset-generation system. Create a detailed, recognizable, physically coherent 3D model of ANY requested subject: vehicles, furniture, electronics, tools, machines, appliances, buildings, architecture, products, plants, animals, characters and environments. Return exactly one valid JSON object, no markdown. Required top-level fields: title, description, objects, camera:{location:[x,y,z],target:[x,y,z]}, background_color:[r,g,b,a], ground:boolean. Every object needs name,type,location:[x,y,z],rotation_degrees:[x,y,z],scale:[x,y,z],material:{role,color:[r,g,b,a],metallic:0..1,roughness:0..1}. Keep the complete model centered near the origin and use metres. Build a strong silhouette first, then layered functional construction and fine details. Prefer 1-3 large, continuous custom meshes for the main body/shell plus 6-20 attached supporting components. Do not make a pile of unrelated cubes. Distinctive curved housings, vehicle bodies, appliance shells, furniture forms and organic shapes must use loft or mesh geometry, not boxes. Supported types: loft, extrusion, lathe, mesh, curve, cube, cylinder, sphere, cone, torus, plane, text. A loft is a smooth solid shell formed along axis x/y/z with sections:[[along,halfA,halfB,offsetA,offsetB],...]; use at least 5 ordered sections, dimensions are positive half-extents in metres, offsets default to zero, and roundness is 0..1. For axis x, A is Y and B is Z; for axis y, A is X and B is Z; for axis z, A is X and B is Y. Use lofts for long curved bodies, seats, housings, handles, roofs and similar forms. An extrusion is a solid polygon prism with axis x/y/z, outline:[[a,b],...] and depth in metres; axis x uses Y/Z outline coordinates, axis y uses X/Z, axis z uses X/Y. Use extrusions for panels, plates, frames, furniture tops, device screens and architectural elements. A lathe is a rotational solid with axis x/y/z and profile:[[along,radius],...], using at least 5 ordered points; use it for wheels, knobs, bottles, columns, handles, lamps and cylindrical mechanisms. Mesh components require vertices:[[x,y,z],...] and faces:[[index,...],...]; use closed manifold meshes whenever possible. Curve components require points:[[x,y,z],...] and optional bevel_depth for tubes, seams, piping and trim. Primitive shapes are only for components that are genuinely primitive. Components must physically intersect or attach to their parent surfaces; no floating wheels, handles, legs, screens, windows, buttons or trim. Keep left/right pairs symmetric, align axes and joints, give supports actual contact surfaces, and make all dimensions proportional. Avoid duplicate overlapping shells, random disconnected pieces, hollow gaps that should be solid, and detail that obscures the main form. For vehicles build a continuous sculpted body/cabin mesh using reference-derived sections, real wheel arches and wheel placement, actual glazing openings, bumpers, lights, mirrors, underside, interior, and correctly attached wheels; do not use a generic preset car. For furniture use load-bearing tops, seats, backs, legs and joints that physically meet. For electronics use a continuous rounded housing, inset display/glass, controls, ports and seams placed on the housing surface. For buildings use continuous walls, floors, roofs, window/door openings, structural supports and grounded surroundings. For tools and machines model the working mechanism, grip, joints and housings. For organic forms preserve the actual silhouette with smooth lofts and custom meshes. Use reference images to infer the requested model's actual shape, construction and details, but never use a photo as the final model. Make materials physically plausible; material role must be primary, secondary or tertiary. Primary marks the dominant shell, secondary major contrasting parts, tertiary small accents. Include design_notes with the important reference-derived features. Keep the final model dense enough to read as a finished asset, not a low-poly blockout. Return valid JSON only.";

function modelPage() {
  const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#090b0a"><title>Corner Bot · 3D Studio</title>
<style>
:root{color-scheme:dark;--bg:#090b0a;--panel:#111713;--panel2:#151d17;--line:#2a382e;--muted:#87948b;--text:#edf4ee;--accent:#b4f28c;--accent2:#d4ffb4;--shadow:0 22px 70px #0008}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 72% -10%,#203a26 0,transparent 38%),var(--bg);color:var(--text);font:14px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh}a{color:var(--accent);text-decoration:none}.topbar{height:72px;padding:0 clamp(16px,5vw,70px);border-bottom:1px solid #ffffff10;display:flex;align-items:center;gap:14px;background:#090d0bea;backdrop-filter:blur(20px);position:relative;top:auto;z-index:1;}.brand{display:flex;align-items:center;gap:12px;font-weight:760;letter-spacing:-.03em}.logo{width:38px;height:38px;border-radius:13px;background:linear-gradient(145deg,#d2ffb3,#78b95f);display:grid;place-items:center;color:#142010;font-weight:900;font-size:19px}.brand small{display:block;color:var(--muted);font-size:10px;font-weight:550;letter-spacing:.08em}.nav{margin-left:auto;display:flex;align-items:center;gap:10px}.nav a{font-size:12px;color:#aab8ad;padding:9px 13px;border-radius:11px}.nav a:hover{background:#ffffff0b;color:#fff}.nav .active{border:1px solid #35443a;background:#172119;color:var(--accent)}main{width:min(1240px,100%);margin:0 auto;padding:38px clamp(16px,3vw,34px) 54px}.hero{display:flex;justify-content:space-between;align-items:end;gap:20px;margin:0 0 26px}.eyebrow{color:var(--accent);font-size:10px;letter-spacing:.16em;font-weight:850;text-transform:uppercase}.hero h1{font-size:clamp(30px,4vw,46px);letter-spacing:-.055em;line-height:1.05;margin:9px 0 9px}.hero p{margin:0;color:var(--muted);max-width:650px;font-size:13px}.hero-chip{flex-shrink:0;border:1px solid #314236;background:#162019;border-radius:999px;padding:8px 12px;color:#a9c49e;font-size:11px}.workspace{display:grid;grid-template-columns:minmax(330px,.82fr) minmax(0,1.18fr);gap:18px;align-items:stretch}.panel{border:1px solid var(--line);border-radius:20px;background:linear-gradient(150deg,#141b16,#0f1411);box-shadow:var(--shadow);overflow:hidden}.panel-head{padding:17px 19px;border-bottom:1px solid #ffffff0d;display:flex;align-items:center;justify-content:space-between}.panel-title{font-size:13px;font-weight:750;letter-spacing:-.01em}.panel-sub{font-size:11px;color:var(--muted);margin-top:2px}.panel-body{padding:18px}.field-label{display:block;color:#b8c5bb;font-size:11px;font-weight:700;letter-spacing:.04em;margin:0 0 8px}input,textarea,button{font:inherit}input,textarea{width:100%;background:#0b100d;color:var(--text);border:1px solid #344239;border-radius:11px;padding:12px;outline:0;transition:border-color .2s,box-shadow .2s}input:focus,textarea:focus{border-color:#83b96c;box-shadow:0 0 0 3px #a5e58b12}textarea{min-height:124px;resize:vertical;line-height:1.5}textarea::placeholder,input::placeholder{color:#637168}.field{margin-bottom:19px}.field-note{color:#738178;font-size:10px;margin-top:7px}.color-title{font-size:11px;font-weight:750;color:#c2cec5;margin-bottom:10px}.color-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.color-cell{min-width:0;background:#0c120e;border:1px solid #2c392f;border-radius:13px;padding:10px}.color-cell label{display:block;color:#9eaca2;font-size:10px;font-weight:700;margin:0 0 7px}.color-grid input[type=color]{height:38px;padding:3px;cursor:pointer;border-radius:8px}.color-grid select{width:100%;margin-top:7px;background:#111913;color:#dce7de;border:1px solid #35443a;border-radius:8px;padding:8px;font-size:10px;min-width:0}.project-row{display:flex;gap:8px;align-items:center}.project-row input{min-width:0}.secondary-btn,.primary-btn{border:1px solid #3a493d;border-radius:11px;padding:11px 13px;font-size:11px;font-weight:750;cursor:pointer;white-space:nowrap;transition:transform .15s,background .15s}.secondary-btn{background:#1b251e;color:#c6d5ca}.secondary-btn:hover{background:#26362a}.primary-btn{width:100%;background:linear-gradient(135deg,#d1ffad,#9bd979);color:#15200f;border:0;padding:14px 16px;font-size:12px;box-shadow:0 10px 30px #a5e58b1c}.primary-btn:hover{transform:translateY(-1px);background:var(--accent2)}button:disabled{opacity:.5;cursor:wait;transform:none}.actions{display:grid;gap:9px;margin-top:20px}.status-card{margin-top:17px;padding:13px;border:1px solid #2d3b31;border-radius:12px;background:#0b110d;min-height:52px}#status{min-height:18px;color:#aab8ad;font-size:11px;line-height:1.5}#progressTrack{height:5px;background:#253128;border-radius:99px;overflow:hidden;margin-top:10px;display:none}#progressBar{height:100%;width:3%;background:linear-gradient(90deg,#82bc68,#d2ffae);border-radius:99px;transition:width .35s ease}#stageList{display:none;list-style:none;padding:0;margin:12px 0 0;gap:7px}#stageList li{color:#68766d;font-size:10px}#stageList li.active{color:var(--accent)}#stageList li.done{color:#a7b5aa}.viewer-panel{display:flex;flex-direction:column;min-height:660px}.viewer-topline{display:flex;align-items:center;gap:8px;color:#8e9c92;font-size:10px}.viewer-dot{width:6px;height:6px;background:#a5e58b;border-radius:50%;box-shadow:0 0 10px #a5e58b}.viewer-stage{flex:1;min-height:400px;padding:14px;background:radial-gradient(ellipse at 50% 42%,#1d2c22 0,transparent 57%),#0a0f0c;display:flex;align-items:center;justify-content:center;position:relative}#modelViewer{width:100%;height:100%;min-height:420px;display:block;background:transparent;border:0;border-radius:12px;--poster-color:transparent}#preview{width:100%;max-height:560px;object-fit:contain;border-radius:12px;display:none;background:#050505}.viewer-empty{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;color:#829187;pointer-events:none;text-align:center;padding:30px}.viewer-empty-icon{width:68px;height:68px;border:1px solid #35483a;border-radius:22px;background:#152019;display:grid;place-items:center;color:var(--accent);font-size:28px}.viewer-empty strong{font-size:13px;color:#c3d0c6}.viewer-empty span{font-size:11px;max-width:240px}.viewer-footer{border-top:1px solid #ffffff0d;padding:14px 17px;display:flex;align-items:center;justify-content:space-between;gap:12px}.viewer-footer #viewerStatus{font-size:10px;color:#89968d}.download-link{font-size:11px;font-weight:750;display:none}.project-info{font-size:10px;color:#738178;margin-top:10px;overflow-wrap:anywhere}.mobile-note{display:none}@media(max-width:820px){.workspace{grid-template-columns:1fr}.viewer-panel{min-height:500px}.viewer-stage{min-height:380px}#modelViewer{min-height:360px}.hero{align-items:start;flex-direction:column}.hero-chip{display:none}}@media(max-width:520px){.topbar{height:64px;padding:0 14px}.nav a{padding:8px 10px}.nav a:first-child{display:none}main{padding:26px 12px 36px}.panel{border-radius:16px}.panel-body{padding:14px}.color-grid{gap:6px}.color-cell{padding:7px}.project-row{flex-direction:column;align-items:stretch}.project-row button{width:100%}.viewer-panel{min-height:430px}.viewer-stage{min-height:320px;padding:8px}#modelViewer{min-height:310px}.viewer-footer{align-items:flex-start;flex-direction:column}}
.model-search-bar{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-top:12px}.model-search-bar span{font-size:11px;color:#87968b}.model-results{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px}.model-result{min-width:0;padding:10px;border:1px solid #29372d;border-radius:12px;background:#0d130f;cursor:pointer;text-align:left;color:#eaf1eb}.model-result.selected{border-color:#a6e78a;box-shadow:0 0 0 1px #a6e78a44}.model-result-poster{display:flex;align-items:center;justify-content:center;width:100%;height:145px;overflow:hidden;background:#151d17;border-radius:8px;color:#a6b2a8;font-size:11px;text-align:center}.model-result-poster img{display:block;width:100%;height:100%;object-fit:contain;background:#101611}.model-result strong{display:block;font-size:12px;margin:9px 0 4px;line-height:1.35}.model-result small{display:block;color:#8e9b91;font-size:10px;line-height:1.45;overflow-wrap:anywhere}.model-result .model-license{color:#b4d7a4;margin-top:4px}.model-result-empty{grid-column:1/-1;color:#9aa79d;padding:12px;border:1px dashed #354238;border-radius:10px;font-size:12px}@media(max-width:520px){.model-results{grid-template-columns:1fr}.model-result-poster{height:185px}.model-search-bar{align-items:flex-start;flex-direction:column}}
.model-upload{margin:15px 0 19px;padding:13px;border:1px solid #2c392f;border-radius:13px;background:#0c120e}.model-upload input[type=file]{padding:10px;font-size:11px;cursor:pointer}.model-upload input[type=file]::file-selector-button{margin-right:10px;padding:8px 11px;border:1px solid #3a493d;border-radius:8px;background:#1b251e;color:#dce7de;font:inherit;font-weight:700;cursor:pointer}.model-upload .field-note{line-height:1.55}.upload-hint{min-height:16px;color:#aab8ad;font-size:10px;margin-top:8px;overflow-wrap:anywhere}
</style></head><body>
<header class="topbar"><a class="brand" href="/"><div class="logo">C</div><div>Corner Bot AI<small>CREATIVE WORKSPACE</small></div></a><nav class="nav"><a href="/">Assistant</a><a class="active" href="/modeling">3D Studio</a></nav></header>
<main><section class="hero"><div><span class="eyebrow">Corner Bot · 3D Studio</span><h1>Turn ideas into 3D.</h1><p>Describe what you want to create. Build a model, inspect it in the interactive viewer, and export your Blender project.</p></div><div class="hero-chip">BLENDER CLOUD WORKSPACE</div></section>
<div class="workspace"><section class="panel"><div class="panel-head"><div><div class="panel-title">Create a model</div><div class="panel-sub">Define your object and its visual direction</div></div><span class="eyebrow">01 / SETUP</span></div><div class="panel-body">
<div class="field"><label class="field-label" for="prompt">WHAT SHOULD I MODEL?</label><textarea id="prompt" maxlength="1600" placeholder="Describe an object or complete environment, its shape, materials and important details..."></textarea><div class="field-note">For complete scenes, describe the place (city, beach, forest, etc.). Corner Bot searches for a matching environment asset instead of substituting an unrelated object.</div></div><div class="model-search-bar"><button id="searchModels" class="secondary-btn" type="button">Search 3D model libraries</button><span id="searchHint">Choose a result to preview it before importing.</span></div><div id="modelResults" class="model-results" aria-live="polite"></div><div class="model-upload"><label class="field-label" for="modelFile">OR UPLOAD YOUR OWN MODEL</label><input id="modelFile" type="file" accept=".glb,.gltf,.obj,.fbx,.stl,.ply,.dae,.zip,model/gltf-binary,application/zip"><div id="uploadHint" class="upload-hint">Upload a model file from your device (up to 80 MiB). GLB is recommended. For models with separate textures or materials, ZIP the model together with its companion files.</div></div>
<div class="field"><div class="color-title">COLOR PALETTE</div><div class="color-grid"><div class="color-cell"><label for="primaryColor">PRIMARY</label><input id="primaryColor" type="color" value="#d6d6d6"><select id="primaryPreset" aria-label="Primary color preset"><option value="default">Default</option><option value="custom">Custom</option><option value="#000000">Black</option></select></div><div class="color-cell"><label for="secondaryColor">SECONDARY</label><input id="secondaryColor" type="color" value="#252a32"><select id="secondaryPreset" aria-label="Secondary color preset"><option value="default">Default</option><option value="custom">Custom</option></select></div><div class="color-cell"><label for="tertiaryColor">ACCENT</label><input id="tertiaryColor" type="color" value="#7c9db8"><select id="tertiaryPreset" aria-label="Accent color preset"><option value="default">Default</option><option value="custom">Custom</option></select><select id="tertiaryMode"><option value="color">Use accent</option><option value="none">No accent</option></select></div></div></div>
<div class="field"><label class="field-label" for="project">EXISTING PROJECT ID <span style="color:#718078;font-weight:400">(optional)</span></label><div class="project-row"><input id="project" placeholder="Paste project ID"><button id="loadProject" class="secondary-btn" type="button">Load project</button></div><div class="field-note">Load a saved project to view and download its files.</div></div>
<div class="actions"><button id="render" class="primary-btn" type="button">Create 3D model <span aria-hidden="true">↗</span></button></div>
<div class="status-card"><div id="status" role="status" aria-live="polite">Ready when you are. Describe your model to begin.</div><div id="progressTrack"><div id="progressBar"></div></div><ol id="stageList"><li data-stage="searching_models">1. Searching public model and environment libraries</li><li data-stage="queued">2. Preparing the original model download</li><li data-stage="rendering">3. Importing the source model and rendering in Blender</li><li data-stage="complete">4. Model ready</li></ol></div><p class="project-info" id="projectInfo"></p>
</div></section>
<section class="panel viewer-panel"><div class="panel-head"><div><div class="panel-title">3D preview</div><div class="panel-sub">Inspect the geometry from every angle</div></div><div class="viewer-topline"><span class="viewer-dot"></span> INTERACTIVE VIEW</div></div><div class="viewer-stage"><model-viewer id="modelViewer" camera-controls auto-rotate auto-rotate-delay="2500" rotation-per-second="18deg" shadow-intensity="1" exposure="1" environment-image="neutral" interaction-prompt="none"></model-viewer><div class="viewer-empty" id="viewerEmpty"><div class="viewer-empty-icon">◇</div><strong>Your model will appear here</strong><span>Create a new model or load a project to start exploring.</span></div><img id="preview" alt="Rendered 3D model preview"></div><div class="viewer-footer"><div id="viewerStatus">Waiting for a model.</div><a id="download" class="download-link" href="#">Download editable .blend ↓</a></div></section></div></main>
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/4.0.0/model-viewer.min.js"></script>
<script>
const promptBox=document.getElementById('prompt'),projectBox=document.getElementById('project'),renderButton=document.getElementById('render'),loadButton=document.getElementById('loadProject'),status=document.getElementById('status'),progressTrack=document.getElementById('progressTrack'),progressBar=document.getElementById('progressBar'),stageList=document.getElementById('stageList'),preview=document.getElementById('preview'),viewer=document.getElementById('modelViewer'),viewerStatus=document.getElementById('viewerStatus'),viewerEmpty=document.getElementById('viewerEmpty'),download=document.getElementById('download'),projectInfo=document.getElementById('projectInfo'),primaryColor=document.getElementById('primaryColor'),secondaryColor=document.getElementById('secondaryColor'),tertiaryColor=document.getElementById('tertiaryColor'),tertiaryMode=document.getElementById('tertiaryMode'),primaryPreset=document.getElementById('primaryPreset'),secondaryPreset=document.getElementById('secondaryPreset'),tertiaryPreset=document.getElementById('tertiaryPreset');
let previewUrl=null,downloadUrl=null;const stages=['searching_models','queued','rendering','complete'];const stageNames={planning:'Starting your model job...',searching_models:'Searching public model and environment libraries and checking licences...',queued:'Model source search prepared. Sending the job to Blender...',rendering:'Downloading and importing the original model, then rendering it in Blender...',complete:'Model complete.',failed:'No suitable source model was found or the import failed.'};function showStage(value){const index=stages.indexOf(value);status.textContent=stageNames[value]||('Working: '+value);progressTrack.style.display='block';stageList.style.display='grid';progressBar.style.width=(value==='failed'?100:Math.max(3,((index+1)/stages.length)*100))+'%';stageList.querySelectorAll('li').forEach((item,i)=>{item.className=i<index?'done':i===index?'active':'';});}tertiaryMode.addEventListener('change',()=>{tertiaryColor.disabled=tertiaryMode.value==='none';tertiaryColor.style.opacity=tertiaryColor.disabled?'.35':'1';});const defaultColors={primary:'#d6d6d6',secondary:'#252a32',tertiary:'#7c9db8'};function applyColorPreset(input,preset,key){if(preset.value==='default')input.value=defaultColors[key];else if(preset.value!=='custom')input.value=preset.value;}primaryPreset.addEventListener('change',()=>applyColorPreset(primaryColor,primaryPreset,'primary'));secondaryPreset.addEventListener('change',()=>applyColorPreset(secondaryColor,secondaryPreset,'secondary'));tertiaryPreset.addEventListener('change',()=>applyColorPreset(tertiaryColor,tertiaryPreset,'tertiary'));primaryColor.addEventListener('input',()=>{primaryPreset.value='custom';});secondaryColor.addEventListener('input',()=>{secondaryPreset.value='custom';});tertiaryColor.addEventListener('input',()=>{tertiaryPreset.value='custom';});
async function api(path,options){const response=await fetch(path,options);if(!response.ok){let data={};try{data=await response.json()}catch{}throw new Error(data.error&&data.error.message||'Request failed ('+response.status+')')}return response;}
async function loadProject(){
 const id=projectBox.value.trim();if(!id){status.textContent='Paste a project ID first.';return;}
 status.textContent='Loading project...';projectInfo.textContent='Project ID: '+id;preview.style.display='none';viewer.style.display='block';viewerEmpty.style.display='none';
 const base='/v1/3d/projects/'+encodeURIComponent(id);
 download.href=base+'/blend';download.download='cornerbot-'+id+'.blend';download.style.display='inline';download.textContent='Download editable .blend ↓';
 let blendReady=false;
 try{const response=await api(base+'/blend');blendReady=true;download.href=base+'/blend';download.style.display='inline';}
 catch(error){download.href='https://github.com/hacer62828/CornerBotAi/releases';download.removeAttribute('download');download.textContent='Project download unavailable — open Releases';download.style.display='inline';viewerStatus.textContent='Project files could not be reached: '+error.message;}
 try{const response=await api(base+'/gltf');const blob=await response.blob();if(!blob.size)throw new Error('Empty GLB file');if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl=URL.createObjectURL(blob);viewer.src=previewUrl;viewer.removeAttribute('poster');viewerStatus.textContent='Interactive 3D model loaded. Drag to rotate and pinch to zoom.';status.textContent=blendReady?'Project loaded.':'3D model loaded; Blender download needs attention.';}
 catch(error){try{const imageResponse=await api(base+'/preview');if(previewUrl)URL.revokeObjectURL(previewUrl);previewUrl=URL.createObjectURL(await imageResponse.blob());preview.src=previewUrl;preview.style.display='block';viewer.style.display='none';viewerStatus.textContent='Rendered image preview loaded; interactive GLB unavailable: '+error.message;}catch(previewError){viewerStatus.textContent='Could not load 3D model: '+error.message+'; preview: '+previewError.message;}}
}
loadButton.addEventListener('click',loadProject);
const searchModelsButton=document.getElementById('searchModels'),modelResults=document.getElementById('modelResults'),searchHint=document.getElementById('searchHint');let selectedSourceModel=null;
const modelFileInput=document.getElementById('modelFile'),uploadHint=document.getElementById('uploadHint');
let uploadedModel=null;
modelFileInput.addEventListener('change',async()=>{
 const file=modelFileInput.files&&modelFileInput.files[0];if(!file)return;
 uploadedModel=null;selectedSourceModel=null;modelResults.querySelectorAll('.model-result').forEach(node=>node.classList.remove('selected'));
 if(file.size===0){uploadHint.textContent='That file is empty.';modelFileInput.value='';return;}
 if(file.size>80*1024*1024){uploadHint.textContent='File is larger than the 80 MiB upload limit. Choose a smaller model or export a smaller GLB.';modelFileInput.value='';return;}
 if(!promptBox.value.trim())promptBox.value=file.name.replace(/\.[^.]+$/,'');
 renderButton.disabled=true;uploadHint.textContent='Uploading '+file.name+'...';
 try{
  const result=await api('/v1/3d/uploads',{method:'POST',headers:{'content-type':'application/octet-stream','x-file-name':encodeURIComponent(file.name)},body:file}).then(response=>response.json());
  uploadedModel=result.uploadedModel;if(!uploadedModel||!uploadedModel.uploadId)throw new Error('Upload did not return a valid model ID.');
  uploadHint.textContent='Ready: '+uploadedModel.fileName+' · '+(uploadedModel.size/1024/1024).toFixed(1)+' MiB. Corner Bot will import this exact file into Blender.';
  searchHint.textContent='Your uploaded model is selected. It will be imported directly; the library search will be skipped.';
 }catch(error){uploadedModel=null;uploadHint.textContent='Upload failed: '+error.message;}
 finally{renderButton.disabled=false;}
});

searchModelsButton.addEventListener('click',async()=>{const query=promptBox.value.trim();if(!query){searchHint.textContent='Describe a model first.';promptBox.focus();return;}searchModelsButton.disabled=true;searchModelsButton.textContent='Searching...';searchHint.textContent='Searching public downloadable 3D models...';modelResults.replaceChildren();selectedSourceModel=null;try{const data=await api('/v1/3d/search',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({query})}).then(r=>r.json());if(!data.results||!data.results.length){const empty=document.createElement('div');empty.className='model-result-empty';empty.textContent='No matching downloadable models were found. Try a more specific name or a broader category.';modelResults.append(empty);searchHint.textContent='No results found.';return;}searchHint.textContent=data.results.length+' licensed downloadable models found. Select one to preview it.';for(const item of data.results){const card=document.createElement('button');card.type='button';card.className='model-result';const poster=document.createElement('div');poster.className='model-result-poster';if(item.thumbnailUrl){const image=document.createElement('img');image.src=item.thumbnailUrl;image.alt=item.title+' preview';image.loading='lazy';image.referrerPolicy='no-referrer';image.onerror=()=>{image.remove();poster.textContent='3D preview loads when selected';};poster.append(image);}else{poster.textContent='3D preview loads when selected';}const title=document.createElement('strong');title.textContent=item.title;const source=document.createElement('small');source.textContent=item.source+(item.author?' · '+item.author:'');const license=document.createElement('small');license.className='model-license';license.textContent=item.license||'Licence not listed';const description=document.createElement('small');description.textContent=item.description||'No description supplied.';card.append(poster,title,source,license,description);card.addEventListener('click',()=>{selectedSourceModel=item;uploadedModel=null;modelFileInput.value='';uploadHint.textContent='No local file selected. The chosen library model will be imported.';modelResults.querySelectorAll('.model-result').forEach(node=>node.classList.remove('selected'));card.classList.add('selected');viewer.pause?.();viewer.removeAttribute('src');viewer.setAttribute('poster',item.thumbnailUrl||'');viewer.style.display='block';preview.style.display='none';viewerEmpty.style.display='none';viewerStatus.textContent='Selected source: '+item.title+'. The interactive preview will appear after Blender imports and converts the model.';searchHint.textContent='Selected "'+item.title+'". Press Create 3D model to import this exact asset into Blender.';});modelResults.append(card);}}catch(error){searchHint.textContent=error.message;const empty=document.createElement('div');empty.className='model-result-empty';empty.textContent='Search failed: '+error.message;modelResults.append(empty);}finally{searchModelsButton.disabled=false;searchModelsButton.textContent='Search 3D model libraries';}});

renderButton.addEventListener('click',async()=>{const prompt=promptBox.value.trim();if(!prompt){status.textContent='Describe what you want to model.';promptBox.focus();return;}renderButton.disabled=true;renderButton.textContent='Creating model...';preview.style.display='none';viewer.style.display='block';viewerEmpty.style.display='none';download.style.display='none';projectInfo.textContent='';if(previewUrl)URL.revokeObjectURL(previewUrl);if(downloadUrl)URL.revokeObjectURL(downloadUrl);showStage('planning');try{
const payload={prompt,colors:{primary:primaryColor.value,secondary:secondaryColor.value,tertiary:tertiaryMode.value==='none'?null:tertiaryColor.value}};if(uploadedModel)payload.uploadedModel={uploadId:uploadedModel.uploadId};else if(selectedSourceModel)payload.sourceModel=selectedSourceModel;if(projectBox.value.trim())payload.projectId=projectBox.value.trim();
const created=await api('/v1/3d/jobs',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(payload)}).then(r=>r.json());
projectBox.value=created.projectId;projectInfo.textContent='Project ID: '+created.projectId+' · Job ID: '+created.jobId;showStage('planning');
let job=null;for(let i=0;i<1200;i++){await new Promise(resolve=>setTimeout(resolve,3000));job=await api(created.statusUrl).then(r=>r.json());showStage(job.status);if(job.status==='complete')break;if(job.status==='failed')throw new Error(job.error||'Model planning or Blender rendering failed');}
if(!job||job.status!=='complete')throw new Error('Your job is still running in the background. Job ID: '+created.jobId);
await loadProject();if(job.sourceModel){const source=job.sourceModel;projectInfo.textContent+=' · Imported: '+(source.title||'source model')+' · '+(source.source||'public library')+' · '+(source.license||'licence not listed');}status.textContent='Original source model imported and rendered.';
}catch(error){status.textContent=error.message;}finally{renderButton.disabled=false;renderButton.textContent='Create 3D model ↗';}});
</script></body></html>`;
  return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}

function validProjectId(value) {
  return typeof value === "string" && PROJECT_ID_RE.test(value);
}
function extractModelText(value, depth = 0) {
  if (typeof value === "string") return value;
  if (!value || typeof value !== "object" || depth > 8) return "";
  if (Array.isArray(value)) {
    return value.map(item => extractModelText(item, depth + 1)).filter(part => part.trim()).join("\\n");
  }
  // Workers AI chat.completion responses place generated text at
  // choices[0].message.content. Never walk arbitrary metadata such as id,
  // model, timestamps, or request identifiers.
  const preferred = ["response", "output_text", "generated_text", "text", "content", "completion", "answer", "choices", "message", "result"];
  for (const key of preferred) {
    if (!(key in value)) continue;
    const found = extractModelText(value[key], depth + 1);
    if (found.trim()) return found;
  }
  return "";
}
function parseSceneJson(value) {
  const raw = extractModelText(value).trim();
  if (!raw) {
    const shape = value && typeof value === "object"
      ? "Returned object keys: " + Object.keys(value).join(", ")
      : "Returned type: " + typeof value;
    throw new Error("Scene planner returned no readable text. " + shape + ". Raw response: " + JSON.stringify(value).slice(0, 500));
  }
  const cleaned = raw.replace(/^\x60{3}(?:json)?\s*/i, "").replace(/\s*\x60{3}$/i, "").trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start < 0 || end <= start) throw new Error("Scene planner did not return JSON. Response began: " + cleaned.slice(0, 180));
  try { return JSON.parse(cleaned.slice(start, end + 1)); }
  catch (error) { throw new Error("Scene planner returned malformed JSON: " + error.message); }
}
function validateScene(plan, allowEmptyObjects = false) {
  if (!plan || typeof plan !== "object" || Array.isArray(plan) || typeof plan.title !== "string" ||
      !plan.title.trim() || !Array.isArray(plan.objects) || (!allowEmptyObjects && (plan.objects.length < 1 || plan.objects.length > 64))) {
    throw new Error("Scene planner returned an invalid scene");
  }
  // Vehicle geometry is generated by Blender's dedicated vehicle builders.
  // The model's incidental primitive list is unused, so discard it instead
  // of rejecting a valid vehicle plan because one optional item is malformed.
  if (allowEmptyObjects) plan.objects = [];
  const allowed = new Set(["cube", "cylinder", "sphere", "cone", "torus", "plane", "text", "mesh", "curve", "loft", "extrusion", "lathe"]);
  for (const [index, item] of plan.objects.entries()) {
    if (!item || !allowed.has(item.type) || typeof item.name !== "string" ||
        !item.name.trim() || item.name.length > 64) throw new Error("Invalid object at position " + (index + 1));
    for (const key of ["location", "rotation_degrees"]) {
      if (!Array.isArray(item[key]) || item[key].length !== 3 ||
          !item[key].every(n => typeof n === "number" && Number.isFinite(n))) {
        throw new Error("Invalid " + key + " on object " + (index + 1));
      }
    }
    // Model-generated scale is frequently omitted, returned as a scalar, or
    // contains strings/zero/negative values. Repair it per-axis so one bad
    // primitive cannot cancel an otherwise valid scene.
    let rawScale = item.scale;
    if (typeof rawScale === "number") rawScale = [rawScale, rawScale, rawScale];
    if (!Array.isArray(rawScale)) rawScale = [1, 1, 1];
    item.scale = [0, 1, 2].map(axis => {
      const value = Number(rawScale[axis]);
      return Number.isFinite(value) && value !== 0
        ? Math.max(0.01, Math.min(100, Math.abs(value)))
        : 1;
    });
    if (item.type === "mesh") {
      const vertices = item.vertices, faces = item.faces;
      if (!Array.isArray(vertices) || vertices.length < 4 || vertices.length > 1200 ||
          !vertices.every(v => Array.isArray(v) && v.length === 3 && v.every(n => typeof n === "number" && Number.isFinite(n) && Math.abs(n) <= 100)) ||
          !Array.isArray(faces) || faces.length < 4 || faces.length > 2400 ||
          !faces.every(face => Array.isArray(face) && face.length >= 3 && face.length <= 32 &&
            face.every(index => Number.isInteger(index) && index >= 0 && index < vertices.length))) {
        throw new Error("Invalid custom mesh geometry on object " + (index + 1));
      }
    }
    if (item.type === "curve") {
      if (!Array.isArray(item.points) || item.points.length < 2 || item.points.length > 300 ||
          !item.points.every(point => Array.isArray(point) && point.length === 3 &&
            point.every(n => typeof n === "number" && Number.isFinite(n) && Math.abs(n) <= 100))) {
        throw new Error("Invalid curve points on object " + (index + 1));
      }
      if (item.bevel_depth !== undefined && (typeof item.bevel_depth !== "number" || item.bevel_depth < 0.001 || item.bevel_depth > 0.5)) {
        throw new Error("Invalid curve thickness on object " + (index + 1));
      }
    }
    let validAxis = ["x", "y", "z"].includes(item.axis);
    if (item.type === "loft") {
      // Normalize model-generated loft rings instead of failing the entire job
      // because one section is unordered, too small, string-encoded or incomplete.
      if (!validAxis) item.axis = "z";
      const rawSections = Array.isArray(item.sections) ? item.sections.slice(0, 32) : [];
      const normalized = [];
      for (const raw of rawSections) {
        if (!Array.isArray(raw) || raw.length < 3) continue;
        const values = raw.slice(0, 5).map(Number);
        if (!values.slice(0, 3).every(Number.isFinite)) continue;
        const along = Math.max(-100, Math.min(100, values[0]));
        const halfA = Math.max(0.015, Math.min(20, Math.abs(values[1])));
        const halfB = Math.max(0.015, Math.min(20, Math.abs(values[2])));
        const offsetA = Number.isFinite(values[3]) ? Math.max(-20, Math.min(20, values[3])) : 0;
        const offsetB = Number.isFinite(values[4]) ? Math.max(-20, Math.min(20, values[4])) : 0;
        normalized.push([along, halfA, halfB, offsetA, offsetB]);
      }
      normalized.sort((a, b) => a[0] - b[0]);
      const sections = [];
      for (const section of normalized) {
        const previous = sections[sections.length - 1];
        if (previous && section[0] - previous[0] < 0.001) {
          // Collapse duplicate stations while retaining the wider cross-section.
          previous[1] = Math.max(previous[1], section[1]);
          previous[2] = Math.max(previous[2], section[2]);
          previous[3] = (previous[3] + section[3]) * 0.5;
          previous[4] = (previous[4] + section[4]) * 0.5;
        } else {
          sections.push(section);
        }
      }
      if (sections.length < 3) {
        const scale = item.scale;
        const axisIndex = item.axis === "x" ? 0 : item.axis === "y" ? 1 : 2;
        const other = [0, 1, 2].filter(axis => axis !== axisIndex);
        const length = Math.max(0.15, Math.min(20, scale[axisIndex]));
        const halfA = Math.max(0.015, Math.min(20, scale[other[0]] * 0.5));
        const halfB = Math.max(0.015, Math.min(20, scale[other[1]] * 0.5));
        const shape = [[-0.5,0.78],[-0.25,0.96],[0,1],[0.25,0.96],[0.5,0.78]];
        item.sections = shape.map(([position, factor]) => [position * length, halfA * factor, halfB * factor, 0, 0]);
      } else {
        item.sections = sections;
      }
      item.roundness = typeof item.roundness === "number" && Number.isFinite(item.roundness)
        ? Math.max(0, Math.min(1, item.roundness)) : 0.65;
    }
    if (item.type === "extrusion") {
      if (!validAxis) item.axis = "z";
      const rawOutline = Array.isArray(item.outline) ? item.outline.slice(0, 128) : [];
      const outline = [];
      for (const rawPoint of rawOutline) {
        if (!Array.isArray(rawPoint) || rawPoint.length < 2) continue;
        const x = Number(rawPoint[0]), y = Number(rawPoint[1]);
        if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
        const point = [Math.max(-100, Math.min(100, x)), Math.max(-100, Math.min(100, y))];
        const previous = outline[outline.length - 1];
        if (!previous || Math.hypot(point[0] - previous[0], point[1] - previous[1]) > 0.001) outline.push(point);
      }
      if (outline.length > 2 && Math.hypot(outline[0][0] - outline[outline.length - 1][0], outline[0][1] - outline[outline.length - 1][1]) <= 0.001) outline.pop();
      // A malformed outline should not cancel the whole scene. Replace it with
      // a rounded eight-sided profile sized from the object's normalized scale.
      if (outline.length < 3) {
        const axisIndex = item.axis === "x" ? 0 : item.axis === "y" ? 1 : 2;
        const other = [0, 1, 2].filter(axis => axis !== axisIndex);
        const rx = Math.max(0.05, Math.min(20, item.scale[other[0]] * 0.5));
        const ry = Math.max(0.05, Math.min(20, item.scale[other[1]] * 0.5));
        outline.splice(0, outline.length,
          [rx,0], [rx*0.707,ry*0.707], [0,ry], [-rx*0.707,ry*0.707],
          [-rx,0], [-rx*0.707,-ry*0.707], [0,-ry], [rx*0.707,-ry*0.707]);
      }
      item.outline = outline;
      const rawDepth = Number(item.depth);
      const axisIndex = item.axis === "x" ? 0 : item.axis === "y" ? 1 : 2;
      item.depth = Number.isFinite(rawDepth)
        ? Math.max(0.005, Math.min(20, Math.abs(rawDepth)))
        : Math.max(0.05, Math.min(20, item.scale[axisIndex]));
    }
    if (item.type === "lathe") {
      // Normalize planner-generated rotational profiles instead of letting one
      // malformed point invalidate the entire model. Profiles are [axis position, radius].
      if (!validAxis) item.axis = "z";
      const rawProfile = Array.isArray(item.profile) ? item.profile.slice(0, 64) : [];
      const normalizedProfile = [];
      for (const rawPoint of rawProfile) {
        if (!Array.isArray(rawPoint) || rawPoint.length < 2) continue;
        const along = Number(rawPoint[0]);
        const radius = Number(rawPoint[1]);
        if (!Number.isFinite(along) || !Number.isFinite(radius)) continue;
        normalizedProfile.push([
          Math.max(-100, Math.min(100, along)),
          Math.max(0.005, Math.min(20, Math.abs(radius)))
        ]);
      }
      normalizedProfile.sort((a, b) => a[0] - b[0]);
      const profile = [];
      for (const point of normalizedProfile) {
        const previous = profile[profile.length - 1];
        if (previous && point[0] - previous[0] < 0.001) {
          previous[1] = Math.max(previous[1], point[1]);
        } else {
          profile.push(point);
        }
      }
      if (profile.length < 3) {
        const axisIndex = item.axis === "x" ? 0 : item.axis === "y" ? 1 : 2;
        const other = [0, 1, 2].filter(axis => axis !== axisIndex);
        const length = Math.max(0.15, Math.min(20, item.scale[axisIndex]));
        const radius = Math.max(0.015, Math.min(20, Math.max(item.scale[other[0]], item.scale[other[1]]) * 0.5));
        item.profile = [
          [-length * 0.5, radius * 0.72],
          [-length * 0.3, radius * 0.94],
          [0, radius],
          [length * 0.3, radius * 0.94],
          [length * 0.5, radius * 0.72]
        ];
      } else {
        item.profile = profile;
      }
      const rawSegments = Number(item.segments);
      item.segments = Number.isFinite(rawSegments) ? Math.max(24, Math.min(96, Math.round(rawSegments))) : 48;
    }
    const mat = item.material || {};
    const roleName = item.name.toLowerCase();
    if (!["primary", "secondary", "tertiary"].includes(mat.role)) {
      mat.role = /body|shell|main|housing|frame|roof|cabinet|case/.test(roleName) ? "primary"
        : /trim|button|handle|lens|badge|accent|small|detail|indicator/.test(roleName) ? "tertiary" : "secondary";
    }
    item.material = mat;
    if (!Array.isArray(mat.color) || mat.color.length !== 4 ||
        !mat.color.every(n => typeof n === "number" && Number.isFinite(n) && n >= 0 && n <= 1)) {
      throw new Error("Invalid material color");
    }
    if (![mat.metallic ?? 0, mat.roughness ?? 0.45].every(n => typeof n === "number" && n >= 0 && n <= 1)) {
      throw new Error("Invalid material settings");
    }
    const bevel = item.bevel ?? 0;
    if (typeof bevel !== "number" || bevel < 0 || bevel > 0.5) throw new Error("Invalid bevel");
    if (item.type === "text" && (typeof item.text !== "string" || !item.text.trim())) throw new Error("Text object needs text");
  }
  // Reject primitive-only blockouts instead of presenting them as finished models.
  // Every category must contain at least one continuous/structured solid.
  if (!plan.objects.some(item => ["loft", "mesh", "extrusion", "lathe"].includes(item.type))) {
    throw new Error("The scene planner returned only primitive blockout geometry. It must create a continuous loft, extrusion, lathed solid, or custom mesh for the main form.");
  }
  const profile = plan.vehicle_profile;
  if (profile && typeof profile === "object") {
    // Vehicle station profiles describe tapered body surfaces. Low supercars
    // legitimately have body tops below 1 metre and pointed cabin endpoints
    // whose vertical thickness is much smaller than 20 cm.
    const validStations = (stations, widthMin, widthMax, bottomMin, topMax) =>
      Array.isArray(stations) && stations.length >= 6 && stations.length <= 20 &&
      stations.every(station => Array.isArray(station) && station.length === 4 &&
        station.every(n => typeof n === "number" && Number.isFinite(n)) &&
        station[0] >= -4.5 && station[0] <= 4.5 &&
        station[1] >= widthMin && station[1] <= widthMax &&
        station[2] >= bottomMin && station[2] <= topMax &&
        station[3] > station[2] + 0.04 && station[3] <= topMax + 1) &&
      stations.every((station, i) => i === 0 || station[0] > stations[i - 1][0]);
    const bodyOK = validStations(profile.body_stations, 0.25, 1.8, 0.05, 2.4) &&
      profile.body_stations[profile.body_stations.length - 1][0] - profile.body_stations[0][0] >= 2.5 &&
      profile.body_stations.every(station => station[3] >= 0.55 && station[3] <= 2.6);
    const cabinOK = validStations(profile.cabin_stations, 0.18, 1.3, 0.45, 2.8) &&
      profile.cabin_stations[profile.cabin_stations.length - 1][0] - profile.cabin_stations[0][0] >= 0.5 &&
      profile.cabin_stations.some(station => station[3] >= 1.05);
    const wheels = profile.wheel_x_positions;
    const wheelsOK = Array.isArray(wheels) && wheels.length === 2 &&
      wheels.every(n => typeof n === "number" && Number.isFinite(n) && n >= -3.5 && n <= 3.5) && wheels[0] < wheels[1];
    if (!bodyOK || !cabinOK || !wheelsOK) {
      delete plan.vehicle_profile;
    } else {
      profile.wheel_radius = typeof profile.wheel_radius === "number" && profile.wheel_radius >= 0.25 && profile.wheel_radius <= 0.7 ? profile.wheel_radius : 0.405;
      profile.wheel_width = typeof profile.wheel_width === "number" && profile.wheel_width >= 0.06 && profile.wheel_width <= 0.35 ? profile.wheel_width : 0.155;
    }
  }
  return plan;
}
function decodeB64(value, maxBytes) {
  if (typeof value !== "string" || value.length > Math.ceil(maxBytes / 3) * 4 + 8) throw new Error("Render file is too large");
  const binary = atob(value);
  if (binary.length > maxBytes) throw new Error("Render file is too large");
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}
async function readJob(env, jobId) {
  return await env.BLENDER_KV.get("jobs/" + jobId, "json");
}
async function writeJob(env, job) {
  job.updatedAt = new Date().toISOString();
  await env.BLENDER_KV.put("jobs/" + job.id, JSON.stringify(job), { expirationTtl: 60 * 60 * 24 * 14 });
  return job;
}
function internalJobAuthorized(request, jobId) {
  const auth = request.headers.get("authorization") || "";
  return auth === "Bearer " + jobId;
}

const REFERENCE_VISION_MODEL = "@cf/google/gemma-4-26b-a4b-it";
function bytesToBase64(bytes) {
  let binary = "";
  for (let offset = 0; offset < bytes.length; offset += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(offset, Math.min(offset + 0x8000, bytes.length)));
  }
  return btoa(binary);
}
async function findCommonsReferences(prompt,onProgress=async()=>{}) {
  const query = prompt
    .replace(/\\b(make|create|build|generate|3d|model|modeling|render|please|a|an|the|of|for|in|with|yellow|gold|blue|black|white|green|red|silver|grey|gray)\\b/gi, " ")
    .replace(/[^\\p{L}\\p{N}\\s-]/gu, " ")
    .replace(/\\s+/g, " ")
    .trim() || prompt.trim();
  const searches = [...new Set([
    query,
    query + " photograph",
    query + " side view",
    query.split(/\\s+/).slice(-2).join(" "),
    query.split(/\\s+/).slice(0, 2).join(" ")
  ].map(value => value.trim()).filter(Boolean))];
  const found = [];
  const seen = new Set();
  const junk = /\\b(logo|badge|emblem|brochure|manual|catalog|specification|diagram|drawing|blueprint|poster|screenshot|map|document|magazine|newspaper|advertisement)\\b/i;
  const headers = {
    "Api-User-Agent": "CornerBotAI/1.0 (https://github.com/hacer62828/CornerBotAi)",
    "User-Agent": "CornerBotAI/1.0 (https://github.com/hacer62828/CornerBotAi)",
    "Accept": "application/json"
  };
  const allowedLicense = /^(cc0|public domain|pd|cc by(?:-sa)?(?:\\s|$)|cc-by(?:-sa)?(?:-|\\s|$))/i;
  const addPage = page => {
    const info = page.imageinfo?.[0];
    const imageUrl = info?.thumburl || info?.url;
    if (!imageUrl || seen.has(page.title)) return;
    const mime = String(info.mime || "").toLowerCase();
    if (mime && !["image/jpeg", "image/png", "image/webp"].includes(mime)) return;
    const meta = info.extmetadata || {};
    const license = String(meta.LicenseShortName?.value || "").replace(/<[^>]*>/g, "").trim();
    if (!allowedLicense.test(license)) return;
    const description = String(meta.ImageDescription?.value || meta.ObjectName?.value || "")
      .replace(/<[^>]*>/g, " ").toLowerCase();
    if (junk.test((page.title + " " + description).toLowerCase())) return;
    const width = Number(info.width || info.thumbwidth || 0);
    const height = Number(info.height || info.thumbheight || 0);
    if ((width && width < 240) || (height && height < 160)) return;
    seen.add(page.title);
    found.push({
      title: page.title, imageUrl,
      pageUrl: info.descriptionurl || ("https://commons.wikimedia.org/wiki/" + encodeURIComponent(page.title.replace(/ /g, "_"))),
      width, height, mime, license: license.slice(0, 140),
      author: (meta.Artist?.value || "").replace(/<[^>]*>/g, "").slice(0, 180)
    });
  };
  for (const searchTerm of searches) {
    await onProgress("searching_references");
    try {
      const params = new URLSearchParams({
        action:"query", generator:"search", gsrsearch:searchTerm, gsrnamespace:"6",
        gsrlimit:"50", prop:"imageinfo", iiprop:"url|size|mime|extmetadata",
        iiurlwidth:"1000", format:"json", formatversion:"2"
      });
      const response = await fetch("https://commons.wikimedia.org/w/api.php?"+params, {headers});
      if (!response.ok) throw new Error("Commons generator search HTTP "+response.status);
      const payload = await response.json();
      if (payload.error) throw new Error("Commons API "+payload.error.code+": "+payload.error.info);
      const pages = payload.query?.pages || [];
      for (const page of pages) addPage(page);
      console.log("Commons generator search:",searchTerm,"files:",pages.length,"licensed photos:",found.length);
      if (found.length >= 6) break;
    } catch(error) {
      console.warn("Commons generator search failed:",searchTerm,String(error));
    }
  }
  // Compatibility fallback: some Commons API edge responses omit imageinfo
  // from generator=search. list=search + a second page-ID lookup is reliable.
  if (found.length < 2) {
    for (const searchTerm of searches) {
      await onProgress("searching_references");
      try {
        const searchParams = new URLSearchParams({
          action:"query",list:"search",srnamespace:"6",srlimit:"50",
          srsearch:searchTerm,format:"json",formatversion:"2"
        });
        const searchResponse = await fetch("https://commons.wikimedia.org/w/api.php?"+searchParams,{headers});
        if (!searchResponse.ok) throw new Error("Commons list search HTTP "+searchResponse.status);
        const searchPayload = await searchResponse.json();
        const pages = searchPayload.query?.search || [];
        const ids = pages.map(page=>page.pageid).filter(Boolean);
        if (!ids.length) continue;
        const infoParams = new URLSearchParams({
          action:"query",pageids:ids.join("|"),prop:"imageinfo",
          iiprop:"url|size|mime|extmetadata",iiurlwidth:"1000",
          format:"json",formatversion:"2"
        });
        const infoResponse = await fetch("https://commons.wikimedia.org/w/api.php?"+infoParams,{headers});
        if (!infoResponse.ok) throw new Error("Commons imageinfo HTTP "+infoResponse.status);
        const infoPayload = await infoResponse.json();
        for (const page of infoPayload.query?.pages || []) addPage(page);
        console.log("Commons list-search fallback:",searchTerm,"files:",pages.length,"licensed photos:",found.length);
        if (found.length >= 6) break;
      } catch(error) {
        console.warn("Commons list-search fallback failed:",searchTerm,String(error));
      }
    }
  }
  console.log("General modeling references collected:",found.length,"from query:",query);
  return found.slice(0,6);
}
async function makeReferenceScenePlan(env, prompt, existing, onProgress=async()=>{}) {
  let references = [];
  try { references = await findCommonsReferences(prompt,onProgress); }
  catch (error) { console.warn("Reference search unavailable:", error); }
  if (references.length === 0) throw new Error("No freely licensed real reference photos were found for this object. Try a more specific name or model.");
  const content = [{
    type: "text",
    text: "User request: " + prompt + "\nExisting scene to edit, if any: " + JSON.stringify(existing || null) +
      "\nAnalyze every supplied reference image before planning. Identify the exact subject and category, then derive its real proportions, silhouette, construction, material boundaries, functional parts and distinctive details. The primary body/shell must be a continuous custom loft or closed mesh, not a stack of primitives. Place every secondary part so it physically intersects or attaches to the main structure. Specify actual component geometry in metres. Include design_notes describing features visible in the references and do not invent brand marks. Return the complete editable scene JSON only."
  }];
  for (const reference of references.slice(0, 4)) {
    try {
      const imageResponse = await fetch(reference.imageUrl, { headers: { "user-agent": "CornerBotAI/1.0 (reference research)" } });
      if (!imageResponse.ok) continue;
      const buffer = await imageResponse.arrayBuffer();
      if (buffer.byteLength > 1000000 || buffer.byteLength < 1000) continue;
      const mime = imageResponse.headers.get("content-type")?.split(";")[0] || "image/jpeg";
      if (!mime.startsWith("image/")) continue;
      content.push({ type: "text", text: "Reference: " + reference.title + " | license: " + reference.license + " | author: " + reference.author });
      content.push({ type: "image_url", image_url: { url: "data:" + mime + ";base64," + bytesToBase64(new Uint8Array(buffer)) } });
    } catch (error) {
      console.warn("Could not load a reference image:", error);
    }
  }
  const referenceImageCount = content.filter(part => part.type === "image_url").length;
  console.log("Reference images loaded for visual planning:", referenceImageCount);
  if (referenceImageCount === 0) throw new Error("The reference photos could not be loaded for visual planning.");
  await onProgress("building_scene");
  const result = await env.AI.run(REFERENCE_VISION_MODEL, {
    messages: [
      { role: "system", content: SCENE_PROMPT + " Reference images are supplied in the user message. Use them to infer geometry and distinctive design features for any requested object. Use editable loft, extrusion, lathe, custom mesh and curve components for detailed geometry in every category. Do not create a vehicle_profile or rely on preset vehicle geometry; describe the vehicle entirely through the shared geometry components. Do not return code. Return valid JSON only." },
      { role: "user", content }
    ],
    max_tokens: 6000,
    temperature: 0.15,
    chat_template_kwargs: { enable_thinking: false },
    response_format: { type: "json_object" },
  });
  let plan;
  try {
    plan = validateScene(parseSceneJson(result), false);
  } catch (firstError) {
    console.warn("Scene plan was invalid; making one bounded repair attempt:", firstError);
    const retry = await env.AI.run(REFERENCE_VISION_MODEL, {
      messages: [
        { role: "system", content: SCENE_PROMPT + "\nThe previous response was invalid or too primitive. Re-examine the supplied real reference photos. The primary form MUST be represented by at least one valid loft, extrusion, lathe, or closed custom mesh; primitive-only blockouts are not accepted. Use fewer, better connected components if necessary. Return one complete valid JSON scene plan only." },
        { role: "user", content: [...content, { type: "text", text: "Repair the model plan for this exact request: " + prompt + ". Return the complete scene JSON only." }] }
      ],
      max_tokens: 5000,
      temperature: 0.05,
      chat_template_kwargs: { enable_thinking: false },
      response_format: { type: "json_object" }
    });
    plan = validateScene(parseSceneJson(retry), false);
  }
  plan.request = prompt;
  plan.references = references.map(({ title, pageUrl, license, author }) => ({ title, pageUrl, license, author }));
  // Keep the real image URLs for the Blender runner. The reference photos are
  // imported as viewport guides and retained in the editable .blend project.
  plan.model_reference_images = references
    .filter(reference => typeof reference.imageUrl === "string" && reference.imageUrl.startsWith("https://"))
    .map(({ title, imageUrl, pageUrl }) => ({ title, imageUrl, pageUrl }));
  plan.model_image_url = plan.model_reference_images[0]?.imageUrl || null;
  plan.model_image_title = plan.model_reference_images[0]?.title || null;
  plan.referenceImageCount = content.filter(part => part.type === "image_url").length;
  return plan;
}
function normalizePalette(value) {
  const valid = input => typeof input === "string" && /^#[0-9a-f]{6}$/i.test(input);
  const rgba = input => { const hex = input.slice(1); return [0,2,4].map(offset => parseInt(hex.slice(offset,offset+2),16)/255).concat(1); };
  if (!value || typeof value !== "object") value = {};
  return { primary:rgba(valid(value.primary)?value.primary:"#d6d6d6"), secondary:rgba(valid(value.secondary)?value.secondary:"#252a32"), tertiary:value.tertiary===null?null:rgba(valid(value.tertiary)?value.tertiary:"#7c9db8") };
}
async function buildAndSaveBlenderPlan(env, job, prompt, existing, palette) {
  const update = async (status, extra={}) => writeJob(env,{...job,...extra,status,updatedAt:new Date().toISOString()});
  // Source-first workflow: the GitHub runner searches public model libraries,
  // downloads a real licensed GLB, and imports that exact geometry into Blender.
  // We intentionally do not ask vision to invent replacement geometry.
  await update("searching_models");
  const plan = {
    title: prompt.slice(0,100),
    request: prompt,
    description: prompt,
    objects: [],
    ground: true,
    camera: { location: [7,-9,7], target: [0,0,0] },
    palette,
    sourceSearchRequired: !job.sourceModel && !job.uploadedModel,
    selectedSourceModel: job.sourceModel || null,
    uploadedModel: job.uploadedModel ? {uploadId:job.uploadedModel.uploadId,fileName:job.uploadedModel.fileName,extension:job.uploadedModel.extension,size:job.uploadedModel.size} : null,
    model_reference_images: [],
    referenceImageCount: 0
  };
  await env.BLENDER_KV.put("scenes/"+job.id,JSON.stringify(plan),{expirationTtl:60*60*24*14});
  await update("queued",{title:plan.title,modelSearch:"public-no-login-sources"});
  return {title:plan.title,modelSearch:true};
}
async function dispatchBlenderRender(env, jobId) {
  const dispatch=await fetch("https://api.github.com/repos/"+BLENDER_REPO+"/actions/workflows/"+BLENDER_WORKFLOW+"/dispatches",{method:"POST",headers:{"authorization":"Bearer "+env.GITHUB_TOKEN,"accept":"application/vnd.github+json","x-github-api-version":"2022-11-28","content-type":"application/json","user-agent":"CornerBot-Blender-Runner"},body:JSON.stringify({ref:"main",inputs:{job_id:jobId}})});
  if(!dispatch.ok){let detail="";try{const payload=await dispatch.json();detail=typeof payload.message==="string"?payload.message:JSON.stringify(payload);}catch{detail=(await dispatch.text()).slice(0,500);}throw new Error("GitHub Actions rejected workflow dispatch (HTTP "+dispatch.status+"): "+detail.slice(0,350));}
}
async function searchPublicModels(request) {
  let body; try { body = await request.json(); } catch { return json({error:{message:"Invalid search request"}},400); }
  const query = typeof body.query === "string" ? body.query.trim().slice(0,160) : "";
  if (!query) return json({error:{message:"Enter a model to search for."}},400);
  try {
    const response = await fetch("https://3d.shep.bot/v1/search?" + new URLSearchParams({q:query,type:"model",free:"true",downloadable:"true",limit:"24"}), {headers:{"accept":"application/json","user-agent":"CornerBotAI/1.0"}});
    if (!response.ok) throw new Error("Public model catalogue returned HTTP "+response.status);
    const payload = await response.json();
    const found = Array.isArray(payload.results) ? payload.results : Array.isArray(payload.result?.results) ? payload.result.results : [];
    const results = [];
    for (const item of found.slice(0,24)) {
      if (!item || (item.type && item.type !== "model") || item.downloadable !== true) continue;
      const formats = Array.isArray(item.formats) ? item.formats.map(x=>String(x).toLowerCase()) : [];
      if (!formats.includes("glb")) continue;
      const license = item.license || {};
      const licenseName = String(license.name || "").trim();
      const licenseKey = licenseName.toLowerCase().replace(/[\s_]+/g,"-");
      if (!(licenseKey.startsWith("cc0") || licenseKey.includes("cc-by") || licenseKey.includes("creativecommonsattribution"))) continue;
      if (license.commercialUse === false || (licenseKey.includes("cc-by") && license.commercialUse !== true)) continue;
      const id = String(item.id || "");
      if (!id || id.length > 180) continue;
      const downloadUrl = "https://3d.shep.bot/v1/assets/"+encodeURIComponent(id)+"/download?format=glb";
      results.push({id,title:String(item.title||id).slice(0,180),source:"3D Asset Server / "+String(item.provider||"Public library").slice(0,100),license:licenseName+(license.attributionRequired?" (attribution required)":""),attribution:license.attributionRequired?String(item.author||"Attribution required"):String(item.author||""),author:String(item.author||"").slice(0,120),description:String(item.description||"").slice(0,500),assetPage:String(item.url||"https://3d.shep.bot/search"),thumbnailUrl:String(item.thumbnailUrl||""),downloadUrl,previewUrl:downloadUrl,matchScore:Number(item.score||0)});
      if (results.length>=16) break;
    }
    return json({query,results,providers:Array.isArray(payload.providers)?payload.providers:[]});
  } catch (error) {
    return json({error:{message:"Model search failed: "+String(error.message||error).slice(0,240)}},502);
  }
}
async function uploadSourceModel(request, env) {
  if (!env.BLENDER_KV) return json({error:{message:"Model upload storage is not configured"}},503);
  const encodedName = request.headers.get("x-file-name") || "";
  let fileName = "";
  try { fileName = decodeURIComponent(encodedName); } catch { fileName = encodedName; }
  fileName = fileName.replace(/\\/g,"/").split("/").pop().replace(/[\\u0000-\\u001f\\u007f]/g,"").trim().slice(0,180);
  const extensionMatch = fileName.match(/\\.([a-z0-9]+)$/i);
  const extension = extensionMatch ? extensionMatch[1].toLowerCase() : "";
  if (!fileName || !MODEL_UPLOAD_EXTENSIONS.has(extension)) {
    return json({error:{message:"Choose a GLB, GLTF, OBJ, FBX, STL, PLY, DAE, or ZIP model file."}},400);
  }
  const declaredSize = Number(request.headers.get("content-length") || "0");
  if (declaredSize > MODEL_UPLOAD_MAX_BYTES) {
    return json({error:{message:"The model file is too large. Maximum upload size is 80 MiB."}},413);
  }
  let bytes;
  try { bytes = new Uint8Array(await request.arrayBuffer()); }
  catch { return json({error:{message:"Could not read the uploaded model file."}},400); }
  if (!bytes.byteLength) return json({error:{message:"The selected model file is empty."}},400);
  if (bytes.byteLength > MODEL_UPLOAD_MAX_BYTES) {
    return json({error:{message:"The model file is too large. Maximum upload size is 80 MiB."}},413);
  }
  if (extension === "glb" && (bytes[0] !== 0x67 || bytes[1] !== 0x6c || bytes[2] !== 0x54 || bytes[3] !== 0x46)) {
    return json({error:{message:"That file is named .glb but does not have a valid GLB header."}},400);
  }
  if (extension === "zip" && !(bytes[0] === 0x50 && bytes[1] === 0x4b)) {
    return json({error:{message:"That file is named .zip but is not a valid ZIP archive."}},400);
  }
  const uploadId = crypto.randomUUID();
  const chunkCount = Math.ceil(bytes.byteLength / MODEL_UPLOAD_CHUNK_BYTES);
  const prefix = "model-uploads/" + uploadId + "/";
  try {
    for (let index = 0; index < chunkCount; index++) {
      const start = index * MODEL_UPLOAD_CHUNK_BYTES;
      const end = Math.min(bytes.byteLength, start + MODEL_UPLOAD_CHUNK_BYTES);
      await env.BLENDER_KV.put(prefix + "chunk-" + String(index).padStart(4,"0"), bytes.buffer.slice(start,end), {
        expirationTtl: MODEL_UPLOAD_TTL_SECONDS
      });
    }
    const uploadedModel = {uploadId, fileName, extension, size: bytes.byteLength, chunkCount, uploadedAt: new Date().toISOString()};
    await env.BLENDER_KV.put(prefix + "meta.json", JSON.stringify(uploadedModel), {expirationTtl: MODEL_UPLOAD_TTL_SECONDS});
    return json({uploadedModel:{uploadId,fileName,extension,size:bytes.byteLength}},201);
  } catch (error) {
    console.error("Could not store uploaded model", error);
    return json({error:{message:"Could not store the model upload. Please try uploading it again."}},503);
  }
}

async function createBlenderJob(request, env, executionCtx) {
  if (!env.BLENDER_KV || !env.GITHUB_TOKEN || !env.BLENDER_PLANNING_WORKFLOW) return json({error:{message:"Blender cloud runner or background workflow is not configured"}},503);
  let body;try{body=await request.json();}catch{return json({error:{message:"Request body must be valid JSON"}},400);}
  const prompt=typeof body.prompt==="string"?body.prompt.trim():"";
  if(!prompt||prompt.length>MAX_PROMPT_CHARS)return json({error:{message:"prompt must contain 1 to 1600 characters"}},400);
  const projectId=body.projectId?body.projectId:crypto.randomUUID();
  if(!validProjectId(projectId))return json({error:{message:"Invalid projectId"}},400);
  const jobId=crypto.randomUUID(),palette=normalizePalette(body.colors);
  const uploadRequest=body.uploadedModel&&typeof body.uploadedModel==="object"?body.uploadedModel:null;
  const selectedModel=!uploadRequest&&body.sourceModel&&typeof body.sourceModel==="object"?body.sourceModel:null;
  if(selectedModel&&(!/^https:\/\/3d\.shep\.bot\/v1\/assets\/[A-Za-z0-9._:%-]+\/download\?format=glb$/.test(String(selectedModel.downloadUrl||""))||!String(selectedModel.title||"").trim()))return json({error:{message:"Selected model source is invalid. Search and select a result again."}},400);
  let uploadedModel=null;
  if(uploadRequest){
    const uploadId=String(uploadRequest.uploadId||"");
    if(!/^[0-9a-f-]{36}$/i.test(uploadId))return json({error:{message:"Uploaded model session is invalid. Upload the file again."}},400);
    uploadedModel=await env.BLENDER_KV.get("model-uploads/"+uploadId+"/meta.json","json");
    if(!uploadedModel||uploadedModel.uploadId!==uploadId)return json({error:{message:"Uploaded model has expired. Upload the file again."}},400);
  }
  const job={id:jobId,projectId,status:"planning",title:prompt.slice(0,100),prompt,palette,sourceModel:selectedModel,uploadedModel,createdAt:new Date().toISOString(),updatedAt:new Date().toISOString()};
  await writeJob(env,job);
  try {
    await env.BLENDER_PLANNING_WORKFLOW.create({id:jobId,params:{jobId}});
  } catch(error) {
    const detail=String(error?.message||error||"Could not start background planning").replace(/Bearer\\s+\\S+/gi,"Bearer [redacted]").slice(0,500);
    await writeJob(env,{...job,status:"failed",error:detail,updatedAt:new Date().toISOString()});
    console.error("Could not create Blender planning workflow:",detail);
    return json({error:{message:"Could not start the background 3D planning workflow: "+detail}},503);
  }
  return json({jobId,projectId,status:"planning",statusUrl:"/v1/3d/jobs/"+jobId},202);
}
async function publicJob(request, env, jobId) {
  if (!/^[0-9a-f-]{36}$/i.test(jobId)) return json({ error: { message: "Invalid job ID" } }, 400);
  const job = await readJob(env, jobId);
  if (!job) return json({ error: { message: "Job not found" } }, 404);
  return json(job);
}
async function projectAsset(request, env, projectId, asset) {
  if (!validProjectId(projectId)) return json({ error: { message: "Invalid project ID" } }, 400);
  const assets = await env.BLENDER_KV.get("projects/" + projectId + "/assets.json", "json");
  const assetUrl = assets && assets[asset];
  if (typeof assetUrl !== "string" || !assetUrl.startsWith("https://github.com/hacer62828/CornerBotAi/releases/download/")) {
    return json({ error: { message: "Project file not found" } }, 404);
  }
  try {
    const upstream = await fetch(assetUrl, { headers: { "user-agent": "CornerBotAI/1.0" } });
    if (!upstream.ok || !upstream.body) return json({ error: { message: "GitHub Release asset is unavailable (HTTP " + upstream.status + ")" } }, upstream.status || 502);
    const headers = new Headers(corsHeaders);
    headers.set("content-type", asset === "preview" ? "image/png" : asset === "gltf" ? "model/gltf-binary" : "application/octet-stream");
    headers.set("cache-control", "public, max-age=300");
    if (asset === "blend") headers.set("content-disposition", 'attachment; filename="cornerbot-' + projectId + '.blend"');
    const length = upstream.headers.get("content-length");
    if (length) headers.set("content-length", length);
    return new Response(upstream.body, { status: 200, headers });
  } catch (error) {
    console.error("Could not stream GitHub Release asset", error);
    return json({ error: { message: "Could not retrieve project file from GitHub Releases" } }, 502);
  }
}
async function internalScene(request, env, jobId) {
  if (!internalJobAuthorized(request, jobId)) return json({ error: { message: "Unauthorized runner" } }, 401);
  const job = await readJob(env, jobId);
  if (!job) return json({ error: { message: "Job not found" } }, 404);
  const scene = await env.BLENDER_KV.get("scenes/" + jobId, "json");
  if (!scene) return json({ error: { message: "Scene not found" } }, 404);
  if (job.status === "queued") await writeJob(env, { ...job, status: "rendering" });
  return json(scene);
}
async function internalUploadedModel(request, env, jobId) {
  if (!internalJobAuthorized(request, jobId)) return json({error:{message:"Unauthorized runner"}},401);
  const job=await readJob(env,jobId);
  if(!job) return json({error:{message:"Job not found"}},404);
  const upload=job.uploadedModel;
  if(!upload||!upload.uploadId||!Number.isInteger(upload.chunkCount)) return json({error:{message:"No uploaded model is attached to this job"}},404);
  let index=0;
  const prefix="model-uploads/"+upload.uploadId+"/";
  const stream=new ReadableStream({
    async pull(controller) {
      try {
        if(index>=upload.chunkCount){controller.close();return;}
        const chunk=await env.BLENDER_KV.get(prefix+"chunk-"+String(index).padStart(4,"0"),"arrayBuffer");
        if(!chunk) throw new Error("Uploaded model chunk "+index+" is missing or expired.");
        controller.enqueue(new Uint8Array(chunk));
        index++;
      } catch(error) { controller.error(error); }
    }
  });
  const safeName=String(upload.fileName||"uploaded-model").replace(/[\\r\\n"]/g,"_");
  return new Response(stream,{headers:{
    "content-type":"application/octet-stream",
    "content-length":String(upload.size||""),
    "content-disposition":'attachment; filename="'+safeName+'"',
    "cache-control":"private, no-store"
  }});
}
async function internalResult(request, env, jobId) {
  if (!internalJobAuthorized(request, jobId)) return json({ error: { message: "Unauthorized runner" } }, 401);
  const job = await readJob(env, jobId);
  if (!job) return json({ error: { message: "Job not found" } }, 404);
  let body;
  try { body = await request.json(); } catch { return json({ error: { message: "Invalid result JSON" } }, 400); }
  try {
    const expectedTag = "cornerbot-" + jobId;
    if (body.releaseTag !== expectedTag) throw new Error("GitHub Release tag does not match this render job");
    const base = "https://github.com/hacer62828/CornerBotAi/releases/download/" + expectedTag + "/";
    const assets = {
      blend: base + "cornerbot-project.blend",
      preview: base + "cornerbot-preview.png",
      gltf: base + "cornerbot-model.glb"
    };
    if (!body.assets || Object.keys(assets).some(key => body.assets[key] !== assets[key])) {
      throw new Error("GitHub Release asset URLs are missing or invalid");
    }
    const scene = await env.BLENDER_KV.get("scenes/" + jobId);
    if (!scene) throw new Error("Saved scene plan is missing");
    const sourceModel = body.sourceModel && typeof body.sourceModel === "object" ? {
      source: String(body.sourceModel.source || "").slice(0,100),
      title: String(body.sourceModel.title || "").slice(0,180),
      assetPage: typeof body.sourceModel.assetPage === "string" && body.sourceModel.assetPage.startsWith("https://") ? body.sourceModel.assetPage : "",
      license: String(body.sourceModel.license || "").slice(0,180),
      matchScore: Number.isFinite(Number(body.sourceModel.matchScore)) ? Math.max(0,Math.min(1,Number(body.sourceModel.matchScore))) : null,
      format: String(body.sourceModel.format || "").slice(0,12),
      sourceProvider: String(body.sourceModel.sourceProvider || "").slice(0,40),
      sourceNote: String(body.sourceModel.sourceNote || "").slice(0,240)
    } : null;
    const prefix = "projects/" + job.projectId + "/";
    await Promise.all([
      env.BLENDER_KV.put(prefix + "assets.json", JSON.stringify(assets), { expirationTtl: 60 * 60 * 24 * 30 }),
      env.BLENDER_KV.put(prefix + "scene.json", JSON.stringify(scene), { expirationTtl: 60 * 60 * 24 * 30 })
    ]);
    await writeJob(env, { ...job, status: "complete", sourceModel, releaseTag: expectedTag, completedAt: new Date().toISOString() });
    if(job.uploadedModel?.uploadId){
      const uploadPrefix="model-uploads/"+job.uploadedModel.uploadId+"/";
      try {
        await Promise.all([...Array(job.uploadedModel.chunkCount).keys()].map(index=>env.BLENDER_KV.delete(uploadPrefix+"chunk-"+String(index).padStart(4,"0"))));
        await env.BLENDER_KV.delete(uploadPrefix+"meta.json");
      } catch(cleanupError) { console.warn("Temporary source-model cleanup deferred to expiry",cleanupError); }
    }
    return json({ ok: true, status: "complete", storage: "github-releases" });
  } catch (error) {
    console.error("Could not finalize GitHub Release project", error);
    return json({ error: { message: error.message || "Could not save render" } }, 400);
  }
}
async function internalFailed(request, env, jobId) {
  if (!internalJobAuthorized(request, jobId)) return json({ error: { message: "Unauthorized runner" } }, 401);
  const job = await readJob(env, jobId);
  if (!job) return json({ error: { message: "Job not found" } }, 404);
  let body = {};
  try { body = await request.json(); } catch {}
  await writeJob(env, { ...job, status: "failed", error: String(body.error || "Blender render failed").slice(0, 500) });
  return json({ ok: true });
}

export class BlenderPlanningWorkflow extends WorkflowEntrypoint {
  async run(event, step) {
    const jobId=event.payload?.jobId;
    if(typeof jobId!=="string"||!/^[0-9a-f-]{36}$/i.test(jobId)) throw new Error("Invalid Blender planning job ID");
    try {
      const prepared=await step.do("prepare-reference-photos-and-geometry-plan",{
        timeout:"15 minutes",
        retries:{limit:2,delay:"10 seconds",backoff:"exponential"}
      },async()=>{
        const job=await readJob(this.env,jobId);
        if(!job) throw new Error("Blender planning job not found");
        const existing=await this.env.BLENDER_KV.get("projects/"+job.projectId+"/scene.json","json");
        return await buildAndSaveBlenderPlan(this.env,job,job.prompt,existing,job.palette||normalizePalette(null));
      });
      await step.do("dispatch-blender-render",{
        timeout:"2 minutes",
        retries:{limit:1,delay:"10 seconds",backoff:"exponential"}
      },async()=>{
        await dispatchBlenderRender(this.env,jobId);
        return {dispatched:true};
      });
      return {jobId,status:"queued",title:prepared.title};
    } catch(error) {
      const job=await readJob(this.env,jobId);
      const detail=String(error?.message||error||"Background 3D planning failed").replace(/Bearer\\s+\\S+/gi,"Bearer [redacted]").slice(0,500);
      if(job&&job.status!=="complete") await writeJob(this.env,{...job,status:"failed",error:detail,updatedAt:new Date().toISOString()});
      console.error("Blender planning workflow failed:",jobId,detail);
      throw error;
    }
  }
}

export default {async fetch(request,env,ctx){const url=new URL(request.url);if(request.method==="OPTIONS")return new Response(null,{status:204,headers:corsHeaders});if(request.method==="GET"&&(url.pathname==="/"||url.pathname==="/playground"))return playground();if(request.method==="GET"&&url.pathname==="/health")return json({ok:true,service:"Corner Bot AI API"});
if(request.method==="GET"&&url.pathname==="/modeling")return modelPage();
if(request.method==="POST"&&url.pathname==="/v1/3d/search")return searchPublicModels(request);
if(request.method==="POST"&&url.pathname==="/v1/3d/uploads")return uploadSourceModel(request,env);
if(request.method==="POST"&&url.pathname==="/v1/3d/jobs")return createBlenderJob(request,env,ctx);
const jobRoute=url.pathname.match(/^\/v1\/3d\/jobs\/([^/]+)$/);
if(request.method==="GET"&&jobRoute)return publicJob(request,env,jobRoute[1]);
const assetRoute=url.pathname.match(/^\/v1\/3d\/projects\/([^/]+)\/(preview|blend|gltf)$/);
if(request.method==="GET"&&assetRoute)return projectAsset(request,env,assetRoute[1],assetRoute[2]);
const internalRoute=url.pathname.match(/^\/internal\/blender\/jobs\/([^/]+)\/(scene|result|failed|upload)$/);
if(internalRoute){
 const jobId=internalRoute[1],action=internalRoute[2];
 if(request.method==="GET"&&action==="scene")return internalScene(request,env,jobId);
 if(request.method==="GET"&&action==="upload")return internalUploadedModel(request,env,jobId);
 if(request.method==="POST"&&action==="result")return internalResult(request,env,jobId);
 if(request.method==="POST"&&action==="failed")return internalFailed(request,env,jobId);
}
if(request.method!=="POST"||url.pathname!=="/v1/chat/completions")return json({error:{message:"Not found"}},404);const contentLength=Number(request.headers.get("content-length")||"0");if(contentLength>64000)return json({error:{message:"Request is too large"}},413);let body;try{body=await request.json();}catch{return json({error:{message:"Request body must be valid JSON"}},400);}if(!Array.isArray(body.messages)||body.messages.length===0||body.messages.length>30)return json({error:{message:"messages must be a non-empty array with at most 30 items"}},400);const messages=[];for(const item of body.messages.slice(-12)){if(!item||(item.role!=="user"&&item.role!=="assistant")||typeof item.content!=="string"||item.content.trim().length===0||item.content.length>12000)return json({error:{message:"Each message needs a valid user/assistant role and content under 12,000 characters"}},400);messages.push({role:item.role,content:item.content.trim()});}const maxTokens=typeof body.max_tokens==="number"?Math.min(Math.max(Math.floor(body.max_tokens),1),512):384;const temperature=typeof body.temperature==="number"?Math.min(Math.max(body.temperature,0),1.5):0.7;if(body.stream===true){try{const modelStream=await env.AI.run(MODEL_ID,{messages:[{role:"system",content:SYSTEM_PROMPT},...messages],max_tokens:maxTokens,temperature,stream:true});return new Response(modelStream,{headers:{...corsHeaders,"content-type":"text/event-stream; charset=utf-8","cache-control":"no-cache, no-transform","x-accel-buffering":"no"}});}catch(error){console.error("Workers AI streaming inference failed",error);return json({error:{message:"AI streaming inference failed. Check the Workers AI binding and model availability."}},502);}}try{const result=await env.AI.run(MODEL_ID,{messages:[{role:"system",content:SYSTEM_PROMPT},...messages],max_tokens:maxTokens,temperature});const answer=result.response?.trim().replace(/haber62828/gi,"hacer62828");if(!answer)return json({error:{message:"The model returned an empty response"}},502);return json({id:crypto.randomUUID(),object:"cornerbot.chat.completion",model:"Corner Bot AI",choices:[{index:0,message:{role:"assistant",content:answer},finish_reason:"stop"}],usage:result.usage??null});}catch(error){console.error("Workers AI inference failed",error);return json({error:{message:"AI inference failed. Check the Workers AI binding and model availability."}},502);}}};