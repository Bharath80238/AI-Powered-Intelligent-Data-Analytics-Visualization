from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str, name: str = "Analyst") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "securePassword123", "full_name": name},
    )
    if reg.status_code == 201:
        token = reg.json()["access_token"]
    else:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "securePassword123"},
        )
        token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_full_e2e_workflow_and_user_isolation(client: TestClient):
    headers_a = _auth_headers(client, "user_a@datamind.com", "Alice")
    headers_b = _auth_headers(client, "user_b@datamind.com", "Bob")

    # 1. User A uploads a real CSV dataset
    csv_content = (
        "region,category,order_date,revenue,units\n"
        "North,Tech,2025-01-15,1200,4\n"
        "North,Tech,2025-02-15,1500,5\n"
        "South,Office,2025-01-20,300,3\n"
        "South,Office,2025-02-20,450,4\n"
        "East,Tech,2025-03-10,2100,7\n"
        "East,Tech,2025-03-10,2100,7\n"
    ).encode("utf-8")

    up_resp = client.post(
        "/api/v1/datasets/upload",
        headers=headers_a,
        files={"files": ("sales.csv", csv_content, "text/csv")},
        data={"name": "Alice Sales"},
    )
    assert up_resp.status_code == 201
    ds_id = up_resp.json()[0]["id"]

    # 2. User B MUST NOT access or delete User A's dataset
    iso_get = client.get(f"/api/v1/datasets/{ds_id}", headers=headers_b)
    assert iso_get.status_code == 404
    iso_del = client.delete(f"/api/v1/datasets/{ds_id}", headers=headers_b)
    assert iso_del.status_code == 404

    # 3. Profiling, Preview, Quality & Cleaning + Undo
    prof_resp = client.get(f"/api/v1/datasets/{ds_id}/profile", headers=headers_a)
    assert prof_resp.status_code == 200
    assert prof_resp.json()["duplicate_rows"] == 1

    clean_resp = client.post(
        f"/api/v1/datasets/{ds_id}/quality/clean",
        headers=headers_a,
        json={"operation_type": "remove_duplicates", "parameters": {"keep": "first"}, "preview_only": False},
    )
    assert clean_resp.status_code == 200
    assert clean_resp.json()["rows_after"] == 5
    op_id = clean_resp.json()["operation_id"]

    # 4. EDA, Recommended Charts, Insights, and Natural-Language Chat
    eda_resp = client.get(f"/api/v1/datasets/{ds_id}/eda", headers=headers_a)
    assert eda_resp.status_code == 200
    assert len(eda_resp.json()["numerical_analysis"]) == 2

    charts_resp = client.get(f"/api/v1/datasets/{ds_id}/charts/recommended", headers=headers_a)
    assert charts_resp.status_code == 200
    assert len(charts_resp.json()["charts"]) >= 1

    ins_resp = client.post(f"/api/v1/datasets/{ds_id}/insights/generate", headers=headers_a)
    assert ins_resp.status_code == 200
    assert len(ins_resp.json()["insights"]) >= 3

    chat_resp = client.post(
        f"/api/v1/datasets/{ds_id}/chat",
        headers=headers_a,
        json={"question": "Which region has the highest total revenue?"},
    )
    assert chat_resp.status_code == 200
    assert "East" in chat_resp.json()["message"]["content"]

    # 5. Report Generation (PDF, Excel, HTML, CSV)
    for fmt in ("pdf", "xlsx", "html", "csv"):
        rep_resp = client.post(
            f"/api/v1/datasets/{ds_id}/reports/generate",
            headers=headers_a,
            json={"title": f"Test Report {fmt}", "report_format": fmt, "sections": ["overview", "quality", "eda", "charts", "insights"]},
        )
        assert rep_resp.status_code == 200
        dl_url = rep_resp.json()["download_url"]
        dl = client.get(dl_url, headers=headers_a)
        assert dl.status_code == 200
        assert len(dl.content) > 100

        # User B cannot download User A's report
        dl_b = client.get(dl_url, headers=headers_b)
        assert dl_b.status_code == 404

    # 6. Undo cleaning restores 6 rows
    undo_resp = client.post(f"/api/v1/datasets/{ds_id}/quality/undo/{op_id}", headers=headers_a)
    assert undo_resp.status_code == 200
    assert undo_resp.json()["is_cleaned_active"] is False

    # 7. Multi-dataset merge preview & execution
    sample_resp = client.post("/api/v1/datasets/samples/retail_sales", headers=headers_a)
    assert sample_resp.status_code == 201
    sample_id = sample_resp.json()["id"]

    merge_resp = client.post(
        "/api/v1/datasets/multi/merge",
        headers=headers_a,
        json={
            "left_dataset_id": ds_id,
            "right_dataset_id": sample_id,
            "operation": "inner",
            "left_on": "region",
            "right_on": "region",
            "execute": False,
        },
    )
    assert merge_resp.status_code == 200
    assert merge_resp.json()["valid"] is True
