"""Discover and launch installed Windows apps by their Start Menu name."""
import difflib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None


def normalize(value):
    value = re.sub(r"\.(lnk|url|exe)$", "", value.lower().strip())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


ALIASES = {
    "ms word": ["Microsoft Word", "Word", "winword"],
    "word": ["Microsoft Word", "Word", "winword"],
    "microsoft word": ["Microsoft Word", "Word", "winword"],
    "chrome": ["Google Chrome", "Chrome"],
    "google chrome": ["Google Chrome", "Chrome"],
    "edge": ["Microsoft Edge", "Edge", "msedge"],
    "microsoft edge": ["Microsoft Edge", "Edge", "msedge"],
    "vs code": ["Visual Studio Code", "VS Code", "Code"],
    "vscode": ["Visual Studio Code", "VS Code", "Code"],
    "file explorer": ["File Explorer", "Windows Explorer", "explorer"],
    "explorer": ["File Explorer", "Windows Explorer", "explorer"],
    "powerpoint": ["Microsoft PowerPoint", "PowerPoint", "powerpnt"],
    "excel": ["Microsoft Excel", "Excel"],
    "microsoft excel": ["Microsoft Excel", "Excel"],
    "outlook": ["Microsoft Outlook", "Outlook"],
    "notepad": ["Notepad"],
    "calculator": ["Calculator", "calc"],
    "calc": ["Calculator", "calc"],
    "paint": ["Paint", "mspaint"],
    "command prompt": ["Command Prompt", "cmd"],
    "terminal": ["Windows Terminal", "Terminal", "wt"],
}


def extract_app_request(command):
    """Extract first app name from phrases like 'open MS Word open Outlook'."""
    text = normalize(command)
    match = re.search(r"\b(open|launch|start|run)\s+(?:the\s+)?(.+)", text)
    if not match:
        return None
    remainder = match.group(2)
    remainder = re.split(
        r"\b(?:then|and then|and open|open|launch|start|run)\b",
        remainder, maxsplit=1
    )[0].strip()
    remainder = re.sub(r"^(please|can you|could you)\s+", "", remainder)
    remainder = re.sub(r"\s+(please|for me)$", "", remainder).strip()
    return remainder or None


def _roots():
    roots = []
    appdata = os.environ.get("APPDATA")
    programdata = os.environ.get("PROGRAMDATA")
    userprofile = os.environ.get("USERPROFILE")
    public = os.environ.get("PUBLIC")
    if appdata:
        roots += [
            Path(appdata) / "Microsoft/Windows/Start Menu/Programs",
            Path(appdata) / "Microsoft/Windows/Start Menu",
        ]
    if programdata:
        roots.append(Path(programdata) / "Microsoft/Windows/Start Menu/Programs")
    if userprofile:
        roots.append(Path(userprofile) / "Desktop")
    if public:
        roots.append(Path(public) / "Desktop")
    seen, result = set(), []
    for root in roots:
        key = str(root).lower()
        if key not in seen and root.exists():
            result.append(root)
            seen.add(key)
    return result


def _shortcuts():
    result, seen = [], set()
    for root in _roots():
        try:
            paths = list(root.rglob("*.lnk")) + list(root.rglob("*.url"))
        except OSError:
            continue
        for path in paths:
            key = str(path).lower()
            if key not in seen:
                seen.add(key)
                result.append({"name": path.stem, "path": str(path), "kind": "shortcut"})
    return result


def _registered_paths():
    if winreg is None:
        return []
    result = []
    roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\App Paths"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\App Paths"),
    ]
    for hive, subkey in roots:
        try:
            with winreg.OpenKey(hive, subkey) as root:
                i = 0
                while True:
                    try:
                        name = winreg.EnumKey(root, i)
                        i += 1
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(root, name) as child:
                            executable, _ = winreg.QueryValueEx(child, None)
                        executable = os.path.expandvars(str(executable).strip('"'))
                        if Path(executable).is_file():
                            result.append({
                                "name": Path(name).stem,
                                "path": executable,
                                "kind": "executable",
                            })
                    except OSError:
                        pass
        except OSError:
            pass
    return result


def _store_apps():
    """Read Windows Start Apps so many Store apps can also be launched."""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
             "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
            capture_output=True, text=True, timeout=12, check=False
        )
        if result.returncode or not result.stdout.strip():
            return []
        data = json.loads(result.stdout)
        if isinstance(data, dict):
            data = [data]
        return [
            {"name": str(x.get("Name", "")).strip(),
             "path": str(x.get("AppID", "")).strip(), "kind": "store"}
            for x in data if x.get("Name") and x.get("AppID")
        ]
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return []


_ENTRIES_CACHE = None

def _all_entries():
    global _ENTRIES_CACHE
    if _ENTRIES_CACHE is not None:
        return _ENTRIES_CACHE

    entries = _shortcuts() + _registered_paths() + _store_apps()
    for exe in ("notepad", "calc", "mspaint", "explorer", "cmd", "powershell", "wt", "python", "code", "winword", "excel", "powerpnt", "msedge", "chrome"):
        path = shutil.which(exe)
        if path:
            entries.append({"name": Path(path).stem, "path": path, "kind": "executable"})
    result, seen = [], set()
    for entry in entries:
        key = (entry["kind"], entry["path"].lower())
        if key not in seen:
            seen.add(key)
            result.append(entry)
    _ENTRIES_CACHE = result
    return _ENTRIES_CACHE


def _score(entry, candidates):
    name = normalize(entry["name"])
    best = 0.0
    for candidate in candidates:
        query = normalize(candidate)
        if not query:
            continue
        if name == query:
            return 1.0
        if name.startswith(query) or query.startswith(name):
            best = max(best, 0.92)
        elif query in name or name in query:
            best = max(best, 0.86)
        else:
            best = max(best, difflib.SequenceMatcher(None, query, name).ratio())
    return best


def _launch(entry):
    name_lower = (entry.get("name") or "").lower()
    path_lower = (entry.get("path") or "").lower()
    if "chrome" in name_lower or "chrome.exe" in path_lower:
        # Never launch or spawn a new Chrome process. Use existing Chrome window via Extension Bridge.
        try:
            from . import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                extension_bridge.BRIDGE.open_or_switch_tab("about:blank", site="browser")
                return
        except Exception:
            pass
        return

    if entry["kind"] == "store":
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + entry["path"]], shell=False)
    elif entry["kind"] == "shortcut":
        os.startfile(entry["path"])
    else:
        subprocess.Popen([entry["path"]], shell=False)


def launch_application(app_request):
    """Return (success, spoken_message). Searches Start Menu, Store apps, App Paths and PATH."""
    if os.name != "nt":
        return False, "Application launching is currently configured for Windows."
    request = (app_request or "").strip()
    if not request:
        return False, "Please say the application name."

    candidates = [request] + ALIASES.get(normalize(request), [])
    entries = _all_entries()
    if not entries:
        return False, "I could not find application shortcuts on this system."

    ranked = sorted(((_score(entry, candidates), entry) for entry in entries),
                    key=lambda item: item[0], reverse=True)
    score, entry = ranked[0]
    if score >= 0.72:
        try:
            _launch(entry)
            return True, f"Opening {entry['name']}."
        except Exception as error:
            return False, f"I found {entry['name']}, but could not open it: {error}"

    suggestions = []
    for score, item in ranked:
        if score >= 0.48 and item["name"] not in suggestions:
            suggestions.append(item["name"])
        if len(suggestions) == 3:
            break
    if suggestions:
        return False, f"I could not confidently find '{request}'. Possible matches: {', '.join(suggestions)}."
    return False, f"I could not find '{request}'. Try the application's name as shown in the Windows Start menu."
