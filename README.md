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