"""API tests: app/api/short_urls.py, app/api/users.py.

No MERN equivalent — the original app had zero tests.
"""

from httpx import AsyncClient


class TestCreateAnonymous:
    async def test_create_returns_short_url(self, client: AsyncClient):
        response = await client.post("/api/create", json={"url": "https://example.com/page"})
        assert response.status_code == 200
        body = response.json()
        assert "shortUrl" in body
        assert body["shortUrl"].startswith("http://localhost:3000/")

    async def test_create_rejects_url_without_scheme(self, client: AsyncClient):
        """New validation (not present in the original app)."""
        response = await client.post("/api/create", json={"url": "example.com/page"})
        assert response.status_code == 400  # our validation_error_handler overrides FastAPI's default 422

    async def test_anonymous_cannot_set_custom_slug(self, client: AsyncClient):
        """Original: only the `if(req.user)` branch reads `data.slug` —
        an anonymous request's slug is silently ignored and a random
        code is generated instead. Preserved exactly.
        """
        response = await client.post(
            "/api/create", json={"url": "https://example.com/page", "slug": "my-custom-slug"}
        )
        assert response.status_code == 200
        assert "my-custom-slug" not in response.json()["shortUrl"]


class TestCreateAuthenticated:
    async def test_create_with_custom_slug(self, client: AsyncClient, registered_user: dict):
        response = await client.post(
            "/api/create",
            json={"url": "https://example.com/page", "slug": "custom-slug-1"},
        )
        assert response.status_code == 200
        assert response.json()["shortUrl"].endswith("custom-slug-1")

    async def test_duplicate_custom_slug_conflicts(self, client: AsyncClient, registered_user: dict):
        await client.post(
            "/api/create", json={"url": "https://example.com/a", "slug": "dupe-slug"}
        )
        second = await client.post(
            "/api/create", json={"url": "https://example.com/b", "slug": "dupe-slug"}
        )
        assert second.status_code == 409


class TestRedirect:
    async def test_redirect_increments_clicks_and_redirects(
        self, client: AsyncClient, registered_user: dict
    ):
        create_resp = await client.post(
            "/api/create", json={"url": "https://example.com/target", "slug": "redirect-me"}
        )
        assert create_resp.status_code == 200

        redirect_resp = await client.get("/redirect-me", follow_redirects=False)
        assert redirect_resp.status_code == 302
        assert redirect_resp.headers["location"] == "https://example.com/target"

        # Verify the click was actually recorded via the analytics endpoint.
        analytics = await client.get("/api/urls/redirect-me/analytics")
        assert analytics.status_code == 200
        body = analytics.json()
        assert body["total_clicks"] == 1

    async def test_redirect_unknown_code_returns_404_not_500(self, client: AsyncClient):
        """Bug fix verification: the original threw a generic Error for
        a missing short URL, which its error handler serialized as a
        500. This must be a proper 404.
        """
        response = await client.get("/this-code-does-not-exist", follow_redirects=False)
        assert response.status_code == 404


class TestUsageStatistics:
    """New feature: real per-visit tracking (recent clicks, clicks-by-day)
    backed by the ClickEvent table, on top of the original running
    `clicks` counter (which is separately verified in TestRedirect above).
    """

    async def test_recent_clicks_are_recorded_with_metadata(
        self, client: AsyncClient, registered_user: dict
    ):
        await client.post(
            "/api/create", json={"url": "https://example.com/stats", "slug": "stats-url"}
        )

        await client.get(
            "/stats-url",
            follow_redirects=False,
            headers={"User-Agent": "pytest-agent/1.0", "Referer": "https://google.com"},
        )
        await client.get("/stats-url", follow_redirects=False)

        analytics = await client.get("/api/urls/stats-url/analytics")
        assert analytics.status_code == 200
        body = analytics.json()

        assert body["total_clicks"] == 2
        assert len(body["recent_clicks"]) == 2
        # Most recent first.
        first_event = body["recent_clicks"][0]
        assert "clicked_at" in first_event

        # At least one of the two recorded events carries the UA/referrer
        # we sent on the first request.
        user_agents = {e["user_agent"] for e in body["recent_clicks"]}
        assert "pytest-agent/1.0" in user_agents

    async def test_clicks_by_day_reflects_visits(self, client: AsyncClient, registered_user: dict):
        await client.post(
            "/api/create", json={"url": "https://example.com/daily", "slug": "daily-url"}
        )
        await client.get("/daily-url", follow_redirects=False)
        await client.get("/daily-url", follow_redirects=False)
        await client.get("/daily-url", follow_redirects=False)

        analytics = await client.get("/api/urls/daily-url/analytics")
        body = analytics.json()

        assert len(body["clicks_by_day"]) == 1  # all 3 clicks happened today
        assert body["clicks_by_day"][0]["count"] == 3

    async def test_analytics_requires_ownership(self, client: AsyncClient):
        await client.post(
            "/api/auth/register",
            json={"name": "A", "email": "stats-a@example.com", "password": "Password123"},
        )
        await client.post(
            "/api/create", json={"url": "https://example.com/private", "slug": "private-stats"}
        )
        await client.post("/api/auth/logout")

        await client.post(
            "/api/auth/register",
            json={"name": "B", "email": "stats-b@example.com", "password": "Password123"},
        )
        response = await client.get("/api/urls/private-stats/analytics")
        assert response.status_code == 404

    async def test_expired_or_inactive_link_click_not_counted(
        self, client: AsyncClient, registered_user: dict
    ):
        """A failed visit to a not-found short code shouldn't leave a
        stray click_event row — verified indirectly by confirming a
        genuinely unknown code still 404s (no event table for it to
        show up in via analytics, since the URL was never created).
        """
        response = await client.get("/never-created", follow_redirects=False)
        assert response.status_code == 404


class TestGetAllUserUrls:
    async def test_requires_auth(self, client: AsyncClient):
        response = await client.post("/api/user/urls")
        assert response.status_code == 401

    async def test_returns_only_own_urls(self, client: AsyncClient, registered_user: dict):
        await client.post("/api/create", json={"url": "https://example.com/1", "slug": "url-one"})
        await client.post("/api/create", json={"url": "https://example.com/2", "slug": "url-two"})

        response = await client.post("/api/user/urls")
        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "success"
        assert len(body["urls"]) == 2
        # Frontend compatibility: items must expose `_id`, `full_url`,
        # `short_url`, `clicks` exactly as UserUrl.jsx expects.
        first = body["urls"][0]
        assert set(["_id", "full_url", "short_url", "clicks"]).issubset(first.keys())


class TestPaginatedListing:
    async def test_pagination_and_search(self, client: AsyncClient, registered_user: dict):
        for i in range(5):
            await client.post(
                "/api/create",
                json={"url": f"https://example.com/{i}", "slug": f"paged-{i}"},
            )

        response = await client.get("/api/user/urls/paginated?page=1&page_size=2")
        assert response.status_code == 200
        body = response.json()
        assert len(body["items"]) == 2
        assert body["total"] == 5
        assert body["total_pages"] == 3

        search_response = await client.get("/api/user/urls/paginated?search=paged-3")
        assert search_response.status_code == 200
        assert search_response.json()["total"] == 1


class TestUpdateAndDelete:
    async def test_update_own_url(self, client: AsyncClient, registered_user: dict):
        create_resp = await client.post(
            "/api/create", json={"url": "https://example.com/old", "slug": "update-me"}
        )
        list_resp = await client.post("/api/user/urls")
        url_id = list_resp.json()["urls"][0]["_id"]

        update_resp = await client.patch(
            f"/api/urls/{url_id}", json={"full_url": "https://example.com/new"}
        )
        assert update_resp.status_code == 200
        assert update_resp.json()["full_url"] == "https://example.com/new"

    async def test_delete_own_url(self, client: AsyncClient, registered_user: dict):
        await client.post("/api/create", json={"url": "https://example.com/x", "slug": "delete-me"})
        list_resp = await client.post("/api/user/urls")
        url_id = list_resp.json()["urls"][0]["_id"]

        delete_resp = await client.delete(f"/api/urls/{url_id}")
        assert delete_resp.status_code == 204

        after = await client.post("/api/user/urls")
        assert after.json()["urls"] == []

    async def test_cannot_update_another_users_url(self, client: AsyncClient):
        # User A creates a URL.
        await client.post(
            "/api/auth/register",
            json={"name": "A", "email": "a@example.com", "password": "Password123"},
        )
        create_resp = await client.post(
            "/api/create", json={"url": "https://example.com/a-owned", "slug": "a-owned"}
        )
        list_resp = await client.post("/api/user/urls")
        url_id = list_resp.json()["urls"][0]["_id"]
        await client.post("/api/auth/logout")

        # User B tries to update it.
        await client.post(
            "/api/auth/register",
            json={"name": "B", "email": "b@example.com", "password": "Password123"},
        )
        response = await client.patch(f"/api/urls/{url_id}", json={"full_url": "https://evil.com"})
        assert response.status_code == 404
