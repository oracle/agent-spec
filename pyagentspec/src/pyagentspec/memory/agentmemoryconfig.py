# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Memory attachments for agents."""

from typing_extensions import Self

from pyagentspec.memory.memoryconfig import MemoryConfig
from pyagentspec.memory.tools import ToolFilter, _validate_tool_filter
from pyagentspec.validation_helpers import model_validator_with_error_accumulation


class AgentMemoryConfig(MemoryConfig):
    """Configure recording, prompt values, and memory tools for an agent.

    The runtime uses selected memory outputs to fill matching system prompt placeholders.
    A name filled by a memory output in the prompt is omitted from the agent's inputs.
    """

    tool_filter: ToolFilter = None
    """Tool names or signature overrides selected from the store.

    ``None`` uses the provider's default agent tools. An empty list exposes no memory tools.
    """

    @model_validator_with_error_accumulation
    def _validate_selected_tools(self) -> Self:
        """Check that operation names are unique and nonempty."""
        _validate_tool_filter(self.tool_filter)
        return self
