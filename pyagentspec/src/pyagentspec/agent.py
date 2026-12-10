# Copyright © 2025 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""This module defines several Agent Spec components."""

from typing import Dict, List, Optional, Union

from pydantic import Field, SerializeAsAny
from typing_extensions import Self

from pyagentspec.agenticcomponent import AgenticComponent
from pyagentspec.llms.llmconfig import LlmConfig
from pyagentspec.memory import AgentMemoryConfig, MemoryStore
from pyagentspec.property import Property, _validate_property_names_and_types
from pyagentspec.templating import get_placeholder_properties_from_json_object
from pyagentspec.tools.tool import Tool
from pyagentspec.tools.toolbox import ToolBox
from pyagentspec.transforms import MessageTransform
from pyagentspec.validation_helpers import model_validator_with_error_accumulation
from pyagentspec.versioning import AgentSpecVersionEnum


class Agent(AgenticComponent):
    """
    An agent is a component that can do several rounds of conversation to solve a task.

    It can be executed by itself, or be executed in a flow using an AgentNode.


    Examples
    --------
    >>> from pyagentspec.agent import Agent
    >>> from pyagentspec.property import Property
    >>> expertise_property=Property(
    ...     json_schema={"title": "domain_of_expertise", "type": "string"}
    ... )
    >>> system_prompt = '''You are an expert in {{domain_of_expertise}}.
    ... Please help the users with their requests.'''
    >>> agent = Agent(
    ...     name="Adaptive expert agent",
    ...     system_prompt=system_prompt,
    ...     llm_config=llm_config,
    ...     inputs=[expertise_property],
    ... )

    """

    llm_config: SerializeAsAny[LlmConfig]
    """Configuration of the LLM to use for this Agent"""
    system_prompt: str
    """Initial system prompt used for the initialization of the agent's context"""
    tools: List[SerializeAsAny[Tool]] = Field(default_factory=list)
    """List of tools that the agent can use to fulfil user requests"""
    toolboxes: List[SerializeAsAny[ToolBox]] = Field(default_factory=list)
    """List of toolboxes that are passed to the agent."""
    human_in_the_loop: bool = True
    """Flag that determines if the Agent can request input from the user."""
    transforms: List[MessageTransform] = Field(default_factory=list)
    """Additional message transforms that are applied to the messages before they are passed to the agent's LLM. For example, MessageSummarizationTransform and ConversationSummarizationTransform can be used when the context becomes long."""
    memory: Optional[Union[AgentMemoryConfig, SerializeAsAny[MemoryStore]]] = None
    """Attach a memory store or configure its scope, outputs, tools, and recording behavior.

    The exported agent keeps whichever form you pass in, a store or a memory configuration.
    A bare store enables automatic recording, exposes its default agent tools, and makes all
    store outputs available to matching system prompt placeholders. An explicit configuration
    can select a subset of those outputs and tools. When agent inputs are omitted, the agent
    infers them from the memory attachment and the remaining prompt placeholders. An explicit
    input list must match the inferred input names and preserve the types of exposed memory inputs.
    """
    tool_input_bindings: Dict[str, Dict[str, str]] = Field(default_factory=dict)
    """Map exposed tool names to mappings from tool input names to existing agent input names.

    Use ``"*"`` for every tool with a matching input. A tool-specific binding takes precedence
    for the same input. The agent input type must be castable to the tool input type. The runtime
    supplies the bound values, hides those inputs from the model, and rejects model-supplied values
    for bound inputs.
    """

    def _get_inferred_inputs(self) -> List[Property]:
        """Derive the agent's input names and default schemas from its prompt and memory."""
        prompt_inputs = get_placeholder_properties_from_json_object(
            getattr(self, "system_prompt", "")
        )
        memory = getattr(self, "memory", None)
        if memory is None:
            return prompt_inputs

        # The runtime fills matching prompt placeholders from memory outputs. Omit those
        # names from the agent's inputs, even if the memory attachment also declares them as inputs.
        memory_output_names = {prop.title for prop in memory.outputs or []}
        supplied_names = {prop.title for prop in prompt_inputs} & memory_output_names
        memory_inputs = [prop for prop in memory.inputs or [] if prop.title not in supplied_names]

        # For a name shared by a remaining placeholder and a memory input, keep the memory
        # property's schema and default. Each other placeholder becomes a string input.
        declared_names = supplied_names | {prop.title for prop in memory_inputs}
        return memory_inputs + [prop for prop in prompt_inputs if prop.title not in declared_names]

    @model_validator_with_error_accumulation
    def _validate_memory_inputs(self) -> Self:
        """Validate agent inputs that come from the memory attachment."""
        if self.memory is not None:
            # Check only the memory inputs that the agent exposes. The inferred names
            # already exclude prompt placeholders supplied by memory outputs.
            exposed_names = {prop.title for prop in self._get_inferred_inputs()}
            memory_inputs = [
                prop for prop in self.memory.inputs or [] if prop.title in exposed_names
            ]

            # The agent must declare every exposed memory input with the same name and type.
            # An explicit agent input may supply a different default.
            memory_input_names = {prop.title for prop in memory_inputs}
            _validate_property_names_and_types(
                [prop for prop in self.inputs or [] if prop.title in memory_input_names],
                memory_inputs,
            )
        return self

    @model_validator_with_error_accumulation
    def _validate_tool_input_bindings(self) -> Self:
        """Check that named and wildcard bindings refer to declared agent inputs."""
        # Each binding must name an existing agent input as its source. The runtime resolves
        # the tool and its input names, applies tool-specific bindings over wildcard bindings,
        # and checks type compatibility using the original mapping.
        input_names = {prop.title for prop in self.inputs or []}
        for name, bindings in self.tool_input_bindings.items():
            if missing := set(bindings.values()) - input_names:
                raise ValueError(f"Tool {name!r} binds missing agent inputs: {sorted(missing)}.")
        return self

    def _get_inferred_outputs(self) -> List[Property]:
        return self.outputs or []

    def _versioned_model_fields_to_exclude(
        self, agentspec_version: AgentSpecVersionEnum
    ) -> set[str]:
        fields_to_exclude = set()
        if agentspec_version < AgentSpecVersionEnum.v25_4_2:
            fields_to_exclude.add("toolboxes")
            fields_to_exclude.add("human_in_the_loop")
        if agentspec_version < AgentSpecVersionEnum.v26_1_2:
            fields_to_exclude.add("transforms")
        if agentspec_version < AgentSpecVersionEnum.v26_4_0:
            fields_to_exclude.update({"memory", "tool_input_bindings"})
        return fields_to_exclude

    def _infer_min_agentspec_version_from_configuration(self) -> AgentSpecVersionEnum:
        parent_min_version = super()._infer_min_agentspec_version_from_configuration()
        current_object_min_version = self.min_agentspec_version
        if self.toolboxes or not self.human_in_the_loop:
            # We first check if the component requires toolboxes)
            # If that's the case, we set the min version to 25.4.2, when toolboxes were introduced
            # Similarly, human_in_the_loop was only added in 25.4.2 (human_in_the_loop=True was
            # the de-facto default before)
            current_object_min_version = max(
                current_object_min_version, AgentSpecVersionEnum.v25_4_2
            )
        if self.transforms:
            current_object_min_version = max(
                current_object_min_version, AgentSpecVersionEnum.v26_1_2
            )
        if self.memory is not None or self.tool_input_bindings:
            current_object_min_version = max(
                current_object_min_version, AgentSpecVersionEnum.v26_4_0
            )
        return max(parent_min_version, current_object_min_version)
