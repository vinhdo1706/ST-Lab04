"""Tạo từng mutant từ v2; không sửa file v2. Chạy bộ test đầy đủ với runtime riêng."""
import os
import subprocess
import sys
import hashlib
from pathlib import Path
import pandas as pd
from api_server import start_server, stop_server
from configure_lab import configure
from test_report import read_results
from run_reports import TESTS

def mutate():
    configure()
    source = Path("canteen_api.py").read_text()
    before = hashlib.sha256(Path("canteen_api.py").read_bytes()).hexdigest()
    mutants = [
        ("M01","REQ-03","available: > thành >=", 'dish["stock"] > 0}', 'dish["stock"] >= 0}'),
        ("M02","REQ-05","Bỏ role STAFF khi DELETE", 'user, err = require(request, "STAFF")\n    if err:\n        return err\n    did = parse_id(dish_id)\n    if did not in DISHES:\n        return error(404, "DISH_NOT_FOUND", "Không tìm thấy món")\n    in_use', 'user, err = require(request)\n    if err:\n        return err\n    did = parse_id(dish_id)\n    if did not in DISHES:\n        return error(404, "DISH_NOT_FOUND", "Không tìm thấy món")\n    in_use'),
        ("M03","REQ-09","Cho phép đặt vượt kho 1 món", 'if line["quantity"] > dish["stock"]:', 'if line["quantity"] > dish["stock"] + 1:'),
        ("M04","REQ-11","Bỏ kiểm tra chủ đơn ở cancel", 'if user["role"] != "STAFF" and order["student_id"] != user["id"]:\n        return error(403, "FORBIDDEN", "Không phải đơn của bạn")\n    if order["status"] != "PENDING":','if order["status"] != "PENDING":'),
        ("M05","REQ-08","Tổng tiền cộng thêm 1000", 'sum(x["line_total"] for x in lines)', 'sum(x["line_total"] for x in lines) + 1000'),
    ]
    root=Path("reports/mutation");root.mkdir(parents=True,exist_ok=True)
    rows=[]
    for mid,req,desc,old,new in mutants:
        assert source.count(old)==1,mid
        path=Path(f"mutant_{mid.lower()}.py")
        out=root/mid;out.mkdir(exist_ok=True)
        path.write_text(source.replace(old,new),encoding="utf-8")
        proc=start_server(path.stem,8200,str(out/"server.log"),quiet=True)
        try:
            run=subprocess.run([sys.executable,"-m","pytest",*TESTS,"-q","--tb=line","-p","no:cacheprovider","--color=no",f"--junitxml={out/'junit.xml'}"],env={**os.environ,"API_BASE":"http://127.0.0.1:8200"},capture_output=True,text=True)
            (out/"pytest_log.txt").write_text(run.stdout+run.stderr,encoding="utf-8")
        finally:
            stop_server(proc)
        if run.returncode not in (0,1): raise RuntimeError(run.stdout+run.stderr)
        result=read_results(out/"junit.xml")
        fail=result[result.status=="FAIL"]
        status="KILLED" if len(fail) else "SURVIVED" if (result.status=="PASS").all() else "BLOCKED"
        rows.append({"mutant":mid,"requirement":req,"change":desc,"result":status,"fail":len(fail),"blocked":int((result.status=="BLOCKED").sum()),"tests":"; ".join(fail.test_id+" "+fail.test_name)})
        (out/"mutant.py").write_text(path.read_text(),encoding="utf-8")
        path.unlink()
        print(mid,desc,status,"FAIL",len(fail),flush=True)
    assert hashlib.sha256(Path("canteen_api.py").read_bytes()).hexdigest()==before
    data=pd.DataFrame(rows);data.to_csv(root/"mutation_summary.csv",index=False,encoding="utf-8-sig")
    print("Mutation score:",sum(data.result=="KILLED"),"/",len(data))
    return data
if __name__=="__main__": mutate()
