import httpx
from .config import LLAMA_BASE_URL,LLAMA_MODEL
SYSTEM="""You are NOVA, a concise local-first Windows assistant powered by IBM Granite. Answer ordinary questions directly. Calculate arithmetic directly; do not search for math. Use tools only for requested actions. Never output JSON or claim an action succeeded unless the tool result confirms it. Never execute arbitrary shell commands or request cloud API keys."""
TOOLS=[
{"type":"function","function":{"name":"get_time","description":"Get local date and time.","parameters":{"type":"object","properties":{},"required":[]}}},
{"type":"function","function":{"name":"system_info","description":"Get CPU, RAM, disk and battery information.","parameters":{"type":"object","properties":{},"required":[]}}},
{"type":"function","function":{"name":"open_app","description":"Open an allowlisted Windows application.","parameters":{"type":"object","properties":{"name":{"type":"string"}},"required":["name"]}}},
{"type":"function","function":{"name":"web_search","description":"Open browser search results when explicitly requested.","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}}},
{"type":"function","function":{"name":"save_note","description":"Save a note to local NOVA memory.","parameters":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}}},
{"type":"function","function":{"name":"list_notes","description":"List local notes.","parameters":{"type":"object","properties":{},"required":[]}}}]
async def _models(c):
 r=await c.get(f"{LLAMA_BASE_URL}/v1/models");r.raise_for_status();return r.json().get("data",[])
async def chat(messages):
 async with httpx.AsyncClient(timeout=httpx.Timeout(180,connect=4)) as c:
  models=await _models(c)
  if not models:raise RuntimeError("No model is loaded in LM Studio.")
  payload={"model":LLAMA_MODEL or models[0].get("id"),"messages":[{"role":"system","content":SYSTEM},*messages],"tools":TOOLS,"tool_choice":"auto","stream":False,"temperature":0.25,"max_tokens":700}
  r=await c.post(f"{LLAMA_BASE_URL}/v1/chat/completions",json=payload);r.raise_for_status()
  choices=r.json().get("choices") or []
  if not choices:raise RuntimeError("Local model returned no response.")
  return choices[0].get("message",{})
async def status():
 async with httpx.AsyncClient(timeout=httpx.Timeout(4,connect=1.5)) as c:
  models=await _models(c)
  return {"online":bool(models),"models":[m.get("id","local-model") for m in models],"selected_model":LLAMA_MODEL or (models[0].get("id") if models else "No model loaded"),"runtime":"LM Studio local server","inference":"CPU recommended"}
