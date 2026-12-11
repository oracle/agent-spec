# Copyright © 2025 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

import pytest

from pyagentspec.flows.nodes.startnode import StartNode
from pyagentspec.property import IntegerProperty, Property, StringProperty


def test_start_node_can_be_defined_with_inputs() -> None:
    property_1 = Property(json_schema={"title": "property_1"})
    property_2 = Property(json_schema={"title": "property_2"})
    start_node = StartNode(name="test_start_node", inputs=[property_1, property_2])
    assert start_node


def test_start_node_can_be_defined_with_outputs() -> None:
    property_1 = Property(json_schema={"title": "property_1"})
    property_2 = Property(json_schema={"title": "property_2"})
    start_node = StartNode(name="test_start_node", outputs=[property_1, property_2])
    assert start_node


def test_start_node_can_be_defined_with_both_inputs_and_outputs() -> None:
    property_1 = Property(json_schema={"title": "property_1"})
    property_2 = Property(json_schema={"title": "property_2"})
    start_node = StartNode(
        name="test_start_node",
        inputs=[property_1, property_2],
        outputs=[property_1, property_2],
    )
    assert start_node


@pytest.mark.parametrize(
    "second_output",
    [StringProperty(title="not_property_2"), IntegerProperty(title="property_2")],
    ids=["missing_name", "different_type"],
)
def test_start_node_raises_when_defined_with_incompatible_ios(second_output: Property) -> None:
    property_1 = Property(json_schema={"title": "property_1"})
    property_2 = StringProperty(title="property_2")
    with pytest.raises(
        ValueError,
        match="StartNode outputs must include all inputs unchanged",
    ):
        StartNode(
            name="test_start_node",
            inputs=[property_1, property_2],
            outputs=[property_1, second_output],
        )
