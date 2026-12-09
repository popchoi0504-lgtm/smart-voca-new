# -*- coding: utf-8 -*-
# 2026-12-09 - smart-voca - 예전 버전이 만든 DB 로 켜도 빠진 칸이 추가되는지 확인 (학교 서버 로그인 500 오류 수정)
# 파일 위치: src/backend/tests/test_db_upgrade.py
from sqlalchemy import inspect, text

from app.core.database import init_db, make_engine

# 12-02 이전의 두 표에 없던 칸
NEW_COLUMNS = {
    "users": ["review_ratio_percent", "exam_question_count", "exam_direction", "exam_format"],
    "review_logs": ["day_number"],
}


def make_old_database(path):
    """지금 구조에서 나중에 추가한 칸만 빼고 만든다."""
    engine = make_engine(f"sqlite:///{path}")
    init_db(engine)
    from app.models.base import Base

    with engine.begin() as connection:
        for table_name, columns in NEW_COLUMNS.items():
            keep = [column for column in Base.metadata.tables[table_name].columns if column.name not in columns]
            definitions = ", ".join(
                f"{column.name} {column.type.compile(dialect=engine.dialect)}"
                + (" PRIMARY KEY" if column.primary_key else "")
                for column in keep
            )
            connection.execute(text(f"DROP TABLE {table_name}"))
            connection.execute(text(f"CREATE TABLE {table_name} ({definitions})"))
        connection.execute(text("INSERT INTO users (id, email) VALUES (1, 'old@example.com')"))
    return engine


def column_names(engine, table_name):
    return {column["name"] for column in inspect(engine).get_columns(table_name)}


def test_old_database_gets_missing_columns_and_keeps_data(tmp_path):
    engine = make_old_database(tmp_path / "old.db")
    assert "review_ratio_percent" not in column_names(engine, "users")

    init_db(engine)
    init_db(engine)  # 두 번 켜도 문제없다

    for table_name, columns in NEW_COLUMNS.items():
        assert set(columns) <= column_names(engine, table_name)
    with engine.connect() as connection:
        row = connection.execute(text(
            "SELECT email, review_ratio_percent, exam_question_count, exam_direction, exam_format FROM users"
        )).one()
    assert tuple(row) == ("old@example.com", 30, 10, "mixed", "mixed")
    engine.dispose()
