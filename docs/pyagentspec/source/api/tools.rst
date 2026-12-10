Tools
=====

This page presents all APIs and classes related to tools in PyAgentSpec.

Base Tool class
---------------

.. _tool:
.. autoclass:: pyagentspec.tools.tool.Tool
    :exclude-members: model_post_init, model_config


Client Tool
-----------

.. _clienttool:
.. autoclass:: pyagentspec.tools.clienttool.ClientTool
    :exclude-members: model_post_init, model_config


Remote Tool
-----------

.. _remotetool:
.. autoclass:: pyagentspec.tools.remotetool.RemoteTool
    :exclude-members: model_post_init, model_config


Server Tool
-----------

.. _servertool:
.. autoclass:: pyagentspec.tools.servertool.ServerTool
    :exclude-members: model_post_init, model_config

Built-in Tool
-------------

.. _builtintool:
.. autoclass:: pyagentspec.tools.builtintool.BuiltinTool
    :exclude-members: model_post_init, model_config


MCP Tool
--------

.. _mcptool:
.. autoclass:: pyagentspec.mcp.tools.MCPTool
    :exclude-members: model_post_init, model_config


ToolBox
-------

.. _toolbox:
.. autoclass:: pyagentspec.tools.toolbox.ToolBox
    :exclude-members: model_post_init, model_config


MCP ToolBox
-----------

.. _mcptoolspec:
.. autoclass:: pyagentspec.mcp.tools.MCPToolSpec
    :exclude-members: model_post_init, model_config


.. _mcptoolbox:
.. autoclass:: pyagentspec.mcp.tools.MCPToolBox
    :exclude-members: model_post_init, model_config

ToolFromToolBox
---------------

For an example of building a flow with a tool whose signature PyAgentSpec knows,
see :doc:`../howtoguides/howto_memory`.

.. autoclass:: pyagentspec.tools.ToolFromToolBox
    :exclude-members: model_post_init, model_config
