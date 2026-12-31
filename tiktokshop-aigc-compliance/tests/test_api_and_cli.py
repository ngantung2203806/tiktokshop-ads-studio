"""Tests for FastAPI endpoints and CLI commands."""

from fastapi.testclient import TestClient

from tiktokshop_guard.cli import main as cli_main
from tiktokshop_guard.web.app import app
from tests.test_extractors import _make_synthetic_video


def test_fastapi_endpoints_and_upload(tmp_path):
    client = TestClient(app)

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_pol = client.get("/api/policies")
    assert r_pol.status_code == 200
    assert any(r["rule_id"] == "AIGC-01" for r in r_pol.json()["rules"])

    r_mod = client.get("/api/model-info")
    assert r_mod.status_code == 200
    assert "promo_recognition" in r_mod.json()["tasks"]

    mp4_path = tmp_path / "upload_test.mp4"
    _make_synthetic_video(mp4_path, with_delogo_box=False, static_scene=False)
    with open(mp4_path, "rb") as f:
        r_audit = client.post(
            "/api/audit",
            files={"video": ("upload_test.mp4", f, "video/mp4")},
            data={
                "declared_aigc_toggle": "true",
                "enable_asr": "false",
                "enable_ocr": "false",
                "use_gemini": "false",
            },
        )
    assert r_audit.status_code == 200
    payload = r_audit.json()
    assert payload["video_filename"] == "upload_test.mp4"
    assert payload["declared_aigc_toggle"] is True
    assert "overall_status" in payload


def test_cli_eval_and_audit(tmp_path):
    mp4_path = tmp_path / "cli_test.mp4"
    _make_synthetic_video(mp4_path, with_delogo_box=True, static_scene=True)
    out_json = tmp_path / "out.json"
    code = cli_main(["audit", str(mp4_path), "--no-asr", "--no-ocr", "--json-out", str(out_json)])
    assert code in (0, 2)
    assert out_json.exists()
