from django.contrib import admin

from ledger.admin import ReadOnlyAdmin

from .models import ExternalOperation, ImportRun, Revision

admin.site.register([ExternalOperation, ImportRun, Revision], ReadOnlyAdmin)
