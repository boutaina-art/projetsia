from flask import Flask, render_template, request, redirect, session, jsonify, send_file
import sqlite3
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = "secret123"

# ---------- DATABASE ----------
def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, username TEXT, password TEXT)''')

    c.execute('''CREATE TABLE IF NOT EXISTS results(
        id INTEGER PRIMARY KEY, total REAL, conso REAL, classe TEXT)''')

    c.execute("INSERT OR IGNORE INTO users VALUES(1,'admin','1234')")
    conn.commit()
    conn.close()

init_db()

# ---------- COEFFICIENTS ----------
K_MUR = {"Mur simple":1.2,"Mur double":0.8,"Mur isolé":0.4}
K_PLANCHER = {"Plancher bas":0.7,"Intermédiaire":0.5,"Vide sanitaire":0.3}
K_OUVRANT = {"Simple vitrage":2.5,"Double vitrage":1.5,"Porte":3}
K_TOITURE = {"Toiture plate":0.9,"Toiture inclinée":0.7,"Toiture isolée":0.3}

def get_classe(c):
    if c < 50: return "A","green"
    if c < 90: return "B","lime"
    if c < 150: return "C","yellow"
    if c < 230: return "D","orange"
    if c < 330: return "E","orangered"
    if c < 450: return "F","red"
    return "G","darkred"

# ---------- LOGIN ----------
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (u,p))
        user = c.fetchone()
        conn.close()

        if user:
            session["user"] = u
            return redirect("/home")

    return render_template("login.html")

# ---------- HOME ----------
@app.route("/home")
def home():
    if "user" not in session:
        return redirect("/")
    return render_template("index.html")

# ---------- CALCUL ----------
@app.route("/calcul", methods=["POST"])
def calcul():
    data = request.json

    murS = float(data["murS"])
    planS = float(data["planS"])
    ouvS = float(data["ouvS"])
    toiS = float(data["toiS"])

    Dmur = murS * K_MUR[data["murType"]]
    Dplan = planS * K_PLANCHER[data["planType"]]
    Douv = ouvS * K_OUVRANT[data["ouvType"]]
    Dtoi = toiS * K_TOITURE[data["toiType"]]

    total = Dmur + Dplan + Douv + Dtoi
    surface = murS + planS + ouvS + toiS
    conso = total / surface if surface else 0

    classe, color = get_classe(conso)

    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("INSERT INTO results(total,conso,classe) VALUES(?,?,?)",
              (total, conso, classe))
    conn.commit()
    conn.close()

    return jsonify({
        "total": round(total,2),
        "conso": round(conso,2),
        "classe": classe,
        "color": color,
        "details": [Dmur, Dplan, Douv, Dtoi]
    })

# ---------- DASHBOARD ----------
@app.route("/dashboard")
def dashboard():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT classe, COUNT(*) FROM results GROUP BY classe")
    stats = c.fetchall()
    conn.close()

    return render_template("dashboard.html", stats=stats)

# ---------- HISTORY ----------
@app.route("/history")
def history():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()
    c.execute("SELECT * FROM results")
    data = c.fetchall()
    conn.close()
    return render_template("history.html", data=data)

# ---------- PDF ----------
@app.route("/pdf/<float:total>/<float:conso>/<classe>")
def pdf(total, conso, classe):
    file = "rapport.pdf"

    doc = SimpleDocTemplate(file)
    styles = getSampleStyleSheet()

    content = [
        Paragraph("Rapport Thermique", styles["Title"]),
        Paragraph(f"Déperdition: {total}", styles["Normal"]),
        Paragraph(f"Consommation: {conso}", styles["Normal"]),
        Paragraph(f"Classe: {classe}", styles["Normal"]),
    ]

    doc.build(content)

    return send_file(file, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)

