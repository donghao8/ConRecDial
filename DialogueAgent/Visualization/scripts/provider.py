"""One non-streaming request to the model endpoint selected by the user."""
from __future__ import annotations

from contextlib import closing
import http.client as http
import ipaddress
import json
import math
import re
import ssl
from urllib.parse import urlsplit


class ProviderError(Exception):
    """Messages are safe for the UI. Never quote a URL, header or response body."""


_ROUTES = {"chat": "/chat/completions", "responses": "/responses", "anthropic": "/messages"}
_MAX_BYTES = 4 * 1024 * 1024


def _local(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_endpoint(protocol: str, base_url: str) -> str:
    """Accept a root, a versioned/custom prefix, or the full matching URL."""
    if not isinstance(protocol, str) or protocol not in _ROUTES:
        raise ProviderError("Choose a supported model protocol.")
    if not isinstance(base_url, str):
        raise ProviderError("Enter the model endpoint URL.")
    url = base_url.strip()
    if any(c in url for c in ("?", "#", "\\")) or not re.fullmatch(r"[!-~]+", url):
        raise ProviderError("Use an encoded URL without a query string, fragment, backslash or whitespace.")
    try:
        parsed = urlsplit(url)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise ProviderError("Invalid model endpoint or port.") from None
    if parsed.scheme not in ("http", "https") or not host or port == 0:
        raise ProviderError("Enter a complete HTTPS URL or a local HTTP URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ProviderError("Remove the username and password from the URL. Enter the API key separately.")
    authority = f"[{host}]" if ":" in host else host
    if port is not None:
        authority += f":{port}"
    if parsed.netloc.lower() != authority or not re.fullmatch(r"[a-z0-9_.:-]+", host):
        raise ProviderError("Invalid host or port for the model endpoint.")
    if parsed.scheme == "http" and not _local(host):
        raise ProviderError("HTTP is only available on loopback addresses. Use HTTPS for remote models.")
    path = parsed.path.rstrip("/") or "/v1"
    route = _ROUTES[protocol]
    if not path.endswith(route):
        if path.endswith(tuple(_ROUTES.values())):
            raise ProviderError("The endpoint path does not match the selected protocol. Check the protocol or enter the base URL.")
        path += route
    return f"{parsed.scheme}://{authority}{path}"


def _request(config, endpoint, system, prompt, probe):
    protocol = config["protocol"]
    model = config.get("model")
    key = config.get("api_key") or ""
    if not isinstance(model, str) or not model.strip():
        raise ProviderError("Enter a model name.")
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]*", key):
        raise ProviderError("Invalid API key. Check for spaces or line breaks.")
    if not key and not _local(endpoint.hostname):
        raise ProviderError("Enter an API key to use a remote model.")
    limit = config.get("max_tokens", 512)
    if type(limit) is not int or limit < 1:
        raise ProviderError("Enter a positive integer for maximum output tokens.")
    if probe:
        limit = min(limit, 64)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    body = {"model": model.strip()}
    temp = config.get("temperature")
    if temp is not None:
        if type(temp) not in (int, float) or not 0 <= temp <= 2 or not math.isfinite(temp):
            raise ProviderError("Leave the temperature blank or enter a value between 0 and 2.")
        body["temperature"] = temp
    user = {"role": "user", "content": prompt}
    if protocol == "anthropic":
        headers["anthropic-version"] = "2023-06-01"
        if key:
            headers["x-api-key"] = key
        body.update(system=system, messages=[user], max_tokens=limit)
    else:
        if key:
            headers["Authorization"] = f"Bearer {key}"
        if protocol == "responses":
            body.update(instructions=system, input=prompt, max_output_tokens=limit, store=False)
        else:
            body["messages"] = [{"role": "system", "content": system}, user]
            field = "max_completion_tokens" if endpoint.hostname == "api.openai.com" else "max_tokens"
            body[field] = limit
    return headers, json.dumps(body, ensure_ascii=False).encode("utf-8")


def _http_error(status):
    if 300 <= status < 400:
        return "The model service requested a redirect. Enter the final endpoint URL."
    if status in (401, 403):
        return "The model service denied access. Check the API key and model permissions."
    if status == 404:
        return "The model or endpoint was not found. Check the URL, protocol and model name."
    if status in (408, 504):
        return "The model service timed out. Try again later."
    if status == 429:
        return "The model service reached a request limit. Check your quota or try again later."
    if status >= 500:
        return "The model service is temporarily unavailable. Try again later."
    return "The model service rejected the request. Check the protocol, model name, temperature and maximum output tokens."


def _text(blocks, kind):
    if not isinstance(blocks, list):
        return ""
    return "".join(
        b["text"] for b in blocks
        if isinstance(b, dict) and b.get("type") == kind and isinstance(b.get("text"), str)
    )


def _extract(protocol, payload):
    if not isinstance(payload, dict) or payload.get("error"):
        raise ProviderError("The model service returned an unexpected response. Check the model settings and permissions.")
    if protocol == "anthropic":
        return _text(payload.get("content"), "text")
    if protocol == "responses":
        text = payload.get("output_text")
        if isinstance(text, str) and text.strip():
            return text
        return "\n".join(
            _text(item.get("content"), "output_text") for item in (payload.get("output") or [])
            if isinstance(item, dict) and item.get("type") == "message"
        )
    choice = payload["choices"][0]["message"]["content"]
    return choice if isinstance(choice, str) else _text(choice, "text")


def invoke(config: dict, system: str, prompt: str, *, probe=False) -> str:
    """Send only the caller's prompt and generation options. Never follow redirects."""
    protocol = config.get("protocol")
    endpoint = urlsplit(validate_endpoint(protocol, config.get("base_url")))
    timeout = config.get("timeout", 60)
    if type(timeout) is not int or timeout < 1:
        raise ProviderError("Enter the timeout in seconds as a positive integer.")
    connection = http.HTTPSConnection if endpoint.scheme == "https" else http.HTTPConnection
    try:
        headers, data = _request(config, endpoint, system, prompt, probe)
        with closing(connection(endpoint.hostname, endpoint.port, timeout=timeout)) as conn:
            conn.request("POST", endpoint.path, body=data, headers=headers)
            with conn.getresponse() as response:
                if not 200 <= response.status < 300:
                    raise ProviderError(_http_error(response.status))
                raw = response.read(_MAX_BYTES + 1)
    except TimeoutError:
        raise ProviderError("The model request timed out. Try again later or increase the timeout.") from None
    except ssl.SSLError:
        raise ProviderError("Could not establish a trusted HTTPS connection. Check the certificate and endpoint URL.") from None
    except (OSError, http.HTTPException, UnicodeError, ValueError, OverflowError):
        raise ProviderError("Could not reach the model. Check the endpoint URL, port and network connection.") from None
    if len(raw) > _MAX_BYTES:
        raise ProviderError("The model response was too large. Lower the maximum output tokens.")
    try:
        text = _extract(protocol, json.loads(raw)).strip()
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise ProviderError("The response format does not match the selected protocol.") from None
    if not text:
        raise ProviderError("The model returned no displayable text. Check the model and output length limit.")
    return text
