# 🎧 Climatrack Audio Analysis API

**API backend pour l'analyse audio automatisée.** Ce service reçoit un fichier audio (depuis n8n ou tout autre client HTTP), l'analyse avec Whisper AI + Librosa, et retourne/sauvegarde un fichier JSON détaillé contenant la transcription, la classification (voix/musique/silence) et les métriques audio.

---

## 📁 Structure du Projet

```
Transcription ENVEE/
├── api.py                 # 🚀 Serveur Flask — API principale
├── analyze_audio.py       # 🧠 Moteur d'analyse audio (Whisper + Librosa)
├── passenger_wsgi.py      # 🌐 Point d'entrée pour Hostinger (Passenger)
├── .htaccess              # ⚙️  Configuration Apache pour Hostinger
├── requirements.txt       # 📦 Dépendances Python
├── .gitignore             # 🚫 Fichiers à ignorer par Git
├── README.md              # 📖 Ce fichier
└── output/                # 📂 Dossier des résultats JSON (créé automatiquement)
```

---

## 🔄 Flux de Fonctionnement

```
┌──────────┐     POST /analyze      ┌──────────────┐     analyze_audio()    ┌────────────────┐
│          │  ─────────────────────► │              │ ──────────────────────► │                │
│   n8n    │     fichier audio       │   api.py     │                        │ analyze_audio  │
│ workflow │  ◄───────────────────── │   (Flask)    │ ◄────────────────────── │     .py        │
│          │     résultat JSON       │              │     données JSON        │  (Whisper +    │
└──────────┘                         └──────┬───────┘                        │   Librosa)     │
                                            │                                └────────────────┘
                                            │ sauvegarde
                                            ▼
                                     ┌──────────────┐
                                     │  output/     │
                                     │  result.json │
                                     └──────────────┘
```

**Étapes :**
1. **n8n** envoie un fichier audio via `POST /analyze`
2. **api.py** reçoit le fichier, le sauvegarde temporairement dans `uploads/`
3. **analyze_audio.py** traite le fichier :
   - Transcription avec **Whisper AI** (modèle `small`)
   - Extraction de features audio avec **Librosa** (ZCR, RMS, spectral centroid, HNR, tempo...)
   - Classification de chaque segment (Voix Pure, Chanson, Musique Instrumentale, Silence)
   - Calcul des métriques globales (ratios voix/musique/silence)
4. Le résultat JSON est **sauvegardé** dans `output/` ET **retourné** dans la réponse HTTP
5. Le fichier audio temporaire est **supprimé** automatiquement

---

## 📡 Endpoints de l'API

### `GET /health` — Health Check

Vérifie que l'API est en ligne. **Aucune authentification requise.**

**Requête :**
```
GET /health
```

**Réponse (200) :**
```json
{
    "status": "ok",
    "service": "Climatrack Audio Analysis API",
    "timestamp": "2026-02-24T13:48:52.765213"
}
```

---

### `POST /analyze` — Analyser un Audio

⬆️ Endpoint principal. Envoie un fichier audio et reçoit l'analyse complète.

**Requête :**
```
POST /analyze
Header: X-API-Key: votre-clé-api
Content-Type: multipart/form-data
Body: champ "audio" = fichier audio
```

**Formats acceptés :** `wav`, `mp3`, `ogg`, `flac`, `m4a`, `webm`, `aac`, `wma`

**Taille max :** 50 MB

**Réponse (200) :**
```json
{
    "success": true,
    "result_file": "audio_20260224_134948_2ebb8214.json",
    "data": {
        "file_name": "mon_audio.wav",
        "language": "fr",
        "overall_summary": "🗣️ Voix Claire / Podcast",
        "transcription": "Bonjour, bienvenue dans cette émission...",
        "formatted_transcription": "[00:00.00 → 00:03.52]  Bonjour, bienvenue...",
        "words": [
            {
                "word": "Bonjour",
                "start": 0.0,
                "end": 0.52,
                "probability": 0.9812,
                "timestamp": "[00:00.00 → 00:00.52]"
            }
        ],
        "word_count": 45,
        "segments": [
            {
                "start": 0.0,
                "end": 3.52,
                "duration": 3.52,
                "label": "Voix Pure",
                "text": "Bonjour, bienvenue dans cette émission",
                "speech_score": 0.8234,
                "confidence": 0.9543,
                "features": {
                    "zcr": 0.08123,
                    "spectral_flatness": 0.01234,
                    "spectral_centroid": 2345.6,
                    "rms_energy": 0.04567,
                    "hnr": 12.34,
                    "local_tempo": 0.0,
                    "has_rhythm": false
                }
            }
        ],
        "metrics": {
            "total_duration": 120.5,
            "global_tempo": 95.2,
            "global_hnr": 15.43,
            "music_ratio": 0.05,
            "speech_ratio": 0.88,
            "silence_ratio": 0.07,
            "total_segments": 12,
            "word_count": 45,
            "avg_word_confidence": 0.9234
        }
    }
}
```

**Erreurs possibles :**

| Code | Raison |
|------|--------|
| 401 | Clé API invalide ou manquante |
| 400 | Pas de fichier audio, nom vide, ou format non supporté |
| 500 | Erreur pendant l'analyse |

---

### `GET /results` — Lister les Résultats

Liste tous les fichiers JSON sauvegardés.

**Requête :**
```
GET /results
Header: X-API-Key: votre-clé-api
```

**Réponse (200) :**
```json
{
    "count": 3,
    "results": [
        {
            "filename": "audio_20260224_134948_2ebb8214.json",
            "size_bytes": 1523,
            "created": "2026-02-24T13:49:48"
        }
    ]
}
```

---

### `GET /results/<filename>` — Télécharger un Résultat

Télécharge un fichier JSON spécifique.

```
GET /results/audio_20260224_134948_2ebb8214.json
Header: X-API-Key: votre-clé-api
```

---

### `DELETE /results/<filename>` — Supprimer un Résultat

```
DELETE /results/audio_20260224_134948_2ebb8214.json
Header: X-API-Key: votre-clé-api
```

---

## 🧠 Détail du Moteur d'Analyse (`analyze_audio.py`)

### Étape 1 — Transcription (Whisper AI)

Le modèle **Whisper `small`** (OpenAI) transcrit l'audio en texte avec :
- **Détection automatique de la langue** (français, anglais, arabe, etc.)
- **Timestamps mot par mot** — chaque mot a son timing exact
- **Segmentation** — l'audio est découpé en segments logiques
- **Score de confiance** — probabilité que chaque mot soit correct

### Étape 2 — Extraction de Features (Librosa)

Pour chaque segment, 7 caractéristiques audio sont extraites :

| Feature | Description | Valeur haute = |
|---------|-------------|----------------|
| **ZCR** (Zero Crossing Rate) | Nombre de fois que le signal passe par zéro | Parole / bruit |
| **Spectral Flatness** | Mesure si le spectre est plat (bruit) ou avec des pics (tonalité) | Bruit / parole |
| **RMS Energy** | Volume moyen du segment | Signal fort / actif |
| **Spectral Centroid** | Centre de gravité fréquentiel (Hz) | Sons aigus |
| **HNR** (Harmonic-to-Noise Ratio) | Ratio harmoniques / bruit | Musique / tonalité |
| **Tempo Local** | Détection du rythme dans le segment (BPM) | Musique rythmée |
| **Has Rhythm** | Tempo entre 50-200 BPM → true | Musique |

### Étape 3 — Classification par Score

Un **score de parole pondéré** est calculé pour chaque segment :

```
speech_score = 0.30 × whisper_confidence
             + 0.20 × zcr_score
             + 0.15 × flatness_score
             + 0.15 × rms_score
             + 0.10 × centroid_score
             + 0.10 × hnr_score
```

Puis classifié :

| Score | Rythme | Label |
|-------|--------|-------|
| > 0.70 | — | 🗣️ **Voix Pure** |
| > 0.50 | ✅ | 🎤 **Chanson (Voix + Musique)** |
| > 0.40 | — | 🎙️ **Voix avec Fond Musical** |
| < 0.30 | ✅ | 🎵 **Musique Instrumentale** |
| < 0.30 | ❌ | 🔇 **Silence / Ambiance** |
| autre | — | 📻 **Audio Mixte** |

### Étape 4 — Résumé Global

Basé sur les ratios totaux voix/musique/silence sur toute la durée de l'audio.

---

## 🔐 Sécurité (Clé API)

Toutes les requêtes (sauf `/health`) nécessitent le header :

```
X-API-Key: votre-clé-api
```

**Configurer la clé :**
- **Variable d'environnement** (recommandé) : `API_KEY=ma-cle-secrete-123`
- **Par défaut** : `changez-moi-en-production` (⚠️ à changer impérativement !)

---

## ⚙️ Configuration n8n

Dans votre workflow n8n, ajoutez un nœud **HTTP Request** :

| Paramètre | Valeur |
|-----------|--------|
| **Method** | POST |
| **URL** | `https://votre-domaine.com/analyze` |
| **Authentication** | Header Auth |
| **Header Name** | `X-API-Key` |
| **Header Value** | votre clé API |
| **Body Type** | Form-Data / Multipart |
| **Field Name** | `audio` |
| **Field Type** | File (Binary) |
| **Input Data** | Le fichier audio provenant du nœud précédent |

Le nœud retournera le JSON complet dans `data`, que vous pouvez ensuite utiliser dans les nœuds suivants de votre workflow.

---

## 🚀 Déploiement sur Hostinger (VPS)

### Prérequis

> ⚠️ **VPS obligatoire** — Whisper + PyTorch nécessitent ~3-5 GB de RAM. L'hébergement mutualisé ne supportera pas ces dépendances.

- **VPS Hostinger** avec au minimum **2 GB RAM**
- **Python 3.10+** installé
- **Accès SSH**

### Étapes de Déploiement

**1. Connexion SSH et préparation :**
```bash
ssh u123456789@votre-serveur.hostinger.com
mkdir -p ~/public_html
cd ~/public_html
```

**2. Téléverser les fichiers** (via SSH/SFTP) :
```
api.py
analyze_audio.py
passenger_wsgi.py
.htaccess
requirements.txt
```

**3. Créer un environnement virtuel :**
```bash
python3 -m venv ~/virtualenv/app/3.10
source ~/virtualenv/app/3.10/bin/activate
```

**4. Installer les dépendances :**
```bash
pip install -r requirements.txt
```

**5. Configurer `.htaccess`** — Remplacer `u123456789` par votre vrai nom d'utilisateur :
```apache
PassengerEnabled on
PassengerAppRoot /home/VOTRE_USER/public_html
PassengerAppType wsgi
PassengerStartupFile passenger_wsgi.py
PassengerPython /home/VOTRE_USER/virtualenv/app/3.10/bin/python
```

**6. Configurer `passenger_wsgi.py`** — Ajuster le chemin Python :
```python
INTERP = os.path.expanduser("~/virtualenv/app/3.10/bin/python")
```

**7. Définir la clé API :**
```bash
export API_KEY="votre-cle-secrete-tres-longue"
```

**8. Tester :**
```bash
curl https://votre-domaine.com/health
```

---

## 🏠 Utilisation en Local

### Installation

```bash
# Cloner ou télécharger le projet
cd "Transcription ENVEE"

# Installer les dépendances
pip install -r requirements.txt
```

### Lancer le Serveur

```bash
python api.py
```

Le serveur démarre sur `http://localhost:5000`.

### Tester

```bash
# Health check
curl http://localhost:5000/health

# Analyser un fichier audio
curl -X POST \
  -F "audio=@mon_fichier.wav" \
  -H "X-API-Key: changez-moi-en-production" \
  http://localhost:5000/analyze

# Lister les résultats
curl -H "X-API-Key: changez-moi-en-production" \
  http://localhost:5000/results
```

---

## 📦 Dépendances

| Package | Rôle |
|---------|------|
| `flask` | Framework web pour l'API HTTP |
| `gunicorn` | Serveur WSGI pour la production |
| `openai-whisper` | Modèle de transcription audio → texte |
| `librosa` | Analyse des features audio (spectre, tempo, etc.) |
| `torch` | Backend PyTorch pour Whisper |
| `numpy` | Calculs numériques |
| `pydub` | Manipulation audio |
| `static-ffmpeg` | FFmpeg embarqué pour le décodage audio |

---

## 📄 Structure du JSON de Sortie

```json
{
    "file_name": "nom_du_fichier.wav",
    "language": "fr",
    "overall_summary": "🗣️ Voix Claire / Podcast",
    "transcription": "texte brut complet...",
    "formatted_transcription": "[00:00.00 → 00:03.52] texte avec timestamps...",
    "words": [                              // ← Chaque mot avec son timing
        { "word": "Bonjour", "start": 0.0, "end": 0.52, "probability": 0.98 }
    ],
    "word_count": 45,
    "segments": [                           // ← Chaque segment analysé
        {
            "start": 0.0, "end": 3.52,
            "label": "Voix Pure",           // ← Classification du segment
            "text": "...",
            "speech_score": 0.82,           // ← Score de parole (0-1)
            "features": { ... }             // ← Détails techniques
        }
    ],
    "metrics": {                            // ← Métriques globales
        "total_duration": 120.5,
        "music_ratio": 0.05,                // ← 5% de musique
        "speech_ratio": 0.88,               // ← 88% de parole
        "silence_ratio": 0.07               // ← 7% de silence
    }
}
```
