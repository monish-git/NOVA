
import datetime
import platform
import subprocess
import webbrowser
import os
import json
from urllib.parse import quote_plus, urlparse, parse_qs
from urllib.request import Request, urlopen
from html.parser import HTMLParser

import psutil

from ..db import save_note, get_notes, log_action


APP_ALLOWLIST = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "settings": ["explorer.exe", "ms-settings:"],
    "vscode": ["code"],
    "visual studio code": ["code"],
    "chrome": ["cmd.exe", "/c", "start", "", "chrome"],
    "edge": ["cmd.exe", "/c", "start", "", "msedge"],
    "file explorer": ["explorer.exe"],
    "explorer": ["explorer.exe"]
}


class SearchResultParser(HTMLParser):
    """Extract real result titles, links and descriptions."""

    def __init__(self):
        super().__init__()
        self.results = []
        self.current = None
        self.target = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "a" and "result__a" in attrs.get("class", ""):
            self.current = {
                "title": "",
                "url": attrs.get("href", ""),
                "description": ""
            }
            self.target = "title"

        elif tag == "a" and "result__snippet" in attrs.get("class", ""):
            if self.current:
                self.target = "description"

    def handle_data(self, data):
        if self.current and self.target:
            self.current[self.target] += data

    def handle_endtag(self, tag):
        if tag == "a" and self.current:
            if self.target == "title":
                self.target = None
            elif self.target == "description":
                self.target = None
                self.results.append(self.current)
                self.current = None


def web_search_results(query):
    """Retrieve genuine search results without an API key."""

    url = "https://html.duckduckgo.com/html/?q=" + quote_plus(query)

    request = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 Chrome/120 Safari/537.36"
        }
    )

    with urlopen(request, timeout=15) as response:
        html = response.read().decode("utf-8", errors="replace")

    parser = SearchResultParser()
    parser.feed(html)

    results = []

    for item in parser.results:
        link = item["url"]

        # Resolve DuckDuckGo redirect links.
        parsed = urlparse(link)

        if "duckduckgo.com" in parsed.netloc:
            redirect = parse_qs(parsed.query).get("uddg")
            if redirect:
                link = redirect[0]

        if not link.startswith(("http://", "https://")):
            continue

        title = " ".join(item["title"].split())
        description = " ".join(item["description"].split())

        if title:
            results.append({
                "title": title,
                "url": link,
                "description": description
            })

        if len(results) >= 5:
            break

    return results


def execute_tool(name, args):

    if name == "get_time":
        return {
            "ok": True,
            "result": datetime.datetime.now().astimezone().strftime(
                "%A, %d %B %Y, %I:%M %p %Z"
            )
        }

    if name == "system_info":
        battery = psutil.sensors_battery()
        memory = psutil.virtual_memory()

        return {
            "ok": True,
            "result": {
                "computer": platform.node(),
                "os": platform.platform(),
                "cpu_percent": psutil.cpu_percent(interval=0.15),
                "ram_percent": memory.percent,
                "ram_gb": round(memory.total / 1024**3, 1),
                "disk_percent": psutil.disk_usage(
                    "C:\\" if platform.system() == "Windows" else "/"
                ).percent,
                "battery_percent": battery.percent if battery else None
            }
        }

    if name == "open_app":
        app = str(args.get("name", "")).strip().lower()
        command = APP_ALLOWLIST.get(app)

        if not command:
            return {
                "ok": False,
                "result": f"'{app}' is not in NOVA's safe application allowlist."
            }

        try:
            if app == "settings":
                os.startfile("ms-settings:")
            elif platform.system() == "Windows":
                subprocess.Popen(
                    command,
                    creationflags=getattr(
                        subprocess, "CREATE_NEW_PROCESS_GROUP", 0
                    )
                )
            else:
                subprocess.Popen(command)

            log_action(name, app, "executed")

            return {"ok": True, "result": f"Opened {app}."}

        except Exception as error:
            log_action(name, app, f"failed: {error}")
            return {"ok": False, "result": f"Could not open {app}: {error}"}

    if name == "web_search":
        query = str(args.get("query", "")).strip()

        if not query or len(query) > 500:
            return {
                "ok": False,
                "result": "Please provide a valid search query."
            }

        try:
            results = web_search_results(query)

            if not results:
                return {
                    "ok": False,
                    "result": "No search results were retrieved. Try another query."
                }

            log_action(name, query, "retrieved")

            return {
                "ok": True,
                "result": {
                    "query": query,
                    "source": "DuckDuckGo",
                    "results": results
                }
            }

        except Exception as error:
            return {
                "ok": False,
                "result": f"Web search failed: {str(error)[:200]}"
            }

    if name == "save_note":
        body = str(args.get("text", "")).strip()

        if not body or len(body) > 4000:
            return {
                "ok": False,
                "result": "Note must contain 1–4000 characters."
            }

        note_id = save_note(body)
        log_action(name, f"note_id={note_id}", "executed")

        return {"ok": True, "result": f"Saved note #{note_id}."}

    if name == "list_notes":
        return {"ok": True, "result": get_notes()}

    return {"ok": False, "result": f"Unknown tool: {name}"}
