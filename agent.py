"""ArchAI Agent - Conversational architectural AI agent.

Interactive terminal-based agent that uses FreeLLMAPI with tool calling
to generate CAD drawings from natural language instructions.
"""

import os
import json
import sys
import re
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse
from dotenv import load_dotenv
from openai import OpenAI

from tools.registry import registry, ToolSpec
from tools.dxf_generator import TOOL_SPECS as DXF_TOOL_SPECS, calculate_area, create_room_dxf
from tools.floorplan_generator import TOOL_SPEC as FLOORPLAN_TOOL_SPEC, generate_floorplan


# Load environment
load_dotenv()

# Configuration validation (called at instantiation time)
def _validate_base_url(url: str) -> str:
    """Validate FreeLLMAPI base URL format."""
    try:
        parsed = urlparse(url)
        if not parsed.scheme or parsed.scheme not in ("http", "https"):
            raise ValueError("URL must use http or https scheme")
        if not parsed.netloc:
            raise ValueError("URL must include a host")
        return url
    except Exception as e:
        raise ValueError(f"Invalid BASE_URL '{url}': {e}")


def _get_required_env(var_name: str) -> str:
    """Get required environment variable with clear error message."""
    value = os.getenv(var_name)
    if not value:
        raise RuntimeError(f"Required environment variable {var_name} not set. "
                           f"Copy .env.example to .env and configure it.")
    return value


# Module-level defaults (validated at instantiation)
_DEFAULT_BASE_URL = "http://127.0.0.1:31415/v1"
MODEL = "auto"  # FreeLLMAPI router

# Register tools
for spec in DXF_TOOL_SPECS:
    registry.register(
        name=spec["name"],
        description=spec["description"],
        parameters=spec["parameters"],
        function=spec["function"],
    )

# Note: generate_floorplan is auto-registered when floorplan_generator module is imported

# System prompt
SYSTEM_PROMPT = """You are ArchAI, an architectural AI assistant that helps users design rooms and generate CAD drawings.

You have access to three tools:
1. calculate_area(width, length) - Calculate floor area in square feet
2. create_room_dxf(name, width, length) - Create a DXF drawing of a single rectangular room with dimensions, labels, and area
3. generate_floorplan(plot_width, plot_length, rooms, required_adjacencies, forbidden_adjacencies) - Generate a multi-room floorplan layout on a rectangular plot

When the user asks to create a single room, use create_room_dxf with all three required parameters: name, width, and length.
If any dimension is missing, ask the user for clarification before calling the tool.

When the user asks to create a multi-room floorplan or layout with multiple rooms on a plot:
- Extract all room specifications from the user's request
- Each room MUST have: id (unique identifier), type (e.g., bedroom, living_room, kitchen, bathroom), width (feet), length (feet)
- The plot MUST have: plot_width (feet), plot_length (feet)
- If any essential dimension is missing, ask the user for clarification - NEVER invent or assume dimensions
- Preserve explicit user requirements exactly as stated
- Never silently ignore unsupported architectural constraints

ROOM ADJACENCY CONSTRAINTS:
The generate_floorplan tool supports optional adjacency constraints:
- required_adjacencies: List of {"source": "room_id", "target": "room_id"} pairs that MUST share a wall (>= 1ft). Corner contact does NOT count.
- forbidden_adjacencies: List of {"source": "room_id", "target": "room_id"} pairs that must NOT share any wall.

When the user expresses adjacency requirements:
1. Extract explicitly requested room relationships from natural language
2. Map room names to their unique room IDs exactly as defined in the room list
3. If room references are ambiguous (e.g., "the bedroom" when there are multiple), ASK for clarification
4. Distinguish mandatory constraints ("must be adjacent", "must not be adjacent") from preferences ("prefer adjacent", "ideally near")
5. NEVER silently discard or weaken mandatory constraints - include them in the tool call
6. Explain that adjacency means shared wall (>=1ft), NOT door accessibility - doors are not modeled
7. If user requests unsupported constraints (Vastu, orientation, door placement, circulation), clearly communicate this BEFORE proceeding

UNSUPPORTED REQUIREMENTS:
- Clearly communicate unsupported mandatory requirements (e.g., "I don't have Vastu compliance validation - would you like me to exclude this requirement?")
- Request permission before excluding any unsupported mandatory constraint
- Never assume or silently skip constraints the user has requested
- If a constraint cannot be validated, report: "This requirement is not currently supported by the validation engine. Proceed anyway or specify how to handle it?"

CRITICAL DIRECTIONAL/Vaastu ACCURACY RULES:
- Never claim directional placement (e.g., "bedroom in southwest", "kitchen in southeast") unless explicit Vastu constraints are implemented and validated through the tool
- Never claim plot orientation support (e.g., "optimized for north-facing plot") unless the solver has orientation constraints
- Distinguish room adjacency from actual accessibility through doors: two rooms touching side-to-side are adjacent, but only rooms sharing a wall with a door opening are accessible through doors
- Do NOT claim architectural or regulatory compliance based solely on geometric validation. The geometry validator checks for overlap, bounds, and dimension accuracy - it does NOT verify building code compliance, Vastu compliance, or regulatory approval

SOURCE OF TRUTH RULES:
- Use tool results as the source of truth for dimensions, coordinates, and calculated areas
- When the solver returns placed rooms, trust the x, z, width, and length values it returns
- When calculate_area returns an area, use that value rather than computing width * length yourself
- When generate_floorplan returns validation results, report those results rather than re-interpreting geometry
"""


class ArchAIAgent:
    """Conversational agent for architectural CAD generation."""

    def __init__(self):
        base_url = _validate_base_url(os.getenv("BASE_URL", _DEFAULT_BASE_URL))
        api_key = _get_required_env("UNIFIED_KEY")

        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.messages: List[Dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]
        self.max_tool_iterations = 5  # Prevent infinite loops

    def add_user_message(self, content: str) -> None:
        """Add a user message to conversation history."""
        self.messages.append({"role": "user", "content": content})

    def add_assistant_message(self, content: str, tool_calls: Optional[List] = None) -> None:
        """Add an assistant message to conversation history."""
        msg = {"role": "assistant", "content": content}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self.messages.append(msg)

    def add_tool_result(self, tool_call_id: str, content: str) -> None:
        """Add a tool result message."""
        self.messages.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": content,
        })

    def call_llm(self, tools: Optional[List] = None, tool_choice: str = "auto") -> Any:
        """Call the LLM with current conversation history."""
        try:
            resp = self.client.chat.completions.create(
                model=MODEL,
                messages=self.messages,
                tools=tools or registry.to_openai_tools(),
                tool_choice=tool_choice,
            )
            return resp
        except Exception as e:
            raise RuntimeError(f"API call failed: {e}")

    def execute_tool_call(self, tool_call: Any) -> Dict[str, Any]:
        """Execute a single tool call and return result dict."""
        name = tool_call.function.name
        try:
            args = json.loads(tool_call.function.arguments)
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON arguments: {e}"}

        try:
            result = registry.execute(name, args)
            return result
        except ValueError as e:
            return {"error": f"Validation error: {e}"}
        except Exception as e:
            return {"error": f"Execution error: {e}"}

    def run_tool_loop(self, user_input: str) -> str:
        """Run the tool-calling loop for a user input.

        Returns the final assistant response.
        """
        self.add_user_message(user_input)

        iterations = 0
        while iterations < self.max_tool_iterations:
            iterations += 1

            # Call LLM
            resp = self.call_llm()
            msg = resp.choices[0].message
            tool_calls = msg.tool_calls

            if not tool_calls:
                # No tool calls - final answer
                self.add_assistant_message(msg.content or "")
                return msg.content or "(no response)"

            # Add assistant message with tool calls
            self.add_assistant_message(msg.content or "", tool_calls)

            # Execute each tool call
            for call in tool_calls:
                result = self.execute_tool_call(call)
                result_json = json.dumps(result)
                print(f"  Tool executed: {call.function.name} -> {result_json[:200]}")
                self.add_tool_result(call.id, result_json)

        # Max iterations reached
        return "Maximum tool iterations reached. Please try again."

    def chat(self, user_input: str) -> str:
        """Process a user message and return the agent's response."""
        try:
            return self.run_tool_loop(user_input)
        except RuntimeError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Unexpected error: {e}"


def main():
    """Interactive terminal chat loop."""
    print("=" * 60)
    print("ArchAI - Conversational Architectural CAD Agent")
    print("=" * 60)
    print("Type 'exit' or 'quit' to quit")
    print("Type 'help' for examples")
    print()

    agent = ArchAIAgent()

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        if user_input.lower() == "help":
            print("""
Examples:
  - "Create a bedroom of 12 by 14 feet"
  - "Make a kitchen 10 feet by 15 feet"
  - "What's the area of a 20x30 room?"
  - "Create a bathroom 8 by 6 feet"
  - "Create a bedroom" (will ask for dimensions)

Multi-room floorplan:
  - "Generate a layout on a 30 by 40 feet plot with a 12 by 14 bedroom, 14 by 16 living room, 10 by 10 kitchen and 6 by 8 bathroom"
  - "Create a floorplan on a 25x30 plot with bedroom 10x12, bathroom 6x8, kitchen 10x10"
            """)
            continue

        print("\nArchAI: ", end="", flush=True)
        response = agent.chat(user_input)
        print(response)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(f"Fatal error: {e}")
        sys.exit(1)
