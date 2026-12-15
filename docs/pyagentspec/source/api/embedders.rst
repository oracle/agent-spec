Embedders
=========

Embedder configurations specify which model converts text into vectors and the
settings used to generate them.

EmbedderConfig
--------------

.. autoclass:: pyagentspec.embedders.EmbedderConfig
    :exclude-members: model_post_init, model_config

RemoteEmbedder
--------------

.. autoclass:: pyagentspec.embedders.RemoteEmbedder
    :exclude-members: model_post_init, model_config

OciGenAiEmbedder
----------------

.. autoclass:: pyagentspec.embedders.OciGenAiEmbedder
    :exclude-members: model_post_init, model_config
