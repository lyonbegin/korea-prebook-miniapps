import argparse,json
from pathlib import Path
from bs4 import BeautifulSoup
from db_reconcile import request,save
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
 route="/us/events?categoryId=411"
 r=request("/gateway/public-web"+route,True)
 row={"route":route,"http":r.status_code,"bytes":len(r.content),"content_type":r.headers.get("content-type")}
 if r.status_code in (401,403,429):raise SystemExit("source_denial_"+str(r.status_code))
 if r.status_code!=200:raise SystemExit("event_page_not_200")
 soup=BeautifulSoup(r.content,"html.parser");tag=soup.select_one("script#__NEXT_DATA__")
 if not tag:raise SystemExit("missing_next_data")
 pp=json.loads(tag.string or tag.get_text()).get("props",{}).get("pageProps",{})
 q=pp.get("query",{})
 if not isinstance(q,dict):q={}
 row["query"]=q
 row["data_keys"]=sorted((pp.get("data") or {}).keys())
 row["pagination"]=(pp.get("data") or {}).get("serviceOfferPagination",{})
 save(out,"event-query.json",row);print("EVENT_QUERY",json.dumps(row,ensure_ascii=False),flush=True)
if __name__=="__main__":main()
