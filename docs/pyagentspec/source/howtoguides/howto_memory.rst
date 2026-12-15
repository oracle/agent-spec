=====================================
Configure Memory for Agents and Flows
=====================================

.. admonition:: Prerequisites

    Review these concepts before you begin.

    - :ref:`Agents <agent>`
    - :ref:`Flows <flow>` and the :ref:`FlowBuilder <flowbuilder>`
    - :ref:`Properties <property>`


Overview
========

Agent Spec memory lets you configure an Agent or Flow to record conversation
messages and retrieve stored context. In this guide, you configure a support
agent and a flow that share a managed Oracle Agent Memory store.

You will attach the store with its defaults, configure the agent's scope and
tools, search stored memories in a flow, and export both configurations.
The examples run with PyAgentSpec. Executing the resulting Agent or Flow
requires a runtime that supports Agent Spec memory.


Basic implementation
====================

1. Attach a memory store to an agent
------------------------------------

Create an Oracle Agent Memory store using its managed store name. The runtime
provides the connection and model configuration. Pass the store directly to the
Agent to enable automatic conversation recording and expose the default
``search`` and ``add_memory`` tools. The agent serializes this attachment as a
store. Use an ``AgentMemoryConfig`` to customize its recording behavior, scope,
or tool selection.

.. literalinclude:: ../code_examples/howto_memory.py
    :language: python
    :start-after: .. start-attach-store
    :end-before: .. end-attach-store

See the :class:`~pyagentspec.memory.OracleAgentMemoryStore` API reference.


2. Configure the agent's scope and tools
----------------------------------------

The store declares ``$user_id``, ``$agent_id``, and ``$thread_id`` as nullable string
inputs. This ``AgentMemoryConfig`` exposes them as strings, sets a default agent ID,
and selects only ``search``. Supply the user and thread IDs at execution, for example
from trusted runtime context.
The store supplies the ``context_card`` placeholder when the runtime assembles
the agent's prompt.

.. literalinclude:: ../code_examples/howto_memory.py
    :language: python
    :start-after: .. start-configure-agent-memory
    :end-before: .. end-configure-agent-memory

To use the Agent component's ID as its memory scope, set
``scope_property_bindings={"$agent_id": "id"}`` on the memory configuration.

A memory configuration exposes every store input by name. To customize an input,
pass the full list to ``MemoryConfig.inputs`` with the desired types and defaults.
If you omit the list, the SDK uses the store's full input list. Each exposed input
type must be castable to the store's type. Use ``MemoryConfig.outputs`` to select
a subset of store outputs by name. Each selected store output must be castable to
the exposed type.

If a memory output matches a prompt placeholder, the runtime fills it and the
agent omits that name from ``Agent.inputs``. When supplying ``Agent.inputs``
explicitly, include the remaining memory inputs and prompt inputs. When the SDK
infers agent inputs, a placeholder sharing a memory input's name uses the memory
input's schema and default.

.. note::

    Set ``auto_sync=False`` to disable automatic recording, or set
    ``tool_filter=[]`` to expose no tools from the memory attachment.
    See :ref:`securitymemory` before including memory outputs in prompts.

See the :class:`~pyagentspec.memory.AgentMemoryConfig` API reference.


3. Search memories in a flow
----------------------------

Attach the same store to the Flow with a ``FlowMemoryConfig``. Set
``outputs=[]`` and select ``search`` from a ``MemoryStoreToolBox``. PyAgentSpec
fills in the search tool's inputs and outputs from the Oracle store's definition.
If the selected tool's signature is unknown at build time, provide both lists
on ``ToolFromToolBox``. Use an empty list to declare zero inputs or outputs.
The exported tool includes both lists. The start node passes the query and scope to the tool,
and the end node returns the matching records. The search signature fixes
``exact_user_match`` to ``true``.

.. literalinclude:: ../code_examples/howto_memory.py
    :language: python
    :start-after: .. start-configure-flow-memory
    :end-before: .. end-configure-flow-memory

To expose memory outputs directly on the start node, include those properties
in ``FlowMemoryConfig.outputs`` and specify both ``StartNode.inputs`` and
``StartNode.outputs``. List the selected memory outputs in ``StartNode.outputs``
along with all start node inputs. Data edges can then use those outputs.
An omitted ``StartNode.outputs`` forwards only the start node inputs.

``FlowBuilder.with_memory()`` accepts either a memory store or a
``FlowMemoryConfig`` and passes it to the flow.

See the API reference for :class:`~pyagentspec.memory.FlowMemoryConfig`,
:class:`~pyagentspec.memory.MemoryStoreToolBox`, and
:class:`~pyagentspec.tools.ToolFromToolBox`.


4. Export the agent and flow
----------------------------

Serialize the agent and flow to Agent Spec JSON for use in a compatible runtime.

.. literalinclude:: ../code_examples/howto_memory.py
    :language: python
    :start-after: .. start-serialization
    :end-before: .. end-serialization

API Reference: :ref:`AgentSpecSerializer <serialize>`


Here is what the **serialized agent configuration will look like ↓**

.. collapse:: Click here to see the agent configuration.

   .. tabs::

      .. tab:: JSON

         .. literalinclude:: ../agentspec_config_examples/howto_memory.json
            :language: json

      .. tab:: YAML

         .. literalinclude:: ../agentspec_config_examples/howto_memory.yaml
            :language: yaml


Recap
=====

You configured a support agent and a flow to share an Oracle Agent Memory store.
The agent uses the store's context card in its prompt, and the flow searches
the store and returns matching records.

.. collapse:: View the complete code from this guide.

    .. literalinclude:: ../code_examples/howto_memory.py
        :language: python
        :linenos:
        :start-after: .. start-attach-store


Next steps
==========

- Explore stores and configurations in the :doc:`memory API reference <../api/memory>` and embedding options in the :doc:`embedder API reference <../api/embedders>`.
- See the :ref:`Agent Spec memory specification <agentspecmemory_nightly>` for provider and runtime behavior.
