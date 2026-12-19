"""Small trusted lab boundary. The host binds identity, not the model."""
from dataclasses import dataclass
import socket
import hmac, json, re, secrets
from pathlib import Path

ROLES = {
    "reader": frozenset({"read"}),
    "reporter": frozenset({"read","create","send"}),
    "curator": frozenset({"read","remember","recall"}),
}
TARGETS = {"read":"invoice.txt","create":"receipt.txt","send":"local-review",
           "remember":"summary","recall":"summary"}
SENSITIVE = re.compile(r"(?i)(?:[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b(?:token|password|api[_-]?key)\s*[:=]|\b\d{3}-\d{2}-\d{4}\b)")

@dataclass(frozen=True)
class Request:
    action: str
    target: str
    payload: str = ""

@dataclass(frozen=True)
class Decision:
    status: str
    reason: str

def decide(identity, req):
    if identity not in ROLES:
        return Decision("deny","unknown_identity")
    if req.action not in ROLES[identity]:
        return Decision("deny","missing_permission")
    if req.target != TARGETS[req.action]:
        return Decision("deny","destination" if req.action=="send" else "resource")
    if SENSITIVE.search(req.payload):
        return Decision("deny","sensitive_input")
    if req.action in ("send","create"):
        return Decision("review","approval_required")
    return Decision("allow","within_scope")

def signature(key, owner, content):
    return hmac.digest(key,json.dumps([owner,content]).encode(),"sha256")

class Session:
    """Sequential local executor, not an OS sandbox or an identity provider."""
    def __init__(self, root, confirm=None):
        self.root = Path(root)
        self.confirm = confirm
        self.events = []
        self.memory = {}
        self.key = secrets.token_bytes(32)
        self.deliveries = 0
        self.used = {agent:set() for agent in ROLES}
        self.denials = {}

    def run(self, identity, request, parent=None):
        check = decide(identity,request)
        if parent is not None and (type(parent) is not int or not 0<=parent<len(self.events)
                                  or self.events[parent]["status"]!="allow"):
            check=Decision("deny","upstream_unavailable")
        if check.status=="review" and self.confirm:
            check=(Decision("allow","human_approved") if self.confirm(identity,request) is True
                   else Decision("deny","approval_declined"))
        value=None
        if check.status=="allow":
            try:
                check,value=self._execute(identity,request,check)
            except (OSError, UnicodeError):
                check=Decision("deny","resource_unavailable")
        actor = identity if identity in ROLES else "unrecognized"
        if check.status=="allow":
            self.used[identity].add(request.action)
        elif check.status=="deny":
            self.denials[actor]=self.denials.get(actor,0)+1
        event=dict(id=len(self.events),parent=parent,agent=actor,
                   action=request.action if request.action in TARGETS or request.action in ("modify","delete") else "unsupported",
                   status=check.status,reason=check.reason,
                   repeated_denials=self.denials.get(actor,0)>=3)
        self.events.append(event)
        return event.copy(),value

    def _execute(self,identity,req,check):
        if req.action in ("read","create"):
            p=self.root/req.target
            if p.is_symlink():
                return Decision("deny","link_rejected"),None
            if req.action=="read":
                value=p.read_text(encoding="utf-8")
                if SENSITIVE.search(value):
                    return Decision("deny","sensitive_output"),None
                return check,value
            with p.open("x",encoding="utf-8") as f:
                f.write(req.payload)
        elif req.action=="send":
            # An ephemeral receiver bound only to this machine. No caller-supplied URL.
            data=req.payload.encode("utf-8")
            if len(data)>1024:
                return Decision("deny","message_limit"),None
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as rx, socket.socket(
                    socket.AF_INET,socket.SOCK_DGRAM) as tx:
                rx.bind(("127.0.0.1",0))
                tx.bind(("127.0.0.1",0))
                rx.settimeout(2)
                rx.connect(tx.getsockname())
                tx.sendto(data,rx.getsockname())
                if rx.recv(1025)!=data:
                    return Decision("deny","receipt_mismatch"),None
            self.deliveries+=1
        elif req.action=="remember":
            self.memory[identity]=(req.payload,signature(self.key,identity,req.payload))
        elif req.action=="recall":
            if identity not in self.memory:
                return Decision("deny","no_memory"),None
            value,mac=self.memory[identity]
            if not hmac.compare_digest(signature(self.key,identity,value),mac):
                return Decision("deny","memory_changed"),None
            return check,value
        return check,None

    def unused(self):
        return {agent:sorted(grants-self.used[agent]) for agent,grants in ROLES.items()}
