# -*- coding: utf-8 -*-
"""调查项目档案的独立持久化管理。"""

import json
import os
import uuid
from datetime import datetime


class ProjectManager:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.file_path = os.path.join(data_dir, "projects", "survey_projects.json")
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

    def _read(self):
        try:
            with open(self.file_path, "r", encoding="utf-8") as stream:
                data = json.load(stream)
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _write(self, projects):
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        temporary = self.file_path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as stream:
            json.dump(projects, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, self.file_path)

    def list_projects(self):
        return self._read()

    def save(self, project):
        projects = self._read()
        if not project.get("id"):
            project["id"] = uuid.uuid4().hex
            project["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            project["history_files"] = []
            project["quality_done"] = []
            projects.append(project)
        else:
            for index, current in enumerate(projects):
                if current.get("id") == project["id"]:
                    project["history_files"] = current.get("history_files", [])
                    project["quality_done"] = current.get("quality_done", [])
                    project["created_at"] = current.get("created_at", "")
                    projects[index] = project
                    break
        self._write(projects)
        return project

    def delete(self, project_id):
        self._write([item for item in self._read() if item.get("id") != project_id])

    def update_project(self, project_id, **changes):
        projects = self._read()
        for project in projects:
            if project.get("id") == project_id:
                project.update(changes)
                self._write(projects)
                return project
        return None
