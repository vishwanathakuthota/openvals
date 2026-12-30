"""Optional local CPU backend for macOS Ollama GGUF models."""

import json, re, socket, subprocess, time
from pathlib import Path
import httpx


class CPU:
    def __init__(self):
        self.proc = None
        self.model = None
        self.client = httpx.Client(timeout=300, trust_env=False)

    def __enter__(self):
        return self

    def stop(self):
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc = None

    def __exit__(self, *args):
        self.stop()
        self.client.close()

    def get(self, path):
        return self.client.get("http://127.0.0.1:11434/api/tags")

    def post(self, endpoint, **kwargs):
        args = kwargs["json"]
        model = args["model"]
        if self.model != model:
            self.stop()
            folder = Path.home() / ".ollama/models"
            family, _, tag = model.partition(":")
            manifest = (
                folder
                / "manifests/registry.ollama.ai/library"
                / family
                / (tag or "latest")
            ).read_text()
            digest = json.loads(manifest)["layers"][0]["digest"]
            if not re.fullmatch("sha256:[a-f0-9]{64}", digest):
                raise ValueError("Invalid model path")
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            self.url = f"http://127.0.0.1:{port}"
            cmd = [
                "/Applications/Ollama.app/Contents/Resources/llama-server",
                "--model",
                str(folder / "blobs" / digest.replace(":", "-")),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--offline",
                "--no-webui",
                "--device",
                "none",
                "-ngl",
                "0",
                "-np",
                "1",
                "-c",
                "2048",
            ]
            if family == "deepseek-r1":
                cmd += ["--reasoning", "off", "--reasoning-budget", "0"]
            if endpoint == "embed":
                cmd += ["--embedding", "--pooling", "mean"]
            self.proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            for _ in range(300):
                if self.proc.poll() is not None:
                    raise ValueError("CPU server failed to load " + model)
                try:
                    if (
                        self.client.get(self.url + "/health", timeout=1).status_code
                        == 200
                    ):
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.2)
            else:
                raise ValueError("CPU server timeout")
            self.model = model
        if endpoint == "embed":
            data = (
                self.client.post(
                    self.url + "/v1/embeddings",
                    json={"input": args["input"], "model": model},
                )
                .raise_for_status()
                .json()
            )
            result = {
                "embeddings": [
                    x["embedding"]
                    for x in sorted(data["data"], key=lambda x: x["index"])
                ]
            }
        else:
            payload = {
                "messages": [{"role": "user", "content": args["prompt"]}],
                "temperature": 0,
                "seed": 42,
                "max_tokens": 512,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            if "format" in args:
                payload["response_format"] = {
                    "type": "json_object",
                    "schema": args["format"],
                }
            choice = (
                self.client.post(self.url + "/v1/chat/completions", json=payload)
                .raise_for_status()
                .json()["choices"][0]
            )
            result = dict(
                response=choice["message"]["content"] or "",
                done=True,
                done_reason=choice["finish_reason"],
            )
        return httpx.Response(200, json=result, request=httpx.Request("POST", self.url))
