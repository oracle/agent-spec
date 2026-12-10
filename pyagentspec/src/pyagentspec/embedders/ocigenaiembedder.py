# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Configuration for OCI Generative AI text embedding models."""

from typing import Literal, Optional

from pydantic import SerializeAsAny

from pyagentspec.llms.ociclientconfig import OciClientConfig
from pyagentspec.retrypolicy import RetryPolicy

from .embedderconfig import EmbedderConfig


class OciGenAiEmbedder(EmbedderConfig):
    """Configure calls to a text embedding model hosted by OCI Generative AI."""

    model_id: str
    """OCI Generative AI model identifier."""
    compartment_id: str
    """OCI compartment used for embedding requests."""
    client_config: SerializeAsAny[OciClientConfig]
    """OCI service endpoint and authentication settings, shared with OCI LLM configurations."""
    serving_mode: Literal["ON_DEMAND", "DEDICATED"] = "ON_DEMAND"
    """Use ``ON_DEMAND`` for on-demand serving or ``DEDICATED`` for a dedicated deployment."""
    retry_policy: Optional[RetryPolicy] = None
    """Retry policy for embedding requests, using the same contract as LLM calls.

    ``None`` delegates retry behavior to the runtime or provider.
    """
