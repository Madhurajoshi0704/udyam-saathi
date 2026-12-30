import pytest

from tests.test_api_flow import _db_ok
from tests.test_api_flow import auth, client  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(not _db_ok(), reason="Postgres not reachable or ledger not loaded")
V = "/api/v1"


def test_documents_need_a_confirmed_profile(client, auth):
    _, h = auth
    assert client.get(f"{V}/documents/launch_plan.pdf", headers=h).status_code == 409


@pytest.mark.parametrize("kind", ["launch_plan", "family_brief"])
@pytest.mark.parametrize("lang", ["mr", "en"])
def test_documents_are_pdfs_and_saved(client, auth, kind, lang):
    _, h = auth
    e = client.post(f"{V}/profile/extract", json={"text": "मी कोल्हापूरची आहे. मी घरी उकडीचे मोदक बनवते. आठवड्याला 50 मोदक विकेन.", "lang": "mr"}, headers=h).json()
    assert client.put(f"{V}/profile?lang=mr&confirm=true", json={**e["profile_draft"], "self_fund_inr": "5000", "age_years": 34}, headers=h).status_code == 200
    before = _count(kind)
    r = client.get(f"{V}/documents/{kind}.pdf?lang={lang}", headers=h)
    assert r.status_code == 200 and r.content[:5] == b"%PDF-"
    assert r.headers["content-type"] == "application/pdf"
    assert _count(kind) == before + 1      # every PDF she gets is kept as a snapshot


def _count(kind: str) -> int:
    from app.db.session import tx
    with tx() as conn:
        return conn.execute("SELECT count(*) AS n FROM documents WHERE kind = %s", (kind,)).fetchone()["n"]
