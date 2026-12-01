from sqlalchemy import select
from sqlalchemy.orm import Session
from db.models.task import Task
from db.models.problem import ProblemFiring
from systems.task_service.classes import TaskStatus


class TaskRepository:
    def __init__(self, session: Session):
        self.session = session

    def create_new_task(self, task: Task) -> Task:
        """Stage a new Task in the current transaction. Caller commits."""
        self.session.add(task)
        self.session.flush()
        return task

    def get_task(self, task_id: int) -> Task:
        return self.session.get(Task, task_id)

    def get_unfinished_tasks(
        self, search: str | None = None
    ) -> list[Task]:
        """All tasks whose status is not FINISHED.

        `search` filters against the preset key for now — replace with
        whatever you want to search on later.
        """
        stmt = select(Task).where(
            Task.status != TaskStatus.FINISHED.value
        )
        if search:
            stmt = stmt.where(
                Task.task_preset_key.ilike(f"%{search}%")
            )
        stmt = stmt.order_by(Task.id)
        return list(self.session.scalars(stmt))

    def set_task_status(
        self, task: Task, status: TaskStatus
    ) -> None:
        task.status = status.value
        self.session.commit()

    def get_problem_firings(
        self, task_id
    ) -> list[ProblemFiring]:
        pass
