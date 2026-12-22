from django.db import models


class ImportRun(models.Model):
    account = models.ForeignKey("ledger.Account", on_delete=models.PROTECT)
    start = models.DateField(null=True)
    end = models.DateField(null=True)
    cursor = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=30, default="running")
    errors = models.JSONField(default=list)
    applied = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "import_run"


class ExternalOperation(models.Model):
    account = models.ForeignKey("ledger.Account", on_delete=models.PROTECT)
    kind = models.CharField(max_length=30)
    external_id = models.CharField(max_length=100)
    current_revision = models.ForeignKey(
        "Revision", null=True, on_delete=models.PROTECT, related_name="+"
    )
    sale = models.OneToOneField("ledger.Sale", null=True, on_delete=models.PROTECT)
    expense = models.OneToOneField(
        "ledger.Expense", null=True, on_delete=models.PROTECT
    )
    batch = models.OneToOneField("ledger.Batch", null=True, on_delete=models.PROTECT)

    class Meta:
        db_table = "external_operation"
        constraints = [
            models.UniqueConstraint(
                fields=["account", "kind", "external_id"],
                name="external_operation_unique",
            )
        ]


class Revision(models.Model):
    operation = models.ForeignKey(ExternalOperation, on_delete=models.PROTECT)
    run = models.ForeignKey(ImportRun, on_delete=models.PROTECT)
    version = models.PositiveBigIntegerField()
    payload = models.JSONField()
    digest = models.CharField(max_length=64)
    status = models.CharField(max_length=30)
    reason = models.TextField(blank=True)

    class Meta:
        db_table = "revision"
