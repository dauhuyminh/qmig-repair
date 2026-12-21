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
from typing import Any

@dataclass
class LLMResponse:
    text: str
    usage: dict[str, Any]
    raw_provider: str

class LLMClientError(RuntimeError):
    pass
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

def _num_env(name: str, default: float) -> float:
    v0 = os.getenv(name)
    if not v0:
        return default
    try:
        return float(v0)
    except ValueError:
        return default

def _retry_delay(exc: 'urllib.error.HTTPError', attempt: int, body: str) -> float:
    v0 = ''
    try:
        v0 = exc.headers.get('Retry-After') or ''
    except Exception:
        v0 = ''
    if v0:
        try:
            return max(0.0, float(v0))
        except ValueError:
            pass
    v1 = re.search('"retryDelay"\\s*:\\s*"(\\d+(?:\\.\\d+)?)s"', body)
    if v1:
        return float(v1.group(1)) + 0.5
    v2 = _num_env('LLM_BACKOFF_CAP', 120.0)
    return min(v2, 2.0 ** attempt)

class _Pacer:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[tuple[float, int]] = []

    def wait(self, tokens: int) -> float:
        v0 = _num_env('LLM_RPM', 0.0)
        v1 = _num_env('LLM_TPM', 0.0)
        v2 = _num_env('LLM_WINDOW', 60.0)
        if v0 <= 0 and v1 <= 0 or v2 <= 0:
            return 0.0
        if v1 > 0 and tokens > v1:
            tokens = int(v1)
        v3 = 0.0
        while True:
            with self._lock:
                v5 = time.monotonic()
                self._events = [(t, n) for t, n in self._events if v5 - t < v2]
                v6 = 0.0
                if v0 > 0 and len(self._events) >= v0:
                    v6 = max(v6, v2 - (v5 - self._events[0][0]))
                v7 = sum((n for _, n in self._events))
                if v1 > 0 and v7 + tokens > v1:
                    v8 = v7 + tokens - v1
                    v9 = 0
                    for v10, v11 in self._events:
                        v9 += v11
                        if v9 >= v8:
                            v6 = max(v6, v2 - (v5 - v10))
                            break
                    if v6 <= 0:
                        v6 = v2
                if v6 <= 0:
                    self._events.append((v5, tokens))
                    return v3
            v4 = min(v6, v2) + 0.05
            time.sleep(v4)
            v3 += v4
PACER = _Pacer()

class _KeyPool:

    def __init__(self, primary: str | None) -> None:
        v0 = os.getenv('GEMINI_API_KEYS', '')
        v1 = [v2.strip() for v2 in v0.split(',') if v2.strip()]
        if primary and primary not in v1:
            v1.insert(0, primary)
        self._keys = v1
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
    v0 = _PACERS.get(key)
    if v0 is None:
        v0 = _PACERS[key] = _Pacer()
    return v0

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
        v0 = json.dumps(payload).encode('utf-8')
        v1 = max(0, int(_num_env('LLM_MAX_RETRIES', 8)))
        v2 = est_tokens or max(1, len(v0) // 4)
        v3 = 'unknown'
        for v4 in range(v1 + 1):
            v5 = _pacer_for(key).wait(v2 if v4 == 0 else 0)
            if v5 > 0:
                print(f'[llm] paced {v5:.1f}s before request', file=sys.stderr, flush=True)
            v6 = urllib.request.Request(url, data=v0, headers=headers, method='POST')
            try:
                with urllib.request.urlopen(v6, timeout=self.timeout) as v7:
                    v8 = v7.read().decode('utf-8', errors='replace')
                    return json.loads(v8)
            except urllib.error.HTTPError as exc:
                v8 = ''
                try:
                    v8 = exc.read().decode('utf-8', errors='replace')
                except Exception:
                    v8 = ''
                v3 = f'HTTP {exc.code}: {v8[:3000]}'
                if exc.code in RETRYABLE_STATUS and rebuild is not None and (key is not None):
                    v9 = self.keys.rotate()
                    if v9 is not None and v9 != key:
                        key = v9
                        url, headers = rebuild(key)
                        v10 = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** v4)
                        print(f'[llm] HTTP {exc.code}; rotating to the next API key and waiting {v10:.1f}s', file=sys.stderr, flush=True)
                        time.sleep(v10)
                        continue
                if exc.code in RETRYABLE_STATUS and v4 < v1:
                    v10 = _retry_delay(exc, v4, v8)
                    print(f'[llm] HTTP {exc.code}; retry {v4 + 1}/{v1} in {v10:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(v10)
                    continue
                raise LLMClientError(f'Provider returned HTTP {exc.code}: {v8[:3000]}') from exc
            except urllib.error.URLError as exc:
                v3 = f'unreachable: {exc.reason}'
                if v4 < v1:
                    v10 = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** v4)
                    print(f'[llm] network error ({exc.reason}); retry {v4 + 1}/{v1} in {v10:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(v10)
                    continue
                raise LLMClientError(f'Could not reach LLM provider: {exc.reason}') from exc
            except (TimeoutError, OSError) as exc:
                v3 = f'transport error: {exc!r}'
                if v4 < v1:
                    v10 = min(_num_env('LLM_BACKOFF_CAP', 120.0), 2.0 ** v4)
                    print(f'[llm] transport error ({exc!r}); retry {v4 + 1}/{v1} in {v10:.1f}s', file=sys.stderr, flush=True)
                    time.sleep(v10)
                    continue
                raise LLMClientError(f'LLM transport failed after retries: {exc!r}') from exc
            except json.JSONDecodeError as exc:
                raise LLMClientError('Provider returned a non-JSON response envelope.') from exc
        raise LLMClientError(f'Provider request failed after retries: {v3}')

    def _complete_openai_compatible(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        v0 = self.base_url
        if not v0.endswith('/chat/completions'):
            v0 += '/chat/completions'
        v1 = {'model': self.model, 'temperature': self.temperature, 'messages': [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': user_prompt}]}
        v2 = self._post_json(v0, v1, {'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json'}, est_tokens=(len(system_prompt) + len(user_prompt)) // 3)
        try:
            v4 = v2['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMClientError(f'Unexpected OpenAI-compatible response: {json.dumps(v2)[:2000]}') from exc
        if isinstance(v4, list):
            v4 = '\n'.join((str(v5.get('text', '')) for v5 in v4 if isinstance(v5, dict)))
        v3 = v2.get('usage') or {}
        return LLMResponse(str(v4), v3, self.provider)

    def _complete_gemini(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        v0 = self.model
        if v0.startswith('models/'):
            v0 = v0[len('models/'):]

        def _endpoint(api_key: str) -> tuple[str, dict[str, str]]:
            v6 = urllib.parse.urlencode({'key': api_key})
            return (f'https://generativelanguage.googleapis.com/v1beta/models/{v0}:generateContent?{v6}', {'Content-Type': 'application/json'})
        v1 = self.keys.current() or self.api_key
        v7, v8 = _endpoint(v1)
        v2: dict[str, Any] = {'temperature': self.temperature, 'responseMimeType': 'application/json'}
        if self.thinking_level:
            v2['thinkingConfig'] = {'thinkingLevel': self.thinking_level}
        v3 = {'systemInstruction': {'parts': [{'text': system_prompt}]}, 'contents': [{'role': 'user', 'parts': [{'text': user_prompt}]}], 'generationConfig': v2}
        v4 = self._post_json(v7, v3, v8, est_tokens=(len(system_prompt) + len(user_prompt)) // 3, key=v1, rebuild=_endpoint)
        try:
            v9 = v4['candidates'][0]['content']['parts']
            v10 = [v12 for v12 in v9 if isinstance(v12, dict) and (not v12.get('thought'))]
            if not v10:
                v10 = [v12 for v12 in v9 if isinstance(v12, dict)]
            v11 = '\n'.join((str(v12.get('text', '')) for v12 in v10))
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMClientError(f'Unexpected Gemini response: {json.dumps(v4)[:2000]}') from exc
        v5 = v4.get('usageMetadata') or {}
        return LLMResponse(v11, v5, self.provider)
