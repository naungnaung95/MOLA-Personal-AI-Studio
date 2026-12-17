"""Provider billing holds and offline adapter examples. Live pilot in ai_video."""
from datetime import datetime, timezone
from db import now, uid, transaction


def reserve(key, cents):
    with transaction() as d:
        reserve_in(d, key, cents)


def reserve_in(d, key, cents):
    """Reserve within the caller's job transaction, even when it handles rejection."""
    if type(cents) is not int or not 1 <= cents <= 200:
        raise ValueError("Outside per-request policy")
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    # The worker catches policy errors and commits the failed job. Undo any partial hold.
    d.run("SAVEPOINT provider_hold")
    try:
        d.run("INSERT INTO provider_budgets(month) VALUES(:m) ON CONFLICT DO NOTHING",m=month)
        if d.one("SELECT id FROM provider_requests WHERE status!='closed' AND month<>:m",m=month):
            raise ValueError("Unresolved earlier invoice")
        if not d.run("""UPDATE provider_budgets SET reserved=reserved+:c WHERE month=:m
            AND spent+reserved<1800 AND spent+reserved+:c<=2000""",c=cents,m=month).rowcount:
            raise ValueError("Monthly hold")
        if not d.run("""INSERT INTO provider_requests VALUES(:i,:m,:c,NULL,'uncertain')
            ON CONFLICT DO NOTHING""",i=key,m=month,c=cents).rowcount:
            raise ValueError("Already submitted")
    except ValueError:
        d.run("ROLLBACK TO SAVEPOINT provider_hold")
        d.run("RELEASE SAVEPOINT provider_hold")
        raise
    d.run("RELEASE SAVEPOINT provider_hold")


def reconcile(key, actual):
    with transaction() as d:
        settle(d, key, actual)


def settle(d, key, actual):
    if type(actual) is not int or not 0 <= actual <= 2_147_483_647:
        raise ValueError("Invalid amount")
    row = d.one("SELECT * FROM provider_requests WHERE id=:i"+d.lock,i=key)
    if not row or row["status"]=="closed":
        raise ValueError("Unknown or settled")
    d.run("UPDATE provider_budgets SET reserved=reserved-:r,spent=spent+:c WHERE month=:m",
          r=row["estimate"],c=actual,m=row["month"])
    d.run("INSERT INTO provider_usage VALUES(:i,:k,:c,:n)",i=uid(),k=key,c=actual,n=now())
    d.run("UPDATE provider_requests SET status='closed' WHERE id=:i",i=key)


class FalQueue:
    def __init__(self, transport):
        self.transport = transport

    def submit(self,key,prompt,maximum_cents):
        if not prompt.strip() or len(prompt)>3000:
            raise ValueError("Invalid prompt")
        reserve(key,maximum_cents)
        # An exception after this point must leave the hold intact.
        result = self.transport.post("/fal-ai/wan/v2.2-5b/text-to-video/distill",json={"prompt":prompt})
        result.raise_for_status()
        external = result.json()["request_id"]
        with transaction() as d:
            d.run("""UPDATE provider_requests SET external_id=:e,status='submitted'
                WHERE id=:i AND status='uncertain'""",i=key,e=external)
        return external

    def poll(self,external):
        route = f"/fal-ai/wan/requests/{external}"
        status = self.transport.get(route+"/status")
        status.raise_for_status()
        if status.json()["status"]=="COMPLETED":
            result = self.transport.get(route)
            result.raise_for_status()
            return result.json()


class ComfyPod:
    """Only for an operator-provisioned private ComfyUI endpoint."""
    def __init__(self, transport, *, enabled=False):
        self.transport = transport
        self.enabled = enabled

    def submit(self, trusted_workflow):
        if not self.enabled:
            raise PermissionError("RunPod disabled")
        response = self.transport.post("/prompt",json={"prompt":trusted_workflow})
        response.raise_for_status()
        return response.json()["prompt_id"]

    def poll(self,key):
        response = self.transport.get(f"/history/{key}")
        response.raise_for_status()
        return response.json().get(key)
