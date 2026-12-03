from django.db import models

from detective import investigate

from .subject import RESULTS, RULES


def iso(dt):
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


class Investigation(models.Model):
    id = models.CharField(primary_key=True, max_length=20)
    result_key = models.CharField(max_length=100)
    scenario = models.CharField(max_length=40, default="")  # which data case was replayed
    created_at = models.DateTimeField(auto_now_add=True)
    # Snapshot of the input records at investigation time. Never modified, so re-running
    # the engine always gives the same findings and IDs; only the reviews change.
    records = models.JSONField()
    reviews = models.JSONField(default=dict)  # {finding_id: {status, reason, reviewer, reviewed_at}}

    @staticmethod
    def next_id():
        return f"INV-{Investigation.objects.count() + 1:03d}"

    def run(self):
        """The full Investigation JSON from the contract, recomputed from the snapshot + reviews."""
        body = investigate(self.records, RESULTS[self.result_key], RULES[self.result_key],
                           self.reviews, finding_prefix=f"{self.id}-F-")
        body["source"]["scenario"] = self.scenario
        return {"id": self.id, "created_at": iso(self.created_at), **body}

    def log(self, type, message, finding_id=None):
        return Event.objects.create(id=f"EV-{Event.objects.count() + 1:03d}", investigation=self,
                                    type=type, message=message, finding_id=finding_id)


class Event(models.Model):
    """Append-only audit trail. Never update or delete rows (except the demo reset)."""
    id = models.CharField(primary_key=True, max_length=20)
    investigation = models.ForeignKey(Investigation, on_delete=models.CASCADE, related_name="events")
    at = models.DateTimeField(auto_now_add=True)
    type = models.CharField(max_length=40)
    message = models.TextField()
    finding_id = models.CharField(max_length=40, null=True)

    class Meta:
        ordering = ["at", "id"]

    def to_json(self):
        return {"id": self.id, "at": iso(self.at), "type": self.type,
                "message": self.message, "finding_id": self.finding_id}
