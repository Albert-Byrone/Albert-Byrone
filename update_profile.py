"""Redraw dark_mode.svg and light_mode.svg with live GitHub stats. Stdlib only."""
import html
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

USER = "Albert-Byrone"
JOINED = date(2017, 7, 19)  # GitHub account creation, shown as "Uptime"
W = 56  # info column width in characters

ART = r"""
           .:---=-:-=--:.
      .-=++*****--=-=****.
     :**********:-*:-****+
     =***********+++******=
    .**********************+:
    +********************+*##*+-
   +*+***++++++++++++=====+++++=.
 .+####%*=====++=====-..===
 =+==#%%#=====+*--===#-:==-.::
     .%%%+======:==+=======-::
    :::#@+==========+=====:           :-::.
    .:-:-+++=======+#==-:      .+=---*#==--
     :.   .:-----+*=+:         +@%%%%%%++-:
                -++===.      =%%%%%%%@* .
            .-=***+-:+*-.    *@%%%@%#+.
          :=***++#*-:-##*+-.=%%%%%-.
        -*****: *+*+++++*****##%%-
       -******-:*-+***+=.=*****+:
       .==+****#*=+*****   .::.
        .-==+####%******.
         .#*+##%%%#+***+.
         .=%%%%%%#*+****=
            +##**#****+*:
             :==--=+*==:
       ..   ..:  .=..--    ..
     ::-:  ::     :.::.::::::::
      ..:::--..  ..:::::::::..
"""

PALETTES = {
    "dark": {"bg": "#0d1117", "border": "#30363d", "art": "#8b949e", "head": "#58a6ff", "key": "#ffa657",
             "val": "#c9d1d9", "dim": "#484f58", "add": "#3fb950", "del": "#f85149"},
    "light": {"bg": "#ffffff", "border": "#d0d7de", "art": "#57606a", "head": "#0969da", "key": "#953800",
              "val": "#24292f", "dim": "#afb8c1", "add": "#1a7f37", "del": "#cf222e"},
}

PROFILE_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    id
    followers { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) { totalCount }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { id stargazerCount isFork }
    }
  }
}"""

# Repos are looked up by id, never by name: Actions logs on a public repo are
# public, and an error message must not print a private repo's name.
HISTORY_QUERY = """
query($repo: ID!, $author: ID!, $cursor: String) {
  node(id: $repo) { ... on Repository { defaultBranchRef { target { ... on Commit {
    history(first: 100, author: {id: $author}, after: $cursor) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { additions deletions }
    }
  } } } } }
}"""


def graphql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                resp = json.load(r)
            if not resp.get("errors"):
                return resp["data"]
            error = RuntimeError(resp["errors"])
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise
            error = e
        except OSError as e:
            error = e
        time.sleep(2 ** attempt)
    raise error  # fail the run and keep yesterday's card rather than publish a wrong number


def repo_totals(repo_id, author_id):
    commits = added = deleted = 0
    cursor = None
    while True:
        ref = graphql(HISTORY_QUERY, repo=repo_id, author=author_id, cursor=cursor)["node"]["defaultBranchRef"]
        if ref is None:  # empty repo
            return 0, 0, 0
        history = ref["target"]["history"]
        commits = history["totalCount"]
        added += sum(n["additions"] for n in history["nodes"])
        deleted += sum(n["deletions"] for n in history["nodes"])
        if not history["pageInfo"]["hasNextPage"]:
            return commits, added, deleted
        cursor = history["pageInfo"]["endCursor"]


def fetch_stats():
    repos, cursor = [], None
    while True:
        user = graphql(PROFILE_QUERY, login=USER, cursor=cursor)["user"]
        repos += user["repositories"]["nodes"]
        if not user["repositories"]["pageInfo"]["hasNextPage"]:
            break
        cursor = user["repositories"]["pageInfo"]["endCursor"]
    own = [r["id"] for r in repos if not r["isFork"]]
    with ThreadPoolExecutor(5) as pool:
        totals = list(pool.map(lambda repo_id: repo_totals(repo_id, user["id"]), own))
    commits, added, deleted = (sum(column) for column in zip(*totals))
    return {
        "repos": user["repositories"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": user["followers"]["totalCount"],
        "commits": commits,
        "added": added,
        "deleted": deleted,
    }


def uptime(start, today):
    months = (today.year - start.year) * 12 + today.month - start.month - (today.day < start.day)
    return f"{months // 12} years, {months % 12} months"


def row(key, value, width=W):
    dots = "." * max(width - len(key) - len(value) - 3, 1)
    return [(f"{key}: ", "key"), (f"{dots} ", "dim"), (value, "val")]


def pair(key1, value1, key2, value2):
    return row(key1, value1, 32) + [(" | ", "dim")] + row(key2, value2, W - 35)


def heading(text):
    return [(f"{text} ", "head"), ("─" * (W - len(text) - 1), "dim")]


def info_lines(s):
    return [
        heading(f"{USER.lower()}@github"),
        [],
        row("OS", "Linux, macOS"),
        row("Uptime", f"{uptime(JOINED, date.today())} on GitHub"),
        row("Host", "Moringa School"),
        row("Kernel", "Full-Stack Software Engineer"),
        row("Location", "Nairobi, Kenya"),
        [],
        row("Languages.Programming", "Python, JavaScript, TypeScript"),
        row("Languages.Real", "English"),
        row("Frameworks", "Django, Flask, React, Angular"),
        row("Hobbies", "Coding"),
        row("Hobbies.Software", "AI/ML"),
        [],
        heading("─ Contact"),
        row("Email", "albertbyrone1677@gmail.com"),
        row("Website", "albert-byrone.surge.sh"),
        row("LinkedIn", "in/albert-byrone"),
        row("Twitter", "@byrone_albert"),
        [],
        heading("─ GitHub Stats"),
        pair("Repos", f"{s['repos']} {{Contributed: {s['contributed']}}}", "Stars", f"{s['stars']:,}"),
        pair("Commits", f"{s['commits']:,}", "Followers", f"{s['followers']:,}"),
        [("Lines: ", "key"), (f"{s['added'] - s['deleted']:,}", "val"), (" ( ", "dim"),
         (f"{s['added']:,}++", "add"), (", ", "dim"), (f"{s['deleted']:,}--", "del"), (" )", "dim")],
    ]


def render(colors, stats):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="500" viewBox="0 0 840 500" '
        'font-family="Consolas, Menlo, monospace" font-size="13px">',
        f'<rect x="0.5" y="0.5" width="839" height="499" rx="10" fill="{colors["bg"]}" stroke="{colors["border"]}"/>',
    ]
    for i, line in enumerate(ART.strip("\n").split("\n")):
        out.append(f'<text x="25" y="{45 + i * 15}" fill="{colors["art"]}" xml:space="preserve">{html.escape(line)}</text>')
    for i, spans in enumerate(info_lines(stats)):
        if spans:
            body = "".join(f'<tspan fill="{colors[c]}">{html.escape(text)}</tspan>' for text, c in spans)
            out.append(f'<text x="390" y="{45 + i * 18}" xml:space="preserve">{body}</text>')
    return "\n".join(out + ["</svg>", ""])


def selfcheck():
    assert uptime(date(2017, 7, 19), date(2026, 7, 18)) == "8 years, 11 months"
    assert uptime(date(2017, 7, 19), date(2026, 7, 19)) == "9 years, 0 months"
    sample = dict(repos=9999, contributed=999, stars=99999, followers=99999, commits=999999,
                  added=999_999_999, deleted=99_999_999)
    for spans in info_lines(sample):
        assert len("".join(text for text, _ in spans)) <= W, spans


if __name__ == "__main__":
    selfcheck()
    stats = fetch_stats()
    print(stats)
    for mode, colors in PALETTES.items():
        with open(f"{mode}_mode.svg", "w", encoding="utf-8") as f:
            f.write(render(colors, stats))
