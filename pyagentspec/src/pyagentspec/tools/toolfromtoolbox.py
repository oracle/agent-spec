# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Specification for a single tool selected from a toolbox."""

from copy import deepcopy
from typing import Any, List, Literal

from pydantic import Field, SerializeAsAny, model_validator
from pydantic.json_schema import SkipJsonSchema

from pyagentspec.property import Property
from pyagentspec.tools.tool import Tool
from pyagentspec.tools.toolbox import ToolBox
from pyagentspec.versioning import AgentSpecVersionEnum


class ToolFromToolBox(Tool):
    """Select a named toolbox tool for use as a standalone tool, including in a ToolNode.

    PyAgentSpec fills in omitted inputs and outputs from the toolbox's known tool definition.
    If the toolbox cannot provide a signature, supply both lists explicitly. Use an empty
    list to declare zero inputs or outputs. Explicit lists are kept as supplied and the
    exported tool includes both lists for flow wiring.

    The runtime discovers the tool, checks its signature, and applies confirmation requirements.
    """

    toolbox: SerializeAsAny[ToolBox]
    """Toolbox that provides the tool."""
    tool_name: str = Field(min_length=1)
    """Name under which the tool is exposed by the referenced toolbox."""

    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )

    def _get_inferred_inputs(self) -> List[Property]:
        return self.inputs if self.inputs is not None else self._get_tool_properties("inputs")

    def _get_inferred_outputs(self) -> List[Property]:
        return self.outputs if self.outputs is not None else self._get_tool_properties("outputs")

    def _get_tool_properties(self, field: Literal["inputs", "outputs"]) -> List[Property]:
        """Copy a known declaration so the wrapper owns its input and output schemas."""
        toolbox = getattr(self, "toolbox", None)
        name = getattr(self, "tool_name", None)
        if not isinstance(toolbox, ToolBox) or not isinstance(name, str) or not name:
            return []
        definition = toolbox.get_tool_spec(name)
        if definition is None:
            return []
        properties = definition.inputs if field == "inputs" else definition.outputs
        return deepcopy(properties or [])

    @model_validator(mode="before")
    @classmethod
    def _require_explicit_inputs_and_outputs_for_unknown_tools(cls, values: Any) -> Any:
        """Require explicit declarations when the toolbox cannot supply a signature."""
        if not isinstance(values, dict):
            return values
        missing = [field for field in ("inputs", "outputs") if values.get(field) is None]
        if not missing:
            return values

        toolbox, name = values.get("toolbox"), values.get("tool_name")
        if not isinstance(toolbox, ToolBox) or not isinstance(name, str) or not name:
            return values

        # ComponentWithIO defaults an unknown signature to empty lists. Validate the
        # omission before that happens so callers can explicitly declare zero inputs or outputs.
        definition = toolbox.get_tool_spec(name)
        for field in missing:
            if getattr(definition, field, None) is None:
                raise ValueError(
                    f"Provide {field} for toolbox tool {name!r} without a known schema."
                )
        return values
