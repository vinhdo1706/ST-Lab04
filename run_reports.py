"""Chạy báo cáo theo trình tự v1 hoặc v2, thống kê loại test bổ sung."""
import argparse
import hashlib
import os
from pathlib import Path
from test_report import build_report
from requirements_map import REQUIREMENTS

TESTS = ["test_dishes.py", "test_staff.py", "test_orders.py"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def report(version, module):
    source = Path(module + ".py")
    out = Path("reports") / version
    result, summary, trace = build_report("EduCanteen API " + version, module,
                                          TESTS, REQUIREMENTS, str(out))
    kinds = result.test_name.str.extract(r"^test_(positive|negative|edge|auth)_")[0]
    counts = kinds.value_counts().reindex(["positive","negative","edge","auth"], fill_value=0)
    assert kinds.notna().all()
    counts.rename("count").to_csv(out / "test_types.csv", header=True, index_label="type")
    manifest = [f"{sha(p)}  {p}" for p in [source, *TESTS, "conftest.py", "checks.py", "schemas.py", "test_report.py", "api_server.py"]]
    (out / "source_sha256.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    print(counts.to_string())
    print(trace[["requirement", "PASS", "FAIL", "BLOCKED", "result"]].to_string(index=False))
    print(result.loc[result.status!="PASS", ["test_id","requirement","test_name","status","message"]].to_string(index=False))
    return result, summary, trace


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("version", choices=["v1","v2"])
    args=parser.parse_args()
    report(args.version,"canteen_api_v1" if args.version=="v1" and Path("canteen_api_v1.py").exists() else "canteen_api")
