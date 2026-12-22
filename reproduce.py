"""Tái hiện độc lập qua HTTP các test FAIL của API v1, ghi cả trạng thái dữ liệu."""
import json
from pathlib import Path
import requests
from api_server import start_server, stop_server
from configure_lab import configure

def reproduce():
    import os
    configure()
    base = "http://127.0.0.1:8201"
    out = Path("reports/v1")
    server = start_server("canteen_api_v1", 8201, str(out / "reproduce_server.log"))
    rows=[]
    def request(method,path,role=None,body=None,params=None):
        headers = tokens.get(role,{})
        kwargs = {"headers":headers,"params":params,"timeout":5}
        if body is not None: kwargs["json"]=body
        return requests.request(method,base+path,**kwargs)
    def observed(r):
        try: body=r.json()
        except ValueError: body=r.text
        return {"status":r.status_code,"body":body}
    def record(ids,method,path,role,expected,r,body=None,params=None,state=None):
        rows.append({"test_id":ids,"request":{"method":method,"url":base+path,"role":role or "PUBLIC","authorization":"Bearer <test token>" if role else "none","params":params,"body":body},"expected":expected,"actual":observed(r),"state":state})
        print(ids, "expected",expected,"actual",r.status_code, "state",state)
    def dish(name,stock):
        payload={"name":name,"category":"SNACK","price":25000,"stock":stock}
        r=request("POST","/dishes","STAFF",payload); assert r.status_code==201
        return r
    def stock(did): return request("GET",f"/dishes/{did}").json()["stock"]
    def place(did,qty=1):
        r=request("POST","/orders","SV1",{"items":[{"dish_id":did,"quantity":qty}]}); assert r.status_code==201
        return r.json()["id"]
    try:
        tokens={}
        for role in ("STAFF","SV1","SV2"):
            r=request("POST","/auth/login",body={"email":os.environ[role+"_EMAIL"],"password":os.environ[role+"_PASSWORD"]})
            assert r.status_code==200
            tokens[role]={"Authorization":"Bearer "+r.json()["access_token"]}
        for id_,v in [("TC-013","abc"),("TC-014",""),("TC-015","1.5")]:
            p={"limit":v};record(id_,"GET","/dishes",None,"422 INVALID_PARAM limit",request("GET","/dishes",params=p),params=p)
        record("TC-025","GET","/dishes/8",None,"200 available=false",request("GET","/dishes/8"))
        record("TC-030","GET","/dishes/²",None,"422 INVALID_PARAM id",request("GET","/dishes/²"))
        did=dish("Repro delete",20).json()["id"]
        path=f"/dishes/{did}"
        r=request("DELETE",path,"SV1")
        record("TC-048","DELETE",path,"SV1","403; GET remains 200",r,state={"after_get":request("GET",path).status_code})
        payload={"name":"A2","category":"SNACK","price":1000,"stock":0}
        record("TC-051","POST","/dishes","STAFF","201 available=false",request("POST","/dishes","STAFF",payload),body=payload)
        did=dish("Repro depleted",2).json()["id"]
        oid=place(did,2)
        record("TC-104","GET",f"/dishes/{did}",None,"200 stock=0 available=false",request("GET",f"/dishes/{did}"),state={"setup_order":oid})
        a=dish("Repro enough",8).json()["id"]; b=dish("Repro short",1).json()["id"]
        payload={"items":[{"dish_id":a,"quantity":2},{"dish_id":b,"quantity":2}]}
        before=(stock(a),stock(b));r=request("POST","/orders","SV1",payload)
        record("TC-105","POST","/orders","SV1","409 OUT_OF_STOCK; all stocks unchanged",r,body=payload,state={"before":before,"after":(stock(a),stock(b))})
        a=dish("Repro missing",20).json()["id"];payload={"items":[{"dish_id":a,"quantity":2},{"dish_id":999999,"quantity":1}]}
        before=stock(a);r=request("POST","/orders","SV1",payload)
        record("TC-107","POST","/orders","SV1","404 DISH_NOT_FOUND; stock unchanged",r,body=payload,state={"before":before,"after":stock(a)})
        a=dish("Repro precedence",0).json()["id"];payload={"items":[{"dish_id":a,"quantity":1},{"dish_id":999999,"quantity":1}]}
        record("TC-108","POST","/orders","SV1","404 before stock validation",request("POST","/orders","SV1",payload),body=payload)
        a=dish("Repro foreign cancel",20).json()["id"];oid=place(a,2);path=f"/orders/{oid}"
        r=request("POST",path+"/cancel","SV2")
        record("TC-120","POST",path+"/cancel","SV2","403; PENDING, stock 18",r,state={"order":request("GET",path,"SV1").json()["status"],"stock":stock(a)})
        for tc,payload in [("TC-129",{}),("TC-130",{"status":None})]:
            a=dish("Repro terminal "+tc,20).json()["id"];oid=place(a);path=f"/orders/{oid}"
            for phase in ("PREPARING","DONE"):
                assert request("PATCH",path+"/status","STAFF",{"status":phase}).status_code==200
            r=request("PATCH",path+"/status","STAFF",payload)
            record(tc,"PATCH",path+"/status","STAFF","409 INVALID_TRANSITION; DONE unchanged",r,body=payload,state={"status":request("GET",path,"SV1").json()["status"]})
        for v in ("","abc"):
            record("TC-136","GET","/dishes",None,"422 not 5xx",request("GET","/dishes",params={"limit":v}),params={"limit":v})
    finally:
        stop_server(server)
        (out/"manual_reproduction.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    return rows

if __name__=="__main__": reproduce()
