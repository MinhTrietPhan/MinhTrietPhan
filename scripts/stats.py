"""Draws the activity and language cards for the profile README. Runs in GitHub Actions, standard library only."""
import json, os, sys, urllib.request
from html import escape
from pathlib import Path

USER, OUT = os.environ["GH_USER"], Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
# A copied Hugo theme and this site's own pages would hide the languages I write.
SKIP_REPOS = {"Report-AWS", "portfolio", USER}
SKIP_LANGUAGES = {"Jupyter Notebook"}  # counted with saved outputs, so its size says little

QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{name languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""

def fetch():
    body = json.dumps({"query": QUERY, "variables": {"u": USER}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body, {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.load(reply)
    if answer.get("errors"):
        raise SystemExit(answer["errors"])
    return answer["data"]["user"]

def streaks(days):
    longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)
    recent = days[:-1] if days and not days[-1]["contributionCount"] else days  # today may still be empty
    current = 0
    for day in reversed(recent):
        if not day["contributionCount"]:
            break
        current += 1
    return current, longest

THEMES = {"": ("#ffffff", "#d1d9e0", "#1f2328", "#59636e", "#25695a"), "-dark": ("#0d1117", "#3d444d", "#f0f6fc", "#9198a1", "#5fc3a8")}

def card(theme, title, inner):
    back, line, ink, soft, accent = THEMES[theme]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="200" viewBox="0 0 420 200" role="img" aria-label="{escape(title)}" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif">
<rect x=".5" y=".5" width="419" height="199" rx="8" fill="{back}" stroke="{line}"/>
<text x="24" y="36" font-size="17" font-weight="600" fill="{accent}">{escape(title)}</text>{inner(ink, soft, accent, line)}</svg>"""

def main():
    user = fetch()
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = sorted((d for w in calendar["weeks"] for d in w["contributionDays"]), key=lambda d: d["date"])
    current, longest = streaks(days)
    active = sum(1 for d in days if d["contributionCount"])
    rows = [("Contributions in the last year", calendar["totalContributions"]), ("Active days", active), ("Current streak", f"{current} days"), ("Longest streak", f"{longest} days"), ("Public repositories", user["repositories"]["totalCount"])]

    def activity(ink, soft, accent, line):
        return "".join(f'<text x="24" y="{68 + 27 * i}" font-size="14.5" fill="{soft}">{name}</text><text x="396" y="{68 + 27 * i}" font-size="15" font-weight="600" text-anchor="end" fill="{ink}">{value}</text>' for i, (name, value) in enumerate(rows))

    sizes, colors = {}, {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"] in SKIP_REPOS:
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name not in SKIP_LANGUAGES:
                sizes[name] = sizes.get(name, 0) + edge["size"]
                colors[name] = edge["node"]["color"] or "#8c9691"
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda item: -item[1])[:6]

    def languages(ink, soft, accent, line):
        x, out = 24.0, '<clipPath id="c"><rect x="24" y="56" width="372" height="12" rx="6"/></clipPath><g clip-path="url(#c)">' + f'<rect x="24" y="56" width="372" height="12" fill="{line}"/>'
        for name, size in top:
            width = 372 * size / total
            out += f'<rect x="{x:.1f}" y="56" width="{width:.1f}" height="12" fill="{colors[name]}"/>'
            x += width
        out += "</g>"
        for i, (name, size) in enumerate(top):
            left, y = 24 + 192 * (i % 2), 102 + 31 * (i // 2)
            out += f'<circle cx="{left + 5}" cy="{y - 5}" r="5" fill="{colors[name]}"/><text x="{left + 18}" y="{y}" font-size="14.5" fill="{ink}">{escape(name)} <tspan fill="{soft}">{100 * size / total:.1f}%</tspan></text>'
        return out

    OUT.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (OUT / f"activity{theme}.svg").write_text(card(theme, "GitHub activity", activity), encoding="utf-8")
        (OUT / f"languages{theme}.svg").write_text(card(theme, "Languages I use most", languages), encoding="utf-8")
    print(rows, top)

if __name__ == "__main__":
    main()
