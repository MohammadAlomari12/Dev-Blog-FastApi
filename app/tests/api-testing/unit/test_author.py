from app.infrastructure.database.models import Post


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


def test_get_all_authors_returns_existing_author(client):
    response = client.get("/authors")

    assert response.status_code == 200

    authors = response.json()
    assert any(
        author["id"] == 1
        and author["name"] == "Test Author"
        and author["role"] == "author"
        for author in authors
    )


def test_get_all_authors_returns_author_post_count(client, session):
    session.add(Post(title="Test Post", body="Test body", author_id=1))
    session.flush()

    response = client.get("/authors")

    assert response.status_code == 200
    author = next(author for author in response.json() if author["id"] == 1)
    assert author["post_count"] == 1


def test_get_all_authors_withNo_posts(client):
    response = client.get("/authors")

    assert response.status_code == 200
    author = next(author for author in response.json() if author["id"] == 1)
    assert author["post_count"] == 0


def test_unknown_author_route_returns_404(client):
    response = client.get("/authors/id")

    assert response.status_code == 404
