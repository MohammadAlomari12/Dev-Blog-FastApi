def register_user(client, username):
    return client.post(
        "/auth/register",
        json={
            "username": username,
            "password": "test-password",
            "name": "Test User",
            "role": "user",
        },
    )


def test_author_can_list_and_approve_users(client):
    response = register_user(client, "pending.user")
    assert response.status_code == 200

    users_response = client.get("/accounts/users")
    assert users_response.status_code == 200
    user = next(
        user for user in users_response.json()
        if user["username"] == "pending.user"
    )
    assert user["status"] == "pending"
    assert "password_hash" not in user

    login_response = client.post(
        "/auth/login",
        json={"username": "pending.user", "password": "test-password"},
    )
    assert login_response.status_code == 403

    approval_response = client.post("/accounts/user/pending.user/approve")
    assert approval_response.status_code == 204
    approved_user = next(
        user for user in client.get("/accounts/users").json()
        if user["username"] == "pending.user"
    )
    assert approved_user["status"] == "approved"

    login_response = client.post(
        "/auth/login",
        json={"username": "pending.user", "password": "test-password"},
    )
    assert login_response.status_code == 204
    assert login_response.content == b""
    assert client.cookies.get("access_token")


def test_author_can_reject_and_soft_delete_users(client):
    rejected_registration = register_user(client, "rejected.user")
    assert rejected_registration.status_code == 200

    reject_response = client.post(
        "/accounts/user/rejected.user/reject"
    )
    assert reject_response.status_code == 204
    rejected_user = next(
        user for user in client.get("/accounts/users").json()
        if user["username"] == "rejected.user"
    )
    assert rejected_user["status"] == "rejected"

    deleted_registration = register_user(client, "deleted.user")
    assert deleted_registration.status_code == 200

    delete_response = client.delete("/accounts/user/deleted.user")
    assert delete_response.status_code == 204
    deleted_user = next(
        user for user in client.get("/accounts/users").json()
        if user["username"] == "deleted.user"
    )
    assert deleted_user["status"] == "deleted"

def test_login_rate_limiter(client):
    register_user(client, "rate.limited.user")
    for _ in range(10):
        client.post(
            "/auth/login",
            json={"username": "rate.limited.user", "password": "wrong-password"},
        )
    response = client.post(
        "/auth/login",
        json={"username": "rate.limited.user", "password": "wrong-password"},
    )
    assert response.status_code == 429
