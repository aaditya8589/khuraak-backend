"""Khuraak backend entry point.

Run locally:  uvicorn app.main:app --reload
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .calculations import Activity, Goal, Sex, Training, compute_targets

app = FastAPI(title="Khuraak API", version="0.1.0")


class TargetsRequest(BaseModel):
    weight_kg: float = Field(gt=25, lt=300)
    height_cm: float = Field(gt=100, lt=250)
    age: int = Field(ge=13, le=100)
    sex: Sex
    activity: Activity
    goal: Goal
    training: Training = Training.none
    protein_g_per_kg: float = Field(default=1.6, ge=1.4, le=2.2)
    goal_weight_kg: float | None = Field(default=None, gt=25, lt=300)


class TargetsResponse(BaseModel):
    bmr: int
    maintenance_kcal: int
    calorie_target: int
    protein_g: int
    fat_min_g: int
    warnings: list[str]
    training_kcal: int


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/targets/calculate", response_model=TargetsResponse)
def calculate_targets(req: TargetsRequest) -> TargetsResponse:
    try:
        t = compute_targets(**req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return TargetsResponse(
        bmr=t.bmr, maintenance_kcal=t.maintenance_kcal, calorie_target=t.calorie_target,
        protein_g=t.protein_g, fat_min_g=t.fat_min_g, warnings=list(t.warnings),
        training_kcal=t.training_kcal,
    )
