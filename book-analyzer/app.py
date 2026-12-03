import html
import logging
from urllib.parse import quote

from chalice import Chalice, NotFoundError, Response
from chalicelib.analyze import COLLECTION, DATABASE, analyze_book, connect

BUCKET = "public-xinhaowang"

app = Chalice(app_name="book-analyzer")
logging.getLogger().setLevel(logging.INFO)


@app.on_s3_event(bucket=BUCKET, events=["s3:ObjectCreated:*"], suffix=".txt")
def analyze_new_book(event):
    analyze_book(event.bucket, event.key)


BOOK_FIELDS = {"runs": 0, "llm_analysis.at": 0}


@app.route("/")
def index():
    with connect() as client:
        return {"books": client[DATABASE][COLLECTION].count_documents({})}


@app.route("/books")
def list_books():
    params = app.current_request.query_params or {}
    filters = {"author": params["author"]} if "author" in params else {}
    projection = {"title": 1, "author": 1}
    with connect() as client:
        books = client[DATABASE][COLLECTION]
        return list(books.find(filters, projection).sort("title", 1))


@app.route("/books/{key}")
def get_book(key):
    with connect() as client:
        book = client[DATABASE][COLLECTION].find_one({"_id": key}, BOOK_FIELDS)
    if book is None:
        raise NotFoundError(f"No book with key {key}")
    return book


@app.route("/page")
def page():
    rows = []
    for book in list_books():
        key = quote(book["_id"], safe="")
        title = html.escape(book.get("title") or "(no title)")
        author = html.escape(book.get("author") or "(unknown author)")
        rows.append(f'<li><a href="books/{key}">{title}</a> by {author}</li>')
    body = "<!doctype html><title>My books</title><h1>My books</h1><ul>" + "".join(rows) + "</ul>"
    return Response(body=body, status_code=200, headers={"Content-Type": "text/html; charset=utf-8"})


@app.route("/authors")
def list_authors():
    with connect() as client:
        return sorted(client[DATABASE][COLLECTION].distinct("author"))
