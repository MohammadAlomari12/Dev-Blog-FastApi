def test_get_all_categories(client):
    response = client.get("/categories")

    assert response.status_code == 200

    data = response.json()
    assert isinstance(data, list)
    for category in data:
        assert isinstance(category, str)
        assert category


def test_get_all_categories_has_no_duplicates(client):
    response = client.get("/categories")

    assert response.status_code == 200

    categories = response.json()
    assert len(categories) == len(set(categories))


def test_unknown_category_route_returns_404(client):
    response = client.get("/categories/id")

    assert response.status_code == 404
