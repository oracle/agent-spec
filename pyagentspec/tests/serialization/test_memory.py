# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

import json

import pytest
from _pytest.fixtures import FixtureRequest

from pyagentspec.component import Component
from pyagentspec.llms import OpenAiConfig
from pyagentspec.memory import (
    AgentMemoryConfig,
    FlowMemoryConfig,
    MemoryStoreToolBox,
    MemoryStoreToolSpec,
    OracleAgentMemoryStore,
)
from pyagentspec.property import IntegerProperty, Property, StringProperty
from pyagentspec.serialization import AgentSpecDeserializer, AgentSpecSerializer
from pyagentspec.versioning import AgentSpecVersionEnum


@pytest.fixture
def oracle_memory_store() -> OracleAgentMemoryStore:
    return OracleAgentMemoryStore(
        id="support_store",
        name="Support memory",
        memory_store_id="managed_support_store",
        default_memory_store_config={"extract_memories": True, "search_strategy": "hybrid"},
        llm_config=OpenAiConfig(name="extraction model", model_id="test-model"),
    )


def test_oracle_memory_store_round_trip(oracle_memory_store: OracleAgentMemoryStore) -> None:
    store = oracle_memory_store
    assert store.inputs == store.scope_properties
    assert [(prop.title, prop.type) for prop in store.scope_properties] == [
        ("$user_id", ["null", "string"]),
        ("$agent_id", ["null", "string"]),
        ("$thread_id", ["null", "string"]),
    ]
    assert [(prop.title, prop.type) for prop in store.outputs or []] == [
        ("context_card", "string"),
        ("summary", "string"),
    ]

    serializer = AgentSpecSerializer()
    config = serializer.to_dict(store)
    loaded = AgentSpecDeserializer().from_dict(config)
    assert isinstance(loaded, OracleAgentMemoryStore)
    assert loaded.memory_store_id == "managed_support_store"
    assert loaded.default_memory_store_config == {
        "extract_memories": True,
        "search_strategy": "hybrid",
    }
    assert isinstance(loaded.llm_config, OpenAiConfig)
    assert loaded.llm_config.model_id == "test-model"
    assert serializer.to_dict(loaded) == config


@pytest.mark.parametrize(
    "config_type,tool_options",
    [(AgentMemoryConfig, {"tool_filter": ["search"]}), (FlowMemoryConfig, {})],
)
def test_memory_config_round_trip(
    config_type: type[AgentMemoryConfig] | type[FlowMemoryConfig],
    tool_options: dict[str, list[str]],
    oracle_memory_store: OracleAgentMemoryStore,
) -> None:
    agent_scope = Property(title="$agent_id", type=["null", "string"], default="support")
    bindings = {"$agent_id": "id", "$thread_id": "id"}
    memory = config_type(
        name="memory attachment",
        memory_store=oracle_memory_store,
        memory_store_config={"extract_memories": False},
        scope_property_bindings=bindings,
        inputs=[oracle_memory_store.inputs[0], agent_scope, oracle_memory_store.inputs[2]],
        outputs=[StringProperty(title="summary")],
        auto_sync=False,
        **tool_options,
    )
    assert memory.memory_store == oracle_memory_store
    assert {prop.title: prop for prop in memory.inputs or []}["$agent_id"] == agent_scope

    serializer = AgentSpecSerializer()
    serialized = serializer.to_yaml(memory)
    loaded = AgentSpecDeserializer().from_yaml(serialized)
    assert type(loaded) is config_type
    assert isinstance(loaded.memory_store, OracleAgentMemoryStore)
    assert loaded.memory_store_config == {"extract_memories": False}
    assert loaded.scope_property_bindings == bindings
    assert loaded.inputs == memory.inputs
    assert loaded.outputs == [StringProperty(title="summary")]
    assert loaded.auto_sync is False
    if isinstance(loaded, AgentMemoryConfig):
        assert loaded.tool_filter == ["search"]
    assert serializer.to_yaml(loaded) == serialized


@pytest.mark.parametrize(
    "signature, expected_inputs",
    [
        pytest.param({}, [], id="omitted"),
        pytest.param({"inputs": None, "outputs": None}, [], id="none"),
        pytest.param(
            {"inputs": [StringProperty(title="query")], "outputs": []},
            [StringProperty(title="query")],
            id="explicit",
        ),
    ],
)
def test_memory_store_tool_spec_round_trips_concrete_schemas(
    signature: dict[str, list[Property] | None],
    expected_inputs: list[Property],
) -> None:
    spec = MemoryStoreToolSpec(name="search", requires_confirmation=True, **signature)
    assert spec.inputs == expected_inputs
    assert spec.outputs == []

    serializer = AgentSpecSerializer()
    serialized = serializer.to_json(spec)
    config = json.loads(serialized)
    assert isinstance(config["inputs"], list)
    assert config["outputs"] == []
    loaded = AgentSpecDeserializer().from_json(serialized)
    assert isinstance(loaded, MemoryStoreToolSpec)
    assert loaded.inputs == expected_inputs
    assert loaded.outputs == []
    assert loaded.requires_confirmation is True
    assert serializer.to_dict(loaded) == serializer.to_dict(spec)


@pytest.mark.parametrize("filter_kind", ["default", "empty", "explicit"])
def test_memory_store_toolbox_round_trip(
    filter_kind: str, oracle_memory_store: OracleAgentMemoryStore
) -> None:
    spec = MemoryStoreToolSpec(
        name="delete_memory",
        inputs=[StringProperty(title="memory_id")],
        outputs=[IntegerProperty(title="deleted_count")],
        requires_confirmation=True,
    )
    filters = {"default": None, "empty": [], "explicit": ["search", spec]}
    toolbox = MemoryStoreToolBox(
        name="memory tools",
        memory_store=oracle_memory_store,
        tool_filter=filters[filter_kind],
        requires_confirmation=True,
    )
    assert toolbox.memory_store == oracle_memory_store

    serializer = AgentSpecSerializer()
    serialized = serializer.to_json(toolbox)
    loaded = AgentSpecDeserializer().from_json(serialized)
    assert isinstance(loaded, MemoryStoreToolBox)
    assert isinstance(loaded.memory_store, OracleAgentMemoryStore)
    assert loaded.requires_confirmation is True
    if filter_kind == "explicit":
        assert loaded.tool_filter is not None
        assert loaded.tool_filter[0] == "search"
        loaded_spec = loaded.tool_filter[1]
        assert isinstance(loaded_spec, MemoryStoreToolSpec)
        assert loaded_spec.name == "delete_memory"
        assert loaded_spec.inputs == spec.inputs
        assert loaded_spec.outputs == spec.outputs
        assert loaded_spec.requires_confirmation is True
    else:
        assert loaded.tool_filter == filters[filter_kind]
    assert serializer.to_dict(loaded) == serializer.to_dict(toolbox)


@pytest.fixture(
    params=[
        OracleAgentMemoryStore,
        AgentMemoryConfig,
        FlowMemoryConfig,
        MemoryStoreToolSpec,
        MemoryStoreToolBox,
    ],
    ids=lambda component_type: component_type.__name__,
)
def memory_component(
    request: FixtureRequest, oracle_memory_store: OracleAgentMemoryStore
) -> Component:
    component_type = request.param
    if component_type is OracleAgentMemoryStore:
        return oracle_memory_store
    if component_type is MemoryStoreToolSpec:
        return MemoryStoreToolSpec(name="search")
    return component_type(name=component_type.__name__, memory_store=oracle_memory_store)


def test_serializing_memory_component_includes_all_fields(memory_component: Component) -> None:
    config = AgentSpecSerializer().to_dict(memory_component)
    fields = {
        name for name, field in type(memory_component).model_fields.items() if not field.exclude
    }
    assert config.keys() == fields | {"agentspec_version", "component_type"}


def test_serializing_memory_component_with_unsupported_version_raises(
    memory_component: Component,
) -> None:
    assert memory_component.min_agentspec_version == AgentSpecVersionEnum.v26_4_0
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecSerializer().to_dict(
            memory_component, agentspec_version=AgentSpecVersionEnum.v26_3_1
        )


def test_deserializing_memory_component_with_unsupported_version_raises(
    memory_component: Component,
) -> None:
    config = AgentSpecSerializer().to_dict(
        memory_component, agentspec_version=AgentSpecVersionEnum.v26_4_0
    )
    config["agentspec_version"] = AgentSpecVersionEnum.v26_3_1.value
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecDeserializer().from_dict(config)
