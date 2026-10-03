from django.contrib import admin

from meter_readings.models import *

class MeterGroupAdmin(admin.ModelAdmin):
    search_fields = ['mpan_core']

class MeterReadingAdmin(admin.ModelAdmin):
    search_fields = ['meter_register_id']

class MeterReadingTypeAdmin(admin.ModelAdmin):
    search_fields = ['meter_id']

admin.site.register(FlowFile)
admin.site.register(MeterGroup, MeterGroupAdmin)
admin.site.register(MeterGroupSiteVisitInformation)
admin.site.register(MeterReading, MeterReadingAdmin)
admin.site.register(MeterReadingType, MeterReadingTypeAdmin)
admin.site.register(MeterReadingTypeSiteVisitInformation)
admin.site.register(MeterReadingSiteVisitInformation)
admin.site.register(MeterReadingValidationResult)