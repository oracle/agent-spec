# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

import json

import pytest
from jsonschema import Draft202012Validator

from pyagentspec.agent import Agent
from pyagentspec.embedders import RemoteEmbedder
from pyagentspec.flows.flowbuilder import FlowBuilder
from pyagentspec.flows.nodes import EndNode, StartNode, ToolNode
from pyagentspec.llms import OpenAiConfig
from pyagentspec.memory import (
    AgentMemoryConfig,
    FlowMemoryConfig,
    MemoryStore,
    MemoryStoreToolBox,
    MemoryStoreToolSpec,
    OracleAgentMemoryStore,
)
from pyagentspec.property import (
    BooleanProperty,
    IntegerProperty,
    Property,
    StringProperty,
)
from pyagentspec.serialization import AgentSpecDeserializer, AgentSpecSerializer
from pyagentspec.tools import ServerTool, ToolFromToolBox
from pyagentspec.versioning import AgentSpecVersionEnum


def make_agent(**kwargs):
    return Agent(
        name="support",
        system_prompt="Context: {{context_card}}. Topic: {{topic}}.",
        llm_config=OpenAiConfig(name="llm", model_id="model"),
        **kwargs,
    )


def test_agent_preserves_a_direct_memory_store_and_uses_its_ports():
    store = OracleAgentMemoryStore(name="support_memory", memory_store_id="support_memory")
    agent = make_agent(memory=store)
    assert store.memory_store_id == "support_memory"
    assert agent.memory == store
    assert {p.title for p in agent.inputs} == {"$user_id", "$agent_id", "$thread_id", "topic"}
    assert agent.outputs == []

    serializer = AgentSpecSerializer()
    config = serializer.to_dict(agent)
    restored = AgentSpecDeserializer().from_dict(config)
    assert isinstance(restored.memory, OracleAgentMemoryStore)
    assert serializer.to_dict(restored) == config


def test_memory_round_trip_and_version():
    store = OracleAgentMemoryStore(
        name="store label",
        memory_store_id="provider_store",
        embedder_config=RemoteEmbedder(name="embedding", url="https://example.com", model_id="v1"),
        default_memory_store_config={"extract_memories": False},
    )
    agent = make_agent(
        memory=AgentMemoryConfig(
            name="memory",
            memory_store=store,
            auto_sync=False,
            tool_filter=[],
            scope_property_bindings={"$agent_id": "id", "$thread_id": "id"},
            inputs=[
                store.inputs[0],
                store.inputs[1],
                Property(title="$thread_id", type=["null", "string"], default=None),
            ],
        ),
        inputs=[
            store.inputs[0],
            Property(title="$agent_id", type=["null", "string"], default="explicit"),
            store.inputs[2],
            StringProperty(title="topic"),
        ],
    )
    serializer = AgentSpecSerializer()
    serialized = serializer.to_json(agent, agentspec_version=AgentSpecVersionEnum.v26_4_0)
    Draft202012Validator(Agent.model_json_schema(only_core_components=True)).validate(
        json.loads(serialized)
    )
    loaded = AgentSpecDeserializer().from_json(serialized)
    assert serializer.to_dict(loaded) == json.loads(serialized)
    assert {p.title: p.default for p in loaded.inputs}["$agent_id"] == "explicit"
    with pytest.raises(ValueError, match="26.4.0"):
        serializer.to_json(agent, agentspec_version=AgentSpecVersionEnum.v26_3_1)
    with pytest.raises(ValueError, match="26.4.0"):
        AgentSpecDeserializer().from_json(serialized.replace('"26.4.0"', '"26.3.1"'))
    plain = json.loads(
        serializer.to_json(make_agent(), agentspec_version=AgentSpecVersionEnum.v26_3_1)
    )
    assert "memory" not in plain
    assert "tool_input_bindings" not in plain


def test_memory_config_validates_declared_scope_and_options():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    with pytest.raises(ValueError, match=r"\$user_id"):
        AgentMemoryConfig(name="config", memory_store=store, inputs=[])
    with pytest.raises(ValueError, match="unknown"):
        AgentMemoryConfig(name="config", memory_store=store, memory_store_config={"unknown": True})
    with pytest.raises(ValueError, match="Unknown scope properties in bindings"):
        AgentMemoryConfig(
            name="config", memory_store=store, scope_property_bindings={"other": "id"}
        )


def test_memory_config_preserves_explicit_input_declarations():
    agent_scope = Property(
        title="$agent_id",
        type=["null", "string"],
        description="Identifier used by the store",
        default="support",
        json_schema={"pattern": "^[a-z]+$"},
    )
    user_scope = Property(title="$user_id", type=["null", "string"], default="guest")
    thread_scope = Property(title="$thread_id", type=["null", "string"])
    store = OracleAgentMemoryStore(
        name="store",
        memory_store_id="store",
        scope_properties=[user_scope, agent_scope, thread_scope],
    )

    user_override = Property(title="$user_id", type=["null", "string"])
    agent_override = Property(
        title="$agent_id",
        type=["null", "string"],
        description="Attachment-specific annotation",
        default=None,
    )
    memory = FlowMemoryConfig(
        name="memory", memory_store=store, inputs=[user_override, agent_override, thread_scope]
    )

    assert memory.inputs == [user_override, agent_override, thread_scope]
    assert store.inputs == [user_scope, agent_scope, thread_scope]


def test_flow_uses_a_scope_input_type_castable_to_the_store_type():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    agent_id = StringProperty(title="$agent_id", default="support")
    memory = FlowMemoryConfig(
        name="memory", memory_store=store, inputs=[store.inputs[0], agent_id, store.inputs[2]]
    )
    start = StartNode(name="start", inputs=memory.inputs)
    end = EndNode(name="end", outputs=[agent_id])
    flow = (
        FlowBuilder()
        .with_memory(memory)
        .add_sequence([start, end])
        .add_data_edge(start, end, "$agent_id")
        .build()
    )

    assert agent_id in flow.inputs
    assert store.inputs[1].type == ["null", "string"]


def test_memory_config_rejects_scope_input_types_that_cannot_cast_to_the_store():
    class NumberedMemoryStore(MemoryStore):
        pass

    store = NumberedMemoryStore(name="store", scope_properties=[IntegerProperty(title="scope")])
    with pytest.raises(ValueError, match="incompatible type for 'scope'"):
        FlowMemoryConfig(
            name="memory",
            memory_store=store,
            inputs=[StringProperty(title="scope")],
        )


def test_memory_config_exposes_castable_non_scope_inputs_and_outputs():
    class SearchMemoryStore(MemoryStore):
        pass

    store = SearchMemoryStore(
        name="store",
        scope_properties=[],
        inputs=[StringProperty(title="query")],
        outputs=[IntegerProperty(title="count")],
    )
    memory = FlowMemoryConfig(
        name="memory",
        memory_store=store,
        inputs=[IntegerProperty(title="query")],
        outputs=[StringProperty(title="count")],
    )
    start = StartNode(name="start", inputs=memory.inputs, outputs=[*memory.inputs, *memory.outputs])
    end = EndNode(name="end", outputs=memory.outputs)
    flow = FlowBuilder().with_memory(memory).add_sequence([start, end]).build()

    assert flow.inputs == [IntegerProperty(title="query")]
    assert flow.start_node.outputs[-1] == StringProperty(title="count")


def test_agent_memory_does_not_complete_an_explicit_input_list():
    with pytest.raises(ValueError, match=r"\$"):
        make_agent(
            memory=OracleAgentMemoryStore(name="store", memory_store_id="store"),
            inputs=[StringProperty(title="topic")],
        )


def test_agent_uses_the_declared_memory_schema_for_shared_prompt_inputs():
    class TopicMemoryStore(MemoryStore):
        pass

    topic = IntegerProperty(title="topic", default=1)
    store = TopicMemoryStore(name="store", scope_properties=[topic])
    agent = make_agent(memory=store)
    assert [prop for prop in agent.inputs if prop.title == "topic"] == [topic]

    with pytest.raises(ValueError, match="incompatible type for 'topic'"):
        make_agent(
            memory=store,
            inputs=[StringProperty(title="topic"), StringProperty(title="context_card")],
        )


def test_flow_memory_start_outputs_and_explicit_tool_round_trip():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    config = FlowMemoryConfig(name="config", memory_store=store)
    toolbox = MemoryStoreToolBox(name="toolbox", memory_store=store)
    tool = ToolFromToolBox(
        name="context",
        toolbox=toolbox,
        tool_name="get_context_card",
    )
    start = StartNode(name="start", inputs=config.inputs, outputs=[*config.inputs, *config.outputs])
    node = ToolNode(name="read memory", tool=tool)
    end = EndNode(name="end", outputs=[StringProperty(title="context_card")])
    builder = (
        FlowBuilder()
        .with_memory(config)
        .add_node(start)
        .add_node(node)
        .add_node(end)
        .add_edge(start, node)
        .add_edge(node, end)
        .add_data_edge(start, node, "$user_id")
        .add_data_edge(start, node, "$agent_id")
        .add_data_edge(start, node, "$thread_id")
        .add_data_edge(node, end, "context_card")
    )
    flow = builder.build()
    assert flow.inputs == config.inputs
    loaded = AgentSpecDeserializer().from_json(AgentSpecSerializer().to_json(flow))
    assert AgentSpecSerializer().to_dict(loaded) == AgentSpecSerializer().to_dict(flow)
    assert loaded.memory.memory_store.id == loaded.nodes[1].tool.toolbox.memory_store.id
    assert [p.title for p in loaded.start_node.outputs] == [
        "$user_id",
        "$agent_id",
        "$thread_id",
        "context_card",
        "summary",
    ]


def test_tool_bindings_preserve_runtime_tool_names_and_validate_source_inputs():
    tool = ServerTool(name="lookup", inputs=[StringProperty(title="key")], outputs=[])
    bindings = {"*": {"key": "context_card"}, "namespace.lookup": {"key": "topic"}}
    agent = make_agent(tools=[tool], tool_input_bindings=bindings)
    assert agent.tool_input_bindings == bindings

    with pytest.raises(ValueError, match="missing agent inputs"):
        make_agent(tools=[tool], tool_input_bindings={"namespace.lookup": {"key": "missing"}})


def test_tool_binding_preserves_declared_mapping_for_runtime_validation():
    tool = ServerTool(name="lookup", inputs=[IntegerProperty(title="limit")], outputs=[])
    bindings = {"lookup": {"limit": "topic"}}
    assert make_agent(tools=[tool], tool_input_bindings=bindings).tool_input_bindings == bindings


def test_builder_attaches_memory_without_replacing_start_node_or_edges():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    config = FlowMemoryConfig(name="memory", memory_store=store)
    start = StartNode(name="start", inputs=config.inputs)
    end = EndNode(name="end", outputs=config.inputs[:1])
    builder = FlowBuilder().add_sequence([start, end]).add_data_edge(start, end, "$user_id")
    original = builder.with_memory(config).build()
    replacement = FlowMemoryConfig(name="replacement", memory_store=store, outputs=[])
    updated = builder.with_memory(replacement).build()

    assert original.memory == config
    assert updated.memory == replacement
    assert updated.start_node == original.start_node == start
    assert updated.control_flow_connections == original.control_flow_connections
    assert updated.data_flow_connections == original.data_flow_connections
    assert updated.start_node.outputs == start.inputs


def test_flow_can_forward_an_input_named_like_an_unselected_memory_output():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    context = StringProperty(title="context_card", default="supplied by caller")
    start = StartNode(name="start", inputs=[*store.inputs, context])
    flow = FlowBuilder().with_memory(store).add_sequence([start, EndNode(name="end")]).build()

    assert flow.start_node.outputs == [*store.inputs, context]
    assert flow.memory.outputs == store.outputs


@pytest.mark.parametrize(
    "output",
    [StringProperty(title="unknown"), IntegerProperty(title="context_card")],
    ids=["unknown_name", "incompatible_type"],
)
@pytest.mark.parametrize("with_memory", [False, True], ids=["without_memory", "with_memory"])
def test_flow_rejects_start_node_outputs_without_a_matching_source(output, with_memory):
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    start = StartNode(name="start", inputs=store.inputs, outputs=[*store.inputs, output])
    builder = FlowBuilder().add_sequence([start, EndNode(name="end")])
    if with_memory:
        builder.with_memory(store)
    with pytest.raises(
        ValueError, match=rf"Invalid StartNode outputs.*incompatible type for '{output.title}'"
    ):
        builder.build()


def test_toolbox_and_wrapper_preserve_their_own_confirmation_flags():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    selection = MemoryStoreToolSpec(
        name="delete_memory",
        inputs=[StringProperty(title="memory_id")],
        outputs=[IntegerProperty(title="deleted_count")],
        requires_confirmation=True,
    )
    toolbox = MemoryStoreToolBox(
        name="tools", memory_store=store, tool_filter=[selection], requires_confirmation=True
    )
    tool = ToolFromToolBox(
        name="delete",
        toolbox=toolbox,
        tool_name="delete_memory",
        inputs=selection.inputs,
        outputs=selection.outputs,
    )
    serialized = AgentSpecSerializer().to_yaml(tool)
    loaded = AgentSpecDeserializer().from_yaml(serialized)
    assert not loaded.requires_confirmation
    assert loaded.toolbox.requires_confirmation
    assert loaded.toolbox.tool_filter[0].requires_confirmation
    assert loaded.inputs == [StringProperty(title="memory_id")]
    assert loaded.outputs == [IntegerProperty(title="deleted_count")]
    assert AgentSpecSerializer().to_yaml(loaded) == serialized


@pytest.mark.parametrize(
    "store_fields", [{}, {"memory_store_id": ""}], ids=["missing_store_id", "empty_store_id"]
)
def test_partial_memory_store_reports_an_invalid_store_id(store_fields):
    errors = Agent.get_validation_errors(
        {
            "name": "agent",
            "system_prompt": "Help the customer.",
            "llm_config": {
                "component_type": "OpenAiConfig",
                "name": "llm",
                "model_id": "model",
            },
            "memory": {
                "component_type": "OracleAgentMemoryStore",
                "name": "store",
                **store_fields,
            },
        }
    )
    assert any(error.loc == ("memory", "memory_store_id") for error in errors)


def test_scope_binding_is_preserved_without_resolving_its_value():
    class WorkspaceMemoryStore(MemoryStore):
        pass

    store = WorkspaceMemoryStore(
        name="workspace store",
        scope_properties=[
            Property(title="workspace", json_schema={"$ref": "https://example.invalid/scope"}),
        ],
    )
    bindings = {"workspace": "id"}
    memory = AgentMemoryConfig(name="memory", memory_store=store, scope_property_bindings=bindings)
    agent = make_agent(memory=memory)
    assert agent.memory.scope_property_bindings == bindings


def test_explicit_tool_signature_is_preserved():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    inputs = [BooleanProperty(title="exact_user_match", default=False)]
    selection = MemoryStoreToolSpec(name="search", inputs=inputs)
    toolbox = MemoryStoreToolBox(name="tools", memory_store=store, tool_filter=[selection])
    explicit_outputs = [StringProperty(title="declared_result")]
    tool = ToolFromToolBox(
        name="search", toolbox=toolbox, tool_name="search", inputs=inputs, outputs=explicit_outputs
    )
    loaded = AgentSpecDeserializer().from_dict(AgentSpecSerializer().to_dict(tool))
    assert loaded.inputs == loaded.toolbox.tool_filter[0].inputs == inputs
    assert loaded.outputs == explicit_outputs


def test_memory_tool_filter_rejects_duplicate_names():
    store = OracleAgentMemoryStore(name="store", memory_store_id="store")
    with pytest.raises(ValueError, match="duplicate memory tool name"):
        MemoryStoreToolBox(
            name="tools",
            memory_store=store,
            tool_filter=["search", MemoryStoreToolSpec(name="search")],
        )


def test_partial_agent_reports_missing_memory_store():
    data = AgentSpecSerializer().to_dict(
        make_agent(), agentspec_version=AgentSpecVersionEnum.v26_4_0
    )
    data["memory"] = {"component_type": "AgentMemoryConfig", "name": "unfinished"}
    assert any(
        error.loc == ("memory", "memory_store") for error in Agent.get_validation_errors(data)
    )
    assert isinstance(Agent.build_from_partial_config(data).memory, AgentMemoryConfig)


def test_partial_tool_wrapper_reports_missing_toolbox_store():
    data = {
        "name": "read memory",
        "tool_name": "get_context_card",
        "toolbox": {"component_type": "MemoryStoreToolBox", "name": "memory tools"},
    }
    assert any(
        error.loc == ("toolbox", "memory_store")
        for error in ToolFromToolBox.get_validation_errors(data)
    )
    assert isinstance(ToolFromToolBox.build_from_partial_config(data).toolbox, MemoryStoreToolBox)


@pytest.mark.parametrize("component", [AgentMemoryConfig, MemoryStoreToolBox])
def test_partial_memory_tool_selection_reports_missing_operation_name(component):
    data = {
        "name": "memory tools",
        "memory_store": {
            "component_type": "OracleAgentMemoryStore",
            "name": "store",
            "memory_store_id": "store",
        },
        "tool_filter": [{"component_type": "MemoryStoreToolSpec", "inputs": []}],
    }
    assert any(
        error.loc == ("tool_filter", 0, "name") for error in component.get_validation_errors(data)
    )
    assert isinstance(component.build_from_partial_config(data).tool_filter[0], MemoryStoreToolSpec)


def test_agent_omits_an_input_supplied_by_a_memory_output():
    class CustomMemoryStore(MemoryStore):
        pass

    context = StringProperty(title="context_card")
    store = CustomMemoryStore(
        name="store", scope_properties=[], inputs=[context], outputs=[context]
    )
    agent = make_agent(memory=store)
    assert agent.inputs == [StringProperty(title="topic")]
    with pytest.raises(ValueError, match="received a property titled `context_card`"):
        make_agent(memory=store, inputs=[context, StringProperty(title="topic")])
