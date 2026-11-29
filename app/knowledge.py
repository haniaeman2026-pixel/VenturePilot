import os
import re
from app.config import settings

def retrieve_context(query: str, limit: int = 6) -> str:
    """Lightweight local retrieval over bundled and founder-uploaded text sources."""
    folder = settings.knowledge_dir
    if not os.path.isdir(folder):
        return "No local knowledge documents were found. Label business recommendations as assumptions."
    terms = set(re.findall(r"[a-zA-Z0-9]{3,}", query.lower()))
    ranked = []
    for name in os.listdir(folder):
        if not name.lower().endswith((".md", ".txt")):
            continue
        path = os.path.join(folder, name)
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                content = handle.read()
        except OSError:
            continue
        chunks = [chunk.strip() for chunk in re.split(r"\n\s*\n", content) if chunk.strip()]
        for chunk in chunks:
            score = sum(1 for term in terms if term in chunk.lower())
            if score:
                ranked.append((score, name, chunk[:1800]))
    ranked.sort(key=lambda item: item[0], reverse=True)
    if not ranked:
        return "No directly matching local reference was retrieved. Treat recommendations as hypotheses to validate."
    return "\n\n".join(f"[Local source: {name}]\n{chunk}" for _, name, chunk in ranked[:limit])
