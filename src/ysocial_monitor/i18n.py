"""Translate display labels only. Keep the collector schema and user input unchanged."""
from .engine import CFG

def tr(en, it):
    return it if CFG["language"] == "it" else en

EN = {
    "Finiti":"Completed", "Piano":"Scheduled", "Fermi":"Stopped", "Falliti":"Failed",
    "Storico":"History", "Risorse":"Resources", "Dischi":"Storage", "Avvisi":"Alerts",
    "Senza gruppo":"Ungrouped", "Fuori piano":"Unscheduled", "Senza LLM":"No LLM",
    "N/D":"N/A", "stato":"status", "giorni":"days", "piano":"schedule",
    "assente":"missing", "presente":"present", "altro UID":"different UID",
    "PID ASSENTE":"MISSING PID", "ASSENTE":"MISSING", "IN ATTESA":"WAITING",
    "non attivo":"inactive", "PAUSA":"PAUSED", "DATI OBSOLETI":"STALE DATA",
    "ordine":"order", "nome":"name", "progresso":"progress", "entrambi":"both",
    "Archivio assente o UUID inatteso":"Archive missing or UUID mismatch",
    "Timer archivio non attivo o non accessibile":"Archive timer inactive or unavailable",
    "Spazio locale sotto soglia":"Local free space below threshold",
    "locale: esaurimento stimato entro 24h al ritmo attuale":"Local disk may fill within 24 hours at current rate",
    "Scheduler: slot potenzialmente liberi con coda presente":"Scheduler may have free slots despite queued jobs",
    "Primo campionamento in corso":"Waiting for first sample",
    "Interfaccia web non risponde":"Web interface not responding",
}
IT = {"Overview":"Panoramica","Live":"Attivi","Archive":"Archivio","Local":"Locale",
      "agents":"agenti","posts":"post","reactions":"reazioni","mentions":"menzioni",
      "STARTING":"AVVIO","SLOW":"LENTO","STALLED":"IN STALLO","INCONSISTENT":"INCOERENTE",
      "FAILED":"FALLITO","WAIT":"ATTESA","PENDING":"IN ATTESA","BLOCKED":"BLOCCATO",
      "RETAINED":"TRATTENUTO","ARCHIVE":"ARCHIVIO","LOCAL":"LOCALE","BROKEN":"LINK ROTTO"}

def label(value):
    return (IT if CFG["language"]=="it" else EN).get(value,value)

def alert(message):
    if message.startswith("#"):
        parts=message.rsplit("  ·  ",2)
        return "  ·  ".join([parts[0],*(label(x) for x in parts[1:])])
    if message.startswith("Archiviatore: "):
        return tr("Archiver: ","Archiviatore: ")+message.split(": ",1)[1]
    return label(message)

def model(row):
    return label(row["model"]) if row.get("model") in ("N/D","Senza LLM") else row["model"]

def group_name(row):
    return row["group"] if row.get("exp_group") else label(row["group"])

def plan_name(row):
    return row["schedule"] if row["groups"] else label(row["schedule"])
