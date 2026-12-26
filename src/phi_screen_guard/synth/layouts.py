"""Clinic screens as HTML. Eight families, plus random "mixed" and "sentences" screens, are for training. The others are only for tests."""

from jinja2 import Environment

from . import mixed, sentences
from .people import World

SEEN = ["chart", "schedule", "registration", "inbox", "labs", "billing", "note", "roster"]
UNSEEN = ["telehealth", "pharmacy"]  # Not in training, but their results led to the mixed screens.
FINAL = ["ward", "timeline", "fax"]  # Written before the second model was trained and measured once, at the end.
RESERVED = ["caller", "vaccines", "consent", "results"]  # Written before the third model and measured once.
RESERVED_2 = ["handover", "thread", "audit", "transport"]  # Written before the fourth model and measured once.

THEMES = [  # background, panel, text, muted, line, accent
    ("#f4f6f8", "#ffffff", "#1c2733", "#66788a", "#d8e0e7", "#1769aa"),
    ("#ffffff", "#f7f7f5", "#222222", "#777777", "#dddddd", "#0b7a5b"),
    ("#e9edf2", "#fdfdfd", "#111827", "#6b7280", "#c5ccd6", "#7c3aed"),
    ("#14181f", "#1e242e", "#e6eaf0", "#93a0b0", "#343d4a", "#4da3ff"),
    ("#0f1715", "#18231f", "#dcebe4", "#87a096", "#2b3b35", "#35c08e"),
    ("#fbf6ee", "#fffdf9", "#3a2f25", "#8b7a68", "#e6dac8", "#b4552d"),
    ("#d4d0c8", "#ece9d8", "#000000", "#444444", "#a0a0a0", "#0a246a"),
]
FONTS = ["Arial", "Helvetica Neue", "Verdana", "Georgia", "Tahoma", "Trebuchet MS", "Times New Roman", "Courier New",
         "Avenir Next", "Gill Sans"]

M = """
{% macro kv(k, v) %}<div class="kv {{ kvstyle }}"><label>{{ k }}</label><span>{{ v }}</span></div>{% endmacro %}
{% macro field(k, v, w=1) %}<div class="field" style="grid-column:span {{ w }}"><label>{{ k }}</label>
<div class="input">{{ v }}</div></div>{% endmacro %}
{% macro btn(t, main=False) %}<button class="{{ 'main' if main }}">{{ t }}</button>{% endmacro %}
{% macro facts(p) %}{% for k, v in w.pick([("DOB", p.dob), ("MRN", p.mrn), ("Phone", p.phone), ("Email", p.email),
 ("Address", p.address), ("SSN", p.ssn), ("Member ID", p.member_id), ("Sex", w.pick(["F","M"])), ("Age", p.age),
 ("Language", w.pick(["English","Spanish"])), ("PCP", w.provider()), ("Last visit", p.day())], w.num(5, 9)) %}
{{ kv(k, v) }}{% endfor %}{% endmacro %}
"""

BODIES = {
    "chart": """
<div class="panel row wrap"><h2>{{ p.name }}</h2>{{ facts(p) }}</div>
<div class="cols"><div class="panel"><h3>Problems</h3>{% for c in w.pick(w.conditions, 5) %}<div class="li">{{ c }}
<small>since {{ p.day(3000) }}</small></div>{% endfor %}</div>
<div class="panel"><h3>Medications</h3>{% for d in w.pick(w.drugs, 5) %}<div class="li">{{ d }}<small>{{ w.provider() }}</small></div>{% endfor %}
{{ btn("Refill") }}{{ btn("New order", True) }}</div>
<div class="panel"><h3>Emergency contact</h3>{{ kv("Name", q.name) }}{{ kv("Phone", q.phone) }}{{ kv("Relation", w.pick(["Spouse","Parent","Sibling"])) }}
<h3>Vitals</h3>{{ kv("BP", "%d/%d"|format(w.num(100,160), w.num(60,95))) }}{{ kv("HR", w.num(55,110)) }}{{ kv("Taken", p.day(20)) }}</div></div>""",
    "schedule": """
<div class="row"><h2>{{ w.pick(["Schedule","Appointments","Day view"]) }}</h2><b>{{ p.day(5, 30) }}</b>{{ btn("Today") }}{{ btn("Book visit", True) }}</div>
<div class="panel"><table><tr>{% for c in cols %}<th>{{ c }}</th>{% endfor %}</tr>
{% for x in w.people(w.num(7, 14)) %}<tr>{% for c in cols %}<td>{{ {"Time": w.time(), "Patient": x.name, "DOB": x.dob, "Phone": x.phone,
"Visit": w.pick(w.visits), "Provider": w.provider(), "Status": w.pick(["Arrived","Booked","Late"]), "MRN": x.mrn}[c] }}</td>{% endfor %}</tr>{% endfor %}</table></div>""",
    "registration": """
<h2>{{ w.pick(["Patient registration","Edit demographics","Intake form"]) }}</h2><div class="panel grid{{ w.num(2,4) }}">
{{ field("First name", p.first_name) }}{{ field("Last name", p.last_name) }}{{ field("Date of birth", p.dob) }}{{ field("Sex", w.pick(["Female","Male"])) }}
{% for k, v in w.pick([("SSN", p.ssn), ("Mobile", p.phone), ("Email", p.email), ("Street", p.street), ("City", p.city), ("Insurance ID", p.member_id),
("Preferred language", w.pick(["English","Spanish"])), ("Guarantor", q.name), ("Guarantor phone", q.phone), ("Referring provider", w.provider()),
("Pharmacy", w.pick(["Main St Pharmacy","CarePlus Pharmacy"])), ("Clinic phone", w.clinic_phone())], 10) %}{{ field(k, v) }}{% endfor %}</div>
<div class="row">{{ btn("Cancel") }}{{ btn("Save", True) }}<small>Form rev. 0{{ w.num(1,9) }}/2024</small></div>""",
    "inbox": """
<div class="cols" style="grid-template-columns:1fr 2fr"><div class="panel">{% for x in w.people(w.num(5, 8)) %}<div class="li"><b>{{ x.name }}</b>
<small>{{ x.day(10) }}</small><div>{{ w.pick(["Refill request","Question about results","Reschedule","Referral letter"]) }}</div></div>{% endfor %}</div>
<div class="panel"><h3>{{ w.pick(["Refill request","Question about results"]) }}</h3>{{ kv("From", p.name) }}{{ kv("To", w.provider()) }}{{ kv("Reply to", p.email) }}
<p>Hello, this is {{ p.first_name }}. I ran out of {{ w.pick(w.drugs) }} on {{ p.day(9) }}. Please call me at {{ p.phone }}
or write to {{ p.email }}. My record number is {{ p.mrn }}. I moved, my new address is {{ p.address }}.</p>
<p>Thank you,<br>{{ p.name }}</p><p class="mut">{{ w.pick(w.clinics) }} · Front desk {{ w.clinic_phone() }}</p>{{ btn("Reply", True) }}{{ btn("Forward") }}{{ btn("Archive") }}</div></div>""",
    "labs": """
<div class="panel"><div class="row wrap"><h2>{{ p.name }}</h2>{{ kv("DOB", p.dob) }}{{ kv("MRN", p.mrn) }}{{ kv("Collected", p.day(30)) }}{{ kv("Ordered by", w.provider()) }}</div></div>
<div class="panel"><table><tr><th>Test</th><th>Result</th><th>Unit</th><th>Range</th><th>Flag</th><th>Reported</th></tr>
{% for _ in range(w.num(6, 13)) %}{% set l = w.lab() %}<tr><td>{{ l.name }}</td><td>{{ l.value }}</td><td>{{ l.unit }}</td><td>{{ l.range }}</td><td>{{ l.flag }}</td>
<td>{{ p.day(30) }}</td></tr>{% endfor %}</table></div><div class="row">{{ btn("Sign results", True) }}{{ btn("Print") }}<small>LIS build 4.{{ w.num(1,20) }}.{{ w.num(100,999) }}</small></div>""",
    "billing": """
<div class="row"><h2>{{ w.pick(["Claims","Billing queue"]) }}</h2>{{ btn("Submit batch", True) }}{{ btn("Export") }}</div>
<div class="panel"><table><tr><th>Patient</th><th>Member ID</th><th>Service date</th><th>CPT</th><th>Payer</th><th>Amount</th><th>Status</th></tr>
{% for x in w.people(w.num(6, 11)) %}<tr><td>{{ x.name }}</td><td>{{ x.member_id }}</td><td>{{ x.day(60) }}</td><td>{{ w.pick(["99213","99214","93000","80053","36415"]) }}</td>
<td>{{ w.pick(["Medicare","Blue Plan","Acme Health"]) }}</td><td>${{ w.num(40, 900) }}.{{ w.num(10,99) }}</td><td>{{ w.pick(["Paid","Denied","Pending"]) }}</td></tr>{% endfor %}</table></div>
<div class="panel"><h3>Guarantor</h3><div class="row wrap">{{ kv("Name", p.name) }}{{ kv("Address", p.address) }}{{ kv("Phone", p.phone) }}{{ kv("SSN", p.ssn) }}</div></div>""",
    "note": """
<div class="panel"><h2>{{ w.pick(["Progress note","Discharge summary","Referral letter"]) }}</h2><p class="mut">Author: {{ w.provider() }} · {{ w.pick(w.clinics) }}</p>
<p>{{ p.name }} is a {{ p.age }}-year-old patient (DOB {{ p.dob }}, MRN {{ p.mrn }}) with {{ w.pick(w.conditions)|lower }} and {{ w.pick(w.conditions)|lower }},
seen on {{ p.day(40) }}. {{ p.first_name }} lives at {{ p.address }} with {{ w.pick(["a daughter","a son","a spouse"]) }}, {{ q.name }}, who can be reached at {{ q.phone }}.</p>
<p>The patient takes {{ w.pick(w.drugs) }} and {{ w.pick(w.drugs) }}. Blood pressure was {{ w.num(105,160) }}/{{ w.num(60,95) }}. {{ w.provider() }} reviewed the plan.
The last admission was on {{ p.day(900) }}. Next visit is set for {{ p.day(0, 90) }}.</p>
<p>Plan: continue {{ w.pick(w.drugs) }}, repeat {{ w.lab().name }} in {{ w.num(2,12) }} weeks. Results go to {{ p.email }}.
Discussed Bell palsy warning signs and the Epley maneuver. {{ p.last_name }} agreed with the plan.</p></div>
<div class="row">{{ btn("Sign note", True) }}{{ btn("Save draft") }}</div>""",
    "roster": """
<div class="row"><h2>{{ w.pick(["My patients","Care team list","Search results"]) }}</h2><div class="input" style="width:240px">{{ p.last_name }}</div>{{ btn("Search", True) }}</div>
<div class="grid{{ w.num(2, 4) }}">{% for x in w.people(w.num(6, 10)) %}<div class="panel"><h3>{{ x.name }}</h3>
{% for k, v in w.pick([("DOB", x.dob), ("MRN", x.mrn), ("Phone", x.phone), ("Seen", x.day()), ("PCP", w.provider()), ("City", x.city)], 3) %}{{ kv(k, v) }}{% endfor %}
<small>{{ w.pick(w.conditions) }}</small> {{ btn("Open") }}</div>{% endfor %}</div>""",
    "telehealth": """
<div style="display:flex;gap:14px;height:640px"><div style="flex:2;border-radius:16px;background:#2b3440;color:#fff;padding:18px;position:relative">
<div style="position:absolute;left:18px;bottom:70px;background:#0008;padding:6px 12px;border-radius:8px">{{ p.name }}</div>
<div style="position:absolute;right:18px;top:18px;background:#0008;padding:6px 12px;border-radius:8px">{{ w.provider() }}</div>
<div style="position:absolute;left:18px;bottom:18px">{{ btn("Mute") }}{{ btn("Camera") }}{{ btn("End call", True) }}</div></div>
<div class="panel" style="flex:1"><h3>Chat</h3>{% for i in range(w.num(3, 5)) %}<p style="background:{{ 'var(--line)' if i % 2 else 'transparent' }};padding:8px;border-radius:12px">
{{ w.pick([w.provider() ~ ": can you confirm your date of birth?", "Thank you, one moment.", "Is the audio good now?"]) }}</p>
<p style="text-align:right">{% if i == 0 %}It is {{ p.dob }}{% elif i == 1 %}My cell is {{ p.phone }}{% elif i == 2 %}Send it to {{ p.email }}{% else %}I live at {{ p.address }}{% endif %}</p>{% endfor %}
{{ btn("Send", True) }}</div></div><div class="row"><span>Visit for {{ p.first_name }} · ID {{ p.mrn }}</span><small>Support {{ w.clinic_phone() }}</small></div>""",
    "pharmacy": """
<div class="cols">{% for s in ["To fill", "Checking", "Ready"] %}<div><h3 style="text-transform:uppercase;letter-spacing:2px">{{ s }}</h3>
{% for x in w.people(w.num(2, 4)) %}<div class="panel" style="border-left:6px solid var(--accent)"><div>{{ w.pick(w.drugs) }}</div>
<div style="font-size:1.15em;font-weight:700">{{ x.name }}</div><div class="mut">born {{ x.dob }} · tel {{ x.phone }}</div>
{% if w.chance(0.5) %}<div class="mut">Deliver to {{ x.address }}</div>{% endif %}<div class="mut">Prescriber {{ w.provider() }}</div>
<div class="mut">Rx {{ x.mrn }}</div>{{ btn("Next step", True) }}</div>{% endfor %}</div>{% endfor %}</div>""",
    "ward": """
{% set beds = w.people(w.num(3, 5)) %}<div class="row"><h2>Ward board</h2><span>{{ w.clinics[w.num(0, 6)] }}</span>{{ btn("Hand over", True) }}</div>
<div class="panel"><table style="text-align:center">{% for k in ["Bed", "Patient", "Record", "Born", "Admitted", "Attending", "Diet", "Next of kin", "Alerts"] %}
<tr><th>{{ k }}</th>{% for x in beds %}<td>{{ {"Bed": "%d%s"|format(w.num(1, 30), w.pick(["A", "B"])), "Patient": x.name, "Record": x.mrn, "Born": x.dob, "Admitted": x.day(20),
"Attending": w.provider(), "Diet": w.pick(["Regular", "Low salt", "Nothing by mouth"]), "Next of kin": x.phone, "Alerts": w.pick(["Fall risk", "None", "Isolation"])}[k] }}</td>{% endfor %}</tr>{% endfor %}</table></div>""",
    "timeline": """
<h2>{{ p.name }}</h2><p class="mut">{{ p.dob }} · {{ p.address }}</p><div style="border-left:3px solid var(--line);margin-left:120px">
{% for _ in range(w.num(5, 8)) %}<div style="position:relative;padding:8px 20px"><span style="position:absolute;left:-122px;width:112px;text-align:right">{{ p.day(700) }}</span>
<b>{{ w.pick(["Surgery consult", "Call from family", "Prescription sent", "Imaging", "Home visit"]) }}</b>
<div>{{ w.pick([w.provider() ~ " renewed " ~ w.pick(w.drugs), "Finding: " ~ w.pick(w.conditions), "No change in treatment"]) }}</div>
{% if w.chance(0.5) %}<div class="mut">Spoke with {{ q.name }} at {{ q.phone }}</div>{% endif %}</div>{% endfor %}</div>{{ btn("Add event", True) }}{{ btn("Filter") }}""",
    "fax": """
<div style="background:#fff;color:#111;width:820px;margin:0 auto;padding:30px 44px;font-family:'Courier New',monospace;height:760px"><div style="border-bottom:3px double #111;text-align:center">
<h2>REFERRAL FORM</h2>{{ w.pick(w.clinics) }} - Tel. {{ w.clinic_phone() }}</div>{% for k, v in [("PATIENT", p.name), ("BIRTH", p.dob), ("INSURANCE", p.member_id),
("HOME", p.address), ("PHONE", p.phone), ("REASON", w.pick(w.conditions)), ("CURRENT MEDICATION", w.pick(w.drugs)), ("REFERRED BY", w.provider()), ("DATE", p.day(30))] %}
<div style="display:flex;margin-top:14px"><span style="width:220px">{{ k }}</span><span style="flex:1;border-bottom:1px solid #111">{{ v }}</span></div>{% endfor %}
<p>Please see {{ p.name }} soon. {{ w.pick(["He or she", "The patient"]) }} was last here on {{ p.day(90) }}.</p><p>[x] Routine &nbsp; [ ] Urgent</p></div>""",
    "caller": """
<div style="filter:opacity(.45)"><h2>{{ w.pick(["Phone queue", "Switchboard"]) }}</h2><table><tr><th>Waiting</th><th>Line</th><th>Reason</th></tr>{% for _ in range(w.num(4, 7)) %}
<tr><td>{{ w.num(1, 14) }} min</td><td>Line {{ w.num(1, 9) }}</td><td>{{ w.pick(["Prescription question", "New appointment", "Test results", "Billing question"]) }}</td></tr>{% endfor %}</table></div>
<div class="panel" style="position:absolute;right:40px;bottom:40px;width:520px;box-shadow:0 10px 40px #0006"><div style="display:flex;justify-content:space-between"><b>Incoming call</b><span>{{ p.phone }}</span></div>
<div style="font-size:1.7em;margin:8px 0">{{ p.name }}</div><div>{{ p.dob }} &nbsp; {{ p.mrn }}</div><div class="mut">{{ p.city }}</div>
<ul>{% for _ in range(w.num(2, 4)) %}<li>{{ p.day(500) }}: {{ w.pick([w.provider() ~ " changed " ~ w.pick(w.drugs), "missed visit", "asked for " ~ w.pick(w.drugs), "call about " ~ w.pick(w.conditions)]) }}</li>{% endfor %}</ul>
<div class="mut">Usually seen by {{ w.provider() }}. May speak with {{ q.name }}.</div>{{ btn("Answer", True) }}{{ btn("Voicemail") }}{{ btn("Transfer") }}</div>""",
    "vaccines": """
<div style="display:flex;align-items:flex-end;justify-content:space-between"><div><small style="margin:0">Immunization record of</small><h2>{{ p.name }}</h2></div><div style="text-align:right">{{ p.dob }}<br>{{ p.member_id }}</div></div>
<div class="grid4">{% for v in w.pick(["Influenza", "Tetanus", "Hepatitis B", "Measles", "Pneumococcal", "Shingles", "COVID-19", "Polio"], w.num(5, 8)) %}
<div class="panel" style="text-align:center;border-top:5px solid var(--accent)"><b>{{ v }}</b><div>Dose {{ w.num(1, 3) }} of 3</div><div>{{ p.day(2500) }}</div><div class="mut">Lot {{ w.pick(["K", "R", "T"]) }}{{ w.num(1000, 9999) }}</div>
<div class="mut">{{ w.provider() }}</div></div>{% endfor %}</div>
<p>Reminders go to {{ w.pick([p.email, p.phone, p.address]) }}. {{ w.pick(w.clinics) }}, {{ w.clinic_phone() }}.</p>{{ btn("Record dose", True) }}{{ btn("Print card") }}""",
    "consent": """
<div style="display:flex;gap:30px"><ol style="width:220px;line-height:2.4">{% for x in ["Identity", "Procedure", "Risks", "Signature"] %}<li>{{ x }}</li>{% endfor %}</ol>
<div class="panel" style="flex:1;padding:28px"><h2>Consent for {{ w.pick(["colonoscopy", "knee surgery", "sedation", "a blood transfusion"]) }}</h2>
<p>I, {{ p.name }}, born on {{ p.dob }}, agree to the procedure that {{ w.provider() }} explained to me on {{ p.day(30) }}.</p>
<p>I told the team that I take {{ w.pick(w.drugs) }} and {{ w.pick(w.drugs) }}, and that I have {{ w.pick(w.conditions) }}.</p>
<p>In an emergency, call {{ q.name }} at {{ q.phone }}. My home is {{ p.address }}.</p><p>Questions: {{ w.pick(w.clinics) }}, {{ w.clinic_phone() }}.</p>
<div style="display:flex;gap:40px;margin-top:40px">{% for a, b in [(p.name, "Patient"), (w.provider(), "Clinician"), (p.day(3), "Date")] %}<div style="flex:1;border-top:1px solid">{{ a }}<div class="mut">{{ b }}</div></div>{% endfor %}</div>
{{ btn("Sign", True) }}{{ btn("Decline") }}</div></div>""",
    "results": """
<div class="input" style="font-size:1.2em">{{ w.pick([p.last_name, p.first_name]) }}</div><p class="mut">{{ w.num(12, 90) }} results in {{ w.pick(w.clinics) }}</p>
{% for x in w.people(w.num(4, 6)) %}<div style="padding:9px 0;border-bottom:1px dashed var(--line)"><div style="font-size:1.15em;color:var(--accent)">{{ x.name }}</div>
<div>{{ w.pick([w.pick(w.conditions) ~ ", treated with " ~ w.pick(w.drugs), w.provider() ~ " wrote a note about " ~ w.pick(w.conditions), "Order for " ~ w.pick(w.drugs) ~ " is ready"]) }}</div>
<div class="mut">{{ x.mrn }} / {{ x.dob }} / {{ w.pick([x.phone, x.email, x.city]) }} / {{ w.pick(w.visits) }}</div></div>{% endfor %}{{ btn("More results") }}{{ btn("New search", True) }}""",
    "handover": """
<h2>{{ w.pick(["Night shift notes", "Shift handover"]) }}</h2>{% for x in w.people(w.num(4, 6)) %}<div style="display:flex;gap:16px;padding:8px 0;border-bottom:2px solid var(--line)">
<b style="width:70px">Bed {{ w.num(1, 40) }}</b><div style="flex:1">{{ w.pick([
 x.name ~ " slept well and took " ~ w.pick(w.drugs) ~ " at " ~ w.time() ~ ".",
 "Family of " ~ x.name ~ " visited. " ~ w.provider() ~ " will talk to them again.",
 "Pain is better today, but " ~ x.first_name ~ " still refuses " ~ w.pick(w.drugs) ~ ".",
 w.provider() ~ " wants an ECG for " ~ x.name ~ " before " ~ x.day(0, 5) ~ "."]|map("safe")|list) }}
<div class="mut">{{ w.pick(w.conditions) }}, here since {{ x.day(20) }}</div></div></div>{% endfor %}{{ btn("Finish shift", True) }}{{ btn("Add note") }}""",
    "thread": """
<div style="max-width:760px;margin:auto"><h3>{{ w.pick(["Care team", "Clinic chat"]) }}</h3>{% for i in range(w.num(5, 7)) %}
<div style="margin:8px 0 8px {{ 180 if i % 2 else 0 }}px;padding:10px 14px;border-radius:16px;background:{{ 'var(--accent)' if i % 2 else 'var(--line)' }};{{ 'color:#fff' if i % 2 }}">
<b>{{ w.provider() }}</b> <small style="color:inherit">{{ w.time() }}</small><div>{{ w.pick([
 "Did anyone reach " ~ p.name ~ " yet? The number is " ~ p.phone ~ ".", "I moved " ~ q.name ~ " to room " ~ w.num(2, 30) ~ ".",
 "Labs for " ~ p.last_name ~ " are back, potassium is " ~ w.num(3, 5) ~ ".2.", "We are out of " ~ w.pick(w.drugs) ~ " again.",
 w.provider() ~ " covers the clinic tomorrow.", "Chart " ~ p.mrn ~ " needs a signature."]|map("safe")|list) }}</div></div>{% endfor %}
<div class="input">Write a message</div>{{ btn("Send", True) }}</div>""",
    "audit": """
<h3>Access log</h3><div style="font-family:'Courier New',monospace;font-size:.95em;background:#10151c;color:#c9d6e2;padding:14px;line-height:1.7">{% for _ in range(w.num(12, 18)) %}
<div>{{ w.time() }}:{{ w.num(10, 59) }} {{ w.pick(["INFO", "INFO", "WARN"]) }} {{ w.pick([
 w.provider() ~ " opened the chart of " ~ p.name, "export of record " ~ q.mrn ~ " finished", w.provider() ~ " edited order " ~ w.pick(w.drugs),
 "login ok for " ~ w.provider(), "label printed: " ~ q.name ~ ", " ~ q.dob, "backup done in " ~ w.num(3, 90) ~ " s", "mail queued to " ~ p.email]|map("safe")|list) }}</div>{% endfor %}</div>
{{ btn("Export log") }}{{ btn("Refresh", True) }}""",
    "transport": """
<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px">{% for x in w.people(4) %}<div class="panel" style="border-radius:18px"><div style="display:flex;justify-content:space-between">
<b>Ride {{ w.num(100, 999) }}</b><span>{{ w.time() }}</span></div><p>Pick up {{ x.name }} from {{ x.address }} and drive to {{ w.pick(w.clinics) }}.</p>
<div>{{ w.pick(["Wheelchair", "Walks alone", "Needs oxygen"]) }} · {{ w.pick(w.visits) }} with {{ w.provider() }}</div><div class="mut">If nobody opens, ring {{ x.phone }}</div>
{{ btn("Start ride", True) }}{{ btn("Cancel") }}</div>{% endfor %}</div>""",
}

PAGE = """<!doctype html><meta charset="utf-8"><style>
:root{--line:{{ t[4] }};--accent:{{ t[5] }}} *{box-sizing:border-box}
body{margin:0;width:1280px;height:800px;overflow:hidden;background:{{ t[0] }};color:{{ t[2] }};font:{{ size }}px/{{ lh }} "{{ font }}",sans-serif}
#z{display:flex;{{ "flex-direction:column;" if nav == "top" }}height:100%} main{flex:1;padding:{{ gap }}px;min-width:0}
nav{background:{{ t[5] if solid else t[1] }};color:{{ "#fff" if solid else t[2] }};padding:12px;display:flex;gap:14px;
{{ "flex-direction:column;width:170px;" if nav == "side" }}}
.panel{background:{{ t[1] }};border:1px solid {{ t[4] }};border-radius:{{ radius }}px;padding:{{ gap }}px;margin:0 0 {{ gap }}px}
.row{display:flex;gap:{{ gap }}px;align-items:center;margin-bottom:8px}.wrap{flex-wrap:wrap}
.cols{display:grid;grid-template-columns:repeat(3,1fr);gap:{{ gap }}px}{% for n in (2, 3, 4) %}.grid{{ n }}{display:grid;grid-template-columns:repeat({{ n }},1fr);gap:{{ gap }}px}{% endfor %}
.kv{margin:3px 0}.kv label,.field label,small,.mut,th{color:{{ t[3] }}}.kv label{margin-right:6px}.kv.stack label{display:block;font-size:.8em}
.input{border:1px solid {{ t[4] }};border-radius:{{ radius // 2 }}px;padding:6px 8px;background:{{ t[0] }}}.li{padding:7px 0;border-bottom:1px solid {{ t[4] }}}
small{margin-left:8px}h2,h3{margin:4px 0 8px}h2{font-size:1.4em}h3{font-size:1.1em}table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:{{ pad }}px 8px;border-bottom:1px solid {{ t[4] }}}{% if stripes %}tr:nth-child(even){background:{{ t[0] }}}{% endif %}
button{font:inherit;color:{{ t[2] }};background:{{ t[1] }};border:1px solid {{ t[4] }};border-radius:{{ radius // 2 }}px;padding:5px 12px;margin:4px 6px 0 0}
button.main{background:{{ t[5] }};color:#fff}
</style><div id="z"><nav><b>{{ brand }}</b>{% for x in items %}<span>{{ x }}</span>{% endfor %}<span>{{ user }}</span></nav><main>%BODY%</main></div>"""

_env = Environment(autoescape=True)
_templates = {k: _env.from_string(M + PAGE.replace("%BODY%", body)) for k, body in BODIES.items()}


def html(family: str, seed: int) -> str:
    if family == "mixed":
        return mixed.html(seed, THEMES, FONTS)
    if family == "sentences":
        return sentences.html(seed, THEMES, FONTS)
    w = World(seed)
    extra = w.pick(["DOB", "Phone", "Visit", "Provider", "Status", "MRN"], w.num(3, 5))
    return _templates[family].render(
        w=w, p=w.person(), q=w.person(), cols=["Time", "Patient", *extra], t=w.pick(THEMES), font=w.pick(FONTS),
        size=w.num(12, 17), lh=w.pick([1.25, 1.4, 1.6]), gap=w.num(8, 18), radius=w.pick([0, 4, 8, 14]), pad=w.num(3, 9),
        nav=w.pick(["top", "side"]), solid=w.chance(0.5), stripes=w.chance(0.4), kvstyle=w.pick(["", "stack"]),
        brand=w.pick(w.clinics), user=w.provider(),
        items=w.pick(["Home", "Patients", "Schedule", "Messages", "Reports", "Orders", "Billing", "Settings"], w.num(3, 6)),
    )
