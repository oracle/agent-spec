# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Tool selection for memory stores."""

from typing import List, Optional, Union

from pydantic import Field, SerializeAsAny
from pydantic.json_schema import SkipJsonSchema
from typing_extensions import Self

from pyagentspec.component import ComponentWithIO
from pyagentspec.memory.memorystore import MemoryStore
from pyagentspec.property import Property
from pyagentspec.tools.toolbox import ToolBox
from pyagentspec.validation_helpers import model_validator_with_error_accumulation
from pyagentspec.versioning import AgentSpecVersionEnum


class MemoryStoreToolSpec(ComponentWithIO):
    """Select a memory operation by name and declare its signature.

    The runtime checks that the declared inputs and outputs match the discovered tool and
    preserve its constraints. Use a string in the tool filter to select an operation by name.
    """

    inputs: List[Property] = Field(default_factory=list)
    """Input properties of the selected tool. An empty list declares zero inputs."""
    outputs: List[Property] = Field(default_factory=list)
    """Output properties of the selected tool. An empty list declares zero outputs."""
    requires_confirmation: bool = False
    """Require confirmation when true, in addition to provider, toolbox, and runtime requirements."""
    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )


ToolFilter = Optional[List[Union[str, MemoryStoreToolSpec]]]


def _validate_tool_filter(tool_filter: ToolFilter) -> None:
    """Check the names declared in a tool filter."""
    seen = set()
    for entry in tool_filter or []:
        name = entry if isinstance(entry, str) else getattr(entry, "name", None)
        if not isinstance(name, str):
            # Partial deserialization reports the field error on the selection itself.
            continue
        if not name.strip() or name in seen:
            raise ValueError(f"Invalid or duplicate memory tool name {name!r}.")
        seen.add(name)


class MemoryStoreToolBox(ToolBox):
    """Expose selected operations of a memory store as tools."""

    memory_store: SerializeAsAny[MemoryStore]
    """Memory store that provides the operations."""
    tool_filter: ToolFilter = None
    """Tool names or signature overrides, with each selected operation listed once.

    ``None`` uses the provider's default toolbox operations. An empty list exposes no tools.
    """

    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )

    def get_tool_spec(self, name: str) -> Optional[ComponentWithIO]:
        """Look up an exposed memory tool's signature during SDK construction.

        A ``MemoryStoreToolSpec`` in the filter supplies the signature directly. For a name
        in the filter, ask the store. With a ``None`` filter, look up the store's default
        toolbox operations. Return ``None`` for unselected tools or unknown signatures.
        """
        if self.tool_filter is not None:
            for entry in self.tool_filter:
                if isinstance(entry, MemoryStoreToolSpec):
                    if getattr(entry, "name", None) == name:
                        return entry
                elif entry == name:
                    break
            else:
                return None

        # Partial deserialization reports a missing store on the toolbox itself.
        store: Optional[MemoryStore] = getattr(self, "memory_store", None)
        if store is None:
            return None
        return store.get_tool_spec(name, default_only=self.tool_filter is None)

    @model_validator_with_error_accumulation
    def _validate_selected_tools(self) -> Self:
        """Check that operation names are unique and nonempty."""
        _validate_tool_filter(self.tool_filter)
        return self
