# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Configuration for remote text embedding services."""

from typing import Optional

from pyagentspec.retrypolicy import RetryPolicy
from pyagentspec.sensitive_field import SensitiveField

from .embedderconfig import EmbedderConfig


class RemoteEmbedder(EmbedderConfig):
    """Configuration for an embedding service accessed through a remote endpoint."""

    url: str
    """Service endpoint to which the runtime sends embedding requests."""
    model_id: str
    """Model or deployment identifier expected by the service."""
    api_key: SensitiveField[Optional[str]] = None
    """Sensitive credential for authenticating to the service.

    Use ``None`` when the runtime supplies credentials or the service accepts unauthenticated requests.
    """
    retry_policy: Optional[RetryPolicy] = None
    """Retry policy for embedding requests. None uses runtime or provider defaults."""
