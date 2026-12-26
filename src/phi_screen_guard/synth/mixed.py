"""Screens built from random blocks.

In a fixed layout the model can learn where identifiers sit without reading them. Here any place can hold an
identifier or ordinary text, so the place says nothing and the text has to be read.
"""

from markupsafe import Markup, escape

from .people import World

WORDS = ["Allergies", "Pending", "Approved", "Room 4", "Urgent", "No known allergies", "Fasting", "Left knee", "Normal",
         "Copay due", "Tablet", "Twice daily", "Main entrance", "Ready", "In progress", "Stable", "Interpreter needed",
         "Take with food", "Two refills left", "Signed", "Low sodium diet", "Outpatient", "Priority 2", "Checked in",
         "Audio is on", "Please wait", "Next in line", "To review", "Closed", "Aspirin", "Ward B", "Insulin glargine"]
SAY = ["Can you confirm the dose?", "The results are ready to review.", "Please bring the insurance card.",
       "Take one tablet in the morning.", "The form is not signed yet.", "Thank you for waiting.", "Is there any pain today?"]


def html(seed: int, themes, fonts) -> str:
    w = World(seed)
    r = w.rng
    t = w.pick(themes)
    people = w.people(r.randint(1, 8))
    columns = [r.choice([1, 1, 1.5, 2]) for _ in range(r.randint(1, 4))]

    def patient() -> tuple[str, Markup]:
        p = r.choice(people)
        return r.choice([
            lambda: (r.choice(["Patient", "Name", "For", "Contact", "Guardian", "Caller", "Resident"]), p.name),
            lambda: (r.choice(["Patient", "Name", "Client"]), p.name),
            lambda: (r.choice(["First name", "Hello", "Preferred"]), p.first_name),
            lambda: (r.choice(["Last name", "Family name"]), p.last_name),
            lambda: (r.choice(["DOB", "Born", "Birth date", "b."]), p.dob),
            lambda: (r.choice(["Seen", "Admitted", "Visit", "Due", "Collected", "Since", "On"]), p.day(900, 60)),
            lambda: (r.choice(["Phone", "Cell", "Tel", "Home", "Call"]), p.phone),
            lambda: (r.choice(["Email", "Mail", "Write to"]), p.email),
            lambda: (r.choice(["Address", "Home", "Lives at", "Ship to"]), p.address),
            lambda: (r.choice(["Street", "Address"]), p.street),
            lambda: (r.choice(["City", "Town"]), p.city),
            lambda: (r.choice(["MRN", "Record", "Chart", "Case", "ID", "No."]), p.mrn),
            lambda: (r.choice(["SSN", "Social"]), p.ssn),
            lambda: (r.choice(["Member", "Policy", "Plan ID"]), p.member_id),
        ])()

    def plain(labeled: bool = False) -> tuple[str, str]:
        if labeled and r.random() < 0.08:  # Without its label nobody can tell this phone from a patient's.
            return r.choice(["Clinic phone", "Front desk", "Help line", "Fax to clinic"]), w.clinic_phone()
        lab = w.lab()
        return r.choice([
            lambda: (r.choice(["Drug", "Medication", "Rx", "Order"]), r.choice(w.drugs)),
            lambda: (r.choice(["Problem", "Diagnosis", "Reason"]), r.choice(w.conditions)),
            lambda: (r.choice(["Provider", "Clinician", "By", "Surgeon", "Host", "Signed by"]), w.provider()),
            lambda: (r.choice(["Provider", "With", "PCP"]), w.provider()),
            lambda: (r.choice(["Clinic", "Site"]), r.choice(w.clinics)),
            lambda: (lab["name"], f"{lab['value']} {lab['unit']}"),
            lambda: (r.choice(["Status", "Note", "Info"]), r.choice(WORDS)),
            lambda: (r.choice(["Status", "Note", "Info"]), r.choice(WORDS)),
            lambda: (r.choice(["Amount", "Balance"]), f"${r.randint(5, 2000)}.{r.randint(10, 99)}"),
            lambda: (r.choice(["Time", "Slot"]), w.time()),
            lambda: (r.choice(["Code", "CPT"]), str(r.choice([99213, 99214, 93000, 80053, 36415]))),
            lambda: ("Version", f"{r.randint(1, 9)}.{r.randint(0, 30)}.{r.randint(0, 999)}"),
            lambda: ("Type", r.choice(w.visits)),
        ])()

    def slot(share: float = 0.5, labeled: bool = False) -> tuple[str, Markup | str]:
        return patient() if r.random() < share else plain(labeled)

    def look() -> str:
        css = [f"font-size:{r.choice([0.8, 0.9, 1, 1, 1, 1.15, 1.4, 1.8])}em"]
        if r.random() < 0.3:
            css.append("font-weight:700")
        if r.random() < 0.25:
            css.append(f"color:{t[3]}")
        if r.random() < 0.08:
            css.append("letter-spacing:1px")
        if r.random() < 0.2:
            css.append(f"text-align:{r.choice(['right', 'center'])}")
        return ";".join(css)

    def lines() -> str:
        """Bare values, one under the other."""
        return "".join(f"<div style='{look()}'>{escape(slot()[1])}</div>" for _ in range(r.randint(2, 6)))

    def pairs() -> str:
        style = r.choice(["display:block", "margin-right:8px", "display:inline-block;width:40%", "font-weight:700;margin-right:5px"])
        colon, css = r.choice(["", ":", ""]), look()
        return "".join(f"<div style='{css};margin:{r.randint(0, 6)}px 0'><span style='color:{t[3]};{style}'>{k}{colon}</span><span>{escape(v)}</span></div>"
                       for k, v in (slot(labeled=True) for _ in range(r.randint(2, 8))))

    def joined() -> str:
        """Several values in one line of text."""
        out = []
        for _ in range(r.randint(1, 4)):
            sep, labels = r.choice([" · ", " | ", ", ", " – ", " / ", "&nbsp;&nbsp; "]), r.random() < 0.6
            items = [slot(labeled=labels) for _ in range(r.randint(2, 4))]
            out.append(f"<div style='{look()}'>" + sep.join(f"{k.lower() if labels else ''} {escape(v)}" for k, v in items) + "</div>")
        return "".join(out)

    def table() -> str:
        kinds = [r.random() < 0.5 for _ in range(r.randint(2, 4))]
        rows = [[(patient if k else plain)() for k in kinds] for _ in range(r.randint(3, 9))]
        head = "".join(f"<th>{r.choice(['Item', 'Detail', 'Info', 'Person', 'Value', 'Field'])}</th>" for _ in kinds)
        return f"<table><tr>{head}</tr>" + "".join("<tr>" + "".join(f"<td>{escape(v)}</td>" for _, v in row) + "</tr>" for row in rows) + "</table>"

    def prose() -> str:
        out = []
        for _ in range(r.randint(2, 6)):
            (k, v), (k2, v2) = slot(0.6), slot(0.4)
            out.append(r.choice([
                f"The {k.lower()} is {escape(v)}.", f"{r.choice(SAY)}", f"We have {escape(v)} and {escape(v2)} on file.",
                f"{escape(v)} was added to the list.", f"Please check {k2.lower()} {escape(v2)} before {escape(v)}.",
                f"{escape(r.choice(people).name)} asked about {r.choice(w.drugs)}.",
                f"{escape(w.provider())} spoke with {escape(r.choice(people).first_name)}.", f"{r.choice(SAY)}"]))
        cut = r.choice([" ", " ", "<br>", "</p><p>"])
        return f"<p style='{look()}'>{cut.join(out)}</p>"

    def headline() -> str:
        text = r.choice([*WORDS, *w.visits, "Overview", "Details", "Queue", "Tasks", "History", "Messages"])
        upper = "text-transform:uppercase;" if r.random() < 0.3 else ""
        return f"<h3 style='{upper}{look()}'>{text}</h3>"

    def buttons() -> str:
        names = ["Next", "Open", "Edit", "Call", "Print", "Share", "Mark done", "Assign", "Back", "Close", "Confirm", "Hold"]
        return "".join(f"<button class='{'main' if r.random() < 0.4 else ''}'>{b}</button>" for b in w.pick(names, r.randint(1, 3)))

    def block() -> str:
        kinds = [lines, pairs, joined, prose, pairs, joined, lines] + ([table, table] if len(columns) < 3 else [])
        inner = "".join(r.choice(kinds)() for _ in range(r.randint(1, 2)))
        inner = (headline() if r.random() < 0.5 else "") + inner + (buttons() if r.random() < 0.5 else "")
        ground = r.choice([t[1], t[1], t[0], t[4]])
        edge = r.choice([f"border:1px solid {t[4]}", "border:0", f"border-bottom:2px solid {t[5]}", f"border:2px dashed {t[4]}"])
        return f"<section style='background:{ground};{edge};border-radius:{r.choice([0, 4, 10, 18])}px;padding:{r.randint(4, 20)}px;margin-bottom:{r.randint(2, 20)}px'>{inner}</section>"

    body = "".join("<div>" + "".join(block() for _ in range(r.randint(2, 5))) + "</div>" for _ in columns)
    bar = f"<header>{'  '.join(escape(plain()[1]) for _ in range(r.randint(2, 5)))}</header>" if r.random() < 0.6 else ""
    return f"""<!doctype html><meta charset="utf-8"><style>*{{box-sizing:border-box;min-width:0;overflow-wrap:anywhere}}
body{{margin:0;width:1280px;height:800px;overflow:hidden;background:{t[0]};color:{t[2]};font:{r.randint(12, 18)}px/{r.choice([1.2, 1.35, 1.5, 1.7])} "{r.choice(fonts)}",sans-serif}}
header{{background:{t[5]};color:#fff;padding:12px;word-spacing:6px}}main{{display:grid;grid-template-columns:{' '.join(f'{c}fr' for c in columns)};gap:{r.randint(6, 26)}px;padding:{r.randint(6, 30)}px}}
h3{{margin:2px 0 8px}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:{r.randint(2, 9)}px 6px;border-bottom:1px solid {t[4]}}}th{{color:{t[3]}}}
button{{font:inherit;color:{t[2]};background:{t[1]};border:1px solid {t[4]};border-radius:5px;padding:5px 12px;margin:5px 6px 0 0}}button.main{{background:{t[5]};color:#fff}}
</style>{bar}<main>{body}</main>"""
