"""Runs ScholarIQ's private GGUF models through llama.cpp in this process."""
import json
import os
import re
import threading

import db

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.abspath(os.environ.get("SCHOLARIQ_MODEL_DIR") or os.path.join(ROOT, "models"))
CONTEXT_SIZE = max(2048, int(os.environ.get("SCHOLARIQ_CONTEXT_SIZE", "8192")))
AGENT_SYSTEM = (
    "You are ScholarIQ, a private student learning assistant running on the student's own computer. "
    "Follow each feature's instructions and requested output format exactly. Use provided study material "
    "as evidence, never invent citations, and distinguish general knowledge from the student's notes. "
    "Be supportive and concise. For wellbeing topics, do not diagnose or give medical advice."
)
_lock = threading.RLock()
_instances = {}
_gpu_fallback = {}
_DEFAULT_CHAT = "chat/Qwen3-4B-Q4_K_M.gguf"
_DEFAULT_EMBED = "embedding/nomic-embed-text-v1.5.Q4_K_M.gguf"


class LLMError(Exception):
    pass


def model_ids(refresh=False):
    del refresh
    if not os.path.isdir(MODEL_DIR):
        return []
    found = []
    for folder, _, files in os.walk(MODEL_DIR):
        for name in sorted(files):
            if name.lower().endswith(".gguf") and not name.lower().endswith(".part"):
                path = os.path.relpath(os.path.join(folder, name), MODEL_DIR)
                found.append(path.replace("\\", "/"))
    return sorted(found)


def _model_path(model_id):
    if model_id not in model_ids():
        return None
    path = os.path.abspath(os.path.join(MODEL_DIR, *model_id.split("/")))
    if os.path.commonpath((MODEL_DIR, path)) != MODEL_DIR:
        return None
    return path


def pick(kind):
    ids = model_ids()
    wanted = os.environ.get(kind.upper() + "_MODEL") or db.get_setting(kind + "_model", "")
    if kind == "chat" and wanted in ids and "embed" not in wanted.lower():
        return wanted
    if kind == "embed" and wanted in ids and "embed" in wanted.lower():
        return wanted
    if kind == "chat":
        return _DEFAULT_CHAT if _DEFAULT_CHAT in ids else next((i for i in ids if "embed" not in i.lower()), None)
    if kind == "embed":
        return _DEFAULT_EMBED if _DEFAULT_EMBED in ids else next((i for i in ids if "embed" in i.lower()), None)
    if kind == "vision":
        return None
    return None


def _llama_class():
    try:
        from llama_cpp import Llama
    except ImportError as e:
        raise LLMError("The local AI runtime is not installed. Run ScholarIQ-Setup-Agent.bat.") from e
    except OSError as e:
        raise LLMError(f"The local AI runtime could not load its native libraries: {e}. Update the Intel graphics driver and rerun setup.") from e
    return Llama


def _load(kind):
    model_id = pick(kind)
    if not model_id:
        if kind == "chat":
            raise LLMError("No chat model is installed. Run ScholarIQ-Setup-Agent.bat to install the local starter models.")
        if kind == "embed":
            raise LLMError("No embedding model is installed. Run ScholarIQ-Setup-Agent.bat to install the local starter models.")
        raise LLMError("No local vision model is installed.")
    path = _model_path(model_id)
    if path is None:
        raise LLMError("The selected local model file is unavailable. Check AI model settings.")
    with _lock:
        cached = _instances.get(kind)
        if cached and cached[0] == path:
            return cached[1]
        Llama = _llama_class()
        options = {
            "model_path": path,
            "n_ctx": CONTEXT_SIZE if kind == "chat" else 1024,
            "n_batch": 512 if kind == "chat" else 64,
            "verbose": False,
        }
        if kind == "embed":
            options["embedding"] = True
        layers = int(os.environ.get("SCHOLARIQ_GPU_LAYERS", "-1"))
        try:
            model = Llama(n_gpu_layers=layers, **options)
            _gpu_fallback.pop(kind, None)
        except Exception as gpu_error:
            if layers == 0:
                raise LLMError(f"Could not load local model {os.path.basename(path)}: {gpu_error}") from gpu_error
            print(f"  Local AI: GPU offload unavailable for {os.path.basename(path)}; retrying on CPU.")
            try:
                model = Llama(n_gpu_layers=0, **options)
            except Exception as cpu_error:
                raise LLMError(f"Could not load local model {os.path.basename(path)}: {cpu_error}") from cpu_error
            _gpu_fallback[kind] = "GPU offload was unavailable; using CPU."
        _instances[kind] = (path, model)
        return model


def status():
    ids = model_ids()
    chat_model = pick("chat")
    try:
        _llama_class()
        if not chat_model:
            raise LLMError("No chat model is installed. Run ScholarIQ-Setup-Agent.bat to install the local starter models.")
        return {
            "ok": True,
            "chat": chat_model,
            "embed": pick("embed"),
            "embed_ready": bool(pick("embed")),
            "vision": pick("vision"),
            "models": ids,
            "runtime": "llama.cpp",
            "gpu_note": next(iter(_gpu_fallback.values()), ""),
        }
    except LLMError as e:
        return {"ok": False, "error": str(e), "models": ids, "runtime": "llama.cpp"}


def _messages(messages):
    prepared = [dict(message) for message in messages]
    if prepared and prepared[0].get("role") == "system":
        prepared[0]["content"] = AGENT_SYSTEM + "\n\n" + str(prepared[0].get("content", ""))
    else:
        prepared.insert(0, {"role": "system", "content": AGENT_SYSTEM})
    return prepared


def _strip(text):
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()


def chat(messages, temperature=0.3):
    model = _load("chat")
    try:
        with _lock:
            out = model.create_chat_completion(messages=_messages(messages), temperature=temperature)
        return _strip(out["choices"][0]["message"].get("content", ""))
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(f"The local chat model failed: {e}") from e


def embed(texts):
    model = _load("embed")
    try:
        with _lock:
            out = model.create_embedding(input=texts)
        return [row["embedding"] for row in sorted(out["data"], key=lambda row: row.get("index", 0))]
    except Exception as e:
        raise LLMError(f"The local embedding model failed: {e}") from e


def vision(prompt, image_bytes, mime="image/png"):
    del prompt, image_bytes, mime
    raise LLMError("No local vision model is installed. Text study features are ready; image understanding needs a separate vision model.")


def parse_json(raw):
    text = _strip(raw).replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    starts = [i for i in (text.find("["), text.find("{")) if i != -1]
    if starts:
        start = min(starts)
        end = text.rfind("]" if text[start] == "[" else "}")
        if end > start:
            try:
                return json.loads(text[start:end + 1])
            except ValueError:
                pass
    raise ValueError("The AI did not return valid data. Press the button again.")


def chat_json(messages, temperature=0.3):
    first = chat(messages, temperature)
    try:
        return parse_json(first)
    except ValueError:
        fix = messages + [{"role": "assistant", "content": first[:1500]},
                          {"role": "user", "content": "That was not valid JSON. Reply again with ONLY the valid JSON, nothing else."}]
        return parse_json(chat(fix, 0))


def _drop_think(pieces):
    open_tag, close_tag, buf, inside = "<think>", "</think>", "", False
    for piece in pieces:
        buf += piece
        while True:
            if inside:
                j = buf.find(close_tag)
                if j == -1:
                    buf = buf[-len(close_tag):]
                    break
                buf, inside = buf[j + len(close_tag):], False
            else:
                i = buf.find(open_tag)
                if i == -1:
                    keep = next((n for n in range(min(len(open_tag) - 1, len(buf)), 0, -1) if open_tag.startswith(buf[-n:])), 0)
                    if len(buf) > keep:
                        yield buf[:len(buf) - keep]
                    buf = buf[len(buf) - keep:]
                    break
                if i > 0:
                    yield buf[:i]
                buf, inside = buf[i + len(open_tag):], True
    if not inside and buf:
        yield buf


def chat_stream(messages, temperature=0.3):
    model = _load("chat")

    def raw():
        try:
            with _lock:
                stream = model.create_chat_completion(messages=_messages(messages), temperature=temperature, stream=True)
                for item in stream:
                    delta = item["choices"][0].get("delta", {}).get("content")
                    if delta:
                        yield delta
        except Exception as e:
            raise LLMError(f"The local chat model failed: {e}") from e

    yield from _drop_think(raw())
