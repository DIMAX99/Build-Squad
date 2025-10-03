import sqlite3

# Connect (or create) the database
conn = sqlite3.connect('plates.db')
c = conn.cursor()

# Create table
c.execute('''
CREATE TABLE IF NOT EXISTS authorized (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plate TEXT UNIQUE,
    owner_name TEXT
)
''')

# Add some authorized plates
plates = [
    ("MH12AB1234", "Alice"),
    ("MH14CD5678", "Bob"),
    ("MH20EF9876", "Charlie")
]

for plate, name in plates:
    try:
        c.execute("INSERT INTO authorized (plate, owner_name) VALUES (?, ?)", (plate, name))
    except sqlite3.IntegrityError:
        pass  # ignore if already exists

conn.commit()
conn.close()
