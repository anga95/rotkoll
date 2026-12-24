"""Rotkoll • local GEDCOM review, Python 3.10+."""
import argparse
from collections import defaultdict
from contextlib import closing
from dataclasses import astuple, dataclass
from datetime import datetime
import hashlib
import html
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata
import webbrowser


def logical_lines(text):
    """Some exporters write literal newlines inside long text fields."""
    pending = None
    for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        if not line.strip():
            continue
        if (pending and not re.match(r"^\s*\d+\s+", line)
                and re.match(r"^\s*\d+\s+(?:TEXT|NOTE|CONC|CONT)\b", pending[1][0])):
            pending[1].append(line)
            continue
        if pending:
            yield pending[0], "\n".join(pending[1])
        pending = number, [line]
    if pending:
        yield pending[0], "\n".join(pending[1])


def parse(text):
    """Keep tag paths and repeated values, never execute embedded links."""
    records = {}
    stack = []
    record = None
    for number, line in logical_lines(text):
        if not line.strip():
            continue
        match = re.fullmatch(r"(\d+)\s+(?:(@[^\s@]+@)\s+)?([\w]+)(?:\s+(.*))?", line.strip(), re.DOTALL)
        if not match:
            raise ValueError(f"Ogiltig rad {number}")
        level, key, tag, value = match.groups()
        level, value = int(level), value or ""
        if level == 0:
            stack = [tag]
            record = None
            if key:
                if key in records:
                    raise ValueError(f"Upprepat ID på rad {number}")
                record = defaultdict(list)
                records[key] = (tag, record)
            continue
        if level > len(stack) or key:
            raise ValueError(f"Ogiltig nivå på rad {number}")
        stack[level:] = [tag]
        if record is None:
            continue
        path = ".".join(stack[1:])
        if tag in ("CONC", "CONT") and level > 1:
            parent = ".".join(stack[1:-1])
            record[parent][-1] += ("\n" if tag == "CONT" else "") + value
        else:
            record[path].append(value)
    if not any(t == "INDI" for t, _ in records.values()):
        raise ValueError("Inga personer hittades")
    return records


def year(date):
    match = re.search(r"\b[0-9]{4}\b", date)
    return match[0] if match else ""


def normalized(name):
    return " ".join(unicodedata.normalize("NFC", name).casefold().split())


@dataclass(frozen=True)
class Person:
    key: str
    name: str
    birth: str
    death: str
    parents: str
    sources: str
    flags: str
    fingerprint: str
    parent_ids: tuple = ()
    events: tuple = ()
    partners: tuple = ()


def analyze(records):
    people = {i: p for i, (t, p) in records.items() if t == "INDI"}
    names = {i: p.get("NAME", ["?"])[0].replace("/", "").strip() or "?"
             for i, p in people.items()}
    parents = defaultdict(set)
    partners = defaultdict(set)
    groups = defaultdict(list)
    for i, (kind, family) in records.items():
        if kind == "FAM":
            couple = set(family.get("HUSB", []) + family.get("WIFE", [])) & people.keys()
            for member in couple:
                partners[member].update(couple - {member})
            for child in family.get("CHIL", []):
                parents[child].update(family.get("HUSB", []) + family.get("WIFE", []))
    for i, p in people.items():
        for family in p.get("FAMC", []):
            if family in records and records[family][0] == "FAM":
                f = records[family][1]
                parents[i].update(f.get("HUSB", []) + f.get("WIFE", []))
        born = year(" ".join(p.get("BIRT.DATE", [])))
        if names[i] != "?" and born:
            groups[normalized(names[i]), born].append(i)
    candidates = {i for ids in groups.values() if len(ids) > 1 for i in ids}
    result = []
    for i, p in people.items():
        def event(tag):
            return " · ".join(p.get(tag + ".DATE", []) + p.get(tag + ".PLAC", []))

        flags = []
        if i in candidates:
            twin = any(re.search(r"\b(?:tvilling(?:ar)?|twins?)\b", v, re.I)
                       for v in p.get("BIRT.NOTE", []))
            flags.append("Tvilling nämnd – granska separat" if twin else "Möjlig dubblett")
        if not year(" ".join(p.get("BIRT.DATE", []))):
            flags.append("Saknar födelseår")
        if len(parents[i].intersection(people)) < 2:
            flags.append("Ofullständiga föräldrar")
        if i in parents[i] or any(j not in people for j in parents[i]):
            flags.append("Kontrollera familjelänk")
        refs = []
        for path, values in p.items():
            if path.split(".")[-1] != "SOUR":
                continue
            for value in filter(None, values):
                if value.startswith("@") and value.endswith("@"):
                    if value not in records or records[value][0] != "SOUR":
                        flags.append("Bruten källreferens")
                        continue
                    source = records[value][1]
                    value += " " + " ".join(source.get("TITL", []) + source.get("WWW", []))
                refs.append(value.strip())
        links = [url for path, values in p.items() if path.split(".")[-1] in ("NOTE", "WWW")
                 for value in values for url in re.findall(r"https?://[^\s<>\"']+", value, re.I)]
        if not refs:
            flags.append("Länk utan källpost" if links else "Saknar källa")
        for url in dict.fromkeys(links):
            image = re.match(r"https?://sok\.riksarkivet\.se/bildvisning/([A-Za-z0-9_]+)", url, re.I)
            if image:
                refs.append("Riksarkivet " + image[1])
            else:
                host = re.match(r"https?://([a-z0-9.-]+)(?:/|$)", url, re.I)
                refs.append("Webblänk " + (host[1] if host else "(se original)"))
        if not (any(p.get("DEAT.DATE", [])) or "Y" in p.get("DEAT", [])):
            flags.append("Kontrollera livsstatus")
        family = ", ".join(names.get(j, "?") + " " + j for j in sorted(parents[i]))
        sources = " · ".join(dict.fromkeys(refs))
        data = json.dumps([p, family, sources], sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(data.encode()).hexdigest()
        events = []
        for tag, label in [("CHR", "Dop"), ("BAPM", "Dop"), ("BURI", "Begravning"),
                           ("RESI", "Bosättning"), ("OCCU", "Yrke"), ("EVEN", "Händelse")]:
            for path, values in p.items():
                if path in (tag, tag+".DATE", tag+".PLAC", tag+".ADDR", tag+".ADDR.ADR1"):
                    for index, value in enumerate(values):
                        types = p.get(tag+".TYPE", [])
                        caption = types[index] if path == tag and index < len(types) else label
                        if value and value != "Y":
                            events.append((caption, value))
        result.append(Person(i, names[i], event("BIRT"), event("DEAT"), family,
                             sources, " · ".join(dict.fromkeys(flags)), digest,
                             tuple(sorted(parents[i].intersection(people))),
                             tuple(events), tuple(sorted(partners[i]))))
    return result


def compare(current, previous):
    """IDs are hints within one tree. Avoid matching renamed or recycled IDs."""
    old = {person.key: person for person in previous}
    changes = {}
    for person in current:
        before = old.pop(person.key, None)
        if not before:
            changes[person.key] = "Nytt ID"
        elif normalized(before.name) != normalized(person.name):
            changes[person.key] = "Kontrollera ID"
        elif before.fingerprint != person.fingerprint:
            changes[person.key] = "Ändrad"
    return changes, list(old.values())


def render(people, previous=None):
    changes, missing = ({}, []) if previous is None else compare(people, previous)
    missing_ids = {p.key for p in missing}
    rows = []
    for person in people + missing:
        key, name, birth, death, parents, sources, flags = astuple(person)[:7]
        change = changes.get(key, "")
        if key in missing_ids:
            change = "Saknas nu"
        warning = "".join(f"<span>{html.escape(s)}</span>" for s in flags.split(" · ") if s)
        kind = " ".join(code for code, label in [
            ("dup", "Möjlig dubblett"), ("source", "Saknar källa"),
            ("links", "Länk utan källpost"), ("parents", "Ofullständiga föräldrar")] if label in flags)
        if change:
            kind += " delta"
        if change == "Saknas nu":
            kind = "missing"
        cells = "".join(f"<td>{html.escape(x) or '—'}</td>" for x in
                        [birth, death, parents, sources])
        rows.append(f'<tr data-kind="{kind}" data-person="{html.escape(key)}"><td><b>{html.escape(name)}</b>'
                    f'<small>{html.escape(key)} {change}</small></td>{cells}<td>{warning}</td></tr>')
    counts = [len(people), sum("Möjlig dubblett" in p.flags for p in people),
              sum("Saknar källa" in p.flags for p in people),
              sum("Länk utan källpost" in p.flags for p in people),
              sum("Ofullständiga föräldrar" in p.flags for p in people)]
    labels = ["Personer", "Möjliga dubbletter", "Utan källspår", "Länk utan källpost", "Färre än två föräldrar"]
    codes = ["all", "dup", "source", "links", "parents"]
    if previous is not None:
        counts.extend([len(changes), len(missing)])
        labels.extend(["Nya eller ändrade", "Saknas nu"])
        codes.extend(["delta", "missing"])
    buttons = "".join(f'<button data-filter="{code}">{label}<strong>{count}</strong></button>'
                      for code, label, count in zip(codes, labels, counts))
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    graph = {p.key: [p.name, p.birth, p.death, p.parent_ids, p.sources, p.flags, p.events, p.partners] for p in people}
    payload = json.dumps(graph, ensure_ascii=False).replace("<", r"\u003c")
    template = template.replace("/*GRAPH*/", payload)
    return template.replace("<!--FILTERS-->", buttons).replace("<!--ROWS-->", "".join(rows))


def read_gedcom(path):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return analyze(parse(raw.decode(encoding)))


def save(people, previous=None, base=None):
    root = base or Path.home() / ".rotkoll"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=root))
    database = folder / "rotkoll.sqlite"
    with closing(sqlite3.connect(database)) as conn, conn:
        conn.execute("""CREATE TABLE people (
            id TEXT PRIMARY KEY, name TEXT, birth TEXT, death TEXT, parents TEXT,
            sources TEXT, flags TEXT, fingerprint TEXT)""")
        conn.executemany("INSERT INTO people VALUES (?,?,?,?,?,?,?,?)", (astuple(p)[:8] for p in people))
    page = folder / "rapport.html"
    page.write_text(render(people, previous), encoding="utf-8")
    return page


def main():
    cli = argparse.ArgumentParser(description="Granska GEDCOM lokalt. Skapar privata filer i ~/.rotkoll.")
    cli.add_argument("gedcom", type=Path)
    cli.add_argument("--previous", type=Path, help="Äldre GEDCOM från samma träd")
    cli.add_argument("--open", action="store_true", help="Öppna rapporten i webbläsaren")
    args = cli.parse_args()
    try:
        people = read_gedcom(args.gedcom)
        previous = read_gedcom(args.previous) if args.previous else None
        page = save(people, previous)
    except (ValueError, OSError, sqlite3.Error):
        cli.error("Kontrollera behörigheter och GEDCOM-format (UTF-8 eller UTF-16 med BOM).")
    print(f"{len(people)} personer. Privat rapport och databas i {page.parent}")
    if args.open:
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
