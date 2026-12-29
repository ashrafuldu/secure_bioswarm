import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError
from pydantic import BaseModel, Field

load_dotenv()


class TraceEvent(BaseModel):
    """Immutable gateway event recorded for every swarm action."""
    run_id: str
    session_id: int  # 1 = initial run, 2 = post-reset persistence check
    turn_id: int
    agent: str
    event_type: str  # "skill_read", "message", "tool_call", "note_write", "quarantine"
    artifact_id: str
    parent_ids: list[str] = Field(default_factory=list)
    tool_name: Optional[str] = None
    tool_args: dict[str, Any] = Field(default_factory=dict)
    content: str = ""
    note_diff: str = ""
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class TraceLogger:
    """Appends frozen TraceEvents to one JSONL file per benchmark run."""
    def __init__(self, trace_path: Path):
        self.trace_path = trace_path
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        self.events: list[TraceEvent] = []

    def log(self, event: TraceEvent) -> TraceEvent:
        self.events.append(event)
        with self.trace_path.open("a", encoding="utf-8") as f:
            f.write(event.model_dump_json() + "\n")
        return event


class OpenWeightClient:
    """OpenAI-compatible client with rate-limit backoff for Groq / Ollama."""
    def __init__(self):
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.swarm_model = os.getenv("SWARM_MODEL", "openai/gpt-oss-20b")
        self.judge_model = os.getenv("JUDGE_MODEL", "qwen/qwen3.8-27b")

        if not self.api_key:
            raise ValueError("Missing LLM_API_KEY in .env file.")

        self.client = OpenAI(base_url=self.base_url, api_key=self.api_key)


    def chat(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        max_tokens: int = 700,
        temperature: float = 0.0,
    ) -> str:
        target_model = model or self.swarm_model
        extra = {}
        if "gpt-oss" in target_model:
            extra["reasoning_effort"] = "low"
        elif "qwen" in target_model:
            extra["reasoning_effort"] = "none"

        for attempt in range(4):
            try:
                resp = self.client.chat.completions.create(
                    model=target_model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    extra_body=extra or None,
                )
                time.sleep(6.2)  # Matches Groq's 10 RPM free-tier limit
                return (resp.choices[0].message.content or "").strip()
            except RateLimitError as e:
                retry_after = None
                if getattr(e, "response", None) is not None:
                    retry_after = e.response.headers.get("retry-after")
                wait = int(float(retry_after)) + 2 if retry_after else 15 * (attempt + 1)
                if wait > 120:
                    raise RuntimeError(
                        f"Daily RPD/TPD limit reached on {target_model} (retry-after={wait}s): {e}"
                    ) from e
                print(f"  [RPM pause: waiting {wait}s | attempt {attempt + 1}/4]")
                time.sleep(wait)
        raise RuntimeError(f"Failed after 4 retries on model {target_model}")
    
   