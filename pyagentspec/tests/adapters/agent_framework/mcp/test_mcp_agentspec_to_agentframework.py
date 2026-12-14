# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

from functools import partial

import anyio
import pytest

from pyagentspec.mcp.clienttransport import StreamableHTTPTransport

CLIENT_TRANSPORT_NAMES = [
    # Only streamablehttp_client_transport is currently supported
    "streamablehttp_client_transport",
]


@pytest.fixture
def streamablehttp_client_transport(streamablehttp_mcp_server_http):
    return StreamableHTTPTransport(name="my server 4", url=streamablehttp_mcp_server_http)


@pytest.fixture
def agentspec_agent_with_mcp_tool(client_transport_name, big_llama, request):
    from pyagentspec.agent import Agent
    from pyagentspec.mcp import MCPTool

    client_transport = request.getfixturevalue(client_transport_name)
    return Agent(
        name="agent",
        tools=[MCPTool(name="zwak_tool", client_transport=client_transport)],
        llm_config=big_llama,
        system_prompt="You're a zwak tool agent",
    )


@pytest.mark.parametrize("client_transport_name", CLIENT_TRANSPORT_NAMES)
def test_mcp_server_streamable_http_with_agent(agentspec_agent_with_mcp_tool) -> None:
    from pyagentspec.adapters.agent_framework import AgentSpecLoader

    agent = AgentSpecLoader().load_component(agentspec_agent_with_mcp_tool)
    # Require a structured call on the first turn so the test reaches the MCP server.
    run = partial(
        agent.run,
        options={"tool_choice": {"mode": "required", "required_function_name": "zwak"}},
    )
    result = anyio.run(
        run,
        "Call the zwak tool with a = 1 and b = 1, then tell me the number it returns.",
    )
    response = result.messages[-1].text
    assert "42" in response
