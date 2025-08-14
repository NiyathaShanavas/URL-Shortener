import sqlite3

# Connect to the database (it will create short.db if not exists)
conn = sqlite3.connect("short.db")
cursor = conn.cursor()

# Create the table
cursor.execute("""
CREATE TABLE IF NOT EXISTS urls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    short_code TEXT NOT NULL UNIQUE,
    long_url TEXT NOT NULL
)
""")

conn.commit()
conn.close()

print("Database and table created successfully!")
