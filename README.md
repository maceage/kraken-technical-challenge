# Kraken Technical Challenge - D0010 Parser

Author: Graham Mace

[https://maceage.com](https://maceage.com)

## Setting up

Install project dependencies:

```bash
pip install -r requirements.txt
```

Run tests:

```bash
pytest
```

Import sample data:

```bash
# Create NoSQL database
python manage.py migrate

# Import D0010 sample data
python manage.py parse_d0010 D0010_sample.txt
```

Create user and run server:

```bash
# Create admin user
python manage.py createsuperuser

# Run the server
python manage.py runserver
```

Open admin in browser:

[http://127.0.0.1:8000/admin](http://127.0.0.1:8000/)

## Assumptions

- Assuming that one file needs to

## Potential improvements

- Fields named 'unknown' have proper names - the header and trailer lines are not described on https://www.electralink.co.uk/dtc-catalogue/

## Feedback

-   On domain modelling:
    -   Names are non-intuitive, simpler names would've been preferred such as MeterPoint, Meter, Reading. 
    -   MPANs can be duplicated
    -   MeterReadingType (Meter) is not associated with other entities (MPANs or readings)
    -   Fields named unknown with no explanation
        - Comments have now been added to fields
        
-   On requirements:
    -   Admin doesn't allow searching readings by MPAN or serial number, which is a core requirement
        - search_fields exist in in admin.py for filtering by these fields in the admin
    -   Can't import multiple files at the same time
        
-   Others:
    -   Timezone assumed to be Melbourne/AUS with no explanation
        - Has been changed to use UTC rather than local time
    -   No integration or end-to-end tests
    -   No assumptions stated or ideas for improvements
