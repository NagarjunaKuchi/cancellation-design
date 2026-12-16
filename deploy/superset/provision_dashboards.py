"""Idempotently creates the starter "Cancellation - Overview" dashboard in Superset through its REST API and enables embedding.
Statistics only: the datasets are the v_rpt_* views, which carry no NIN/AIN and no application id.
Environment: SS (Superset base URL), PW (Superset admin password), EMBED_DOMAINS (comma list of UI origins allowed to embed).
Prints the embedded dashboard id: put it in SUPERSET_DASHBOARDS (service) and REPORT_DASHBOARDS (UI) and set REPORTS_ENABLED=true."""
import os,sys,json,time,requests
base=os.environ.get("SS","http://localhost:8088"); pw=os.environ["PW"]
s=requests.Session()
for _ in range(60):
    try:
        if requests.get(base+"/health",timeout=5).ok: break
    except requests.RequestException: pass
    time.sleep(5)
t=s.post(base+"/api/v1/security/login",json={"username":"admin","password":pw,"provider":"db","refresh":True}).json()["access_token"]
s.headers["Authorization"]="Bearer "+t
c=s.get(base+"/api/v1/security/csrf_token/").json()["result"]; s.headers.update({"X-CSRFToken":c,"Referer":base})
dbs=s.get(base+"/api/v1/database/").json()["result"]; db=[d for d in dbs if d["database_name"].startswith("Cancellation")][0]["id"]
def ds(name):
    r=s.get(base+"/api/v1/dataset/",params={"q":json.dumps({"filters":[{"col":"table_name","opr":"eq","value":name}]})}).json()
    if r["result"]: return r["result"][0]["id"]
    r=s.post(base+"/api/v1/dataset/",json={"database":db,"schema":"public","table_name":name}); r.raise_for_status(); return r.json()["id"]
sub=ds("v_rpt_submissions"); stg=ds("v_rpt_stages")
CNT={"expressionType":"SQL","sqlExpression":"COUNT(*)","label":"Applications"}
def chart(name,dsid,viz,params):
    p={"datasource":f"{dsid}__table","viz_type":viz,"adhoc_filters":[],"row_limit":1000,**params}
    q=s.get(base+"/api/v1/chart/",params={"q":json.dumps({"filters":[{"col":"slice_name","opr":"eq","value":name}]})}).json()["result"]
    body={"slice_name":name,"viz_type":viz,"datasource_id":dsid,"datasource_type":"table","params":json.dumps(p)}
    if q: r=s.put(base+f"/api/v1/chart/{q[0]['id']}",json=body); i=q[0]["id"]
    else: r=s.post(base+"/api/v1/chart/",json=body); i=r.json().get("id")
    r.raise_for_status(); print(name,i); return i
bar=lambda x,m=CNT:{"x_axis":x,"metrics":[m],"groupby":[],"orientation":"vertical","show_legend":False,"y_axis_format":",d"}
ids=[
 chart("Total applications",sub,"big_number_total",{"metric":CNT,"y_axis_format":",d"}),
 chart("Open applications",sub,"big_number_total",{"metric":{"expressionType":"SQL","sqlExpression":"COUNT(*) FILTER (WHERE NOT is_closed)","label":"Open"},"y_axis_format":",d"}),
 chart("Applications submitted per day",sub,"echarts_timeseries_bar",{"x_axis":"submitted_on","time_grain_sqla":"P1D","metrics":[CNT],"groupby":[],"y_axis_format":",d"}),
 chart("Applications by status",sub,"pie",{"metric":CNT,"groupby":["status"],"show_labels":True,"label_type":"key_value","donut":False}),
 chart("Applications by reason",sub,"echarts_timeseries_bar",{**bar("reason"),"orientation":"horizontal"}),
 chart("Applications by requesting entity",sub,"echarts_timeseries_bar",{**bar("requesting_entity"),"orientation":"horizontal"}),
 chart("Applications by submitter",sub,"echarts_timeseries_bar",{**bar("submitted_by"),"orientation":"horizontal"}),
 chart("NIN vs AIN",sub,"pie",{"metric":CNT,"groupby":["id_type"],"show_labels":True,"label_type":"key_value"}),
 chart("Stages opened by type (Interview, Notice, ...)",stg,"echarts_timeseries_bar",{**bar("stage_code")}),
 chart("Interview and notice outcomes",stg,"echarts_timeseries_bar",{"x_axis":"stage_code","metrics":[CNT],"groupby":["outcome"],"stack":True,"adhoc_filters":[{"expressionType":"SQL","sqlExpression":"stage_code IN ('INTERVIEW','NOTICE') AND state <> 'OPEN'","clause":"WHERE"}],"y_axis_format":",d"}),
 chart("Average days per stage",stg,"echarts_timeseries_bar",{"x_axis":"stage_code","metrics":[{"expressionType":"SQL","sqlExpression":"ROUND(AVG(duration_days)::numeric,1)","label":"Avg days"}],"groupby":[]}),
]
q=s.get(base+"/api/v1/dashboard/",params={"q":json.dumps({"filters":[{"col":"dashboard_title","opr":"eq","value":"Cancellation - Overview"}]})}).json()["result"]
rows=[[ids[0],ids[1],ids[7]],[ids[2]],[ids[3],ids[4]],[ids[5],ids[6]],[ids[8],ids[9],ids[10]]]
pos={"DASHBOARD_VERSION_KEY":"v2","ROOT_ID":{"type":"ROOT","id":"ROOT_ID","children":["GRID_ID"]},"GRID_ID":{"type":"GRID","id":"GRID_ID","children":[],"parents":["ROOT_ID"]},
 "HEADER_ID":{"id":"HEADER_ID","type":"HEADER","meta":{"text":"Cancellation - Overview"}}}
for ri,row in enumerate(rows):
    rid=f"ROW-{ri}"; pos["GRID_ID"]["children"].append(rid); pos[rid]={"type":"ROW","id":rid,"children":[],"parents":["ROOT_ID","GRID_ID"],"meta":{"background":"BACKGROUND_TRANSPARENT"}}
    w=12//len(row)
    for cid in row:
        k=f"CHART-{cid}"; pos[rid]["children"].append(k)
        pos[k]={"type":"CHART","id":k,"children":[],"parents":["ROOT_ID","GRID_ID",rid],"meta":{"chartId":cid,"width":w,"height":30 if len(row)>1 or ri else 30}}
body={"dashboard_title":"Cancellation - Overview","slug":"cancellation-overview","position_json":json.dumps(pos),"published":True}
if q: did=q[0]["id"]; s.put(base+f"/api/v1/dashboard/{did}",json=body).raise_for_status()
else: did=s.post(base+"/api/v1/dashboard/",json=body).json()["id"]
for cid in ids: s.put(base+f"/api/v1/chart/{cid}",json={"dashboards":[did]}).raise_for_status()
print("dashboard",did)

dom=[d.strip() for d in os.environ.get("EMBED_DOMAINS","").split(",") if d.strip()]
r=s.post(base+f"/api/v1/dashboard/{did}/embedded",json={"allowed_domains":dom}); r.raise_for_status()
print("EMBEDDED_ID="+r.json()["result"]["uuid"])
