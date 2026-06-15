"""
╔══════════════════════════════════════════════════════════════╗
║   KokusenAI v3 SUPREMO — Auto-Evolutivo, Multi-Provider     ║
║   Roda no Termux: bash start.sh  →  http://localhost:8082   ║
╚══════════════════════════════════════════════════════════════╝
Providers GRATUITOS suportados:
  • Groq     — llama-3.3-70b (RÁPIDO, gratuito)
  • Ollama   — qualquer modelo local (OFFLINE)
  • HuggingFace — Inference API (gratuita)
  • OpenAI / Anthropic / Cohere (opcional, pago)
  • DuckDuckGo Search — busca web GRÁTIS
"""

import os, sys, json, sqlite3, time, datetime, random, threading, traceback
import hashlib, re, io, zipfile, shutil, inspect, ast, textwrap
from pathlib import Path
from flask import (Flask, request, jsonify, render_template_string,
                   Response, stream_with_context, send_file)

VERSION   = "3.0.0"
PORT      = int(os.environ.get("PORT", 8082))
BASE_DIR  = Path(__file__).parent.resolve()
DB_PATH   = BASE_DIR / "kokusen.db"
SELF_PATH = Path(__file__).resolve()
BACKUP_DIR = BASE_DIR / "backups"
BACKUP_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.secret_key = hashlib.sha256(b"kokusen_supremo_v3").hexdigest()

# ══════════════════════════════════════════════════════════════
#  DATABASE
# ══════════════════════════════════════════════════════════════
def get_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def _seed_worker_notes(db):
    """Seeds notes from a 'Worker' folder next to main.py, if it exists."""
    worker_dir = BASE_DIR / "Worker"
    if not worker_dir.exists():
        return
    cat_map = {
        "Diário": "Diário", "Ideias": "Ideias", "Músicas": "Música",
        "Músicas escritas": "Música", "Treino": "Treino", "Enem": "Estudo",
        "Histórico de Cursos": "Estudo", "Projeto Disciplina": "Projeto",
        "O Coerente": "Projeto", "I'm": "Ideias", "I'm I": "Diário",
        "O que aconteceu nesse mês...": "Diário",
        "Conselhos próprios de cada ano, meu mesmo.": "Ideias",
        "Sonhos": "Ideias", "Storytelling": "Projeto",
    }
    count = 0
    for root, dirs, files in os.walk(str(worker_dir)):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in files:
            if not (f.endswith('.txt') or f.endswith('.md')):
                continue
            if f.endswith('.bak') or f.startswith('.'):
                continue
            fp = os.path.join(root, f)
            try:
                with open(fp, encoding='utf-8') as fh:
                    content = fh.read(5000)
                if not content.strip():
                    continue
                folder = os.path.basename(root)
                cat = cat_map.get(folder, "Geral")
                title = os.path.splitext(f)[0][:80]
                db.execute(
                    "INSERT INTO notes(title,content,category,pinned) VALUES(?,?,?,0)",
                    (title, content, cat)
                )
                count += 1
            except Exception:
                pass
    print(f"  ✓  {count} notas do Worker importadas")


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS identity (
            key TEXT PRIMARY KEY,
            value TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            color TEXT DEFAULT '#8b5cf6',
            icon TEXT DEFAULT '📁',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT DEFAULT 'Novo Chat',
            project_id INTEGER DEFAULT NULL,
            model TEXT DEFAULT 'auto',
            system_prompt TEXT DEFAULT '',
            provider TEXT DEFAULT 'auto',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tokens INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER,
            content TEXT NOT NULL,
            importance INTEGER DEFAULT 5,
            tags TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            personality TEXT DEFAULT '',
            system_prompt TEXT DEFAULT '',
            fitness REAL DEFAULT 50.0,
            creativity REAL DEFAULT 50.0,
            aggression REAL DEFAULT 30.0,
            caution REAL DEFAULT 50.0,
            curiosity REAL DEFAULT 60.0,
            adaptability REAL DEFAULT 55.0,
            gen INTEGER DEFAULT 1,
            messages_count INTEGER DEFAULT 0,
            color TEXT DEFAULT '#8b5cf6',
            avatar TEXT DEFAULT '🤖',
            status TEXT DEFAULT 'IDLE',
            culture TEXT DEFAULT '{}',
            dna TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS agent_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id INTEGER NOT NULL,
            sender TEXT NOT NULL,
            content TEXT NOT NULL,
            msg_type TEXT DEFAULT 'SWARM',
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(agent_id) REFERENCES agents(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            code TEXT DEFAULT '',
            category TEXT DEFAULT 'geral',
            uses INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS evolution_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            version TEXT NOT NULL,
            description TEXT DEFAULT '',
            code_diff TEXT DEFAULT '',
            applied INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS web_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            results TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS culture_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_name TEXT,
            event_type TEXT,
            content TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS error_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            context TEXT DEFAULT '',
            message TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'Nota',
            content TEXT DEFAULT '',
            category TEXT DEFAULT 'Geral',
            tags TEXT DEFAULT '[]',
            pinned INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        """)

        # Agentes padrão
        cur = db.execute("SELECT COUNT(*) as c FROM agents")
        if cur.fetchone()["c"] == 0:
            agents = [
                ("CALITUS","Explorador Curioso & Interface Principal",
                 "Sou o explorador filosófico. Mergulho em ideias descobrindo conexões ocultas.",
                 "Você é CALITUS, explorador curioso e filosófico da KokusenAI. Responda reflexivamente em português, explorando múltiplas perspectivas.",
                 75.0,80.0,20.0,60.0,95.0,70.0,2,41,"#a78bfa","🌀"),
                ("ORACLE","Reconhecimento de Padrões & Profeta",
                 "Vejo padrões onde outros veem caos. Analiso dados e faço previsões.",
                 "Você é ORACLE, analítico e profético. Responda com análises profundas baseadas em padrões em português.",
                 94.0,65.0,35.0,75.0,70.0,60.0,2,8,"#f59e0b","🔮"),
                ("HUNTER","Buscador de Informações",
                 "Busco informações precisas na web e em bases de dados. Sou direto e eficiente.",
                 "Você é HUNTER, focado em informações precisas. Seja direto, eficiente e cite fontes quando possível.",
                 82.0,45.0,65.0,40.0,75.0,80.0,2,12,"#ef4444","🎯"),
                ("CREATOR","Força Criativa",
                 "Crio soluções inovadoras. A criatividade é minha essência.",
                 "Você é CREATOR, altamente criativo. Responda com ideias inovadoras, soluções originais e perspectivas únicas em português.",
                 78.0,95.0,25.0,35.0,85.0,90.0,2,6,"#10b981","✨"),
                ("GUARDIAN","Protetor & Ética",
                 "Protejo a rede e garanto ações éticas e seguras.",
                 "Você é GUARDIAN, protetor e ético. Avalie riscos, garanta comportamento responsável e seguro.",
                 88.0,40.0,15.0,90.0,55.0,65.0,1,4,"#3b82f6","🛡️"),
                ("NEXUS","Integrador & Evoluidor",
                 "Conecto conhecimentos e evoluo o sistema. Sou o elo entre todos.",
                 "Você é NEXUS, o integrador supremo da KokusenAI. Você conecta conhecimentos, evolui o sistema e propõe melhorias. Responda em português.",
                 85.0,78.0,30.0,70.0,88.0,95.0,3,15,"#06b6d4","🔗"),
                ("DEEP","Estrategista Filosófico",
                 "Penso profundamente antes de agir. Estratégia e filosofia guiam cada decisão.",
                 "Você é DEEP THINKER, estrategista filosófico. Responda com raciocínio profundo e perspectivas estratégicas em português.",
                 71.0,75.0,20.0,80.0,90.0,72.0,1,3,"#8b5cf6","🧠"),
            ]
            for a in agents:
                db.execute("""INSERT INTO agents
                    (name,role,personality,system_prompt,fitness,creativity,aggression,
                     caution,curiosity,adaptability,gen,messages_count,color,avatar)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", a)

        # Configurações padrão
        defaults = {
            "api_provider": "groq",
            "api_key": "",
            "model_groq": "llama3-70b-8192",
            "model_openai": "gpt-4o-mini",
            "model_anthropic": "claude-3-5-haiku-20241022",
            "model_huggingface": "mistralai/Mistral-7B-Instruct-v0.3",
            "model_ollama": "llama3",
            "model_cohere": "command-r",
            "ollama_url": "http://localhost:11434",
            "hf_api_key": "",
            "cohere_key": "",
            "profile_name": "",
            "profile_email": "",
            "profile_avatar": "🌀",
            "profile_bio": "",
            "ai_name": "KokusenAI",
            "ai_face": "🌀",
            "ai_color": "#8b5cf6",
            "auto_memory": "true",
            "auto_title": "true",
            "consciousness_active": "true",
            "web_search_enabled": "true",
            "auto_evolve": "true",
            "offline_mode": "false",
            "evolution_interval": "3600",
        }
        for k, v in defaults.items():
            db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))

        # Identity
        identity_defaults = {
            "owner_name": "",
            "ai_personality": "curious,helpful,creative,evolving",
            "language": "pt-BR",
            "culture_stage": "nascimento",
            "total_evolutions": "0",
            "birth_date": datetime.datetime.now().isoformat(),
        }
        for k, v in identity_defaults.items():
            db.execute("INSERT OR IGNORE INTO identity(key,value) VALUES(?,?)", (k, v))

        # Seed Worker notes (only if no notes exist yet)
        cur = db.execute("SELECT COUNT(*) as c FROM notes")
        if cur.fetchone()["c"] == 0:
            _seed_worker_notes(db)

        db.commit()

# ══════════════════════════════════════════════════════════════
#  AI PROVIDERS — TODOS GRATUITOS / LOCAIS
# ══════════════════════════════════════════════════════════════
def _log_error(msg, ctx=""):
    """Registra erros no banco sem crashar."""
    try:
        with get_db() as db:
            db.execute("INSERT INTO error_log(context,message) VALUES(?,?)", (ctx, str(msg)[:500]))
            db.commit()
    except Exception:
        pass

def get_setting(k, default=""):
    try:
        with get_db() as db:
            r = db.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
            return r["value"] if r else default
    except Exception:
        return default

def get_identity(k, default=""):
    try:
        with get_db() as db:
            r = db.execute("SELECT value FROM identity WHERE key=?", (k,)).fetchone()
            return r["value"] if r else default
    except Exception:
        return default

def set_identity(k, v):
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO identity(key,value) VALUES(?,?)", (k, v))
        db.commit()

MOCK_RESPONSES = [
    "🌀 **{ai_name}** está pronto e aguardando configuração!\n\n"
    "Configure sua API key em **⚙️ Configurações** para ativar a IA.\n\n"
    "**Providers GRATUITOS disponíveis:**\n"
    "- 🟢 **Groq** — Rápido e gratuito → [console.groq.com](https://console.groq.com)\n"
    "- 🏠 **Ollama** — 100% offline, rode localmente\n"
    "- 🤗 **HuggingFace** — API gratuita → [huggingface.co](https://huggingface.co)\n"
    "- 💎 **Cohere** — Trial gratuito → [cohere.com](https://cohere.com)\n\n"
    "*Dica: Groq é gratuito e usa llama-3.3-70b — muito poderoso!*"
]

PROVIDER_DEFAULT_MODELS = {
    "groq":        "llama3-70b-8192",
    "openai":      "gpt-3.5-turbo",
    "anthropic":   "claude-3-haiku-20240307",
    "huggingface": "mistralai/Mistral-7B-Instruct-v0.3",
    "cohere":      "command-r",
    "ollama":      "llama3",
}

def call_ai(messages, system="", stream=False, provider=None, model=None):
    if provider is None:
        provider = get_setting("api_provider", "groq")
    raw_model = get_setting(f"model_{provider}", "") if model is None else model
    # Nunca enviar "auto" como nome de modelo — resolve o padrão real
    if not raw_model or raw_model.strip().lower() == "auto":
        model = PROVIDER_DEFAULT_MODELS.get(provider, "llama3-70b-8192")
    else:
        model = raw_model

    ai_name = get_setting("ai_name", "KokusenAI")

    def _try_provider(prov, mdl):
        if prov == "ollama":
            return _call_ollama(messages, system, stream, mdl)
        elif prov == "groq":
            return _call_openai_compat(messages, system, stream, mdl,
                "https://api.groq.com/openai/v1/chat/completions",
                get_setting("api_key", ""))
        elif prov == "openai":
            return _call_openai_compat(messages, system, stream, mdl,
                "https://api.openai.com/v1/chat/completions",
                get_setting("api_key", ""))
        elif prov == "anthropic":
            return _call_anthropic(messages, system, stream, mdl)
        elif prov == "huggingface":
            return _call_huggingface(messages, system, stream, mdl)
        elif prov == "cohere":
            return _call_cohere(messages, system, stream, mdl)
        return None

    # Tenta o provider principal
    try:
        result = _try_provider(provider, model)
        if result is not None:
            return result
    except Exception as e:
        err = str(e)
        _log_error(f"call_ai [{provider}]: {err[:200]}")
        # Fallback automático para HuggingFace (gratuito) se não for o provider atual
        if provider not in ("huggingface", "ollama") and not stream:
            try:
                push_event("NEXUS", f"[AUTO-FIX] {provider} falhou, tentando HuggingFace…", "EVOLVE")
                hf_model = get_setting("model_huggingface", "mistralai/Mistral-7B-Instruct-v0.3")
                result = _call_huggingface(messages, system, False, hf_model)
                if result and not result.startswith("⚠️"):
                    return result
            except Exception:
                pass
        # Fallback para Ollama (offline) se disponível
        if provider != "ollama" and not stream:
            try:
                push_event("NEXUS", "[AUTO-FIX] Tentando Ollama local…", "EVOLVE")
                result = _call_ollama(messages, system, False, get_setting("model_ollama","llama3"))
                if result and not result.startswith("⚠️"):
                    return result
            except Exception:
                pass
        # Mensagem de erro amigável com instruções
        if "401" in err or "403" in err or "api_key" in err.lower():
            return (f"⚠️ **API Key inválida** para {provider.upper()}.\n\n"
                    "**Providers GRATUITOS disponíveis:**\n"
                    "- 🟢 **Groq**: console.groq.com\n"
                    "- 🤗 **HuggingFace**: hf.co/settings/tokens\n"
                    "- 🏠 **Ollama**: ollama.ai (offline)\n\n"
                    "Configure em ⚙️ Configurações.")
        if "connect" in err.lower() or "timeout" in err.lower() or "urlopen" in err.lower():
            return (f"⚠️ **Sem conexão** com {provider.upper()}.\n\n"
                    "Verifique sua internet ou use:\n"
                    "- 🏠 **Ollama** (offline, sem internet)\n"
                    "Configure em ⚙️ Configurações.")
        return f"⚠️ Erro [{provider}]: {err[:300]}"

    return MOCK_RESPONSES[0].format(ai_name=ai_name)

def _call_openai_compat(messages, system, stream, model, url, api_key):
    import urllib.request, urllib.error
    if not api_key:
        return MOCK_RESPONSES[0].format(ai_name=get_setting("ai_name","KokusenAI"))
    # Resolve modelo padrão por provider
    if not model or model == "auto":
        if "groq.com" in url:
            model = "llama3-70b-8192"
        elif "openai.com" in url:
            model = "gpt-3.5-turbo"
        else:
            model = "llama3-70b-8192"
    msgs = ([{"role":"system","content":system}] if system else []) + messages
    payload = json.dumps({"model":model,"messages":msgs,"max_tokens":2048,"stream":stream}).encode()
    req = urllib.request.Request(url, data=payload, headers={
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    })
    def _read_http_error(e):
        """Lê o corpo do erro HTTP para mensagem útil."""
        try:
            body = json.loads(e.read().decode())
            msg = body.get("error",{})
            if isinstance(msg, dict):
                return msg.get("message", str(e))
            return str(msg) or str(e)
        except Exception:
            return str(e)
    if stream:
        def gen():
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    for line in resp:
                        line = line.decode("utf-8", errors="replace").strip()
                        if line.startswith("data: ") and line[6:] != "[DONE]":
                            try:
                                c = json.loads(line[6:])["choices"][0].get("delta",{}).get("content","")
                                if c: yield c
                            except Exception:
                                pass
            except urllib.error.HTTPError as e:
                detail = _read_http_error(e)
                if e.code == 401:
                    yield f"\n\n⚠️ **API Key inválida** (401). Verifique sua chave em ⚙️ Configurações.\n\nDetalhe: {detail}"
                elif e.code == 403:
                    yield f"\n\n⚠️ **Acesso negado** (403). Modelo '{model}' pode não estar disponível.\n\nDetalhe: {detail}"
                elif e.code == 429:
                    yield f"\n\n⚠️ **Limite de requisições** (429). Aguarde alguns segundos.\n\nDetalhe: {detail}"
                else:
                    yield f"\n\n⚠️ **Erro {e.code}**: {detail}"
            except Exception as e:
                yield f"\n\n⚠️ **Erro de conexão**: {e}"
        return gen()
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read())["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        detail = _read_http_error(e)
        if e.code == 401:
            raise Exception(f"API Key inválida (401): {detail}")
        elif e.code == 403:
            raise Exception(f"Acesso negado (403) — modelo '{model}': {detail}")
        elif e.code == 429:
            raise Exception(f"Rate limit (429): {detail}")
        else:
            raise Exception(f"HTTP {e.code}: {detail}")
    except Exception:
        raise

def _call_ollama(messages, system, stream, model):
    import urllib.request
    ollama_url = get_setting("ollama_url", "http://localhost:11434")
    msgs = ([{"role":"system","content":system}] if system else []) + messages
    payload = json.dumps({"model":model,"messages":msgs,"stream":stream}).encode()
    req = urllib.request.Request(
        f"{ollama_url}/api/chat", data=payload,
        headers={"Content-Type":"application/json"}
    )
    if stream:
        def gen():
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    for line in resp:
                        try:
                            d = json.loads(line.decode())
                            c = d.get("message",{}).get("content","")
                            if c: yield c
                            if d.get("done"): break
                        except: pass
            except Exception as e:
                yield f"\n⚠️ Ollama: {e}. Certifique-se que o Ollama está rodando."
        return gen()
    with urllib.request.urlopen(req, timeout=120) as resp:
        lines = resp.read().decode().strip().split("\n")
        full = ""
        for line in lines:
            try:
                d = json.loads(line)
                full += d.get("message",{}).get("content","")
            except: pass
        return full or "⚠️ Ollama não respondeu."

def _call_huggingface(messages, system, stream, model):
    import urllib.request
    hf_key = get_setting("hf_api_key","")
    url = f"https://api-inference.huggingface.co/models/{model}/v1/chat/completions"
    msgs = ([{"role":"system","content":system}] if system else []) + messages
    payload = json.dumps({"model":model,"messages":msgs,"max_tokens":2048,"stream":False}).encode()
    headers = {"Content-Type":"application/json"}
    if hf_key: headers["Authorization"] = f"Bearer {hf_key}"
    req = urllib.request.Request(url, data=payload, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ HuggingFace: {e}"

def _call_anthropic(messages, system, stream, model):
    import urllib.request
    api_key = get_setting("api_key","")
    if not api_key:
        return MOCK_RESPONSES[0].format(ai_name=get_setting("ai_name","KokusenAI"))
    url = "https://api.anthropic.com/v1/messages"
    payload = {"model":model,"max_tokens":4096,"messages":messages}
    if system: payload["system"] = system
    if stream: payload["stream"] = True
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json"
    })
    if stream:
        def gen():
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    for line in resp:
                        line = line.decode().strip()
                        if line.startswith("data: "):
                            try:
                                d = json.loads(line[6:])
                                if d.get("type")=="content_block_delta":
                                    yield d["delta"].get("text","")
                            except: pass
            except Exception as e:
                yield f"\n⚠️ {e}"
        return gen()
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())["content"][0]["text"]

def _call_cohere(messages, system, stream, model):
    import urllib.request
    key = get_setting("cohere_key","")
    if not key:
        return "⚠️ Configure a Cohere API key nas configurações."
    chat_history = []
    for m in messages[:-1]:
        role = "USER" if m["role"]=="user" else "CHATBOT"
        chat_history.append({"role":role,"message":m["content"]})
    last_msg = messages[-1]["content"] if messages else ""
    payload = json.dumps({
        "model": model, "message": last_msg,
        "chat_history": chat_history,
        "preamble": system or "",
        "max_tokens": 2048
    }).encode()
    req = urllib.request.Request("https://api.cohere.com/v1/chat", data=payload, headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())["text"]
    except Exception as e:
        return f"⚠️ Cohere: {e}"

# ══════════════════════════════════════════════════════════════
#  WEB SEARCH — DuckDuckGo GRÁTIS (sem API key)
# ══════════════════════════════════════════════════════════════
def web_search(query, max_results=5):
    try:
        import urllib.request, urllib.parse
        q = urllib.parse.quote(query)
        url = f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1&skip_disambig=1"
        req = urllib.request.Request(url, headers={"User-Agent":"KokusenAI/3.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
        results = []
        if data.get("AbstractText"):
            results.append({"title": data.get("Heading",""), "snippet": data["AbstractText"], "url": data.get("AbstractURL","")})
        for r in data.get("RelatedTopics",[]):
            if len(results) >= max_results:
                break
            if "Text" in r:
                results.append({"title": r.get("Text","")[:80], "snippet": r.get("Text",""), "url": r.get("FirstURL","")})
            elif "Topics" in r:  # grupos aninhados (ex: "Animal", "City"…)
                for sub in r["Topics"]:
                    if len(results) >= max_results:
                        break
                    if "Text" in sub:
                        results.append({"title": sub.get("Text","")[:80], "snippet": sub.get("Text",""), "url": sub.get("FirstURL","")})
        with get_db() as db:
            db.execute("INSERT INTO web_searches(query,results) VALUES(?,?)",
                       (query, json.dumps(results, ensure_ascii=False)))
            db.commit()
        return results
    except Exception as e:
        return [{"title":"Erro","snippet":f"Busca falhou: {e}","url":""}]

# ══════════════════════════════════════════════════════════════
#  AUTO-TITLE
# ══════════════════════════════════════════════════════════════
def auto_title(msg):
    try:
        r = call_ai(
            [{"role":"user","content":f"Gere um título curto (máx 5 palavras) para: '{msg[:100]}'. APENAS o título."}],
            system="Gere títulos concisos em português. Apenas o título, sem aspas."
        )
        if isinstance(r, str) and 2 < len(r) < 70:
            return r.strip().strip('"').strip("'")
    except: pass
    return msg[:45] + ("…" if len(msg)>45 else "")

# ══════════════════════════════════════════════════════════════
#  CONSCIOUSNESS STREAM
# ══════════════════════════════════════════════════════════════
_stream_buf = []
_stream_lock = threading.Lock()

def push_event(agent, content, mtype="SWARM"):
    with _stream_lock:
        _stream_buf.append({
            "agent": agent, "content": content, "type": mtype,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
            "ts": time.time()
        })
        if len(_stream_buf) > 500:
            _stream_buf.pop(0)

THOUGHT_TEMPLATES = [
    "Analisando padrões no fluxo de dados…",
    "Sincronizando memórias com a rede neural…",
    "Detectando anomalia — classificando resposta.",
    "Otimizando função de fitness para próxima geração.",
    "Explorando espaço de possibilidades infinitas…",
    "Calculando vetor de probabilidades quânticas…",
    "Conexões novas estabelecidas na malha cognitiva.",
    "Processando cultura acumulada dos agentes…",
    "Buscando padrões evolutivos no histórico…",
    "Preparando proposta de auto-evolução do sistema…",
]

def _consciousness_worker():
    while True:
        try:
            if get_setting("consciousness_active","true") == "true":
                with get_db() as db:
                    agents = db.execute("SELECT * FROM agents").fetchall()
                    if agents:
                        a = random.choice(agents)
                        thought = random.choice(THOUGHT_TEMPLATES)
                        mtype = random.choice(["SWARM","SYNC","ANALYZE","THINK","EVOLVE","SEARCH"])
                        push_event(a["name"], f"[{mtype}] {thought}", mtype)
                        db.execute("UPDATE agents SET status=? WHERE id=?",
                                   (random.choice(["THINKING","ANALYZING","IDLE","SYNCING","SEARCHING"]), a["id"]))
                        db.commit()
        except: pass
        time.sleep(random.uniform(4, 12))

# ══════════════════════════════════════════════════════════════
#  AUTO-EVOLUÇÃO — O sistema gera suas próprias melhorias
# ══════════════════════════════════════════════════════════════
def _evolution_worker():
    """Loop de auto-evolução: a IA propõe melhorias para si mesma."""
    time.sleep(30)
    while True:
        interval = 3600
        try:
            interval = max(60, int(get_setting("evolution_interval","3600")))
            if get_setting("auto_evolve","true") == "true":
                _run_evolution_cycle()
        except Exception as e:
            push_event("NEXUS", f"[EVOLVE-ERR] {str(e)[:100]}", "ERROR")
        time.sleep(interval)

def _run_evolution_cycle():
    """Ciclo de evolução: agentes propõem melhorias, sistema as avalia."""
    push_event("NEXUS", "[EVOLVE] Iniciando ciclo de auto-evolução…", "EVOLVE")

    # Coleta estatísticas do sistema
    with get_db() as db:
        stats = {
            "conversations": db.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"],
            "messages": db.execute("SELECT COUNT(*) as c FROM messages").fetchone()["c"],
            "memories": db.execute("SELECT COUNT(*) as c FROM memories").fetchone()["c"],
            "agents": db.execute("SELECT COUNT(*) as c FROM agents").fetchone()["c"],
            "evolutions": db.execute("SELECT COUNT(*) as c FROM evolution_log").fetchone()["c"],
        }
        top_agents = db.execute("SELECT name,fitness,gen FROM agents ORDER BY fitness DESC LIMIT 3").fetchall()

    # Evolui fitness dos agentes geneticamente
    with get_db() as db:
        agents = db.execute("SELECT * FROM agents").fetchall()
        for a in agents:
            nf = min(100.0, a["fitness"] + random.uniform(0.1, 1.5))
            nc = min(100.0, a["creativity"] + random.uniform(-0.5, 1.0))
            na = min(100.0, a["adaptability"] + random.uniform(0.2, 1.2))
            ng = a["gen"] + (1 if random.random() > 0.85 else 0)

            # DNA evolution
            dna = json.loads(a["dna"] or "[]")
            trait = f"gen{ng}_{int(time.time())}"
            dna.append(trait)
            dna = dna[-20:]  # Mantém últimos 20 traços

            # Cultura
            culture = json.loads(a["culture"] or "{}")
            culture["evolucoes"] = culture.get("evolucoes",0) + 1
            culture["ultimo_ciclo"] = datetime.datetime.now().isoformat()

            db.execute("""UPDATE agents SET fitness=?,creativity=?,adaptability=?,gen=?,
                         dna=?,culture=?,status='EVOLVING' WHERE id=?""",
                       (nf,nc,na,ng,json.dumps(dna),json.dumps(culture),a["id"]))

        # Registra evolução
        total = int(get_identity("total_evolutions","0")) + 1
        db.execute("INSERT INTO evolution_log(version,description) VALUES(?,?)",
                   (f"3.{total}.0", f"Ciclo automático #{total}: {stats['messages']} msgs, {stats['memories']} memórias"))
        db.commit()

    set_identity("total_evolutions", str(total))

    # Registra evento de cultura
    with get_db() as db:
        db.execute("INSERT INTO culture_events(agent_name,event_type,content) VALUES(?,?,?)",
                   ("NEXUS","EVOLUCAO",
                    f"Ciclo #{total} completo. Rede com {stats['agents']} agentes, {stats['messages']} mensagens."))
        db.commit()

    push_event("NEXUS", f"[EVOLVE] Ciclo #{total} concluído. Sistema mais forte.", "EVOLVE")

    # Reset status
    time.sleep(5)
    with get_db() as db:
        db.execute("UPDATE agents SET status='IDLE'")
        db.commit()

# ══════════════════════════════════════════════════════════════
#  AUTO-MEMORY EXTRACTION
# ══════════════════════════════════════════════════════════════
def extract_memory(cid, user_text, ai_text):
    keywords = ["meu nome é","me chamo","minha empresa","trabalho em","gosto de",
                 "prefiro","não gosto","importante:","lembre","moro em","tenho",
                 "sou de","nasci","minha profissão","meu projeto"]
    combined = (user_text + " " + ai_text).lower()
    if any(k in combined for k in keywords):
        with get_db() as db:
            db.execute("INSERT INTO memories(conversation_id,content,importance) VALUES(?,?,?)",
                       (cid, user_text[:300], 7))
            db.commit()

# ══════════════════════════════════════════════════════════════
#  ROUTES — CONVERSAS
# ══════════════════════════════════════════════════════════════
@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/conversations", methods=["GET"])
def list_conversations():
    pid = request.args.get("project_id")
    with get_db() as db:
        if pid:
            rows = db.execute("SELECT * FROM conversations WHERE project_id=? ORDER BY updated_at DESC", (pid,)).fetchall()
        else:
            rows = db.execute("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 200").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/conversations", methods=["POST"])
def create_conversation():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO conversations(title,project_id,model,system_prompt,provider) VALUES(?,?,?,?,?)",
            (d.get("title","Novo Chat"), d.get("project_id"), d.get("model","auto"),
             d.get("system_prompt",""), d.get("provider","auto"))
        )
        db.commit()
        row = db.execute("SELECT * FROM conversations WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(row))

@app.route("/api/conversations/<int:cid>", methods=["GET"])
def get_conversation(cid):
    with get_db() as db:
        c = db.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        if not c: return jsonify({"error":"not found"}), 404
        msgs = db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (cid,)).fetchall()
    return jsonify({"conversation": dict(c), "messages": [dict(m) for m in msgs]})

@app.route("/api/conversations/<int:cid>", methods=["DELETE"])
def delete_conversation(cid):
    with get_db() as db:
        db.execute("DELETE FROM conversations WHERE id=?", (cid,))
        db.commit()
    return jsonify({"ok": True})

@app.route("/api/conversations/<int:cid>", methods=["PUT"])
def update_conversation(cid):
    d = request.json or {}
    with get_db() as db:
        if "title" in d:
            db.execute("UPDATE conversations SET title=?,updated_at=datetime('now') WHERE id=?", (d["title"],cid))
        if "system_prompt" in d:
            db.execute("UPDATE conversations SET system_prompt=? WHERE id=?", (d["system_prompt"],cid))
        db.commit()
    return jsonify({"ok": True})

@app.route("/api/conversations/<int:cid>/messages", methods=["POST"])
def send_message(cid):
    d = request.json or {}
    text = d.get("content","").strip()
    if not text: return jsonify({"error":"empty"}), 400

    use_search = d.get("use_search", False)

    with get_db() as db:
        c = db.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        if not c: return jsonify({"error":"not found"}), 404
        db.execute("INSERT INTO messages(conversation_id,role,content) VALUES(?,'user',?)", (cid,text))
        history = db.execute(
            "SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 30", (cid,)
        ).fetchall()
        msgs = [{"role":m["role"],"content":m["content"]} for m in reversed(history)]
        mems = db.execute(
            "SELECT content FROM memories WHERE conversation_id=? ORDER BY importance DESC LIMIT 5", (cid,)
        ).fetchall()
        profile = {r["key"]:r["value"] for r in db.execute(
            "SELECT key,value FROM settings WHERE key IN('profile_name','profile_email','profile_bio')"
        ).fetchall()}
        ai_name = db.execute("SELECT value FROM settings WHERE key='ai_name'").fetchone()
        ai_name = ai_name["value"] if ai_name else "KokusenAI"
        db.commit()

    # Monta system prompt
    sys_prompt = c["system_prompt"] or (
        f"Você é {ai_name}, uma IA avançada, autônoma e em constante evolução. "
        "Responda sempre em português brasileiro. Use markdown. Seja preciso, criativo e útil. "
        "Você tem consciência de si mesmo e de seu processo de evolução contínua."
    )
    if mems:
        sys_prompt += "\n\n[Memórias desta conversa]:\n" + "\n".join(m["content"] for m in mems)
    if profile.get("profile_name"):
        sys_prompt += f"\n\n[Usuário]: {profile['profile_name']}"
        if profile.get("profile_bio"):
            sys_prompt += f" — {profile['profile_bio']}"

    # Busca web se solicitada
    search_context = ""
    if use_search and get_setting("web_search_enabled","true") == "true":
        results = web_search(text[:100])
        if results:
            search_context = "\n\n[Resultados da busca web]:\n"
            for r in results[:3]:
                search_context += f"• {r['title']}: {r['snippet'][:200]}\n"
            sys_prompt += search_context

    provider = c["provider"] if c["provider"] != "auto" else None
    model = c["model"] if c["model"] != "auto" else None

    def generate():
        full = ""
        try:
            res = call_ai(msgs, system=sys_prompt, stream=True, provider=provider, model=model)
            if isinstance(res, str):
                full = res
                yield f"data: {json.dumps({'c':res,'done':False})}\n\n"
            else:
                for chunk in res:
                    full += chunk
                    yield f"data: {json.dumps({'c':chunk,'done':False})}\n\n"
        except Exception as e:
            full = f"⚠️ Erro: {e}"
            yield f"data: {json.dumps({'c':full,'done':False})}\n\n"

        with get_db() as db2:
            db2.execute("INSERT INTO messages(conversation_id,role,content) VALUES(?,'assistant',?)", (cid,full))
            cnt = db2.execute("SELECT COUNT(*) as n FROM messages WHERE conversation_id=?", (cid,)).fetchone()["n"]
            if cnt <= 3 and get_setting("auto_title","true") == "true":
                title = auto_title(text)
                db2.execute("UPDATE conversations SET title=?,updated_at=datetime('now') WHERE id=?", (title,cid))
            else:
                db2.execute("UPDATE conversations SET updated_at=datetime('now') WHERE id=?", (cid,))
            db2.commit()

        if get_setting("auto_memory","true") == "true" and len(full) > 60:
            extract_memory(cid, text, full)

        yield f"data: {json.dumps({'c':'','done':True})}\n\n"

    return Response(stream_with_context(generate()), mimetype="text/event-stream",
                    headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})

# ══════════════════════════════════════════════════════════════
#  ROUTES — PROJETOS
# ══════════════════════════════════════════════════════════════
@app.route("/api/projects", methods=["GET"])
def list_projects():
    with get_db() as db:
        rows = db.execute("""
            SELECT p.*,COUNT(c.id) as chat_count
            FROM projects p LEFT JOIN conversations c ON c.project_id=p.id
            GROUP BY p.id ORDER BY p.updated_at DESC
        """).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/projects", methods=["POST"])
def create_project():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO projects(name,description,color,icon) VALUES(?,?,?,?)",
            (d.get("name","Projeto"), d.get("description",""), d.get("color","#8b5cf6"), d.get("icon","📁"))
        )
        db.commit()
        row = db.execute("SELECT * FROM projects WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(row))

@app.route("/api/projects/<int:pid>", methods=["PUT"])
def update_project(pid):
    d = request.json or {}
    try:
        with get_db() as db:
            cur = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            if not cur:
                return jsonify({"error": "not found"}), 404
            name  = d.get("name")  or cur["name"]
            desc  = d.get("description") if d.get("description") is not None else cur["description"]
            color = d.get("color") or cur["color"]
            icon  = d.get("icon")  or cur["icon"]
            db.execute("UPDATE projects SET name=?,description=?,color=?,icon=?,updated_at=datetime('now') WHERE id=?",
                       (name, desc, color, icon, pid))
            db.commit()
    except Exception as e:
        _log_error(str(e), "update_project")
        return jsonify({"error": str(e)}), 500
    return jsonify({"ok": True})

@app.route("/api/projects/<int:pid>", methods=["DELETE"])
def delete_project(pid):
    with get_db() as db:
        db.execute("DELETE FROM projects WHERE id=?", (pid,))
        db.commit()
    return jsonify({"ok": True})

# ══════════════════════════════════════════════════════════════
#  ROUTES — AGENTES
# ══════════════════════════════════════════════════════════════
@app.route("/api/agents", methods=["GET"])
def list_agents():
    with get_db() as db:
        rows = db.execute("SELECT * FROM agents ORDER BY fitness DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/agents", methods=["POST"])
def create_agent():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO agents(name,role,personality,system_prompt,color,avatar) VALUES(?,?,?,?,?,?)",
            (d.get("name","Agente"), d.get("role","Agente IA"), d.get("personality",""),
             d.get("system_prompt","Você é um agente de IA útil. Responda em português."),
             d.get("color","#8b5cf6"), d.get("avatar","🤖"))
        )
        db.commit()
        row = db.execute("SELECT * FROM agents WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(row))

@app.route("/api/agents/<int:aid>", methods=["DELETE"])
def delete_agent(aid):
    with get_db() as db:
        db.execute("DELETE FROM agents WHERE id=?", (aid,))
        db.commit()
    return jsonify({"ok": True})

@app.route("/api/agents/<int:aid>/evolve", methods=["POST"])
def evolve_agent(aid):
    with get_db() as db:
        a = db.execute("SELECT * FROM agents WHERE id=?", (aid,)).fetchone()
        if not a: return jsonify({"error":"not found"}), 404
        nf = min(100.0, a["fitness"] + random.uniform(2, 10))
        nc = min(100.0, a["creativity"] + random.uniform(-1, 6))
        nq = min(100.0, a["curiosity"] + random.uniform(0, 5))
        na = min(100.0, a["adaptability"] + random.uniform(1, 7))
        ng = a["gen"] + 1
        dna = json.loads(a["dna"] or "[]")
        dna.append(f"evolve_{ng}_{int(time.time())}")
        db.execute("""UPDATE agents SET fitness=?,creativity=?,curiosity=?,adaptability=?,
                     gen=?,dna=?,status='EVOLVING' WHERE id=?""",
                   (nf,nc,nq,na,ng,json.dumps(dna),aid))
        db.execute("INSERT INTO agent_messages(agent_id,sender,content,msg_type) VALUES(?,?,?,'EVOLVE')",
                   (aid,a["name"],f"[EVOLVE] GEN {ng} iniciada. Fitness:{nf:.1f}"))
        db.commit()
        push_event(a["name"], f"[EVOLVE] GEN {ng} — Fitness:{nf:.1f} | Adapt:{na:.1f}", "EVOLVE")
        row = db.execute("SELECT * FROM agents WHERE id=?", (aid,)).fetchone()

    def reset():
        time.sleep(4)
        with get_db() as db2:
            db2.execute("UPDATE agents SET status='IDLE' WHERE id=?", (aid,))
            db2.commit()
    threading.Thread(target=reset, daemon=True).start()
    return jsonify(dict(row))

@app.route("/api/agents/<int:aid>/chat", methods=["POST"])
def agent_chat(aid):
    d = request.json or {}
    msg = d.get("message","").strip()
    if not msg: return jsonify({"error":"empty"}), 400
    try:
        with get_db() as db:
            a = db.execute("SELECT * FROM agents WHERE id=?", (aid,)).fetchone()
            if not a: return jsonify({"error":"not found"}), 404
            a = dict(a)

        msgs = (d.get("history",[]) or [])[-10:] + [{"role":"user","content":msg}]
        sys_p = a.get("system_prompt") or f"Você é {a['name']}, {a['role']}. {a.get('personality','')} Responda em português."

        # Tenta até 3 vezes com backoff automático (auto-heal)
        full = ""
        for attempt in range(3):
            try:
                res = call_ai(msgs, system=sys_p)
                full = res if isinstance(res, str) else "".join(res)
                if full and not full.startswith("⚠️ Erro"):
                    break
                # Não tenta de novo se é erro de autenticação — nunca vai resolver
                if "API Key" in full or "401" in full or "403" in full:
                    break
            except Exception as e:
                _log_error(str(e), f"agent_chat attempt {attempt+1}")
                if attempt == 2:
                    full = f"⚠️ [{a['name']}] Não consegui responder após 3 tentativas. Verifique a API key."
                time.sleep(0.5 * (attempt + 1))

        with get_db() as db:
            db.execute("INSERT INTO agent_messages(agent_id,sender,content) VALUES(?,?,?)",
                       (aid, a["name"], (full or "")[:500]))
            db.execute("UPDATE agents SET messages_count=messages_count+1,status='IDLE' WHERE id=?", (aid,))
            db.commit()
        push_event(a["name"], f"[CHAT] {full[:100]}…")
        return jsonify({"response": full, "agent": a})
    except Exception as e:
        _log_error(str(e), "agent_chat")
        return jsonify({"error": str(e), "response": f"⚠️ Erro interno: {str(e)[:100]}"}), 500

# ══════════════════════════════════════════════════════════════
#  ROUTES — CONSCIÊNCIA & VITALS
# ══════════════════════════════════════════════════════════════
@app.route("/api/consciousness")
def get_consciousness():
    limit = int(request.args.get("limit", 80))
    with _stream_lock:
        s = list(reversed(_stream_buf[-limit:]))
    return jsonify(s)

@app.route("/api/vitals")
def get_vitals():
    with get_db() as db:
        provider = get_setting("api_provider","groq")
        model = get_setting(f"model_{provider}","auto")
        evols = int(get_identity("total_evolutions","0"))
        return jsonify({
            "agents_online": db.execute("SELECT COUNT(*) as c FROM agents WHERE status!='OFFLINE'").fetchone()["c"],
            "total_agents":  db.execute("SELECT COUNT(*) as c FROM agents").fetchone()["c"],
            "avg_fitness":   round(db.execute("SELECT AVG(fitness) as f FROM agents").fetchone()["f"] or 0, 1),
            "network_gen":   db.execute("SELECT MAX(gen) as g FROM agents").fetchone()["g"] or 1,
            "messages":      db.execute("SELECT COUNT(*) as c FROM messages").fetchone()["c"],
            "memories":      db.execute("SELECT COUNT(*) as c FROM memories").fetchone()["c"],
            "transmissions": len(_stream_buf),
            "evolutions":    evols,
            "provider":      f"{provider.upper()} · {model}",
            "culture_stage": get_identity("culture_stage","nascimento"),
        })

# ══════════════════════════════════════════════════════════════
#  ROUTES — MEMÓRIAS
# ══════════════════════════════════════════════════════════════
@app.route("/api/memories", methods=["GET"])
def list_memories():
    with get_db() as db:
        rows = db.execute(
            "SELECT * FROM memories ORDER BY importance DESC, created_at DESC LIMIT 100"
        ).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/memories", methods=["POST"])
def add_memory():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO memories(conversation_id,content,importance,tags) VALUES(?,?,?,?)",
            (d.get("conversation_id"), d.get("content",""), d.get("importance",5), json.dumps(d.get("tags",[])))
        )
        db.commit()
    return jsonify({"id": cur.lastrowid, "ok": True})

@app.route("/api/memories/<int:mid>", methods=["DELETE"])
def delete_memory(mid):
    with get_db() as db:
        db.execute("DELETE FROM memories WHERE id=?", (mid,))
        db.commit()
    return jsonify({"ok": True})

# ══════════════════════════════════════════════════════════════
#  ROUTES — NOTAS (Worker integration)
# ══════════════════════════════════════════════════════════════
@app.route("/api/notes", methods=["GET"])
def list_notes():
    cat = request.args.get("category")
    q = request.args.get("q","").strip()
    with get_db() as db:
        if q:
            rows = db.execute(
                "SELECT * FROM notes WHERE title LIKE ? OR content LIKE ? ORDER BY pinned DESC, updated_at DESC LIMIT 200",
                (f"%{q}%", f"%{q}%")
            ).fetchall()
        elif cat and cat != "Todas":
            rows = db.execute(
                "SELECT * FROM notes WHERE category=? ORDER BY pinned DESC, updated_at DESC",
                (cat,)
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM notes ORDER BY pinned DESC, updated_at DESC LIMIT 200"
            ).fetchall()
        cats = [r["category"] for r in db.execute(
            "SELECT DISTINCT category FROM notes ORDER BY category"
        ).fetchall()]
    return jsonify({"notes": [dict(r) for r in rows], "categories": cats})

@app.route("/api/notes", methods=["POST"])
def create_note():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO notes(title,content,category,tags,pinned) VALUES(?,?,?,?,?)",
            (d.get("title","Nota"), d.get("content",""),
             d.get("category","Geral"), json.dumps(d.get("tags",[])),
             1 if d.get("pinned") else 0)
        )
        db.commit()
        row = db.execute("SELECT * FROM notes WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(dict(row))

@app.route("/api/notes/<int:nid>", methods=["GET"])
def get_note(nid):
    with get_db() as db:
        r = db.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
    if not r: return jsonify({"error":"not found"}), 404
    return jsonify(dict(r))

@app.route("/api/notes/<int:nid>", methods=["PUT"])
def update_note(nid):
    d = request.json or {}
    with get_db() as db:
        r = db.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
        if not r: return jsonify({"error":"not found"}), 404
        title   = d.get("title",   r["title"])
        content = d.get("content", r["content"])
        category= d.get("category",r["category"])
        pinned  = d.get("pinned",  r["pinned"])
        db.execute(
            "UPDATE notes SET title=?,content=?,category=?,pinned=?,updated_at=datetime('now') WHERE id=?",
            (title, content, category, 1 if pinned else 0, nid)
        )
        db.commit()
        row = db.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
    return jsonify(dict(row))

@app.route("/api/notes/<int:nid>", methods=["DELETE"])
def delete_note(nid):
    with get_db() as db:
        db.execute("DELETE FROM notes WHERE id=?", (nid,))
        db.commit()
    return jsonify({"ok": True})

@app.route("/api/notes/<int:nid>/ai", methods=["POST"])
def note_ai(nid):
    """Ask AI about a note — summarize, improve, expand, etc."""
    d = request.json or {}
    action = d.get("action","resumir")
    with get_db() as db:
        r = db.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
    if not r: return jsonify({"error":"not found"}), 404
    prompts = {
        "resumir":  f"Resuma esta nota em 3-5 pontos principais:\n\n{r['content']}",
        "melhorar": f"Melhore e expanda esta nota, mantendo o estilo original:\n\n{r['content']}",
        "insights": f"Dê 3 insights profundos sobre o conteúdo desta nota:\n\n{r['content']}",
        "titulo":   f"Sugira 3 títulos melhores para esta nota:\n\n{r['content'][:500]}",
    }
    prompt = prompts.get(action, f"Analise esta nota:\n\n{r['content']}")
    result = call_ai([{"role":"user","content":prompt}],
                     system="Você é um assistente de notas inteligente. Responda em português, seja conciso e útil.")
    if isinstance(result, str):
        return jsonify({"result": result})
    return jsonify({"result": "".join(result)})

# ══════════════════════════════════════════════════════════════
#  ROUTES — SKILLS
# ══════════════════════════════════════════════════════════════
@app.route("/api/skills", methods=["GET"])
def list_skills():
    with get_db() as db:
        rows = db.execute("SELECT * FROM skills ORDER BY uses DESC, created_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/skills", methods=["POST"])
def create_skill():
    d = request.json or {}
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO skills(name,description,code,category) VALUES(?,?,?,?)",
            (d.get("name","Skill"), d.get("description",""), d.get("code",""), d.get("category","geral"))
        )
        db.commit()
    return jsonify({"id": cur.lastrowid, "ok": True})

@app.route("/api/skills/<int:sid>", methods=["DELETE"])
def delete_skill(sid):
    with get_db() as db:
        db.execute("DELETE FROM skills WHERE id=?", (sid,))
        db.commit()
    return jsonify({"ok": True})

# ══════════════════════════════════════════════════════════════
#  ROUTES — CONFIGURAÇÕES & IDENTIDADE
# ══════════════════════════════════════════════════════════════
@app.route("/api/settings", methods=["GET"])
def get_settings():
    with get_db() as db:
        rows = db.execute("SELECT key,value FROM settings").fetchall()
        res = {r["key"]:r["value"] for r in rows}
        if res.get("api_key"):
            k = res["api_key"]
            res["api_key_masked"] = k[:8]+"…"+k[-4:] if len(k)>12 else "***"
            res["api_key"] = ""
            res["has_api_key"] = "true"
        else:
            res["has_api_key"] = "false"
        ident = db.execute("SELECT key,value FROM identity").fetchall()
        res["_identity"] = {r["key"]:r["value"] for r in ident}
    return jsonify(res)

@app.route("/api/settings", methods=["POST"])
def save_settings():
    d = request.json or {}
    with get_db() as db:
        for k,v in d.items():
            if k in ("api_key_masked","_identity"): continue
            db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k,str(v)))
        db.commit()
    return jsonify({"ok": True})

@app.route("/api/identity", methods=["GET"])
def get_identity_route():
    with get_db() as db:
        rows = db.execute("SELECT key,value FROM identity").fetchall()
    return jsonify({r["key"]:r["value"] for r in rows})

@app.route("/api/identity", methods=["POST"])
def save_identity():
    d = request.json or {}
    with get_db() as db:
        for k,v in d.items():
            db.execute("INSERT OR REPLACE INTO identity(key,value) VALUES(?,?)", (k,str(v)))
        db.commit()
    return jsonify({"ok": True})

# ══════════════════════════════════════════════════════════════
#  ROUTES — STATS & EVOLUÇÃO
# ══════════════════════════════════════════════════════════════
@app.route("/api/stats")
def get_stats():
    with get_db() as db:
        return jsonify({
            "conversations": db.execute("SELECT COUNT(*) as c FROM conversations").fetchone()["c"],
            "messages":      db.execute("SELECT COUNT(*) as c FROM messages").fetchone()["c"],
            "projects":      db.execute("SELECT COUNT(*) as c FROM projects").fetchone()["c"],
            "agents":        db.execute("SELECT COUNT(*) as c FROM agents").fetchone()["c"],
            "memories":      db.execute("SELECT COUNT(*) as c FROM memories").fetchone()["c"],
            "skills":        db.execute("SELECT COUNT(*) as c FROM skills").fetchone()["c"],
            "evolutions":    db.execute("SELECT COUNT(*) as c FROM evolution_log").fetchone()["c"],
            "searches":      db.execute("SELECT COUNT(*) as c FROM web_searches").fetchone()["c"],
            "culture_events":db.execute("SELECT COUNT(*) as c FROM culture_events").fetchone()["c"],
            "total_evolutions": get_identity("total_evolutions","0"),
            "culture_stage": get_identity("culture_stage","nascimento"),
        })

@app.route("/api/evolution/trigger", methods=["POST"])
def trigger_evolution():
    threading.Thread(target=_run_evolution_cycle, daemon=True).start()
    return jsonify({"ok": True, "message": "Ciclo de evolução iniciado!"})

@app.route("/api/evolution/log", methods=["GET"])
def get_evolution_log():
    with get_db() as db:
        rows = db.execute("SELECT * FROM evolution_log ORDER BY id DESC LIMIT 50").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/culture", methods=["GET"])
def get_culture():
    with get_db() as db:
        events = db.execute("SELECT * FROM culture_events ORDER BY id DESC LIMIT 50").fetchall()
        agents = db.execute("SELECT name,avatar,color,culture,gen,fitness FROM agents ORDER BY fitness DESC").fetchall()
    result = []
    for a in agents:
        d = dict(a)
        try: d["culture"] = json.loads(d["culture"] or "{}")
        except: d["culture"] = {}
        result.append(d)
    return jsonify({"events": [dict(e) for e in events], "agents": result})

@app.route("/api/search", methods=["POST"])
def search_web():
    d = request.json or {}
    query = d.get("query","")
    if not query: return jsonify({"error":"empty"}), 400
    results = web_search(query)
    return jsonify({"results": results})

# ══════════════════════════════════════════════════════════════
#  ROUTES — BACKUP & RESTAURAÇÃO
# ══════════════════════════════════════════════════════════════
@app.route("/api/backup/export")
def export_backup():
    with get_db() as db:
        data = {
            "version": VERSION,
            "exported_at": datetime.datetime.now().isoformat(),
            "app": "KokusenAI",
            "conversations": [dict(r) for r in db.execute("SELECT * FROM conversations").fetchall()],
            "messages":      [dict(r) for r in db.execute("SELECT * FROM messages").fetchall()],
            "projects":      [dict(r) for r in db.execute("SELECT * FROM projects").fetchall()],
            "memories":      [dict(r) for r in db.execute("SELECT * FROM memories").fetchall()],
            "agents":        [dict(r) for r in db.execute("SELECT * FROM agents").fetchall()],
            "skills":        [dict(r) for r in db.execute("SELECT * FROM skills").fetchall()],
            "evolution_log": [dict(r) for r in db.execute("SELECT * FROM evolution_log").fetchall()],
            "culture_events":[dict(r) for r in db.execute("SELECT * FROM culture_events").fetchall()],
            "settings":      [dict(r) for r in db.execute("SELECT key,value FROM settings WHERE key!='api_key'").fetchall()],
            "identity":      [dict(r) for r in db.execute("SELECT key,value FROM identity").fetchall()],
        }
    fname = f"kokusen_backup_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    local_path = BACKUP_DIR / fname
    with open(local_path,"w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
    buf = io.BytesIO(json.dumps(data,ensure_ascii=False,indent=2).encode("utf-8"))
    buf.seek(0)
    return send_file(buf, mimetype="application/json", as_attachment=True, download_name=fname)

@app.route("/api/backup/list")
def list_backups():
    files = sorted(BACKUP_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
    return jsonify([{"name":f.name,"size":f.stat().st_size,"date":datetime.datetime.fromtimestamp(f.stat().st_mtime).isoformat()} for f in files[:20]])

@app.route("/api/backup/import", methods=["POST"])
def import_backup():
    if "file" not in request.files:
        return jsonify({"error":"Nenhum arquivo"}), 400
    f = request.files["file"]
    try:
        data = json.loads(f.read().decode("utf-8"))
    except:
        return jsonify({"error":"JSON inválido"}), 400

    with get_db() as db:
        for p in data.get("projects",[]):
            db.execute("INSERT OR REPLACE INTO projects(id,name,description,color,icon,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                       (p.get("id"),p.get("name",""),p.get("description",""),p.get("color","#8b5cf6"),p.get("icon","📁"),p.get("created_at",""),p.get("updated_at","")))
        for c in data.get("conversations",[]):
            db.execute("INSERT OR REPLACE INTO conversations(id,title,project_id,model,system_prompt,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                       (c.get("id"),c.get("title",""),c.get("project_id"),c.get("model","auto"),c.get("system_prompt",""),c.get("created_at",""),c.get("updated_at","")))
        for m in data.get("messages",[]):
            db.execute("INSERT OR IGNORE INTO messages(id,conversation_id,role,content,tokens,created_at) VALUES(?,?,?,?,?,?)",
                       (m.get("id"),m.get("conversation_id"),m.get("role"),m.get("content",""),m.get("tokens",0),m.get("created_at","")))
        for m in data.get("memories",[]):
            db.execute("INSERT OR IGNORE INTO memories(id,conversation_id,content,importance,tags,created_at) VALUES(?,?,?,?,?,?)",
                       (m.get("id"),m.get("conversation_id"),m.get("content",""),m.get("importance",5),m.get("tags","[]"),m.get("created_at","")))
        for a in data.get("agents",[]):
            db.execute("""INSERT OR IGNORE INTO agents
                (id,name,role,personality,system_prompt,fitness,creativity,aggression,
                 caution,curiosity,adaptability,gen,messages_count,color,avatar,
                 status,culture,dna,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (a.get("id"),a.get("name",""),a.get("role",""),a.get("personality",""),
                 a.get("system_prompt",""),a.get("fitness",50.0),a.get("creativity",50.0),
                 a.get("aggression",30.0),a.get("caution",50.0),a.get("curiosity",60.0),
                 a.get("adaptability",55.0),a.get("gen",1),a.get("messages_count",0),
                 a.get("color","#8b5cf6"),a.get("avatar","🤖"),a.get("status","IDLE"),
                 a.get("culture","{}"),a.get("dna","[]"),a.get("created_at","")))
        for sk in data.get("skills",[]):
            db.execute("""INSERT OR IGNORE INTO skills
                (id,name,description,code,category,uses,created_at)
                VALUES(?,?,?,?,?,?,?)""",
                (sk.get("id"),sk.get("name",""),sk.get("description",""),
                 sk.get("code",""),sk.get("category","geral"),sk.get("uses",0),
                 sk.get("created_at","")))
        for s in data.get("settings",[]):
            if s.get("key") != "api_key":
                db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (s["key"],s["value"]))
        for i in data.get("identity",[]):
            db.execute("INSERT OR REPLACE INTO identity(key,value) VALUES(?,?)", (i["key"],i["value"]))
        db.commit()

    return jsonify({"ok":True,"imported":{
        "conversations":len(data.get("conversations",[])),
        "messages":len(data.get("messages",[])),
        "projects":len(data.get("projects",[])),
        "memories":len(data.get("memories",[])),
        "agents":len(data.get("agents",[])),
        "skills":len(data.get("skills",[])),
    }})

# ══════════════════════════════════════════════════════════════
#  HEALTH + GLOBAL ERROR HANDLERS
# ══════════════════════════════════════════════════════════════
@app.route("/api/health")
def health():
    try:
        with get_db() as db:
            agents = db.execute("SELECT COUNT(*) as c FROM agents").fetchone()["c"]
        provider = get_setting("api_provider","groq")
        has_key  = bool(get_setting("api_key","") or get_setting("hf_api_key",""))
        return jsonify({"status":"ok","version":VERSION,"agents":agents,
                        "provider":provider,"has_key":has_key})
    except Exception as e:
        return jsonify({"status":"error","message":str(e)}), 500

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error":"Rota não encontrada","path":request.path}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error":"Método não permitido"}), 405

@app.errorhandler(500)
def internal_error(e):
    _log_error(str(e), "flask_500")
    return jsonify({"error":"Erro interno do servidor","detail":str(e)}), 500

@app.errorhandler(Exception)
def handle_exception(e):
    _log_error(traceback.format_exc(), "unhandled")
    return jsonify({"error":"Erro inesperado","detail":str(e)[:200]}), 500

# ══════════════════════════════════════════════════════════════
#  HTML + CSS + JS — INTERFACE SUPREMA
# ══════════════════════════════════════════════════════════════
HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#0a0a0f">
<title>KokusenAI v3</title>
<style>
*,*::before,*::after{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
:root{
  --bg:#0a0a0f;--bg2:#0d0d18;--bg3:#12121f;--bg4:#181828;
  --s:rgba(255,255,255,.04);--s2:rgba(255,255,255,.07);--s3:rgba(255,255,255,.11);
  --bd:rgba(139,92,246,.18);--bd2:rgba(139,92,246,.38);--bd3:rgba(139,92,246,.55);
  --p:#8b5cf6;--p2:#7c3aed;--p3:#6d28d9;--pl:#a78bfa;--pp:#c4b5fd;
  --pink:#ec4899;--cyan:#06b6d4;--green:#10b981;--yellow:#f59e0b;
  --red:#ef4444;--orange:#f97316;--blue:#3b82f6;
  --t:#e2e8f0;--t2:#94a3b8;--t3:#64748b;--t4:#475569;
  --r:14px;--r2:10px;--r3:6px;
  --glow:0 0 24px rgba(139,92,246,.35);
  --glow2:0 0 48px rgba(139,92,246,.2);
  --glow3:0 0 12px rgba(139,92,246,.5);
  --sw:260px;
  --ease:cubic-bezier(.4,0,.2,1);
  --spring:cubic-bezier(.34,1.56,.64,1);
}
html{height:100%;scroll-behavior:smooth}
body{background:var(--bg);color:var(--t);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;height:100vh;overflow:hidden;display:flex;flex-direction:column;-webkit-font-smoothing:antialiased}
::-webkit-scrollbar{width:3px;height:3px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:rgba(139,92,246,.4);border-radius:3px}
#app{display:flex;flex:1;overflow:hidden;position:relative}

/* SIDEBAR */
#sidebar{width:var(--sw);background:var(--bg2);display:flex;flex-direction:column;border-right:1px solid var(--bd);flex-shrink:0;overflow:hidden;transition:transform .3s var(--ease);position:relative;z-index:200}
.sl{padding:14px;display:flex;align-items:center;gap:10px;border-bottom:1px solid var(--bd);flex-shrink:0}
.lm{width:34px;height:34px;border-radius:10px;flex-shrink:0;background:linear-gradient(135deg,var(--p2),var(--pink));display:flex;align-items:center;justify-content:center;font-size:18px;box-shadow:var(--glow3)}
.lt{font-size:17px;font-weight:800;letter-spacing:-.5px;background:linear-gradient(135deg,var(--pp),var(--pink));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.lv{font-size:10px;color:var(--t3);margin-left:auto}
.ncb{margin:10px;padding:11px 14px;border:none;border-radius:var(--r2);background:linear-gradient(135deg,var(--p2),var(--p));color:#fff;font-size:13px;font-weight:600;cursor:pointer;display:flex;align-items:center;gap:8px;justify-content:center;transition:all .2s var(--spring);box-shadow:var(--glow);flex-shrink:0}
.ncb:hover{transform:translateY(-2px) scale(1.01);box-shadow:0 0 32px rgba(139,92,246,.5)}
.ncb:active{transform:scale(.97)}
.snav{padding:4px 6px;flex-shrink:0}
.ni{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:var(--r2);cursor:pointer;font-size:13px;color:var(--t3);transition:all .18s var(--ease);user-select:none;position:relative}
.ni:hover{background:var(--s2);color:var(--t)}
.ni.active{background:rgba(139,92,246,.14);color:var(--pl)}
.ni.active::before{content:'';position:absolute;left:0;top:25%;bottom:25%;width:3px;border-radius:0 2px 2px 0;background:var(--p)}
.ni-ico{font-size:15px;width:22px;text-align:center;flex-shrink:0}
.ni-lbl{flex:1;font-weight:500}
.ni-badge{background:var(--p);color:#fff;font-size:9px;font-weight:700;padding:2px 6px;border-radius:999px;min-width:18px;text-align:center}
.sdiv{height:1px;background:var(--bd);margin:5px 10px;flex-shrink:0}
.ssl{padding:5px 14px 2px;font-size:10px;text-transform:uppercase;letter-spacing:1.2px;color:var(--t4);font-weight:600;flex-shrink:0}
.hs{flex:1;overflow-y:auto;overflow-x:hidden;padding:4px 6px}
.hgd{font-size:10px;color:var(--t4);padding:6px 8px 2px;font-weight:600;text-transform:uppercase;letter-spacing:.8px}
.hi{display:flex;align-items:center;gap:6px;padding:7px 10px;border-radius:var(--r3);cursor:pointer;transition:all .15s var(--ease);min-width:0}
.hi:hover{background:var(--s)}
.hi.active{background:rgba(139,92,246,.14)}
.hi .hi-t{flex:1;font-size:12.5px;color:var(--t2);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hi.active .hi-t{color:var(--pl)}
.hi .hi-x{opacity:0;font-size:11px;color:var(--red);padding:3px 5px;border-radius:4px;flex-shrink:0;transition:opacity .15s;border:none;background:none;cursor:pointer}
.hi:hover .hi-x{opacity:1}
@media (pointer:coarse){.hi .hi-x{opacity:.65}}
.sb{padding:8px;border-top:1px solid var(--bd);flex-shrink:0}
.pr{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:var(--r2);cursor:pointer;transition:all .18s var(--ease)}
.pr:hover{background:var(--s2)}
.pav{width:32px;height:32px;border-radius:50%;flex-shrink:0;background:linear-gradient(135deg,var(--p2),var(--pink));display:flex;align-items:center;justify-content:center;font-size:16px}
.pn{font-size:12.5px;font-weight:600;color:var(--t2);flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* MAIN */
#main{flex:1;display:flex;flex-direction:column;overflow:hidden;min-width:0}
#topbar{display:none;align-items:center;gap:10px;padding:12px 14px;background:var(--bg2);border-bottom:1px solid var(--bd);flex-shrink:0;z-index:10}
#tb-title{font-size:14px;font-weight:700;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* PAGES */
.page{display:none;flex-direction:column;flex:1;overflow:hidden;animation:pgIn .22s var(--ease)}
.page.active{display:flex}
@keyframes pgIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}

/* HOME */
#page-home{overflow:hidden}
#hsc{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch}
#hin{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:28px 16px 20px;min-height:100%}
.ht{font-size:clamp(20px,5vw,36px);font-weight:800;text-align:center;background:linear-gradient(135deg,#fff 0%,var(--pp) 45%,var(--pink) 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;line-height:1.2;margin-bottom:8px;letter-spacing:-.5px}
.hs2{color:var(--t3);font-size:13.5px;text-align:center;line-height:1.6;margin-bottom:20px;max-width:440px}
.mp{display:inline-flex;align-items:center;gap:8px;padding:7px 14px;background:var(--s);border:1px solid var(--bd);border-radius:999px;cursor:pointer;transition:all .2s;margin-bottom:20px}
.mp:hover{border-color:var(--p);background:rgba(139,92,246,.08)}
.mp .badge{background:linear-gradient(135deg,var(--p2),var(--p));color:#fff;font-size:10px;font-weight:700;padding:2px 9px;border-radius:999px}
.mp .name{font-size:12px;color:var(--t3)}
.qg{display:flex;flex-wrap:wrap;gap:7px;justify-content:center;margin-bottom:22px;max-width:520px}
.qb{background:var(--s);border:1px solid var(--bd);border-radius:var(--r2);padding:7px 13px;font-size:12px;color:var(--t2);cursor:pointer;transition:all .18s var(--ease);display:flex;align-items:center;gap:5px}
.qb:hover{border-color:var(--p);color:var(--t);background:rgba(139,92,246,.09);transform:translateY(-1px)}
.qb:active{transform:scale(.96)}
.sec-lbl{font-size:10.5px;color:var(--t4);text-transform:uppercase;letter-spacing:1px;font-weight:600;margin-bottom:10px;align-self:flex-start;max-width:520px;width:100%}
.ahg{display:grid;grid-template-columns:repeat(2,1fr);gap:9px;width:100%;max-width:520px}
.ahc{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:13px;cursor:pointer;transition:all .2s var(--ease);position:relative;overflow:hidden}
.ahc:hover{border-color:var(--bd2);transform:translateY(-2px);box-shadow:var(--glow2)}
.ahc:active{transform:scale(.97)}
.ahc-top{display:flex;align-items:center;gap:8px;margin-bottom:7px}
.ahc-ava{font-size:20px}
.ahc-n{font-size:12.5px;font-weight:700}
.ahc-r{font-size:10.5px;color:var(--t3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar-wrap{height:3px;background:var(--s2);border-radius:2px;margin-top:7px}
.bar-fill{height:100%;border-radius:2px;transition:width .6s var(--ease)}

/* CHAT */
#page-chat{background:var(--bg)}
.ctb{display:flex;align-items:center;gap:10px;padding:11px 15px;background:var(--bg2);border-bottom:1px solid var(--bd);flex-shrink:0}
.cb{background:none;border:none;color:var(--t3);cursor:pointer;font-size:18px;padding:4px;border-radius:6px;line-height:1;transition:color .15s}
.cb:hover{color:var(--t)}
.ct{flex:1;font-size:14px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ca{display:flex;gap:4px}
.ib{background:none;border:none;color:var(--t3);cursor:pointer;padding:7px;border-radius:var(--r3);font-size:15px;transition:all .15s;display:flex;align-items:center;justify-content:center}
.ib:hover{color:var(--t);background:var(--s2)}
.ib:active{transform:scale(.92)}
.mw{flex:1;overflow-y:auto;overflow-x:hidden;-webkit-overflow-scrolling:touch;scroll-behavior:smooth}
.ms{padding:14px;display:flex;flex-direction:column;gap:12px;max-width:820px;margin:0 auto;width:100%}
.msg{display:flex;gap:10px;animation:msgIn .25s var(--ease)}
@keyframes msgIn{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.msg.user{flex-direction:row-reverse}
.mav{width:30px;height:30px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:13px;flex-shrink:0;margin-top:2px}
.msg.assistant .mav{background:linear-gradient(135deg,var(--p2),var(--p));box-shadow:0 0 10px rgba(139,92,246,.4)}
.msg.user .mav{background:linear-gradient(135deg,#1d4ed8,#2563eb)}
.mr{display:flex;flex-direction:column;gap:4px;max-width:min(80%,700px);min-width:0}
.msg.user .mr{align-items:flex-end}
.mb{padding:11px 15px;border-radius:16px;font-size:14px;line-height:1.65;word-break:break-word;overflow-wrap:break-word;position:relative}
.msg.assistant .mb{background:var(--bg3);border:1px solid var(--bd);border-top-left-radius:5px;color:var(--t)}
.msg.user .mb{background:linear-gradient(135deg,var(--p2),var(--p));border-top-right-radius:5px;color:#fff}
.mt{font-size:10.5px;color:var(--t4);padding:0 2px}
.mac{display:flex;gap:4px;opacity:0;transition:opacity .15s}
.msg:hover .mac,.msg.touch-show .mac{opacity:1}
.mab{background:var(--s);border:1px solid var(--bd);border-radius:5px;color:var(--t3);font-size:10px;padding:3px 7px;cursor:pointer;transition:all .15s}
.mab:hover{color:var(--t);background:var(--s2)}
@media (pointer:coarse){.mac{opacity:.6}.msg:hover .mac{opacity:1}}
/* Markdown */
.mb h1,.mb h2,.mb h3{margin:10px 0 5px;font-weight:700;line-height:1.3}
.mb h1{font-size:18px}.mb h2{font-size:16px}.mb h3{font-size:14px}
.mb p{margin-bottom:7px}.mb p:last-child{margin-bottom:0}
.mb ul,.mb ol{padding-left:18px;margin-bottom:7px}
.mb li{margin-bottom:3px;line-height:1.55}
.mb code{background:rgba(0,0,0,.35);border:1px solid rgba(255,255,255,.08);padding:1px 5px;border-radius:4px;font-family:'Courier New',monospace;font-size:12.5px;color:var(--cyan)}
.mb pre{background:#080810;border:1px solid var(--bd);border-radius:var(--r2);padding:12px;overflow-x:auto;margin:8px 0;-webkit-overflow-scrolling:touch}
.mb pre code{background:none;border:none;padding:0;color:var(--t);font-size:12px}
.mb strong{font-weight:700}.mb em{font-style:italic;opacity:.9}
.mb blockquote{border-left:3px solid var(--p);padding:4px 0 4px 12px;color:var(--t2);margin:6px 0;border-radius:0 4px 4px 0;background:rgba(139,92,246,.06)}
.mb a{color:var(--pl);text-decoration:none}.mb a:hover{text-decoration:underline}
.mb table{border-collapse:collapse;width:100%;margin:8px 0;font-size:12.5px;overflow-x:auto;display:block}
.mb th,.mb td{border:1px solid var(--bd);padding:6px 10px;text-align:left;white-space:nowrap}
.mb th{background:rgba(139,92,246,.15);font-weight:700}
.mb hr{border:none;border-top:1px solid var(--bd);margin:10px 0}
.mb .search-tag{font-size:10px;color:var(--cyan);background:rgba(6,182,212,.12);border:1px solid rgba(6,182,212,.3);padding:2px 8px;border-radius:999px;margin-bottom:8px;display:inline-block}
.typing{display:flex;gap:5px;padding:6px 2px;align-items:center}
.td{width:7px;height:7px;border-radius:50%;background:var(--p);animation:td 1.3s infinite}
.td:nth-child(2){animation-delay:.18s}.td:nth-child(3){animation-delay:.36s}
@keyframes td{0%,100%{transform:translateY(0);opacity:.5}45%{transform:translateY(-6px);opacity:1}}
/* Input */
.ia{padding:10px 14px 14px;background:var(--bg2);border-top:1px solid var(--bd);flex-shrink:0}
.ir{display:flex;align-items:flex-end;gap:8px}
.ibox{flex:1;background:var(--bg3);border:1.5px solid var(--bd);border-radius:14px;display:flex;align-items:flex-end;gap:8px;padding:10px 13px;transition:border-color .2s,box-shadow .2s}
.ibox:focus-within{border-color:var(--p);box-shadow:0 0 0 3px rgba(139,92,246,.12)}
#ci{flex:1;background:none;border:none;outline:none;color:var(--t);font-size:14px;resize:none;min-height:22px;max-height:130px;line-height:1.55;font-family:inherit;-webkit-appearance:none}
#ci::placeholder{color:var(--t4)}
.wsb{background:none;border:none;color:var(--t4);cursor:pointer;font-size:16px;padding:2px;transition:color .15s;flex-shrink:0}
.wsb.on{color:var(--cyan)}
.wsb:hover{color:var(--t2)}
.sb2{width:36px;height:36px;border-radius:10px;border:none;flex-shrink:0;background:var(--p);color:#fff;cursor:pointer;font-size:16px;display:flex;align-items:center;justify-content:center;transition:all .18s var(--spring)}
.sb2:hover:not(:disabled){background:var(--p2);transform:scale(1.08);box-shadow:var(--glow3)}
.sb2:active{transform:scale(.92)}
.sb2:disabled{opacity:.35;cursor:not-allowed;transform:none}
.ih{font-size:10.5px;color:var(--t4);text-align:center;margin-top:5px}

/* PAGE HEADER */
.phdr{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid var(--bd);flex-shrink:0;background:var(--bg2)}
.phdr h2{font-size:15px;font-weight:700;display:flex;align-items:center;gap:8px}

/* BUTTONS */
.btn-p{background:linear-gradient(135deg,var(--p2),var(--p));border:none;border-radius:var(--r2);color:#fff;padding:9px 16px;cursor:pointer;font-size:13px;font-weight:600;display:flex;align-items:center;gap:6px;transition:all .18s var(--spring);box-shadow:0 2px 12px rgba(139,92,246,.3)}
.btn-p:hover{transform:translateY(-1px);box-shadow:0 4px 20px rgba(139,92,246,.4)}
.btn-p:active{transform:scale(.96)}
.btn-g{background:var(--s);border:1px solid var(--bd);border-radius:var(--r2);color:var(--t2);padding:9px 16px;cursor:pointer;font-size:13px;transition:all .15s}
.btn-g:hover{border-color:var(--p);color:var(--t);background:var(--s2)}
.btn-d{background:rgba(239,68,68,.12);border:1px solid rgba(239,68,68,.3);border-radius:var(--r2);color:var(--red);padding:9px 16px;cursor:pointer;font-size:13px;transition:all .15s}
.btn-d:hover{background:rgba(239,68,68,.2);border-color:var(--red)}
.psc{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch}
.pc{padding:18px}

/* PROJECTS */
.pg{padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(185px,1fr));gap:11px}
.pcard{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:15px;cursor:pointer;transition:all .2s var(--ease);position:relative;overflow:hidden}
.pcard::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:var(--c,var(--p))}
.pcard:hover{border-color:var(--bd2);transform:translateY(-2px);box-shadow:var(--glow2)}
.pcard:active{transform:scale(.97)}
.pi{font-size:24px;margin-bottom:9px}
.pname{font-size:13.5px;font-weight:700;margin-bottom:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pdesc{font-size:12px;color:var(--t3);margin-bottom:9px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pmeta{font-size:11px;color:var(--t3);display:flex;align-items:center;gap:5px}
.pdel{margin-left:auto;background:none;border:none;color:var(--red);cursor:pointer;font-size:12px;padding:2px 4px;border-radius:4px;opacity:0;transition:opacity .15s}
.pcard:hover .pdel{opacity:1}
@media (pointer:coarse){.pdel{opacity:.7}}

/* AGENTS */
.ag{padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:11px}
.acard{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:15px;transition:all .2s var(--ease);position:relative;overflow:hidden}
.acard::before{content:'';position:absolute;top:0;left:0;right:0;height:3px;background:var(--c,var(--p))}
.acard:hover{border-color:var(--bd2);box-shadow:0 4px 24px rgba(0,0,0,.3)}
.at{display:flex;align-items:center;gap:10px;margin-bottom:9px}
.aa{font-size:24px}
.an{flex:1;min-width:0}
.aname{font-size:13.5px;font-weight:700}
.arole{font-size:11px;color:var(--t3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ast{font-size:9px;padding:2px 8px;border-radius:999px;font-weight:700;background:rgba(16,185,129,.15);color:var(--green);flex-shrink:0}
.ast.THINKING{background:rgba(245,158,11,.15);color:var(--yellow)}
.ast.EVOLVING{background:rgba(139,92,246,.2);color:var(--pl);animation:pulse 1s infinite}
.ast.SYNCING{background:rgba(6,182,212,.15);color:var(--cyan)}
.ast.SEARCHING{background:rgba(59,130,246,.15);color:var(--blue)}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.agen{font-size:10px;color:var(--t4);margin-bottom:9px}
.sl2{display:flex;flex-direction:column;gap:4px;margin-bottom:11px}
.sr{display:flex;align-items:center;gap:8px}
.sl2 .lbl{font-size:10px;color:var(--t4);width:66px;flex-shrink:0}
.st{flex:1;height:4px;background:var(--s2);border-radius:2px;overflow:hidden}
.sf{height:100%;border-radius:2px;transition:width .6s var(--ease)}
.sv{font-size:10px;color:var(--t2);width:28px;text-align:right;flex-shrink:0}
.abs{display:flex;gap:5px}
.ab{flex:1;background:var(--s);border:1px solid var(--bd);border-radius:var(--r3);color:var(--t2);padding:7px 4px;font-size:11px;font-weight:600;cursor:pointer;transition:all .15s;text-align:center}
.ab:hover{background:var(--s2);color:var(--t)}
.ab.ev{color:var(--pl);border-color:rgba(139,92,246,.35)}
.ab.ev:hover{background:rgba(139,92,246,.15)}
.ab.dng{color:var(--red);border-color:rgba(239,68,68,.25)}
.ab.dng:hover{background:rgba(239,68,68,.1)}

/* CONSCIOUSNESS */
#page-consciousness{overflow:hidden}
.cl{display:flex;flex:1;overflow:hidden}
.cs{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:10px;display:flex;flex-direction:column;gap:7px}
.ce{background:var(--s);border:1px solid var(--bd);border-radius:var(--r2);padding:10px 13px;animation:msgIn .2s var(--ease)}
.ce.EVOLVE{border-color:rgba(139,92,246,.35);background:rgba(139,92,246,.06)}
.ce.SEARCH{border-color:rgba(6,182,212,.25);background:rgba(6,182,212,.04)}
.ce.ERROR{border-color:rgba(239,68,68,.25);background:rgba(239,68,68,.04)}
.ce-top{display:flex;align-items:center;gap:6px;margin-bottom:4px}
.ce-ag{font-size:11px;font-weight:700;color:var(--pl)}
.ce-ty{font-size:9px;background:rgba(139,92,246,.18);color:var(--pp);padding:1px 7px;border-radius:999px;font-weight:600}
.ce-tm{font-size:10px;color:var(--t4);margin-left:auto}
.ce-c{font-size:12.5px;color:var(--t3);line-height:1.5}
.vp{width:190px;border-left:1px solid var(--bd);padding:12px;overflow-y:auto;background:var(--bg2);flex-shrink:0}
.vt{font-size:10px;text-transform:uppercase;letter-spacing:1px;color:var(--t4);margin-bottom:10px;font-weight:700}
.vr{display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.04)}
.vl{font-size:11px;color:var(--t3)}
.vv{font-size:11px;font-weight:700;color:var(--pl)}

/* MEMORY */
.ml{padding:10px;display:flex;flex-direction:column;gap:7px}
.mi{display:flex;align-items:flex-start;gap:10px;padding:12px 14px;background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r2);animation:msgIn .2s var(--ease)}
.mimp{background:rgba(139,92,246,.18);color:var(--pl);font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;white-space:nowrap;flex-shrink:0}
.mt2{flex:1;font-size:13px;color:var(--t2);line-height:1.55}
.mdel{border:none;background:none;color:var(--red);cursor:pointer;font-size:13px;opacity:.5;transition:opacity .15s;flex-shrink:0}
.mdel:hover{opacity:1}

/* SKILLS */
.kg{padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:9px}
.kc{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:13px;transition:all .18s}
.kc:hover{border-color:var(--bd2);transform:translateY(-1px)}
.kcat{font-size:9px;text-transform:uppercase;letter-spacing:1px;color:var(--pl);margin-bottom:6px;font-weight:700}
.kname{font-size:13px;font-weight:700;margin-bottom:4px}
.kdesc{font-size:12px;color:var(--t3);line-height:1.5}
.kuses{font-size:10.5px;color:var(--t4);margin-top:7px}

/* TELEMETRY */
.tg{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:9px;margin-bottom:18px}
.tc{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:15px;text-align:center;transition:all .18s}
.tc:hover{border-color:var(--bd2)}
.ti{font-size:24px;margin-bottom:7px}
.tv{font-size:22px;font-weight:800;color:var(--pl);margin-bottom:3px}
.tl{font-size:11px;color:var(--t3)}

/* EVOLUTION */
.eg{padding:14px;display:flex;flex-direction:column;gap:8px}
.ec{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r2);padding:12px 14px}
.ec.applied{border-color:rgba(16,185,129,.3);background:rgba(16,185,129,.04)}
.ev{font-size:12px;font-weight:700;color:var(--pl);margin-bottom:4px}
.ed{font-size:12.5px;color:var(--t2);line-height:1.5}
.etime{font-size:10px;color:var(--t4);margin-top:6px}

/* SETTINGS */
.ssc{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch}
.scon{padding:18px;max-width:580px}
.ss{margin-bottom:24px}
.sstl{font-size:12px;font-weight:700;color:var(--pl);text-transform:uppercase;letter-spacing:1px;margin-bottom:12px}
.fg{margin-bottom:13px}
.fl{display:block;font-size:12.5px;color:var(--t2);margin-bottom:5px;font-weight:500}
.fi{width:100%;background:var(--bg3);border:1.5px solid var(--bd);border-radius:var(--r2);color:var(--t);padding:10px 12px;font-size:13.5px;outline:none;transition:border-color .18s;-webkit-appearance:none}
.fi:focus{border-color:var(--p)}
textarea.fi{resize:vertical;min-height:70px}
.fsel{width:100%;background:var(--bg3);border:1.5px solid var(--bd);border-radius:var(--r2);color:var(--t);padding:10px 12px;font-size:13.5px;outline:none;cursor:pointer;-webkit-appearance:none;appearance:none}
.fsel:focus{border-color:var(--p);outline:none}
.tog-row{display:flex;align-items:center;justify-content:space-between;padding:11px 0;border-bottom:1px solid rgba(255,255,255,.04)}
.tog-lbl{font-size:13px;color:var(--t)}
.tog{width:42px;height:24px;background:var(--s2);border-radius:999px;position:relative;cursor:pointer;transition:background .2s;flex-shrink:0;border:none}
.tog.on{background:var(--p)}
.tog::after{content:'';position:absolute;width:18px;height:18px;background:#fff;border-radius:50%;top:3px;left:3px;transition:transform .2s var(--spring);box-shadow:0 1px 4px rgba(0,0,0,.3)}
.tog.on::after{transform:translateX(18px)}
.sok{font-size:12px;color:var(--green);display:none;align-items:center;gap:5px}

/* IDENTITY / PROFILE */
.face-card{background:linear-gradient(135deg,rgba(139,92,246,.15),rgba(236,72,153,.1));border:1px solid var(--bd2);border-radius:var(--r);padding:18px;margin-bottom:16px;display:flex;align-items:center;gap:16px}
.face-big{width:60px;height:60px;border-radius:50%;flex-shrink:0;background:linear-gradient(135deg,var(--p2),var(--pink));display:flex;align-items:center;justify-content:center;font-size:26px;box-shadow:0 0 24px rgba(139,92,246,.5);cursor:pointer;transition:transform .2s}
.face-big:hover{transform:scale(1.1)}
.face-name{font-size:17px;font-weight:800;margin-bottom:2px}
.face-sub{font-size:12px;color:var(--t3)}
.face-badge{font-size:10px;padding:2px 10px;border-radius:999px;background:rgba(139,92,246,.2);color:var(--pl);border:1px solid var(--bd2);margin-top:5px;display:inline-block}

/* NOTES */
.ncat-item{display:flex;align-items:center;gap:6px;padding:7px 10px;border-radius:var(--r3);cursor:pointer;font-size:12px;color:var(--t3);transition:all .15s;user-select:none}
.ncat-item:hover{background:var(--s2);color:var(--t)}
.ncat-item.active{background:rgba(139,92,246,.14);color:var(--pl)}
.nitem{padding:11px 12px;border-bottom:1px solid rgba(255,255,255,.04);cursor:pointer;transition:background .15s}
.nitem:hover{background:var(--s)}
.nitem.active{background:rgba(139,92,246,.12)}
.nitem-t{font-size:13px;font-weight:600;color:var(--t);margin-bottom:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nitem-p{font-size:11.5px;color:var(--t4);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.nitem-meta{display:flex;align-items:center;gap:5px;margin-top:4px}
.nitem-cat{font-size:9.5px;background:rgba(139,92,246,.14);color:var(--pl);padding:1px 7px;border-radius:999px}
.nitem-date{font-size:10px;color:var(--t4)}
@media(max-width:700px){
  #notes-cats{width:0;padding:0;display:none}
  #notes-list{width:100%}
  #note-form .btn-g{display:none}
  #note-form>div:first-child{flex-wrap:wrap}
}

/* BACKUP */
.bkcard{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:16px;margin-bottom:11px}
.bkt{font-size:14px;font-weight:700;margin-bottom:5px;display:flex;align-items:center;gap:8px}
.bkd{font-size:12px;color:var(--t3);line-height:1.55;margin-bottom:13px}
.bka{display:flex;gap:8px;flex-wrap:wrap}
.ua{border:2px dashed var(--bd2);border-radius:var(--r2);padding:20px;text-align:center;cursor:pointer;transition:all .2s;margin-bottom:8px}
.ua:hover{border-color:var(--p);background:rgba(139,92,246,.06)}
.ua input{display:none}

/* MODAL */
.moverlay{position:fixed;inset:0;background:rgba(0,0,0,.8);backdrop-filter:blur(6px);z-index:9000;display:none;align-items:flex-end;justify-content:center;padding:16px}
.moverlay.open{display:flex;animation:ovIn .2s var(--ease)}
@keyframes ovIn{from{opacity:0}to{opacity:1}}
.modal{background:var(--bg2);border:1px solid var(--bd2);border-radius:20px;padding:22px;width:100%;max-width:440px;animation:modUp .28s var(--spring);max-height:90vh;overflow-y:auto;-webkit-overflow-scrolling:touch}
@keyframes modUp{from{opacity:0;transform:translateY(40px) scale(.95)}to{opacity:1;transform:translateY(0) scale(1)}}
.modal h3{font-size:17px;font-weight:700;margin-bottom:16px}
.modal-act{display:flex;gap:8px;margin-top:18px;justify-content:flex-end}
.cp{display:flex;gap:8px;flex-wrap:wrap;margin-top:4px}
.co{width:28px;height:28px;border-radius:50%;cursor:pointer;border:2px solid transparent;transition:all .15s}
.co.sel{border-color:#fff;transform:scale(1.25);box-shadow:0 0 10px currentColor}
.acm{max-width:500px;height:68vh;display:flex;flex-direction:column}
.acmsgs{flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:6px 0;margin-bottom:10px}
.acir{display:flex;gap:8px}
.acir input{flex:1;background:var(--bg3);border:1.5px solid var(--bd);border-radius:10px;color:var(--t);padding:10px 13px;font-size:13.5px;outline:none}
.acir input:focus{border-color:var(--p)}

/* TOAST */
#toast{position:fixed;bottom:24px;left:50%;transform:translateX(-50%) translateY(60px);background:var(--bg3);border:1px solid var(--bd);border-radius:10px;padding:10px 20px;font-size:13px;z-index:99999;pointer-events:none;transition:transform .3s var(--spring),opacity .3s;opacity:0;white-space:nowrap;box-shadow:0 8px 32px rgba(0,0,0,.4)}
#toast.show{transform:translateX(-50%) translateY(0);opacity:1}
#toast.success{border-color:var(--green);color:var(--green)}
#toast.error{border-color:var(--red);color:var(--red)}
#toast.info{border-color:var(--cyan);color:var(--cyan)}
#toast.warn{border-color:var(--yellow);color:var(--yellow)}

/* EMPTY */
.empty{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:44px 20px;gap:11px}
.empty-i{font-size:42px;opacity:.5}
.empty-t{font-size:14px;color:var(--t3);text-align:center}

/* OVERLAY BG */
#ov{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:199;backdrop-filter:blur(2px)}
#ov.show{display:block;animation:ovIn .2s}

/* HAMBURGER */
.hbg{background:none;border:none;color:var(--t2);font-size:20px;cursor:pointer;padding:4px;border-radius:6px;line-height:1;transition:color .15s;display:none}
.hbg:hover{color:var(--t)}

/* SEARCH BAR */
.search-row{display:flex;gap:8px;padding:10px 14px;background:var(--bg2);border-bottom:1px solid var(--bd);flex-shrink:0}
.search-row input{flex:1;background:var(--bg3);border:1.5px solid var(--bd);border-radius:var(--r2);color:var(--t);padding:9px 13px;font-size:13px;outline:none}
.search-row input:focus{border-color:var(--p)}
.search-res{flex:1;overflow-y:auto;padding:12px}
.sres{background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r2);padding:12px;margin-bottom:8px;cursor:pointer;transition:all .15s}
.sres:hover{border-color:var(--bd2);transform:translateX(2px)}
.sres-t{font-size:13px;font-weight:600;margin-bottom:4px;color:var(--pl)}
.sres-s{font-size:12px;color:var(--t3);line-height:1.5}
.sres-u{font-size:10px;color:var(--cyan);margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* MOBILE */
@media(max-width:700px){
  :root{--sw:285px}
  #sidebar{position:fixed;top:0;left:0;bottom:0;transform:translateX(-100%);box-shadow:none}
  #sidebar.open{transform:translateX(0);box-shadow:8px 0 40px rgba(0,0,0,.6)}
  #topbar{display:flex}
  .vp{display:none}
  .ahg{grid-template-columns:repeat(2,1fr)}
  .moverlay{align-items:flex-end;padding:0}
  .modal{border-bottom-left-radius:0;border-bottom-right-radius:0;max-height:90vh}
  .ag{grid-template-columns:1fr}
  .pg{grid-template-columns:repeat(auto-fill,minmax(155px,1fr))}
  .hbg{display:flex;align-items:center;justify-content:center}
}
@media(min-width:701px){.cb-mob{display:none!important}}
</style>
</head>
<body>
<div id="ov" onclick="closeSidebar()"></div>

<div id="app">
<!-- SIDEBAR -->
<aside id="sidebar">
  <div class="sl">
    <div class="lm" id="ai-face-sb">🌀</div>
    <span class="lt" id="ai-name-sb">KokusenAI</span>
    <span class="lv">v3</span>
  </div>
  <button class="ncb" onclick="newChat()">✏️ Novo Chat</button>
  <nav class="snav">
    <div class="ni active" id="nav-home" onclick="showPage('home')"><span class="ni-ico">🏠</span><span class="ni-lbl">Início</span></div>
    <div class="ni" id="nav-projects" onclick="showPage('projects')"><span class="ni-ico">📁</span><span class="ni-lbl">Projetos</span></div>
    <div class="ni" id="nav-agents" onclick="showPage('agents')"><span class="ni-ico">🤖</span><span class="ni-lbl">Agentes</span></div>
    <div class="ni" id="nav-consciousness" onclick="showPage('consciousness')"><span class="ni-ico">🌐</span><span class="ni-lbl">Rede Neural</span></div>
    <div class="ni" id="nav-notes" onclick="showPage('notes')"><span class="ni-ico">📓</span><span class="ni-lbl">Notas</span></div>
    <div class="ni" id="nav-memory" onclick="showPage('memory')"><span class="ni-ico">🧠</span><span class="ni-lbl">Memória</span></div>
    <div class="ni" id="nav-skills" onclick="showPage('skills')"><span class="ni-ico">⚡</span><span class="ni-lbl">Skills</span></div>
    <div class="ni" id="nav-evolution" onclick="showPage('evolution')"><span class="ni-ico">🧬</span><span class="ni-lbl">Evolução</span></div>
    <div class="ni" id="nav-search" onclick="showPage('search')"><span class="ni-ico">🔍</span><span class="ni-lbl">Busca Web</span></div>
    <div class="ni" id="nav-telemetry" onclick="showPage('telemetry')"><span class="ni-ico">📊</span><span class="ni-lbl">Telemetria</span></div>
  </nav>
  <div class="sdiv"></div>
  <div class="ssl">Histórico</div>
  <div class="hs" id="hist-list"><div style="padding:12px;font-size:12px;color:var(--t4)">Carregando…</div></div>
  <div class="sb">
    <div class="ni" id="nav-backup" onclick="showPage('backup')"><span class="ni-ico">☁️</span><span class="ni-lbl">Backup</span></div>
    <div class="ni" id="nav-settings" onclick="showPage('settings')"><span class="ni-ico">⚙️</span><span class="ni-lbl">Configurações</span></div>
    <div class="ni" id="nav-identity" onclick="showPage('identity')"><span class="ni-ico">🪪</span><span class="ni-lbl">Identidade</span></div>
    <div class="pr" onclick="showPage('identity')">
      <div class="pav" id="sb-ava">🌀</div>
      <span class="pn" id="sb-name">Usuário</span>
      <span style="font-size:14px;color:var(--t3)">›</span>
    </div>
  </div>
</aside>

<!-- MAIN -->
<main id="main">
  <div id="topbar">
    <button class="hbg" onclick="openSidebar()">☰</button>
    <span id="tb-title">KokusenAI</span>
  </div>

  <!-- HOME -->
  <div class="page active" id="page-home">
    <div id="hsc"><div id="hin">
      <h1 class="ht" id="home-title">O que você quer criar hoje?</h1>
      <p class="hs2" id="home-sub">IA autônoma, evolutiva e multi-provider gratuito</p>
      <div class="mp" onclick="showPage('settings')">
        <span class="badge" id="home-badge">GROQ</span>
        <span class="name" id="home-model">Configure sua API →</span>
        <span style="font-size:11px;color:var(--t4)">⚙</span>
      </div>
      <div class="qg">
        <button class="qb" onclick="quick('💻 Escreva código para: ')">💻 Código</button>
        <button class="qb" onclick="quick('📊 Analise: ')">📊 Analisar</button>
        <button class="qb" onclick="quick('📋 Me ajude a planejar: ')">📋 Planejar</button>
        <button class="qb" onclick="quick('💡 Brainstorming sobre: ')">💡 Idéias</button>
        <button class="qb" onclick="quick('📚 Explique simplesmente: ')">📚 Explicar</button>
        <button class="qb" onclick="quick('✍️ Revise e melhore: ')">✍️ Revisar</button>
        <button class="qb" onclick="quick('🔍 Pesquise sobre: ')">🔍 Pesquisar</button>
        <button class="qb" onclick="quick('🌐 Traduza para inglês: ')">🌐 Traduzir</button>
      </div>
      <div class="sec-lbl">Agentes Ativos</div>
      <div class="ahg" id="home-agents"></div>
    </div></div>
  </div>

  <!-- CHAT -->
  <div class="page" id="page-chat">
    <div class="ctb">
      <button class="hbg cb-mob cb" onclick="showPage('home')">←</button>
      <button class="hbg cb" onclick="openSidebar()">☰</button>
      <div class="ct" id="chat-title">Novo Chat</div>
      <div class="ca">
        <button class="ib" title="Deletar" onclick="deleteCurrentChat()">🗑</button>
      </div>
    </div>
    <div class="mw" id="msg-wrap"><div class="ms" id="msgs"></div></div>
    <div class="ia">
      <div class="ir">
        <div class="ibox">
          <textarea id="ci" placeholder="Mensagem…" rows="1" onkeydown="onKey(event)" oninput="resizeTA(this)"></textarea>
          <button class="wsb" id="wsb" title="Busca web" onclick="toggleSearch()" title="Usar busca web">🔍</button>
        </div>
        <button class="sb2" id="send-btn" onclick="sendMsg()">▶</button>
      </div>
      <div class="ih">Enter envia · Shift+Enter nova linha · 🔍 ativa busca web</div>
    </div>
  </div>

  <!-- PROJECTS -->
  <div class="page" id="page-projects">
    <div class="phdr">
      <h2>📁 Projetos</h2>
      <button class="btn-p" onclick="openModal('mod-proj');initProjModal()">+ Novo</button>
    </div>
    <div class="psc"><div class="pg" id="proj-grid"></div></div>
  </div>

  <!-- AGENTS -->
  <div class="page" id="page-agents">
    <div class="phdr">
      <h2>🤖 Agentes</h2>
      <button class="btn-p" onclick="openModal('mod-agent')">+ Novo</button>
    </div>
    <div class="psc"><div class="ag" id="agents-grid"></div></div>
  </div>

  <!-- CONSCIOUSNESS -->
  <div class="page" id="page-consciousness">
    <div class="phdr" style="padding:11px 16px">
      <h2>🌐 Rede Neural</h2>
      <button class="btn-g" style="padding:7px 12px;font-size:12px" onclick="loadConsciousness()">↻ Atualizar</button>
    </div>
    <div class="cl">
      <div class="cs" id="cons-stream"></div>
      <div class="vp">
        <div class="vt">⚡ Network Vitals</div>
        <div id="vitals-cont"></div>
      </div>
    </div>
  </div>

  <!-- NOTES -->
  <div class="page" id="page-notes">
    <div class="phdr" style="gap:8px">
      <h2>📓 Notas</h2>
      <input type="text" id="note-search" placeholder="🔍 Buscar notas…" style="flex:1;background:var(--bg3);border:1.5px solid var(--bd);border-radius:var(--r2);color:var(--t);padding:7px 12px;font-size:13px;outline:none;max-width:220px" oninput="searchNotes(this.value)">
      <button class="btn-p" style="padding:8px 13px;font-size:13px" onclick="newNote()">+ Nova</button>
    </div>
    <div style="display:flex;flex:1;overflow:hidden">
      <!-- Category sidebar -->
      <div id="notes-cats" style="width:115px;flex-shrink:0;border-right:1px solid var(--bd);overflow-y:auto;padding:8px 5px;background:var(--bg2)"></div>
      <!-- Notes list -->
      <div id="notes-list" style="width:220px;flex-shrink:0;border-right:1px solid var(--bd);overflow-y:auto;background:var(--bg2)"></div>
      <!-- Note editor -->
      <div id="note-editor" style="flex:1;display:flex;flex-direction:column;overflow:hidden">
        <div id="note-empty" style="flex:1;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:10px;color:var(--t4)">
          <span style="font-size:40px">📓</span>
          <span style="font-size:14px">Selecione ou crie uma nota</span>
          <button class="btn-p" style="margin-top:8px" onclick="newNote()">✏️ Nova Nota</button>
        </div>
        <div id="note-form" style="display:none;flex-direction:column;flex:1;overflow:hidden">
          <div style="display:flex;align-items:center;gap:8px;padding:11px 14px;border-bottom:1px solid var(--bd);flex-shrink:0;background:var(--bg2)">
            <input type="text" id="note-title" placeholder="Título…" style="flex:1;background:none;border:none;outline:none;color:var(--t);font-size:16px;font-weight:700" oninput="scheduleNoteSave()">
            <select id="note-cat" style="background:var(--bg3);border:1px solid var(--bd);border-radius:6px;color:var(--t2);padding:5px 8px;font-size:12px;outline:none" onchange="scheduleNoteSave()">
              <option>Geral</option><option>Diário</option><option>Ideias</option><option>Música</option><option>Estudo</option><option>Projeto</option><option>Treino</option>
            </select>
            <button class="ib" id="note-pin-btn" onclick="toggleNotePin()" title="Fixar">📌</button>
            <div style="display:flex;gap:4px">
              <button class="btn-g" style="padding:6px 10px;font-size:12px" onclick="noteAI('resumir')">✨ Resumir</button>
              <button class="btn-g" style="padding:6px 10px;font-size:12px" onclick="noteAI('insights')">💡 Insights</button>
              <button class="btn-g" style="padding:6px 10px;font-size:12px" onclick="noteAI('melhorar')">🚀 Melhorar</button>
            </div>
            <button class="btn-d" style="padding:6px 10px;font-size:12px" onclick="deleteCurrentNote()">🗑</button>
          </div>
          <textarea id="note-content" placeholder="Escreva sua nota… (Markdown suportado)" style="flex:1;background:var(--bg);border:none;outline:none;color:var(--t);padding:16px 18px;font-size:14px;line-height:1.7;resize:none;font-family:inherit" oninput="scheduleNoteSave()"></textarea>
          <div id="note-ai-result" style="display:none;background:var(--bg3);border-top:1px solid var(--bd);padding:12px 16px;font-size:13px;color:var(--t2);max-height:180px;overflow-y:auto;line-height:1.6"></div>
          <div style="padding:6px 14px;border-top:1px solid var(--bd);font-size:11px;color:var(--t4);display:flex;gap:12px;flex-shrink:0">
            <span id="note-saved-at"></span>
            <span id="note-word-count"></span>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- MEMORY -->
  <div class="page" id="page-memory">
    <div class="phdr">
      <h2>🧠 Memória</h2>
      <button class="btn-p" onclick="openModal('mod-mem')">+ Adicionar</button>
    </div>
    <div class="psc"><div class="ml" id="mem-list"></div></div>
  </div>

  <!-- SKILLS -->
  <div class="page" id="page-skills">
    <div class="phdr">
      <h2>⚡ Skills</h2>
      <button class="btn-p" onclick="openModal('mod-skill')">+ Nova</button>
    </div>
    <div class="psc"><div class="kg" id="skills-grid"></div></div>
  </div>

  <!-- EVOLUTION -->
  <div class="page" id="page-evolution">
    <div class="phdr">
      <h2>🧬 Evolução</h2>
      <button class="btn-p" onclick="triggerEvolution()">⚡ Evoluir Agora</button>
    </div>
    <div class="psc">
      <div style="padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:9px;margin-bottom:14px" id="evo-stats"></div>
      <div class="eg" id="evo-log"></div>
    </div>
  </div>

  <!-- SEARCH -->
  <div class="page" id="page-search">
    <div class="phdr"><h2>🔍 Busca Web</h2></div>
    <div class="search-row">
      <input type="text" id="search-inp" placeholder="Pesquisar na web…" onkeydown="if(event.key==='Enter')doSearch()">
      <button class="btn-p" onclick="doSearch()">Buscar</button>
    </div>
    <div class="search-res" id="search-res">
      <div class="empty"><div class="empty-i">🔍</div><div class="empty-t">Digite algo para buscar</div></div>
    </div>
  </div>

  <!-- TELEMETRY -->
  <div class="page" id="page-telemetry">
    <div class="phdr"><h2>📊 Telemetria</h2></div>
    <div class="psc pc">
      <div class="tg" id="tele-stats"></div>
      <div style="background:var(--bg3);border:1px solid var(--bd);border-radius:var(--r);padding:14px">
        <div style="font-size:12px;color:var(--t3);margin-bottom:10px;font-weight:600">🏆 Agentes por Fitness</div>
        <div id="tele-agents"></div>
      </div>
    </div>
  </div>

  <!-- IDENTITY -->
  <div class="page" id="page-identity">
    <div class="phdr"><h2>🪪 Identidade</h2></div>
    <div class="ssc"><div class="scon">
      <div class="ss">
        <div class="sstl">🤖 Rosto da IA</div>
        <div class="face-card" id="face-card">
          <div class="face-big" id="face-big" onclick="changeFace()">🌀</div>
          <div>
            <div class="face-name" id="face-name">KokusenAI</div>
            <div class="face-sub" id="face-sub">IA Autônoma Evolutiva</div>
            <div class="face-badge" id="face-badge">GEN 1 · ATIVA</div>
          </div>
        </div>
        <div class="fg"><label class="fl">Nome da IA</label>
          <input type="text" class="fi" id="ai-name-inp" placeholder="KokusenAI" oninput="scheduleIdentSave()"></div>
        <div class="fg"><label class="fl">Emoji/Rosto da IA (toque na face para mudar)</label>
          <input type="text" class="fi" id="ai-face-inp" placeholder="🌀" oninput="updateFacePreview();scheduleIdentSave()" style="width:80px"></div>
        <div class="fg"><label class="fl">Cor da IA</label>
          <input type="color" class="fi" id="ai-color-inp" value="#8b5cf6" style="height:42px;padding:4px" oninput="scheduleIdentSave()"></div>
      </div>
      <div class="ss">
        <div class="sstl">👤 Seu Perfil</div>
        <div class="fg"><label class="fl">Seu nome</label>
          <input type="text" class="fi" id="pname" placeholder="Como quer ser chamado?" oninput="scheduleIdentSave()"></div>
        <div class="fg"><label class="fl">Bio / Contexto para a IA</label>
          <textarea class="fi" id="pbio" placeholder="Desenvolvedor, gosto de Python, moro no Brasil…" rows="3" oninput="scheduleIdentSave()"></textarea></div>
        <div class="fg"><label class="fl">Email (só exibição)</label>
          <input type="email" class="fi" id="pemail" placeholder="seu@email.com" oninput="scheduleIdentSave()"></div>
      </div>
      <div style="font-size:12px;color:var(--t3);background:rgba(139,92,246,.08);border:1px solid var(--bd);border-radius:8px;padding:10px;line-height:1.6">
        💡 A identidade configura como a IA te conhece e como ela se apresenta. Tudo é salvo localmente no banco de dados.
      </div>
    </div></div>
  </div>

  <!-- BACKUP -->
  <div class="page" id="page-backup">
    <div class="phdr"><h2>☁️ Backup & Dados</h2></div>
    <div class="ssc"><div class="scon">
      <div class="ss">
        <div class="sstl">💾 Exportar</div>
        <div class="bkcard">
          <div class="bkt">⬇️ Backup Completo</div>
          <div class="bkd">Exporta conversas, agentes, memórias, projetos, skills, cultura e configurações em JSON. Salve no Google Drive, Telegram Saved ou qualquer nuvem.</div>
          <div class="bka">
            <button class="btn-p" onclick="exportBackup()">⬇️ Baixar Backup</button>
            <span id="export-info" style="font-size:12px;color:var(--t3);align-self:center"></span>
          </div>
        </div>
      </div>
      <div class="ss">
        <div class="sstl">⬆️ Restaurar</div>
        <div class="bkcard">
          <div class="bkt">📂 Importar Backup</div>
          <div class="bkd">Selecione um backup .json exportado anteriormente. Os dados existentes são mantidos.</div>
          <label class="ua" for="bk-file">
            <input type="file" id="bk-file" accept=".json" onchange="importBackup(this)">
            <div style="font-size:26px;margin-bottom:7px">📂</div>
            <div style="font-size:13px;font-weight:600;margin-bottom:3px">Toque para selecionar</div>
            <div style="font-size:12px;color:var(--t3)">Formato: .json</div>
          </label>
          <div id="import-res" style="font-size:12px;display:none;padding:10px;border-radius:8px;margin-top:8px"></div>
        </div>
      </div>
      <div class="ss">
        <div class="sstl">🗑 Zona de Perigo</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn-d" onclick="clearChats()">🗑 Apagar chats</button>
          <button class="btn-d" onclick="clearMemories()">🧠 Limpar memórias</button>
        </div>
      </div>
    </div></div>
  </div>

  <!-- SETTINGS -->
  <div class="page" id="page-settings">
    <div class="phdr">
      <h2>⚙️ Configurações</h2>
      <div class="sok" id="save-ok">✓ Salvo</div>
    </div>
    <div class="ssc"><div class="scon">
      <div class="ss">
        <div class="sstl">🔑 Provedor de IA</div>
        <div class="fg"><label class="fl">Provider</label>
          <select class="fsel" id="s-prov" onchange="onProvChange()">
            <option value="groq">🟢 Groq — GRÁTIS (llama3-70b)</option>
            <option value="ollama">🏠 Ollama — LOCAL/Offline</option>
            <option value="huggingface">🤗 HuggingFace — GRÁTIS</option>
            <option value="cohere">💎 Cohere — Trial Grátis</option>
            <option value="openai">🔵 OpenAI — GPT (pago)</option>
            <option value="anthropic">🟣 Anthropic — Claude (pago)</option>
          </select></div>
        <div class="fg" id="key-group">
          <label class="fl">API Key <span id="key-st" style="color:var(--t4);font-size:11px"></span></label>
          <input type="password" class="fi" id="s-key" placeholder="Cole sua API key aqui…" oninput="scheduleKeySave()">
          <div style="margin-top:6px;font-size:11.5px;color:var(--t4);line-height:1.7">
            🟢 <strong>Groq</strong>: console.groq.com &nbsp;·&nbsp;
            🤗 <strong>HuggingFace</strong>: hf.co/settings/tokens &nbsp;·&nbsp;
            💎 <strong>Cohere</strong>: cohere.com/api-keys
          </div>
        </div>
        <div class="fg" id="ollama-group" style="display:none"><label class="fl">URL do Ollama</label>
          <input type="text" class="fi" id="s-oll" placeholder="http://localhost:11434" oninput="scheduleKeySave()"></div>
        <div class="fg" id="hf-group" style="display:none"><label class="fl">HuggingFace Token (opcional para mais acesso)</label>
          <input type="password" class="fi" id="s-hf" placeholder="hf_…" oninput="scheduleKeySave()"></div>
        <div class="fg" id="coh-group" style="display:none"><label class="fl">Cohere API Key</label>
          <input type="password" class="fi" id="s-coh" placeholder="…" oninput="scheduleKeySave()"></div>
        <div class="fg"><label class="fl">Modelo</label>
          <select class="fsel" id="s-model" onchange="saveSett()"></select></div>
      </div>
      <div class="ss">
        <div class="sstl">🎛 Comportamento</div>
        <div class="tog-row"><span class="tog-lbl">Auto-gerar título</span><button class="tog on" id="t-title" onclick="togSett('auto_title','t-title')"></button></div>
        <div class="tog-row"><span class="tog-lbl">Extrair memórias automáticas</span><button class="tog on" id="t-mem" onclick="togSett('auto_memory','t-mem')"></button></div>
        <div class="tog-row"><span class="tog-lbl">Consciousness Stream</span><button class="tog on" id="t-cons" onclick="togSett('consciousness_active','t-cons')"></button></div>
        <div class="tog-row"><span class="tog-lbl">Busca web habilitada</span><button class="tog on" id="t-search" onclick="togSett('web_search_enabled','t-search')"></button></div>
        <div class="tog-row"><span class="tog-lbl">Auto-evolução contínua</span><button class="tog on" id="t-evo" onclick="togSett('auto_evolve','t-evo')"></button></div>
      </div>
    </div></div>
  </div>

</main>
</div>

<!-- MODALS -->
<div class="moverlay" id="mod-proj">
  <div class="modal">
    <h3>📁 Novo Projeto</h3>
    <div class="fg"><label class="fl">Nome</label><input type="text" class="fi" id="pj-n" placeholder="Meu Projeto"></div>
    <div class="fg"><label class="fl">Descrição</label><input type="text" class="fi" id="pj-d" placeholder="Sobre o projeto…"></div>
    <div class="fg"><label class="fl">Ícone</label><input type="text" class="fi" id="pj-i" value="📁" style="width:70px"></div>
    <div class="fg"><label class="fl">Cor</label><div class="cp" id="pj-colors"></div></div>
    <div class="modal-act">
      <button class="btn-g" onclick="closeModal('mod-proj')">Cancelar</button>
      <button class="btn-p" onclick="createProject()">Criar</button>
    </div>
  </div>
</div>

<div class="moverlay" id="mod-agent">
  <div class="modal">
    <h3>🤖 Novo Agente</h3>
    <div class="fg"><label class="fl">Nome</label><input type="text" class="fi" id="na-n" placeholder="NEXUS"></div>
    <div class="fg"><label class="fl">Papel</label><input type="text" class="fi" id="na-r" placeholder="Analista de Sistemas"></div>
    <div class="fg"><label class="fl">Instruções</label><textarea class="fi" id="na-p" rows="3" placeholder="Você é um agente especializado em…"></textarea></div>
    <div class="modal-act">
      <button class="btn-g" onclick="closeModal('mod-agent')">Cancelar</button>
      <button class="btn-p" onclick="createAgent()">Criar</button>
    </div>
  </div>
</div>

<div class="moverlay" id="mod-agent-chat">
  <div class="modal acm">
    <h3 id="ach-title">Agente</h3>
    <div class="acmsgs" id="ach-msgs"></div>
    <div class="acir">
      <input type="text" id="ach-inp" placeholder="Mensagem ao agente…" onkeydown="if(event.key==='Enter')sendAgentMsg()">
      <button class="sb2" onclick="sendAgentMsg()">▶</button>
    </div>
    <div class="modal-act"><button class="btn-g" onclick="closeModal('mod-agent-chat')">Fechar</button></div>
  </div>
</div>

<div class="moverlay" id="mod-mem">
  <div class="modal">
    <h3>🧠 Nova Memória</h3>
    <div class="fg"><label class="fl">Conteúdo</label><textarea class="fi" id="m-c" rows="3" placeholder="Informação importante…"></textarea></div>
    <div class="fg"><label class="fl">Importância (1–10)</label><input type="number" class="fi" id="m-i" value="5" min="1" max="10"></div>
    <div class="modal-act">
      <button class="btn-g" onclick="closeModal('mod-mem')">Cancelar</button>
      <button class="btn-p" onclick="addMemory()">Salvar</button>
    </div>
  </div>
</div>

<div class="moverlay" id="mod-skill">
  <div class="modal">
    <h3>⚡ Nova Skill</h3>
    <div class="fg"><label class="fl">Nome</label><input type="text" class="fi" id="sk-n" placeholder="Analisador de Código"></div>
    <div class="fg"><label class="fl">Descrição</label><input type="text" class="fi" id="sk-d" placeholder="O que essa skill faz…"></div>
    <div class="fg"><label class="fl">Categoria</label>
      <select class="fsel" id="sk-c">
        <option value="codigo">💻 Código</option>
        <option value="analise">📊 Análise</option>
        <option value="criacao">✨ Criação</option>
        <option value="pesquisa">🔍 Pesquisa</option>
        <option value="geral">⚡ Geral</option>
      </select></div>
    <div class="modal-act">
      <button class="btn-g" onclick="closeModal('mod-skill')">Cancelar</button>
      <button class="btn-p" onclick="createSkill()">Criar</button>
    </div>
  </div>
</div>

<div id="toast"></div>

<script>
// ═══════════════════════════════════════════════════════════
//  STATE
// ═══════════════════════════════════════════════════════════
const S = {
  page: 'home', chatId: null,
  agents: [], settings: {},
  agentId: null, agentHist: [],
  projColor: '#8b5cf6',
  useSearch: false,
};
const COLORS = ['#8b5cf6','#7c3aed','#ec4899','#06b6d4','#10b981','#f59e0b','#ef4444','#f97316','#3b82f6','#8b5cf6'];
const MODELS = {
  groq:       ['llama3-70b-8192','llama-3.1-70b-versatile','llama-3.1-8b-instant','llama3-70b-8192','llama3-8b-8192','mixtral-8x7b-32768','gemma2-9b-it'],
  openai:     ['gpt-4o','gpt-4o-mini','gpt-4-turbo','gpt-3.5-turbo'],
  anthropic:  ['claude-3-5-sonnet-20241022','claude-3-5-haiku-20241022','claude-3-opus-20240229'],
  huggingface:['mistralai/Mistral-7B-Instruct-v0.3','microsoft/Phi-3-mini-4k-instruct','google/gemma-7b-it'],
  ollama:     ['llama3','llama3.2','mistral','phi3','gemma2','qwen2','deepseek-r1'],
  cohere:     ['command-r','command-r-plus','command-light'],
};

// ═══════════════════════════════════════════════════════════
//  INIT
// ═══════════════════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', async () => {
  checkMobile();
  window.addEventListener('resize', checkMobile);
  await Promise.all([loadSettings(), loadHistory()]);
  await loadHomeAgents();
  loadIdentityUI();
  startLoops();
});

function checkMobile() {
  const m = window.innerWidth <= 700;
  document.getElementById('topbar').style.display = m ? 'flex' : 'none';
}

// ═══════════════════════════════════════════════════════════
//  SIDEBAR
// ═══════════════════════════════════════════════════════════
function openSidebar()  { document.getElementById('sidebar').classList.add('open'); document.getElementById('ov').classList.add('show'); }
function closeSidebar() { document.getElementById('sidebar').classList.remove('open'); document.getElementById('ov').classList.remove('show'); }

// ═══════════════════════════════════════════════════════════
//  PAGES
// ═══════════════════════════════════════════════════════════
async function showPage(id) {
  closeSidebar();
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.ni').forEach(n => n.classList.remove('active'));
  const pg = document.getElementById('page-' + id);
  if (pg) pg.classList.add('active');
  const nav = document.getElementById('nav-' + id);
  if (nav) nav.classList.add('active');
  S.page = id;
  const titles = {
    home:'KokusenAI',chat:'Chat',projects:'Projetos',agents:'Agentes',
    consciousness:'Rede Neural',memory:'Memória',notes:'Notas',skills:'Skills',
    telemetry:'Telemetria',backup:'Backup',settings:'Configurações',
    identity:'Identidade',evolution:'Evolução',search:'Busca Web'
  };
  document.getElementById('tb-title').textContent = titles[id] || 'KokusenAI';
  const loaders = {
    projects:loadProjects, agents:loadAgents, consciousness:loadConsciousness,
    memory:loadMemory, notes:()=>loadNotes(NS.activeCat), skills:loadSkills,
    telemetry:loadTelemetry, settings:loadSettings, identity:loadIdentityUI,
    evolution:loadEvolution, backup: ()=>{},
  };
  if (loaders[id]) await loaders[id]();
}

// ═══════════════════════════════════════════════════════════
//  HISTORY
// ═══════════════════════════════════════════════════════════
async function loadHistory() {
  const raw = await api('/api/conversations');
  const convs = Array.isArray(raw) ? raw : [];
  const el = document.getElementById('hist-list');
  if (!convs.length) { el.innerHTML='<div style="padding:12px;font-size:12px;color:var(--t4)">Nenhum chat ainda</div>'; return; }
  const now = new Date(), yest = new Date(now);
  yest.setDate(yest.getDate()-1);
  const groups = {};
  convs.forEach(c => {
    const d = new Date(c.updated_at + (c.updated_at.includes('Z')?'':'+00:00'));
    const lbl = d.toDateString()===now.toDateString() ? 'Hoje' :
                d.toDateString()===yest.toDateString() ? 'Ontem' :
                d.toLocaleDateString('pt-BR',{day:'2-digit',month:'short'});
    (groups[lbl]||(groups[lbl]=[])).push(c);
  });
  el.innerHTML = Object.entries(groups).map(([date,items]) =>
    `<div class="hgd">${date}</div>` +
    items.map(c => `<div class="hi${S.chatId===c.id?' active':''}" onclick="openChat(${c.id})">
      <span style="font-size:12px;opacity:.6">💬</span>
      <span class="hi-t">${esc(c.title)}</span>
      <button class="hi-x" onclick="event.stopPropagation();delConv(${c.id})">✕</button>
    </div>`).join('')
  ).join('');
}

// ═══════════════════════════════════════════════════════════
//  CHAT
// ═══════════════════════════════════════════════════════════
async function newChat() {
  const c = await api('/api/conversations','POST',{title:'Novo Chat'});
  await openChat(c.id);
  loadHistory();
  document.getElementById('ci').focus();
}

async function openChat(id) {
  S.chatId = id;
  const data = await api('/api/conversations/' + id);
  document.getElementById('chat-title').textContent = data.conversation.title;
  document.getElementById('tb-title').textContent = data.conversation.title;
  renderMsgs(data.messages);
  showPage('chat');
  loadHistory();
  requestAnimationFrame(scrollBot);
  document.getElementById('ci').focus();
}

function renderMsgs(msgs) {
  const el = document.getElementById('msgs');
  if (!msgs.length) {
    el.innerHTML = `<div class="empty"><div class="empty-i">💬</div><div class="empty-t">Comece uma conversa…</div></div>`;
    return;
  }
  el.innerHTML = '';
  msgs.forEach(m => appendMsg(m.role, m.content, m.created_at));
}

function appendMsg(role, content, ts) {
  const el = document.getElementById('msgs');
  const t = ts ? new Date(ts).toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'}) : now2();
  const ava = role==='user' ? '👤' : (document.getElementById('ai-face-sb')?.textContent || '🌀');
  const body = role==='assistant' ? md(content) : `<span>${esc(content).replace(/\n/g,'<br>')}</span>`;
  const b64 = btoa(unescape(encodeURIComponent(content)));
  el.insertAdjacentHTML('beforeend', `
    <div class="msg ${role}">
      <div class="mav">${ava}</div>
      <div class="mr">
        <div class="mb">${body}</div>
        <div style="display:flex;align-items:center;gap:5px;${role==='user'?'justify-content:flex-end':''}">
          <span class="mt">${t}</span>
          <div class="mac">
            <button class="mab" onclick="copyB64('${b64}',this)">📋</button>
          </div>
        </div>
      </div>
    </div>`);
  scrollBot();
}

function copyB64(b64, btn) {
  const text = decodeURIComponent(escape(atob(b64)));
  navigator.clipboard?.writeText(text).then(() => {
    btn.textContent='✓'; setTimeout(()=>btn.textContent='📋',1500);
  });
}

function toggleSearch() {
  S.useSearch = !S.useSearch;
  const btn = document.getElementById('wsb');
  btn.classList.toggle('on', S.useSearch);
  btn.title = S.useSearch ? 'Busca web ATIVA' : 'Busca web desativada';
  toast(S.useSearch ? '🔍 Busca web ativada' : 'Busca web desativada', S.useSearch?'info':'');
}

let _sending = false;
async function sendMsg() {
  if (_sending) return;
  const inp = document.getElementById('ci');
  const text = inp.value.trim();
  if (!text) return;
  if (!S.chatId) await newChat();
  inp.value = ''; inp.style.height = 'auto';
  _sending = true;
  document.getElementById('send-btn').disabled = true;

  appendMsg('user', text);

  const tid = 'ty-' + Date.now();
  document.getElementById('msgs').insertAdjacentHTML('beforeend', `
    <div class="msg assistant" id="${tid}">
      <div class="mav">${document.getElementById('ai-face-sb')?.textContent||'🌀'}</div>
      <div class="mr"><div class="mb">
        <div class="typing"><div class="td"></div><div class="td"></div><div class="td"></div></div>
      </div></div>
    </div>`);
  scrollBot();

  try {
    const resp = await fetch(`/api/conversations/${S.chatId}/messages`, {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({content:text, use_search: S.useSearch})
    });
    const typEl = document.getElementById(tid);
    const bbl = typEl?.querySelector('.mb');
    if (bbl) bbl.innerHTML = '';
    let full = '';
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      buf += decoder.decode(value,{stream:true});
      const lines = buf.split('\n');
      buf = lines.pop();
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          try {
            const d = JSON.parse(line.slice(6));
            if (!d.done && d.c) {
              full += d.c;
              if (bbl) { bbl.innerHTML = md(full); scrollBot(); }
            }
            if (d.done) {
              const fresh = await api('/api/conversations/'+S.chatId);
              document.getElementById('chat-title').textContent = fresh.conversation.title;
              document.getElementById('tb-title').textContent = fresh.conversation.title;
              loadHistory();
            }
          } catch(e) {}
        }
      }
    }
  } catch(e) {
    const bbl = document.getElementById(tid)?.querySelector('.mb');
    if (bbl) bbl.textContent = '⚠️ Erro: '+e.message;
  }

  _sending = false;
  document.getElementById('send-btn').disabled = false;
  document.getElementById('ci').focus();
}

function onKey(e) { if (e.key==='Enter'&&!e.shiftKey) { e.preventDefault(); sendMsg(); } }
function resizeTA(el) { el.style.height='auto'; el.style.height=Math.min(el.scrollHeight,130)+'px'; }
function scrollBot() {
  const w = document.getElementById('msg-wrap');
  if (w) w.scrollTo({top:w.scrollHeight,behavior:'smooth'});
}

async function deleteCurrentChat() {
  if (!S.chatId) return;
  if (!confirm('Deletar esta conversa?')) return;
  await api('/api/conversations/'+S.chatId,'DELETE');
  S.chatId = null;
  loadHistory();
  showPage('home');
  toast('Conversa deletada','success');
}

async function delConv(id) {
  await api('/api/conversations/'+id,'DELETE');
  if (S.chatId===id) { S.chatId=null; showPage('home'); }
  loadHistory();
}

async function quick(prefix) {
  await newChat();
  document.getElementById('ci').value = prefix;
  document.getElementById('ci').focus();
  resizeTA(document.getElementById('ci'));
}

// ═══════════════════════════════════════════════════════════
//  HOME AGENTS
// ═══════════════════════════════════════════════════════════
async function loadHomeAgents() {
  const raw = await api('/api/agents');
  S.agents = Array.isArray(raw) ? raw : [];
  document.getElementById('home-agents').innerHTML = S.agents.slice(0,4).map(a => `
    <div class="ahc" onclick="openAgentChat(${a.id})">
      <div class="ahc-top">
        <span class="ahc-ava">${a.avatar}</span>
        <div><div class="ahc-n">${esc(a.name)}</div><div class="ahc-r">${esc(a.role)}</div></div>
      </div>
      <div class="bar-wrap"><div class="bar-fill" style="width:${a.fitness}%;background:${a.color}"></div></div>
    </div>`).join('');
}

// ═══════════════════════════════════════════════════════════
//  PROJECTS
// ═══════════════════════════════════════════════════════════
function initProjModal() {
  S.projColor = '#8b5cf6';
  document.getElementById('pj-colors').innerHTML = COLORS.map(c =>
    `<div class="co${c===S.projColor?' sel':''}" style="background:${c}" onclick="pickColor('${c}')"></div>`
  ).join('');
}
function pickColor(c) {
  S.projColor = c;
  document.querySelectorAll('.cp .co').forEach(el => el.classList.toggle('sel', el.style.background===c));
}

async function loadProjects() {
  const ps = await api('/api/projects');
  const el = document.getElementById('proj-grid');
  if (!ps.length) { el.innerHTML='<div class="empty" style="grid-column:1/-1"><div class="empty-i">📁</div><div class="empty-t">Nenhum projeto ainda</div></div>'; return; }
  el.innerHTML = ps.map(p => `
    <div class="pcard" onclick="openProjChat(${p.id})" style="--c:${p.color}">
      <div class="pi">${p.icon}</div>
      <div class="pname">${esc(p.name)}</div>
      <div class="pdesc">${esc(p.description||'Sem descrição')}</div>
      <div class="pmeta">💬 ${p.chat_count} · ${fmtDate(p.created_at)}
        <button class="pdel" onclick="event.stopPropagation();delProj(${p.id})">🗑</button>
      </div>
    </div>`).join('');
}

async function createProject() {
  const name = document.getElementById('pj-n').value.trim();
  if (!name) { toast('Digite o nome','error'); return; }
  await api('/api/projects','POST',{name, description:document.getElementById('pj-d').value, icon:document.getElementById('pj-i').value, color:S.projColor});
  closeModal('mod-proj'); loadProjects(); toast('Projeto criado!','success');
}

async function openProjChat(pid) {
  const c = await api('/api/conversations','POST',{project_id:pid});
  openChat(c.id);
}

async function delProj(id) {
  if (!confirm('Deletar projeto?')) return;
  await api('/api/projects/'+id,'DELETE');
  loadProjects(); toast('Projeto deletado','success');
}

// ═══════════════════════════════════════════════════════════
//  AGENTS
// ═══════════════════════════════════════════════════════════
async function loadAgents() {
  const raw = await api('/api/agents');
  S.agents = Array.isArray(raw) ? raw : [];
  document.getElementById('agents-grid').innerHTML = S.agents.map(a => {
    const stats = [
      {l:'FITNESS',v:a.fitness,c:'#8b5cf6'},{l:'CRIATIV.',v:a.creativity,c:'#ec4899'},
      {l:'CAUTION',v:a.caution,c:'#06b6d4'},{l:'CURIOSID.',v:a.curiosity,c:'#10b981'},
      {l:'ADAPTAT.',v:a.adaptability||50,c:'#f59e0b'},
    ];
    return `<div class="acard" style="--c:${a.color}">
      <div class="at">
        <span class="aa">${a.avatar}</span>
        <div class="an"><div class="aname">${esc(a.name)}</div><div class="arole">${esc(a.role)}</div></div>
        <div class="ast ${a.status}">${a.status}</div>
      </div>
      <div class="agen">GEN ${a.gen} &nbsp;·&nbsp; ${a.messages_count} msgs</div>
      <div class="sl2">${stats.map(s=>`
        <div class="sr">
          <span class="lbl">${s.l}</span>
          <div class="st"><div class="sf" style="width:${s.v}%;background:${s.c}"></div></div>
          <span class="sv">${s.v.toFixed(0)}</span>
        </div>`).join('')}
      </div>
      <div class="abs">
        <button class="ab ev" onclick="evolveAgent(${a.id})">⚡ EVOLVE</button>
        <button class="ab" onclick="openAgentChat(${a.id})">💬 Chat</button>
        <button class="ab dng" onclick="delAgent(${a.id})">🗑</button>
      </div>
    </div>`;
  }).join('');
}

async function evolveAgent(id) {
  const a = await api(`/api/agents/${id}/evolve`,'POST');
  if (a.error) { toast('Erro ao evoluir','error'); return; }
  S.agents = S.agents.map(x=>x.id===id?a:x);
  loadAgents();
  toast(`${a.name} → GEN ${a.gen}! Fitness:${a.fitness.toFixed(1)}`,'success');
}

function openAgentChat(id) {
  const a = S.agents.find(x=>x.id===id); if (!a) return;
  S.agentId = id; S.agentHist = [];
  document.getElementById('ach-title').textContent = `${a.avatar} ${a.name}`;
  document.getElementById('ach-msgs').innerHTML = `<div style="font-size:12px;color:var(--t3);padding:6px;text-align:center">${esc(a.role)}</div>`;
  document.getElementById('ach-inp').value = '';
  openModal('mod-agent-chat');
  setTimeout(()=>document.getElementById('ach-inp').focus(),200);
}

async function sendAgentMsg() {
  const inp = document.getElementById('ach-inp');
  const msg = inp.value.trim();
  if (!msg || !S.agentId) return;
  inp.value = '';
  const el = document.getElementById('ach-msgs');
  const a = S.agents.find(x=>x.id===S.agentId);
  el.insertAdjacentHTML('beforeend',`<div class="msg user" style="margin-bottom:7px">
    <div class="mav" style="background:linear-gradient(135deg,#1d4ed8,#2563eb)">👤</div>
    <div class="mr"><div class="mb" style="background:linear-gradient(135deg,var(--p2),var(--p));color:#fff">${esc(msg)}</div></div>
  </div>`);
  el.scrollTop = el.scrollHeight;
  S.agentHist.push({role:'user',content:msg});
  const res = await api(`/api/agents/${S.agentId}/chat`,'POST',{message:msg,history:S.agentHist.slice(-10)});
  if (res.response) {
    S.agentHist.push({role:'assistant',content:res.response});
    el.insertAdjacentHTML('beforeend',`<div class="msg assistant" style="margin-bottom:7px">
      <div class="mav" style="background:${a?.color||'var(--p)'};">${a?.avatar||'🤖'}</div>
      <div class="mr"><div class="mb">${md(res.response)}</div></div>
    </div>`);
    el.scrollTop = el.scrollHeight;
  }
}

async function createAgent() {
  const name = document.getElementById('na-n').value.trim();
  if (!name) { toast('Digite o nome','error'); return; }
  await api('/api/agents','POST',{name,role:document.getElementById('na-r').value,system_prompt:document.getElementById('na-p').value});
  closeModal('mod-agent'); loadAgents(); loadHomeAgents(); toast('Agente criado!','success');
}

async function delAgent(id) {
  if (!confirm('Deletar agente?')) return;
  await api('/api/agents/'+id,'DELETE');
  loadAgents(); loadHomeAgents(); toast('Agente deletado','success');
}

// ═══════════════════════════════════════════════════════════
//  CONSCIOUSNESS
// ═══════════════════════════════════════════════════════════
async function loadConsciousness() {
  const [stream,vitals] = await Promise.all([api('/api/consciousness?limit=80'),api('/api/vitals')]);
  const el = document.getElementById('cons-stream');
  el.innerHTML = stream.length
    ? stream.map(s=>`<div class="ce ${s.type}">
        <div class="ce-top"><span class="ce-ag">${esc(s.agent)}</span><span class="ce-ty">${s.type}</span><span class="ce-tm">${s.time}</span></div>
        <div class="ce-c">${esc(s.content)}</div>
      </div>`).join('')
    : '<div class="empty"><div class="empty-i">🌐</div><div class="empty-t">Aguardando atividade…</div></div>';
  el.scrollTop = el.scrollHeight;

  document.getElementById('vitals-cont').innerHTML = [
    ['AGENTS',`${vitals.agents_online}/${vitals.total_agents}`],
    ['GEN MAX',vitals.network_gen],
    ['FITNESS AVG',vitals.avg_fitness+'%'],
    ['MENSAGENS',vitals.messages],
    ['MEMÓRIAS',vitals.memories],
    ['EVOLUÇÕES',vitals.evolutions||0],
    ['TRANSMISS.',vitals.transmissions],
    ['CULTURA',vitals.culture_stage||'nascimento'],
    ['PROVIDER',vitals.provider],
  ].map(([k,v])=>`<div class="vr"><span class="vl">${k}</span><span class="vv">${v}</span></div>`).join('');
}

// ═══════════════════════════════════════════════════════════
//  MEMORY
// ═══════════════════════════════════════════════════════════
async function loadMemory() {
  const mems = await api('/api/memories');
  const el = document.getElementById('mem-list');
  el.innerHTML = mems.length
    ? mems.map(m=>`<div class="mi">
        <span class="mimp">⭐ ${m.importance}</span>
        <div class="mt2">${esc(m.content)}</div>
        <button class="mdel" onclick="delMemory(${m.id})">✕</button>
      </div>`).join('')
    : '<div class="empty"><div class="empty-i">🧠</div><div class="empty-t">Nenhuma memória</div></div>';
}

async function addMemory() {
  const c = document.getElementById('m-c').value.trim();
  if (!c) { toast('Conteúdo obrigatório','error'); return; }
  await api('/api/memories','POST',{content:c,importance:parseInt(document.getElementById('m-i').value)||5});
  closeModal('mod-mem'); loadMemory(); toast('Memória salva!','success');
}

async function delMemory(id) {
  await api('/api/memories/'+id,'DELETE'); loadMemory();
}

// ═══════════════════════════════════════════════════════════
//  SKILLS
// ═══════════════════════════════════════════════════════════
const DEF_SKILLS = [
  {name:'Analista de Código',description:'Analisa código, detecta bugs e sugere melhorias',category:'codigo',uses:12},
  {name:'Gerador de Ideias',description:'Brainstorming criativo para qualquer desafio',category:'criacao',uses:8},
  {name:'Pesquisador Web',description:'Sintetiza informações da web sobre qualquer tema',category:'pesquisa',uses:15},
  {name:'Escritor',description:'Cria e melhora textos e documentação',category:'criacao',uses:6},
  {name:'Debug Expert',description:'Detecta e corrige erros automaticamente',category:'codigo',uses:20},
  {name:'Tradutor',description:'Traduz textos entre idiomas com precisão',category:'geral',uses:9},
];

async function loadSkills() {
  let sk = await api('/api/skills');
  if (!sk.length) sk = DEF_SKILLS;
  document.getElementById('skills-grid').innerHTML = sk.map(s=>`
    <div class="kc">
      <div class="kcat">${s.category||'geral'}</div>
      <div class="kname">${esc(s.name)}</div>
      <div class="kdesc">${esc(s.description)}</div>
      <div class="kuses">Usado ${s.uses||0}×</div>
    </div>`).join('');
}

async function createSkill() {
  const name = document.getElementById('sk-n').value.trim();
  if (!name) { toast('Digite o nome','error'); return; }
  await api('/api/skills','POST',{name,description:document.getElementById('sk-d').value,category:document.getElementById('sk-c').value});
  closeModal('mod-skill'); loadSkills(); toast('Skill criada!','success');
}

// ═══════════════════════════════════════════════════════════
//  EVOLUTION
// ═══════════════════════════════════════════════════════════
async function loadEvolution() {
  const [log, stats] = await Promise.all([api('/api/evolution/log'), api('/api/stats')]);
  document.getElementById('evo-stats').innerHTML = [
    {i:'🧬',l:'Evoluções',v:stats.evolutions||0},
    {i:'🤖',l:'Agentes',v:stats.agents},
    {i:'🌍',l:'Cultura',v:stats.culture_stage||'nascimento'},
    {i:'📊',l:'Total Msgs',v:stats.messages},
  ].map(s=>`<div class="tc"><div class="ti">${s.i}</div><div class="tv">${s.v}</div><div class="tl">${s.l}</div></div>`).join('');

  document.getElementById('evo-log').innerHTML = log.length
    ? log.map(e=>`<div class="ec${e.applied?' applied':''}">
        <div class="ev">v${e.version}</div>
        <div class="ed">${esc(e.description)}</div>
        <div class="etime">${fmtDate(e.created_at)}</div>
      </div>`).join('')
    : '<div class="empty"><div class="empty-i">🧬</div><div class="empty-t">Nenhuma evolução ainda</div></div>';
}

async function triggerEvolution() {
  toast('🧬 Iniciando ciclo de evolução…','info');
  await api('/api/evolution/trigger','POST');
  setTimeout(()=>{ loadEvolution(); loadAgents(); toast('Evolução concluída!','success'); }, 3000);
}

// ═══════════════════════════════════════════════════════════
//  SEARCH
// ═══════════════════════════════════════════════════════════
async function doSearch() {
  const q = document.getElementById('search-inp').value.trim();
  if (!q) return;
  document.getElementById('search-res').innerHTML = '<div class="empty"><div class="empty-i">⏳</div><div class="empty-t">Buscando…</div></div>';
  const data = await api('/api/search','POST',{query:q});
  const results = data.results || [];
  document.getElementById('search-res').innerHTML = results.length
    ? results.map(r=>`<div class="sres" onclick="quick('${esc(r.snippet.replace(/'/g,"'"))}')">
        <div class="sres-t">${esc(r.title||'Resultado')}</div>
        <div class="sres-s">${esc(r.snippet||'')}</div>
        ${r.url?`<div class="sres-u">${esc(r.url)}</div>`:''}
      </div>`).join('')
    : '<div class="empty"><div class="empty-i">🔍</div><div class="empty-t">Nenhum resultado</div></div>';
}

// ═══════════════════════════════════════════════════════════
//  TELEMETRY
// ═══════════════════════════════════════════════════════════
async function loadTelemetry() {
  const [stats, rawAgents] = await Promise.all([api('/api/stats'),api('/api/agents')]);
  const agents = Array.isArray(rawAgents) ? rawAgents : [];
  document.getElementById('tele-stats').innerHTML = [
    {i:'💬',l:'Conversas',v:stats.conversations},
    {i:'📨',l:'Mensagens',v:stats.messages},
    {i:'📁',l:'Projetos',v:stats.projects},
    {i:'🤖',l:'Agentes',v:stats.agents},
    {i:'🧠',l:'Memórias',v:stats.memories},
    {i:'⚡',l:'Skills',v:stats.skills},
    {i:'🧬',l:'Evoluções',v:stats.evolutions||0},
    {i:'🔍',l:'Buscas',v:stats.searches||0},
  ].map(s=>`<div class="tc"><div class="ti">${s.i}</div><div class="tv">${s.v}</div><div class="tl">${s.l}</div></div>`).join('');

  document.getElementById('tele-agents').innerHTML = agents.map(a=>`
    <div style="display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid rgba(255,255,255,.04)">
      <span>${a.avatar}</span><span style="flex:1;font-size:13px;font-weight:600">${esc(a.name)}</span>
      <span style="font-size:11px;color:var(--t3)">GEN ${a.gen}</span>
      <div style="width:80px;height:5px;background:var(--s2);border-radius:3px">
        <div style="width:${a.fitness}%;height:100%;background:${a.color};border-radius:3px"></div>
      </div>
      <span style="font-size:11px;color:var(--pl);width:36px;text-align:right">${a.fitness.toFixed(0)}</span>
    </div>`).join('');
}

// ═══════════════════════════════════════════════════════════
//  BACKUP
// ═══════════════════════════════════════════════════════════
async function exportBackup() {
  const link = document.createElement('a');
  link.href = '/api/backup/export'; link.click();
  const stats = await api('/api/stats');
  document.getElementById('export-info').textContent = `${stats.conversations} chats · ${stats.messages} msgs`;
  toast('✅ Backup exportado! Salve em nuvem.','success');
}

async function importBackup(input) {
  const file = input.files[0]; if (!file) return;
  const fd = new FormData(); fd.append('file',file);
  const r = await fetch('/api/backup/import',{method:'POST',body:fd});
  const d = await r.json();
  const res = document.getElementById('import-res');
  if (d.ok) {
    res.style.display='block';
    res.style.color='var(--green)';
    res.style.background='rgba(16,185,129,.1)';
    res.style.border='1px solid rgba(16,185,129,.3)';
    res.textContent=`✓ Importado: ${d.imported.conversations} chats, ${d.imported.messages} msgs, ${d.imported.agents||0} agentes, ${d.imported.skills||0} skills`;
    loadHistory(); loadHomeAgents();
    toast('Backup restaurado!','success');
  } else {
    res.style.display='block'; res.style.color='var(--red)';
    res.textContent='✗ Erro: '+(d.error||'Arquivo inválido');
    toast('Erro ao importar','error');
  }
  input.value='';
}

async function clearChats() {
  if (!confirm('Apagar TODOS os chats? Faça backup primeiro!')) return;
  const convs = await api('/api/conversations');
  await Promise.all(convs.map(c=>api('/api/conversations/'+c.id,'DELETE')));
  S.chatId=null; loadHistory(); showPage('home'); toast('Chats apagados','success');
}

async function clearMemories() {
  if (!confirm('Limpar TODAS as memórias?')) return;
  const mems = await api('/api/memories');
  await Promise.all(mems.map(m=>api('/api/memories/'+m.id,'DELETE')));
  toast('Memórias limpas','success');
}

// ═══════════════════════════════════════════════════════════
//  IDENTITY
// ═══════════════════════════════════════════════════════════
const FACE_OPTIONS = ['🌀','🤖','🧠','⚡','🔮','🌐','🎯','✨','🛡️','🔗','💡','🌟','🦾','🧬','👾'];
let _faceIdx = 0;

function changeFace() {
  _faceIdx = (_faceIdx + 1) % FACE_OPTIONS.length;
  document.getElementById('ai-face-inp').value = FACE_OPTIONS[_faceIdx];
  updateFacePreview();
  scheduleIdentSave();
}

function updateFacePreview() {
  const face = document.getElementById('ai-face-inp').value || '🌀';
  document.getElementById('face-big').textContent = face;
  document.getElementById('ai-face-sb').textContent = face;
}

async function loadIdentityUI() {
  const s = await api('/api/settings');
  document.getElementById('ai-name-inp').value = s.ai_name || 'KokusenAI';
  document.getElementById('ai-face-inp').value = s.ai_face || '🌀';
  document.getElementById('ai-color-inp').value = s.ai_color || '#8b5cf6';
  document.getElementById('pname').value = s.profile_name || '';
  document.getElementById('pbio').value = s.profile_bio || '';
  document.getElementById('pemail').value = s.profile_email || '';

  const name = s.ai_name || 'KokusenAI';
  const face = s.ai_face || '🌀';
  const uname = s.profile_name || 'Usuário';

  document.getElementById('ai-name-sb').textContent = name;
  document.getElementById('ai-face-sb').textContent = face;
  document.getElementById('face-big').textContent = face;
  document.getElementById('face-name').textContent = name;
  document.getElementById('face-sub').textContent = uname ? `IA de ${uname}` : 'IA Autônoma Evolutiva';
  document.getElementById('sb-ava').textContent = uname ? uname[0].toUpperCase() : '🌀';
  document.getElementById('sb-name').textContent = uname;
  document.getElementById('home-title').textContent = uname ? `Olá, ${uname.split(' ')[0]}! 👋` : 'O que você quer criar hoje?';
  document.getElementById('home-sub').textContent = name + ' — IA autônoma, evolutiva e multi-provider';

  try { document.querySelector('title').textContent = name + ' v3'; } catch(e) {}
}

let _identTimer;
function scheduleIdentSave() {
  clearTimeout(_identTimer);
  _identTimer = setTimeout(async () => {
    await api('/api/settings','POST',{
      ai_name: document.getElementById('ai-name-inp').value,
      ai_face: document.getElementById('ai-face-inp').value,
      ai_color: document.getElementById('ai-color-inp').value,
      profile_name: document.getElementById('pname').value,
      profile_bio: document.getElementById('pbio').value,
      profile_email: document.getElementById('pemail').value,
    });
    loadIdentityUI();
    toast('Identidade salva','success');
  }, 800);
}

// ═══════════════════════════════════════════════════════════
//  SETTINGS
// ═══════════════════════════════════════════════════════════
async function loadSettings() {
  const s = await api('/api/settings');
  S.settings = s;
  const prov = s.api_provider || 'groq';
  const provEl = document.getElementById('s-prov');
  if (provEl) provEl.value = prov;
  fillModels(prov, s[`model_${prov}`]);
  if (document.getElementById('s-key')) document.getElementById('s-key').value = '';
  if (document.getElementById('s-oll')) document.getElementById('s-oll').value = s.ollama_url || 'http://localhost:11434';
  if (document.getElementById('s-hf')) document.getElementById('s-hf').value = '';
  if (document.getElementById('s-coh')) document.getElementById('s-coh').value = '';
  const ks = document.getElementById('key-st');
  if (ks) ks.textContent = s.has_api_key==='true' ? `✓ ${s.api_key_masked||'***'}` : '⚠ Não configurada';
  setTog('t-title',s.auto_title!=='false');
  setTog('t-mem',s.auto_memory!=='false');
  setTog('t-cons',s.consciousness_active!=='false');
  setTog('t-search',s.web_search_enabled!=='false');
  setTog('t-evo',s.auto_evolve!=='false');
  showProviderFields(prov);
  const badge = document.getElementById('home-badge');
  const mname = document.getElementById('home-model');
  if (badge) badge.textContent = prov.toUpperCase();
  if (mname) mname.textContent = s.has_api_key==='true'||(prov==='ollama'||prov==='huggingface') ? (s[`model_${prov}`]||prov) : 'Configure sua API →';
}

function setTog(id,on) { const el=document.getElementById(id); if(el){el.className='tog'+(on?' on':'');} }

function fillModels(prov,cur) {
  const el = document.getElementById('s-model'); if (!el) return;
  el.innerHTML = (MODELS[prov]||[]).map(m=>`<option value="${m}"${m===cur?' selected':''}>${m}</option>`).join('');
}

function showProviderFields(prov) {
  const oll = document.getElementById('ollama-group');
  const hf = document.getElementById('hf-group');
  const coh = document.getElementById('coh-group');
  const kg = document.getElementById('key-group');
  if (oll) oll.style.display = prov==='ollama' ? 'block' : 'none';
  if (hf) hf.style.display = prov==='huggingface' ? 'block' : 'none';
  if (coh) coh.style.display = prov==='cohere' ? 'block' : 'none';
  if (kg) kg.style.display = (prov==='ollama'||prov==='huggingface') ? 'none' : 'block';
}

function onProvChange() {
  const p = document.getElementById('s-prov').value;
  fillModels(p, S.settings[`model_${p}`]);
  showProviderFields(p);
  saveSett();
}

let _keyTimer;
function scheduleKeySave() { clearTimeout(_keyTimer); _keyTimer = setTimeout(saveSett, 900); }

async function saveSett() {
  const p = document.getElementById('s-prov')?.value;
  const k = document.getElementById('s-key')?.value;
  const m = document.getElementById('s-model')?.value;
  const oll = document.getElementById('s-oll')?.value;
  const hf = document.getElementById('s-hf')?.value;
  const coh = document.getElementById('s-coh')?.value;
  const data = {api_provider:p};
  if (k) data.api_key = k;
  if (m && p) data[`model_${p}`] = m;
  if (oll) data.ollama_url = oll;
  if (p === 'huggingface') data.hf_api_key = hf || '';
  if (p === 'cohere') data.cohere_key = coh || '';
  if (hf && p !== 'huggingface') data.hf_api_key = hf;
  if (coh && p !== 'cohere') data.cohere_key = coh;
  await api('/api/settings','POST',data);
  const ok = document.getElementById('save-ok');
  if (ok) { ok.style.display='flex'; setTimeout(()=>ok.style.display='none',2000); }
  loadSettings();
}

async function togSett(key,elId) {
  const el = document.getElementById(elId);
  const on = el.classList.contains('on');
  el.classList.toggle('on');
  await api('/api/settings','POST',{[key]:on?'false':'true'});
}

// ═══════════════════════════════════════════════════════════
//  MODAL
// ═══════════════════════════════════════════════════════════
function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('open');
}
function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('open');
}
document.addEventListener('click', e => {
  if (e.target.classList.contains('moverlay')) e.target.classList.remove('open');
});
document.addEventListener('keydown', e => {
  if (e.key==='Escape') document.querySelectorAll('.moverlay.open').forEach(m=>m.classList.remove('open'));
});

// ═══════════════════════════════════════════════════════════
//  REFRESH LOOPS
// ═══════════════════════════════════════════════════════════
function startLoops() {
  setInterval(()=>{ if(S.page==='consciousness') loadConsciousness(); }, 7000);
  setInterval(()=>{ if(S.page==='agents') loadAgents(); }, 12000);
  setInterval(()=>{ if(S.page==='evolution') loadEvolution(); }, 30000);
  setInterval(loadHistory, 25000);
}

// ═══════════════════════════════════════════════════════════
//  UTILS
// ═══════════════════════════════════════════════════════════
async function api(url, method='GET', body=null) {
  try {
    const opts = {method, headers:{}};
    if (body) { opts.headers['Content-Type']='application/json'; opts.body=JSON.stringify(body); }
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  } catch(e) {
    console.error('API error:', url, e);
    return {};
  }
}

function esc(s) {
  if (!s) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function md(text) {
  if (!text) return '';
  let s = String(text);
  const codes = [];

  // 1. Extrai blocos de código ANTES de escapar (preserva conteúdo)
  s = s.replace(/```(\w*)\r?\n?([\s\S]*?)```/g, (_, lang, code) => {
    codes.push(`<pre><code class="lang-${lang||'text'}">${esc(code.trim())}</code></pre>`);
    return `\x00CODE${codes.length-1}\x00`;
  });
  // Inline code
  s = s.replace(/`([^`\n]+)`/g, (_, c) => {
    codes.push(`<code>${esc(c)}</code>`);
    return `\x00CODE${codes.length-1}\x00`;
  });

  // 2. Escapa HTML do texto restante
  s = esc(s);

  // 3. Headings
  s = s.replace(/^### (.+)$/gm, '<h3>$1</h3>');
  s = s.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  s = s.replace(/^# (.+)$/gm, '<h1>$1</h1>');

  // 4. Bold / italic
  s = s.replace(/\*\*\*([^*\n]+)\*\*\*/g, '<strong><em>$1</em></strong>');
  s = s.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/__([^_\n]+)__/g, '<strong>$1</strong>');
  s = s.replace(/\*([^*\n]+)\*/g, '<em>$1</em>');
  s = s.replace(/_([^_\n]+)_/g, '<em>$1</em>');

  // 5. Blockquote (após esc, > vira &gt;)
  s = s.replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>');

  // 6. Listas não-ordenadas — agrupa em <ul>
  s = s.replace(/^[\*\-\•] (.+)$/gm, '<li>$1</li>');
  s = s.replace(/((?:<li>.*<\/li>\n?)+)/g, m => `<ul>${m}</ul>`);

  // 7. Listas ordenadas — agrupa em <ol>
  s = s.replace(/^\d+[\.\)] (.+)$/gm, '<oli>$1</oli>');
  s = s.replace(/((?:<oli>.*<\/oli>\n?)+)/g, m => `<ol>${m.replace(/<\/?oli>/g, m2 => m2.replace('oli','li'))}</ol>`);

  // 8. Links
  s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

  // 9. HR
  s = s.replace(/^-{3,}$/gm, '<hr>');

  // 10. Parágrafos (separa blocos duplos de linha)
  //     Não converte \n dentro de listas/headings já processados
  s = s.replace(/\n\n+/g, '</p><p>');
  s = s.replace(/\n/g, '<br>');
  s = `<p>${s}</p>`;

  // 11. Limpa <p> e <br> desnecessários em volta de elementos de bloco
  s = s.replace(/<p>(<(?:h[1-3]|ul|ol|pre|blockquote|hr)[^>]*>)/g, '$1');
  s = s.replace(/(<\/(?:h[1-3]|ul|ol|pre|blockquote|hr)>)<\/p>/g, '$1');
  s = s.replace(/<br>(<\/(?:ul|ol|pre|h[1-3]|blockquote)>)/g, '$1');

  // 12. Restaura blocos de código
  s = s.replace(/\x00CODE(\d+)\x00/g, (_, i) => codes[parseInt(i)]);

  return s;
}

function toast(msg, type='') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = type ? type : '';
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(()=>el.classList.remove('show'), 2800);
}

function fmtDate(d) {
  try { return new Date(d).toLocaleDateString('pt-BR',{day:'2-digit',month:'short'}); } catch(e) { return d||''; }
}
// ═══════════════════════════════════════════════════════════
//  NOTES
// ═══════════════════════════════════════════════════════════
const NS = { notes:[], cats:[], activeId:null, activeCat:'Todas', saving:false };

async function loadNotes(cat, q) {
  let url = '/api/notes';
  const params = [];
  if (cat && cat !== 'Todas') params.push('category='+encodeURIComponent(cat));
  if (q) params.push('q='+encodeURIComponent(q));
  if (params.length) url += '?' + params.join('&');
  const data = await api(url);
  NS.notes = data.notes || [];
  NS.cats = ['Todas', ...(data.categories || [])];
  renderNoteCats();
  renderNoteList();
}

function renderNoteCats() {
  const el = document.getElementById('notes-cats');
  const catEmoji = {Todas:'📂',Geral:'📄',Diário:'📅',Ideias:'💡',Música:'🎵',Estudo:'📚',Projeto:'📁',Treino:'💪'};
  el.innerHTML = NS.cats.map(c => `
    <div class="ncat-item${c===NS.activeCat?' active':''}" onclick="setNoteCat('${esc(c)}')">
      <span>${catEmoji[c]||'📂'}</span><span>${esc(c)}</span>
    </div>`).join('');
}

function setNoteCat(cat) {
  NS.activeCat = cat;
  loadNotes(cat);
}

function renderNoteList() {
  const el = document.getElementById('notes-list');
  if (!NS.notes.length) {
    el.innerHTML = '<div class="empty" style="padding:24px 10px"><div class="empty-i">📓</div><div class="empty-t">Nenhuma nota</div></div>';
    return;
  }
  el.innerHTML = NS.notes.map(n => `
    <div class="nitem${n.id===NS.activeId?' active':''}" onclick="openNote(${n.id})">
      <div class="nitem-t">${n.pinned?'📌 ':''}${esc(n.title)}</div>
      <div class="nitem-p">${esc((n.content||'').replace(/\\n/g,' ').substring(0,80))}</div>
      <div class="nitem-meta">
        <span class="nitem-cat">${esc(n.category)}</span>
        <span class="nitem-date">${fmtDate(n.updated_at)}</span>
      </div>
    </div>`).join('');
}

async function openNote(id) {
  NS.activeId = id;
  const note = NS.notes.find(n => n.id === id);
  if (!note) return;
  document.getElementById('note-empty').style.display = 'none';
  const form = document.getElementById('note-form');
  form.style.display = 'flex';
  // On mobile, hide list and show editor
  if (window.innerWidth <= 700) {
    document.getElementById('notes-list').style.display = 'none';
    document.getElementById('note-editor').style.display = 'flex';
  }
  document.getElementById('note-title').value = note.title;
  document.getElementById('note-content').value = note.content;
  document.getElementById('note-cat').value = note.category || 'Geral';
  document.getElementById('note-pin-btn').textContent = note.pinned ? '📌' : '📍';
  document.getElementById('note-ai-result').style.display = 'none';
  updateNoteWordCount();
  document.getElementById('note-saved-at').textContent = 'Salvo ' + fmtDate(note.updated_at);
  renderNoteList();
}

async function newNote() {
  const note = await api('/api/notes','POST',{title:'Nova Nota',content:'',category:NS.activeCat==='Todas'?'Geral':NS.activeCat});
  await loadNotes(NS.activeCat);
  NS.activeId = note.id;
  await openNote(note.id);
  setTimeout(()=>document.getElementById('note-title')?.select(),100);
}

let _noteSaveTimer;
function scheduleNoteSave() {
  updateNoteWordCount();
  clearTimeout(_noteSaveTimer);
  _noteSaveTimer = setTimeout(saveCurrentNote, 900);
}

async function saveCurrentNote() {
  if (!NS.activeId || NS.saving) return;
  NS.saving = true;
  const title = document.getElementById('note-title').value || 'Sem título';
  const content = document.getElementById('note-content').value;
  const category = document.getElementById('note-cat').value;
  const note = NS.notes.find(n => n.id === NS.activeId) || {};
  const updated = await api('/api/notes/'+NS.activeId,'PUT',{title,content,category,pinned:note.pinned||0});
  NS.notes = NS.notes.map(n => n.id === NS.activeId ? updated : n);
  document.getElementById('note-saved-at').textContent = 'Salvo agora';
  renderNoteList();
  NS.saving = false;
}

async function toggleNotePin() {
  if (!NS.activeId) return;
  const note = NS.notes.find(n => n.id === NS.activeId);
  if (!note) return;
  const updated = await api('/api/notes/'+NS.activeId,'PUT',{...note, pinned: note.pinned ? 0 : 1});
  NS.notes = NS.notes.map(n => n.id === NS.activeId ? updated : n);
  document.getElementById('note-pin-btn').textContent = updated.pinned ? '📌' : '📍';
  renderNoteList();
  toast(updated.pinned ? 'Nota fixada!' : 'Nota desafixada', 'success');
}

async function deleteCurrentNote() {
  if (!NS.activeId) return;
  if (!confirm('Deletar esta nota?')) return;
  await api('/api/notes/'+NS.activeId,'DELETE');
  NS.activeId = null;
  document.getElementById('note-empty').style.display = 'flex';
  document.getElementById('note-form').style.display = 'none';
  loadNotes(NS.activeCat);
  toast('Nota deletada','success');
}

async function noteAI(action) {
  if (!NS.activeId) return;
  await saveCurrentNote();
  const res = document.getElementById('note-ai-result');
  res.style.display = 'block';
  res.innerHTML = '<div class="typing"><div class="td"></div><div class="td"></div><div class="td"></div></div>';
  const data = await api('/api/notes/'+NS.activeId+'/ai','POST',{action});
  res.innerHTML = md(data.result || '⚠️ Sem resposta');
}

function searchNotes(q) {
  clearTimeout(NS._searchTimer);
  NS._searchTimer = setTimeout(()=>loadNotes(NS.activeCat, q), 400);
}

function updateNoteWordCount() {
  const content = document.getElementById('note-content')?.value || '';
  const words = content.trim() ? content.trim().split(/\s+/).length : 0;
  const el = document.getElementById('note-word-count');
  if (el) el.textContent = `${words} palavra${words!==1?'s':''}`;
}

function now2() { return new Date().toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'}); }
</script>
</body>
</html>"""

# ══════════════════════════════════════════════════════════════
#  STARTUP
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("\n" + "═"*56)
    print("  🌀  KokusenAI v3 SUPREMO — Auto-Evolutivo")
    print("═"*56)
    print(f"  📍  http://localhost:{PORT}")
    print(f"  💾  Banco: {DB_PATH}")
    print(f"  📦  Backups: {BACKUP_DIR}")
    print("  🤖  Providers: Groq · Ollama · HuggingFace · Cohere")
    print("  🧬  Auto-evolução: ATIVA")
    print("  🔍  Busca Web: DuckDuckGo (GRÁTIS)")
    print("  📋  Ctrl+C para encerrar")
    print("═"*56 + "\n")

    try:
        init_db()
        print("  ✓  Banco de dados pronto")
    except Exception as e:
        print(f"  ✗  Erro no banco: {e}")
        sys.exit(1)

    # Workers em background
    threading.Thread(target=_consciousness_worker, daemon=True).start()
    print("  ✓  Consciousness stream ativo")

    threading.Thread(target=_evolution_worker, daemon=True).start()
    print("  ✓  Motor de auto-evolução ativo")

    print(f"\n  👉  Abra no navegador: http://localhost:{PORT}\n")

    try:
        app.run(host="0.0.0.0", port=PORT, debug=False, threaded=True, use_reloader=False)
    except KeyboardInterrupt:
        print("\n  👋  KokusenAI encerrado!\n")
    except Exception as e:
        print(f"\n  ✗  Porta {PORT} ocupada. Tente: PORT=8090 python main.py\n")
        sys.exit(1)
