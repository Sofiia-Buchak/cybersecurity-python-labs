import sqlite3
from typing import Literal
from fastapi import APIRouter, HTTPException, status, Query

from labs.lab03 import repository
from labs.lab03.schemas import RecordCreate, RecordRead, RecordReplace

router = APIRouter(prefix="/records", tags=["Records"])

@router.get("", response_model=list[RecordRead])
def get_records(
    category_id: int | None = Query(default=None, gt=0),
    status: Literal["new", "in_progress", "done"] | None = Query(default=None),
    min_value: float | None = Query(default=None, ge=0, le=10),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    return repository.get_records(category_id, status, min_value, q, limit, offset)

@router.get("/{record_id}", response_model=RecordRead)
def get_record(record_id: int):
    if record_id <= 0:
        raise HTTPException(status_code=404, detail="Запис не знайдено.")
    record = repository.get_record(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Запис не знайдено.")
    return record

@router.post("", response_model=RecordRead, status_code=status.HTTP_201_CREATED)
def create_record(record: RecordCreate):
    try:
        return repository.create_record(record.model_dump())
    except sqlite3.IntegrityError as e:
        if "foreign key" in str(e).lower():
            raise HTTPException(status_code=404, detail="Вказаної категорії не існує.")
        raise HTTPException(status_code=409, detail="Запис із таким кодом вже існує або порушено обмеження.")

@router.put("/{record_id}", response_model=RecordRead)
def update_record(record_id: int, record: RecordReplace):
    if record_id <= 0:
        raise HTTPException(status_code=404, detail="Запис не знайдено.")
    try:
        updated = repository.update_record(record_id, record.model_dump())
        if not updated:
            raise HTTPException(status_code=404, detail="Запис не знайдено.")
        return repository.get_record(record_id)
    except sqlite3.IntegrityError as e:
        if "foreign key" in str(e).lower():
            raise HTTPException(status_code=404, detail="Вказаної категорії не існує.")
        raise HTTPException(status_code=409, detail="Запис із таким кодом вже існує або порушено обмеження.")

@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(record_id: int):
    if record_id <= 0:
        raise HTTPException(status_code=404, detail="Запис не знайдено.")
    deleted = repository.delete_record(record_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Запис не знайдено.")

@router.post("/bulk", response_model=list[RecordRead], status_code=status.HTTP_201_CREATED)
def create_records_bulk(records: list[RecordCreate]):
    # Перевірка кількості записів у пакеті (від 1 до 100)
    if not (1 <= len(records) <= 100):
        raise HTTPException(status_code=422, detail="Пакет має містити від 1 до 100 елементів.")
    try:
        records_data = [r.model_dump() for r in records]
        return repository.bulk_create_records(records_data)
    except sqlite3.IntegrityError as e:
        if "foreign key" in str(e).lower():
            raise HTTPException(status_code=404, detail="Одна з категорій у пакеті не існує.")
        raise HTTPException(status_code=409, detail="Дублікат у базі або всередині пакета.")