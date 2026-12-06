<div align="center">

# 🌸 ClarifAI

**Assistante IA pour les démarches administratives tunisiennes**
*RAG · Prompt Engineering · LLaMA 3.3 70B · Streaming · Synthèse vocale*

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Groq](https://img.shields.io/badge/LLM-Groq%20·%20LLaMA%203.3%2070B-F55036)
![ChromaDB](https://img.shields.io/badge/Vector%20DB-ChromaDB-FF6F61)
![JavaScript](https://img.shields.io/badge/Frontend-HTML%20·%20CSS%20·%20JS-F7DF1E?logo=javascript&logoColor=black)
![Status](https://img.shields.io/badge/Projet-IA%20Générative-ff9ecd)

</div>

---

## 📖 À propos

Obtenir une CIN, renouveler un passeport ou créer une auto-entreprise en Tunisie suppose de connaître la liste exacte des documents, les étapes, les délais, les coûts et le bon guichet. **ClarifAI** répond à ces questions en français (ou en arabe) sous forme de **fiches structurées et personnalisées selon le profil de l'utilisateur**.

Un LLM seul peut inventer des informations sur des procédures locales. ClarifAI utilise donc une approche **RAG (Retrieval-Augmented Generation)** : chaque réponse s'appuie sur une base de connaissances de procédures, et les **sources utilisées sont affichées avec leur score de pertinence**.

---

## ✨ Fonctionnalités

- 🔎 **Recherche sémantique** dans une base de procédures (embeddings multilingues + ChromaDB)
- 🧠 **Réponses adaptées au profil** : étudiant du public ou du privé, salarié, chômeur… les documents requis varient selon la situation
- 📋 **Format de réponse structuré** : documents requis · étapes · lieu · délai · coût · horaires · conseil clé
- ⚡ **Streaming en temps réel** (Server-Sent Events), la réponse s'affiche token par token
- 🪟 **Panneau RAG en direct** qui montre les étapes du pipeline (analyse, recherche, sources trouvées, génération)
- 📚 **Sources citées** avec score de pertinence
- 🛡️ **Mode de repli** : si aucune source n'est trouvée, l'assistante le signale et renvoie vers l'organisme officiel
- 🔊 **Lecture vocale** des réponses via la Web Speech API du navigateur (gratuite, sans service externe)
- 💬 **Mémoire de conversation** (6 derniers messages)
- 🗂️ **10 démarches en accès rapide** : CIN, passeport, inscription universitaire, carte CNAM, auto-entreprise, permis de conduire, extrait de naissance, allocations chômage (AMI), abonnement internet, inscription électorale

---

## 🏗️ Architecture

```mermaid
flowchart TD
    Q[Question de l'utilisateur] --> E[1. Embedding<br/>paraphrase-multilingual-MiniLM-L12-v2]
    E --> R[2. Retrieval<br/>ChromaDB · similarité cosinus<br/>top 6 · seuil 28 %]
    R --> P[3. Prompt Engineering<br/>injection du contexte + règles de réponse<br/>prompt adaptatif selon le résultat]
    P --> G[4. Génération<br/>Groq · LLaMA 3.3 70B<br/>température 0.2 · streaming SSE]
    G --> O[5. Interface web<br/>réponse + sources + voix]
```

**Choix de conception**
- **Prompt dynamique** : si le retrieval trouve des sources, elles sont injectées avec des consignes strictes (reprendre les montants, délais et listes de documents exacts) ; sinon un prompt de repli est utilisé.
- **Température basse (0.2)** pour limiter les écarts par rapport aux sources.
- **Seuil de pertinence** : les segments dont la similarité est inférieure à 0.28 sont écartés.

---

## 🛠️ Stack technique

| Couche | Technologies |
|---|---|
| Backend | Python, FastAPI, Uvicorn, SSE (`StreamingResponse`) |
| LLM | Groq API, LLaMA 3.3 70B Versatile |
| RAG | `sentence-transformers` (MiniLM multilingue), ChromaDB |
| Frontend | HTML, CSS, JavaScript natif, Web Speech API |

---

## 📁 Structure du projet

```
ClarifAI/
├── backend/
│   ├── main.py                       # API FastAPI : RAG + Groq + streaming SSE
│   ├── setup_rag.py                  # construction de la base ChromaDB (à lancer une fois)
│   ├── requirements.txt
│   ├── .env.example                  # modèle de configuration
│   └── data/
│       └── procedures_tunisiennes.txt   # base de connaissances (13 fiches)
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

---

## 🚀 Installation

### Prérequis
- Python 3.10 ou supérieur
- Une clé API **Groq gratuite** : [console.groq.com/keys](https://console.groq.com/keys)

### 1. Cloner et installer

```bash
git clone https://github.com/ichaima/ClarifAI.git
cd ClarifAI/backend

python -m venv .venv
source .venv/bin/activate        # Windows (Git Bash) : source .venv/Scripts/activate
pip install -r requirements.txt
```

### 2. Configurer la clé API

```bash
cp .env.example .env
```

Ouvrir `.env` et remplacer `your_groq_api_key_here` par votre clé. Ce fichier est ignoré par Git.

### 3. Construire la base RAG (une seule fois)

```bash
python setup_rag.py
```

Le premier lancement télécharge le modèle d'embedding (~90 Mo). Le script découpe la base de connaissances en **36 segments**, calcule leurs embeddings et les stocke dans `chroma_db/`.

### 4. Lancer le serveur

```bash
python main.py
```

L'API démarre sur **http://localhost:8000**.

### 5. Ouvrir l'interface

Dans un second terminal :

```bash
cd ClarifAI/frontend
python -m http.server 5500
```

Puis ouvrir **http://localhost:5500** (ou utiliser l'extension *Live Server* de VS Code).

> 💡 Pour la lecture vocale, utilisez de préférence **Google Chrome**, dont le support de la Web Speech API est le plus complet.

---

## 🔌 API

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/` | Informations sur l'application et l'état du RAG / LLM |
| `GET` | `/health` | État du serveur (`rag`, `llm`) |
| `GET` | `/procedures` | Liste des 10 démarches en accès rapide |
| `POST` | `/chat/stream` | Chat en streaming (SSE) |

**Requête `/chat/stream`**

```json
{
  "message": "Quels documents pour renouveler mon passeport ?",
  "history": [{ "role": "user", "content": "..." }, { "role": "assistant", "content": "..." }]
}
```

**Événements SSE renvoyés** : `thinking` (étapes du pipeline), `start` (sources), `token` (texte généré), `done`, `error`.

---

## 🗃️ Enrichir la base de connaissances

Chaque fiche de `backend/data/procedures_tunisiennes.txt` est séparée par une ligne `---` et commence par des métadonnées :

```text
PROCEDURE: Titre de la démarche
SOURCE: Organisme officiel - site web
CATEGORIE: Catégorie
MOTS_CLES: mot1, mot2, mot3

Contenu : documents requis, lieu, délais, coût, horaires, conseils...
```

Après modification, relancer `python setup_rag.py` pour régénérer la base.

---

## ⚠️ Limites et avertissement

- Les informations proviennent d'une base de connaissances constituée pour ce projet. Les procédures administratives, **les délais, tarifs et documents exigés évoluent**. Vérifiez toujours auprès de l'organisme compétent avant de vous déplacer.
- ClarifAI est un projet pédagogique, **sans lien avec une administration** et sans valeur officielle.
- La base couvre **10 démarches** ; hors de ce périmètre, l'assistante répond avec ses connaissances générales et le signale.

---

## 🗺️ Perspectives d'évolution

- [ ] Étendre la base à davantage de démarches et la maintenir à jour
- [ ] Ajouter l'arabe dialectal tunisien en entrée et en sortie
- [ ] Évaluation automatique de la qualité du retrieval
- [ ] Restreindre les origines CORS et ajouter une limitation de débit
- [ ] Conteneurisation (Docker) et déploiement en ligne

---

## 👩‍💻 Auteure

**Chaima Baraket**, projet d'IA générative, 2026
🔗 [GitHub : @ichaima](https://github.com/ichaima) · [LinkedIn](https://www.linkedin.com/in/chaimabaraket/)

---

<div align="center">

⭐ Si ce projet vous plaît, n'hésitez pas à lui laisser une étoile !

</div>
