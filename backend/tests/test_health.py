from sqlalchemy.exc import SQLAlchemyError


def test_health_checks_database_without_exposing_details(client, monkeypatch):
    from app.core.database import engine

    assert client.get("/health").json() == {"status": "Healthy"}

    def unavailable():
        raise SQLAlchemyError("private database location")

    monkeypatch.setattr(engine, "connect", unavailable)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "Unavailable"}
