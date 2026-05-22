import sqlite3

conn = sqlite3.connect('instance/store.db')
c = conn.cursor()
c.execute('CREATE TABLE IF NOT EXISTS store_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
c.execute("INSERT OR IGNORE INTO store_settings (key, value) VALUES ('whatsapp_number', '1234567890')")
c.execute("INSERT OR IGNORE INTO store_settings (key, value) VALUES ('whatsapp_message', 'Hello! I am interested in: {product}. Is it available?')")
conn.commit()
conn.close()
print('Settings seeded!')
