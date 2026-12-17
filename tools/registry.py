"""Tool registry for ArchAI agent.

Exposes a lightweight, validated function registry for AI tool calling.
Only explicitly registered functions can be executed.
"""

import json
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass

from .validation import ValidationError, validate_dimension


@dataclass
class ToolSpec:
    """Specification for a registered tool."""
    name: str
    description: str
    parameters: Dict[str, Any]  # JSON Schema
    function: Callable
    required_args: List[str]


class ToolRegistry:
    """Registry of validated tools for AI tool calling."""

    def __init__(self):
        self._tools: Dict[str, ToolSpec] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        function: Callable,
        required_args: Optional[List[str]] = None,
    ) -> None:
        """Register a new tool."""
        if name in self._tools:
            raise ValueError(f"Tool '{name}' already registered")
        if required_args is None:
            required_args = parameters.get("required", [])
        self._tools[name] = ToolSpec(
            name=name,
            description=description,
            parameters=parameters,
            function=function,
            required_args=required_args,
        )

    def get(self, name: str) -> Optional[ToolSpec]:
        """Get tool spec by name."""
        return self._tools.get(name)

    def list(self) -> List[ToolSpec]:
        """List all registered tools."""
        return list(self._tools.values())

    def to_openai_tools(self) -> List[Dict[str, Any]]:
        """Convert to OpenAI tools format for API calls."""
        return [
            {
                "type": "function",
                "function": {
                    "name": spec.name,
                    "description": spec.description,
                    "parameters": spec.parameters,
                },
            }
            for spec in self._tools.values()
        ]

    def validate_args(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and sanitize tool arguments.

        Returns validated args dict, raises ValueError on validation failure.
        """
        spec = self.get(name)
        if not spec:
            raise ValueError(f"Unknown tool: {name}")

        # Check required arguments
        for req in spec.required_args:
            if req not in args:
                raise ValueError(f"Missing required argument: {req}")

        # Validate each argument
        validated = {}
        properties = spec.parameters.get("properties", {})

        for arg_name, arg_value in args.items():
            if arg_name not in properties:
                raise ValueError(f"Unexpected argument: {arg_name}")

            prop_schema = properties[arg_name]
            validated[arg_name] = self._validate_single(arg_name, arg_value, prop_schema)

        return validated

    def _validate_single(self, name: str, value: Any, schema: Dict[str, Any]) -> Any:
        """Validate a single argument against its schema."""
        expected_type = schema.get("type")

        if expected_type == "number":
            return validate_dimension(name, value)

        elif expected_type == "string":
            if not isinstance(value, str):
                raise ValueError(f"{name}: expected string, got {type(value).__name__}")
            if not value.strip():
                raise ValueError(f"{name}: cannot be empty")
            if len(value) > 100:
                raise ValueError(f"{name}: too long (max 100 chars)")
            return value.strip()

        elif expected_type == "integer":
            if isinstance(value, bool):
                raise ValueError(f"{name}: expected integer, got boolean")
            if not isinstance(value, int):
                raise ValueError(f"{name}: expected integer, got {type(value).__name__}")
            if value <= 0:
                raise ValueError(f"{name}: must be positive")
            return value

        return value

    def execute(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Validate args and execute the tool."""
        validated_args = self.validate_args(name, args)
        spec = self.get(name)
        return spec.function(**validated_args)


# Global registry instance
registry = ToolRegistry()
