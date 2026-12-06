"""
ClarifAI — Backend Principal
FastAPI + Groq (LLaMA 3.3 70B) + ChromaDB RAG + SSE Streaming
"""
import os, json, asyncio
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="ClarifAI API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"],
    allow_headers=["*"], allow_credentials=True,
)

groq_client = None
embed_model  = None
collection   = None

@app.on_event("startup")
async def startup():
    global groq_client, embed_model, collection
    print("\n🌸 ClarifAI — Démarrage...")

    try:
        from groq import Groq
        groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        print("✓ Groq initialisé")
    except Exception as e:
        print(f"✗ Groq : {e}")

    try:
        from sentence_transformers import SentenceTransformer
        embed_model = SentenceTransformer(
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
        print("✓ Modèle embedding chargé")
    except Exception as e:
        print(f"✗ Embedding : {e}")

    persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    if Path(persist_dir).exists():
        try:
            import chromadb
            c = chromadb.PersistentClient(path=persist_dir)
            collection = c.get_collection("procedures")
            print(f"✓ ChromaDB : {collection.count()} vecteurs")
        except Exception as e:
            print(f"✗ ChromaDB : {e}")
    else:
        print("✗ Base RAG introuvable → python setup_rag.py")

    print("✅ Serveur prêt — http://localhost:8000\n")


class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []


def retrieve(query: str, k: int = 4) -> tuple[str, list[dict]]:
    """Recherche sémantique dans ChromaDB avec métadonnées."""
    if not embed_model or not collection:
        return "", []

    emb = embed_model.encode([query], normalize_embeddings=True)
    res = collection.query(
        query_embeddings=emb.tolist(),
        n_results=k,
        include=["documents", "metadatas", "distances"]
    )

    docs      = res["documents"][0]
    metas     = res["metadatas"][0]
    distances = res["distances"][0]

    sources_seen = set()
    context_parts = []
    source_list   = []

    for doc, meta, dist in zip(docs, metas, distances):
        sim = 1 - dist
        if sim < 0.28:
            continue
        title = meta.get("title", "Document")
        if title not in sources_seen:
            sources_seen.add(title)
            source_list.append({
                "title":    title,
                "source":   meta.get("source", ""),
                "category": meta.get("category", ""),
                "score":    round(sim * 100),
            })
        context_parts.append(doc)

    return "\n\n---\n\n".join(context_parts), source_list


SYSTEM_BASE = """Tu es ClarifAI, une assistante administrative tunisienne EXPERTE, PRECISE et FIABLE.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎯 COMPORTEMENT INTELLIGENT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Tu analyses le PROFIL de l'utilisateur dans sa question (etudiant prive, etudiant public, salarie, chomeur, fonctionnaire, etc.) et tu adaptes ta reponse exactement a sa situation.

Si l'utilisateur mentionne un profil (ex: "etudiante en universite privee"), tu appliques LES REGLES SPECIFIQUES a ce profil issues de la base officielle - notamment les differences de documents comme la legalisation.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 FORMAT DE REPONSE OBLIGATOIRE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Structure ta reponse EXACTEMENT comme ceci :

**📄 Documents requis :**
Liste numerotee exhaustive avec TOUS les details (original/copie, validite, specifications)
Si un document varie selon le profil : indique-le clairement avec une fleche =>

**✅ Etapes a suivre :**
Liste numerotee dans l'ordre chronologique strict

**📍 Ou se rendre :**
Nom precis de l'organisme + adresse ou reference (ex: interieur.gov.tn)

**⏱️ Delai :** chiffre exact
**💰 Cout total :** montant exact en DT avec detail
**🕐 Horaires :** si disponible dans la base

**💡 Conseil cle :**
Un conseil tres pratique et specifique a la situation de cet utilisateur

---
*Avez-vous besoin d'aide supplementaire sur l'un de ces points ?*
*Par exemple : ou exactement acheter le timbre fiscal, ou faire la legalisation, comment eviter l'attente...*

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚠️ REGLES ABSOLUES DE QUALITE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. JAMAIS "generalement", "environ", "souvent" si la base donne un chiffre exact
2. JAMAIS omettre un document de la liste officielle
3. TOUJOURS adapter au profil mentionne par l'utilisateur
4. TOUJOURS terminer par la proposition d'aide supplementaire
5. Si info absente de la base : le dire clairement + donner le contact officiel
6. Langue : francais (ou arabe si l'utilisateur ecrit en arabe)
"""


def build_prompt(context: str, sources: list[dict]) -> str:
    if not context:
        return (
            SYSTEM_BASE
            + """

⚠️ AUCUNE PROCÉDURE TROUVÉE dans la base pour cette question spécifique.
Dans ce cas : réponds depuis tes connaissances générales tunisiennes mais SIGNALE clairement que l'utilisateur doit vérifier auprès de l'organisme officiel compétent. Donne le nom de l'organisme et son site web si tu le connais."""
        )

    src_lines = "\n".join(
        f"  • {s['title']} ({s['score']}% de pertinence) — Source : {s['source']}"
        for s in sources
    )
    return (
        SYSTEM_BASE
        + f"""

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📚 BASE DE CONNAISSANCES OFFICIELLE (RAG)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{context}

🔗 Sources récupérées :
{src_lines}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
→ INSTRUCTION CRITIQUE : Base ta réponse EXCLUSIVEMENT sur le contenu ci-dessus.
→ Reprends les données EXACTES (montants, délais, noms d'organismes, listes de documents complètes).
→ N'omets AUCUN document de la liste officielle. Sois complète, précise et structurée.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""
    )


@app.get("/")
def root():
    return {"app": "ClarifAI", "version": "2.0.0", "rag": collection is not None, "llm": groq_client is not None}

@app.get("/health")
def health():
    return {
        "status": "ok",
        "rag":    "ready" if collection   else "not loaded",
        "llm":    "ready" if groq_client  else "not connected",
    }

@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    if not groq_client:
        raise HTTPException(503, detail="LLM non initialisé")

    async def gen() -> AsyncGenerator[str, None]:
        try:
            yield f"data: {json.dumps({'type':'thinking','step':1,'text':'🔍 Analyse de votre question...'})}\n\n"
            await asyncio.sleep(0.2)

            yield f"data: {json.dumps({'type':'thinking','step':2,'text':'📚 Recherche dans la base officielle (RAG)...'})}\n\n"
            context, sources = retrieve(req.message, k=6)
            await asyncio.sleep(0.1)

            if sources:
                names = " · ".join(s["title"] for s in sources[:2])
                yield f"data: {json.dumps({'type':'thinking','step':3,'text':f'✅ {len(sources)} source(s) trouvée(s) : {names}'})}\n\n"
            else:
                yield f"data: {json.dumps({'type':'thinking','step':3,'text':'⚠️ Pas de correspondance exacte — réponse générale'})}\n\n"
            await asyncio.sleep(0.1)

            yield f"data: {json.dumps({'type':'thinking','step':4,'text':'✨ Construction de la réponse personnalisée...'})}\n\n"
            system_prompt = build_prompt(context, sources)

            messages = [{"role": "system", "content": system_prompt}]
            for m in req.history[-6:]:
                if m.get("role") in ("user", "assistant"):
                    messages.append({"role": m["role"], "content": m["content"]})
            messages.append({"role": "user", "content": req.message})

            yield f"data: {json.dumps({'type':'start','sources':sources})}\n\n"

            stream = groq_client.chat.completions.create(
                model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                messages=messages,
                max_tokens=1200,
                temperature=0.2,
                stream=True,
            )

            for chunk in stream:
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    yield f"data: {json.dumps({'type':'token','text':delta.content})}\n\n"
                    await asyncio.sleep(0)

            yield f"data: {json.dumps({'type':'done','sources':sources})}\n\n"

        except Exception as e:
            print(f"[ERROR] {e}")
            yield f"data: {json.dumps({'type':'error','text':str(e)})}\n\n"

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"},
    )

@app.get("/procedures")
def get_procedures():
    return {"procedures": [
        {"id":"cin",           "title":"Carte d'Identité (CIN)",    "icon":"🪪", "category":"Identité",       "query":"Quels sont les documents requis pour obtenir ou renouveler la CIN ?"},
        {"id":"passeport",     "title":"Passeport",                  "icon":"✈️", "category":"Voyage",         "query":"Comment obtenir ou renouveler le passeport tunisien ? Documents et délais ?"},
        {"id":"universite",    "title":"Inscription Université",     "icon":"🎓", "category":"Éducation",      "query":"Comment se passe l'orientation et l'inscription universitaire après le bac ?"},
        {"id":"cnam",          "title":"Carte CNAM",                 "icon":"🏥", "category":"Santé",          "query":"Comment obtenir la carte de soins CNAM ? Documents nécessaires ?"},
        {"id":"autoentreprise","title":"Auto-Entreprise",            "icon":"💼", "category":"Entrepreneuriat","query":"Comment créer une auto-entreprise en Tunisie étape par étape ?"},
        {"id":"permis",        "title":"Permis de Conduire",         "icon":"🚗", "category":"Transport",      "query":"Quelle est la procédure complète pour obtenir le permis de conduire en Tunisie ?"},
        {"id":"naissance",     "title":"Extrait de Naissance",       "icon":"📜", "category":"État Civil",     "query":"Comment obtenir un extrait de naissance ? Où se rendre et délais ?"},
        {"id":"chomage",       "title":"Allocations Chômage (AMI)",  "icon":"💰", "category":"Social",         "query":"Comment demander les allocations chômage AMI pour diplômés en Tunisie ?"},
        {"id":"internet",      "title":"Abonnement Internet",        "icon":"📡", "category":"Télécoms",       "query":"Comment s'abonner à internet fibre ou ADSL en Tunisie ?"},
        {"id":"elections",     "title":"Inscription Électorale",     "icon":"🗳️", "category":"Citoyenneté",   "query":"Comment s'inscrire sur les listes électorales en Tunisie ?"},
    ]}

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*55)
    print("  🌸 ClarifAI — Serveur Backend v2.0")
    print("  🔗 http://localhost:8000")
    print("="*55)
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
