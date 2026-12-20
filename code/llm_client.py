from __future__ import annotations
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

@dataclass
class LLMResponse:
    text: str
    usage: dict[str, Any]
    raw_provider: str

class LLMClientError(RuntimeError):
    pass
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

def _num_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default

def _retry_delay(exc: 'urllib.error.HTTPError', attempt: int, body: str) -> float:
    header = ''
    try:
        header = exc.headers.get('Retry-After') or ''
    except Exception:
        header = ''
    if header:
        try:
            return max(0.0, float(header))
        except ValueError:
            pass
    match = re.search('"retryDelay"\\s*:\\s*"(\\d+(?:\\.\\d+)?)s"', body)
    if match:
        return float(match.group(1)) + 0.5
    cap = _num_env('LLM_BACKOFF_CAP', 120.0)
    return min(cap, 2.0 ** attempt)

class _Pacer:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[tuple[float, int]] = []

    def wait(self, tokens: int) -> float:
        rpm = _num_env('LLM_RPM', 0.0)
        tpm = _num_env('LLM_TPM', 0.0)
        window = _num_env('LLM_WINDOW', 60.0)
        if rpm <= 0 and tpm <= 0 or window <= 0:
            return 0.0
        if tpm > 0 and tokens > tpm:
            tokens = int(tpm)
        slept = 0.0
        while True:
            with self._lock:
                now = time.monotonic()
                self._events = [(t, n) for t, n in self._events if now - t < window]
                delay = 0.0
                if rpm > 0 and len(self._events) >= rpm:
                    delay = max(delay, window - (now - self._events[0][0]))
                used = sum((n for _, n in self._events))
                if tpm > 0 and used + tokens > tpm:
                    excess = used + tokens - tpm
                    acc = 0
                    for stamp, size in self._events:
                        acc += size
                        if acc >= excess:
                            delay = max(delay, window - (now - stamp))
                            break
                    if delay <= 0:
                        delay = window
                if delay <= 0:
                    self._events.append((now, tokens))
                    return slept
            pause = min(delay, window) + 0.05
            time.sleep(pause)
            slept += pause
PACER = _Pacer()

class _KeyPool:

    def __init__(self, primary: str | None) -> None:
        raw = os.getenv('GEMINI_API_KEYS', '')
        keys = [part.strip() for part in raw.split(',') if part.strip()]
        if primary and primary not in keys:
            keys.insert(0, primary)
        self._keys = keys
        self._index = 0

    def current(self) -> str | None:
        if not self._keys:
            return None
        return self._keys[self._index]

    def rotate(self) -> str | None:
        if len(self._keys) < 2:
            return None
        self._index = (self._index + 1) % len(self._keys)
        return self._keys[self._index]
_PACERS: dict[str, _Pacer] = {}

def _pacer_for(key: str | None) -> _Pacer:
    if not key:
        return PACER
    pacer = _PACERS.get(key)
    if pacer is None:
        pacer = _PACERS[key] = _Pacer()
    return pacer

class LLMClient:

    def __init__(self, provider: str, model: str, *, api_key: str | None=None, base_url: str | None=None, timeout: int=120, temperature: float=0.0, thinking_level: str | None=None) -> None:
        self.provider = provider
        self.model = model
        self.timeout = timeout
        self.temperature = temperature
        self.thinking_level = thinking_level
        self.api_key = api_key or os.getenv('LLM_API_KEY') or os.getenv('GEMINI_API_KEY')
        self.keys = _KeyPool(self.api_key)
        self.base_url = (base_url or os.getenv('LLM_BASE_URL') or '').rstrip('/')
        if not self.api_key:
            raise LLMClientError('Missing API key. Set LLM_API_KEY (or GEMINI_API_KEY for Gemini) in the environment.')
        if provider == 'openai-compatible' and (not self.base_url):
            raise LLMClientError('Missing base URL. Set LLM_BASE_URL, e.g. the OpenAI-compatible provider API base.')
        if provider not in {'openai-compatible', 'gemini'}:
            raise LLMClientError(f'Unsupported provider: {provider}')

    def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        if self.provider == 'openai-compatible':
            return self._complete_openai_compatible(system_prompt, user_prompt)
        return self._complete_gemini(system_prompt, user_prompt)

    def _post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str], *, est_tokens: int=0, key: str | None=None, rebuild: 'Callable[[str], tuple[str, dict[str, str]]] | None'=None) -> dict[str, Any]:
        data = json.dumps(payload).encode('utf-8')
        attempts = max(0, int(_num_env('LLM_MAX_RETRIES', 8)))
        estimated = est_tokens or max(1, len(data) // 4)
        last_error = 'unknown'
        for attempt in range(attempts + 1):
            slept = _pacer_for(key).wait(estimated if attempt == 0 else 0)
            if slept > 0:
                print(f'[llm] paced {slept:.1f}s before request', file=sys.stderr, flush=True)
            request = urllib.request.Request(url, data=data, headers=headers, method='POST')
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read().decode('utf-8', errors='replace')
                    return json.loads(body)
            except urllib.error.HTTPError as exc:
                body = ''
                try:
                    body = exc.read().decode('utf-8', errors='replace')
                except Exception:
                    body = ''
                last_error = f'HTTP {exc.code}: {body[:3000]}'
                if exc.code in RETRYABLE_STATUS and rebuild is not None and (key is not None):
                    nxt = self.keys.rotate()
                    if nxt is not None and nxt != key:
                        key = nxt
                        url, headers = rebuild(key)
                        delay = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** attempt)
                        print(f'[llm] HTTP {exc.code}; rotating to the next API key and waiting {delay:.1f}s', file=sys.stderr, flush=True)
                        time.sleep(delay)
                        continue
                if exc.code in RETRYABLE_STATUS and attempt < attempts:
                    delay = _retry_delay(exc, attempt, body)
                    print(f'[llm] HTTP {exc.code}; retry {attempt + 1}/{attempts} in {delay:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(delay)
                    continue
                raise LLMClientError(f'Provider returned HTTP {exc.code}: {body[:3000]}') from exc
            except urllib.error.URLError as exc:
                last_error = f'unreachable: {exc.reason}'
                if attempt < attempts:
                    delay = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** attempt)
                    print(f'[llm] network error ({exc.reason}); retry {attempt + 1}/{attempts} in {delay:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(delay)
                    continue
                raise LLMClientError(f'Could not reach LLM provider: {exc.reason}') from exc
            except (TimeoutError, OSError) as exc:
                last_error = f'transport error: {exc!r}'
                if attempt < attempts:
                    delay = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** attempt)
                    print(f'[llm] transport error ({exc!r}); retry {attempt + 1}/{attempts} in {delay:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(delay)
                    continue
                raise LLMClientError(f'LLM transport failed after retries: {exc!r}') from exc
            except json.JSONDecodeError as exc:
                raise LLMClientError('Provider returned a non-JSON response envelope.') from exc
        raise LLMClientError(f'Provider request failed after retries: {last_error}')

    def _complete_openai_compatible(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        url = self.base_url
        if not url.endswith('/chat/completions'):
            url += '/chat/completions'
        payload = {'model': self.model, 'temperature': self.temperature, 'messages': [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': user_prompt}]}
        result = self._post_json(url, payload, {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'}, est_tokens=(len(system_prompt) + len(user_prompt)) // 3)
        try:
            content = result['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMClientError(f'Unexpected OpenAI-compatible response: {json.dumps(result)[:2000]}') from exc
        if isinstance(content, list):
            content = '\n'.join((str(part.get('text', '')) for part in content if isinstance(part, dict)))
        usage = result.get('usage') or {}
        return LLMResponse(str(content), usage, self.provider)

    def _complete_gemini(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        model = self.model
        if model.startswith('models/'):
            model = model[len('models/'):]

        def _endpoint(api_key: str) -> tuple[str, dict[str, str]]:
            query = urllib.parse.urlencode({'key': api_key})
            return (f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?{query}', {'Content-Type': 'application/json'})
        key = self.keys.current() or self.api_key
        url, headers = _endpoint(key)
        generation_config: dict[str, Any] = {'temperature': self.temperature, 'responseMimeType': 'application/json'}
        if self.thinking_level:
            generation_config['thinkingConfig'] = {'thinkingLevel': self.thinking_level}
        payload = {'systemInstruction': {'parts': [{'text': system_prompt}]}, 'contents': [{'role': 'user', 'parts': [{'text': user_prompt}]}], 'generationConfig': generation_config}
        result = self._post_json(url, payload, headers, est_tokens=(len(system_prompt) + len(user_prompt)) // 3, key=key, rebuild=_endpoint)
        try:
            parts = result['candidates'][0]['content']['parts']
            visible = [part for part in parts if isinstance(part, dict) and (not part.get('thought'))]
            if not visible:
                visible = [part for part in parts if isinstance(part, dict)]
            content = '\n'.join((str(part.get('text', '')) for part in visible))
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMClientError(f'Unexpected Gemini response: {json.dumps(result)[:2000]}') from exc
        usage = result.get('usageMetadata') or {}
        return LLMResponse(content, usage, self.provider)
