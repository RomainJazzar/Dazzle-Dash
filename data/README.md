Data files are not tracked in Git to keep the repo light (GitHub blocks files >100MB).
Place these locally before running the app:

- data/airlines.csv
- data/airports.csv
- data/flights.csv

Then run:
  pip install -r requirements.txt
  python app.py  # open http://127.0.0.1:8050
