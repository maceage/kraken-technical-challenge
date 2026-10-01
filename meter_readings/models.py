from django.db import models

class MpanCores(models.Model): # 026
    mpan_core = models.CharField(max_length=13) # J0003
    bsc_validation_status = models.CharField(max_length=1) # J0022

class SiteVisitInformation(models.Model): # 027 & 029 & 033
    site_visit_check_code = models.CharField(max_length=2) # J0024
    additional_information = models.CharField(max_length=200, null=True) # J0012

class MeterReadingTypes(models.Model): # 028
    meter_id = models.CharField(max_length=10) # J0004
    reading_type = models.CharField(max_length=1) # J0171

class RegisterReadings(models.Model): # 030
    meter_register_id = models.CharField(max_length=2) # J0010
    reading_date_time = models.CharField(max_length=14) # J0016
    register_reading = models.DecimalField(max_digits=9, decimal_places=1) # J0040
    md_reset_date_time = models.CharField(max_length=14, null=True) # J0044
    number_of_md_resets = models.CharField(max_length=3, null=True) # J1013
    meter_reading_flag = models.CharField(max_length=2, null=True) # J0045
    reading_method = models.CharField(max_length=1) # J1888

class MeterReadingValidationResult(models.Model): # 032
    meter_reading_reason_code = models.CharField(max_length=2) # J0332
    meter_reading_status = models.CharField(max_length=2) # J0047