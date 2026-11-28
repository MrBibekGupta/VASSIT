"""
Centralized Configuration Loader for VA Assist AI Subsystem.
Safely parses .env line-by-line to preserve duplicate keys (e.g. multiple OpenAI accounts),
multi-account Gemini, dual NVIDIA credentials, all 4 NVIDIA models, and other providers.
Never prints or leaks secrets in logs or output.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


def mask_secret(secret: Optional[str]) -> str:
    """Mask a secret key showing only prefix and redacted marker."""
    if not secret:
        return "[NOT_CONFIGURED]"
    s = str(secret).strip()
    if len(s) <= 8:
        return f"{s[:2]}...[REDACTED]"
    return f"{s[:6]}...[REDACTED_{len(s)}chars]"


@dataclass
class AccountCredential:
    account_id: str
    provider_name: str
    api_key: str
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def masked_key(self) -> str:
        return mask_secret(self.api_key)


class AIConfigLoader:
    """Raw line-by-line environment parser and multi-account credential manager."""

    def __init__(self, backend_dir: Optional[Path] = None):
        if backend_dir is None:
            backend_dir = Path(__file__).resolve().parent.parent
        self.backend_dir = backend_dir
        self.env_path = self.backend_dir / ".env"
        self.root_env_path = self.backend_dir.parent / ".env"

        # Raw extracted variables
        self.raw_lines: List[str] = []
        self.openai_keys: List[str] = []
        self.gemini_keys: List[str] = []
        self.nvidia_keys: List[str] = []
        self.groq_keys: List[str] = []
        self.openrouter_keys: List[str] = []
        self.cloudflare_tokens: List[str] = []
        self.cloudflare_account_ids: List[str] = []
        self.cohere_keys: List[str] = []
        self.zai_keys: List[str] = []
        self.mistral_keys: List[str] = []

        # Model selections
        self.openai_model: str = "gpt-4o-mini"
        self.gemini_model: str = "gemini-1.5-flash"
        self.nvidia_models: List[str] = [
            "nvidia/nemotron-3.5-bolt-e4b",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "nvidia/nemotron-3-ultra-550b-a55b",
            "nvidia/llama-3.1-nemotron-70b-instruct",
        ]
        self.nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
        self.groq_model: str = "llama-3.3-70b-versatile"
        self.openrouter_model: str = "meta-llama/llama-3.3-70b-instruct"
        self.cloudflare_model: str = "@cf/meta/llama-3.1-8b-instruct"
        self.cohere_model: str = "command-r-plus"
        self.zai_model: str = "glm-4-flash"
        self.mistral_model: str = "mistral-small-latest"

        self.reload()

    def reload(self) -> None:
        """Parse the .env file preserving multi-account occurrences in order."""
        self.openai_keys.clear()
        self.gemini_keys.clear()
        self.nvidia_keys.clear()
        self.groq_keys.clear()
        self.openrouter_keys.clear()
        self.cloudflare_tokens.clear()
        self.cloudflare_account_ids.clear()
        self.cohere_keys.clear()
        self.zai_keys.clear()
        self.mistral_keys.clear()

        paths_to_read = []
        if self.env_path.exists():
            paths_to_read.append(self.env_path)
        if self.root_env_path.exists() and self.root_env_path != self.env_path:
            paths_to_read.append(self.root_env_path)

        for p in paths_to_read:
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
                for raw_line in content.splitlines():
                    line = raw_line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"")

                    if not val:
                        continue

                    # 1. OpenAI Account tracking (handles multiple OPENAI_API_KEY lines)
                    if key in ("OPENAI_API_KEY", "OPENAI_API_KEY_SECONDARY", "OPENAI_API1_KEY"):
                        if val not in self.openai_keys:
                            self.openai_keys.append(val)
                    elif key == "OPENAI_MODEL" and val:
                        self.openai_model = val

                    # 2. Gemini Account tracking
                    elif key in ("GEMINI_API_KEY", "GEMINI_API1_KEY", "GEMINI_API_KEY_SECONDARY"):
                        if val not in self.gemini_keys:
                            self.gemini_keys.append(val)
                    elif key == "GEMINI_MODEL" and val:
                        self.gemini_model = val

                    # 3. NVIDIA credentials and models
                    elif key in ("NVIDIA_API_KEY", "NVIDIA_BACKUP_KEY", "NVIDIA_API_KEY_SECONDARY"):
                        if val not in self.nvidia_keys:
                            self.nvidia_keys.append(val)
                    elif key == "NVIDIA_BASE_URL" and val:
                        self.nvidia_base_url = val.rstrip("/")
                    elif key in ("NVIDIA_MODEL", "model") and val:
                        if val not in self.nvidia_models:
                            self.nvidia_models.insert(0, val)
                    elif key in ("NVIDIA_MODEL_FAST", "NVIDIA_MODEL_BALANCED", "NVIDIA_MODEL_ULTRA", "NVIDIA_MODEL_CODING") and val:
                        if val not in self.nvidia_models:
                            self.nvidia_models.append(val)

                    # 4. Groq
                    elif key == "GROQ_API_KEY":
                        if val not in self.groq_keys:
                            self.groq_keys.append(val)
                    elif key == "GROQ_MODEL" and val:
                        self.groq_model = val

                    # 5. OpenRouter
                    elif key == "OPENROUTER_API_KEY":
                        if val not in self.openrouter_keys:
                            self.openrouter_keys.append(val)
                    elif key == "OPENROUTER_MODEL" and val:
                        self.openrouter_model = val

                    # 6. Cloudflare Workers AI
                    elif key == "CLOUDFLARE_API_TOKEN":
                        if val not in self.cloudflare_tokens:
                            self.cloudflare_tokens.append(val)
                    elif key == "CLOUDFLARE_ACCOUNT_ID":
                        if val not in self.cloudflare_account_ids:
                            self.cloudflare_account_ids.append(val)
                    elif key == "CLOUDFLARE_MODEL" and val:
                        self.cloudflare_model = val

                    # 7. Cohere
                    elif key == "COHERE_API_KEY":
                        if val not in self.cohere_keys:
                            self.cohere_keys.append(val)
                    elif key == "COHERE_MODEL" and val:
                        self.cohere_model = val

                    # 8. Z.ai / GLM
                    elif key in ("ZAI_API_KEY", "GLM_API_KEY"):
                        if val not in self.zai_keys:
                            self.zai_keys.append(val)
                    elif key == "ZAI_MODEL" and val:
                        self.zai_model = val

                    # 9. Mistral
                    elif key == "MISTRAL_API_KEY":
                        if val not in self.mistral_keys:
                            self.mistral_keys.append(val)
                    elif key == "MISTRAL_MODEL" and val:
                        self.mistral_model = val

            except Exception as e:
                print(f"[AIConfigLoader] Warning reading {p}: {e}")

        # Also pull from os.environ if missing
        env_openai = os.getenv("OPENAI_API_KEY", "").strip()
        if env_openai and env_openai not in self.openai_keys:
            self.openai_keys.append(env_openai)

        env_gemini = os.getenv("GEMINI_API_KEY", "").strip()
        if env_gemini and env_gemini not in self.gemini_keys:
            self.gemini_keys.append(env_gemini)

        env_nvidia = os.getenv("NVIDIA_API_KEY", "").strip()
        if env_nvidia and env_nvidia not in self.nvidia_keys:
            self.nvidia_keys.append(env_nvidia)

    def get_openai_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.openai_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"openai-account-{idx}",
                provider_name="OpenAI",
                api_key=key,
                extra={"model": self.openai_model}
            ))
        return creds

    def get_gemini_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.gemini_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"gemini-account-{idx}",
                provider_name="GoogleGemini",
                api_key=key,
                extra={"model": self.gemini_model}
            ))
        return creds

    def get_nvidia_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.nvidia_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"nvidia-key-{idx}",
                provider_name="NVIDIA",
                api_key=key,
                extra={"base_url": self.nvidia_base_url, "models": self.nvidia_models}
            ))
        return creds

    def get_groq_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.groq_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"groq-account-{idx}",
                provider_name="Groq",
                api_key=key,
                extra={"model": self.groq_model}
            ))
        return creds

    def get_openrouter_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.openrouter_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"openrouter-account-{idx}",
                provider_name="OpenRouter",
                api_key=key,
                extra={"model": self.openrouter_model}
            ))
        return creds

    def get_cloudflare_credentials(self) -> List[AccountCredential]:
        creds = []
        acc_id = self.cloudflare_account_ids[0] if self.cloudflare_account_ids else ""
        for idx, token in enumerate(self.cloudflare_tokens, start=1):
            creds.append(AccountCredential(
                account_id=f"cloudflare-account-{idx}",
                provider_name="Cloudflare",
                api_key=token,
                extra={"account_id": acc_id, "model": self.cloudflare_model}
            ))
        return creds

    def get_cohere_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.cohere_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"cohere-account-{idx}",
                provider_name="Cohere",
                api_key=key,
                extra={"model": self.cohere_model}
            ))
        return creds

    def get_zai_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.zai_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"zai-account-{idx}",
                provider_name="ZAI",
                api_key=key,
                extra={"model": self.zai_model}
            ))
        return creds

    def get_mistral_credentials(self) -> List[AccountCredential]:
        creds = []
        for idx, key in enumerate(self.mistral_keys, start=1):
            creds.append(AccountCredential(
                account_id=f"mistral-account-{idx}",
                provider_name="Mistral",
                api_key=key,
                extra={"model": self.mistral_model}
            ))
        return creds

    def get_redacted_inventory(self) -> Dict[str, Any]:
        """Return non-sensitive summary of configured providers and models."""
        return {
            "OpenAI": {
                "accounts_count": len(self.openai_keys),
                "credentials": [mask_secret(k) for k in self.openai_keys],
                "model": self.openai_model,
            },
            "GoogleGemini": {
                "accounts_count": len(self.gemini_keys),
                "credentials": [mask_secret(k) for k in self.gemini_keys],
                "model": self.gemini_model,
            },
            "NVIDIA": {
                "keys_count": len(self.nvidia_keys),
                "credentials": [mask_secret(k) for k in self.nvidia_keys],
                "models": list(self.nvidia_models),
                "base_url": self.nvidia_base_url,
            },
            "Groq": {
                "accounts_count": len(self.groq_keys),
                "credentials": [mask_secret(k) for k in self.groq_keys],
                "model": self.groq_model,
            },
            "OpenRouter": {
                "accounts_count": len(self.openrouter_keys),
                "credentials": [mask_secret(k) for k in self.openrouter_keys],
                "model": self.openrouter_model,
            },
            "Cloudflare": {
                "tokens_count": len(self.cloudflare_tokens),
                "credentials": [mask_secret(k) for k in self.cloudflare_tokens],
                "account_id_configured": bool(self.cloudflare_account_ids),
                "model": self.cloudflare_model,
            },
            "Cohere": {
                "accounts_count": len(self.cohere_keys),
                "credentials": [mask_secret(k) for k in self.cohere_keys],
                "model": self.cohere_model,
            },
            "ZAI": {
                "accounts_count": len(self.zai_keys),
                "credentials": [mask_secret(k) for k in self.zai_keys],
                "model": self.zai_model,
            },
            "Mistral": {
                "accounts_count": len(self.mistral_keys),
                "credentials": [mask_secret(k) for k in self.mistral_keys],
                "model": self.mistral_model,
            },
        }


AI_CONFIG = AIConfigLoader()
