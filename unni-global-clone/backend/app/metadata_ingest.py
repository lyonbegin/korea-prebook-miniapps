"""Extract and persist only public factual metadata AFTER serving an upstream response.

The third-party HTML itself is never stored when Cache-Control is no-store/private.
No authentication, patient data, individual reviews, photographs, long marketing
descriptions or personalized responses are persisted here.
"""
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal
from html import unescape

from bs4 import BeautifulSoup

logger=logging.getLogger("unni.metadata")
EVENT_RE=re.compile(r"^/us/events/(\d+)$")
HOSP_RE=re.compile(r"^/us/hospitals/(\d+)$")
DOCTOR_RE=re.compile(r"^/us/doctors/(\d+)$")
MONEY_RE=re.compile(r"\$\s*([\d,]+(?:\.\d+)?)")
WON_RE=re.compile(r"₩\s*([\d,]+)")
DISCOUNT_RE=re.compile(r"(\d+(?:\.\d+)?)\s*%\s*\$\s*([\d,]+(?:\.\d+)?)")
RATING_RE=re.compile(r"(?:^|[^\d.])((?:10|[0-9])\.\d)(?=\D|$)")
REVIEWS_RE=re.compile(r"([\d,]+)\s*Reviews\b",re.I)
ATTRS={
    "area":r"Treatment area:\s*(.+?)(?=Steroid:|Product Origin:|Brand:|\d+\s*session|$)",
    "steroid":r"Steroid:\s*(.+?)(?=Treatment area:|Product Origin:|Brand:|\d+\s*session|$)",
    "product_origin":r"Product Origin:\s*(.+?)(?=Brand:|\d+\s*session|$)",
    "brand":r"Brand:\s*(.+?)(?=\d+\s*session|$)",
    "handpiece":r"Handpiece:\s*(.+?)(?=Treatment area:|\d+\s*session|$)",
}
def clean(v):
    return re.sub(r"\s+"," ",str(v or "")).strip()
def decimals(v):
    try:return float(v.replace(",","").replace("$","").replace("₩","").strip())
    except (ValueError,AttributeError):return None
def text(el):
    return clean(el.get_text(" ",strip=True)) if el is not None else ""
def first(soup,query):
    return soup.select_one(query)
def get_nearby(h,limit=12):
    out=[]
    for i,el in enumerate(h.next_siblings):
        if i>=limit:break
        name=getattr(el,"name",None)
        if name in ("h2","h3","h4"):break
        t=text(el) if name else clean(str(el))
        if t:out.append(t)
    if not out:
        for sib in h.find_next_siblings(limit=limit):
            if sib.name in ("h2","h3","h4"):break
            t=text(sib)
            if t:out.append(t)
    return " ".join(out)[:3000]
def public_stats(soup,heading):
    all_text=text(soup)
    title=text(heading)
    start=all_text.find(title)+len(title) if title else 0
    excerpt=all_text[start:start+550]
    fused=re.search(r"((?:10|[0-9])\.\d)\s*(\d{1,3}(?:,\d{3})+)\s*Reviews\b",excerpt,re.I)
    if fused:
        return decimals(fused.group(1)),int(fused.group(2).replace(",",""))
    score=re.search(r"(?<![\d.])((?:10|[0-9])\.\d)",excerpt)
    reviews=re.search(r"([\d,]+)\s*Reviews\b",excerpt,re.I) or re.search(r"\bReviews\s*([\d,]+)",excerpt,re.I)
    return (decimals(score.group(1)) if score else None,
            int(reviews.group(1).replace(",","")) if reviews else None)

def source_hospital(soup):
    link=soup.find("a",href=re.compile(r"/us/hospitals/\d+"))
    if not link:return None
    match=re.search(r"/us/hospitals/(\d+)",link.get("href",""))
    if not match:return None
    hid=match.group(1)
    heading=next((x for x in soup.find_all("h2") if re.search(r"Clinic|Hospital|Plastic Surgery|U Line",text(x),re.I)
         and not re.search(r"Reviews|About|Procedure Info",text(x),re.I)),None)
    name=text(heading) or text(link) or ("Clinic "+hid)
    return hid,name
def public_option_id_pairs(raw_html):
    """Only original id+name pairs actually present in anonymous public SSR.
    A UUID with a different name or a different order is never assigned.
    """
    if not raw_html:
        return []
    raw=raw_html.decode("utf-8","replace") if isinstance(raw_html,bytes) else str(raw_html)
    pattern=re.compile(r'"id":"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})","name":"((?:\\\\.|[^"\\\\])*)"',re.I)
    rows=[]
    for m in pattern.finditer(raw):
        try:
            name=json.loads('"'+m.group(2)+'"')
        except (ValueError,TypeError):
            name=m.group(2)
        rows.append((m.group(1).lower(),clean(name)))
    return rows

def get_option_rows(soup,event_id,url,raw_html=None):
    h3s=soup.find_all("h3")
    rows=[]
    info=soup.find(lambda x:x.name=="h2" and text(x).lower()=="procedure info")
    for h in h3s:
        title=text(h)
        if not title or len(title)>180 or re.match(r"Option\s+\d+$",title,re.I):continue
        if info and not (info.sourceline or 0)<(h.sourceline or 0):
            # Source line numbers may be absent for the minified original; later
            # strict price presence filters eliminate non-option headings.
            pass
        body=get_nearby(h,limit=15)
        money=list(MONEY_RE.finditer(body))
        if not money:continue
        discount=DISCOUNT_RE.search(body)
        prices=[decimals(m.group(1)) for m in money]
        sale=decimals(discount.group(2)) if discount else prices[-1]
        old=prices[0] if discount and len(prices)>1 else None
        won=WON_RE.search(body)
        fields={}
        for key,pattern in ATTRS.items():
            m=re.search(pattern,title+" "+body,re.I)
            if m:fields[key]=clean(m.group(1))[:120]
        qty=re.search(r"(\d+(?:\.\d+)?)\s*(cc|ml|unit|shot|area)\b",title+" "+body,re.I)
        if qty:fields.update(quantity=decimals(qty.group(1)),unit=qty.group(2))
        sessions=re.search(r"(\d+)\s*session\(s\)",body,re.I)
        if sessions:fields["sessions"]=int(sessions.group(1))
        option_id=None
        if "optionId=" in url:
            top=next((a for a in h3s if re.match(r"Option\s+\d+",text(a),re.I)),None)
            n=re.search(r"Option\s+(\d+)",text(top),re.I) if top else None
            if n and int(n.group(1))==len(rows)+1:
                option_id=re.search(r"(?:[?&])optionId=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?:&|$)",url,re.I)
                option_id=option_id.group(1) if option_id else None
        rows.append(dict(key=event_id+":"+str(len(rows)+1),order=len(rows)+1,
            name=title,price=sale,original_price=old,discount_percent=decimals(discount.group(1)) if discount else None,
            local_price=decimals(won.group(1)) if won else None,attributes=fields,option_id=option_id))
    # Map UUIDs from the real public option list, not just the currently
    # selected option in the URL. Duplicate display names stay separate by
    # their original ordering.
    observed=public_option_id_pairs(raw_html)
    cursor=0
    for row in rows:
        for idx in range(cursor,len(observed)):
            candidate_id,candidate_name=observed[idx]
            if candidate_name.casefold()==clean(row["name"]).casefold():
                row["option_id"]=candidate_id
                cursor=idx+1
                break
    return rows[:150]
def public_doctors_in_hospital(soup):
    """Public physician roster from SSR pageProps plus visible cards; never patient data."""
    found,seen=[],set()
    def add(identifier,name,attributes=None):
        identifier=str(identifier or "").strip()
        name=clean(name)
        if not re.fullmatch(r"\d{1,12}",identifier) or not name or len(name)>90:
            return
        if re.search(r"clinic|hospital|review|download|sign.?up|log.?in",name,re.I):
            return
        row={"id":identifier,"name":name,"attributes":attributes or {}}
        if identifier in seen:
            for prior in found:
                if prior["id"]==identifier:
                    prior["attributes"].update(row["attributes"])
                    if len(row["name"])>len(prior["name"]):prior["name"]=row["name"]
                    break
            return
        seen.add(identifier);found.append(row)
    # Current UNNI SSR exposes the public clinic roster in pageProps.data.doctors.
    # Keep the visible DOM selector as a fallback for alternate page variants.
    tag=soup.select_one("script#__NEXT_DATA__")
    if tag:
        try:
            payload=json.loads(tag.string or tag.get_text())
            page=payload.get("props",{}).get("pageProps",{})
            doctors=page.get("data",{}).get("doctors",[])
            if isinstance(doctors,list):
                allowed=("majorName","specialist","chief","treatmentTags","statistics","profileImageUrl")
                for doctor in doctors:
                    if not isinstance(doctor,dict):continue
                    attrs={k:doctor[k] for k in allowed if k in doctor and isinstance(doctor[k],(str,int,float,bool,list,dict,type(None)))}
                    add(doctor.get("doctorId") or doctor.get("id"),doctor.get("name"),attrs)
        except (ValueError,TypeError,AttributeError):
            logger.debug("Public SSR doctor roster was not parseable",exc_info=True)
    for anchor in soup.select('a[data-testid="doctor-profile"][href*="/us/doctors/"]'):
        match=re.search(r"/us/doctors/(\d+)(?:[/?#]|$)",anchor.get("href",""))
        if not match:continue
        name=text(anchor.select_one(".doctorName")) or text(anchor.find("h3"))
        name=re.sub(r"\s+Dr\.?\s*$","",name).strip()
        add(match.group(1),name)
    return found
def hospital_info(soup):
    out={}
    main=text(soup)
    m=REVIEWS_RE.search(main[:1100])
    if m:out["review_count"]=int(m.group(1).replace(",",""))
    s=soup.find(lambda x:x.name=="h2" and text(x)=="Specialties")
    if s:
        raw=get_nearby(s,limit=7)
        if not raw:
            match=re.search(r"Specialties\s*(.+?)(?:All Doctors|Clinic Hours)",text(soup),re.I)
            raw=match.group(1) if match else ""
        allowed=["Body","Skin","Lifting","Botox","Filler","Eye","Hair","Dental"]
        out["specialties"]=[name for name in allowed if name.lower() in raw.lower()]
    highlights=soup.find(lambda x:x.name=="h2" and "Clinic Highlights" in text(x))
    if highlights:out["highlights"]=[text(h) for h in soup.find_all("h3")
      if re.search("camera|after-hours|non-surgical|credentials|post-procedure",text(h),re.I)][:12]
    hours=soup.find(lambda x:x.name=="h2" and text(x)=="Clinic Hours")
    if hours:
        table=hours.find_next("table")
        if table:out["hours"]=[[text(cell) for cell in row.select("td,th")] for row in table.select("tr")]
        m=re.search(r"Closed on[^.]+\.",main,re.I)
        if m:out["closed_notice"]=m.group(0)
    address=soup.find(lambda x:x.name=="h2" and text(x)=="Address")
    if address:
        raw=get_nearby(address,limit=4)[:350]
        if not raw:
            match=re.search(r"\b\d{1,4}\s+[A-Za-z][A-Za-z\d\s-]{2,80}-?(?:ro|gil|road|street)[^.;]{0,150}Republic of Korea[^.;]{0,100}",text(soup),re.I)
            raw=match.group(0) if match else ""
        raw=re.split(r"Clinic Info|Clinic Highlights|Procedures|Reviews|Copy|[{}]",raw,maxsplit=1)[0].strip().rstrip(",")
        out["address"]=raw
    return out
async def ingest_public_metadata(pool,path,query,body):
    if pool is None or not body or len(body)>5_000_000:return None
    match=EVENT_RE.match(path) or HOSP_RE.match(path) or DOCTOR_RE.match(path)
    if not match:return None
    kind="event" if EVENT_RE.match(path) else "hospital" if HOSP_RE.match(path) else "doctor"
    identifier=match.group(1)
    url="https://unni.app"+path+("?"+query if query else "")
    soup=BeautifulSoup(body.decode("utf-8","replace"),"html.parser")
    main=soup.find_all("main")[-1] if soup.find_all("main") else soup
    heading=main.find("h1")
    title=text(heading)
    if kind == "doctor":
        # Global doctor pages often have no h1. Prefer a short proper name
        # in the main paragraphs, never navigation, legal or marketing labels.
        blocked=re.compile(r"scan qr|sign up|app download|original|contact us|healing paper|company|terms|"
                           r"privacy|clinic|hospital|review|follow|about|favorite|procedure|"
                           r"patient|medical|service|rights reserved|global|experience",re.I)
        # The source renders the doctor name in a plain text node (not always <p>).
        # Prefer actual stripped strings before fallback heading matches.
        paragraphs=[clean(v) for v in main.stripped_strings]
        candidates=[v for v in paragraphs if v and len(v)<=70 and
            not blocked.search(v) and re.fullmatch(
                r"[A-Z][a-z'-]{2,25}(?:\s+[A-Z][a-z'-]{2,25}){1,3}(?:\s+Dr\.)?",v)]
        if not candidates:
            # h1 or h2 is a backup only when no paragraph provides a verified name.
            candidates=[text(el) for el in main.find_all(["h1","h2"])
                if text(el) and not blocked.search(text(el)) and
                re.fullmatch(r"[A-Z][a-z'-]{2,25}(?:\s+[A-Z][a-z'-]{2,25}){1,3}",text(el))]
        title=candidates[0] if candidates else ""
    if not title:return None
    rating,reviews=public_stats(main,heading)
    if kind=="doctor":rating=None  # Clinic rating lower on this page is not a doctor rating.
    now=datetime.now(timezone.utc)
    async with pool.acquire() as conn:
      async with conn.transaction():
        if kind=="event":
            clinic=source_hospital(main)
            hid=None
            if clinic:
                hid,clinic_name=clinic
                await conn.execute("""INSERT INTO unni_clone.hospitals
                  (original_hospital_id,name,source_url,rights_status,fetched_at)
                  VALUES($1,$2,$3,'metadata_only',$4)
                  ON CONFLICT (original_hospital_id) DO NOTHING""",
                  hid,clinic_name,"https://unni.app/us/hospitals/"+hid,now)
            options=get_option_rows(main,identifier,url,body)
            minimum=min([o["price"] for o in options if o["price"] is not None],default=None)
            await conn.execute("""INSERT INTO unni_clone.events
             (original_event_id,original_hospital_id,public_title,source_url,public_rating,public_review_count,min_price,currency,public_attributes,fetched_at,rights_status)
             VALUES ($1,$2,$3,$4,$5,$6,$7,'USD',$8::jsonb,$9,'metadata_only')
             ON CONFLICT(original_event_id) DO UPDATE SET
             original_hospital_id=COALESCE(EXCLUDED.original_hospital_id,unni_clone.events.original_hospital_id),
             public_title=EXCLUDED.public_title,public_rating=EXCLUDED.public_rating,
             min_price=EXCLUDED.min_price,public_attributes=EXCLUDED.public_attributes,fetched_at=EXCLUDED.fetched_at""",
             identifier,hid,title,url,rating,reviews,minimum,json.dumps({"option_count":len(options),"factual_source":"public_source"}),now)
            for o in options:
                await conn.execute("""INSERT INTO unni_clone.event_options
                  (source_option_key,original_event_id,original_option_id,display_order,public_name,local_price,currency,public_attributes,fetched_at,rights_status)
                  VALUES ($1,$2,$3,$4,$5,$6,'USD',$7::jsonb,$8,'metadata_only')
                  ON CONFLICT(source_option_key) DO UPDATE SET
                  original_option_id=COALESCE(EXCLUDED.original_option_id,unni_clone.event_options.original_option_id),
                  public_name=EXCLUDED.public_name,local_price=EXCLUDED.local_price,
                  public_attributes=EXCLUDED.public_attributes,fetched_at=EXCLUDED.fetched_at""",
                  o["key"],identifier,o["option_id"],o["order"],o["name"],o["price"],
                  json.dumps({"discountPercent":o["discount_percent"],"originalPrice":o["original_price"],
                    "localKRW":o["local_price"],"attributes":o["attributes"]}),now)
                # Public factual values only: retain first observation and
                # every actual price change without saving the no-store HTML.
                await conn.execute("""INSERT INTO unni_clone.option_price_history
                  (source_option_key,observed_at,usd_sale_price,usd_original_price,local_krw,discount_percent)
                  SELECT $1,$2,$3,$4,$5,$6
                  WHERE NOT EXISTS (
                    SELECT 1 FROM (
                      SELECT usd_sale_price,usd_original_price,local_krw,discount_percent
                      FROM unni_clone.option_price_history
                      WHERE source_option_key=$1
                      ORDER BY observed_at DESC,id DESC LIMIT 1
                    ) latest
                    WHERE latest.usd_sale_price IS NOT DISTINCT FROM $3
                      AND latest.usd_original_price IS NOT DISTINCT FROM $4
                      AND latest.local_krw IS NOT DISTINCT FROM $5
                      AND latest.discount_percent IS NOT DISTINCT FROM $6
                  )
                  ON CONFLICT DO NOTHING""",o["key"],now,o["price"],o["original_price"],
                    o["local_price"],o["discount_percent"])
        elif kind=="hospital":
            info=hospital_info(main)
            await conn.execute("""INSERT INTO unni_clone.hospitals
              (original_hospital_id,name,source_url,address,public_rating,public_review_count,attributes,fetched_at,rights_status)
              VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb,$8,'metadata_only')
              ON CONFLICT(original_hospital_id) DO UPDATE SET
              name=EXCLUDED.name,address=EXCLUDED.address,public_rating=EXCLUDED.public_rating,
              public_review_count=EXCLUDED.public_review_count,attributes=EXCLUDED.attributes,fetched_at=EXCLUDED.fetched_at""",
              identifier,title,url,info.get("address"),rating,reviews,json.dumps(info),now)
            for doc in public_doctors_in_hospital(main):
                await conn.execute("""INSERT INTO unni_clone.doctors
                    (original_doctor_id,original_hospital_id,display_name,source_url,public_attributes,fetched_at,rights_status)
                    VALUES ($1,$2,$3,$4,$5::jsonb,$6,'metadata_only')
                    ON CONFLICT(original_doctor_id) DO UPDATE SET
                    original_hospital_id=COALESCE(unni_clone.doctors.original_hospital_id,EXCLUDED.original_hospital_id),
                    display_name=CASE
                      WHEN unni_clone.doctors.display_name IS NULL
                        OR unni_clone.doctors.display_name ~* '(clinic|hospital|^doctor$)'
                      THEN EXCLUDED.display_name ELSE unni_clone.doctors.display_name END,
                    public_attributes=CASE WHEN EXCLUDED.public_attributes <> '{}'::jsonb THEN EXCLUDED.public_attributes ELSE unni_clone.doctors.public_attributes END,
                    fetched_at=EXCLUDED.fetched_at""",
                    doc["id"],identifier,doc["name"],
                    "https://unni.app/us/doctors/"+doc["id"],json.dumps(doc.get("attributes",{})),now)
        else:
            clinic=source_hospital(main)
            hid=None
            if clinic:
                hid,name=clinic
                await conn.execute("""INSERT INTO unni_clone.hospitals
                  (original_hospital_id,name,source_url,rights_status,fetched_at)
                  VALUES($1,$2,$3,'metadata_only',$4)
                  ON CONFLICT(original_hospital_id) DO NOTHING""",hid,name,"https://unni.app/us/hospitals/"+hid,now)
            await conn.execute("""INSERT INTO unni_clone.doctors
               (original_doctor_id,original_hospital_id,display_name,source_url,public_attributes,fetched_at,rights_status)
               VALUES($1,$2,$3,$4,$5::jsonb,$6,'metadata_only')
               ON CONFLICT(original_doctor_id) DO UPDATE SET
               display_name=EXCLUDED.display_name,public_attributes=EXCLUDED.public_attributes,fetched_at=EXCLUDED.fetched_at""",
               identifier,hid,title,url,json.dumps({"rating":rating,"reviews":reviews}),now)
        await conn.execute("""INSERT INTO unni_clone.source_provenance
          (source_key,entity_type,original_entity_id,canonical_url,reviewed_permission,observed_at,notes)
          VALUES($1,$2,$3,$4,'not_reviewed',$5,'Factual metadata only; source no-store HTML was not retained')
          ON CONFLICT(source_key) DO UPDATE SET observed_at=EXCLUDED.observed_at""",
          kind+":"+identifier,kind,identifier,"https://unni.app"+path,now)
    return {"type":kind,"id":identifier}


def snapshot_decimal(value):
    """Parse a numeric value from the already-saved public catalog snapshot."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def snapshot_count(value):
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    digits = re.sub(r"\D", "", str(value))
    return int(digits) if digits else None


def snapshot_jsonld_objects(value):
    """Read concatenated schema.org JSON-LD objects embedded in saved page text."""
    marker_pattern = re.compile(r'"@context"\s*:\s*"https://schema\.org"')
    if not isinstance(value, str) or not marker_pattern.search(value):
        return []
    decoder = json.JSONDecoder()
    objects = []
    seen = set()
    position = 0
    while True:
        marker_match = marker_pattern.search(value, position)
        if not marker_match:
            break
        marker_at = marker_match.start()
        start = value.rfind("{", 0, marker_at + 1)
        if start < 0:
            position = marker_match.end()
            continue
        try:
            obj, end = decoder.raw_decode(value, start)
        except (ValueError, TypeError):
            position = marker_match.end()
            continue
        if isinstance(obj, dict) and obj.get("@context") == "https://schema.org":
            identity = (str(obj.get("@type")), str(obj.get("@id") or obj.get("name") or ""))
            if identity not in seen:
                seen.add(identity)
                objects.append(obj)
        position = max(end, marker_match.end())
    return objects


def _snapshot_walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from _snapshot_walk_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from _snapshot_walk_strings(child)


def _snapshot_types(obj):
    value = obj.get("@type")
    return set(value if isinstance(value, list) else [value])


def _snapshot_id_from_url(url, kind):
    if not isinstance(url, str):
        return None
    match = re.search(r"/(?:us/)?"+re.escape(kind)+r"/(\d+)(?:[/?#]|$)", url)
    return match.group(1) if match else None


def _snapshot_datetime(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if value:
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            pass
    return datetime.now(timezone.utc)


def _snapshot_media_url(value):
    if not isinstance(value, str) or not value.strip():
        return None, None
    value = value.strip()
    if value.startswith(("https://", "http://")):
        return value, None
    if value.startswith("/"):
        return "https://lyonbegin.github.io" + value, value
    return None, None


async def _snapshot_insert_media(conn, entity_type, entity_id, values):
    inserted = 0
    seen = set()
    for value in values or []:
        url, storage_path = _snapshot_media_url(value)
        if not url or url in seen:
            continue
        seen.add(url)
        await conn.execute(
            """INSERT INTO unni_clone.media_assets
               (entity_type,original_entity_id,source_url,license_status,storage_path)
               VALUES($1,$2,$3,'unverified',$4)
               ON CONFLICT(entity_type,original_entity_id,source_url) DO NOTHING""",
            entity_type, str(entity_id), url, storage_path,
        )
        inserted += 1
    return inserted


async def _snapshot_provenance(conn, entity_type, entity_id, observed_at):
    canonical_url = "https://unni.app/us/" + entity_type + "/" + str(entity_id)
    await conn.execute(
        """INSERT INTO unni_clone.source_provenance
           (source_key,entity_type,original_entity_id,canonical_url,
            reviewed_permission,observed_at,notes)
           VALUES($1,$2,$3,$4,'not_reviewed',$5,$6)
           ON CONFLICT(source_key) DO NOTHING""",
        "saved-pages:" + entity_type + ":" + str(entity_id),
        entity_type, str(entity_id), canonical_url, observed_at,
        "Imported from the existing GitHub Pages catalog snapshot; public factual metadata only",
    )


async def _snapshot_upsert_hospital(conn, hospital_id, name, observed_at,
                                    address=None, city=None, rating=None,
                                    review_count=None, attributes=None):
    if not hospital_id or not name:
        return
    source_url = "https://unni.app/us/hospitals/" + str(hospital_id)
    attrs = dict(attributes or {})
    attrs["saved_snapshot_observed_at"] = observed_at.isoformat()
    await conn.execute(
        """INSERT INTO unni_clone.hospitals
           (original_hospital_id,name,source_url,city,address,public_rating,
            public_review_count,attributes,fetched_at,rights_status)
           VALUES($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,'metadata_only')
           ON CONFLICT(original_hospital_id) DO UPDATE SET
             name=CASE WHEN trim(unni_clone.hospitals.name)=''
                       THEN EXCLUDED.name ELSE unni_clone.hospitals.name END,
             city=COALESCE(unni_clone.hospitals.city,EXCLUDED.city),
             address=COALESCE(unni_clone.hospitals.address,EXCLUDED.address),
             public_rating=COALESCE(unni_clone.hospitals.public_rating,EXCLUDED.public_rating),
             public_review_count=COALESCE(unni_clone.hospitals.public_review_count,EXCLUDED.public_review_count),
             attributes=unni_clone.hospitals.attributes || EXCLUDED.attributes,
             fetched_at=COALESCE(unni_clone.hospitals.fetched_at,EXCLUDED.fetched_at)""",
        str(hospital_id), str(name).strip(), source_url, city, address,
        snapshot_decimal(rating), snapshot_count(review_count),
        json.dumps(attrs, ensure_ascii=False), observed_at,
    )


async def _snapshot_upsert_event(conn, event_id, title, observed_at,
                                 hospital_id=None, rating=None,
                                 review_count=None, min_price=None,
                                 attributes=None):
    if not event_id or not title:
        return
    source_url = "https://unni.app/us/events/" + str(event_id)
    attrs = dict(attributes or {})
    attrs["saved_snapshot_observed_at"] = observed_at.isoformat()
    await conn.execute(
        """INSERT INTO unni_clone.events
           (original_event_id,original_hospital_id,public_title,source_url,
            public_rating,public_review_count,min_price,currency,
            public_attributes,fetched_at,rights_status)
           VALUES($1,$2,$3,$4,$5,$6,$7,'USD',$8::jsonb,$9,'metadata_only')
           ON CONFLICT(original_event_id) DO UPDATE SET
             original_hospital_id=COALESCE(unni_clone.events.original_hospital_id,EXCLUDED.original_hospital_id),
             public_title=CASE
               WHEN unni_clone.events.public_title ~* '^Event [0-9]+$'
               THEN EXCLUDED.public_title ELSE unni_clone.events.public_title END,
             public_rating=COALESCE(unni_clone.events.public_rating,EXCLUDED.public_rating),
             public_review_count=COALESCE(unni_clone.events.public_review_count,EXCLUDED.public_review_count),
             min_price=COALESCE(unni_clone.events.min_price,EXCLUDED.min_price),
             public_attributes=unni_clone.events.public_attributes || EXCLUDED.public_attributes,
             fetched_at=COALESCE(unni_clone.events.fetched_at,EXCLUDED.fetched_at)""",
        str(event_id), str(hospital_id) if hospital_id else None,
        str(title).strip(), source_url, snapshot_decimal(rating),
        snapshot_count(review_count), snapshot_decimal(min_price),
        json.dumps(attrs, ensure_ascii=False), observed_at,
    )


async def _snapshot_upsert_option(conn, event_id, option, observed_at):
    index = snapshot_count(option.get("index")) or 1
    source_key = str(event_id) + ":" + str(index)
    prices = option.get("prices") if isinstance(option.get("prices"), dict) else {}
    sale = snapshot_decimal(prices.get("salePrice"))
    original = snapshot_decimal(prices.get("originalPrice"))
    local = snapshot_decimal(prices.get("localPrice"))
    discount = snapshot_decimal(prices.get("discountPercent"))
    name = str(option.get("title") or ("Option " + str(index))).strip()
    attrs = {
        "source": "saved_pages_snapshot",
        "attributes": option.get("attributes") if isinstance(option.get("attributes"), dict) else {},
        "usdOriginalPrice": original,
        "localKRW": local,
        "discountPercent": discount,
        "localCurrency": prices.get("localCurrency"),
        "vatIncluded": prices.get("vatIncluded"),
    }
    await conn.execute(
        """INSERT INTO unni_clone.event_options
           (source_option_key,original_event_id,original_option_id,display_order,
            public_name,local_price,currency,public_attributes,fetched_at,rights_status)
           VALUES($1,$2,$3,$4,$5,$6,$7,$8::jsonb,$9,'metadata_only')
           ON CONFLICT(source_option_key) DO UPDATE SET
             original_option_id=COALESCE(unni_clone.event_options.original_option_id,EXCLUDED.original_option_id),
             public_name=CASE
               WHEN unni_clone.event_options.public_name ~* '^Option [0-9]+$'
               THEN EXCLUDED.public_name ELSE unni_clone.event_options.public_name END,
             local_price=COALESCE(unni_clone.event_options.local_price,EXCLUDED.local_price),
             currency=COALESCE(unni_clone.event_options.currency,EXCLUDED.currency),
             public_attributes=unni_clone.event_options.public_attributes || EXCLUDED.public_attributes,
             fetched_at=COALESCE(unni_clone.event_options.fetched_at,EXCLUDED.fetched_at)""",
        source_key, str(event_id),
        str(option.get("sourceOptionId")) if option.get("sourceOptionId") else None,
        index, name, sale, str(prices.get("currency") or "USD"),
        json.dumps(attrs, ensure_ascii=False), observed_at,
    )
    return source_key, sale


async def _snapshot_upsert_doctor(conn, doctor, fallback_hospital_id, observed_at):
    doctor_id = _snapshot_id_from_url(doctor.get("@id"), "doctors")
    name = str(doctor.get("name") or "").strip()
    if not doctor_id or not name:
        return None
    works_for = doctor.get("worksFor") if isinstance(doctor.get("worksFor"), dict) else {}
    hospital_id = _snapshot_id_from_url(works_for.get("@id"), "hospitals") or fallback_hospital_id
    if hospital_id:
        exists = await conn.fetchval(
            "SELECT 1 FROM unni_clone.hospitals WHERE original_hospital_id=$1",
            str(hospital_id),
        )
        if not exists:
            await _snapshot_upsert_hospital(
                conn, hospital_id, str(works_for.get("name") or ("Hospital " + str(hospital_id))),
                observed_at,
            )
    aggregate = doctor.get("aggregateRating") if isinstance(doctor.get("aggregateRating"), dict) else {}
    image = doctor.get("image")
    attrs = {
        "jobTitle": doctor.get("jobTitle"),
        "medicalSpecialty": doctor.get("medicalSpecialty"),
        "rating": snapshot_decimal(aggregate.get("ratingValue")),
        "reviewCount": snapshot_count(aggregate.get("ratingCount")),
        "image": image,
        "saved_snapshot_observed_at": observed_at.isoformat(),
    }
    source_url = "https://unni.app/us/doctors/" + doctor_id
    await conn.execute(
        """INSERT INTO unni_clone.doctors
           (original_doctor_id,original_hospital_id,display_name,source_url,
            public_attributes,fetched_at,rights_status)
           VALUES($1,$2,$3,$4,$5::jsonb,$6,'metadata_only')
           ON CONFLICT(original_doctor_id) DO UPDATE SET
             original_hospital_id=COALESCE(unni_clone.doctors.original_hospital_id,EXCLUDED.original_hospital_id),
             display_name=CASE
               WHEN unni_clone.doctors.display_name ~* '^(Doctor|Unknown)( [0-9]+)?$'
               THEN EXCLUDED.display_name ELSE unni_clone.doctors.display_name END,
             public_attributes=unni_clone.doctors.public_attributes || EXCLUDED.public_attributes,
             fetched_at=COALESCE(unni_clone.doctors.fetched_at,EXCLUDED.fetched_at)""",
        doctor_id, str(hospital_id) if hospital_id else None, name, source_url,
        json.dumps(attrs, ensure_ascii=False), observed_at,
    )
    if image:
        await _snapshot_insert_media(conn, "doctor", doctor_id, [image])
    await _snapshot_provenance(conn, "doctors", doctor_id, observed_at)
    return doctor_id


async def ingest_saved_catalog_snapshot(pool, catalog_path, details_dir):
    """Import the existing GitHub Pages snapshot into the existing UNNI PostgreSQL schema.

    This is an offline import of already-saved catalog.json and details/*.json files.
    It does not make requests to unni.app, launch a browser, or create a new collector.
    """
    catalog_file = Path(catalog_path)
    details_root = Path(details_dir)
    if not catalog_file.is_file():
        raise FileNotFoundError("Saved catalog snapshot not found: " + str(catalog_file))
    if not details_root.is_dir():
        raise FileNotFoundError("Saved details directory not found: " + str(details_root))
    catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
    observed_at = _snapshot_datetime(catalog.get("observedAt"))
    base_items = list((catalog.get("items") or {}).values())
    if not base_items:
        base_items = list(catalog.get("events") or []) + list(catalog.get("hospitals") or [])
    if not base_items:
        raise ValueError("Saved catalog contains no item records")

    detail_rows = []
    missing_details = []
    for route, relative_path in (catalog.get("details") or {}).items():
        kind = str(route).strip("/").split("/", 1)[0]
        if kind not in ("events", "hospitals"):
            continue
        relative = Path(str(relative_path))
        if relative.is_absolute() or ".." in relative.parts:
            missing_details.append(str(relative_path))
            continue
        path = details_root.parent / relative
        if not path.is_file():
            missing_details.append(str(relative_path))
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            missing_details.append(str(relative_path))
            continue
        detail_rows.append((kind, str(route).strip("/").split("/")[-1], payload, str(relative_path)))

    if not detail_rows:
        raise ValueError("No saved event/hospital detail JSON files were readable")

    async with pool.acquire() as conn:
        count_tables = (
            "categories", "hospitals", "doctors", "events", "event_categories",
            "event_options", "option_price_history", "media_assets", "source_provenance",
        )
        before = {}
        for table in count_tables:
            before[table] = await conn.fetchval("SELECT COUNT(*) FROM unni_clone." + table)

        imported_events = set()
        imported_hospitals = set()
        imported_doctors = set()
        imported_options = set()
        imported_price_rows = 0
        imported_category_links = 0
        imported_media = 0
        placeholder_options = 0
        remapped_price_history_rows = 0
        detail_event_count = 0
        detail_hospital_count = 0

        async with conn.transaction():
            # First import the saved listing cards. This preserves all IDs and titles
            # even when a detail JSON file was not part of the previous snapshot.
            for item in base_items:
                if not isinstance(item, dict):
                    continue
                kind = str(item.get("type") or "")
                identifier = str(item.get("id") or "")
                title = str(item.get("title") or "").strip()
                if not identifier.isdigit() or not title:
                    continue
                if kind == "event":
                    await _snapshot_upsert_event(
                        conn, identifier, title, observed_at,
                        rating=item.get("rating"), review_count=item.get("reviewCount"),
                        min_price=item.get("price"),
                        attributes={
                            "saved_snapshot_path": item.get("path"),
                            "saved_snapshot_image": item.get("image"),
                            "source_record": "catalog_item",
                        },
                    )
                    imported_events.add(identifier)
                    imported_media += await _snapshot_insert_media(
                        conn, "event", identifier, [item.get("image")],
                    )
                elif kind == "hospital":
                    await _snapshot_upsert_hospital(
                        conn, identifier, title, observed_at,
                        rating=item.get("rating"), review_count=item.get("reviewCount"),
                        attributes={
                            "saved_snapshot_path": item.get("path"),
                            "saved_snapshot_image": item.get("image"),
                            "source_record": "catalog_item",
                        },
                    )
                    imported_hospitals.add(identifier)
                    imported_media += await _snapshot_insert_media(
                        conn, "hospital", identifier, [item.get("image")],
                    )

            # Then import the 1:1 saved detail JSON files. They contain exact option
            # IDs/prices and schema.org Physician records that were missed by the old
            # HTML-only collection loop.
            for kind, identifier, payload, relative_path in detail_rows:
                entity_id = str(payload.get("id") or identifier)
                if not entity_id.isdigit():
                    continue
                jsonld = []
                seen_jsonld = set()
                for text_value in _snapshot_walk_strings(payload):
                    for obj in snapshot_jsonld_objects(text_value):
                        identity = (str(obj.get("@type")), str(obj.get("@id") or obj.get("name") or ""))
                        if identity not in seen_jsonld:
                            seen_jsonld.add(identity)
                            jsonld.append(obj)

                if kind == "events":
                    detail_event_count += 1
                    clinic_rows = payload.get("hospitals") if isinstance(payload.get("hospitals"), list) else []
                    clinic = clinic_rows[0] if clinic_rows and isinstance(clinic_rows[0], dict) else {}
                    hospital_id = str(clinic.get("id") or "")
                    clinic_name = str(clinic.get("title") or "").strip()
                    if hospital_id.isdigit():
                        hospital_exists = await conn.fetchval(
                            "SELECT 1 FROM unni_clone.hospitals WHERE original_hospital_id=$1",
                            hospital_id,
                        )
                        if clinic_name:
                            await _snapshot_upsert_hospital(
                                conn, hospital_id, clinic_name, observed_at,
                                address=(str(payload.get("clinicAddress") or "").strip() or None),
                                attributes={"source_record": "saved_event_detail_reference"},
                            )
                            imported_hospitals.add(hospital_id)
                        elif not hospital_exists:
                            hospital_id = ""
                    if not hospital_id.isdigit():
                        hospital_id = None

                    option_rows = payload.get("options") if isinstance(payload.get("options"), list) else []
                    event_title = str(payload.get("pageTitle") or "").strip()
                    event_attrs = {
                        "saved_snapshot_detail_path": relative_path,
                        "option_count": len(option_rows),
                        "source_record": "saved_event_detail",
                    }
                    # Ensure the parent event exists before inserting FK-linked options,
                    # including detail records that are absent from the listing-card map.
                    await _snapshot_upsert_event(
                        conn, entity_id, event_title, observed_at,
                        hospital_id=hospital_id, rating=payload.get("rating"),
                        review_count=payload.get("reviewCount"), attributes=event_attrs,
                    )
                    imported_events.add(entity_id)

                    sale_prices = []
                    for option in option_rows:
                        if not isinstance(option, dict):
                            continue
                        key, sale = await _snapshot_upsert_option(conn, entity_id, option, observed_at)
                        imported_options.add(key)
                        if sale is not None:
                            sale_prices.append(sale)

                    if sale_prices:
                        await _snapshot_upsert_event(
                            conn, entity_id, event_title, observed_at,
                            hospital_id=hospital_id, rating=payload.get("rating"),
                            review_count=payload.get("reviewCount"),
                            min_price=min(sale_prices), attributes=event_attrs,
                        )
                    detail_obj = payload.get("detail") if isinstance(payload.get("detail"), dict) else {}
                    media_obj = detail_obj.get("media") if isinstance(detail_obj.get("media"), dict) else {}
                    hero_obj = media_obj.get("hero") if isinstance(media_obj.get("hero"), dict) else {}
                    imported_media += await _snapshot_insert_media(
                        conn, "event", entity_id,
                        list(payload.get("images") or []) + [hero_obj.get("url")],
                    )
                    await _snapshot_provenance(conn, "events", entity_id, observed_at)

                elif kind == "hospitals":
                    detail_hospital_count += 1
                    clinic = next((obj for obj in jsonld if "MedicalClinic" in _snapshot_types(obj)), {})
                    address_obj = clinic.get("address") if isinstance(clinic.get("address"), dict) else {}
                    geo = clinic.get("geo") if isinstance(clinic.get("geo"), dict) else {}
                    aggregate = clinic.get("aggregateRating") if isinstance(clinic.get("aggregateRating"), dict) else {}
                    hospital_id = entity_id
                    hospital_name = str(payload.get("pageTitle") or clinic.get("name") or "").strip()
                    if hospital_id.isdigit() and hospital_name:
                        attrs = {
                            "medicalSpecialty": clinic.get("medicalSpecialty"),
                            "geo": {
                                "latitude": snapshot_decimal(geo.get("latitude")),
                                "longitude": snapshot_decimal(geo.get("longitude")),
                            } if geo else None,
                            "priceRange": clinic.get("priceRange"),
                            "saved_snapshot_detail_path": relative_path,
                            "source_record": "saved_hospital_detail",
                        }
                        await _snapshot_upsert_hospital(
                            conn, hospital_id, hospital_name, observed_at,
                            address=address_obj.get("streetAddress") or payload.get("clinicAddress") or None,
                            city=address_obj.get("addressLocality"),
                            rating=aggregate.get("ratingValue") or payload.get("rating"),
                            review_count=aggregate.get("reviewCount") or payload.get("reviewCount"),
                            attributes=attrs,
                        )
                        imported_hospitals.add(hospital_id)
                        await _snapshot_provenance(conn, "hospitals", hospital_id, observed_at)
                        media_urls = list(payload.get("images") or [])
                        detail_media = (payload.get("detail") or {}).get("media") or {}
                        hero = detail_media.get("hero") if isinstance(detail_media, dict) else {}
                        if isinstance(hero, dict):
                            media_urls.append(hero.get("url"))
                        imported_media += await _snapshot_insert_media(
                            conn, "hospital", hospital_id, media_urls,
                        )

                    for obj in jsonld:
                        if "Physician" not in _snapshot_types(obj):
                            continue
                        doctor_id = await _snapshot_upsert_doctor(conn, obj, hospital_id, observed_at)
                        if doctor_id:
                            imported_doctors.add(doctor_id)

            # The saved snapshot includes 160 event price-history groups. Detail files
            # provide the exact option names/IDs; history rows preserve their original
            # timestamps and numeric amounts.
            # Recover UUIDs omitted from some saved detail-option records when
            # the saved price-history row has the same event and display order.
            recovered_option_uuids = 0
            merged_placeholder_options = 0
            for event_id, rows in (catalog.get("priceHistory") or {}).items():
                event_id = str(event_id)
                if not event_id.isdigit():
                    continue
                for row in rows if isinstance(rows, list) else []:
                    if not isinstance(row, dict):
                        continue
                    original_option_id = str(row.get("original_option_id") or "")
                    order = snapshot_count(row.get("display_order")) or 1
                    if not original_option_id:
                        continue
                    detail_option = await conn.fetchrow(
                        """SELECT source_option_key,original_option_id
                           FROM unni_clone.event_options
                           WHERE original_event_id=$1 AND display_order=$2
                             AND public_attributes->>'source'='saved_pages_snapshot'
                           LIMIT 1""",
                        event_id, order,
                    )
                    if detail_option and not detail_option["original_option_id"]:
                        await conn.execute(
                            """UPDATE unni_clone.event_options
                               SET original_option_id=$1,
                                   public_attributes=public_attributes ||
                                     '{"option_uuid_recovered_from_price_history":true}'::jsonb
                               WHERE source_option_key=$2 AND original_option_id IS NULL""",
                            original_option_id, detail_option["source_option_key"],
                        )
                        recovered_option_uuids += 1

            # Merge earlier synthetic price-history rows into the exact detail
            # option once its original UUID has been recovered.
            placeholders = await conn.fetch(
                """SELECT source_option_key,original_event_id,original_option_id
                   FROM unni_clone.event_options
                   WHERE public_attributes->>'source'='saved_price_history_only'
                     AND original_option_id IS NOT NULL"""
            )
            for placeholder in placeholders:
                real_option = await conn.fetchrow(
                    """SELECT source_option_key FROM unni_clone.event_options
                       WHERE original_event_id=$1 AND original_option_id=$2
                         AND public_attributes->>'source'='saved_pages_snapshot'
                       ORDER BY display_order LIMIT 1""",
                    placeholder["original_event_id"], placeholder["original_option_id"],
                )
                if not real_option:
                    continue
                target_key = str(real_option["source_option_key"])
                old_key = str(placeholder["source_option_key"])
                old_history = await conn.fetch(
                    """SELECT observed_at,usd_sale_price,usd_original_price,
                              local_krw,discount_percent
                       FROM unni_clone.option_price_history
                       WHERE source_option_key=$1""",
                    old_key,
                )
                for history in old_history:
                    await conn.execute(
                        """INSERT INTO unni_clone.option_price_history
                           (source_option_key,observed_at,usd_sale_price,usd_original_price,
                            local_krw,discount_percent)
                           VALUES($1,$2,$3,$4,$5,$6)
                           ON CONFLICT DO NOTHING""",
                        target_key, history["observed_at"], history["usd_sale_price"],
                        history["usd_original_price"], history["local_krw"],
                        history["discount_percent"],
                    )
                await conn.execute(
                    "DELETE FROM unni_clone.option_price_history WHERE source_option_key=$1",
                    old_key,
                )
                await conn.execute(
                    """DELETE FROM unni_clone.event_options
                       WHERE source_option_key=$1
                         AND public_attributes->>'source'='saved_price_history_only'""",
                    old_key,
                )
                merged_placeholder_options += 1

            for event_id, rows in (catalog.get("priceHistory") or {}).items():
                event_id = str(event_id)
                if not event_id.isdigit() or event_id not in imported_events:
                    continue
                for row in rows if isinstance(rows, list) else []:
                    if not isinstance(row, dict):
                        continue
                    source_key = str(row.get("source_option_key") or "")
                    order = snapshot_count(row.get("display_order")) or 1
                    if not source_key:
                        source_key = event_id + ":" + str(order)
                    original_option_id = str(row.get("original_option_id") or "")
                    observed = _snapshot_datetime(row.get("observed_at") or observed_at)
                    sale = snapshot_decimal(row.get("usd_sale_price"))
                    original = snapshot_decimal(row.get("usd_original_price"))
                    local_krw = snapshot_decimal(row.get("local_krw"))
                    discount = snapshot_decimal(row.get("discount_percent"))

                    # The historical source key can be offset from the current
                    # detail-option index. Match by the original UUID first.
                    matched = None
                    if original_option_id:
                        matched = await conn.fetchrow(
                            """SELECT source_option_key FROM unni_clone.event_options
                               WHERE original_event_id=$1 AND original_option_id=$2
                                 AND COALESCE(public_attributes->>'source','') <> 'saved_price_history_only'
                               ORDER BY display_order LIMIT 1""",
                            event_id, original_option_id,
                        )
                    source_option = await conn.fetchrow(
                        """SELECT original_option_id,public_attributes
                           FROM unni_clone.event_options
                           WHERE source_option_key=$1 AND original_event_id=$2""",
                        source_key, event_id,
                    )

                    if matched:
                        target_key = str(matched["source_option_key"])
                    elif source_option and (
                        str(source_option["original_option_id"] or "") == original_option_id
                        or (not original_option_id and not source_option["original_option_id"])
                    ):
                        target_key = source_key
                    elif source_option and str(source_option["original_option_id"] or "") != original_option_id:
                        # Do not attach a historical price to a different real
                        # option merely because its synthetic key collides.
                        suffix = original_option_id or ("unknown:" + str(order))
                        target_key = event_id + ":history:" + suffix
                    else:
                        target_key = source_key

                    target_exists = await conn.fetchval(
                        "SELECT 1 FROM unni_clone.event_options WHERE source_option_key=$1",
                        target_key,
                    )
                    if not target_exists:
                        await conn.execute(
                            """INSERT INTO unni_clone.event_options
                               (source_option_key,original_event_id,original_option_id,
                                display_order,public_name,local_price,currency,
                                public_attributes,fetched_at,rights_status)
                               VALUES($1,$2,$3,$4,$5,$6,'USD',$7::jsonb,$8,'metadata_only')
                               ON CONFLICT(source_option_key) DO NOTHING""",
                            target_key, event_id, original_option_id or None,
                            order, "Option " + str(order), sale,
                            json.dumps({
                                "source": "saved_price_history_only",
                                "name_unavailable": True,
                                "original_option_id": original_option_id or None,
                                "snapshot_source_option_key": source_key,
                            }),
                            observed,
                        )
                        placeholder_options += 1

                    # Fill option-level price fields from the saved observation
                    # when the detail snapshot did not include those amounts.
                    await conn.execute(
                        """UPDATE unni_clone.event_options
                           SET local_price=COALESCE(local_price,$2),
                               currency=COALESCE(currency,'USD'),
                               public_attributes=public_attributes || $3::jsonb
                           WHERE source_option_key=$1""",
                        target_key, sale,
                        json.dumps({
                            "usdOriginalPrice": original,
                            "localKRW": local_krw,
                            "discountPercent": discount,
                            "priceHistoryObservedAt": observed.isoformat(),
                            "snapshotSourceOptionKey": source_key,
                        }),
                    )

                    # Capture the exact old row before inserting the remapped row.
                    # Delete by its primary key so a later option that reuses this
                    # synthetic key cannot have its newly inserted history removed.
                    old_history_id = None
                    if source_key != target_key:
                        old_history_id = await conn.fetchval(
                            """SELECT id FROM unni_clone.option_price_history
                               WHERE source_option_key=$1 AND observed_at=$2
                                 AND usd_sale_price IS NOT DISTINCT FROM $3
                                 AND usd_original_price IS NOT DISTINCT FROM $4
                                 AND local_krw IS NOT DISTINCT FROM $5
                                 AND discount_percent IS NOT DISTINCT FROM $6
                               ORDER BY id LIMIT 1""",
                            source_key, observed,
                            Decimal(str(sale)) if sale is not None else None,
                            Decimal(str(original)) if original is not None else None,
                            Decimal(str(local_krw)) if local_krw is not None else None,
                            Decimal(str(discount)) if discount is not None else None,
                        )
                    await conn.execute(
                        """INSERT INTO unni_clone.option_price_history
                           (source_option_key,observed_at,usd_sale_price,usd_original_price,
                            local_krw,discount_percent)
                           VALUES($1,$2,$3,$4,$5,$6)
                           ON CONFLICT DO NOTHING""",
                        target_key, observed, sale, original, local_krw, discount,
                    )
                    if old_history_id is not None:
                        await conn.execute(
                            "DELETE FROM unni_clone.option_price_history WHERE id=$1",
                            old_history_id,
                        )
                        remapped_price_history_rows += 1
                    imported_price_rows += 1

            # Remove only synthetic price-history option shells that became
            # empty after their observations were matched to exact detail UUIDs.
            await conn.execute(
                """DELETE FROM unni_clone.event_options e
                   WHERE e.public_attributes->>'source'='saved_price_history_only'
                     AND NOT EXISTS (
                       SELECT 1 FROM unni_clone.option_price_history p
                       WHERE p.source_option_key=e.source_option_key
                     )"""
            )
            # Rebuild category relations from the existing saved category-to-event map.
            for category_id, paths in (catalog.get("categories") or {}).items():
                try:
                    cid = int(category_id)
                except (TypeError, ValueError):
                    continue
                for path in paths if isinstance(paths, list) else []:
                    event_id = _snapshot_id_from_url(str(path), "events")
                    if not event_id or event_id not in imported_events:
                        continue
                    await conn.execute(
                        """INSERT INTO unni_clone.event_categories(original_event_id,category_id)
                           VALUES($1,$2) ON CONFLICT DO NOTHING""",
                        event_id, cid,
                    )
                    imported_category_links += 1

        after = {}
        for table in count_tables:
            after[table] = await conn.fetchval("SELECT COUNT(*) FROM unni_clone." + table)

    return {
        "source": {
            "catalog_path": str(catalog_file),
            "observed_at": observed_at.isoformat(),
            "base_items": len(base_items),
            "base_event_items": sum(1 for x in base_items if isinstance(x, dict) and x.get("type") == "event"),
            "base_hospital_items": sum(1 for x in base_items if isinstance(x, dict) and x.get("type") == "hospital"),
            "detail_files_loaded": len(detail_rows),
            "detail_event_files": detail_event_count,
            "detail_hospital_files": detail_hospital_count,
            "price_history_groups": len(catalog.get("priceHistory") or {}),
            "price_history_rows_seen": imported_price_rows,
            "missing_detail_files": missing_details,
        },
        "processed": {
            "events": len(imported_events),
            "hospitals": len(imported_hospitals),
            "doctors": len(imported_doctors),
            "event_options": len(imported_options),
            "placeholder_options": placeholder_options,
            "remapped_price_history_rows": remapped_price_history_rows,
            "recovered_option_uuids": recovered_option_uuids,
            "merged_placeholder_options": merged_placeholder_options,
            "event_category_links_seen": imported_category_links,
            "media_assets_seen": imported_media,
        },
        "before": before,
        "after": after,
        "delta": {key: after[key] - before[key] for key in count_tables},
        "external_requests": 0,
        "browser_automation": False,
        "source_of_truth": "existing GitHub Pages catalog.json and details/*.json",
    }
