"""The parameters of an experiment arranged by subject, for a reader rather than a parser.

The documents arrive already filtered (no keys, addresses or paths). Every component (server, each client) is
divided into subjects; each setting gets a readable name and the form that suits it. Settings with no known
name are kept, under a name made from their key: nothing is lost by not being foreseen here.
"""
import json
import re

# key, English, Italian; in the order they are shown.
SUBJECTS = [
    ("general", "General", "Generale"),
    ("time", "Duration and time", "Durata e tempo"),
    ("model", "Language models", "Modelli linguistici"),
    ("agents", "Agents", "Agenti"),
    ("activity", "Daily rhythm", "Ritmo di attività"),
    ("actions", "Actions", "Azioni"),
    ("archetypes", "Archetypes", "Archetipi"),
    ("content", "Content and recommendations", "Contenuti e raccomandazioni"),
    ("social", "Following", "Legami tra agenti"),
    ("turnover", "Arrivals and departures", "Ingressi e uscite"),
    ("opinions", "Opinions", "Opinioni"),
    ("other", "Other", "Altro"),
    ("system", "Infrastructure", "Infrastruttura"),
]

# First matching pattern wins; a key no pattern knows is "other".
PLACES = [(re.compile(pattern), subject) for pattern, subject in (
    (r"^(platform_type|experiment_name|name)$", "general"),
    (r"^(database|redis|logging|ray|server|servers|storage|cluster|resources)(\.|$)", "system"),
    (r"^(namespace|server_name|address|port|min_to_start|timeout_seconds|data_path)$", "system"),
    (r"^llm(_v)?\.(port|address|base_url)$", "system"),
    (r"^llm(_v)?(\.|$)|^agents\.llm_", "model"),
    (r"actions_likelihood", "actions"),
    (r"archetype", "archetypes"),
    (r"hourly_activity|activity_profiles", "activity"),
    (r"opinion|emotion_annotation", "opinions"),
    (r"churn|new_agents|removed_agents|stress|reward", "turnover"),
    (r"follow(?!er_ratio)", "social"),
    (r"recsys|recommend|^posts(\.|$)|attention_window|follower_ratio|thread|visibility|topic|news|feed", "content"),
    (r"(^|\.)(num_days|days|num_slots_per_day|slots|heartbeat_interval|num_rounds)$", "time"),
    (r"^agents(\.|$)|^simulation(\.|$)|^population", "agents"),
)]

NAMES = {
    "platform_type": ("Platform", "Piattaforma"),
    "experiment_name": ("Experiment", "Esperimento"),
    "name": ("Name", "Nome"),
    "client_name": ("Client", "Client"),
    "num_days": ("Simulated days", "Giorni simulati"),
    "days": ("Simulated days", "Giorni simulati"),
    "num_slots_per_day": ("Rounds per day", "Round al giorno"),
    "slots": ("Rounds per day", "Round al giorno"),
    "heartbeat_interval": ("Heartbeat interval", "Intervallo di heartbeat"),
    "model": ("Model", "Modello"),
    "temperature": ("Temperature", "Temperatura"),
    "llm_max_tokens": ("Longest answer (tokens)", "Risposta massima (token)"),
    "llm_agents": ("Models of the agents", "Modelli degli agenti"),
    "visibility_rounds": ("Rounds a post stays visible", "Round di visibilità di un post"),
    "attention_window": ("Attention window (rounds)", "Finestra di attenzione (round)"),
    "reading_from_follower_ratio": ("Reading from followed accounts", "Letture da account seguiti"),
    "max_length_thread_reading": ("Comments read in a thread", "Commenti letti in un thread"),
    "probability_of_daily_follow": ("Daily follow probability", "Probabilità di follow giornaliero"),
    "probability_of_secondary_follow": ("Follow probability after reading", "Probabilità di follow dopo la lettura"),
    "percentage_new_agents_iteration": ("New agents per iteration", "Nuovi agenti per iterazione"),
    "percentage_removed_agents_iteration": ("Agents removed per iteration", "Agenti rimossi per iterazione"),
    "churn_probability": ("Probability of leaving", "Probabilità di abbandono"),
    "inactivity_threshold": ("Rounds of inactivity tolerated", "Inattività tollerata"),
    "churn_percentage": ("Share that may leave", "Quota che può abbandonare"),
    "probability_new_agents": ("Probability of arrivals", "Probabilità di ingressi"),
    "percentage_new_agents": ("Share of new agents", "Quota di nuovi agenti"),
    "half_life_rounds": ("Half-life (rounds)", "Emivita (round)"),
    "decay_function": ("Decay", "Decadimento"),
    "decay_rate": ("Decay rate", "Tasso di decadimento"),
    "min_probability_ratio": ("Lowest share of the probability", "Quota minima della probabilità"),
    "emotion_annotation": ("Emotion annotation", "Annotazione delle emozioni"),
    "agent_downcast": ("Archetypes limit the actions", "Gli archetipi limitano le azioni"),
    "model_name": ("Opinion model", "Modello di opinione"),
    "epsilon": ("Confidence bound ε", "Soglia di confidenza ε"),
    "mu": ("Convergence μ", "Convergenza μ"),
    "theta": ("Threshold θ", "Soglia θ"),
    "cold_start": ("Opinion at the start", "Opinione iniziale"),
    "recsys": ("Recommender", "Recommender"),
    "distribution": ("Distribution", "Distribuzione"),
    "transitions": ("Passing from one to another", "Passaggi dall'uno all'altro"),
    "hourly_activity": ("Activity along the day", "Attività nelle ore del giorno"),
    "activity_profiles": ("Hours of each profile", "Ore di ogni profilo"),
    "actions_likelihood": ("Weight of each action", "Peso di ogni azione"),
    "opinion_groups": ("Opinion groups", "Gruppi di opinione"),
    "topics": ("Topics", "Temi"),
    "discussion_topics": ("Topics", "Temi"),
    "note": ("Note", "Nota"),
    "enabled": ("Enabled", "Attivo"),
}
# Names of sections, used as a heading over their settings.
GROUPS = {
    "llm": ("Text model", "Modello testuale"), "llm_v": ("Image model", "Modello per le immagini"),
    "churn": ("Churn", "Abbandono"), "new_agents": ("New agents", "Nuovi agenti"),
    "follow_action_decay": ("Fading of the will to follow", "Calo della propensione a seguire"),
    "agent_archetypes": ("Archetypes", "Archetipi"), "opinion_dynamics": ("Opinion dynamics", "Dinamica delle opinioni"),
    "parameters": ("Parameters", "Parametri"), "database": ("Database", "Database"), "redis": ("Redis", "Redis"),
    "logging": ("Logs", "Log"), "sqlite": ("SQLite", "SQLite"), "postgresql": ("PostgreSQL", "PostgreSQL"),
    "mysql": ("MySQL", "MySQL"), "posts": ("Posts", "Post"), "server": ("Server", "Server"), "servers": ("Services", "Servizi"),
}
ROOTS = {"simulation", "agents"}   # sections that say nothing about what is in them
HIDDEN = {"<hidden>", "***", "********", "<url>", "", "null", "NULL", "None"}
MOST = 40
SKIPPED = {"note", "_comment", "comment", "client_name"}   # remarks, and what the title already says


def words(key):
    text = key.replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def number(value, language):
    text = f"{value:,.6f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return text.translate(str.maketrans(",.", ".,")) if language == "it" else text


def written(value, language):
    if isinstance(value, bool):
        return ("Sì" if value else "No") if language == "it" else ("Yes" if value else "No")
    if isinstance(value, (int, float)):
        return number(value, language)
    return str(value)


def scalar(value):
    return isinstance(value, (str, int, float, bool)) and not (isinstance(value, str) and value.strip() in HIDDEN)


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def pruned(document):
    """Without what is not in use: other database engines, the details of switched off services."""
    out = dict(document)
    database = out.get("database")
    if isinstance(database, dict) and isinstance(database.get("type"), str):
        out["database"] = {k: v for k, v in database.items() if k == "type" or k == database["type"]}
    redis = out.get("redis")
    if isinstance(redis, dict) and redis.get("enabled") is False:
        out["redis"] = {"enabled": False}
    return out


def shaped(key, value, language):
    """The entry that shows ``value`` as what it is, or None when the section should be opened further."""
    pick = 1 if language == "it" else 0
    label = NAMES[key][pick] if key in NAMES else words(key)
    if isinstance(value, dict) and value:
        values = list(value.values())
        if key == "hourly_activity" and all(numeric(v) for v in values):
            hours = [float(value.get(str(h), value.get(h, 0)) or 0) for h in range(24)]
            return dict(kind="profile", label=label, values=hours)
        if key == "activity_profiles":
            rows = []
            for name, hours in value.items():
                found = sorted({int(h) for h in str(hours).split(",") if h.strip().isdigit() and int(h) < 24})
                rows.append(dict(label=str(name), hours=found))
            return dict(kind="hours", label=label, rows=rows)
        if key in ("distribution", "actions_likelihood") and all(numeric(v) for v in values):
            total = sum(v for v in values if v > 0) or 1
            items = sorted(((k, v) for k, v in value.items() if v > 0), key=lambda item: -item[1])
            return dict(kind="shares", label=label,
                        items=[dict(label=words(str(k)), value=v / total,
                                    text=number(round(100 * v / total, 1), language) + "%") for k, v in items],
                        unused=[words(str(k)) for k, v in value.items() if v <= 0])
        if key == "transitions" and all(isinstance(v, dict) and all(numeric(x) for x in v.values()) for v in values):
            names = list(value)
            return dict(kind="matrix", label=label, names=[words(str(n)) for n in names],
                        rows=[[float(value[a].get(b, 0)) for b in names] for a in names])
        if key == "opinion_groups":
            found = [(k, v) for k, v in value.items()
                     if isinstance(v, list) and len(v) == 2 and all(numeric(x) for x in v)]
            if len(found) == len(value):
                return dict(kind="ranges", label=label,
                            items=[{"label": str(k), "from": float(a), "to": float(b)} for k, (a, b) in found])
        return None
    if isinstance(value, list):
        if not value or all(v is None for v in value):
            return None
        if all(scalar(v) for v in value):
            return dict(kind="chips", label=label, items=[written(v, language) for v in value[:MOST]])
        note = "{n} voci: aprire il file" if language == "it" else "{n} entries: open the file"
        return dict(kind="value", label=label, value=note.format(n=len(value)))
    if not scalar(value):
        return None
    if isinstance(value, bool):
        return dict(kind="flag", label=label, on=value)
    if key == "llm_max_tokens" and value == -1:
        text = "Nessun limite" if language == "it" else "No limit"
    elif key.endswith(("port", "seed", "id")):
        text = str(value)      # a number that names something is not counted
    elif key in ("model_name", "decay_function", "cold_start") and isinstance(value, str):
        text = words(value)
    else:
        text = written(value, language)
    return dict(kind="text" if len(text) > 40 else "value", label=label, value=text)


def entries(document, language, path=(), group=()):
    """(subject, group title, entry) for every setting of a document."""
    pick = 1 if language == "it" else 0
    for key, value in document.items():
        key = str(key)
        if key in SKIPPED:
            continue
        here = path + (key,)
        entry = shaped(key, value, language)
        if entry is None and isinstance(value, dict):
            name = [] if key in ROOTS else [GROUPS[key][pick] if key in GROUPS else words(key)]
            yield from entries(value, language, here, group + tuple(name))
        elif entry is not None:
            dotted = ".".join(here)
            subject = next((s for pattern, s in PLACES if pattern.search(dotted)), "other")
            entry["key"] = dotted
            yield subject, " · ".join(group), entry


def without(document, pattern):
    """The document without the settings, at any depth, whose name matches ``pattern``."""
    return {key: without(value, pattern) if isinstance(value, dict) else value
            for key, value in document.items() if not pattern.search(str(key))}


# Written on both sides, but only one is obeyed: the other is left out, or the two seem to disagree.
CLIENT_DECIDES = re.compile("archetype")        # dropped from the server when there are clients to ask
SERVER_DECIDES = re.compile("stress_?reward")   # one for the whole experiment: dropped from the clients


# Meaningless without agents that use a model, yet written all the same, with default values.
OF_MODELS = re.compile(r"(^|_)llm(_|$)|^memory(_|$)")


def rules_only(clients, llm):
    """Whether no agent uses a language model: YSocial says so (``llm`` False), or every client does."""
    return llm is False or bool(clients) and all(dig(data, "agents", "llm_agents") == [None] for _, data in clients)


def component(title, document, language):
    pick = 1 if language == "it" else 0
    found = {}
    for subject, group, entry in entries(pruned(document), language):
        found.setdefault(subject, {}).setdefault(group, []).append(entry)
    subjects = []
    for key, *names in SUBJECTS:
        if key in found:
            # Plain settings first, then the named groups.
            groups = sorted(found[key].items(), key=lambda item: item[0] != "")
            subjects.append(dict(key=key, title=names[pick], count=sum(len(items) for _, items in groups),
                                 groups=[dict(title=name, entries=items) for name, items in groups]))
    return dict(title=title, subjects=subjects)


def dig(document, *keys):
    for key in keys:
        document = document.get(key) if isinstance(document, dict) else None
    return document


def highlights(server, clients, language, no_model):
    """The few figures that tell one run from another."""
    pick = 1 if language == "it" else 0

    def first(*paths):
        for document in [client for _, client in clients] + [server]:
            for path in paths:
                value = dig(document, *path.split("."))
                if scalar(value):
                    return value
        return None

    found = [
        (("Platform", "Piattaforma"), first("platform_type")),
        (("Days", "Giorni"), first("simulation.num_days", "simulation.days", "num_days")),
        (("Rounds per day", "Round al giorno"), first("simulation.num_slots_per_day", "simulation.slots")),
        (("Clients", "Client"), len(clients) or None),
        (("Model", "Modello"), ("None (rules)", "Nessuno (regole)")[pick] if no_model else first("llm.model")),
        (("Temperature", "Temperatura"), None if no_model else first("llm.temperature")),
        (("Recommender", "Recommender"), first("recsys", "simulation.recsys", "recsys.name")),
        (("Opinions", "Opinioni"), first("opinion_dynamics.model_name")
         if dig(clients[0][1] if clients else {}, "opinion_dynamics", "enabled") is not False else None),
    ]
    out = []
    for names, value in found:
        if value is not None:
            text = str(value) if names[0] in ("Days", "Rounds per day") else written(value, language)
            if names[0] == "Opinions":
                text = words(str(value))
            if names[0] == "Days" and value in (0, -1):
                text = ("Open-ended", "Senza fine")[pick]
            out.append(dict(label=names[pick], value=words(text) if names[0] == "Platform" else text))
    return out


def arrange(documents, language="en", llm=None):
    """``documents``: ``server`` (dict) and ``clients`` (name and dict each), filtered.

    ``llm``: whether YSocial records that the experiment has LLM agents, None when it does not say.
    """
    server = documents.get("server") or {}
    clients = [(str(c.get("name") or ""), c.get("data") or {}) for c in documents.get("clients") or []]
    no_model = rules_only(clients, llm)
    if no_model:
        server = without(server, OF_MODELS)
        clients = [(name, without(data, OF_MODELS)) for name, data in clients]
    parts = [component("Server", without(server, CLIENT_DECIDES) if clients else server, language)]
    clients = [(name, without(data, SERVER_DECIDES)) for name, data in clients]
    for index, (name, data) in enumerate(clients, 1):
        title = "Client" if len(clients) == 1 else name or f"Client {index}"
        parts.append(component(title, data, language))
    return dict(highlights=highlights(server, clients, language, no_model), components=[p for p in parts if p["subjects"]])
