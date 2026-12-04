import ssl

import pytest

from database import _engine_configuration


def test_aiven_mysql_url_uses_pymysql_and_verified_tls():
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
