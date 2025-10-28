import sqlite3

def crear_db():
    conn = sqlite3.connect("rutas.db")
    cur = conn.cursor()

    # Crear tabla de ubicaciones
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Ubicacion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            tipo TEXT CHECK(tipo IN ('Cafeteria', 'Cliente'))
        );
    """)

    # Crear tabla de rutas
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Ruta (
            id_origen INTEGER,
            id_destino INTEGER,
            distancia REAL,
            FOREIGN KEY (id_origen) REFERENCES Ubicacion(id),
            FOREIGN KEY (id_destino) REFERENCES Ubicacion(id)
        );
    """)

    conn.commit()
    conn.close()

def insertar_datos():
    conn = sqlite3.connect("rutas.db")
    cur = conn.cursor()

    # Limpiar tablas y reiniciar AUTOINCREMENT
    cur.execute("DELETE FROM Ruta;")
    cur.execute("DELETE FROM Ubicacion;")
    cur.execute("DELETE FROM sqlite_sequence WHERE name='Ubicacion';")
    cur.execute("DELETE FROM sqlite_sequence WHERE name='Ruta';")

    # Varias cafeterías + clientes
    ubicaciones = [
        ("Cafetería Central", "Cafeteria"),
        ("Cafetería Norte", "Cafeteria"),
        ("Cliente A", "Cliente"),
        ("Cliente B", "Cliente"),
        ("Cliente C", "Cliente"),
        ("Cliente D", "Cliente")
    ]
    cur.executemany("INSERT INTO Ubicacion (nombre, tipo) VALUES (?, ?);", ubicaciones)

    # Distancias (aristas ponderadas)
    rutas = [
        (1, 3, 4.2),
        (1, 4, 2.5),
        (1, 5, 5.1),
        (1, 6, 7.8),
        (2, 3, 6.0),
        (2, 4, 3.5),
        (2, 5, 4.8),
        (2, 6, 6.5),
        (3, 4, 3.0),
        (4, 5, 6.2),
        (5, 6, 2.1)
    ]
    cur.executemany("INSERT INTO Ruta (id_origen, id_destino, distancia) VALUES (?, ?, ?);", rutas)

    conn.commit()
    conn.close()
    print("Base de datos creada y datos insertados correctamente.")

if __name__ == "__main__":
    crear_db()
    insertar_datos()
