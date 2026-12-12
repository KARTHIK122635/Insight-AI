import os
import uuid
import pytest
from pymongo import MongoClient
from fastapi.testclient import TestClient

from backend.main import app
from backend.data.mongo_manager import MongoManager, mongo_manager
from backend.data.store import DatasetStore


def _get_test_mongo_uri() -> str:
    return (os.getenv("TEST_MONGODB_URI") or os.getenv("MONGODB_URI") or "").strip()


def _real_mongo_reachable() -> bool:
    uri = _get_test_mongo_uri()
    if not uri:
        return False
    try:
        c = MongoClient(uri, serverSelectionTimeoutMS=2500)
        c.admin.command("ping")
        c.close()
        return True
    except Exception:
        return False


def test_require_mongodb_fails_fast_when_unconfigured(monkeypatch):
    """Verify REQUIRE_MONGODB=true never silently falls back to temporary memory."""
    monkeypatch.setenv("REQUIRE_MONGODB", "true")
    monkeypatch.delenv("MONGODB_URI", raising=False)
    with pytest.raises(RuntimeError, match="REQUIRE_MONGODB"):
        MongoManager()


@pytest.mark.skipif(
    not _real_mongo_reachable(),
    reason="Real MongoDB server not configured (set TEST_MONGODB_URI or MONGODB_URI to run live DB persistence tests)."
)
def test_real_mongodb_end_to_end_persistence():
    """
    Real MongoDB integration test (no mocks):
    1. User registration & retrieval
    2. Dataset upload & retrieval
    3. Dataset rename, cleaning, and original+cleaned preservation
    4. Chat history & user settings persistence
    5. Cross-user isolation
    6. Simulated application restart & full data recovery from MongoDB
    7. Deletion cleanup
    """
    uri = _get_test_mongo_uri()
    test_db_name = f"insight_ai_test_{uuid.uuid4().hex[:8]}"
    res = mongo_manager.connect(uri, test_db_name)
    assert res["success"] is True

    client = TestClient(app)
    try:
        u1 = f"mongo_u1_{uuid.uuid4().hex[:6]}@example.com"
        u2 = f"mongo_u2_{uuid.uuid4().hex[:6]}@example.com"

        # 1. User registration & login
        r1 = client.post("/api/auth/register", json={"name": "Mongo U1", "email": u1, "password": "password123"})
        assert r1.status_code == 200
        t1 = r1.json()["token"]
        h1 = {"Authorization": f"Bearer {t1}"}

        r2 = client.post("/api/auth/register", json={"name": "Mongo U2", "email": u2, "password": "password123"})
        assert r2.status_code == 200
        t2 = r2.json()["token"]
        h2 = {"Authorization": f"Bearer {t2}"}

        # Verify user exists in MongoDB with hashed password (never plaintext)
        user_doc = mongo_manager.db["insight_users"].find_one({"email": u1})
        assert user_doc is not None
        assert "password_hash" in user_doc and "salt" in user_doc
        assert user_doc.get("password") is None

        # 2. Upload dataset & clean (preserving original + cleaned)
        csv_bytes = b"region,sales\nNorth,100\nNorth,100\nSouth,\n"
        up = client.post("/api/datasets/upload", headers=h1, files={"file": ("mongo_ds.csv", csv_bytes, "text/csv")})
        assert up.status_code == 200
        ds_id = up.json()["dataset_id"]

        ren = client.patch(f"/api/datasets/{ds_id}", headers=h1, json={"name": "Mongo Persisted Sales"})
        assert ren.status_code == 200

        tr = client.post(f"/api/clean/{ds_id}/transform", headers=h1, json={
            "remove_duplicates": True,
            "imputations": {"sales": "mean"}
        })
        assert tr.status_code == 200

        # 3. Chat history & user settings persistence
        chat_res = client.post("/api/chat", headers=h1, json={"question": "Summarize this dataset", "dataset_id": ds_id})
        assert chat_res.status_code == 200

        set_res = client.put("/api/settings", headers=h1, json={"theme": "light", "preferences": {"compact": True}})
        assert set_res.status_code == 200
        assert client.get("/api/settings", headers=h1).json()["theme"] == "light"

        # 4. Cross-user isolation
        assert client.get(f"/api/datasets/{ds_id}", headers=h2).status_code == 404
        assert client.get(f"/api/chat/history/{ds_id}", headers=h2).status_code == 404

        # 5. Simulate restart: create fresh DatasetStore and restore from MongoDB
        fresh_store = DatasetStore()
        fresh_store.load_persisted_datasets()
        restored = fresh_store.get_dataset(ds_id, owner_email=u1)
        assert restored is not None
        assert restored["name"] == "Mongo Persisted Sales"
        assert restored["is_cleaned"] is True
        assert len(restored["df"]) == 2
        assert len(restored["original_df"]) == 3

        # 6. Delete dataset & verify cleanup in MongoDB
        assert client.delete(f"/api/datasets/{ds_id}", headers=h1).status_code == 200
        assert mongo_manager.db["insight_datasets"].find_one({"dataset_id": ds_id}) is None
        assert mongo_manager.db["insight_documents"].count_documents({"dataset_id": ds_id}) == 0
    finally:
        if mongo_manager.client is not None:
            mongo_manager.client.drop_database(test_db_name)
