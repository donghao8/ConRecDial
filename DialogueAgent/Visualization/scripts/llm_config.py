"""User-controlled model settings. API secrets never enter the public settings dict."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import secrets
import tempfile
import threading
import tomllib

from . import HERE
from .provider import ProviderError, validate_endpoint, invoke

try:
    import win32crypt
except ImportError:
    win32crypt = None

ROOT = HERE / "config"
DEFAULTS = dict(enabled=False, protocol="chat", base_url="https://api.openai.com/v1",
                model="", temperature=None, max_tokens=2048, timeout=60)
KEY_ENV = "DIALOGUEAGENT_LLM_API_KEY"


def _validated(raw):
    cfg = {name:raw.get(name, default) for name, default in DEFAULTS.items()}
    if not isinstance(cfg["enabled"], bool) or cfg["protocol"] not in ("chat", "responses", "anthropic"):
        raise ValueError("Select a supported protocol and check whether the model is enabled.")
    for name in ("base_url", "model"):
        if not isinstance(cfg[name], str) or len(cfg[name]) > 512 or not cfg[name].isprintable() and cfg[name]:
            raise ValueError("Check the endpoint URL and model name.")
        cfg[name] = cfg[name].strip()
    validate_endpoint(cfg["protocol"], cfg["base_url"])
    if cfg["enabled"] and not cfg["model"]:
        raise ValueError("Enter a model name.")
    for name, low, high, title in (("max_tokens", 256, 65536, "Maximum output tokens"), ("timeout", 5, 300, "Timeout in seconds")):
        if type(cfg[name]) is not int or not low <= cfg[name] <= high:
            raise ValueError(f"{title} must be an integer from {low} to {high}.")
    temp = cfg["temperature"]
    upper = 1 if cfg["protocol"] == "anthropic" else 2
    if temp is not None and (type(temp) not in (float, int) or not 0 <= temp <= upper):
        raise ValueError(f"Leave the temperature blank or enter a value between 0 and {upper}.")
    return cfg


def _binding(cfg):
    # A protocol or endpoint change must not forward a previously saved secret.
    return (cfg["protocol"] + "|" + validate_endpoint(cfg["protocol"], cfg["base_url"])).encode()


def _check_key(key):
    if not isinstance(key, str) or len(key) > 4096 or any(not 33 <= ord(c) <= 126 for c in key):
        raise ValueError("Invalid API key. Check for spaces or line breaks.")
    return key


class Settings:
    def __init__(self, root=ROOT):
        self.file = Path(root) / "llm.local.toml"
        self.lock = threading.RLock()
        self.rev = secrets.token_hex(12)
        self.key = self.encrypted = self.notice = ""
        self.key_mode = "none"
        self.cfg = DEFAULTS.copy()
        try:
            path = self.file if self.file.is_file() else Path(root) / "llm.toml"
            raw = tomllib.loads(path.read_text(encoding="utf-8-sig"))
            self.cfg = _validated(raw)
            how = raw.get("key_mode", "none")
            if how == "windows":
                if not win32crypt:
                    raise ValueError()
                self.encrypted = raw["protected_key"]
                encrypted = base64.b64decode(self.encrypted, validate=True)
                self.key = _check_key(win32crypt.CryptUnprotectData(encrypted, _binding(self.cfg), None, None, 1)[1].decode())
                self.key_mode = how
            elif how == "environment":
                self.key = _check_key(os.environ.get(KEY_ENV, ""))
                self.key_mode = how
                if not self.key:
                    self.cfg["enabled"] = False
                    self.notice = "The model is disabled because DIALOGUEAGENT_LLM_API_KEY is unset."
            elif how == "session":
                self.cfg["enabled"] = False
                self.notice = "The server restarted. Reenter your API key for this session."
            elif how != "none":
                raise ValueError()
        except Exception:
            self.cfg["enabled"] = False
            self.notice = "Could not read the local settings or API key. Check the TOML file in config or enter your settings again."

    def public(self):
        with self.lock:
            return dict(self.cfg, has_key=bool(self.key), key_mode=self.key_mode, revision=self.rev,
                        can_remember=bool(win32crypt), notice=self.notice)

    def _candidate(self, raw):
        if not isinstance(raw, dict) or raw.get("revision") != self.rev:
            raise ValueError("The settings changed. Reopen the model settings.")
        cfg = _validated(raw)
        key = _check_key(raw.get("api_key", ""))
        mode = "windows" if raw.get("remember") is True else "session"
        if not key:
            if raw.get("clear_key") is True:
                mode = "none"
            elif _binding(cfg) != _binding(self.cfg):
                if self.key:
                    raise ValueError("The endpoint or protocol changed. Enter a new API key or clear the saved key.")
                mode = "none"
            else:
                key, mode = self.key, self.key_mode
        if key and (key in cfg["base_url"] or key in cfg["model"]):
            raise ValueError("Enter the API key only in the API key field.")
        return cfg, key, mode

    def probe(self, raw):
        with self.lock:
            cfg, key, _ = self._candidate(raw)
        if not cfg["model"]:
            raise ValueError("Enter a model name first.")
        invoke(dict(cfg, api_key=key), "This is a connectivity check.",
               "Reply with OK only.", probe=True)
        return {"message":"Connection successful. The model responded."}

    def save(self, raw):
        with self.lock:
            cfg, key, how = self._candidate(raw)
            if cfg["enabled"] and not key:
                from urllib.parse import urlsplit
                import ipaddress
                host = urlsplit(cfg["base_url"]).hostname
                try:
                    local = ipaddress.ip_address(host).is_loopback
                except ValueError:
                    local = host == "localhost"
                if not local:
                    raise ValueError("Enter an API key before enabling a remote model.")
            stored = dict(cfg, key_mode=how)
            if how == "windows":
                if not win32crypt:
                    raise ValueError("This computer cannot save the API key. Use the key for this session only.")
                try:
                    protected = win32crypt.CryptProtectData(key.encode(), "DialogueAgent",
                                                            _binding(cfg), None, None, 1)
                    stored["protected_key"] = base64.b64encode(protected).decode()
                except Exception:
                    raise ValueError("Could not protect the API key. Turn off key storage and try again.") from None
            text = "# Local overrides. Do not share this file.\n" + "".join(
                f"{k} = {json.dumps(v,ensure_ascii=False)}\n" for k,v in stored.items() if v is not None)
            with tempfile.NamedTemporaryFile("w", dir=self.file.parent, delete=False,
                                             encoding="utf-8", prefix=".llm-", suffix=".tmp") as tmp:
                tmp.write(text)
            try:
                os.replace(tmp.name, self.file)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
            self.cfg, self.key, self.key_mode = cfg, key, how
            self.rev, self.notice = secrets.token_hex(12), ""
            return self.public()

    def for_generation(self, revision):
        with self.lock:
            if not self.cfg["enabled"] or self.rev != revision:
                raise ValueError("The model settings changed. Refresh the page before starting another simulation.")
            return dict(self.cfg, api_key=self.key)


def add_language(data, cfg):
    """Preserve the reference and all V2.12 decisions if the text layer fails."""
    from .llm_text import realize
    result = {**data, "llm":{"model":cfg["model"], "used":False}}
    try:
        phrased = realize(data, cfg, invoke)
        if cfg["api_key"] and any(cfg["api_key"] in t["text"] for t in phrased):
            raise ValueError()
        result.update(reference_turns=data["turns"], turns=phrased)
        result["llm"]["used"] = True
    except ProviderError as exc:
        result["llm"]["warning"] = str(exc)
    except ValueError:
        result["llm"]["warning"] = "The model output failed the dialogue structure or factual consistency checks."
    except Exception:
        result["llm"]["warning"] = "The external model request did not complete."
    return result
