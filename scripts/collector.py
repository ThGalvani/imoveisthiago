import os
import json
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

from supabase import create_client

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Secrets ausentes: configure SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY no GitHub Actions.")

client = create_client(SUPABASE_URL, SUPABASE_KEY)


def clean_url(url):
    parsed = urlsplit((url or "").strip())
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def money(text):
    if not text:
        return None
    match = re.search(r"(?:R\$\s*)?([\d.]+(?:,\d{1,2})?)", text, re.I)
    if not match:
        return None
    return float(match.group(1).replace(".", "").replace(",", "."))


def number(pattern, text):
    match = re.search(pattern, text or "", re.I)
    return int(match.group(1)) if match else None


def parse_feed(feed):
    request = urllib.request.Request(
        feed["url"],
        headers={"User-Agent": "RadarAluguelSC/0.2 (personal rental search)"}
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read()

    root = ET.fromstring(raw)
    items = root.findall(".//item")
    if not items:
        ns = {"a": "http://www.w3.org/2005/Atom"}
        items = root.findall(".//a:entry", ns)

    results = []
    for item in items:
        def get(tag):
            element = item.find(tag)
            return (element.text or "").strip() if element is not None else ""

        title = get("title")
        link = get("link")
        if not link:
            link_element = item.find("{http://www.w3.org/2005/Atom}link")
            link = link_element.attrib.get("href", "") if link_element is not None else ""

        description = get("description") or get("summary")
        blob = html.unescape(re.sub(r"<[^>]+>", " ", description + " " + title))
        url = clean_url(link)
        if not url:
            continue

        # O MVP deve manter apenas anúncios identificados como apartamentos.
        if not re.search(r"\b(apartamento|apto\.?|apart\.)\b", blob, re.I):
            continue

        city = feed.get("city_hint", "")
        if re.search(r"palhoça|palhoca", blob, re.I):
            city = "Palhoça"
        elif re.search(r"são josé|sao jose", blob, re.I):
            city = "São José"

        rent_match = re.search(r"(?:aluguel|locação|locacao).*?(R\$\s*[\d.]+,?\d*)", blob, re.I)
        condo_match = re.search(r"condom[ií]nio.*?(R\$\s*[\d.]+,?\d*)", blob, re.I)
        iptu_match = re.search(r"IPTU.*?(R\$\s*[\d.]+,?\d*)", blob, re.I)

        rent = money(rent_match.group(1)) if rent_match else None
        condo = money(condo_match.group(1)) if condo_match else None
        iptu = money(iptu_match.group(1)) if iptu_match else None
        bedrooms = number(r"(\d+)\s+quartos?", blob)
        parking = number(r"(\d+)\s+vagas?", blob)
        bathrooms = number(r"(\d+)\s+banheiros?", blob)
        area = number(r"(\d+)\s*m²", blob)
        furnished = bool(re.search(r"mobiliad[oa]", blob, re.I))

        results.append({
            "source": feed["name"],
            "title": title or "Imóvel anunciado",
            "url": url,
            "city": city,
            "rent": rent,
            "condo": condo,
            "iptu": iptu,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "parking": parking,
            "area_m2": area,
            "furnished": furnished,
            "description": blob[:3000],
            "last_seen_at": datetime.now(timezone.utc).isoformat()
        })

    return results


def main():
    # Faz uma leitura simples para confirmar credenciais, rede e existência da tabela.
    client.table("listings").select("id").limit(1).execute()
    print("Conexão com Supabase validada.")

    with open("feeds.json", encoding="utf-8") as file:
        config = json.load(file)

    enabled_feeds = [feed for feed in config.get("feeds", []) if feed.get("enabled")]
    print(f"Feeds habilitados: {len(enabled_feeds)}")
    inserted = 0
    updated = 0

    for feed in enabled_feeds:
        try:
            for item in parse_feed(feed):
                if item.get("city") not in ("São José", "Palhoça"):
                    continue
                if item.get("rent") is None or item.get("condo") is None:
                    continue
                if item["rent"] + item["condo"] > 4000:
                    continue
                if item.get("bedrooms") is None or item["bedrooms"] < 2:
                    continue
                if item.get("parking") is None or item["parking"] < 1:
                    continue

                old = (
                    client.table("listings")
                    .select("id,rent,condo")
                    .eq("source", item["source"])
                    .eq("url", item["url"])
                    .limit(1)
                    .execute()
                )

                if old.data:
                    previous = old.data[0]
                    if previous.get("rent") != item.get("rent") or previous.get("condo") != item.get("condo"):
                        client.table("price_history").insert({
                            "listing_id": previous["id"],
                            "rent": previous.get("rent"),
                            "condo": previous.get("condo")
                        }).execute()
                    client.table("listings").update(item).eq("id", previous["id"]).execute()
                    updated += 1
                else:
                    client.table("listings").insert(item).execute()
                    inserted += 1

        except Exception as error:
            print(f'Feed {feed.get("name", "sem nome")} falhou: {error}')

    print(f"Coleta concluída. Novos: {inserted}; atualizados: {updated}.")


if __name__ == "__main__":
    main()
