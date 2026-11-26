import io, pymupdf, openpyxl
from flask import Flask, render_template, request, send_file, abort
from search_engine import search, household

app = Flask(__name__)
application =app
PDF = "uploads/voter_list.pdf"

@app.route("/")
def home():
    q, ward = request.args.get("q", ""), request.args.get("ward", "")
    return render_template("index.html", q=q, ward=ward, results=search(q, ward or None))

@app.route("/house/<int:ward>/<path:house>")
def house(ward, house):
    return render_template("index.html", q=house, ward=str(ward), results=household(house, ward),
                           title=f"Ward {ward} · House {house} (all family members)")

@app.route("/page/<int:n>.png")
def page_image(n):                       # "View original page" for verification
    doc = pymupdf.open(PDF)
    if not 1 <= n <= len(doc): abort(404)
    png = doc[n - 1].get_pixmap(dpi=110).tobytes("png")
    return send_file(io.BytesIO(png), mimetype="image/png")

@app.route("/export")
def export():
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Serial", "Ward", "Name", "Relation", "Relative", "House", "Age", "Gender", "EPIC", "PDF page"])
    for r in search(request.args.get("q", ""), request.args.get("ward") or None, limit=5000):
        ws.append([r["serial"], r["ward"], r["name_telugu"], r["relation_type"], r["relative_name"],
                   r["house_number"], r["age"], r["gender"], r["epic_number"], r["page_number"]])
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="voters.xlsx")

"""if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)"""
if __name__== '__main__':
    app.run(debug = True)