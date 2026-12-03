#!/usr/bin/env python3
"""Read-only 9555 readiness. No provider requests; no browser URLs or credentials logged."""
import json,sys
from urllib.request import urlopen
from urllib.parse import urlsplit
def read(path):
    with urlopen("http://127.0.0.1:9555"+path,timeout=4) as r:
        return json.load(r)
def main():
    try:
        version=read("/json/version")
        targets=read("/json/list")
        pages=[t for t in targets if t.get("type")=="page" and t.get("webSocketDebuggerUrl")]
        naver=sum(urlsplit(t.get("url","")).hostname=="map.naver.com" for t in pages)
        result={"port":9555,"chrome_cdp":bool(version.get("Browser") and version.get("webSocketDebuggerUrl")),"page_count":len(pages),"naver_map_pages":naver}
        result["ready"]=result["chrome_cdp"] and len(pages)==1 and naver==1
        print(json.dumps(result))
        return 0 if result["ready"] else 2
    except (OSError,ValueError) as e:
        print(json.dumps({"port":9555,"ready":False,"error_type":type(e).__name__}))
        return 2
if __name__=="__main__":sys.exit(main())
