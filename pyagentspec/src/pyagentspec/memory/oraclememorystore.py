# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Specification for an Oracle Agent Memory store."""

from functools import lru_cache
from typing import Any, Dict, List, Optional

from jsonschema import Draft202012Validator
from pydantic import Field, SerializeAsAny
from typing_extensions import Self

from pyagentspec.datastores.oracle import OracleDatabaseConnectionConfig
from pyagentspec.embedders import EmbedderConfig
from pyagentspec.llms.llmconfig import LlmConfig
from pyagentspec.memory.memorystore import MemoryStore
from pyagentspec.memory.tools import MemoryStoreToolSpec
from pyagentspec.property import (
    BooleanProperty,
    IntegerProperty,
    Property,
    StringProperty,
    _validate_property_names_and_types,
)
from pyagentspec.validation_helpers import model_validator_with_error_accumulation

_SCOPE_NAMES = ("$user_id", "$agent_id", "$thread_id")
_DEFAULT_TOOLBOX_TOOLS = {"search", "add_memory", "get_context_card", "get_summary"}


def _scope_properties() -> List[Property]:
    """Create fresh schemas for the Oracle user, agent, and thread scope."""
    return [Property(title=name, type=["null", "string"]) for name in _SCOPE_NAMES]


def _memory_outputs() -> List[Property]:
    """Declare the memory values the store can supply to an agent or flow."""
    return [StringProperty(title="context_card"), StringProperty(title="summary")]


_POSITIVE_INTEGER_OR_NULL = {"type": ["integer", "null"], "minimum": 1}
# With -1, windows use the full append batch and frequencies trigger on each append.
_WINDOW_OR_FREQUENCY = {"anyOf": [_POSITIVE_INTEGER_OR_NULL, {"const": -1}]}
_STORE_OPTIONS = Draft202012Validator(
    {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "extract_memories": {"type": "boolean"},
            "max_message_token_length": _POSITIVE_INTEGER_OR_NULL,
            "message_shortening_input_token_limit": _POSITIVE_INTEGER_OR_NULL,
            "memory_extraction_window": _WINDOW_OR_FREQUENCY,
            "context_summary_update_frequency": _WINDOW_OR_FREQUENCY,
            "memory_extraction_frequency": _WINDOW_OR_FREQUENCY,
            "memory_extraction_token_limit": _POSITIVE_INTEGER_OR_NULL,
            "context_card_token_limit": _POSITIVE_INTEGER_OR_NULL,
            "enable_context_summary": {"type": ["boolean", "null"]},
            "search_strategy": {"enum": [None, "hybrid", "vector", "keyword"]},
            "schema_policy": {
                "enum": [
                    None,
                    "require_existing",
                    "create_if_empty",
                    "create_if_necessary",
                    "recreate",
                ],
            },
        },
    }
)


class OracleAgentMemoryStore(MemoryStore):
    """Connect to a named Oracle Agent Memory store in Oracle Database.

    The store records messages and extracts memories scoped by user, agent, and thread.
    It exposes the formatted context card and conversation summary. Its default agent tools
    are ``search`` and ``add_memory``. The default toolbox also includes ``get_context_card``
    and ``get_summary``.
    """

    scope_properties: List[Property] = Field(default_factory=_scope_properties)
    """The nullable string properties ``$user_id``, ``$agent_id``, and ``$thread_id``."""
    memory_store_id: str = Field(min_length=1)
    """Name of the Oracle Agent Memory store."""
    connection_config: Optional[SerializeAsAny[OracleDatabaseConnectionConfig]] = None
    """Oracle Database connection. ``None`` delegates connection settings to the runtime or provider."""
    embedder_config: Optional[SerializeAsAny[EmbedderConfig]] = None
    """Embedding model configuration. ``None`` uses the runtime or provider's settings."""
    llm_config: Optional[SerializeAsAny[LlmConfig]] = None
    """LLM configuration. ``None`` uses the runtime or provider's settings."""

    def _get_inferred_outputs(self) -> List[Property]:
        """Expose the context card and summary from the managed store."""
        return _memory_outputs()

    @model_validator_with_error_accumulation
    def _validate_oracle_scope_and_io(self) -> Self:
        """Enforce the fixed names and types of Oracle's store interface."""
        _validate_property_names_and_types(self.scope_properties, _scope_properties())
        _validate_property_names_and_types(self.inputs or [], _scope_properties())
        _validate_property_names_and_types(self.outputs or [], _memory_outputs())
        return self

    def _validate_store_config(self, config: Dict[str, Any]) -> None:
        """Check the Oracle provider option names and values."""
        error = next(_STORE_OPTIONS.iter_errors(config), None)
        if error is not None:
            option = next(iter(error.path), "options")
            raise ValueError(f"Invalid Oracle Agent Memory {option}: {error.message}.")

    def get_tool_spec(self, name: str, default_only: bool = False) -> Optional[MemoryStoreToolSpec]:
        """Return a copy of the Oracle operation's declared signature if available.

        With ``default_only=True``, consider only the default Oracle toolbox operations.
        """
        if default_only and name not in _DEFAULT_TOOLBOX_TOOLS:
            return None
        spec = self._oracle_tool_specs().get(name)
        return spec.model_copy(deep=True) if spec is not None else None

    @staticmethod
    @lru_cache(maxsize=1)
    def _oracle_tool_specs() -> Dict[str, MemoryStoreToolSpec]:
        """Build the tool schemas once because all Oracle stores share the same signatures."""

        def optional(name: str, value_type: str) -> Property:
            """Declare a nullable provider argument that callers can omit."""
            return Property(title=name, type=["null", value_type], default=None)

        # Operation signatures use the provider scope independently of attachment defaults.
        scope_properties = _scope_properties()
        metadata = optional("metadata", "object")
        memory_id = StringProperty(title="memory_id")
        result_fields = {
            "id": {"type": ["null", "string"]},
            "content": {"type": "string"},
            "formatted_content": {"type": "string"},
            "record_type": {"type": "string"},
            "timestamp": {"type": ["null", "string"]},
            "metadata": {"type": ["null", "object"]},
            # The dollar prefix names inputs that carry scope. Results use provider field names.
            **{name[1:]: {"type": ["null", "string"]} for name in _SCOPE_NAMES},
            "distance": {"type": "number"},
        }
        specs = [
            MemoryStoreToolSpec(
                name="search",
                inputs=[
                    StringProperty(title="query"),
                    *scope_properties,
                    # The flag is fixed so callers cannot turn off exact user matching.
                    Property(
                        title="exact_user_match",
                        json_schema={"const": True},
                        type="boolean",
                        default=True,
                    ),
                    optional("exact_agent_match", "boolean"),
                    optional("exact_thread_match", "boolean"),
                    optional("max_results", "integer"),
                    Property(
                        title="record_types",
                        type=["null", "array"],
                        default=None,
                        json_schema={"items": {"type": "string"}},
                    ),
                    optional("metadata_filter", "object"),
                ],
                outputs=[
                    Property(
                        title="results",
                        type="array",
                        json_schema={
                            "items": {
                                "type": "object",
                                "properties": result_fields,
                                "required": list(result_fields),
                            }
                        },
                    )
                ],
            ),
            MemoryStoreToolSpec(
                name="add_memory",
                inputs=[
                    StringProperty(title="content"),
                    *scope_properties,
                    optional("memory_id", "string"),
                    metadata,
                ],
                outputs=[memory_id],
            ),
            MemoryStoreToolSpec(
                name="update_memory",
                inputs=[memory_id, optional("content", "string"), metadata],
                outputs=[memory_id],
            ),
            MemoryStoreToolSpec(
                name="delete_memory",
                requires_confirmation=True,
                inputs=[memory_id],
                outputs=[IntegerProperty(title="deleted_count")],
            ),
            MemoryStoreToolSpec(
                name="get_context_card",
                inputs=[
                    *scope_properties,
                    optional("fallback_message_count", "integer"),
                    optional("max_relevant_results", "integer"),
                    optional("max_recent_messages", "integer"),
                ],
                outputs=[StringProperty(title="context_card")],
            ),
            MemoryStoreToolSpec(
                name="get_summary",
                inputs=[
                    *scope_properties,
                    optional("except_last", "integer"),
                    optional("token_budget", "integer"),
                ],
                outputs=[StringProperty(title="summary")],
            ),
        ]
        # Profile operations address a user or agent directly and require its identifier.
        for scope_name in ("$user_id", "$agent_id"):
            profile = scope_name[1:-3]
            profile_id = StringProperty(title=scope_name)
            specs.extend(
                [
                    MemoryStoreToolSpec(
                        name=f"add_{profile}",
                        inputs=[profile_id, StringProperty(title="information")],
                        outputs=[StringProperty(title=scope_name[1:])],
                    ),
                    MemoryStoreToolSpec(
                        name=f"delete_{profile}",
                        requires_confirmation=True,
                        inputs=[profile_id, BooleanProperty(title="cascade", default=True)],
                        outputs=[IntegerProperty(title="deleted_count")],
                    ),
                ]
            )
        return {spec.name: spec for spec in specs}
