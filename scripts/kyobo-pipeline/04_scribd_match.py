"""Match against an authorized metadata index, never download or unlock documents."""
import json, os, unicodedata
from pathlib import Path
from collections import defaultdict
out=Path("output")
books=json.loads((out/"books.json").read_text())
def norm(value):
    return "".join(c for c in unicodedata.normalize("NFKC",str(value or "")).casefold() if c.isalnum())
raw=os.getenv("SCRIBD_AUTHORIZED_INDEX_JSON","")
result=[]; status={"status":"blocked","exact":0,"review":0,"no_result":0}
if raw and books:
    try:
        source=json.loads(raw)
        if source.get("authorized") is not True or not source.get("authorization_reference") or source.get("artifact_export_authorized") is not True: raise ValueError()
        documents=source["documents"]
        index=defaultdict(list)
        for doc in documents: index[norm(doc.get("title"))].append(doc)
        for book in books:
            candidates=index.get(norm(book["title"]),[])
            exact=[d for d in candidates if d.get("document_id") and d.get("isbn") and norm(d["isbn"])==norm(book["isbn"]) and d.get("actual_author") and norm(d["actual_author"])==norm(book["author"])]
            outcome="exact" if len(exact)==1 else "review" if candidates else "no_result"
            status[outcome]+=1
            result.append({"isbn":book["isbn"],"match_status":outcome,"document_id":str(exact[0]["document_id"]) if outcome=="exact" else None,"candidate_ids":[str(d.get("document_id")) for d in candidates if d.get("document_id")],"rights_verified":bool(outcome=="exact" and exact[0].get("rights_verified") is True)})
        status["status"]="completed"
    except (ValueError,KeyError,TypeError):
        status["reason"]="Authorized index invalid"
else:
    status["reason"]="Authorized index or catalog records unavailable"
(out/"book_matches.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
(out/"match_status.json").write_text(json.dumps(status,ensure_ascii=False,indent=2))
print(json.dumps(status,ensure_ascii=False))
