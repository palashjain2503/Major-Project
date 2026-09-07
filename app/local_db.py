from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4


class LocalCursor:
    def __init__(self, docs: Iterable[dict[str, Any]], query: dict[str, Any] | None = None):
        self._docs = list(docs)
        self._query = query or {}

    def sort(self, field: str, direction: int = -1):
        reverse = direction != 1
        self._docs = sorted(self._docs, key=lambda doc: doc.get(field, "") or "", reverse=reverse)
        return self

    def skip(self, count: int):
        if count > 0:
            self._docs = self._docs[count:]
        return self

    def limit(self, count: int):
        if count is not None:
            self._docs = self._docs[: max(0, count)]
        return self

    def __iter__(self):
        return iter(self._docs)

    def __len__(self):
        return len(self._docs)

    def __bool__(self):
        return bool(self._docs)


class LocalCollection:
    def __init__(self, client: "LocalMongoClient", db_name: str, name: str):
        self.client = client
        self.db_name = db_name
        self.name = name

    def _db(self) -> dict[str, Any]:
        return self.client._storage.setdefault(self.db_name, {})

    def _docs(self) -> list[dict[str, Any]]:
        return self._db().setdefault(self.name, [])

    def _matches(self, doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
        if not query:
            return True
        for key, value in query.items():
            actual = doc.get(key)
            if key in {"_id", "id"}:
                actual = str(doc.get("_id") if "_id" in doc else doc.get("id"))
                value = str(value)
            if actual != value:
                return False
        return True

    def create_index(self, *args, **kwargs):
        return None

    def insert_one(self, document: dict[str, Any]) -> Any:
        docs = self._docs()
        doc = dict(document)
        if "_id" not in doc and "id" not in doc:
            doc["_id"] = str(uuid4())
        elif "id" in doc and "_id" not in doc:
            doc["_id"] = str(doc.pop("id"))
        docs.append(doc)
        self.client._save()
        return type("InsertResult", (), {"inserted_id": doc["_id"]})()

    def find_one(self, query: dict[str, Any] | None = None) -> dict[str, Any] | None:
        for doc in self._docs():
            if self._matches(doc, query):
                if "_id" not in doc and "id" in doc:
                    doc["_id"] = doc["id"]
                return doc
        return None

    def find(self, query: dict[str, Any] | None = None) -> LocalCursor:
        return LocalCursor((doc for doc in self._docs() if self._matches(doc, query)), query=query)

    def count_documents(self, query: dict[str, Any] | None = None) -> int:
        return sum(1 for doc in self._docs() if self._matches(doc, query))

    def delete_many(self, query: dict[str, Any] | None = None) -> Any:
        docs = self._docs()
        remaining = []
        deleted_count = 0
        for doc in docs:
            if self._matches(doc, query):
                deleted_count += 1
            else:
                remaining.append(doc)
        self._db()[self.name] = remaining
        self.client._save()
        return type("DeleteResult", (), {"deleted_count": deleted_count})()


class LocalDatabase:
    def __init__(self, client: "LocalMongoClient", name: str):
        self.client = client
        self.name = name

    def __getattr__(self, item: str):
        return LocalCollection(self.client, self.name, item)

    def list_collection_names(self):
        collections = self.client._storage.get(self.name, {})
        return [key for key in collections.keys() if isinstance(collections[key], list)]

    def create_collection(self, name: str, **kwargs):
        self.client._storage.setdefault(self.name, {}).setdefault(name, [])
        self.client._save()
        return self.__getattr__(name)

    def command(self, *args, **kwargs):
        return None


class LocalMongoClient:
    def __init__(self, data_path: str | Path):
        self.data_path = Path(data_path)
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        self._storage = self._load()

    def _load(self) -> dict[str, Any]:
        if self.data_path.exists():
            try:
                with self.data_path.open("r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, dict):
                    return data
            except (json.JSONDecodeError, OSError):
                pass
        return {}

    def _save(self) -> None:
        with self.data_path.open("w", encoding="utf-8") as handle:
            json.dump(self._storage, handle, indent=2)

    def __getitem__(self, name: str) -> LocalDatabase:
        if name not in self._storage:
            self._storage[name] = {}
        return LocalDatabase(self, name)

    def __getattr__(self, name: str):
        return self[name]
