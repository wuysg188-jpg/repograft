import pytest

from repograft.collector import collect_repos
from repograft.license_matrix import audit_licenses


def test_english_license_advice_has_no_chinese():
    report = audit_licenses({"a/a": "MIT", "b/b": "GPL-3.0"}, output_language="en")
    assert report["pairs"]
    assert all("保留" not in pair["advice"] for pair in report["pairs"])


@pytest.mark.asyncio
async def test_collector_rejects_case_insensitive_duplicates():
    with pytest.raises(ValueError, match="重复"):
        await collect_repos(["Acme/Demo", "acme/demo"])
