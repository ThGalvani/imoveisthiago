import os, json, re, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from supabase import create_client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
client = create_client(SUPABASE_URL, SUPABASE_KEY)

def clean_url(url):
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme, p.netloc, p.path.rstrip("/"), "", ""))

def money(text):
    if not text: return None
    m = re.search(r'(?:R\$\s*)?([\d.]+(?:,\d{1,2})?)', text, re.I)
    if not m: return None
    return float(m.group(1).replace(".", "").replace(",", "."))

def number(pattern, text):
    m = re.search(pattern, text or "", re.I)
    return int(m.group(1)) if m else None

def parse_feed(feed):
    req = urllib.request.Request(feed["url"], headers={"User-Agent":"RadarAluguelSC/0.1 (+personal property search)"})
    with urllib.request.urlopen(req, timeout=25) as r: raw = r.read()
    root = ET.fromstring(raw)
    items = root.findall(".//item")
    if not items:
        ns = {"a":"http://www.w3.org/2005/Atom"}
        items = root.findall(".//a:entry", ns)
    results=[]
    for item in items:
        def get(tag):
            el=item.find(tag)
            if el is None: return ""
            return (el.text or "").strip()
        title=get("title")
        link=get("link")
        if not link:
            link_el=item.find("{http://www.w3.org/2005/Atom}link")
            link=link_el.attrib.get("href","") if link_el is not None else ""
        desc=get("description") or get("summary")
        blob=html.unescape(re.sub("<[^>]+>"," ",desc+" "+title))
        url=clean_url(link)
        if not url: continue
        city=feed.get("city_hint","")
        if "palhoça" in blob.lower() or "palhoca" in blob.lower(): city="Palhoça"
        elif "são josé" in blob.lower() or "sao jose" in blob.lower(): city="São José"
        rent_match = re.search(r'(?:aluguel|locação|locacao).*?(R\$\s*[\d.]+,?\d*)',blob,re.I)
        condo_match = re.search(r'condom[ií]nio.*?(R\$\s*[\d.]+,?\d*)',blob,re.I)
        rent=money(rent_match.group(1)) if rent_match else None
        condo=money(condo_match.group(1)) if condo_match else None
        bedrooms=number(r'(\d+)\s quartos?',blob)
        parking=number(r'(\d+)\s vagas?',blob)
        furnished=bool(re.search(r'mobiliad[oa]',blob,re.I))
        results.append(dict(source=feed["name"],title=title or "Imóvel anunciado",url=url,city=city,
            rent=rent,condo=condo,bedrooms=bedrooms,parking=parking,furnished=furnished,
            description=blob[:3000],last_seen_at=datetime.now(timezone.utc).isoformat()))
    return results

def main():
    with open("feeds.json",encoding="utf-8") as f: config=json.load(f)
    inserted=0
    for feed in config.get("feeds",[]):
        if not feed.get("enabled"): continue
        try:
            for item in parse_feed(feed):
                if item.get("city") not in ("São José","Palhoça"): continue
                if item.get("rent") is not None and item.get("condo") is not None and item["rent"]+item["condo"]>4000: continue
                if item.get("bedrooms") is not None and item["bedrooms"]<2: continue
                if item.get("parking") is not None and item["parking"]<1: continue
                old=client.table("listings").select("id,rent,condo").eq("source",item["source"]).eq("url",item["url"]).limit(1).execute()
                if old.data:
                    prev=old.data[0]
                    if prev.get("rent")!=item.get("rent") or prev.get("condo")!=item.get("condo"):
                        client.table("price_history").insert({"listing_id":prev["id"],"rent":prev.get("rent"),"condo":prev.get("condo")}).execute()
                    client.table("listings").update(item).eq("id",prev["id"]).execute()
                else:
                    client.table("listings").insert(item).execute(); inserted+=1
        except Exception as e:
            print(f'Feed {feed.get("name")} falhou: {e}')
    print(f"Novos anúncios inseridos: {inserted}")

if __name__=="__main__": main()
