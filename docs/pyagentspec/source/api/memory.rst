Memory
======

These components describe conversation memory and memory operations.
See :doc:`../howtoguides/howto_memory` for configuration examples.

Memory stores
-------------

Memory stores define how messages are saved, memories are extracted, and values such as summaries are retrieved.

MemoryStore
~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.MemoryStore
    :exclude-members: model_post_init, model_config

OracleAgentMemoryStore
~~~~~~~~~~~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.OracleAgentMemoryStore
    :exclude-members: model_post_init, model_config

Memory configurations
---------------------

Memory configurations attach a store to an agent or flow and specify its scope, outputs, and recording behavior.

MemoryConfig
~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.MemoryConfig
    :exclude-members: model_post_init, model_config

AgentMemoryConfig
~~~~~~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.AgentMemoryConfig
    :exclude-members: model_post_init, model_config

FlowMemoryConfig
~~~~~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.FlowMemoryConfig
    :exclude-members: model_post_init, model_config

Memory tools
------------

Memory tool components expose selected store operations and describe their signatures and confirmation requirements.

MemoryStoreToolBox
~~~~~~~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.MemoryStoreToolBox
    :exclude-members: model_post_init, model_config

MemoryStoreToolSpec
~~~~~~~~~~~~~~~~~~~

.. autoclass:: pyagentspec.memory.MemoryStoreToolSpec
    :exclude-members: model_post_init, model_config
