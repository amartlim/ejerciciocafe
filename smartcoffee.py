import sqlite3

class Cliente:
    def __init__(self, nombre: str, email: str, puntos: int = 0):
        self.nombre = nombre
        self.email = email
        self.puntos = puntos

    def sumar_puntos(self, cantidad: int):
        self.puntos += cantidad
        print(f"{self.nombre} ha ganado {cantidad} puntos. Total actual: {self.puntos} puntos.")

    def __str__(self):
        return f"Cliente(nombre={self.nombre}, email={self.email}, puntos={self.puntos})"


class Empleado:
    def __init__(self, nombre: str, rol: str, turno: str):
        self.nombre = nombre
        self.rol = rol
        self.turno = turno

    def __str__(self):
        return f"Empleado(nombre={self.nombre}, rol={self.rol}, turno={self.turno})"


class Producto:
    def __init__(self, nombre: str, tipo: str, precio: float):
        self.nombre = nombre
        self.tipo = tipo
        self.precio = precio

    def __str__(self):
        return f"Producto(nombre={self.nombre}, tipo={self.tipo}, precio={self.precio}€)"


class Pedido:
    def __init__(self, cliente: Cliente, empleado: Empleado, productos: list):
        self.cliente = cliente
        self.empleado = empleado
        self.productos = productos
        self.total = self.calcular_total()
        puntos_ganados = int(self.total)
        self.cliente.sumar_puntos(puntos_ganados)

    def calcular_total(self) -> float:
        return sum(p.precio for p in self.productos)

    def __str__(self):
        productos_str = ', '.join([p.nombre for p in self.productos])
        return (f"Pedido(cliente={self.cliente.nombre}, empleado={self.empleado.nombre}, "
                f"productos=[{productos_str}], total={self.total}€)")


# Clase para manejar la base de datos
class SmartCoffeeDB:
    def __init__(self, db_name="database.db"):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.crear_tablas()

    def crear_tablas(self):
        self.cursor.executescript("""
            CREATE TABLE IF NOT EXISTS Cliente (
                id_cliente INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT,
                email TEXT,
                puntos INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS Empleado (
                id_empleado INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT,
                rol TEXT,
                turno TEXT
            );
            CREATE TABLE IF NOT EXISTS Producto (
                id_producto INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT,
                tipo TEXT,
                precio REAL
            );
            CREATE TABLE IF NOT EXISTS Pedido (
                id_pedido INTEGER PRIMARY KEY AUTOINCREMENT,
                id_cliente INTEGER,
                id_empleado INTEGER,
                total REAL,
                FOREIGN KEY (id_cliente) REFERENCES Cliente(id_cliente),
                FOREIGN KEY (id_empleado) REFERENCES Empleado(id_empleado)
            );
        """)
        self.conn.commit()

    def insertar_cliente(self, cliente: Cliente):
        self.cursor.execute("INSERT INTO Cliente (nombre, email, puntos) VALUES (?, ?, ?)",
                            (cliente.nombre, cliente.email, cliente.puntos))
        self.conn.commit()

    def listar_clientes(self):
        self.cursor.execute("SELECT * FROM Cliente")
        return self.cursor.fetchall()

    def cerrar(self):
        self.conn.close()
