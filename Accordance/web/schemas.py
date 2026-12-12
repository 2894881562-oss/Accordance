# -*- coding: utf-8 -*-
"""Web 层请求与响应模型。"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class DivinationRequest(BaseModel):
    question: Optional[str] = Field("", max_length=200)
    external_omen: Optional[str] = Field("", max_length=160)
    focus_seed: int = Field(0, ge=0, le=24 * 60 * 60 * 1000)
    force: bool = False

    xing: Optional[str] = Field("", max_length=24)
    ming: Optional[str] = Field("", max_length=24)
    xing_stroke: Optional[int] = Field(None, ge=1, le=999)
    ming_stroke: Optional[int] = Field(None, ge=1, le=999)

    item_name: Optional[str] = Field("", max_length=80)
    last_place: Optional[str] = Field("", max_length=120)
    item_feature: Optional[str] = Field("", max_length=120)
    search_scope: Optional[str] = Field("1", max_length=8)

    option_a: Optional[str] = Field("", max_length=120)
    option_b: Optional[str] = Field("", max_length=120)
    options_text: Optional[str] = Field("", max_length=1200)

    direction: Optional[str] = Field("", max_length=20)
    qimen_mode: Optional[str] = Field("综合", max_length=12)

    birth_date: Optional[str] = Field("", max_length=10)
    birth_hour: Optional[int] = Field(None, ge=0, le=23)
    birth_minute: Optional[int] = Field(0, ge=0, le=59)
    as_of: Optional[str] = Field(None, max_length=10)
    longitude: Optional[float] = Field(None, ge=0, le=180, allow_inf_nan=False)
    gender: Optional[str] = Field("", max_length=12)

    @field_validator("longitude", mode="before")
    @classmethod
    def optional_longitude(cls, value):
        return None if value == "" else value

    @field_validator("birth_hour", "birth_minute", "longitude", mode="before")
    @classmethod
    def reject_boolean_birth_values(cls, value):
        if isinstance(value, bool):
            raise ValueError("出生时间和经度不能使用布尔值")
        return value


class MethodSelectorRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=200)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value):
        question = value.strip()
        if not question:
            raise ValueError("请填写所问之事")
        return question


class ResultSection(BaseModel):
    title: str
    items: List[str] = Field(default_factory=list)


class DivinationResponse(BaseModel):
    plain_conclusion: str
    summary: str
    sections: List[ResultSection]
    raw_result: Dict[str, Any]
    duplicate_check: Dict[str, Any]
    history_recorded: bool
