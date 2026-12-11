# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Memory attachments for agents and flows."""

from typing import Any, Dict, List, Optional

from pydantic import Field, SerializeAsAny
from pydantic.json_schema import SkipJsonSchema
from typing_extensions import Self

from pyagentspec.component import ComponentWithIO
from pyagentspec.memory.memorystore import MemoryStore
from pyagentspec.property import (
    Property,
    _validate_property_names_and_types,
    property_is_castable_to,
)
from pyagentspec.validation_helpers import model_validator_with_error_accumulation
from pyagentspec.versioning import AgentSpecVersionEnum


class MemoryConfig(ComponentWithIO, abstract=True):
    """Attach a memory store and configure how an agent or flow uses it.

    When ``inputs`` or ``outputs`` are omitted, PyAgentSpec uses the corresponding store list.
    An explicit ``inputs`` list must declare every store input by name. Each exposed input type
    must be castable to the matching store input type. An explicit ``outputs`` list can select
    a subset by name. Each selected store output type must be castable to the exposed type.
    """

    memory_store: SerializeAsAny[MemoryStore]
    """Memory store used by the owning component."""
    memory_store_config: Dict[str, Any] = Field(default_factory=dict)
    """Provider options that override the defaults declared on the store."""
    scope_property_bindings: Dict[str, str] = Field(default_factory=dict)
    """Map scope property names to attributes on the owning component.

    Multiple scope properties may use the same attribute if its value satisfies each schema.
    A bound property remains an input. The runtime resolves its value from the binding,
    execution input, or property default, in that order.
    """
    auto_sync: bool = True
    """Whether the runtime automatically sends newly recorded messages to the store.

    Memory outputs and selected tools remain available when automatic recording is disabled.
    """

    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )

    def _get_inferred_inputs(self) -> List[Property]:
        """Use the store's full input list when the configuration omits its inputs."""
        if self.inputs is not None:
            return self.inputs
        store: Optional[MemoryStore] = getattr(self, "memory_store", None)
        return list(store.inputs or []) if store is not None else []

    def _get_inferred_outputs(self) -> List[Property]:
        """Forward all store outputs unless the attachment selects a subset."""
        if self.outputs is not None:
            return self.outputs
        store = getattr(self, "memory_store", None)
        return list(store.outputs or []) if store else []

    @model_validator_with_error_accumulation
    def _validate_store_contract(self) -> Self:
        """Validate the attachment's interface, options, and scope targets."""
        store = getattr(self, "memory_store", None)
        scope = getattr(store, "scope_properties", None)
        if store is None or scope is None:
            # Partial loading reports missing fields on the component that owns them.
            return self
        scope_names = {prop.title for prop in scope}

        # The attachment must declare every store input by name. Its input types must
        # be castable to the matching store input types because values flow to the store.
        _validate_property_names_and_types(
            self.inputs or [], store.inputs or [], types_match=property_is_castable_to
        )

        # The attachment may expose any subset of store outputs by name. Values flow
        # from the store to the attachment, so check castability from store to exposed type.
        _validate_property_names_and_types(
            self.outputs or [],
            store.outputs or [],
            subset=True,
            types_match=lambda exposed, original: property_is_castable_to(original, exposed),
        )

        # The attachment owns the overrides. The store type defines the allowed option
        # names and values for both these overrides and the store's defaults.
        store._validate_store_config(self.memory_store_config)

        # Binding keys must name scope properties declared by the store. The runtime
        # resolves the owning component attributes named in the binding values.
        if unknown := self.scope_property_bindings.keys() - scope_names:
            raise ValueError(f"Unknown scope properties in bindings: {sorted(unknown)}.")
        return self
