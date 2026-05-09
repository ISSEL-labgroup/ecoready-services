"""Kafka connection management.

This module provides functions to create Kafka admin clients and producers
for message streaming operations, with optional SASL authentication.
"""

from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient

from config import settings


def _apply_sasl_config(config):
    """Add SASL authentication keys to a Kafka config dict if credentials are set."""
    kafka_username = getattr(settings, "kafka_username", "")
    if kafka_username:
        config["security.protocol"] = getattr(
            settings, "kafka_security_protocol", "SASL_PLAINTEXT"
        )
        config["sasl.mechanism"] = getattr(
            settings, "kafka_sasl_mechanism", "PLAIN"
        )
        config["sasl.username"] = kafka_username
        config["sasl.password"] = getattr(settings, "kafka_password", "")
    return config


def get_kafka_admin_client():
    """Create and return a Kafka admin client.

    Returns:
        Configured Kafka AdminClient instance with optional SASL.
    """
    config = {"bootstrap.servers": settings.kafka_brokers}
    _apply_sasl_config(config)
    return AdminClient(config)


def get_kafka_producer():
    """Create and return a Kafka producer.

    Returns:
        Configured Kafka Producer instance with optional SASL.
    """
    config = {
        "bootstrap.servers": settings.kafka_brokers,
        "queue.buffering.max.messages": 200000,
    }
    _apply_sasl_config(config)
    return Producer(config)
