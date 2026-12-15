# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Base configuration for text embedding models."""

from typing import Any, Dict

from pydantic import Field
from pydantic.json_schema import SkipJsonSchema

from pyagentspec.component import Component
from pyagentspec.versioning import AgentSpecVersionEnum


class EmbedderConfig(Component, abstract=True):
    """Configure a model that converts text into vectors for similarity comparisons."""

    default_generation_parameters: Dict[str, Any] = Field(default_factory=dict)
    """Provider-defined options such as dimensions, normalization, or truncation.

    An empty dictionary supplies no generation parameters.
    """
    min_agentspec_version: SkipJsonSchema[AgentSpecVersionEnum] = Field(
        default=AgentSpecVersionEnum.v26_4_0, init=False, exclude=True
    )
