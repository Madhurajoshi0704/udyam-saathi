"""python -m app.library : check every document file and count passages."""
from app.library import load_files

docs = load_files()
print(f"{len(docs)} documents, {sum(len(d['passages']) for d in docs)} passages")
