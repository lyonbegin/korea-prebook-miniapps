"""Export the allowlisted public UNNI catalog tables for GitHub Pages.
Never export inquiries, inquiry messages, raw response cache, or personal data.
"""
import argparse,asyncio,hashlib,json,os
from datetime import date,datetime
from decimal import Decimal
from pathlib import Path
import asyncpg

QUERIES={
 "categories":"SELECT category_id,parent_category_id,name_en,source_path,source_updated_at FROM unni_clone.categories ORDER BY category_id",
 "hospitals":"SELECT original_hospital_id,name,source_url,city,address,public_rating,public_review_count,attributes,fetched_at,rights_status FROM unni_clone.hospitals ORDER BY original_hospital_id",
 "doctors":"SELECT original_doctor_id,original_hospital_id,display_name,source_url,public_attributes,fetched_at,rights_status FROM unni_clone.doctors ORDER BY original_doctor_id",
 "events":"SELECT original_event_id,original_hospital_id,public_title,source_url,public_rating,public_review_count,min_price,currency,public_attributes,fetched_at,rights_status FROM unni_clone.events ORDER BY original_event_id",
 "event_categories":"SELECT original_event_id,category_id FROM unni_clone.event_categories ORDER BY original_event_id,category_id",
 "event_options":"SELECT source_option_key,original_event_id,original_option_id,display_order,public_name,local_price,currency,public_attributes,fetched_at,rights_status FROM unni_clone.event_options ORDER BY original_event_id,display_order",
 "option_price_history":"SELECT id,source_option_key,observed_at,usd_sale_price,usd_original_price,local_krw,discount_percent FROM unni_clone.option_price_history ORDER BY id",
 "media_assets":"SELECT entity_type,original_entity_id,source_url,license_status,storage_path,created_at FROM unni_clone.media_assets ORDER BY entity_type,original_entity_id,asset_id",
 "source_provenance":"SELECT source_key,entity_type,original_entity_id,canonical_url,reviewed_permission,observed_at,notes FROM unni_clone.source_provenance ORDER BY entity_type,original_entity_id",
 "catalog_page_refs":"SELECT source_path,page_type,observed_at FROM unni_clone.catalog_page_refs ORDER BY source_path",
 "catalog_link_refs":"SELECT source_path,target_path,observed_at FROM unni_clone.catalog_link_refs ORDER BY source_path,target_path",
 "article_refs":"SELECT original_article_id,canonical_url,public_title,observed_at FROM unni_clone.article_refs ORDER BY original_article_id",
 "region_refs":"SELECT original_region_id,parent_region_id,public_name,observed_at FROM unni_clone.region_refs ORDER BY original_region_id",
 "observed_category_events":"SELECT category_id,original_event_id,source_path,observed_at FROM unni_clone.observed_category_events ORDER BY category_id,original_event_id,source_path",
 "catalog_discovery_batches":"SELECT evidence_run_id,artifact_id,source_commit,attempted_events,attempted_hospitals,unique_event_ids,unique_hospital_ids,verified_hospitals,failed_attempts,listed_event_total,listed_hospital_total,verified_pagination,unvisited_pagination,complete,limitations,pagination_metadata,imported_at FROM unni_clone.catalog_discovery_batches ORDER BY evidence_run_id",
 "catalog_discovery_attempts":"SELECT evidence_run_id,attempt_index,entity_type,original_entity_id,source_http_status,cache_status,sql_http_status,sql_verified,related_count,options_count,source_title,sql_id,sql_title,fetched_at,imported_at FROM unni_clone.catalog_discovery_attempts ORDER BY evidence_run_id,attempt_index",
 "catalog_discovery_links":"SELECT evidence_run_id,target_path,target_kind,target_id,imported_at FROM unni_clone.catalog_discovery_links ORDER BY evidence_run_id,target_path"
}
def clean(v):
 if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
 if isinstance(v,(list,tuple)):return [clean(x) for x in v]
 if isinstance(v,(datetime,date)):return v.isoformat()
 if isinstance(v,Decimal):return str(v)
 if isinstance(v,bytes):return None
 return v
async def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args()
 pool=await asyncpg.create_pool(os.environ["DATABASE_URL"],min_size=1,max_size=3)
 try:
  async with pool.acquire() as c:
   data={};counts={}
   for name,sql in QUERIES.items():
    try:rows=await c.fetch(sql)
    except asyncpg.UndefinedTableError:rows=[]
    data[name]=[clean(dict(x)) for x in rows];counts[name]=len(rows)
   payload={"schemaVersion":1,"observedAt":datetime.now().astimezone().isoformat(),"schema":"unni_clone","counts":counts,"tables":data}
   raw=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
   out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
   manifest={"schemaVersion":1,"observedAt":payload["observedAt"],"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"counts":counts,"excludedTables":["unni_clone.inquiries","unni_clone.inquiry_messages","unni_clone.original_response_cache"]}
   out.with_name("database-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
   print("PAGES_DATABASE_EXPORT",json.dumps(manifest,ensure_ascii=False),flush=True)
 finally:await pool.close()
if __name__=="__main__":asyncio.run(main())
