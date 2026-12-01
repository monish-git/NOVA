
import json
import uuid
import re
import logging
import operator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import LLAMA_MODEL, NOVA_NAME
from .db import init_db, get_notes, save_note, get_activity
from .llama_client import chat as local_chat, status as local_status
from .tools.registry import execute_tool


logging.basicConfig(level=logging.INFO)
log = logging.getLogger("nova")

app = FastAPI(
    title="NOVA Local Assistant",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "file://"
    ],
    allow_methods=["*"],
    allow_headers=["*"]
)


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class NoteRequest(BaseModel):
    text: str


conversations = {}

ALLOWED_TOOLS = {
    "get_time",
    "system_info",
    "open_app",
    "web_search",
    "save_note",
    "list_notes"
}


def _parse_content_tool_calls(content):
    if not isinstance(content, str):
        return []

    candidate = content.strip()

    candidate = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        candidate,
        flags=re.I
    ).strip()

    if not candidate.startswith(("[", "{")):
        match = re.search(
            r"(\[\s*\{.*\}\s*\]|\{\s*\"(?:name|function)\".*\})",
            candidate,
            re.S
        )

        if not match:
            return []

        candidate = match.group(1)

    try:
        payload = json.loads(candidate)
    except Exception:
        return []

    if isinstance(payload, dict):
        payload = [payload]

    if not isinstance(payload, list):
        return []

    calls = []

    for item in payload[:4]:
        if not isinstance(item, dict):
            continue

        fn = (
            item.get("function")
            if isinstance(item.get("function"), dict)
            else item
        )

        name = fn.get("name")
        args = fn.get("arguments", {})

        if name not in ALLOWED_TOOLS:
            continue

        if isinstance(args, str):
            try:
                args = json.loads(args)
            except Exception:
                continue

        if not isinstance(args, dict):
            continue

        calls.append({
            "id": item.get("id") or "nova_" + uuid.uuid4().hex[:10],
            "type": "function",
            "function": {
                "name": name,
                "arguments": json.dumps(args)
            }
        })

    return calls


def _direct_intent(text):
    t = text.lower().strip()

    # Direct web search detection
    search_match = re.search(
        r"\b(?:search|look up)\s+(?:the\s+)?"
        r"(?:web|internet|google)\s+for\s+(.+)",
        t,
        re.I
    )

    if search_match:
        query = search_match.group(1).strip()

        # Remove conversational instructions after the search query
        query = re.split(
            r"\s+and\s+(?:give|show|provide|tell)\s+me\b",
            query,
            maxsplit=1
        )[0]

        query = re.sub(
            r"\s+(?:with\s+links|and\s+links)\s*$",
            "",
            query,
            flags=re.I
        ).strip()

        if query:
            return ("web_search", {"query": query})

    # Direct application launching
    match = re.search(
        r"\b(?:open|launch|start)\s+(?:the\s+)?"
        r"(notepad|calculator|calc|paint|vscode|"
        r"visual studio code|chrome|google chrome|edge|"
        r"microsoft edge|settings|file explorer|explorer)\b",
        t
    )

    if match:
        name = match.group(1)

        return (
            "open_app",
            {
                "name": {
                    "google chrome": "chrome",
                    "microsoft edge": "edge"
                }.get(name, name)
            }
        )

    # Direct arithmetic
    match = re.fullmatch(
        r"\s*(?:what is\s+)?"
        r"(-?\d+(?:\.\d+)?)\s*"
        r"([+\-*/x×])\s*"
        r"(-?\d+(?:\.\d+)?)\s*\??\s*",
        t
    )

    if match:
        a = float(match.group(1))
        b = float(match.group(3))
        op = match.group(2)

        try:
            value = {
                "+": operator.add,
                "-": operator.sub,
                "*": operator.mul,
                "x": operator.mul,
                "×": operator.mul,
                "/": operator.truediv
            }[op](a, b)

            reply = (
                str(int(value))
                if value == int(value)
                else str(value)
            )

            return ("answer", {"reply": reply})

        except ZeroDivisionError:
            return (
                "answer",
                {"reply": "Division by zero is undefined."}
            )

    return None


@app.on_event("startup")
def startup():
    init_db()


@app.get("/api/health")
async def health():
    try:
        model = await local_status()

    except Exception as error:
        model = {
            "online": False,
            "error": str(error)[:200],
            "selected_model": LLAMA_MODEL or "Unknown",
            "runtime": "LM Studio"
        }

    return {
        "ok": True,
        "name": NOVA_NAME,
        "version": "3.0.0",
        "local_model": model
    }


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):

    text = req.message.strip()
    cid = req.conversation_id or str(uuid.uuid4())

    if not text:
        return {
            "reply": "Tell me what you'd like me to do.",
            "conversation_id": cid,
            "tool_results": []
        }

    history = conversations.setdefault(cid, [])

    history.append({
        "role": "user",
        "content": text
    })

    history[:] = history[-18:]

    direct = _direct_intent(text)

    try:

        # Direct arithmetic
        if direct and direct[0] == "answer":

            reply = direct[1]["reply"]

            history.append({
                "role": "assistant",
                "content": reply
            })

            return {
                "reply": reply,
                "conversation_id": cid,
                "tool_results": []
            }

        # Direct application launching
        if direct and direct[0] == "open_app":

            result = execute_tool("open_app", direct[1])

            log.info("Direct tool open_app => %s", result)

            reply = (
                result["result"]
                if result["ok"]
                else "I couldn't open that application: "
                     + str(result["result"])
            )

            history.append({
                "role": "assistant",
                "content": reply
            })

            return {
                "reply": reply,
                "conversation_id": cid,
                "tool_results": [
                    {"name": "open_app", **result}
                ]
            }

        # Direct web search
        if direct and direct[0] == "web_search":

            result = execute_tool(
                "web_search",
                direct[1]
            )

            log.info("Direct tool web_search => %s", result)

            if result.get("ok"):

                data = result.get("result", {})
                items = data.get("results", [])

                lines = [
                    "Here are the real search results for: "
                    + data.get("query", ""),
                    "Search source: "
                    + data.get("source", "Web"),
                    ""
                ]

                for index, item in enumerate(items, 1):

                    lines.append(
                        f"{index}. {item['title']}"
                    )

                    lines.append(item["url"])

                    if item.get("description"):
                        lines.append(item["description"])

                    lines.append("")

                reply = "\n".join(lines)

            else:
                reply = str(
                    result.get("result", "Web search failed.")
                )

            history.append({
                "role": "assistant",
                "content": reply
            })

            return {
                "reply": reply,
                "conversation_id": cid,
                "tool_results": [
                    {"name": "web_search", **result}
                ]
            }

        # Normal local AI conversation
        message = await local_chat(history)

        calls = (
            message.get("tool_calls")
            or _parse_content_tool_calls(
                message.get("content")
            )
        )

        if not calls:

            reply = (
                message.get("content")
                or "I couldn't generate a response."
            )

            history.append({
                "role": "assistant",
                "content": reply
            })

            return {
                "reply": reply,
                "conversation_id": cid,
                "tool_results": []
            }

        # Execute registered tools
        history.append({
            "role": "assistant",
            "content": message.get("content") or "",
            "tool_calls": calls
        })

        results = []

        for call in calls[:4]:

            fn = call.get("function", {})
            name = fn.get("name")
            args = fn.get("arguments") or {}

            if isinstance(args, str):
                args = json.loads(args)

            try:
                result = (
                    execute_tool(name, args)
                    if name in ALLOWED_TOOLS and isinstance(args, dict)
                    else {
                        "ok": False,
                        "result": "Tool not permitted."
                    }
                )

            except Exception as error:
                result = {
                    "ok": False,
                    "result": str(error)[:200]
                }

            log.info("Tool %s => %s", name, result)

            results.append({
                "name": name,
                **result
            })

            history.append({
                "role": "tool",
                "tool_call_id": call.get("id", ""),
                "name": name or "unknown",
                "content": json.dumps(
                    result,
                    ensure_ascii=False
                )
            })

        # Ask local Granite to respond using tool results
        follow = await local_chat(history)

        reply = follow.get("content") or ""

        if _parse_content_tool_calls(reply) or not reply.strip():

            reply = "\n".join(
                f"{item['name']}: "
                f"{item.get('result', 'completed')}"
                for item in results
            )

        if any(not item.get("ok") for item in results):

            reply = (
                "I couldn't complete that action. "
                + "; ".join(
                    str(item["result"])
                    for item in results
                    if not item.get("ok")
                )
            )

        history.append({
            "role": "assistant",
            "content": reply
        })

        return {
            "reply": reply,
            "conversation_id": cid,
            "tool_results": results
        }

    except Exception as error:

        log.exception("Chat failed")

        return {
            "reply": (
                "I couldn't reach the local Granite model. "
                "Check LM Studio at 127.0.0.1:1234. "
                f"Details: {str(error)[:160]}"
            ),
            "conversation_id": cid,
            "tool_results": []
        }


@app.get("/api/memory")
def memory():
    return {
        "items": get_notes()
    }


@app.post("/api/memory")
def add_memory(req: NoteRequest):

    body = req.text.strip()

    if not body or len(body) > 4000:
        return {
            "ok": False,
            "error": "Enter a note up to 4000 characters."
        }

    return {
        "ok": True,
        "id": save_note(body),
        "items": get_notes()
    }


@app.get("/api/activity")
def activity():
    return {
        "items": get_activity()
    }


@app.get("/api/safety")
def safety():
    return {
        "allowlisted_tools": sorted(ALLOWED_TOOLS),
        "arbitrary_shell": False,
        "local_only": True,
        "notes": "Only registered tools can execute."
    }
