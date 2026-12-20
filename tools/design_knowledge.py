"""Architect-confirmed local knowledge. Only explicitly supported rules are executable."""
import json
import hashlib
import time
from pathlib import Path
from uuid import uuid4
from copy import deepcopy
from tools.validation import validate_dimension

DOMAINS=("layout","elevation","electrical","plumbing","general")

class DesignKnowledge:
    def __init__(self):
        self.root=Path(__file__).resolve().parents[1]/"design_knowledge"
        self.store=self.root/".compiled"
        self.pending=None

    def read(self, domain):
        if domain not in DOMAINS: raise ValueError("Unknown knowledge domain")
        path=self.root/domain/"instructions.md"
        if not path.resolve().is_relative_to(self.root.resolve()): raise ValueError("Invalid instruction path")
        if not path.exists(): return ""
        if path.stat().st_size>64000: raise ValueError("Split instructions into smaller batches")
        return path.read_text(encoding="utf-8")

    def history(self):
        records=[]
        for path in sorted(self.store.glob("*.json")):
            if path.is_symlink(): raise ValueError("Linked knowledge record")
            record=json.loads(path.read_text(encoding="utf-8"))
            records.append(record)
        return sorted(records,key=lambda r:(r.get("created_ns",0),r.get("code","")))

    def rules(self):
        history=self.history()
        retired={rid for record in history for rid in record.get("retire",[])}
        return [r for record in history for r in record["rules"] if r["id"] not in retired]

    def revision(self):
        return hashlib.sha256(json.dumps(self.history(),sort_keys=True).encode()).hexdigest()

    def propose(self, domain, source, rules, retire=None):
        self.pending=None
        if domain not in DOMAINS or not isinstance(source,str) or not source.strip() or len(source)>64000:
            raise ValueError("Invalid source")
        retire=[] if retire is None else retire
        active={r["id"]:r for r in self.rules()}
        if not isinstance(retire,list) or any(not isinstance(i,str) or i not in active for i in retire) or len(set(retire))!=len(retire):
            raise ValueError("Select unique active rule IDs")
        if not isinstance(rules,list) or len(rules)>50 or not (rules or retire): raise ValueError("Provide rules or explicit retirements")
        if any(active[i]["domain"]!=domain for i in retire): raise ValueError("Revise one domain at a time")
        compiled=[]
        for raw in rules:
            if not isinstance(raw,dict): raise ValueError("Rule must be an object")
            r=deepcopy(raw)
            if not isinstance(r.get("quote"),str) or not r["quote"].strip() or r["quote"] not in source:
                raise ValueError("Each rule needs an exact source quotation")
            if r.get("priority") not in ("required","preferred","default"): raise ValueError("Clarify priority")
            kind=r.get("kind")
            supported=domain=="layout" and r["priority"]=="required" and not r.get("condition") and kind in ("min_width","min_length","required_adjacency","forbidden_adjacency")
            if supported:
                for key in (("room_type",) if kind.startswith("min_") else ("source_type","target_type")):
                    if not isinstance(r.get(key),str) or not r[key].strip(): raise ValueError("Missing room type")
                    r[key]=r[key].strip().lower()
                if kind.startswith("min_"): r["feet"]=validate_dimension("minimum",r["feet"])
                elif r["source_type"]==r["target_type"]: supported=False
            r.update(id=uuid4().hex,domain=domain,supported=supported)
            compiled.append(r)
        conflicts=self.conflicts([r for r in active.values() if r["id"] not in retire]+compiled)
        if conflicts: return dict(success=False,conflicts=conflicts,rules=compiled)
        code=uuid4().hex[:8]
        self.pending=dict(code=code,domain=domain,source=source,rules=compiled,retire=retire,base_revision=self.revision())
        return dict(success=True,approval_code=code,rules=compiled,retiring=[active[i] for i in retire],unsupported=[r for r in compiled if not r["supported"]])

    @staticmethod
    def conflicts(rules):
        pairs={}
        for r in rules:
            if r["supported"] and r["kind"].endswith("_adjacency"):
                key=tuple(sorted((r["source_type"],r["target_type"])))
                pairs.setdefault(key,set()).add(r["kind"])
        return [list(k) for k,v in pairs.items() if len(v)>1]

    def confirm(self, code):
        if not self.pending or code!=self.pending["code"]: raise ValueError("No matching pending knowledge proposal")
        record=self.pending
        if record["base_revision"]!=self.revision(): raise ValueError("Knowledge changed; propose again")
        if self.conflicts([r for r in self.rules() if r["id"] not in record["retire"]]+record["rules"]): raise ValueError("Conflicting confirmed rules")
        record["created_ns"]=time.time_ns()
        self.store.mkdir(parents=True,exist_ok=True)
        path=self.store/(uuid4().hex+".json")
        temp=path.with_suffix(".pending")
        with temp.open("x",encoding="utf-8") as f: json.dump(record,f,ensure_ascii=False,allow_nan=False)
        temp.rename(path)
        self.pending=None
        return dict(success=True,saved=len(record["rules"]),retired=len(record["retire"]))

    def check(self, request):
        """Check explicit request; do not silently alter approved dimensions or constraints."""
        errors=[]
        rooms=request.get("rooms") or []
        for r in self.rules():
            if not r["supported"]:
                if r["priority"]=="required": errors.append("Unsupported confirmed rule: "+r["quote"])
                continue
            kind=r["kind"]
            if kind.startswith("min_"):
                for room in rooms:
                    if room["type"].lower()==r["room_type"] and room[kind[4:]]<r["feet"]:
                        errors.append("Room minimum violated: "+r["quote"])
            else:
                a=[x["id"] for x in rooms if x["type"].lower()==r["source_type"]]
                b=[x["id"] for x in rooms if x["type"].lower()==r["target_type"]]
                key="required_adjacencies" if kind=="required_adjacency" else "forbidden_adjacencies"
                edges={frozenset((e["source"],e["target"])) for e in request.get(key) or []}
                for x in a:
                    for y in b:
                        if frozenset((x,y)) not in edges: errors.append("Missing explicit constraint: "+r["quote"]+" ("+x+", "+y+")")
        return list(dict.fromkeys(errors))
