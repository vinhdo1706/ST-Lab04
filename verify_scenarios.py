"""Kiểm chứng chọn lọc Problem Solving trên v2, chỉ dùng tài khoản test."""
import os
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import requests
from api_server import start_server, stop_server
from configure_lab import configure

def verify():
    configure()
    base="http://127.0.0.1:8202"
    out=Path("reports"); out.mkdir(exist_ok=True)
    proc=start_server("canteen_api",8202,str(out/"scenario_server.log"))
    result={}
    try:
        def call(method,path,headers=None,**kw):
            return requests.request(method,base+path,headers=headers,timeout=5,**kw)
        def login(role):
            r=call("POST","/auth/login",json={"email":os.environ[role+"_EMAIL"],"password":os.environ[role+"_PASSWORD"]})
            assert r.status_code==200
            return {"Authorization":"Bearer "+r.json()["access_token"]}
        staff,sv1,sv2=map(login,("STAFF","SV1","SV2"))
        def create(name,quantity):
            r=call("POST","/dishes",staff,json={"name":name,"category":"SNACK","stock":quantity,"price":25000})
            assert r.status_code==201
            return r.json()["id"]
        def stock(did): return call("GET",f"/dishes/{did}").json()["stock"]
        def place(did,headers,key=None):
            headers=dict(headers)
            if key:headers["Idempotency-Key"]=key
            return call("POST","/orders",headers,json={"items":[{"dish_id":did,"quantity":1}]})
        a=create("Scenario replay",3)
        first=place(a,sv1,"edu-demo"); second=place(a,sv1,"edu-demo")
        result["3.1"]={"status":[first.status_code,second.status_code],"ids":[first.json().get("id"),second.json().get("id")],"stock_before":3,"stock_after":stock(a),"conclusion":"API v2 không thực hiện Idempotency-Key; tính năng giả định chưa triển khai."}
        a=create("Scenario parallel",1)
        gate=Barrier(2)
        def parallel(headers):
            gate.wait(timeout=5)
            return place(a,headers)
        with ThreadPoolExecutor(max_workers=2) as pool:
            r1,r2=list(pool.map(parallel,(sv1,sv2)))
        result["3.2"]={"status":[r1.status_code,r2.status_code],"stock_before":1,"stock_after":stock(a)}
        assert sorted([r1.status_code,r2.status_code])==[201,409] and stock(a)==0
        a=create("Scenario owner",4); order=place(a,sv1).json(); oid=order["id"]; p=f"/orders/{oid}"
        codes=[call("GET",p,sv2).status_code,call("POST",p+"/cancel",sv2).status_code,call("PATCH",p+"/status",sv2,json={"status":"PREPARING"}).status_code]
        current=call("GET",p,sv1).json()
        result["3.3"]={"other_status":codes,"owner_status":current["status"],"stock_before_attempt":3,"stock_after":stock(a)}
        assert codes==[403,403,403] and current==order and stock(a)==3
        result["3.4"]={v:call("GET","/dishes",params={"limit":v}).status_code for v in ("","abc","20")}
        assert result["3.4"]=={"":422,"abc":422,"20":200}
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        stop_server(proc)
        (out/"problem_solving.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return result
if __name__=="__main__": verify()
