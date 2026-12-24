"""Minimal hand-rolled fake Motor collection/cursor, mirroring the reference app's
tests/test_batch_workflows.py pattern - no real MongoDB in tests. Only supports the
subset of query/update/aggregation shapes this scaffold's repositories actually use;
it is not a general-purpose Mongo emulator."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

from bson import ObjectId

_UTC_OFFSET = re.compile(r"^([+-])(\d{2}):?(\d{2})$")


def _timezone(name: str | None) -> timezone:
    """MongoDB timezones as the app passes them: "UTC" or a fixed "+05:30" offset."""
    match = _UTC_OFFSET.match(name or "")
    if not match:
        return UTC
    sign = -1 if match.group(1) == "-" else 1
    return timezone(sign * timedelta(hours=int(match.group(2)), minutes=int(match.group(3))))


def _nested_value(document: dict[str, Any], key: str) -> Any:
    value: Any = document
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _array_path_values(document: dict[str, Any], key: str) -> list[Any] | None:
    """The values at a dotted path that runs through an array (`viewPlans.status`), each
    element's own - Mongo matches the query when any of them does. None when the path
    crosses no array."""
    values: list[Any] = [document]
    crossed = False
    for part in key.split("."):
        found: list[Any] = []
        for value in values:
            if isinstance(value, list):
                crossed = True
                found.extend(
                    item[part] for item in value if isinstance(item, dict) and part in item
                )
            elif isinstance(value, dict) and part in value:
                found.append(value[part])
        values = found
    return values if crossed else None


def _matches(document: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, expected in query.items():
        if key == "$or":
            if not any(_matches(document, alternative) for alternative in expected):
                return False
            continue
        actual = _nested_value(document, key)
        if isinstance(expected, dict) and expected.keys() & {"$gte", "$lte", "$gt", "$lt"}:
            if "$gte" in expected and (actual is None or actual < expected["$gte"]):
                return False
            if "$lte" in expected and (actual is None or actual > expected["$lte"]):
                return False
            if "$gt" in expected and (actual is None or actual <= expected["$gt"]):
                return False
            if "$lt" in expected and (actual is None or actual >= expected["$lt"]):
                return False
        elif isinstance(expected, dict) and "$in" in expected:
            through_array = _array_path_values(document, key) if actual is None else None
            if through_array is not None:
                if not any(value in expected["$in"] for value in through_array):
                    return False
            elif actual not in expected["$in"]:
                return False
        elif isinstance(expected, dict) and "$nin" in expected:
            if actual in expected["$nin"]:
                return False
        elif isinstance(expected, dict) and "$ne" in expected:
            if actual == expected["$ne"]:
                return False
        elif isinstance(expected, dict) and "$exists" in expected:
            if (key in document) != expected["$exists"]:
                return False
        elif actual is None and expected is not None and (
            through_array := _array_path_values(document, key)
        ) is not None:
            # A dotted path through an array matches when any element's value equals the
            # expected one, or is an array holding it - as in Mongo.
            if not any(
                value == expected or (isinstance(value, list) and expected in value)
                for value in through_array
            ):
                return False
        elif actual != expected:
            return False
    return True


def _unset(document: dict[str, Any], key: str) -> None:
    """$unset, including a dotted path into a sub-document (`skuImageVariants.<id>`)."""
    *parents, last = key.split(".")
    target: Any = document
    for part in parents:
        target = target.get(part) if isinstance(target, dict) else None
    if isinstance(target, dict):
        target.pop(last, None)


def _date_to_string(spec: dict[str, Any], value: Any) -> str | None:
    """MongoDB's $dateToString for the tokens the app uses (%Y %m %d %G %V); a naive
    datetime is UTC, as Mongo stores it."""
    if not isinstance(value, datetime):
        return None
    moment = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    moment = moment.astimezone(_timezone(spec.get("timezone")))
    iso = moment.isocalendar()
    tokens = {
        "%Y": f"{moment.year:04d}",
        "%m": f"{moment.month:02d}",
        "%d": f"{moment.day:02d}",
        "%G": f"{iso.year:04d}",
        "%V": f"{iso.week:02d}",
    }
    text = spec["format"]
    for token, replacement in tokens.items():
        text = text.replace(token, replacement)
    return text


def _resolve(document: dict[str, Any], expr: Any) -> Any:
    if isinstance(expr, str) and expr.startswith("$"):
        return document.get(expr[1:])
    if isinstance(expr, dict):
        if "$dateToString" in expr:
            spec = expr["$dateToString"]
            return _date_to_string(spec, _resolve(document, spec["date"]))
        if "$ifNull" in expr:
            value = _resolve(document, expr["$ifNull"][0])
            return value if value is not None else expr["$ifNull"][1]
        if "$cond" in expr:
            condition, then, otherwise = expr["$cond"]
            return (
                _resolve(document, then)
                if _eval_condition(document, condition)
                else _resolve(document, otherwise)
            )
    return expr


def _eval_condition(document: dict[str, Any], condition: dict[str, Any]) -> bool:
    if "$eq" in condition:
        left, right = condition["$eq"]
        return _resolve(document, left) == _resolve(document, right)
    return False


def _apply_group(
    documents: list[dict[str, Any]], group_spec: dict[str, Any]
) -> list[dict[str, Any]]:
    id_expr = group_spec["_id"]
    buckets: dict[Any, dict[str, Any]] = {}
    order: list[Any] = []
    compound = isinstance(id_expr, dict) and not any(key.startswith("$") for key in id_expr)
    for document in documents:
        if compound:
            group_id = {name: _resolve(document, expr) for name, expr in id_expr.items()}
            key = tuple(sorted((name, repr(value)) for name, value in group_id.items()))
        else:
            group_id = _resolve(document, id_expr) if isinstance(id_expr, (str, dict)) else id_expr
            key = group_id
        if key not in buckets:
            buckets[key] = {"_id": group_id}
            order.append(key)
        bucket = buckets[key]
        for field_name, accumulator in group_spec.items():
            if field_name == "_id":
                continue
            if "$sum" in accumulator:
                expr = accumulator["$sum"]
                addend = 1 if expr == 1 else (_resolve(document, expr) or 0)
                bucket[field_name] = bucket.get(field_name, 0) + addend
    return [buckets[key] for key in order]


def _apply_projection(
    document: dict[str, Any], projection: dict[str, Any] | None
) -> dict[str, Any]:
    if not projection:
        return document
    if not any(include for key, include in projection.items() if key != "_id"):
        # An exclusion projection: every field except the excluded ones.
        return {key: value for key, value in document.items() if projection.get(key, 1)}
    fields = [key for key, include in projection.items() if include]
    projected = {key: document[key] for key in fields if key in document}
    projected.setdefault("_id", document.get("_id"))
    return projected


class FakeCursor:
    def __init__(
        self,
        documents: list[dict[str, Any]],
        projection: dict[str, Any] | None = None,
    ) -> None:
        self.documents = documents
        self.projection = projection

    def sort(self, key: str, direction: int = 1) -> FakeCursor:
        # As in Mongo, a missing value sorts before any value (after, descending).
        self.documents = sorted(
            self.documents,
            key=lambda d: (0,) if d.get(key) is None else (1, d.get(key)),
            reverse=direction < 0,
        )
        return self

    def limit(self, count: int) -> FakeCursor:
        self.documents = self.documents[:count]
        return self

    def skip(self, count: int) -> FakeCursor:
        self.documents = self.documents[count:]
        return self

    async def to_list(self, length: int | None) -> list[dict[str, Any]]:
        documents = self.documents if length is None else self.documents[:length]
        documents = [_apply_projection(d, self.projection) for d in documents]
        return deepcopy(documents)

    def __aiter__(self):
        async def iterate():
            for document in self.documents:
                yield deepcopy(_apply_projection(document, self.projection))

        return iterate()


class FakeAggregateCursor:
    def __init__(self, documents: list[dict[str, Any]]) -> None:
        self.documents = documents

    async def to_list(self, length: int | None) -> list[dict[str, Any]]:
        documents = self.documents if length is None else self.documents[:length]
        return deepcopy(documents)


class FakeCollection:
    def __init__(self, documents: list[dict[str, Any]] | None = None) -> None:
        self.documents: list[dict[str, Any]] = list(documents or [])

    def find(
        self,
        query: dict[str, Any] | None = None,
        projection: dict[str, Any] | None = None,
    ) -> FakeCursor:
        query = query or {}
        return FakeCursor([d for d in self.documents if _matches(d, query)], projection)

    async def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        for document in self.documents:
            if _matches(document, query):
                return deepcopy(document)
        return None

    async def count_documents(self, query: dict[str, Any]) -> int:
        return sum(1 for document in self.documents if _matches(document, query))

    async def insert_one(self, document: dict[str, Any]) -> SimpleNamespace:
        # Real MongoDB drivers auto-generate and mutate `_id` onto the passed-in dict
        # when it's absent - match that here, since repositories rely on it.
        if "_id" not in document:
            document["_id"] = ObjectId()
        self.documents.append(document)
        return SimpleNamespace(inserted_id=document["_id"])

    async def insert_many(self, documents: list[dict[str, Any]]) -> SimpleNamespace:
        ids = [(await self.insert_one(document)).inserted_id for document in documents]
        return SimpleNamespace(inserted_ids=ids)

    async def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        return_document: Any = None,
        sort: list[tuple[str, int]] | None = None,
        upsert: bool = False,
    ) -> dict[str, Any] | None:
        candidates = [d for d in self.documents if _matches(d, query)]
        if not candidates:
            if not upsert:
                return None
            document = {
                key: value
                for key, value in query.items()
                if not isinstance(value, dict) and not key.startswith("$")
            }
            document.update(update.get("$setOnInsert", {}))
            document.update(update.get("$set", {}))
            # As in Mongo, an upsert's insert also applies $inc (from 0) and $push.
            for key, amount in update.get("$inc", {}).items():
                document[key] = document.get(key, 0) + amount
            for key, value in update.get("$push", {}).items():
                document.setdefault(key, []).append(value)
            document.setdefault("_id", ObjectId())
            self.documents.append(document)
            return deepcopy(document)
        if sort:
            for key, direction in reversed(sort):
                candidates.sort(key=lambda d: d.get(key), reverse=direction < 0)
        document = candidates[0]
        document.update(update.get("$set", {}))
        for key, amount in update.get("$inc", {}).items():
            document[key] = document.get(key, 0) + amount
        for key, value in update.get("$push", {}).items():
            document.setdefault(key, []).append(value)
        for key, value in update.get("$addToSet", {}).items():
            values = document.setdefault(key, [])
            if value not in values:
                values.append(value)
        # $pull with a condition on the array's subdocuments, e.g. {imageId: {$in: [...]}}.
        for key, condition in update.get("$pull", {}).items():
            document[key] = [
                item for item in document.get(key, []) if not _matches(item, condition)
            ]
        for key in update.get("$unset", {}):
            _unset(document, key)
        return deepcopy(document)

    async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> SimpleNamespace:
        for document in self.documents:
            if _matches(document, query):
                document.update(update.get("$set", {}))
                for key, amount in update.get("$inc", {}).items():
                    document[key] = document.get(key, 0) + amount
                for key, value in update.get("$push", {}).items():
                    document.setdefault(key, []).append(value)
                for key in update.get("$unset", {}):
                    _unset(document, key)
                return SimpleNamespace(matched_count=1)
        return SimpleNamespace(matched_count=0)

    async def update_many(self, query: dict[str, Any], update: dict[str, Any]) -> SimpleNamespace:
        modified_count = 0
        for document in self.documents:
            if _matches(document, query):
                document.update(update.get("$set", {}))
                for key in update.get("$unset", {}):
                    _unset(document, key)
                modified_count += 1
        return SimpleNamespace(modified_count=modified_count)

    async def find_one_and_delete(self, query: dict[str, Any]) -> dict[str, Any] | None:
        for index, document in enumerate(self.documents):
            if _matches(document, query):
                return deepcopy(self.documents.pop(index))
        return None

    async def delete_one(self, query: dict[str, Any]) -> SimpleNamespace:
        for index, document in enumerate(self.documents):
            if _matches(document, query):
                del self.documents[index]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    async def delete_many(self, query: dict[str, Any]) -> SimpleNamespace:
        retained = [document for document in self.documents if not _matches(document, query)]
        deleted_count = len(self.documents) - len(retained)
        self.documents = retained
        return SimpleNamespace(deleted_count=deleted_count)

    async def create_index(self, keys: Any, **kwargs: Any) -> str:
        return kwargs.get("name", str(keys))

    def aggregate(self, pipeline: list[dict[str, Any]]) -> FakeAggregateCursor:
        documents = list(self.documents)
        for stage in pipeline:
            if "$match" in stage:
                documents = [d for d in documents if _matches(d, stage["$match"])]
            elif "$group" in stage:
                documents = _apply_group(documents, stage["$group"])
            elif "$sort" in stage:
                for key, direction in stage["$sort"].items():
                    documents = sorted(documents, key=lambda d: d.get(key), reverse=direction < 0)
            elif "$limit" in stage:
                documents = documents[: stage["$limit"]]
        return FakeAggregateCursor(documents)
