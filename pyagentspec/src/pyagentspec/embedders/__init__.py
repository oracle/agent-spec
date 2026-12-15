# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Configuration components for text embedding models."""

from .embedderconfig import EmbedderConfig
from .ocigenaiembedder import OciGenAiEmbedder
from .remoteembedder import RemoteEmbedder

__all__ = ["EmbedderConfig", "RemoteEmbedder", "OciGenAiEmbedder"]
