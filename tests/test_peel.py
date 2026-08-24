"""脐橙沙皮检测接口测试（mock 文件中心上传）。"""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_peel_route_registered() -> None:
    paths = {route.path for route in app.routes}
    assert "/api/v1/detect/orange" in paths


def test_peel_post_success_yst_shape() -> None:
    mock_data = {
        "boxImageUrl": "https://file.example.com/b_box.png",
        "fillImageUrl": "/orange_img/b_fill.png",
        "ratio": 3.14,
    }
    with patch("app.api.v1.endpoints.peel.predict_one", return_value=mock_data):
        response = client.post(
            "/api/v1/detect/orange",
            json={"image_url": "https://example.com/b.png"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["code"] == 200
    assert body["message"] == "成功"
    assert body["data"]["ratio"] == 3.14
    assert body["data"]["boxImageUrl"] == "https://file.example.com/b_box.png"
    assert body["data"]["fillImageUrl"].endswith("/orange_img/b_fill.png")


def test_peel_predict_fail_yst_shape() -> None:
    with patch(
        "app.api.v1.endpoints.peel.predict_one",
        side_effect=ValueError("未检测到橙子"),
    ):
        response = client.post(
            "/api/v1/detect/orange",
            json={"image_url": "https://example.com/a.jpg"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is False
    assert body["code"] == 1000
    assert "未检测到橙子" in body["message"]


def test_peel_missing_image_url_422() -> None:
    response = client.post("/api/v1/detect/orange", json={})
    assert response.status_code == 422
