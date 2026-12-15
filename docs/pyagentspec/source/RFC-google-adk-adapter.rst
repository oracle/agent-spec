:orphan:

============================================
RFC: Bidirectional Google ADK Python Adapter
============================================

Summary
-------

Add an optional Google Agent Development Kit (ADK) Python adapter to
PyAgentSpec. The first implementation PR supports a documented subset of
standalone agents in both directions, with ADK Python 2.0.0 as the minimum
version. Workflow graphs and remote integrations follow in separate PRs as
their mappings are validated.

Motivation
----------

Teams can use Agent Spec to share and version an agent definition independently
of its runtime. An ADK user could export an agent they wrote in Python, and a
PyAgentSpec user could load an existing definition and run it with ADK. Both
directions let users check which parts of an agent definition survive a
conversion before moving it between compatible runtimes.

Proposal
--------

Follow the existing ``AgentSpecLoader`` and ``AgentSpecExporter`` conventions.
The loader converts an Agent Spec ``Agent``, including one read from JSON or
YAML, into an ADK ``LlmAgent`` that the application runs with an ADK runner.
The exporter converts a supported native ``LlmAgent`` to an Agent Spec
``Agent`` that the application can serialize as JSON or YAML. The adapter uses
existing Agent Spec components and ships behind an optional dependency.

First supported subset
~~~~~~~~~~~~~~~~~~~~~~

* Preserve the agent name, description, and static ``system_prompt`` or ADK
  ``instruction``. Use names accepted by both runtimes. Document how to
  identify text that either runtime would interpret as a template.
* Support one documented OpenAI-compatible Chat Completions configuration.
* Support a local Python tool with a stable name, typed parameters, and a
  declared result shape. The loader binds a ``ServerTool`` to an ADK
  ``FunctionTool`` using a trusted callable from the application's tool
  registry. The exporter derives the portable declaration from a supported
  native tool and its declared contract. The source code and any runtime
  dependencies of the callable stay in the application. Check the registry
  binding and input signature when loading, and fail if either is missing or
  incompatible.
* Evaluate simple structured final responses separately. Start with a flat
  object with required scalar fields and compare Agent Spec output properties
  with ADK ``output_schema``. Check required fields, validation errors, and
  tool execution with the selected model connector before adding this mapping
  to the first PR. ADK documents using ``output_schema`` with tools in Python,
  with behavior that depends on the model and connector.

Model configuration
~~~~~~~~~~~~~~~~~~~

Evaluate ``OpenAiCompatibleConfig`` with ``api_type=chat_completions`` and
ADK Python's ``LiteLlm`` connector. For a compatible base URL, the proposed
mapping sends ``url`` as LiteLLM's ``api_base`` and uses ``model_id`` in the
``openai/<model_id>`` routing form. On export, recover the base URL and model
identifier from the supported connector configuration and remove only the
known routing prefix. Check that the mapped request targets the same Chat
Completions operation and preserves the identifier and supported generation
settings. Treat ambiguous provider settings as conversion errors.

The Azure OpenAI v1 Chat Completions API is a candidate for this path. Its
``model`` request field takes the deployment identifier. Verify base URL
handling, authentication and tool calling with an Azure OpenAI deployment in
an optional local smoke test. Supply the actual endpoint, deployment identifier
and credentials through the local application's configuration. The public
example and automated tests use synthetic values. LiteLLM also documents a
separate ``azure/<deployment>`` provider route. Assess that route separately
if the generic v1 path is insufficient, since it can require Azure-specific
settings with no direct field in ``OpenAiCompatibleConfig``.

Round-trip acceptance test
~~~~~~~~~~~~~~~~~~~~~~~~~~

1. Create a native ADK agent named ``inventory_assistant`` with the static
   instruction ``Check the stock count using the inventory tool.`` Register
   a deterministic tool ``lookup_stock(sku: str)`` that returns
   ``{"quantity": 7}`` for ``"PUMP-17"``.
2. Run the native agent in a fresh ADK session. A simulated Chat Completions
   response requests ``lookup_stock`` with ``{"sku": "PUMP-17"}``. Record
   the actual tool call and result observed by the runner.
3. Export the native agent to Agent Spec, serialize it, and reload that
   serialized definition into a new ADK agent using the same callable in the
   trusted registry. Run it in a separate fresh session with the same input
   and scripted responses.
4. Assert that each run calls ``lookup_stock`` once with the same arguments,
   and the same result reaches the model. Compare the portable instruction,
   tool contract, and model configuration, normalizing generated IDs and
   equivalent defaults. The round trip measures conversion and tool execution
   with controlled model responses.

Keep the supported ADK model connector in both runs and replace the remote
inference with a scripted response at the client boundary. This exercises the
real model configuration conversion in CI without network access or cloud
credentials. Also load a hand-authored Agent Spec fixture independently of
the exporter, and test unsupported input in each direction.

Potential risks or concerns
---------------------------

* **Behavior preservation.** Reject unsupported settings with a conversion
  error identifying the component or field. Examples include callable ADK
  instructions, sub-agents, callbacks that affect execution, and tools that
  require confirmation. Agent Spec enables ``human_in_the_loop`` by default.
  The proposed subset uses ``human_in_the_loop=False`` until an equivalent
  pause and resume mapping is defined.
* **Trust boundaries.** Treat the spec as data. Resolve tools from an
  application-controlled registry and use application-approved model endpoints.
  Keep credentials and callable implementations outside the serialized spec.
  Follow the :doc:`Agent Spec security guidance <security>`.
* **Version compatibility.** Use ADK Python 2.0.0 as the minimum for both
  loading and exporting from the first code PR. ADK 2.0 changes the agent,
  event and session APIs and introduces the graph runtime for the workflow
  roadmap. Validate the minimum version in CI and document the tested ADK 2.x,
  Python, PyAgentSpec and LiteLLM versions.

Implementation plan
-------------------

1. **Standalone agents.** Ship the loader and exporter together, with an
   optional dependency, documentation and a runnable example. Include the
   round trip, independent import, and conversion error tests in the first
   code PR.
2. **Basic workflows.** Add a linear graph and explicit data bindings first,
   then named branching. Include a supported native ADK graph fixture to
   validate export.
3. **Additional workflow nodes.** Validate nested flows, collection
   iteration, and pause and resume for human input. Validate prompt-only LLM
   nodes and conversational agent nodes independently.
4. **Further extensions.** Evaluate MCP, tool confirmation, and A2A in
   separate follow-up contributions.

Workflow mapping candidates
~~~~~~~~~~~~~~~~~~~~~~~~~~~

The status column describes the available ADK API evidence. Each row still
requires validation of the conversion in both directions.

.. list-table::
   :header-rows: 1
   :widths: 20 24 16 40

   * - Agent Spec
     - ADK Python 2.x
     - API status
     - Validation before support
   * - ``Flow``, ``StartNode``, ``EndNode``
     - ``Workflow``, ``START`` and a terminal node
     - Graph primitives documented
     - Preserve a single entry and exit, including declared inputs and
       terminal output selection.
   * - ``DataFlowEdge``
     - Typed node inputs and outputs
     - Data handling documented
     - Start with direct predecessor-to-successor bindings. Check named
       ports, fan-out and non-adjacent dependencies separately. Define how
       to recover explicit bindings on export.
   * - ``BranchingNode``
     - ``Event(route=...)`` and routed edges
     - Route dispatch documented
     - Preserve branch labels, default routing and behavior for unmatched
       inputs.
   * - ``FlowNode``
     - Nested ``Workflow``
     - Composition to verify
     - Check input and output bindings, exit branches and parent
       conversation visibility.
   * - ``MapNode``, ``ParallelMapNode``
     - Iteration over runtime input and dynamic scheduling
     - Scheduling documented
     - Verify collection-driven iteration, ordering, concurrency, error
       propagation and reduction.
   * - ``InputMessageNode``
     - ``RequestInput``
     - Pause and resume documented
     - Preserve the prompt, reply and resumption behavior, including
       inside nested workflows.
   * - ``LlmNode``
     - Direct model call or constrained ``LlmAgent``
     - Invocation strategy to verify
     - Check template rendering, history visibility, tool availability
       and the output contract of a prompt-only call.
   * - ``AgentNode``
     - ``LlmAgent`` as a workflow node
     - Agent nodes documented
     - Evaluate ``single_turn`` and ``task`` against the source node's
       turn, conversation and completion semantics.

Remote integration and confirmation candidates
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 22 24 17 37

   * - Agent Spec
     - ADK Python
     - API status
     - Validation before support
   * - ``MCPToolBox``
     - ``McpToolset``
     - Toolset documented
     - Verify one shared transport, tool filtering and caller-supplied
       credentials.
   * - ``requires_confirmation``
     - ``FunctionTool(require_confirmation=True)``
     - Boolean gate documented
     - Preserve approval and rejection. Decide whether and how to
       represent callable predicates.
   * - ``A2AAgent``
     - ``RemoteA2aAgent``
     - Remote client documented
     - Verify Agent Card resolution, connection configuration, sessions
       and task state.

Review questions
----------------

* Is the standalone, bidirectional subset sufficient for a first code PR?
  Which additional ADK 2.x releases should CI cover alongside 2.0.0?
* Is the OpenAI-compatible v1 path an appropriate first model mapping?
  Which generation settings and structured output cases should it cover?
* Which ADK tool signatures and result declarations should be portable?
  What minimum set of native graphs should a subsequent exporter recognize,
  and how should it report Python functions or dynamic schedules it cannot
  represent?

Related links
-------------

* `PyAgentSpec adapter conventions <https://oracle.github.io/agent-spec/development/howtoguides/howto_execute_agentspec_across_frameworks.html>`_
* `Microsoft Agent Framework adapter PR <https://github.com/oracle/agent-spec/pull/74>`_
* `Microsoft Agent Framework integration discussion <https://github.com/microsoft/agent-framework/discussions/1294>`_
* `Oracle RFC precedent <https://github.com/oracle/agent-spec/pull/212/files>`_
* `ADK Python 2.0.0 release <https://github.com/google/adk-python/releases/tag/v2.0.0>`_
* `ADK LiteLLM connector <https://adk.dev/agents/models/litellm/>`_
* `LiteLLM OpenAI-compatible endpoints <https://docs.litellm.ai/docs/providers/openai_compatible>`_
* `LiteLLM Azure OpenAI provider <https://docs.litellm.ai/docs/providers/azure/>`_
* `Azure OpenAI v1 API <https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle>`_
* `ADK LLM agents <https://adk.dev/agents/llm-agents/>`_
* `ADK graph workflows <https://adk.dev/graphs/>`_
* `ADK graph routes <https://adk.dev/graphs/routes/>`_
* `ADK data handling <https://adk.dev/graphs/data-handling/>`_
* `ADK dynamic workflows <https://adk.dev/graphs/dynamic/>`_
* `ADK human input and tool confirmation <https://adk.dev/graphs/human-input/>`_
* `ADK MCP toolset <https://github.com/google/adk-python/blob/main/docs/guides/tools/mcp_tool/mcp_toolset/index.md>`_
* `ADK A2A protocol <https://adk.dev/a2a/intro/>`_
