"""Generate the four synthetic CRM datasets for Veltrona Digital (a fictional company).

No real customer, employee or ticket data is used. The seed is fixed, so every run
gives identical files. Resolution time depends on how loaded the assigned agent is
that month, so overload -> slower tickets -> SLA breaches is a mechanism in the data.
"""
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261130
START, END = pd.Timestamp("2025-06-01"), pd.Timestamp("2026-11-30 23:59")
OUT = Path(__file__).resolve().parents[1] / "data"
rng = np.random.default_rng(SEED)

SLA = pd.DataFrame({
    "priority": ["Critical", "High", "Medium", "Low"],
    "priority_rank": [1, 2, 3, 4],
    "target_resolution_hours": [4, 8, 24, 72],
    "compliance_goal": [0.95, 0.90, 0.90, 0.85],
})
INDUSTRIES = {"Healthcare": .22, "Education": .18, "Financial Services": .16, "Insurance": .12,
              "Real Estate": .11, "Legal": .09, "Agriculture": .07, "Public Sector": .05}
# department: (agents, tickets per month at start, planned tickets per agent per month)
DEPTS = {"Application Support": (9, 100, 15), "CRM & Integrations": (6, 72, 15),
         "Cloud & Infrastructure": (6, 58, 13), "Training & LMS": (5, 50, 16),
         "Security & Compliance": (4, 30, 11)}
CATS = {"Application Support": ["Bug", "Performance", "How-to"],
        "CRM & Integrations": ["Data sync", "API error", "Workflow setup"],
        "Cloud & Infrastructure": ["Outage", "Deployment", "Backup"],
        "Training & LMS": ["Course access", "Enrolment", "Certificate"],
        "Security & Compliance": ["Access request", "Vulnerability", "Audit evidence"]}
PRIO_MIX = {"Application Support": [.07, .23, .45, .25], "CRM & Integrations": [.08, .30, .42, .20],
            "Cloud & Infrastructure": [.16, .30, .37, .17], "Training & LMS": [.02, .13, .45, .40],
            "Security & Compliance": [.14, .30, .38, .18]}
FIRST = "Amara Ben Chloe Diego Elena Farid Grace Hugo Imani Jonas Keiko Liam Maya Nadia Omar Priya Quinn Rosa Sami Tara Umar Vera Will Xenia Yusuf Zoe Aiden Bianca Caleb Dana".split()
LAST = "Okafor Reyes Lindholm Patel Moreau Haddad Novak Kim Santos Weber Ito Doyle Rahman Costa Bauer Singh Marsh Vidal Nasser Holt Aziz Petrov Lane Ortiz Demir Quist Boyd Farrow Mensah Teo".split()


def customers(n=240):
    reg = pd.to_datetime("2022-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 1700, n)), unit="D")
    return pd.DataFrame({
        "customer_id": [f"C{i:04d}" for i in range(1, n + 1)],
        "industry": rng.choice(list(INDUSTRIES), n, p=list(INDUSTRIES.values())),
        "customer_tier": rng.choice(["Enterprise", "Mid-Market", "Small Business"], n, p=[.2, .35, .45]),
        "region": rng.choice(["Northeast", "South", "Midwest", "West"], n, p=[.45, .22, .15, .18]),
        "registration_date": reg.strftime("%Y-%m-%d")})


def employees():
    rows, i = [], 0
    for dept, (n, _, plan) in DEPTS.items():
        for k in range(n):
            senior = k < max(1, round(n * .3))
            rows.append((f"A{i+1:03d}", f"{FIRST[i]} {LAST[i]}", dept, "Senior" if senior else "Associate",
                         str((pd.Timestamp("2019-03-01") + pd.Timedelta(days=int(rng.integers(0, 2150)))).date()),
                         plan + (3 if senior else 0)))
            i += 1
    return pd.DataFrame(rows, columns=["agent_id", "agent_name", "department", "seniority",
                                       "hire_date", "assigned_workload"])


def tickets(cust, emp):
    weight = cust.customer_tier.map({"Enterprise": 4, "Mid-Market": 2, "Small Business": 1}).to_numpy() * rng.gamma(2, .5, len(cust))
    reg = pd.to_datetime(cust.registration_date).to_numpy()
    skill = dict(zip(emp.agent_id, rng.normal(0, .13, len(emp)) - np.where(emp.seniority == "Senior", .12, 0)))
    target = dict(zip(SLA.priority, SLA.target_resolution_hours))
    base = {"Critical": -.62, "High": -.55, "Medium": -.72, "Low": -.95}
    out = []
    for m, month in enumerate(pd.period_range(START, END, freq="M")):
        for dept, (_, vol, _) in DEPTS.items():
            lam = vol * 1.012 ** m
            if dept == "CRM & Integrations" and month >= pd.Period("2026-06"):
                lam *= 1.45                       # new CRM release lands, headcount unchanged
            n = rng.poisson(lam)
            team = emp[emp.department == dept]
            # work is routed by plan, but unevenly in practice
            share = team.assigned_workload.to_numpy() * rng.lognormal(0, .16, len(team))
            agent = rng.choice(team.agent_id, n, p=share / share.sum())
            load = pd.Series(agent).value_counts()
            plan = dict(zip(team.agent_id, team.assigned_workload))
            days = rng.integers(0, month.days_in_month, n)
            wk = np.array([(month.start_time + pd.Timedelta(days=int(d))).dayofweek for d in days])
            flip = (wk >= 5) & (rng.random(n) < .7)   # fewer weekend tickets
            days = np.where(flip, np.clip(days - 2, 0, None), days)
            for j in range(n):
                hour = float(np.clip(rng.normal(13, 3.4), 0, 23.9))
                created = month.start_time + pd.Timedelta(days=int(days[j]), minutes=int(hour * 60))
                ok = reg <= np.datetime64(created)
                p = weight * ok
                c = rng.choice(len(cust), p=p / p.sum())
                pr = rng.choice(SLA.priority, p=PRIO_MIX[dept])
                util = load[agent[j]] / plan[agent[j]]
                mu = base[pr] + skill[agent[j]] + 1.15 * max(0, util - .85) + (.22 if created.dayofweek >= 5 else 0)
                hrs = target[pr] * rng.lognormal(mu, .55)
                if rng.random() < .045:           # stuck: waiting on vendor or customer
                    hrs = hrs * rng.uniform(4, 9) + rng.uniform(100, 1900)
                out.append((created, cust.customer_id[c], agent[j], rng.choice(CATS[dept]),
                            rng.choice(["Email", "Portal", "Phone", "Chat"], p=[.38, .34, .16, .12]), pr, max(.2, hrs)))
    t = pd.DataFrame(out, columns="created_at customer_id agent_id category channel priority h".split())
    t = t.sort_values("created_at", kind="stable").reset_index(drop=True)
    t.insert(0, "ticket_id", [f"T{i:05d}" for i in range(1, len(t) + 1)])
    done = (t.created_at + pd.to_timedelta((t.h * 60).round(), unit="min"))
    closed = done <= END
    age = (END - t.created_at).dt.days
    t["status"] = np.where(closed, np.where((END - done).dt.days > 7, "Closed", "Resolved"),
                           np.where(age > 5, "Pending Customer", np.where(rng.random(len(t)) < .6, "In Progress", "Open")))
    t["resolved_at"] = done.where(closed)
    t["resolution_hours"] = ((t.resolved_at - t.created_at).dt.total_seconds() / 3600).round(2)
    ratio = t.h / t.priority.map(target)
    score = np.clip(np.round(4.6 - .75 * np.clip(ratio, 0, 3.5) + rng.normal(0, .75, len(t))), 1, 5)
    t["csat_score"] = pd.Series(score).where(closed & (rng.random(len(t)) < .42)).astype("Int64")
    for c in ("created_at", "resolved_at"):
        t[c] = t[c].dt.strftime("%Y-%m-%d %H:%M")
    return t[["ticket_id", "customer_id", "agent_id", "category", "channel", "priority", "status",
              "created_at", "resolved_at", "resolution_hours", "csat_score"]]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    c, e = customers(), employees()
    t = tickets(c, e)
    for name, df in {"customers": c, "employees": e, "support_tickets": t, "sla_targets": SLA}.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:16s}{len(df):6d} rows")
