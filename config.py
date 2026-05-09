# pylint: disable=too-few-public-methods
"""Application configuration settings.

All settings are loaded from environment variables with sensible defaults
for development. In production, override via .env file or environment.
"""

import os

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

# Load environment variables from a .env file if it exists
load_dotenv()


class Settings(BaseSettings):
    """FastAPI application settings and configuration."""

    app_name: str = os.getenv("APP_NAME", "services")
    environment: str = os.getenv("ENVIRONMENT", "development")
    admin_username: str = os.getenv("ADMIN_USERNAME", "")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")

    # JWT Settings
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "supersecretkey")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expiration_minutes: int = int(os.getenv("JWT_EXPIRATION_MINUTES", "230"))
    jwt_refresh_expiration_days: int = int(os.getenv("JWT_REFRESH_EXPIRATION_DAYS", "7"))

    # Kafka Settings
    kafka_brokers: str = os.getenv("KAFKA_BROKERS", "localhost:59498")
    kafka_username: str = os.getenv("KAFKA_USERNAME", "")
    kafka_password: str = os.getenv("KAFKA_PASSWORD", "")
    kafka_sasl_mechanism: str = os.getenv("KAFKA_SASL_MECHANISM", "PLAIN")
    kafka_security_protocol: str = os.getenv("KAFKA_SECURITY_PROTOCOL", "SASL_PLAINTEXT")

    # Cassandra Settings
    cassandra_contact_points: str = os.getenv("CASSANDRA_CONTACT_POINTS", "localhost")
    cassandra_port: int = int(os.getenv("CASSANDRA_PORT", "9042"))
    cassandra_keyspace: str = os.getenv("CASSANDRA_KEYSPACE", "metadata")
    cassandra_dc: str = os.getenv("CASSANDRA_DC", "datacenter1")
    cassandra_username: str = os.getenv("CASSANDRA_USERNAME", "")
    cassandra_password: str = os.getenv("CASSANDRA_PASSWORD", "")

    # Other Settings
    api_key_secret: str = os.getenv("API_KEY_SECRET", "default-api-key-secret")

    # CORS
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")

    # Rate limiting
    rate_limit_default: str = os.getenv("RATE_LIMIT_DEFAULT", "120/minute")
    rate_limit_auth: str = os.getenv("RATE_LIMIT_AUTH", "10/minute")

    class Config:
        """Pydantic configuration for Settings model."""

        case_sensitive = True


settings = Settings()
