import pytest
from pydantic import ValidationError

from app.core.config import LOCAL_SECRET_KEY, Settings


def test_local_security_defaults_remain_available():
    settings = Settings(_env_file=None)

    assert settings.app_env == "local"
    assert settings.secret_key == LOCAL_SECRET_KEY
    assert settings.cookie_secure is False


def test_production_rejects_local_security_defaults():
    with pytest.raises(ValidationError):
        Settings(app_env="production", secret_key=LOCAL_SECRET_KEY, cookie_secure=False, _env_file=None)


def test_production_accepts_secure_configuration():
    settings = Settings(
        app_env="production",
        secret_key="a-production-secret-that-is-long-and-random-enough",
        cookie_secure=True,
        _env_file=None,
    )

    assert settings.cookie_secure is True
