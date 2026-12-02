"""Lesson 3.1: see an LLM produce a tool call, without any agent framework."""

import os
import time

import ollama
from dotenv import load_dotenv

load_dotenv()
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")

# A tool described in JSON Schema: name, description, inputs.
# This is what the model sees. It cannot run it. It can only ask for it.
tool = {
    "type": "function",
    "function": {
        "name": "get_machine_status",
        "description": "Get the current status of one machine in the factory.",
        "parameters": {
            "type": "object",
            "properties": {
                "machine_id": {"type": "string", "description": "Machine ID, for example CNC-03"}
            },
            "required": ["machine_id"],
        },
    },
}

questions = ["Is the machine CNC-03 running?", "What is 2 + 2?"]

for question in questions:
    start = time.perf_counter()
    response = ollama.chat(
        model=MODEL,
        messages=[{"role": "user", "content": question}],
        tools=[tool],
        think=False,  # we measured in M0: thinking off = ~15x faster
    )
    seconds = time.perf_counter() - start
    print(f"\nQ: {question}  ({seconds:.1f} s)")
    print("  tool_calls:", response.message.tool_calls)
    print("  content:   ", repr(response.message.content))