"""Chainlit chat app for testing prompts, with Langfuse tracing.

The app loads the same system prompt file that the CI eval tests (prompts/assistant.txt),
so what users see in the chat is what passed the regression gate.
"""

import os

import chainlit as cl
from dotenv import load_dotenv

from promptlab.prompts import load_prompt
from promptlab.providers import get_provider
from promptlab.tracing import Tracer

# Load environment variables
load_dotenv()

PROMPT = load_prompt(os.getenv("PROMPTLAB_PROMPT", "prompts/assistant.txt"))
# Real model when an OpenAI key is set, offline mock otherwise (override with PROMPTLAB_PROVIDER)
provider = get_provider(os.getenv("PROMPTLAB_PROVIDER") or ("openai" if os.getenv("OPENAI_API_KEY") else "mock"))
tracer = Tracer()


@cl.on_chat_start
async def start():
    await cl.Message(
        content=f"👋 Hi! Type any question to test the prompt (version {PROMPT.version}, {provider.name})."
    ).send()


@cl.on_message
async def main(message: cl.Message):
    answer = provider.generate(PROMPT.text, message.content)

    # Log trace to Langfuse (skipped when no Langfuse keys are set)
    tracer.log(
        name="prompt_test",
        input=message.content,
        output=answer,
        metadata={"prompt_version": PROMPT.version, "provider": provider.name, "model": provider.model},
    )
    tracer.flush()

    # Send back to user
    await cl.Message(content=answer).send()
