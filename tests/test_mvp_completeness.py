import io
import uuid
from fastapi.testclient import TestClient
from backend.main import app
from backend.data.store import dataset_store

client = TestClient(app)


def test_email_password_auth_lifecycle():
    email = f"analyst_{uuid.uuid4().hex[:6]}@example.com"
    reg = client.post("/api/auth/register", json={
        "name": "Test Analyst",
        "email": email,
        "password": "securepassword123",
        "role": "Data Analyst"
    })
    assert reg.status_code == 200
    reg_data = reg.json()
    assert reg_data["success"] is True
    assert reg_data["token"]
    assert reg_data["user"]["email"] == email

    # Duplicate registration rejected
    dup = client.post("/api/auth/register", json={
        "name": "Test Analyst",
        "email": email,
        "password": "securepassword123"
    })
    assert dup.status_code == 400

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={
        "email": email,
        "password": "wrongpassword"
    })
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post("/api/auth/login", json={
        "email": email,
        "password": "securepassword123"
    })
    assert good_login.status_code == 200
    token = good_login.json()["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == email


def test_upload_edge_cases():
    # 1. Empty 0-byte file
    res_empty = client.post(
        "/api/datasets/upload",
        files={"file": ("empty.csv", b"", "text/csv")}
    )
    assert res_empty.status_code == 400

    # 2. Headers only (0 rows)
    res_no_rows = client.post(
        "/api/datasets/upload",
        files={"file": ("headers_only.csv", b"col_a,col_b\n", "text/csv")}
    )
    assert res_no_rows.status_code == 400

    # 3. Unsupported format
    res_bad_ext = client.post(
        "/api/datasets/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")}
    )
    assert res_bad_ext.status_code == 400

    # 4. Single-column CSV
    res_single = client.post(
        "/api/datasets/upload",
        files={"file": ("single.csv", b"revenue\n100\n200\n300\n", "text/csv")}
    )
    assert res_single.status_code == 200
    ds_single = res_single.json()["dataset_id"]

    # 5. Duplicate column names
    res_dup_cols = client.post(
        "/api/datasets/upload",
        files={"file": ("dup_cols.csv", b"Amount,Amount,Region\n10,20,North\n30,40,South\n", "text/csv")}
    )
    assert res_dup_cols.status_code == 200
    ds_dup = res_dup_cols.json()["dataset_id"]

    # Cleanup
    client.delete(f"/api/datasets/{ds_single}")
    client.delete(f"/api/datasets/{ds_dup}")


def test_non_destructive_cleaning_rename_and_exports():
    csv_bytes = (
        b"region,sales,cost\n"
        b"North,100,40\n"
        b"North,100,40\n"
        b"South,,50\n"
        b"East,300,120\n"
    )
    up = client.post(
        "/api/datasets/upload",
        files={"file": ("messy_sales.csv", csv_bytes, "text/csv")}
    )
    assert up.status_code == 200
    ds_id = up.json()["dataset_id"]

    # Rename dataset
    ren = client.patch(f"/api/datasets/{ds_id}", json={"name": "Q4 Cleanable Sales"})
    assert ren.status_code == 200
    assert ren.json()["name"] == "Q4 Cleanable Sales"

    # Apply cleaning (remove duplicates + mean impute)
    tr = client.post(f"/api/clean/{ds_id}/transform", json={
        "remove_duplicates": True,
        "imputations": {"sales": "mean"}
    })
    assert tr.status_code == 200
    assert tr.json()["metrics"]["rows_after"] == 3
    assert tr.json()["metrics"]["missing_cells_after"] == 0

    # Original export still has 4 data rows (5 lines incl header)
    orig_exp = client.get(f"/api/datasets/{ds_id}/export?version=original&format=csv")
    assert orig_exp.status_code == 200
    assert len(orig_exp.text.strip().splitlines()) == 5

    # Cleaned Excel export returns valid xlsx bytes
    xlsx_exp = client.get(f"/api/datasets/{ds_id}/export?version=cleaned&format=xlsx")
    assert xlsx_exp.status_code == 200
    assert xlsx_exp.content[:2] == b"PK"

    # Reset restores original 4 rows
    rst = client.post(f"/api/datasets/{ds_id}/reset")
    assert rst.status_code == 200
    assert rst.json()["is_cleaned"] is False
    assert rst.json()["summary"]["total_rows"] == 4

    # Story Report Exports (PDF, XLSX, CSV, MD)
    pdf_rep = client.get(f"/api/stories/{ds_id}/export?format=pdf")
    assert pdf_rep.status_code == 200
    assert pdf_rep.content.startswith(b"%PDF-1.4")

    xlsx_rep = client.get(f"/api/stories/{ds_id}/export?format=xlsx")
    assert xlsx_rep.status_code == 200
    assert xlsx_rep.content[:2] == b"PK"

    csv_rep = client.get(f"/api/stories/{ds_id}/export?format=csv")
    assert csv_rep.status_code == 200
    assert b"Q4 Cleanable Sales" in csv_rep.content

    md_rep = client.get(f"/api/stories/{ds_id}/export?format=md")
    assert md_rep.status_code == 200
    assert b"Executive Intelligence Report" in md_rep.content

    # Cleanup
    client.delete(f"/api/datasets/{ds_id}")


def test_sqlite_persistence_roundtrip():
    csv_bytes = b"item,qty\nWidget,10\nGadget,25\n"
    up = client.post(
        "/api/datasets/upload",
        files={"file": ("persist_test.csv", csv_bytes, "text/csv")}
    )
    assert up.status_code == 200
    ds_id = up.json()["dataset_id"]

    # Remove from in-memory dict and reload from SQLite
    saved = dataset_store.datasets.pop(ds_id, None)
    assert saved is not None
    dataset_store.load_persisted_datasets()
    assert ds_id in dataset_store.datasets
    assert dataset_store.datasets[ds_id]["name"] == "persist_test.csv"

    client.delete(f"/api/datasets/{ds_id}")


def test_security_regression_controls():
    """Regression suite for all Critical and High-priority audit findings."""
    import os
    import jwt as pyjwt
    from backend.api.jwt_utils import resolve_jwt_secret

    # 1. Unauthenticated access to admin/config/key endpoints MUST return 401
    assert client.get("/api/security/keys").status_code == 401
    assert client.post("/api/security/keys", json={"name": "unauth"}).status_code == 401
    assert client.delete("/api/security/keys/key_123").status_code == 401
    assert client.post("/api/security/config/google-client-id", json={"client_id": "abc"}).status_code == 401
    assert client.post("/api/chat/config", json={"gemini_api_key": "abc"}).status_code == 401
    assert client.post("/api/mongodb/connect", json={"uri": "mongodb://localhost:27017"}).status_code == 401
    assert client.get("/api/mongodb/collections").status_code == 401

    # 2. Passwordless personal-login MUST be disabled (403)
    assert client.post("/api/auth/personal-login", json={"email": "victim@gmail.com"}).status_code == 403

    # 3. Unverified forged Google JWT MUST be rejected (401)
    forged_google_jwt = pyjwt.encode({"email": "victim@gmail.com", "sub": "123"}, "wrong_key", algorithm="HS256")
    assert client.post("/api/auth/google", json={"credential": forged_google_jwt}).status_code == 401

    # 4. Weak or missing JWT_SECRET in production MUST fail securely
    old_secret = os.environ.get("JWT_SECRET")
    old_render = os.environ.get("RENDER")
    try:
        os.environ["JWT_SECRET"] = "short"
        try:
            resolve_jwt_secret()
            assert False, "Expected RuntimeError for weak JWT_SECRET"
        except RuntimeError:
            pass

        os.environ.pop("JWT_SECRET", None)
        os.environ["RENDER"] = "true"
        try:
            resolve_jwt_secret()
            assert False, "Expected RuntimeError for missing JWT_SECRET in production"
        except RuntimeError:
            pass
    finally:
        if old_secret is not None:
            os.environ["JWT_SECRET"] = old_secret
        else:
            os.environ.pop("JWT_SECRET", None)
        if old_render is not None:
            os.environ["RENDER"] = old_render
        else:
            os.environ.pop("RENDER", None)

    # 5. Cross-user SQL Studio and Chat History isolation
    u1_email = f"sec_u1_{uuid.uuid4().hex[:6]}@example.com"
    u2_email = f"sec_u2_{uuid.uuid4().hex[:6]}@example.com"
    t1 = client.post("/api/auth/register", json={"name": "U1", "email": u1_email, "password": "password123"}).json()["token"]
    t2 = client.post("/api/auth/register", json={"name": "U2", "email": u2_email, "password": "password123"}).json()["token"]
    h1 = {"Authorization": f"Bearer {t1}"}
    h2 = {"Authorization": f"Bearer {t2}"}

    up1 = client.post("/api/datasets/upload", headers=h1, files={"file": ("u1.csv", b"secret_val\n999\n", "text/csv")})
    assert up1.status_code == 200
    ds1 = up1.json()["dataset_id"]

    up2 = client.post("/api/datasets/upload", headers=h2, files={"file": ("u2.csv", b"public_val\n1\n", "text/csv")})
    assert up2.status_code == 200
    ds2 = up2.json()["dataset_id"]

    # User 2 cannot query User 1's dataset_id directly
    assert client.post("/api/sql/execute", headers=h2, json={"sql": "SELECT * FROM dataset", "dataset_id": ds1}).status_code == 404
    # User 2 cannot query User 1's table name data_<ds1> even when passing their own ds2
    cross_sql = client.post("/api/sql/execute", headers=h2, json={"sql": f"SELECT * FROM data_{ds1}", "dataset_id": ds2})
    assert cross_sql.status_code == 400
    # User 2 cannot read or clear User 1's chat history
    assert client.get(f"/api/chat/history/{ds1}", headers=h2).status_code == 404
    assert client.delete(f"/api/chat/history/{ds1}", headers=h2).status_code == 404

    client.delete(f"/api/datasets/{ds1}", headers=h1)
    client.delete(f"/api/datasets/{ds2}", headers=h2)
