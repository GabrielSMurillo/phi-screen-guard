"""Screens full of sentences built from random parts.

The words around a name say little: "called" can come before a patient or a clinician. What tells them apart is the title:
every clinician has one ("Dr.", "MD", "NP"), a patient or a relative has none. So each frame here takes both.
"""

from markupsafe import Markup, escape

from .people import World

BEFORE = ["Called", "Asked", "Waiting for", "Message from", "Letter to", "Update on", "Talked to", "Met", "Notes by", "Help", "Remind",
          "Sent the form to", "Copy for", "Discussed with", "Room ready for", "Thanks to", "Heard from", "Visit of", "Left a note for",
          "Agreed with", "According to", "On behalf of", "Together with", "Next is", "Contacted", "Reviewed with", "Regarding"]
AFTER = ["is waiting", "called back", "agreed", "left early", "asked for a copy", "has a question", "was informed", "did not answer",
         "signed the form", "will come later", "needs a chair", "arrived", "confirmed", "is on the way", "wants to change the time",
         "came with a friend", "was seen first", "reported no pain", "prefers mornings", "said yes"]
TAILS = ["today", "this week", "in the morning", "after lunch", "again", "by phone", "at the desk", "before noon", "twice", "", "", ""]
THINGS = ["the consent form", "a new badge", "the parking permit", "the lab order", "the discharge papers", "an interpreter",
          "the insurance card", "the blood sample", "a second opinion", "the printer", "the elevator", "a clean room"]
PLAIN = ["The printer on the second floor is broken.", "Lunch is at noon.", "Nothing new since the last check.",
         "The generic version is fine.", "Keep the door closed.", "Bring water and a snack.", "Results take two days."]


def html(seed: int, themes, fonts) -> str:
    w = World(seed)
    r = w.rng
    t = w.pick(themes)
    people = w.people(r.randint(2, 7))

    def someone() -> tuple[Markup, bool]:
        """A patient, or a clinician. Half and half, in the same frames."""
        p = r.choice(people)
        if r.random() < 0.5:
            return r.choice([p.name, p.name, p.name, p.first_name, p.last_name]), True
        return escape(w.provider()), False

    def fact() -> Markup:
        p = r.choice(people)
        return r.choice([lambda: p.day(500, 60), lambda: p.dob, lambda: p.phone, lambda: p.email, lambda: p.mrn, lambda: p.address,
                         lambda: p.member_id, lambda: escape(r.choice(w.drugs)), lambda: escape(r.choice(w.drugs)),
                         lambda: escape(r.choice(w.conditions)), lambda: escape(r.choice(w.clinics)), lambda: escape(w.time())])()

    def sentence() -> str:
        a, b = someone()[0], someone()[0]
        tail = r.choice(TAILS)
        tail = f" {tail}" if tail else ""
        return r.choice([
            lambda: f"{r.choice(BEFORE)} {a}{tail}.",
            lambda: f"{r.choice(BEFORE)} {a}{tail}.",
            lambda: f"{a} {r.choice(AFTER)}{tail}.",
            lambda: f"{a} {r.choice(AFTER)}{tail}.",
            lambda: f"{r.choice(BEFORE)} {a} about {r.choice([fact(), r.choice(THINGS)])}{tail}.",
            lambda: f"{r.choice(BEFORE)} {a} and {b}{tail}.",
            lambda: f"{a} {r.choice(AFTER)}, {b} {r.choice(AFTER)}{tail}.",
            lambda: f"{a} {r.choice(['gave', 'brought', 'returned', 'needs', 'lost'])} {r.choice(THINGS)}{tail}.",
            lambda: f"{r.choice(['Use', 'Write down', 'Check', 'See', 'Keep'])} {fact()} {r.choice(['for', 'with', 'from'])} {a}.",
            lambda: f"{a}: {fact()}",
            lambda: f"{r.choice(THINGS).capitalize()} {r.choice(['is for', 'came from', 'goes to', 'belongs to'])} {a}{tail}.",
            lambda: r.choice(PLAIN),
        ])()

    def block() -> str:
        items = [sentence() for _ in range(r.randint(2, 9))]
        css = (f"font-size:{r.choice([0.85, 1, 1, 1, 1.2, 1.5])}em;color:{r.choice([t[2], t[2], t[3]])};"
               f"text-align:{r.choice(['left', 'left', 'left', 'center', 'right'])};margin:0 0 {r.randint(4, 18)}px")
        kind = r.choice(["p", "p", "list", "rows", "cards"])
        if kind == "p":
            return f"<p style='{css}'>{' '.join(items)}</p>"
        if kind == "list":
            return f"<ul style='{css}'>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"
        if kind == "rows":
            return f"<div style='{css}'>" + "".join(f"<div style='border-bottom:1px solid {t[4]};padding:{r.randint(1, 8)}px'>{i}</div>" for i in items) + "</div>"
        return f"<div style='{css}'>" + "".join(
            f"<div style='background:{r.choice([t[1], t[4]])};border-radius:10px;padding:8px 12px;margin:6px 0'>{i}</div>" for i in items) + "</div>"

    columns = r.randint(1, 3)
    body = "".join("<div>" + "".join(block() for _ in range(r.randint(3, 6))) + "</div>" for _ in range(columns))
    buttons = "".join(f"<button>{b}</button>" for b in w.pick(["Reply", "Next", "Save", "Open", "Print", "Done", "Assign"], r.randint(1, 4)))
    return f"""<!doctype html><meta charset="utf-8"><style>*{{box-sizing:border-box;min-width:0}}
body{{margin:0;width:1280px;height:800px;overflow:hidden;background:{t[0]};color:{t[2]};font:{r.randint(12, 19)}px/{r.choice([1.2, 1.35, 1.5, 1.8])} "{r.choice(fonts)}",sans-serif;padding:{r.randint(6, 40)}px}}
main{{display:grid;grid-template-columns:repeat({columns},1fr);gap:{r.randint(10, 40)}px}}
button{{font:inherit;color:{t[2]};background:{t[1]};border:1px solid {t[4]};border-radius:5px;padding:5px 12px;margin:0 6px 10px 0}}
</style>{buttons}<main>{body}</main>"""
