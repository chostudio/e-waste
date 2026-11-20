"""Django project package. Importing the Celery app here registers it whenever Django starts."""

from .celery import app as celery_app

__all__ = ("celery_app",)
