from django.contrib import admin

from meter_readings.models import *

# Register your models here.
admin.site.register(FlowFile)
admin.site.register(MeterGroup)
admin.site.register(MeterGroupSiteVisitInformation)
admin.site.register(MeterReadingType)
admin.site.register(MeterReadingTypeSiteVisitInformation)
admin.site.register(MeterReadingSiteVisitInformation)
admin.site.register(MeterReadingValidationResult)