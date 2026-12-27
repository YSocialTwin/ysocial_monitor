"""What SimulationShelf stored, arranged for reading: sections, guiding questions, charts and comments.

The questions, the "how to read" notes and most sentences are those of the plugin's comparison pages. The result
is plain data, so that any client (the app, ``ysocial-stats show``) only has to draw it.
"""
import json
import re
import time

LINE_POINTS = 120
SCATTER_POINTS = 200

IT = {
    "Server": "Server", "Client": "Client", "Parameter": "Parametro", "Value": "Valore", "Measure": "Misura",
    "What changes together with the parameters?": "Cosa cambia insieme ai parametri?",
    "A is the reference. Each difference is the value of the other configuration minus A’s. When more than one setting differs, the effect cannot be attributed to one of them.":
        "A è il riferimento. Ogni differenza è il valore dell'altra configurazione meno quello di A. Se cambia più di un parametro, l'effetto non si può attribuire a uno solo.",
    "Which settings differ is not shown: it takes show_config = true on the server.":
        "I parametri diversi non sono mostrati: serve show_config = true sul server.",
    "{x}: no setting differs from A.": "{x}: nessun parametro diverso da A.",
    "What differs: A and {x}": "Cosa cambia: A e {x}",
    "{n} settings differ: the effect cannot be attributed to one.":
        "Cambiano {n} parametri: l'effetto non si può attribuire a uno solo.",
    "Gini of recommendations per content": "Gini delle raccomandazioni per contenuto",
    "Contents recommended at least once (%)": "Contenuti raccomandati almeno una volta (%)",
    "Mean C": "C medio",
    "Users with more visible followed accounts (%)": "Utenti con seguiti più visibili (%)",
    "No visibility statistics to compare: compute them for these configurations.":
        "Nessuna statistica di visibilità da confrontare: calcolala per queste configurazioni.",
    "Distributions at day {x}.": "Distribuzioni al giorno {x}.",
    "All fitted distributions": "Tutte le distribuzioni provate",
    "Distribution": "Distribuzione", "Parameters": "Parametri",
    "Lower AIC is better; a difference under 2 is negligible. KS is the largest distance from the data.":
        "AIC più basso è meglio; una differenza sotto 2 è trascurabile. KS è la distanza massima dai dati.",
    "The network hour by hour": "La rete ora per ora",
    "Hours are counted from the first simulated one.": "Le ore sono contate dalla prima simulata.",
    "Hour": "Ora", "hourly": "oraria",
    "Hour by hour is computed only on request: it is slow.": "L'andamento orario si calcola solo su richiesta: è lento.",
    "Computed for {k} of {n} copies.": "Calcolato per {k} copie su {n}.",
    "{agree} of {of} copies agree.": "Concordano {agree} copie su {of}.",
    "Median of {n} copies, with the band from the first to the third quartile (minimum and maximum below "
    "4 copies). Each instant uses only the copies that reached it.":
        "Mediana di {n} copie, con la fascia dal primo al terzo quartile (minimo e massimo sotto le 4 copie). "
        "Ogni istante usa solo le copie che lo hanno raggiunto.",
    "Null model computed for {k} of {n} copies; the histogram is the first one's.":
        "Modello nullo calcolato per {k} copie su {n}; l’istogramma è quello della prima.",
    "Not yet computed for every copy.": "Non ancora calcolato per tutte le copie.",
    # sections and groups
    "Overview": "Panoramica", "Network": "Rete", "Visibility": "Visibilità", "Follow": "Follow",
    "Mentions": "Menzioni", "Matches": "Match", "What is recommended": "Cosa viene raccomandato",
    "Who gets visibility": "Chi ottiene visibilità", "What users see": "Cosa vedono gli utenti",
    "Posts": "Post", "Comments": "Commenti",
    # questions
    "How big was the run?": "Quanto è grande l'esecuzione?",
    "How large is the network, and how fast does it grow?": "Quanto è grande la rete, e quanto velocemente cresce?",
    "How tightly are users tied to each other?": "Quanto sono legati tra loro gli utenti?",
    "Is it one network or many separate pieces?": "È una sola rete o tanti pezzi separati?",
    "Do few users hold most of the links?": "Pochi utenti concentrano la maggior parte dei legami?",
    "How much is recommended, and how far does it reach?": "Quanto viene raccomandato, e fin dove arriva?",
    "Which recommender is at work, and when does it take over?":
        "Quale recommender è al lavoro, e quando entra a regime?",
    "Do a few contents and creators take most of the attention?":
        "Pochi contenuti e autori prendono quasi tutta l’attenzione?",
    "Are well connected creators seen more?": "Gli autori più connessi sono visti di più?",
    "Does what is already popular get recommended more?": "Ciò che è già popolare viene raccomandato di più?",
    "Do the accounts users follow look more visible than they are?":
        "Gli account seguiti risultano più visibili di chi li segue?",
    "Do the same users stay advantaged?": "Restano avvantaggiati gli stessi utenti?",
    "How does each user compare with the accounts they follow?":
        "Come si confronta ogni utente con gli account che segue?",
    "User groups": "Gruppi di utenti",
    # how to read
    "Totals of the whole run, as recorded in its database.":
        "Totali dell'intera esecuzione, come registrati nel suo database.",
    "Users and links standing at each day. Active users have at least one link.":
        "Utenti e legami presenti a ogni giorno. Gli utenti attivi hanno almeno un legame.",
    "Density, transitivity and reciprocity go from 0 to 1; modularity (Louvain) is higher when the network splits into communities.":
        "Densità, transitività e reciprocità vanno da 0 a 1; la modularità (Louvain) è più alta quando la rete si divide in comunità.",
    "A largest component close to 100% means that almost everybody is reachable from everybody else.":
        "Una componente più grande vicina al 100% significa che quasi tutti sono raggiungibili da tutti.",
    "Share of users with at least that many links, at the last day, on logarithmic axes. The line is the distribution that describes the data best.":
        "Quota di utenti con almeno quel numero di legami, all'ultimo giorno, su assi logaritmici. La linea è la distribuzione che descrive meglio i dati.",
    "Recommendations of each day, and how many different contents and authors they cover.":
        "Raccomandazioni di ogni giorno, e quanti contenuti e autori diversi coprono.",
    "Share of each day’s recommendations. A fallback answers when the recommender has nothing of its own to propose yet.":
        "Quota delle raccomandazioni di ogni giorno. Un ripiego risponde quando il recommender non ha ancora nulla di suo da proporre.",
    "Gini: 0 when all are recommended equally often, close to 1 when a few take everything; contents and creators never recommended count. Each day includes everything up to it.":
        "Gini: 0 se tutti sono raccomandati lo stesso numero di volte, vicino a 1 se pochi prendono tutto; contano anche contenuti e autori mai raccomandati. Ogni giorno include tutto ciò che è avvenuto fino a lì.",
    "Creators are ordered by number of neighbours (followed or follower) at the end and cut into 20 groups of equal size: 1 has the least connected.":
        "Gli autori sono ordinati per numero di vicini (seguiti o follower) a fine simulazione e divisi in 20 gruppi di uguale ampiezza: l’1 è il meno connesso.",
    "At each age of a content: Spearman correlation between the popularity collected so far (2 points per reaction, 1 per comment) and the recommendations it still gets. Only contents whose whole eligibility window is inside the simulation count.":
        "Per ogni età del contenuto: correlazione di Spearman tra la popolarità raccolta fino a lì (2 punti per reazione, 1 per commento) e le raccomandazioni che riceverà ancora. Contano solo i contenuti la cui finestra di eleggibilità cade tutta nella simulazione.",
    "Visibility v of a user: distinct users who were shown each of their contents, summed. C: contents of neighbours a user was shown, minus times neighbours were shown theirs, divided by the number of neighbours. Above zero the neighbourhood is more visible to the user than the user is to it.":
        "Visibilità v di un utente: utenti distinti a cui è stato mostrato ciascun suo contenuto, sommati. C: contenuti dei vicini mostrati all’utente, meno le volte in cui i suoi sono stati mostrati ai vicini, diviso il numero di vicini. Sopra zero il vicinato è più visibile all’utente di quanto l’utente lo sia al vicinato.",
    "Each point is a group of users with similar values. Above the dashed line the followed accounts are more visible than the user.":
        "Ogni punto raggruppa utenti con valori simili. Sopra la linea tratteggiata gli account seguiti sono più visibili dell’utente.",
    "Users are split into five groups by C in each window: the table says which group they are in at the next one. A strong diagonal means the same users keep their advantage.":
        "In ogni finestra gli utenti sono divisi in cinque gruppi secondo C: la tabella dice in quale gruppo si trovano nella successiva. Una diagonale marcata indica che il vantaggio resta agli stessi utenti.",
    # metrics
    "Agents": "Agenti", "Simulated days": "Giorni simulati", "Rounds": "Round", "Day": "Giorno",
    "posts": "Post", "comments": "Commenti", "reactions": "Reazioni", "follows": "Follow", "mentions": "Menzioni",
    "hashtags": "Hashtag", "toxicity": "Tossicità media", "sentiment": "Sentiment medio",
    "thread_depth": "Profondità media dei thread", "like_rate": "Tasso di like",
    "Users": "Utenti totali", "Active users": "Utenti attivi", "Links": "Archi", "Density": "Densità",
    "Triangles": "Triangoli", "Modularity": "Modularità (Louvain)", "Transitivity": "Transitività",
    "Reciprocity": "Reciprocità", "Average degree": "Grado medio", "Components": "Componenti",
    "Largest component (%)": "Quota della componente più grande (%)", "Isolated users": "Nodi isolati",
    "Size": "Dimensione", "Cohesion": "Coesione",
    "Total degree": "Grado totale", "In-degree": "Grado entrante", "Out-degree": "Grado uscente", "Degree": "Grado",
    "Share of users": "Quota di utenti", "data": "dati",
    "Recommendations served": "Raccomandazioni servite", "Distinct contents": "Contenuti distinti",
    "Authors reached": "Autori raggiunti", "Reach per author (mean)": "Portata cumulativa per autore (media)",
    "Reach per author (median)": "Portata cumulativa per autore (mediana)",
    "Different authors proposed to each user (mean)": "Autori diversi proposti a ogni utente (media)",
    "Gini over authors": "Indice di Gini sugli autori",
    "Share of the 10% most visible authors (%)": "Quota del 10% di autori più visibili (%)",
    "Recommenders over time (%)": "Recommender nel tempo (%)",
    "Posts from followed authors (%)": "Post di autori seguiti (%)", "random fallback": "ripiego casuale",
    "Contents": "Contenuti", "Creators": "Autori", "Gini, contents": "Gini dei contenuti",
    "Gini, creators": "Gini degli autori", "Contents recommended at least once (%)":
        "Contenuti raccomandati almeno una volta (%)",
    "Creators recommended at least once (%)": "Autori raccomandati almeno una volta (%)",
    "Recommendations per content": "Raccomandazioni per contenuto",
    "Recommendations per creator": "Raccomandazioni per autore", "Times recommended": "Volte raccomandato",
    "Probability": "Probabilità",
    "Recommendation share per creator (%)": "Quota di raccomandazioni per autore (%)",
    "Unique reach (% of users)": "Utenti unici raggiunti (%)",
    "Creators by number of neighbours (20 groups)": "Autori per numero di vicini (20 gruppi)",
    "Median number of neighbours": "Numero mediano di vicini",
    "Popularity and later recommendations": "Popolarità e raccomandazioni successive",
    "Age of the content (rounds)": "Età del contenuto (round)", "Correlation": "Correlazione",
    "Whole window": "Intera finestra", "First 24 hours": "Prime 24 ore",
    "Mean C": "C medio", "Users with C above zero (%)": "Utenti con C sopra zero (%)",
    "Users with more visible followed accounts (%)": "Utenti con account seguiti più visibili (%)",
    "Mean C over time": "C medio nel tempo",
    "Own visibility against that of followed accounts": "Visibilità propria e degli account seguiti",
    "Own visibility": "Visibilità propria", "Mean visibility of followed accounts": "Visibilità media dei seguiti",
    "Equal visibility": "Pari visibilità", "Median C by band of visibility": "C mediano per fascia di visibilità",
    "Group before (row) and after (column), %": "Gruppo prima (riga) e dopo (colonna), %",
    # sentences
    "From {a} at day {d1} to {b} at day {d2}.": "Da {a} al giorno {d1} a {b} al giorno {d2}.",
    "Best fit: {model} ({quality} agreement, KS {ks}).": "Distribuzione migliore: {model} (accordo {quality}, KS {ks}).",
    "good": "buono", "fair": "discreto", "poor": "scarso",
    "Too few data for a fit (at least 30 users with links and 3 different degrees).":
        "Dati insufficienti per un fit (servono almeno 30 utenti con legami e 3 gradi diversi).",
    "Gini of contents {g}, {c}% of them recommended at least once.":
        "Gini dei contenuti {g}. Contenuti raccomandati almeno una volta: {c}%.",
    "Creators in the group with most neighbours get {r} times the recommendation share of those with fewest, and reach {a}% of users against {b}%.":
        "Gli autori del gruppo con più vicini hanno {r} volte la quota di raccomandazioni di quelli con meno vicini. Utenti raggiunti: {a}% contro {b}%.",
    "{g}% of the users shown at least once follow accounts that are more visible than they are.":
        "Utenti (tra quelli mostrati almeno una volta) che seguono account più visibili di sé: {g}%.",
    "Mean C is {c}: users see more contents of their neighbours than neighbours see of theirs.":
        "C medio {c}: gli utenti vedono più contenuti dei vicini di quanti i vicini vedano dei loro.",
    "Mean C is {c}: users see no more of their neighbours than neighbours see of them.":
        "C medio {c}: gli utenti non vedono dei vicini più di quanto i vicini vedano di loro.",
    "Gini and the share of the top 10% are computed over authors recommended at least once.":
        "Gini e quota del 10% sono calcolati sugli autori raccomandati almeno una volta.",
    "The recorded history covers {share}% of the recommendations in the database: older log files are deleted by rotation.":
        "La storia registrata copre il {share}% delle raccomandazioni nel database: i log più vecchi vengono eliminati dalla rotazione.",
    "Values are computed window by window of {n} days.": "I valori sono calcolati per finestre di {n} giorni.",
    "Computed day by day: the value over the whole run is in the cards above.":
        "Calcolato giorno per giorno: il valore sull'intera esecuzione è nei riquadri sopra.",
    # why something is missing
    "Recruiting ties carry no date: there is no network over time.":
        "I collegamenti del recruiting non hanno data: non c'è una rete nel tempo.",
    "This folder has no analytics_im.db.": "Questa cartella non ha analytics_im.db.",
    "No database.": "Nessun database.", "No table of matches.": "Nessuna tabella dei match.",
    "No table of follows.": "Nessuna tabella dei follow.", "No table of mentions.": "Nessuna tabella delle menzioni.",
    "No users or no simulated time.": "Nessun utente o tempo simulato.", "No simulated time.": "Nessun tempo simulato.",
    "Instant messaging has no recommendations.": "L'instant messaging non ha raccomandazioni.",
    "No recommendations recorded.": "Nessuna raccomandazione registrata.",
    "This platform has no follower feed.": "Questa piattaforma non ha un feed con follower.",
    "Not computed yet.": "Non ancora calcolato.", "Nothing written yet.": "Nessun contenuto scritto finora.",
    "Nothing recommended yet.": "Nessun contenuto raccomandato finora.",
    "The indices of visibility could not be computed.": "Non è stato possibile calcolare gli indici di visibilità.",
}

# Names the database totals come with, and the English words for them.
EN = {"posts": "Posts", "comments": "Comments", "reactions": "Reactions", "follows": "Follows",
      "mentions": "Mentions", "hashtags": "Hashtags", "toxicity": "Mean toxicity", "sentiment": "Mean sentiment",
      "thread_depth": "Mean thread depth", "like_rate": "Like rate"}

MODELS = {"poisson": "Poisson", "geometric": "Geometric", "negative_binomial": "Negative binomial",
          "log_normal": "Log-normal", "weibull": "Stretched exponential (Weibull)", "power_law": "Power law",
          "truncated_power_law": "Power law with cut-off"}
MODELS_IT = {"Geometric": "Geometrica", "Negative binomial": "Binomiale negativa", "Log-normal": "Log-normale",
             "Stretched exponential (Weibull)": "Esponenziale stirata (Weibull)", "Power law": "Legge di potenza",
             "Power law with cut-off": "Legge di potenza con taglio"}
SHAPES = {
    "poisson": "Degrees gather around the average, as with links made at random.",
    "geometric": "Exponential decay: few users have high degrees and there is a typical scale.",
    "negative_binomial": "More spread than a Poisson: users differ in how active they are.",
    "log_normal": "Moderately heavy tail, typical of effects that multiply each other.",
    "weibull": "Longer tail than an exponential: a few users gather many links.",
    "power_law": "Heavy tail with no typical scale: a few hubs have very many links.",
    "truncated_power_law": "Power-law tail up to a cut-off: there are hubs, but their size is limited.",
}
IT.update({
    SHAPES["poisson"]: "I gradi si concentrano attorno alla media, come con legami creati a caso.",
    SHAPES["geometric"]: "Decadimento esponenziale: pochi utenti hanno grado alto ed esiste una scala tipica.",
    SHAPES["negative_binomial"]: "Più dispersa di una Poisson: gli utenti differiscono per attività.",
    SHAPES["log_normal"]: "Coda moderatamente pesante, tipica di effetti che si moltiplicano.",
    SHAPES["weibull"]: "Coda più lunga di un'esponenziale: pochi utenti raccolgono molti legami.",
    "Shorter tail than an exponential: degrees are all close to a typical value.":
        "Coda più corta di un'esponenziale: i gradi sono tutti vicini a un valore tipico.",
    SHAPES["power_law"]: "Coda pesante senza scala tipica: pochi hub hanno moltissimi legami.",
    SHAPES["truncated_power_law"]: "Coda a potenza fino a un taglio: ci sono hub, ma di dimensione limitata.",
})

# Kinds of content and of action counted by the plugin, one word per platform feature.
for _key, _en, _it in (
        ("threads", "Threads", "Thread"), ("votes", "Votes", "Voti"), ("photos", "Photos", "Foto"),
        ("stories", "Stories", "Storie"), ("direct_messages", "Direct messages", "Messaggi diretti"),
        ("chats", "Chats", "Chat"), ("memberships", "Memberships", "Iscrizioni ai gruppi"),
        ("messages", "Messages", "Messaggi"), ("swipes", "Swipes", "Swipe"), ("likes", "Likes", "Like"),
        ("matches", "Matches", "Match"), ("date_proposals", "Date proposals", "Proposte di appuntamento"),
        ("contents", "Contents", "Contenuti"), ("subscriptions", "Subscriptions", "Abbonamenti"),
        ("ledger_volume", "Ledger volume", "Volume delle transazioni"),
        ("applications", "Applications", "Candidature"), ("interviews", "Interviews", "Colloqui"),
        ("offers", "Offers", "Offerte"), ("hires", "Hires", "Assunzioni")):
    EN[_key] = _en
    IT.setdefault(_key, _it)

# The characteristics of the population, grouped as on the plugin's page.
TRAITS = (
    ("who", "Who they are", ("age", "gender", "nationality", "language", "education_level", "profession",
                             "leaning")),
    ("behave", "How they behave", ("toxicity", "activity_profile", "daily_activity_level", "interests",
                                   "archetype", "role", "oe", "co", "ex", "ag", "ne")),
    ("models", "Models and recommenders", ("model", "recsys")),
)
TRAIT_NAMES = {
    "age": ("Age", "Età"), "gender": ("Gender", "Genere"), "nationality": ("Nationality", "Nazionalità"),
    "language": ("Language", "Lingua"), "education_level": ("Education", "Istruzione"),
    "profession": ("Profession", "Professione"), "leaning": ("Leaning", "Orientamento"),
    "toxicity": ("Toxicity profile", "Profilo di tossicità"),
    "activity_profile": ("Activity profile", "Profilo di attività"),
    "daily_activity_level": ("Daily activity level", "Livello di attività giornaliera"),
    "interests": ("Interests", "Interessi"), "archetype": ("Archetype", "Archetipo"), "role": ("Role", "Ruolo"),
    "oe": ("Openness", "Apertura mentale"), "co": ("Conscientiousness", "Coscienziosità"),
    "ex": ("Extraversion", "Estroversione"), "ag": ("Agreeableness", "Amicalità"),
    "ne": ("Neuroticism", "Nevroticismo"), "model": ("Model", "Modello"), "recsys": ("Recommender", "Recommender"),
}
# Lower ends of the bands of visibility, as the plugin labels them.
BANDS = ["0", "1–2", "3–9", "10–29", "30–99", "100–299", "300–999", "1k–3k", "3k–10k", "≥ 10k"]

IT.update({
    "Population": "Popolazione", "Who they are": "Chi sono", "How they behave": "Come si comportano",
    "Models and recommenders": "Modelli e recommender", "Other traits": "Altri tratti",
    "Share of agents, in %.": "Quota di agenti, in %.",
    "Each agent can have several interests: the shares add up to more than 100%.":
        "Ogni agente può avere più interessi: le quote superano in totale il 100%.",
    "The same for every agent: {values}.": "Uguale per tutti gli agenti: {values}.",
    "Per agent per day": "Per agente al giorno", "How did the run go?": "Com'è andata l'esecuzione?",
    "What was written and done on each day.": "Cosa è stato scritto e fatto in ogni giorno.",
    "Activity over time": "Attività nel tempo", "Errors in the logs": "Errori nei log",
    "LLM calls": "Chiamate LLM", "Input tokens": "Token in ingresso", "Output tokens": "Token in uscita",
    "How the type of distribution changes": "Come cambia il tipo di distribuzione",
    "Which distribution describes the degrees best, day after day.":
        "Quale distribuzione descrive meglio i gradi, giorno dopo giorno.",
    "Type of distribution over time": "Tipo di distribuzione nel tempo",
    "{model} from day {x}, no change.": "{model} dal giorno {x}, senza cambiamenti.",
    "Changed {n} times; at the last day {model}.": "È cambiata {n} volte; all'ultimo giorno è {model}.",
    "Day {x}: {model}": "Giorno {x}: {model}",
    "How often each content and each author was recommended, over the whole run.":
        "Quante volte è stato raccomandato ogni contenuto e ogni autore, sull'intera esecuzione.",
    "How often is each one recommended?": "Quante volte viene raccomandato ciascuno?",
    "Recommendations per author": "Raccomandazioni per autore", "Authors": "Autori",
    "Recommenders at work: {names}.": "Recommender al lavoro: {names}.",
    "Posts recommended per day": "Post raccomandati al giorno",
    "No log says which recommender served: it takes a run of a YSimulator that records it.":
        "Nessun log dice quale recommender ha risposto: serve un'esecuzione di un YSimulator che lo registri.",
    "Posts from followed authors were not counted: it takes a run of a YSimulator that records them.":
        "I post di autori seguiti non sono stati contati: serve un'esecuzione di un YSimulator che li registri.",
    "Mean correlation between consecutive windows {r}; {m}% of the top fifth stays there.":
        "Correlazione media tra finestre consecutive {r}; il {m}% del quinto più alto vi rimane.",
    "Could chance alone give the same result?": "Il caso da solo darebbe lo stesso risultato?",
    "The null model shuffles who is shown what, keeping how many contents each user was shown and how many viewers each content had. p is the share of shuffles at least as far from their mean as the observed value.":
        "Il modello nullo rimescola a chi viene mostrato cosa, mantenendo quanti contenuti ha visto ogni utente e quanti utenti hanno visto ogni contenuto. p è la quota di rimescolamenti lontani dalla loro media almeno quanto il valore osservato.",
    "Observed C": "C osservato", "Mean of the null model": "Media del modello nullo",
    "Standard deviation of the null model": "Deviazione standard del modello nullo",
    "Share due to routing (%)": "Quota dovuta a chi vede chi (%)",
    "Observed C {c}, expected by chance {m}: z = {z}, p = {p}.":
        "C osservato {c}, atteso per caso {m}: z = {z}, p = {p}.",
    "The difference is significant.": "La differenza è significativa.",
    "The difference can be explained by chance.": "La differenza può essere spiegata dal caso.",
    "Observed against chance": "Osservato e caso", "Permutations": "Rimescolamenti", "Observed": "Osservato",
    "Null model, 2.5–97.5%": "Modello nullo, 2,5–97,5%",
    "Computed with {p} permutations.": "Calcolato con {p} rimescolamenti.",
    "The simulation has changed since then.": "Nel frattempo la simulazione è cambiata.",
    "Not computed yet. It is slow: with large simulations it takes minutes, and it runs only when asked.":
        "Non ancora calcolato. È lento: con simulazioni grandi richiede minuti, e parte solo su richiesta.",
    "The null model needs NumPy in the Python of YSocial.": "Il modello nullo richiede NumPy nel Python di YSocial.",
})

# The reasons the plugin gives as codes.
CODES = {"recsys_no_log": "No log says which recommender served: it takes a run of a YSimulator that records it.",
         "exposure_none_written": "Nothing written yet.", "exposure_none_served": "Nothing recommended yet.",
         "exposure_failed": "The indices of visibility could not be computed."}

KINDS = {"follow": "Follow", "mention": "Mentions", "match": "Matches"}


def number(value, language="en", digits=None):
    if value is None:
        return "–"
    if isinstance(value, str):
        return value
    if digits is None:
        digits = 0 if float(value).is_integer() or abs(value) >= 1000 else 2 if abs(value) >= 10 else 4 if abs(value) < 0.1 else 3
    text = f"{value:,.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if language == "it":
        text = text.translate(str.maketrans(",.", ".,"))
    return "0" if text == "-0" else text


def when(stamp, language="en"):
    return time.strftime("%d/%m/%Y %H:%M" if language == "it" else "%Y-%m-%d %H:%M", time.localtime(stamp))


def thin(items, limit):
    """At most ``limit`` items, evenly spread, the last one always kept."""
    if len(items) <= limit:
        return list(items)
    step = (len(items) - 1) / (limit - 1)
    return [items[round(i * step)] for i in range(limit)]


def at(row, key, scale=1, x="x"):
    """``(x, value)``, or ``(x, value, low, high)`` where ``row`` summarises several copies."""
    value = row.get(key)
    out = (row[x], None if value is None else scale * value)
    low, high = row.get(f"{key}:lo"), row.get(f"{key}:hi")
    return out if low is None or high is None or value is None else (*out, scale * low, scale * high)


def bare(keys):
    """Without the names of the bounds."""
    return [k for k in keys if not k.endswith((":lo", ":hi"))]


# Values that grow with the population: they can be read per agent too.
COUNTS = {"users", "active", "edges", "triangles", "components", "isolates", "served", "contents", "authors"}


class Build:
    def __init__(self, language, full=False):
        self.full = full      # for export: every point, numbers as they are
        self.agents = None
        self.at = None        # the day whose distributions are wanted, the last when not said
        self.unit = "Day"
        self.language = "it" if language == "it" else "en"

    def t(self, text, **values):
        out = IT.get(text, text) if self.language == "it" else EN.get(text, text)
        return out.format(**values) if values else out

    def n(self, value, digits=None):
        return number(value, self.language, digits)

    def heading(self, title, how=None):
        return dict(type="heading", title=self.t(title), how=self.t(how) if how else None)

    def note(self, text):
        return dict(type="note", text=self.t(CODES.get(text, text)))

    def figures(self, items):
        """``items`` are ``(label, value, digits)``, with ``low, high`` too where copies are summarised."""
        out = []
        for label, value, digits, *bounds in items:
            if value is None:
                continue
            item = dict(label=self.t(label), value=self.n(value, digits))
            if self.full:
                item["raw"] = [value, *bounds] if len(bounds) == 2 else [value]
            if len(bounds) == 2 and None not in bounds and bounds[0] != bounds[1]:
                item["range"] = f"{self.n(bounds[0], digits)} – {self.n(bounds[1], digits)}"
            out.append(item)
        return dict(type="figures", items=out) if out else None

    def chart(self, title, series, kind="line", x_label="Day", y_label="", log_x=False, log_y=False,
              comment=None, x_categories=None, y_categories=None):
        limit = SCATTER_POINTS if kind == "scatter" else LINE_POINTS
        drawn = []
        for name, points, style in series:
            if not self.full:      # a logarithmic axis cannot draw these; a file can hold them
                points = [p for p in points if (not log_x or p[0] > 0) and (not log_y or (p[1] or 0) > 0)]
            if not any(p[1] is not None for p in points):
                continue
            if not self.full:
                points = thin(points, limit)

            def column(i):
                # A point without bounds, or with one a logarithmic axis cannot show, has no spread there.
                found = [p[i] if len(p) > i else p[1] for p in points]
                if self.full:
                    return found
                return [None if v is None else round(p[1] if log_y and v <= 0 else v, 6)
                        for v, p in zip(found, points)]

            one = dict(name=name, style=style, x=[p[0] for p in points], y=column(1))
            if any(len(p) > 3 for p in points):
                one["lo"], one["hi"] = column(2), column(3)
            drawn.append(one)
        if not drawn:
            return None
        if x_label == "Day":
            x_label = self.unit
        return dict(type="chart", kind=kind, title=title, x_label=self.t(x_label) if x_label else "",
                    y_label=self.t(y_label) if y_label else "", log_x=log_x, log_y=log_y, series=drawn,
                    comment=comment, x_categories=x_categories, y_categories=y_categories)

    def over_days(self, title, points, lines, y_label="", trend=False):
        """One chart of values against the day; ``lines`` are ``(key, name)``."""
        series = [(self.t(name), [at(p, key) for p in points], "line") for key, name in lines]
        comment = None
        if trend:
            found = [(p["x"], p.get(lines[0][0])) for p in points if p.get(lines[0][0]) is not None]
            if len(found) > 1:
                comment = self.t("From {a} at day {d1} to {b} at day {d2}.", a=self.n(found[0][1]), d1=found[0][0],
                                 b=self.n(found[-1][1]), d2=found[-1][0])
        made = self.chart(self.t(title), series, y_label=y_label, comment=comment)
        if made and self.agents and all(key in COUNTS for key, _ in lines):
            made["per_agent"] = self.agents
        return made

    # ---- sections ----

    def overview(self, totals):
        if not totals:
            return None
        run, ratios = totals["run"], totals["ratios"]
        metrics = run.get("metrics") or {}
        agents, days, llm = run.get("agents"), run.get("days"), run.get("llm") or {}
        ranges = run.get("ranges") or {}

        def of(key, value, digits, scale=1):
            bounds = ranges.get(key)
            return (key, None if value is None else value * scale, digits,
                    *([b * scale for b in bounds] if bounds else []))
        blocks = [self.heading("How big was the run?", "Totals of the whole run, as recorded in its database."),
                  self.figures([("Agents", agents, 0), ("Simulated days", days, 0), ("Rounds", run.get("rounds"), 0)]),
                  self.figures([of(key, value, 0) for key, value in metrics.items()]),
                  self.figures([of(key, value, 3) for key, value in (ratios or {}).items()])]
        if agents and days:
            daily = self.figures([of(key, value, 2, 1 / agents / days) for key, value in metrics.items()])
            if daily:
                blocks += [self.heading("Per agent per day"), daily]
        activity = self.activity(run.get("series") or {}, run.get("series_ranges") or {})
        health = self.figures([("Errors in the logs", (run.get("errors") or {}).get("count"), 0),
                               ("LLM calls", llm.get("calls"), 0), ("Input tokens", llm.get("input_tokens"), 0),
                               ("Output tokens", llm.get("output_tokens"), 0)])
        if activity or health:
            blocks += [self.heading("How did the run go?", "What was written and done on each day."), activity, health]
        return self.section("overview", "Overview", [("all", "", blocks)])

    def activity(self, series, ranges=None):
        days = sorted({int(day) for found in series.values() for day in found})
        lines = []
        for key, found in series.items():
            counts = {int(day): count for day, count in found.items()}
            bounds = {int(day): pair for day, pair in ((ranges or {}).get(key) or {}).items()}
            lines.append((self.t(key), [(day + 1, counts.get(day, 0), *bounds.get(day, ())) for day in days], "line"))
        return self.chart(self.t("Activity over time"), lines)

    def trait(self, name):
        pair = TRAIT_NAMES.get(name)
        if not pair:
            return name.replace("_", " ").capitalize()
        return pair[1] if self.language == "it" else pair[0]

    def population(self, data):
        if not data or not data.get("distributions"):
            return None
        agents = (data.get("sizes") or [0])[0] or 0
        bars, same = {}, []
        for one in data["distributions"]:
            name, labels = one["name"], [str(label) for label in one["labels"]]
            counts = (one.get("counts") or [None])[0]
            if not counts or not agents:
                continue
            # One value shared by every agent is said, not drawn.
            if len(labels) == 1 and counts[0] == agents:
                same.append(f"{self.trait(name)}: {labels[0]}")
                continue
            items = [dict(label=label, value=100 * count / agents if self.full else round(100 * count / agents, 1),
                          text=f"{self.n(100 * count / agents, 1)}% · {self.n(count, 0)}",
                          **(dict(count=count) if self.full else {}))
                     for label, count in zip(labels, counts)]
            bars[name] = dict(type="bars", title=self.trait(name), items=items, comment=self.t(
                "Each agent can have several interests: the shares add up to more than 100%.")
                if name == "interests" else None)
        head = [self.figures([("Agents", agents, 0)]), self.note("Share of agents, in %.")]
        if same:
            head.append(dict(type="note", text=self.t("The same for every agent: {values}.", values="; ".join(same))))
        groups = [(key, title, [bars.pop(name) for name in names if name in bars]) for key, title, names in TRAITS]
        groups.append(("other", "Other traits", list(bars.values())))
        groups = [group for group in groups if group[2]] or [("who", "Who they are", [])]
        groups[0] = (groups[0][0], groups[0][1], head + groups[0][2])
        return self.section("population", "Population", groups)

    def model_name(self, key):
        name = MODELS.get(key, key)
        return MODELS_IT.get(name, name) if self.language == "it" else name

    def fit_comment(self, fit):
        if not fit:
            return self.t("Too few data for a fit (at least 30 users with links and 3 different degrees).")
        model = self.model_name(fit["model"])
        quality = "good" if fit["ks"] < 0.05 else "fair" if fit["ks"] < 0.1 else "poor"
        meaning = SHAPES.get(fit["model"], "")
        if fit["model"] == "weibull" and fit.get("params", {}).get("β", 0) >= 1:
            meaning = "Shorter tail than an exponential: degrees are all close to a typical value."
        return (self.t("Best fit: {model} ({quality} agreement, KS {ks}).", model=model, quality=self.t(quality),
                       ks=self.n(fit["ks"], 3)) + " " + self.t(meaning))

    def degree(self, title, point, key, direction):
        users, above, curve = point.get("users") or 1, 0, []
        ready = point.get(key.replace("degrees", "ccdf"))  # copies: the median share, already cumulated
        if ready is not None:
            curve = [tuple(pair) for pair in ready]
        else:
            for degree, count in reversed(point.get(key) or []):
                above += count
                if degree > 0:
                    curve.append((degree, above / users))
            curve.reverse()
        series = [(self.t("data"), curve, "points")]
        fit = (point.get("fits") or {}).get(direction)
        if fit and curve:
            floor = curve[-1][1] / 3  # not to stretch the axis far below the data
            series.append((self.model_name(fit["model"]), [(x, y) for x, y in fit["curve"] if y >= floor],
                           "line"))
        return self.chart(self.t(title), series, kind="scatter", x_label="Degree", y_label="Share of users",
                          log_x=True, log_y=True, comment=self.fit_comment(fit) + (
                              " " + self.t("{agree} of {of} copies agree.", agree=fit["agree"], of=fit["of"])
                              if fit and fit.get("of", 0) > 1 else ""))

    def network(self, kind, value):
        if "unavailable" in value:
            return [self.note(value["unavailable"])]
        points = value.get("points") or []
        if not points:
            return [self.note("No simulated time.")]
        for p in points:
            for end in ("", ":lo", ":hi"):
                share = p.get("largest_share" + end)
                p["largest_percent" + end] = None if share is None else 100 * share
        last = points[-1]
        summary = [(label, last.get(key), digits, last.get(f"{key}:lo"), last.get(f"{key}:hi"))
                   for label, key, digits in (("Users", "users", 0), ("Active users", "active", 0),
                                              ("Links", "edges", 0), ("Average degree", "avg_degree", 2),
                                              ("Density", "density", 4), ("Modularity", "modularity", 3))]
        blocks = [
            self.figures(summary),
            self.heading("How large is the network, and how fast does it grow?",
                         "Users and links standing at each day. Active users have at least one link."),
            self.over_days("Users", points, [("users", "Users"), ("active", "Active users")]),
            self.over_days("Links", points, [("edges", "Links")], trend=True),
            self.over_days("Average degree", points, [("avg_degree", "Average degree")], trend=True),
            self.heading("How tightly are users tied to each other?",
                         "Density, transitivity and reciprocity go from 0 to 1; modularity (Louvain) is higher when "
                         "the network splits into communities."),
            self.over_days("Density", points, [("density", "Density")], trend=True),
            self.over_days("Transitivity", points, [("transitivity", "Transitivity")], trend=True),
            self.over_days("Reciprocity", points, [("reciprocity", "Reciprocity")], trend=True),
            self.over_days("Modularity", points, [("modularity", "Modularity")], trend=True),
            self.over_days("Triangles", points, [("triangles", "Triangles")], trend=True),
            self.heading("Is it one network or many separate pieces?",
                         "A largest component close to 100% means that almost everybody is reachable from everybody "
                         "else."),
            self.over_days("Components", points, [("components", "Components"), ("isolates", "Isolated users")]),
            self.over_days("Largest component (%)", points, [("largest_percent", "Largest component (%)")],
                           trend=True),
            self.heading("Do few users hold most of the links?",
                         "Share of users with at least that many links, at the last day, on logarithmic axes. The "
                         "line is the distribution that describes the data best."),
        ]
        chosen = last
        if self.at is not None:
            chosen = next((p for p in reversed(points) if p["x"] <= self.at), points[0])
        if len(points) > 1:
            blocks.append(dict(type="instants", min=points[0]["x"], max=last["x"], at=chosen["x"],
                               text=self.t("Distributions at day {x}.", x=chosen["x"])))
        directions = [("Total degree", "degrees", "total")]
        if ("in_degrees" in chosen or "in_ccdf" in chosen) and kind != "match":
            directions += [("In-degree", "in_degrees", "in"), ("Out-degree", "out_degrees", "out")]
        for title, key, direction in directions:
            blocks += [self.degree(title, chosen, key, direction), self.candidates(title, chosen, direction)]
        return blocks + self.fit_history(kind, points)

    def candidates(self, title, point, direction):
        """Every distribution tried on these degrees, best first."""
        found = ((point.get("fits") or {}).get(direction) or {}).get("candidates")
        if not found:
            return None
        best = found[0]["aic"]
        rows = [[self.model_name(c["model"]),
                 ", ".join(f"{name} = {self.n(value)}" for name, value in c["params"].items()),
                 self.n(c["aic"], 1), self.n(c["aic"] - best, 1), self.n(c["ks"], 3)] for c in found]
        return dict(type="table", title=f"{self.t('All fitted distributions')} · {self.t(title)}",
                    columns=[self.t(c) for c in ("Distribution", "Parameters", "AIC", "ΔAIC", "KS")], rows=rows,
                    comment=self.t("Lower AIC is better; a difference under 2 is negligible. KS is the largest "
                                   "distance from the data."))

    def hourly(self, value):
        """The network hour by hour: only what changes over time."""
        points = value.get("points") or []
        if "unavailable" in value or not points:
            return [self.note(value.get("unavailable") or "No simulated time.")]
        for p in points:
            for end in ("", ":lo", ":hi"):
                share = p.get("largest_share" + end)
                p["largest_percent" + end] = None if share is None else 100 * share
        self.unit = "Hour"
        try:
            return [self.heading("The network hour by hour", "Hours are counted from the first simulated one.")] + [
                self.over_days(title, points, [(key, title)]) for title, key in (
                    ("Active users", "active"), ("Links", "edges"), ("Average degree", "avg_degree"),
                    ("Density", "density"), ("Transitivity", "transitivity"), ("Reciprocity", "reciprocity"),
                    ("Modularity", "modularity"), ("Components", "components"),
                    ("Largest component (%)", "largest_percent"))]
        finally:
            self.unit = "Day"

    def fit_history(self, kind, points):
        directions = [("total", "Total degree")]
        if kind != "match":
            directions += [("in", "In-degree"), ("out", "Out-degree")]
        blocks = []
        for direction, title in directions:
            found = [(p["x"], ((p.get("fits") or {}).get(direction) or {}).get("model")) for p in points]
            found = [(x, self.model_name(model)) for x, model in found if model]
            if not found:
                continue
            steps = [pair for i, pair in enumerate(found) if not i or pair[1] != found[i - 1][1]]
            if len(steps) == 1:
                text = self.t("{model} from day {x}, no change.", model=steps[0][1], x=steps[0][0])
            elif len(steps) <= 6:
                text = " → ".join(self.t("Day {x}: {model}", x=x, model=model) for x, model in steps)
            else:
                text = self.t("Changed {n} times; at the last day {model}.", n=len(steps) - 1, model=found[-1][1])
            text = f"{self.t(title)}. {text}"
            chart = None
            if len(steps) > 1:
                names = list(dict.fromkeys(model for _, model in found))
                chart = self.chart(self.t("Type of distribution over time") + " · " + self.t(title),
                                   [(self.t(title), [(x, names.index(model)) for x, model in found], "step")],
                                   y_categories=names, comment=text)
            blocks.append(chart or dict(type="note", text=text))
        if not blocks:
            return []
        return [self.heading("How the type of distribution changes",
                             "Which distribution describes the degrees best, day after day.")] + blocks

    def recommended(self, value):
        points = value.get("points") or []
        if not points:
            return []
        for p in points:
            for end in ("", ":lo", ":hi"):
                share = p.get("top10_share" + end)
                p["top10_percent" + end] = None if share is None else 100 * share
        blocks = [
            self.heading("How much is recommended, and how far does it reach?",
                         "Recommendations of each day, and how many different contents and authors they cover."),
            self.over_days("Recommendations served", points, [("served", "Recommendations served")], trend=True),
            self.over_days("Distinct contents", points, [("contents", "Distinct contents"),
                                                          ("authors", "Authors reached")]),
            self.over_days("Reach per author (mean)", points, [("reach_mean", "Reach per author (mean)"),
                                                               ("reach_median", "Reach per author (median)")]),
            self.over_days("Different authors proposed to each user (mean)", points,
                           [("diversity_mean", "Different authors proposed to each user (mean)")], trend=True),
            self.over_days("Gini over authors", points, [("gini", "Gini over authors")], trend=True),
            self.over_days("Share of the 10% most visible authors (%)", points,
                           [("top10_percent", "Share of the 10% most visible authors (%)")], trend=True),
            self.note("Gini and the share of the top 10% are computed over authors recommended at least once."),
        ]
        spread = [self.chart(self.t(title), [(self.t(what), value.get(key) or [], "points")], kind="scatter",
                             x_label="Times recommended", y_label=what, log_x=True, log_y=True)
                  for key, title, what in (("per_content", "Recommendations per content", "Contents"),
                                           ("per_author", "Recommendations per author", "Authors"))]
        if any(spread):
            blocks += [self.heading("How often is each one recommended?",
                                    "How often each content and each author was recommended, over the whole run."),
                       *spread]
        return blocks + self.recommenders(value, points)

    def recommenders(self, value, points):
        def label(key):
            name = key.split(":", 1)[1]
            if name.endswith("-Random"):
                return f"{name[:-7]} · {self.t('random fallback')}"
            return name.replace("-", " → ", 1)

        keys = bare(sorted({k for p in points for k in p if k.startswith("recsys:")}))
        found = value.get("recsys") or {}
        names = value.get("recommenders") or []
        if not (keys or names or found.get("missing")):
            return []
        blocks = [self.heading("Which recommender is at work, and when does it take over?",
                               "Share of each day’s recommendations. A fallback answers when the recommender has "
                               "nothing of its own to propose yet.")]
        if names:
            blocks.append(dict(type="note", text=self.t("Recommenders at work: {names}.", names=", ".join(names))))
        if found.get("missing"):
            blocks.append(self.note(found["missing"]))
        if not keys:
            return blocks

        def daily(key):
            return [at(p, key) if key in p else (p["x"], 0 if p.get("recsys_requests") else None) for p in points]

        followed = bare(sorted({k for p in points for k in p if k.startswith("recsys_followed:")}))
        share = found.get("coverage")  # 0..1
        if isinstance(share, (int, float)) and share < 0.995:
            blocks.append(dict(type="note", text=self.t(
                "The recorded history covers {share}% of the recommendations in the database: older log files "
                "are deleted by rotation.", share=self.n(100 * share, 1))))
        blocks += [
            self.chart(self.t("Recommenders over time (%)"), [(label(k), daily(k), "line") for k in keys]),
            self.chart(self.t("Posts recommended per day"),
                       [(label(k), daily("recsys_posts:" + k.split(":", 1)[1]), "line") for k in keys]),
            self.chart(self.t("Posts from followed authors (%)"),
                       [(label(k), [at(p, k) for p in points], "line") for k in followed]),
        ]
        if not followed:
            blocks.append(self.note("Posts from followed authors were not counted: it takes a run of a YSimulator "
                                    "that records them."))
        return blocks

    def total(self, totals, label, key, digits):
        return (label, totals.get(key), digits, totals.get(f"{key}:lo"), totals.get(f"{key}:hi"))

    def concentration(self, one):
        t = one["totals"]
        comment = None
        if t.get("gini_content") is not None and t.get("coverage_content") is not None:
            comment = self.t("Gini of contents {g}, {c}% of them recommended at least once.",
                             g=self.n(t["gini_content"], 3), c=self.n(t["coverage_content"], 1))
        daily = one.get("daily") or []
        return [
            self.heading("Do a few contents and creators take most of the attention?",
                         "Gini: 0 when all are recommended equally often, close to 1 when a few take everything; "
                         "contents and creators never recommended count. Each day includes everything up to it."),
            self.figures([self.total(t, *one_) for one_ in (
                ("Contents", "contents", 0), ("Creators", "creators", 0), ("Gini, contents", "gini_content", 3),
                ("Gini, creators", "gini_creator", 3),
                ("Contents recommended at least once (%)", "coverage_content", 1),
                ("Creators recommended at least once (%)", "coverage_creator", 1))]),
            dict(type="note", text=comment) if comment else None,
            self.over_days("Gini, contents", daily, [("gini_content", "Gini, contents"),
                                                     ("gini_creator", "Gini, creators")]),
            self.over_days("Contents recommended at least once (%)", daily,
                           [("coverage_content", "Contents"), ("coverage_creator", "Creators")]),
            self.chart(self.t("Recommendations per content"),
                       [(self.t("Contents"), one.get("pmf_content") or [], "points")], kind="scatter",
                       x_label="Times recommended", y_label="Probability", log_x=True, log_y=True),
            self.chart(self.t("Recommendations per creator"),
                       [(self.t("Creators"), one.get("pmf_creator") or [], "points")], kind="scatter",
                       x_label="Times recommended", y_label="Probability", log_x=True, log_y=True),
        ]

    def connected(self, one):
        groups = one.get("ventiles") or []
        t = one["totals"]
        comment = None
        if len(groups) > 1:
            low, high = groups[0], groups[-1]
            comment = self.t("Creators in the group with most neighbours get {r} times the recommendation share of "
                             "those with fewest, and reach {a}% of users against {b}%.",
                             r=self.n(high["share"] / low["share"], 1) if low["share"] else "–",
                             a=self.n(high["reach"], 1), b=self.n(low["reach"], 1))
        xs = "Creators by number of neighbours (20 groups)"
        return [
            self.heading("Are well connected creators seen more?",
                         "Creators are ordered by number of neighbours (followed or follower) at the end and cut into "
                         "20 groups of equal size: 1 has the least connected."),
            self.figures([self.total(t, "Median number of neighbours", "median_degree", 1),
                          self.total(t, "Reciprocity", "reciprocity", 3)]),
            dict(type="note", text=comment) if comment else None,
            self.chart(self.t("Recommendation share per creator (%)"),
                       [(self.t("Creators"), [at(g, "share", 100) for g in groups], "line")], x_label=xs),
            self.chart(self.t("Unique reach (% of users)"),
                       [(self.t("Creators"), [at(g, "reach") for g in groups], "line")], x_label=xs),
        ]

    def popularity(self, one):
        t = one["totals"]
        chart = self.chart(self.t("Popularity and later recommendations"),
                           [(self.t("Correlation"), one.get("rho") or [], "line")],
                           x_label="Age of the content (rounds)", y_label="Correlation")
        if not chart:
            return []
        return [
            self.heading("Does what is already popular get recommended more?",
                         "At each age of a content: Spearman correlation between the popularity collected so far (2 "
                         "points per reaction, 1 per comment) and the recommendations it still gets. Only contents "
                         "whose whole eligibility window is inside the simulation count."),
            self.figures([self.total(t, "Whole window", "auc", 3), self.total(t, "First 24 hours", "auc24", 3)]),
            chart,
        ]

    def paradox(self, one):
        t = one["totals"]
        sentences = []
        if t.get("gap_share") is not None and t.get("c_mean") is not None:
            sentences.append(self.t("{g}% of the users shown at least once follow accounts that are more visible "
                                    "than they are.", g=self.n(t["gap_share"], 1)))
            sentences.append(self.t(
                "Mean C is {c}: users see more contents of their neighbours than neighbours see of theirs."
                if t["c_mean"] > 0 else
                "Mean C is {c}: users see no more of their neighbours than neighbours see of them.",
                c=self.n(t["c_mean"], 4)))
        windows = one.get("windows") or []
        points = [(10 ** ((x + 0.5) / 10), 10 ** ((y + 0.5) / 10)) for x, y, _ in one.get("density") or []]
        cloud = None
        if points:
            low, high = min(min(p) for p in points), max(max(p) for p in points)
            cloud = self.chart(self.t("Own visibility against that of followed accounts"),
                               [(self.t("User groups"), points, "points"),
                                (self.t("Equal visibility"), [(low, low), (high, high)], "dashed")],
                               kind="scatter", x_label="Own visibility",
                               y_label="Mean visibility of followed accounts", log_x=True, log_y=True)
        blocks = [
            self.heading("Do the accounts users follow look more visible than they are?",
                         "Visibility v of a user: distinct users who were shown each of their contents, summed. C: "
                         "contents of neighbours a user was shown, minus times neighbours were shown theirs, divided "
                         "by the number of neighbours. Above zero the neighbourhood is more visible to the user than "
                         "the user is to it."),
            self.figures([self.total(t, "Mean C", "c_mean", 4),
                          self.total(t, "Users with C above zero (%)", "c_positive", 1),
                          self.total(t, "Users with more visible followed accounts (%)", "gap_share", 1)]),
            dict(type="note", text=" ".join(sentences)) if sentences else None,
            self.over_days("Mean C over time", windows, [("c_mean", "Mean C")]),
            self.over_days("Users with more visible followed accounts (%)", windows,
                           [("gap_share", "Users with more visible followed accounts (%)")]),
        ]
        if one.get("window_days", 1) <= 1 and windows:
            blocks.append(dict(type="note", text=self.t(
                "Computed day by day: the value over the whole run is in the cards above.")))
        if one.get("window_days", 1) > 1:
            blocks.append(dict(type="note", text=self.t("Values are computed window by window of {n} days.",
                                                        n=one["window_days"])))
        bands = self.chart(self.t("Median C by band of visibility"),
                           [("C", [at(b, "c_median") for b in one.get("bands") or []], "line")],
                           x_label="Own visibility", x_categories=BANDS)
        blocks.append(bands)
        if cloud:
            blocks += [self.heading("How does each user compare with the accounts they follow?",
                                    "Each point is a group of users with similar values. Above the dashed line the "
                                    "followed accounts are more visible than the user."), cloud]
        matrix = (one.get("persistence") or {}).get("matrix")
        if matrix:
            blocks += [self.heading("Do the same users stay advantaged?",
                                    "Users are split into five groups by C in each window: the table says which group "
                                    "they are in at the next one. A strong diagonal means the same users keep their "
                                    "advantage."),
                       dict(type="matrix", title=self.t("Group before (row) and after (column), %"),
                            rows=[list(row) if self.full else [round(v) for v in row] for row in matrix])]
            links = one["persistence"].get("correlation") or []
            if links:
                blocks.append(dict(type="note", text=self.t(
                    "Mean correlation between consecutive windows {r}; {m}% of the top fifth stays there.",
                    r=self.n(sum(link[1] for link in links) / len(links), 3), m=self.n(matrix[4][4], 0))))
        return blocks

    def null_model(self, state, content, measured):
        """The plugin's test against chance: shown when computed, offered when it can be."""
        if not state or state.get("available") is None:
            return []
        head = [self.heading("Could chance alone give the same result?",
                             "The null model shuffles who is shown what, keeping how many contents each user was "
                             "shown and how many viewers each content had. p is the share of shuffles at least as "
                             "far from their mean as the observed value.")]
        value = state.get("value")
        ask = dict(type="compute", subject="null_model", text=self.t(
            "Not computed yet. It is slow: with large simulations it takes minutes, and it runs only when asked."))
        if not value or "unavailable" in value:
            if value:
                return head + [self.note(value["unavailable"])]
            if not state["available"]:
                return head + [self.note("The null model needs NumPy in the Python of YSocial.")]
            return head + [ask]
        one = value.get(content) or {}
        if one.get("missing"):
            return head + [self.note(one["missing"])]
        blocks = head
        if value.get("computed_runs", 0) < state.get("of", 0) and value.get("computed_runs"):
            ask["text"] = self.t("Not yet computed for every copy.")
            blocks.append(ask)
        elif state.get("stale"):
            ask["text"] = self.t("The simulation has changed since then.")
            blocks.append(ask)
        sentence = self.t("Observed C {c}, expected by chance {m}: z = {z}, p = {p}.", c=self.n(one["c_mean"], 4),
                          m=self.n(one["null_mean"], 4), z=self.n(one["z"], 2), p=self.n(one["p"], 4))
        sentence += " " + self.t("The difference is significant." if one["p"] < 0.05
                                 else "The difference can be explained by chance.")
        histogram = one.get("histogram") or []
        top = max((count for _, count in histogram), default=0)
        seen = {b["x"]: at(b, "c_median")[1:] for b in measured.get("bands") or []}
        bands = one.get("bands") or []
        blocks += [
            self.figures([self.total(one, "Observed C", "c_mean", 4),
                          self.total(one, "Mean of the null model", "null_mean", 4),
                          self.total(one, "Standard deviation of the null model", "null_sd", 4),
                          self.total(one, "z", "z", 2), self.total(one, "p", "p", 4),
                          self.total(one, "Share due to routing (%)", "routing", 1)]),
            dict(type="note", text=sentence),
            self.chart(self.t("Observed against chance"),
                       [(self.t("Permutations"), histogram, "line"),
                        (self.t("Observed"), [(one["c_mean"], 0), (one["c_mean"], top)], "marker")],
                       x_label="Mean C", y_label="Permutations"),
            self.chart(self.t("Median C by band of visibility") + " · " + self.t("Observed against chance"),
                       [(self.t("Observed"), [(b["x"], *seen.get(b["x"], (None,))) for b in bands], "line"),
                        (self.t("Mean of the null model"), [(b["x"], b["mean"]) for b in bands], "dashed"),
                        (self.t("Null model, 2.5–97.5%"), [(b["x"], b["low"]) for b in bands], "bound"),
                        (self.t("Null model, 2.5–97.5%"), [(b["x"], b["high"]) for b in bands], "bound")],
                       x_label="Own visibility", x_categories=BANDS),
            self.chart(self.t("Mean C over time") + " · " + self.t("Observed against chance"),
                       [(self.t("Observed"), [at(p, "c_mean") for p in measured.get("windows") or []], "line"),
                        (self.t("Mean of the null model"), [(p["x"], p["null_mean"])
                                                            for p in one.get("windows") or []], "dashed")]),
            dict(type="note", text=self.t("Computed with {p} permutations.", p=self.shuffles(value)))
            if value.get("permutations") else None,
            dict(type="note", text=self.t("Null model computed for {k} of {n} copies; the histogram is the first one's.",
                                          k=value["computed_runs"], n=state["of"]))
            if value.get("computed_runs") else None,
        ]
        return blocks

    def shuffles(self, value):
        found = value.get("permutations")
        return ", ".join(self.n(p, 0) for p in found) if isinstance(found, list) else self.n(found, 0)

    def visibility(self, value, null=None):
        if "unavailable" in value:
            return [("recommended", "What is recommended", [self.note(value["unavailable"])])]
        groups = [("recommended", "What is recommended", self.recommended(value))]
        exposure = value.get("exposure")
        if not exposure:
            return groups
        if exposure.get("missing"):
            groups.append(("who", "Who gets visibility", [self.note(exposure["missing"])]))
            return groups
        for content, title in (("posts", "Posts"), ("comments", "Comments")):
            one = exposure.get(content) or {}
            if one.get("missing"):
                blocks = [self.note(one["missing"])]
            else:
                blocks = (self.concentration(one) + self.connected(one) + self.popularity(one) + self.paradox(one)
                          + self.null_model(null, content, one))
            groups.append((content, title, blocks))
        return groups

    def section(self, key, title, groups):
        out = [dict(key=k, title=self.t(name) if name else "", blocks=[b for b in blocks if b])
               for k, name, blocks in groups]
        out = [g for g in out if g["blocks"]]
        return dict(key=key, title=self.t(title), groups=out) if out else None


# Settings that only say which run this is, as SimulationShelf leaves them out.
IDENTITY = re.compile(r"(?i)(^|[._])(name|experiment_name|port|uid|id|database_uri|address|host|seed|namespace|folder|path)$")


def written(value):
    if value is None:
        return "–"
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def configuration(parameters, language="en"):
    """One table for the server and one for each client."""
    b, parts = Build(language), {}
    for key, value in parameters.items():
        part, _, name = key.partition(".")
        parts.setdefault(part, []).append([name or part, written(value)])
    return [dict(type="table", title=b.t("Server") if part == "server" else part.replace("client", b.t("Client")),
                 columns=[b.t("Parameter"), b.t("Value")], rows=rows, comment=None) for part, rows in parts.items()]


def exposure_of(raw, content):
    """Totals of the recommendations of one kind of content, or None."""
    value = next((r["value"] for r in raw["results"] if r["what"] == "visibility"), None)
    found = ((value or {}).get("exposure") or {}).get(content) or {}
    return found.get("totals")


def sensitivity(raws, parameters, language="en"):
    """What changes against the first configuration, A, and how visibility moves with it."""
    b, letters = Build(language), "ABCD"
    blocks = [b.heading("What changes together with the parameters?",
                        "A is the reference. Each difference is the value of the other configuration minus A’s. "
                        "When more than one setting differs, the effect cannot be attributed to one of them.")]
    if parameters is None:
        blocks.append(b.note("Which settings differ is not shown: it takes show_config = true on the server."))
    else:
        for number, other in enumerate(parameters[1:], 1):
            keys = [k for k in dict.fromkeys([*parameters[0], *other])
                    if not IDENTITY.search(k) and parameters[0].get(k) != other.get(k)]
            rows = [[k, written(parameters[0].get(k)), written(other.get(k))] for k in sorted(keys)]
            if not rows:
                blocks.append(dict(type="note", text=b.t("{x}: no setting differs from A.", x=letters[number])))
                continue
            blocks.append(dict(type="table", title=b.t("What differs: A and {x}", x=letters[number]),
                               columns=[b.t("Parameter"), "A", letters[number]], rows=rows,
                               comment=b.t("{n} settings differ: the effect cannot be attributed to one.",
                                           n=len(rows)) if len(rows) > 1 else None))
    measures = (("Gini of recommendations per content", "gini_content", 3),
                ("Contents recommended at least once (%)", "coverage_content", 1), ("Mean C", "c_mean", 4),
                ("Users with more visible followed accounts (%)", "gap_share", 1))
    for content, title in (("posts", "Posts"), ("comments", "Comments")):
        found = [exposure_of(raw, content) for raw in raws]
        if found[0] is None or not any(found[1:]):
            continue
        rows = []
        for label, key, digits in measures:
            base = found[0].get(key)
            row = [b.t(label), b.n(base, digits)]
            for one in found[1:]:
                value = (one or {}).get(key)
                if value is None or base is None:
                    row.append("–")
                else:
                    text = b.n(value - base, digits)
                    row.append(("+" if value > base and text != "0" else "") + text)
            rows.append(row)
        blocks.append(dict(type="table", title=b.t(title), columns=[b.t("Measure"), "A"]
                           + [f"Δ {letters[i]}" for i in range(1, len(raws))], rows=rows, comment=None))
    if not any(block["type"] == "table" and block["columns"][0] == b.t("Measure") for block in blocks):
        blocks.append(b.note("No visibility statistics to compare: compute them for these configurations."))
    return blocks


def agents_of(raw):
    sizes = (raw.get("population") or {}).get("sizes") or [None]
    return sizes[0] or (((raw.get("totals") or {}).get("run") or {}).get("agents"))


def build(raw, language="en", full=False, at=None):
    """``raw`` is the answer of the bridge; see ``shelf_bridge.read`` and ``shelf_bridge.group``."""
    b = Build(language, full)
    b.agents, b.at = agents_of(raw), at
    computed, missing, stale = [], [], False
    networks, visibility = [], None
    for result in raw["results"]:
        what, kind, value = result["what"], result["kind"], result["value"]
        title = KINDS.get(kind, "") if what == "network" else "Visibility"
        if value is None:
            missing.append(b.t("Network") + " · " + b.t(title) if what == "network" else b.t(title))
            continue
        computed.append(result["computed"])
        stale = stale or result["stale"]
        of, used = result.get("of"), result.get("used")
        if of and used < of:  # said once, and offered for computation
            missing.append(f"{b.t('Network') + ' · ' if what == 'network' else ''}{b.t(title)} ({used}/{of})")
        if what == "network":
            networks.append((kind, title, b.network(kind, value)))
            for one in raw.get("hourly") or []:
                if one["kind"] != kind:
                    continue
                done, of = one.get("used", 1 if one["value"] else 0), one.get("of", 1)
                if one["value"]:
                    networks.append((f"{kind}_hour", f"{b.t(title)} · {b.t('hourly')}", b.hourly(one["value"])))
                if done < of:
                    text = b.t("Hour by hour is computed only on request: it is slow.")
                    if done:
                        text = b.t("Computed for {k} of {n} copies.", k=done, n=of) + " " + text
                    networks[-1][2].append(dict(type="compute", subject="hourly", text=text))
        else:
            visibility = value
    shown = b.visibility(visibility, raw.get("null_model")) if visibility else None
    overview = b.overview(raw.get("totals"))
    copies = raw.get("copies")
    if copies:
        note = dict(type="note", text=b.t(
            "Median of {n} copies, with the band from the first to the third quartile (minimum and maximum below "
            "4 copies). Each instant uses only the copies that reached it.", n=copies))
        if overview:
            overview["groups"][0]["blocks"].insert(0, note)
        else:
            overview = b.section("overview", "Overview", [("all", "", [note])])
    sections = [overview,
                b.population(raw.get("population")),
                b.section("network", "Network", networks),
                b.section("visibility", "Visibility", shown) if shown else None]
    return dict(lang=b.language, family=raw.get("family"),
                status=dict(computed=min(computed) if computed else None, stale=stale, missing=missing),
                sections=[s for s in sections if s])
