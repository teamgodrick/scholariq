"""Download the public local starter models into ScholarIQ's model directory."""
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.abspath(os.environ.get("SCHOLARIQ_MODEL_DIR") or os.path.join(ROOT, "models"))
MODELS = (
    ("chat", "Qwen3-4B-Q4_K_M.gguf",
     "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf",
     2497280256),
    ("embedding", "nomic-embed-text-v1.5.Q4_K_M.gguf",
     "https://huggingface.co/nomic-ai/nomic-embed-text-v1.5-GGUF/resolve/0188c9bf409793f810680a5a431e7b899c46104c/nomic-embed-text-v1.5.Q4_K_M.gguf",
     84106624),
)


def download(url, destination, expected_size):
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    partial = destination + ".part"
    if os.path.isfile(destination):
        if os.path.getsize(destination) == expected_size:
            print("Already installed:", os.path.basename(destination))
            return
        raise RuntimeError(f"Existing model has an unexpected size: {destination}. Move it aside and run setup again.")
    offset = os.path.getsize(partial) if os.path.isfile(partial) else 0
    if offset == expected_size:
        os.replace(partial, destination)
        print("Recovered completed download:", os.path.basename(destination))
        return
    if offset > expected_size:
        raise RuntimeError(f"Partial model is larger than expected: {partial}. Move it aside and run setup again.")
    headers = {"User-Agent": "ScholarIQ-local-agent/1.0"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(url, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=60)
    except urllib.error.URLError as e:
        raise RuntimeError(f"Could not reach the public model download: {e}") from e
    with response:
        status = getattr(response, "status", response.getcode())
        if offset and status != 206:
            offset = 0
        mode = "ab" if offset else "wb"
        total = response.headers.get("Content-Length")
        total = int(total) + offset if total and total.isdigit() else None
        last_report = time.monotonic()
        size = offset
        with open(partial, mode) as output:
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                output.write(block)
                size += len(block)
                if time.monotonic() - last_report >= 2:
                    suffix = f"/{total / (1024 * 1024):.0f} MB" if total else ""
                    print(f"\r  {os.path.basename(destination)}: {size / (1024 * 1024):.0f}{suffix}", end="", flush=True)
                    last_report = time.monotonic()
        print(f"\r  Downloaded {os.path.basename(destination)} ({size / (1024 * 1024):.0f} MB).")
    if size != expected_size or (total is not None and size != total):
        raise RuntimeError(f"Incomplete model download for {os.path.basename(destination)}. Run setup again to resume it.")
    os.replace(partial, destination)


def main():
    print("ScholarIQ local AI setup")
    print("Model files will be stored at:", MODEL_DIR)
    print("The initial download is about 2.6 GB. No student files or prompts are uploaded.")
    for folder, filename, url, expected_size in MODELS:
        download(url, os.path.join(MODEL_DIR, folder, filename), expected_size)
    print("\nLocal chat and meaning-search models are ready.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as e:
        print("\nSetup failed:", e, file=sys.stderr)
        raise SystemExit(1)
