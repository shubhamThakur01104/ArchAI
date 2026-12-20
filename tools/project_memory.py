"""Local project memory; no credentials or chat transcripts are persisted."""
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from copy import deepcopy

class ProjectMemory:
    def __init__(self, root=None):
        self.root=Path(root) if root is not None else Path(__file__).resolve().parents[1]/"output"/".projects"
        self.active=None

    def _folder(self, project_id):
        if not re.fullmatch(r"[0-9a-f]{32}", project_id):
            raise ValueError("Invalid project ID")
        path=self.root/project_id
        if path.is_symlink() or path.resolve().parent!=self.root.resolve():
            raise ValueError("Invalid project path")
        return path

    def _write(self, folder, event):
        event=dict(event, schema_version=1, timestamp=datetime.now(timezone.utc).isoformat())
        name=uuid4().hex+".json"
        # Publish complete records atomically; incomplete staging files are ignored.
        temp=folder/(name+".pending")
        with temp.open("x",encoding="utf-8") as stream:
            json.dump(event,stream,ensure_ascii=False,allow_nan=False)
        temp.rename(folder/name)
        return event

    def history(self, project_id):
        folder=self._folder(project_id)
        if not folder.is_dir():
            raise ValueError("Unknown project")
        events=[]
        for path in folder.glob("*.json"):
            if path.is_symlink():
                raise ValueError("Unexpected linked project record")
            event=json.loads(path.read_text(encoding="utf-8"))
            if event.get("schema_version")!=1:
                raise ValueError("Unsupported project schema")
            events.append(event)
        return sorted(events,key=lambda e:e["timestamp"])

    def create(self, name):
        if not name.strip() or len(name)>120:
            raise ValueError("Provide a project name of 1 to 120 characters")
        project_id=uuid4().hex
        folder=self._folder(project_id)
        folder.mkdir(parents=True,exist_ok=False)
        self._write(folder,dict(kind="created",name=name.strip()))
        self.active=project_id
        return project_id

    def list_projects(self):
        items=[]
        if self.root.exists():
            for folder in self.root.iterdir():
                if not re.fullmatch(r"[0-9a-f]{32}",folder.name): continue
                events=self.history(folder.name)
                if events and events[0]["kind"]=="created":
                    items.append(dict(id=folder.name,name=events[0]["name"],updated=events[-1]["timestamp"]))
        return sorted(items,key=lambda x:x["updated"],reverse=True)

    def resume(self, project_id, interview):
        events=self.history(project_id)
        if not events or events[0]["kind"]!="created":
            raise ValueError("Missing project creation record")
        snapshots=[e for e in events if e["kind"]=="requirements"]
        from tools.requirements_interview import RequirementsInterview
        restored=RequirementsInterview()
        if snapshots:
            restored.update(**snapshots[-1]["snapshot"])
        interview.reset()
        interview.request=deepcopy(restored.request)
        interview.context=deepcopy(restored.context)
        interview.unresolved=deepcopy(restored.unresolved)
        self.active=project_id
        return dict(project_id=project_id,name=events[0]["name"],requirements=interview.status(),
                    history=[e for e in events if e["kind"]=="generation"])

    def save_requirements(self, interview):
        if self.active:
            self._write(self._folder(self.active),dict(kind="requirements",snapshot=dict(
                request=interview.request,context=interview.context,unresolved=interview.unresolved)))

    def record_generation(self, tool, args, result):
        if self.active:
            self._write(self._folder(self.active),dict(kind="generation",tool=tool,arguments=args,result=result))
