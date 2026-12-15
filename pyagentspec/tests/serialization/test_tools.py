# Copyright © 2025 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

import pytest

from pyagentspec.agent import Agent
from pyagentspec.llms.openaicompatibleconfig import OpenAIAPIType
from pyagentspec.llms.vllmconfig import VllmConfig
from pyagentspec.mcp.clienttransport import SSETransport
from pyagentspec.mcp.tools import MCPTool, MCPToolBox
from pyagentspec.property import StringProperty
from pyagentspec.serialization import AgentSpecDeserializer, AgentSpecSerializer
from pyagentspec.tools import BuiltinTool, ClientTool, RemoteTool, ServerTool, Tool, ToolFromToolBox
from pyagentspec.versioning import AgentSpecVersionEnum

from ..conftest import read_agentspec_config_file
from .conftest import assert_serialized_representations_are_equal


@pytest.fixture()
def vllmconfig_with_responses():
    yield VllmConfig(
        id="agi1",
        name="agi1",
        model_id="agi_model1",
        url="http://some.where",
        api_type=OpenAIAPIType.RESPONSES,
    )


def make_client_tool():
    return ClientTool(
        name="tool",
        description="Tool requiring confirmation",
        id="tool123",
        requires_confirmation=True,
    )


def make_server_tool():
    return ServerTool(
        name="server_tool",
        description="Server tool requiring confirmation",
        id="server123",
        requires_confirmation=True,
        inputs=[],
        outputs=[],
    )


def make_remote_tool():
    return RemoteTool(
        name="remote_tool",
        description="Remote tool requiring confirmation",
        id="remote123",
        requires_confirmation=True,
        url="https://example.com/api",
        http_method="POST",
        api_spec_uri="https://example.com/openapi.yaml",
        data={},
        query_params={},
        headers={},
        outputs=[],
    )


@pytest.fixture
def remote_tool_with_url_allow_list() -> RemoteTool:
    return RemoteTool(
        name="remote_tool",
        description="remote tool",
        url="https://example.invalid/orders/{{order_id}}",
        http_method="GET",
        url_allow_list=["https://example.invalid/orders/"],
    )


@pytest.fixture
def remote_tool_without_url_allow_list() -> RemoteTool:
    return RemoteTool(
        name="remote_tool",
        description="remote tool",
        url="https://example.invalid/orders/{{order_id}}",
        http_method="GET",
    )


def make_mcp_tool():
    transport = SSETransport(id="sse1", name="mcp_transport", url="https://example.com/sse")
    return MCPTool(
        name="mcp_tool",
        description="MCP tool requiring confirmation",
        id="mcp123",
        requires_confirmation=True,
        client_transport=transport,
    )


def make_builtin_tool():
    return BuiltinTool(
        name="builtin_tool",
        description="Builtin tool executed by orchestrator",
        id="builtin123",
        requires_confirmation=True,
        tool_type="orchestrator_builtin",
        configuration={"param": "value"},
        executor_name="orch_executor",
        tool_version="1.0.0",
    )


@pytest.mark.parametrize(
    "tool_factory,expected_name,expected_desc,expected_id",
    [
        (make_client_tool, "tool", "Tool requiring confirmation", "tool123"),
        (make_server_tool, "server_tool", "Server tool requiring confirmation", "server123"),
        (make_remote_tool, "remote_tool", "Remote tool requiring confirmation", "remote123"),
        (make_mcp_tool, "mcp_tool", "MCP tool requiring confirmation", "mcp123"),
        (make_builtin_tool, "builtin_tool", "Builtin tool executed by orchestrator", "builtin123"),
    ],
)
def test_can_instantiate_tool(tool_factory, expected_name, expected_desc, expected_id):
    tool = tool_factory()
    assert tool.name == expected_name
    assert tool.description == expected_desc
    assert tool.id == expected_id
    assert getattr(tool, "requires_confirmation", False) is True


@pytest.mark.parametrize(
    "tool_factory",
    [
        make_client_tool,
        make_server_tool,
        make_remote_tool,
        make_mcp_tool,
        make_builtin_tool,
    ],
)
def test_can_serialize_and_deserialize_tool(tool_factory):
    tool = tool_factory()
    # Should successfully serialize/deserialize with 25.4.2
    serialized_tool = AgentSpecSerializer().to_yaml(tool)
    assert len(serialized_tool.strip()) > 0
    deserialized_tool = AgentSpecDeserializer().from_yaml(serialized_tool)
    # Should fail for versions <25.4.2
    with pytest.raises(
        ValueError, match="Invalid agentspec_version:.*but the minimum allowed version is.*"
    ):
        _ = AgentSpecSerializer().to_json(tool, agentspec_version=AgentSpecVersionEnum.v25_4_1)
    assert isinstance(deserialized_tool, Tool)
    # Basic attribute comparison
    for attr in ["name", "description", "id", "requires_confirmation"]:
        assert getattr(deserialized_tool, attr) == getattr(tool, attr)


def test_serialized_representations_are_equal_in_agent_with_confirmation_tools(
    vllmconfig_with_responses,
):
    tools = [
        make_client_tool(),
        make_server_tool(),
        make_remote_tool(),
        make_mcp_tool(),
        make_builtin_tool(),
    ]
    agent = Agent(
        id="dummy_agent",
        name="Dummy Agent With All Tools",
        system_prompt="Testing tools with requires_confirmation in v25.4.2",
        llm_config=vllmconfig_with_responses,
        tools=tools,
    )
    serializer = AgentSpecSerializer()
    serialized_agent = serializer.to_yaml(agent)
    example_serialized_agent = read_agentspec_config_file(
        "example_tools_with_confirmation_25_4_2.yaml"
    )
    assert_serialized_representations_are_equal(serialized_agent, example_serialized_agent)


def test_remote_tool_url_allow_list_serialization_roundtrip(
    remote_tool_with_url_allow_list: RemoteTool,
) -> None:
    dumped = AgentSpecSerializer().to_dict(remote_tool_with_url_allow_list)
    loaded = AgentSpecDeserializer().from_dict(dumped)

    assert dumped["agentspec_version"] == AgentSpecVersionEnum.v26_1_2.value
    assert loaded.url_allow_list == remote_tool_with_url_allow_list.url_allow_list
    assert AgentSpecSerializer().to_dict(loaded) == dumped


def test_remote_tool_url_allow_list_serialization_with_unsupported_version_raises(
    remote_tool_with_url_allow_list: RemoteTool,
) -> None:
    with pytest.raises(ValueError, match="Invalid agentspec_version"):
        AgentSpecSerializer().to_dict(
            remote_tool_with_url_allow_list,
            agentspec_version=AgentSpecVersionEnum.v26_1_0,
        )


def test_remote_tool_url_allow_list_is_omitted_from_older_supported_versions_when_unset(
    remote_tool_without_url_allow_list: RemoteTool,
) -> None:
    dumped = AgentSpecSerializer().to_dict(
        remote_tool_without_url_allow_list,
        agentspec_version=AgentSpecVersionEnum.v25_4_1,
    )
    loaded = AgentSpecDeserializer().from_dict(dumped)

    assert dumped["agentspec_version"] == AgentSpecVersionEnum.v25_4_1.value
    assert "url_allow_list" not in dumped
    assert loaded.url_allow_list is None


@pytest.fixture
def tool_from_toolbox() -> ToolFromToolBox:
    toolbox = MCPToolBox(
        name="search tools",
        client_transport=SSETransport(name="search transport", url="https://example.invalid/sse"),
        tool_filter=["search"],
    )
    tool = ToolFromToolBox(
        name="lookup",
        toolbox=toolbox,
        tool_name="search",
        inputs=[StringProperty(title="query")],
        outputs=[StringProperty(title="result")],
    )
    return tool


def test_tool_from_toolbox_round_trip(tool_from_toolbox: ToolFromToolBox) -> None:
    serializer = AgentSpecSerializer()
    serialized = serializer.to_yaml(tool_from_toolbox)
    loaded = AgentSpecDeserializer().from_yaml(serialized)
    assert isinstance(loaded, ToolFromToolBox)
    assert loaded.name == "lookup"
    assert loaded.tool_name == "search"
    assert loaded.inputs == [StringProperty(title="query")]
    assert loaded.outputs == [StringProperty(title="result")]
    assert isinstance(loaded.toolbox, MCPToolBox)
    assert loaded.toolbox.tool_filter == ["search"]
    assert serializer.to_yaml(loaded) == serialized


@pytest.mark.parametrize("missing_field", ["inputs", "outputs"])
def test_tool_from_toolbox_requires_inputs_and_outputs_when_signature_is_unknown(
    tool_from_toolbox: ToolFromToolBox, missing_field: str
) -> None:
    signature = {"inputs": tool_from_toolbox.inputs, "outputs": tool_from_toolbox.outputs}
    del signature[missing_field]
    with pytest.raises(ValueError, match=rf"Provide {missing_field} for toolbox tool 'search'"):
        ToolFromToolBox(
            name="lookup", toolbox=tool_from_toolbox.toolbox, tool_name="search", **signature
        )


def test_serializing_tool_from_toolbox_with_unsupported_version_raises(
    tool_from_toolbox: ToolFromToolBox,
) -> None:
    assert tool_from_toolbox.min_agentspec_version == AgentSpecVersionEnum.v26_4_0
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecSerializer().to_dict(
            tool_from_toolbox, agentspec_version=AgentSpecVersionEnum.v26_3_1
        )


def test_deserializing_tool_from_toolbox_with_unsupported_version_raises(
    tool_from_toolbox: ToolFromToolBox,
) -> None:
    config = AgentSpecSerializer().to_dict(
        tool_from_toolbox, agentspec_version=AgentSpecVersionEnum.v26_4_0
    )
    config["agentspec_version"] = AgentSpecVersionEnum.v26_3_1.value
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecDeserializer().from_dict(config)
