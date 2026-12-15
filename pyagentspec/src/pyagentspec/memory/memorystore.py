# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Base specification for a conversation memory provider."""

from typing import Any, Dict, List, Optional

from pydantic import Field
from pydantic.json_schema import SkipJsonSchema
from typing_extensions import Self

from pyagentspec.component import ComponentWithIO
from pyagentspec.property import Property, _validate_property_names_and_types
from pyagentspec.validation_helpers import model_validator_with_error_accumulation
from pyagentspec.versioning import AgentSpecVersionEnum


class MemoryStore(ComponentWithIO, abstract=True):
    """Describe a provider that stores conversation messages and retrieves memory-derived values.

    Each provider defines how it persists records, extracts memories, and exposes scoped tools.
    The inputs describe the runtime values the store needs, including its scope properties.
    The outputs describe the available values, which a memory configuration can select.
    """

    scope_properties: List[Property]
    """Properties used to group records by user, agent, thread, or a provider-defined scope.

    The store's inputs must include each scope property with the same name and JSON Schema type.
    """
    default_memory_store_config: Dict[str, Any] = Field(default_factory=dict)
    """Provider-defined configuration options used by default."""
    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )

    def _get_inferred_inputs(self) -> List[Property]:
        """Use the scope properties as the default runtime input signature."""
        return (
            self.inputs
            if self.inputs is not None
            else list(getattr(self, "scope_properties", None) or [])
        )

    def get_tool_spec(self, name: str, default_only: bool = False) -> Optional[ComponentWithIO]:
        """Look up the SDK's definition of a named memory operation.

        With ``default_only=True``, search only the store's default toolbox operations.
        Return ``None`` if the operation is outside the selection or its signature is unknown.
        """
        return None

    def _validate_store_config(self, config: Dict[str, Any]) -> None:
        """Validate options supported by the specific memory provider."""

    @model_validator_with_error_accumulation
    def _validate_scope_and_config(self) -> Self:
        """Check that the store exposes its scope and accepts its default options."""
        # Scope names must be unique, and every scope property must appear in the
        # store's inputs with the same name and type.
        self._validate_no_duplicate_properties(self.scope_properties)
        _validate_property_names_and_types(self.scope_properties, self.inputs or [], subset=True)

        # Validate the store's default configuration names and values using the provider's rules.
        self._validate_store_config(self.default_memory_store_config)
        return self
