"""
ClarifAI — Initialisation de la base RAG (ChromaDB)
Exécute ce script UNE SEULE FOIS avant de démarrer le serveur.
"""
import os, sys, json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

print("=" * 60)
print("  ClarifAI — Construction de la base RAG")
print("=" * 60)

try:
    from sentence_transformers import SentenceTransformer
    import chromadb
    print("✓ Dépendances OK")
except ImportError as e:
    print(f"✗ {e}\n  → pip install -r requirements.txt")
    sys.exit(1)

# ── Charger le fichier ────────────────────────────────────────
data_path = Path("./data/procedures_tunisiennes.txt")
if not data_path.exists():
    print(f"✗ Fichier introuvable : {data_path}")
    sys.exit(1)

text = data_path.read_text(encoding="utf-8", errors="replace")
print(f"📄 Fichier chargé : {len(text)} caractères")

# ── Découper par procédure + sous-segments ────────────────────
print("✂️  Découpage intelligent...")
raw_procedures = [c.strip() for c in text.split("\n---\n") if c.strip()]

chunks = []
chunk_metadata = []

for proc in raw_procedures:
    # Extraire les métadonnées
    title, source, category, keywords = "", "", "", ""
    for line in proc.split("\n")[:8]:
        if line.startswith("PROCEDURE:"):
            title = line.replace("PROCEDURE:", "").strip()
        elif line.startswith("SOURCE:"):
            source = line.replace("SOURCE:", "").strip()
        elif line.startswith("CATEGORIE:"):
            category = line.replace("CATEGORIE:", "").strip()
        elif line.startswith("MOTS_CLES:"):
            keywords = line.replace("MOTS_CLES:", "").strip()

    # Ajouter le document entier (pour contexte complet)
    if len(proc) <= 1200:
        chunks.append(proc)
        chunk_metadata.append({"title": title, "source": source, "category": category})
    else:
        # Découper en sous-segments avec overlap
        words = proc.split()
        buf, total = [], 0
        for w in words:
            buf.append(w)
            total += len(w) + 1
            if total >= 800:
                chunk_text = " ".join(buf)
                chunks.append(chunk_text)
                chunk_metadata.append({"title": title, "source": source, "category": category})
                buf = buf[-50:]
                total = sum(len(w)+1 for w in buf)
        if buf:
            chunks.append(" ".join(buf))
            chunk_metadata.append({"title": title, "source": source, "category": category})

print(f"   {len(chunks)} segments créés depuis {len(raw_procedures)} procédures")

# ── Modèle d'embedding multilingue ───────────────────────────
print("\n🔢 Chargement du modèle d'embedding multilingue...")
print("   (1er lancement : téléchargement ~90 MB)")
model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
print("   ✓ Modèle chargé")

print("   Calcul des embeddings...")
embeddings = model.encode(
    chunks,
    show_progress_bar=True,
    normalize_embeddings=True,
    batch_size=32
)
print(f"   ✓ {len(embeddings)} vecteurs calculés (dim={embeddings.shape[1]})")

# ── ChromaDB ──────────────────────────────────────────────────
persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
import shutil
if Path(persist_dir).exists():
    shutil.rmtree(persist_dir)
    print(f"\n🗑️  Ancienne base supprimée")

print(f"💾 Création ChromaDB → {persist_dir}")
client = chromadb.PersistentClient(path=persist_dir)
collection = client.create_collection(
    name="procedures",
    metadata={"hnsw:space": "cosine"}
)

collection.add(
    documents=chunks,
    embeddings=embeddings.tolist(),
    metadatas=chunk_metadata,
    ids=[f"chunk_{i}" for i in range(len(chunks))]
)
print(f"   ✓ {collection.count()} vecteurs stockés")

# ── Test ──────────────────────────────────────────────────────
print("\n🧪 Tests de recherche sémantique...")
tests = ["documents pour passeport", "créer une entreprise", "inscription université bac"]
for q in tests:
    emb = model.encode([q], normalize_embeddings=True)
    res = collection.query(query_embeddings=emb.tolist(), n_results=1)
    title = res["metadatas"][0][0].get("title", "?") if res["metadatas"][0] else "?"
    dist = res["distances"][0][0] if res["distances"][0] else 1
    sim = 1 - dist
    print(f"   '{q}' → {title} ({sim:.0%})")

print("\n" + "=" * 60)
print("  ✅ Base RAG construite avec succès !")
print("  → Lance maintenant : python main.py")
print("=" * 60)
