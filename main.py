from typing import Optional, List, Dict
from fastapi import FastAPI, HTTPException, Query, Path, Body, status
from pydantic import BaseModel, Field
from fastapi.responses import Response

app = FastAPI(
    title="Todo List API",
    version="1.0.0",
    description=(
        "Простое REST API для управления списком задач (todo list).\n\n"
        "Эндпоинты:\n"
        "- POST /tasks — создание задачи\n"
        "- GET /tasks — список задач (с фильтром completed)\n"
        "- GET /tasks/{id} — получить задачу\n"
        "- PUT /tasks/{id} — обновить задачу (частично)\n"
        "- DELETE /tasks/{id} — удалить задачу\n\n"
        "Все примеры запросов/ответов доступны в Swagger UI."
    ),
)


# =========================
# Модели
# =========================

class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, examples=["Купить молоко"])
    description: Optional[str] = Field(None, max_length=2000, examples=["2 литра, безлактозное"])
    completed: bool = Field(False, description="Статус выполнения", examples=[False])


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, examples=["Позвонить заказчику"])
    description: Optional[str] = Field(None, max_length=2000, examples=["Уточнить ТЗ по модулю оплаты"])
    completed: Optional[bool] = Field(False, description="Если не указать — будет false")


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200, examples=["Обновлённый заголовок"])
    description: Optional[str] = Field(None, max_length=2000, examples=["Уточнение по требованиям"])
    completed: Optional[bool] = Field(None, description="true / false")


class Task(TaskBase):
    id: int = Field(..., description="Уникальный идентификатор задачи")


# =========================
# "Хранилище" в памяти
# =========================

_DB: Dict[int, Task] = {}
_NEXT_ID: int = 1


def _create_task(t: TaskCreate) -> Task:
    global _NEXT_ID
    task = Task(id=_NEXT_ID, title=t.title, description=t.description, completed=bool(t.completed))
    _DB[_NEXT_ID] = task
    _NEXT_ID += 1
    return task


def _get_task_or_404(task_id: int) -> Task:
    task = _DB.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task with id={task_id} not found")
    return task


# =========================
# Эндпоинты
# =========================

@app.post(
    "/tasks",
    response_model=Task,
    status_code=status.HTTP_201_CREATED,
    tags=["Tasks"],
    summary="Создание задачи",
    responses={
        201: {"description": "Задача создана"},
        422: {"description": "Ошибка валидации входных данных"},
    },
)
def create_task(
        payload: TaskCreate = Body(
            ...,
            examples={
                "basic": {
                    "summary": "Минимальный запрос",
                    "value": {"title": "Купить молоко"}
                },
                "full": {
                    "summary": "Полный запрос",
                    "value": {
                        "title": "Подготовить отчёт",
                        "description": "Сделать раздел с выводами",
                        "completed": False
                    },
                },
            },
        )
) -> Task:
    """
    Создаёт новую задачу.

    Пример cURL:
    ```
    curl -X POST "http://127.0.0.1:8000/tasks" -H "Content-Type: application/json" \
         -d '{"title":"Купить молоко","description":"2 литра"}'
    ```
    """
    return _create_task(payload)


@app.get(
    "/tasks",
    response_model=List[Task],
    tags=["Tasks"],
    summary="Получение списка задач",
    responses={200: {"description": "Список задач"}},
)
def list_tasks(
        completed: Optional[bool] = Query(
            None,
            description="Фильтрация по статусу выполнения",
            example=True,
        )
) -> List[Task]:
    """
    Возвращает список задач. Можно отфильтровать по `completed=true|false`.

    Пример cURL:
    ```
    curl "http://127.0.0.1:8000/tasks?completed=true"
    ```
    """
    tasks = list(_DB.values())
    if completed is not None:
        tasks = [t for t in tasks if t.completed == completed]
    return tasks


@app.get(
    "/tasks/{id}",
    response_model=Task,
    tags=["Tasks"],
    summary="Получение конкретной задачи",
    responses={
        200: {"description": "Задача найдена"},
        404: {"description": "Задача не найдена"},
    },
)
def get_task(
        id: int = Path(..., ge=1, description="ID задачи", example=1)
) -> Task:
    """
    Пример cURL:
    ```
    curl "http://127.0.0.1:8000/tasks/1"
    ```
    """
    return _get_task_or_404(id)


@app.put(
    "/tasks/{id}",
    response_model=Task,
    tags=["Tasks"],
    summary="Обновление задачи (частично)",
    responses={
        200: {"description": "Задача обновлена"},
        404: {"description": "Задача не найдена"},
        422: {"description": "Ошибка валидации"},
    },
)
def update_task(
        id: int = Path(..., ge=1, description="ID задачи", example=1),
        payload: TaskUpdate = Body(
            ...,
            examples={
                "change_title": {
                    "summary": "Изменить только заголовок",
                    "value": {"title": "Новый заголовок"},
                },
                "toggle_completed": {
                    "summary": "Пометить выполненной",
                    "value": {"completed": True},
                },
                "full": {
                    "summary": "Несколько полей сразу",
                    "value": {"title": "Отчёт", "description": "Глава 2", "completed": False},
                },
            },
        ),
) -> Task:
    """
    Обновляет ТОЛЬКО переданные поля (семантика ближе к PATCH, но по заданию — PUT с опциональными полями).

    Пример cURL:
    ```
    curl -X PUT "http://127.0.0.1:8000/tasks/1" -H "Content-Type: application/json" \
         -d '{"completed": true, "description": "Готово"}'
    ```
    """
    task = _get_task_or_404(id)
    updated = task.model_copy()

    if payload.title is not None:
        updated.title = payload.title
    if payload.description is not None:
        updated.description = payload.description
    if payload.completed is not None:
        updated.completed = payload.completed

    _DB[id] = updated
    return updated


@app.delete(
    "/tasks/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Tasks"],
    summary="Удаление задачи",
    responses={
        204: {"description": "Удалено (без тела ответа)"},
        404: {"description": "Задача не найдена"},
    },
)
def delete_task(
        id: int = Path(..., ge=1, description="ID задачи", example=1)
) -> Response:
    """
    Пример cURL:
    ```
    curl -X DELETE "http://127.0.0.1:8000/tasks/1"
    ```
    """
    _ = _get_task_or_404(id)
    del _DB[id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# =========================
# Начальные данные
# =========================
@app.on_event("startup")
def seed_data():
    if not _DB:
        _create_task(TaskCreate(title="Купить молоко", description="2 л, безлактозное"))
        _create_task(TaskCreate(title="Позвонить заказчику", completed=False))
        _create_task(TaskCreate(title="Сделать бэкап", completed=True))
