"""
Campus Lost & Found System - front end (Tkinter)
Connects to the database, adds / updates / deletes records with forms,
moves between records, filters, and shows reports.

SETUP (once):   MySQL:       pip install mysql-connector-python   (or: pip install pymysql)
                SQL Server:  pip install pyodbc
RUN:            python lostfound_app.py
"""
import os
import datetime
import tkinter as tk
from tkinter import ttk, messagebox

# ======================= 1. CONNECTION SETTINGS (edit this part) =======================
DB = "mysql"                      # "mysql"  or  "sqlserver"  or  "sqlite" (no-server demo)
MYSQL = dict(host="localhost", user="root", password="YOUR_PASSWORD", database="campus_lost_found")
SQLSERVER = (r"DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\SQLEXPRESS;"
             r"DATABASE=campus_lost_found;Trusted_Connection=yes;")
SQLITE_FILE = "campus_lost_found.db"                 # built from the .sql file on first run
SQL_FILE = "campus_lost_found_portable.sql"          # keep it in the same folder


# ======================= 2. DATABASE LAYER =======================
class Db:
    """Small helper: one connection, a query() for SELECTs, a run() for changes."""

    def __init__(self):
        if DB == "mysql":
            try:
                import mysql.connector
                self.con = mysql.connector.connect(**MYSQL)
            except ImportError:            # backup option: pip install pymysql
                import pymysql
                self.con = pymysql.connect(**MYSQL)
            self.ph = "%s"
        elif DB == "sqlserver":
            import pyodbc
            self.con, self.ph = pyodbc.connect(SQLSERVER), "?"
        else:
            import sqlite3
            first = not os.path.exists(SQLITE_FILE)
            self.con, self.ph = sqlite3.connect(SQLITE_FILE), "?"
            self.con.execute("PRAGMA foreign_keys=ON")
            if first:
                sql = open(SQL_FILE, encoding="utf-8").read()
                sql = sql.replace("CREATE DATABASE campus_lost_found;", "").replace("USE campus_lost_found;", "")
                self.con.executescript(sql)

    def query(self, sql, args=()):
        cur = self.con.cursor()
        cur.execute(sql.replace("?", self.ph), args)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        cur.close()
        return cols, rows

    def run(self, steps):
        """Run several statements as ONE transaction: all succeed (commit) or none (rollback)."""
        cur = self.con.cursor()
        try:
            for sql, args in steps:
                cur.execute(sql.replace("?", self.ph), args)
            self.con.commit()
        except Exception:
            self.con.rollback()
            raise
        finally:
            cur.close()


REPORTS = {
    "Open lost reports": """SELECT lr.lost_id, s.full_name, i.item_name, i.color, l.building, lr.date_lost
        FROM lost_report lr JOIN student s ON lr.student_id = s.student_id
        JOIN item i ON lr.item_id = i.item_id JOIN location l ON lr.location_id = l.location_id
        WHERE lr.report_status = 'Open' ORDER BY lr.date_lost DESC""",
    "Pending claims": """SELECT c.claim_id, s.full_name, i.item_name, f.storage_shelf, c.claim_date
        FROM claim c JOIN student s ON c.student_id = s.student_id
        JOIN found_report f ON c.found_id = f.found_id JOIN item i ON f.item_id = i.item_id
        WHERE c.claim_status = 'Pending' ORDER BY c.claim_date""",
    "Hot-spot buildings (most lost items)": """SELECT l.building, COUNT(*) AS total_lost
        FROM lost_report lr JOIN location l ON lr.location_id = l.location_id
        GROUP BY l.building ORDER BY total_lost DESC""",
    "Recovery rate by category": """SELECT c.category_name, COUNT(*) AS lost_reports,
        SUM(CASE WHEN lr.report_status = 'Matched' THEN 1 ELSE 0 END) AS recovered
        FROM lost_report lr JOIN item i ON lr.item_id = i.item_id
        JOIN category c ON i.category_id = c.category_id
        GROUP BY c.category_name ORDER BY recovered DESC""",
    "Possible matches (same category + colour)": """SELECT s.full_name, li.item_name AS lost_item,
        fi.item_name AS found_item, fr.storage_shelf
        FROM lost_report lr JOIN student s ON lr.student_id = s.student_id
        JOIN item li ON lr.item_id = li.item_id
        JOIN item fi ON fi.category_id = li.category_id AND fi.color = li.color
        JOIN found_report fr ON fr.item_id = fi.item_id
        WHERE lr.report_status = 'Open' AND fi.status = 'Found' AND fr.date_found >= lr.date_lost""",
    "Unclaimed found items": """SELECT f.found_id, i.item_name, i.color, f.date_found, f.storage_shelf
        FROM found_report f JOIN item i ON f.item_id = i.item_id
        WHERE NOT EXISTS (SELECT 1 FROM claim c WHERE c.found_id = f.found_id) ORDER BY f.date_found""",
}


# ======================= 3. SCREEN HELPERS =======================
def make_tree(parent, height=16):
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, show="headings", height=height)
    bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    return frame, tree


def fill(tree, cols, rows):
    tree.delete(*tree.get_children())
    tree["columns"] = cols
    for c in cols:
        tree.heading(c, text=c)
        tree.column(c, width=130, anchor="w")
    for r in rows:
        tree.insert("", "end", values=["" if v is None else str(v) for v in r])


# ======================= 4. THE APPLICATION =======================
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Campus Lost & Found System")
        self.geometry("1080x660")
        try:
            self.db = Db()
        except Exception as e:
            messagebox.showerror("Connection failed", f"Could not connect to the database.\n\n{e}")
            raise SystemExit
        self.pos, self.recs, self.is_new = 0, [], False
        ttk.Style(self).theme_use("clam")
        self.cats = {n: i for i, n in self.db.query("SELECT category_id, category_name FROM category ORDER BY 2")[1]}
        self.locs = {f"{b} - {a}": i for i, b, a in
                     self.db.query("SELECT location_id, building, area FROM location ORDER BY 2, 3")[1]}
        self.build_menu()
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=8, pady=8)
        self.tabs = tabs
        self.build_lost_tab(tabs)
        self.build_claims_tab(tabs)
        self.build_reports_tab(tabs)
        self.status = ttk.Label(self, text=f"Connected to {DB}", relief="sunken", anchor="w")
        self.status.pack(fill="x", side="bottom")
        self.load_lost()
        self.load_claims()

    # ---------- menu bar ----------
    def build_menu(self):
        bar = tk.Menu(self)
        m = tk.Menu(bar, tearoff=0)
        m.add_command(label="Refresh all", command=lambda: (self.load_lost(), self.load_claims()))
        m.add_separator()
        m.add_command(label="Exit", command=self.destroy)
        bar.add_cascade(label="File", menu=m)
        m = tk.Menu(bar, tearoff=0)
        m.add_command(label="Lost reports (form)", command=lambda: self.tabs.select(0))
        m.add_command(label="Claims", command=lambda: self.tabs.select(1))
        bar.add_cascade(label="Records", menu=m)
        m = tk.Menu(bar, tearoff=0)
        for name in REPORTS:
            m.add_command(label=name, command=lambda n=name: self.open_report(n))
        bar.add_cascade(label="Reports", menu=m)
        m = tk.Menu(bar, tearoff=0)
        m.add_command(label="About", command=lambda: messagebox.showinfo(
            "About", "Campus Lost & Found System\nDatabase Systems final project"))
        bar.add_cascade(label="Help", menu=m)
        self.config(menu=bar)

    # ---------- tab 1: lost report FORM with navigation ----------
    def build_lost_tab(self, tabs):
        f = ttk.Frame(tabs, padding=16)
        tabs.add(f, text="Lost Reports")
        self.v = {k: tk.StringVar() for k in
                  ["Lost ID", "Student ID", "Item name", "Color", "Category", "Location", "Date lost (YYYY-MM-DD)", "Status"]}
        choices = {"Color": ["Black", "White", "Blue", "Red", "Green", "Grey", "Brown", "Silver", "Pink", "Yellow", "Navy", "Purple"],
                   "Category": list(self.cats), "Location": list(self.locs), "Status": ["Open", "Matched", "Closed"]}
        for r, (label, var) in enumerate(self.v.items()):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=5, padx=(0, 14))
            if label in choices:
                w = ttk.Combobox(f, textvariable=var, values=choices[label], width=44, state="readonly")
            else:
                w = ttk.Entry(f, textvariable=var, width=47, state="readonly" if label == "Lost ID" else "normal")
            w.grid(row=r, column=1, sticky="w")
        self.counter = ttk.Label(f, text="", font=("Segoe UI", 11, "bold"))
        self.counter.grid(row=0, column=2, padx=40, sticky="n")
        nav = ttk.Frame(f)
        nav.grid(row=9, column=0, columnspan=3, pady=(22, 6), sticky="w")
        for text, cmd in [("|<  First", lambda: self.go(0)), ("<  Prev", lambda: self.go(self.pos - 1)),
                          ("Next  >", lambda: self.go(self.pos + 1)), ("Last  >|", lambda: self.go(len(self.recs) - 1))]:
            ttk.Button(nav, text=text, command=cmd, width=10).pack(side="left", padx=3)
        act = ttk.Frame(f)
        act.grid(row=10, column=0, columnspan=3, pady=6, sticky="w")
        for text, cmd in [("Add New", self.new_record), ("Save", self.save), ("Delete", self.delete)]:
            ttk.Button(act, text=text, command=cmd, width=12).pack(side="left", padx=3)

    def load_lost(self):
        _, self.recs = self.db.query(
            """SELECT lr.lost_id, lr.student_id, i.item_id, i.item_name, i.color, c.category_name,
                      l.building, l.area, lr.date_lost, lr.report_status
               FROM lost_report lr JOIN item i ON lr.item_id = i.item_id
               JOIN category c ON i.category_id = c.category_id
               JOIN location l ON lr.location_id = l.location_id ORDER BY lr.lost_id""")
        self.is_new = False
        self.go(self.pos)

    def go(self, i):
        if not self.recs:
            return
        self.pos = max(0, min(i, len(self.recs) - 1))
        self.is_new = False
        r = self.recs[self.pos]
        for k, val in zip(self.v, [r[0], r[1], r[3], r[4], r[5], f"{r[6]} - {r[7]}", r[8], r[9]]):
            self.v[k].set(str(val))
        self.counter.config(text=f"Record {self.pos + 1} of {len(self.recs)}")

    def new_record(self):
        for k in self.v:
            self.v[k].set("")
        self.v["Lost ID"].set("(new)")
        self.v["Status"].set("Open")
        self.v["Date lost (YYYY-MM-DD)"].set(datetime.date.today().isoformat())
        self.is_new = True
        self.counter.config(text="New record")

    def save(self):
        d = {k: v.get().strip() for k, v in self.v.items()}
        try:
            sid = int(d["Student ID"])
            datetime.datetime.strptime(d["Date lost (YYYY-MM-DD)"], "%Y-%m-%d")
            cat, loc = self.cats[d["Category"]], self.locs[d["Location"]]
            if not d["Item name"] or not d["Color"] or not d["Status"]:
                raise ValueError
        except (ValueError, KeyError):
            messagebox.showwarning("Check the form", "Fill every field. Student ID must be a number and the date YYYY-MM-DD.")
            return
        try:
            if self.is_new:
                item_id = self.db.query("SELECT MAX(item_id) FROM item")[1][0][0] + 1
                lost_id = self.db.query("SELECT MAX(lost_id) FROM lost_report")[1][0][0] + 1
                self.db.run([
                    ("INSERT INTO item (item_id, item_name, description, color, category_id, status) VALUES (?, ?, ?, ?, ?, 'Lost')",
                     (item_id, d["Item name"], "Added from the app", d["Color"], cat)),
                    ("INSERT INTO lost_report (lost_id, student_id, item_id, location_id, date_lost, report_status) VALUES (?, ?, ?, ?, ?, ?)",
                     (lost_id, sid, item_id, loc, d["Date lost (YYYY-MM-DD)"], d["Status"]))])
                self.pos = 10 ** 9
            else:
                r = self.recs[self.pos]
                self.db.run([
                    ("UPDATE item SET item_name = ?, color = ?, category_id = ? WHERE item_id = ?",
                     (d["Item name"], d["Color"], cat, r[2])),
                    ("UPDATE lost_report SET student_id = ?, location_id = ?, date_lost = ?, report_status = ? WHERE lost_id = ?",
                     (sid, loc, d["Date lost (YYYY-MM-DD)"], d["Status"], r[0]))])
        except Exception as e:
            messagebox.showerror("Database error", str(e))
            return
        self.load_lost()
        self.status.config(text="Saved.")

    def delete(self):
        if self.is_new or not self.recs:
            return
        r = self.recs[self.pos]
        if not messagebox.askyesno("Delete", f"Delete lost report {r[0]} and its item?"):
            return
        try:
            self.db.run([("DELETE FROM lost_report WHERE lost_id = ?", (r[0],)),
                         ("DELETE FROM item WHERE item_id = ?", (r[2],))])
        except Exception as e:
            messagebox.showerror("Database error", str(e))
            return
        self.load_lost()
        self.status.config(text="Deleted.")

    # ---------- tab 2: claims (filter + approve / reject) ----------
    def build_claims_tab(self, tabs):
        f = ttk.Frame(tabs, padding=10)
        tabs.add(f, text="Claims")
        top = ttk.Frame(f)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Filter by status:").pack(side="left")
        self.cstat = tk.StringVar(value="Pending")
        box = ttk.Combobox(top, textvariable=self.cstat, values=["All", "Pending", "Approved", "Rejected"], width=12, state="readonly")
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda e: self.load_claims())
        ttk.Button(top, text="Approve", command=lambda: self.decide("Approved")).pack(side="right", padx=3)
        ttk.Button(top, text="Reject", command=lambda: self.decide("Rejected")).pack(side="right", padx=3)
        frame, self.ctree = make_tree(f)
        frame.pack(fill="both", expand=True)

    def load_claims(self):
        st = self.cstat.get()
        sql = """SELECT c.claim_id, s.full_name, i.item_name, f.found_id, c.claim_date, c.claim_status
                 FROM claim c JOIN student s ON c.student_id = s.student_id
                 JOIN found_report f ON c.found_id = f.found_id JOIN item i ON f.item_id = i.item_id """
        cols, rows = self.db.query(sql + ("" if st == "All" else "WHERE c.claim_status = ? ") + "ORDER BY c.claim_id",
                                   () if st == "All" else (st,))
        fill(self.ctree, cols, rows)

    def decide(self, status):
        sel = self.ctree.selection()
        if not sel:
            messagebox.showinfo("Claims", "Select a claim first.")
            return
        v = self.ctree.item(sel[0])["values"]
        claim_id, found_id, current = int(v[0]), int(v[3]), v[5]
        if current != "Pending":
            messagebox.showinfo("Claims", "Only Pending claims can be decided.")
            return
        if status == "Approved" and self.db.query(
                "SELECT COUNT(*) FROM claim WHERE found_id = ? AND claim_status = 'Approved'", (found_id,))[1][0][0]:
            messagebox.showwarning("Claims", "This item already has an approved claim.")
            return
        steps = [("UPDATE claim SET claim_status = ?, handled_by = 1, remarks = ? WHERE claim_id = ?",
                  (status, "Decided in app", claim_id))]
        if status == "Approved":     # two tables change together = one transaction
            steps.append(("UPDATE item SET status = 'Claimed' WHERE item_id = "
                          "(SELECT item_id FROM found_report WHERE found_id = ?)", (found_id,)))
        try:
            self.db.run(steps)
        except Exception as e:
            messagebox.showerror("Database error", str(e))
            return
        self.load_claims()
        self.status.config(text=f"Claim {claim_id} {status.lower()}.")

    # ---------- tab 3: reports with a live text filter ----------
    def build_reports_tab(self, tabs):
        f = ttk.Frame(tabs, padding=10)
        tabs.add(f, text="Reports")
        top = ttk.Frame(f)
        top.pack(fill="x", pady=(0, 8))
        self.rname = tk.StringVar(value=list(REPORTS)[0])
        ttk.Combobox(top, textvariable=self.rname, values=list(REPORTS), width=42, state="readonly").pack(side="left")
        ttk.Button(top, text="Run report", command=lambda: self.open_report(self.rname.get())).pack(side="left", padx=6)
        ttk.Label(top, text="Filter:").pack(side="left", padx=(20, 4))
        self.rfilter = tk.StringVar()
        self.rfilter.trace_add("write", lambda *a: self.show_report())
        ttk.Entry(top, textvariable=self.rfilter, width=22).pack(side="left")
        self.rcount = ttk.Label(top, text="")
        self.rcount.pack(side="right")
        frame, self.rtree = make_tree(f)
        frame.pack(fill="both", expand=True)
        self.rcols, self.rrows = [], []

    def open_report(self, name):
        self.tabs.select(2)
        self.rname.set(name)
        self.rcols, self.rrows = self.db.query(REPORTS[name])
        self.show_report()

    def show_report(self):
        text = self.rfilter.get().lower()
        rows = [r for r in self.rrows if text in " ".join(str(v) for v in r).lower()]
        fill(self.rtree, self.rcols, rows)
        self.rcount.config(text=f"{len(rows)} rows")


if __name__ == "__main__":
    App().mainloop()
