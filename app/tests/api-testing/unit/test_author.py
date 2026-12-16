import pytest
from pydantic import ValidationError

from app.schemas import AuthorRead


def test_get_all_authors(client):
    response = client.get("/authors")

    assert response.status_code == 200

    data = response.json()
    assert isinstance(data, list)
    for author in data:
        assert "id" in author
        assert "name" in author
        assert "role" in author
        assert "post_count" in author


def test_get_all_authors_have_valid_types(client):
    response = client.get("/authors")

    assert response.status_code == 200

    for author in response.json():
        assert isinstance(author["id"], int)
        assert author["id"] > 0
        assert isinstance(author["name"], str)
        assert isinstance(author["role"], str)
        assert isinstance(author["post_count"], int)
        assert author["post_count"] >= 0


def test_unknown_author_route_returns_404(client):
    response = client.get("/authors/id")

    assert response.status_code == 404
