"""What SimulationShelf stored, arranged for reading: sections, guiding questions, charts and comments.

The questions, the "how to read" notes and most sentences are those of the plugin's comparison pages. The result
is plain data, so that any client (the app, ``ysocial-stats show``) only has to draw it.
"""
import time

LINE_POINTS = 120
SCATTER_POINTS = 200

IT = {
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

# The reasons the plugin gives as codes.
CODES = {"exposure_none_written": "Nothing written yet.", "exposure_none_served": "Nothing recommended yet.",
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


class Build:
    def __init__(self, language):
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
        items = [dict(label=self.t(label), value=self.n(value, digits)) for label, value, digits in items
                 if value is not None]
        return dict(type="figures", items=items) if items else None

    def chart(self, title, series, kind="line", x_label="Day", y_label="", log_x=False, log_y=False,
              comment=None, categories=None):
        limit = SCATTER_POINTS if kind == "scatter" else LINE_POINTS
        drawn = []
        for name, points, style in series:
            points = [(x, y) for x, y in points if (not log_x or x > 0) and (not log_y or (y or 0) > 0)]
            if not any(y is not None for _, y in points):
                continue
            points = thin(points, limit)
            drawn.append(dict(name=name, style=style, x=[x for x, _ in points],
                              y=[None if y is None else round(y, 6) for _, y in points]))
        if not drawn:
            return None
        return dict(type="chart", kind=kind, title=title, x_label=self.t(x_label) if x_label else "",
                    y_label=self.t(y_label) if y_label else "", log_x=log_x, log_y=log_y, series=drawn,
                    comment=comment, categories=categories)

    def over_days(self, title, points, lines, y_label="", trend=False):
        """One chart of values against the day; ``lines`` are ``(key, name)``."""
        series = [(self.t(name), [(p["x"], p.get(key)) for p in points], "line") for key, name in lines]
        comment = None
        if trend:
            found = [(p["x"], p.get(lines[0][0])) for p in points if p.get(lines[0][0]) is not None]
            if len(found) > 1:
                comment = self.t("From {a} at day {d1} to {b} at day {d2}.", a=self.n(found[0][1]), d1=found[0][0],
                                 b=self.n(found[-1][1]), d2=found[-1][0])
        return self.chart(self.t(title), series, y_label=y_label, comment=comment)

    # ---- sections ----

    def overview(self, totals):
        if not totals:
            return None
        run, ratios = totals["run"], totals["ratios"]
        blocks = [self.heading("How big was the run?", "Totals of the whole run, as recorded in its database."),
                  self.figures([("Agents", run.get("agents"), 0), ("Simulated days", run.get("days"), 0),
                                ("Rounds", run.get("rounds"), 0)]),
                  self.figures([(key, value, 0) for key, value in (run.get("metrics") or {}).items()]),
                  self.figures([(key, value, 3) for key, value in (ratios or {}).items()])]
        return self.section("overview", "Overview", [("all", "", blocks)])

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
                          log_x=True, log_y=True, comment=self.fit_comment(fit))

    def network(self, kind, value):
        if "unavailable" in value:
            return [self.note(value["unavailable"])]
        points = value.get("points") or []
        if not points:
            return [self.note("No simulated time.")]
        for p in points:
            p["largest_percent"] = None if p.get("largest_share") is None else 100 * p["largest_share"]
        last = points[-1]
        summary = [("Users", last.get("users"), 0), ("Active users", last.get("active"), 0),
                   ("Links", last.get("edges"), 0), ("Average degree", last.get("avg_degree"), 2),
                   ("Density", last.get("density"), 4), ("Modularity", last.get("modularity"), 3)]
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
            self.degree("Total degree", last, "degrees", "total"),
        ]
        if "in_degrees" in last and kind != "match":
            blocks += [self.degree("In-degree", last, "in_degrees", "in"),
                       self.degree("Out-degree", last, "out_degrees", "out")]
        return blocks

    def recommended(self, value):
        points = value.get("points") or []
        if not points:
            return []
        for p in points:
            p["top10_percent"] = None if p.get("top10_share") is None else 100 * p["top10_share"]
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
        keys = sorted({k for p in points for k in p if k.startswith("recsys:")})
        followed = sorted({k for p in points for k in p if k.startswith("recsys_followed:")})
        if keys:
            def label(key):
                name = key.split(":", 1)[1]
                if name.endswith("-Random"):
                    return f"{name[:-7]} · {self.t('random fallback')}"
                return name.replace("-", " → ", 1)
            blocks += [
                self.heading("Which recommender is at work, and when does it take over?",
                             "Share of each day’s recommendations. A fallback answers when the recommender has "
                             "nothing of its own to propose yet."),
                self.chart(self.t("Recommenders over time (%)"),
                           [(label(k), [(p["x"], p.get(k, 0 if p.get("recsys_requests") else None)) for p in points],
                             "line") for k in keys]),
                self.chart(self.t("Posts from followed authors (%)"),
                           [(label(k), [(p["x"], p.get(k)) for p in points], "line") for k in followed]),
            ]
            share = (value.get("recsys") or {}).get("coverage")
            if isinstance(share, (int, float)) and share < 99.5:
                blocks.append(dict(type="note", text=self.t(
                    "The recorded history covers {share}% of the recommendations in the database: older log files "
                    "are deleted by rotation.", share=self.n(share, 0))))
        return blocks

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
            self.figures([("Contents", t.get("contents"), 0), ("Creators", t.get("creators"), 0),
                          ("Gini, contents", t.get("gini_content"), 3), ("Gini, creators", t.get("gini_creator"), 3),
                          ("Contents recommended at least once (%)", t.get("coverage_content"), 1),
                          ("Creators recommended at least once (%)", t.get("coverage_creator"), 1)]),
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
            self.figures([("Median number of neighbours", t.get("median_degree"), 1),
                          ("Reciprocity", t.get("reciprocity"), 3)]),
            dict(type="note", text=comment) if comment else None,
            self.chart(self.t("Recommendation share per creator (%)"),
                       [(self.t("Creators"), [(g["x"], None if g["share"] is None else 100 * g["share"]) for g in groups],
                         "line")], x_label=xs),
            self.chart(self.t("Unique reach (% of users)"),
                       [(self.t("Creators"), [(g["x"], g["reach"]) for g in groups], "line")], x_label=xs),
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
            self.figures([("Whole window", t.get("auc"), 3), ("First 24 hours", t.get("auc24"), 3)]),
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
            self.figures([("Mean C", t.get("c_mean"), 4), ("Users with C above zero (%)", t.get("c_positive"), 1),
                          ("Users with more visible followed accounts (%)", t.get("gap_share"), 1)]),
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
                            rows=[[round(v) for v in row] for row in matrix])]
        return blocks

    def visibility(self, value):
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
                blocks = self.concentration(one) + self.connected(one) + self.popularity(one) + self.paradox(one)
            groups.append((content, title, blocks))
        return groups

    def section(self, key, title, groups):
        out = [dict(key=k, title=self.t(name) if name else "", blocks=[b for b in blocks if b])
               for k, name, blocks in groups]
        out = [g for g in out if g["blocks"]]
        return dict(key=key, title=self.t(title), groups=out) if out else None


def build(raw, language="en"):
    """``raw`` is the answer of the bridge; see ``shelf_bridge.read``."""
    b = Build(language)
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
        if what == "network":
            networks.append((kind, title, b.network(kind, value)))
        else:
            visibility = value
    sections = [b.overview(raw.get("totals")),
                b.section("network", "Network", networks),
                b.section("visibility", "Visibility", b.visibility(visibility)) if visibility else None]
    return dict(lang=b.language, family=raw.get("family"),
                status=dict(computed=min(computed) if computed else None, stale=stale, missing=missing),
                sections=[s for s in sections if s])
