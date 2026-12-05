from app.config import Settings


def test_postgres_scheme_normalised_for_psycopg():
    assert Settings(database_url="postgres://u:p@h/db").sqlalchemy_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql://u:p@h/db").sqlalchemy_url == "postgresql+psycopg://u:p@h/db"


def test_other_urls_untouched():
    assert Settings(database_url="sqlite:///x.db").sqlalchemy_url == "sqlite:///x.db"
    url = "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url=url).sqlalchemy_url == url
