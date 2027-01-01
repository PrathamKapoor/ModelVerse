"""Bounded bibliographic discovery through the public Crossref API."""
from datetime import datetime, timezone
import json
import re
from urllib.parse import quote

import httpx


ENDPOINT = "https://api.crossref.org/v1/works"
DOI = re.compile(r"10\.\d{4,9}/[^\s<>]{1,200}", re.I)


class RetrievalError(Exception):
    pass


async def crossref(query):
    params = {"query.bibliographic": query, "rows": 5,
              "select": "DOI,title,publisher,published,type"}
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False, follow_redirects=False) as client:
            async with client.stream("GET", ENDPOINT, params=params,
                                     headers={"User-Agent": "ModelVerse/1.0.0rc1 (scholarly discovery)"}) as response:
                if response.status_code != 200:
                    raise RetrievalError(f"Crossref returned HTTP {response.status_code}.")
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    content.extend(chunk)
                    if len(content) > 300_000:
                        raise RetrievalError("Crossref response exceeds the discovery limit.")
        items = json.loads(content)["message"]["items"]
    except httpx.RequestError:
        raise RetrievalError("Crossref is not reachable.") from None
    except (ValueError, TypeError, KeyError):
        raise RetrievalError("Crossref returned invalid metadata.") from None
    retrieved_at = datetime.now(timezone.utc).isoformat()
    found = {}
    for item in items:
        doi = item.get("DOI", "")
        title = next(iter(item.get("title", [])), "")
        if not DOI.fullmatch(doi) or not title.strip():
            continue
        identifier = "https://doi.org/" + quote(doi.lower(), safe="/")
        date_parts = item.get("published", {}).get("date-parts", [[]])[0]
        found.setdefault(identifier, {
            "title": title[:180], "text": "", "kind": "other", "access": "metadata",
            "identifier": identifier, "publisher": item.get("publisher", "")[:180],
            "publication_year": str(date_parts[0]) if date_parts else "",
            "retrieval_query": query, "retrieved_at": retrieved_at,
        })
    return {"query": query, "retrieved_at": retrieved_at, "provider": "Crossref",
            "coverage": "Bibliographic metadata only", "sources": list(found.values())}
