# -*- coding: utf-8 -*-
# 2026-12-02 - smart-voca - 시험 API: 시작·제출·이력 (시험 설계서 6장, 이슈 #25, VOCA-FR-021~026)
# 파일 위치: src/backend/app/routers/exam.py
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.exam import ExamCreateRequest, ExamListResponse, ExamResultResponse, ExamStartResponse, ExamSubmitRequest
from app.services import exam_service

router = APIRouter(prefix="/exams", tags=["시험"])


@router.post("", response_model=ExamStartResponse, status_code=201)
def start_exam(body: ExamCreateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return exam_service.start_exam(db, current_user, body)


@router.get("", response_model=ExamListResponse)
def list_exams(
    page: int = Query(1, ge=1), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return exam_service.list_exams(db, current_user, page)


@router.post("/{exam_id}/submit", response_model=ExamResultResponse)
def submit_exam(
    exam_id: int, body: ExamSubmitRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return exam_service.submit_exam(db, current_user, exam_id, body)


@router.get("/{exam_id}", response_model=ExamResultResponse)
def get_exam(exam_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return exam_service.get_exam_result(db, current_user, exam_id)
