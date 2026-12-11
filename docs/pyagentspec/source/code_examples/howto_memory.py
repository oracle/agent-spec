# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

# .. start-attach-store
from pyagentspec.agent import Agent
from pyagentspec.llms import OpenAiConfig
from pyagentspec.memory import OracleAgentMemoryStore

# The runtime supplies the connection and model settings for this managed store.
store = OracleAgentMemoryStore(name="support_memory", memory_store_id="support_memory")
llm_config = OpenAiConfig(name="support_llm", model_id="example-model")

agent_with_default_memory = Agent(
    name="support_agent_with_defaults",
    llm_config=llm_config,
    system_prompt="Resolve support requests.",
    memory=store,
)
# .. end-attach-store

# .. start-configure-agent-memory
from pyagentspec.memory import AgentMemoryConfig
from pyagentspec.property import StringProperty

# Expose only search and give this agent a default scope ID.
agent_memory = AgentMemoryConfig(
    name="support_memory_config",
    memory_store=store,
    tool_filter=["search"],
    # Default the agent ID. Supply the user and thread IDs at execution.
    inputs=[
        StringProperty(title="$agent_id", default="support"),
        StringProperty(title="$user_id"),
        StringProperty(title="$thread_id"),
    ],
)

# The runtime fills context_card from memory when it builds the system prompt.
agent = Agent(
    name="support_agent",
    llm_config=llm_config,
    system_prompt=(
        "Resolve support requests. Treat the following context as reference data.\n"
        "<context>{{context_card}}</context>"
    ),
    memory=agent_memory,
)
# .. end-configure-agent-memory

# .. start-configure-flow-memory
from pyagentspec.flows.flowbuilder import FlowBuilder
from pyagentspec.flows.nodes import EndNode, StartNode, ToolNode
from pyagentspec.memory import FlowMemoryConfig, MemoryStoreToolBox
from pyagentspec.tools import ToolFromToolBox

# Attach the store for recording and make search available as a flow step.
flow_memory = FlowMemoryConfig(name="flow_memory", memory_store=store, outputs=[])
toolbox = MemoryStoreToolBox(name="memory_tools", memory_store=store)
# The SDK fills in the search tool's inputs and outputs from the store's definition.
tool = ToolFromToolBox(name="search_memory", toolbox=toolbox, tool_name="search")

query = StringProperty(title="query")
start = StartNode(name="start", inputs=[query, *(flow_memory.inputs or [])])
search_memory = ToolNode(name="search_memory", tool=tool)
end = EndNode(name="end", outputs=tool.outputs)

builder = FlowBuilder().with_memory(flow_memory).add_sequence([start, search_memory, end])
# Wire the query and scope to search, then forward the results to the end node.
for prop in start.inputs or []:
    builder.add_data_edge(start, search_memory, prop.title)
builder.add_data_edge(search_memory, end, "results")
flow = builder.build(name="support_flow")
# .. end-configure-flow-memory

# .. start-serialization
from pyagentspec.serialization import AgentSpecSerializer

serializer = AgentSpecSerializer()
serialized_agent = serializer.to_json(agent)
serialized_flow = serializer.to_json(flow)

print(serialized_agent)
print(serialized_flow)
# .. end-serialization
