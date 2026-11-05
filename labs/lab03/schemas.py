from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

# ==========================================
# МОДЕЛІ ДЛЯ КАТЕГОРІЙ
# ==========================================

class CategoryCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )
    name: str = Field(min_length=2, max_length=40)

class CategoryRead(CategoryCreate):
    id: int = Field(gt=0)

# ==========================================
# МОДЕЛІ ДЛЯ ЗАПИСІВ (RECORDS) - Варіант 3
# ==========================================

class RecordCreate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )
    
    code: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=3, max_length=120)
    category_id: int = Field(gt=0)
    
    # Варіант 3: навчальна оцінка небезпеки (float від 0 до 10 включно)
    value: float = Field(ge=0, le=10, allow_inf_nan=False)
    
    status: Literal["new", "in_progress", "done"]

class RecordReplace(RecordCreate):
    """
    Модель для повної заміни запису (PUT).
    Успадковує всі обов'язкові поля з RecordCreate.
    """
    pass

class RecordRead(RecordCreate):
    """
    Модель для повернення запису клієнту.
    Містить згенерований id та назву категорії.
    """
    id: int = Field(gt=0)
    category_name: str