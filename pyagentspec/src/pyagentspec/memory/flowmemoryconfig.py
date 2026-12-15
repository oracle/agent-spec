# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

"""Memory attachments for flows."""

from pyagentspec.memory.memoryconfig import MemoryConfig


class FlowMemoryConfig(MemoryConfig):
    """Configure recording and memory outputs for a flow.

    The start node must include the attachment's inputs and may expose any subset of the
    selected memory outputs for downstream data edges.
    """
