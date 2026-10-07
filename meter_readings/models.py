from django.db import models

class FlowFile(models.Model):
    file_name = models.CharField(max_length=255)
    record_type = models.CharField(max_length=3)
    batch_id = models.CharField(max_length=10)
    flow_ref = models.CharField(max_length=8)
    unknown_1 = models.CharField(max_length=1)  # No idea what the value is this field??
    sender = models.CharField(max_length=4)
    unknown_2 = models.CharField(max_length=1)  # No idea what the value is this field??
    recipient = models.CharField(max_length=4)
    timestamp = models.DateTimeField()
    unknown_3 = models.CharField(max_length=1)  # No idea what the value is this field??
    unknown_4 = models.CharField(max_length=1)  # No idea what the value is this field??
    unknown_5 = models.CharField(max_length=1)  # No idea what the value is this field??
    operator = models.CharField(max_length=4)
    parsed_at = models.DateTimeField(auto_now_add=True)
    validation_ok = models.BooleanField(default=False)
    validation_errors = models.JSONField(default=list, blank=True)

    def __str__(self) -> str:
        return f"{self.file_name} ({self.batch_id})"

class MeterGroup(models.Model): # 026
    BSC_VALIDATION_STATUS_CHOICES = [("F", "Failed"), ("U", "Not validated"), ("V", "Validated")]

    flow_file = models.ForeignKey(FlowFile, on_delete=models.CASCADE, related_name='groups')

    mpan_core = models.CharField(max_length=13) # J0003
    bsc_validation_status = models.CharField(max_length=1, choices=BSC_VALIDATION_STATUS_CHOICES) # J0022
    source_line = models.PositiveIntegerField()

    class Meta:
        ordering = ['mpan_core', 'source_line']

    def __str__(self) -> str:
        return f"{self.mpan_core}"

class MeterGroupSiteVisitInformation(models.Model): # 027
    meter_group = models.ForeignKey(MeterGroup, on_delete=models.CASCADE, related_name='site_visit_information')

    site_visit_check_code = models.CharField(max_length=2) # J0024
    additional_information = models.CharField(max_length=200, null=True, blank=True) # J0012

class MeterReadingType(models.Model): # 028
    meter_id = models.CharField(max_length=10) # J0004
    reading_type = models.CharField(max_length=1) # J0171
    source_line = models.PositiveIntegerField()

    def __str__(self) -> str:
        return f"{self.meter_id} - {self.reading_type}"

class MeterReadingTypeSiteVisitInformation(models.Model): # 029
    meter_reading_type = models.ForeignKey(MeterReadingType, on_delete=models.CASCADE, related_name='site_visit_information')

    site_visit_check_code = models.CharField(max_length=2) # J0024
    additional_information = models.CharField(max_length=200, null=True, blank=True) # J0012

class MeterReading(models.Model): # 030
    METER_READING_FLAG_CHOICES = [("T", "Valid"), ("F", "Suspect")]
    READING_METHOD_CHOICES = [("N", "Not viewed by an Agent or Non Site Visit"), ("P", "Viewed by an Agent or Site Visit")]

    meter_group = models.ForeignKey(MeterGroup, on_delete=models.CASCADE, related_name='readings')

    meter_register_id = models.CharField(max_length=2) # J0010
    reading_date_time = models.DateTimeField() # J0016
    register_reading = models.DecimalField(max_digits=9, decimal_places=1) # J0040
    md_reset_date_time = models.DateTimeField(null=True, blank=True) # J0044
    number_of_md_resets = models.CharField(max_length=3, blank=True) # J1013
    meter_reading_flag = models.CharField(max_length=2, blank=True, choices=METER_READING_FLAG_CHOICES) # J0045
    reading_method = models.CharField(max_length=1, choices=READING_METHOD_CHOICES) # J1888
    source_line = models.PositiveIntegerField()

    class Meta:
        ordering = ['meter_group', 'reading_date_time']
        constraints = [
            models.UniqueConstraint(
                fields=['meter_group', 'reading_date_time', 'meter_register_id'],
                name='unique_reading')
        ]

    def __str__(self) -> str:
        return f'{self.meter_group.mpan_core} - {self.meter_register_id} @ {self.reading_date_time} - {self.register_reading}'

class MeterReadingSiteVisitInformation(models.Model): # 033
    meter_reading = models.ForeignKey(MeterReading, on_delete=models.CASCADE, related_name='site_visit_information')

    site_visit_check_code = models.CharField(max_length=2) # J0024
    additional_information = models.CharField(max_length=200, null=True, blank=True) # J0012

class MeterReadingValidationResult(models.Model): # 032
    METER_READING_REASON_CODE_CHOICES = [
        ("01", "MSID Incorrect"),
        ("02", "Reading Dates"),
        ("03", "Negative Consumption"),
        ("04", "Inconsistent with slave register advance"),
        ("05", "Consumption exceeds twice expected advance"),
        ("06", "Meter incorrectly energised"),
        ("07", "Meter incorrectly de-energised"),
        ("08", "Full Scale MD"),
        ("09", "Zero MD"),
        ("10", "Number of MD resets >1"),
        ("11", "Number of register digits incorrect"),
        ("12", "Inconsistent register read date"),
        ("13", "Faulty Meter"),
        ("14", "Hand Held Read Failure"),
        ("15", "Meter Not on Site/Metering protocol not approved"),
        ("16", "Standing Data incorrect"),
        ("17", "No access to meter"),
        ("18", "Meter Time/Date reset"),
        ("19", "Outstation reset"),
        ("20", "Meter Change/Meter Maintenance"),
        ("21", "Phase Failure"),
        ("22", "Meters Recording Zeros"),
        ("23", "Test Data Recorded"),
        ("24", "Data Lapse"),
        ("25", "Actual Data Manually Keyed"),
        ("26", "Invalid Zero Advances"),
        ("27", "Zero Consumption")
    ]
    METER_READING_STATUS_CHOICES = [("T", "Valid"), ("F", "Suspect")]

    meter_reading = models.OneToOneField(MeterReading, null=True, on_delete=models.CASCADE, related_name='meter_reading_validation_result')

    meter_reading_reason_code = models.CharField(max_length=2, choices=METER_READING_REASON_CODE_CHOICES) # J0332
    meter_reading_status = models.CharField(max_length=2, choices=METER_READING_STATUS_CHOICES) # J0047
