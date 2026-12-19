from celery import shared_task

from .services import engine


@shared_task(name="workflow.remind_approvers")
def remind_approvers() -> int:
    return engine.remind()
