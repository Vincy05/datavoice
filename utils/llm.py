"""
LLM Configuration
=================
Configures the LLM provider. The bootcamp requires Nebius Token Factory
for at least one model call.

Usage:
    from datavoice.utils.llm import get_llm
    llm = get_llm()
    response = llm.invoke([...])
    
Setup:
    Set these environment variables:
    - NEBIUS_API_KEY: Your Nebius Token Factory API key
    - LLM_PROVIDER: "nebius" (default) | "openai" | "anthropic"
"""

import os
from langchain_core.language_models import BaseChatModel


def get_llm(provider: str = None) -> BaseChatModel:
    """
    Get the configured LLM instance.
    
    Priority:
    1. Explicit provider parameter
    2. LLM_PROVIDER environment variable
    3. Defaults to Nebius (bootcamp requirement)
    """
    provider = provider or os.getenv("LLM_PROVIDER", "nebius")
    
    if provider == "nebius":
        return _get_nebius_llm()
    elif provider == "openai":
        return _get_openai_llm()
    elif provider == "anthropic":
        return _get_anthropic_llm()
    else:
        raise ValueError(f"Unknown LLM provider: {provider}. Use 'nebius', 'openai', or 'anthropic'.")


def _get_nebius_llm() -> BaseChatModel:
    """
    Nebius Token Factory — REQUIRED by bootcamp.
    
    Uses OpenAI-compatible API with Nebius endpoint.
    Models available: meta-llama/Llama-3.3-70B-Instruct, etc.
    """
    from langchain_openai import ChatOpenAI
    
    api_key = os.getenv("NEBIUS_API_KEY")
    if not api_key:
        raise ValueError(
            "NEBIUS_API_KEY not set. Get your key from Nebius Token Factory "
            "and set it: export NEBIUS_API_KEY='your-key-here'"
        )
    
    return ChatOpenAI(
        model="meta-llama/Llama-3.3-70B-Instruct",
        api_key=api_key,
        base_url="https://api.tokenfactory.nebius.com/v1/",
        temperature=0.3,
        max_tokens=2000,
    )


def _get_openai_llm() -> BaseChatModel:
    """OpenAI fallback."""
    from langchain_openai import ChatOpenAI
    
    return ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.3,
        max_tokens=2000,
    )


def _get_anthropic_llm() -> BaseChatModel:
    """Anthropic fallback."""
    from langchain_anthropic import ChatAnthropic
    
    return ChatAnthropic(
        model="claude-sonnet-4-20250514",
        temperature=0.3,
        max_tokens=2000,
    )
