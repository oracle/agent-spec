# Copyright © 2026 Oracle and/or its affiliates.
#
# This software is under the Apache License 2.0
# (LICENSE-APACHE or http://www.apache.org/licenses/LICENSE-2.0) or Universal Permissive License
# (UPL) 1.0 (LICENSE-UPL or https://oss.oracle.com/licenses/upl), at your option.

import pytest
from _pytest.fixtures import FixtureRequest

from pyagentspec.embedders import EmbedderConfig, OciGenAiEmbedder, RemoteEmbedder
from pyagentspec.llms.ociclientconfig import OciClientConfigWithInstancePrincipal
from pyagentspec.retrypolicy import RetryPolicy
from pyagentspec.serialization import AgentSpecDeserializer, AgentSpecSerializer
from pyagentspec.versioning import AgentSpecVersionEnum


def make_remote_embedder() -> RemoteEmbedder:
    return RemoteEmbedder(
        name="remote embeddings",
        url="https://example.invalid/embeddings",
        model_id="test-embedder",
        default_generation_parameters={"dimensions": 256},
        retry_policy=RetryPolicy(max_attempts=1, request_timeout=5),
    )


def test_remote_embedder_round_trip() -> None:
    embedder = make_remote_embedder()
    assert embedder.api_key is None

    serializer = AgentSpecSerializer()
    config = serializer.to_dict(embedder)
    assert config["api_key"] is None
    loaded = AgentSpecDeserializer().from_json(serializer.to_json(embedder))
    assert isinstance(loaded, RemoteEmbedder)
    assert loaded.url == "https://example.invalid/embeddings"
    assert loaded.model_id == "test-embedder"
    assert loaded.default_generation_parameters == {"dimensions": 256}
    assert loaded.retry_policy == RetryPolicy(max_attempts=1, request_timeout=5)
    assert serializer.to_dict(loaded) == config


def test_remote_embedder_resolves_a_sensitive_api_key_from_the_registry() -> None:
    placeholder = "synthetic-test-value"
    embedder = RemoteEmbedder(
        id="remote_embedder",
        name="remote embeddings",
        url="https://example.invalid/embeddings",
        model_id="test-embedder",
        api_key=placeholder,
    )
    serializer = AgentSpecSerializer()
    config = serializer.to_dict(embedder)
    assert config["api_key"] == {"$component_ref": "remote_embedder.api_key"}
    assert config["default_generation_parameters"] == {}
    assert config["retry_policy"] is None
    loaded = AgentSpecDeserializer().from_dict(
        config, components_registry={"remote_embedder.api_key": placeholder}
    )
    assert isinstance(loaded, RemoteEmbedder)
    assert loaded.api_key == placeholder
    assert serializer.to_dict(loaded) == config


def make_oci_embedder(serving_mode: str = "ON_DEMAND") -> OciGenAiEmbedder:
    client = OciClientConfigWithInstancePrincipal(
        name="OCI client", service_endpoint="https://example.invalid"
    )
    serving_options = {} if serving_mode == "ON_DEMAND" else {"serving_mode": serving_mode}
    return OciGenAiEmbedder(
        name="OCI embeddings",
        model_id="test-embedder",
        compartment_id="test-compartment",
        client_config=client,
        **serving_options,
    )


@pytest.mark.parametrize("serving_mode", ["ON_DEMAND", "DEDICATED"])
def test_oci_embedder_round_trip(serving_mode: str) -> None:
    embedder = make_oci_embedder(serving_mode)
    assert embedder.serving_mode == serving_mode
    assert isinstance(embedder.client_config, OciClientConfigWithInstancePrincipal)

    serializer = AgentSpecSerializer()
    config = serializer.to_dict(embedder)
    assert config["default_generation_parameters"] == {}
    assert config["retry_policy"] is None
    assert config["serving_mode"] == serving_mode
    loaded = AgentSpecDeserializer().from_yaml(serializer.to_yaml(embedder))
    assert isinstance(loaded, OciGenAiEmbedder)
    assert isinstance(loaded.client_config, OciClientConfigWithInstancePrincipal)
    assert loaded.client_config.service_endpoint == "https://example.invalid"
    assert loaded.compartment_id == "test-compartment"
    assert loaded.serving_mode == serving_mode
    assert serializer.to_dict(loaded) == config


@pytest.fixture(params=[make_remote_embedder, make_oci_embedder], ids=["remote", "oci"])
def embedder(request: FixtureRequest) -> EmbedderConfig:
    return request.param()


def test_deserializing_embedder_with_null_generation_parameters_raises(
    embedder: EmbedderConfig,
) -> None:
    config = AgentSpecSerializer().to_dict(embedder)
    config["default_generation_parameters"] = None
    with pytest.raises(ValueError, match="expected the content to be a dictionary"):
        AgentSpecDeserializer().from_dict(config)


def test_serializing_embedder_with_unsupported_version_raises(embedder: EmbedderConfig) -> None:
    assert embedder.min_agentspec_version == AgentSpecVersionEnum.v26_4_0
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecSerializer().to_dict(embedder, agentspec_version=AgentSpecVersionEnum.v26_3_1)


def test_deserializing_embedder_with_unsupported_version_raises(embedder: EmbedderConfig) -> None:
    config = AgentSpecSerializer().to_dict(embedder, agentspec_version=AgentSpecVersionEnum.v26_4_0)
    config["agentspec_version"] = AgentSpecVersionEnum.v26_3_1.value
    with pytest.raises(ValueError, match="Invalid agentspec_version:.*minimum allowed version"):
        AgentSpecDeserializer().from_dict(config)
