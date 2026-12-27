"""Draw the profile stats cards from live GitHub data. Standard library only."""
import json
import math
import os
import re
import sys
import urllib.request
from collections import Counter
from datetime import date
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = sys.argv[1] if len(sys.argv) > 1 else "dist"
FONT = 'font-family="Poppins,Segoe UI,Helvetica,Arial,sans-serif"'
LEVELS = [("S", 1), ("A+", 12.5), ("A", 25), ("A-", 37.5), ("B+", 50), ("B", 62.5), ("B-", 75), ("C+", 87.5), ("C", 100)]
COLORS = ["#FFD700", "#00FF88", "#00E0B8", "#00D9FF", "#4F9BFF", "#8C7BFF", "#DA7BFF", "#FF6FA3", "#FF9F43"]
QUOTES = [
    (["All models are wrong,", "but some are useful."], "George E. P. Box", "Statistician"),
    (["The purpose of computing is insight,", "not numbers."], "Richard Hamming", "Mathematician"),
    (["The greatest value of a picture is when it forces us", "to notice what we never expected to see."],
     "John W. Tukey", "Exploratory Data Analysis, 1977"),
    (["Far better an approximate answer to the right question,", "than an exact answer to the wrong question."],
     "John W. Tukey", "Adapted from The Future of Data Analysis, 1962"),
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      contributionYears
      totalPullRequestReviewContributions
      contributionCalendar {
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
      commitContributionsByRepository(maxRepositories: 100) {
        repository { isFork primaryLanguage { name color } }
        contributions { totalCount }
      }
    }
  }
  repository(owner: $login, name: "daily-eda") {
    defaultBranchRef { target { ... on Commit { history(first: 30) { nodes { messageHeadline } } } } }
  }
}
"""


def fetch(url, body=None):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "profile-stats",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def text(x, y, value, size, fill, weight=400, anchor="middle"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" {FONT} font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}">{escape(str(value))}</text>')


def card(name, width, height, title, c1, c2, body, label):
    def layer(fill, extra=""):
        return (f'<rect x="1.5" y="1.5" width="{width - 3}" height="{height - 3}" rx="20" '
                f'fill="url(#{fill})"{extra}/>')

    heading = ""
    if title:
        heading = ('<rect x="34" y="24" width="5" height="22" rx="2.5" fill="url(#bd)"/>'
                   + text(49, 42, title, 20, c1, 700, "start"))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}"><defs>'
        f'<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/>'
        f'<stop offset="1" stop-color="{c2}"/></linearGradient>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101A33"/>'
        '<stop offset="1" stop-color="#0A0D1C"/></linearGradient>'
        f'<radialGradient id="gl" cx=".1" cy="0" r=".9"><stop offset="0" stop-color="{c1}" stop-opacity=".28"/>'
        f'<stop offset="1" stop-color="{c1}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="gr" cx="1" cy="1" r=".8"><stop offset="0" stop-color="{c2}" stop-opacity=".24"/>'
        f'<stop offset="1" stop-color="{c2}" stop-opacity="0"/></radialGradient></defs>'
        + layer("bg") + layer("gl") + layer("gr", ' stroke="url(#bd)" stroke-width="2.5"')
        + heading + body + "</svg>\n"
    )
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as handle:
        handle.write(svg)


def all_time_contributions(years):
    """Add up every calendar year, because GitHub only returns one year at a time."""
    parts = " ".join(
        f'y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z", to: "{year}-12-31T23:59:59Z") '
        "{ contributionCalendar { totalContributions } }"
        for year in years
    )
    query = f"query($login: String!) {{ user(login: $login) {{ {parts} }} }}"
    result = fetch("https://api.github.com/graphql", {"query": query, "variables": {"login": USER}})
    if result.get("errors"):
        raise SystemExit(f"GraphQL error: {result['errors']}")
    return sum(year["contributionCalendar"]["totalContributions"] for year in result["data"]["user"].values())


def overview(stars, all_time, active, longest, since):
    items = [
        (f"{stars:,}", "Stars earned", "on my projects", "#FFD700"),
        (f"{all_time:,}", "Contributions", "all time", "#00FF88"),
        (f"{active}", "Active days", "in the last year", "#DA7BFF"),
        (f"{longest} days", "Longest streak", "in the last year", "#FF4D8D"),
        (since, "On GitHub since", "and still building", "#FF9F43"),
    ]
    body = ""
    for i, (value, name, note, color) in enumerate(items):
        x = 22 + i * 189
        body += (f'<rect x="{x}" y="22" width="180" height="116" rx="18" fill="{color}" fill-opacity=".13" '
                 f'stroke="{color}" stroke-opacity=".8" stroke-width="1.6"/>')
        body += text(x + 90, 68, value, 32, color, 700)
        body += text(x + 90, 96, name, 16, "#F1F5FB", 600)
        body += text(x + 90, 118, note, 13, "#C6D0E0")
    card("stats-overview.svg", 980, 160, "", "#00D9FF", "#FF4D8D", body,
         "; ".join(f"{name} {note}: {value}" for value, name, note, _ in items))


def grade(commits, prs, issues, reviews, stars, followers):
    """Same scoring as github-readme-stats: (level, percentile), where a lower percentile is better."""
    def exponential(x):
        return 1 - 2 ** -x

    def log_normal(x):
        return x / (1 + x)

    parts = [
        (2, exponential(commits / 1000)),
        (3, exponential(prs / 50)),
        (1, exponential(issues / 25)),
        (1, exponential(reviews / 2)),
        (4, log_normal(stars / 50)),
        (1, log_normal(followers / 10)),
    ]
    percentile = 100 * (1 - sum(w * score for w, score in parts) / sum(w for w, _ in parts))
    level = next(name for name, limit in LEVELS if percentile <= limit)
    return level, percentile


def grade_card(level, percentile):
    radius, cx, cy = 58, 122, 100
    around = 2 * math.pi * radius
    names = [name for name, _ in LEVELS]
    position = names.index(level)
    body = (f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#FFFFFF" stroke-opacity=".12" stroke-width="13"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="url(#bd)" stroke-width="13" stroke-linecap="round" '
            f'stroke-dasharray="{around * (100 - percentile) / 100:.2f} {around:.2f}" transform="rotate(-90 {cx} {cy})"/>')
    body += text(cx, cy + 15, level, 44, "#FFFFFF", 700)
    body += text(226, 56, "GitHub Grade", 24, "#00FF88", 700, "start")
    score = f"Score {100 - percentile:.0f} out of 100"
    if position:
        score += f"  \u00b7  Next grade: {names[position - 1]}"
    body += text(226, 84, score, 16, "#F1F5FB", 600, "start")
    for i, (name, color) in enumerate(zip(names, COLORS)):
        x = 226 + i * 80
        current = name == level
        body += (f'<rect x="{x}" y="104" width="72" height="38" rx="11" fill="{color}" fill-opacity="{1 if current else 0.16}" '
                 f'stroke="{color}" stroke-opacity="{1 if current else 0.6}" stroke-width="1.6"/>')
        body += text(x + 36, 129, name, 17, "#0A0D1C" if current else "#F1F5FB", 700)
    body += text(226, 168, "Based on commits, pull requests, stars, followers, issues and reviews",
                 13.5, "#C6D0E0", 400, "start")
    card("stats-grade.svg", 980, 200, "", "#00FF88", "#BD00FF", body,
         f"GitHub grade {level}, score {100 - percentile:.0f} out of 100")


def languages(counts, colors):
    top = counts.most_common(6)
    total = sum(counts.values()) or 1
    radius, cx, cy = 74, 128, 176
    around = 2 * math.pi * radius
    body, offset = "", 0.0
    for name, value in top:
        length = around * value / total
        body += (f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{colors[name]}" stroke-width="30" '
                 f'stroke-dasharray="{max(length - 2, 0.5):.2f} {around:.2f}" stroke-dashoffset="{-offset:.2f}" '
                 f'transform="rotate(-90 {cx} {cy})"/>')
        offset += length
    if top:
        body += text(cx, cy - 1, f"{100 * top[0][1] / total:.0f}%", 25, "#FFFFFF", 700)
        body += text(cx, cy + 19, top[0][0], 13, "#C6D0E0")
    for i, (name, value) in enumerate(top):
        y = 98 + i * 31
        body += f'<circle cx="262" cy="{y - 5}" r="7" fill="{colors[name]}"/>'
        body += text(278, y, name, 15, "#F1F5FB", 600, "start")
        body += text(446, y, f"{100 * value / total:.1f}%", 14, "#C6D0E0", 400, "end")
    card("stats-languages.svg", 480, 290, "Languages by Commits", "#FFD700", "#FF7A00", body,
         "Languages by commits in the last year: "
         + ", ".join(f"{name} {100 * value / total:.1f}%" for name, value in top))


def heatmap(weeks):
    weeks = weeks[-18:]
    shades = {"NONE": "#1B2742", "FIRST_QUARTILE": "#0B6E74", "SECOND_QUARTILE": "#00A99D",
              "THIRD_QUARTILE": "#00D98B", "FOURTH_QUARTILE": "#A3FF12"}
    body, count, month = "", 0, None
    for i, week in enumerate(weeks):
        first = date.fromisoformat(week["contributionDays"][0]["date"])
        x = 56 + i * 22
        if first.month != month and i < len(weeks) - 1:
            if month is not None or first.day <= 14:
                body += text(x, 76, first.strftime("%b"), 12, "#C6D0E0", 400, "start")
            month = first.month
        for day in week["contributionDays"]:
            row = (date.fromisoformat(day["date"]).weekday() + 1) % 7
            count += day["contributionCount"]
            body += (f'<rect x="{x}" y="{86 + row * 22}" width="18" height="18" rx="4.5" '
                     f'fill="{shades[day["contributionLevel"]]}"/>')
    for row, name in ((1, "M"), (3, "W"), (5, "F")):
        body += text(42, 99 + row * 22, name, 11, "#C6D0E0")
    body += text(56, 264, f"{count:,} contributions in {len(weeks)} weeks", 14, "#F1F5FB", 600, "start")
    for i, shade in enumerate(shades.values()):
        body += f'<rect x="{362 + i * 18}" y="252" width="14" height="14" rx="4" fill="{shade}"/>'
    card("stats-activity.svg", 480, 290, "Recent Activity", "#00FF88", "#00C2FF", body,
         f"{count} contributions in the last {len(weeks)} weeks")


def milestones(value):
    """Return the milestone already reached and the next one."""
    steps = [n * 10 ** p for p in range(1, 7) for n in (1, 2.5, 5)]
    reached = max([s for s in steps if s <= value], default=0)
    return int(reached), int(next(s for s in steps if s > value))


def trophies(items):
    width, body = 180, ""
    for i, (name, value, color) in enumerate(items):
        x = 24 + i * 188
        cx = x + width / 2
        reached, target = milestones(value)
        share = min(value / target, 1)
        body += (f'<rect x="{x}" y="22" width="{width}" height="206" rx="18" fill="{color}" fill-opacity=".13" '
                 f'stroke="{color}" stroke-opacity=".8" stroke-width="1.6"/>')
        body += (f'<g transform="translate({cx} 40)"><path d="M-22 6H-36C-36 24 -28 31 -17 32M22 6H36C36 24 28 31 17 32" '
                 f'fill="none" stroke="{color}" stroke-width="4.5" stroke-linecap="round"/>'
                 f'<path d="M-23 0H23C23 26 15 42 0 45C-15 42 -23 26 -23 0Z" fill="{color}"/>'
                 f'<path d="M-15 6C-14 20 -11 28 -6 33" fill="none" stroke="#FFFFFF" stroke-opacity=".55" '
                 f'stroke-width="3.5" stroke-linecap="round"/>'
                 f'<path d="M-4 44H4V54H-4ZM-17 54H17V62H-17Z" fill="{color}"/></g>')
        body += text(cx, 136, f"{value:,}", 27, "#FFFFFF", 700)
        body += text(cx, 158, name, 15, color, 600)
        body += f'<rect x="{x + 20}" y="174" width="140" height="8" rx="4" fill="#FFFFFF" fill-opacity=".14"/>'
        body += f'<rect x="{x + 20}" y="174" width="{max(140 * share, 8):.1f}" height="8" rx="4" fill="{color}"/>'
        note = f"{reached:,}+ reached" if reached else "Getting started"
        body += text(cx, 200, note, 12, "#F1F5FB")
        body += text(cx, 216, f"Next: {target:,}", 12, "#C6D0E0")
    card("trophies.svg", 980, 250, "", "#FFD700", "#BD00FF", body,
         "Milestones: " + ", ".join(f"{name} {value:,}" for name, value, _ in items))


def quote_card(today):
    lines, author, source = QUOTES[today.toordinal() % len(QUOTES)]
    body = ('<text x="44" y="118" font-family="Georgia,serif" font-size="130" fill="url(#bd)" fill-opacity=".75">\u201c</text>')
    for i, line in enumerate(lines):
        body += text(500, 74 + i * 36, line, 27, "#FFFFFF", 600)
    body += '<rect x="460" y="130" width="80" height="4" rx="2" fill="url(#bd)"/>'
    body += text(500, 162, author, 18, "#FFD700", 700)
    body += text(500, 184, source, 13.5, "#C6D0E0")
    card("quote.svg", 980, 208, "", "#FF4D8D", "#FFD700", body, f"{' '.join(lines)} - {author}")


def main():
    result = fetch("https://api.github.com/graphql", {"query": QUERY, "variables": {"login": USER}})
    if result.get("errors"):
        raise SystemExit(f"GraphQL error: {result['errors']}")
    user = result["data"]["user"]
    commits = fetch(f"https://api.github.com/search/commits?q=author:{USER}&per_page=1")["total_count"]

    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)

    counts, colors = Counter(), {}
    for entry in collection["commitContributionsByRepository"]:
        language = entry["repository"]["primaryLanguage"]
        if language and not entry["repository"]["isFork"]:
            counts[language["name"]] += entry["contributions"]["totalCount"]
            colors[language["name"]] = language["color"] or "#8FA3BF"

    eda = 0
    repo = result["data"]["repository"]
    if repo and repo["defaultBranchRef"]:
        for node in repo["defaultBranchRef"]["target"]["history"]["nodes"]:
            match = re.match(r"day-(\d+)", node["messageHeadline"])
            eda = max(eda, int(match.group(1)) if match else 0)

    os.makedirs(OUT, exist_ok=True)
    stars = sum(node["stargazerCount"] for node in user["repositories"]["nodes"])
    overview(stars, all_time_contributions(collection["contributionYears"]),
             sum(1 for d in days if d["contributionCount"]),
             longest, user["createdAt"][:4])
    quote_card(date.today())
    grade_card(*grade(
        commits, user["pullRequests"]["totalCount"], user["issues"]["totalCount"],
        collection["totalPullRequestReviewContributions"], stars, user["followers"]["totalCount"],
    ))
    languages(counts, colors)
    heatmap(calendar["weeks"])
    trophies([
        ("Commits", commits, "#00D9FF"),
        ("Followers", user["followers"]["totalCount"], "#FF4D8D"),
        ("Pull Requests", user["pullRequests"]["totalCount"], "#00FF88"),
        ("Own Projects", user["repositories"]["totalCount"], "#FF9F43"),
        ("Daily EDAs", eda, "#DA7BFF"),
    ])


if __name__ == "__main__":
    main()
