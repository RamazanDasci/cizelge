from __future__ import annotations

import json
from pathlib import Path

from timetable.domain.models import Project


class ProjectRepository:
    @staticmethod
    def load(path: str | Path) -> Project:
        source = Path(path)
        with source.open("r", encoding="utf-8") as stream:
            return Project.from_dict(json.load(stream))

    @staticmethod
    def save(project: Project, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as stream:
            json.dump(project.to_dict(), stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        return target
