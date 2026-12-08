import ssl
from unittest.mock import patch

import pytest

from thaf_api.core.database import _engine_configuration


def test_aiven_mysql_url_uses_pymysql_and_verified_tls(monkeypatch):
    monkeypatch.delenv("DATABASE_SSL_CA", raising=False)
    monkeypatch.delenv("DATABASE_SSL_CA_PEM", raising=False)
    url, options = _engine_configuration(
        "mysql://avnadmin:password@mysql.example.com:15574/defaultdb"
        "?ssl-mode=REQUIRED&charset=utf8mb4"
    )

    assert url.drivername == "mysql+pymysql"
    assert url.query == {"charset": "utf8mb4"}
    tls_context = options["connect_args"]["ssl"]
    assert isinstance(tls_context, ssl.SSLContext)
    assert tls_context.verify_mode == ssl.CERT_REQUIRED
    assert tls_context.check_hostname


def test_mysql_url_rejects_unrecognized_ssl_mode():
    with pytest.raises(ValueError, match="ssl-mode=REQUIRED"):
        _engine_configuration(
            "mysql://avnadmin:password@mysql.example.com:15574/defaultdb"
            "?ssl-mode=DISABLED"
        )


def test_mysql_url_accepts_inline_ca_certificate(monkeypatch):
    ca_pem = "-----BEGIN CERTIFICATE-----\ncertificate-data\n-----END CERTIFICATE-----"
    monkeypatch.delenv("DATABASE_SSL_CA", raising=False)
    monkeypatch.setenv("DATABASE_SSL_CA_PEM", ca_pem)
    context = ssl.create_default_context()

    with patch(
        "thaf_api.core.database.ssl.create_default_context",
        return_value=context,
    ) as create_context:
        _, options = _engine_configuration(
            "mysql://avnadmin:password@mysql.example.com:15574/defaultdb"
            "?ssl-mode=REQUIRED"
        )

    create_context.assert_called_once_with(cafile=None, cadata=ca_pem)
    assert options["connect_args"]["ssl"] is context


@pytest.mark.parametrize(
    "raw_url",
    [
        "postgresql://user:pass@postgres.railway.internal:5432/railway",
        "postgres://user:pass@postgres.railway.internal:5432/railway",
        '  "postgresql://user:pass@postgres.railway.internal:5432/railway"  ',
    ],
)
def test_railway_postgres_url_uses_installed_psycopg_driver(raw_url):
    url, _ = _engine_configuration(raw_url)

    assert url.drivername == "postgresql+psycopg"
    assert url.host == "postgres.railway.internal"


def test_inline_ca_certificate_accepts_escaped_newlines(monkeypatch):
    monkeypatch.delenv("DATABASE_SSL_CA", raising=False)
    monkeypatch.setenv(
        "DATABASE_SSL_CA_PEM",
        "-----BEGIN CERTIFICATE-----\\ndata\\n-----END CERTIFICATE-----",
    )
    with patch("thaf_api.core.database.ssl.create_default_context") as create_context:
        _engine_configuration(
            "mysql://avnadmin:password@mysql.example.com:15574/defaultdb"
            "?ssl-mode=REQUIRED"
        )

    create_context.assert_called_once_with(
        cafile=None,
        cadata="-----BEGIN CERTIFICATE-----\ndata\n-----END CERTIFICATE-----",
    )
